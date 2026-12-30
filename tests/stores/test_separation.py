"""One centre can never read, change or delete another centre's records."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from app.models.profile import ProfileStatus
from app.models.user import UserRole
from app.stores import OutsideScope, Scope, UnitOfWork, interfaces
from tests.stores.builders import (
    add_account,
    add_block,
    add_centre,
    add_claim,
    add_interest,
    add_membership,
    add_plan,
    add_profile,
)

pytestmark = pytest.mark.asyncio


async def test_centres(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    centres = uow.centres(Scope.centre(mine.id))

    assert (await centres.get(mine.id)).id == mine.id
    assert await centres.get(other.id) is None
    assert await centres.count_active_members([other.id]) == {}
    with pytest.raises(OutsideScope):
        await centres.update(other, castes=["Taken over"])
    everyone = uow.centres(Scope.all_centres())
    assert (await everyone.get(other.id)).castes is None


async def test_looking_across_centres_must_be_chosen_openly(uow: UnitOfWork):
    mine = await add_centre(uow)
    centres = uow.centres(Scope.centre(mine.id))

    with pytest.raises(OutsideScope):
        await centres.list_page(is_active=None, page=1, page_size=20)
    with pytest.raises(OutsideScope):
        await centres.find_active_by_slug(mine.slug)
    with pytest.raises(OutsideScope):
        await centres.create(name="Another", slug="another")


async def test_accounts(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    accounts = uow.accounts(Scope.centre(mine.id))

    for centre_id in (other.id, None):
        with pytest.raises(OutsideScope):
            await accounts.create(
                tenant_id=centre_id,
                email="intruder@example.com",
                hashed_password="x",
                full_name="Intruder",
                role=UserRole.ADMIN,
            )

        with pytest.raises(OutsideScope):
            await accounts.create_member(
                tenant_id=centre_id,
                email="intruder@example.com",
                hashed_password="x",
                full_name="Intruder",
                role=UserRole.MEMBER,
                profile={},
            )

    theirs = await add_account(uow, other)
    own = await add_account(uow, mine)
    assert await accounts.get(theirs.id) is None
    assert (await accounts.get(own.id)).id == own.id
    members, total = await accounts.list_members(is_active=None, page=1, page_size=9)
    assert ([m.id for m in members], total) == ([own.id], 1)
    assert [a.id for a in await accounts.list_active(mine.id)] == [own.id]
    for centre_id in (other.id, None):
        assert await accounts.list_active(centre_id) == []
    colleague = await add_account(uow, mine, role=UserRole.ADMIN)
    await add_account(uow, other, role=UserRole.ADMIN)
    staff = await accounts.list_staff([mine.id, other.id])
    assert [a.id for a in staff] == [colleague.id]
    with pytest.raises(OutsideScope):
        await accounts.update(theirs, full_name="Taken over")


async def test_signing_in_must_look_across_centres_openly(uow: UnitOfWork):
    mine = await add_centre(uow)
    account = await add_account(uow, mine)
    accounts = uow.accounts(Scope.centre(mine.id))

    for attempt in (
        accounts.find_by_email(account.email),
        accounts.find_by_phone("+919100000001"),
        accounts.find_active_by_any_phone(["+919100000001"]),
        accounts.is_phone_in_use(["+919100000001"]),
        accounts.contacts_in_use([], ["+919100000001"]),
        accounts.add_session(user_id=account.id),
        accounts.find_session("hash"),
        accounts.end_session(None),
        accounts.end_all_sessions(account.id),
        accounts.add_password_reset(user_id=account.id),
        accounts.find_unused_password_reset("hash"),
        accounts.use_password_reset(None),
        accounts.is_avatar_of_another("avatar/x/1.jpg", account.id),
    ):
        with pytest.raises(OutsideScope):
            await attempt


async def test_profiles(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    own = await add_profile(uow, mine)
    theirs = await add_profile(uow, other, horoscope_key="horoscope/x/1.pdf")
    profiles = uow.profiles(Scope.centre(mine.id))

    assert await profiles.get(theirs.id) is None
    assert await profiles.find_by_account(theirs.user_id) is None
    assert await profiles.find_by_file("horoscope/x/1.pdf") is None
    assert await profiles.get_preference(theirs) is None
    assert await profiles.ids_by_account([theirs.user_id]) == {}
    assert sum((await profiles.count_by_status()).values()) == 1
    assert await profiles.count_since(theirs.created_at - timedelta(days=1)) == 1
    staff = await add_account(uow, mine, role=UserRole.ADMIN)
    assert not await profiles.is_reachable(theirs, staff)
    for filters in ({}, {"search": "name"}):
        found, total = await profiles.browse(staff, page=1, page_size=9, **filters)
        assert ([p.id for p in found], total) == ([own.id], 1)
    outsider = await add_account(uow, other, email="outsider@example.com")
    await uow.profiles(Scope.centre(other.id)).create(
        outsider, status=ProfileStatus.PENDING
    )
    assert await profiles.list_unapproved() == set()
    outsider = await add_account(uow, other)
    for attempt in (
        uow.profiles(Scope.all_centres()).list_unapproved(),
        profiles.update(theirs, caste="Taken over"),
        profiles.update_if(theirs, theirs.status, caste="Taken over"),
        profiles.save_preference(theirs, age_min=20),
        profiles.create(outsider),
        uow.accounts(Scope.centre(mine.id)).delete(theirs.user),
        uow.profiles(Scope.all_centres()).browse(staff, page=1, page_size=9),
        uow.profiles(Scope.all_centres()).count_by_status(),
        uow.profiles(Scope.all_centres()).count_since(theirs.created_at),
    ):
        with pytest.raises(OutsideScope):
            await attempt


async def test_likely_duplicates(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    same = {"date_of_birth": date(2000, 8, 9)}
    own, _ = await add_profile(uow, mine, **same), await add_profile(uow, other, **same)
    assert await uow.profiles(Scope.centre(mine.id)).find_alike(own) == []


async def test_staff_notes(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    member = await add_profile(uow, other)
    theirs = await uow.staff_notes(Scope.centre(other.id)).add(
        member, author_id=member.user_id, body="Calls after six"
    )
    notes = uow.staff_notes(Scope.centre(mine.id))
    assert await notes.get(theirs.id) is None
    assert await notes.list_about(member) == []
    for attempt in (
        notes.delete(theirs),
        notes.add(member, author_id=member.user_id, body="x"),
    ):
        with pytest.raises(OutsideScope):
            await attempt
    with pytest.raises(OutsideScope):
        uow.staff_notes(Scope.all_centres())


async def test_payments(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    member, plan = await add_account(uow, other), await add_plan(uow)
    theirs = await add_claim(uow, member, plan, reference="432100001234", proof_key="p")
    payments = uow.payments(Scope.centre(mine.id))
    assert await payments.get(theirs.id) is None
    assert await payments.list_of(member.id) == []
    assert await payments.list_like(theirs) == []
    assert await payments.page_waiting(page=1, page_size=9) == ([], 0)
    assert not await payments.is_proof("p")
    await payments.remove_all_of(member.id)
    assert await uow.payments(Scope.centre(other.id)).get(theirs.id)
    for attempt in (
        payments.add(member, plan_template_id=plan.id, price_inr=1),
        payments.decide(theirs, note="Taken over"),
        uow.payments(Scope.all_centres()).page_waiting(page=1, page_size=9),
    ):
        with pytest.raises(OutsideScope):
            await attempt


async def test_finding_and_saving(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    me, them = await add_profile(uow, mine), await add_profile(uow, other)
    friend = await add_profile(uow, other)
    await uow.saved(Scope.centre(other.id)).add(them, friend)

    found = uow.profiles(Scope.centre(mine.id)).list_open
    seen = await found(them.user, gender=None, caste=None)
    assert [p.id for p in seen] == [me.id]
    saved = uow.saved(Scope.centre(mine.id))
    assert await saved.list_of(them) == []
    for attempt in (
        saved.add(me, them),
        saved.add(them, me),
        saved.remove(them, friend.id),
    ):
        with pytest.raises(OutsideScope):
            await attempt
    with pytest.raises(OutsideScope):
        uow.saved(Scope.all_centres())
    with pytest.raises(OutsideScope):
        await uow.profiles(Scope.all_centres()).list_open(
            me.user, gender=None, caste=None
        )


async def test_interests(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    one, two = await add_profile(uow, other), await add_profile(uow, other)
    theirs = await add_interest(uow, one, two)
    interests = uow.interests(Scope.centre(mine.id))
    part = {"page": 1, "page_size": 9}

    assert await interests.get(theirs.id) is None
    assert await interests.find(one.id, two.id) is None
    assert await interests.accepted_among(one.id, [two.id]) == set()
    assert await interests.count_sent_since(one.id, theirs.created_at) == 0
    assert await interests.list_plain(sender_id=one.id, offset=0, limit=9) == []
    assert await interests.page_sent(one.user, one.id, status=None, **part) == ([], 0)
    assert await interests.page_received(two.user, two.id, status=None, **part) == (
        [],
        0,
    )
    assert await interests.page_recipients(one.user, one.id, **part) == ([], 0)
    assert await interests.page_pairs(status=None, **part) == ([], 0)
    assert await interests.page_stage("accepted", None, **part) == ([], 0)
    for attempt in (
        interests.update(theirs, note="Taken over"),
        interests.delete(theirs),
        interests.create(
            tenant_id=other.id, from_profile_id=two.id, to_profile_id=one.id
        ),
        uow.interests(Scope.all_centres()).page_pairs(status=None, **part),
        uow.interests(Scope.all_centres()).page_stage("accepted", None, **part),
    ):
        with pytest.raises(OutsideScope):
            await attempt


async def test_plans_and_memberships(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    member, plan = await add_account(uow, other), await add_plan(uow)
    now = datetime.now(UTC)
    theirs = await add_membership(uow, member, plan, expires_at=now)
    price = {"price": Decimal(1), "is_active": True}
    await uow.plans(Scope.centre(other.id)).save_price(plan, **price)
    plans = uow.plans(Scope.centre(mine.id))

    assert await plans.list_prices() == {}
    assert await plans.find_active_membership(member) is None
    assert await plans.get_membership(theirs.id) is None
    assert await plans.latest_memberships([member.id]) == {}
    assert await plans.list_members_with_plan() == set()
    dates = now - timedelta(1), now + timedelta(1)
    assert await plans.count_ending(*dates) == 0
    assert await plans.list_ending(*dates, page=1, page_size=9) == []
    for search in (None, member.full_name):
        page = await plans.page_memberships(page=1, page_size=9, search=search)
        assert page == ([], 0)
    everywhere = uow.plans(Scope.all_centres())
    for attempt in (
        plans.update_membership(theirs, notes="Taken over"),
        plans.create_membership(user_id=member.id, tenant_id=other.id),
        plans.create_plan(name="Mine"),
        plans.update_plan(plan, name="Mine"),
        plans.end_overdue(now),
        plans.mark_ending_soon(now, now),
        everywhere.list_prices(),
        everywhere.list_members_with_plan(),
        everywhere.count_ending(now, now),
        everywhere.save_price(plan, **price),
        everywhere.page_memberships(page=1, page_size=9),
    ):
        with pytest.raises(OutsideScope):
            await attempt


async def test_blocks_reports_and_activity(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    one, two = await add_profile(uow, other), await add_profile(uow, other)
    await add_block(uow, one, two)
    fields = {"tenant_id": other.id, "reason": "other", "status": "open"}
    report = await uow.safety(Scope.centre(other.id)).add_report(**fields)
    centre = Scope.centre(mine.id)
    safety = uow.safety(centre)

    assert await safety.find_block(one.user_id, two.user_id) is None
    assert await safety.list_blocks(one.user_id) == []
    assert await safety.get_report(report.id) is None
    assert await safety.page_reports(page=1, page_size=9) == ([], 0)
    assert await uow.accounts(centre).get_names([one.user_id]) == {}
    await safety.remove_block(one.user_id, two.user_id)
    await safety.remove_blocks_with(one.user_id)
    everywhere = uow.safety(Scope.all_centres())
    assert await everywhere.find_block(one.user_id, two.user_id)
    assert await uow.plans(centre).clear_notes(one.user_id) is False

    for attempt in (
        safety.add_block(one.user, two.user),
        safety.add_report(**fields),
        safety.update_report(report, status="dismissed"),
        uow.profiles(centre).delete(one),
        uow.activity(centre).add(tenant_id=other.id, action="x"),
        uow.activity(centre).page(
            ["x"], since=datetime.now(UTC), page=1, page_size=9, centre_id=mine.id
        ),
        uow.accounts(centre).delete_sign_ins(one.user_id),
        uow.accounts(centre).list_awaiting_erasure(datetime.now(UTC)),
    ):
        with pytest.raises(OutsideScope):
            await attempt
    with pytest.raises(OutsideScope):
        uow.devices(centre)


async def test_announcements(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    theirs = await uow.announcements(Scope.centre(other.id)).add(title="A", body="b")
    announcements = uow.announcements(Scope.centre(mine.id))
    assert await announcements.get(theirs.id) is None
    assert await announcements.list_page(page=1, page_size=9) == ([], 0)
    # The centre comes from the scope alone, so it cannot be named wrongly.
    assert (await announcements.add(title="A", body="b")).tenant_id == mine.id
    with pytest.raises(OutsideScope):
        await announcements.delete(theirs)
    with pytest.raises(OutsideScope):
        uow.announcements(Scope.all_centres())


def test_every_operation_is_considered():
    """An operation missing above must be tried there, or be harmless."""
    harmless = {
        "PlanStore": {
            # Every centre may read the platform's plans.
            "list_plans",
            "get_plan",
            "find_plan_lasting",
        },
        # Needs all centres before anything else, which is tested.
        "DeviceStore": {"register", "forget", "forget_all", "list_for"},
        "UnitOfWork": {"savepoint"},
    }
    tried = Path(__file__).read_text(encoding="utf-8").split("def test_every_")[0]
    for name, store in vars(interfaces).items():
        if name.endswith(("Store", "UnitOfWork")):
            missing = {
                operation
                for operation in vars(store)
                if operation[0] != "_" and f".{operation}(" not in tried
            }
            assert missing == harmless.get(name, set()), name
