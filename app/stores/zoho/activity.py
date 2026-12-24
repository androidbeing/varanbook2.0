"""stores/zoho/activity.py – The log of changes in Data Store. See ActivityStore."""

from typing import Any

from app.models.audit_log import AuditLog
from app.stores.base import Scope
from app.stores.zoho.client import CatalystClient
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoActivityStore:
    def __init__(self, client: CatalystClient, scope: Scope, undo: UndoLog) -> None:
        self._scope = scope
        self._activity = ZohoTable(client, AuditLog, undo)

    async def add(self, **fields: Any) -> None:
        self._scope.require(fields.get("tenant_id"))
        await self._activity.insert(fields)
