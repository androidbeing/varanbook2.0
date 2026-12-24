"""One centre can never read, change or delete another centre's records."""

import pytest

from app.models.user import UserRole
from app.stores import OutsideScope, Scope, UnitOfWork
from tests.stores.builders import add_centre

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
