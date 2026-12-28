"""
routers/messages.py – GET /messages, what happened lately for a member.

Nothing is stored for this: it is read from the interests, the centre's
announcements, the plan and the last payment. A message is gone when its cause is.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_user
from app.models.membership_plan import MemberSubscription, SubscriptionStatus
from app.models.payment import PaymentStatus
from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.user import User, UserRole
from app.schemas.message import MessageRead
from app.services.clock import as_utc
from app.services.membership_jobs import WARNING_TIME
from app.services.profile_access import assert_approved
from app.stores import Scope, UnitOfWork, get_uow

router = APIRouter(tags=["Messages"])

MOST = 30


def _about_plan(membership: MemberSubscription, now: datetime) -> MessageRead | None:
    ends_at = as_utc(membership.expires_at)
    if membership.status == SubscriptionStatus.CANCELLED:
        return None
    if membership.status == SubscriptionStatus.EXPIRED or ends_at <= now:
        return MessageRead(kind="plan_ended", at=ends_at, ends_at=ends_at)
    if ends_at - WARNING_TIME <= now:
        return MessageRead(
            kind="plan_ending", at=ends_at - WARNING_TIME, ends_at=ends_at
        )
    return MessageRead(
        kind="plan_started", at=as_utc(membership.created_at), ends_at=ends_at
    )


async def _about_interests(
    uow: UnitOfWork, member: User, centre: Scope
) -> list[MessageRead]:
    own = await uow.profiles(centre).find_by_account(member.id)
    if own is None:
        return []
    interests = uow.interests(centre)
    received, _ = await interests.page_received(
        member, own.id, status=None, page=1, page_size=MOST
    )
    accepted, _ = await interests.page_sent(
        member, own.id, status=ShortlistStatus.ACCEPTED, page=1, page_size=100
    )

    def came(interest: Shortlist) -> MessageRead:
        other = interest.from_profile
        return MessageRead(
            kind="interest_received",
            at=as_utc(interest.created_at),
            profile_id=other.id,
            name=other.user.full_name,
        )

    def was_accepted(interest: Shortlist) -> MessageRead:
        other = interest.to_profile
        return MessageRead(
            kind="interest_accepted",
            at=as_utc(interest.updated_at),
            profile_id=other.id,
            name=other.user.full_name,
        )

    return [came(i) for i in received] + [was_accepted(i) for i in accepted]


@router.get("/messages", response_model=list[MessageRead])
async def list_messages(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    user: Annotated[User, Depends(get_current_user)],
) -> list[MessageRead]:
    """The newest first. Staff have their own page for what waits."""
    if user.role != UserRole.MEMBER or user.tenant_id is None:
        return []
    await assert_approved(uow, user)
    centre = Scope.centre(user.tenant_id)
    messages = await _about_interests(uow, user, centre)
    told, _ = await uow.announcements(centre).list_page(page=1, page_size=MOST)
    messages += [
        MessageRead(
            kind="announcement", at=as_utc(a.created_at), title=a.title, body=a.body
        )
        for a in told
    ]
    membership = (await uow.plans(centre).latest_memberships([user.id])).get(user.id)
    if membership and (message := _about_plan(membership, datetime.now(UTC))):
        messages.append(message)
    claims = await uow.payments(centre).list_of(user.id)
    if claims and claims[0].status == PaymentStatus.REFUSED:
        messages.append(
            MessageRead(kind="payment_not_found", at=as_utc(claims[0].decided_at))
        )
    return sorted(messages, key=lambda m: m.at, reverse=True)[:MOST]
