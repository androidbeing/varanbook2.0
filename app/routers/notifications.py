"""
routers/notifications.py – Messages from a centre to its members' phones, and
which kinds of alert a person wants.
"""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from app.auth.dependencies import get_current_user, require_admin
from app.models.notification import KINDS_BY_ROLE, AlertKind
from app.models.user import User
from app.schemas.profile import NotificationEnqueue
from app.services.notification import deliver, is_set_up, prepare_announcement
from app.stores import Scope, UnitOfWork, get_uow

router = APIRouter(prefix="/notifications", tags=["Push Notifications"])


def _assert_set_up() -> None:
    if not is_set_up():
        raise HTTPException(
            status_code=503, detail="Messages to phones are not set up yet."
        )


@router.post(
    "/enqueue",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Send a message to one person's devices",
)
async def enqueue_notification(
    payload: NotificationEnqueue,
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> dict:
    """
    Sent after the answer. Staff can only reach people of their own centre, and
    not those who switched off messages from it.
    """
    target = await uow.accounts(Scope.all_centres()).get(payload.user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target user not found.")
    if target.tenant_id != current_user.tenant_id:
        raise HTTPException(
            status_code=403,
            detail="Cannot send notifications to users in other tenants.",
        )
    _assert_set_up()

    messages = await prepare_announcement(
        uow, [target], payload.title, payload.body, payload.data
    )
    if not messages:
        raise HTTPException(
            status_code=422,
            detail=(
                "This person has not signed in on a phone, or has switched off "
                "messages from the centre."
            ),
        )
    background.add_task(deliver, messages)
    return {"status": "queued", "target_user_id": str(payload.user_id)}


@router.post(
    "/broadcast",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Send a message to everyone in the centre",
)
async def broadcast_notification(
    title: str,
    body: str,
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> dict:
    """Sent after the answer, to every device of each active person who wants it."""
    _assert_set_up()
    # The platform admin has no centre, and reaches the platform's own accounts.
    accounts = uow.accounts(Scope.all_centres())
    recipients = await accounts.list_active(current_user.tenant_id)
    messages = await prepare_announcement(uow, recipients, title, body)
    if not messages:
        return {"status": "no_recipients", "count": 0}
    background.add_task(deliver, messages)
    return {
        "status": "queued",
        "recipient_count": len({message.user_id for message in messages}),
    }


# ── What a person wants to receive ────────────────────────────────────────────
def _choices(user: User) -> dict[AlertKind, bool]:
    muted = user.muted_alerts or []
    return {kind: kind.value not in muted for kind in KINDS_BY_ROLE[user.role]}


@router.get("/choices", summary="Which kinds of alert I receive")
async def get_choices(
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[AlertKind, bool]:
    return _choices(current_user)


@router.patch("/choices", summary="Switch kinds of alert on or off")
async def change_choices(
    payload: dict[AlertKind, bool],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[AlertKind, bool]:
    """Kinds that are left out stay as they are."""
    choices = _choices(current_user)
    if payload.keys() - choices.keys():
        raise HTTPException(
            status_code=422, detail="You do not receive this kind of alert."
        )
    choices |= payload
    muted = [kind.value for kind, wanted in choices.items() if not wanted]
    updated = await uow.accounts(Scope.all_centres()).update(
        current_user, muted_alerts=muted or None
    )
    return _choices(updated)
