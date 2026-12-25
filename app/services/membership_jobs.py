"""services/membership_jobs.py – Ending memberships in time, and warning members."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

import structlog

from app.models.membership_plan import MemberSubscription
from app.models.user import User
from app.services.email import EmailService
from app.stores import Scope, open_uow

log = structlog.get_logger(__name__)

WARNING_TIME = timedelta(days=3)


async def _send_to_each(
    members: list[tuple[MemberSubscription, User]],
    send: Callable[[MemberSubscription, User], Awaitable[None]],
) -> None:
    for membership, account in members:
        if not account.email:
            continue  # signs in by phone
        try:
            await send(membership, account)
        except Exception as exc:
            log.warning(
                "membership_email_failed", user_id=str(account.id), error=str(exc)
            )


async def end_overdue_memberships() -> None:
    """End memberships whose time is over, and tell their members."""
    async with open_uow() as uow:
        ended = await uow.plans(Scope.all_centres()).end_overdue(datetime.now(UTC))
    if ended:
        log.info("subscriptions_expired", count=len(ended))

    async def _send(membership: MemberSubscription, account: User) -> None:
        await EmailService.send_subscription_expired(
            to_email=account.email,
            full_name=account.full_name,
            plan_name=membership.plan_template.name,
        )

    await _send_to_each(ended, _send)


async def warn_of_ending_memberships() -> None:
    """Tell members once that their membership ends within three days."""
    now = datetime.now(UTC)
    async with open_uow() as uow:
        ending = await uow.plans(Scope.all_centres()).mark_ending_soon(
            now, now + WARNING_TIME
        )
    if ending:
        log.info("expiry_warnings_sent", count=len(ending))

    async def _send(membership: MemberSubscription, account: User) -> None:
        await EmailService.send_subscription_expiry_warning(
            to_email=account.email,
            full_name=account.full_name,
            plan_name=membership.plan_template.name,
            expires_on=membership.expires_at.strftime("%d %b %Y"),
        )

    await _send_to_each(ending, _send)


async def repeat(job: Callable[[], Awaitable[object]], every: timedelta) -> None:
    """Run the job after each pause, until cancelled."""
    while True:
        await asyncio.sleep(every.total_seconds())
        try:
            await job()
        except Exception as exc:
            log.warning("job_failed", job=job.__name__, error=str(exc))
