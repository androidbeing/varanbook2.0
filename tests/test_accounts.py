"""Joining, onboarding and member lists, as the screens use them."""

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import Profile
from app.models.user import User, UserRole
from app.services.email import EmailService
from tests.conftest import make_tenant, make_user
from tests.helpers import headers_for, make_admin, make_member
from tests.test_query_counts import count_queries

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
    profile = await _profile_of(db, "priya@example.com")
    assert profile.mobile == "+919100000001"
    assert (profile.join_step, added.json()["profile_id"]) == (None, str(profile.id))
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


async def test_staff_fill_in_the_steps_for_a_family(client: AsyncClient, db):
    centre = await make_tenant(db)
    admin = await make_admin(db, centre)
    person = {
        "full_name": "Priya",
        "phone": "+919100000001",
        "gender": "female",
        "join_step": 0,
    }
    added = await client.post("/users/onboard", json=person, headers=admin)
    url = f"/profiles/{added.json()['profile_id']}"
    for step in range(1, 6):
        saved = await client.patch(
            url, json={"join_step": step, "date_of_birth": "2000-08-09"}, headers=admin
        )
        assert saved.status_code == 200, saved.text
    assert (saved.json()["status"], saved.json()["join_step"]) == ("active", 5)
    wishes = await client.put(f"{url}/preferences", json={"age_min": 25}, headers=admin)
    assert wishes.status_code == 200, wishes.text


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
        "Wrong Gender,wrong@example.com,,other-word\n"
        "Phone Only,,91000 00002,\n"
        "Last,last@example.com,,\n"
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
        "error",  # repeated in the file
        "error",
        "created",
        "created",
    ]
    assert (body["total"], body["created"], body["skipped"], body["errors"]) == (
        8,
        3,
        2,
        3,
    )
    assert [args[0] for args in invites] == ["first@example.com", "last@example.com"]
    assert (await _profile_of(db, "first@example.com")).gender.value == "female"
    last = await _profile_of(db, "last@example.com")
    assert (last.gender, last.join_step) == (None, 0)
    by_phone = await db.scalar(select(User).where(User.phone == "+919100000002"))
    assert by_phone.full_name == "Phone Only"


async def test_check_a_file_before_adding_anyone(client: AsyncClient, db, invites):
    centre, elsewhere = await make_tenant(db), await make_tenant(db)
    admin = await make_admin(db, centre)
    await make_user(db, elsewhere, email="known@example.com")
    await make_member(db, centre, mobile="919100000009")
    before = await db.scalar(select(func.count()).select_from(User))
    file = (
        "\ufeffName;Mobile Number;E-mail;Sex\r\n"
        "Anu;98400 11111;;F\r\n"
        ";;;\r\n"
        "Lakshmi;98400 0000;;female\r\n"
        ";9840011112;;female\r\n"
        "Ravi;9840011113;;yes\r\n"
        "Mani;;;male\r\n"
        "Devi;;devi@;female\r\n"
        "Known;;Known@example.com;male\r\n"
        "Known Phone;+91 91000-00009;;\r\n"
        "Anu Again;+919840011111;;female\r\n"
        "\u0b85\u0ba9\u0bc1;;anu@example.com;\u0baa\u0bc6\u0ba3\u0bcd\r\n"
    )
    with count_queries(db) as queries:
        done = await client.post(
            "/users/onboard/bulk/check", files={"file": ("m.csv", file)}, headers=admin
        )
    assert done.status_code == 200, done.text
    body = done.json()
    assert [(r["row"], r["status"], r["problem"]) for r in body["rows"]] == [
        (2, "ready", None),
        (4, "fix", "phone_wrong"),
        (5, "fix", "name_missing"),
        (6, "fix", "gender_wrong"),
        (7, "fix", "contact_missing"),
        (8, "fix", "email_wrong"),
        (9, "known", None),
        (10, "known", None),
        (11, "fix", "repeated"),
        (12, "ready", None),
    ]
    assert (body["ready"], body["known"], body["fix"]) == (2, 2, 6)
    first, wrong = body["rows"][:2]
    assert (first["phone"], first["gender"]) == ("+919840011111", "female")
    assert wrong["phone"] == "98400 0000"
    assert body["rows"][-1]["gender"] == "female"
    assert len(queries) <= 5  # however long the file is
    assert await db.scalar(select(func.count()).select_from(User)) == before
    assert invites == []


@pytest.mark.parametrize(
    "file, code",
    [
        ("full_name,city\nAnu,Salem\n", "columns_missing"),
        ("", "columns_missing"),
        ("full_name,phone\n,\n", "no_rows"),
        ("full_name,phone\n" + "Anu,9840011111\n" * 1001, "too_many_rows"),
    ],
)
async def test_a_file_that_cannot_be_read(client: AsyncClient, db, file, code):
    admin = await make_admin(db, await make_tenant(db))
    for path in ("/users/onboard/bulk/check", "/users/onboard/bulk"):
        refused = await client.post(
            path, files={"file": ("m.csv", file)}, headers=admin
        )
        assert (refused.status_code, refused.json()["code"]) == (422, code)


async def test_platform_admin_must_name_a_centre(client: AsyncClient, db):
    admin = headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))
    person = {"full_name": "Priya", "email": "p@example.com", "gender": "female"}
    file = {"file": ("m.csv", "full_name,email\n")}
    for response in (
        await client.post("/users/onboard", json=person, headers=admin),
        await client.post("/users/onboard/bulk", files=file, headers=admin),
        await client.post("/users/onboard/bulk/check", files=file, headers=admin),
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
