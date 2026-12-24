"""
stores/interfaces.py – What the server may ask of its database.

Each database has its own version of these classes. To keep that possible:
  - operations are named after their purpose and never take free-form queries,
  - they return everything the caller needs, as nothing is loaded later,
  - reads outside the scope find nothing, and writes outside it raise OutsideScope.
"""

import uuid
from collections.abc import Collection
from typing import Any, Protocol

from app.models.tenant import Tenant
from app.models.user import User
from app.stores.base import Scope


class CentreStore(Protocol):
    """Centres (tenants), with their communities and settings."""

    async def get(self, centre_id: uuid.UUID) -> Tenant | None:
        """Return the centre, active or not."""
        ...

    async def find_active_by_slug(self, slug: str) -> Tenant | None:
        """Return the active centre with exactly this slug. Needs all centres."""
        ...

    async def list_page(
        self, *, is_active: bool | None, page: int, page_size: int
    ) -> tuple[list[Tenant], int]:
        """Return one page, counted from 1, and the total. Needs all centres."""
        ...

    async def count_active_members(
        self, centre_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, int]:
        """Return the counts by centre. Centres with no members are left out."""
        ...

    async def create(self, **fields: Any) -> Tenant:
        """Needs all centres. Raises NotUnique if the slug is in use."""
        ...

    async def update(self, centre: Tenant, **changes: Any) -> Tenant:
        """Save the changes and return the centre as stored."""
        ...


class AccountStore(Protocol):
    """People who sign in: members, centre staff and the platform admin."""

    async def create(self, **fields: Any) -> User:
        """Raises NotUnique if the email or phone is in use."""
        ...


class UnitOfWork(Protocol):
    """
    One request's or job's use of the database.

    Its changes are saved together when the work ends, or undone if it fails.
    """

    def centres(self, scope: Scope) -> CentreStore: ...

    def accounts(self, scope: Scope) -> AccountStore: ...
