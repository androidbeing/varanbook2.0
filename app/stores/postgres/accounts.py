"""stores/postgres/accounts.py – Accounts in SQL. See AccountStore."""

import uuid
from collections.abc import Collection
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import ColumnElement, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.password_reset import PasswordResetToken
from app.models.profile import Profile
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole
from app.stores.base import Scope
from app.stores.postgres.common import flush_unique
from app.stores.postgres.profiles import PostgresProfileStore


def _by_any_phone(numbers: Collection[str]) -> tuple[ColumnElement[bool], ...]:
    """Ways to match an account to a number, best first."""
    on_profile = select(Profile.user_id).where(Profile.mobile.in_(numbers))
    return User.phone.in_(numbers), User.id.in_(on_profile)


class PostgresAccountStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._scope = scope

    async def get(self, account_id: uuid.UUID) -> User | None:
        account = await self._session.get(User, account_id)
        if account is None or not self._scope.allows(account.tenant_id):
            return None
        return account

    async def find_by_email(self, email: str) -> User | None:
        self._scope.require_all_centres()
        return await self._session.scalar(select(User).where(User.email == email))

    async def find_by_phone(self, phone: str) -> User | None:
        self._scope.require_all_centres()
        return await self._session.scalar(select(User).where(User.phone == phone))

    async def find_active_by_any_phone(self, numbers: Collection[str]) -> User | None:
        self._scope.require_all_centres()
        for match in _by_any_phone(numbers):
            account = await self._session.scalar(
                select(User)
                .where(match, User.is_active.is_(True))
                .order_by(User.created_at)
                .limit(1)
            )
            if account:
                return account
        return None

    async def is_phone_in_use(self, numbers: Collection[str]) -> bool:
        self._scope.require_all_centres()
        for match in _by_any_phone(numbers):
            if await self._session.scalar(select(User.id).where(match).limit(1)):
                return True
        return False

    async def contacts_in_use(
        self, emails: Collection[str], numbers: Collection[str]
    ) -> set[str]:
        self._scope.require_all_centres()
        found: set[str] = set()
        for column, wanted in (
            (User.email, emails),
            (User.phone, numbers),
            (Profile.mobile, numbers),
        ):
            found.update(
                await self._session.scalars(select(column).where(column.in_(wanted)))
            )
        return found

    async def list_members(
        self, *, is_active: bool | None, page: int, page_size: int
    ) -> tuple[list[User], int]:
        query = select(User).where(
            User.role == UserRole.MEMBER, User.deletion_requested_at.is_(None)
        )
        if not self._scope.everything:
            query = query.where(User.tenant_id == self._scope.centre_id)
        if is_active is not None:
            query = query.where(User.is_active == is_active)
        total = await self._session.execute(
            select(func.count()).select_from(query.subquery())
        )
        members = await self._session.execute(
            query.order_by(User.full_name, User.created_at)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(members.scalars()), total.scalar_one()

    async def get_names(
        self, account_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, str]:
        query = select(User.id, User.full_name).where(User.id.in_(account_ids))
        if not self._scope.everything:
            query = query.where(User.tenant_id == self._scope.centre_id)
        rows = await self._session.execute(query)
        return {account_id: name for account_id, name in rows}

    async def list_active(
        self, centre_id: uuid.UUID | None, *, role: UserRole | None = None
    ) -> list[User]:
        if not self._scope.allows(centre_id):
            return []
        accounts = select(User).where(
            User.tenant_id == centre_id, User.is_active.is_(True)
        )
        if role:
            accounts = accounts.where(User.role == role)
        return list(await self._session.scalars(accounts))

    async def list_staff(self, centre_ids: Collection[uuid.UUID]) -> list[User]:
        allowed = [i for i in centre_ids if self._scope.allows(i)]
        return list(
            await self._session.scalars(
                select(User)
                .where(User.tenant_id.in_(allowed), User.role == UserRole.ADMIN)
                .order_by(User.created_at, User.id)
            )
        )

    async def create(self, **fields: Any) -> User:
        self._scope.require(fields.get("tenant_id"))
        account = User(**fields)
        self._session.add(account)
        await flush_unique(self._session)
        await self._session.refresh(account)
        return account

    async def create_member(self, *, profile: dict[str, Any], **fields: Any) -> User:
        account = await self.create(**fields)
        await PostgresProfileStore(self._session, self._scope).create(
            account, **profile
        )
        return account

    async def update(self, account: User, **changes: Any) -> User:
        self._scope.require(account.tenant_id)
        for field, value in changes.items():
            setattr(account, field, value)
        await flush_unique(self._session)
        await self._session.refresh(account)
        return account

    async def delete(self, account: User) -> None:
        self._scope.require(account.tenant_id)
        await self._session.delete(account)
        await self._session.flush()

    async def is_avatar_of_another(self, key: str, account_id: uuid.UUID) -> bool:
        self._scope.require_all_centres()
        owner = await self._session.scalar(
            select(User.id).where(User.avatar_key == key, User.id != account_id)
        )
        return owner is not None

    # ── Sessions ──────────────────────────────────────────────────────────────
    async def add_session(self, **fields: Any) -> None:
        self._scope.require_all_centres()
        self._session.add(RefreshToken(**fields))
        await self._session.flush()

    async def find_session(self, token_hash: str) -> RefreshToken | None:
        self._scope.require_all_centres()
        return await self._session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )

    async def end_session(self, session: RefreshToken, **changes: Any) -> None:
        self._scope.require_all_centres()
        for field, value in {**changes, "is_revoked": True}.items():
            setattr(session, field, value)
        await self._session.flush()

    async def end_all_sessions(self, account_id: uuid.UUID) -> None:
        self._scope.require_all_centres()
        await self._session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == account_id)
            .values(is_revoked=True)
        )

    # ── Password resets ───────────────────────────────────────────────────────
    async def add_password_reset(self, **fields: Any) -> None:
        self._scope.require_all_centres()
        self._session.add(PasswordResetToken(**fields))
        await self._session.flush()

    async def find_unused_password_reset(
        self, token_hash: str
    ) -> PasswordResetToken | None:
        self._scope.require_all_centres()
        return await self._session.scalar(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == token_hash,
                PasswordResetToken.is_used.is_(False),
            )
        )

    async def use_password_reset(self, reset: PasswordResetToken) -> None:
        self._scope.require_all_centres()
        reset.is_used = True
        reset.used_at = datetime.now(tz=UTC)
        await self._session.flush()

    # ── Deletion ──────────────────────────────────────────────────────────────
    async def delete_sign_ins(self, account_id: uuid.UUID) -> None:
        self._scope.require_all_centres()
        for model in (RefreshToken, PasswordResetToken):
            await self._session.execute(
                delete(model).where(model.user_id == account_id)
            )

    async def list_awaiting_erasure(self, requested_before: datetime) -> list[User]:
        self._scope.require_all_centres()
        return list(
            await self._session.scalars(
                select(User).where(
                    User.deletion_requested_at < requested_before,
                    User.erased_at.is_(None),
                )
            )
        )
