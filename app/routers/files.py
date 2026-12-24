"""
routers/files.py – File upload via S3 pre-signed PUT URLs.

Flow (photos / horoscope):
  1. Client calls POST /files/presign with file metadata.
  2. Server returns a pre-signed S3 PUT URL + object_key.
  3. Client PUTs the file bytes directly to S3.
  4. Client calls PATCH /profiles/{id}/media with object_key to register it.

Flow (avatar – user profile picture):
  1. Client calls POST /files/avatar/presign.
  2. Client PUTs the file directly to S3.
  3. Client calls PATCH /users/me/avatar to persist the object_key.

Flow (tenant logo):
  1. Client calls POST /files/avatar/presign?purpose=tenant_logo.
  2. Client PUTs the file directly to S3.
  3. Client calls PATCH /files/tenant/logo to persist the object_key.

Viewing private objects:
  - GET /files/presign-get?key=<object_key> → short-lived GET URL for display.
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.auth.dependencies import get_current_user, require_admin
from app.models.profile import Profile
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.schemas.profile import FileUploadRequest, FileUploadResponse
from app.services.profile_access import (
    assert_can_edit,
    assert_can_register_file,
    can_view_file,
)
from app.services.s3 import S3Service
from app.stores import Scope, UnitOfWork, get_uow

router = APIRouter(prefix="/files", tags=["File Upload"])
_s3 = S3Service()


def _upload_tenant_id(request: Request, user: User) -> uuid.UUID | None:
    """The user's own centre; only a platform admin may choose one by header."""
    if user.tenant_id:
        return user.tenant_id
    tenant: Tenant | None = request.state.tenant
    return tenant.id if tenant else None


async def _editable_profile(
    profile_id: uuid.UUID, user: User, uow: UnitOfWork
) -> Profile:
    profile = await uow.profiles(Scope.all_centres()).get(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    assert_can_edit(user, profile)
    return profile


async def _save_branding(
    request: Request, user: User, uow: UnitOfWork, purpose: str, field: str, key: str
) -> None:
    """Save the key of an uploaded picture on the centre."""
    tenant_id = _upload_tenant_id(request, user)
    if not tenant_id:
        raise HTTPException(status_code=400, detail="Tenant context required.")
    await assert_can_register_file(uow, user, key, purpose, tenant_id)
    centres = uow.centres(Scope.centre(tenant_id))
    tenant = await centres.get(tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    await centres.update(tenant, **{field: key})


class PresignedGetResponse(BaseModel):
    url: str
    expires_in: int = 900


class AvatarPresignRequest(BaseModel):
    file_name: str
    content_type: str
    purpose: Literal["avatar", "tenant_logo", "upi_qr"] = "avatar"


@router.post(
    "/presign",
    response_model=FileUploadResponse,
    summary="Get a pre-signed S3 PUT URL for photo or horoscope upload",
)
async def get_presigned_url(
    payload: FileUploadRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> FileUploadResponse:
    """
    Generate a pre-signed S3 PUT URL.

    - Only authenticated users may request URLs.
    - Object keys are scoped to the tenant to prevent cross-tenant access.
    - The caller must PUT the file to upload_url within the expiry window
      (default 3600 seconds).
    """
    tenant_id = _upload_tenant_id(request, current_user)
    if not tenant_id:
        raise HTTPException(status_code=400, detail="Tenant context required.")

    try:
        upload_url, object_key = _s3.generate_presigned_put(
            purpose=payload.upload_purpose,
            tenant_id=str(tenant_id),
            file_name=payload.file_name,
            content_type=payload.content_type,
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return FileUploadResponse(upload_url=upload_url, object_key=object_key)


@router.patch(
    "/profiles/{profile_id}/media",
    summary="Register an uploaded S3 object key on a profile",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def register_media(
    profile_id: uuid.UUID,
    object_key: str,
    purpose: str,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    """
    After a successful S3 PUT, call this endpoint to persist the object_key.

    - purpose = "profile_photo" → appended to photo_keys list
    - purpose = "horoscope"     → stored in horoscope_key (overwrites)
    """
    profile = await _editable_profile(profile_id, current_user, uow)
    if purpose not in ("profile_photo", "horoscope"):
        raise HTTPException(status_code=400, detail=f"Unknown purpose: {purpose}")
    await assert_can_register_file(
        uow, current_user, object_key, purpose, profile.tenant_id
    )

    if purpose == "profile_photo":
        changes = {"photo_keys": [*(profile.photo_keys or []), object_key]}
    else:
        changes = {"horoscope_key": object_key}
    await uow.profiles(Scope.centre(profile.tenant_id)).update(profile, **changes)


# ── Avatar / tenant logo endpoints ────────────────────────────────────────────


@router.post(
    "/avatar/presign",
    response_model=FileUploadResponse,
    summary="Get a pre-signed S3 PUT URL for a user avatar or tenant logo",
)
async def get_avatar_presigned_url(
    payload: AvatarPresignRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> FileUploadResponse:
    """
    Generate a presigned PUT URL for avatar (any user type) or tenant logo.

    - purpose = "avatar"       → for member or admin profile picture
    - purpose = "tenant_logo"  → for tenant branding logo (admin+ only)
    - purpose = "upi_qr"       → for tenant UPI QR code image (admin+ only)
    """
    tenant_id = _upload_tenant_id(request, current_user)

    if payload.purpose in ("tenant_logo", "upi_qr"):
        if current_user.role == UserRole.MEMBER:
            raise HTTPException(status_code=403, detail="Access denied.")
        if not tenant_id:
            raise HTTPException(status_code=400, detail="Tenant context required.")

    try:
        upload_url, object_key = _s3.generate_presigned_put(
            purpose=payload.purpose,
            tenant_id=str(tenant_id or current_user.id),
            file_name=payload.file_name,
            content_type=payload.content_type,
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return FileUploadResponse(upload_url=upload_url, object_key=object_key)


@router.patch(
    "/users/me/avatar",
    summary="Register an uploaded avatar S3 object key on the current user",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def register_avatar(
    object_key: str,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    """
    After a successful S3 PUT, persist the avatar object_key on the current user.
    Replaces any previously stored avatar.
    """
    await assert_can_register_file(
        uow, current_user, object_key, "avatar", current_user.tenant_id
    )
    await uow.accounts(Scope.all_centres()).update(current_user, avatar_key=object_key)


@router.patch(
    "/tenant/logo",
    summary="Register an uploaded logo S3 object key on the current tenant",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def register_tenant_logo(
    object_key: str,
    request: Request,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> None:
    """
    After a successful S3 PUT, persist the logo object_key on the tenant.
    Requires admin role. Replaces any previously stored logo.
    """
    await _save_branding(
        request, current_user, uow, "tenant_logo", "logo_key", object_key
    )


@router.patch(
    "/tenant/upi-qr",
    summary="Register an uploaded UPI QR S3 object key on the current tenant",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def register_tenant_upi_qr(
    object_key: str,
    request: Request,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> None:
    """
    After a successful S3 PUT, persist the UPI QR object_key on the tenant.
    Requires admin role. Replaces any previously stored UPI QR.
    """
    await _save_branding(request, current_user, uow, "upi_qr", "upi_qr_key", object_key)


@router.get(
    "/presign-get",
    response_model=PresignedGetResponse,
    summary="Get a short-lived presigned GET URL to display a private S3 object",
)
async def get_presigned_view_url(
    key: str,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> PresignedGetResponse:
    """
    Returns a time-limited (15 min) HTTPS URL the browser can use to display
    a private S3 object (photo, avatar, horoscope, logo).

    Members open their own files, their centre's branding, and photos or
    horoscopes another member shares with them. Staff open files in their centre.
    """
    if not await can_view_file(uow, current_user, key):
        raise HTTPException(status_code=404, detail="File not found.")
    try:
        url = _s3.generate_presigned_get(key, expiry=900)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return PresignedGetResponse(url=url, expires_in=900)


@router.delete(
    "/profiles/{profile_id}/photos",
    summary="Remove a photo from a profile (deletes S3 object and deregisters key)",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_photo(
    profile_id: uuid.UUID,
    object_key: str,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    """Remove a single photo from the profile's photo_keys list and delete from S3."""
    profile = await _editable_profile(profile_id, current_user, uow)

    keys = list(profile.photo_keys or [])
    if object_key not in keys:
        raise HTTPException(status_code=404, detail="Photo key not found on profile.")

    keys.remove(object_key)
    await uow.profiles(Scope.centre(profile.tenant_id)).update(profile, photo_keys=keys)

    # Best-effort S3 delete; don't fail the request if S3 deletion fails
    try:
        _s3.delete_object(object_key)
    except RuntimeError:
        pass  # Log in production; S3 versioning allows recovery
