"""Shared builders for the member-safety tests."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.auth.jwt import create_access_token
from app.models.membership_plan import MembershipPlanTemplate, MemberSubscription
from app.models.payment import PaymentClaim
from app.models.profile import Profile, ProfileStatus
from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.user import User, UserRole
from tests.conftest import make_user


@dataclass
class Member:
    user: User
    profile: Profile
    headers: dict


def headers_for(user: User) -> dict:
    token = create_access_token(user.id, user.tenant_id, user.role.value)
    return {"Authorization": f"Bearer {token}"}


async def make_member(
    db, tenant, gender: str = "male", user_fields=None, **profile_fields
) -> Member:
    user = await make_user(db, tenant, **(user_fields or {}))
    profile = Profile(
        id=uuid.uuid4(),
        user_id=user.id,
        tenant_id=tenant.id,
        gender=gender,
        **{"status": ProfileStatus.ACTIVE, **profile_fields},
    )
    db.add(profile)
    await db.flush()
    await db.refresh(profile)
    return Member(user, profile, headers_for(user))


async def make_admin(db, tenant) -> dict:
    return headers_for(await make_user(db, tenant, role=UserRole.ADMIN))


async def connect(
    db, sender: Member, recipient: Member, status=ShortlistStatus.ACCEPTED
) -> Shortlist:
    entry = Shortlist(
        tenant_id=sender.user.tenant_id,
        from_profile_id=sender.profile.id,
        to_profile_id=recipient.profile.id,
        status=status,
    )
    db.add(entry)
    await db.flush()
    return entry


async def approve(db, profile_id: str) -> None:
    """What the centre does for a member who made their own profile."""
    profile = await db.get(Profile, uuid.UUID(profile_id))
    profile.status = ProfileStatus.ACTIVE
    await db.flush()


async def join_plan(
    db, user: User, most: int | None = None, status="active", **dates
) -> None:
    """Give a member a plan, with a limit of interests if `most` is given."""
    plan = MembershipPlanTemplate(
        name=f"Plan {uuid.uuid4().hex[:6]}",
        duration_months=3,
        base_price_inr=Decimal(999),
        max_interests=most,
    )
    db.add(plan)
    await db.flush()
    now = datetime.now(UTC)
    db.add(
        MemberSubscription(
            user_id=user.id,
            tenant_id=user.tenant_id,
            plan_template_id=plan.id,
            price_paid_inr=Decimal(999),
            starts_at=dates.get("starts_at", now - timedelta(days=1)),
            expires_at=dates.get("expires_at", now + timedelta(days=90)),
            status=status,
        )
    )
    await db.flush()


async def report_payment(db, user: User, **fields) -> PaymentClaim:
    """What a member says they paid, waiting for the centre."""
    plan = MembershipPlanTemplate(
        name=f"Plan {uuid.uuid4().hex[:6]}",
        duration_months=6,
        base_price_inr=Decimal(3000),
    )
    db.add(plan)
    await db.flush()
    claim = PaymentClaim(
        user_id=user.id,
        tenant_id=user.tenant_id,
        plan_template_id=plan.id,
        price_inr=Decimal(3000),
        **fields,
    )
    db.add(claim)
    await db.flush()
    return claim
