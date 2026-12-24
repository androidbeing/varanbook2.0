"""
routers/profiles.py – Matrimonial profile CRUD endpoints.

All endpoints require an authenticated user. Members can only access
their own profile; Admins can access any profile within their tenant.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.dependencies import get_current_user, require_admin
from app.database import get_db
from app.models.profile import Profile, ProfileStatus
from app.models.shortlist import ShortlistStatus
from app.models.tenant import Tenant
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
    reachable_by,
    read_for_viewer,
)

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


def _apply_update(profile: Profile, payload: ProfileUpdate, editor: User) -> None:
    """Copy the submitted fields, except those the centre locked at onboarding."""
    locked: set[str] = set()
    if editor.role == UserRole.MEMBER:
        if profile.gender is not None:
            locked.add("gender")
        if editor.phone is not None:
            locked.add("mobile")
    for field, value in payload.model_dump(exclude_unset=True).items():
        if field not in _ORPHAN_FIELDS | locked and hasattr(profile, field):
            setattr(profile, field, value)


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
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    """
    Create a biodata profile.

    One profile per user (unique constraint on user_id).
    """
    # Check if profile already exists
    existing = await db.execute(
        select(Profile).where(Profile.user_id == current_user.id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=409, detail="Profile already exists for this user."
        )

    profile = Profile(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        status=ProfileStatus.ACTIVE,  # member self-service profiles are active immediately
        **{k: v for k, v in payload.model_dump().items() if k not in _ORPHAN_FIELDS},
    )
    db.add(profile)
    await db.flush()
    result_c = await db.execute(
        select(Profile)
        .where(Profile.id == profile.id)
        .options(selectinload(Profile.user))
    )
    return full_read(result_c.scalar_one())


@router.get(
    "/",
    response_model=dict,
    summary="Browse profiles in the current tenant",
)
async def list_profiles(
    db: Annotated[AsyncSession, Depends(get_db)],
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
    query = select(Profile).where(
        Profile.tenant_id == current_user.tenant_id, reachable_by(current_user)
    )

    # ── Caste-lock filtering (members only) ──────────────────────────────────
    caste_locked_empty = False  # True when member has no caste → 0 results
    if current_user.role == UserRole.MEMBER and current_user.tenant_id:
        tenant = await db.get(Tenant, current_user.tenant_id)
        if tenant and tenant.caste_locked:
            own_profile_caste_result = await db.execute(
                select(Profile.caste).where(Profile.user_id == current_user.id)
            )
            member_caste = own_profile_caste_result.scalar_one_or_none()
            if not member_caste:
                # Member has no caste set → return empty results
                caste_locked_empty = True
            else:
                query = query.where(Profile.caste == member_caste)

    # Members only see active profiles and not their own
    if current_user.role == UserRole.MEMBER:
        query = query.where(
            Profile.status == "active",
            Profile.user_id != current_user.id,
        )
        # Auto-filter to opposite gender based on member's own profile
        own_profile_result = await db.execute(
            select(Profile.gender).where(Profile.user_id == current_user.id)
        )
        own_gender = own_profile_result.scalar_one_or_none()
        if own_gender == "male":
            query = query.where(Profile.gender == "female")
        elif own_gender == "female":
            query = query.where(Profile.gender == "male")
        # If own gender unknown or 'other', no auto-filter; honour explicit param
        elif gender:
            query = query.where(Profile.gender == gender)
    else:
        if status:
            query = query.where(Profile.status == status)
        if gender:
            query = query.where(Profile.gender == gender)

    if dhosam:
        query = query.where(Profile.dhosam == dhosam)
    if city:
        query = query.where(Profile.city.ilike(f"%{city}%"))
    if search:
        query = query.join(User, Profile.user_id == User.id).where(
            User.full_name.ilike(f"%{search}%")
        )

    # Short-circuit: member has no caste in a caste-locked tenant
    if caste_locked_empty:
        return {
            "items": [],
            "total": 0,
            "page": page,
            "size": size,
            "pages": 1,
            "caste_locked": True,
            "caste_missing": True,
        }

    total_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_result.scalar_one()

    items_result = await db.execute(
        query.options(selectinload(Profile.user))
        .order_by(Profile.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
    )
    items = await read_for_viewer(db, current_user, items_result.scalars().all())

    pages = max(1, -(-total // size))  # ceiling division
    return {"items": items, "total": total, "page": page, "size": size, "pages": pages}


@router.get(
    "/me",
    response_model=ProfileRead,
    summary="Get current user's profile",
)
async def get_my_profile(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    result = await db.execute(
        select(Profile)
        .where(Profile.user_id == current_user.id)
        .options(selectinload(Profile.user))
    )
    profile = result.scalar_one_or_none()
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
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    """Members use this to update their own profile. No profile UUID needed."""
    result = await db.execute(select(Profile).where(Profile.user_id == current_user.id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(
            status_code=404, detail="Profile not found. Create one first."
        )

    _apply_update(profile, payload, current_user)

    # Promote draft profiles to active whenever the member saves any section
    if profile.status == ProfileStatus.DRAFT:
        profile.status = ProfileStatus.ACTIVE

    await db.flush()
    result2 = await db.execute(
        select(Profile)
        .where(Profile.id == profile.id)
        .options(selectinload(Profile.user))
    )
    return full_read(result2.scalar_one())


@router.get(
    "/{profile_id}",
    response_model=ProfileRead,
    summary="Get a profile by ID",
)
async def get_profile(
    profile_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    result = await db.execute(
        select(Profile)
        .where(Profile.id == profile_id)
        .options(selectinload(Profile.user))
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")

    await assert_reachable(db, current_user, profile)

    # An accepted connection bypasses the profile-status restriction (e.g. DRAFT
    # profiles created by an admin are still reachable by the connected member).
    is_accepted = (
        current_user.role == UserRole.MEMBER
        and profile.user_id != current_user.id
        and await is_accepted_connection(db, current_user, profile)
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
        and current_user.tenant_id
    ):
        tenant = await db.get(Tenant, current_user.tenant_id)
        if tenant and tenant.caste_locked:
            viewer_caste_result = await db.execute(
                select(Profile.caste).where(Profile.user_id == current_user.id)
            )
            viewer_caste = viewer_caste_result.scalar_one_or_none()
            if not viewer_caste or viewer_caste != profile.caste:
                raise HTTPException(
                    status_code=403,
                    detail="Access restricted. You can only view profiles of your own caste.",
                )

    [read] = await read_for_viewer(db, current_user, [profile])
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
    db: Annotated[AsyncSession, Depends(get_db)],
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
    profile = await db.get(Profile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    if profile.tenant_id != current_user.tenant_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    profile.status = payload.status
    await db.flush()
    result = await db.execute(
        select(Profile)
        .where(Profile.id == profile.id)
        .options(selectinload(Profile.user))
    )
    return full_read(result.scalar_one())


@router.patch(
    "/{profile_id}",
    response_model=ProfileRead,
    summary="Update a matrimonial profile",
)
async def update_profile(
    profile_id: uuid.UUID,
    payload: ProfileUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    profile = await db.get(Profile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    assert_can_edit(current_user, profile)
    _apply_update(profile, payload, current_user)

    await db.flush()
    result_u = await db.execute(
        select(Profile)
        .where(Profile.id == profile.id)
        .options(selectinload(Profile.user))
    )
    return full_read(result_u.scalar_one())


@router.delete(
    "/{profile_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a matrimonial profile",
)
async def delete_profile(
    profile_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
) -> None:
    """Only admins or super-admins can permanently delete a profile and its user account."""
    profile = await db.get(Profile, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    _assert_profile_access(profile, current_user)

    # Delete the User — Profile cascades via User.profile(cascade="all, delete-orphan")
    # and all child records (shortlists, file_records, etc.) cascade at DB level.
    user = await db.get(User, profile.user_id)
    if user:
        await db.delete(user)
    else:
        await db.delete(profile)
    await db.flush()
