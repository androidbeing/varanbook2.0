"""schemas/staff.py – A centre's staff, their invitations, and the activity list."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.models.user import User
from app.schemas.user import _check_password
from app.services.activity import Action


class StaffInvite(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=200)
    phone: str | None = Field(None, pattern=r"^\+[1-9]\d{6,14}$")
    email: EmailStr | None = None

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, v: str | None) -> str | None:
        return v.lower().strip() if v else None

    @model_validator(mode="after")
    def can_be_reached(self) -> "StaffInvite":
        if not self.phone and not self.email:
            raise ValueError("Give a phone or an email.")
        return self


class StaffRead(BaseModel):
    id: uuid.UUID
    full_name: str
    phone: str | None
    email: str | None
    state: Literal["invited", "active", "off"]
    seen_at: datetime | None = Field(
        description="When they last used Varanbook, to the day."
    )

    @classmethod
    def of(cls, account: User) -> "StaffRead":
        state = "active" if account.last_login_at else "invited"
        return cls(
            id=account.id,
            full_name=account.full_name,
            phone=account.phone,
            email=account.email,
            state=state if account.is_active else "off",
            seen_at=account.last_login_at,
        )


class StaffList(BaseModel):
    items: list[StaffRead]
    most: int = Field(description="Accounts that the centre's package allows.")


class StaffInvited(BaseModel):
    staff: StaffRead
    token: str = Field(description="For the link /invitation?token=…, for 7 days.")


class StaffChange(BaseModel):
    is_active: bool


class InvitationToken(BaseModel):
    token: str = Field(..., max_length=2000)


class InvitationRead(BaseModel):
    full_name: str
    centre_name: str
    phone: str | None
    email: str | None


class InvitationAccept(InvitationToken):
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        return _check_password(v)


class ActivityRead(BaseModel):
    id: uuid.UUID
    at: datetime
    action: Action
    by_id: uuid.UUID | None
    by_name: str | None
    centre_id: uuid.UUID | None
    about: dict


class ActivityList(BaseModel):
    items: list[ActivityRead]
    total: int
    page: int
    size: int
    pages: int
