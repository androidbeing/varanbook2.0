"""stores/zoho/plans.py – Plans and memberships in Data Store. See PlanStore."""

import asyncio
import uuid
from collections.abc import Collection
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.models.membership_plan import (
    MembershipPlanTemplate,
    MemberSubscription,
    SubscriptionStatus,
    TenantPlanOverride,
)
from app.models.user import User
from app.stores.base import Scope, latest_by_member
from app.stores.zoho.client import Catalyst
from app.stores.zoho.table import UndoLog, ZohoTable, holds


class ZohoPlanStore:
    def __init__(self, client: Catalyst, scope: Scope, undo: UndoLog) -> None:
        self._scope = scope
        self._plans = ZohoTable(client, MembershipPlanTemplate, undo)
        self._prices = ZohoTable(client, TenantPlanOverride, undo)
        self._memberships = ZohoTable(client, MemberSubscription, undo)
        self._accounts = ZohoTable(client, User, undo)

    # ── Plans ─────────────────────────────────────────────────────────────────
    async def list_plans(
        self, *, include_inactive: bool = False
    ) -> list[MembershipPlanTemplate]:
        return await self._plans.select(
            {} if include_inactive else {"is_active": True}, order_by="sort_order"
        )

    async def get_plan(self, plan_id: uuid.UUID) -> MembershipPlanTemplate | None:
        return await self._plans.find(id=plan_id)

    async def find_plan_lasting(self, months: int) -> MembershipPlanTemplate | None:
        return await self._plans.find(duration_months=months)

    async def create_plan(self, **fields: Any) -> MembershipPlanTemplate:
        self._scope.require_all_centres()
        return await self._plans.insert(fields)

    async def update_plan(
        self, plan: MembershipPlanTemplate, **changes: Any
    ) -> MembershipPlanTemplate:
        self._scope.require_all_centres()
        return await self._plans.update(plan, changes)

    # ── A centre's own prices ─────────────────────────────────────────────────
    async def list_prices(self) -> dict[uuid.UUID, Decimal]:
        prices = await self._prices.select_all(
            {"tenant_id": self._scope.one_centre(), "is_active": True}
        )
        return {
            own.plan_template_id: own.custom_price_inr
            for own in prices
            if own.custom_price_inr is not None
        }

    async def save_price(
        self, plan: MembershipPlanTemplate, *, price: Decimal, is_active: bool
    ) -> None:
        key = {"tenant_id": self._scope.one_centre(), "plan_template_id": plan.id}
        fields = {"custom_price_inr": price, "is_active": is_active}
        if own := await self._prices.find(**key):
            await self._prices.update(own, fields)
        else:
            await self._prices.insert({**key, **fields})

    # ── Memberships ───────────────────────────────────────────────────────────
    async def _with_plans(
        self, memberships: list[MemberSubscription]
    ) -> list[MemberSubscription]:
        found = await self._plans.select_any(
            "id", [m.plan_template_id for m in memberships]
        )
        plans = {plan.id: plan for plan in found}
        for membership in memberships:
            membership.plan_template = plans.get(membership.plan_template_id)
        return memberships

    async def _find(self, **equals: Any) -> MemberSubscription | None:
        found = await self._with_plans(await self._memberships.select(equals, limit=1))
        return found[0] if found else None

    async def find_active_membership(self, account: User) -> MemberSubscription | None:
        if not self._scope.allows(account.tenant_id):
            return None
        return await self._find(
            user_id=account.id,
            tenant_id=account.tenant_id,
            status=SubscriptionStatus.ACTIVE,
        )

    async def get_membership(
        self, membership_id: uuid.UUID
    ) -> MemberSubscription | None:
        membership = await self._find(id=membership_id)
        if membership is None or not self._scope.allows(membership.tenant_id):
            return None
        return membership

    async def page_memberships(
        self,
        *,
        page: int,
        page_size: int,
        statuses: Collection[SubscriptionStatus] = (),
        account_id: uuid.UUID | None = None,
        search: str | None = None,
    ) -> tuple[list[MemberSubscription], int]:
        centre_id = self._scope.one_centre()
        wanted: dict[str, Any] = {"tenant_id": centre_id}
        if statuses:
            wanted["status"] = list(statuses)
        if account_id:
            wanted["user_id"] = account_id
        start = (page - 1) * page_size

        if search:
            # Compared here for the same reason as names in ZohoProfileStore.browse.
            accounts, rows = await asyncio.gather(
                self._accounts.scan(
                    ["id", "full_name", "email"], {"tenant_id": centre_id}
                ),
                self._memberships.scan(["id", "user_id"], wanted),
            )
            members = {
                a["id"]
                for a in accounts
                if holds(a["full_name"], search) or holds(a["email"], search)
            }
            ids = [row["id"] for row in rows if row["user_id"] in members]
            shown = ids[start : start + page_size]
            found = (
                await self._memberships.select({"id": shown}, newest_first=True)
                if shown
                else []
            )
            return await self._with_plans(found), len(ids)

        found, total = await asyncio.gather(
            self._memberships.select(
                wanted, newest_first=True, offset=start, limit=page_size
            ),
            self._memberships.count(wanted),
        )
        return await self._with_plans(found), total

    async def create_membership(self, **fields: Any) -> MemberSubscription:
        self._scope.require(fields.get("tenant_id"))
        [membership] = await self._with_plans([await self._memberships.insert(fields)])
        return membership

    async def update_membership(
        self, membership: MemberSubscription, **changes: Any
    ) -> MemberSubscription:
        self._scope.require(membership.tenant_id)
        return await self._memberships.update(membership, changes)

    async def clear_notes(self, account_id: uuid.UUID) -> bool:
        wanted: dict[str, Any] = {"user_id": account_id}
        if not self._scope.everything:
            wanted["tenant_id"] = self._scope.centre_id
        memberships = await self._memberships.select_all(wanted)
        for membership in memberships:
            await self._memberships.update(membership, {"notes": None})
        return bool(memberships)

    async def latest_memberships(
        self, account_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, MemberSubscription]:
        found = await self._memberships.select_any(
            "user_id", account_ids, tenant_id=self._scope.one_centre()
        )
        latest = latest_by_member(found)
        await self._with_plans(list(latest.values()))
        return latest

    async def list_members_with_plan(self) -> set[uuid.UUID]:
        rows = await self._memberships.scan(["user_id"], self._active_here())
        return {uuid.UUID(row["user_id"]) for row in rows}

    def _active_here(self) -> dict[str, Any]:
        return {
            "tenant_id": self._scope.one_centre(),
            "status": SubscriptionStatus.ACTIVE,
        }

    async def count_ending(self, start: datetime, end: datetime) -> int:
        return await self._memberships.count(
            self._active_here(),
            at_least={"expires_at": start},
            before={"expires_at": end},
        )

    async def list_ending(
        self, start: datetime, end: datetime, *, page: int, page_size: int
    ) -> list[MemberSubscription]:
        return await self._with_plans(
            await self._memberships.select(
                self._active_here(),
                at_least={"expires_at": start},
                before={"expires_at": end},
                order_by="expires_at",
                offset=(page - 1) * page_size,
                limit=page_size,
            )
        )

    async def end_overdue(self, now: datetime) -> list[tuple[MemberSubscription, User]]:
        self._scope.require_all_centres()
        overdue = await self._memberships.select_all(
            {"status": SubscriptionStatus.ACTIVE}, before={"expires_at": now}
        )
        return await self._change(overdue, status=SubscriptionStatus.EXPIRED)

    async def mark_ending_soon(
        self, now: datetime, until: datetime
    ) -> list[tuple[MemberSubscription, User]]:
        self._scope.require_all_centres()
        ending = await self._memberships.select_all(
            {"status": SubscriptionStatus.ACTIVE, "expiry_warning_sent": False},
            at_least={"expires_at": now},
            before={"expires_at": until},
        )
        return await self._change(ending, expiry_warning_sent=True)

    async def _change(
        self, memberships: list[MemberSubscription], **changes: Any
    ) -> list[tuple[MemberSubscription, User]]:
        for membership in memberships:
            await self._memberships.update(membership, changes)
        accounts = {
            account.id: account
            for account in await self._accounts.select_any(
                "id", [m.user_id for m in memberships]
            )
        }
        return [
            (membership, accounts[membership.user_id])
            for membership in await self._with_plans(memberships)
            if membership.user_id in accounts
        ]
