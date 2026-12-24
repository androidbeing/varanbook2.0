"""The API with its centres and accounts in Data Store."""

import httpx
import pytest

from app import stores
from app.models.user import User, UserRole
from app.services.email import EmailService
from app.stores.zoho import client as client_module
from app.stores.zoho.unit_of_work import ZohoUnitOfWork
from tests.conftest import _hash_password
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


async def add_user(catalyst: FakeCatalyst, email: str) -> User:
    accounts = ZohoUnitOfWork(catalyst.client()).accounts(stores.Scope.all_centres())
    return await accounts.create(
        email=email,
        hashed_password=_hash_password("Test@1234"),
        full_name="Name",
        role=UserRole.SUPER_ADMIN,
    )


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
async def admin(on_zoho) -> dict:
    return headers_for(await add_user(on_zoho, "admin@example.com"))


async def test_centre_from_creation_to_closing(client, on_zoho, admin):
    created = await client.post(
        "/admin/tenants/",
        json={**CENTRE, "admin_email": "a@example.com"},
        headers=admin,
    )
    assert created.status_code == 201, created.text
    centre = created.json()
    url = f"/admin/tenants/{centre['id']}"
    assert on_zoho.rows("users")[1]["tenant_id"] == centre["id"]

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


async def test_sessions_and_passwords(client, on_zoho, monkeypatch):
    sent = []

    async def _send(*args):
        sent.append(args)

    monkeypatch.setattr(EmailService, "send_password_reset", _send)
    await add_user(on_zoho, "ravi@example.com")

    async def login(password: str) -> httpx.Response:
        body = {"email": "ravi@example.com", "password": password}
        return await client.post("/auth/login", json=body)

    async def refresh(tokens: dict) -> httpx.Response:
        body = {"refresh_token": tokens["refresh_token"]}
        return await client.post("/auth/refresh", json=body)

    first = (await login("Test@1234")).json()
    headers = {"Authorization": f"Bearer {first['access_token']}"}
    me = (await client.get("/users/me", headers=headers)).json()
    assert me["email"] == "ravi@example.com"
    second = (await refresh(first)).json()
    assert (await refresh(first)).status_code == 401
    await client.post("/auth/logout", json={"refresh_token": second["refresh_token"]})
    assert (await refresh(second)).status_code == 401

    third = (await login("Test@1234")).json()
    await client.post("/auth/forgot-password", json={"email": "ravi@example.com"})
    body = {"token": sent[0][1], "new_password": "Changed@123"}
    assert (await client.post("/auth/reset-password", json=body)).status_code == 204
    assert (await client.post("/auth/reset-password", json=body)).status_code == 400
    assert (await refresh(third)).status_code == 401
    assert (await login("Test@1234")).status_code == 401
    assert (await login("Changed@123")).status_code == 200


async def test_staff_and_member_lists(client, on_zoho, admin):
    centre = await client.post("/admin/tenants/", json=CENTRE, headers=admin)
    centre_id = centre.json()["id"]
    staff = await client.post(
        "/users/admin",
        json={"tenant_id": centre_id, "email": "s@example.com", "full_name": "Staff"},
        headers=admin,
    )
    assert staff.status_code == 201, staff.text
    login = {"email": "s@example.com", "password": staff.json()["temp_password"]}
    token = (await client.post("/auth/login", json=login)).json()["access_token"]
    for name in ("Chitra", "Anu"):
        joined = await client.post(
            "/users/",
            json={
                "full_name": name,
                "email": f"{name}@example.com",
                "password": "Test@1234",
            },
            headers={"X-Tenant-ID": centre_id},
        )
        assert joined.status_code == 201, joined.text
    listed = await client.get(
        "/users/members", headers={"Authorization": f"Bearer {token}"}
    )
    assert [m["full_name"] for m in listed.json()["items"]] == ["Anu", "Chitra"]
    assert listed.json()["total"] == 2


async def test_browsing_and_editing_profiles(client, on_zoho, admin):
    centre_id = (
        await client.post("/admin/tenants/", json=CENTRE, headers=admin)
    ).json()["id"]
    staff = await client.post(
        "/users/admin",
        json={"tenant_id": centre_id, "email": "s@example.com", "full_name": "Staff"},
        headers=admin,
    )

    async def login(email: str, password: str) -> dict:
        body = {"email": email, "password": password}
        token = (await client.post("/auth/login", json=body)).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    office = await login("s@example.com", staff.json()["temp_password"])
    file = (
        "full_name,email,phone,gender\n"
        "Ravi,ravi@example.com,+919100000001,male\n"
        "Anu,anu@example.com,+919100000002,female\n"
        "Again,ravi@example.com,,male\n"
        "Smile 😀,smile@example.com,,female\n"
    )
    added = await client.post(
        "/users/onboard/bulk", files={"file": ("m.csv", file)}, headers=office
    )
    assert [r["status"] for r in added.json()["rows"]] == [
        "created",
        "created",
        "skipped",
        "error",
    ]
    member = await client.post(
        "/users/onboard",
        json={"full_name": "Banu", "email": "b@example.com", "gender": "female"},
        headers=office,
    )
    banu = await login("b@example.com", member.json()["temp_password"])
    saved = await client.patch(
        "/profiles/me",
        json={"city": "Chennai", "star": "rohini", "date_of_birth": "1999-01-31"},
        headers=banu,
    )
    assert saved.status_code == 200, saved.text
    assert (saved.json()["city"], saved.json()["star"]) == ("Chennai", "rohini")

    async def names(**query) -> list[str]:
        page = await client.get("/profiles/", params=query, headers=office)
        return [p["full_name"] for p in page.json()["items"]]

    assert await names() == ["Banu", "Anu", "Ravi"]
    assert await names(gender="female", city="CHENN") == ["Banu"]
    wanted = {"age_min": 25, "castes": ["ஐயர்"]}
    url = f"/profiles/{saved.json()['id']}"
    kept = await client.put(f"{url}/preferences", json=wanted, headers=banu)
    assert kept.json()["castes"] == ["ஐயர்"]
    assert (await client.delete(url, headers=office)).status_code == 204
    assert await names() == ["Anu", "Ravi"]
    assert on_zoho.rows("partner_preferences") == []
    assert (await client.get("/users/me", headers=banu)).status_code == 401


async def test_interests(client, on_zoho, admin, monkeypatch):
    async def _ignore(*_args):
        return None

    monkeypatch.setattr(EmailService, "send_shortlist_notification", _ignore)
    monkeypatch.setattr(EmailService, "send_accept_notification", _ignore)
    await client.post("/admin/tenants/", json=CENTRE, headers=admin)
    centre_id = on_zoho.rows("tenants")[0]["id"]
    people = {}
    for name, gender in (("Ravi", "male"), ("Anu", "female")):
        person = {"email": f"{name}@example.com", "password": "Test@1234"}
        await client.post(
            "/users/",
            json={**person, "full_name": name},
            headers={"X-Tenant-ID": centre_id},
        )
        token = (await client.post("/auth/login", json=person)).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        profile = await client.post(
            "/profiles/",
            json={"gender": gender, "mobile": "9876500001", "caste": "Iyer"},
            headers=headers,
        )
        assert profile.status_code == 201, profile.text
        people[name] = (headers, profile.json()["id"])
    (ravi, ravi_id), (anu, anu_id) = people["Ravi"], people["Anu"]

    async def anu_as_seen_by_ravi() -> dict:
        [seen] = (await client.get("/profiles/", headers=ravi)).json()["items"]
        return seen

    body = {"to_profile_id": anu_id}
    sent = await client.post("/shortlists/", json=body, headers=ravi)
    assert sent.status_code == 201, sent.text
    assert (await client.post("/shortlists/", json=body, headers=ravi)).status_code == (
        409
    )
    assert (await anu_as_seen_by_ravi())["mobile"] is None
    [received] = (
        await client.get("/shortlists/received-interests", headers=anu)
    ).json()["items"]
    assert received["profile"]["id"] == ravi_id
    url = f"/shortlists/{received['shortlist_id']}"
    accepted = await client.patch(url, json={"status": "accepted"}, headers=anu)
    assert accepted.json()["status"] == "accepted"
    # Phone numbers are shared only now.
    assert (await anu_as_seen_by_ravi())["mobile"] == "+919876500001"
    assert (await client.delete(url, headers=ravi)).status_code == 204
    assert on_zoho.rows("shortlists") == []
