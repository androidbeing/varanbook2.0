"""What every version of ProfileStore must do."""

import uuid
from datetime import UTC, date, datetime

import pytest

from app.models.partner_preference import PartnerPreference
from app.models.profile import UNAPPROVED, Profile, ProfileStatus
from app.models.refresh_token import RefreshToken
from app.models.safety import MemberBlock, MemberReport
from app.models.shortlist import Shortlist
from app.models.user import User, UserRole
from app.stores import NotUnique, Scope, UnitOfWork
from tests.stores.builders import (
    add_account,
    add_block,
    add_centre,
    add_interest,
    add_profile,
    add_row,
    add_session,
    count_rows,
)

pytestmark = pytest.mark.asyncio

NOW = datetime(2026, 12, 24, 3, 9, tzinfo=UTC)


async def _names(uow: UnitOfWork, viewer: User, centre, **filters) -> list[str]:
    found, total = await uow.profiles(Scope.centre(centre.id)).browse(
        viewer, page=1, page_size=50, **filters
    )
    assert total == len(found)
    return sorted(profile.user.full_name for profile in found)


# ── One profile ───────────────────────────────────────────────────────────────
async def test_create_find_and_update(uow: UnitOfWork):
    centre = await add_centre(uow)
    profiles = uow.profiles(Scope.centre(centre.id))
    created = await add_profile(uow, centre, "Anu", city="Madurai")

    assert created.created_at and created.country == "India"
    updated = await profiles.update(
        created, city=None, date_of_birth=date(1999, 1, 31), photo_keys=["a", "ஆ"]
    )
    for seen in (
        updated,
        await profiles.get(created.id),
        await profiles.find_by_account(created.user_id),
    ):
        assert (seen.id, seen.user.full_name) == (created.id, "Anu")
        assert (seen.city, seen.date_of_birth) == (None, date(1999, 1, 31))
        assert (seen.photo_keys, seen.photo_visible) == (["a", "ஆ"], False)
    assert await profiles.get(uuid.uuid4()) is None


async def test_one_profile_for_each_account(uow: UnitOfWork):
    centre = await add_centre(uow)
    profile = await add_profile(uow, centre)
    with pytest.raises(NotUnique):
        await uow.profiles(Scope.centre(centre.id)).create(profile.user)


async def test_find_by_file(uow: UnitOfWork):
    centre = await add_centre(uow)
    photo, horoscope = "profile_photo/c/a_1.jpg", "horoscope/c/h.pdf"
    one = await add_profile(uow, centre, photo_keys=["profile_photo/c/b.jpg", photo])
    two = await add_profile(uow, centre, horoscope_key=horoscope)
    profiles = uow.profiles(Scope.all_centres())

    assert (await profiles.find_by_file(photo)).id == one.id
    assert (await profiles.find_by_file(horoscope)).id == two.id
    for other in ("profile_photo/c", "profile_photo/c/aX1.jpg", "*", "%", 'a"b', "\\"):
        assert await profiles.find_by_file(other) is None


async def test_avatar_of_another(uow: UnitOfWork):
    account = await add_account(uow, await add_centre(uow), avatar_key="avatar/1.jpg")
    accounts = uow.accounts(Scope.all_centres())
    assert await accounts.is_avatar_of_another("avatar/1.jpg", uuid.uuid4())
    assert not await accounts.is_avatar_of_another("avatar/1.jpg", account.id)
    assert not await accounts.is_avatar_of_another("avatar/2.jpg", account.id)


async def test_accounts_are_found_by_a_number_on_the_profile(uow: UnitOfWork):
    centre = await add_centre(uow)
    profile = await add_profile(uow, centre, mobile="+919100000001")
    accounts = uow.accounts(Scope.all_centres())
    forms = ["+919100000001", "919100000001"]

    assert (await accounts.find_active_by_any_phone(forms)).id == profile.user_id
    assert await accounts.is_phone_in_use(forms)
    known = await accounts.contacts_in_use([], [*forms, "+919100000002"])
    assert known == {"+919100000001"}
    owner = await add_account(uow, centre, phone="919100000001")
    assert (await accounts.find_active_by_any_phone(forms)).id == owner.id


# ── Browsing ──────────────────────────────────────────────────────────────────
async def test_member_browses_open_accounts_but_not_their_own(uow: UnitOfWork):
    centre = await add_centre(uow)
    me = await add_profile(uow, centre, "Me")
    await add_profile(uow, centre, "Anu")
    await add_profile(uow, centre, "Closed", {"is_active": False})
    assert await _names(uow, me.user, centre) == ["Anu"]
    assert await _names(uow, me.user, centre, search="e") == []


async def test_staff_browse_closed_accounts_until_deletion(uow: UnitOfWork):
    centre = await add_centre(uow)
    staff = await add_account(uow, centre, role=UserRole.ADMIN)
    await add_profile(uow, centre, "Anu")
    await add_profile(uow, centre, "Closed", {"is_active": False})
    gone = {"is_active": False, "deletion_requested_at": NOW}
    await add_profile(uow, centre, "Leaving", gone)
    assert await _names(uow, staff, centre) == ["Anu", "Closed"]


async def test_browsing_follows_changes_to_the_account(uow: UnitOfWork):
    centre = await add_centre(uow)
    me, anu = await add_profile(uow, centre), await add_profile(uow, centre, "Anu")
    accounts = uow.accounts(Scope.centre(centre.id))

    account = await accounts.update(anu.user, full_name="Anu Devi")
    assert await _names(uow, me.user, centre, search="devi") == ["Anu Devi"]
    account = await accounts.update(account, is_active=False)
    assert await _names(uow, me.user, centre) == []
    await accounts.update(account, is_active=True)
    assert await _names(uow, me.user, centre) == ["Anu Devi"]


async def test_filters(uow: UnitOfWork):
    centre = await add_centre(uow)
    me = await add_profile(uow, centre, "Me")
    await add_profile(uow, centre, "Anu", city="Chennai", dhosam="none", caste="O'Neil")
    await add_profile(uow, centre, "Ravi", gender="male", city="West Chennai")
    await add_profile(uow, centre, "Unset", gender=None)
    await add_profile(uow, centre, "Draft", status=ProfileStatus.DRAFT)

    async def names(**filters) -> list[str]:
        return await _names(uow, me.user, centre, **filters)

    assert await names() == ["Anu", "Draft", "Ravi", "Unset"]
    assert await names(status="active", gender="female") == ["Anu"]
    assert await names(gender="male") == ["Ravi"]
    assert await names(caste="O'Neil", dhosam="none") == ["Anu"]
    assert await names(caste="Neil") == []
    assert await names(dhosam="back\\slash") == []
    assert await names(city="chennai") == ["Anu", "Ravi"]
    assert await names(city="chennai", search="av", gender="male") == ["Ravi"]


async def test_blocks_hide_both_members(uow: UnitOfWork):
    centre = await add_centre(uow)
    me = await add_profile(uow, centre, "Me")
    anu, banu = await add_profile(uow, centre, "Anu"), await add_profile(uow, centre)
    chitra = await add_profile(uow, centre, "Chitra")
    await add_block(uow, me, anu)
    await add_block(uow, banu, me)
    assert await _names(uow, me.user, centre) == ["Chitra"]

    profiles = uow.profiles(Scope.centre(centre.id))
    staff = await add_account(uow, centre, role=UserRole.ADMIN)
    for other, reachable in ((anu, False), (banu, False), (chitra, True)):
        assert await profiles.is_reachable(other, me.user) is reachable
        assert await profiles.is_reachable(other, staff)


async def test_closed_accounts_are_reachable_only_by_staff(uow: UnitOfWork):
    centre = await add_centre(uow)
    me = await add_profile(uow, centre)
    staff = await add_account(uow, centre, role=UserRole.ADMIN)
    closed = await add_profile(uow, centre, "Closed", {"is_active": False})
    leaving = await add_profile(uow, centre, "L", {"deletion_requested_at": NOW})
    profiles = uow.profiles(Scope.centre(centre.id))
    assert not await profiles.is_reachable(closed, me.user)
    assert await profiles.is_reachable(closed, staff)
    assert not await profiles.is_reachable(leaving, staff)


async def test_pages(uow: UnitOfWork):
    centre = await add_centre(uow)
    staff = await add_account(uow, centre, role=UserRole.ADMIN)
    ids = {(await add_profile(uow, centre, city="Salem")).id for _ in range(5)}
    profiles = uow.profiles(Scope.centre(centre.id))
    for filters in ({}, {"city": "salem"}):
        seen = []
        for page in (1, 2, 3, 4):
            found, total = await profiles.browse(
                staff, page=page, page_size=2, **filters
            )
            assert total == 5
            seen.append([p.id for p in found])
        assert [len(page) for page in seen] == [2, 2, 1, 0]
        assert {i for page in seen for i in page} == ids


# ── Preferences and removal ────────────────────────────────────────
async def test_preference_is_created_once(uow: UnitOfWork):
    centre = await add_centre(uow)
    profile = await add_profile(uow, centre)
    profiles = uow.profiles(Scope.centre(centre.id))
    assert await profiles.get_preference(profile) is None
    first = await profiles.save_preference(profile, age_min=20, castes=["ஐயர்"])
    again = await profiles.save_preference(profile, age_min=None, castes=["Iyer"])
    kept = await profiles.get_preference(profile)
    assert first.id == again.id == kept.id
    assert (kept.age_min, kept.castes) == (None, ["Iyer"])


async def test_deleting_an_account_removes_what_belongs_to_it(uow: UnitOfWork):
    centre = await add_centre(uow)
    me, other = await add_profile(uow, centre), await add_profile(uow, centre)
    await uow.profiles(Scope.centre(centre.id)).save_preference(me, age_min=20)
    await add_interest(uow, me, other)
    await add_interest(uow, other, me)
    await add_block(uow, other, me)
    await add_session(uow, me.user, "mine")
    await add_session(uow, other.user, "theirs")
    await add_row(
        uow,
        MemberReport,
        tenant_id=centre.id,
        reporter_user_id=me.user_id,
        reported_user_id=other.user_id,
        reason="fake",
        status="open",
    )
    await uow.accounts(Scope.centre(centre.id)).delete(me.user)

    for model, left in (
        (User, 1),
        (Profile, 1),
        (RefreshToken, 1),
        (MemberReport, 1),
        (PartnerPreference, 0),
        (Shortlist, 0),
        (MemberBlock, 0),
    ):
        assert await count_rows(uow, model) == left, model


# ── Approval ──────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("status", UNAPPROVED)
async def test_unapproved_people_are_reachable_only_by_staff(
    uow: UnitOfWork, status: ProfileStatus
):
    centre = await add_centre(uow)
    me = await add_profile(uow, centre, "Me")
    staff = await add_account(uow, centre, role=UserRole.ADMIN)
    waiting = await add_profile(uow, centre, "Waiting", status=status)
    await add_interest(uow, me, waiting)
    await add_interest(uow, waiting, me)

    assert await _names(uow, me.user, centre) == []
    assert await _names(uow, me.user, centre, status=status) == []
    assert await _names(uow, me.user, centre, search="wait") == []
    assert await _names(uow, staff, centre, status=status) == ["Waiting"]
    profiles = uow.profiles(Scope.centre(centre.id))
    assert not await profiles.is_reachable(waiting, me.user)
    assert await profiles.is_reachable(waiting, staff)
    interests, part = uow.interests(Scope.centre(centre.id)), {"page": 1}
    part["page_size"] = 9
    assert await interests.page_sent(me.user, me.id, status=None, **part) == ([], 0)
    assert await interests.page_recipients(me.user, me.id, **part) == ([], 0)
    assert await interests.page_received(me.user, me.id, status=None, **part) == ([], 0)


async def test_oldest_first(uow: UnitOfWork):
    centre = await add_centre(uow)
    staff = await add_account(uow, centre, role=UserRole.ADMIN)
    for day, name in enumerate(("One", "Two", "Three"), 1):
        created = NOW.replace(day=day)
        await add_profile(uow, centre, name, city="Salem", created_at=created)
    profiles = uow.profiles(Scope.centre(centre.id))

    for filters in ({}, {"city": "salem"}):
        found = []
        for page in (1, 2):
            some, total = await profiles.browse(
                staff, page=page, page_size=2, oldest_first=True, **filters
            )
            assert total == 3
            found += [p.user.full_name for p in some]
        assert found == ["One", "Two", "Three"]


async def test_only_the_first_decision_is_saved(uow: UnitOfWork):
    centre = await add_centre(uow)
    waiting = await add_profile(uow, centre, status=ProfileStatus.PENDING)
    staff = await add_account(uow, centre, role=UserRole.ADMIN)
    profiles = uow.profiles(Scope.centre(centre.id))
    seen_by_another = await profiles.get(waiting.id)

    decided = await profiles.update_if(
        waiting,
        ProfileStatus.PENDING,
        status=ProfileStatus.ACTIVE,
        reviewed_by_id=staff.id,
        reviewed_at=NOW,
    )
    assert (decided.status, decided.user.id) == (ProfileStatus.ACTIVE, waiting.user_id)
    late = await profiles.update_if(
        seen_by_another, ProfileStatus.PENDING, status=ProfileStatus.DECLINED
    )
    assert late is None
    saved = await profiles.get(waiting.id)
    assert (saved.status, saved.reviewed_by_id) == (ProfileStatus.ACTIVE, staff.id)
    assert saved.reviewed_at.replace(tzinfo=UTC) == NOW

    # The decision outlives the account of whoever made it.
    await uow.accounts(Scope.centre(centre.id)).delete(staff)
    saved = await profiles.update(await profiles.get(waiting.id), city="Salem")
    assert (saved.status, saved.reviewed_by_id) == (ProfileStatus.ACTIVE, None)
