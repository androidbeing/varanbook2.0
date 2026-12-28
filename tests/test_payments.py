"""Members report a payment, staff check it, and the plan starts."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.models.membership_plan import (
    MembershipPlanTemplate,
    MemberSubscription,
    TenantPlanOverride,
)
from app.models.profile import ProfileStatus
from app.models.user import UserRole
from tests.conftest import make_tenant, make_user
from tests.helpers import headers_for, join_plan, make_admin, make_member

pytestmark = pytest.mark.asyncio

NOW = datetime.now(UTC)
REFERENCE = "432100001234"


@pytest_asyncio.fixture
async def centre(db):
    return await make_tenant(db)


@pytest_asyncio.fixture
async def staff(db, centre):
    return await make_admin(db, centre)


@pytest_asyncio.fixture
async def arun(db, centre):
    return await make_member(db, centre, user_fields={"full_name": "Arun P"})


@pytest_asyncio.fixture
async def plan(db, centre):
    plan = MembershipPlanTemplate(
        name="Gold", duration_months=6, base_price_inr=3500, max_interests=20
    )
    db.add(plan)
    await db.flush()
    db.add(
        TenantPlanOverride(
            tenant_id=centre.id, plan_template_id=plan.id, custom_price_inr=3000
        )
    )
    await db.flush()
    return plan


async def _report(client, member, plan, **fields):
    body = {"plan_template_id": str(plan.id), "reference": REFERENCE, **fields}
    return await client.post("/payments", json=body, headers=member.headers)


async def _open(client, claim_id, staff) -> dict:
    answer = await client.get(f"/payments/{claim_id}", headers=staff)
    assert answer.status_code == 200, answer.text
    return answer.json()


async def _upload(client, member) -> str:
    file = {
        "file_name": "paid.jpg",
        "content_type": "image/jpeg",
        "upload_purpose": "payment_proof",
    }
    answer = await client.post("/files/presign", json=file, headers=member.headers)
    return answer.json()["object_key"]


async def test_from_payment_to_active_plan(client, centre, staff, arun, plan):
    proof = await _upload(client, arun)
    sent = await _report(
        client, arun, plan, reference="4321 0000 1234", proof_key=proof
    )
    assert sent.status_code == 201, sent.text
    claim = sent.json()
    assert (claim["reference"], claim["has_proof"]) == (REFERENCE, True)
    assert (Decimal(claim["price_inr"]), claim["status"]) == (3000, "waiting")

    page = (await client.get("/payments", headers=staff)).json()
    assert page["total"] == 1
    assert page["items"][0]["member_name"] == "Arun P"
    assert page["items"][0]["profile_id"] == str(arun.profile.id)

    detail = await _open(client, claim["id"], staff)
    assert proof in detail["proof_url"]
    assert (detail["days_added"], detail["same_reference"]) == (0, [])
    assert detail["ends_at"] > detail["starts_at"]

    url = f"/payments/{claim['id']}/confirm"
    done = await client.post(url, json={"note": " Seen in the bank "}, headers=staff)
    assert done.json()["status"] == "confirmed"
    own = (await client.get("/subscriptions/me", headers=arun.headers)).json()
    assert own["plan_name"] == "Gold"
    assert Decimal(own["price_paid_inr"]) == 3000
    assert (own["interests_used"], own["interests_allowed"]) == (0, 20)
    assert own["expires_at"][:10] == detail["ends_at"][:10]

    mine = await client.get("/payments/mine", headers=arun.headers)
    assert [c["status"] for c in mine.json()] == ["confirmed"]
    assert "Seen in the bank" not in mine.text
    detail = await _open(client, claim["id"], staff)
    assert (detail["note"], detail["starts_at"]) == ("Seen in the bank", None)
    messages = (await client.get("/messages", headers=arun.headers)).json()
    assert [m["kind"] for m in messages] == ["plan_started"]


async def test_a_payment_that_cannot_be_found(client, staff, arun, plan):
    claim = (await _report(client, arun, plan)).json()
    waiting = await _report(client, arun, plan)
    assert (waiting.status_code, waiting.json()["code"]) == (409, "payment_waiting")

    url = f"/payments/{claim['id']}"
    refused = await client.post(f"{url}/refuse", json={}, headers=staff)
    assert refused.json()["status"] == "refused"
    again = await client.post(f"{url}/confirm", json={}, headers=staff)
    assert (again.status_code, again.json()["code"]) == (409, "payment_decided")
    assert (await client.get("/subscriptions/me", headers=arun.headers)).json() is None
    messages = (await client.get("/messages", headers=arun.headers)).json()
    assert [m["kind"] for m in messages] == ["payment_not_found"]

    assert (await _report(client, arun, plan)).status_code == 201
    assert (await client.get("/messages", headers=arun.headers)).json() == []


async def test_no_paid_day_is_lost(client, db, staff, arun, plan):
    await join_plan(db, arun.user, expires_at=NOW + timedelta(days=10, hours=1))
    claim = (await _report(client, arun, plan)).json()
    detail = await _open(client, claim["id"], staff)
    assert detail["days_added"] == 10
    url = f"/payments/{claim['id']}/confirm"
    assert (await client.post(url, json={}, headers=staff)).status_code == 200

    old, new = (
        await db.scalars(
            select(MemberSubscription).order_by(MemberSubscription.starts_at)
        )
    ).all()
    assert (old.status.value, new.status.value) == ("expired", "active")
    assert (new.expires_at - new.starts_at).days in range(180 + 10, 184 + 11)


async def test_staff_record_cash_the_same_way(client, db, staff, arun, plan):
    await join_plan(db, arun.user)
    body = {"user_id": str(arun.user.id), "plan_template_id": str(plan.id)}
    refused = await client.post("/subscriptions", json=body, headers=staff)
    assert (refused.status_code, refused.json()["code"]) == (409, "already_subscribed")
    body["replace_active"] = True
    done = await client.post("/subscriptions", json=body, headers=staff)
    assert done.status_code == 201, done.text

    async def shown(status: str) -> list[tuple]:
        url = f"/subscriptions?status={status}"
        page = (await client.get(url, headers=staff)).json()
        assert page["total"] == len(page["items"])
        return [(i["member_name"], i["status"]) for i in page["items"]]

    assert await shown("active") == [("Arun P", "active")]
    assert await shown("ended") == [("Arun P", "expired")]
    assert await shown("ending") == []


async def test_the_same_reference_is_pointed_out(client, db, centre, staff, arun, plan):
    await _report(client, arun, plan)
    other = await make_member(db, centre)
    claim = (await _report(client, other, plan)).json()
    [same] = (await _open(client, claim["id"], staff))["same_reference"]
    assert (same["member_name"], same["status"]) == ("Arun P", "waiting")


@pytest.mark.parametrize(
    "fields",
    [
        {"reference": None},
        {"reference": "  "},
        {"reference": "12345"},
        {"reference": "<b>123456</b>"},
        {"reference": "1" * 36},
    ],
)
async def test_there_must_be_something_to_check(client, arun, plan, fields):
    assert (await _report(client, arun, plan, **fields)).status_code == 422


async def test_who_may_report(client, db, centre, staff, arun, plan):
    pending = await make_member(db, centre, status=ProfileStatus.PENDING)
    refused = await _report(client, pending, plan)
    assert (refused.status_code, refused.json()["code"]) == (403, "not_approved")
    body = {"plan_template_id": str(plan.id), "reference": REFERENCE}
    assert (await client.post("/payments", json=body, headers=staff)).status_code == 403
    for url in ("/payments", f"/payments/{uuid.uuid4()}"):
        assert (await client.get(url, headers=arun.headers)).status_code == 403
    plan.is_active = False
    await db.flush()
    assert (await _report(client, arun, plan)).status_code == 404


async def test_the_proof_is_private(client, db, centre, staff, arun, plan):
    proof = await _upload(client, arun)
    await _report(client, arun, plan, proof_key=proof)
    platform = headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))
    other = await make_member(db, centre)
    for headers in (platform, other.headers, staff):
        url = f"/files/presign-get?key={proof}"
        assert (await client.get(url, headers=headers)).status_code == 404
    assert (await client.get("/payments", headers=platform)).status_code == 403
    # Neither someone else's proof nor another kind of file.
    for key in (proof, f"avatar/{centre.id}/2026/1.jpg"):
        taken = await _report(client, other, plan, proof_key=key)
        assert taken.status_code == 400
