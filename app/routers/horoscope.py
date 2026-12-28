"""routers/horoscope.py – A member's horoscope, made from their birth details."""

from typing import Annotated, Literal

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.auth.dependencies import require_member
from app.errors import Refusal
from app.middleware.rate_limit import limiter
from app.models.user import User
from app.schemas.profile import ProfileRead
from app.services.horoscope import (
    PlaceNotFound,
    ServiceUnavailable,
    create_horoscope,
)
from app.services.profile_access import full_read
from app.services.s3 import S3Service
from app.stores import Scope, UnitOfWork, get_uow

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/profiles/me/horoscope", tags=["Horoscope"])
_s3 = S3Service()


class HoroscopeRequest(BaseModel):
    consent: Literal[True] = Field(
        ...,
        description=(
            "The member agreed that their name, their parents' names, and their "
            "date, time and place of birth are sent to outside services."
        ),
    )


def _unavailable() -> Refusal:
    return Refusal(
        502,
        "horoscope_unavailable",
        "The horoscope could not be created now. Please try again later, or "
        "upload your own.",
    )


@router.post("", response_model=ProfileRead, summary="Create my horoscope")
@limiter.limit("10/hour")
async def create_my_horoscope(
    request: Request,
    response: Response,  # the limiter adds its headers here
    payload: HoroscopeRequest,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_member)],
) -> ProfileRead:
    """
    Uses the birth details saved on the profile, and replaces the horoscope there.
    Who may see it does not change.
    """
    profiles = uow.profiles(Scope.all_centres())
    profile = await profiles.find_by_account(current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Create your profile first.")
    if not (profile.date_of_birth and profile.time_of_birth and profile.birth_place):
        raise Refusal(
            422,
            "birth_details_missing",
            "Save your date, time and place of birth first.",
        )
    try:
        pdf = await create_horoscope(
            full_name=current_user.full_name,
            father_name=profile.father_name,
            mother_name=profile.mother_name,
            born_on=profile.date_of_birth,
            born_at=profile.time_of_birth,
            birth_place=profile.birth_place,
        )
    except PlaceNotFound:
        raise Refusal(
            422,
            "place_not_found",
            "Your place of birth was not found on the map. Please write the town "
            "and the state.",
        )
    except ServiceUnavailable:
        raise _unavailable()

    key = _s3.generate_object_key("horoscope", str(profile.tenant_id), "horoscope.pdf")
    try:
        await run_in_threadpool(_s3.put_object, key, pdf, "application/pdf")
    except RuntimeError:
        log.exception("horoscope_not_saved")
        raise _unavailable()
    return full_read(await profiles.update(profile, horoscope_key=key))
