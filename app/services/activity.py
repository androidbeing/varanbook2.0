"""services/activity.py – Important actions, for the platform to look back at."""

import uuid
from typing import Any, Literal, get_args

from app.models.user import User
from app.stores import Scope, UnitOfWork

Action = Literal[
    "centre.created",
    "centre.changed",
    "centre.limits",
    "centre.turned_off",
    "centre.turned_on",
    "centre.payment_details",
    "centre.price",
    "staff.invited",
    "staff.joined",
    "staff.turned_off",
    "staff.turned_on",
    "plan.created",
    "plan.changed",
]
ACTIONS: tuple[str, ...] = get_args(Action)


async def note(
    uow: UnitOfWork, by: User, action: Action, centre_id: uuid.UUID | None, **about: Any
) -> None:
    """
    Keep who did what. The request log has the same table, but not these actions.

    Say nothing here about members: the platform may not know them.
    """
    await uow.activity(Scope.all_centres()).add(
        tenant_id=centre_id, user_id=by.id, action=action, payload=about
    )
