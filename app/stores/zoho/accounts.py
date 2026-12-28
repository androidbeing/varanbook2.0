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
from app.stores.zoho.client import Catalyst
from app.stores.zoho.dependants import delete_with_dependants
from app.stores.zoho.profiles import copies_of
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoAccountStore:
    def __init__(self, client: Catalyst, scope: Scope, undo: UndoLog) -> None:
        self._client = client
        self._undo = undo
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
        if await self._accounts.find(phone=numbers):
            return True
        # A profile without an account is left from a registration that stopped.
        profiles = await self._profiles.select({"mobile": numbers})
        return bool(
            await self._accounts.select_any("id", [p.user_id for p in profiles])
        )

    async def contacts_in_use(
        self, emails: Collection[str], numbers: Collection[str]
    ) -> set[str]:
        self._scope.require_all_centres()
        found = {a.email for a in await self._accounts.select_any("email", emails)}
        found |= {a.phone for a in await self._accounts.select_any("phone", numbers)}
        profiles = await self._profiles.select_any("mobile", numbers)
        # A profile without an account is left from a registration that stopped.
        owners = await self._accounts.select_any("id", [p.user_id for p in profiles])
        known = {account.id for account in owners}
        found |= {p.mobile for p in profiles if p.user_id in known}
        return {contact for contact in found if contact}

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

    async def get_names(
        self, account_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, str]:
        accounts = await self._accounts.select_any("id", account_ids)
        return {a.id: a.full_name for a in accounts if self._scope.allows(a.tenant_id)}

    async def list_active(
        self, centre_id: uuid.UUID | None, *, role: UserRole | None = None
    ) -> list[User]:
        if not self._scope.allows(centre_id):
            return []
        return await self._accounts.select_all(
            {"tenant_id": centre_id, "is_active": True}
            | ({"role": role} if role else {})
        )

    async def list_staff(self, centre_ids: Collection[uuid.UUID]) -> list[User]:
        allowed = [i for i in centre_ids if self._scope.allows(i)]
        return await self._accounts.select_any(
            "tenant_id", allowed, role=UserRole.ADMIN
        )

    async def create(self, **fields: Any) -> User:
        self._scope.require(fields.get("tenant_id"))
        return await self._accounts.insert(fields)

    async def create_member(self, *, profile: dict[str, Any], **fields: Any) -> User:
        # The profile goes first. Without an account nobody sees it, and it does
        # not keep the email in use. repair.py removes it if the server stops.
        self._scope.require(fields.get("tenant_id"))
        account_id = uuid.uuid4()
        fields = {"is_active": True, **fields, "id": account_id}
        await self._profiles.insert(
            {**profile, "user_id": account_id, "tenant_id": fields["tenant_id"]},
            copies_of(User(**fields)),
        )
        return await self._accounts.insert(fields)

    async def update(self, account: User, **changes: Any) -> User:
        self._scope.require(account.tenant_id)
        if not changes.keys() & {"full_name", "is_active", "deletion_requested_at"}:
            return await self._accounts.update(account, changes)

        profile = await self._profiles.find(user_id=account.id)
        after = copies_of(
            User(
                full_name=changes.get("full_name", account.full_name),
                is_active=changes.get("is_active", account.is_active),
                deletion_requested_at=changes.get(
                    "deletion_requested_at", account.deletion_requested_at
                ),
            )
        )
        if profile and after["account_state"] != "open":
            # Hidden first, so nobody sees a closed account if the server stops.
            await self._profiles.update(profile, {}, after)
        account = await self._accounts.update(account, changes)
        if profile:
            await self._profiles.update(profile, {}, after)
        return account

    async def delete(self, account: User) -> None:
        self._scope.require(account.tenant_id)
        await delete_with_dependants(self._client, self._undo, [account])

    async def is_avatar_of_another(self, key: str, account_id: uuid.UUID) -> bool:
        self._scope.require_all_centres()
        return bool(
            await self._accounts.select(
                {"avatar_key": key}, excluding={"id": [account_id]}, limit=1
            )
        )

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

    # ── Deletion ──────────────────────────────────────────────────────────────
    async def delete_sign_ins(self, account_id: uuid.UUID) -> None:
        self._scope.require_all_centres()
        for table in (self._sessions, self._resets):
            await table.delete_all(await table.select_all({"user_id": account_id}))

    async def list_awaiting_erasure(self, requested_before: datetime) -> list[User]:
        self._scope.require_all_centres()
        return await self._accounts.select_all(
            {"erased_at": None}, before={"deletion_requested_at": requested_before}
        )
