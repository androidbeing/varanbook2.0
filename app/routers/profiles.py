"""
routers/profiles.py – Matrimonial profile CRUD endpoints.

All endpoints require an authenticated user. Members can only access
their own profile; Admins can access any profile within their tenant.
"""

import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Any

import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from app.auth.dependencies import get_current_user, require_admin
from app.errors import Refusal
from app.models.profile import JOIN_STEPS, UNAPPROVED, Gender, Profile, ProfileStatus
from app.models.shortlist import ShortlistStatus
from app.models.user import User, UserRole
from app.schemas.profile import (
    ProfileApprovalDecline,
    ProfileCreate,
    ProfileRead,
    ProfileStatusUpdate,
    ProfileUpdate,
    WaitingProfiles,
)
from app.services.email import EmailService
from app.services.notification import (
    MEMBER_WAITING,
    PROFILE_APPROVED,
    PROFILE_DECLINED,
    alert_people,
    alert_staff,
)
from app.services.profile_access import (
    assert_approved,
    assert_can_edit,
    assert_reachable,
    full_read,
    is_accepted_connection,
    read_for_viewer,
)
from app.stores import NotUnique, Scope, UnitOfWork, get_uow
from app.stores.interfaces import ProfileStore

log = structlog.get_logger(__name__)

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
        if profile.gender is not None and not _is_joining(profile):
            locked.add("gender")
        if editor.phone is not None:
            locked.add("mobile")
    # Only registering starts the steps, and they only go forward.
    if not _is_joining(profile) or (payload.join_step or 0) <= profile.join_step:
        locked.add("join_step")
    changes = payload.model_dump(exclude_unset=True, exclude=_ORPHAN_FIELDS | locked)
    # Apps that do not know photos_centre_only show photos with photo_visible.
    if changes.get("photo_visible"):
        changes.setdefault("photos_centre_only", False)
    return changes


def _is_joining(profile: Profile) -> bool:
    return profile.join_step is not None and profile.join_step < JOIN_STEPS


def _assert_basics(profile: Profile, changes: dict[str, Any]) -> None:
    """The centre is asked about adults whose gender is known, as browsing needs it."""
    born = changes.get("date_of_birth", profile.date_of_birth)
    today = date.today()
    if (
        not changes.get("gender", profile.gender)
        or not born
        or (
            today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        )
        < 18
    ):
        raise Refusal(
            422,
            "basics_missing",
            "Add the gender and the date of birth of someone aged 18 or more.",
        )


async def _save(
    background: BackgroundTasks,
    uow: UnitOfWork,
    profile: Profile,
    changes: dict[str, Any],
) -> ProfileRead:
    finished = changes.get("join_step") == JOIN_STEPS
    if finished:
        _assert_basics(profile, changes)
    saved = await _all_profiles(uow).update(profile, **changes)
    if finished and saved.status == ProfileStatus.PENDING:
        await alert_staff(background, uow, MEMBER_WAITING, saved.tenant_id)
    return full_read(saved)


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

    One profile per user (unique constraint on user_id). A member's profile waits
    for the centre's approval.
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
            status=(
                ProfileStatus.PENDING
                if current_user.role == UserRole.MEMBER
                else ProfileStatus.ACTIVE
            ),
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
        await assert_approved(uow, current_user)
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
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    """Members use this to update their own profile. No profile UUID needed."""
    profile = await _all_profiles(uow).find_by_account(current_user.id)
    if not profile:
        raise HTTPException(
            status_code=404, detail="Profile not found. Create one first."
        )

    changes = _changes(profile, payload, current_user)
    # A saved draft is ready for the centre to look at.
    if profile.status == ProfileStatus.DRAFT:
        changes["status"] = ProfileStatus.PENDING
    return await _save(background, uow, profile, changes)


# ── Approval by the centre ────────────────────────────────────────────────────
# Before /{profile_id}, which would take "waiting" for an id.


@router.get(
    "/waiting",
    response_model=WaitingProfiles,
    summary="People waiting for approval, oldest first",
)
async def list_waiting(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> WaitingProfiles:
    profiles, total = [], 0
    if current_user.tenant_id:
        centre = Scope.centre(current_user.tenant_id)
        profiles, total = await uow.profiles(centre).browse(
            current_user,
            page=page,
            page_size=size,
            status=ProfileStatus.PENDING,
            oldest_first=True,
        )
    return WaitingProfiles(
        items=[full_read(p) for p in profiles],
        total=total,
        page=page,
        size=size,
        pages=max(1, -(-total // size)),
    )


@router.post(
    "/me/request-approval",
    response_model=ProfileRead,
    summary="Ask the centre again after it declined",
)
async def request_approval(
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    profile = await _all_profiles(uow).find_by_account(current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    if profile.status == ProfileStatus.PENDING:
        return full_read(profile)  # asked twice
    if profile.decline_final:
        raise Refusal(
            409, "decline_final", "Please talk to your centre about its decision."
        )
    waiting = await _all_profiles(uow).update_if(
        profile,
        ProfileStatus.DECLINED,
        status=ProfileStatus.PENDING,
        reviewed_by_id=None,
        reviewed_at=None,
        decline_reason=None,
    )
    if not waiting:
        raise _already_decided()
    await alert_staff(background, uow, MEMBER_WAITING, waiting.tenant_id)
    return full_read(waiting)


def _already_decided() -> Refusal:
    return Refusal(
        409, "already_decided", "The centre has already decided about this person."
    )


async def _decide(
    background: BackgroundTasks,
    uow: UnitOfWork,
    profile_id: uuid.UUID,
    staff: User,
    decision: ProfileStatus,
    reason: str | None = None,
    final: bool = False,
) -> Profile:
    """Record the first decision about a waiting person of the own centre."""
    profile = await _get_profile(uow, profile_id)
    if profile.tenant_id != staff.tenant_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    decided = await _all_profiles(uow).update_if(
        profile,
        ProfileStatus.PENDING,
        status=decision,
        reviewed_by_id=staff.id,
        reviewed_at=datetime.now(UTC),
        decline_reason=reason,
        decline_final=final,
    )
    if not decided:
        raise _already_decided()
    alert = PROFILE_APPROVED if reason is None else PROFILE_DECLINED
    await alert_people(background, uow, alert, [decided.user])
    if email := decided.user.email:
        try:
            if reason is None:
                await EmailService.send_profile_approved(email)
            else:
                await EmailService.send_profile_declined(email, reason, final)
        except Exception:
            # The decision counts, and the person sees it when they sign in.
            log.exception("decision_email_failed", profile_id=str(profile_id))
    return decided


@router.post(
    "/{profile_id}/approve",
    response_model=ProfileRead,
    summary="Approve a waiting person",
)
async def approve_profile(
    profile_id: uuid.UUID,
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> ProfileRead:
    return full_read(
        await _decide(background, uow, profile_id, current_user, ProfileStatus.ACTIVE)
    )


@router.post(
    "/{profile_id}/decline",
    response_model=ProfileRead,
    summary="Decline a waiting person, with a reason that they will see",
)
async def decline_profile(
    profile_id: uuid.UUID,
    payload: ProfileApprovalDecline,
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> ProfileRead:
    return full_read(
        await _decide(
            background,
            uow,
            profile_id,
            current_user,
            ProfileStatus.DECLINED,
            payload.reason,
            payload.final,
        )
    )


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
    if profile.status in UNAPPROVED:
        raise Refusal(
            409, "not_approved", "Approve this person first, in the approval list."
        )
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
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileRead:
    profile = await _get_profile(uow, profile_id)
    assert_can_edit(current_user, profile)
    changes = _changes(profile, payload, current_user)
    return await _save(background, uow, profile, changes)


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
