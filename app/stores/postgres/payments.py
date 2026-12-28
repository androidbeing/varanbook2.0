"""stores/postgres/payments.py – See PaymentStore."""

import uuid
from typing import Any

from sqlalchemy import ColumnElement, Select, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.payment import PaymentClaim, PaymentStatus
from app.models.user import User
from app.stores.base import Scope
from app.stores.postgres.common import flush_unique


class PostgresPaymentStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._scope = scope

    def _select(self, *conditions: ColumnElement[bool]) -> Select:
        query = select(PaymentClaim).where(*conditions)
        if not self._scope.everything:
            query = query.where(PaymentClaim.tenant_id == self._scope.centre_id)
        return query

    async def add(self, member: User, **fields: Any) -> PaymentClaim:
        self._scope.require(member.tenant_id)
        claim = PaymentClaim(user_id=member.id, tenant_id=member.tenant_id, **fields)
        self._session.add(claim)
        await flush_unique(self._session)
        await self._session.refresh(claim)
        return claim

    async def get(self, claim_id: uuid.UUID) -> PaymentClaim | None:
        return await self._session.scalar(self._select(PaymentClaim.id == claim_id))

    async def list_of(self, account_id: uuid.UUID) -> list[PaymentClaim]:
        found = await self._session.scalars(
            self._select(PaymentClaim.user_id == account_id).order_by(
                PaymentClaim.created_at.desc()
            )
        )
        return list(found)

    async def page_waiting(
        self, *, page: int, page_size: int
    ) -> tuple[list[PaymentClaim], int]:
        waiting = self._select(
            PaymentClaim.tenant_id == self._scope.one_centre(),
            PaymentClaim.status == PaymentStatus.WAITING,
        )
        total = await self._session.scalar(
            select(func.count()).select_from(waiting.subquery())
        )
        found = await self._session.scalars(
            waiting.order_by(PaymentClaim.created_at)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(found), total or 0

    async def list_like(self, claim: PaymentClaim) -> list[PaymentClaim]:
        if not claim.reference:
            return []
        found = await self._session.scalars(
            self._select(
                PaymentClaim.tenant_id == claim.tenant_id,
                PaymentClaim.reference == claim.reference,
                PaymentClaim.id != claim.id,
            ).order_by(PaymentClaim.created_at)
        )
        return list(found)

    async def is_proof(self, key: str) -> bool:
        found = await self._session.scalar(
            self._select(PaymentClaim.proof_key == key).limit(1)
        )
        return found is not None

    async def decide(self, claim: PaymentClaim, **changes: Any) -> PaymentClaim | None:
        self._scope.require(claim.tenant_id)
        # One statement, so of two servers only one finds it waiting.
        changed = await self._session.execute(
            update(PaymentClaim)
            .where(
                PaymentClaim.id == claim.id,
                PaymentClaim.status == PaymentStatus.WAITING,
            )
            .values(**changes)
            .execution_options(synchronize_session=False)
        )
        if not changed.rowcount:
            return None
        await self._session.refresh(claim)
        return claim

    async def remove_all_of(self, account_id: uuid.UUID) -> None:
        for claim in await self.list_of(account_id):
            await self._session.delete(claim)
        await self._session.flush()
