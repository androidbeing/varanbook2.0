"""
services/profile_access.py – Who may see which profile, and which parts of it.

Every endpoint that returns a member's profile goes through here, so hidden
details never leave the server.
"""

import uuid
from collections.abc import Collection, Sequence

from fastapi import HTTPException, status

from app.errors import Refusal
from app.models.profile import UNAPPROVED, Profile, ProfileStatus
from app.models.shortlist import ShortlistStatus
from app.models.user import User, UserRole
from app.schemas.profile import ProfileRead
from app.stores import Scope, UnitOfWork

# Phone numbers are shared only when both families accept, whatever the flags say.
_PHONE_FIELDS = ("mobile", "whatsapp")

# Between the person and their centre, whoever else they accept.
_PRIVATE_FIELDS = ("filled_for", "join_step", "photos_centre_only")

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
    return viewer.role == UserRole.ADMIN and viewer.tenant_id == tenant_id


def full_read(profile: Profile) -> ProfileRead:
    """Unredacted profile. Requires profile.user to be loaded."""
    name = profile.user.full_name if profile.user else None
    return ProfileRead.model_validate(profile).model_copy(update={"full_name": name})


def _accepted_read(profile: Profile) -> ProfileRead:
    """What families see of each other after both accept."""
    hidden = dict.fromkeys(_PRIVATE_FIELDS)
    if profile.photos_centre_only:
        hidden["photo_keys"] = None
    return full_read(profile).model_copy(update=hidden)


def _redacted_read(profile: Profile) -> ProfileRead:
    hidden = list(_PHONE_FIELDS)
    for flag, fields in _SECTION_FIELDS.items():
        if not getattr(profile, flag):
            hidden.extend(fields)
    return _accepted_read(profile).model_copy(update=dict.fromkeys(hidden))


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
    return read_as(viewer, profiles, accepted)


def read_as(
    viewer: User, profiles: Sequence[Profile], accepted: Collection[uuid.UUID]
) -> list[ProfileRead]:
    """Like read_for_viewer, for whoever knows already which are connections."""
    return [
        full_read(p)
        if p.user_id == viewer.id or is_centre_staff_for(viewer, p.tenant_id)
        else _accepted_read(p)
        if p.id in accepted
        else _redacted_read(p)
        for p in profiles
    ]


async def _is_reachable(uow: UnitOfWork, viewer: User, profile: Profile) -> bool:
    return await uow.profiles(Scope.all_centres()).is_reachable(profile, viewer)


async def _is_approved(uow: UnitOfWork, viewer: User) -> bool:
    if viewer.role != UserRole.MEMBER:
        return True
    own = await uow.profiles(Scope.all_centres()).find_by_account(viewer.id)
    # Whoever has no profile yet did not come through the centre's staff.
    return own is not None and own.status not in UNAPPROVED


async def assert_approved(uow: UnitOfWork, viewer: User) -> None:
    """Members look at others only after their centre has approved them."""
    if not await _is_approved(uow, viewer):
        raise Refusal(
            status.HTTP_403_FORBIDDEN,
            "not_approved",
            "Your centre has not approved your profile yet.",
        )


async def assert_reachable(uow: UnitOfWork, viewer: User, profile: Profile) -> None:
    """
    404 for deleted, deactivated, blocked or unapproved members, without saying
    which. 403 if the viewer is not approved.
    """
    if profile.user_id == viewer.id:
        return
    await assert_approved(uow, viewer)
    if not await _is_reachable(uow, viewer, profile):
        raise HTTPException(status_code=404, detail="Profile not found.")


async def is_caste_locked(uow: UnitOfWork, member: User) -> bool:
    if not member.tenant_id:
        return False
    centre = await uow.centres(Scope.centre(member.tenant_id)).get(member.tenant_id)
    return bool(centre and centre.caste_locked)


def assert_profile_access(profile: Profile, viewer: User) -> None:
    """
    Raises HTTP 403 if the user has no right to access this profile.

    Rules:
    - SUPER_ADMIN: none. The platform sees numbers, not people.
    - ADMIN: any profile within their tenant
    - MEMBER: their own profile OR any active profile within their tenant
    """
    if viewer.role == UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Access denied.")
    if viewer.role == UserRole.ADMIN:
        if profile.tenant_id != viewer.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied.")
        return
    # MEMBER: own profile always accessible; others must be active and in same tenant
    if profile.user_id == viewer.id:
        return
    if profile.tenant_id != viewer.tenant_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    if profile.status != ProfileStatus.ACTIVE:
        raise HTTPException(status_code=403, detail="Profile is not publicly visible.")


async def read_profile(
    uow: UnitOfWork, viewer: User, profile_id: uuid.UUID
) -> ProfileRead:
    """Return the parts that the viewer may see, or refuse as they may not."""
    everyone = uow.profiles(Scope.all_centres())
    profile = await everyone.get(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")

    await assert_reachable(uow, viewer, profile)

    # An accepted connection bypasses the profile-status restriction (e.g. DRAFT
    # profiles created by an admin are still reachable by the connected member).
    is_accepted = (
        viewer.role == UserRole.MEMBER
        and profile.user_id != viewer.id
        and await is_accepted_connection(uow, viewer, profile)
    )

    if is_accepted:
        # Accepted connections bypass the profile-status restriction, but
        # tenant isolation is still enforced.
        if profile.tenant_id != viewer.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied.")
    else:
        assert_profile_access(profile, viewer)

    # ── Caste-lock guard (members only; admins bypass) ───────────────────────
    if (
        viewer.role == UserRole.MEMBER
        and profile.user_id != viewer.id
        and await is_caste_locked(uow, viewer)
    ):
        own = await everyone.find_by_account(viewer.id)
        if not own or not own.caste or own.caste != profile.caste:
            raise HTTPException(
                status_code=403,
                detail="Access restricted. You can only view profiles of your own caste.",
            )

    [read] = await read_for_viewer(uow, viewer, [profile])
    connection_status = ShortlistStatus.ACCEPTED.value if is_accepted else None
    return read.model_copy(update={"connection_status": connection_status})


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
            or await uow.payments(everyone).is_proof(key)
        ):
            return
    raise HTTPException(status_code=400, detail="This file cannot be used here.")


async def can_view_file(uow: UnitOfWork, viewer: User, key: str) -> bool:
    purpose, _, rest = key.partition("/")
    if purpose == "payment_proof":
        return False  # Only with the payment itself: see routers/payments.py.
    if key == viewer.avatar_key:
        return True
    if viewer.role == UserRole.SUPER_ADMIN:
        return purpose in ("tenant_logo", "upi_qr")
    if viewer.tenant_id is None or rest.partition("/")[0] != str(viewer.tenant_id):
        return False
    if viewer.role == UserRole.ADMIN or purpose in ("tenant_logo", "upi_qr"):
        return True

    profile = await uow.profiles(Scope.all_centres()).find_by_file(key)
    if profile is None:
        return False
    if profile.user_id == viewer.id:
        return True
    if not await _is_approved(uow, viewer):
        return False
    if not await _is_reachable(uow, viewer, profile):
        return False
    if key != profile.horoscope_key and profile.photos_centre_only:
        return False
    flag = (
        profile.horoscope_visible
        if key == profile.horoscope_key
        else profile.photo_visible
    )
    return flag or await is_accepted_connection(uow, viewer, profile)
