"""A member has at most one active membership per centre."""

import uuid
from datetime import UTC, datetime, timedelta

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
