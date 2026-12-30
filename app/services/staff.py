"""services/staff.py – Inviting a centre's staff, and turning their accounts off."""

import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
from fastapi import HTTPException
from jose import JWTError

from app.auth.jwt import create_invitation_token, decode_token
from app.errors import Refusal
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.schemas.staff import StaffInvite
from app.services.activity import note
from app.services.email import EmailService
from app.stores import NotUnique, Scope, UnitOfWork

logger = logging.getLogger(__name__)

INVITED_DAYS = 7


def _known() -> Refusal:
    return Refusal(409, "known", "Somebody has this phone number or email already.")


def invitation_for(account: User) -> str:
    """The token works until the first sign in, so it needs no record."""
    return create_invitation_token(account.id, account.tenant_id, INVITED_DAYS)


async def _send(account: User, centre: Tenant) -> str:
    token = invitation_for(account)
    if account.email:
        try:
            await EmailService.send_staff_invite(
                account.email, account.full_name, centre.name, token, INVITED_DAYS
            )
        except Exception as exc:  # whoever invites can still send the link
            logger.error("staff_invite_email_failed", extra={"error": str(exc)})
    return token


async def _assert_room(uow: UnitOfWork, centre: Tenant) -> None:
    staff = await uow.accounts(Scope.centre(centre.id)).list_staff([centre.id])
    if sum(one.is_active for one in staff) >= centre.max_admins:
        raise Refusal(
            409,
            "staff_limit",
            "The centre's package has no more staff accounts.",
            most=centre.max_admins,
        )


async def invite(
    uow: UnitOfWork, centre: Tenant, by: User, person: StaffInvite
) -> tuple[User, str]:
    """Return the new account and the token for its link."""
    await _assert_room(uow, centre)
    everyone = uow.accounts(Scope.all_centres())
    if person.email and await everyone.find_by_email(person.email):
        raise _known()
    if person.phone:
        # Older accounts were saved without the plus sign.
        for number in (person.phone, person.phone.lstrip("+")):
            if await everyone.find_by_phone(number):
                raise _known()
    # Nobody knows this password. The invitation replaces it.
    unknown = bcrypt.hashpw(secrets.token_urlsafe(32).encode(), bcrypt.gensalt(12))
    try:
        account = await uow.accounts(Scope.centre(centre.id)).create(
            tenant_id=centre.id,
            email=person.email,
            phone=person.phone,
            full_name=person.full_name.strip(),
            hashed_password=unknown.decode(),
            role=UserRole.ADMIN,
            is_active=True,
        )
    except NotUnique:
        raise _known()
    await note(uow, by, "staff.invited", centre.id, name=account.full_name)
    return account, await _send(account, centre)


async def _one_of(uow: UnitOfWork, centre: Tenant, account_id: uuid.UUID) -> User:
    account = await uow.accounts(Scope.centre(centre.id)).get(account_id)
    if account is None or account.role != UserRole.ADMIN:
        raise HTTPException(status_code=404, detail="Not found.")
    return account


async def invite_again(
    uow: UnitOfWork, centre: Tenant, account_id: uuid.UUID
) -> tuple[User, str]:
    account = await _one_of(uow, centre, account_id)
    if account.last_login_at or not account.is_active:
        raise Refusal(409, "not_invited", "This person is not waiting to join.")
    return account, await _send(account, centre)


async def turn(
    uow: UnitOfWork, centre: Tenant, by: User, account_id: uuid.UUID, on: bool
) -> User:
    account = await _one_of(uow, centre, account_id)
    if account.id == by.id:
        raise Refusal(409, "own_account", "You cannot turn off your own account.")
    if account.is_active == on:
        return account
    if on:
        await _assert_room(uow, centre)
    account = await uow.accounts(Scope.centre(centre.id)).update(account, is_active=on)
    if not on:
        await uow.accounts(Scope.all_centres()).end_all_sessions(account.id)
        await uow.devices(Scope.all_centres()).forget_all(account.id)
    action = "staff.turned_on" if on else "staff.turned_off"
    await note(uow, by, action, centre.id, name=account.full_name)
    return account


async def invited_account(uow: UnitOfWork, token: str) -> User:
    """Whose invitation this is, or a refusal if it is old or was used."""
    ended = Refusal(400, "invitation_ended", "This invitation has ended.")
    try:
        payload = decode_token(token)
    except JWTError:
        raise ended
    if payload.typ != "invitation":
        raise ended
    account = await uow.accounts(Scope.all_centres()).get(uuid.UUID(payload.sub))
    if account is None or not account.is_active or account.last_login_at:
        raise ended
    return account


# ── Signing in ────────────────────────────────────────────────────────────────


async def assert_centre_is_on(
    uow: UnitOfWork, user: User, status_code: int = 403
) -> None:
    """Nobody of a centre that the platform turned off can use Varanbook."""
    if user.tenant_id is None:
        return
    centre = await uow.centres(Scope.centre(user.tenant_id)).get(user.tenant_id)
    if centre is None or not centre.is_active:
        is_staff = user.role == UserRole.ADMIN
        raise Refusal(
            status_code,
            "centre_off",
            "Your centre does not use Varanbook at the moment.",
            is_staff=is_staff,
            reason=centre.turned_off_reason if centre and is_staff else None,
        )


async def note_visit(uow: UnitOfWork, user: User, **changes: object) -> None:
    """Keep when this person was last here. People stay signed in for months."""
    now = datetime.now(UTC)
    before = user.last_login_at
    if before and before.tzinfo is None:
        before = before.replace(tzinfo=UTC)
    if changes or before is None or now - before > timedelta(days=1):
        await uow.accounts(Scope.all_centres()).update(
            user, last_login_at=now, **changes
        )
    if before is None and user.role == UserRole.ADMIN:
        await note(uow, user, "staff.joined", user.tenant_id)
