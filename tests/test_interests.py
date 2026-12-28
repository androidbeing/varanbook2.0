"""Sending, answering and listing interests, as members and centres use them."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.models.shortlist import ShortlistStatus
from app.models.tenant import Tenant
from app.routers import shortlist
from app.services.email import EmailService
from tests.conftest import make_tenant, make_user
from tests.helpers import (
    Member,
    connect,
    headers_for,
    join_plan,
    make_admin,
    make_member,
)

pytestmark = pytest.mark.asyncio

SENT, ACCEPTED = ShortlistStatus.SHORTLISTED, ShortlistStatus.ACCEPTED


@pytest.fixture(autouse=True)
def emails(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    sent = []

    def record(kind: str):
        async def _send(*args):
            sent.append((kind, *args))

        return _send

    monkeypatch.setattr(EmailService, "send_shortlist_notification", record("sent"))
    monkeypatch.setattr(EmailService, "send_accept_notification", record("accepted"))
    return sent


async def _member(db, centre: Tenant, name: str, gender="female", **account) -> Member:
    account = {"full_name": name, "email": f"{name}@example.com".lower(), **account}
    return await make_member(db, centre, gender, account)


async def _send(client: AsyncClient, sender: Member, recipient: Member):
    return await client.post(
        "/shortlists/",
        json={"to_profile_id": str(recipient.profile.id), "note": "வணக்கம்"},
        headers=sender.headers,
    )


async def _block(client: AsyncClient, blocker: Member, blocked: Member) -> None:
    await client.post(
        "/safety/blocks",
        json={"profile_id": str(blocked.profile.id)},
        headers=blocker.headers,
    )


# ── Sending ───────────────────────────────────────────────────────────────────
async def test_sending_tells_the_other_member(client: AsyncClient, db, emails):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    anu = await _member(db, centre, "Anu")
    await join_plan(db, ravi.user)
    sent = await _send(client, ravi, anu)
    assert sent.status_code == 201, sent.text
    assert (sent.json()["status"], sent.json()["note"]) == ("shortlisted", "வணக்கம்")
    assert emails == [("sent", "anu@example.com", "Ravi")]


async def test_who_cannot_receive_an_interest(client: AsyncClient, db):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    elsewhere = await _member(db, await make_tenant(db), "Elsewhere")
    closed = await _member(db, centre, "Closed", is_active=False)
    blocker = await _member(db, centre, "Blocker")
    await _block(client, blocker, ravi)

    for other in (elsewhere, closed, blocker):
        assert (await _send(client, ravi, other)).status_code == 404
    without_profile = headers_for(await make_user(db, centre))
    refused = await client.post(
        "/shortlists/",
        json={"to_profile_id": str(ravi.profile.id)},
        headers=without_profile,
    )
    assert refused.json() == {"detail": "Create your profile first."}


async def test_plan_limits_interests_since_it_started(client: AsyncClient, db):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    others = [await _member(db, centre, f"Member{n}") for n in range(3)]
    before = await _member(db, centre, "Before")
    earlier = await connect(db, ravi, before, SENT)
    earlier.created_at = datetime.now(UTC) - timedelta(days=5)
    await join_plan(db, ravi.user, 1, status="expired")
    await join_plan(db, ravi.user, 2)

    answers = [await _send(client, ravi, other) for other in others]
    assert [a.status_code for a in answers] == [201, 201, 429]
    assert "2 interest request limit" in answers[2].json()["detail"]


async def test_unlimited_plan(client: AsyncClient, db):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    await join_plan(db, ravi.user, None)
    for number in range(3):
        other = await _member(db, centre, f"Member{number}")
        assert (await _send(client, ravi, other)).status_code == 201


# ── Answering and withdrawing ─────────────────────────────────────────────────
async def test_answer_is_given_once(client: AsyncClient, db, emails):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    anu = await _member(db, centre, "Anu")
    entry = await connect(db, ravi, anu, SENT)
    url = f"/shortlists/{entry.id}"

    accepted = await client.patch(url, json={"status": "accepted"}, headers=anu.headers)
    assert accepted.json()["status"] == "accepted"
    assert emails == [("accepted", "ravi@example.com", "Anu")]
    again = await client.patch(url, json={"status": "rejected"}, headers=anu.headers)
    assert again.status_code == 409


async def test_refusing_sends_no_email(client: AsyncClient, db, emails):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    anu = await _member(db, centre, "Anu")
    entry = await connect(db, ravi, anu, SENT)
    refused = await client.patch(
        f"/shortlists/{entry.id}", json={"status": "rejected"}, headers=anu.headers
    )
    assert (refused.json()["status"], emails) == ("rejected", [])


async def test_interest_of_others_is_out_of_reach(client: AsyncClient, db):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    anu = await _member(db, centre, "Anu")
    stranger = await _member(db, await make_tenant(db), "Stranger")
    entry = await connect(db, ravi, anu, SENT)
    url, answer = f"/shortlists/{entry.id}", {"status": "accepted"}

    assert (await client.delete(url, headers=anu.headers)).status_code == 403
    assert (await client.delete(url, headers=stranger.headers)).status_code == 404
    answered = await client.patch(url, json=answer, headers=stranger.headers)
    assert answered.status_code == 404
    await _block(client, anu, ravi)
    assert (
        await client.patch(url, json=answer, headers=anu.headers)
    ).status_code == 404


async def test_withdraw_by_profile(client: AsyncClient, db):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    anu = await _member(db, centre, "Anu")
    await connect(db, ravi, anu, SENT)
    url = f"/shortlists/by-profile/{anu.profile.id}"
    statuses = [
        (await client.delete(url, headers=ravi.headers)).status_code for _ in range(2)
    ]
    assert statuses == [204, 404]


# ── Lists ─────────────────────────────────────────────────────────────────────
async def test_lists_leave_out_people_who_cannot_be_reached(client: AsyncClient, db):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    anu = await _member(db, centre, "Anu")
    closed = await _member(db, centre, "Closed", is_active=False)
    blocker = await _member(db, centre, "Blocker")
    for other in (anu, closed, blocker):
        await connect(db, ravi, other, SENT)
        await connect(db, other, ravi, SENT)
    await _block(client, blocker, ravi)

    async def get(path: str) -> dict:
        return (await client.get(f"/shortlists/{path}", headers=ravi.headers)).json()

    for path in ("sent-interests", "received-interests"):
        listed = await get(path)
        assert [i["profile"]["full_name"] for i in listed["items"]] == ["Anu"]
        assert (listed["total"], listed["pages"]) == (1, 1)
    shortlisted = await get("shortlisted-profiles")
    assert [p["full_name"] for p in shortlisted["items"]] == ["Anu"]
    assert shortlisted["total"] == 1
    # These two lists hold no details of the other member.
    assert (await get("sent"))["total"] == (await get("received"))["total"] == 3


async def test_lists_have_pages_and_a_status_filter(client: AsyncClient, db):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    for number in range(3):
        other = await _member(db, centre, f"Member{number}")
        await connect(db, ravi, other, SENT)
        await connect(db, other, ravi, ACCEPTED if number == 0 else SENT)

    for path in ("sent-interests", "received-interests", "shortlisted-profiles"):
        seen = []
        for page in (1, 2):
            body = (
                await client.get(
                    f"/shortlists/{path}?page={page}&size=2", headers=ravi.headers
                )
            ).json()
            assert (body["total"], body["pages"]) == (3, 2)
            seen += [i.get("shortlist_id") or i["id"] for i in body["items"]]
        assert len(seen) == len(set(seen)) == 3
    accepted = await client.get(
        "/shortlists/received-interests?status=accepted", headers=ravi.headers
    )
    assert [i["profile"]["full_name"] for i in accepted.json()["items"]] == ["Member0"]
    part = await client.get("/shortlists/sent?skip=2&limit=5", headers=ravi.headers)
    assert part.json()["total"] == 1


async def test_centre_sees_its_own_pairs(client: AsyncClient, db):
    centre, other = await make_tenant(db), await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    anu = await _member(db, centre, "Anu", is_active=False)
    await connect(db, ravi, anu)
    await connect(db, anu, ravi, SENT)
    await connect(db, await _member(db, other, "X"), await _member(db, other, "Y"))
    admin = await make_admin(db, centre)

    async def pairs(query: str = "") -> set[tuple[str, str]]:
        url = f"/shortlists/admin/pairs{query}"
        body = (await client.get(url, headers=admin)).json()
        assert body["total"] == len(body["items"])
        return {
            (i["from_profile"]["full_name"], i["to_profile"]["full_name"])
            for i in body["items"]
        }

    assert await pairs() == {("Ravi", "Anu"), ("Anu", "Ravi")}
    assert await pairs("?status=accepted") == {("Ravi", "Anu")}
    member_view = await client.get("/shortlists/admin/pairs", headers=ravi.headers)
    assert member_view.status_code == 403


async def test_sent_interests_by_status(client: AsyncClient, db):
    centre = await make_tenant(db)
    ravi = await make_member(db, centre, "male")
    anu, banu = [await make_member(db, centre, "female") for _ in range(2)]
    await connect(db, ravi, anu)
    await connect(db, ravi, banu, ShortlistStatus.REJECTED)

    async def sent(status):
        answer = await client.get(
            "/shortlists/sent-interests", params=status, headers=ravi.headers
        )
        return answer.status_code, answer.json().get("total")

    assert await sent({}) == (200, 2)
    assert await sent({"status": "accepted"}) == (200, 1)
    assert await sent({"status": "shortlisted"}) == (200, 0)
    assert (await sent({"status": "unknown"}))[0] == 422


# ── Ending a connection ───────────────────────────────────────────────────────
@pytest.mark.parametrize("ends", ["sender", "recipient"])
async def test_either_family_can_end_a_connection(client: AsyncClient, db, ends):
    centre = await make_tenant(db)
    ravi = await make_member(db, centre, "male", mobile="+919800000001")
    anu = await make_member(db, centre, "female", mobile="+919800000002")
    await connect(db, ravi, anu)
    await connect(db, anu, ravi)
    me, other = (ravi, anu) if ends == "sender" else (anu, ravi)

    async def phones():
        return [
            (await client.get(f"/profiles/{b.profile.id}", headers=a.headers)).json()[
                "mobile"
            ]
            for a, b in ((ravi, anu), (anu, ravi))
        ]

    assert await phones() == ["+919800000002", "+919800000001"]
    url = f"/shortlists/connections/{other.profile.id}/end"
    assert (await client.post(url, headers=me.headers)).status_code == 204
    assert await phones() == [None, None]
    assert (await client.post(url, headers=me.headers)).status_code == 404


async def test_an_unanswered_interest_is_no_connection(client: AsyncClient, db):
    centre = await make_tenant(db)
    ravi, anu = await make_member(db, centre), await make_member(db, centre, "female")
    await connect(db, ravi, anu, SENT)
    url = f"/shortlists/connections/{anu.profile.id}/end"
    assert (await client.post(url, headers=ravi.headers)).status_code == 404


async def test_interests_come_with_a_photo_link(client: AsyncClient, db, monkeypatch):
    monkeypatch.setattr(
        shortlist._s3, "generate_presigned_get", lambda key: f"https://files/{key}"
    )
    centre = await make_tenant(db)
    ravi = await make_member(db, centre)
    anu = await make_member(
        db, centre, "female", photo_keys=["a.jpg"], photo_visible=True
    )
    shy = await make_member(
        db, centre, "female", photo_keys=["b.jpg"], photo_visible=False
    )
    for one in (anu, shy):
        await connect(db, ravi, one, SENT)
    answer = await client.get("/shortlists/sent-interests", headers=ravi.headers)
    links = {i["profile"]["id"]: i["photo_url"] for i in answer.json()["items"]}
    assert links == {
        str(anu.profile.id): "https://files/a.jpg",
        str(shy.profile.id): None,
    }
