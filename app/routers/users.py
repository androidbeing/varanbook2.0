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

import hashlib
import secrets
import uuid
from collections import Counter
from dataclasses import asdict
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

from app.auth.dependencies import get_current_user, require_admin
from app.auth.jwt import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.config import get_settings
from app.models.profile import Gender, ProfileStatus
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.schemas.safety import (
    AccountDeletionRequest,
    AccountDeletionResponse,
    DeviceRead,
    DeviceRegister,
)
from app.schemas.staff import InvitationAccept, InvitationRead, InvitationToken
from app.schemas.user import (
    AdminOnboardRequest,
    AdminOnboardResponse,
    BulkCheckResponse,
    BulkCheckRow,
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
from app.services.member_file import Problem, read_member_file
from app.services.profile_access import assert_can_register_file
from app.services.staff import assert_centre_is_on, invited_account, note_visit
from app.stores import NotStorable, NotUnique, Scope, UnitOfWork, get_uow
from app.stores.interfaces import AccountStore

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


# For apps that show the text. The website words the codes itself.
_PROBLEMS: dict[Problem, str] = {
    "name_missing": "The full name is missing.",
    "contact_missing": "Give a mobile number or an email address.",
    "phone_wrong": "The mobile number is not complete.",
    "email_wrong": "The email address is not right.",
    "gender_wrong": "Gender must be male or female.",
    "repeated": "Another row has the same email or mobile number.",
}


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _accounts(uow: UnitOfWork) -> AccountStore:
    """For signing in and a person's own account, whichever centre it is in."""
    return uow.accounts(Scope.all_centres())


async def _issue_tokens(user: User, request: Request, uow: UnitOfWork) -> TokenResponse:
    """Create an access/refresh pair and store the refresh token for a full window."""
    raw_refresh = create_refresh_token(user.id, user.tenant_id, user.role.value)
    await _accounts(uow).add_session(
        user_id=user.id,
        token_hash=_sha256(raw_refresh),
        device_info=request.headers.get("user-agent", "")[:512],
        expires_at=datetime.now(tz=UTC)
        + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    return TokenResponse(
        access_token=create_access_token(user.id, user.tenant_id, user.role.value),
        refresh_token=raw_refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


async def _start_password_reset(user: User, uow: UnitOfWork) -> str:
    """Return a token that lets its holder choose a new password within an hour."""
    raw_token = secrets.token_urlsafe(32)
    await _accounts(uow).add_password_reset(
        user_id=user.id,
        token_hash=_sha256(raw_token),
        expires_at=datetime.now(tz=UTC) + timedelta(hours=1),
    )
    return raw_token


async def _active_user_by_phone(phone: str, uow: UnitOfWork) -> User:
    user = await _accounts(uow).find_active_by_any_phone(_phone_variants(phone))
    if not user:
        raise HTTPException(
            status_code=404, detail="No active account found for this phone number."
        )
    return user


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
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> TokenResponse:
    # Resolve the user by whichever credential was supplied.
    accounts = _accounts(uow)
    if payload.email:
        user = await accounts.find_by_email(payload.email)
    else:
        user = await accounts.find_by_phone(payload.phone)

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect credentials.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated.")

    await assert_centre_is_on(uow, user)
    await note_visit(uow, user)

    return await _issue_tokens(user, request, uow)


@auth_router.post(
    "/login-otp",
    response_model=TokenResponse,
    summary="Sign in via Firebase phone OTP (no password required)",
)
async def login_otp(
    payload: OTPLoginRequest,
    request: Request,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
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

    user = await _active_user_by_phone(verified_phone, uow)

    await assert_centre_is_on(uow, user)
    await note_visit(uow, user, phone_verified_at=datetime.now(tz=UTC))

    return await _issue_tokens(user, request, uow)


@auth_router.post(
    "/refresh", response_model=TokenResponse, summary="Rotate refresh token"
)
async def refresh_token(
    body: RefreshRequest,
    request: Request,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> TokenResponse:
    try:
        token_payload = decode_token(body.refresh_token)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")

    if token_payload.typ != "refresh":
        raise HTTPException(status_code=401, detail="Provide a refresh token.")

    # Look up the stored token by hash
    accounts = _accounts(uow)
    stored = await accounts.find_session(_sha256(body.refresh_token))
    if not stored or stored.is_revoked:
        raise HTTPException(
            status_code=401, detail="Refresh token not recognised or revoked."
        )
    if _as_utc(stored.expires_at) < datetime.now(tz=UTC):
        raise HTTPException(status_code=401, detail="Refresh token has expired.")

    user = await accounts.get(uuid.UUID(token_payload.sub))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive.")
    await assert_centre_is_on(uow, user, status_code=401)

    # Revoke old token and issue new pair
    await accounts.end_session(stored, last_used_at=datetime.now(tz=UTC))
    await note_visit(uow, user)

    return await _issue_tokens(user, request, uow)


@auth_router.post(
    "/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Revoke refresh token"
)
async def logout(
    body: LogoutRequest,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> None:
    accounts = _accounts(uow)
    stored = await accounts.find_session(_sha256(body.refresh_token))
    if stored:
        await accounts.end_session(stored)
        if body.device_token:
            await uow.devices(Scope.all_centres()).forget(
                stored.user_id, body.device_token
            )


@auth_router.post(
    "/forgot-password", status_code=204, summary="Request password reset email"
)
async def forgot_password(
    body: PasswordResetRequest,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> None:
    """
    Always returns 204 to prevent user enumeration.
    If the email exists, we store a reset token and queue an email.
    """
    user = await _accounts(uow).find_by_email(body.email.lower())
    if user:
        raw_token = await _start_password_reset(user, uow)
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
    uow: Annotated[UnitOfWork, Depends(get_uow)],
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
    user = await _active_user_by_phone(verified_phone, uow)

    # Step 3 — generate reset token (same flow as email-based reset)
    raw_token = await _start_password_reset(user, uow)

    # Also mark phone as verified since they just proved ownership
    await _accounts(uow).update(user, phone_verified_at=datetime.now(tz=UTC))

    return ForgotPasswordPhoneResponse(reset_token=raw_token)


@auth_router.post("/reset-password", status_code=204, summary="Confirm password reset")
async def reset_password(
    body: PasswordResetConfirm,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> None:
    accounts = _accounts(uow)
    record = await accounts.find_unused_password_reset(_sha256(body.token))
    if not record or _as_utc(record.expires_at) < datetime.now(tz=UTC):
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")

    user = await accounts.get(record.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    # Data Store saves each step at once, so the password changes last: nobody
    # who knew the old one stays signed in, even if the server stops midway.
    await accounts.use_password_reset(record)
    await accounts.end_all_sessions(user.id)
    await uow.devices(Scope.all_centres()).forget_all(user.id)
    await accounts.update(user, hashed_password=hash_password(body.new_password))


@auth_router.post(
    "/invitation",
    response_model=InvitationRead,
    summary="Who an invitation to a centre's staff is for",
)
async def read_invitation(
    body: InvitationToken, uow: Annotated[UnitOfWork, Depends(get_uow)]
) -> InvitationRead:
    user = await invited_account(uow, body.token)
    await assert_centre_is_on(uow, user)
    centre = await uow.centres(Scope.centre(user.tenant_id)).get(user.tenant_id)
    return InvitationRead(
        full_name=user.full_name,
        centre_name=centre.name,
        phone=user.phone,
        email=user.email,
    )


@auth_router.post(
    "/invitation/accept",
    response_model=TokenResponse,
    summary="Choose a password and sign in, which ends the invitation",
)
async def accept_invitation(
    body: InvitationAccept,
    request: Request,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> TokenResponse:
    user = await invited_account(uow, body.token)
    await assert_centre_is_on(uow, user)
    await note_visit(uow, user, hashed_password=hash_password(body.new_password))
    return await _issue_tokens(user, request, uow)


@auth_router.post("/change-password", status_code=204, summary="Change own password")
async def change_password(
    body: PasswordChange,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    if not verify_password(body.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    await _accounts(uow).update(
        current_user, hashed_password=hash_password(body.new_password)
    )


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
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> UserRead:
    tenant: Tenant | None = getattr(request.state, "tenant", None)

    # Fallback: resolve tenant directly from the header using the injected DB
    # session. The middleware uses its own session (production DB); in tests the
    # injected session sees test fixtures that haven't been committed yet.
    if tenant is None:
        hdr = request.headers.get(settings.TENANT_ID_HEADER)
        if hdr:
            try:
                tenant = await uow.centres(Scope.all_centres()).get(uuid.UUID(hdr))
            except ValueError:
                pass

    if not tenant or not tenant.is_active:
        raise HTTPException(status_code=400, detail="Tenant context is required.")

    try:
        user = await uow.accounts(Scope.centre(tenant.id)).create(
            tenant_id=tenant.id,
            email=payload.email,
            hashed_password=hash_password(payload.password),
            full_name=payload.full_name,
            phone=payload.phone,
            role=UserRole.MEMBER,
        )
    except NotUnique:
        raise HTTPException(status_code=409, detail="Email already registered.")

    return UserRead.model_validate(user)


@users_router.post(
    "/admin",
    response_model=AdminOnboardResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Admin onboarding with a password that someone else sees",
    description="Use `/centre/staff` or `/admin/tenants/{id}/staff` instead.",
    deprecated=True,
)
async def onboard_admin(
    payload: AdminOnboardRequest,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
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

    tenant = await uow.centres(Scope.all_centres()).get(payload.tenant_id)
    if not tenant or not tenant.is_active:
        raise HTTPException(status_code=404, detail="Tenant not found or inactive.")

    temp_password = secrets.token_urlsafe(12)
    try:
        user = await uow.accounts(Scope.centre(payload.tenant_id)).create(
            tenant_id=payload.tenant_id,
            email=payload.email,
            hashed_password=hash_password(temp_password),
            full_name=payload.full_name,
            phone=payload.phone,
            role=UserRole.ADMIN,
            is_active=True,
        )
    except NotUnique:
        raise HTTPException(status_code=409, detail="Email already registered.")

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
    uow: Annotated[UnitOfWork, Depends(get_uow)],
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
    if payload.email and await _accounts(uow).find_by_email(payload.email.lower()):
        raise HTTPException(
            status_code=409,
            detail="A member with this email address is already registered.",
        )

    # Pre-check for duplicate phone (User.phone and Profile.mobile, both format variants)
    if payload.phone and await _accounts(uow).is_phone_in_use(
        _phone_variants(payload.phone)
    ):
        raise HTTPException(
            status_code=409,
            detail="A member with this mobile number is already registered.",
        )

    temp_password = secrets.token_urlsafe(12)  # 16-char URL-safe string
    try:
        user = await uow.accounts(Scope.centre(current_user.tenant_id)).create_member(
            tenant_id=current_user.tenant_id,
            email=payload.email,
            hashed_password=hash_password(temp_password),
            full_name=payload.full_name,
            phone=payload.phone,
            role=UserRole.MEMBER,
            is_active=True,
            # With the gender and mobile set by the admin, so the member sees
            # them locked on first login.
            profile={
                "gender": payload.gender,
                "mobile": payload.phone,
                "status": ProfileStatus.ACTIVE,
                "join_step": payload.join_step,
            },
        )
    except NotUnique:
        raise HTTPException(
            status_code=409, detail="Email or phone already registered."
        )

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
    profiles = uow.profiles(Scope.centre(current_user.tenant_id))
    return MemberOnboardResponse(
        user=UserRead.model_validate(user),
        temp_password=temp_password,
        profile_id=(await profiles.ids_by_account([user.id]))[user.id],
    )


@users_router.post(
    "/onboard/bulk/check",
    response_model=BulkCheckResponse,
    summary="Admin: check a CSV of members before it is uploaded",
)
async def check_members_bulk(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
    file: UploadFile = File(..., description="The file for `/users/onboard/bulk`"),
) -> BulkCheckResponse:
    """Say what the upload would do with each row. Nobody is added."""
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=400, detail="Super admins must specify a tenant."
        )
    members = read_member_file(await file.read())
    sound = [m for m in members if m.problem is None]
    in_use = await _accounts(uow).contacts_in_use(
        [m.email for m in sound if m.email],
        [form for m in sound if m.phone for form in _phone_variants(m.phone)],
    )

    rows = []
    for member in members:
        contacts = {member.email, *_phone_variants(member.phone or "")}
        state = "fix" if member.problem else "known" if contacts & in_use else "ready"
        rows.append(BulkCheckRow(status=state, **asdict(member)))
    counts = Counter(row.status for row in rows)
    return BulkCheckResponse(
        ready=counts["ready"], known=counts["known"], fix=counts["fix"], rows=rows
    )


@users_router.post(
    "/onboard/bulk",
    response_model=BulkOnboardResponse,
    summary="Admin: bulk onboard members via CSV upload",
)
async def onboard_members_bulk(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
    file: UploadFile = File(
        ..., description="CSV file with columns: full_name, phone, email, gender"
    ),
) -> BulkOnboardResponse:
    """
    Upload a CSV file to onboard multiple members at once.

    Needs the full name, and an email or phone, or both. The gender is optional.

    Each row is processed individually using savepoints so that one duplicate
    email does not abort the entire batch. A per-row status report is returned:
        created  – user account created successfully (invite email queued)
        skipped  – email or phone already exists in the system
        error    – row has something to correct, see `/onboard/bulk/check`
    """
    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=400, detail="Super admins must specify a tenant."
        )

    listed = read_member_file(await file.read())

    # The savepoints below make current_user unreadable after a refused row.
    centre_id = current_user.tenant_id
    everyone = _accounts(uow)
    members = uow.accounts(Scope.centre(centre_id))
    rows: list[BulkOnboardRow] = []
    invites: list[tuple[str, str, str]] = []
    created = skipped = errors = 0

    for row_num, member in enumerate(listed, start=1):
        email, phone = member.email, member.phone
        shown = email or "—"
        if member.problem:
            errors += 1
            rows.append(
                BulkOnboardRow(
                    row=row_num,
                    email=shown,
                    status="error",
                    detail=_PROBLEMS[member.problem],
                )
            )
            continue

        # Pre-check email duplicate (explicit — faster than relying on IntegrityError)
        if email and await everyone.find_by_email(email):
            skipped += 1
            rows.append(
                BulkOnboardRow(
                    row=row_num,
                    email=shown,
                    status="skipped",
                    detail="Email already registered",
                )
            )
            continue

        # Pre-check phone duplicate, also on profiles
        if phone and await everyone.is_phone_in_use(_phone_variants(phone)):
            skipped += 1
            rows.append(
                BulkOnboardRow(
                    row=row_num,
                    email=shown,
                    status="skipped",
                    detail="Mobile number already registered",
                )
            )
            continue

        temp_password = secrets.token_urlsafe(12)
        # Use a savepoint so one refused row doesn't abort the whole batch
        try:
            async with uow.savepoint():
                await members.create_member(
                    tenant_id=centre_id,
                    email=email,
                    hashed_password=hash_password(temp_password),
                    full_name=member.full_name,
                    phone=phone,
                    role=UserRole.MEMBER,
                    is_active=True,
                    # The family goes on with the profile steps
                    profile={
                        "gender": Gender(member.gender) if member.gender else None,
                        "mobile": phone,
                        "status": ProfileStatus.ACTIVE,
                        "join_step": 0,
                    },
                )
        except NotUnique:
            skipped += 1
            rows.append(
                BulkOnboardRow(
                    row=row_num,
                    email=shown,
                    status="skipped",
                    detail="Email or mobile number already registered",
                )
            )
        except NotStorable as exc:
            errors += 1
            rows.append(
                BulkOnboardRow(
                    row=row_num, email=shown, status="error", detail=str(exc)
                )
            )
        else:
            created += 1
            rows.append(BulkOnboardRow(row=row_num, email=shown, status="created"))
            if email:
                invites.append((email, temp_password, member.full_name))

    # Sent last, so nobody is invited if a later row makes the whole file fail
    for invite in invites:
        try:
            from app.services.email import EmailService

            await EmailService.send_member_invite(*invite)
        except Exception:
            pass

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
    uow: Annotated[UnitOfWork, Depends(get_uow)],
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

    members, total = await uow.accounts(
        Scope.centre(current_user.tenant_id)
    ).list_members(is_active=is_active, page=page, page_size=page_size)
    items = [UserRead.model_validate(member) for member in members]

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
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserRead:
    if payload.avatar_key and payload.avatar_key != current_user.avatar_key:
        await assert_can_register_file(
            uow, current_user, payload.avatar_key, "avatar", current_user.tenant_id
        )
    changes = payload.model_dump(exclude_none=True)
    # Lock phone if it was set during admin onboarding
    if current_user.phone is not None:
        changes.pop("phone", None)
    try:
        updated = await _accounts(uow).update(current_user, **changes)
    except NotUnique:
        raise HTTPException(status_code=409, detail="Phone already registered.")
    return UserRead.model_validate(updated)


@users_router.post(
    "/me/devices",
    response_model=DeviceRead,
    summary="Receive push notifications on this device",
)
async def register_my_device(
    payload: DeviceRegister,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> DeviceRead:
    device = await uow.devices(Scope.all_centres()).register(
        current_user.id, **payload.model_dump(), last_seen_at=datetime.now(tz=UTC)
    )
    return DeviceRead.model_validate(device)


@users_router.post(
    "/me/deletion",
    response_model=AccountDeletionResponse,
    summary="Delete my account (members only)",
)
async def delete_my_account(
    payload: AccountDeletionRequest,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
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
        profile = await uow.profiles(Scope.all_centres()).find_by_account(
            current_user.id
        )
        own_numbers = {current_user.phone, profile and profile.mobile} - {None}
        if not own_numbers & set(_phone_variants(phone)):
            raise HTTPException(
                status_code=400, detail="This is not your phone number."
            )

    return AccountDeletionResponse(
        erase_after=await request_deletion(uow, current_user)
    )
