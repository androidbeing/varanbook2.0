"""What every version of CentreStore must do."""

import uuid

import pytest

from app.stores import NotUnique, Scope, UnitOfWork
from tests.conftest import make_tenant, make_user

pytestmark = pytest.mark.asyncio

CENTRE = {
    "name": "Centre",
    "slug": "one-of-a-kind",
    "contact_person": "Ravi",
    "contact_email": "ravi@example.com",
    "contact_number": "+919876543210",
}


async def test_create_and_find(uow: UnitOfWork):
    centres = uow.centres(Scope.all_centres())
    created = await centres.create(**CENTRE, castes=["Iyer", "Nadar"])

    # Values that the database fills in are present.
    assert created.id and created.created_at
    assert (created.is_active, created.caste_locked) == (True, False)
    found = await centres.find_active_by_slug("one-of-a-kind")
    assert found.id == created.id
    assert found.castes == ["Iyer", "Nadar"]
    assert await centres.get(uuid.uuid4()) is None


async def test_slug_is_unique(uow: UnitOfWork):
    centres = uow.centres(Scope.all_centres())
    await centres.create(**CENTRE)
    with pytest.raises(NotUnique):
        await centres.create(**CENTRE)


async def test_closed_centre_is_found_only_by_id(uow: UnitOfWork, db):
    centre = await make_tenant(db)
    centres = uow.centres(Scope.all_centres())
    await centres.update(centre, is_active=False)

    assert await centres.find_active_by_slug(centre.slug) is None
    assert (await centres.get(centre.id)).is_active is False


async def test_update_is_stored(uow: UnitOfWork, db):
    centre = await make_tenant(db, castes=["Iyer"])
    centres = uow.centres(Scope.centre(centre.id))
    await centres.update(centre, castes=["Nadar"], caste_locked=True)

    db.expunge_all()
    stored = await centres.get(centre.id)
    assert (stored.castes, stored.caste_locked) == (["Nadar"], True)


async def test_account_phone_is_unique_but_may_be_blank(uow: UnitOfWork, db):
    centre = await make_tenant(db)
    await make_user(db, centre, phone=None)
    await make_user(db, centre, phone="+919100000009")
    accounts = uow.accounts(Scope.centre(centre.id))

    def account(**fields):
        return accounts.create(
            tenant_id=centre.id, hashed_password="x", full_name="Name", **fields
        )

    await account(email="blank@example.com", phone=None)
    with pytest.raises(NotUnique):
        await account(email="same-phone@example.com", phone="+919100000009")
