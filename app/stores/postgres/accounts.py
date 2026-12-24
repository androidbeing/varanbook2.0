"""stores/postgres/accounts.py – Accounts in SQL. See AccountStore."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.stores.base import Scope
from app.stores.postgres.common import flush_unique


class PostgresAccountStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._scope = scope

    async def create(self, **fields: Any) -> User:
        self._scope.require(fields.get("tenant_id"))
        account = User(**fields)
        self._session.add(account)
        await flush_unique(self._session)
        await self._session.refresh(account)
        return account
