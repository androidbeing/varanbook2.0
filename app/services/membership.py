"""services/membership.py – Starting a member's plan, and what it allows."""

import calendar
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import status

from app.errors import Refusal
from app.models.membership_plan import (
    MembershipPlanTemplate,
    MemberSubscription,
    SubscriptionStatus,
)
from app.models.profile import Profile
from app.models.user import User
from app.services.clock import as_utc
from app.stores import NotUnique, Scope, UnitOfWork


# ── Starting a plan ───────────────────────────────────────────────────────────
def _add_months(moment: datetime, months: int) -> datetime:
    """The same day some months later, or the last day of a shorter month."""
    years, month = divmod(moment.month - 1 + months, 12)
    year, month = moment.year + years, month + 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


async def price_of(
    uow: UnitOfWork, centre: Scope, plan: MembershipPlanTemplate
) -> Decimal:
    """What the centre asks for the plan."""
    own = (await uow.plans(centre).list_prices()).get(plan.id)
    return plan.base_price_inr if own is None else own


def time_left(present: MemberSubscription | None, now: datetime) -> timedelta:
    """The part of a plan that the member paid for and has not used."""
    if present is None:
        return timedelta(0)
    begins = max(now, as_utc(present.starts_at))
    return max(timedelta(0), as_utc(present.expires_at) - begins)


def end_of(
    plan: MembershipPlanTemplate, starts_at: datetime, extra: timedelta
) -> datetime:
    return _add_months(starts_at, plan.duration_months) + extra


async def start_membership(
    uow: UnitOfWork,
    member: User,
    plan: MembershipPlanTemplate,
    *,
    price: Decimal,
    by: User,
    starts_at: datetime | None = None,
    notes: str | None = None,
    replace: bool = False,
) -> MemberSubscription:
    """
    Give the member a plan. With `replace`, a present plan ends now, and its time
    that is left is added to the new one. Without it, such a member is refused.
    """
    plans = uow.plans(Scope.centre(member.tenant_id))
    now = datetime.now(UTC)
    refusal = Refusal(
        status.HTTP_409_CONFLICT,
        "already_subscribed",
        "This member already has an active subscription. "
        "Cancel it before assigning a new plan.",
    )
    present = await plans.find_active_membership(member)
    extra = timedelta(0)
    if present:
        if not replace:
            raise refusal
        extra = time_left(present, now)
        await plans.update_membership(
            present,
            status=SubscriptionStatus.EXPIRED,
            expires_at=min(now, as_utc(present.expires_at)),
        )
    starts_at = starts_at or now
    try:
        return await plans.create_membership(
            user_id=member.id,
            tenant_id=member.tenant_id,
            plan_template_id=plan.id,
            price_paid_inr=price,
            starts_at=starts_at,
            expires_at=end_of(plan, starts_at, extra),
            status=SubscriptionStatus.ACTIVE,
            notes=notes,
            created_by_id=by.id,
        )
    except NotUnique:
        # Another staff member gave a plan between the check above and now.
        raise refusal


# ── What a plan allows ────────────────────────────────────────────────────────


async def _valid_membership(
    uow: UnitOfWork, member: User, centre: Scope
) -> MemberSubscription | None:
    """The hourly job may not have ended an overdue membership yet."""
    membership = await uow.plans(centre).find_active_membership(member)
    if membership is None:
        return None
    now = datetime.now(UTC)
    if as_utc(membership.starts_at) <= now < as_utc(membership.expires_at):
        return membership
    return None


async def interests_left(
    uow: UnitOfWork, member: User, profile: Profile
) -> tuple[bool, int | None]:
    """Whether a plan is active, and how many it still allows if it has a limit."""
    centre = Scope.centre(profile.tenant_id)
    membership = await _valid_membership(uow, member, centre)
    if membership is None:
        return False, None
    most = membership.plan_template.max_interests
    if most is None:
        return True, None
    sent = await uow.interests(centre).count_sent_since(
        profile.id, membership.starts_at
    )
    return True, max(0, most - sent)


async def assert_may_send_interest(
    uow: UnitOfWork, member: User, profile: Profile
) -> None:
    """Sending needs a plan with interests left. Answering never does."""
    centre = Scope.centre(profile.tenant_id)
    membership = await _valid_membership(uow, member, centre)
    if membership is None:
        tenant = await uow.centres(centre).get(profile.tenant_id)
        raise Refusal(
            status.HTTP_403_FORBIDDEN,
            "plan_required",
            "You need an active plan to send an interest. Please contact "
            f"{tenant.name} on {tenant.contact_number}.",
            centre={"name": tenant.name, "contact_number": tenant.contact_number},
        )
    plan = membership.plan_template
    if plan.max_interests is None:
        return
    sent = await uow.interests(centre).count_sent_since(
        profile.id, membership.starts_at
    )
    if sent >= plan.max_interests:
        raise Refusal(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "interest_limit_reached",
            f"You have reached the {plan.max_interests} interest request limit "
            f"for your {plan.name} plan. Upgrade to send more.",
        )
