"""
services/notification.py – Alerts on people's phones, sent through Firebase.

An alert names nobody, as others can read a locked screen. Its `type` tells the
app which screen to open. Alerts are extras: if one fails, the action that caused
it still counts.

They need FIREBASE_SERVICE_ACCOUNT_JSON. Without it nothing is read or sent.
"""

import asyncio
import uuid
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field

import structlog
from fastapi import BackgroundTasks

from app.config import get_settings
from app.models.notification import AlertKind
from app.models.user import User, UserRole
from app.services.devices import forget_devices, push_targets
from app.services.firebase import _get_app
from app.stores import Scope, UnitOfWork, open_uow

log = structlog.get_logger(__name__)

BATCH = 500  # the most that Firebase takes at once


@dataclass(frozen=True)
class Alert:
    kind: AlertKind  # what the person can switch off
    type: str
    english: str
    tamil: str


INTEREST_RECEIVED = Alert(
    AlertKind.INTEREST_RECEIVED,
    "interest_received",
    "You have a new interest",
    "உங்களுக்கு ஒரு புதிய விருப்பம் வந்துள்ளது",
)
INTEREST_ACCEPTED = Alert(
    AlertKind.INTEREST_ACCEPTED,
    "interest_accepted",
    "Your interest was accepted",
    "உங்கள் விருப்பம் ஏற்கப்பட்டது",
)
PLAN_ENDING = Alert(
    AlertKind.PLAN,
    "plan_ending",
    "Your plan ends soon",
    "உங்கள் திட்டம் விரைவில் முடிவடைகிறது",
)
PLAN_ENDED = Alert(
    AlertKind.PLAN,
    "plan_ended",
    "Your plan has ended",
    "உங்கள் திட்டம் முடிவடைந்தது",
)
PLAN_STARTED = Alert(
    AlertKind.PLAN,
    "plan_started",
    "Your plan has started",
    "உங்கள் திட்டம் தொடங்கியது",
)
PAYMENT_NOT_FOUND = Alert(
    AlertKind.PLAN,
    "payment_not_found",
    "Your centre could not find your payment",
    "உங்கள் மையத்தால் உங்கள் கட்டணத்தைக் கண்டறிய முடியவில்லை",
)
PROFILE_APPROVED = Alert(
    AlertKind.APPROVAL,
    "profile_approved",
    "Your centre approved your profile",
    "உங்கள் மையம் உங்கள் சுயவிவரத்தை ஏற்றுக்கொண்டது",
)
PROFILE_DECLINED = Alert(
    AlertKind.APPROVAL,
    "profile_declined",
    "Your centre did not approve your profile. Open the app to see why",
    "உங்கள் மையம் உங்கள் சுயவிவரத்தை ஏற்கவில்லை. காரணத்தை அறிய செயலியைத் திறக்கவும்",
)
MEMBER_WAITING = Alert(
    AlertKind.NEW_MEMBER,
    "member_waiting",
    "A new member is waiting for your approval",
    "ஒரு புதிய உறுப்பினர் உங்கள் ஒப்புதலுக்காகக் காத்திருக்கிறார்",
)
REPORT_RECEIVED = Alert(
    AlertKind.REPORT,
    "report_received",
    "A member sent a report",
    "ஒரு உறுப்பினர் புகார் அனுப்பியுள்ளார்",
)
PAYMENT_WAITING = Alert(
    AlertKind.PAYMENT,
    "payment_waiting",
    "A member sent a payment to check",
    "சரிபார்க்க ஒரு உறுப்பினர் கட்டண விவரம் அனுப்பியுள்ளார்",
)


@dataclass(frozen=True)
class Message:
    """What one device receives."""

    user_id: uuid.UUID
    token: str
    type: str
    title: str
    body: str | None = None
    data: dict[str, str] = field(default_factory=dict)


def is_set_up() -> bool:
    return bool(get_settings().FIREBASE_SERVICE_ACCOUNT_JSON.strip())


def _wanting(users: Collection[User], kind: AlertKind) -> list[User]:
    return [u for u in users if kind.value not in (u.muted_alerts or [])]


async def prepare(
    uow: UnitOfWork, alert: Alert, users: Collection[User]
) -> list[Message]:
    """One message for each device of the people who want this kind of alert."""
    return [
        Message(
            target.user_id,
            target.token,
            alert.type,
            alert.tamil if (target.locale or "").startswith("ta") else alert.english,
        )
        for target in await push_targets(uow, _wanting(users, alert.kind))
    ]


async def prepare_announcement(
    uow: UnitOfWork,
    users: Collection[User],
    title: str,
    body: str,
    data: dict | None = None,
) -> list[Message]:
    """The same for words that the centre wrote itself."""
    extra = {str(key): str(value) for key, value in (data or {}).items()}
    kind = AlertKind.ANNOUNCEMENT
    return [
        Message(target.user_id, target.token, kind.value, title, body, extra)
        for target in await push_targets(uow, _wanting(users, kind))
    ]


# ── Sending ───────────────────────────────────────────────────────────────────
def _send(batch: Sequence[Message]) -> list[Message]:
    """Give the messages to Firebase. Return those whose device is gone."""
    from firebase_admin import messaging

    app = _get_app()
    if app is None:
        raise RuntimeError("Firebase could not start. Check its service account.")
    answers = messaging.send_each(
        [
            messaging.Message(
                token=message.token,
                notification=messaging.Notification(message.title, message.body),
                data={**message.data, "type": message.type},
                android=messaging.AndroidConfig(priority="high"),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(messaging.Aps(sound="default"))
                ),
            )
            for message in batch
        ],
        app=app,
    ).responses
    gone, failed = [], []
    for message, answer in zip(batch, answers, strict=True):
        if isinstance(answer.exception, messaging.UnregisteredError):
            gone.append(message)
        elif answer.exception:
            failed.append(type(answer.exception).__name__)
    if failed:
        log.warning("alerts_failed", count=len(failed), reasons=sorted(set(failed)))
    return gone


async def deliver(messages: Sequence[Message]) -> None:
    """Send the messages, and forget the devices that are gone. Never fails."""
    for start in range(0, len(messages), BATCH):
        batch = messages[start : start + BATCH]
        try:
            gone = await asyncio.to_thread(_send, batch)
            if gone:
                async with open_uow() as uow:
                    await forget_devices(uow, [(m.user_id, m.token) for m in gone])
        except Exception:
            log.exception("alerts_not_sent", count=len(batch))


async def alert_people(
    background: BackgroundTasks,
    uow: UnitOfWork,
    alert: Alert,
    users: Collection[User],
) -> None:
    """Send an alert after the request has been answered."""
    if not is_set_up():
        return
    try:
        async with uow.savepoint():
            messages = await prepare(uow, alert, users)
    except Exception:
        log.exception("alert_not_prepared", type=alert.type)
        return
    if messages:
        background.add_task(deliver, messages)


async def alert_staff(
    background: BackgroundTasks, uow: UnitOfWork, alert: Alert, centre_id: uuid.UUID
) -> None:
    """Send an alert to everyone who works at the centre."""
    if not is_set_up():
        return
    try:
        async with uow.savepoint():
            staff = await uow.accounts(Scope.centre(centre_id)).list_active(
                centre_id, role=UserRole.ADMIN
            )
    except Exception:
        log.exception("alert_not_prepared", type=alert.type)
        return
    await alert_people(background, uow, alert, staff)
