"""stores/postgres/safety.py – Blocks, reports and devices in SQL. See SafetyStore."""

import uuid
from collections.abc import Collection
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.models.profile import Profile
from app.models.safety import MemberBlock, MemberReport, UserDevice
from app.models.user import User
from app.stores.base import Scope
from app.stores.postgres.common import flush_unique


class PostgresSafetyStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._scope = scope

    def _mine(self, statement: Any, model: type[MemberBlock | MemberReport]) -> Any:
        if self._scope.everything:
            return statement
        return statement.where(model.tenant_id == self._scope.centre_id)

    # ── Blocks ────────────────────────────────────────────────────────────────
    async def find_block(
        self, blocker_id: uuid.UUID, blocked_id: uuid.UUID
    ) -> MemberBlock | None:
        key = MemberBlock.key_for(blocker_id, blocked_id)
        return await self._session.scalar(
            self._mine(
                select(MemberBlock).where(MemberBlock.pair_key == key), MemberBlock
            )
        )

    async def add_block(self, blocker: User, blocked: User) -> MemberBlock:
        self._scope.require(blocker.tenant_id)
        block = MemberBlock(
            tenant_id=blocker.tenant_id,
            blocker_user_id=blocker.id,
            blocked_user_id=blocked.id,
            pair_key=MemberBlock.key_for(blocker.id, blocked.id),
        )
        self._session.add(block)
        await flush_unique(self._session)
        await self._session.refresh(block)
        return block

    async def remove_block(self, blocker_id: uuid.UUID, blocked_id: uuid.UUID) -> None:
        key = MemberBlock.key_for(blocker_id, blocked_id)
        await self._session.execute(
            self._mine(
                delete(MemberBlock).where(MemberBlock.pair_key == key), MemberBlock
            )
        )

    async def remove_blocks_with(self, account_id: uuid.UUID) -> None:
        await self._session.execute(
            self._mine(
                delete(MemberBlock).where(
                    or_(
                        MemberBlock.blocker_user_id == account_id,
                        MemberBlock.blocked_user_id == account_id,
                    )
                ),
                MemberBlock,
            )
        )

    async def list_blocks(
        self, blocker_id: uuid.UUID
    ) -> list[tuple[MemberBlock, Profile]]:
        rows = await self._session.execute(
            self._mine(
                select(MemberBlock, Profile)
                .join(Profile, Profile.user_id == MemberBlock.blocked_user_id)
                .join(Profile.user)
                .options(contains_eager(Profile.user))
                .where(
                    MemberBlock.blocker_user_id == blocker_id,
                    User.deletion_requested_at.is_(None),
                )
                .order_by(MemberBlock.created_at.desc()),
                MemberBlock,
            )
        )
        return [(block, profile) for block, profile in rows]

    # ── Reports ───────────────────────────────────────────────────────────────
    async def add_report(self, **fields: Any) -> MemberReport:
        self._scope.require(fields.get("tenant_id"))
        report = MemberReport(**fields)
        self._session.add(report)
        await self._session.flush()
        await self._session.refresh(report)
        return report

    async def get_report(self, report_id: uuid.UUID) -> MemberReport | None:
        return await self._session.scalar(
            self._mine(
                select(MemberReport).where(MemberReport.id == report_id), MemberReport
            )
        )

    async def page_reports(
        self,
        *,
        page: int,
        page_size: int,
        status: str | None = None,
        created_before: datetime | None = None,
        oldest_first: bool = False,
    ) -> tuple[list[MemberReport], int]:
        query = self._mine(select(MemberReport), MemberReport)
        if status:
            query = query.where(MemberReport.status == status)
        if created_before:
            query = query.where(MemberReport.created_at < created_before)
        total = await self._session.execute(
            select(func.count()).select_from(query.subquery())
        )
        created = MemberReport.created_at
        rows = await self._session.scalars(
            query.order_by(created if oldest_first else created.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(rows), total.scalar_one()

    async def update_report(self, report: MemberReport, **changes: Any) -> MemberReport:
        self._scope.require(report.tenant_id)
        for field, value in changes.items():
            setattr(report, field, value)
        await self._session.flush()
        await self._session.refresh(report)
        return report


class PostgresDeviceStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        scope.require_all_centres()
        self._session = session

    async def register(
        self, account_id: uuid.UUID, token: str, **details: Any
    ) -> UserDevice:
        device = await self._session.scalar(
            select(UserDevice).where(UserDevice.token == token)
        )
        if device is None:
            device = UserDevice(token=token)
            self._session.add(device)
        for field, value in {**details, "user_id": account_id}.items():
            setattr(device, field, value)
        await flush_unique(self._session)
        await self._session.execute(
            update(User).where(User.fcm_token == token).values(fcm_token=None)
        )
        await self._session.refresh(device)
        return device

    async def forget(self, account_id: uuid.UUID, token: str) -> None:
        await self._session.execute(
            delete(UserDevice).where(
                UserDevice.token == token, UserDevice.user_id == account_id
            )
        )
        await self._session.execute(
            update(User)
            .where(User.id == account_id, User.fcm_token == token)
            .values(fcm_token=None)
        )

    async def forget_all(self, account_id: uuid.UUID) -> None:
        await self._session.execute(
            delete(UserDevice).where(UserDevice.user_id == account_id)
        )
        await self._session.execute(
            update(User).where(User.id == account_id).values(fcm_token=None)
        )

    async def list_for(self, account_ids: Collection[uuid.UUID]) -> list[UserDevice]:
        return list(
            await self._session.scalars(
                select(UserDevice).where(UserDevice.user_id.in_(account_ids))
            )
        )
