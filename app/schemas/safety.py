"""schemas/safety.py – Devices, blocks, reports and account deletion."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class DeviceRegister(BaseModel):
    token: str = Field(..., min_length=1, max_length=512)
    platform: Literal["android", "ios", "web"]
    app_version: str | None = Field(None, max_length=30)
    locale: str | None = Field(None, max_length=10)


class DeviceRead(BaseModel):
    id: uuid.UUID
    platform: str
    app_version: str | None
    locale: str | None
    last_seen_at: datetime

    model_config = {"from_attributes": True}


class BlockCreate(BaseModel):
    profile_id: uuid.UUID


class BlockRead(BaseModel):
    profile_id: uuid.UUID
    full_name: str
    created_at: datetime


ReportReason = Literal[
    "fake_profile",
    "wrong_details",
    "already_married",
    "harassment",
    "asks_for_money",
    "other",
]


class ReportCreate(BaseModel):
    profile_id: uuid.UUID
    reason: ReportReason
    details: str | None = Field(None, max_length=1000)


class ReportCreated(BaseModel):
    id: uuid.UUID
    status: str

    model_config = {"from_attributes": True}


class ReportRead(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    reporter_user_id: uuid.UUID | None
    reported_user_id: uuid.UUID | None
    reporter_name: str | None = None
    reported_name: str | None = None
    # Blank if the profile is gone.
    reported_profile_id: uuid.UUID | None = None
    reason: str
    details: str | None
    status: str
    resolution_note: str | None
    resolved_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ReportList(BaseModel):
    items: list[ReportRead]
    total: int
    page: int
    size: int


class ReportResolve(BaseModel):
    status: Literal["resolved", "dismissed"]
    note: str | None = Field(None, max_length=1000)


class AccountDeletionRequest(BaseModel):
    """Proof that the account owner is asking: password, or a fresh phone code."""

    password: str | None = None
    phone: str | None = None
    phone_firebase_token: str | None = None

    @model_validator(mode="after")
    def requires_proof(self) -> "AccountDeletionRequest":
        if not self.password and not (self.phone and self.phone_firebase_token):
            raise ValueError(
                "Provide your password, or your phone and its verification token."
            )
        return self


class AccountDeletionResponse(BaseModel):
    erase_after: datetime
