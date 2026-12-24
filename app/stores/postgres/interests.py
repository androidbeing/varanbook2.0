"""stores/postgres/interests.py – Interests in SQL. See InterestStore."""

import uuid
from collections.abc import Collection

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.shortlist import Shortlist, ShortlistStatus
from app.stores.base import Scope


class PostgresInterestStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._scope = scope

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
