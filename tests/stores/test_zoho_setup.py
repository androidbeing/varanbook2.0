"""Opening the service on an empty Catalyst project."""

import pytest

from app import stores
from app.stores import Scope
from app.stores.zoho.unit_of_work import ZohoUnitOfWork
from scripts.catalyst.check_app import CheckRun
from scripts.catalyst.first_records import add_first_records
from tests.stores.builders import add_account, add_centre
from tests.stores.test_zoho_api import CENTRE

pytestmark = pytest.mark.asyncio

EMAIL, PASSWORD = "owner@example.com", "Strong@Pass1"


@pytest.fixture(autouse=True)
def owner(monkeypatch):
    monkeypatch.setenv("SUPERADMIN_EMAIL", EMAIL)
    monkeypatch.setenv("SUPERADMIN_PASSWORD", PASSWORD)


@pytest.fixture
def on_zoho(catalyst, monkeypatch):
    connection = catalyst.client()
    monkeypatch.setattr(stores, "_on_zoho", lambda: True)
    monkeypatch.setattr(stores, "get_client", lambda: connection)
    return catalyst


async def test_the_admin_can_sign_in_and_create_a_centre(client, on_zoho):
    assert await add_first_records(stores.get_client(), apply=True)
    login = {"email": EMAIL, "password": PASSWORD}
    token = (await client.post("/auth/login", json=login)).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    plans = (await client.get("/admin/plan-templates/", headers=headers)).json()
    assert [(p["name"], p["base_price_inr"]) for p in plans] == [
        ("Silver", "599.00"),
        ("Gold", "999.00"),
        ("Platinum", "1699.00"),
    ]
    centre = await client.post("/admin/tenants/", json=CENTRE, headers=headers)
    assert centre.status_code == 201, centre.text


async def test_without_apply_it_only_shows_what_is_missing(catalyst, capsys):
    assert not await add_first_records(catalyst.client(), apply=False)
    assert "admin: missing" in capsys.readouterr().out
    assert catalyst.rows("users") == catalyst.rows("membership_plan_templates") == []


async def test_running_again_keeps_every_change(catalyst, monkeypatch):
    connection = catalyst.client()
    await add_first_records(connection, apply=True)
    plans = ZohoUnitOfWork(connection).plans(Scope.all_centres())
    gold = await plans.find_plan_lasting(6)
    await plans.update_plan(gold, name="Family", is_active=False)
    before = [catalyst.rows(t) for t in ("users", "membership_plan_templates")]

    monkeypatch.setenv("SUPERADMIN_PASSWORD", "Another@Pass1")
    assert await add_first_records(connection, apply=True)
    after = [catalyst.rows(t) for t in ("users", "membership_plan_templates")]
    assert after == before


@pytest.mark.parametrize("password", ["", "weak-password"])
async def test_a_missing_or_weak_password_is_refused(
    catalyst, monkeypatch, capsys, password
):
    monkeypatch.setenv("SUPERADMIN_PASSWORD", password)
    assert not await add_first_records(catalyst.client(), apply=True)
    printed = capsys.readouterr().out
    assert "SUPERADMIN_PASSWORD" in printed
    assert "weak-password" not in printed
    assert catalyst.rows("users") == []


async def test_a_member_is_never_made_the_admin(catalyst, capsys):
    connection = catalyst.client()
    uow = ZohoUnitOfWork(connection)
    await add_account(uow, await add_centre(uow), email=EMAIL)
    assert not await add_first_records(connection, apply=True)
    assert "belongs to someone else" in capsys.readouterr().out
    assert [row["role"] for row in catalyst.rows("users")] == ["member"]


async def test_the_check_of_the_app_works_after_the_setup(on_zoho, capsys):
    from app.main import create_app

    connection = stores.get_client()
    await add_first_records(connection, apply=True)
    assert await CheckRun(create_app(), connection).run(), capsys.readouterr().out
    assert len(on_zoho.rows("membership_plan_templates")) == 3
    assert [row["email"] for row in on_zoho.rows("users")] == [EMAIL]
