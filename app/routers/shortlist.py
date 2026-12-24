"""
routers/shortlist.py – Express interest, accept / reject matches.

Endpoints:
  POST   /shortlists/                            – shortlist a profile (express interest)
  GET    /shortlists/sent                        – list shortlists sent by current user's profile
  GET    /shortlists/received                    – list shortlists received by current user's profile
  GET    /shortlists/shortlisted-profiles        – paginated Profile objects for shortlisted profiles
  PATCH  /shortlists/{id}                        – accept or reject
  DELETE /shortlists/{id}                        – withdraw (sender only)
  DELETE /shortlists/by-profile/{to_profile_id} – unshortlist by profile ID
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.auth.dependencies import require_admin, require_member
from app.models.profile import Profile
from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.user import User
from app.schemas.shortlist import (
    InterestList,
    InterestRead,
    ProfileSummary,
    ShortlistCreate,
    ShortlistList,
    ShortlistPairList,
    ShortlistPairRead,
    ShortlistRead,
    ShortlistStatusUpdate,
)
from app.services.profile_access import assert_reachable, read_for_viewer
from app.stores import NotUnique, Scope, UnitOfWork, get_uow
from app.stores.interfaces import InterestStore

router = APIRouter(prefix="/shortlists", tags=["Shortlist / Accept"])


async def _get_caller_profile(current_user: User, uow: UnitOfWork) -> Profile:
    """Resolve the Profile for the authenticated user."""
    profile = await uow.profiles(Scope.all_centres()).find_by_account(current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Create your profile first.")
    return profile


def _interests(caller: Profile, uow: UnitOfWork) -> InterestStore:
    return uow.interests(Scope.centre(caller.tenant_id))


async def _get_interest(
    shortlist_id: uuid.UUID, current_user: User, uow: UnitOfWork
) -> Shortlist:
    """Find an interest in the user's own centre."""
    entry = None
    if current_user.tenant_id:
        centre = Scope.centre(current_user.tenant_id)
        entry = await uow.interests(centre).get(shortlist_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Shortlist entry not found.")
    return entry


async def _assert_within_plan(
    current_user: User, caller: Profile, uow: UnitOfWork
) -> None:
    """Refuse more interests than the plan allows since it started."""
    centre = Scope.centre(caller.tenant_id)
    membership = await uow.plans(centre).find_active_membership(current_user)
    plan = membership.plan_template if membership else None
    if plan is None or plan.max_interests is None:
        return
    sent = await _interests(caller, uow).count_sent_since(
        caller.id, membership.starts_at
    )
    if sent >= plan.max_interests:
        raise HTTPException(
            status_code=429,
            detail=(
                f"You have reached the {plan.max_interests} interest request limit "
                f"for your {plan.name} plan. Upgrade to send more."
            ),
        )


@router.post(
    "/",
    response_model=ShortlistRead,
    status_code=status.HTTP_201_CREATED,
    summary="Express interest in a profile",
)
async def create_shortlist(
    body: ShortlistCreate,
    request: Request,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_member)],
) -> ShortlistRead:
    caller = await _get_caller_profile(current_user, uow)

    if caller.id == body.to_profile_id:
        raise HTTPException(status_code=400, detail="Cannot shortlist yourself.")

    # Verify target profile exists in this tenant
    target = await uow.profiles(Scope.centre(caller.tenant_id)).get(body.to_profile_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target profile not found.")
    await assert_reachable(uow, current_user, target)

    interests = _interests(caller, uow)
    already_sent = HTTPException(
        status_code=409, detail="Already shortlisted this profile."
    )
    if await interests.find(caller.id, target.id):
        raise already_sent
    await _assert_within_plan(current_user, caller, uow)
    try:
        entry = await interests.create(
            tenant_id=caller.tenant_id,
            from_profile_id=caller.id,
            to_profile_id=target.id,
            note=body.note,
            status=ShortlistStatus.SHORTLISTED,
        )
    except NotUnique:
        raise already_sent

    # Notify the recipient — fire-and-forget
    try:
        from app.services.email import EmailService

        if target.user.email:
            sender_name = current_user.full_name or "Someone"
            await EmailService.send_shortlist_notification(
                target.user.email, sender_name
            )
    except Exception:
        pass

    return ShortlistRead.model_validate(entry)


@router.get("/sent", response_model=ShortlistList, summary="Shortlists sent by me")
async def list_sent(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_member)],
    skip: int = 0,
    limit: int = 50,
) -> ShortlistList:
    caller = await _get_caller_profile(current_user, uow)
    items = await _interests(caller, uow).list_plain(
        sender_id=caller.id, offset=skip, limit=limit
    )
    return ShortlistList(
        items=[ShortlistRead.model_validate(i) for i in items], total=len(items)
    )


@router.get(
    "/received", response_model=ShortlistList, summary="Shortlists received by me"
)
async def list_received(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_member)],
    skip: int = 0,
    limit: int = 50,
) -> ShortlistList:
    caller = await _get_caller_profile(current_user, uow)
    items = await _interests(caller, uow).list_plain(
        recipient_id=caller.id, offset=skip, limit=limit
    )
    return ShortlistList(
        items=[ShortlistRead.model_validate(i) for i in items], total=len(items)
    )


@router.get(
    "/admin/pairs",
    response_model=ShortlistPairList,
    summary="[Admin] List all shortlist pairs in this tenant",
)
async def admin_list_pairs(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> ShortlistPairList:
    entries, total = [], 0
    if current_user.tenant_id:
        entries, total = await uow.interests(
            Scope.centre(current_user.tenant_id)
        ).page_pairs(status=status_filter, page=page, page_size=size)

    def _pair(entry: Shortlist) -> ShortlistPairRead:
        def _summary(p: Profile) -> ProfileSummary:
            fn = None
            try:
                fn = p.user.full_name if p.user else None
            except Exception:
                pass
            dob = p.date_of_birth.isoformat() if p.date_of_birth else None
            return ProfileSummary(
                id=p.id,
                full_name=fn,
                gender=p.gender,
                date_of_birth=dob,
                city=p.city,
                state=p.state,
            )

        return ShortlistPairRead(
            id=entry.id,
            from_profile=_summary(entry.from_profile),
            to_profile=_summary(entry.to_profile),
            status=entry.status,
            note=entry.note,
            created_at=entry.created_at,
            updated_at=entry.updated_at,
        )

    items = [_pair(e) for e in entries]
    pages = max(1, -(-total // size))
    return ShortlistPairList(
        items=items, total=total, page=page, size=size, pages=pages
    )


@router.get(
    "/shortlisted-profiles",
    response_model=dict,
    summary="Browse shortlisted profiles (paginated, same shape as GET /profiles/)",
)
async def list_shortlisted_profiles(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_member)],
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> dict:
    caller = await _get_caller_profile(current_user, uow)

    profiles, total = await _interests(caller, uow).page_recipients(
        current_user, caller.id, page=page, page_size=size
    )
    items = await read_for_viewer(uow, current_user, profiles)
    pages = max(1, -(-total // size))
    return {"items": items, "total": total, "page": page, "size": size, "pages": pages}


@router.delete(
    "/by-profile/{to_profile_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Unshortlist a profile by its ID (sender only)",
)
async def delete_shortlist_by_profile(
    to_profile_id: uuid.UUID,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_member)],
) -> None:
    caller = await _get_caller_profile(current_user, uow)
    interests = _interests(caller, uow)
    entry = await interests.find(caller.id, to_profile_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Shortlist entry not found.")
    await interests.delete(entry)


@router.get(
    "/sent-interests",
    response_model=InterestList,
    summary="Interests sent by me – with full profile of the recipient and current status",
)
async def list_sent_interests(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_member)],
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> InterestList:
    caller = await _get_caller_profile(current_user, uow)

    rows, total = await _interests(caller, uow).page_sent(
        current_user, caller.id, page=page, page_size=size
    )
    profiles = await read_for_viewer(uow, current_user, [r.to_profile for r in rows])
    items = [
        InterestRead(
            shortlist_id=r.id,
            status=r.status,
            note=r.note,
            created_at=r.created_at,
            profile=profile,
        )
        for r, profile in zip(rows, profiles)
    ]
    pages = max(1, -(-total // size))
    return InterestList(items=items, total=total, page=page, size=size, pages=pages)


@router.get(
    "/received-interests",
    response_model=InterestList,
    summary="Interests received by me – with full profile of the sender and current status",
)
async def list_received_interests(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_member)],
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> InterestList:
    caller = await _get_caller_profile(current_user, uow)

    rows, total = await _interests(caller, uow).page_received(
        current_user, caller.id, status=status_filter, page=page, page_size=size
    )
    profiles = await read_for_viewer(uow, current_user, [r.from_profile for r in rows])
    items = [
        InterestRead(
            shortlist_id=r.id,
            status=r.status,
            note=r.note,
            created_at=r.created_at,
            profile=profile,
        )
        for r, profile in zip(rows, profiles)
    ]
    pages = max(1, -(-total // size))
    return InterestList(items=items, total=total, page=page, size=size, pages=pages)


@router.patch(
    "/{shortlist_id}", response_model=ShortlistRead, summary="Accept or reject"
)
async def update_shortlist_status(
    shortlist_id: uuid.UUID,
    body: ShortlistStatusUpdate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_member)],
) -> ShortlistRead:
    entry = await _get_interest(shortlist_id, current_user, uow)
    caller = await _get_caller_profile(current_user, uow)

    # Only the recipient can accept / reject
    if entry.to_profile_id != caller.id:
        raise HTTPException(
            status_code=403, detail="Only the recipient can update status."
        )
    sender = await uow.profiles(Scope.centre(caller.tenant_id)).get(
        entry.from_profile_id
    )
    if not sender:
        raise HTTPException(status_code=404, detail="Profile not found.")
    await assert_reachable(uow, current_user, sender)

    if entry.status != ShortlistStatus.SHORTLISTED:
        raise HTTPException(
            status_code=409, detail="Already responded to this interest."
        )

    entry = await _interests(caller, uow).update(entry, status=body.status)

    # Notify the original sender when their interest is accepted — fire-and-forget
    if body.status == ShortlistStatus.ACCEPTED:
        try:
            from app.services.email import EmailService

            if sender.user.email:
                acceptor_name = current_user.full_name or "Someone"
                await EmailService.send_accept_notification(
                    sender.user.email, acceptor_name
                )
        except Exception:
            pass

    return ShortlistRead.model_validate(entry)


@router.delete("/{shortlist_id}", status_code=204, summary="Withdraw interest")
async def delete_shortlist(
    shortlist_id: uuid.UUID,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_member)],
) -> None:
    entry = await _get_interest(shortlist_id, current_user, uow)
    caller = await _get_caller_profile(current_user, uow)
    if entry.from_profile_id != caller.id:
        raise HTTPException(status_code=403, detail="Only the sender can withdraw.")

    await _interests(caller, uow).delete(entry)
