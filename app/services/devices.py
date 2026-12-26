"""services/devices.py – Which devices receive a person's alerts."""

import uuid
from collections.abc import Iterable
from typing import NamedTuple

from app.models.user import User
from app.stores import Scope, UnitOfWork


class Target(NamedTuple):
    user_id: uuid.UUID
    token: str
    locale: str | None = None


async def push_targets(uow: UnitOfWork, users: Iterable[User]) -> list[Target]:
    """Every device of every active user, without repeats."""
    active = [u for u in users if u.is_active]
    targets = {u.fcm_token: Target(u.id, u.fcm_token) for u in active if u.fcm_token}
    if active:
        devices = uow.devices(Scope.all_centres())
        for device in await devices.list_for([u.id for u in active]):
            targets[device.token] = Target(device.user_id, device.token, device.locale)
    return list(targets.values())


async def forget_devices(uow: UnitOfWork, gone: Iterable[tuple[uuid.UUID, str]]):
    """Forget devices that no longer have the app."""
    devices = uow.devices(Scope.all_centres())
    for user_id, token in gone:
        await devices.forget(user_id, token)
