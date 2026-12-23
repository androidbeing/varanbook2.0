"""Hidden profile sections never leave the server, and members edit only themselves."""

import uuid

import pytest

from app.models.shortlist import ShortlistStatus
from app.routers import files
from tests.conftest import make_tenant
from tests.helpers import connect, make_admin, make_member

pytestmark = pytest.mark.asyncio

SECRETS = {
    "mobile": "+919876511111",
    "whatsapp": "+919876511112",
    "native_place": "Karaikudi",
    "father_name": "Father",
    "siblings_details": "One brother",
    "income_range": "5_to_10l",
    "working_at": "Acme",
    "birth_place": "Madurai",
    "rashi": "mesha",
    "dhosam": "chevvai",
}
SECTION_FLAGS = ["photo", "birth", "professional", "family", "contact", "horoscope"]


async def _pair(db, **target_fields):
    tenant = await make_tenant(db)
    viewer = await make_member(db, tenant, "male")
    fields = {
        **SECRETS,
        "photo_keys": [f"profile_photo/{tenant.id}/2026/a.jpg"],
        "horoscope_key": f"horoscope/{tenant.id}/2026/h.pdf",
        **target_fields,
    }
    return tenant, viewer, await make_member(db, tenant, "female", **fields)


async def _read_everywhere(client, db, viewer, target) -> dict[str, dict]:
    """The target profile as returned by every endpoint that can show it."""
    await connect(db, viewer, target, ShortlistStatus.SHORTLISTED)
    await connect(db, target, viewer, ShortlistStatus.SHORTLISTED)
    out = {}
    out["detail"] = (
        await client.get(f"/profiles/{target.profile.id}", headers=viewer.headers)
    ).json()
    for path in ("/profiles/", "/shortlists/shortlisted-profiles"):
        out[path] = (await client.get(path, headers=viewer.headers)).json()["items"][0]
    for path in ("/shortlists/sent-interests", "/shortlists/received-interests"):
        out[path] = (await client.get(path, headers=viewer.headers)).json()["items"][0][
            "profile"
        ]
    return out


async def test_hidden_sections_are_removed_from_every_endpoint(client, db):
    _, viewer, target = await _pair(db)

    for path, data in (await _read_everywhere(client, db, viewer, target)).items():
        leaked = [
            k for k in (*SECRETS, "photo_keys", "horoscope_key", "manglik") if data[k]
        ]
        assert not leaked, f"{path} leaked {leaked}"
        assert data["full_name"] and data["gender"] == "female"


async def test_shared_sections_are_returned_but_phone_waits_for_acceptance(client, db):
    _, viewer, target = await _pair(db, **{f"{s}_visible": True for s in SECTION_FLAGS})

    data = (
        await client.get(f"/profiles/{target.profile.id}", headers=viewer.headers)
    ).json()

    assert data["father_name"] == "Father"
    assert data["native_place"] == "Karaikudi"
    assert data["photo_keys"] and data["horoscope_key"]
    assert data["mobile"] is None and data["whatsapp"] is None


async def test_accepted_connection_sees_everything(client, db):
    _, viewer, target = await _pair(db)
    await connect(db, target, viewer)

    detail = (
        await client.get(f"/profiles/{target.profile.id}", headers=viewer.headers)
    ).json()
    listed = (
        await client.get("/shortlists/received-interests", headers=viewer.headers)
    ).json()

    for data in (detail, listed["items"][0]["profile"]):
        assert data["mobile"] == SECRETS["mobile"]
        assert data["photo_keys"] and data["horoscope_key"]


async def test_owner_and_centre_see_everything(client, db):
    tenant, _, target = await _pair(db)

    for headers in (target.headers, await make_admin(db, tenant)):
        data = (
            await client.get(f"/profiles/{target.profile.id}", headers=headers)
        ).json()
        assert data["mobile"] == SECRETS["mobile"]


async def test_hidden_personal_section_is_removed(client, db):
    _, viewer, target = await _pair(
        db, personal_visible=False, height_cm=160, marital_status="divorced"
    )

    data = (
        await client.get(f"/profiles/{target.profile.id}", headers=viewer.headers)
    ).json()

    assert data["height_cm"] is None and data["marital_status"] is None


async def test_member_cannot_edit_another_member(client, db):
    _, viewer, target = await _pair(db)

    resp = await client.patch(
        f"/profiles/{target.profile.id}",
        json={"city": "Hacked"},
        headers=viewer.headers,
    )

    assert resp.status_code == 403
    await db.refresh(target.profile)
    assert target.profile.city != "Hacked"


async def test_locked_gender_cannot_be_changed_through_the_id_route(client, db):
    _, viewer, _ = await _pair(db)

    resp = await client.patch(
        f"/profiles/{viewer.profile.id}",
        json={"gender": "female", "city": "Salem"},
        headers=viewer.headers,
    )

    assert resp.json()["gender"] == "male"
    assert resp.json()["city"] == "Salem"


# ── Files ─────────────────────────────────────────────────────────────────────


@pytest.fixture
def s3(monkeypatch):
    deleted: list[str] = []
    monkeypatch.setattr(
        files._s3,
        "generate_presigned_get",
        lambda key, expiry=900: f"https://s3/{key}",
        raising=False,
    )
    monkeypatch.setattr(files._s3, "delete_object", deleted.append, raising=False)
    return deleted


async def _view(client, key, headers) -> int:
    return (
        await client.get("/files/presign-get", params={"key": key}, headers=headers)
    ).status_code


async def test_hidden_photo_link_is_refused_until_accepted(client, db, s3):
    _, viewer, target = await _pair(db)
    keys = [target.profile.photo_keys[0], target.profile.horoscope_key]

    assert [await _view(client, k, viewer.headers) for k in keys] == [404, 404]
    await connect(db, viewer, target)
    assert [await _view(client, k, viewer.headers) for k in keys] == [200, 200]


async def test_centre_opens_files_only_in_its_own_tenant(client, db, s3):
    tenant, _, target = await _pair(db)
    key = target.profile.horoscope_key

    assert await _view(client, key, await make_admin(db, tenant)) == 200
    assert await _view(client, key, await make_admin(db, await make_tenant(db))) == 404


async def test_centre_logo_is_open_to_its_members(client, db, s3):
    tenant, viewer, _ = await _pair(db)

    assert (
        await _view(client, f"tenant_logo/{tenant.id}/2026/l.png", viewer.headers)
        == 200
    )
    assert (
        await _view(client, f"tenant_logo/{uuid.uuid4()}/2026/l.png", viewer.headers)
        == 404
    )


async def test_member_cannot_add_or_remove_another_members_photos(client, db, s3):
    tenant, viewer, target = await _pair(db)
    base = f"/files/profiles/{target.profile.id}"

    add = await client.patch(
        f"{base}/media",
        params={
            "object_key": f"profile_photo/{tenant.id}/2026/new.jpg",
            "purpose": "profile_photo",
        },
        headers=viewer.headers,
    )
    remove = await client.delete(
        f"{base}/photos",
        params={"object_key": target.profile.photo_keys[0]},
        headers=viewer.headers,
    )

    assert (add.status_code, remove.status_code) == (403, 403)
    assert s3 == []


@pytest.mark.parametrize("route", ["media", "avatar", "me"])
async def test_member_cannot_claim_another_members_file(client, db, s3, route):
    """Otherwise claiming a hidden photo would unlock it."""
    _, viewer, target = await _pair(db)
    key = target.profile.photo_keys[0]

    if route == "media":
        resp = await client.patch(
            f"/files/profiles/{viewer.profile.id}/media",
            params={"object_key": key, "purpose": "profile_photo"},
            headers=viewer.headers,
        )
    elif route == "avatar":
        resp = await client.patch(
            "/files/users/me/avatar", params={"object_key": key}, headers=viewer.headers
        )
    else:
        resp = await client.patch(
            "/users/me", json={"avatar_key": key}, headers=viewer.headers
        )

    assert resp.status_code == 400
    assert await _view(client, key, viewer.headers) == 404


async def test_owner_registers_and_opens_own_files(client, db, s3):
    tenant, viewer, _ = await _pair(db)
    photo = f"profile_photo/{tenant.id}/2026/mine.jpg"
    avatar = f"avatar/{tenant.id}/2026/me.jpg"

    add = await client.patch(
        f"/files/profiles/{viewer.profile.id}/media",
        params={"object_key": photo, "purpose": "profile_photo"},
        headers=viewer.headers,
    )
    ava = await client.patch(
        "/files/users/me/avatar", params={"object_key": avatar}, headers=viewer.headers
    )

    assert (add.status_code, ava.status_code) == (204, 204)
    assert [await _view(client, k, viewer.headers) for k in (photo, avatar)] == [
        200,
        200,
    ]


async def test_upload_link_uses_the_members_own_centre(client, db, monkeypatch):
    tenant, viewer, _ = await _pair(db)
    monkeypatch.setattr(
        files._s3,
        "generate_presigned_put",
        lambda **k: ("https://s3", k["tenant_id"]),
        raising=False,
    )
    headers = {**viewer.headers, "X-Tenant-ID": str(uuid.uuid4())}
    photo = {"file_name": "a.jpg", "content_type": "image/jpeg"}

    one = await client.post(
        "/files/presign",
        json={**photo, "upload_purpose": "profile_photo"},
        headers=headers,
    )
    two = await client.post("/files/avatar/presign", json=photo, headers=headers)

    assert [one.json().get("object_key"), two.json().get("object_key")] == [
        str(tenant.id)
    ] * 2


async def test_member_cannot_upload_centre_branding(client, db):
    _, viewer, _ = await _pair(db)
    resp = await client.post(
        "/files/avatar/presign",
        json={
            "file_name": "a.png",
            "content_type": "image/png",
            "purpose": "tenant_logo",
        },
        headers=viewer.headers,
    )
    assert resp.status_code == 403


async def test_blocked_members_preferences_are_hidden(client, db):
    _, viewer, target = await _pair(db)
    url = f"/profiles/{target.profile.id}/preferences"
    assert (await client.get(url, headers=viewer.headers)).status_code == 200

    await client.post(
        "/safety/blocks",
        json={"profile_id": str(viewer.profile.id)},
        headers=target.headers,
    )

    assert (await client.get(url, headers=viewer.headers)).status_code == 404
