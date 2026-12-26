"""schemas/notification.py – Announcements of a centre."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AnnouncementCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(..., min_length=1, max_length=100)
    body: str = Field(..., min_length=1, max_length=1000)


class AnnouncementRead(BaseModel):
    id: uuid.UUID
    title: str
    body: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AnnouncementList(BaseModel):
    items: list[AnnouncementRead]
    total: int
    page: int
    size: int
