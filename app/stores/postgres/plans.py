"""stores/postgres/plans.py – Plans and memberships in SQL. See PlanStore."""

import uuid
from collections.abc import Collection
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import ColumnElement, Select, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.membership_plan import (
    MembershipPlanTemplate,
    MemberSubscription,
    SubscriptionStatus,
    TenantPlanOverride,
)
from app.models.user import User
from app.stores.base import Scope, latest_by_member
from app.stores.postgres.common import flush_unique


class PostgresPlanStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._scope = scope

    # ── Plans ─────────────────────────────────────────────────────────────────
    async def list_plans(
        self, *, include_inactive: bool = False
    ) -> list[MembershipPlanTemplate]:
        query = select(MembershipPlanTemplate).order_by(
            MembershipPlanTemplate.sort_order, MembershipPlanTemplate.created_at
        )
        if not include_inactive:
            query = query.where(MembershipPlanTemplate.is_active.is_(True))
        return list(await self._session.scalars(query))

    async def get_plan(self, plan_id: uuid.UUID) -> MembershipPlanTemplate | None:
        return await self._session.get(MembershipPlanTemplate, plan_id)

    async def find_plan_lasting(self, months: int) -> MembershipPlanTemplate | None:
        return await self._session.scalar(
            select(MembershipPlanTemplate)
            .where(MembershipPlanTemplate.duration_months == months)
            .limit(1)
        )

    async def create_plan(self, **fields: Any) -> MembershipPlanTemplate:
        self._scope.require_all_centres()
        plan = MembershipPlanTemplate(**fields)
        self._session.add(plan)
        await flush_unique(self._session)
        await self._session.refresh(plan)
        return plan

    async def update_plan(
        self, plan: MembershipPlanTemplate, **changes: Any
    ) -> MembershipPlanTemplate:
        self._scope.require_all_centres()
        for field, value in changes.items():
            setattr(plan, field, value)
        await flush_unique(self._session)
        await self._session.refresh(plan)
        return plan

    # ── A centre's own prices ─────────────────────────────────────────────────
    async def list_prices(self) -> dict[uuid.UUID, Decimal]:
        rows = await self._session.execute(
            select(
                TenantPlanOverride.plan_template_id, TenantPlanOverride.custom_price_inr
            ).where(
                TenantPlanOverride.tenant_id == self._scope.one_centre(),
                TenantPlanOverride.is_active.is_(True),
                TenantPlanOverride.custom_price_inr.is_not(None),
            )
        )
        return {plan_id: price for plan_id, price in rows}

    async def save_price(
        self, plan: MembershipPlanTemplate, *, price: Decimal, is_active: bool
    ) -> None:
        key = {"tenant_id": self._scope.one_centre(), "plan_template_id": plan.id}
        own = await self._session.scalar(select(TenantPlanOverride).filter_by(**key))
        if own is None:
            own = TenantPlanOverride(**key)
            self._session.add(own)
        own.custom_price_inr = price
        own.is_active = is_active
        await flush_unique(self._session)

    # ── Memberships ───────────────────────────────────────────────────────────
    def _select(self, *conditions: ColumnElement[bool]) -> Select:
        query = select(MemberSubscription).where(*conditions)
        if not self._scope.everything:
            query = query.where(MemberSubscription.tenant_id == self._scope.centre_id)
        return query.options(joinedload(MemberSubscription.plan_template))

    async def find_active_membership(self, account: User) -> MemberSubscription | None:
        return await self._session.scalar(
            self._select(
                MemberSubscription.user_id == account.id,
                MemberSubscription.tenant_id == account.tenant_id,
                MemberSubscription.status == SubscriptionStatus.ACTIVE,
            )
        )

    async def get_membership(
        self, membership_id: uuid.UUID
    ) -> MemberSubscription | None:
        return await self._session.scalar(
            self._select(MemberSubscription.id == membership_id).execution_options(
                populate_existing=True
            )
        )

    async def page_memberships(
        self,
        *,
        page: int,
        page_size: int,
        statuses: Collection[SubscriptionStatus] = (),
        account_id: uuid.UUID | None = None,
        search: str | None = None,
    ) -> tuple[list[MemberSubscription], int]:
        query = self._select(MemberSubscription.tenant_id == self._scope.one_centre())
        if statuses:
            query = query.where(MemberSubscription.status.in_(statuses))
        if account_id:
            query = query.where(MemberSubscription.user_id == account_id)
        if search:
            query = query.join(User, User.id == MemberSubscription.user_id).where(
                or_(
                    User.full_name.ilike(f"%{search}%"),
                    User.email.ilike(f"%{search}%"),
                )
            )
        total = await self._session.execute(
            select(func.count()).select_from(query.subquery())
        )
        rows = await self._session.scalars(
            query.order_by(MemberSubscription.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(rows), total.scalar_one()

    async def create_membership(self, **fields: Any) -> MemberSubscription:
        self._scope.require(fields.get("tenant_id"))
        membership = MemberSubscription(**fields)
        self._session.add(membership)
        await flush_unique(self._session)
        return await self.get_membership(membership.id)

    async def update_membership(
        self, membership: MemberSubscription, **changes: Any
    ) -> MemberSubscription:
        self._scope.require(membership.tenant_id)
        for field, value in changes.items():
            setattr(membership, field, value)
        await self._session.flush()
        return await self.get_membership(membership.id)

    async def clear_notes(self, account_id: uuid.UUID) -> bool:
        query = update(MemberSubscription).where(
            MemberSubscription.user_id == account_id
        )
        if not self._scope.everything:
            query = query.where(MemberSubscription.tenant_id == self._scope.centre_id)
        cleared = await self._session.execute(query.values(notes=None))
        return cleared.rowcount > 0

    async def latest_memberships(
        self, account_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, MemberSubscription]:
        found = await self._session.scalars(
            self._select(
                MemberSubscription.tenant_id == self._scope.one_centre(),
                MemberSubscription.user_id.in_(account_ids),
            )
        )
        return latest_by_member(found)

    async def list_members_with_plan(self) -> set[uuid.UUID]:
        return set(
            await self._session.scalars(
                select(MemberSubscription.user_id).where(
                    MemberSubscription.tenant_id == self._scope.one_centre(),
                    MemberSubscription.status == SubscriptionStatus.ACTIVE,
                )
            )
        )

    def _ending(self, start: datetime, end: datetime) -> Select:
        return self._select(
            MemberSubscription.tenant_id == self._scope.one_centre(),
            MemberSubscription.status == SubscriptionStatus.ACTIVE,
            MemberSubscription.expires_at >= start,
            MemberSubscription.expires_at < end,
        )

    async def count_ending(self, start: datetime, end: datetime) -> int:
        ending = self._ending(start, end).subquery()
        return await self._session.scalar(select(func.count()).select_from(ending)) or 0

    async def list_ending(
        self, start: datetime, end: datetime, *, page: int, page_size: int
    ) -> list[MemberSubscription]:
        found = await self._session.scalars(
            self._ending(start, end)
            .order_by(MemberSubscription.expires_at, MemberSubscription.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(found)

    async def end_overdue(self, now: datetime) -> list[tuple[MemberSubscription, User]]:
        return await self._change_active(
            MemberSubscription.expires_at < now, status=SubscriptionStatus.EXPIRED
        )

    async def mark_ending_soon(
        self, now: datetime, until: datetime
    ) -> list[tuple[MemberSubscription, User]]:
        return await self._change_active(
            MemberSubscription.expiry_warning_sent.is_(False),
            MemberSubscription.expires_at >= now,
            MemberSubscription.expires_at < until,
            expiry_warning_sent=True,
        )

    async def _change_active(
        self, *conditions: ColumnElement[bool], **changes: Any
    ) -> list[tuple[MemberSubscription, User]]:
        self._scope.require_all_centres()
        # One statement, so two servers never return the same membership.
        changed = await self._session.scalars(
            update(MemberSubscription)
            .where(MemberSubscription.status == SubscriptionStatus.ACTIVE, *conditions)
            .values(**changes)
            .returning(MemberSubscription.id)
            .execution_options(synchronize_session=False)
        )
        rows = await self._session.execute(
            self._select(MemberSubscription.id.in_(changed.all()))
            .join(User, User.id == MemberSubscription.user_id)
            .add_columns(User)
            .execution_options(populate_existing=True)
        )
        return [(membership, account) for membership, account in rows]
