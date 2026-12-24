"""services/devices.py – Which devices receive a member's notifications."""

import uuid
from collections.abc import Iterable

from app.models.user import User
from app.stores import Scope, UnitOfWork


async def push_targets(
    uow: UnitOfWork, users: Iterable[User]
) -> list[tuple[uuid.UUID, str]]:
    """(user_id, token) for every device of every active user, without repeats."""
    active = [u for u in users if u.is_active]
    targets = {u.fcm_token: u.id for u in active if u.fcm_token}
    devices = uow.devices(Scope.all_centres())
    for device in await devices.list_for([u.id for u in active]):
        targets[device.token] = device.user_id
    return [(user_id, token) for token, user_id in targets.items()]
