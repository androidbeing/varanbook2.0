"""
stores/interfaces.py – What the server may ask of its database.

Each database has its own version of these classes. To keep that possible:
  - operations are named after their purpose and never take free-form queries,
  - they return everything the caller needs, as nothing is loaded later,
  - reads outside the scope find nothing, and writes outside it raise OutsideScope.
"""

import uuid
from collections.abc import Collection
from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol

from app.models.password_reset import PasswordResetToken
from app.models.refresh_token import RefreshToken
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
    """
    People who sign in: members, centre staff and the platform admin.

    Also their sessions and password resets. These hold a hash of the secret,
    never the secret itself, and need all centres, as signing in comes before
    the centre is known.
    """

    async def get(self, account_id: uuid.UUID) -> User | None:
        """Return the account, active or not."""
        ...

    async def find_by_email(self, email: str) -> User | None:
        """Return the account, active or not. Needs all centres."""
        ...

    async def find_by_phone(self, phone: str) -> User | None:
        """
        Return the account that signs in with exactly this number, active or not.
        Needs all centres.
        """
        ...

    async def find_active_by_any_phone(self, numbers: Collection[str]) -> User | None:
        """
        Return the active account for any of the numbers. Needs all centres.

        The number an account signs in with wins over one typed as a contact
        number on somebody's profile. Then the oldest account wins.
        """
        ...

    async def is_phone_in_use(self, numbers: Collection[str]) -> bool:
        """Look at sign-in numbers and profiles. Needs all centres."""
        ...

    async def list_members(
        self, *, is_active: bool | None, page: int, page_size: int
    ) -> tuple[list[User], int]:
        """
        Return one page by name, counted from 1, and the total.

        Members who asked for deletion are left out.
        """
        ...

    async def list_active(self, centre_id: uuid.UUID | None) -> list[User]:
        """
        Return every active account of a centre.

        None means the platform's own accounts, which needs all centres.
        """
        ...

    async def create(self, **fields: Any) -> User:
        """Raises NotUnique if the email or phone is in use."""
        ...

    async def update(self, account: User, **changes: Any) -> User:
        """
        Save the changes and return the account as stored.

        Raises NotUnique if the email or phone is in use.
        """
        ...

    # ── Sessions ──────────────────────────────────────────────────────────────
    async def add_session(self, **fields: Any) -> None: ...

    async def find_session(self, token_hash: str) -> RefreshToken | None:
        """Return the session, ended or not."""
        ...

    async def end_session(self, session: RefreshToken, **changes: Any) -> None:
        """Mark it as ended, and save any other changes with that."""
        ...

    async def end_all_sessions(self, account_id: uuid.UUID) -> None: ...

    # ── Password resets ───────────────────────────────────────────────────────
    async def add_password_reset(self, **fields: Any) -> None: ...

    async def find_unused_password_reset(
        self, token_hash: str
    ) -> PasswordResetToken | None:
        """Return the reset, which may have expired."""
        ...

    async def use_password_reset(self, reset: PasswordResetToken) -> None: ...


class UnitOfWork(Protocol):
    """
    One request's or job's use of the database.

    Its changes are saved together when the work ends, or undone if it fails.
    """

    def centres(self, scope: Scope) -> CentreStore: ...

    def accounts(self, scope: Scope) -> AccountStore: ...

    def savepoint(self) -> AbstractAsyncContextManager[None]:
        """
        Undo only the changes made inside `async with`, if it fails.

        Records changed inside must be read again after a failure.
        """
        ...
