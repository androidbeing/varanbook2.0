"""stores/zoho/safety.py – Blocks, reports and devices in Data Store. See SafetyStore."""

import asyncio
import uuid
from collections.abc import Collection
from datetime import datetime
from typing import Any

from app.models.profile import Profile
from app.models.safety import MemberBlock, MemberReport, UserDevice
from app.models.user import User
from app.stores.base import Scope
from app.stores.zoho.client import Catalyst
from app.stores.zoho.profiles import ZohoProfileStore
from app.stores.zoho.schema import KEYS
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoSafetyStore:
    def __init__(self, client: Catalyst, scope: Scope, undo: UndoLog) -> None:
        self._scope = scope
        self._blocks = ZohoTable(client, MemberBlock, undo)
        self._reports = ZohoTable(client, MemberReport, undo)
        self._profiles = ZohoProfileStore(client, scope, undo)

    def _match(self, **equals: Any) -> dict[str, Any]:
        if self._scope.everything:
            return equals
        return {**equals, "tenant_id": self._scope.centre_id}

    # ── Blocks ────────────────────────────────────────────────────────────────
    async def find_block(
        self, blocker_id: uuid.UUID, blocked_id: uuid.UUID
    ) -> MemberBlock | None:
        key = MemberBlock.key_for(blocker_id, blocked_id)
        return await self._blocks.find(**self._match(pair_key=key))

    async def add_block(self, blocker: User, blocked: User) -> MemberBlock:
        self._scope.require(blocker.tenant_id)
        return await self._blocks.insert(
            {
                "tenant_id": blocker.tenant_id,
                "blocker_user_id": blocker.id,
                "blocked_user_id": blocked.id,
                "pair_key": MemberBlock.key_for(blocker.id, blocked.id),
            }
        )

    async def remove_block(self, blocker_id: uuid.UUID, blocked_id: uuid.UUID) -> None:
        if block := await self.find_block(blocker_id, blocked_id):
            await self._blocks.delete_all([block])

    async def remove_blocks_with(self, account_id: uuid.UUID) -> None:
        by_them, of_them = await asyncio.gather(
            self._blocks.select_all(self._match(blocker_user_id=account_id)),
            self._blocks.select_all(self._match(blocked_user_id=account_id)),
        )
        await self._blocks.delete_all([*by_them, *of_them])

    async def list_blocks(
        self, blocker_id: uuid.UUID
    ) -> list[tuple[MemberBlock, Profile]]:
        blocks = await self._blocks.select_all(self._match(blocker_user_id=blocker_id))
        profiles = await self._profiles.load_by_account(
            [block.blocked_user_id for block in blocks]
        )
        return [
            (block, profile)
            for block in reversed(blocks)
            if (profile := profiles.get(block.blocked_user_id))
            and profile.user.deletion_requested_at is None
        ]

    # ── Reports ───────────────────────────────────────────────────────────────
    async def add_report(self, **fields: Any) -> MemberReport:
        self._scope.require(fields.get("tenant_id"))
        return await self._reports.insert(fields)

    async def get_report(self, report_id: uuid.UUID) -> MemberReport | None:
        return await self._reports.find(**self._match(id=report_id))

    async def page_reports(
        self,
        *,
        page: int,
        page_size: int,
        status: str | None = None,
        created_before: datetime | None = None,
        oldest_first: bool = False,
    ) -> tuple[list[MemberReport], int]:
        wanted = self._match(status=status) if status else self._match()
        before = {"created_at": created_before} if created_before else None
        reports, total = await asyncio.gather(
            self._reports.select(
                wanted,
                before=before,
                newest_first=not oldest_first,
                offset=(page - 1) * page_size,
                limit=page_size,
            ),
            self._reports.count(wanted, before=before),
        )
        return reports, total

    async def update_report(self, report: MemberReport, **changes: Any) -> MemberReport:
        self._scope.require(report.tenant_id)
        return await self._reports.update(report, changes)


class ZohoDeviceStore:
    def __init__(self, client: Catalyst, scope: Scope, undo: UndoLog) -> None:
        scope.require_all_centres()
        self._devices = ZohoTable(client, UserDevice, undo)
        self._accounts = ZohoTable(client, User, undo)

    async def _find(self, token: str) -> UserDevice | None:
        # The token itself is too long to be unique in Data Store.
        return await self._devices.find(
            token_key=KEYS["user_devices"].value({"token": token})
        )

    async def register(
        self, account_id: uuid.UUID, token: str, **details: Any
    ) -> UserDevice:
        fields = {**details, "user_id": account_id}
        if device := await self._find(token):
            device = await self._devices.update(device, fields)
        else:
            device = await self._devices.insert({**fields, "token": token})
        await self._accounts.update_all({"fcm_token": token}, {"fcm_token": None})
        return device

    async def forget(self, account_id: uuid.UUID, token: str) -> None:
        device = await self._find(token)
        if device and device.user_id == account_id:
            await self._devices.delete_all([device])
        await self._accounts.update_all(
            {"id": account_id, "fcm_token": token}, {"fcm_token": None}
        )

    async def forget_all(self, account_id: uuid.UUID) -> None:
        await self._devices.delete_all(
            await self._devices.select_all({"user_id": account_id})
        )
        await self._accounts.update_all({"id": account_id}, {"fcm_token": None})

    async def list_for(self, account_ids: Collection[uuid.UUID]) -> list[UserDevice]:
        return await self._devices.select_any("user_id", account_ids)
