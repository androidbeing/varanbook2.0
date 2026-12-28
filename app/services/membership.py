"""services/membership.py – What a member's plan allows."""

from datetime import UTC, datetime

from fastapi import status

from app.errors import Refusal
from app.models.membership_plan import MemberSubscription
from app.models.profile import Profile
from app.models.user import User
from app.services.clock import as_utc
from app.stores import Scope, UnitOfWork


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
