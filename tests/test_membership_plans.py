"""Plans, their prices in each centre, and who has joined them."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import event, func, insert, select
from sqlalchemy.exc import IntegrityError

from app.models.membership_plan import (
    MembershipPlanTemplate,
    MemberSubscription,
    SubscriptionStatus,
)
from app.models.user import UserRole
from tests.conftest import make_tenant, make_user
from tests.helpers import headers_for

ADMIN_EMAIL = "plans-admin@example.com"
PASSWORD = "Test@1234"


@pytest_asyncio.fixture
async def centre(db):
    """A centre with one admin, one member and one plan."""
    tenant = await make_tenant(db)
    await make_user(db, tenant, role=UserRole.ADMIN, email=ADMIN_EMAIL)
    member = await make_user(db, tenant)
    plan = MembershipPlanTemplate(
        name=f"Plan {uuid.uuid4().hex[:6]}", duration_months=3, base_price_inr=599
    )
    db.add(plan)
    await db.flush()
    return tenant, member, plan


def _active(tenant, member, plan) -> dict:
    now = datetime.now(UTC)
    return {
        "id": uuid.uuid4(),
        "user_id": member.id,
        "tenant_id": tenant.id,
        "plan_template_id": plan.id,
        "price_paid_inr": 599,
        "starts_at": now,
        "expires_at": now + timedelta(days=90),
        "status": SubscriptionStatus.ACTIVE,
    }


async def test_database_refuses_second_active_membership(db, centre):
    await db.execute(insert(MemberSubscription).values(**_active(*centre)))
    with pytest.raises(IntegrityError):
        await db.execute(insert(MemberSubscription).values(**_active(*centre)))


async def test_simultaneous_assignment_answers_409(client, db, centre, auth_headers):
    _, member, plan = centre
    headers = await auth_headers(ADMIN_EMAIL, PASSWORD)
    payload = {"user_id": str(member.id), "plan_template_id": str(plan.id)}
    competing = _active(*centre)

    # Another staff member's assignment lands after the endpoint's own check.
    @event.listens_for(db.sync_session, "before_flush", once=True)
    def _assign_first(session, *_):
        session.connection().execute(insert(MemberSubscription).values(**competing))

    resp = await client.post("/subscriptions", json=payload, headers=headers)

    assert resp.status_code == 409
    assert "already has an active subscription" in resp.json()["detail"]


async def test_new_plan_can_follow_a_cancelled_one(client, db, centre, auth_headers):
    _, member, plan = centre
    headers = await auth_headers(ADMIN_EMAIL, PASSWORD)
    payload = {"user_id": str(member.id), "plan_template_id": str(plan.id)}

    first = await client.post("/subscriptions", json=payload, headers=headers)
    assert first.status_code == 201
    second = await client.post("/subscriptions", json=payload, headers=headers)
    assert second.status_code == 409

    cancelled = await client.patch(
        f"/subscriptions/{first.json()['id']}",
        json={"status": "cancelled"},
        headers=headers,
    )
    assert cancelled.status_code == 200
    third = await client.post("/subscriptions", json=payload, headers=headers)
    assert third.status_code == 201

    active = await db.scalar(
        select(func.count())
        .select_from(MemberSubscription)
        .where(
            MemberSubscription.user_id == member.id,
            MemberSubscription.status == SubscriptionStatus.ACTIVE,
        )
    )
    assert active == 1


# ── Plans ─────────────────────────────────────────────────────────────────────
@pytest_asyncio.fixture
async def platform(db) -> dict:
    return headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))


async def test_platform_admin_creates_and_changes_plans(client, platform):
    body = {
        "name": "Gold",
        "duration_months": 6,
        "base_price_inr": "1799.50",
        "features": ["Unlimited browsing"],
        "sort_order": 2,
    }
    url = "/admin/plan-templates/"
    created = await client.post(url, json=body, headers=platform)
    assert created.status_code == 201, created.text
    gold = created.json()
    assert Decimal(gold["base_price_inr"]) == Decimal("1799.50")
    assert gold["features"] == ["Unlimited browsing"]
    again = await client.post(url, json={**body, "name": "Other"}, headers=platform)
    assert again.status_code == 409
    silver = {**body, "name": "Silver", "duration_months": 3, "sort_order": 1}
    assert (await client.post(url, json=silver, headers=platform)).status_code == 201
    listed = (await client.get(url, headers=platform)).json()
    assert [p["name"] for p in listed] == ["Silver", "Gold"]

    changed = await client.patch(
        f"{url}{gold['id']}",
        json={"base_price_inr": "1500", "is_active": False},
        headers=platform,
    )
    assert Decimal(changed.json()["base_price_inr"]) == 1500
    assert [p["name"] for p in (await client.get(url, headers=platform)).json()] == [
        "Silver"
    ]
    everything = await client.get(f"{url}?include_inactive=true", headers=platform)
    assert len(everything.json()) == 2
    missing = await client.patch(f"{url}{uuid.uuid4()}", json={}, headers=platform)
    assert missing.status_code == 404


async def test_plan_names_are_unique(client, platform):
    url = "/admin/plan-templates/"
    ids = {}
    for name, months in (("Silver", 3), ("Gold", 6)):
        body = {"name": name, "duration_months": months, "base_price_inr": 500}
        ids[name] = (await client.post(url, json=body, headers=platform)).json()["id"]
    body = {"name": "Gold", "duration_months": 12, "base_price_inr": 500}
    assert (await client.post(url, json=body, headers=platform)).status_code == 409


# ── Prices ────────────────────────────────────────────────────────────────────
async def test_a_centre_sets_its_own_price(client, db, centre):
    tenant, member, plan = centre
    staff = headers_for(await make_user(db, tenant, role=UserRole.ADMIN))
    url, body = f"/plans/{plan.id}/price", {"custom_price_inr": "450"}

    async def may_set_price(headers) -> bool:
        [seen] = (await client.get("/plans", headers=headers)).json()
        return seen["may_set_price"]

    assert (await client.put(url, json=body, headers=staff)).status_code == 403
    assert not await may_set_price(staff)

    tenant.can_override_plan_prices = True
    await db.flush()
    assert await may_set_price(staff)
    assert not await may_set_price(headers_for(member))

    async def prices(headers) -> tuple:
        [seen] = (await client.get("/plans", headers=headers)).json()
        return (
            Decimal(seen["base_price_inr"]),
            Decimal(seen["effective_price_inr"]),
            seen["has_override"],
        )

    assert await prices(staff) == (599, 599, False)
    saved = await client.put(url, json=body, headers=staff)
    assert saved.status_code == 200, saved.text
    assert Decimal(saved.json()["effective_price_inr"]) == 450
    assert await prices(headers_for(member)) == (599, 450, True)
    elsewhere = await make_user(db, await make_tenant(db))
    assert await prices(headers_for(elsewhere)) == (599, 599, False)

    joined = await client.post(
        "/subscriptions",
        json={"user_id": str(member.id), "plan_template_id": str(plan.id)},
        headers=staff,
    )
    assert Decimal(joined.json()["price_paid_inr"]) == 450
    # Saving it again as inactive brings the normal price back.
    await client.put(url, json={**body, "is_active": False}, headers=staff)
    assert await prices(staff) == (599, 599, False)
    unknown = await client.put(f"/plans/{uuid.uuid4()}/price", json=body, headers=staff)
    assert unknown.status_code == 404


async def test_payment_details(client, db, centre):
    tenant, member, _ = centre
    staff = headers_for(await make_user(db, tenant, role=UserRole.ADMIN))
    url = "/tenant/payment-info"
    body = {"upi_id": "centre@upi", "upi_name": "Centre", "name": "Not changed here"}
    assert (await client.put(url, json=body, headers=staff)).status_code == 200
    seen = (await client.get(url, headers=headers_for(member))).json()
    assert (seen["upi_id"], seen["tenant_name"]) == ("centre@upi", tenant.name)
    refused = await client.put(url, json=body, headers=headers_for(member))
    assert refused.status_code == 403


# ── Memberships ───────────────────────────────────────────────────────────────
async def test_joining_sets_the_end_by_calendar_month(client, db, centre):
    tenant, member, plan = centre
    staff = headers_for(await make_user(db, tenant, role=UserRole.ADMIN))
    body = {
        "user_id": str(member.id),
        "plan_template_id": str(plan.id),
        "starts_at": "2026-11-30T10:00:00Z",
        "notes": "Paid in cash",
    }
    joined = await client.post("/subscriptions", json=body, headers=staff)
    assert joined.json()["expires_at"].startswith("2027-02-28T10:00:00")
    assert joined.json()["plan_name"] == plan.name

    outsider = await make_user(db, await make_tenant(db))
    for changes in (
        {"user_id": str(outsider.id)},
        {
            "user_id": str((await make_user(db, tenant)).id),
            "plan_template_id": str(uuid.uuid4()),
        },
    ):
        refused = await client.post(
            "/subscriptions", json={**body, **changes}, headers=staff
        )
        assert refused.status_code == 404


async def test_a_member_sees_their_own_membership(client, db, centre):
    _, member, plan = centre
    headers = headers_for(member)
    assert (await client.get("/subscriptions/me", headers=headers)).json() is None
    row = MemberSubscription(**_active(*centre))
    db.add(row)
    await db.flush()
    seen = (await client.get("/subscriptions/me", headers=headers)).json()
    assert (seen["plan_name"], seen["status"]) == (plan.name, "active")

    row.expires_at = datetime.now(UTC) - timedelta(minutes=5)
    await db.flush()
    assert (await client.get("/subscriptions/me", headers=headers)).json() is None
    await db.refresh(row)
    assert row.status == SubscriptionStatus.EXPIRED


async def test_staff_list_and_change_memberships(client, db, centre):
    tenant, _, plan = centre
    staff = headers_for(await make_user(db, tenant, role=UserRole.ADMIN))
    ids = {}
    for name in ("Anu", "Banu", "Ravi"):
        member = await make_user(db, tenant, full_name=name, email=f"{name}@x.com")
        row = MemberSubscription(**_active(tenant, member, plan))
        db.add(row)
        await db.flush()
        ids[name] = (str(member.id), str(row.id))
    other = await make_tenant(db)
    db.add(MemberSubscription(**_active(other, await make_user(db, other), plan)))
    await db.flush()

    async def found(**query) -> tuple[set, int]:
        page = await client.get("/subscriptions", params=query, headers=staff)
        body = page.json()
        return {i["user_id"] for i in body["items"]}, body["total"]

    anu, banu, ravi = (ids[name][0] for name in ids)
    assert await found() == ({anu, banu, ravi}, 3)
    assert await found(search=" NU ") == ({anu, banu}, 2)
    assert await found(search="ravi@x") == ({ravi}, 1)
    assert await found(user_id=anu) == ({anu}, 1)
    assert (await found(size=2, page=2))[1] == 3
    assert len((await found(size=2, page=2))[0]) == 1
    wrong = await client.get("/subscriptions?status=paused", headers=staff)
    assert wrong.status_code == 422

    url = f"/subscriptions/{ids['Ravi'][1]}"
    changed = await client.patch(
        url, json={"status": "cancelled", "notes": "Moved away"}, headers=staff
    )
    assert (changed.json()["status"], changed.json()["notes"]) == (
        "cancelled",
        "Moved away",
    )
    assert await found(status="active") == ({anu, banu}, 2)
    assert await found(status="active", search="ravi") == (set(), 0)
    elsewhere = headers_for(await make_user(db, other, role=UserRole.ADMIN))
    refused = await client.patch(url, json={"notes": "No"}, headers=elsewhere)
    assert refused.status_code == 404
