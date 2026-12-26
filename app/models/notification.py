"""models/notification.py – The kinds of alert that a person can switch off."""

import enum

from app.models.user import UserRole


class AlertKind(str, enum.Enum):
    INTEREST_RECEIVED = "interest_received"
    INTEREST_ACCEPTED = "interest_accepted"
    PLAN = "plan"
    APPROVAL = "approval"
    NEW_MEMBER = "new_member"
    REPORT = "report"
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
        AlertKind.ANNOUNCEMENT,
    ),
    UserRole.SUPER_ADMIN: (AlertKind.ANNOUNCEMENT,),
}
