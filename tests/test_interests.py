"""Sending, answering and listing interests, as members and centres use them."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.membership_plan import MembershipPlanTemplate, MemberSubscription
from app.models.shortlist import ShortlistStatus
from app.models.tenant import Tenant
from app.services.email import EmailService
from tests.conftest import make_tenant, make_user
from tests.helpers import Member, connect, headers_for, make_admin, make_member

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


async def _join_plan(
    db: AsyncSession, member: Member, most: int | None, status="active", **dates
) -> None:
    plan = MembershipPlanTemplate(
        name=f"Plan {uuid.uuid4().hex[:6]}",
        duration_months=3,
        base_price_inr=Decimal(999),
        max_interests=most,
    )
    db.add(plan)
    await db.flush()
    now = datetime.now(UTC)
    db.add(
        MemberSubscription(
            user_id=member.user.id,
            tenant_id=member.user.tenant_id,
            plan_template_id=plan.id,
            price_paid_inr=Decimal(999),
            starts_at=dates.get("starts_at", now - timedelta(days=1)),
            expires_at=now + timedelta(days=90),
            status=status,
        )
    )
    await db.flush()


async def test_plan_limits_interests_since_it_started(client: AsyncClient, db):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    others = [await _member(db, centre, f"Member{n}") for n in range(3)]
    before = await _member(db, centre, "Before")
    earlier = await connect(db, ravi, before, SENT)
    earlier.created_at = datetime.now(UTC) - timedelta(days=5)
    await _join_plan(db, ravi, 1, status="expired")
    await _join_plan(db, ravi, 2)

    answers = [await _send(client, ravi, other) for other in others]
    assert [a.status_code for a in answers] == [201, 201, 429]
    assert "2 interest request limit" in answers[2].json()["detail"]


async def test_unlimited_plan(client: AsyncClient, db):
    centre = await make_tenant(db)
    ravi = await _member(db, centre, "Ravi", "male")
    await _join_plan(db, ravi, None)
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
