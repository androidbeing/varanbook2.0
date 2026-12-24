"""
services/profile_access.py – Who may see which profile, and which parts of it.

Every endpoint that returns a member's profile goes through here, so hidden
details never leave the server.
"""

import uuid
from collections.abc import Sequence

from fastapi import HTTPException

from app.models.profile import Profile
from app.models.user import User, UserRole
from app.schemas.profile import ProfileRead
from app.stores import Scope, UnitOfWork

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
    uow: UnitOfWork, viewer: User, profile_ids: Sequence[uuid.UUID]
) -> set[uuid.UUID]:
    if not profile_ids:
        return set()
    everyone = Scope.all_centres()
    own = await uow.profiles(everyone).find_by_account(viewer.id)
    if own is None:
        return set()
    return await uow.interests(everyone).accepted_among(own.id, profile_ids)


async def is_accepted_connection(
    uow: UnitOfWork, viewer: User, profile: Profile
) -> bool:
    return bool(await _accepted_among(uow, viewer, [profile.id]))


async def read_for_viewer(
    uow: UnitOfWork, viewer: User, profiles: Sequence[Profile]
) -> list[ProfileRead]:
    """Return each profile with the sections this viewer may not see removed."""
    accepted = await _accepted_among(uow, viewer, [p.id for p in profiles])
    return [
        full_read(p)
        if p.id in accepted
        or p.user_id == viewer.id
        or is_centre_staff_for(viewer, p.tenant_id)
        else _redacted_read(p)
        for p in profiles
    ]


async def _is_reachable(uow: UnitOfWork, viewer: User, profile: Profile) -> bool:
    return await uow.profiles(Scope.all_centres()).is_reachable(profile, viewer)


async def assert_reachable(uow: UnitOfWork, viewer: User, profile: Profile) -> None:
    """404 for deleted, deactivated or blocked members, without saying which."""
    if profile.user_id != viewer.id and not await _is_reachable(uow, viewer, profile):
        raise HTTPException(status_code=404, detail="Profile not found.")


def assert_can_edit(viewer: User, profile: Profile) -> None:
    """Members change only their own profile; staff change profiles in their centre."""
    if profile.user_id != viewer.id and not is_centre_staff_for(
        viewer, profile.tenant_id
    ):
        raise HTTPException(status_code=403, detail="Access denied.")


# ── Stored files ──────────────────────────────────────────────────────────────


async def assert_can_register_file(
    uow: UnitOfWork,
    viewer: User,
    key: str,
    purpose: str,
    tenant_id: uuid.UUID | None,
) -> None:
    """Accept only a key we issued for this purpose and centre that nobody else holds."""
    if key.startswith(f"{purpose}/{tenant_id or viewer.id}/"):
        everyone = Scope.all_centres()
        if not (
            await uow.profiles(everyone).find_by_file(key)
            or await uow.accounts(everyone).is_avatar_of_another(key, viewer.id)
        ):
            return
    raise HTTPException(status_code=400, detail="This file cannot be used here.")


async def can_view_file(uow: UnitOfWork, viewer: User, key: str) -> bool:
    if viewer.role == UserRole.SUPER_ADMIN or key == viewer.avatar_key:
        return True
    purpose, _, rest = key.partition("/")
    if viewer.tenant_id is None or rest.partition("/")[0] != str(viewer.tenant_id):
        return False
    if viewer.role == UserRole.ADMIN or purpose in ("tenant_logo", "upi_qr"):
        return True

    profile = await uow.profiles(Scope.all_centres()).find_by_file(key)
    if profile is None:
        return False
    if profile.user_id == viewer.id:
        return True
    if not await _is_reachable(uow, viewer, profile):
        return False
    flag = (
        profile.horoscope_visible
        if key == profile.horoscope_key
        else profile.photo_visible
    )
    return flag or await is_accepted_connection(uow, viewer, profile)
