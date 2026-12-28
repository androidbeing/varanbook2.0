"""schemas/message.py – What a member's messages say, without the words."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class MessageRead(BaseModel):
    """One message. Kinds are added over time, so skip unknown ones."""

    kind: Literal[
        "interest_received",
        "interest_accepted",
        "announcement",
        "plan_started",
        "payment_not_found",
        "plan_ending",
        "plan_ended",
    ]
    at: datetime
    # The other family, for the two about interests.
    profile_id: uuid.UUID | None = None
    name: str | None = None
    # The centre's own words, for an announcement.
    title: str | None = None
    body: str | None = None
    # For those about a plan, but not about a payment.
    ends_at: datetime | None = None
