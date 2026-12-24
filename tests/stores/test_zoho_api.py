"""The centre screens' API with its centres in Data Store."""

import httpx
import pytest

from app import stores
from app.models.user import UserRole
from app.services.email import EmailService
from app.stores.zoho import client as client_module
from tests.conftest import make_user
from tests.helpers import headers_for
from tests.stores.fake_catalyst import FakeCatalyst

pytestmark = pytest.mark.asyncio

CENTRE = {
    "name": "New Centre",
    "slug": "new-centre",
    "contact_email": "new@example.com",
    "contact_person": "Ravi",
    "contact_number": "+919876543210",
    "pin": "600001",
    "castes": ["Iyer"],
}


@pytest.fixture
def on_zoho(catalyst: FakeCatalyst, monkeypatch: pytest.MonkeyPatch) -> FakeCatalyst:
    async def _send(**_):
        return None

    client = catalyst.client()
    monkeypatch.setattr(stores, "_on_zoho", lambda: True)
    monkeypatch.setattr(stores, "get_client", lambda: client)
    monkeypatch.setattr(client_module, "_FIRST_WAIT", 0)
    monkeypatch.setattr(EmailService, "send_member_invite", _send)
    return catalyst


@pytest.fixture
async def admin(db) -> dict:
    # Sign-in still uses SQL until accounts have moved.
    return headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))


async def test_centre_from_creation_to_closing(client, on_zoho, admin):
    created = await client.post(
        "/admin/tenants/",
        json={**CENTRE, "admin_email": "a@example.com"},
        headers=admin,
    )
    assert created.status_code == 201, created.text
    centre = created.json()
    url = f"/admin/tenants/{centre['id']}"
    assert on_zoho.rows("users")[0]["tenant_id"] == centre["id"]

    listed = (await client.get("/admin/tenants/", headers=admin)).json()
    assert [c["castes"] for c in listed["items"]] == [["Iyer"]]
    assert (await client.get("/public/tenant/New-Centre")).json()["slug"] == (
        "new-centre"
    )
    renamed = await client.patch(url, json={"name": "Renamed"}, headers=admin)
    assert renamed.json()["name"] == "Renamed"
    assert (await client.delete(url, headers=admin)).status_code == 204
    assert (await client.get("/public/tenant/new-centre")).status_code == 404


async def test_taken_admin_email_leaves_no_centre_behind(client, on_zoho, admin):
    payload = {**CENTRE, "admin_email": "a@example.com"}
    await client.post("/admin/tenants/", json=payload, headers=admin)
    second = await client.post(
        "/admin/tenants/", json={**payload, "slug": "second"}, headers=admin
    )
    assert second.status_code == 409
    assert second.json()["detail"].startswith("Admin email")
    assert [row["slug"] for row in on_zoho.rows("tenants")] == ["new-centre"]


async def test_trouble_is_explained(client, on_zoho, admin):
    emoji = await client.post(
        "/admin/tenants/", json={**CENTRE, "name": "Centre 😀"}, headers=admin
    )
    assert emoji.status_code == 422
    assert emoji.json() == {"detail": "name: emoji cannot be saved."}

    on_zoho.answers = [httpx.ConnectError("down")] * 4
    down = await client.get("/public/tenant/new-centre")
    assert down.status_code == 503
    assert "try again" in down.json()["detail"]
