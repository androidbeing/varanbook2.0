"""The API with its centres and accounts in Data Store."""

import uuid

import httpx
import pytest

from app import stores
from app.main import create_app
from app.models.profile import ProfileStatus
from app.models.user import User, UserRole
from app.services.account_deletion import erase_job
from app.services.email import EmailService
from app.services.s3 import S3Service
from app.stores.zoho import client as client_module
from app.stores.zoho.unit_of_work import ZohoUnitOfWork
from scripts.catalyst import load_test, seed_invented
from scripts.catalyst.check_app import CheckRun
from tests.conftest import _hash_password
from tests.helpers import headers_for
from tests.stores.builders import add_membership, add_plan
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
        "error",  # repeated in the file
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


async def _approve(profile_id: str) -> None:
    profiles = ZohoUnitOfWork(stores.get_client()).profiles(stores.Scope.all_centres())
    profile = await profiles.get(uuid.UUID(profile_id))
    await profiles.update(profile, status=ProfileStatus.ACTIVE)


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
        await _approve(profile.json()["id"])
        people[name] = (headers, profile.json()["id"])
    (ravi, ravi_id), (anu, anu_id) = people["Ravi"], people["Anu"]

    async def anu_as_seen_by_ravi() -> dict:
        [seen] = (await client.get("/profiles/", headers=ravi)).json()["items"]
        return seen

    body = {"to_profile_id": anu_id}
    refused = await client.post("/shortlists/", json=body, headers=ravi)
    assert (refused.status_code, refused.json()["code"]) == (403, "plan_required")
    uow = ZohoUnitOfWork(stores.get_client())
    accounts = uow.accounts(stores.Scope.all_centres())
    await add_membership(
        uow, await accounts.find_by_email("ravi@example.com"), await add_plan(uow)
    )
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


async def test_plans_and_memberships(client, on_zoho, admin):
    plan = await client.post(
        "/admin/plan-templates/",
        json={"name": "Gold", "duration_months": 6, "base_price_inr": "1799.50"},
        headers=admin,
    )
    assert plan.status_code == 201, plan.text
    await client.post("/admin/tenants/", json=CENTRE, headers=admin)
    centre_id = uuid.UUID(on_zoho.rows("tenants")[0]["id"])
    accounts = ZohoUnitOfWork(stores.get_client()).accounts(stores.Scope.all_centres())
    people = {
        role: await accounts.create(
            email=f"new-{role.value}@example.com",
            hashed_password="unused",
            full_name="Anu",
            role=role,
            tenant_id=centre_id,
        )
        for role in (UserRole.ADMIN, UserRole.MEMBER)
    }
    staff, member = (headers_for(person) for person in people.values())

    body = {
        "user_id": str(people[UserRole.MEMBER].id),
        "plan_template_id": plan.json()["id"],
    }
    joined = await client.post("/subscriptions", json=body, headers=staff)
    assert joined.status_code == 201, joined.text
    assert joined.json()["price_paid_inr"] == "1799.50"
    again = await client.post("/subscriptions", json=body, headers=staff)
    assert again.status_code == 409
    mine = await client.get("/subscriptions/me", headers=member)
    assert mine.json()["plan_name"] == "Gold"
    listed = await client.get("/subscriptions?search=ANU", headers=staff)
    assert listed.json()["total"] == 1

    await (
        ZohoUnitOfWork(stores.get_client())
        .profiles(stores.Scope.centre(centre_id))
        .create(people[UserRole.MEMBER], status=ProfileStatus.ACTIVE)
    )
    paid = {"plan_template_id": plan.json()["id"], "reference": "432100001234"}
    claim = await client.post("/payments", json=paid, headers=member)
    assert claim.status_code == 201, claim.text
    twice = await client.post("/payments", json=paid, headers=member)
    assert twice.status_code == 409
    waiting = (await client.get("/payments", headers=staff)).json()
    assert (waiting["total"], waiting["items"][0]["member_name"]) == (1, "Anu")
    url = f"/payments/{claim.json()['id']}/confirm"
    confirmed = await client.post(url, json={"note": "Seen"}, headers=staff)
    assert confirmed.status_code == 200, confirmed.text
    assert (await client.post(url, json={}, headers=staff)).status_code == 409
    listed = await client.get("/subscriptions?status=ended", headers=staff)
    assert [m["id"] for m in listed.json()["items"]] == [joined.json()["id"]]

    present = (await client.get("/subscriptions/me", headers=member)).json()
    url = f"/subscriptions/{present['id']}"
    ended = await client.patch(url, json={"status": "cancelled"}, headers=staff)
    assert ended.json()["status"] == "cancelled"
    assert (await client.get("/subscriptions/me", headers=member)).json() is None


async def test_the_server_starts_and_stops(app, on_zoho):
    async with app.router.lifespan_context(app):
        assert len(on_zoho.requests) == 1


async def test_the_server_does_not_start_without_its_database(app, on_zoho):
    on_zoho.answers = [httpx.Response(401) for _ in range(9)]
    with pytest.raises(client_module.CatalystError):
        async with app.router.lifespan_context(app):
            pass


async def test_registering_files(client, on_zoho, admin, monkeypatch):
    deleted = []
    monkeypatch.setattr(
        S3Service, "delete_object", lambda _self, key: deleted.append(key)
    )
    await client.post("/admin/tenants/", json=CENTRE, headers=admin)
    centre_id = on_zoho.rows("tenants")[0]["id"]
    accounts = ZohoUnitOfWork(stores.get_client()).accounts(stores.Scope.all_centres())
    staff, member = [
        headers_for(
            await accounts.create(
                email=f"new-{role.value}@example.com",
                hashed_password="unused",
                full_name="Anu",
                role=role,
                tenant_id=uuid.UUID(centre_id),
            )
        )
        for role in (UserRole.ADMIN, UserRole.MEMBER)
    ]
    profile = await client.post("/profiles/", json={"gender": "female"}, headers=member)
    base = f"/files/profiles/{profile.json()['id']}"

    photos = [f"profile_photo/{centre_id}/2026/{name}.png" for name in "ab"]
    for key in photos:
        added = await client.patch(
            f"{base}/media",
            params={"object_key": key, "purpose": "profile_photo"},
            headers=member,
        )
        assert added.status_code == 204, added.text
    removed = await client.delete(
        f"{base}/photos", params={"object_key": photos[0]}, headers=member
    )
    assert (removed.status_code, deleted) == (204, photos[:1])
    mine = await client.get("/profiles/me", headers=member)
    assert mine.json()["photo_keys"] == photos[1:]

    for url, purpose, headers in (
        ("/files/users/me/avatar", "avatar", member),
        ("/files/tenant/logo", "tenant_logo", staff),
    ):
        params = {"object_key": f"{purpose}/{centre_id}/2026/a.png"}
        saved = await client.patch(url, params=params, headers=headers)
        assert saved.status_code == 204, saved.text
    assert on_zoho.rows("tenants")[0]["logo_key"].startswith("tenant_logo/")
    assert on_zoho.rows("users")[-1]["avatar_key"].startswith("avatar/")


async def test_blocks_reports_devices_and_deletion(client, on_zoho, admin):
    await client.post("/admin/tenants/", json=CENTRE, headers=admin)
    centre_id = uuid.UUID(on_zoho.rows("tenants")[0]["id"])
    uow = ZohoUnitOfWork(stores.get_client())
    people = []
    for name, role in (
        ("Staff", UserRole.ADMIN),
        ("Ravi", UserRole.MEMBER),
        ("Anu", UserRole.MEMBER),
    ):
        account = await uow.accounts(stores.Scope.all_centres()).create(
            email=f"{name}@example.com",
            hashed_password=_hash_password("Test@1234"),
            full_name=name,
            role=role,
            tenant_id=centre_id,
        )
        people.append(headers_for(account))
    staff, ravi, anu = people
    for headers, gender in ((ravi, "male"), (anu, "female")):
        made = await client.post("/profiles/", json={"gender": gender}, headers=headers)
        approved = await client.post(
            f"/profiles/{made.json()['id']}/approve", headers=staff
        )
        assert approved.status_code == 200, approved.text
    anu_id = (await client.get("/profiles/me", headers=anu)).json()["id"]

    for _ in range(2):  # blocking twice is harmless
        blocked = await client.post(
            "/safety/blocks", json={"profile_id": anu_id}, headers=ravi
        )
        assert (blocked.status_code, blocked.json()["full_name"]) == (201, "Anu")
    assert (await client.get("/profiles/", headers=anu)).json()["total"] == 0
    assert len((await client.get("/safety/blocks", headers=ravi)).json()) == 1
    undone = await client.delete(f"/safety/blocks/{anu_id}", headers=ravi)
    assert undone.status_code == 204
    assert (await client.get("/profiles/", headers=anu)).json()["total"] == 1

    report = {"profile_id": anu_id, "reason": "other"}
    made = await client.post("/safety/reports", json=report, headers=ravi)
    assert made.status_code == 201, made.text
    [seen] = (await client.get("/safety/reports", headers=staff)).json()["items"]
    assert (seen["reporter_name"], seen["reported_name"]) == ("Ravi", "Anu")
    # The platform admin sees it only after two days.
    assert (await client.get("/safety/reports", headers=admin)).json()["total"] == 0
    done = await client.patch(
        f"/safety/reports/{seen['id']}", json={"status": "resolved"}, headers=staff
    )
    assert done.json()["status"] == "resolved"

    device = {"token": "phone", "platform": "ios"}
    added = await client.post("/users/me/devices", json=device, headers=anu)
    assert added.status_code == 200, added.text
    left = await client.post(
        "/users/me/deletion", json={"password": "Test@1234"}, headers=anu
    )
    assert left.status_code == 200, left.text
    assert on_zoho.rows("user_devices") == []
    assert (await client.get("/users/me", headers=anu)).status_code == 401
    assert (await client.get("/profiles/", headers=ravi)).json()["total"] == 0


async def test_changes_are_logged(app, on_zoho, monkeypatch):
    monkeypatch.undo()  # `app` turns the log off
    monkeypatch.setattr(stores, "_on_zoho", lambda: True)
    monkeypatch.setattr(stores, "get_client", lambda client=on_zoho.client(): client)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as web:
        await web.post("/auth/login", json={})
        await web.get("/health")
    [row] = on_zoho.rows("audit_logs")
    assert (row["action"], row["status_code"]) == ("post:/auth/login", 422)


async def test_the_daily_erasure_can_run_repeatedly(on_zoho, monkeypatch):
    """Each run has an event loop of its own, so it needs a new connection."""
    monkeypatch.setattr(stores, "get_client", client_module.get_client)
    monkeypatch.setattr(client_module, "CatalystClient", lambda **_: on_zoho.client())
    client_module.get_client.cache_clear()
    for _ in range(2):
        assert await erase_job() == 0


async def test_the_check_of_the_whole_app_passes_and_cleans_up(on_zoho, capsys):
    # Not the `app` fixture, which turns the activity log off.
    passed = await CheckRun(create_app(), stores.get_client()).run()
    output = capsys.readouterr().out
    assert passed, output
    for table in on_zoho.columns:
        assert on_zoho.rows(table) == [], table


async def test_the_speed_test_and_its_members(on_zoho, capsys, monkeypatch):
    monkeypatch.setattr(load_test, "GOAL", 60)  # this machine may be busy
    client = stores.get_client()
    for _ in range(2):  # running it again adds nothing
        await seed_invented.fill(client, members=60)
    counts = {table: len(on_zoho.rows(table)) for table in on_zoho.columns}
    assert (counts["users"], counts["profiles"]) == (60, 60)
    assert counts["shortlists"] == 40
    assert await load_test.measure(create_app(), client, rounds=2), (
        capsys.readouterr().out
    )
    await seed_invented.remove(client)
    for table in on_zoho.columns:
        assert on_zoho.rows(table) == [], table
