"""
stores/zoho/repair.py – Cleaning up after a server that stopped midway.

Data Store cannot save two rows together. The stores choose an order in which a
half-finished change does the least harm, and this finds what is left of it:

- A profile without an account, from a registration that stopped. It is removed.
- A profile whose copy of the name or state differs from its account's. It is
  corrected.
"""

import uuid
from datetime import UTC, datetime, timedelta

import structlog

from app.models.profile import Profile
from app.models.user import User
from app.stores.zoho.dependants import delete_with_dependants
from app.stores.zoho.profiles import copies_of
from app.stores.zoho.schema import decode
from app.stores.zoho.table import ZohoTable
from app.stores.zoho.unit_of_work import ZohoUnitOfWork

log = structlog.get_logger(__name__)

# Newer profiles may belong to a registration that is still running.
_SETTLED_AFTER = timedelta(hours=1)


async def repair_members(uow: ZohoUnitOfWork) -> tuple[int, int]:
    """Return how many profiles were removed and corrected."""
    client, undo = uow._client, uow._undo
    accounts = ZohoTable(client, User, undo)
    profiles = ZohoTable(client, Profile, undo)
    settled = datetime.now(UTC) - _SETTLED_AFTER

    shown = ["full_name", "is_active", "deletion_requested_at"]
    expected = {}
    for row in await accounts.scan(["id", *shown], {}):
        fields = {name: decode(User.__table__.c[name], row[name]) for name in shown}
        expected[row["id"]] = copies_of(User(**fields))
    copied = ["member_name", "account_state"]
    suspects = [
        row["id"]
        for row in await profiles.scan(["id", "user_id", *copied], {})
        if expected.get(row["user_id"]) != {name: row[name] for name in copied}
    ]
    removed = corrected = 0
    for profile_id in suspects:
        # The lists may have changed while they were read, so look again.
        profile = await profiles.find(id=uuid.UUID(profile_id))
        if profile is None or profile.created_at > settled:
            continue
        account = await accounts.find(id=profile.user_id)
        if account is None:
            await delete_with_dependants(client, undo, [profile])
            removed += 1
        elif copies_of(account) != profile._copies:
            await profiles.update(profile, {}, copies_of(account))
            corrected += 1
    if removed or corrected:
        log.info("members_repaired", removed=removed, corrected=corrected)
    return removed, corrected
