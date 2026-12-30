"""
Staff and members of one centre can never reach another centre's records.

Every address of the server is listed here, so a new one cannot be forgotten.
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select

from app.database import Base
from app.models.membership_plan import MembershipPlanTemplate, MemberSubscription
from app.models.notification import Announcement
from app.models.payment import PaymentClaim
from app.models.profile import Profile
from app.models.safety import MemberReport
from app.models.shortlist import ShortlistStatus
from app.models.staff_note import StaffNote
from app.models.user import UserRole
from tests.conftest import make_tenant, make_user
from tests.helpers import connect, headers_for, make_member

pytestmark = pytest.mark.usefixtures("centre_from_header")

# Requests that name a record of the other centre: address, query and body.
_INTRUDER = {"full_name": "In Truder", "phone": "+919111111111"}
AIMED = [
    ("GET", "/admin/tenants/{centre}", {}, None),
    ("PATCH", "/admin/tenants/{centre}", {}, {"name": "Taken over"}),
    ("DELETE", "/admin/tenants/{centre}", {}, None),
    ("GET", "/admin/tenants/{centre}/staff", {}, None),
    ("POST", "/admin/tenants/{centre}/staff", {}, _INTRUDER),
    ("POST", "/admin/tenants/{centre}/staff/{staff}/invitation", {}, None),
    ("PATCH", "/admin/tenants/{centre}/staff/{staff}", {}, {"is_active": False}),
    ("POST", "/centre/staff/{staff}/invitation", {}, None),
    ("PATCH", "/centre/staff/{staff}", {}, {"is_active": False}),
    ("GET", "/profiles/{profile}", {}, None),
    ("PATCH", "/profiles/{profile}", {}, {"city": "Taken over"}),
    ("PATCH", "/profiles/{profile}/status", {}, {"status": "suspended"}),
    ("POST", "/profiles/{profile}/approve", {}, None),
    ("POST", "/profiles/{profile}/decline", {}, {"reason": "Taken over"}),
    ("DELETE", "/profiles/{profile}", {}, None),
    ("GET", "/profiles/{profile}/preferences", {}, None),
    ("PUT", "/profiles/{profile}/preferences", {}, {"age_min": 20}),
    (
        "PATCH",
        "/files/profiles/{profile}/media",
        {"purpose": "profile_photo", "object_key": "profile_photo/{centre}/2.jpg"},
        None,
    ),
    ("DELETE", "/files/profiles/{profile}/photos", {"object_key": "{photo}"}, None),
    ("GET", "/files/presign-get", {"key": "{photo}"}, None),
    ("PATCH", "/files/users/me/avatar", {"object_key": "{photo}"}, None),
    ("PATCH", "/files/tenant/logo", {"object_key": "tenant_logo/{centre}/2.png"}, None),
    ("PATCH", "/files/tenant/upi-qr", {"object_key": "upi_qr/{centre}/2.png"}, None),
    (
        "POST",
        "/notifications/enqueue",
        {},
        {"user_id": "{account}", "title": "Hello", "body": "Hello"},
    ),
    ("DELETE", "/notifications/announcements/{announcement}", {}, None),
    ("POST", "/shortlists/", {}, {"to_profile_id": "{profile}"}),
    ("DELETE", "/shortlists/by-profile/{profile}", {}, None),
    ("POST", "/shortlists/connections/{profile}/end", {}, None),
    ("PATCH", "/shortlists/{interest}", {}, {"status": "accepted"}),
    ("DELETE", "/shortlists/{interest}", {}, None),
    (
        "POST",
        "/subscriptions",
        {},
        {"user_id": "{account}", "plan_template_id": "{plan}"},
    ),
    ("PATCH", "/subscriptions/{membership}", {}, {"status": "cancelled"}),
    ("POST", "/payments", {}, {"plan_template_id": "{plan}", "proof_key": "{proof}"}),
    ("GET", "/payments/{payment}", {}, None),
    ("POST", "/payments/{payment}/confirm", {}, {}),
    ("POST", "/payments/{payment}/refuse", {}, {}),
    ("GET", "/centre/members/{profile}", {}, None),
    ("POST", "/centre/members/{profile}/notes", {}, {"body": "Taken over"}),
    ("DELETE", "/centre/notes/{note}", {}, None),
    ("PUT", "/centre/interests/{interest}/place", {}, {"place": "meeting"}),
    ("GET", "/matches/{profile}", {}, None),
    ("PUT", "/saved/{profile}", {}, None),
    ("DELETE", "/saved/{profile}", {}, None),
    ("POST", "/safety/blocks", {}, {"profile_id": "{profile}"}),
    ("DELETE", "/safety/blocks/{profile}", {}, None),
    ("POST", "/safety/reports", {}, {"profile_id": "{profile}", "reason": "other"}),
    ("PATCH", "/safety/reports/{report}", {}, {"status": "dismissed"}),
    (
        "POST",
        "/users/admin",
        {},
        {"tenant_id": "{centre}", "email": "in@example.com", "full_name": "In Truder"},
    ),
]

# Lists and details of whoever asks. They may not show the other centre.
LISTS = [
    "/users/members",
    "/users/me",
    "/admin/tenants/",
    "/admin/plan-templates/",
    "/admin/activity",
    "/centre/staff",
    "/profiles/",
    "/profiles/me",
    "/profiles/waiting",
    "/shortlists/sent",
    "/shortlists/received",
    "/shortlists/admin/pairs",
    "/shortlists/shortlisted-profiles",
    "/shortlists/sent-interests",
    "/shortlists/received-interests",
    "/plans",
    "/tenant/payment-info",
    "/subscriptions/me",
    "/subscriptions",
    "/castes/",
    "/castes/lock-status",
    "/notifications/announcements",
    "/safety/blocks",
    "/safety/reports",
    "/payments",
    "/payments/mine",
    "/centre/today",
    "/centre/members",
    "/centre/interests",
    "/matches",
    "/matches/allowance",
    "/saved",
    "/messages",
    "/self-registration/status",
]

# Addresses that cannot name another centre's record: they are public, belong to
# the platform, or change only the person or centre who asks.
NOTHING_TO_AIM_AT = {
    "GET /health",
    "GET /public/app-config",
    "GET /public/tenant/{slug}",
    "PATCH /admin/plan-templates/{template_id}",
    "PATCH /profiles/me",
    "PATCH /users/me",
    "DELETE /castes/{caste_name}",
    "POST /admin/plan-templates/",
    "POST /admin/tenants/",
    "POST /auth/change-password",
    "POST /auth/forgot-password",
    "POST /auth/forgot-password-phone",
    "POST /auth/invitation",
    "POST /auth/invitation/accept",
    "POST /auth/login",
    "POST /auth/login-otp",
    "POST /auth/logout",
    "POST /auth/refresh",
    "POST /auth/reset-password",
    "POST /castes/",
    "POST /centre/staff",
    "POST /files/avatar/presign",
    "POST /files/presign",
    "POST /notifications/announcements",
    "POST /notifications/broadcast",
    "GET /notifications/choices",
    "PATCH /notifications/choices",
    "POST /profiles/",
    "POST /profiles/me/horoscope",
    "POST /profiles/me/request-approval",
    "POST /public/register/{slug}",
    "POST /users/",
    "POST /users/me/deletion",
    "POST /users/me/devices",
    "POST /users/onboard",
    "POST /users/onboard/bulk",
    "POST /users/onboard/bulk/check",
    "PUT /castes/",
    "PUT /castes/lock-status",
    "PUT /plans/{template_id}/price",
    "PUT /self-registration/status",
    "PUT /tenant/payment-info",
}

SECRET = "Kept-Apart"


@pytest_asyncio.fixture
async def other_centre(db) -> dict[str, str]:
    """A centre with one of everything, by the names used in AIMED."""
    centre = await make_tenant(db, name=SECRET, castes=[SECRET], upi_id=SECRET)
    photo = f"profile_photo/{centre.id}/1.jpg"
    one = await make_member(
        db, centre, "female", {"full_name": SECRET}, photo_keys=[photo], city=SECRET
    )
    two = await make_member(db, centre, "male", {"full_name": SECRET})
    interest = await connect(db, two, one, ShortlistStatus.SHORTLISTED)
    plan = MembershipPlanTemplate(
        name="Gold", duration_months=6, base_price_inr=Decimal(999)
    )
    db.add(plan)
    await db.flush()
    now = datetime.now(UTC)
    membership = MemberSubscription(
        user_id=one.user.id,
        tenant_id=centre.id,
        plan_template_id=plan.id,
        price_paid_inr=Decimal(999),
        starts_at=now,
        expires_at=now + timedelta(days=90),
        notes=SECRET,
    )
    report = MemberReport(
        tenant_id=centre.id,
        reporter_user_id=one.user.id,
        reported_user_id=two.user.id,
        reason="other",
        details=SECRET,
        status="open",
    )
    announcement = Announcement(tenant_id=centre.id, title=SECRET, body=SECRET)
    note = StaffNote(tenant_id=centre.id, profile_id=one.profile.id, body=SECRET)
    payment = PaymentClaim(
        tenant_id=centre.id,
        user_id=one.user.id,
        plan_template_id=plan.id,
        price_inr=Decimal(999),
        reference=SECRET,
        proof_key=f"payment_proof/{centre.id}/1.jpg",
    )
    db.add_all([membership, report, announcement, note, payment])
    staff = await make_user(db, centre, role=UserRole.ADMIN, full_name=SECRET)
    await db.flush()
    return {
        "centre": str(centre.id),
        "staff": str(staff.id),
        "profile": str(one.profile.id),
        "account": str(one.user.id),
        "photo": photo,
        "interest": str(interest.id),
        "plan": str(plan.id),
        "membership": str(membership.id),
        "report": str(report.id),
        "announcement": str(announcement.id),
        "note": str(note.id),
        "payment": str(payment.id),
        "proof": payment.proof_key,
    }


@pytest_asyncio.fixture(params=[UserRole.ADMIN, UserRole.MEMBER])
async def outsider(request, db, other_centre) -> dict[str, str]:
    """Headers of someone in another centre, who also claims to be in this one."""
    centre = await make_tenant(db)
    if request.param == UserRole.MEMBER:
        headers = (await make_member(db, centre, "male")).headers
    else:
        # Staff may have a profile too, which some addresses ask for first.
        user = await make_user(db, centre, role=UserRole.ADMIN)
        headers = headers_for(user)
        await _give_profile(db, user)
    return {**headers, "X-Tenant-ID": other_centre["centre"]}


async def _give_profile(db, user) -> None:
    db.add(Profile(id=uuid.uuid4(), user_id=user.id, tenant_id=user.tenant_id))
    await db.flush()


async def _everything(db) -> dict[str, list]:
    """Every record in the database."""
    db.expire_all()
    return {
        table.name: sorted(map(repr, (await db.execute(select(table))).all()))
        for table in Base.metadata.sorted_tables
    }


def _filled(value, names: dict[str, str]):
    if isinstance(value, dict):
        return {key: _filled(item, names) for key, item in value.items()}
    return value.format(**names) if isinstance(value, str) else value


async def test_naming_a_record_of_another_centre(
    client: AsyncClient, db, other_centre, outsider
):
    before = await _everything(db)
    for method, path, query, body in AIMED:
        response = await client.request(
            method,
            _filled(path, other_centre),
            params=_filled(query, other_centre),
            json=_filled(body, other_centre),
            headers=outsider,
        )
        # Files say 400 for a picture that was not uploaded by this centre.
        about_files = path.startswith("/files/") or path == "/payments"
        refusals = (400, 403, 404) if about_files else (403, 404)
        assert response.status_code in refusals, (method, path, response.text)
        assert SECRET not in response.text, (method, path)
        assert await _everything(db) == before, (method, path)


async def test_lists_show_only_the_own_centre(
    client: AsyncClient, other_centre, outsider
):
    for path in LISTS:
        response = await client.get(path, headers=outsider)
        assert response.status_code in (200, 403), (path, response.text)
        assert SECRET not in response.text, path
        for name in ("centre", "profile", "account", "interest", "membership"):
            assert other_centre[name] not in response.text, (path, name)


async def test_the_records_do_exist_for_their_own_staff(
    client: AsyncClient, db, other_centre
):
    """Otherwise the tests above would pass without proving anything."""
    centre = other_centre["centre"]
    staff = await make_user(db, None, role=UserRole.ADMIN, tenant_id=uuid.UUID(centre))
    headers = headers_for(staff)
    for path in (
        "/users/members",
        "/profiles/",
        "/shortlists/admin/pairs",
        "/centre/interests",
        "/centre/staff",
        "/subscriptions",
        "/safety/reports",
        "/payments",
        "/notifications/announcements",
        "/castes/",
        "/tenant/payment-info",
        f"/profiles/{other_centre['profile']}",
    ):
        response = await client.get(path, headers=headers)
        assert SECRET in response.text, (path, response.text)


def test_every_address_is_considered(app):
    def _shape(path: str) -> str:
        return "/".join("{}" if part[:1] == "{" else part for part in path.split("/"))

    considered = {f"{method} {_shape(path)}" for method, path, *_ in AIMED}
    considered |= {f"GET {path}" for path in LISTS}
    considered |= {_shape(address) for address in NOTHING_TO_AIM_AT}
    actual = {
        f"{method.upper()} {_shape(path)}"
        for path, methods in app.openapi()["paths"].items()
        for method in methods
    }
    assert actual - considered == set(), "Add these addresses to this file"
    assert considered - actual == set(), "These addresses no longer exist"
