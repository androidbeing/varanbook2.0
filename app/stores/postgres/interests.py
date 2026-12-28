"""stores/postgres/interests.py – Interests in SQL. See InterestStore."""

import uuid
from collections.abc import Collection
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, Select, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.profile import Profile
from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.user import User
from app.stores.base import Scope
from app.stores.postgres.common import flush_unique
from app.stores.postgres.profiles import reachable_by


class PostgresInterestStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._scope = scope

    def _select(self, *conditions: ColumnElement[bool]) -> Select:
        query = select(Shortlist).where(*conditions)
        if not self._scope.everything:
            query = query.where(Shortlist.tenant_id == self._scope.centre_id)
        return query

    async def _page(
        self, query: Select, order: ColumnElement, page: int, page_size: int
    ) -> tuple[list, int]:
        total = await self._session.execute(
            select(func.count()).select_from(query.subquery())
        )
        rows = await self._session.scalars(
            query.order_by(order).offset((page - 1) * page_size).limit(page_size)
        )
        return list(rows), total.scalar_one()

    async def get(self, interest_id: uuid.UUID) -> Shortlist | None:
        return await self._session.scalar(self._select(Shortlist.id == interest_id))

    async def find(
        self, sender_id: uuid.UUID, recipient_id: uuid.UUID
    ) -> Shortlist | None:
        return await self._session.scalar(
            self._select(
                Shortlist.from_profile_id == sender_id,
                Shortlist.to_profile_id == recipient_id,
            )
        )

    async def count_sent_since(self, profile_id: uuid.UUID, moment: datetime) -> int:
        query = self._select(
            Shortlist.from_profile_id == profile_id, Shortlist.created_at >= moment
        )
        total = await self._session.execute(
            select(func.count()).select_from(query.subquery())
        )
        return total.scalar_one()

    async def list_plain(
        self,
        *,
        sender_id: uuid.UUID | None = None,
        recipient_id: uuid.UUID | None = None,
        offset: int,
        limit: int,
    ) -> list[Shortlist]:
        side = (
            Shortlist.from_profile_id == sender_id
            if sender_id
            else Shortlist.to_profile_id == recipient_id
        )
        rows = await self._session.scalars(
            self._select(side)
            .order_by(Shortlist.created_at)
            .offset(offset)
            .limit(limit)
        )
        return list(rows)

    async def page_sent(
        self,
        viewer: User,
        profile_id: uuid.UUID,
        *,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Shortlist], int]:
        query = (
            self._select(Shortlist.from_profile_id == profile_id, reachable_by(viewer))
            .join(Shortlist.to_profile)
            .options(joinedload(Shortlist.to_profile).joinedload(Profile.user))
        )
        if status:
            query = query.where(Shortlist.status == status)
        return await self._page(query, Shortlist.created_at.desc(), page, page_size)

    async def page_received(
        self,
        viewer: User,
        profile_id: uuid.UUID,
        *,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Shortlist], int]:
        query = (
            self._select(Shortlist.to_profile_id == profile_id, reachable_by(viewer))
            .join(Shortlist.from_profile)
            .options(joinedload(Shortlist.from_profile).joinedload(Profile.user))
        )
        if status:
            query = query.where(Shortlist.status == status)
        return await self._page(query, Shortlist.created_at.desc(), page, page_size)

    async def page_recipients(
        self, viewer: User, profile_id: uuid.UUID, *, page: int, page_size: int
    ) -> tuple[list[Profile], int]:
        sent = self._select(Shortlist.from_profile_id == profile_id)
        query = (
            select(Profile)
            .where(
                Profile.id.in_(sent.with_only_columns(Shortlist.to_profile_id)),
                reachable_by(viewer),
            )
            .options(joinedload(Profile.user))
        )
        return await self._page(query, Profile.created_at.desc(), page, page_size)

    async def page_pairs(
        self, *, status: str | None, page: int, page_size: int
    ) -> tuple[list[Shortlist], int]:
        self._scope.one_centre()
        query = self._select().options(
            joinedload(Shortlist.from_profile).joinedload(Profile.user),
            joinedload(Shortlist.to_profile).joinedload(Profile.user),
        )
        if status:
            query = query.where(Shortlist.status == status)
        return await self._page(query, Shortlist.created_at.desc(), page, page_size)

    async def page_stage(
        self, status: str, stage: str | None, *, page: int, page_size: int
    ) -> tuple[list[Shortlist], int]:
        self._scope.one_centre()
        query = self._select(
            Shortlist.status == status, Shortlist.stage == stage
        ).options(
            joinedload(Shortlist.from_profile).joinedload(Profile.user),
            joinedload(Shortlist.to_profile).joinedload(Profile.user),
        )
        return await self._page(query, Shortlist.created_at, page, page_size)

    async def create(self, **fields: Any) -> Shortlist:
        self._scope.require(fields.get("tenant_id"))
        interest = Shortlist(**fields)
        self._session.add(interest)
        await flush_unique(self._session)
        await self._session.refresh(interest)
        return interest

    async def update(self, interest: Shortlist, **changes: Any) -> Shortlist:
        self._scope.require(interest.tenant_id)
        for field, value in changes.items():
            setattr(interest, field, value)
        await self._session.flush()
        await self._session.refresh(interest)
        return interest

    async def delete(self, interest: Shortlist) -> None:
        self._scope.require(interest.tenant_id)
        await self._session.delete(interest)
        await self._session.flush()

    async def accepted_among(
        self, profile_id: uuid.UUID, others: Collection[uuid.UUID]
    ) -> set[uuid.UUID]:
        if not others:
            return set()
        query = select(Shortlist.from_profile_id, Shortlist.to_profile_id).where(
            Shortlist.status == ShortlistStatus.ACCEPTED,
            or_(
                and_(
                    Shortlist.from_profile_id == profile_id,
                    Shortlist.to_profile_id.in_(others),
                ),
                and_(
                    Shortlist.to_profile_id == profile_id,
                    Shortlist.from_profile_id.in_(others),
                ),
            ),
        )
        if not self._scope.everything:
            query = query.where(Shortlist.tenant_id == self._scope.centre_id)
        pairs = await self._session.execute(query)
        return {one for pair in pairs for one in pair if one != profile_id}
