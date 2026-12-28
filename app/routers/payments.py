"""
routers/payments.py – Members report a payment, and the centre's staff check it.

Confirming starts the plan. The proof is private to the member and their centre:
it is only shown with the payment, and not even to the platform's admins.
"""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from app.auth.dependencies import get_current_user
from app.errors import Refusal
from app.models.membership_plan import MembershipPlanTemplate
from app.models.payment import PaymentClaim, PaymentStatus
from app.models.user import User, UserRole
from app.routers.centre import centre_staff
from app.schemas.payment import (
    PaymentCreate,
    PaymentDecision,
    PaymentDetail,
    PaymentPage,
    PaymentRead,
    PaymentRow,
    SameReference,
)
from app.services.membership import end_of, price_of, start_membership, time_left
from app.services.notification import (
    PAYMENT_NOT_FOUND,
    PAYMENT_WAITING,
    PLAN_STARTED,
    alert_people,
    alert_staff,
)
from app.services.profile_access import assert_approved, assert_can_register_file
from app.services.s3 import S3Service
from app.stores import NotUnique, Scope, UnitOfWork, get_uow

router = APIRouter(prefix="/payments", tags=["Payments"])
_s3 = S3Service()


async def _centre_member(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if user.role != UserRole.MEMBER or user.tenant_id is None:
        raise HTTPException(status_code=403, detail="Only for a centre's members.")
    return user


Uow = Annotated[UnitOfWork, Depends(get_uow)]
Member = Annotated[User, Depends(_centre_member)]
Staff = Annotated[User, Depends(centre_staff)]


def _fields(claim: PaymentClaim, plan: MembershipPlanTemplate) -> dict[str, Any]:
    return {
        "id": claim.id,
        "plan_name": plan.name,
        "duration_months": plan.duration_months,
        "price_inr": claim.price_inr,
        "reference": claim.reference,
        "has_proof": claim.proof_key is not None,
        "status": claim.status,
        "created_at": claim.created_at,
        "decided_at": claim.decided_at,
    }


async def _plans(
    uow: UnitOfWork, centre: Scope
) -> dict[uuid.UUID, MembershipPlanTemplate]:
    """Every plan, as an old payment may be for one that is no longer offered."""
    found = await uow.plans(centre).list_plans(include_inactive=True)
    return {plan.id: plan for plan in found}


# ── Members ───────────────────────────────────────────────────────────────────
@router.post(
    "",
    response_model=PaymentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Report a payment for a plan",
)
async def report_payment(
    payload: PaymentCreate, uow: Uow, member: Member, background: BackgroundTasks
) -> PaymentRead:
    """Refused while another one waits (409), or before the centre's approval."""
    await assert_approved(uow, member)
    centre = Scope.centre(member.tenant_id)
    plan = await uow.plans(centre).get_plan(payload.plan_template_id)
    if plan is None or not plan.is_active:
        raise HTTPException(status_code=404, detail="Plan not found.")
    if payload.proof_key:
        await assert_can_register_file(
            uow, member, payload.proof_key, "payment_proof", member.tenant_id
        )
    payments = uow.payments(centre)
    refusal = Refusal(
        status.HTTP_409_CONFLICT,
        "payment_waiting",
        "Your centre is still checking your last payment.",
    )
    earlier = await payments.list_of(member.id)
    if any(claim.status == PaymentStatus.WAITING for claim in earlier):
        raise refusal
    try:
        claim = await payments.add(
            member,
            plan_template_id=plan.id,
            price_inr=await price_of(uow, centre, plan),
            reference=payload.reference,
            proof_key=payload.proof_key,
        )
    except NotUnique:
        raise refusal  # Sent twice at the same moment.
    await alert_staff(background, uow, PAYMENT_WAITING, member.tenant_id)
    return PaymentRead(**_fields(claim, plan))


@router.get(
    "/mine", response_model=list[PaymentRead], summary="My payments, newest first"
)
async def my_payments(uow: Uow, member: Member) -> list[PaymentRead]:
    centre = Scope.centre(member.tenant_id)
    claims = await uow.payments(centre).list_of(member.id)
    plans = await _plans(uow, centre) if claims else {}
    return [PaymentRead(**_fields(c, plans[c.plan_template_id])) for c in claims]


# ── Staff ─────────────────────────────────────────────────────────────────────
@router.get("", response_model=PaymentPage, summary="Payments to confirm")
async def waiting_payments(
    uow: Uow,
    staff: Staff,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> PaymentPage:
    """The one that waited longest is first."""
    centre = Scope.centre(staff.tenant_id)
    claims, total = await uow.payments(centre).page_waiting(page=page, page_size=size)
    members = {c.user_id for c in claims}
    names = await uow.accounts(centre).get_names(members)
    profiles = await uow.profiles(centre).ids_by_account(members)
    plans = await _plans(uow, centre) if claims else {}
    return PaymentPage(
        items=[
            PaymentRow(
                **_fields(c, plans[c.plan_template_id]),
                member_name=names.get(c.user_id),
                profile_id=profiles.get(c.user_id),
            )
            for c in claims
        ],
        total=total,
        page=page,
        size=size,
        pages=max(1, -(-total // size)),
    )


async def _claim(uow: UnitOfWork, centre: Scope, claim_id: uuid.UUID) -> PaymentClaim:
    claim = await uow.payments(centre).get(claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Payment not found.")
    return claim


@router.get(
    "/{claim_id}", response_model=PaymentDetail, summary="One payment with its proof"
)
async def payment(claim_id: uuid.UUID, uow: Uow, staff: Staff) -> PaymentDetail:
    centre = Scope.centre(staff.tenant_id)
    claim = await _claim(uow, centre, claim_id)
    plan = await uow.plans(centre).get_plan(claim.plan_template_id)
    accounts = uow.accounts(centre)
    member = await accounts.get(claim.user_id)
    profiles = await uow.profiles(centre).ids_by_account([claim.user_id])
    alike = await uow.payments(centre).list_like(claim)
    names = await accounts.get_names({other.user_id for other in alike})

    starts_at = ends_at = None
    days_added = 0
    if member and claim.status == PaymentStatus.WAITING:
        starts_at = datetime.now(UTC)
        left = time_left(
            await uow.plans(centre).find_active_membership(member), starts_at
        )
        ends_at, days_added = end_of(plan, starts_at, left), left.days
    return PaymentDetail(
        **_fields(claim, plan),
        member_name=member.full_name if member else None,
        profile_id=profiles.get(claim.user_id),
        proof_url=_s3.generate_presigned_get(claim.proof_key)
        if claim.proof_key
        else None,
        note=claim.note,
        starts_at=starts_at,
        ends_at=ends_at,
        days_added=days_added,
        same_reference=[
            SameReference(
                member_name=names.get(other.user_id),
                status=other.status,
                created_at=other.created_at,
            )
            for other in alike
        ],
    )


async def _decide(
    uow: UnitOfWork,
    staff: User,
    claim_id: uuid.UUID,
    decision: PaymentStatus,
    note: str | None,
) -> tuple[PaymentClaim, User]:
    centre = Scope.centre(staff.tenant_id)
    claim = await _claim(uow, centre, claim_id)
    member = await uow.accounts(centre).get(claim.user_id)
    decided = await uow.payments(centre).decide(
        claim,
        status=decision,
        note=note or None,
        decided_by_id=staff.id,
        decided_at=datetime.now(UTC),
    )
    if decided is None or member is None:
        raise Refusal(
            status.HTTP_409_CONFLICT,
            "payment_decided",
            "Someone in your centre has already settled this payment.",
        )
    return decided, member


@router.post(
    "/{claim_id}/confirm",
    response_model=PaymentRead,
    summary="The payment arrived: start the plan",
)
async def confirm_payment(
    claim_id: uuid.UUID,
    payload: PaymentDecision,
    uow: Uow,
    staff: Staff,
    background: BackgroundTasks,
) -> PaymentRead:
    """A present plan ends now, and its days that are left are added."""
    claim, member = await _decide(
        uow, staff, claim_id, PaymentStatus.CONFIRMED, payload.note
    )
    plan = await uow.plans(Scope.centre(staff.tenant_id)).get_plan(
        claim.plan_template_id
    )
    await start_membership(
        uow, member, plan, price=claim.price_inr, by=staff, replace=True
    )
    await alert_people(background, uow, PLAN_STARTED, [member])
    return PaymentRead(**_fields(claim, plan))


@router.post(
    "/{claim_id}/refuse",
    response_model=PaymentRead,
    summary="The payment cannot be found",
)
async def refuse_payment(
    claim_id: uuid.UUID,
    payload: PaymentDecision,
    uow: Uow,
    staff: Staff,
    background: BackgroundTasks,
) -> PaymentRead:
    """The member is told, and may send the payment again."""
    claim, member = await _decide(
        uow, staff, claim_id, PaymentStatus.REFUSED, payload.note
    )
    plan = await uow.plans(Scope.centre(staff.tenant_id)).get_plan(
        claim.plan_template_id
    )
    await alert_people(background, uow, PAYMENT_NOT_FOUND, [member])
    return PaymentRead(**_fields(claim, plan))
