"""What a member is told on the messages page."""

from datetime import UTC, datetime, timedelta

import pytest

from app.models.notification import Announcement
from app.models.profile import ProfileStatus
from app.models.shortlist import ShortlistStatus
from tests.conftest import make_tenant
from tests.helpers import connect, join_plan, make_admin, make_member

pytestmark = pytest.mark.asyncio

NOW = datetime.now(UTC)


async def _messages(client, member) -> list[dict]:
    answer = await client.get("/messages", headers=member.headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


async def test_messages_come_newest_first(client, db):
    centre = await make_tenant(db)
    me = await make_member(db, centre)
    came, accepted, waiting, declined = [
        await make_member(db, centre, "female", {"full_name": name})
        for name in ("Came", "Accepted", "Waiting", "Declined")
    ]
    interest = await connect(db, came, me, ShortlistStatus.SHORTLISTED)
    interest.created_at = NOW - timedelta(hours=5)
    interest = await connect(db, me, accepted)
    interest.created_at = NOW - timedelta(days=9)
    interest.updated_at = NOW - timedelta(hours=2)
    await connect(db, me, waiting, ShortlistStatus.SHORTLISTED)
    await connect(db, me, declined, ShortlistStatus.REJECTED)
    db.add(
        Announcement(
            tenant_id=centre.id,
            title="Closed on Monday",
            body="See you on Tuesday.",
            created_at=NOW - timedelta(hours=3),
        )
    )
    await join_plan(db, me.user, expires_at=NOW + timedelta(days=2, hours=23))
    await db.flush()

    messages = await _messages(client, me)
    assert [(m["kind"], m["name"] or m["title"]) for m in messages] == [
        ("plan_ending", None),
        ("interest_accepted", "Accepted"),
        ("announcement", "Closed on Monday"),
        ("interest_received", "Came"),
    ]
    assert messages[3]["profile_id"] == str(came.profile.id)


@pytest.mark.parametrize(
    "status, days, kinds",
    [
        ("active", 30, ["plan_started"]),
        ("active", 1, ["plan_ending"]),
        ("active", -1, ["plan_ended"]),  # the hourly job has not come yet
        ("expired", -1, ["plan_ended"]),
        ("cancelled", 1, []),
    ],
)
async def test_the_end_of_a_plan(client, db, status, days, kinds):
    me = await make_member(db, await make_tenant(db))
    dates = {
        "starts_at": NOW - timedelta(days=60),
        "expires_at": NOW + timedelta(days=days),
    }
    await join_plan(db, me.user, status=status, **dates)
    assert [m["kind"] for m in await _messages(client, me)] == kinds


async def test_whoever_blocked_me_is_not_named(client, db):
    centre = await make_tenant(db)
    me = await make_member(db, centre)
    other = await make_member(db, centre, "female")
    await connect(db, other, me, ShortlistStatus.SHORTLISTED)
    await connect(db, me, other)
    block = {"profile_id": str(me.profile.id)}
    await client.post("/safety/blocks", json=block, headers=other.headers)
    assert await _messages(client, me) == []


async def test_only_approved_members_have_messages(client, db):
    centre = await make_tenant(db)
    waiting = await make_member(db, centre, status=ProfileStatus.PENDING)
    answer = await client.get("/messages", headers=waiting.headers)
    assert (answer.status_code, answer.json()["code"]) == (403, "not_approved")
    staff = await client.get("/messages", headers=await make_admin(db, centre))
    assert staff.json() == []
