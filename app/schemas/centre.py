"""schemas/centre.py – The centre's day: what waits, and its members."""

import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from app.models.profile import ProfileStatus


# ── Today ─────────────────────────────────────────────────────────────────────
class WaitingWork(BaseModel):
    """One kind of work. Kinds are added over time, so skip unknown ones."""

    kind: Literal["approval", "payment", "report"]
    count: int
    oldest_at: datetime | None


class WaitingItem(BaseModel):
    kind: Literal["approval", "payment", "report"]
    # The profile to approve, the payment to confirm, or the report.
    id: uuid.UUID
    # Whom it is about. Blank if the account is gone.
    name: str | None
    since: datetime


class MemberCounts(BaseModel):
    visible: int
    hidden: int
    married: int
    new_this_month: int


class CentreSetup(BaseModel):
    """Which steps of getting ready are done."""

    logo: bool
    payment: bool
    communities: bool
    # Also true where the centre may not change the standard prices.
    prices: bool
    joining: bool


class TodayRead(BaseModel):
    waiting: list[WaitingWork]
    plans_ending: int
    longest: list[WaitingItem]
    members: MemberCounts
    setup: CentreSetup


# ── Members ───────────────────────────────────────────────────────────────────
class MemberPlan(BaseModel):
    id: uuid.UUID
    name: str
    months: int
    price_paid_inr: Decimal
    status: str
    starts_at: datetime
    expires_at: datetime


class MemberRow(BaseModel):
    profile_id: uuid.UUID
    name: str
    date_of_birth: date | None
    city: str | None
    status: ProfileStatus
    created_at: datetime
    # The active plan, or else the last one.
    plan: MemberPlan | None


class MemberPage(BaseModel):
    items: list[MemberRow]
    total: int
    page: int
    size: int
    pages: int


class MemberInterest(BaseModel):
    id: uuid.UUID
    # The other person.
    profile_id: uuid.UUID
    name: str
    sent: bool
    status: str
    created_at: datetime


# ── Pairs of families ─────────────────────────────────────────────────────────
class PairPlace(str, enum.Enum):
    """Where two families stand, from the first interest to the marriage."""

    WAITING = "waiting"  # for an answer
    ACCEPTED = "accepted"
    MEETING = "meeting"
    FIXED = "fixed"


class PairPerson(BaseModel):
    profile_id: uuid.UUID
    name: str


class PairRead(BaseModel):
    id: uuid.UUID
    # Who sent the interest, and to whom.
    sender: PairPerson
    recipient: PairPerson
    place: PairPlace
    # From the staff. Members never see it.
    note: str | None
    # When the interest was sent, and when anything last changed.
    created_at: datetime
    updated_at: datetime


class PairPage(BaseModel):
    items: list[PairRead]
    total: int
    page: int
    size: int
    pages: int


class PairMove(BaseModel):
    place: Literal[PairPlace.ACCEPTED, PairPlace.MEETING, PairPlace.FIXED]
    note: Annotated[
        str | None, StringConstraints(strip_whitespace=True, max_length=200)
    ] = None


class StaffNoteCreate(BaseModel):
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class StaffNoteRead(BaseModel):
    id: uuid.UUID
    body: str
    created_at: datetime

    model_config = {"from_attributes": True}


class LikelyDuplicate(BaseModel):
    profile_id: uuid.UUID
    name: str
    created_at: datetime


class MemberOverview(BaseModel):
    """What staff see beside a member's profile."""

    phone_checked: bool
    # Newest first, and at most 20 of each.
    plans: list[MemberPlan]
    interests: list[MemberInterest]
    # During the active plan. No limit if `interests_allowed` is blank.
    interests_used: int | None
    interests_allowed: int | None
    notes: list[StaffNoteRead]
    duplicates: list[LikelyDuplicate]
