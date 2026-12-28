"""stores/postgres/activity.py – The log of changes in SQL. See ActivityStore."""

import uuid
from collections.abc import Collection
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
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
        wanted = [AuditLog.action.in_(actions), AuditLog.created_at >= since]
        if centre_id:
            wanted.append(AuditLog.tenant_id == centre_id)
        total = await self._session.scalar(
            select(func.count()).select_from(AuditLog).where(*wanted)
        )
        found = await self._session.scalars(
            select(AuditLog)
            .where(*wanted)
            .order_by(AuditLog.created_at.desc(), AuditLog.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(found), total or 0
