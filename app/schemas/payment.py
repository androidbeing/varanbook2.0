"""schemas/payment.py – Payments that members report and staff check."""

import re
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    Field,
    StringConstraints,
    model_validator,
)

from app.models.payment import PaymentStatus


def _tight(value: object) -> object:
    """People copy references with spaces, or leave the field empty."""
    if not isinstance(value, str):
        return value
    return re.sub(r"[\s-]", "", value).upper() or None


class PaymentCreate(BaseModel):
    plan_template_id: uuid.UUID
    reference: Annotated[
        Annotated[str, StringConstraints(pattern=r"^[A-Z0-9]{6,35}$")] | None,
        BeforeValidator(_tight),
    ] = Field(None, description="From the payment app: 12 digits for UPI")
    proof_key: str | None = Field(
        None, max_length=255, description="A file uploaded as `payment_proof`"
    )

    @model_validator(mode="after")
    def _has_something_to_check(self) -> Self:
        if not (self.reference or self.proof_key):
            raise ValueError("Send the reference number, a screenshot, or both.")
        return self


class PaymentRead(BaseModel):
    """What the member sees of a payment."""

    id: uuid.UUID
    plan_name: str
    duration_months: int
    price_inr: Decimal
    reference: str | None
    has_proof: bool
    status: PaymentStatus
    created_at: datetime
    decided_at: datetime | None


class PaymentRow(PaymentRead):
    """The same for staff. The names are blank if the account is gone."""

    member_name: str | None
    profile_id: uuid.UUID | None


class PaymentPage(BaseModel):
    items: list[PaymentRow]
    total: int
    page: int
    size: int
    pages: int


class SameReference(BaseModel):
    member_name: str | None
    status: PaymentStatus
    created_at: datetime


class PaymentDetail(PaymentRow):
    # Works for a few minutes.
    proof_url: str | None
    note: str | None
    # What confirming would do now. Blank once it is decided.
    starts_at: datetime | None
    ends_at: datetime | None
    # Left of the member's present plan, and included in `ends_at`.
    days_added: int
    # Other payments with this reference, as one payment may be sent twice.
    same_reference: list[SameReference]


class PaymentDecision(BaseModel):
    note: Annotated[
        str | None, StringConstraints(strip_whitespace=True, max_length=500)
    ] = Field(None, description="Only staff can see it")
