"""What every version of AccountStore must do."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.models.profile import Gender, Profile
from app.models.user import UserRole
from app.stores import NotUnique, Scope, UnitOfWork
from tests.stores.builders import add_account, add_centre, add_session, count_rows

pytestmark = pytest.mark.asyncio

NOW = datetime(2026, 12, 24, 3, 9, tzinfo=UTC)


async def test_account_phone_is_unique_but_may_be_blank(uow: UnitOfWork):
    centre = await add_centre(uow)
    first = await add_account(uow, centre, phone=None)
    await add_account(uow, centre, phone=None)
    await add_account(uow, centre, phone="+919100000009")
    assert first.phone is None
    with pytest.raises(NotUnique):
        await add_account(uow, centre, phone="+919100000009")


async def test_find_by_email_or_phone(uow: UnitOfWork):
    accounts = uow.accounts(Scope.all_centres())
    centre = await add_centre(uow)
    account = await add_account(
        uow, centre, email="o'neil@example.com", phone="+919100000001", is_active=False
    )
    assert (await accounts.get(account.id)).id == account.id
    assert (await accounts.find_by_email("o'neil@example.com")).id == account.id
    assert (await accounts.find_by_phone("+919100000001")).id == account.id
    assert await accounts.get(uuid.uuid4()) is None
    for odd in ("", "x' OR 'a'='a", "back\\slash"):
        assert await accounts.find_by_email(odd) is None
        assert await accounts.find_by_phone(odd) is None
        assert await accounts.find_active_by_any_phone([odd]) is None


async def test_any_form_of_a_phone_finds_the_active_account(uow: UnitOfWork):
    accounts = uow.accounts(Scope.all_centres())
    centre = await add_centre(uow)
    account = await add_account(uow, centre, phone="919100000001")
    forms = ["+919100000001", "919100000001"]

    assert (await accounts.find_active_by_any_phone(forms)).id == account.id
    assert await accounts.is_phone_in_use(forms)
    await accounts.update(account, is_active=False)
    assert await accounts.find_active_by_any_phone(forms) is None
    assert await accounts.is_phone_in_use(forms)
    assert not await accounts.is_phone_in_use(["+919100000002"])
    wanted = [f"{n}@example.com" for n in range(400)]  # more than one question holds
    await add_account(uow, centre, email=wanted[-1])
    in_use = await accounts.contacts_in_use(wanted, forms)
    assert in_use == {wanted[-1], "919100000001"}
    assert await accounts.contacts_in_use([], []) == set()


async def test_update_is_stored(uow: UnitOfWork):
    centre = await add_centre(uow)
    accounts = uow.accounts(Scope.centre(centre.id))
    account = await add_account(uow, centre)
    updated = await accounts.update(account, full_name="New", phone="+919100000001")
    stored = await accounts.get(account.id)
    for seen in (updated, stored):
        assert (seen.full_name, seen.phone) == ("New", "+919100000001")

    other = await add_account(uow, centre)
    with pytest.raises(NotUnique):
        await accounts.update(other, phone="+919100000001")


async def test_member_pages_are_in_name_order(uow: UnitOfWork):
    centre = await add_centre(uow)
    for name in ("Chitra", "Anu", "Banu"):
        await add_account(uow, centre, full_name=name)
    await add_account(uow, centre, full_name="Closed", is_active=False)
    await add_account(uow, centre, full_name="Leaving", deletion_requested_at=NOW)
    await add_account(uow, centre, full_name="Staff", role=UserRole.ADMIN)
    accounts = uow.accounts(Scope.centre(centre.id))

    async def names(is_active: bool | None, page: int) -> tuple[list[str], int]:
        members, total = await accounts.list_members(
            is_active=is_active, page=page, page_size=2
        )
        return [m.full_name for m in members], total

    assert await names(True, 1) == (["Anu", "Banu"], 3)
    assert await names(True, 2) == (["Chitra"], 3)
    assert await names(None, 2) == (["Chitra", "Closed"], 4)
    assert await names(False, 1) == (["Closed"], 1)


async def test_active_accounts_of_the_platform_itself(uow: UnitOfWork):
    accounts = uow.accounts(Scope.all_centres())
    await add_account(uow, await add_centre(uow))
    admin = await accounts.create(
        email="admin@example.com",
        hashed_password="x",
        full_name="Admin",
        role=UserRole.SUPER_ADMIN,
    )
    assert [a.id for a in await accounts.list_active(None)] == [admin.id]


async def test_active_staff_of_a_centre(uow: UnitOfWork):
    centre = await add_centre(uow)
    staff = await add_account(uow, centre, role=UserRole.ADMIN)
    await add_account(uow, centre, role=UserRole.ADMIN, is_active=False)
    member = await add_account(uow, centre, muted_alerts=["plan"])
    accounts = uow.accounts(Scope.centre(centre.id))
    found = await accounts.list_active(centre.id, role=UserRole.ADMIN)
    assert [a.id for a in found] == [staff.id]
    # What a person switched off is kept.
    assert (await accounts.get(member.id)).muted_alerts == ["plan"]
    assert (await accounts.update(member, muted_alerts=None)).muted_alerts is None


async def test_sessions(uow: UnitOfWork):
    accounts = uow.accounts(Scope.all_centres())
    centre = await add_centre(uow)
    mine, other = await add_account(uow, centre), await add_account(uow, centre)
    for account, token in ((mine, "one"), (mine, "two"), (other, "three")):
        await add_session(uow, account, token)

    async def ended() -> list[bool]:
        return [
            (await accounts.find_session(t)).is_revoked for t in ("one", "two", "three")
        ]

    assert await accounts.find_session("unknown") is None
    assert (await accounts.find_session("one")).user_id == mine.id
    assert await ended() == [False, False, False]
    await accounts.end_session(await accounts.find_session("one"), last_used_at=NOW)
    assert await ended() == [True, False, False]
    await accounts.end_all_sessions(mine.id)
    assert await ended() == [True, True, False]


async def test_password_reset_is_found_until_used(uow: UnitOfWork):
    accounts = uow.accounts(Scope.all_centres())
    account = await add_account(uow, await add_centre(uow))
    await accounts.add_password_reset(
        user_id=account.id, token_hash="hash", expires_at=NOW + timedelta(hours=1)
    )
    reset = await accounts.find_unused_password_reset("hash")
    assert reset.user_id == account.id
    await accounts.use_password_reset(reset)
    assert await accounts.find_unused_password_reset("hash") is None


async def test_savepoint_undoes_only_its_own_changes(uow: UnitOfWork):
    accounts = uow.accounts(Scope.all_centres())
    centre = await add_centre(uow)
    await add_account(uow, centre, email="kept@example.com")

    with pytest.raises(NotUnique):
        async with uow.savepoint():
            await add_account(uow, centre, email="undone@example.com")
            await add_account(uow, centre, email="kept@example.com")
    async with uow.savepoint():
        await add_account(uow, centre, email="later@example.com")

    assert await accounts.find_by_email("kept@example.com")
    assert await accounts.find_by_email("undone@example.com") is None
    assert await accounts.find_by_email("later@example.com")


async def test_a_member_is_created_with_a_profile_or_not_at_all(uow: UnitOfWork):
    centre = await add_centre(uow)
    accounts = uow.accounts(Scope.centre(centre.id))
    fields = {
        "tenant_id": centre.id,
        "email": "anu@example.com",
        "hashed_password": "x",
        "full_name": "Anu",
        "role": UserRole.MEMBER,
        "profile": {"gender": Gender.FEMALE, "mobile": "+919100000001"},
    }
    member = await accounts.create_member(**fields)
    profile = await uow.profiles(Scope.centre(centre.id)).find_by_account(member.id)
    assert (profile.user.full_name, profile.mobile) == ("Anu", "+919100000001")
    with pytest.raises(NotUnique):
        async with uow.savepoint():
            await accounts.create_member(**fields)
    assert await count_rows(uow, Profile) == 1
