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

from app.models.profile import Profile
from app.models.user import User
from app.stores import Scope, UnitOfWork, disconnect, open_uow

log = structlog.get_logger(__name__)

ERASE_AFTER = timedelta(days=30)


class FileStore(Protocol):
    def delete_object(self, object_key: str) -> None: ...


async def request_deletion(uow: UnitOfWork, user: User) -> datetime:
    """Hide and sign out the member now. Returns when their data will be erased."""
    everyone = Scope.all_centres()
    now = datetime.now(tz=UTC)
    # First, as this alone hides the member and refuses them.
    await uow.accounts(everyone).update(
        user, is_active=False, deletion_requested_at=now, fcm_token=None
    )
    await uow.accounts(everyone).delete_sign_ins(user.id)
    await uow.devices(everyone).forget_all(user.id)
    return now + ERASE_AFTER


async def erase_due_accounts(uow: UnitOfWork, files: FileStore) -> int:
    """
    Erase every account whose waiting period is over. Safe to run repeatedly.

    An account that fails is left as it was, so the next run tries it again.
    """
    everyone = Scope.all_centres()
    due = await uow.accounts(everyone).list_awaiting_erasure(
        datetime.now(tz=UTC) - ERASE_AFTER
    )
    erased = 0
    for user in due:
        user_id = str(user.id)
        try:
            async with uow.savepoint():
                profile = await uow.profiles(everyone).find_by_account(user.id)
                claims = await uow.payments(everyone).list_of(user.id)
                proofs = [claim.proof_key for claim in claims if claim.proof_key]
                for key in _file_keys(user, profile) + proofs:
                    files.delete_object(key)
                await _erase(uow, user, profile)
        except Exception as exc:
            log.warning("account_erase_postponed", user_id=user_id, error=str(exc))
        else:
            erased += 1
    if erased:
        log.info("accounts_erased", count=erased)
    return erased


def _file_keys(user: User, profile: Profile | None) -> list[str]:
    keys = [user.avatar_key]
    if profile:
        keys += [profile.horoscope_key, *(profile.photo_keys or [])]
    return [k for k in keys if k]


async def _erase(uow: UnitOfWork, user: User, profile: Profile | None) -> None:
    everyone = Scope.all_centres()
    accounts = uow.accounts(everyone)
    if profile:
        await uow.profiles(everyone).delete(profile)
    await uow.safety(everyone).remove_blocks_with(user.id)
    await uow.payments(everyone).remove_all_of(user.id)
    await uow.devices(everyone).forget_all(user.id)
    await accounts.delete_sign_ins(user.id)

    has_payments = await uow.plans(everyone).clear_notes(user.id)
    if not has_payments:
        await accounts.delete(user)
        return
    await accounts.update(
        user,
        full_name="Deleted member",
        email=None,
        phone=None,
        avatar_key=None,
        muted_alerts=None,
        phone_verified_at=None,
        email_verified_at=None,
        last_login_at=None,
        hashed_password=f"erased:{secrets.token_hex(16)}",
        erased_at=datetime.now(tz=UTC),
    )


async def erase_overdue() -> int:
    from app.services.s3 import S3Service

    async with open_uow() as uow:
        return await erase_due_accounts(uow, S3Service())


async def erase_job() -> int:
    """Entry point for schedulers that start a new event loop for each run."""
    try:
        return await erase_overdue()
    finally:
        # Each scheduled run has its own event loop, so connections must not
        # outlive it.
        await disconnect()
