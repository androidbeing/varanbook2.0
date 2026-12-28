"""
routers/public.py – Unauthenticated endpoints for self-registration
                    + admin toggle for self-registration.

Endpoints:
  GET  /public/tenant/{slug}     – minimal tenant info for the /join page
  POST /public/register/{slug}   – member self-registration
  GET  /self-registration/status – current toggle state (admin)
  PUT  /self-registration/status – enable/disable self-registration (admin)
"""

import logging
import secrets
from datetime import UTC, datetime
from typing import Annotated

import bcrypt as _bcrypt
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel

from app.auth.dependencies import require_admin
from app.config import get_settings
from app.models.profile import ProfileStatus
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.schemas.tenant import SelfRegisterRequest, TenantPublicInfo
from app.schemas.user import UserRead
from app.services.notification import MEMBER_WAITING, alert_staff
from app.stores import NotUnique, Scope, UnitOfWork, get_uow

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/public", tags=["Public"])
self_reg_router = APIRouter(prefix="/self-registration", tags=["Self-Registration"])


def _hash_password(plain: str) -> str:
    return _bcrypt.hashpw(plain.encode(), _bcrypt.gensalt(12)).decode()


async def _get_tenant_by_slug(slug: str, uow: UnitOfWork) -> Tenant:
    """Fetch an active tenant by slug or raise 404."""
    centres = uow.centres(Scope.all_centres())
    tenant = await centres.find_active_by_slug(slug.lower())
    if not tenant:
        raise HTTPException(status_code=404, detail="Centre not found.")
    return tenant


@router.get(
    "/tenant/{slug}",
    response_model=TenantPublicInfo,
    summary="Public tenant info for the join page",
)
async def get_public_tenant(
    slug: str,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> TenantPublicInfo:
    tenant = await _get_tenant_by_slug(slug, uow)
    codes = get_settings().FIREBASE_OTP_ENABLED
    return TenantPublicInfo(
        name=tenant.name,
        slug=tenant.slug,
        logo_key=tenant.logo_key,
        self_registration_enabled=tenant.self_registration_enabled,
        phone_otp_enabled=codes,
        code_only_joining=codes,
    )


class PlatformVersion(BaseModel):
    min_version: str
    store_url: str


class AppConfig(BaseModel):
    android: PlatformVersion
    ios: PlatformVersion


@router.get(
    "/app-config",
    response_model=AppConfig,
    summary="Oldest app versions still supported",
)
async def get_app_config() -> AppConfig:
    s = get_settings()
    return AppConfig(
        android=PlatformVersion(
            min_version=s.APP_MIN_VERSION_ANDROID, store_url=s.APP_STORE_URL_ANDROID
        ),
        ios=PlatformVersion(
            min_version=s.APP_MIN_VERSION_IOS, store_url=s.APP_STORE_URL_IOS
        ),
    )


@router.post(
    "/register/{slug}",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Member self-registration via shareable link",
)
async def self_register(
    slug: str,
    payload: SelfRegisterRequest,
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> UserRead:
    tenant = await _get_tenant_by_slug(slug, uow)

    if not tenant.self_registration_enabled:
        raise HTTPException(
            status_code=403,
            detail="Self-registration is currently disabled for this centre.",
        )

    # ── Phone OTP verification (only when phone is provided) ───────────────────────
    settings = get_settings()
    phone_verified_at = None
    if payload.phone:
        if settings.FIREBASE_OTP_ENABLED:
            if not payload.phone_firebase_token:
                raise HTTPException(
                    status_code=422,
                    detail="phone_firebase_token is required when a phone number is provided.",
                )
            try:
                from app.services.firebase import verify_phone_token

                verify_phone_token(payload.phone_firebase_token, payload.phone)
                phone_verified_at = datetime.now(tz=UTC)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc))
        elif settings.APP_ENV != "production":
            # Dev/staging: mark phone verified when OTP is disabled
            phone_verified_at = datetime.now(tz=UTC)

    # Without a password, a code to the phone is the only way back in.
    if payload.password is None and not (
        settings.FIREBASE_OTP_ENABLED and phone_verified_at
    ):
        raise HTTPException(status_code=422, detail="A password is required.")

    # Create the member user
    try:
        user = await uow.accounts(Scope.centre(tenant.id)).create_member(
            tenant_id=tenant.id,
            email=payload.email.lower() if payload.email else None,
            hashed_password=_hash_password(
                # Nobody knows this one. "Forgot password" replaces it.
                payload.password or secrets.token_urlsafe(32)
            ),
            full_name=payload.full_name,
            phone=payload.phone,
            role=UserRole.MEMBER,
            is_active=True,
            phone_verified_at=phone_verified_at,
            # With the gender (same pattern as admin onboard)
            profile={
                "gender": payload.gender,
                "mobile": payload.phone,
                "status": ProfileStatus.PENDING,
                "join_step": payload.join_step,
            },
        )
    except NotUnique:
        raise HTTPException(
            status_code=409, detail="Email or phone already registered."
        )

    if payload.join_step is None:
        await alert_staff(background, uow, MEMBER_WAITING, tenant.id)
    return UserRead.model_validate(user)


# ────────────────────────────────────────────────────────────────────────────────
# ADMIN: Toggle self-registration for own tenant
# ────────────────────────────────────────────────────────────────────────────────


class SelfRegistrationStatus(BaseModel):
    enabled: bool
    join_url_slug: str | None = None


@self_reg_router.get(
    "/status",
    response_model=SelfRegistrationStatus,
    summary="Get self-registration status for current tenant",
)
async def get_self_registration_status(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> SelfRegistrationStatus:
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User has no tenant.")
    centres = uow.centres(Scope.centre(current_user.tenant_id))
    tenant = await centres.get(current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    return SelfRegistrationStatus(
        enabled=tenant.self_registration_enabled,
        join_url_slug=tenant.slug,
    )


@self_reg_router.put(
    "/status",
    response_model=SelfRegistrationStatus,
    summary="Enable or disable self-registration (admin)",
)
async def set_self_registration_status(
    body: SelfRegistrationStatus,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> SelfRegistrationStatus:
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User has no tenant.")
    centres = uow.centres(Scope.centre(current_user.tenant_id))
    tenant = await centres.get(current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    tenant = await centres.update(tenant, self_registration_enabled=body.enabled)
    return SelfRegistrationStatus(
        enabled=tenant.self_registration_enabled,
        join_url_slug=tenant.slug,
    )
