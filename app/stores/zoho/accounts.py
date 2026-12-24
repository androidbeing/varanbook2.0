"""stores/zoho/accounts.py – Accounts in Data Store. See AccountStore."""

import uuid
from collections.abc import Collection
from datetime import UTC, datetime
from typing import Any

from app.models.password_reset import PasswordResetToken
from app.models.profile import Profile
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole
from app.stores.base import Scope
from app.stores.zoho.client import CatalystClient
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoAccountStore:
    def __init__(self, client: CatalystClient, scope: Scope, undo: UndoLog) -> None:
        self._scope = scope
        self._accounts = ZohoTable(client, User, undo)
        self._profiles = ZohoTable(client, Profile, undo)
        self._sessions = ZohoTable(client, RefreshToken, undo)
        self._resets = ZohoTable(client, PasswordResetToken, undo)

    async def get(self, account_id: uuid.UUID) -> User | None:
        account = await self._accounts.find(id=account_id)
        if account is None or not self._scope.allows(account.tenant_id):
            return None
        return account

    async def find_by_email(self, email: str) -> User | None:
        self._scope.require_all_centres()
        return await self._accounts.find(email=email)

    async def find_by_phone(self, phone: str) -> User | None:
        self._scope.require_all_centres()
        return await self._accounts.find(phone=phone)

    async def find_active_by_any_phone(self, numbers: Collection[str]) -> User | None:
        self._scope.require_all_centres()
        account = await self._accounts.find(phone=numbers, is_active=True)
        if account:
            return account
        profiles = await self._profiles.select({"mobile": numbers})
        if not profiles:
            return None
        return await self._accounts.find(
            id=[profile.user_id for profile in profiles], is_active=True
        )

    async def is_phone_in_use(self, numbers: Collection[str]) -> bool:
        self._scope.require_all_centres()
        return bool(
            await self._accounts.find(phone=numbers)
            or await self._profiles.find(mobile=numbers)
        )

    async def list_members(
        self, *, is_active: bool | None, page: int, page_size: int
    ) -> tuple[list[User], int]:
        wanted: dict[str, Any] = {
            "role": UserRole.MEMBER,
            "deletion_requested_at": None,
        }
        if not self._scope.everything:
            wanted["tenant_id"] = self._scope.centre_id
        if is_active is not None:
            wanted["is_active"] = is_active
        members = await self._accounts.select(
            wanted,
            order_by="full_name",
            offset=(page - 1) * page_size,
            limit=page_size,
        )
        return members, await self._accounts.count(wanted)

    async def list_active(self, centre_id: uuid.UUID | None) -> list[User]:
        if not self._scope.allows(centre_id):
            return []
        return await self._accounts.select_all(
            {"tenant_id": centre_id, "is_active": True}
        )

    async def create(self, **fields: Any) -> User:
        self._scope.require(fields.get("tenant_id"))
        return await self._accounts.insert(fields)

    async def update(self, account: User, **changes: Any) -> User:
        self._scope.require(account.tenant_id)
        return await self._accounts.update(account, changes)

    # ── Sessions ──────────────────────────────────────────────────────────────
    async def add_session(self, **fields: Any) -> None:
        self._scope.require_all_centres()
        await self._sessions.insert(fields)

    async def find_session(self, token_hash: str) -> RefreshToken | None:
        self._scope.require_all_centres()
        return await self._sessions.find(token_hash=token_hash)

    async def end_session(self, session: RefreshToken, **changes: Any) -> None:
        self._scope.require_all_centres()
        await self._sessions.update(session, {**changes, "is_revoked": True})

    async def end_all_sessions(self, account_id: uuid.UUID) -> None:
        self._scope.require_all_centres()
        await self._sessions.update_all(
            {"user_id": account_id, "is_revoked": False}, {"is_revoked": True}
        )

    # ── Password resets ───────────────────────────────────────────────────────
    async def add_password_reset(self, **fields: Any) -> None:
        self._scope.require_all_centres()
        await self._resets.insert(fields)

    async def find_unused_password_reset(
        self, token_hash: str
    ) -> PasswordResetToken | None:
        self._scope.require_all_centres()
        return await self._resets.find(token_hash=token_hash, is_used=False)

    async def use_password_reset(self, reset: PasswordResetToken) -> None:
        self._scope.require_all_centres()
        await self._resets.update(
            reset, {"is_used": True, "used_at": datetime.now(tz=UTC)}
        )
