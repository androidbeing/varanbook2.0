"""Browsing, editing and removing profiles, as members and centres use them."""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.partner_preference import PartnerPreference
from app.models.profile import Profile
from app.models.shortlist import Shortlist
from app.models.user import User, UserRole
from tests.conftest import make_tenant, make_user
from tests.helpers import connect, headers_for, make_admin, make_member

pytestmark = pytest.mark.asyncio


async def _names(client: AsyncClient, headers: dict, **query) -> list[str]:
    response = await client.get("/profiles/", params=query, headers=headers)
    assert response.status_code == 200, response.text
    return [p["full_name"] for p in response.json()["items"]]


async def _named(db, tenant, name: str, gender: str = "female", **fields):
    account = {"full_name": name, **fields.pop("user_fields", {})}
    return await make_member(db, tenant, gender, account, **fields)


# ── Browsing ──────────────────────────────────────────────────────────────────
async def test_member_sees_active_people_of_the_other_gender(client: AsyncClient, db):
    centre, other = await make_tenant(db), await make_tenant(db)
    me = await _named(db, centre, "Me", "male")
    await _named(db, centre, "Anu")
    await _named(db, centre, "Man", "male")
    await _named(db, centre, "Closed", user_fields={"is_active": False})
    await _named(db, other, "Elsewhere")
    suspended = await _named(db, centre, "Suspended")
    suspended.profile.status = "suspended"
    await db.flush()

    assert await _names(client, me.headers) == ["Anu"]
    # The member cannot choose another gender or status.
    assert await _names(client, me.headers, gender="male") == ["Anu"]
    assert await _names(client, me.headers, status="suspended") == ["Anu"]


async def test_member_without_a_gender_may_choose_one(client: AsyncClient, db):
    centre = await make_tenant(db)
    me = await _named(db, centre, "Me", None)
    await _named(db, centre, "Anu")
    await _named(db, centre, "Ravi", "male")

    assert sorted(await _names(client, me.headers)) == ["Anu", "Ravi"]
    assert await _names(client, me.headers, gender="male") == ["Ravi"]
    no_profile = headers_for(await make_user(db, centre))
    assert len(await _names(client, no_profile)) == 3


async def test_blocks_hide_both_ways(client: AsyncClient, db):
    centre = await make_tenant(db)
    me = await _named(db, centre, "Me", "male")
    anu, banu = await _named(db, centre, "Anu"), await _named(db, centre, "Banu")
    await _named(db, centre, "Chitra")
    for blocker, blocked in ((me, anu), (banu, me)):
        await client.post(
            "/safety/blocks",
            json={"profile_id": str(blocked.profile.id)},
            headers=blocker.headers,
        )
    assert await _names(client, me.headers) == ["Chitra"]


async def test_filters_and_search(client: AsyncClient, db):
    centre = await make_tenant(db)
    me = await _named(db, centre, "Me", "male")
    await _named(db, centre, "Anu Devi", city="Chennai", dhosam="none")
    await _named(db, centre, "Banu", city="West Chennai", dhosam="chevvai")
    await _named(db, centre, "செல்வி", city="Madurai", dhosam="none")

    assert sorted(await _names(client, me.headers, city="chennai")) == [
        "Anu Devi",
        "Banu",
    ]
    assert await _names(client, me.headers, city="chennai", dhosam="none") == [
        "Anu Devi"
    ]
    assert await _names(client, me.headers, search="DEVI") == ["Anu Devi"]
    assert await _names(client, me.headers, search="செல்") == ["செல்வி"]
    assert await _names(client, me.headers, search="' OR 'a'='a") == []


async def test_centre_sees_everyone_except_leaving_members(client: AsyncClient, db):
    centre = await make_tenant(db)
    admin = await make_admin(db, centre)
    await _named(db, centre, "Anu")
    await _named(db, centre, "Closed", user_fields={"is_active": False})
    ravi = await _named(db, centre, "Ravi", "male")
    leaving = await _named(db, centre, "Leaving")
    await client.post(
        "/users/me/deletion", json={"password": "Test@1234"}, headers=leaving.headers
    )
    matched = await client.patch(
        f"/profiles/{ravi.profile.id}/status",
        json={"status": "matched"},
        headers=admin,
    )
    assert matched.json()["status"] == "matched"

    assert sorted(await _names(client, admin)) == ["Anu", "Closed", "Ravi"]
    assert await _names(client, admin, status="matched") == ["Ravi"]
    assert sorted(await _names(client, admin, gender="female")) == ["Anu", "Closed"]


async def test_platform_admin_has_no_centre_to_browse(client: AsyncClient, db):
    await _named(db, await make_tenant(db), "Anu")
    admin = headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))
    assert await _names(client, admin) == []


async def test_pages(client: AsyncClient, db):
    centre = await make_tenant(db)
    me = await _named(db, centre, "Me", "male")
    for number in range(5):
        await _named(db, centre, f"Member {number}", city="Chennai")

    for query in ({}, {"city": "chennai"}):
        seen = []
        for page in (1, 2, 3):
            answer = await client.get(
                "/profiles/",
                params={"page": page, "size": 2, **query},
                headers=me.headers,
            )
            body = answer.json()
            assert (body["total"], body["pages"], body["page"]) == (5, 3, page)
            seen.append([p["full_name"] for p in body["items"]])
        assert [len(names) for names in seen] == [2, 2, 1]
        assert len({name for names in seen for name in names}) == 5


async def test_locked_centre_shows_only_the_same_caste(client: AsyncClient, db):
    centre = await make_tenant(db, caste_locked=True)
    me = await _named(db, centre, "Me", "male", caste="Iyer")
    unset = await _named(db, centre, "Unset", "male")
    await _named(db, centre, "Anu", caste="Iyer")
    banu = await _named(db, centre, "Banu", caste="Nadar")

    assert await _names(client, me.headers) == ["Anu"]
    empty = (await client.get("/profiles/", headers=unset.headers)).json()
    assert (empty["items"], empty["total"], empty["caste_missing"]) == ([], 0, True)
    url = f"/profiles/{banu.profile.id}"
    assert (await client.get(url, headers=me.headers)).status_code == 403
    admin = await make_admin(db, centre)
    assert (await client.get(url, headers=admin)).status_code == 200


# ── One profile ───────────────────────────────────────────────────────────────
async def test_other_centres_profiles_are_refused(client: AsyncClient, db):
    theirs = await _named(db, await make_tenant(db), "Theirs")
    centre = await make_tenant(db)
    url = f"/profiles/{theirs.profile.id}"
    for headers in (
        await make_admin(db, centre),
        (await _named(db, centre, "Me", "male")).headers,
    ):
        assert (await client.get(url, headers=headers)).status_code == 403
        assert (await client.patch(url, json={}, headers=headers)).status_code == 403
        assert (
            await client.get(url + "/preferences", headers=headers)
        ).status_code == (404)
    platform = headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))
    assert (await client.get(url, headers=platform)).status_code == 200


async def test_missing_profiles(client: AsyncClient, db):
    centre = await make_tenant(db)
    headers = headers_for(await make_user(db, centre))
    assert (await client.get("/profiles/me", headers=headers)).status_code == 404
    changed = await client.patch("/profiles/me", json={}, headers=headers)
    assert changed.status_code == 404
    unknown = await client.get(f"/profiles/{uuid.uuid4()}", headers=headers)
    assert unknown.status_code == 404


async def test_saving_opens_a_draft_and_clears_fields(client: AsyncClient, db):
    me = await _named(db, await make_tenant(db), "Me", "male", city="Madurai")
    me.profile.status = "draft"
    await db.flush()
    saved = await client.patch(
        "/profiles/me",
        json={"caste": "Iyer", "city": None, "gender": "female"},
        headers=me.headers,
    )
    body = saved.json()
    assert (body["status"], body["caste"], body["city"]) == ("active", "Iyer", None)
    # The gender was set by the centre.
    assert (body["gender"], body["full_name"]) == ("male", "Me")


async def test_removing_a_profile_removes_the_member(client: AsyncClient, db):
    centre = await make_tenant(db)
    admin = await make_admin(db, centre)
    me, anu = await _named(db, centre, "Me", "male"), await _named(db, centre, "Anu")
    await connect(db, me, anu)
    await client.put(
        f"/profiles/{me.profile.id}/preferences", json={}, headers=me.headers
    )
    url = f"/profiles/{me.profile.id}"
    assert (await client.delete(url, headers=anu.headers)).status_code == 403
    assert (await client.delete(url, headers=admin)).status_code == 204

    assert (await client.get("/users/me", headers=me.headers)).status_code == 401
    db.expunge_all()

    async def count(model) -> int:
        return await db.scalar(select(func.count()).select_from(model))

    assert await count(Shortlist) == await count(PartnerPreference) == 0
    assert (await count(Profile), await count(User)) == (1, 2)


# ── Partner preferences ───────────────────────────────────────────────────────
async def test_preferences_are_saved_and_replaced(
    client: AsyncClient, db: AsyncSession
):
    centre = await make_tenant(db)
    me, anu = await _named(db, centre, "Me", "male"), await _named(db, centre, "Anu")
    url = f"/profiles/{me.profile.id}/preferences"
    assert (await client.get(url, headers=me.headers)).json() is None

    first = {"age_min": 21, "age_max": 30, "castes": ["ஐயர்", "Iyer"]}
    saved = await client.put(url, json=first, headers=me.headers)
    assert saved.status_code == 200, saved.text
    again = await client.put(url, json={"age_min": 25}, headers=me.headers)
    assert again.json()["id"] == saved.json()["id"]
    read = (await client.get(url, headers=anu.headers)).json()
    assert (read["age_min"], read["age_max"], read["castes"]) == (25, None, [])
    assert (await client.put(url, json={}, headers=anu.headers)).status_code == 403
    admin = await make_admin(db, centre)
    assert (await client.put(url, json={}, headers=admin)).status_code == 200
