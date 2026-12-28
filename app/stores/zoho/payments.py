"""stores/zoho/payments.py – See PaymentStore."""

import asyncio
import uuid
from typing import Any

from app.models.payment import PaymentClaim, PaymentStatus
from app.models.user import User
from app.stores.base import Scope
from app.stores.zoho.client import Catalyst
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoPaymentStore:
    def __init__(self, client: Catalyst, scope: Scope, undo: UndoLog) -> None:
        self._scope = scope
        self._mine = {} if scope.everything else {"tenant_id": scope.centre_id}
        self._claims = ZohoTable(client, PaymentClaim, undo)

    async def add(self, member: User, **fields: Any) -> PaymentClaim:
        self._scope.require(member.tenant_id)
        return await self._claims.insert(
            {"user_id": member.id, "tenant_id": member.tenant_id, **fields}
        )

    async def get(self, claim_id: uuid.UUID) -> PaymentClaim | None:
        return await self._claims.find(id=claim_id, **self._mine)

    async def list_of(self, account_id: uuid.UUID) -> list[PaymentClaim]:
        found = await self._claims.select_all({"user_id": account_id, **self._mine})
        return found[::-1]

    async def page_waiting(
        self, *, page: int, page_size: int
    ) -> tuple[list[PaymentClaim], int]:
        waiting = {
            "tenant_id": self._scope.one_centre(),
            "status": PaymentStatus.WAITING,
        }
        found, total = await asyncio.gather(
            self._claims.select(
                waiting, offset=(page - 1) * page_size, limit=page_size
            ),
            self._claims.count(waiting),
        )
        return found, total

    async def list_like(self, claim: PaymentClaim) -> list[PaymentClaim]:
        if not claim.reference or not self._scope.allows(claim.tenant_id):
            return []
        found = await self._claims.select_all(
            {"tenant_id": claim.tenant_id, "reference": claim.reference}
        )
        return [other for other in found if other.id != claim.id]

    async def is_proof(self, key: str) -> bool:
        return await self._claims.find(proof_key=key, **self._mine) is not None

    async def decide(self, claim: PaymentClaim, **changes: Any) -> PaymentClaim | None:
        self._scope.require(claim.tenant_id)
        # Data Store cannot check and change in one step. Reading again leaves
        # only the moment between the two calls.
        current = await self.get(claim.id)
        if current is None or current.status != PaymentStatus.WAITING:
            return None
        return await self._claims.update(current, changes)

    async def remove_all_of(self, account_id: uuid.UUID) -> None:
        await self._claims.delete_all(await self.list_of(account_id))
