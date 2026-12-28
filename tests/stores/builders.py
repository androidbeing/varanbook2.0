"""Records made through the stores, so they exist in whichever is tested."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.database import Base
from app.models.membership_plan import MembershipPlanTemplate, MemberSubscription
from app.models.payment import PaymentClaim
from app.models.profile import Gender, Profile, ProfileStatus
from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.stores import Scope, UnitOfWork
from app.stores.zoho.table import ZohoTable
from app.stores.zoho.unit_of_work import ZohoUnitOfWork


async def add_centre(uow: UnitOfWork, **fields) -> Tenant:
    return await uow.centres(Scope.all_centres()).create(
        **{
            "name": "Centre",
            "slug": f"centre-{uuid.uuid4().hex[:8]}",
            "contact_person": "Ravi",
            "contact_email": "ravi@example.com",
            "contact_number": "+919876543210",
            **fields,
        }
    )


async def add_account(uow: UnitOfWork, centre: Tenant, **fields) -> User:
    return await uow.accounts(Scope.centre(centre.id)).create(
        **{
            "tenant_id": centre.id,
            "email": f"{uuid.uuid4().hex[:8]}@example.com",
            "hashed_password": "x",
            "full_name": "Name",
            "role": UserRole.MEMBER,
            **fields,
        }
    )


async def add_session(uow: UnitOfWork, account: User, token_hash: str) -> None:
    await uow.accounts(Scope.all_centres()).add_session(
        user_id=account.id,
        token_hash=token_hash,
        device_info="Test",
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )


async def add_profile(
    uow: UnitOfWork, centre: Tenant, name: str = "Name", account=None, **fields
) -> Profile:
    account = await add_account(uow, centre, full_name=name, **(account or {}))
    return await uow.profiles(Scope.centre(centre.id)).create(
        account, **{"status": ProfileStatus.ACTIVE, "gender": Gender.FEMALE, **fields}
    )


async def add_row(uow: UnitOfWork, model: type[Base], **fields) -> None:
    """Save a record whose area has no store yet."""
    if isinstance(uow, ZohoUnitOfWork):
        await ZohoTable(uow._client, model, uow._undo).insert(fields)
    else:
        uow._session.add(model(**fields))
        await uow._session.flush()


async def count_rows(uow: UnitOfWork, model: type[Base]) -> int:
    if isinstance(uow, ZohoUnitOfWork):
        return await ZohoTable(uow._client, model, uow._undo).count({})
    return await uow._session.scalar(select(func.count()).select_from(model))


async def add_claim(
    uow: UnitOfWork, member: User, plan: MembershipPlanTemplate, **fields
) -> PaymentClaim:
    return await uow.payments(Scope.centre(member.tenant_id)).add(
        member, plan_template_id=plan.id, price_inr=plan.base_price_inr, **fields
    )


async def add_block(uow: UnitOfWork, blocker: Profile, blocked: Profile) -> None:
    safety = uow.safety(Scope.centre(blocker.tenant_id))
    await safety.add_block(blocker.user, blocked.user)


async def add_interest(
    uow: UnitOfWork,
    sender: Profile,
    recipient: Profile,
    status: ShortlistStatus = ShortlistStatus.ACCEPTED,
) -> Shortlist:
    return await uow.interests(Scope.centre(sender.tenant_id)).create(
        tenant_id=sender.tenant_id,
        from_profile_id=sender.id,
        to_profile_id=recipient.id,
        status=status,
    )


async def add_plan(uow: UnitOfWork, **fields) -> MembershipPlanTemplate:
    return await uow.plans(Scope.all_centres()).create_plan(
        **{
            "name": f"Plan {uuid.uuid4().hex[:6]}",
            "duration_months": 3,
            "base_price_inr": Decimal("999.50"),
            **fields,
        }
    )


async def add_membership(
    uow: UnitOfWork, member: User, plan: MembershipPlanTemplate, **fields
) -> MemberSubscription:
    now = datetime.now(UTC)
    return await uow.plans(Scope.centre(member.tenant_id)).create_membership(
        **{
            "user_id": member.id,
            "tenant_id": member.tenant_id,
            "plan_template_id": plan.id,
            "price_paid_inr": plan.base_price_inr,
            "starts_at": now,
            "expires_at": now + timedelta(days=90),
            **fields,
        }
    )
