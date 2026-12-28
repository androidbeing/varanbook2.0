"""stores/postgres/unit_of_work.py – All stores on one database session."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

from app.stores.base import Scope
from app.stores.postgres.accounts import PostgresAccountStore
from app.stores.postgres.activity import PostgresActivityStore
from app.stores.postgres.announcements import PostgresAnnouncementStore
from app.stores.postgres.centres import PostgresCentreStore
from app.stores.postgres.interests import PostgresInterestStore
from app.stores.postgres.payments import PostgresPaymentStore
from app.stores.postgres.plans import PostgresPlanStore
from app.stores.postgres.profiles import PostgresProfileStore
from app.stores.postgres.safety import PostgresDeviceStore, PostgresSafetyStore
from app.stores.postgres.saved import PostgresSavedStore
from app.stores.postgres.staff_notes import PostgresStaffNoteStore


class PostgresUnitOfWork:
    """Whoever opened the session commits it or rolls it back."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def centres(self, scope: Scope) -> PostgresCentreStore:
        return PostgresCentreStore(self._session, scope)

    def accounts(self, scope: Scope) -> PostgresAccountStore:
        return PostgresAccountStore(self._session, scope)

    def profiles(self, scope: Scope) -> PostgresProfileStore:
        return PostgresProfileStore(self._session, scope)

    def interests(self, scope: Scope) -> PostgresInterestStore:
        return PostgresInterestStore(self._session, scope)

    def plans(self, scope: Scope) -> PostgresPlanStore:
        return PostgresPlanStore(self._session, scope)

    def payments(self, scope: Scope) -> PostgresPaymentStore:
        return PostgresPaymentStore(self._session, scope)

    def safety(self, scope: Scope) -> PostgresSafetyStore:
        return PostgresSafetyStore(self._session, scope)

    def devices(self, scope: Scope) -> PostgresDeviceStore:
        return PostgresDeviceStore(self._session, scope)

    def announcements(self, scope: Scope) -> PostgresAnnouncementStore:
        return PostgresAnnouncementStore(self._session, scope)

    def staff_notes(self, scope: Scope) -> PostgresStaffNoteStore:
        return PostgresStaffNoteStore(self._session, scope)

    def saved(self, scope: Scope) -> PostgresSavedStore:
        return PostgresSavedStore(self._session, scope)

    def activity(self, scope: Scope) -> PostgresActivityStore:
        return PostgresActivityStore(self._session, scope)

    @asynccontextmanager
    async def savepoint(self) -> AsyncGenerator[None, None]:
        async with self._session.begin_nested():
            yield
