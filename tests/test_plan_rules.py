"""Members need a valid plan to send an interest, and never to answer one."""

from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import func, select

from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.tenant import Tenant
from tests.conftest import make_tenant
from tests.helpers import connect, join_plan, make_member

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def couple(db):
    centre = await make_tenant(db, name="Sri Centre", contact_number="+919876543210")
    return await make_member(db, centre, "male"), await make_member(
        db, centre, "female"
    )


async def _send(client: AsyncClient, sender, recipient):
    return await client.post(
        "/shortlists/",
        json={"to_profile_id": str(recipient.profile.id)},
        headers=sender.headers,
    )


async def test_without_a_plan_the_reason_names_the_centre(client, db, couple):
    refused = await _send(client, *couple)
    assert refused.status_code == 403
    assert refused.json() == {
        "detail": "You need an active plan to send an interest. "
        "Please contact Sri Centre on +919876543210.",
        "code": "plan_required",
        "centre": {"name": "Sri Centre", "contact_number": "+919876543210"},
    }
    assert await db.scalar(select(func.count()).select_from(Shortlist)) == 0
    # Browsing stays open.
    seen = await client.get("/profiles/", headers=couple[0].headers)
    assert seen.json()["total"] == 1


NOW = datetime.now(UTC)


@pytest.mark.parametrize(
    "plan",
    [
        # Still marked as active, as the hourly job has not run.
        {"expires_at": NOW - timedelta(minutes=1)},
        {"starts_at": NOW + timedelta(days=1)},
        {"status": "expired"},
        {"status": "cancelled"},
    ],
    ids=["ended", "not started", "expired", "cancelled"],
)
async def test_the_plan_must_be_valid_today(client, db, couple, plan):
    await join_plan(db, couple[0].user, **plan)
    refused = await _send(client, *couple)
    assert (refused.status_code, refused.json()["code"]) == (403, "plan_required")


async def test_a_valid_plan_allows_it_up_to_its_limit(client, db, couple):
    ravi, anu = couple
    centre = await db.get(Tenant, ravi.user.tenant_id)
    other = await make_member(db, centre, "female")
    await join_plan(db, ravi.user, 1)
    assert (await _send(client, ravi, anu)).status_code == 201
    refused = await _send(client, ravi, other)
    assert refused.status_code == 429
    assert refused.json()["code"] == "interest_limit_reached"
    assert "1 interest request limit" in refused.json()["detail"]


@pytest.mark.parametrize("answer", ["accepted", "rejected"])
async def test_answering_and_withdrawing_need_no_plan(client, db, couple, answer):
    ravi, anu = couple
    entry = await connect(db, ravi, anu, ShortlistStatus.SHORTLISTED)
    url = f"/shortlists/{entry.id}"
    answered = await client.patch(url, json={"status": answer}, headers=anu.headers)
    assert (answered.status_code, answered.json()["status"]) == (200, answer)
    assert (await client.delete(url, headers=ravi.headers)).status_code == 204
