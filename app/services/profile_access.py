"""
services/profile_access.py – Who may see which profile, and which parts of it.

Every endpoint that returns a member's profile goes through here, so hidden
details never leave the server.
"""

import uuid
from collections.abc import Sequence

from fastapi import HTTPException
from sqlalchemy import ColumnElement, String, and_, cast, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import Profile
from app.models.safety import MemberBlock
from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.user import User, UserRole
from app.schemas.profile import ProfileRead

# Phone numbers are shared only when both families accept, whatever the flags say.
_PHONE_FIELDS = ("mobile", "whatsapp")

# City, state, religion, caste and mother tongue stay visible: they are the
# summary that browsing and filtering rely on.
_SECTION_FIELDS: dict[str, tuple[str, ...]] = {
    "personal_visible": (
        "date_of_birth",
        "height_cm",
        "weight_kg",
        "complexion",
        "blood_group",
        "marital_status",
        "disabilities",
        "sub_caste",
        "gotra",
    ),
    "photo_visible": ("photo_keys",),
    "birth_visible": (
        "time_of_birth",
        "birth_place",
        "rashi",
        "star",
        "dhosam",
        "manglik",
    ),
    "professional_visible": (
        "qualification",
        "profession",
        "working_at",
        "income_range",
    ),
    "family_visible": (
        "father_name",
        "father_occupation",
        "mother_name",
        "mother_occupation",
        "siblings_details",
    ),
    "contact_visible": ("native_place", "current_location"),
    "horoscope_visible": ("horoscope_key",),
}


def is_centre_staff_for(viewer: User, tenant_id: uuid.UUID) -> bool:
    if viewer.role == UserRole.SUPER_ADMIN:
        return True
    return viewer.role == UserRole.ADMIN and viewer.tenant_id == tenant_id


def full_read(profile: Profile) -> ProfileRead:
    """Unredacted profile. Requires profile.user to be loaded."""
    name = profile.user.full_name if profile.user else None
    return ProfileRead.model_validate(profile).model_copy(update={"full_name": name})


def _redacted_read(profile: Profile) -> ProfileRead:
    hidden = list(_PHONE_FIELDS)
    for flag, fields in _SECTION_FIELDS.items():
        if not getattr(profile, flag):
            hidden.extend(fields)
    return full_read(profile).model_copy(update=dict.fromkeys(hidden))


async def _accepted_among(
    db: AsyncSession, viewer: User, profile_ids: Sequence[uuid.UUID]
) -> set[uuid.UUID]:
    own_id = await db.scalar(select(Profile.id).where(Profile.user_id == viewer.id))
    if own_id is None or not profile_ids:
        return set()
    rows = await db.execute(
        select(Shortlist.from_profile_id, Shortlist.to_profile_id).where(
            Shortlist.status == ShortlistStatus.ACCEPTED,
            or_(
                and_(
                    Shortlist.from_profile_id == own_id,
                    Shortlist.to_profile_id.in_(profile_ids),
                ),
                and_(
                    Shortlist.to_profile_id == own_id,
                    Shortlist.from_profile_id.in_(profile_ids),
                ),
            ),
        )
    )
    return {other for pair in rows for other in pair if other != own_id}


async def is_accepted_connection(
    db: AsyncSession, viewer: User, profile: Profile
) -> bool:
    return bool(await _accepted_among(db, viewer, [profile.id]))


async def read_for_viewer(
    db: AsyncSession, viewer: User, profiles: Sequence[Profile]
) -> list[ProfileRead]:
    """Return each profile with the sections this viewer may not see removed."""
    accepted = await _accepted_among(db, viewer, [p.id for p in profiles])
    return [
        full_read(p)
        if p.id in accepted
        or p.user_id == viewer.id
        or is_centre_staff_for(viewer, p.tenant_id)
        else _redacted_read(p)
        for p in profiles
    ]


def reachable_by(viewer: User) -> ColumnElement[bool]:
    """SQL condition: the profile's account is live and neither side has blocked the other."""
    if viewer.role != UserRole.MEMBER:
        return Profile.user_id.in_(
            select(User.id).where(User.deletion_requested_at.is_(None))
        )
    return and_(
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


async def assert_reachable(db: AsyncSession, viewer: User, profile: Profile) -> None:
    """404 for deleted, deactivated or blocked members, without saying which."""
    if profile.user_id == viewer.id:
        return
    found = await db.scalar(
        select(Profile.id).where(Profile.id == profile.id, reachable_by(viewer))
    )
    if found is None:
        raise HTTPException(status_code=404, detail="Profile not found.")


def assert_can_edit(viewer: User, profile: Profile) -> None:
    """Members change only their own profile; staff change profiles in their centre."""
    if profile.user_id != viewer.id and not is_centre_staff_for(
        viewer, profile.tenant_id
    ):
        raise HTTPException(status_code=403, detail="Access denied.")


# ── Stored files ──────────────────────────────────────────────────────────────


async def profile_holding_file(db: AsyncSession, key: str) -> Profile | None:
    rows = await db.execute(
        select(Profile).where(
            or_(
                Profile.horoscope_key == key,
                cast(Profile.photo_keys, String).contains(key, autoescape=True),
            )
        )
    )
    for profile in rows.scalars():
        if key == profile.horoscope_key or key in (profile.photo_keys or []):
            return profile
    return None


async def assert_can_register_file(
    db: AsyncSession, viewer: User, key: str, purpose: str, tenant_id: uuid.UUID | None
) -> None:
    """Accept only a key we issued for this purpose and centre that nobody else holds."""
    if key.startswith(f"{purpose}/{tenant_id or viewer.id}/"):
        holder = await profile_holding_file(db, key)
        avatar_owner = await db.scalar(
            select(User.id).where(User.avatar_key == key, User.id != viewer.id)
        )
        if holder is None and avatar_owner is None:
            return
    raise HTTPException(status_code=400, detail="This file cannot be used here.")


async def can_view_file(db: AsyncSession, viewer: User, key: str) -> bool:
    if viewer.role == UserRole.SUPER_ADMIN or key == viewer.avatar_key:
        return True
    purpose, _, rest = key.partition("/")
    if viewer.tenant_id is None or rest.partition("/")[0] != str(viewer.tenant_id):
        return False
    if viewer.role == UserRole.ADMIN or purpose in ("tenant_logo", "upi_qr"):
        return True

    profile = await profile_holding_file(db, key)
    if profile is None:
        return False
    if profile.user_id == viewer.id:
        return True
    if (
        await db.scalar(
            select(Profile.id).where(Profile.id == profile.id, reachable_by(viewer))
        )
        is None
    ):
        return False
    flag = (
        profile.horoscope_visible
        if key == profile.horoscope_key
        else profile.photo_visible
    )
    return flag or await is_accepted_connection(db, viewer, profile)
