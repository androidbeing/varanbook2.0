"""Sessions, phone OTP enforcement and the app version endpoint."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.models.password_reset import PasswordResetToken
from app.models.refresh_token import RefreshToken
from app.routers.users import _sha256
from tests.conftest import make_tenant
from tests.helpers import make_member

pytestmark = pytest.mark.asyncio


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


async def _login(client, user) -> dict:
    resp = await client.post(
        "/auth/login", json={"email": user.email, "password": "Test@1234"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


async def _stored(db, raw: str) -> RefreshToken:
    return (
        await db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == _sha256(raw))
        )
    ).scalar_one()


@pytest.fixture
def production_without_otp(monkeypatch):
    monkeypatch.setattr(get_settings(), "APP_ENV", "production")
    monkeypatch.setattr(get_settings(), "FIREBASE_OTP_ENABLED", False)


async def test_refresh_starts_a_new_full_session_window(client, db):
    member = await make_member(db, await make_tenant(db))
    tokens = await _login(client, member.user)
    nearly_over = datetime.now(UTC) + timedelta(hours=1)
    (await _stored(db, tokens["refresh_token"])).expires_at = nearly_over
    await db.flush()

    resp = await client.post(
        "/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )

    assert resp.status_code == 200
    renewed = await _stored(db, resp.json()["refresh_token"])
    full_window = timedelta(days=get_settings().REFRESH_TOKEN_EXPIRE_DAYS)
    assert _utc(renewed.expires_at) > datetime.now(UTC) + full_window - timedelta(
        minutes=5
    )


async def test_session_lasts_thirty_days_by_default():
    assert type(get_settings()).model_fields["REFRESH_TOKEN_EXPIRE_DAYS"].default == 30


async def test_password_reset_signs_out_every_device(client, db):
    member = await make_member(db, await make_tenant(db))
    tokens = await _login(client, member.user)
    raw = "r" * 40
    db.add(
        PasswordResetToken(
            user_id=member.user.id,
            token_hash=_sha256(raw),
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
    )
    await db.flush()

    reset = await client.post(
        "/auth/reset-password", json={"token": raw, "new_password": "Fresh@1234"}
    )
    assert reset.status_code == 204, reset.text

    resp = await client.post(
        "/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert resp.status_code == 401


@pytest.mark.parametrize("path", ["/auth/login-otp", "/auth/forgot-password-phone"])
async def test_fake_otp_is_refused_in_production(
    client, db, production_without_otp, path
):
    await make_member(db, await make_tenant(db), user_fields={"phone": "+919876500001"})

    resp = await client.post(
        path, json={"phone": "+919876500001", "phone_firebase_token": "made-up"}
    )

    assert resp.status_code == 422


async def test_phone_is_not_marked_verified_when_production_skips_otp(
    client, db, production_without_otp
):
    from app.models.user import User

    tenant = await make_tenant(db, slug="otp-off", self_registration_enabled=True)
    resp = await client.post(
        f"/public/register/{tenant.slug}",
        json={
            "full_name": "New Member",
            "phone": "+919876500002",
            "password": "Test@1234",
            "gender": "male",
        },
    )

    assert resp.status_code == 201, resp.text
    user = (
        await db.execute(select(User).where(User.phone == "+919876500002"))
    ).scalar_one()
    assert user.phone_verified_at is None


async def test_otp_login_prefers_the_account_that_owns_the_phone(client, db):
    """Typing someone's number as a contact number must not capture their sign-in."""
    from app.auth.jwt import decode_token

    tenant = await make_tenant(db)
    phone = "+919876500003"
    await make_member(db, tenant, mobile=phone)
    owner = await make_member(db, tenant, user_fields={"phone": phone})
    await make_member(db, tenant, mobile=phone)

    resp = await client.post(
        "/auth/login-otp", json={"phone": phone, "phone_firebase_token": "dev"}
    )

    assert decode_token(resp.json()["access_token"]).sub == str(owner.user.id)


async def test_app_config_reports_minimum_versions(client, monkeypatch):
    monkeypatch.setattr(
        get_settings(), "APP_MIN_VERSION_ANDROID", "2.1.0", raising=False
    )

    resp = await client.get("/public/app-config")

    assert resp.status_code == 200
    assert resp.json()["android"]["min_version"] == "2.1.0"
    assert resp.json()["ios"]["min_version"] == "1.0.0"
