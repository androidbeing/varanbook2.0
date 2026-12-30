"""stores/zoho/activity.py – The log of changes in Data Store. See ActivityStore."""

import uuid
from collections.abc import Collection
from datetime import datetime
from typing import Any

from app.models.audit_log import AuditLog
from app.stores.base import Scope
from app.stores.zoho.client import Catalyst
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoActivityStore:
    def __init__(self, client: Catalyst, scope: Scope, undo: UndoLog) -> None:
        self._scope = scope
        self._activity = ZohoTable(client, AuditLog, undo)

    async def add(self, **fields: Any) -> None:
        self._scope.require(fields.get("tenant_id"))
        await self._activity.insert(fields)

    async def page(
        self,
        actions: Collection[str],
        *,
        since: datetime,
        page: int,
        page_size: int,
        centre_id: uuid.UUID | None = None,
    ) -> tuple[list[AuditLog], int]:
        self._scope.require_all_centres()
        wanted: dict[str, Any] = {"action": list(actions)}
        if centre_id:
            wanted["tenant_id"] = centre_id
        found = await self._activity.select(
            wanted,
            at_least={"created_at": since},
            newest_first=True,
            offset=(page - 1) * page_size,
            limit=page_size,
        )
        total = await self._activity.count(wanted, at_least={"created_at": since})
        return found, total
