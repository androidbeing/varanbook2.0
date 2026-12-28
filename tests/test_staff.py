"""Inviting a centre's staff, turning a centre off, and what the platform may see."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.auth.jwt import create_access_token, create_invitation_token
from app.models.user import UserRole
from app.services.email import EmailService
from tests.conftest import make_tenant, make_user
from tests.helpers import headers_for, make_admin, make_member

pytestmark = pytest.mark.asyncio

PASSWORD = "Choose@1234"
PHONE = "+919840011111"
PRIYA = {"full_name": "L. Priya", "phone": PHONE}


async def _platform(db) -> dict:
    return headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))


async def _invite(client, headers, body=PRIYA, base="/centre/staff"):
    answer = await client.post(base, json=body, headers=headers)
    assert answer.status_code == 201, answer.text
    return answer.json()


async def _accept(client, token, password=PASSWORD):
    body = {"token": token, "new_password": password}
    return await client.post("/auth/invitation/accept", json=body)


@pytest.fixture
def emails(monkeypatch) -> list[tuple]:
    sent = []

    async def _send(*args):
        sent.append(args)

    monkeypatch.setattr(EmailService, "send_staff_invite", _send)
    return sent


# ── Invitations ───────────────────────────────────────────────────────────────
@pytest.mark.parametrize("by_platform", [True, False])
async def test_an_invited_person_sets_their_own_password(
    client: AsyncClient, db, emails, by_platform
):
    centre = await make_tenant(db, name="Murugan Centre")
    if by_platform:
        base, headers = f"/admin/tenants/{centre.id}/staff", await _platform(db)
    else:
        base, headers = "/centre/staff", await make_admin(db, centre)
    invited = await _invite(client, headers, base=base)
    assert invited["staff"]["state"] == "invited"
    assert emails == []

    token = invited["token"]
    seen = await client.post("/auth/invitation", json={"token": token})
    assert seen.json() == {
        "full_name": "L. Priya",
        "centre_name": "Murugan Centre",
        "phone": PHONE,
        "email": None,
    }
    assert (await _accept(client, token, "short")).status_code == 422
    accepted = await _accept(client, token)
    assert accepted.status_code == 200, accepted.text
    me = {"Authorization": f"Bearer {accepted.json()['access_token']}"}
    [priya] = [
        one
        for one in (await client.get("/centre/staff", headers=me)).json()["items"]
        if one["phone"] == PHONE
    ]
    assert priya["state"] == "active"

    # The link worked once, and only as an invitation.
    for answer in (
        await _accept(client, token, "Another@1234"),
        await client.post("/auth/invitation", json={"token": token}),
    ):
        assert answer.status_code == 400
        assert answer.json()["code"] == "invitation_ended"
    login = {"phone": PHONE, "password": PASSWORD}
    assert (await client.post("/auth/login", json=login)).status_code == 200


async def test_an_email_address_gets_the_link(client: AsyncClient, db, emails):
    admin = await make_admin(db, await make_tenant(db, name="Murugan Centre"))
    body = {**PRIYA, "email": "Priya@Example.com"}
    invited = await _invite(client, admin, body)
    [(to, name, centre, token, _days)] = emails
    assert (to, name, centre) == ("priya@example.com", "L. Priya", "Murugan Centre")
    assert token == invited["token"]
    again = await client.post(
        f"/centre/staff/{invited['staff']['id']}/invitation", headers=admin
    )
    assert again.status_code == 200
    assert len(emails) == 2


async def test_other_tokens_are_not_invitations(client: AsyncClient, db):
    centre = await make_tenant(db)
    user = await make_user(db, centre, role=UserRole.ADMIN)
    invitation = create_invitation_token(user.id, centre.id, 7)
    for token in (
        "nonsense",
        create_access_token(user.id, centre.id, "admin"),
        create_invitation_token(user.id, centre.id, -1),
        create_invitation_token(uuid.uuid4(), centre.id, 7),
    ):
        assert (await _accept(client, token)).status_code == 400
    # Nor does an invitation open anything else.
    headers = {"Authorization": f"Bearer {invitation}"}
    assert (await client.get("/users/me", headers=headers)).status_code == 401
    refresh = await client.post("/auth/refresh", json={"refresh_token": invitation})
    assert refresh.status_code == 401


async def test_who_cannot_be_invited(client: AsyncClient, db):
    centre = await make_tenant(db, max_admins=3)
    admin = await make_admin(db, centre)
    # Saved by an older server, without the plus sign.
    await make_user(db, centre, email="in@use.com", phone="919840022222")
    for body, status in (
        ({"full_name": "Nobody"}, 422),
        ({**PRIYA, "phone": "9840011111"}, 422),
        ({**PRIYA, "phone": "+919840022222"}, 409),
        ({**PRIYA, "email": "IN@use.com"}, 409),
    ):
        answer = await client.post("/centre/staff", json=body, headers=admin)
        assert answer.status_code == status, answer.text
    assert answer.json()["code"] == "known"
    member = (await make_member(db, centre)).headers
    refused = await client.post("/centre/staff", json=PRIYA, headers=member)
    assert refused.status_code == 403


async def test_the_package_limits_the_staff(client: AsyncClient, db):
    centre = await make_tenant(db, max_admins=2)
    admin = await make_admin(db, centre)
    priya = (await _invite(client, admin))["staff"]
    another = {"full_name": "R. Kumar", "phone": "+919840033333"}
    full = await client.post("/centre/staff", json=another, headers=admin)
    assert (full.status_code, full.json()["code"]) == (409, "staff_limit")
    assert full.json()["most"] == 2

    url = f"/centre/staff/{priya['id']}"
    off = await client.patch(url, json={"is_active": False}, headers=admin)
    assert off.json()["state"] == "off"
    await _invite(client, admin, another)
    on = await client.patch(url, json={"is_active": True}, headers=admin)
    assert (on.status_code, on.json()["code"]) == (409, "staff_limit")


async def test_a_colleague_who_left_is_signed_out(client: AsyncClient, db):
    centre = await make_tenant(db)
    admin = await make_user(db, centre, role=UserRole.ADMIN)
    headers = headers_for(admin)
    invited = await _invite(client, headers)
    tokens = (await _accept(client, invited["token"])).json()
    url = f"/centre/staff/{invited['staff']['id']}"
    joined = await client.post(f"{url}/invitation", headers=headers)
    assert (joined.status_code, joined.json()["code"]) == (409, "not_invited")

    await client.patch(url, json={"is_active": False}, headers=headers)
    theirs = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert (await client.get("/users/me", headers=theirs)).status_code == 401
    refresh = {"refresh_token": tokens["refresh_token"]}
    assert (await client.post("/auth/refresh", json=refresh)).status_code == 401

    own = await client.patch(
        f"/centre/staff/{admin.id}", json={"is_active": False}, headers=headers
    )
    assert (own.status_code, own.json()["code"]) == (409, "own_account")
    member = await make_member(db, centre)
    for account in (member.user.id, uuid.uuid4()):
        answer = await client.patch(
            f"/centre/staff/{account}", json={"is_active": False}, headers=headers
        )
        assert answer.status_code == 404


# ── Turning a centre off ──────────────────────────────────────────────────────
async def test_nobody_of_a_centre_that_is_off_can_sign_in(client: AsyncClient, db):
    centre = await make_tenant(db)
    platform = await _platform(db)
    staff = await make_user(db, centre, role=UserRole.ADMIN)
    member = (await make_member(db, centre)).user

    async def sign_in(user):
        body = {"email": user.email, "password": "Test@1234"}
        return await client.post("/auth/login", json=body)

    token = (await sign_in(member)).json()["refresh_token"]
    url = f"/admin/tenants/{centre.id}"
    body = {"is_active": False, "turned_off_reason": "Not paid since May"}
    off = await client.patch(url, json=body, headers=platform)
    assert off.json()["turned_off_reason"] == "Not paid since May"

    refused = await sign_in(staff)
    assert refused.status_code == 403
    assert refused.json()["code"] == "centre_off"
    assert refused.json()["reason"] == "Not paid since May"
    # Members do not hear why.
    refused = (await sign_in(member)).json()
    assert (refused["code"], refused["reason"]) == ("centre_off", None)
    refresh = await client.post("/auth/refresh", json={"refresh_token": token})
    assert (refresh.status_code, refresh.json()["code"]) == (401, "centre_off")

    on = await client.patch(url, json={"is_active": True}, headers=platform)
    assert on.json()["turned_off_reason"] is None
    assert (await sign_in(staff)).status_code == 200


# ── What the platform sees ────────────────────────────────────────────────────
async def test_the_platform_sees_numbers_and_not_members(client: AsyncClient, db):
    centre = await make_tenant(db, address="12 Car Street")
    platform = await _platform(db)
    photo = f"profile_photo/{centre.id}/1.jpg"
    member = await make_member(db, centre, photo_keys=[photo])
    now = datetime.now(UTC)
    await make_user(db, centre, role=UserRole.ADMIN, last_login_at=now)
    long_ago = now - timedelta(days=90)
    await make_user(db, centre, role=UserRole.ADMIN, last_login_at=long_ago)
    await make_user(db, centre, role=UserRole.ADMIN, is_active=False)

    url = f"/profiles/{member.profile.id}"
    for method, path, body in (
        ("GET", url, None),
        ("PATCH", url, {"city": "Salem"}),
        ("DELETE", url, None),
        ("GET", f"{url}/preferences", None),
        ("GET", f"/files/presign-get?key={photo}", None),
        ("GET", f"/centre/members/{member.profile.id}", None),
        ("GET", "/centre/members", None),
        ("GET", "/centre/staff", None),
    ):
        answer = await client.request(method, path, json=body, headers=platform)
        assert answer.status_code in (403, 404), (path, answer.text)

    one = (await client.get(f"/admin/tenants/{centre.id}", headers=platform)).json()
    assert (one["active_members_count"], one["staff_count"]) == (1, 2)
    assert one["address"] == "12 Car Street"
    assert datetime.fromisoformat(one["staff_seen_at"]).date() == now.date()
    listed = (await client.get("/admin/tenants/", headers=platform)).json()["items"]
    assert listed == [one]


async def test_activity_names_who_did_what(client: AsyncClient, db):
    admin = await make_user(
        db, None, role=UserRole.SUPER_ADMIN, full_name="Varanbook Admin"
    )
    platform = headers_for(admin)
    centre = await make_tenant(db)
    staff = await make_admin(db, centre)
    url = f"/admin/tenants/{centre.id}"

    async def change(**body):
        assert (await client.patch(url, json=body, headers=platform)).is_success

    await change(max_users=800)
    await change(max_users=800)  # already so
    await change(name="A new name")
    await client.put("/tenant/payment-info", json={"upi_id": "a@upi"}, headers=staff)
    await _invite(client, staff)
    await change(is_active=False, turned_off_reason="Closed")
    await client.delete(url, headers=platform)

    async def seen(**query) -> list[dict]:
        answer = await client.get("/admin/activity", params=query, headers=platform)
        assert answer.status_code == 200, answer.text
        return answer.json()["items"]

    items = await seen()
    assert sorted(item["action"] for item in items) == [
        "centre.changed",
        "centre.limits",
        "centre.payment_details",
        "centre.turned_off",
        "staff.invited",
    ]
    about = {item["action"]: item for item in items}
    limits = about["centre.limits"]
    assert limits["by_name"] == "Varanbook Admin"
    assert limits["centre_id"] == str(centre.id)
    assert limits["about"]["max_users"] == 800
    assert about["staff.invited"]["about"] == {"name": "L. Priya"}
    assert about["centre.turned_off"]["about"] == {"reason": "Closed"}
    assert await seen(centre_id=str(uuid.uuid4())) == []
    assert (await client.get("/admin/activity", headers=staff)).status_code == 403


async def test_a_plan_can_have_a_number_of_interests(client: AsyncClient, db):
    platform = await _platform(db)
    body = {"name": "Silver", "duration_months": 3, "base_price_inr": "2000"}
    url = "/admin/plan-templates/"
    plan = (
        await client.post(url, json={**body, "max_interests": 10}, headers=platform)
    ).json()
    assert plan["max_interests"] == 10
    changed = await client.patch(
        f"{url}{plan['id']}", json={"max_interests": None}, headers=platform
    )
    assert changed.json()["max_interests"] is None


async def test_a_visit_is_kept_once_a_day(client: AsyncClient, db):
    centre = await make_tenant(db)
    user = await make_user(db, centre, role=UserRole.ADMIN)
    login = {"email": user.email, "password": "Test@1234"}
    token = (await client.post("/auth/login", json=login)).json()["refresh_token"]
    user.last_login_at = datetime.now(UTC) - timedelta(days=40)
    await db.flush()
    await client.post("/auth/refresh", json={"refresh_token": token})
    platform = await _platform(db)
    one = (await client.get(f"/admin/tenants/{centre.id}", headers=platform)).json()
    seen = datetime.fromisoformat(one["staff_seen_at"])
    seen = seen if seen.tzinfo else seen.replace(tzinfo=UTC)
    assert datetime.now(UTC) - seen < timedelta(minutes=5)
