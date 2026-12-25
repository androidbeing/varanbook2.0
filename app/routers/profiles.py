"""
routers/profiles.py – Matrimonial profile CRUD endpoints.

All endpoints require an authenticated user. Members can only access
their own profile; Admins can access any profile within their tenant.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.dependencies import get_current_user, require_admin
from app.models.profile import Gender, Profile, ProfileStatus
from app.models.shortlist import ShortlistStatus
from app.models.user import User, UserRole
from app.schemas.profile import (
    ProfileCreate,
    ProfileRead,
    ProfileStatusUpdate,
    ProfileUpdate,
)
from app.services.profile_access import (
    assert_can_edit,
    assert_reachable,
    full_read,
    is_accepted_connection,
    read_for_viewer,
)
from app.stores import NotUnique, Scope, UnitOfWork, get_uow
from app.stores.interfaces import ProfileStore

router = APIRouter(prefix="/profiles", tags=["Matrimonial Profiles"])


# Accepted by the schema for backward compatibility but not stored.
_ORPHAN_FIELDS = {
    "annual_income_inr",
    "siblings",
    "nakshatra",
    "occupation",
    "education",
    "about_me",
    "display_name",
}
_OPPOSITE = {Gender.MALE: Gender.FEMALE, Gender.FEMALE: Gender.MALE}


def _changes(profile: Profile, payload: ProfileUpdate, editor: User) -> dict[str, Any]:
    """The submitted fields, except those the centre locked at onboarding."""
    locked: set[str] = set()
    if editor.role == UserRole.MEMBER:
        if profile.gender is not None:
            locked.add("gender")
        if editor.phone is not None:
            locked.add("mobile")
    return payload.model_dump(exclude_unset=True, exclude=_ORPHAN_FIELDS | locked)


def _all_profiles(uow: UnitOfWork) -> ProfileStore:
    """For a person's own profile, and to tell 'not found' from 'not allowed'."""
    return uow.profiles(Scope.all_centres())


async def _get_profile(uow: UnitOfWork, profile_id: uuid.UUID) -> Profile:
    profile = await _all_profiles(uow).get(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return profile


async def _is_caste_locked(uow: UnitOfWork, member: User) -> bool:
    if not member.tenant_id:
        return False
    centre = await uow.centres(Scope.centre(member.tenant_id)).get(member.tenant_id)
    return bool(centre and centre.caste_locked)


def _assert_profile_access(profile: Profile, current_user: User) -> None:
    """
    Raises HTTP 403 if the user has no right to access this profile.

    Rules:
    - SUPER_ADMIN: full access
    - ADMIN: any profile within their tenant
    - MEMBER: their own profile OR any active profile within their tenant
    """
    if current_user.role == UserRole.SUPER_ADMIN:
        return
    if current_user.role == UserRole.ADMIN:
        if profile.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied.")
        return
    # MEMBER: own profile always accessible; others must be active and in same tenant
    if profile.user_id == current_user.id:
        return
    if profile.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    if profile.status != ProfileStatus.ACTIVE:
        raise HTTPException(status_code=403, detail="Profile is not publicly visible.")


@router.post(
    "/",
    response_model=ProfileRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create matrimonial profile for the current user",
)
async def create_profile(
    payload: ProfileCreate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    """
    Create a biodata profile.

    One profile per user (unique constraint on user_id).
    """
    already_exists = HTTPException(
        status_code=409, detail="Profile already exists for this user."
    )
    profiles = _all_profiles(uow)
    if await profiles.find_by_account(current_user.id):
        raise already_exists
    try:
        profile = await profiles.create(
            current_user,
            # member self-service profiles are active immediately
            status=ProfileStatus.ACTIVE,
            **payload.model_dump(exclude=_ORPHAN_FIELDS),
        )
    except NotUnique:
        raise already_exists
    return full_read(profile)


@router.get(
    "/",
    response_model=dict,
    summary="Browse profiles in the current tenant",
)
async def list_profiles(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
    gender: str | None = Query(None),
    city: str | None = Query(None),
    dhosam: str | None = Query(None),
    status: str | None = Query(None),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> dict:
    """
    Browse profiles within the current tenant.

    - MEMBER: sees only 'active' profiles (excluding their own), automatically
      filtered to the opposite gender.
    - ADMIN / SUPER_ADMIN: sees all profiles in their tenant.
    """
    caste: str | None = None
    if current_user.role == UserRole.MEMBER:
        own = await _all_profiles(uow).find_by_account(current_user.id)
        # ── Caste-lock filtering ─────────────────────────────────────────────
        if await _is_caste_locked(uow, current_user):
            caste = own.caste if own else None
            if not caste:
                return {
                    "items": [],
                    "total": 0,
                    "page": page,
                    "size": size,
                    "pages": 1,
                    "caste_locked": True,
                    "caste_missing": True,
                }
        # Members only see active profiles, of the opposite gender. If their own
        # gender is unknown or 'other', the gender they ask for is used.
        status = ProfileStatus.ACTIVE
        own_gender = own.gender if own else None
        gender = _OPPOSITE.get(own_gender, gender)

    profiles, total = [], 0
    if current_user.tenant_id:
        centre = Scope.centre(current_user.tenant_id)
        profiles, total = await uow.profiles(centre).browse(
            current_user,
            page=page,
            page_size=size,
            gender=gender,
            status=status,
            caste=caste,
            dhosam=dhosam,
            city=city,
            search=search,
        )
    items = await read_for_viewer(uow, current_user, profiles)

    pages = max(1, -(-total // size))  # ceiling division
    return {"items": items, "total": total, "page": page, "size": size, "pages": pages}


@router.get(
    "/me",
    response_model=ProfileRead,
    summary="Get current user's profile",
)
async def get_my_profile(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    profile = await _all_profiles(uow).find_by_account(current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return full_read(profile)


@router.patch(
    "/me",
    response_model=ProfileRead,
    summary="Update current user's own profile",
)
async def update_my_profile(
    payload: ProfileUpdate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    """Members use this to update their own profile. No profile UUID needed."""
    profiles = _all_profiles(uow)
    profile = await profiles.find_by_account(current_user.id)
    if not profile:
        raise HTTPException(
            status_code=404, detail="Profile not found. Create one first."
        )

    changes = _changes(profile, payload, current_user)
    # Promote draft profiles to active whenever the member saves any section
    if profile.status == ProfileStatus.DRAFT:
        changes["status"] = ProfileStatus.ACTIVE
    return full_read(await profiles.update(profile, **changes))


@router.get(
    "/{profile_id}",
    response_model=ProfileRead,
    summary="Get a profile by ID",
)
async def get_profile(
    profile_id: uuid.UUID,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    profile = await _get_profile(uow, profile_id)

    await assert_reachable(uow, current_user, profile)

    # An accepted connection bypasses the profile-status restriction (e.g. DRAFT
    # profiles created by an admin are still reachable by the connected member).
    is_accepted = (
        current_user.role == UserRole.MEMBER
        and profile.user_id != current_user.id
        and await is_accepted_connection(uow, current_user, profile)
    )

    if is_accepted:
        # Accepted connections bypass the profile-status restriction, but
        # tenant isolation is still enforced.
        if profile.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=403, detail="Access denied.")
    else:
        _assert_profile_access(profile, current_user)

    # ── Caste-lock guard (members only; admins bypass) ───────────────────────
    if (
        current_user.role == UserRole.MEMBER
        and profile.user_id != current_user.id
        and await _is_caste_locked(uow, current_user)
    ):
        own = await _all_profiles(uow).find_by_account(current_user.id)
        if not own or not own.caste or own.caste != profile.caste:
            raise HTTPException(
                status_code=403,
                detail="Access restricted. You can only view profiles of your own caste.",
            )

    [read] = await read_for_viewer(uow, current_user, [profile])
    connection_status = ShortlistStatus.ACCEPTED.value if is_accepted else None
    return read.model_copy(update={"connection_status": connection_status})


@router.patch(
    "/{profile_id}/status",
    response_model=ProfileRead,
    summary="Toggle profile active/suspended (admin only)",
)
async def update_profile_status(
    profile_id: uuid.UUID,
    payload: ProfileStatusUpdate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> ProfileRead:
    """Allow tenant admins to activate, suspend, or mark a member's profile as matched."""
    if payload.status not in (
        ProfileStatus.ACTIVE,
        ProfileStatus.SUSPENDED,
        ProfileStatus.MATCHED,
    ):
        raise HTTPException(
            status_code=400,
            detail="Only 'active', 'suspended', or 'matched' are allowed.",
        )
    profile = await _get_profile(uow, profile_id)
    if profile.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    updated = await _all_profiles(uow).update(profile, status=payload.status)
    return full_read(updated)


@router.patch(
    "/{profile_id}",
    response_model=ProfileRead,
    summary="Update a matrimonial profile",
)
async def update_profile(
    profile_id: uuid.UUID,
    payload: ProfileUpdate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    profile = await _get_profile(uow, profile_id)
    assert_can_edit(current_user, profile)
    changes = _changes(profile, payload, current_user)
    return full_read(await _all_profiles(uow).update(profile, **changes))


@router.delete(
    "/{profile_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a matrimonial profile",
)
async def delete_profile(
    profile_id: uuid.UUID,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> None:
    """Only admins or super-admins can permanently delete a profile and its user account."""
    profile = await _get_profile(uow, profile_id)
    _assert_profile_access(profile, current_user)

    await uow.accounts(Scope.centre(profile.tenant_id)).delete(profile.user)
