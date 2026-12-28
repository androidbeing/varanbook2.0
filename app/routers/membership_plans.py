"""
routers/membership_plans.py – Membership plan endpoints.

Plan hierarchy:
  SuperAdmin  → create / update platform plan templates
  Tenant ADMIN → view effective plans, optionally override prices, assign to members
  MEMBER       → view own active subscription + available plans

Catchy plan names (seeded in migration 008):
  Spark   (3 months)  ₹999  – First connections ignite here
  Bloom   (6 months)  ₹1799 – Love grows in full season
  Eternal (12 months) ₹2999 – A bond that lasts forever
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.dependencies import get_current_user, require_admin, require_super_admin
from app.models.membership_plan import (
    MembershipPlanTemplate,
    MemberSubscription,
    SubscriptionStatus,
)
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.schemas.membership_plan import (
    PlanTemplateCreate,
    PlanTemplateRead,
    PlanTemplateUpdate,
    SubscriptionCreate,
    SubscriptionRead,
    SubscriptionUpdate,
    TenantPlanOverrideUpsert,
    TenantPlanRead,
)
from app.schemas.tenant import TenantPaymentInfoRead, TenantUpdate
from app.services.activity import note
from app.services.clock import month_of
from app.services.membership import price_of, start_membership
from app.stores import NotUnique, Scope, UnitOfWork, get_uow
from app.stores.interfaces import CentreStore

# ── Routers ───────────────────────────────────────────────────────────────────
# SuperAdmin-scoped endpoints live on a separate prefix so they don't clash
# with tenant-scoped /plans routes.
admin_router = APIRouter(
    prefix="/admin/plan-templates", tags=["Membership Plans – Admin"]
)
router = APIRouter(tags=["Membership Plans"])


# ── Helpers ───────────────────────────────────────────────────────────────────


def _subscription_read(sub: MemberSubscription, **more: Any) -> SubscriptionRead:
    """Build SubscriptionRead, merging plan template fields."""
    plan = sub.plan_template
    return SubscriptionRead(
        id=sub.id,
        user_id=sub.user_id,
        tenant_id=sub.tenant_id,
        plan_template_id=sub.plan_template_id,
        plan_name=plan.name if plan else "",
        plan_tagline=plan.tagline if plan else None,
        duration_months=plan.duration_months if plan else 0,
        price_paid_inr=Decimal(str(sub.price_paid_inr)),
        starts_at=sub.starts_at,
        expires_at=sub.expires_at,
        status=sub.status.value,
        notes=sub.notes,
        created_by_id=sub.created_by_id,
        created_at=sub.created_at,
        updated_at=sub.updated_at,
        interests_allowed=plan.max_interests if plan else None,
        **more,
    )


def _plan_read(
    plan: MembershipPlanTemplate, own_price: Decimal | None
) -> TenantPlanRead:
    """Show a plan with the centre's own price, if it has one."""
    return TenantPlanRead(
        id=plan.id,
        name=plan.name,
        tagline=plan.tagline,
        duration_months=plan.duration_months,
        base_price_inr=plan.base_price_inr,
        effective_price_inr=plan.base_price_inr if own_price is None else own_price,
        has_override=own_price is not None,
        description=plan.description,
        features=plan.features,
        is_active=plan.is_active,
        sort_order=plan.sort_order,
        max_interests=plan.max_interests,
    )


def _name_in_use() -> HTTPException:
    return HTTPException(
        status_code=409, detail="A plan template with this name already exists."
    )


# ── SuperAdmin: Plan Template CRUD ────────────────────────────────────────────


@admin_router.get(
    "/",
    response_model=list[PlanTemplateRead],
    summary="List all platform plan templates (SuperAdmin)",
)
async def list_plan_templates(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    _: Annotated[User, Depends(require_super_admin)],
    include_inactive: bool = Query(False),
) -> list[PlanTemplateRead]:
    plans = await uow.plans(Scope.all_centres()).list_plans(
        include_inactive=include_inactive
    )
    return [PlanTemplateRead.model_validate(plan) for plan in plans]


@admin_router.post(
    "/",
    response_model=PlanTemplateRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a platform plan template (SuperAdmin)",
)
async def create_plan_template(
    payload: PlanTemplateCreate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_super_admin)],
) -> PlanTemplateRead:
    # Enforce unique duration to avoid accidental duplicates at the same tier
    plans = uow.plans(Scope.all_centres())
    if await plans.find_plan_lasting(payload.duration_months):
        raise HTTPException(
            status_code=409,
            detail=f"A plan template with duration_months={payload.duration_months} already exists.",
        )

    try:
        plan = await plans.create_plan(**payload.model_dump())
    except NotUnique:
        raise _name_in_use()
    await note(uow, current_user, "plan.created", None, name=plan.name)
    return PlanTemplateRead.model_validate(plan)


@admin_router.patch(
    "/{template_id}",
    response_model=PlanTemplateRead,
    summary="Update a platform plan template (SuperAdmin) – duration_months is immutable",
)
async def update_plan_template(
    template_id: uuid.UUID,
    payload: PlanTemplateUpdate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_super_admin)],
) -> PlanTemplateRead:
    plans = uow.plans(Scope.all_centres())
    plan = await plans.get_plan(template_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan template not found.")
    try:
        plan = await plans.update_plan(plan, **payload.model_dump(exclude_unset=True))
    except NotUnique:
        raise _name_in_use()
    await note(uow, current_user, "plan.changed", None, name=plan.name)
    return PlanTemplateRead.model_validate(plan)


# ── Tenant-scoped: effective plans ────────────────────────────────────────────


@router.get(
    "/plans",
    response_model=list[TenantPlanRead],
    summary="List effective membership plans for this tenant",
)
async def list_effective_plans(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[TenantPlanRead]:
    """
    Returns all active platform plan templates, with the tenant's custom price
    applied wherever an override exists.

    Available to any authenticated user so members can see plan options.
    """
    own_prices: dict[uuid.UUID, Decimal] = {}
    may_set_price = False
    if current_user.tenant_id:
        centre = Scope.centre(current_user.tenant_id)
        own_prices = await uow.plans(centre).list_prices()
        if current_user.role == UserRole.ADMIN:
            tenant = await uow.centres(centre).get(current_user.tenant_id)
            may_set_price = tenant.can_override_plan_prices
    plans = await uow.plans(Scope.all_centres()).list_plans()
    return [
        _plan_read(plan, own_prices.get(plan.id)).model_copy(
            update={"may_set_price": may_set_price}
        )
        for plan in plans
    ]


@router.put(
    "/plans/{template_id}/price",
    response_model=TenantPlanRead,
    summary="Override the price of a plan for this tenant (tenant ADMIN only)",
)
async def override_plan_price(
    template_id: uuid.UUID,
    payload: TenantPlanOverrideUpsert,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> TenantPlanRead:
    """
    Allows a tenant admin to set a tenant-specific price for a platform plan.

    Requires the tenant to have `can_override_plan_prices = True` (set by SuperAdmin).
    SuperAdmin can call this on any tenant but is not typical; they manage base prices
    via PATCH /admin/plan-templates/{id} instead.
    """
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="No tenant context.")
    scope = Scope.centre(current_user.tenant_id)
    # Verify permission — SuperAdmins bypass this check
    if current_user.role != UserRole.SUPER_ADMIN:
        tenant = await uow.centres(scope).get(current_user.tenant_id)
        if not tenant or not tenant.can_override_plan_prices:
            raise HTTPException(
                status_code=403,
                detail=(
                    "Your tenant is not permitted to override plan prices. "
                    "Contact the platform administrator."
                ),
            )

    plans = uow.plans(scope)
    plan = await plans.get_plan(template_id)
    if not plan or not plan.is_active:
        raise HTTPException(status_code=404, detail="Plan template not found.")

    await plans.save_price(
        plan, price=payload.custom_price_inr, is_active=payload.is_active
    )
    await note(uow, current_user, "centre.price", scope.centre_id, name=plan.name)
    return _plan_read(plan, payload.custom_price_inr)


# ── Tenant Payment Info ──────────────────────────────────────────────────────


async def _own_centre(
    current_user: User, uow: UnitOfWork
) -> tuple[CentreStore, Tenant]:
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="No tenant context.")
    centres = uow.centres(Scope.centre(current_user.tenant_id))
    tenant = await centres.get(current_user.tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    return centres, tenant


def _payment_info(tenant: Tenant) -> TenantPaymentInfoRead:
    return TenantPaymentInfoRead(
        upi_id=tenant.upi_id,
        upi_name=tenant.upi_name,
        upi_qr_key=tenant.upi_qr_key,
        payment_whatsapp=tenant.payment_whatsapp,
        tenant_name=tenant.name,
        contact_number=tenant.contact_number,
    )


@router.get(
    "/tenant/payment-info",
    response_model=TenantPaymentInfoRead,
    summary="Get the tenant's payment information (UPI details, WhatsApp)",
)
async def get_tenant_payment_info(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> TenantPaymentInfoRead:
    """
    Returns the tenant's payment details (UPI name, UPI ID, QR key, WhatsApp).
    Available to any authenticated user so members can view payment info.
    """
    _, tenant = await _own_centre(current_user, uow)
    return _payment_info(tenant)


@router.put(
    "/tenant/payment-info",
    response_model=TenantPaymentInfoRead,
    summary="Update the tenant's payment information (Admin only)",
)
async def update_tenant_payment_info(
    payload: TenantUpdate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> TenantPaymentInfoRead:
    """
    Allows an admin to update their tenant's payment information.
    Only updates payment-related fields: upi_id, upi_name, payment_whatsapp.
    """
    centres, tenant = await _own_centre(current_user, uow)
    changes = payload.model_dump(
        exclude_unset=True, include={"upi_id", "upi_name", "payment_whatsapp"}
    )
    changes = {k: v for k, v in changes.items() if v != getattr(tenant, k)}
    if changes:
        tenant = await centres.update(tenant, **changes)
        await note(uow, current_user, "centre.payment_details", tenant.id)
    return _payment_info(tenant)


# ── Subscriptions ─────────────────────────────────────────────────────────────


@router.get(
    "/subscriptions/me",
    response_model=SubscriptionRead | None,
    summary="Get the current user's active subscription",
)
async def get_my_subscription(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> SubscriptionRead | None:
    """Returns the most recent active subscription for the authenticated member."""
    if not current_user.tenant_id:
        return None
    centre = Scope.centre(current_user.tenant_id)
    plans = uow.plans(centre)
    sub = await plans.find_active_membership(current_user)
    if sub is None:
        return None
    # Lazy expiry: if the hourly background sweep hasn't run yet but the
    # subscription has already passed its expires_at, mark it now so the
    # member always receives an accurate response.
    now = datetime.now(UTC)
    expires = (
        sub.expires_at if sub.expires_at.tzinfo else sub.expires_at.replace(tzinfo=UTC)
    )
    if expires < now:
        await plans.update_membership(sub, status=SubscriptionStatus.EXPIRED)
        return None
    own = await uow.profiles(centre).find_by_account(current_user.id)
    used = 0
    if own:
        used = await uow.interests(centre).count_sent_since(own.id, sub.starts_at)
    # Staff write the notes for each other.
    return _subscription_read(sub, interests_used=used).model_copy(
        update={"notes": None}
    )


def _statuses(wanted: str | None) -> tuple[SubscriptionStatus, ...]:
    if wanted is None:
        return ()
    if wanted == "ended":
        return (SubscriptionStatus.EXPIRED, SubscriptionStatus.CANCELLED)
    return (SubscriptionStatus(wanted),)


@router.get(
    "/subscriptions",
    response_model=dict,
    summary="List subscriptions in this tenant (ADMIN)",
)
async def list_subscriptions(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
    status_filter: Literal["active", "expired", "cancelled", "ended", "ending"]
    | None = Query(
        None,
        alias="status",
        description="`ended` is expired or cancelled. `ending` is active until a "
        "day of this month, and cannot be searched.",
    ),
    user_id: uuid.UUID | None = Query(None),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> dict:
    found, total, items = [], 0, []
    if current_user.tenant_id:
        centre = Scope.centre(current_user.tenant_id)
        plans = uow.plans(centre)
        if status_filter == "ending":
            now = datetime.now(UTC)
            _, next_month = month_of(now)
            found = await plans.list_ending(now, next_month, page=page, page_size=size)
            total = await plans.count_ending(now, next_month)
        else:
            found, total = await plans.page_memberships(
                page=page,
                page_size=size,
                statuses=_statuses(status_filter),
                account_id=user_id,
                search=(search or "").strip() or None,
            )
        members = {sub.user_id for sub in found}
        names = await uow.accounts(centre).get_names(members)
        profiles = await uow.profiles(centre).ids_by_account(members)
        items = [
            _subscription_read(
                sub,
                member_name=names.get(sub.user_id),
                profile_id=profiles.get(sub.user_id),
            )
            for sub in found
        ]
    pages = max(1, -(-total // size))
    return {"items": items, "total": total, "page": page, "size": size, "pages": pages}


@router.post(
    "/subscriptions",
    response_model=SubscriptionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Assign a membership plan to a member (ADMIN)",
)
async def create_subscription(
    payload: SubscriptionCreate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> SubscriptionRead:
    """
    Assigns a plan to a member. Automatically computes expires_at from
    starts_at + plan.duration_months. Captures the effective price as a
    billing-history snapshot.

    With `replace_active`, the plan that the member has ends now, and its days
    that were left are added to the new one.
    """
    target_user = None
    if current_user.tenant_id:
        scope = Scope.centre(current_user.tenant_id)
        target_user = await uow.accounts(scope).get(payload.user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="Member not found in this tenant.")

    plans = uow.plans(scope)
    plan = await plans.get_plan(payload.plan_template_id)
    if not plan or not plan.is_active:
        raise HTTPException(status_code=404, detail="Plan template not found.")

    sub = await start_membership(
        uow,
        target_user,
        plan,
        price=await price_of(uow, scope, plan),
        by=current_user,
        starts_at=payload.starts_at,
        notes=payload.notes,
        replace=payload.replace_active,
    )
    return _subscription_read(sub)


@router.patch(
    "/subscriptions/{subscription_id}",
    response_model=SubscriptionRead,
    summary="Cancel a subscription or update notes (ADMIN)",
)
async def update_subscription(
    subscription_id: uuid.UUID,
    payload: SubscriptionUpdate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> SubscriptionRead:
    sub = None
    if current_user.tenant_id:
        plans = uow.plans(Scope.centre(current_user.tenant_id))
        sub = await plans.get_membership(subscription_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found.")

    changes: dict = {}
    if payload.status is not None:
        changes["status"] = SubscriptionStatus(payload.status)
    if payload.notes is not None:
        changes["notes"] = payload.notes
    return _subscription_read(await plans.update_membership(sub, **changes))
