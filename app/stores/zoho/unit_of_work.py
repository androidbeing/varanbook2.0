"""stores/zoho/unit_of_work.py – All stores on one Catalyst connection."""

from collections.abc import AsyncGenerator
from contextlib import AbstractAsyncContextManager, asynccontextmanager

from app.stores.base import Scope
from app.stores.zoho.accounts import ZohoAccountStore
from app.stores.zoho.activity import ZohoActivityStore
from app.stores.zoho.announcements import ZohoAnnouncementStore
from app.stores.zoho.centres import ZohoCentreStore
from app.stores.zoho.client import Catalyst, RememberedReads
from app.stores.zoho.interests import ZohoInterestStore
from app.stores.zoho.payments import ZohoPaymentStore
from app.stores.zoho.plans import ZohoPlanStore
from app.stores.zoho.profiles import ZohoProfileStore
from app.stores.zoho.safety import ZohoDeviceStore, ZohoSafetyStore
from app.stores.zoho.saved import ZohoSavedStore
from app.stores.zoho.staff_notes import ZohoStaffNoteStore
from app.stores.zoho.table import UndoLog


class ZohoUnitOfWork:
    """Open it with `zoho_unit_of_work`, which takes the changes back on failure."""

    def __init__(self, client: Catalyst) -> None:
        self._client = RememberedReads(client)
        self._undo = UndoLog()

    def centres(self, scope: Scope) -> ZohoCentreStore:
        return ZohoCentreStore(self._client, scope, self._undo)

    def accounts(self, scope: Scope) -> ZohoAccountStore:
        return ZohoAccountStore(self._client, scope, self._undo)

    def profiles(self, scope: Scope) -> ZohoProfileStore:
        return ZohoProfileStore(self._client, scope, self._undo)

    def interests(self, scope: Scope) -> ZohoInterestStore:
        return ZohoInterestStore(self._client, scope, self._undo)

    def plans(self, scope: Scope) -> ZohoPlanStore:
        return ZohoPlanStore(self._client, scope, self._undo)

    def payments(self, scope: Scope) -> ZohoPaymentStore:
        return ZohoPaymentStore(self._client, scope, self._undo)

    def safety(self, scope: Scope) -> ZohoSafetyStore:
        return ZohoSafetyStore(self._client, scope, self._undo)

    def devices(self, scope: Scope) -> ZohoDeviceStore:
        return ZohoDeviceStore(self._client, scope, self._undo)

    def announcements(self, scope: Scope) -> ZohoAnnouncementStore:
        return ZohoAnnouncementStore(self._client, scope, self._undo)

    def staff_notes(self, scope: Scope) -> ZohoStaffNoteStore:
        return ZohoStaffNoteStore(self._client, scope, self._undo)

    def saved(self, scope: Scope) -> ZohoSavedStore:
        return ZohoSavedStore(self._client, scope, self._undo)

    def activity(self, scope: Scope) -> ZohoActivityStore:
        return ZohoActivityStore(self._client, scope, self._undo)

    def savepoint(self) -> AbstractAsyncContextManager[None]:
        return self._undo.savepoint()


@asynccontextmanager
async def zoho_unit_of_work(
    client: Catalyst,
) -> AsyncGenerator[ZohoUnitOfWork, None]:
    uow = ZohoUnitOfWork(client)
    try:
        yield uow
    except BaseException:
        await uow._undo.run()
        raise
