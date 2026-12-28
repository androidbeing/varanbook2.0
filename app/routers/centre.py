"""routers/centre.py – For a centre's staff: the day's work, and their members."""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.dependencies import require_admin
from app.models.membership_plan import MemberSubscription, SubscriptionStatus
from app.models.profile import Profile, ProfileStatus
from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.centre import (
    CentreSetup,
    LikelyDuplicate,
    MemberCounts,
    MemberInterest,
    MemberOverview,
    MemberPage,
    MemberPlan,
    MemberRow,
    PairMove,
    PairPage,
    PairPerson,
    PairPlace,
    PairRead,
    StaffNoteCreate,
    StaffNoteRead,
    TodayRead,
    WaitingItem,
    WaitingWork,
)
from app.services.clock import month_of
from app.stores import Scope, UnitOfWork, get_uow

router = APIRouter(prefix="/centre", tags=["Centre"])

LONGEST = 5
RECENT = 20


async def centre_staff(staff: Annotated[User, Depends(require_admin)]) -> User:
    if staff.tenant_id is None:
        raise HTTPException(status_code=403, detail="Only for a centre's staff.")
    return staff


Uow = Annotated[UnitOfWork, Depends(get_uow)]
Staff = Annotated[User, Depends(centre_staff)]


# ── Today ─────────────────────────────────────────────────────────────────────


async def _setup(uow: UnitOfWork, scope: Scope, centre: Tenant) -> CentreSetup:
    return CentreSetup(
        logo=bool(centre.logo_key),
        payment=bool(centre.upi_id or centre.upi_qr_key),
        communities=bool(centre.castes),
        prices=not centre.can_override_plan_prices
        or bool(await uow.plans(scope).list_prices()),
        joining=centre.self_registration_enabled,
    )


@router.get("/today", response_model=TodayRead, summary="What waits for the staff")
async def today(uow: Uow, staff: Staff) -> TodayRead:
    scope = Scope.centre(staff.tenant_id)
    now = datetime.now(UTC)
    month, next_month = month_of(now)
    profiles, safety = uow.profiles(scope), uow.safety(scope)

    people, approvals = await profiles.browse(
        staff,
        page=1,
        page_size=LONGEST,
        status=ProfileStatus.PENDING,
        oldest_first=True,
    )
    reports, unread = await safety.page_reports(
        page=1, page_size=LONGEST, status="open", oldest_first=True
    )
    claims, payments = await uow.payments(scope).page_waiting(page=1, page_size=LONGEST)
    names = await uow.accounts(scope).get_names(
        {r.reported_user_id for r in reports if r.reported_user_id}
        | {c.user_id for c in claims}
    )
    longest = [
        WaitingItem(kind="approval", id=p.id, name=p.user.full_name, since=p.created_at)
        for p in people
    ] + [
        WaitingItem(
            kind="report",
            id=r.id,
            name=names.get(r.reported_user_id),
            since=r.created_at,
        )
        for r in reports
    ]
    longest += [
        WaitingItem(
            kind="payment", id=c.id, name=names.get(c.user_id), since=c.created_at
        )
        for c in claims
    ]
    states = await profiles.count_by_status()
    centre = await uow.centres(scope).get(staff.tenant_id)
    return TodayRead(
        waiting=[
            WaitingWork(
                kind="approval",
                count=approvals,
                oldest_at=people[0].created_at if people else None,
            ),
            WaitingWork(
                kind="payment",
                count=payments,
                oldest_at=claims[0].created_at if claims else None,
            ),
            WaitingWork(
                kind="report",
                count=unread,
                oldest_at=reports[0].created_at if reports else None,
            ),
        ],
        plans_ending=await uow.plans(scope).count_ending(now, next_month),
        longest=sorted(longest, key=lambda item: item.since)[:LONGEST],
        members=MemberCounts(
            visible=states.get(ProfileStatus.ACTIVE, 0),
            hidden=states.get(ProfileStatus.SUSPENDED, 0)
            + states.get(ProfileStatus.DRAFT, 0),
            married=states.get(ProfileStatus.MATCHED, 0),
            new_this_month=await profiles.count_since(month),
        ),
        setup=await _setup(uow, scope, centre),
    )


# ── Members ───────────────────────────────────────────────────────────────────


def _plan(membership: MemberSubscription) -> MemberPlan:
    plan = membership.plan_template
    return MemberPlan(
        id=membership.id,
        name=plan.name if plan else "",
        months=plan.duration_months if plan else 0,
        price_paid_inr=membership.price_paid_inr,
        status=membership.status.value,
        starts_at=membership.starts_at,
        expires_at=membership.expires_at,
    )


@router.get("/members", response_model=MemberPage, summary="The centre's members")
async def list_members(
    uow: Uow,
    staff: Staff,
    status: ProfileStatus | None = Query(None),
    plan: Literal["none"] | None = Query(None, description="Without an active plan"),
    search: str | None = Query(None, max_length=100, description="Name or phone"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> MemberPage:
    scope = Scope.centre(staff.tenant_id)
    plans = uow.plans(scope)
    profiles, total = await uow.profiles(scope).browse(
        staff,
        page=page,
        page_size=size,
        status=status,
        search=search.strip() if search else None,
        without_accounts=await plans.list_members_with_plan() if plan else (),
    )
    latest = await plans.latest_memberships([p.user_id for p in profiles])
    return MemberPage(
        items=[
            MemberRow(
                profile_id=p.id,
                name=p.user.full_name,
                date_of_birth=p.date_of_birth,
                city=p.city,
                status=p.status,
                created_at=p.created_at,
                plan=_plan(latest[p.user_id]) if p.user_id in latest else None,
            )
            for p in profiles
        ],
        total=total,
        page=page,
        size=size,
        pages=max(1, -(-total // size)),
    )


async def _member(uow: UnitOfWork, scope: Scope, profile_id: uuid.UUID) -> Profile:
    profile = await uow.profiles(scope).get(profile_id)
    if profile is None or profile.user.deletion_requested_at:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return profile


def _interest(interest: Shortlist, other: Profile, sent: bool) -> MemberInterest:
    return MemberInterest(
        id=interest.id,
        profile_id=other.id,
        name=other.user.full_name,
        sent=sent,
        status=interest.status.value,
        created_at=interest.created_at,
    )


@router.get(
    "/members/{profile_id}",
    response_model=MemberOverview,
    summary="What staff see beside a member's profile",
)
async def member_overview(
    profile_id: uuid.UUID, uow: Uow, staff: Staff
) -> MemberOverview:
    scope = Scope.centre(staff.tenant_id)
    profile = await _member(uow, scope, profile_id)
    interests = uow.interests(scope)
    part = {"status": None, "page": 1, "page_size": RECENT}

    memberships, _ = await uow.plans(scope).page_memberships(
        page=1, page_size=RECENT, account_id=profile.user_id
    )
    sent, _ = await interests.page_sent(staff, profile.id, **part)
    received, _ = await interests.page_received(staff, profile.id, **part)
    seen = [_interest(i, i.to_profile, True) for i in sent] + [
        _interest(i, i.from_profile, False) for i in received
    ]
    active = next(
        (m for m in memberships if m.status == SubscriptionStatus.ACTIVE), None
    )
    allowed = active.plan_template.max_interests if active else None
    used = (
        await interests.count_sent_since(profile.id, active.starts_at)
        if active
        else None
    )
    return MemberOverview(
        phone_checked=profile.user.phone_verified_at is not None,
        plans=[_plan(m) for m in memberships],
        interests=sorted(seen, key=lambda i: i.created_at, reverse=True)[:RECENT],
        interests_used=used,
        interests_allowed=allowed,
        notes=[
            StaffNoteRead.model_validate(note)
            for note in await uow.staff_notes(scope).list_about(profile)
        ],
        duplicates=[
            LikelyDuplicate(
                profile_id=p.id, name=p.user.full_name, created_at=p.created_at
            )
            for p in await uow.profiles(scope).find_alike(profile)
        ],
    )


# ── Pairs of families ─────────────────────────────────────────────────────────


def _pair(interest: Shortlist, place: PairPlace) -> PairRead:
    def person(profile: Profile) -> PairPerson:
        return PairPerson(profile_id=profile.id, name=profile.user.full_name)

    return PairRead(
        id=interest.id,
        sender=person(interest.from_profile),
        recipient=person(interest.to_profile),
        place=place,
        note=interest.stage_note,
        created_at=interest.created_at,
        updated_at=interest.updated_at,
    )


def _stage(place: PairPlace) -> str | None:
    """What is stored for it. The first two places are told by the status."""
    return place.value if place in (PairPlace.MEETING, PairPlace.FIXED) else None


@router.get(
    "/interests", response_model=PairPage, summary="Pairs of families in one place"
)
async def list_pairs(
    uow: Uow,
    staff: Staff,
    place: PairPlace = Query(PairPlace.WAITING),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> PairPage:
    """The oldest interest comes first, as it has waited longest."""
    is_waiting = place is PairPlace.WAITING
    status = ShortlistStatus.SHORTLISTED if is_waiting else ShortlistStatus.ACCEPTED
    interests, total = await uow.interests(Scope.centre(staff.tenant_id)).page_stage(
        status.value, _stage(place), page=page, page_size=size
    )
    return PairPage(
        items=[_pair(interest, place) for interest in interests],
        total=total,
        page=page,
        size=size,
        pages=max(1, -(-total // size)),
    )


@router.put(
    "/interests/{interest_id}/place",
    status_code=204,
    summary="Say how far two families are",
)
async def move_pair(
    interest_id: uuid.UUID, body: PairMove, uow: Uow, staff: Staff
) -> None:
    """Only after both accepted. The families are not told."""
    interests = uow.interests(Scope.centre(staff.tenant_id))
    interest = await interests.get(interest_id)
    if interest is None:
        raise HTTPException(status_code=404, detail="Interest not found.")
    if interest.status != ShortlistStatus.ACCEPTED:
        raise HTTPException(
            status_code=409, detail="Both families have to accept first."
        )
    await interests.update(
        interest, stage=_stage(body.place), stage_note=body.note or None
    )


# ── Staff notes ───────────────────────────────────────────────────────────────


@router.post(
    "/members/{profile_id}/notes",
    response_model=StaffNoteRead,
    status_code=status.HTTP_201_CREATED,
    summary="Write a note that members never see",
)
async def add_note(
    profile_id: uuid.UUID, payload: StaffNoteCreate, uow: Uow, staff: Staff
) -> StaffNoteRead:
    scope = Scope.centre(staff.tenant_id)
    note = await uow.staff_notes(scope).add(
        await _member(uow, scope, profile_id), author_id=staff.id, body=payload.body
    )
    return StaffNoteRead.model_validate(note)


@router.delete(
    "/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a staff note",
)
async def delete_note(note_id: uuid.UUID, uow: Uow, staff: Staff) -> None:
    notes = uow.staff_notes(Scope.centre(staff.tenant_id))
    note = await notes.get(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Note not found.")
    await notes.delete(note)
