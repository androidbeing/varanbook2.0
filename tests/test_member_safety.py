"""Block, report, devices and account deletion."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.models.membership_plan import MembershipPlanTemplate, MemberSubscription
from app.models.payment import PaymentClaim
from app.models.profile import Profile
from app.models.user import User, UserRole
from app.routers import notifications
from app.services import notification
from app.stores.postgres.unit_of_work import PostgresUnitOfWork
from tests.conftest import make_tenant, make_user
from tests.helpers import (
    connect,
    headers_for,
    make_admin,
    make_member,
    report_payment,
)

pytestmark = pytest.mark.asyncio


async def _couple(db):
    tenant = await make_tenant(db)
    return (
        tenant,
        await make_member(db, tenant, "male"),
        await make_member(db, tenant, "female"),
    )


async def _browse(client, member) -> int:
    return (await client.get("/profiles/", headers=member.headers)).json()["total"]


# ── Block ─────────────────────────────────────────────────────────────────────


async def test_block_hides_both_members_from_each_other(client, db):
    _, a, b = await _couple(db)
    await connect(db, a, b)

    resp = await client.post(
        "/safety/blocks", json={"profile_id": str(b.profile.id)}, headers=a.headers
    )
    assert resp.status_code == 201, resp.text

    for me, other in ((a, b), (b, a)):
        assert await _browse(client, me) == 0
        assert (
            await client.get(f"/profiles/{other.profile.id}", headers=me.headers)
        ).status_code == 404
        interest = await client.post(
            "/shortlists/",
            json={"to_profile_id": str(other.profile.id)},
            headers=me.headers,
        )
        assert interest.status_code == 404
        for path in ("sent-interests", "received-interests", "shortlisted-profiles"):
            assert (await client.get(f"/shortlists/{path}", headers=me.headers)).json()[
                "total"
            ] == 0


async def test_block_can_be_listed_repeated_and_undone(client, db):
    _, a, b = await _couple(db)
    body = {"profile_id": str(b.profile.id)}
    for _ in range(2):
        assert (
            await client.post("/safety/blocks", json=body, headers=a.headers)
        ).status_code == 201

    listed = (await client.get("/safety/blocks", headers=a.headers)).json()
    assert [i["profile_id"] for i in listed] == [str(b.profile.id)]
    assert (await client.get("/safety/blocks", headers=b.headers)).json() == []

    # The blocked member cannot lift the block.
    await client.delete(f"/safety/blocks/{a.profile.id}", headers=b.headers)
    assert await _browse(client, a) == 0
    assert (
        await client.delete(f"/safety/blocks/{b.profile.id}", headers=a.headers)
    ).status_code == 204
    assert await _browse(client, a) == 1


# ── Report ────────────────────────────────────────────────────────────────────


async def _report(client, a, b):
    return await client.post(
        "/safety/reports",
        json={
            "profile_id": str(b.profile.id),
            "reason": "fake_profile",
            "details": "Not real",
        },
        headers=a.headers,
    )


async def test_report_reaches_the_centre_and_can_be_resolved(client, db):
    tenant, a, b = await _couple(db)
    assert (await _report(client, a, b)).status_code == 201
    centre, other = (
        await make_admin(db, tenant),
        await make_admin(db, await make_tenant(db)),
    )

    items = (await client.get("/safety/reports", headers=centre)).json()["items"]
    assert [(i["reason"], i["status"]) for i in items] == [("fake_profile", "open")]
    assert (await client.get("/safety/reports", headers=other)).json()["total"] == 0
    assert (await client.get("/safety/reports", headers=a.headers)).status_code == 403

    url = f"/safety/reports/{items[0]['id']}"
    assert (
        await client.patch(url, json={"status": "resolved"}, headers=other)
    ).status_code == 404
    done = await client.patch(
        url, json={"status": "resolved", "note": "Spoke to family"}, headers=centre
    )
    assert done.json()["status"] == "resolved"


async def test_platform_admin_sees_reports_open_for_two_days(client, db):
    from app.models.safety import MemberReport

    _, a, b = await _couple(db)
    await _report(client, a, b)
    boss = headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))
    assert (await client.get("/safety/reports", headers=boss)).json()["total"] == 0

    report = (await db.execute(select(MemberReport))).scalar_one()
    report.created_at = datetime.now(UTC) - timedelta(hours=49)
    await db.flush()

    assert (await client.get("/safety/reports", headers=boss)).json()["total"] == 1


# ── Devices ───────────────────────────────────────────────────────────────────


async def _register(client, member, token):
    resp = await client.post(
        "/users/me/devices",
        json={
            "token": token,
            "platform": "android",
            "app_version": "2.0.0",
            "locale": "ta",
        },
        headers=member.headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.fixture
def sent(monkeypatch):
    messages: list[notification.Message] = []

    def send(batch):
        messages.extend(batch)
        return []

    monkeypatch.setattr(notifications, "is_set_up", lambda: True)
    monkeypatch.setattr(notification, "_send", send)
    return messages


async def _notify(client, admin, member):
    return await client.post(
        "/notifications/enqueue",
        json={"user_id": str(member.user.id), "title": "Hi", "body": "There"},
        headers=admin,
    )


async def test_notification_reaches_every_device_once(client, db, sent):
    tenant, a, _ = await _couple(db)
    admin = await make_admin(db, tenant)
    a.user.fcm_token = "phone"  # saved by the website before device lists existed
    for token in ("phone", "tablet", "tablet"):
        await _register(client, a, token)

    assert (await _notify(client, admin, a)).status_code == 202
    assert sorted(m.token for m in sent) == ["phone", "tablet"]

    sent.clear()
    await client.post(
        "/notifications/broadcast", params={"title": "t", "body": "b"}, headers=admin
    )
    assert sorted(m.token for m in sent) == ["phone", "tablet"]


async def test_shared_phone_follows_the_last_member_who_signed_in(client, db, sent):
    tenant, a, b = await _couple(db)
    admin = await make_admin(db, tenant)
    a.user.fcm_token = "shared"
    await _register(client, a, "shared")
    await _register(client, b, "shared")

    assert (await _notify(client, admin, a)).status_code == 422
    assert (await _notify(client, admin, b)).status_code == 202


async def test_logout_stops_notifications_to_that_device(client, db, sent):
    tenant, a, _ = await _couple(db)
    await _register(client, a, "phone")
    login = await client.post(
        "/auth/login", json={"email": a.user.email, "password": "Test@1234"}
    )

    resp = await client.post(
        "/auth/logout",
        json={"refresh_token": login.json()["refresh_token"], "device_token": "phone"},
    )

    assert resp.status_code == 204
    assert (await _notify(client, await make_admin(db, tenant), a)).status_code == 422


# ── Account deletion ──────────────────────────────────────────────────────────


async def _delete(client, member, **body):
    return await client.post(
        "/users/me/deletion",
        json=body or {"password": "Test@1234"},
        headers=member.headers,
    )


async def test_deletion_needs_the_right_password(client, db):
    _, a, _ = await _couple(db)

    assert (await _delete(client, a, password="Wrong@1234")).status_code == 400
    assert (
        await client.post("/users/me/deletion", json={}, headers=a.headers)
    ).status_code == 422
    assert (await client.get("/users/me", headers=a.headers)).status_code == 200


async def test_deletion_by_phone_code_needs_the_members_own_phone(client, db):
    tenant = await make_tenant(db)
    a = await make_member(db, tenant, user_fields={"phone": "+919876522221"})

    other = await _delete(client, a, phone="+919876522229", phone_firebase_token="dev")
    own = await _delete(client, a, phone="+919876522221", phone_firebase_token="dev")

    assert (other.status_code, own.status_code) == (400, 200)


async def test_centre_staff_cannot_delete_themselves_here(client, db):
    admin = await make_admin(db, await make_tenant(db))
    resp = await client.post(
        "/users/me/deletion", json={"password": "Test@1234"}, headers=admin
    )
    assert resp.status_code == 403


async def test_deleted_member_is_signed_out_and_hidden_at_once(client, db, sent):
    tenant, a, b = await _couple(db)
    admin = await make_admin(db, tenant)
    await connect(db, a, b)
    await _register(client, a, "phone")
    login = {"email": a.user.email, "password": "Test@1234"}
    refresh = (await client.post("/auth/login", json=login)).json()["refresh_token"]

    resp = await _delete(client, a)
    assert resp.status_code == 200, resp.text
    assert resp.json()["erase_after"]

    assert (await client.get("/users/me", headers=a.headers)).status_code == 401
    assert (await client.post("/auth/login", json=login)).status_code == 403
    assert (
        await client.post("/auth/refresh", json={"refresh_token": refresh})
    ).status_code == 401
    assert await _browse(client, b) == 0
    assert (
        await client.get(f"/profiles/{a.profile.id}", headers=b.headers)
    ).status_code == 404
    assert (
        await client.get("/shortlists/received-interests", headers=b.headers)
    ).json()["total"] == 0
    assert (await client.get("/profiles/", headers=admin)).json()["total"] == 1
    assert (await client.get("/users/members", headers=admin)).json()["total"] == 1
    assert (await _notify(client, admin, a)).status_code == 422


class FakeS3:
    def __init__(self, fail=False):
        self.deleted, self.fail = [], fail

    def delete_object(self, key):
        if self.fail:
            raise RuntimeError("S3 is down")
        self.deleted.append(key)


async def _requested(db, member, days):
    member.user.is_active = False
    member.user.deletion_requested_at = datetime.now(UTC) - timedelta(days=days)
    await db.flush()


async def test_erase_waits_thirty_days_then_removes_everything(client, db):
    from app.services.account_deletion import erase_due_accounts

    _tenant, a, _b = await _couple(db)
    a.profile.photo_keys = ["p1"]
    a.profile.horoscope_key = "h1"
    a.user.avatar_key = "v1"
    await report_payment(db, a.user, proof_key="r1")
    await _requested(db, a, 29)
    s3 = FakeS3()
    assert await erase_due_accounts(PostgresUnitOfWork(db), s3) == 0

    await _requested(db, a, 31)
    assert await erase_due_accounts(PostgresUnitOfWork(db), s3) == 1

    assert sorted(s3.deleted) == ["h1", "p1", "r1", "v1"]
    remaining = await db.scalar(
        select(func.count()).select_from(User).where(User.id == a.user.id)
    )
    assert remaining == 0
    assert await db.scalar(select(func.count()).select_from(Profile)) == 1
    assert await db.scalar(select(func.count()).select_from(PaymentClaim)) == 0


async def test_erase_keeps_payment_records_without_personal_details(client, db):
    from app.services.account_deletion import erase_due_accounts

    tenant, a, _ = await _couple(db)
    plan = MembershipPlanTemplate(name="Gold", duration_months=3, base_price_inr=999)
    db.add(plan)
    await db.flush()
    now = datetime.now(UTC)
    db.add(
        MemberSubscription(
            user_id=a.user.id,
            tenant_id=tenant.id,
            plan_template_id=plan.id,
            price_paid_inr=999,
            starts_at=now,
            expires_at=now + timedelta(days=90),
            notes="Paid by Test User, 98765",
        )
    )
    await report_payment(db, a.user, status="confirmed", note="Paid by Test User")
    a.user.phone = "+919876533333"
    await _requested(db, a, 31)

    assert await erase_due_accounts(PostgresUnitOfWork(db), FakeS3()) == 1
    assert (
        await erase_due_accounts(PostgresUnitOfWork(db), FakeS3()) == 0
    )  # not repeated

    sub = (await db.execute(select(MemberSubscription))).scalar_one()
    user = await db.get(User, a.user.id)
    assert float(sub.price_paid_inr) == 999 and sub.notes is None
    assert await db.scalar(select(func.count()).select_from(PaymentClaim)) == 0
    assert (user.email, user.phone, user.full_name) == (None, None, "Deleted member")
    assert (
        await db.scalar(
            select(func.count()).select_from(Profile).where(Profile.user_id == user.id)
        )
        == 0
    )


async def test_erase_is_retried_when_files_cannot_be_deleted(client, db):
    from app.services.account_deletion import erase_due_accounts

    _, a, _ = await _couple(db)
    a.profile.photo_keys = ["p1"]
    await _requested(db, a, 31)

    assert await erase_due_accounts(PostgresUnitOfWork(db), FakeS3(fail=True)) == 0
    assert (await db.get(User, a.user.id)).email is not None
    assert await erase_due_accounts(PostgresUnitOfWork(db), FakeS3()) == 1
