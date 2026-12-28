"""Finding everyone at once, and keeping some for later."""

import pytest

from app.models.profile import Gender, ProfileStatus
from app.models.saved_profile import SavedProfile
from app.stores import NotUnique, Scope, UnitOfWork
from tests.stores.builders import (
    add_block,
    add_centre,
    add_profile,
    count_rows,
)

pytestmark = pytest.mark.asyncio


async def test_whom_a_member_can_find(uow: UnitOfWork):
    centre = await add_centre(uow)
    profiles = uow.profiles(Scope.centre(centre.id))
    me = await add_profile(uow, centre, gender=Gender.MALE, caste="A")
    anu = await add_profile(uow, centre, "Anu", caste="A")
    ravi = await add_profile(uow, centre, "Ravi", gender=Gender.MALE)
    unknown = await add_profile(uow, centre, "Unknown", gender=None)
    await add_profile(uow, centre, "Hidden", status=ProfileStatus.SUSPENDED)
    await add_profile(uow, centre, "Waiting", status=ProfileStatus.PENDING)
    await add_profile(uow, centre, "Closed", account={"is_active": False})
    for one, other in ((0, 1), (1, 0)):
        pair = (me, await add_profile(uow, centre, "Blocked"))
        await add_block(uow, pair[one], pair[other])

    async def names(gender=None, caste=None) -> set[str]:
        found = await profiles.list_open(me.user, gender=gender, caste=caste)
        return {p.user.full_name for p in found}

    assert await names() == {p.user.full_name for p in (anu, ravi, unknown)}
    assert await names(Gender.FEMALE) == {"Anu"}
    assert await names(caste="A") == {"Anu"}
    assert await names(caste="B") == set()


async def test_the_saved_list(uow: UnitOfWork):
    centre = await add_centre(uow)
    me, anu, banu = [await add_profile(uow, centre) for _ in range(3)]
    saved = uow.saved(Scope.centre(centre.id))
    await saved.add(me, anu)
    await saved.add(me, banu)
    await saved.add(anu, me)

    with pytest.raises(NotUnique):
        async with uow.savepoint():
            await saved.add(me, anu)
    assert {s.saved_profile_id for s in await saved.list_of(me)} == {anu.id, banu.id}

    await saved.remove(me, anu.id)
    await saved.remove(me, anu.id)
    assert [s.saved_profile_id for s in await saved.list_of(me)] == [banu.id]
    assert len(await saved.list_of(anu)) == 1


async def test_a_deleted_member_leaves_no_saved_profiles(uow: UnitOfWork):
    centre = await add_centre(uow)
    me, anu = await add_profile(uow, centre), await add_profile(uow, centre)
    saved = uow.saved(Scope.centre(centre.id))
    await saved.add(me, anu)
    await saved.add(anu, me)
    await uow.profiles(Scope.centre(centre.id)).delete(anu)
    assert await count_rows(uow, SavedProfile) == 0
