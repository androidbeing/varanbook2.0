"""stores/zoho/saved.py – See SavedStore."""

import uuid

from app.models.profile import Profile
from app.models.saved_profile import SavedProfile
from app.stores.base import Scope
from app.stores.zoho.client import Catalyst
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoSavedStore:
    def __init__(self, client: Catalyst, scope: Scope, undo: UndoLog) -> None:
        self._mine = {"tenant_id": scope.one_centre()}
        self._scope = scope
        self._saved = ZohoTable(client, SavedProfile, undo)

    async def add(self, owner: Profile, other: Profile) -> SavedProfile:
        self._scope.require(owner.tenant_id)
        self._scope.require(other.tenant_id)
        return await self._saved.insert(
            {**self._mine, "profile_id": owner.id, "saved_profile_id": other.id}
        )

    async def list_of(self, owner: Profile) -> list[SavedProfile]:
        found = await self._saved.select_all({"profile_id": owner.id, **self._mine})
        return found[::-1]

    async def remove(self, owner: Profile, other_id: uuid.UUID) -> None:
        self._scope.require(owner.tenant_id)
        await self._saved.delete_all(
            await self._saved.select(
                {"profile_id": owner.id, "saved_profile_id": other_id, **self._mine}
            )
        )
