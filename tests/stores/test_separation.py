"""One centre can never read, change or delete another centre's records."""

import pytest

from app.models.user import UserRole
from app.stores import OutsideScope, Scope, UnitOfWork
from tests.stores.builders import add_account, add_centre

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

    theirs = await add_account(uow, other)
    own = await add_account(uow, mine)
    assert await accounts.get(theirs.id) is None
    assert (await accounts.get(own.id)).id == own.id
    members, total = await accounts.list_members(is_active=None, page=1, page_size=9)
    assert ([m.id for m in members], total) == ([own.id], 1)
    assert [a.id for a in await accounts.list_active(mine.id)] == [own.id]
    for centre_id in (other.id, None):
        assert await accounts.list_active(centre_id) == []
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
        accounts.add_session(user_id=account.id),
        accounts.find_session("hash"),
        accounts.end_session(None),
        accounts.end_all_sessions(account.id),
        accounts.add_password_reset(user_id=account.id),
        accounts.find_unused_password_reset("hash"),
        accounts.use_password_reset(None),
    ):
        with pytest.raises(OutsideScope):
            await attempt
