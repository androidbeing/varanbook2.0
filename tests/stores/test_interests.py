"""What every version of InterestStore and PlanStore must do."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.membership_plan import MembershipPlanTemplate, MemberSubscription
from app.models.shortlist import ShortlistStatus
from app.models.user import UserRole
from app.stores import NotUnique, Scope, UnitOfWork
from tests.stores.builders import (
    add_account,
    add_block,
    add_centre,
    add_interest,
    add_profile,
    add_row,
)

pytestmark = pytest.mark.asyncio

SENT, ACCEPTED = ShortlistStatus.SHORTLISTED, ShortlistStatus.ACCEPTED


async def test_send_answer_and_withdraw(uow: UnitOfWork):
    centre = await add_centre(uow)
    one, two = await add_profile(uow, centre), await add_profile(uow, centre)
    interests = uow.interests(Scope.centre(centre.id))
    created = await add_interest(uow, one, two, SENT)
    assert created.created_at and created.note is None

    updated = await interests.update(created, status=ACCEPTED)
    found = await interests.find(one.id, two.id)
    assert updated.status == found.status == ACCEPTED
    assert (await interests.get(created.id)).id == found.id
    assert await interests.find(two.id, one.id) is None
    assert await interests.get(uuid.uuid4()) is None
    await interests.delete(found)
    assert await interests.get(created.id) is None


async def test_an_interest_is_sent_once(uow: UnitOfWork):
    centre = await add_centre(uow)
    one, two = await add_profile(uow, centre), await add_profile(uow, centre)
    await add_interest(uow, one, two)
    await add_interest(uow, two, one)
    with pytest.raises(NotUnique):
        await add_interest(uow, one, two)


async def test_count_since(uow: UnitOfWork):
    centre = await add_centre(uow)
    one, two = await add_profile(uow, centre), await add_profile(uow, centre)
    entry = await add_interest(uow, one, two)
    sent_at = entry.created_at.replace(tzinfo=UTC)
    interests = uow.interests(Scope.centre(centre.id))
    for moment, count in (
        (sent_at - timedelta(seconds=1), 1),
        (sent_at + timedelta(seconds=1), 0),
    ):
        assert await interests.count_sent_since(one.id, moment) == count
    assert await interests.count_sent_since(two.id, sent_at) == 0


async def test_accepted_among(uow: UnitOfWork):
    centre = await add_centre(uow)
    me, sent, received, asked, stranger = [
        await add_profile(uow, centre) for _ in range(5)
    ]
    await add_interest(uow, me, sent)
    await add_interest(uow, received, me)
    await add_interest(uow, me, asked, ShortlistStatus.SHORTLISTED)
    await add_interest(uow, stranger, asked)
    interests = uow.interests(Scope.all_centres())
    everyone = [p.id for p in (sent, received, asked, stranger)]
    assert await interests.accepted_among(me.id, everyone) == {sent.id, received.id}
    assert await interests.accepted_among(me.id, [asked.id]) == set()
    assert await interests.accepted_among(me.id, []) == set()


async def test_pages_leave_out_people_who_cannot_be_reached(uow: UnitOfWork):
    centre = await add_centre(uow)
    me = await add_profile(uow, centre, "Me")
    anu = await add_profile(uow, centre, "Anu")
    closed = await add_profile(uow, centre, "Closed", {"is_active": False})
    blocker = await add_profile(uow, centre, "Blocker")
    for other in (closed, anu, blocker):
        await add_interest(uow, me, other, SENT)
        await add_interest(uow, other, me, ACCEPTED if other is anu else SENT)
    await add_block(uow, blocker, me)
    interests = uow.interests(Scope.centre(centre.id))
    part = {"page": 1, "page_size": 9}

    async def names(viewer) -> list[list[str]]:
        sent, count = await interests.page_sent(viewer, me.id, **part)
        received, _ = await interests.page_received(viewer, me.id, status=None, **part)
        recipients, total = await interests.page_recipients(viewer, me.id, **part)
        assert (len(sent), len(recipients)) == (count, total)
        return [
            sorted(i.to_profile.user.full_name for i in sent),
            sorted(i.from_profile.user.full_name for i in received),
            sorted(p.user.full_name for p in recipients),
        ]

    assert await names(me.user) == [["Anu"]] * 3
    staff = await add_account(uow, centre, role=UserRole.ADMIN)
    assert await names(staff) == [["Anu", "Blocker", "Closed"]] * 3
    for status, count in (("accepted", 1), ("shortlisted", 0)):
        found = await interests.page_received(me.user, me.id, status=status, **part)
        assert (len(found[0]), found[1]) == (count, count)


async def test_every_list_has_pages(uow: UnitOfWork):
    centre = await add_centre(uow)
    me = await add_profile(uow, centre)
    for _ in range(3):
        await add_interest(uow, me, await add_profile(uow, centre))
    interests = uow.interests(Scope.centre(centre.id))
    for read in (
        lambda **part: interests.page_sent(me.user, me.id, **part),
        lambda **part: interests.page_recipients(me.user, me.id, **part),
        lambda **part: interests.page_pairs(status=None, **part),
    ):
        pages = [await read(page=page, page_size=2) for page in (1, 2, 3)]
        assert [(len(rows), total) for rows, total in pages] == [(2, 3), (1, 3), (0, 3)]
        assert len({row.id for rows, _ in pages for row in rows}) == 3

    rows = await interests.list_plain(sender_id=me.id, offset=1, limit=500)
    assert len(rows) == 2
    assert await interests.list_plain(recipient_id=me.id, offset=0, limit=5) == []


async def test_pairs_have_both_people_even_if_closed(uow: UnitOfWork):
    centre = await add_centre(uow)
    one = await add_profile(uow, centre, "One")
    two = await add_profile(uow, centre, "Two", {"is_active": False})
    await add_interest(uow, one, two)
    interests = uow.interests(Scope.centre(centre.id))
    [pair], total = await interests.page_pairs(status="accepted", page=1, page_size=9)
    names = (pair.from_profile.user.full_name, pair.to_profile.user.full_name)
    assert (names, total) == (("One", "Two"), 1)
    assert (await interests.page_pairs(status="rejected", page=1, page_size=9))[1] == 0


async def test_active_membership(uow: UnitOfWork):
    centre = await add_centre(uow)
    member, other = await add_account(uow, centre), await add_account(uow, centre)
    plan_id, now = uuid.uuid4(), datetime.now(UTC)
    await add_row(
        uow,
        MembershipPlanTemplate,
        id=plan_id,
        name="Gold",
        duration_months=3,
        base_price_inr=Decimal("999.50"),
        max_interests=7,
    )

    async def join(status: str) -> None:
        await add_row(
            uow,
            MemberSubscription,
            user_id=member.id,
            tenant_id=centre.id,
            plan_template_id=plan_id,
            price_paid_inr=Decimal("999.50"),
            starts_at=now,
            expires_at=now + timedelta(days=90),
            status=status,
        )

    await join("expired")
    await join("active")
    plans = uow.plans(Scope.centre(centre.id))
    membership = await plans.find_active_membership(member)
    assert membership.status.value == "active"
    assert membership.starts_at.date() == now.date()
    assert membership.plan_template.max_interests == 7
    assert await plans.find_active_membership(other) is None
    with pytest.raises((NotUnique, IntegrityError)):
        await join("active")
