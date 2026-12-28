"""What the staff's pages ask of every database."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.models.membership_plan import SubscriptionStatus
from app.models.profile import Gender, ProfileStatus
from app.models.staff_note import StaffNote
from app.models.user import UserRole
from app.stores import OutsideScope, Scope, UnitOfWork
from tests.stores.builders import (
    add_account,
    add_centre,
    add_membership,
    add_plan,
    add_profile,
    count_rows,
)

pytestmark = pytest.mark.asyncio

NOW = datetime(2026, 12, 28, 9, 0, tzinfo=UTC)


async def test_counting_profiles(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    profiles = uow.profiles(Scope.centre(mine.id))
    assert await profiles.count_by_status() == {}
    for days, status in (
        (1, ProfileStatus.ACTIVE),
        (2, ProfileStatus.ACTIVE),
        (40, ProfileStatus.MATCHED),
    ):
        await add_profile(
            uow, mine, status=status, created_at=NOW - timedelta(days=days)
        )
    await add_profile(uow, other, created_at=NOW)

    assert await profiles.count_by_status() == {
        ProfileStatus.ACTIVE: 2,
        ProfileStatus.MATCHED: 1,
    }
    assert await profiles.count_since(NOW - timedelta(days=30)) == 2


async def test_staff_search_by_phone_and_leave_people_out(uow: UnitOfWork):
    centre = await add_centre(uow)
    staff = await add_account(uow, centre, role=UserRole.ADMIN)
    anu = await add_profile(uow, centre, "Anu", mobile="+919876543210")
    bala = await add_profile(uow, centre, "Bala", gender=Gender.MALE)
    profiles = uow.profiles(Scope.centre(centre.id))

    async def found(viewer, **filters) -> list[str]:
        people, total = await profiles.browse(viewer, page=1, page_size=9, **filters)
        assert total == len(people)
        return sorted(p.user.full_name for p in people)

    assert await found(staff, search="98765 43210") == ["Anu"]
    assert await found(bala.user, search="98765 43210") == []
    assert await found(staff, without_accounts={anu.user_id}) == ["Bala"]
    assert await found(staff, without_accounts=[anu.user_id, bala.user_id]) == []
    assert await profiles.ids_by_account([anu.user_id, staff.id]) == {
        anu.user_id: anu.id
    }


async def test_find_alike(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    born = date(2000, 8, 9)
    new = await add_profile(uow, mine, "Kavitha R", date_of_birth=born)
    old = await add_profile(uow, mine, "kavitha Ramesh", date_of_birth=born)
    await add_profile(uow, mine, "Kavya R", date_of_birth=born)
    await add_profile(uow, mine, "Kavitha R", date_of_birth=date(2001, 8, 9))
    await add_profile(uow, other, "Kavitha R", date_of_birth=born)
    unknown = await add_profile(uow, mine, "Kavitha R")
    profiles = uow.profiles(Scope.centre(mine.id))

    assert [p.id for p in await profiles.find_alike(new)] == [old.id]
    assert await profiles.find_alike(unknown) == []


async def test_memberships_for_a_list(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    plan = await add_plan(uow, name="Gold")
    one, two, three = [await add_account(uow, mine) for _ in range(3)]
    theirs = await add_account(uow, other)
    await add_membership(uow, one, plan, expires_at=NOW + timedelta(days=3))
    for days in (9, 90):
        await add_membership(
            uow,
            one,
            plan,
            status=SubscriptionStatus.EXPIRED,
            expires_at=NOW - timedelta(days=days),
        )
        await add_membership(
            uow,
            two,
            plan,
            status=SubscriptionStatus.CANCELLED,
            expires_at=NOW - timedelta(days=days),
        )
    await add_membership(uow, theirs, plan, expires_at=NOW + timedelta(days=3))
    plans = uow.plans(Scope.centre(mine.id))

    latest = await plans.latest_memberships([one.id, two.id, three.id, theirs.id])
    assert set(latest) == {one.id, two.id}
    assert latest[one.id].status == SubscriptionStatus.ACTIVE
    assert latest[one.id].plan_template.name == "Gold"
    ended = latest[two.id].expires_at.replace(tzinfo=UTC)
    assert ended == NOW - timedelta(days=9)
    assert await plans.latest_memberships([]) == {}
    assert await plans.list_members_with_plan() == {one.id}
    assert await plans.count_ending(NOW, NOW + timedelta(days=4)) == 1
    assert await plans.count_ending(NOW, NOW + timedelta(days=3)) == 0
    sooner = await add_account(uow, mine)
    await add_membership(uow, sooner, plan, expires_at=NOW + timedelta(days=1))
    soon = {"start": NOW, "end": NOW + timedelta(days=4), "page_size": 1}
    ending = [
        m.user_id
        for page in (1, 2, 3)
        for m in await plans.list_ending(**soon, page=page)
    ]
    assert ending == [sooner.id, one.id]


async def test_staff_notes(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    author = await add_account(uow, mine, role=UserRole.ADMIN)
    person, someone = await add_profile(uow, mine), await add_profile(uow, mine)
    theirs = await add_profile(uow, other)
    notes = uow.staff_notes(Scope.centre(mine.id))
    first = await notes.add(person, author_id=author.id, body="அப்பா")
    await notes.add(someone, author_id=author.id, body="Other")
    kept = await uow.staff_notes(Scope.centre(other.id)).add(
        theirs, author_id=author.id, body="Theirs"
    )

    assert [n.body for n in await notes.list_about(person)] == ["அப்பா"]
    assert await notes.list_about(theirs) == []
    assert await notes.get(kept.id) is None
    for attempt in (
        notes.delete(kept),
        notes.add(theirs, author_id=author.id, body="Taken over"),
    ):
        with pytest.raises(OutsideScope):
            await attempt
    await notes.delete(await notes.get(first.id))
    assert await notes.list_about(person) == []

    # The notes go with the member.
    await uow.profiles(Scope.centre(mine.id)).delete(someone)
    assert await count_rows(uow, StaffNote) == 1


async def test_oldest_reports_first(uow: UnitOfWork):
    centre = await add_centre(uow)
    one, two = await add_account(uow, centre), await add_account(uow, centre)
    safety = uow.safety(Scope.centre(centre.id))
    for days in (2, 1):
        await safety.add_report(
            tenant_id=centre.id,
            reporter_user_id=one.id,
            reported_user_id=two.id,
            reason=f"{days}",
            status="open",
            created_at=NOW - timedelta(days=days),
        )
    for oldest, reasons in ((True, ["2", "1"]), (False, ["1", "2"])):
        found, _ = await safety.page_reports(page=1, page_size=9, oldest_first=oldest)
        assert [r.reason for r in found] == reasons
