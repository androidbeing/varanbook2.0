"""stores/postgres/activity.py – The log of changes in SQL. See ActivityStore."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.stores.base import Scope


class PostgresActivityStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._scope = scope

    async def add(self, **fields: Any) -> None:
        self._scope.require(fields.get("tenant_id"))
        self._session.add(AuditLog(**fields))
        await self._session.flush()
