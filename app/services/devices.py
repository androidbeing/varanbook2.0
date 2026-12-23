"""services/devices.py – Which devices receive a member's notifications."""

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.safety import UserDevice
from app.models.user import User
from app.schemas.safety import DeviceRegister


async def register_device(
    db: AsyncSession, user: User, payload: DeviceRegister
) -> UserDevice:
    device = await db.scalar(
        select(UserDevice).where(UserDevice.token == payload.token)
    )
    if device is None:
        device = UserDevice(token=payload.token)
        db.add(device)
    device.user_id = user.id
    device.platform = payload.platform
    device.app_version = payload.app_version
    device.locale = payload.locale
    device.last_seen_at = datetime.now(tz=UTC)
    # The older single-token field may still point at this phone.
    await _clear_legacy_token(db, payload.token)
    await db.flush()
    return device


async def forget_device(db: AsyncSession, user_id: uuid.UUID, token: str) -> None:
    await db.execute(
        delete(UserDevice).where(
            UserDevice.token == token, UserDevice.user_id == user_id
        )
    )
    await db.execute(
        update(User)
        .where(User.id == user_id, User.fcm_token == token)
        .values(fcm_token=None)
    )


async def _clear_legacy_token(db: AsyncSession, token: str) -> None:
    await db.execute(update(User).where(User.fcm_token == token).values(fcm_token=None))


async def push_targets(
    db: AsyncSession, users: Iterable[User]
) -> list[tuple[uuid.UUID, str]]:
    """(user_id, token) for every device of every active user, without repeats."""
    active = [u for u in users if u.is_active]
    targets = {u.fcm_token: u.id for u in active if u.fcm_token}
    rows = await db.execute(
        select(UserDevice.token, UserDevice.user_id).where(
            UserDevice.user_id.in_([u.id for u in active])
        )
    )
    targets.update({token: user_id for token, user_id in rows})
    return [(user_id, token) for token, user_id in targets.items()]
