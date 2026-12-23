"""
routers/safety.py – Block and report between members.

Reports go to the member's centre. The platform admin sees the ones a centre
has left open for more than ESCALATE_AFTER.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_admin
from app.database import get_db
from app.models.profile import Profile
from app.models.safety import MemberBlock, MemberReport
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

router = APIRouter(prefix="/safety", tags=["Member Safety"])

ESCALATE_AFTER = timedelta(hours=48)


async def _other_member(
    profile_id: uuid.UUID, current_user: User, db: AsyncSession
) -> Profile:
    profile = await db.get(Profile, profile_id)
    if not profile or profile.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=404, detail="Profile not found.")
    if profile.user_id == current_user.id:
        raise HTTPException(status_code=400, detail="This is your own profile.")
    return profile


@router.post("/blocks", response_model=BlockRead, status_code=status.HTTP_201_CREATED)
async def block_member(
    body: BlockCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> BlockRead:
    """Hide both members from each other. Blocking twice is harmless."""
    profile = await _other_member(body.profile_id, current_user, db)
    key = MemberBlock.key_for(current_user.id, profile.user_id)
    block = await db.scalar(select(MemberBlock).where(MemberBlock.pair_key == key))
    if block is None:
        block = MemberBlock(
            tenant_id=profile.tenant_id,
            blocker_user_id=current_user.id,
            blocked_user_id=profile.user_id,
            pair_key=key,
        )
        db.add(block)
        await db.flush()
        await db.refresh(block)
    blocked = await db.get(User, profile.user_id)
    return BlockRead(
        profile_id=profile.id, full_name=blocked.full_name, created_at=block.created_at
    )


@router.get("/blocks", response_model=list[BlockRead])
async def list_blocks(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[BlockRead]:
    rows = await db.execute(
        select(Profile.id, User.full_name, MemberBlock.created_at)
        .join(User, User.id == MemberBlock.blocked_user_id)
        .join(Profile, Profile.user_id == User.id)
        .where(
            MemberBlock.blocker_user_id == current_user.id,
            User.deletion_requested_at.is_(None),
        )
        .order_by(MemberBlock.created_at.desc())
    )
    return [BlockRead(profile_id=p, full_name=n, created_at=c) for p, n, c in rows]


@router.delete("/blocks/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unblock_member(
    profile_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    profile = await _other_member(profile_id, current_user, db)
    await db.execute(
        delete(MemberBlock).where(
            MemberBlock.pair_key
            == MemberBlock.key_for(current_user.id, profile.user_id)
        )
    )


@router.post(
    "/reports", response_model=ReportCreated, status_code=status.HTTP_201_CREATED
)
async def report_member(
    body: ReportCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ReportCreated:
    profile = await _other_member(body.profile_id, current_user, db)
    report = MemberReport(
        tenant_id=profile.tenant_id,
        reporter_user_id=current_user.id,
        reported_user_id=profile.user_id,
        reason=body.reason,
        details=body.details,
        status="open",
    )
    db.add(report)
    await db.flush()
    return ReportCreated.model_validate(report)


async def _with_names(
    db: AsyncSession, reports: list[MemberReport]
) -> list[ReportRead]:
    ids = {i for r in reports for i in (r.reporter_user_id, r.reported_user_id) if i}
    rows = await db.execute(select(User.id, User.full_name).where(User.id.in_(ids)))
    names = {user_id: name for user_id, name in rows}
    return [
        ReportRead.model_validate(r).model_copy(
            update={
                "reporter_name": names.get(r.reporter_user_id),
                "reported_name": names.get(r.reported_user_id),
            }
        )
        for r in reports
    ]


@router.get("/reports", response_model=ReportList)
async def list_reports(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
    status_filter: Literal["open", "resolved", "dismissed"] | None = Query(
        None, alias="status"
    ),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> ReportList:
    query = select(MemberReport)
    if current_user.role == UserRole.SUPER_ADMIN:
        query = query.where(
            MemberReport.status == "open",
            MemberReport.created_at <= datetime.now(tz=UTC) - ESCALATE_AFTER,
        )
    else:
        query = query.where(MemberReport.tenant_id == current_user.tenant_id)
        if status_filter:
            query = query.where(MemberReport.status == status_filter)
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = await db.execute(
        query.order_by(MemberReport.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
    )
    items = await _with_names(db, list(rows.scalars()))
    return ReportList(items=items, total=total, page=page, size=size)


@router.patch("/reports/{report_id}", response_model=ReportRead)
async def resolve_report(
    report_id: uuid.UUID,
    body: ReportResolve,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> ReportRead:
    report = await db.get(MemberReport, report_id)
    if not report or (
        current_user.role != UserRole.SUPER_ADMIN
        and report.tenant_id != current_user.tenant_id
    ):
        raise HTTPException(status_code=404, detail="Report not found.")
    report.status = body.status
    report.resolution_note = body.note
    report.resolved_by_id = current_user.id
    report.resolved_at = datetime.now(tz=UTC)
    await db.flush()
    return (await _with_names(db, [report]))[0]
