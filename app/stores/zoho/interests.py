"""stores/zoho/interests.py – Interests in Data Store. See InterestStore."""

import asyncio
import uuid
from collections.abc import Collection
from datetime import datetime
from typing import Any

from app.models.profile import Profile
from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.user import User
from app.stores.base import Scope
from app.stores.zoho.client import Catalyst
from app.stores.zoho.profiles import ZohoProfileStore
from app.stores.zoho.table import UndoLog, ZohoTable


def _part(items: list, page: int, page_size: int) -> list:
    start = (page - 1) * page_size
    return items[start : start + page_size]


class ZohoInterestStore:
    def __init__(self, client: Catalyst, scope: Scope, undo: UndoLog) -> None:
        self._scope = scope
        self._interests = ZohoTable(client, Shortlist, undo)
        self._profiles = ZohoProfileStore(client, scope, undo)

    def _match(self, **equals: Any) -> dict[str, Any]:
        if self._scope.everything:
            return equals
        return {**equals, "tenant_id": self._scope.centre_id}

    async def get(self, interest_id: uuid.UUID) -> Shortlist | None:
        return await self._interests.find(**self._match(id=interest_id))

    async def find(
        self, sender_id: uuid.UUID, recipient_id: uuid.UUID
    ) -> Shortlist | None:
        return await self._interests.find(
            **self._match(from_profile_id=sender_id, to_profile_id=recipient_id)
        )

    async def count_sent_since(self, profile_id: uuid.UUID, moment: datetime) -> int:
        return await self._interests.count(
            self._match(from_profile_id=profile_id), at_least={"created_at": moment}
        )

    async def list_plain(
        self,
        *,
        sender_id: uuid.UUID | None = None,
        recipient_id: uuid.UUID | None = None,
        offset: int,
        limit: int,
    ) -> list[Shortlist]:
        side = (
            {"from_profile_id": sender_id}
            if sender_id
            else {"to_profile_id": recipient_id}
        )
        # `limit` comes from the address and may be more than one answer holds.
        rows = await self._interests.select_all(self._match(**side))
        return rows[offset : offset + limit]

    async def _page_with(
        self, other: str, viewer: User, wanted: dict, page: int, page_size: int
    ) -> tuple[list[Shortlist], int]:
        """
        Load the profile on the other side, "to_profile" or "from_profile".

        One member has few interests, so they are all read to leave out the
        people who cannot be reached.
        """
        interests = await self._interests.select_all(self._match(**wanted))
        interests.reverse()
        reachable = set(
            await self._profiles.reachable_among(
                viewer, [getattr(i, f"{other}_id") for i in interests]
            )
        )
        interests = [i for i in interests if getattr(i, f"{other}_id") in reachable]
        shown = await self._with_profiles(_part(interests, page, page_size), other)
        return shown, len(interests)

    async def _with_profiles(
        self, interests: list[Shortlist], *sides: str
    ) -> list[Shortlist]:
        profiles = await self._profiles.load(
            [getattr(i, f"{side}_id") for i in interests for side in sides]
        )
        for interest in interests:
            for side in sides:
                profile = profiles.get(getattr(interest, f"{side}_id"))
                setattr(interest, side, profile)
        # One without a profile is left over from a deletion that stopped midway.
        return [i for i in interests if all(getattr(i, side) for side in sides)]

    async def page_sent(
        self,
        viewer: User,
        profile_id: uuid.UUID,
        *,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Shortlist], int]:
        wanted: dict[str, Any] = {"from_profile_id": profile_id}
        if status:
            wanted["status"] = status
        return await self._page_with("to_profile", viewer, wanted, page, page_size)

    async def page_received(
        self,
        viewer: User,
        profile_id: uuid.UUID,
        *,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Shortlist], int]:
        wanted: dict[str, Any] = {"to_profile_id": profile_id}
        if status:
            wanted["status"] = status
        return await self._page_with("from_profile", viewer, wanted, page, page_size)

    async def page_recipients(
        self, viewer: User, profile_id: uuid.UUID, *, page: int, page_size: int
    ) -> tuple[list[Profile], int]:
        sent = await self._interests.select_all(self._match(from_profile_id=profile_id))
        reachable = await self._profiles.reachable_among(
            viewer, [i.to_profile_id for i in sent]
        )
        shown = _part(reachable, page, page_size)
        profiles = await self._profiles.load(shown)
        return [profiles[i] for i in shown if i in profiles], len(reachable)

    async def page_pairs(
        self, *, status: str | None, page: int, page_size: int
    ) -> tuple[list[Shortlist], int]:
        wanted: dict[str, Any] = {"tenant_id": self._scope.one_centre()}
        if status:
            wanted["status"] = status
        interests, total = await asyncio.gather(
            self._interests.select(
                wanted,
                newest_first=True,
                offset=(page - 1) * page_size,
                limit=page_size,
            ),
            self._interests.count(wanted),
        )
        shown = await self._with_profiles(interests, "from_profile", "to_profile")
        return shown, total

    async def page_stage(
        self, status: str, stage: str | None, *, page: int, page_size: int
    ) -> tuple[list[Shortlist], int]:
        wanted = {
            "tenant_id": self._scope.one_centre(),
            "status": status,
            "stage": stage,
        }
        interests, total = await asyncio.gather(
            self._interests.select(
                wanted, offset=(page - 1) * page_size, limit=page_size
            ),
            self._interests.count(wanted),
        )
        shown = await self._with_profiles(interests, "from_profile", "to_profile")
        return shown, total

    async def create(self, **fields: Any) -> Shortlist:
        self._scope.require(fields.get("tenant_id"))
        return await self._interests.insert(fields)

    async def update(self, interest: Shortlist, **changes: Any) -> Shortlist:
        self._scope.require(interest.tenant_id)
        return await self._interests.update(interest, changes)

    async def delete(self, interest: Shortlist) -> None:
        self._scope.require(interest.tenant_id)
        await self._interests.delete_all([interest])

    async def accepted_among(
        self, profile_id: uuid.UUID, others: Collection[uuid.UUID]
    ) -> set[uuid.UUID]:
        accepted = self._match(status=ShortlistStatus.ACCEPTED)
        sent, received = await asyncio.gather(
            self._interests.select_any(
                "to_profile_id", others, from_profile_id=profile_id, **accepted
            ),
            self._interests.select_any(
                "from_profile_id", others, to_profile_id=profile_id, **accepted
            ),
        )
        return {i.to_profile_id for i in sent} | {i.from_profile_id for i in received}
