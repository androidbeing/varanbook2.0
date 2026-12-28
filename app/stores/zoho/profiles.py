"""stores/zoho/profiles.py – Profiles in Data Store. See ProfileStore."""

import asyncio
import uuid
from collections.abc import Collection, Sequence
from datetime import datetime
from typing import Any

from app.models.partner_preference import PartnerPreference
from app.models.profile import UNAPPROVED, Gender, Profile, ProfileStatus
from app.models.safety import MemberBlock
from app.models.user import User, UserRole
from app.stores.base import Scope, first_name, phone_part
from app.stores.zoho.client import Catalyst
from app.stores.zoho.dependants import delete_with_dependants
from app.stores.zoho.schema import encode
from app.stores.zoho.table import UndoLog, ZohoTable, holds


def copies_of(account: User) -> dict[str, str]:
    """What a profile row repeats from its account, for browsing."""
    state = "open" if account.is_active else "closed"
    if account.deletion_requested_at:
        state = "leaving"
    return {"member_name": account.full_name, "account_state": state}


class ZohoProfileStore:
    def __init__(self, client: Catalyst, scope: Scope, undo: UndoLog) -> None:
        self._client = client
        self._undo = undo
        self._scope = scope
        self._profiles = ZohoTable(client, Profile, undo)
        self._accounts = ZohoTable(client, User, undo)
        self._preferences = ZohoTable(client, PartnerPreference, undo)
        self._blocks = ZohoTable(client, MemberBlock, undo)

    async def _with_accounts(self, profiles: Sequence[Profile]) -> list[Profile]:
        """Leave out profiles outside the scope or without an account."""
        allowed = [p for p in profiles if self._scope.allows(p.tenant_id)]
        if not allowed:
            return []
        accounts = await self._accounts.select_any("id", [p.user_id for p in allowed])
        by_id = {account.id: account for account in accounts}
        for profile in allowed:
            profile.user = by_id.get(profile.user_id)
        return [profile for profile in allowed if profile.user]

    async def load(
        self, profile_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, Profile]:
        """Return the profiles with their accounts, for the other stores."""
        found = await self._profiles.select_any("id", profile_ids)
        return {profile.id: profile for profile in await self._with_accounts(found)}

    async def load_by_account(
        self, account_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, Profile]:
        """Like `load`, by the accounts that the profiles belong to."""
        found = await self._profiles.select_any("user_id", account_ids)
        return {p.user_id: p for p in await self._with_accounts(found)}

    async def reachable_among(
        self, viewer: User, profile_ids: Collection[uuid.UUID]
    ) -> list[uuid.UUID]:
        """Return those that the viewer can reach, the newest profile first."""
        profiles = await self._profiles.select_any("id", profile_ids)
        if viewer.role == UserRole.MEMBER:
            states, blocked = ["open"], set(await self._blocked_with(viewer.id))
            hidden = UNAPPROVED
        else:
            states, blocked, hidden = ["open", "closed"], set(), ()
        reachable = [
            p
            for p in profiles
            if p._copies["account_state"] in states
            and p.status not in hidden
            and p.user_id not in blocked
            and self._scope.allows(p.tenant_id)
        ]
        reachable.sort(key=lambda p: int(p._rowid), reverse=True)
        return [p.id for p in reachable]

    async def _find(self, **equals: Any) -> Profile | None:
        found = await self._with_accounts(await self._profiles.select(equals, limit=1))
        return found[0] if found else None

    async def get(self, profile_id: uuid.UUID) -> Profile | None:
        return await self._find(id=profile_id)

    async def find_by_account(self, account_id: uuid.UUID) -> Profile | None:
        return await self._find(user_id=account_id)

    async def find_by_file(self, key: str) -> Profile | None:
        # As it stands inside the stored list, without the brackets and quotes.
        in_list = encode(Profile.__table__.c.photo_keys, [key])[2:-2]
        by_horoscope, by_photo = await asyncio.gather(
            self._profiles.select({"horoscope_key": key}),
            self._profiles.select_containing("photo_keys", in_list),
        )
        holders = by_horoscope + [p for p in by_photo if key in (p.photo_keys or [])]
        found = await self._with_accounts(holders)
        return found[0] if found else None

    async def browse(
        self,
        viewer: User,
        *,
        page: int,
        page_size: int,
        gender: str | None = None,
        status: str | None = None,
        caste: str | None = None,
        dhosam: str | None = None,
        city: str | None = None,
        search: str | None = None,
        oldest_first: bool = False,
        without_accounts: Collection[uuid.UUID] = (),
    ) -> tuple[list[Profile], int]:
        is_member = viewer.role == UserRole.MEMBER
        try:
            genders = (
                [Gender(gender).value] if gender else [*(g.value for g in Gender), ""]
            )
            statuses = (
                [ProfileStatus(status).value]
                if status
                else [s.value for s in ProfileStatus]
            )
        except ValueError:
            return [], 0
        if is_member:
            statuses = [s for s in statuses if s not in UNAPPROVED]
            if not statuses:
                return [], 0
        # One condition in place of four. The order is that of KEYS["profiles"].
        wanted: dict[str, Any] = {
            "browse_key": [
                f"{self._scope.one_centre()}|{s}|{g}|{state}"
                for s in statuses
                for g in genders
                for state in (["open"] if is_member else ["open", "closed"])
            ]
        }
        if caste:
            wanted["caste"] = caste
        if dhosam:
            wanted["dhosam"] = dhosam
        excluding = {}
        if is_member:
            excluding["user_id"] = [viewer.id, *await self._blocked_with(viewer.id)]

        start = (page - 1) * page_size
        if city or search or without_accounts:
            # Zoho does not say how LIKE treats capital letters, so names and
            # cities are compared here.
            rows = await self._profiles.scan(
                ["id", "user_id", "city", "member_name", "mobile"], wanted, excluding
            )
            digits = None if is_member else phone_part(search)
            unwanted = {str(account_id) for account_id in without_accounts}
            ids = [
                row["id"]
                for row in rows
                if holds(row["city"], city)
                and (
                    holds(row["member_name"], search)
                    or (digits and digits in (row["mobile"] or ""))
                )
                and row["user_id"] not in unwanted
            ]
            if oldest_first:
                ids.reverse()
            total, ids = len(ids), ids[start : start + page_size]
            profiles = (
                await self._profiles.select({"id": ids}, newest_first=not oldest_first)
                if ids
                else []
            )
        else:
            profiles, total = await asyncio.gather(
                self._profiles.select(
                    wanted,
                    excluding=excluding,
                    newest_first=not oldest_first,
                    offset=start,
                    limit=page_size,
                ),
                self._profiles.count(wanted, excluding),
            )
        return await self._with_accounts(profiles), total

    async def list_open(
        self, viewer: User, *, gender: Gender | None, caste: str | None
    ) -> list[Profile]:
        genders = [gender.value] if gender else [*(g.value for g in Gender), ""]
        centre, active = self._scope.one_centre(), ProfileStatus.ACTIVE.value
        wanted: dict[str, Any] = {
            "browse_key": [f"{centre}|{active}|{g}|open" for g in genders]
        }
        if caste:
            wanted["caste"] = caste
        blocked, found = await asyncio.gather(
            self._blocked_with(viewer.id), self._profiles.select_all(wanted)
        )
        hidden = {viewer.id, *blocked}
        seen = [p for p in reversed(found) if p.user_id not in hidden]
        return await self._with_accounts(seen)

    async def _blocked_with(self, account_id: uuid.UUID) -> list[uuid.UUID]:
        """Everyone this member has blocked or is blocked by."""
        by_me, of_me = await asyncio.gather(
            self._blocks.select_all({"blocker_user_id": account_id}),
            self._blocks.select_all({"blocked_user_id": account_id}),
        )
        return [b.blocked_user_id for b in by_me] + [b.blocker_user_id for b in of_me]

    async def ids_by_account(
        self, account_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, uuid.UUID]:
        found = await self.load_by_account(account_ids)
        return {account: profile.id for account, profile in found.items()}

    async def count_by_status(self) -> dict[ProfileStatus, int]:
        return await self._profiles.count_by(
            "status", {"tenant_id": self._scope.one_centre()}
        )

    async def count_since(self, moment: datetime) -> int:
        return await self._profiles.count(
            {"tenant_id": self._scope.one_centre()}, at_least={"created_at": moment}
        )

    async def find_alike(self, profile: Profile) -> list[Profile]:
        self._scope.require(profile.tenant_id)
        if not profile.date_of_birth:
            return []
        same = await self._profiles.select_all(
            {
                "tenant_id": profile.tenant_id,
                "date_of_birth": profile.date_of_birth,
                "gender": profile.gender,
            }
        )
        name = first_name(profile.user.full_name)
        return [
            p
            for p in await self._with_accounts(same)
            if p.id != profile.id and first_name(p.user.full_name) == name
        ]

    async def is_reachable(self, profile: Profile, viewer: User) -> bool:
        if not self._scope.allows(profile.tenant_id):
            return False
        if viewer.role != UserRole.MEMBER:
            return profile.user.deletion_requested_at is None
        if not profile.user.is_active or profile.status in UNAPPROVED:
            return False
        pair = (viewer.id, profile.user_id)
        keys = [MemberBlock.key_for(*pair), MemberBlock.key_for(*reversed(pair))]
        return await self._blocks.find(pair_key=keys) is None

    async def list_unapproved(self) -> set[uuid.UUID]:
        wanted = {
            "tenant_id": self._scope.one_centre(),
            "status": [state.value for state in UNAPPROVED],
        }
        rows = await self._profiles.scan(["user_id"], wanted)
        return {uuid.UUID(row["user_id"]) for row in rows}

    async def create(self, account: User, **fields: Any) -> Profile:
        self._scope.require(account.tenant_id)
        profile = await self._profiles.insert(
            {"user_id": account.id, "tenant_id": account.tenant_id, **fields},
            copies_of(account),
        )
        profile.user = account
        return profile

    async def update(self, profile: Profile, **changes: Any) -> Profile:
        self._scope.require(profile.tenant_id)
        return await self._profiles.update(profile, changes)

    async def update_if(
        self, profile: Profile, expected: ProfileStatus, **changes: Any
    ) -> Profile | None:
        self._scope.require(profile.tenant_id)
        # Data Store cannot check and change in one step. Reading again leaves
        # only the moment between the two calls.
        current = await self.get(profile.id)
        if current is None or current.status != expected:
            return None
        return await self._profiles.update(current, changes)

    async def delete(self, profile: Profile) -> None:
        self._scope.require(profile.tenant_id)
        await delete_with_dependants(self._client, self._undo, [profile])

    # ── Partner preferences ───────────────────────────────────────────────────
    async def get_preference(self, profile: Profile) -> PartnerPreference | None:
        if not self._scope.allows(profile.tenant_id):
            return None
        return await self._preferences.find(profile_id=profile.id)

    async def save_preference(
        self, profile: Profile, **fields: Any
    ) -> PartnerPreference:
        self._scope.require(profile.tenant_id)
        preference = await self.get_preference(profile)
        if preference:
            return await self._preferences.update(preference, fields)
        return await self._preferences.insert(
            {"profile_id": profile.id, "tenant_id": profile.tenant_id, **fields}
        )
