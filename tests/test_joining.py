"""Joining with a phone code alone, then five steps that the server keeps track of."""

from datetime import date

import pytest
import pytest_asyncio

from app.config import get_settings
from app.models.profile import ProfileStatus
from app.models.shortlist import ShortlistStatus
from app.routers import files
from app.services import firebase
from tests.conftest import make_tenant
from tests.helpers import connect, make_admin, make_member
from tests.test_notifications import _add_device, sent, staff  # noqa: F401

pytestmark = pytest.mark.asyncio

PHONE = "+919876543210"
BASICS = {"gender": "female", "date_of_birth": "1999-03-14"}


@pytest_asyncio.fixture
async def centre(db):
    return await make_tenant(db, slug="alerts", self_registration_enabled=True)


@pytest.fixture
def codes_on(monkeypatch):
    monkeypatch.setenv("FIREBASE_OTP_ENABLED", "true")
    get_settings.cache_clear()
    monkeypatch.setattr(firebase, "verify_phone_token", lambda token, phone: phone)
    yield
    get_settings.cache_clear()


async def _register(client, centre, **fields):
    return await client.post(
        f"/public/register/{centre.slug}",
        json={"full_name": "Priya S", "phone": PHONE, **fields},
    )


async def _join(client, centre) -> dict:
    """Join as the website does, and return the headers of the new member."""
    joined = await _register(client, centre, phone_firebase_token="t", join_step=0)
    assert joined.status_code == 201, joined.text
    tokens = await client.post(
        "/auth/login-otp", json={"phone": PHONE, "phone_firebase_token": "t"}
    )
    return {"Authorization": f"Bearer {tokens.json()['access_token']}"}


async def _save(client, headers, **fields):
    return await client.patch("/profiles/me", json=fields, headers=headers)


async def test_a_phone_code_is_enough_to_join(client, centre, codes_on):
    info = await client.get(f"/public/tenant/{centre.slug}")
    assert info.json()["code_only_joining"] is True

    headers = await _join(client, centre)
    mine = (await client.get("/profiles/me", headers=headers)).json()
    assert (mine["join_step"], mine["gender"], mine["filled_for"]) == (0, None, None)
    assert mine["status"] == "pending"


async def test_without_codes_a_password_is_needed(client, centre):
    info = await client.get(f"/public/tenant/{centre.slug}")
    assert info.json()["code_only_joining"] is False
    assert (await _register(client, centre)).status_code == 422
    assert (await _register(client, centre, password="Good#1234")).status_code == 201


async def test_an_email_alone_needs_a_password(client, centre, codes_on):
    answer = await _register(client, centre, phone=None, email="priya@example.com")
    assert answer.status_code == 422


async def test_progress_goes_forward_only(client, centre, codes_on):
    headers = await _join(client, centre)
    saved = await _save(client, headers, filled_for="daughter", join_step=2)
    assert (saved.json()["filled_for"], saved.json()["join_step"]) == ("daughter", 2)
    assert (await _save(client, headers, join_step=1)).json()["join_step"] == 2


async def test_gender_can_be_corrected_until_the_steps_are_finished(
    client, centre, codes_on
):
    headers = await _join(client, centre)
    await _save(client, headers, gender="male")
    assert (await _save(client, headers, **BASICS)).json()["gender"] == "female"
    await _save(client, headers, join_step=5)
    assert (await _save(client, headers, gender="male")).json()["gender"] == "female"


async def test_the_centre_is_told_once_when_the_steps_are_finished(
    client,
    db,
    centre,
    staff,  # noqa: F811
    sent,  # noqa: F811
    codes_on,
):
    await _add_device(db, staff, "desk")
    headers = await _join(client, centre)
    await _save(client, headers, **BASICS, join_step=4)
    assert sent == []
    for _ in range(2):
        assert (await _save(client, headers, join_step=5)).status_code == 200
    assert [m.type for m in sent] == ["member_waiting"]


@pytest.mark.parametrize(
    "missing",
    [
        {"gender": "female"},
        {"date_of_birth": "1999-03-14"},
        {"gender": "female", "date_of_birth": f"{date.today().year - 17}-01-01"},
    ],
)
async def test_the_steps_end_only_with_a_gender_and_an_adult(
    client, centre, codes_on, missing
):
    headers = await _join(client, centre)
    refused = await _save(client, headers, **missing, join_step=5)
    assert refused.status_code == 422
    assert refused.json()["code"] == "basics_missing"
    mine = (await client.get("/profiles/me", headers=headers)).json()
    assert mine["join_step"] == 0


async def test_members_who_joined_before_are_not_put_through_the_steps(client, db):
    centre = await make_tenant(db)
    ravi = await make_member(db, centre)
    saved = (await _save(client, ravi.headers, join_step=1, gender="female")).json()
    assert (saved["join_step"], saved["gender"]) == (None, "male")


async def test_photos_can_be_kept_to_the_centre(client, db, monkeypatch):
    centre = await make_tenant(db)
    photo = f"profile_photo/{centre.id}/2026/a.jpg"
    ravi = await make_member(db, centre, "male")
    anu = await make_member(
        db,
        centre,
        "female",
        photo_keys=[photo],
        photo_visible=True,
        photos_centre_only=True,
        join_step=5,
        filled_for="self",
    )
    await connect(db, ravi, anu, ShortlistStatus.ACCEPTED)
    monkeypatch.setattr(
        files._s3, "generate_presigned_get", lambda *a, **k: "https://x"
    )

    async def look(headers):
        seen = await client.get(f"/profiles/{anu.profile.id}", headers=headers)
        opened = await client.get(
            "/files/presign-get", params={"key": photo}, headers=headers
        )
        return seen.json(), opened.status_code

    seen, opened = await look(ravi.headers)
    assert (seen["photo_keys"], opened) == (None, 404)
    # How far someone got, and who wrote it, is between them and the centre.
    assert (seen["join_step"], seen["filled_for"]) == (None, None)
    for headers in (anu.headers, await make_admin(db, centre)):
        seen, opened = await look(headers)
        assert (seen["photo_keys"], opened) == ([photo], 200)
    assert anu.profile.status == ProfileStatus.ACTIVE


async def test_members_can_reach_their_centre(client, db):
    centre = await make_tenant(db)
    ravi = await make_member(db, centre)
    info = await client.get("/tenant/payment-info", headers=ravi.headers)
    assert info.json()["tenant_name"] == centre.name
    assert info.json()["contact_number"] == centre.contact_number
