"""Nobody who joined by link is seen before the centre approves them."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient

from app.models.profile import ProfileStatus
from app.models.shortlist import ShortlistStatus
from app.models.user import UserRole
from app.services import email as email_service
from tests.conftest import make_tenant, make_user
from tests.helpers import connect, headers_for, make_admin, make_member

pytestmark = pytest.mark.asyncio

UNAPPROVED = [ProfileStatus.PENDING, ProfileStatus.DECLINED]


@pytest.fixture
def emails(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str, str]]:
    sent = []

    async def _send(to: str, subject: str, html_body: str) -> None:
        sent.append((to, subject, html_body))

    monkeypatch.setattr(email_service, "_send", _send)
    return sent


@pytest_asyncio.fixture
async def centre(db):
    return await make_tenant(db, slug="join-us", self_registration_enabled=True)


async def _join(client: AsyncClient, name: str = "Priya", gender="female") -> dict:
    """Join by the centre's link, sign in, and return the headers."""
    address = f"{name.lower()}@example.com"
    joined = await client.post(
        "/public/register/join-us",
        json={
            "full_name": name,
            "email": address,
            "gender": gender,
            "password": "Test@1234",
        },
    )
    assert joined.status_code == 201, joined.text
    signed_in = await client.post(
        "/auth/login", json={"email": address, "password": "Test@1234"}
    )
    return {"Authorization": f"Bearer {signed_in.json()['access_token']}"}


async def _me(client: AsyncClient, headers: dict) -> dict:
    return (await client.get("/profiles/me", headers=headers)).json()


async def _unapproved(db, centre, status: ProfileStatus, gender: str = "female"):
    key = f"profile_photo/{centre.id}/{uuid.uuid4().hex}.jpg"
    person = await make_member(
        db,
        centre,
        gender,
        {"full_name": "Kept Hidden"},
        photo_keys=[key],
        photo_visible=True,
    )
    person.profile.status = status
    await db.flush()
    return person


def _assert_refused(response, status: int, code: str) -> None:
    body = response.json()
    assert (response.status_code, body.get("code")) == (status, code), response.text
    assert body["detail"]  # older apps show this text


# ── The whole way ─────────────────────────────────────────────────────────────
async def test_from_joining_to_being_seen(client: AsyncClient, db, centre, emails):
    ravi = await make_member(db, centre, "male")
    staff = await make_admin(db, centre)
    priya = await _join(client)
    me = await _me(client, priya)
    assert me["status"] == "pending"

    async def seen() -> tuple[int, int]:
        page = await client.get("/profiles/", headers=ravi.headers)
        one = await client.get(f"/profiles/{me['id']}", headers=ravi.headers)
        return page.json()["total"], one.status_code

    assert await seen() == (0, 404)
    edited = await client.patch("/profiles/me", json={"city": "Salem"}, headers=priya)
    assert (edited.json()["city"], edited.json()["status"]) == ("Salem", "pending")

    waiting = (await client.get("/profiles/waiting", headers=staff)).json()
    assert [(p["full_name"], p["city"]) for p in waiting["items"]] == [
        ("Priya", "Salem")
    ]
    approved = await client.post(f"/profiles/{me['id']}/approve", headers=staff)
    assert (approved.status_code, approved.json()["status"]) == (200, "active")
    assert [(to, "approved" in subject) for to, subject, _ in emails] == [
        ("priya@example.com", True)
    ]
    assert (await client.get("/profiles/waiting", headers=staff)).json()["total"] == 0

    assert await seen() == (1, 200)
    assert (await client.get("/profiles/", headers=priya)).json()["total"] == 1


async def test_declined_corrected_and_asked_again(client, db, centre, emails):
    staff, priya = await make_admin(db, centre), await _join(client)
    url = f"/profiles/{(await _me(client, priya))['id']}"
    reason = "Add a <b>clear</b> photo"

    declined = await client.post(
        f"{url}/decline", json={"reason": f"  {reason} "}, headers=staff
    )
    assert declined.status_code == 200, declined.text
    me = await _me(client, priya)
    assert (me["status"], me["decline_reason"]) == ("declined", reason)
    [(to, _, body)] = emails
    assert to == "priya@example.com"
    assert "Add a &lt;b&gt;clear&lt;/b&gt; photo" in body
    _assert_refused(await client.get("/profiles/", headers=priya), 403, "not_approved")

    # Correcting the profile does not ask by itself.
    saved = await client.patch("/profiles/me", json={"city": "Salem"}, headers=priya)
    assert saved.json()["status"] == "declined"
    for _ in range(2):  # a second tap is harmless
        asked = await client.post("/profiles/me/request-approval", headers=priya)
        assert asked.status_code == 200, asked.text
        assert asked.json()["status"] == "pending"
        assert asked.json()["decline_reason"] is None
    assert (await client.post(f"{url}/approve", headers=staff)).status_code == 200
    again = await client.post("/profiles/me/request-approval", headers=priya)
    _assert_refused(again, 409, "already_decided")


async def test_a_person_whom_staff_added_needs_no_approval(client, db, centre):
    staff = await make_admin(db, centre)
    person = {"full_name": "Anu", "email": "anu@example.com", "gender": "female"}
    added = await client.post(
        "/users/onboard", json={**person, "phone": "+919100000001"}, headers=staff
    )
    assert added.status_code == 201, added.text
    assert (await client.get("/profiles/waiting", headers=staff)).json()["total"] == 0
    listed = await client.get("/profiles/?status=active", headers=staff)
    assert listed.json()["total"] == 1


# ── Ways around it ────────────────────────────────────────────────────────────
async def test_making_a_profile_oneself_also_waits(client, db, centre):
    await make_member(db, centre, "male")
    account = headers_for(await make_user(db, centre))
    _assert_refused(
        await client.get("/profiles/", headers=account), 403, "not_approved"
    )
    made = await client.post("/profiles/", json={"gender": "female"}, headers=account)
    assert (made.status_code, made.json()["status"]) == (201, "pending")


async def test_saving_a_draft_does_not_approve_it(client, db, centre):
    draft = await _unapproved(db, centre, ProfileStatus.DRAFT)
    saved = await client.patch(
        "/profiles/me", json={"city": "Salem"}, headers=draft.headers
    )
    assert saved.json()["status"] == "pending"


@pytest.mark.parametrize("status", UNAPPROVED)
async def test_the_status_switch_cannot_approve(client, db, centre, status):
    staff, person = (
        await make_admin(db, centre),
        await _unapproved(db, centre, status),
    )
    for wanted in ("active", "suspended", "matched"):
        switched = await client.patch(
            f"/profiles/{person.profile.id}/status",
            json={"status": wanted},
            headers=staff,
        )
        _assert_refused(switched, 409, "not_approved")
    assert (await _me(client, person.headers))["status"] == status


async def test_members_cannot_decide(client, db, centre):
    person = await _unapproved(db, centre, ProfileStatus.PENDING)
    url = f"/profiles/{person.profile.id}"
    for response in (
        await client.get("/profiles/waiting", headers=person.headers),
        await client.post(f"{url}/approve", headers=person.headers),
        await client.post(
            f"{url}/decline", json={"reason": "No"}, headers=person.headers
        ),
    ):
        assert response.status_code == 403


# ── Hidden everywhere ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("connected", [False, True])
@pytest.mark.parametrize("status", UNAPPROVED)
async def test_no_address_shows_an_unapproved_person(
    client: AsyncClient, db, centre, status, connected
):
    me = await make_member(db, centre, "male")
    hidden = await _unapproved(db, centre, status)
    hidden_id = str(hidden.profile.id)
    if connected:
        # Not possible on the screens, but the rule must not depend on that.
        await connect(db, me, hidden)
        await connect(db, hidden, me)
    naming = {"profile_id": hidden_id}
    for method, path, body, expected in (
        ("GET", "/profiles/", None, 200),
        ("GET", "/profiles/?status=pending", None, 200),
        ("GET", "/profiles/?search=hidden", None, 200),
        ("GET", f"/profiles/{hidden_id}", None, 404),
        ("GET", f"/profiles/{hidden_id}/preferences", None, 404),
        ("GET", "/shortlists/shortlisted-profiles", None, 200),
        ("GET", "/shortlists/sent-interests", None, 200),
        ("GET", "/shortlists/received-interests", None, 200),
        ("GET", f"/files/presign-get?key={hidden.profile.photo_keys[0]}", None, 404),
        ("POST", "/shortlists/", {"to_profile_id": hidden_id}, 404),
        ("POST", "/safety/blocks", naming, 404),
        ("POST", "/safety/reports", {**naming, "reason": "other"}, 404),
    ):
        response = await client.request(method, path, json=body, headers=me.headers)
        assert response.status_code == expected, (path, response.text)
        assert "Kept Hidden" not in response.text, path
        if expected == 200:
            assert response.json()["total"] == 0, path


@pytest.mark.parametrize("status", UNAPPROVED)
async def test_an_unapproved_person_sees_nobody(client, db, centre, status):
    me = await _unapproved(db, centre, status)
    other = await make_member(
        db, centre, "male", {"full_name": "Kept Hidden"}, photo_visible=True
    )
    other.profile.photo_keys = [f"profile_photo/{centre.id}/other.jpg"]
    received = await connect(db, other, me, ShortlistStatus.SHORTLISTED)
    other_id = str(other.profile.id)
    for method, path, body in (
        ("GET", "/profiles/", None),
        ("GET", f"/profiles/{other_id}", None),
        ("GET", f"/profiles/{other_id}/preferences", None),
        ("POST", "/shortlists/", {"to_profile_id": other_id}),
        ("PATCH", f"/shortlists/{received.id}", {"status": "accepted"}),
        ("POST", "/safety/blocks", {"profile_id": other_id}),
        ("POST", "/safety/reports", {"profile_id": other_id, "reason": "other"}),
    ):
        response = await client.request(method, path, json=body, headers=me.headers)
        _assert_refused(response, 403, "not_approved")
        assert "Kept Hidden" not in response.text, path
    photo = await client.get(
        "/files/presign-get",
        params={"key": other.profile.photo_keys[0]},
        headers=me.headers,
    )
    assert photo.status_code == 404


# ── The waiting list ──────────────────────────────────────────────────────────
async def test_the_waiting_list_is_oldest_first_and_paged(client, db, centre):
    staff, elsewhere = await make_admin(db, centre), await make_tenant(db)
    await _unapproved(db, elsewhere, ProfileStatus.PENDING)
    await _unapproved(db, centre, ProfileStatus.DECLINED)
    await make_member(db, centre)
    empty = (await client.get("/profiles/waiting", headers=staff)).json()
    assert (empty["items"], empty["total"], empty["pages"]) == ([], 0, 1)

    people = [await _unapproved(db, centre, ProfileStatus.PENDING) for _ in range(3)]
    for days, person in zip((2, 3, 1), people):
        person.profile.created_at = datetime.now(UTC) - timedelta(days=days)
    await db.flush()
    found = []
    for page in (1, 2):
        answer = await client.get(
            f"/profiles/waiting?page={page}&size=2", headers=staff
        )
        assert (answer.json()["total"], answer.json()["pages"]) == (3, 2)
        found += [p["id"] for p in answer.json()["items"]]
    assert found == [str(people[i].profile.id) for i in (1, 0, 2)]


async def test_the_first_decision_stands_and_is_recorded(client, db, centre, emails):
    first = await make_user(db, centre, role=UserRole.ADMIN)
    second = await make_admin(db, centre)
    person = await _unapproved(db, centre, ProfileStatus.PENDING)
    url = f"/profiles/{person.profile.id}"

    approved = await client.post(f"{url}/approve", headers=headers_for(first))
    assert approved.status_code == 200, approved.text
    late = await client.post(f"{url}/decline", json={"reason": "No"}, headers=second)
    _assert_refused(late, 409, "already_decided")

    await db.refresh(person.profile)
    profile = person.profile
    assert (profile.status, profile.decline_reason) == (ProfileStatus.ACTIVE, None)
    assert (profile.reviewed_by_id, len(emails)) == (first.id, 1)
    assert profile.reviewed_at


async def test_declining_needs_a_reason(client, db, centre):
    staff = await make_admin(db, centre)
    person = await _unapproved(db, centre, ProfileStatus.PENDING)
    for reason in ("", "   ", "x" * 501):
        answer = await client.post(
            f"/profiles/{person.profile.id}/decline",
            json={"reason": reason},
            headers=staff,
        )
        assert answer.status_code == 422
    assert (await _me(client, person.headers))["status"] == "pending"


async def test_a_failed_email_does_not_undo_the_decision(
    client, db, centre, monkeypatch
):
    async def _fail(*_args):
        raise OSError("no connection")

    monkeypatch.setattr(email_service, "_send", _fail)
    person = await _unapproved(db, centre, ProfileStatus.PENDING)
    approved = await client.post(
        f"/profiles/{person.profile.id}/approve", headers=await make_admin(db, centre)
    )
    assert (approved.status_code, approved.json()["status"]) == (200, "active")


async def test_unblocking_still_works_for_everyone(client, db, centre):
    me, other = await make_member(db, centre), await make_member(db, centre, "female")
    body = {"profile_id": str(other.profile.id)}
    await client.post("/safety/blocks", json=body, headers=me.headers)
    other.profile.status = ProfileStatus.DECLINED
    await db.flush()
    undone = await client.delete(
        f"/safety/blocks/{other.profile.id}", headers=me.headers
    )
    assert undone.status_code == 204
