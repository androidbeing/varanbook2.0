"""What is left when the server stops midway, and how it is repaired."""

from datetime import UTC, datetime, timedelta

import pytest

from app import stores
from app.models.user import UserRole
from app.stores import Scope
from app.stores.zoho.repair import repair_members
from app.stores.zoho.unit_of_work import ZohoUnitOfWork
from tests.stores.builders import add_centre, add_profile
from tests.stores.fake_catalyst import FakeCatalyst

pytestmark = pytest.mark.asyncio

EARLIER = datetime.now(UTC) - timedelta(hours=2)


class Stopped(BaseException):
    """The server stops here, so nothing is taken back."""


async def _stop(*_args, **_kwargs):
    raise Stopped


@pytest.fixture
def uow(catalyst: FakeCatalyst) -> ZohoUnitOfWork:
    # Opened without `zoho_unit_of_work`, which would take the changes back.
    return ZohoUnitOfWork(catalyst.client())


async def _register(uow, centre, monkeypatch, *, stop: bool, **profile) -> None:
    accounts = uow.accounts(Scope.centre(centre.id))
    if stop:
        monkeypatch.setattr(accounts._accounts, "insert", _stop)
    await accounts.create_member(
        tenant_id=centre.id,
        email="anu@example.com",
        phone="+919100000001",
        hashed_password="x",
        full_name="Anu",
        role=UserRole.MEMBER,
        profile={"gender": "female", "mobile": "+919100000001", **profile},
    )


async def test_a_registration_that_stopped_leaves_no_member(uow, catalyst, monkeypatch):
    centre = await add_centre(uow)
    with pytest.raises(Stopped):
        await _register(uow, centre, monkeypatch, stop=True, created_at=EARLIER)
    assert (len(catalyst.rows("profiles")), catalyst.rows("users")) == (1, [])

    # The family can register again at once, without waiting for the repair.
    everyone = uow.accounts(Scope.all_centres())
    assert not await everyone.is_phone_in_use(["+919100000001"])
    await _register(uow, centre, monkeypatch, stop=False)
    assert await everyone.is_phone_in_use(["+919100000001"])
    assert await repair_members(uow) == (1, 0)
    [account], [profile] = catalyst.rows("users"), catalyst.rows("profiles")
    assert profile["user_id"] == account["id"]
    assert await repair_members(uow) == (0, 0)


async def test_a_registration_still_running_is_left_alone(uow, catalyst, monkeypatch):
    centre = await add_centre(uow)
    with pytest.raises(Stopped):
        await _register(uow, centre, monkeypatch, stop=True)
    assert await repair_members(uow) == (0, 0)
    assert len(catalyst.rows("profiles")) == 1


@pytest.mark.parametrize(
    ("change", "copies"),
    [
        ({"full_name": "New"}, ("New", "open")),
        ({"is_active": False}, ("Name", "closed")),
        ({"deletion_requested_at": EARLIER}, ("Name", "leaving")),
    ],
)
async def test_copies_that_differ_are_corrected(uow, catalyst, change, copies):
    centre = await add_centre(uow)
    profile = await add_profile(uow, centre, created_at=EARLIER)
    await add_profile(uow, centre, created_at=EARLIER)
    accounts = uow.accounts(Scope.centre(centre.id))
    await accounts._accounts.update(profile.user, change)  # the profile is not told
    assert await repair_members(uow) == (0, 1)
    row = catalyst.rows("profiles")[0]
    assert (row["member_name"], row["account_state"]) == copies


async def test_nothing_is_repaired_on_sql(monkeypatch):
    monkeypatch.setattr(stores, "_on_zoho", lambda: False)
    monkeypatch.setattr(stores, "open_uow", _stop)
    await stores.repair()


async def test_the_job_repairs_data_store(catalyst, monkeypatch):
    client = catalyst.client()
    monkeypatch.setattr(stores, "_on_zoho", lambda: True)
    monkeypatch.setattr(stores, "get_client", lambda: client)
    await stores.repair()
    assert len(catalyst.requests) == 2
