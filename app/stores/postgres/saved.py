"""stores/postgres/saved.py – See SavedStore."""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import Profile
from app.models.saved_profile import SavedProfile
from app.stores.base import Scope
from app.stores.postgres.common import flush_unique


class PostgresSavedStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._centre_id = scope.one_centre()
        self._scope = scope

    async def add(self, owner: Profile, other: Profile) -> SavedProfile:
        self._scope.require(owner.tenant_id)
        self._scope.require(other.tenant_id)
        saved = SavedProfile(
            tenant_id=self._centre_id, profile_id=owner.id, saved_profile_id=other.id
        )
        self._session.add(saved)
        await flush_unique(self._session)
        await self._session.refresh(saved)
        return saved

    async def list_of(self, owner: Profile) -> list[SavedProfile]:
        found = await self._session.scalars(
            select(SavedProfile)
            .where(
                SavedProfile.profile_id == owner.id,
                SavedProfile.tenant_id == self._centre_id,
            )
            .order_by(SavedProfile.created_at.desc())
        )
        return list(found)

    async def remove(self, owner: Profile, other_id: uuid.UUID) -> None:
        self._scope.require(owner.tenant_id)
        await self._session.execute(
            delete(SavedProfile).where(
                SavedProfile.profile_id == owner.id,
                SavedProfile.saved_profile_id == other_id,
            )
        )
