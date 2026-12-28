"""stores/postgres/staff_notes.py – See StaffNoteStore."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import Profile
from app.models.staff_note import StaffNote
from app.stores.base import Scope


class PostgresStaffNoteStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._centre_id = scope.one_centre()
        self._scope = scope

    async def add(
        self, profile: Profile, *, author_id: uuid.UUID, body: str
    ) -> StaffNote:
        self._scope.require(profile.tenant_id)
        note = StaffNote(
            tenant_id=self._centre_id,
            profile_id=profile.id,
            author_id=author_id,
            body=body,
        )
        self._session.add(note)
        await self._session.flush()
        await self._session.refresh(note)
        return note

    async def get(self, note_id: uuid.UUID) -> StaffNote | None:
        return await self._session.scalar(
            select(StaffNote).where(
                StaffNote.id == note_id, StaffNote.tenant_id == self._centre_id
            )
        )

    async def list_about(self, profile: Profile) -> list[StaffNote]:
        found = await self._session.scalars(
            select(StaffNote)
            .where(
                StaffNote.profile_id == profile.id,
                StaffNote.tenant_id == self._centre_id,
            )
            .order_by(StaffNote.created_at.desc())
        )
        return list(found)

    async def delete(self, note: StaffNote) -> None:
        self._scope.require(note.tenant_id)
        await self._session.delete(note)
        await self._session.flush()
