"""Joining, onboarding and member lists, as the screens use them."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import Profile
from app.models.user import User, UserRole
from app.services.email import EmailService
from tests.conftest import make_tenant, make_user
from tests.helpers import headers_for, make_admin, make_member

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def invites(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    sent = []

    async def _send(*args, **_kwargs):
        sent.append(args)

    monkeypatch.setattr(EmailService, "send_member_invite", _send)
    monkeypatch.setattr(EmailService, "send_password_reset", _send)
    return sent


async def _profile_of(db: AsyncSession, email: str) -> Profile:
    return await db.scalar(
        select(Profile).join(Profile.user).where(User.email == email)
    )


# ── Joining ───────────────────────────────────────────────────────────────────
async def test_join_page_creates_member_and_profile(client: AsyncClient, db):
    centre = await make_tenant(db, slug="join-us", self_registration_enabled=True)
    person = {
        "full_name": "Priya",
        "email": "Priya@example.com",
        "phone": "+919100000001",
        "gender": "female",
        "password": "Test@1234",
    }
    joined = await client.post("/public/register/join-us", json=person)
    assert joined.status_code == 201, joined.text
    profile = await _profile_of(db, "priya@example.com")
    assert (profile.tenant_id, profile.mobile) == (centre.id, "+919100000001")
    assert (profile.gender.value, profile.status.value) == ("female", "pending")


async def test_join_page_refuses_a_known_phone(client: AsyncClient, db):
    centre = await make_tenant(db, slug="join-us", self_registration_enabled=True)
    await make_user(db, centre, phone="+919100000001")
    again = await client.post(
        "/public/register/join-us",
        json={
            "full_name": "Priya",
            "phone": "+919100000001",
            "gender": "female",
            "password": "Test@1234",
        },
    )
    assert again.status_code == 409
    assert again.json() == {"detail": "Email or phone already registered."}


async def test_join_page_can_be_closed(client: AsyncClient, db):
    await make_tenant(db, slug="not-open")
    person = {
        "full_name": "Priya",
        "email": "p@example.com",
        "gender": "female",
        "password": "Test@1234",
    }
    closed = await client.post("/public/register/not-open", json=person)
    assert closed.status_code == 403


# ── Onboarding by the centre ──────────────────────────────────────────────────
async def test_onboard_one_member(client: AsyncClient, db, invites):
    centre = await make_tenant(db)
    admin = await make_admin(db, centre)
    person = {
        "full_name": "Priya",
        "email": "priya@example.com",
        "phone": "+919100000001",
        "gender": "female",
    }
    added = await client.post("/users/onboard", json=person, headers=admin)
    assert added.status_code == 201, added.text
    password = added.json()["temp_password"]
    assert invites == [("priya@example.com", password, "Priya")]
    assert (await _profile_of(db, "priya@example.com")).mobile == "+919100000001"
    login = await client.post(
        "/auth/login", json={"email": "priya@example.com", "password": password}
    )
    assert login.status_code == 200

    same_email = await client.post("/users/onboard", json=person, headers=admin)
    assert same_email.status_code == 409
    assert "email" in same_email.json()["detail"]
    person["email"] = "other@example.com"
    same_phone = await client.post("/users/onboard", json=person, headers=admin)
    assert same_phone.status_code == 409
    assert "mobile" in same_phone.json()["detail"]


async def test_onboard_refuses_a_number_on_someones_profile(client: AsyncClient, db):
    centre = await make_tenant(db)
    await make_member(db, centre, mobile="919100000001")
    refused = await client.post(
        "/users/onboard",
        json={"full_name": "Priya", "phone": "+919100000001", "gender": "female"},
        headers=await make_admin(db, centre),
    )
    assert refused.status_code == 409


async def test_onboard_from_a_file(client: AsyncClient, db, invites):
    centre = await make_tenant(db)
    admin = await make_admin(db, centre)
    await make_user(db, centre, email="known@example.com")
    await make_member(db, centre, mobile="+919100000009")
    file = (
        "full_name,email,phone,gender\n"
        "First,first@example.com,+919100000001,female\n"
        "Known,known@example.com,,\n"
        "No Email,,,\n"
        "Taken Phone,taken@example.com,919100000009,\n"
        "Repeated,FIRST@example.com,,\n"
        "Last,last@example.com,,other-word\n"
    )
    done = await client.post(
        "/users/onboard/bulk", files={"file": ("m.csv", file)}, headers=admin
    )
    assert done.status_code == 200, done.text
    body = done.json()
    assert [r["status"] for r in body["rows"]] == [
        "created",
        "skipped",
        "error",
        "skipped",
        "skipped",
        "created",
    ]
    assert (body["total"], body["created"], body["skipped"], body["errors"]) == (
        6,
        2,
        3,
        1,
    )
    assert [args[0] for args in invites] == ["first@example.com", "last@example.com"]
    assert (await _profile_of(db, "first@example.com")).gender.value == "female"
    assert (await _profile_of(db, "last@example.com")).gender is None


async def test_platform_admin_must_name_a_centre(client: AsyncClient, db):
    admin = headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))
    person = {"full_name": "Priya", "email": "p@example.com", "gender": "female"}
    file = {"file": ("m.csv", "full_name,email\n")}
    for response in (
        await client.post("/users/onboard", json=person, headers=admin),
        await client.post("/users/onboard/bulk", files=file, headers=admin),
        await client.get("/users/members", headers=admin),
    ):
        assert response.status_code == 400


async def test_new_admin_needs_an_open_centre_and_free_email(client: AsyncClient, db):
    admin = headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))
    centre = await make_tenant(db)
    closed = await make_tenant(db, is_active=False)

    def add(tenant, email):
        person = {
            "tenant_id": str(tenant.id),
            "email": email,
            "full_name": "Staff",
            "phone": None,
        }
        return client.post("/users/admin", json=person, headers=admin)

    assert (await add(closed, "staff@example.com")).status_code == 404
    assert (await add(centre, "staff@example.com")).status_code == 201
    assert (await add(centre, "staff@example.com")).status_code == 409


# ── Lists and own details ─────────────────────────────────────────────────────
async def test_member_list_shows_own_centres_members(client: AsyncClient, db):
    centre, other = await make_tenant(db), await make_tenant(db)
    for name in ("Chitra", "Anu", "Banu"):
        await make_user(db, centre, full_name=name)
    await make_user(db, centre, full_name="Dhana", is_active=False)
    await make_user(db, other, full_name="Elsewhere")
    admin = await make_admin(db, centre)

    async def names(query: str) -> tuple[list[str], int]:
        page = (await client.get(f"/users/members?{query}", headers=admin)).json()
        return [m["full_name"] for m in page["items"]], page["total"]

    assert await names("") == (["Anu", "Banu", "Chitra", "Dhana"], 4)
    assert await names("page=2&page_size=2&is_active=true") == (["Chitra"], 3)
    assert await names("is_active=false") == (["Dhana"], 1)


async def test_member_changes_own_details_but_not_a_set_phone(client: AsyncClient, db):
    centre = await make_tenant(db)
    without = headers_for(await make_user(db, centre))
    change = {"full_name": "New Name", "phone": "+919100000005"}
    first = await client.patch("/users/me", json=change, headers=without)
    assert first.json()["full_name"] == "New Name"
    assert first.json()["phone"] == "+919100000005"
    second = await client.patch(
        "/users/me", json={"phone": "+919100000006"}, headers=without
    )
    assert second.json()["phone"] == "+919100000005"


# ── Signing in ────────────────────────────────────────────────────────────────
async def test_phone_code_finds_a_number_on_the_profile(client: AsyncClient, db):
    member = await make_member(db, await make_tenant(db), mobile="919100000007")
    login = await client.post(
        "/auth/login-otp",
        json={"phone": "+919100000007", "phone_firebase_token": "x"},
    )
    assert login.status_code == 200, login.text
    me = await client.get(
        "/users/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"}
    )
    assert me.json()["id"] == str(member.user.id)


async def test_reset_link_works_once(client: AsyncClient, db, invites):
    await make_user(db, await make_tenant(db), email="priya@example.com")
    await client.post("/auth/forgot-password", json={"email": "Priya@example.com"})
    [(address, token)] = invites
    assert address == "priya@example.com"

    async def reset() -> int:
        body = {"token": token, "new_password": "Changed@123"}
        return (await client.post("/auth/reset-password", json=body)).status_code

    assert [await reset(), await reset()] == [204, 400]
    login = {"email": "priya@example.com", "password": "Changed@123"}
    assert (await client.post("/auth/login", json=login)).status_code == 200


async def test_closed_account_cannot_sign_in_or_continue(client: AsyncClient, db):
    user = await make_user(db, await make_tenant(db), email="priya@example.com")
    login = {"email": "priya@example.com", "password": "Test@1234"}
    tokens = (await client.post("/auth/login", json=login)).json()
    user.is_active = False
    await db.flush()

    assert (await client.post("/auth/login", json=login)).status_code == 403
    again = {"refresh_token": tokens["refresh_token"]}
    assert (await client.post("/auth/refresh", json=again)).status_code == 401
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert (await client.get("/users/me", headers=headers)).status_code == 401
