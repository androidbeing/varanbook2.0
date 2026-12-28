"""models/notification.py – The kinds of alert, and a centre's announcements."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import UserRole


class AlertKind(str, enum.Enum):
    """What a person can switch off."""

    INTEREST_RECEIVED = "interest_received"
    INTEREST_ACCEPTED = "interest_accepted"
    PLAN = "plan"
    APPROVAL = "approval"
    NEW_MEMBER = "new_member"
    REPORT = "report"
    PAYMENT = "payment"
    ANNOUNCEMENT = "announcement"


KINDS_BY_ROLE: dict[UserRole, tuple[AlertKind, ...]] = {
    UserRole.MEMBER: (
        AlertKind.INTEREST_RECEIVED,
        AlertKind.INTEREST_ACCEPTED,
        AlertKind.PLAN,
        AlertKind.APPROVAL,
        AlertKind.ANNOUNCEMENT,
    ),
    UserRole.ADMIN: (
        AlertKind.NEW_MEMBER,
        AlertKind.REPORT,
        AlertKind.PAYMENT,
        AlertKind.ANNOUNCEMENT,
    ),
    UserRole.SUPER_ADMIN: (AlertKind.ANNOUNCEMENT,),
}


class Announcement(Base):
    """A centre's message to all its members."""

    __tablename__ = "announcements"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
