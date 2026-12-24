"""
routers/notifications.py – Push notification enqueue endpoint.

Admins can send targeted push notifications to any member in their tenant.
The notification job is placed on SQS for async delivery via Lambda → FCM.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import require_admin
from app.database import get_db
from app.models.user import User
from app.schemas.profile import NotificationEnqueue
from app.services.devices import push_targets
from app.services.notification import NotificationService
from app.stores import Scope, UnitOfWork, get_uow

router = APIRouter(prefix="/notifications", tags=["Push Notifications"])
_notif_svc = NotificationService()


@router.post(
    "/enqueue",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Enqueue a push notification to a specific user",
)
async def enqueue_notification(
    payload: NotificationEnqueue,
    db: Annotated[AsyncSession, Depends(get_db)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> dict:
    """
    Place a push notification on the SQS queue.

    - Loads target user to obtain the FCM tokens of their devices.
    - Admins can only notify users in their own tenant.
    - Returns 202 Accepted immediately; delivery is async.
    """
    # Load target user
    target = await uow.accounts(Scope.all_centres()).get(payload.user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target user not found.")

    # Tenant isolation: admin cannot message users in other tenants
    if target.tenant_id != current_user.tenant_id:
        raise HTTPException(
            status_code=403,
            detail="Cannot send notifications to users in other tenants.",
        )

    targets = await push_targets(db, [target])
    if not targets:
        raise HTTPException(
            status_code=422,
            detail="Target user has no device registered. Ask them to log in from their device.",
        )

    try:
        message_ids = [
            _notif_svc.enqueue(
                user_id=user_id,
                fcm_token=token,
                title=payload.title,
                body=payload.body,
                data=payload.data,
            )
            for user_id, token in targets
        ]
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    return {
        "status": "queued",
        "sqs_message_id": message_ids[0],
        "target_user_id": str(payload.user_id),
    }


@router.post(
    "/broadcast",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Broadcast a push notification to all active members in the tenant",
)
async def broadcast_notification(
    title: str,
    body: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> dict:
    """
    Sends a push notification to EVERY active member of the current tenant
    on each registered device.

    Messages are batched in groups of 10 (SQS batch limit).
    """
    # The platform admin has no centre, and reaches the platform's own accounts.
    accounts = uow.accounts(Scope.all_centres())
    recipients = await accounts.list_active(current_user.tenant_id)
    targets = await push_targets(db, recipients)

    if not targets:
        return {"status": "no_recipients", "count": 0}

    # Build batch payloads
    jobs = [
        {
            "user_id": user_id,
            "fcm_token": token,
            "title": title,
            "body": body,
        }
        for user_id, token in targets
    ]

    # Process in batches of 10
    message_ids: list[str] = []
    for i in range(0, len(jobs), 10):
        batch = jobs[i : i + 10]
        ids = _notif_svc.enqueue_bulk(batch)
        message_ids.extend(ids)

    return {
        "status": "queued",
        "recipient_count": len({user_id for user_id, _ in targets}),
        "sqs_message_ids": message_ids,
    }
