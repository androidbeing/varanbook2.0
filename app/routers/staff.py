"""
routers/staff.py – A centre's staff accounts, and the platform's activity list.

The same four addresses exist twice: for a centre's staff under /centre, and for
the platform's admin under /admin/tenants/{tenant_id}.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.dependencies import require_super_admin
from app.models.tenant import Tenant
from app.models.user import User
from app.routers.centre import centre_staff
from app.schemas.staff import (
    ActivityList,
    ActivityRead,
    StaffChange,
    StaffInvite,
    StaffInvited,
    StaffList,
    StaffRead,
)
from app.services import staff as service
from app.services.activity import ACTIONS
from app.stores import Scope, UnitOfWork, get_uow

Uow = Annotated[UnitOfWork, Depends(get_uow)]


@dataclass
class Asked:
    """Which centre it is about, and who asks."""

    centre: Tenant
    by: User


async def _own_centre(uow: Uow, staff: Annotated[User, Depends(centre_staff)]) -> Asked:
    centre = await uow.centres(Scope.centre(staff.tenant_id)).get(staff.tenant_id)
    return Asked(centre, staff)


async def _any_centre(
    tenant_id: uuid.UUID,
    uow: Uow,
    admin: Annotated[User, Depends(require_super_admin)],
) -> Asked:
    centre = await uow.centres(Scope.all_centres()).get(tenant_id)
    if centre is None:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    return Asked(centre, admin)


def _staff_router(prefix: str, who: Callable) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=["Staff"])
    Who = Annotated[Asked, Depends(who)]

    @router.get("", response_model=StaffList, summary="The staff of a centre")
    async def list_staff(uow: Uow, asked: Who) -> StaffList:
        centre = asked.centre
        found = await uow.accounts(Scope.centre(centre.id)).list_staff([centre.id])
        return StaffList(
            items=[StaffRead.of(one) for one in found], most=centre.max_admins
        )

    @router.post(
        "",
        response_model=StaffInvited,
        status_code=status.HTTP_201_CREATED,
        summary="Invite someone, who chooses their own password",
    )
    async def invite_staff(body: StaffInvite, uow: Uow, asked: Who) -> StaffInvited:
        """
        Emails the invitation if there is an address. The token is for a link
        that whoever invites can send in another way.
        """
        account, token = await service.invite(uow, asked.centre, asked.by, body)
        return StaffInvited(staff=StaffRead.of(account), token=token)

    @router.post(
        "/{account_id}/invitation",
        response_model=StaffInvited,
        summary="Invite again someone who has not joined",
    )
    async def invite_again(account_id: uuid.UUID, uow: Uow, asked: Who) -> StaffInvited:
        account, token = await service.invite_again(uow, asked.centre, account_id)
        return StaffInvited(staff=StaffRead.of(account), token=token)

    @router.patch(
        "/{account_id}", response_model=StaffRead, summary="Turn an account off or on"
    )
    async def change_staff(
        account_id: uuid.UUID, body: StaffChange, uow: Uow, asked: Who
    ) -> StaffRead:
        account = await service.turn(
            uow, asked.centre, asked.by, account_id, body.is_active
        )
        return StaffRead.of(account)

    return router


own_router = _staff_router("/centre/staff", _own_centre)
admin_router = _staff_router("/admin/tenants/{tenant_id}/staff", _any_centre)
activity_router = APIRouter(prefix="/admin/activity", tags=["Tenant Management"])


@activity_router.get(
    "", response_model=ActivityList, summary="Important actions, the newest first"
)
async def list_activity(
    uow: Uow,
    _: Annotated[User, Depends(require_super_admin)],
    centre_id: uuid.UUID | None = Query(None),
    days: int = Query(7, ge=1, le=366),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> ActivityList:
    everywhere = Scope.all_centres()
    found, total = await uow.activity(everywhere).page(
        ACTIONS,
        since=datetime.now(UTC) - timedelta(days=days),
        page=page,
        page_size=size,
        centre_id=centre_id,
    )
    names = await uow.accounts(everywhere).get_names(
        {row.user_id for row in found if row.user_id}
    )
    return ActivityList(
        items=[
            ActivityRead(
                id=row.id,
                at=row.created_at,
                action=row.action,
                by_id=row.user_id,
                by_name=names.get(row.user_id),
                centre_id=row.tenant_id,
                about=row.payload or {},
            )
            for row in found
        ],
        total=total,
        page=page,
        size=size,
        pages=max(1, -(-total // size)),
    )
