"""
routers/users.py – User/Admin onboarding + Auth endpoints.

Endpoints:
  POST /auth/login            – obtain JWT pair + persist hashed refresh token
  POST /auth/refresh          – verify DB hash, rotate, return new pair
  POST /auth/logout           – revoke refresh token in DB
  POST /auth/forgot-password  – generate reset token, email link
  POST /auth/reset-password   – validate token, set new password
  POST /auth/change-password  – change password (authenticated)
  POST /users/                – member self-registration
  POST /users/admin           – admin onboarding  POST /users/onboard         – admin: single member onboard (minimal info)
  POST /users/onboard/bulk    – admin: bulk member onboard via CSV upload  GET  /users/members         – list members of the current tenant (admin+)
  GET  /users/me              – current user profile
  PATCH /users/me             – partial update
"""

import csv
import hashlib
import io
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

import bcrypt as _bcrypt
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from jose import JWTError
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, require_admin
from app.auth.jwt import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.config import get_settings
from app.database import get_db
from app.models.password_reset import PasswordResetToken
from app.models.profile import Profile, ProfileStatus
from app.models.refresh_token import RefreshToken
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.schemas.safety import (
    AccountDeletionRequest,
    AccountDeletionResponse,
    DeviceRead,
    DeviceRegister,
)
from app.schemas.user import (
    AdminOnboardRequest,
    AdminOnboardResponse,
    BulkOnboardResponse,
    BulkOnboardRow,
    ForgotPasswordPhoneRequest,
    ForgotPasswordPhoneResponse,
    LoginRequest,
    LogoutRequest,
    MemberOnboardRequest,
    MemberOnboardResponse,
    OTPLoginRequest,
    PasswordChange,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    TokenResponse,
    UserCreate,
    UserList,
    UserRead,
    UserUpdate,
)
from app.services.account_deletion import request_deletion
from app.services.devices import forget_device, register_device
from app.services.profile_access import assert_can_register_file

settings = get_settings()

# ── Password hashing ───────────────────────────────────────────────────────────


def hash_password(plain: str) -> str:
    return _bcrypt.hashpw(plain.encode(), _bcrypt.gensalt(12)).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return _bcrypt.checkpw(plain.encode(), hashed.encode())


def _sha256(value: str) -> str:
    """SHA-256 hex digest – used for refresh / reset tokens (not passwords)."""
    return hashlib.sha256(value.encode()).hexdigest()


def _phone_variants(phone: str) -> list[str]:
    """Return both +E.164 and bare-digit forms so the DB lookup is format-agnostic.

    Firebase always returns +E.164; admins may have stored numbers without the +.
    """
    stripped = phone.lstrip("+")
    return [phone, stripped] if phone.startswith("+") else [phone, f"+{phone}"]


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


async def _issue_tokens(
    user: User, request: Request, db: AsyncSession
) -> TokenResponse:
    """Create an access/refresh pair and store the refresh token for a full window."""
    raw_refresh = create_refresh_token(user.id, user.tenant_id, user.role.value)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=_sha256(raw_refresh),
            device_info=request.headers.get("user-agent", "")[:512],
            expires_at=datetime.now(tz=UTC)
            + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    await db.flush()
    return TokenResponse(
        access_token=create_access_token(user.id, user.tenant_id, user.role.value),
        refresh_token=raw_refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


async def _active_user_by_phone(phone: str, db: AsyncSession) -> User:
    """
    Find the account for a verified phone number.

    The number an account signs in with wins over one typed as a contact number
    on somebody else's profile.
    """
    variants = _phone_variants(phone)
    for match in (
        User.phone.in_(variants),
        User.id.in_(select(Profile.user_id).where(Profile.mobile.in_(variants))),
    ):
        user = await db.scalar(
            select(User)
            .where(match, User.is_active.is_(True))
            .order_by(User.created_at)
            .limit(1)
        )
        if user:
            return user
    raise HTTPException(
        status_code=404, detail="No active account found for this phone number."
    )


# ── Routers ────────────────────────────────────────────────────────────────────
auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
users_router = APIRouter(prefix="/users", tags=["User Management"])


# ────────────────────────────────────────────────────────────────────────────────
# AUTH ENDPOINTS
# ────────────────────────────────────────────────────────────────────────────────
@auth_router.post("/login", response_model=TokenResponse, summary="Obtain JWT pair")
async def login(
    payload: LoginRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    # Resolve the user by whichever credential was supplied.
    if payload.email:
        result = await db.execute(select(User).where(User.email == payload.email))
    else:
        result = await db.execute(select(User).where(User.phone == payload.phone))
    user = result.scalar_one_or_none()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect credentials.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated.")

    user.last_login_at = datetime.now(tz=UTC)

    return await _issue_tokens(user, request, db)


@auth_router.post(
    "/login-otp",
    response_model=TokenResponse,
    summary="Sign in via Firebase phone OTP (no password required)",
)
async def login_otp(
    payload: OTPLoginRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    """
    Phone OTP login – two steps in one:

    1. Verify the Firebase phone OTP token (proves the caller owns the phone).
    2. Look up the active user account by verified phone number.
    3. Issue access + refresh token pair (same as password login).

    When FIREBASE_OTP_ENABLED=False (dev mode) token verification is skipped
    and the claimed phone is trusted directly – never use in production.
    """
    try:
        from app.services.firebase import verify_phone_token

        verified_phone = verify_phone_token(payload.phone_firebase_token, payload.phone)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    user = await _active_user_by_phone(verified_phone, db)

    user.last_login_at = datetime.now(tz=UTC)
    user.phone_verified_at = datetime.now(tz=UTC)

    return await _issue_tokens(user, request, db)


@auth_router.post(
    "/refresh", response_model=TokenResponse, summary="Rotate refresh token"
)
async def refresh_token(
    body: RefreshRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    try:
        token_payload = decode_token(body.refresh_token)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")

    if token_payload.typ != "refresh":
        raise HTTPException(status_code=401, detail="Provide a refresh token.")

    # Look up the stored token by hash
    token_hash = _sha256(body.refresh_token)
    result = await db.execute(
        select(RefreshToken).where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.is_revoked.is_(False),
        )
    )
    stored = result.scalar_one_or_none()
    if not stored:
        raise HTTPException(
            status_code=401, detail="Refresh token not recognised or revoked."
        )
    if _as_utc(stored.expires_at) < datetime.now(tz=UTC):
        raise HTTPException(status_code=401, detail="Refresh token has expired.")

    user = await db.get(User, uuid.UUID(token_payload.sub))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive.")

    # Revoke old token and issue new pair
    stored.is_revoked = True
    stored.last_used_at = datetime.now(tz=UTC)

    return await _issue_tokens(user, request, db)


@auth_router.post(
    "/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Revoke refresh token"
)
async def logout(
    body: LogoutRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    token_hash = _sha256(body.refresh_token)
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    stored = result.scalar_one_or_none()
    if stored:
        stored.is_revoked = True
        if body.device_token:
            await forget_device(db, stored.user_id, body.device_token)
        await db.flush()


@auth_router.post(
    "/forgot-password", status_code=204, summary="Request password reset email"
)
async def forgot_password(
    body: PasswordResetRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """
    Always returns 204 to prevent user enumeration.
    If the email exists, we store a reset token and queue an email.
    """
    result = await db.execute(select(User).where(User.email == body.email.lower()))
    user = result.scalar_one_or_none()
    if user:
        raw_token = secrets.token_urlsafe(32)
        expires_at = datetime.now(tz=UTC) + timedelta(hours=1)
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=_sha256(raw_token),
                expires_at=expires_at,
            )
        )
        await db.flush()
        # Import here to avoid circular deps; email service enqueues async send
        try:
            from app.services.email import EmailService

            await EmailService.send_password_reset(user.email, raw_token)
        except Exception:
            pass  # never surface email errors to caller

    # Deliberate: always 204 (no content)


@auth_router.post(
    "/forgot-password-phone",
    response_model=ForgotPasswordPhoneResponse,
    summary="Request password reset via phone OTP",
)
async def forgot_password_phone(
    body: ForgotPasswordPhoneRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ForgotPasswordPhoneResponse:
    """
    Phone-based password reset — two steps in one:

    1. Verify the Firebase phone OTP token (proves the caller owns the phone).
    2. Look up the user by phone number.
    3. Generate a one-time reset token and return it directly (no email needed).

    The frontend should navigate to /reset-password?token=<reset_token>.
    When FIREBASE_OTP_ENABLED=False (dev mode) token verification is skipped.
    """
    # Step 1 — verify Firebase OTP token
    try:
        from app.services.firebase import verify_phone_token

        verified_phone = verify_phone_token(body.phone_firebase_token, body.phone)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # Step 2 — look up user by verified phone (format-agnostic: +E.164 or bare digits)
    user = await _active_user_by_phone(verified_phone, db)

    # Step 3 — generate reset token (same flow as email-based reset)
    raw_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(tz=UTC) + timedelta(hours=1)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=_sha256(raw_token),
            expires_at=expires_at,
        )
    )

    # Also mark phone as verified since they just proved ownership
    user.phone_verified_at = datetime.now(tz=UTC)

    await db.flush()

    return ForgotPasswordPhoneResponse(reset_token=raw_token)


@auth_router.post("/reset-password", status_code=204, summary="Confirm password reset")
async def reset_password(
    body: PasswordResetConfirm,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    token_hash = _sha256(body.token)
    result = await db.execute(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.is_used.is_(False),
        )
    )
    record = result.scalar_one_or_none()
    if not record or _as_utc(record.expires_at) < datetime.now(tz=UTC):
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")

    user = await db.get(User, record.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    user.hashed_password = hash_password(body.new_password)
    record.is_used = True
    record.used_at = datetime.now(tz=UTC)
    # Whoever knew the old password must not stay signed in.
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id)
        .values(is_revoked=True)
    )
    await db.flush()


@auth_router.post("/change-password", status_code=204, summary="Change own password")
async def change_password(
    body: PasswordChange,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    if not verify_password(body.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    current_user.hashed_password = hash_password(body.new_password)
    await db.flush()


# ────────────────────────────────────────────────────────────────────────────────
# USER ONBOARDING
# ────────────────────────────────────────────────────────────────────────────────
@users_router.post(
    "/",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Member self-registration",
)
async def register_member(
    payload: UserCreate,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserRead:
    tenant: Tenant | None = getattr(request.state, "tenant", None)

    # Fallback: resolve tenant directly from the header using the injected DB
    # session. The middleware uses its own session (production DB); in tests the
    # injected session sees test fixtures that haven't been committed yet.
    if tenant is None:
        hdr = request.headers.get(settings.TENANT_ID_HEADER)
        if hdr:
            try:
                tid = uuid.UUID(hdr)
                result = await db.execute(
                    select(Tenant).where(Tenant.id == tid, Tenant.is_active.is_(True))
                )
                tenant = result.scalar_one_or_none()
            except ValueError:
                pass

    if not tenant:
        raise HTTPException(status_code=400, detail="Tenant context is required.")

    user = User(
        tenant_id=tenant.id,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=UserRole.MEMBER,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered.")

    await db.refresh(user)
    return UserRead.model_validate(user)


@users_router.post(
    "/admin",
    response_model=AdminOnboardResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Admin onboarding",
)
async def onboard_admin(
    payload: AdminOnboardRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> AdminOnboardResponse:
    """
    Create a new ADMIN user for a tenant.

    A secure temp password is auto-generated, returned in the response (once),
    and emailed to the new admin. The admin should change it on first login.
    """
    if (
        current_user.role != UserRole.SUPER_ADMIN
        and current_user.tenant_id != payload.tenant_id
    ):
        raise HTTPException(
            status_code=403, detail="Cannot create admins for other tenants."
        )

    tenant = await db.get(Tenant, payload.tenant_id)
    if not tenant or not tenant.is_active:
        raise HTTPException(status_code=404, detail="Tenant not found or inactive.")

    temp_password = secrets.token_urlsafe(12)
    user = User(
        tenant_id=payload.tenant_id,
        email=payload.email,
        hashed_password=hash_password(temp_password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered.")

    await db.refresh(user)

    try:
        from app.services.email import EmailService

        await EmailService.send_member_invite(user.email, temp_password, user.full_name)
    except Exception as exc:
        import logging

        logging.getLogger(__name__).error(
            "onboard_admin_email_failed", extra={"email": user.email, "error": str(exc)}
        )

    return AdminOnboardResponse(
        user=UserRead.model_validate(user),
        temp_password=temp_password,
    )


# ────────────────────────────────────────────────────────────────────────────────
# MEMBER ONBOARDING (admin-initiated)
# ────────────────────────────────────────────────────────────────────────────────


@users_router.post(
    "/onboard",
    response_model=MemberOnboardResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Admin: onboard a single member with basic info",
)
async def onboard_member(
    payload: MemberOnboardRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> MemberOnboardResponse:
    """
    Tenant admin creates a member account with minimal info (name + email + optional phone).
    A secure temporary password is auto-generated and returned in the response (visible once).
    An invite email is sent to the member with login instructions.
    The member is expected to log in and complete their profile details afterwards.
    """
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=400, detail="Super admins must specify a tenant."
        )

    # Pre-check for duplicate email
    if payload.email:
        existing = await db.scalar(
            select(User.id).where(User.email == payload.email.lower())
        )
        if existing:
            raise HTTPException(
                status_code=409,
                detail="A member with this email address is already registered.",
            )

    # Pre-check for duplicate phone (User.phone and Profile.mobile, both format variants)
    if payload.phone:
        phone_vars = _phone_variants(payload.phone)
        existing = await db.scalar(select(User.id).where(User.phone.in_(phone_vars)))
        if not existing:
            existing = await db.scalar(
                select(Profile.user_id).where(Profile.mobile.in_(phone_vars))
            )
        if existing:
            raise HTTPException(
                status_code=409,
                detail="A member with this mobile number is already registered.",
            )

    temp_password = secrets.token_urlsafe(12)  # 16-char URL-safe string
    user = User(
        tenant_id=current_user.tenant_id,
        email=payload.email,
        hashed_password=hash_password(temp_password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=UserRole.MEMBER,
        is_active=True,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409, detail="Email or phone already registered."
        )

    await db.refresh(user)

    # Pre-create a profile with the gender and mobile set by the admin,
    # so the member sees them locked on first login.
    profile = Profile(
        user_id=user.id,
        tenant_id=user.tenant_id,
        gender=payload.gender,
        mobile=user.phone,  # mirror User.phone → Profile.mobile
        status=ProfileStatus.ACTIVE,
    )
    db.add(profile)
    try:
        await db.flush()
    except Exception:
        pass  # profile creation should not block the user record

    # Send invite email only when an email address is available.
    if user.email:
        try:
            from app.services.email import EmailService

            await EmailService.send_member_invite(
                user.email, temp_password, user.full_name
            )
        except Exception as exc:
            import logging

            logging.getLogger(__name__).error(
                "onboard_member_email_failed",
                extra={"email": user.email, "error": str(exc)},
            )
    return MemberOnboardResponse(
        user=UserRead.model_validate(user),
        temp_password=temp_password,
    )


@users_router.post(
    "/onboard/bulk",
    response_model=BulkOnboardResponse,
    summary="Admin: bulk onboard members via CSV upload",
)
async def onboard_members_bulk(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
    file: UploadFile = File(
        ..., description="CSV file with columns: full_name, email, phone (optional)"
    ),
) -> BulkOnboardResponse:
    """
    Upload a CSV file to onboard multiple members at once.

    Required CSV columns:
        full_name, email
    Optional columns:
        phone

    Each row is processed individually using savepoints so that one duplicate
    email does not abort the entire batch. A per-row status report is returned:
        created  – user account created successfully (invite email queued)
        skipped  – email already exists in the system
        error    – row was malformed (missing required fields)
    """
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=400, detail="Super admins must specify a tenant."
        )

    raw = await file.read()
    try:
        decoded = raw.decode("utf-8-sig")  # handles BOM from Excel exports
    except UnicodeDecodeError:
        decoded = raw.decode("latin-1")

    reader = csv.DictReader(io.StringIO(decoded))

    rows: list[BulkOnboardRow] = []
    created = skipped = errors = 0

    for row_num, record in enumerate(reader, start=1):
        email = (record.get("email") or "").strip().lower()
        full_name = (record.get("full_name") or "").strip()
        phone = (record.get("phone") or "").strip() or None
        gender_raw = (record.get("gender") or "").strip().lower() or None
        # Validate gender value; ignore unrecognised values gracefully
        from app.models.profile import Gender as _Gender

        gender = gender_raw if gender_raw in {g.value for g in _Gender} else None

        if not email or not full_name:
            errors += 1
            rows.append(
                BulkOnboardRow(
                    row=row_num,
                    email=email or "—",
                    status="error",
                    detail="Missing required field: full_name and/or email",
                )
            )
            continue

        # Pre-check email duplicate (explicit — faster than relying on IntegrityError)
        if await db.scalar(select(User.id).where(User.email == email)):
            skipped += 1
            rows.append(
                BulkOnboardRow(
                    row=row_num,
                    email=email,
                    status="skipped",
                    detail="Email already registered",
                )
            )
            continue

        # Pre-check phone duplicate (no DB unique constraint on phone)
        if phone:
            phone_vars = _phone_variants(phone)
            phone_exists = await db.scalar(
                select(User.id).where(User.phone.in_(phone_vars))
            )
            if not phone_exists:
                phone_exists = await db.scalar(
                    select(Profile.user_id).where(Profile.mobile.in_(phone_vars))
                )
            if phone_exists:
                skipped += 1
                rows.append(
                    BulkOnboardRow(
                        row=row_num,
                        email=email,
                        status="skipped",
                        detail="Mobile number already registered",
                    )
                )
                continue

        temp_password = secrets.token_urlsafe(12)
        user = User(
            tenant_id=current_user.tenant_id,
            email=email,
            hashed_password=hash_password(temp_password),
            full_name=full_name,
            phone=phone,
            role=UserRole.MEMBER,
            is_active=True,
        )

        # Use a savepoint so one IntegrityError doesn't abort the whole batch
        try:
            async with db.begin_nested():
                db.add(user)
                await db.flush()
                await db.refresh(user)
                # Pre-create profile with gender and mobile locked from onboarding
                profile = Profile(
                    user_id=user.id,
                    tenant_id=current_user.tenant_id,
                    gender=gender,
                    mobile=phone,
                    status=ProfileStatus.ACTIVE,
                )
                db.add(profile)
                await db.flush()

            created += 1
            rows.append(BulkOnboardRow(row=row_num, email=email, status="created"))

            # Send invite email — fire-and-forget
            try:
                from app.services.email import EmailService

                await EmailService.send_member_invite(email, temp_password, full_name)
            except Exception:
                pass

        except IntegrityError:
            skipped += 1
            rows.append(
                BulkOnboardRow(
                    row=row_num,
                    email=email,
                    status="skipped",
                    detail="Email already registered",
                )
            )

    return BulkOnboardResponse(
        total=len(rows),
        created=created,
        skipped=skipped,
        errors=errors,
        rows=rows,
    )


# ────────────────────────────────────────────────────────────────────────────────
# LIST MEMBERS (admin view)
# ────────────────────────────────────────────────────────────────────────────────


@users_router.get(
    "/members",
    response_model=UserList,
    summary="List members of the current tenant (admin only)",
)
async def list_members(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    is_active: bool | None = Query(None),
) -> UserList:
    """
    Return paginated list of MEMBER-role users belonging to the caller's tenant.

    - ADMIN sees only their own tenant's members.
    - SUPER_ADMIN must use the /admin/tenants routes; this endpoint always
      scopes to the caller's tenant_id.
    """
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=400,
            detail="Super admins have no tenant scope. Use /admin/tenants instead.",
        )

    query = select(User).where(
        User.tenant_id == current_user.tenant_id,
        User.role == UserRole.MEMBER,
        User.deletion_requested_at.is_(None),
    )
    if is_active is not None:
        query = query.where(User.is_active == is_active)

    total_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_result.scalar_one()

    items_result = await db.execute(
        query.order_by(User.full_name).offset((page - 1) * page_size).limit(page_size)
    )
    items = [UserRead.model_validate(u) for u in items_result.scalars().all()]

    return UserList(items=items, total=total, page=page, page_size=page_size)


# ────────────────────────────────────────────────────────────────────────────────
# CURRENT USER
# ────────────────────────────────────────────────────────────────────────────────
@users_router.get("/me", response_model=UserRead, summary="Get current user info")
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserRead:
    return UserRead.model_validate(current_user)


@users_router.patch("/me", response_model=UserRead, summary="Update current user")
async def update_me(
    payload: UserUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserRead:
    if payload.avatar_key and payload.avatar_key != current_user.avatar_key:
        await assert_can_register_file(
            db, current_user, payload.avatar_key, "avatar", current_user.tenant_id
        )
    for field, value in payload.model_dump(exclude_none=True).items():
        # Lock phone if it was set during admin onboarding
        if field == "phone" and current_user.phone is not None:
            continue
        setattr(current_user, field, value)
    await db.flush()
    await db.refresh(current_user)
    return UserRead.model_validate(current_user)


@users_router.post(
    "/me/devices",
    response_model=DeviceRead,
    summary="Receive push notifications on this device",
)
async def register_my_device(
    payload: DeviceRegister,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> DeviceRead:
    return DeviceRead.model_validate(await register_device(db, current_user, payload))


@users_router.post(
    "/me/deletion",
    response_model=AccountDeletionResponse,
    summary="Delete my account (members only)",
)
async def delete_my_account(
    payload: AccountDeletionRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> AccountDeletionResponse:
    """Hides and signs out the member at once; personal data is erased 30 days later."""
    if current_user.role != UserRole.MEMBER:
        raise HTTPException(
            status_code=403, detail="Centre accounts are closed by the platform."
        )

    if payload.password:
        if not verify_password(payload.password, current_user.hashed_password):
            raise HTTPException(status_code=400, detail="Password is incorrect.")
    else:
        from app.services.firebase import verify_phone_token

        try:
            phone = verify_phone_token(payload.phone_firebase_token, payload.phone)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        mobile = await db.scalar(
            select(Profile.mobile).where(Profile.user_id == current_user.id)
        )
        own_numbers = {current_user.phone, mobile} - {None}
        if not own_numbers & set(_phone_variants(phone)):
            raise HTTPException(
                status_code=400, detail="This is not your phone number."
            )

    return AccountDeletionResponse(erase_after=await request_deletion(db, current_user))
