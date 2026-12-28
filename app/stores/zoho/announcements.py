"""stores/zoho/announcements.py – See AnnouncementStore."""

import asyncio
import uuid
from typing import Any

from app.models.notification import Announcement
from app.stores.base import Scope
from app.stores.zoho.client import Catalyst
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoAnnouncementStore:
    def __init__(self, client: Catalyst, scope: Scope, undo: UndoLog) -> None:
        self._mine = {"tenant_id": scope.one_centre()}
        self._scope = scope
        self._announcements = ZohoTable(client, Announcement, undo)

    async def add(self, **fields: Any) -> Announcement:
        return await self._announcements.insert({**fields, **self._mine})

    async def get(self, announcement_id: uuid.UUID) -> Announcement | None:
        return await self._announcements.find(id=announcement_id, **self._mine)

    async def list_page(
        self, *, page: int, page_size: int
    ) -> tuple[list[Announcement], int]:
        found, total = await asyncio.gather(
            self._announcements.select(
                self._mine,
                newest_first=True,
                offset=(page - 1) * page_size,
                limit=page_size,
            ),
            self._announcements.count(self._mine),
        )
        return found, total

    async def delete(self, announcement: Announcement) -> None:
        self._scope.require(announcement.tenant_id)
        await self._announcements.delete_all([announcement])
