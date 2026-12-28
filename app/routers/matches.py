"""
routers/matches.py – Finding someone, for members.

  GET    /matches                 – everyone the member can find, best fit first
  GET    /matches/allowance       – how many interests the plan still allows
  GET    /matches/{profile_id}    – one of them
  GET    /saved                   – the profiles that the member keeps for later
  PUT    /saved/{profile_id}
  DELETE /saved/{profile_id}
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import Field

from app.auth.dependencies import get_current_user
from app.models.profile import Dhosam, MaritalStatus, Profile, Qualification
from app.models.user import User, UserRole
from app.schemas.match import (
    InterestAllowance,
    MatchFilters,
    MatchPage,
    MatchRead,
    SavedRead,
)
from app.services.matching import (
    best_first,
    look_around,
    match_with,
    passes,
    wider_ages,
)
from app.services.membership import interests_left
from app.services.profile_access import assert_approved, assert_reachable, read_profile
from app.services.s3 import S3Service
from app.stores import NotUnique, Scope, UnitOfWork, get_uow

router = APIRouter(tags=["Matches"])
_s3 = S3Service()


async def _member(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role != UserRole.MEMBER:
        raise HTTPException(status_code=403, detail="Only for members.")
    return user


Uow = Annotated[UnitOfWork, Depends(get_uow)]
Member = Annotated[User, Depends(_member)]


async def _own(uow: UnitOfWork, member: User) -> Profile | None:
    return await uow.profiles(Scope.all_centres()).find_by_account(member.id)


async def _own_or_404(uow: UnitOfWork, member: User) -> Profile:
    own = await _own(uow, member)
    if own is None:
        raise HTTPException(status_code=404, detail="Create your profile first.")
    return own


Age = Annotated[int | None, Query(ge=18, le=80)]
Height = Annotated[int | None, Query(ge=60, le=250)]
Place = Annotated[str, Field(min_length=1, max_length=100)]


def _filters(
    marital: Annotated[list[MaritalStatus], Query(default_factory=list)],
    education: Annotated[list[Qualification], Query(default_factory=list)],
    lives_in: Annotated[list[Place], Query(default_factory=list, max_length=20)],
    dhosam: Annotated[list[Dhosam], Query(default_factory=list)],
    age_min: Age = None,
    age_max: Age = None,
    height_min: Height = None,
    height_max: Height = None,
    same_community: bool = False,
    with_photo: bool = False,
    with_horoscope: bool = False,
    joined_this_month: bool = False,
    search: Annotated[str, Query(max_length=100)] = "",
) -> MatchFilters:
    return MatchFilters(**locals())


def _with_photo(match: MatchRead) -> MatchRead:
    """Saves the site a question for each picture. The photo may be seen already."""
    keys = match.profile.photo_keys
    url = _s3.generate_presigned_get(keys[0]) if keys else None
    return match.model_copy(update={"photo_url": url})


@router.get("/matches", response_model=MatchPage)
async def list_matches(
    uow: Uow,
    member: Member,
    filters: Annotated[MatchFilters, Depends(_filters)],
    sort: Literal["fit", "newest"] = "fit",
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> MatchPage:
    await assert_approved(uow, member)
    search = await look_around(uow, member, await _own(uow, member))
    found = [m for m in search.matches if passes(m.profile, filters, search.own)]
    if sort == "fit":
        found = best_first(found)
    start = (page - 1) * size
    return MatchPage(
        items=[_with_photo(m) for m in found[start : start + size]],
        total=len(found),
        page=page,
        size=size,
        pages=max(1, -(-len(found) // size)),
        caste_missing=search.community_missing,
        wider_ages=None if found else wider_ages(search.matches, filters, search.own),
    )


@router.get("/matches/allowance", response_model=InterestAllowance)
async def get_allowance(uow: Uow, member: Member) -> InterestAllowance:
    has_plan, left = await interests_left(uow, member, await _own_or_404(uow, member))
    return InterestAllowance(has_plan=has_plan, left=left)


@router.get("/matches/{profile_id}", response_model=MatchRead)
async def get_match(profile_id: uuid.UUID, uow: Uow, member: Member) -> MatchRead:
    read = await read_profile(uow, member, profile_id)
    return _with_photo(await match_with(uow, await _own(uow, member), read))


@router.get("/saved", response_model=list[SavedRead])
async def list_saved(uow: Uow, member: Member) -> list[SavedRead]:
    """The last saved first. Whoever cannot be seen any more is left out."""
    await assert_approved(uow, member)
    search = await look_around(uow, member, await _own(uow, member))
    saved = [
        SavedRead(
            **dict(_with_photo(match)), saved_at=search.saved_at[match.profile.id]
        )
        for match in search.matches
        if match.saved
    ]
    return sorted(saved, key=lambda s: s.saved_at, reverse=True)


async def _other(uow: UnitOfWork, own: Profile, profile_id: uuid.UUID) -> Profile:
    other = await uow.profiles(Scope.centre(own.tenant_id)).get(profile_id)
    if other is None or other.id == own.id:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return other


@router.put("/saved/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def save_profile(profile_id: uuid.UUID, uow: Uow, member: Member) -> None:
    """Keep a profile for later. The other family is not told. Twice is harmless."""
    own = await _own_or_404(uow, member)
    other = await _other(uow, own, profile_id)
    await assert_reachable(uow, member, other)
    try:
        async with uow.savepoint():
            await uow.saved(Scope.centre(own.tenant_id)).add(own, other)
    except NotUnique:
        pass


@router.delete("/saved/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_saved(profile_id: uuid.UUID, uow: Uow, member: Member) -> None:
    own = await _own_or_404(uow, member)
    other = await _other(uow, own, profile_id)
    await uow.saved(Scope.centre(own.tenant_id)).remove(own, other.id)
