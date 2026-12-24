"""stores/zoho/interests.py – Interests in Data Store. See InterestStore."""

import asyncio
import uuid
from collections.abc import Collection

from app.models.shortlist import Shortlist, ShortlistStatus
from app.stores.base import Scope
from app.stores.zoho.client import CatalystClient
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoInterestStore:
    def __init__(self, client: CatalystClient, scope: Scope, undo: UndoLog) -> None:
        self._scope = scope
        self._interests = ZohoTable(client, Shortlist, undo)

    async def accepted_among(
        self, profile_id: uuid.UUID, others: Collection[uuid.UUID]
    ) -> set[uuid.UUID]:
        if not others:
            return set()
        wanted = {"status": ShortlistStatus.ACCEPTED}
        if not self._scope.everything:
            wanted["tenant_id"] = self._scope.centre_id
        sent, received = await asyncio.gather(
            self._interests.select_all(
                {**wanted, "from_profile_id": profile_id, "to_profile_id": others}
            ),
            self._interests.select_all(
                {**wanted, "to_profile_id": profile_id, "from_profile_id": others}
            ),
        )
        return {i.to_profile_id for i in sent} | {i.from_profile_id for i in received}
