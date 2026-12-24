"""stores/zoho/accounts.py – Accounts in Data Store. See AccountStore."""

from typing import Any

from app.models.user import User
from app.stores.base import Scope
from app.stores.zoho.client import CatalystClient
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoAccountStore:
    def __init__(self, client: CatalystClient, scope: Scope, undo: UndoLog) -> None:
        self._scope = scope
        self._accounts = ZohoTable(client, User, undo)

    async def create(self, **fields: Any) -> User:
        self._scope.require(fields.get("tenant_id"))
        return await self._accounts.insert(fields)
