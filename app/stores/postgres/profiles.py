"""stores/postgres/profiles.py – Profiles in SQL. See ProfileStore."""

import uuid
from collections.abc import Collection
from datetime import datetime
from typing import Any

from sqlalchemy import (
    ColumnElement,
    String,
    and_,
    cast,
    delete,
    func,
    or_,
    select,
    update,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.partner_preference import PartnerPreference
from app.models.profile import UNAPPROVED, Gender, Profile, ProfileStatus
from app.models.safety import MemberBlock
from app.models.shortlist import Shortlist
from app.models.user import User, UserRole
from app.stores.base import Scope, first_name, phone_part
from app.stores.postgres.common import flush_unique


def reachable_by(viewer: User) -> ColumnElement[bool]:
    """The condition behind ProfileStore.is_reachable."""
    if viewer.role != UserRole.MEMBER:
        return Profile.user_id.in_(
            select(User.id).where(User.deletion_requested_at.is_(None))
        )
    return and_(
        Profile.status.not_in(UNAPPROVED),
        Profile.user_id.in_(select(User.id).where(User.is_active.is_(True))),
        Profile.user_id.not_in(
            select(MemberBlock.blocked_user_id).where(
                MemberBlock.blocker_user_id == viewer.id
            )
        ),
        Profile.user_id.not_in(
            select(MemberBlock.blocker_user_id).where(
                MemberBlock.blocked_user_id == viewer.id
            )
        ),
    )


class PostgresProfileStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._scope = scope

    async def _find(self, condition: ColumnElement[bool]) -> Profile | None:
        profile = await self._session.scalar(
            select(Profile).where(condition).options(joinedload(Profile.user))
        )
        if profile is None or not self._scope.allows(profile.tenant_id):
            return None
        return profile

    async def get(self, profile_id: uuid.UUID) -> Profile | None:
        return await self._find(Profile.id == profile_id)

    async def find_by_account(self, account_id: uuid.UUID) -> Profile | None:
        return await self._find(Profile.user_id == account_id)

    async def find_by_file(self, key: str) -> Profile | None:
        profiles = await self._session.scalars(
            select(Profile)
            .where(
                or_(
                    Profile.horoscope_key == key,
                    cast(Profile.photo_keys, String).contains(key, autoescape=True),
                )
            )
            .options(joinedload(Profile.user))
        )
        for profile in profiles:
            has_file = key == profile.horoscope_key or key in (profile.photo_keys or [])
            if has_file and self._scope.allows(profile.tenant_id):
                return profile
        return None

    async def browse(
        self,
        viewer: User,
        *,
        page: int,
        page_size: int,
        gender: str | None = None,
        status: str | None = None,
        caste: str | None = None,
        dhosam: str | None = None,
        city: str | None = None,
        search: str | None = None,
        oldest_first: bool = False,
        without_accounts: Collection[uuid.UUID] = (),
    ) -> tuple[list[Profile], int]:
        query = select(Profile).where(
            Profile.tenant_id == self._scope.one_centre(), reachable_by(viewer)
        )
        if viewer.role == UserRole.MEMBER:
            query = query.where(Profile.user_id != viewer.id)
        for column, wanted in (
            (Profile.gender, gender),
            (Profile.status, status),
            (Profile.caste, caste),
            (Profile.dhosam, dhosam),
        ):
            if wanted:
                query = query.where(column == wanted)
        if city:
            query = query.where(Profile.city.ilike(f"%{city}%"))
        if search:
            matches = User.full_name.ilike(f"%{search}%")
            digits = phone_part(search)
            if digits and viewer.role != UserRole.MEMBER:
                matches = or_(matches, Profile.mobile.contains(digits))
            query = query.join(User, Profile.user_id == User.id).where(matches)
        if without_accounts:
            query = query.where(Profile.user_id.not_in(without_accounts))
        total = await self._session.execute(
            select(func.count()).select_from(query.subquery())
        )
        created = Profile.created_at
        profiles = await self._session.scalars(
            query.options(joinedload(Profile.user))
            .order_by(created if oldest_first else created.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(profiles), total.scalar_one()

    async def list_open(
        self, viewer: User, *, gender: Gender | None, caste: str | None
    ) -> list[Profile]:
        query = select(Profile).where(
            Profile.tenant_id == self._scope.one_centre(),
            Profile.status == ProfileStatus.ACTIVE,
            Profile.user_id != viewer.id,
            reachable_by(viewer),
        )
        if gender:
            query = query.where(Profile.gender == gender)
        if caste:
            query = query.where(Profile.caste == caste)
        found = await self._session.scalars(
            query.options(joinedload(Profile.user)).order_by(Profile.created_at.desc())
        )
        return list(found)

    async def ids_by_account(
        self, account_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, uuid.UUID]:
        query = select(Profile.user_id, Profile.id).where(
            Profile.user_id.in_(account_ids)
        )
        if not self._scope.everything:
            query = query.where(Profile.tenant_id == self._scope.centre_id)
        return {
            account: profile for account, profile in await self._session.execute(query)
        }

    async def count_by_status(self) -> dict[ProfileStatus, int]:
        rows = await self._session.execute(
            select(Profile.status, func.count())
            .where(Profile.tenant_id == self._scope.one_centre())
            .group_by(Profile.status)
        )
        return {status: count for status, count in rows}

    async def count_since(self, moment: datetime) -> int:
        found = await self._session.scalar(
            select(func.count())
            .select_from(Profile)
            .where(
                Profile.tenant_id == self._scope.one_centre(),
                Profile.created_at >= moment,
            )
        )
        return found or 0

    async def find_alike(self, profile: Profile) -> list[Profile]:
        self._scope.require(profile.tenant_id)
        if not profile.date_of_birth:
            return []
        found = await self._session.scalars(
            select(Profile)
            .where(
                Profile.tenant_id == profile.tenant_id,
                Profile.date_of_birth == profile.date_of_birth,
                Profile.gender == profile.gender,
                Profile.id != profile.id,
            )
            .options(joinedload(Profile.user))
            .order_by(Profile.created_at)
        )
        name = first_name(profile.user.full_name)
        return [p for p in found if first_name(p.user.full_name) == name]

    async def is_reachable(self, profile: Profile, viewer: User) -> bool:
        if not self._scope.allows(profile.tenant_id):
            return False
        found = await self._session.scalar(
            select(Profile.id).where(Profile.id == profile.id, reachable_by(viewer))
        )
        return found is not None

    async def list_unapproved(self) -> set[uuid.UUID]:
        found = await self._session.scalars(
            select(Profile.user_id).where(
                Profile.tenant_id == self._scope.one_centre(),
                Profile.status.in_(UNAPPROVED),
            )
        )
        return set(found)

    async def create(self, account: User, **fields: Any) -> Profile:
        self._scope.require(account.tenant_id)
        profile = Profile(user_id=account.id, tenant_id=account.tenant_id, **fields)
        self._session.add(profile)
        await flush_unique(self._session)
        return await self._reload(profile)

    async def update(self, profile: Profile, **changes: Any) -> Profile:
        self._scope.require(profile.tenant_id)
        for field, value in changes.items():
            setattr(profile, field, value)
        await self._session.flush()
        return await self._reload(profile)

    async def update_if(
        self, profile: Profile, expected: ProfileStatus, **changes: Any
    ) -> Profile | None:
        self._scope.require(profile.tenant_id)
        # One statement, so of two servers only one finds the expected status.
        changed = await self._session.execute(
            update(Profile)
            .where(Profile.id == profile.id, Profile.status == expected)
            .values(**changes)
            .execution_options(synchronize_session=False)
        )
        return await self._reload(profile) if changed.rowcount else None

    async def _reload(self, profile: Profile) -> Profile:
        """Fetch what the database filled in, and the account."""
        return await self._session.scalar(
            select(Profile)
            .where(Profile.id == profile.id)
            .options(joinedload(Profile.user))
            .execution_options(populate_existing=True)
        )

    async def delete(self, profile: Profile) -> None:
        self._scope.require(profile.tenant_id)
        account = profile.user
        await self._session.execute(
            delete(Shortlist).where(
                or_(
                    Shortlist.from_profile_id == profile.id,
                    Shortlist.to_profile_id == profile.id,
                )
            )
        )
        await self._session.delete(profile)
        await self._session.flush()
        self._session.expire(account, ["profile"])

    # ── Partner preferences ───────────────────────────────────────────────────
    async def get_preference(self, profile: Profile) -> PartnerPreference | None:
        if not self._scope.allows(profile.tenant_id):
            return None
        return await self._session.scalar(
            select(PartnerPreference).where(PartnerPreference.profile_id == profile.id)
        )

    async def save_preference(
        self, profile: Profile, **fields: Any
    ) -> PartnerPreference:
        self._scope.require(profile.tenant_id)
        preference = await self.get_preference(profile)
        if preference is None:
            preference = PartnerPreference(
                profile_id=profile.id, tenant_id=profile.tenant_id
            )
            self._session.add(preference)
        for field, value in fields.items():
            setattr(preference, field, value)
        await self._session.flush()
        await self._session.refresh(preference)
        return preference
