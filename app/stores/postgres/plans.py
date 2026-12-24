"""stores/postgres/plans.py – Plans and memberships in SQL. See PlanStore."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.membership_plan import MemberSubscription, SubscriptionStatus
from app.models.user import User
from app.stores.base import Scope


class PostgresPlanStore:
    def __init__(self, session: AsyncSession, scope: Scope) -> None:
        self._session = session
        self._scope = scope

    async def find_active_membership(self, account: User) -> MemberSubscription | None:
        if not self._scope.allows(account.tenant_id):
            return None
        return await self._session.scalar(
            select(MemberSubscription)
            .where(
                MemberSubscription.user_id == account.id,
                MemberSubscription.tenant_id == account.tenant_id,
                MemberSubscription.status == SubscriptionStatus.ACTIVE,
            )
            .options(joinedload(MemberSubscription.plan_template))
        )
