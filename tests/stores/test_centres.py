"""What every version of CentreStore must do."""

import uuid

import pytest

from app.models.user import UserRole
from app.stores import NotUnique, Scope, UnitOfWork
from tests.stores.builders import add_account, add_centre

pytestmark = pytest.mark.asyncio


async def test_create_and_find(uow: UnitOfWork):
    centres = uow.centres(Scope.all_centres())
    created = await add_centre(uow, slug="one-of-a-kind", castes=["ஐயர்", "Nadar"])

    # Values that the database fills in are present.
    assert created.id and created.created_at and created.updated_at
    assert (created.is_active, created.caste_locked) == (True, False)
    assert (created.plan, created.max_users) == ("starter", 500)
    found = await centres.find_active_by_slug("one-of-a-kind")
    assert found.id == created.id
    assert found.castes == ["ஐயர்", "Nadar"]
    assert (found.caste_locked, found.address) == (False, None)
    assert await centres.get(uuid.uuid4()) is None


@pytest.mark.parametrize("slug", ["", "x' OR 'a'='a", "back\\slash", "a" * 500])
async def test_odd_addresses_find_nothing(uow: UnitOfWork, slug: str):
    await add_centre(uow)
    assert await uow.centres(Scope.all_centres()).find_active_by_slug(slug) is None


async def test_slug_is_unique(uow: UnitOfWork):
    await add_centre(uow, slug="taken")
    with pytest.raises(NotUnique):
        await add_centre(uow, slug="taken")


async def test_not_unique_undoes_earlier_changes(uow: UnitOfWork):
    centres = uow.centres(Scope.all_centres())
    first = (await add_centre(uow, slug="first")).slug
    with pytest.raises(NotUnique):
        await add_centre(uow, slug="first")
    assert await centres.find_active_by_slug(first) is None


async def test_closed_centre_is_found_only_by_id(uow: UnitOfWork):
    centre = await add_centre(uow)
    centres = uow.centres(Scope.all_centres())
    await centres.update(centre, is_active=False)

    assert await centres.find_active_by_slug(centre.slug) is None
    assert (await centres.get(centre.id)).is_active is False


async def test_update_is_stored(uow: UnitOfWork):
    centre = await add_centre(uow, castes=["Iyer"], address="Old street")
    centres = uow.centres(Scope.centre(centre.id))
    updated = await centres.update(
        centre, castes=["Nadar"], caste_locked=True, address=None
    )
    stored = await centres.get(centre.id)
    for seen in (updated, stored):
        assert (seen.castes, seen.caste_locked) == (["Nadar"], True)
        assert seen.address is None


async def test_pages_and_totals(uow: UnitOfWork):
    centres = uow.centres(Scope.all_centres())
    ids = {(await add_centre(uow)).id for _ in range(3)}
    closed = await add_centre(uow, is_active=False)

    first, total = await centres.list_page(is_active=True, page=1, page_size=2)
    second, _ = await centres.list_page(is_active=True, page=2, page_size=2)
    assert (len(first), len(second), total) == (2, 1, 3)
    assert {c.id for c in first + second} == ids
    inactive, total = await centres.list_page(is_active=False, page=1, page_size=9)
    assert ([c.id for c in inactive], total) == ([closed.id], 1)
    _, total = await centres.list_page(is_active=None, page=1, page_size=9)
    assert total == 4


async def test_counts_only_active_members(uow: UnitOfWork):
    busy, empty = await add_centre(uow), await add_centre(uow)
    await add_account(uow, busy)
    await add_account(uow, busy)
    await add_account(uow, busy, is_active=False)
    await add_account(uow, busy, role=UserRole.ADMIN)

    centres = uow.centres(Scope.all_centres())
    assert await centres.count_active_members([busy.id, empty.id]) == {busy.id: 2}
    assert await centres.count_active_members([]) == {}


async def test_account_phone_is_unique_but_may_be_blank(uow: UnitOfWork):
    centre = await add_centre(uow)
    first = await add_account(uow, centre, phone=None)
    await add_account(uow, centre, phone=None)
    await add_account(uow, centre, phone="+919100000009")
    assert first.phone is None
    with pytest.raises(NotUnique):
        await add_account(uow, centre, phone="+919100000009")
