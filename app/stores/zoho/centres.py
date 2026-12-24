"""stores/zoho/centres.py – Centres in Data Store. See CentreStore."""

import uuid
from collections.abc import Collection
from typing import Any

from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.stores.base import Scope
from app.stores.zoho.client import CatalystClient
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoCentreStore:
    def __init__(self, client: CatalystClient, scope: Scope, undo: UndoLog) -> None:
        self._scope = scope
        self._centres = ZohoTable(client, Tenant, undo)
        self._accounts = ZohoTable(client, User, undo)

    async def get(self, centre_id: uuid.UUID) -> Tenant | None:
        if not self._scope.allows(centre_id):
            return None
        return await self._centres.find(id=centre_id)

    async def find_active_by_slug(self, slug: str) -> Tenant | None:
        self._scope.require_all_centres()
        return await self._centres.find(slug=slug, is_active=True)

    async def list_page(
        self, *, is_active: bool | None, page: int, page_size: int
    ) -> tuple[list[Tenant], int]:
        self._scope.require_all_centres()
        wanted = {} if is_active is None else {"is_active": is_active}
        centres = await self._centres.select(
            wanted, offset=(page - 1) * page_size, limit=page_size
        )
        return centres, await self._centres.count(wanted)

    async def count_active_members(
        self, centre_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, int]:
        allowed = [i for i in centre_ids if self._scope.allows(i)]
        if not allowed:
            return {}
        return await self._accounts.count_by(
            "tenant_id",
            {"tenant_id": allowed, "role": UserRole.MEMBER, "is_active": True},
        )

    async def create(self, **fields: Any) -> Tenant:
        self._scope.require_all_centres()
        return await self._centres.insert(fields)

    async def update(self, centre: Tenant, **changes: Any) -> Tenant:
        self._scope.require(centre.id)
        return await self._centres.update(centre, changes)
