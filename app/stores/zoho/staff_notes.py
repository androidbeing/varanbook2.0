"""stores/zoho/staff_notes.py – See StaffNoteStore."""

import uuid

from app.models.profile import Profile
from app.models.staff_note import StaffNote
from app.stores.base import Scope
from app.stores.zoho.client import Catalyst
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoStaffNoteStore:
    def __init__(self, client: Catalyst, scope: Scope, undo: UndoLog) -> None:
        self._mine = {"tenant_id": scope.one_centre()}
        self._scope = scope
        self._notes = ZohoTable(client, StaffNote, undo)

    async def add(
        self, profile: Profile, *, author_id: uuid.UUID, body: str
    ) -> StaffNote:
        self._scope.require(profile.tenant_id)
        return await self._notes.insert(
            {
                **self._mine,
                "profile_id": profile.id,
                "author_id": author_id,
                "body": body,
            }
        )

    async def get(self, note_id: uuid.UUID) -> StaffNote | None:
        return await self._notes.find(id=note_id, **self._mine)

    async def list_about(self, profile: Profile) -> list[StaffNote]:
        found = await self._notes.select_all({"profile_id": profile.id, **self._mine})
        return found[::-1]

    async def delete(self, note: StaffNote) -> None:
        self._scope.require(note.tenant_id)
        await self._notes.delete_all([note])
