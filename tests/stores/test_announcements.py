"""A centre's announcements, on every database."""

from datetime import UTC, datetime, timedelta

import pytest

from app.models.profile import ProfileStatus
from app.stores import Scope, UnitOfWork
from tests.stores.builders import add_account, add_centre, add_profile

pytestmark = pytest.mark.asyncio


async def test_newest_first(uow: UnitOfWork):
    mine = await add_centre(uow)
    author = await add_account(uow, mine)
    announcements = uow.announcements(Scope.centre(mine.id))
    now = datetime.now(UTC)
    for day, title in enumerate(("விழா", "Second", "Third")):
        await announcements.add(
            author_id=author.id,
            title=title,
            body="x" * 1000,
            created_at=now + timedelta(days=day),
        )

    first, total = await announcements.list_page(page=1, page_size=2)
    second, _ = await announcements.list_page(page=2, page_size=2)
    assert [a.title for a in first + second] == ["Third", "Second", "விழா"]
    assert total == 3
    assert (await announcements.get(first[0].id)).body == "x" * 1000

    await announcements.delete(first[0])
    assert (await announcements.list_page(page=1, page_size=9))[1] == 2
    # They stay when the person who wrote them leaves.
    await uow.accounts(Scope.all_centres()).delete(author)
    assert (await announcements.list_page(page=1, page_size=9))[1] == 2


async def test_people_who_are_not_approved(uow: UnitOfWork):
    mine, other = await add_centre(uow), await add_centre(uow)
    states = (ProfileStatus.PENDING, ProfileStatus.DECLINED, ProfileStatus.ACTIVE)
    people = [await add_profile(uow, mine, status=state) for state in states]
    await add_profile(uow, other, status=ProfileStatus.PENDING)
    found = await uow.profiles(Scope.centre(mine.id)).list_unapproved()
    assert found == {person.user_id for person in people[:2]}
