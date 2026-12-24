"""Communities, self-registration and centre onboarding, as the screens use them."""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import UserRole
from app.services.email import EmailService
from tests.conftest import make_tenant, make_user
from tests.helpers import headers_for, make_admin, make_member

pytestmark = pytest.mark.asyncio


async def _super_admin(db) -> dict:
    return headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))


def _centre(**changes) -> dict:
    return {
        "name": "New Centre",
        "slug": f"new-{uuid.uuid4().hex[:6]}",
        "contact_email": "new@example.com",
        "contact_person": "Ravi",
        "contact_number": "+919876543210",
        "pin": "600001",
        **changes,
    }


# ── Communities ───────────────────────────────────────────────────────────────
async def test_admin_edits_communities_of_own_centre_only(
    client: AsyncClient, db: AsyncSession
):
    mine = await make_tenant(db, castes=["Iyer"])
    other = await make_tenant(db, castes=["Nadar"])
    admin = await make_admin(db, mine)
    other_admin = await make_admin(db, other)

    replaced = await client.put(
        "/castes/", json=[" Iyer ", "Mudaliar", "", "Iyer"], headers=admin
    )
    assert replaced.json() == ["Iyer", "Mudaliar"]
    added = await client.post("/castes/", params={"caste": " Pillai "}, headers=admin)
    assert added.status_code == 201
    assert added.json() == ["Iyer", "Mudaliar", "Pillai"]
    removed = await client.delete("/castes/Iyer", headers=admin)
    assert removed.json() == ["Mudaliar", "Pillai"]

    assert (await client.get("/castes/", headers=admin)).json() == [
        "Mudaliar",
        "Pillai",
    ]
    assert (await client.get("/castes/", headers=other_admin)).json() == ["Nadar"]


async def test_community_mistakes_are_refused(client: AsyncClient, db: AsyncSession):
    centre = await make_tenant(db, castes=["Iyer"])
    admin = await make_admin(db, centre)
    member = (await make_member(db, centre)).headers

    async def add(caste, headers=admin):
        r = await client.post("/castes/", params={"caste": caste}, headers=headers)
        return r.status_code

    assert await add("Iyer") == 409
    assert await add("  ") == 422
    assert await add("Pillai", member) == 403
    assert (await client.delete("/castes/Nobody", headers=admin)).status_code == 404


async def test_community_lock(client: AsyncClient, db: AsyncSession):
    admin = await make_admin(db, await make_tenant(db))
    url = "/castes/lock-status"

    assert (await client.get(url, headers=admin)).json() == {"caste_locked": False}
    changed = await client.put(url, json={"caste_locked": True}, headers=admin)
    assert changed.json() == {"caste_locked": True}
    assert (await client.get(url, headers=admin)).json() == {"caste_locked": True}


async def test_user_without_a_centre(client: AsyncClient, db: AsyncSession):
    admin = await _super_admin(db)

    assert (await client.get("/castes/", headers=admin)).json() == []
    lock = await client.get("/castes/lock-status", headers=admin)
    assert lock.json() == {"caste_locked": False}
    for response in (
        await client.put("/castes/", json=["Iyer"], headers=admin),
        await client.get("/self-registration/status", headers=admin),
        await client.put(
            "/self-registration/status", json={"enabled": True}, headers=admin
        ),
    ):
        assert response.status_code == 400
        assert response.json() == {"detail": "User has no tenant."}


# ── Self-registration ─────────────────────────────────────────────────────────
async def test_admin_switches_self_registration(client: AsyncClient, db: AsyncSession):
    centre = await make_tenant(db, slug="switch-me")
    admin = await make_admin(db, centre)
    url = "/self-registration/status"

    assert (await client.get(url, headers=admin)).json() == {
        "enabled": False,
        "join_url_slug": "switch-me",
    }
    changed = await client.put(url, json={"enabled": True}, headers=admin)
    assert changed.json()["enabled"] is True
    # The join page accepts the address in any case.
    page = await client.get("/public/tenant/SWITCH-ME")
    assert page.json()["self_registration_enabled"] is True


async def test_join_page_hides_unknown_and_closed_centres(
    client: AsyncClient, db: AsyncSession
):
    await make_tenant(db, slug="closed-centre", is_active=False)
    for slug in ("closed-centre", "no-such-centre"):
        response = await client.get(f"/public/tenant/{slug}")
        assert response.status_code == 404
        assert response.json() == {"detail": "Centre not found."}


# ── Onboarding a centre ───────────────────────────────────────────────────────
async def test_create_centre_with_its_first_admin(
    client: AsyncClient, db: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    sent = []

    async def _send(**kwargs):
        sent.append(kwargs)

    monkeypatch.setattr(EmailService, "send_member_invite", _send)

    created = await client.post(
        "/admin/tenants/",
        json=_centre(admin_email="first@example.com"),
        headers=await _super_admin(db),
    )
    assert created.status_code == 201, created.text
    password = created.json()["temp_password"]
    assert sent[0]["to_email"] == "first@example.com"
    assert sent[0]["full_name"] == "Ravi"

    login = await client.post(
        "/auth/login", json={"email": "first@example.com", "password": password}
    )
    assert login.status_code == 200, login.text


async def test_list_centres_with_member_counts(client: AsyncClient, db: AsyncSession):
    headers = await _super_admin(db)
    busy = await make_tenant(db)
    closed = await make_tenant(db, is_active=False)
    await make_member(db, busy)
    await make_member(db, busy)
    await make_member(db, busy, user_fields={"is_active": False})
    await make_admin(db, busy)

    everything = (await client.get("/admin/tenants/", headers=headers)).json()
    counts = {c["id"]: c["active_members_count"] for c in everything["items"]}
    assert counts == {str(busy.id): 2, str(closed.id): 0}

    active = (
        await client.get("/admin/tenants/?is_active=true", headers=headers)
    ).json()
    assert (active["total"], len(active["items"])) == (1, 1)
    second = (
        await client.get("/admin/tenants/?page=2&page_size=1", headers=headers)
    ).json()
    assert (second["total"], len(second["items"])) == (2, 1)


async def test_unknown_centre_is_not_found(client: AsyncClient, db: AsyncSession):
    headers = await _super_admin(db)
    url = f"/admin/tenants/{uuid.uuid4()}"
    for response in (
        await client.get(url, headers=headers),
        await client.patch(url, json={"name": "New name"}, headers=headers),
        await client.delete(url, headers=headers),
    ):
        assert response.status_code == 404


async def test_centre_staff_cannot_manage_centres(
    client: AsyncClient, db: AsyncSession
):
    other = await make_tenant(db)
    admin = await make_admin(db, await make_tenant(db))
    url = f"/admin/tenants/{other.id}"
    for response in (
        await client.get("/admin/tenants/", headers=admin),
        await client.get(url, headers=admin),
        await client.patch(url, json={"name": "Taken over"}, headers=admin),
        await client.delete(url, headers=admin),
    ):
        assert response.status_code == 403
