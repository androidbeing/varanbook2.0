"""stores/postgres/announcements.py – See AnnouncementStore."""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Announcement
from app.stores.base import Scope


class PostgresAnnouncementStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._centre_id = scope.one_centre()
        self._scope = scope

    async def add(self, **fields: Any) -> Announcement:
        announcement = Announcement(**fields, tenant_id=self._centre_id)
        self._session.add(announcement)
        await self._session.flush()
        await self._session.refresh(announcement)
        return announcement

    async def get(self, announcement_id: uuid.UUID) -> Announcement | None:
        return await self._session.scalar(
            select(Announcement).where(
                Announcement.id == announcement_id,
                Announcement.tenant_id == self._centre_id,
            )
        )

    async def list_page(
        self, *, page: int, page_size: int
    ) -> tuple[list[Announcement], int]:
        mine = Announcement.tenant_id == self._centre_id
        total = await self._session.scalar(
            select(func.count()).select_from(Announcement).where(mine)
        )
        found = await self._session.scalars(
            select(Announcement)
            .where(mine)
            .order_by(Announcement.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(found), total or 0

    async def delete(self, announcement: Announcement) -> None:
        self._scope.require(announcement.tenant_id)
        await self._session.delete(announcement)
        await self._session.flush()
