"""stores/zoho/plans.py – Plans and memberships in Data Store. See PlanStore."""

from app.models.membership_plan import (
    MembershipPlanTemplate,
    MemberSubscription,
    SubscriptionStatus,
)
from app.models.user import User
from app.stores.base import Scope
from app.stores.zoho.client import CatalystClient
from app.stores.zoho.table import UndoLog, ZohoTable


class ZohoPlanStore:
    def __init__(self, client: CatalystClient, scope: Scope, undo: UndoLog) -> None:
        self._scope = scope
        self._plans = ZohoTable(client, MembershipPlanTemplate, undo)
        self._memberships = ZohoTable(client, MemberSubscription, undo)

    async def find_active_membership(self, account: User) -> MemberSubscription | None:
        if not self._scope.allows(account.tenant_id):
            return None
        membership = await self._memberships.find(
            user_id=account.id,
            tenant_id=account.tenant_id,
            status=SubscriptionStatus.ACTIVE,
        )
        if membership:
            membership.plan_template = await self._plans.find(
                id=membership.plan_template_id
            )
        return membership
