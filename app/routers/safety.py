"""
routers/safety.py – Block and report between members.

Reports go to the member's centre. The platform admin sees the ones a centre
has left open for more than ESCALATE_AFTER.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from app.auth.dependencies import get_current_user, require_admin
from app.models.profile import UNAPPROVED, Profile
from app.models.safety import MemberReport
from app.models.user import User, UserRole
from app.schemas.safety import (
    BlockCreate,
    BlockRead,
    ReportCreate,
    ReportCreated,
    ReportList,
    ReportRead,
    ReportResolve,
)
from app.services.notification import REPORT_RECEIVED, alert_staff
from app.services.profile_access import assert_approved
from app.stores import NotUnique, Scope, UnitOfWork, get_uow

router = APIRouter(prefix="/safety", tags=["Member Safety"])

ESCALATE_AFTER = timedelta(hours=48)


async def _other_member(
    profile_id: uuid.UUID, current_user: User, uow: UnitOfWork
) -> Profile:
    profile = None
    if current_user.tenant_id:
        centre = Scope.centre(current_user.tenant_id)
        profile = await uow.profiles(centre).get(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    if profile.user_id == current_user.id:
        raise HTTPException(status_code=400, detail="This is your own profile.")
    return profile


async def _visible_member(
    profile_id: uuid.UUID, current_user: User, uow: UnitOfWork
) -> Profile:
    """Like _other_member, without giving away who is not approved."""
    profile = await _other_member(profile_id, current_user, uow)
    if current_user.role == UserRole.MEMBER:
        await assert_approved(uow, current_user)
        if profile.status in UNAPPROVED:
            raise HTTPException(status_code=404, detail="Profile not found.")
    return profile


@router.post("/blocks", response_model=BlockRead, status_code=status.HTTP_201_CREATED)
async def block_member(
    body: BlockCreate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> BlockRead:
    """Hide both members from each other. Blocking twice is harmless."""
    profile = await _visible_member(body.profile_id, current_user, uow)
    safety = uow.safety(Scope.centre(profile.tenant_id))
    try:
        async with uow.savepoint():
            block = await safety.add_block(current_user, profile.user)
    except NotUnique:
        block = await safety.find_block(current_user.id, profile.user_id)
    return BlockRead(
        profile_id=profile.id,
        full_name=profile.user.full_name,
        created_at=block.created_at,
    )


@router.get("/blocks", response_model=list[BlockRead])
async def list_blocks(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[BlockRead]:
    if not current_user.tenant_id:
        return []
    safety = uow.safety(Scope.centre(current_user.tenant_id))
    return [
        BlockRead(
            profile_id=profile.id,
            full_name=profile.user.full_name,
            created_at=block.created_at,
        )
        for block, profile in await safety.list_blocks(current_user.id)
    ]


@router.delete("/blocks/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unblock_member(
    profile_id: uuid.UUID,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    profile = await _other_member(profile_id, current_user, uow)
    await uow.safety(Scope.centre(profile.tenant_id)).remove_block(
        current_user.id, profile.user_id
    )


@router.post(
    "/reports", response_model=ReportCreated, status_code=status.HTTP_201_CREATED
)
async def report_member(
    body: ReportCreate,
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ReportCreated:
    profile = await _visible_member(body.profile_id, current_user, uow)
    report = await uow.safety(Scope.centre(profile.tenant_id)).add_report(
        tenant_id=profile.tenant_id,
        reporter_user_id=current_user.id,
        reported_user_id=profile.user_id,
        reason=body.reason,
        details=body.details,
        status="open",
    )
    await alert_staff(background, uow, REPORT_RECEIVED, profile.tenant_id)
    return ReportCreated.model_validate(report)


def _handled_by(staff: User) -> Scope | None:
    """The platform admin handles every centre's reports."""
    if staff.role == UserRole.SUPER_ADMIN:
        return Scope.all_centres()
    return Scope.centre(staff.tenant_id) if staff.tenant_id else None


async def _with_names(
    uow: UnitOfWork, scope: Scope, reports: list[MemberReport]
) -> list[ReportRead]:
    ids = {i for r in reports for i in (r.reporter_user_id, r.reported_user_id) if i}
    names = await uow.accounts(scope).get_names(ids)
    profiles = await uow.profiles(scope).ids_by_account(
        {r.reported_user_id for r in reports if r.reported_user_id}
    )
    return [
        ReportRead.model_validate(r).model_copy(
            update={
                "reporter_name": names.get(r.reporter_user_id),
                "reported_name": names.get(r.reported_user_id),
                "reported_profile_id": profiles.get(r.reported_user_id),
            }
        )
        for r in reports
    ]


@router.get("/reports", response_model=ReportList)
async def list_reports(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
    status_filter: Literal["open", "resolved", "dismissed"] | None = Query(
        None, alias="status"
    ),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> ReportList:
    scope = _handled_by(current_user)
    if scope is None:
        return ReportList(items=[], total=0, page=page, size=size)
    created_before = None
    if scope.everything:
        status_filter = "open"
        created_before = datetime.now(tz=UTC) - ESCALATE_AFTER
    reports, total = await uow.safety(scope).page_reports(
        page=page, page_size=size, status=status_filter, created_before=created_before
    )
    items = await _with_names(uow, scope, reports)
    return ReportList(items=items, total=total, page=page, size=size)


@router.patch("/reports/{report_id}", response_model=ReportRead)
async def resolve_report(
    report_id: uuid.UUID,
    body: ReportResolve,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> ReportRead:
    scope = _handled_by(current_user)
    safety = uow.safety(scope) if scope else None
    report = await safety.get_report(report_id) if safety else None
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    report = await safety.update_report(
        report,
        status=body.status,
        resolution_note=body.note,
        resolved_by_id=current_user.id,
        resolved_at=datetime.now(tz=UTC),
    )
    return (await _with_names(uow, scope, [report]))[0]
