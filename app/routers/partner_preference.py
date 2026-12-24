"""
routers/partner_preference.py – Manage partner search preferences.

Endpoints:
  PUT  /profiles/{profile_id}/preferences  – upsert (idempotent)
  GET  /profiles/{profile_id}/preferences  – read
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import get_current_user, require_member
from app.models.profile import Profile
from app.models.user import User, UserRole
from app.schemas.partner_preference import (
    PartnerPreferenceRead,
    PartnerPreferenceUpsert,
)
from app.services.profile_access import assert_reachable
from app.stores import Scope, UnitOfWork, get_uow

router = APIRouter(tags=["Partner Preferences"])


async def _get_profile(
    profile_id: uuid.UUID, current_user: User, uow: UnitOfWork
) -> Profile:
    """Find a profile in the user's own centre."""
    profile = None
    if current_user.tenant_id:
        centre = Scope.centre(current_user.tenant_id)
        profile = await uow.profiles(centre).get(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return profile


@router.put(
    "/profiles/{profile_id}/preferences",
    response_model=PartnerPreferenceRead,
    status_code=status.HTTP_200_OK,
    summary="Upsert partner preferences",
)
async def upsert_preferences(
    profile_id: uuid.UUID,
    body: PartnerPreferenceUpsert,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_member)],
) -> PartnerPreferenceRead:
    profile = await _get_profile(profile_id, current_user, uow)
    if profile.user_id != current_user.id and current_user.role not in (
        UserRole.ADMIN,
        UserRole.SUPER_ADMIN,
    ):
        raise HTTPException(status_code=403, detail="Not your profile.")
    preference = await uow.profiles(Scope.centre(profile.tenant_id)).save_preference(
        profile, **body.model_dump()
    )
    return PartnerPreferenceRead.model_validate(preference)


@router.get(
    "/profiles/{profile_id}/preferences",
    response_model=PartnerPreferenceRead | None,
    summary="Get partner preferences",
)
async def get_preferences(
    profile_id: uuid.UUID,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> PartnerPreferenceRead | None:
    profile = await _get_profile(profile_id, current_user, uow)
    await assert_reachable(uow, current_user, profile)
    preference = await uow.profiles(Scope.centre(profile.tenant_id)).get_preference(
        profile
    )
    return PartnerPreferenceRead.model_validate(preference) if preference else None
