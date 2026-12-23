"""
services/account_deletion.py – Member account deletion in two steps.

1. request_deletion: the member is signed out and hidden at once.
2. erase_due_accounts: after ERASE_AFTER, files and personal details are erased.
   Payment records stay, attached to an anonymous user, because the centre must
   keep them for tax purposes.
"""

import secrets
from datetime import UTC, datetime, timedelta
from typing import Protocol

import structlog
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.membership_plan import MemberSubscription
from app.models.password_reset import PasswordResetToken
from app.models.profile import Profile
from app.models.refresh_token import RefreshToken
from app.models.safety import MemberBlock, UserDevice
from app.models.shortlist import Shortlist
from app.models.user import User

log = structlog.get_logger(__name__)

ERASE_AFTER = timedelta(days=30)


class FileStore(Protocol):
    def delete_object(self, object_key: str) -> None: ...


async def request_deletion(db: AsyncSession, user: User) -> datetime:
    """Hide and sign out the member now. Returns when their data will be erased."""
    now = datetime.now(tz=UTC)
    user.is_active = False
    user.deletion_requested_at = now
    user.fcm_token = None
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id)
        .values(is_revoked=True)
    )
    await db.execute(delete(UserDevice).where(UserDevice.user_id == user.id))
    await db.execute(
        delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
    )
    await db.flush()
    return now + ERASE_AFTER


async def erase_due_accounts(db: AsyncSession, files: FileStore) -> int:
    """Erase every account whose waiting period is over. Safe to run repeatedly."""
    due = await db.execute(
        select(User).where(
            User.deletion_requested_at <= datetime.now(tz=UTC) - ERASE_AFTER,
            User.erased_at.is_(None),
        )
    )
    erased = 0
    for user in due.scalars().all():
        profile = await db.scalar(select(Profile).where(Profile.user_id == user.id))
        try:
            for key in _file_keys(user, profile):
                files.delete_object(key)
        except RuntimeError as exc:
            # Leave the account as it is, so the next run tries again.
            log.warning("account_erase_postponed", user_id=str(user.id), error=str(exc))
            continue
        await _erase(db, user, profile)
        erased += 1
    if erased:
        log.info("accounts_erased", count=erased)
    return erased


def _file_keys(user: User, profile: Profile | None) -> list[str]:
    keys = [user.avatar_key]
    if profile:
        keys += [profile.horoscope_key, *(profile.photo_keys or [])]
    return [k for k in keys if k]


async def _erase(db: AsyncSession, user: User, profile: Profile | None) -> None:
    if profile:
        await db.execute(
            delete(Shortlist).where(
                or_(
                    Shortlist.from_profile_id == profile.id,
                    Shortlist.to_profile_id == profile.id,
                )
            )
        )
        await db.delete(profile)
        await db.flush()
        db.expire(user, ["profile"])
    await db.execute(
        delete(MemberBlock).where(
            or_(
                MemberBlock.blocker_user_id == user.id,
                MemberBlock.blocked_user_id == user.id,
            )
        )
    )
    await db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))

    payments = await db.scalar(
        select(func.count())
        .select_from(MemberSubscription)
        .where(MemberSubscription.user_id == user.id)
    )
    if not payments:
        await db.delete(user)
    else:
        await db.execute(
            update(MemberSubscription)
            .where(MemberSubscription.user_id == user.id)
            .values(notes=None)
        )
        user.full_name = "Deleted member"
        user.email = user.phone = user.avatar_key = None
        user.phone_verified_at = user.email_verified_at = user.last_login_at = None
        user.hashed_password = f"erased:{secrets.token_hex(16)}"
        user.erased_at = datetime.now(tz=UTC)
    await db.flush()


async def erase_job() -> int:
    """Entry point for schedulers: opens its own database session."""
    from app.database import AsyncSessionLocal, engine
    from app.services.s3 import S3Service

    try:
        async with AsyncSessionLocal() as db:
            erased = await erase_due_accounts(db, S3Service())
            await db.commit()
            return erased
    finally:
        # Each scheduled run has its own event loop, so pooled connections
        # must not outlive it.
        await engine.dispose()
