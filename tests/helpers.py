"""Shared builders for the member-safety tests."""

import uuid
from dataclasses import dataclass

from app.auth.jwt import create_access_token
from app.models.profile import Profile, ProfileStatus
from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.user import User, UserRole
from tests.conftest import make_user


@dataclass
class Member:
    user: User
    profile: Profile
    headers: dict


def headers_for(user: User) -> dict:
    token = create_access_token(user.id, user.tenant_id, user.role.value)
    return {"Authorization": f"Bearer {token}"}


async def make_member(
    db, tenant, gender: str = "male", user_fields=None, **profile_fields
) -> Member:
    user = await make_user(db, tenant, **(user_fields or {}))
    profile = Profile(
        id=uuid.uuid4(),
        user_id=user.id,
        tenant_id=tenant.id,
        gender=gender,
        status=ProfileStatus.ACTIVE,
        **profile_fields,
    )
    db.add(profile)
    await db.flush()
    await db.refresh(profile)
    return Member(user, profile, headers_for(user))


async def make_admin(db, tenant) -> dict:
    return headers_for(await make_user(db, tenant, role=UserRole.ADMIN))


async def connect(
    db, sender: Member, recipient: Member, status=ShortlistStatus.ACCEPTED
) -> Shortlist:
    entry = Shortlist(
        tenant_id=sender.user.tenant_id,
        from_profile_id=sender.profile.id,
        to_profile_id=recipient.profile.id,
        status=status,
    )
    db.add(entry)
    await db.flush()
    return entry


async def approve(db, profile_id: str) -> None:
    """What the centre does for a member who made their own profile."""
    profile = await db.get(Profile, uuid.UUID(profile_id))
    profile.status = ProfileStatus.ACTIVE
    await db.flush()
