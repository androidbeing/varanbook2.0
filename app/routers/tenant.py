"""
routers/tenant.py – Tenant onboarding endpoints.

All routes here require SUPER_ADMIN role.
Tenants are the top-level multi-tenant entities (matrimonial centres).
"""

import secrets
import uuid
from typing import Annotated

import bcrypt as _bcrypt
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.dependencies import require_super_admin
from app.models.user import User, UserRole
from app.schemas.tenant import TenantCreate, TenantList, TenantRead, TenantUpdate
from app.stores import NotUnique, Scope, UnitOfWork, get_uow

router = APIRouter(prefix="/admin/tenants", tags=["Tenant Management"])


@router.post(
    "/",
    response_model=TenantRead,
    status_code=status.HTTP_201_CREATED,
    summary="Onboard a new matrimonial centre (tenant)",
)
async def create_tenant(
    payload: TenantCreate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    _: Annotated[User, Depends(require_super_admin)],
) -> TenantRead:
    """
    Create a new tenant/matrimonial centre.

    - slug must be globally unique
    - only SUPER_ADMINs can create tenants
    - if `admin_email` is supplied, an ADMIN user is created for this tenant
      with a generated temp password and a welcome email is dispatched
    """
    tenant_data = payload.model_dump(exclude={"admin_email", "admin_name"})
    try:
        tenant = await uow.centres(Scope.all_centres()).create(**tenant_data)
    except NotUnique:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Tenant with slug '{payload.slug}' already exists.",
        )

    temp_password: str | None = None

    if payload.admin_email:
        admin_name = payload.admin_name or payload.contact_person
        temp_password = secrets.token_urlsafe(12)
        hashed = _bcrypt.hashpw(temp_password.encode(), _bcrypt.gensalt(12)).decode()
        try:
            await uow.accounts(Scope.centre(tenant.id)).create(
                tenant_id=tenant.id,
                email=payload.admin_email,
                hashed_password=hashed,
                full_name=admin_name,
                role=UserRole.ADMIN,
                is_active=True,
            )
        except NotUnique:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Admin email '{payload.admin_email}' is already registered.",
            )

        try:
            from app.services.email import EmailService

            await EmailService.send_member_invite(
                to_email=payload.admin_email,
                temp_password=temp_password,
                full_name=admin_name,
            )
        except Exception:
            pass  # never fail the request for email errors

    result = TenantRead.model_validate(tenant)
    result.temp_password = temp_password
    return result


@router.get(
    "/",
    response_model=TenantList,
    summary="List all tenants (paginated)",
)
async def list_tenants(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    _: Annotated[User, Depends(require_super_admin)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    is_active: bool | None = Query(None),
) -> TenantList:
    """Return paginated list of tenants. Optionally filter by active status."""
    centres = uow.centres(Scope.all_centres())
    tenants, total = await centres.list_page(
        is_active=is_active, page=page, page_size=page_size
    )
    count_map = await centres.count_active_members([t.id for t in tenants])

    items = [
        TenantRead.model_validate(t).model_copy(
            update={"active_members_count": count_map.get(t.id, 0)}
        )
        for t in tenants
    ]

    return TenantList(items=items, total=total, page=page, page_size=page_size)


@router.get(
    "/{tenant_id}",
    response_model=TenantRead,
    summary="Get a single tenant by ID",
)
async def get_tenant(
    tenant_id: uuid.UUID,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    _: Annotated[User, Depends(require_super_admin)],
) -> TenantRead:
    centres = uow.centres(Scope.all_centres())
    tenant = await centres.get(tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    return TenantRead.model_validate(tenant)


@router.patch(
    "/{tenant_id}",
    response_model=TenantRead,
    summary="Update tenant details",
)
async def update_tenant(
    tenant_id: uuid.UUID,
    payload: TenantUpdate,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    _: Annotated[User, Depends(require_super_admin)],
) -> TenantRead:
    centres = uow.centres(Scope.all_centres())
    tenant = await centres.get(tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")

    # Apply only the provided fields (partial update)
    tenant = await centres.update(tenant, **payload.model_dump(exclude_none=True))
    return TenantRead.model_validate(tenant)


@router.delete(
    "/{tenant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-deactivate a tenant",
)
async def deactivate_tenant(
    tenant_id: uuid.UUID,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    _: Annotated[User, Depends(require_super_admin)],
) -> None:
    centres = uow.centres(Scope.all_centres())
    tenant = await centres.get(tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    await centres.update(tenant, is_active=False)
