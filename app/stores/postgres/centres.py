"""stores/postgres/centres.py – Centres in SQL. See CentreStore."""

import uuid
from collections.abc import Collection
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.stores.base import Scope
from app.stores.postgres.common import flush_unique


class PostgresCentreStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._scope = scope

    async def get(self, centre_id: uuid.UUID) -> Tenant | None:
        if not self._scope.allows(centre_id):
            return None
        return await self._session.get(Tenant, centre_id)

    async def find_active_by_slug(self, slug: str) -> Tenant | None:
        self._scope.require_all_centres()
        result = await self._session.execute(
            select(Tenant).where(Tenant.slug == slug, Tenant.is_active.is_(True))
        )
        return result.scalar_one_or_none()

    async def list_page(
        self, *, is_active: bool | None, page: int, page_size: int
    ) -> tuple[list[Tenant], int]:
        self._scope.require_all_centres()
        query = select(Tenant)
        if is_active is not None:
            query = query.where(Tenant.is_active == is_active)
        total = await self._session.execute(
            select(func.count()).select_from(query.subquery())
        )
        centres = await self._session.execute(
            query.order_by(Tenant.created_at, Tenant.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(centres.scalars()), total.scalar_one()

    async def count_active_members(
        self, centre_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, int]:
        allowed = [i for i in centre_ids if self._scope.allows(i)]
        if not allowed:
            return {}
        result = await self._session.execute(
            select(User.tenant_id, func.count())
            .where(
                User.tenant_id.in_(allowed),
                User.role == UserRole.MEMBER,
                User.is_active.is_(True),
            )
            .group_by(User.tenant_id)
        )
        return {centre_id: count for centre_id, count in result}

    async def create(self, **fields: Any) -> Tenant:
        self._scope.require_all_centres()
        centre = Tenant(**fields)
        self._session.add(centre)
        await flush_unique(self._session)
        await self._session.refresh(centre)
        return centre

    async def update(self, centre: Tenant, **changes: Any) -> Tenant:
        self._scope.require(centre.id)
        for field, value in changes.items():
            setattr(centre, field, value)
        await self._session.flush()
        await self._session.refresh(centre)
        return centre
