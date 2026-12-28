"""schemas/match.py – Other members, as one member looks for a match."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.models.profile import Dhosam, MaritalStatus, Qualification
from app.models.shortlist import ShortlistStatus
from app.schemas.profile import ProfileRead

# What a member can wish for. Each is one field, or one range, of the preferences.
Choice = Literal[
    "age",
    "height",
    "weight",
    "marital",
    "education",
    "income",
    "lives_in",
    "native_place",
    "community",
    "religion",
    "dhosam",
    "rashi",
    "star",
]


class ChoiceFit(BaseModel):
    """`fits` is null when the profile does not show the detail."""

    choice: Choice
    fits: bool | None


class MatchInterest(BaseModel):
    """The interest between the two. `sent` is false if the other family sent it."""

    id: uuid.UUID
    sent: bool
    status: ShortlistStatus
    note: str | None
    created_at: datetime


class MatchRead(BaseModel):
    profile: ProfileRead
    # Opens the first photo for 15 minutes, if this member may see it.
    photo_url: str | None
    # Only the choices that the member has made.
    fit: list[ChoiceFit]
    interest: MatchInterest | None
    saved: bool


class SavedRead(MatchRead):
    saved_at: datetime


class WiderAges(BaseModel):
    """An age range that would find `more` people."""

    age_min: int | None
    age_max: int | None
    more: int


class MatchPage(BaseModel):
    items: list[MatchRead]
    total: int
    page: int
    size: int
    pages: int
    # The centre shows only the member's own community, which is not filled in yet.
    caste_missing: bool = False
    # Sent when nobody was found within the ages that were asked for.
    wider_ages: WiderAges | None = None


class MatchFilters(BaseModel):
    """
    What the member narrows the list to.

    Someone who does not show a detail is left out when it is asked for.
    """

    age_min: int | None = None
    age_max: int | None = None
    height_min: int | None = None
    height_max: int | None = None
    marital: list[MaritalStatus] = []
    education: list[Qualification] = []
    lives_in: list[str] = []
    dhosam: list[Dhosam] = []
    same_community: bool = False
    with_photo: bool = False
    with_horoscope: bool = False
    joined_this_month: bool = False
    search: str = ""


class InterestAllowance(BaseModel):
    """What the member's plan still allows. `left` is null if it has no limit."""

    has_plan: bool
    left: int | None
