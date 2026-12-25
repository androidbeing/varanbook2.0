"""The records that an empty project needs before the first centre can join."""

import os
from decimal import Decimal
from typing import Any

import bcrypt
from pydantic import ValidationError

from app.models.user import User, UserRole
from app.schemas.user import UserCreate
from app.stores.base import NotUnique, Scope
from app.stores.zoho.client import CatalystClient
from app.stores.zoho.table import UndoLog, ZohoTable
from app.stores.zoho.unit_of_work import ZohoUnitOfWork

EVERYONE = Scope.all_centres()

# As in the SQL database, from migrations 008 and 010.
PLANS: tuple[dict[str, Any], ...] = (
    {
        "name": "Silver",
        "tagline": "Start your search",
        "duration_months": 3,
        "base_price_inr": Decimal("599.00"),
        "description": "A 3-month starter membership to explore profiles and make "
        "your first connections.",
        "features": [
            "Browse unlimited profiles",
            "Send up to 10 interest requests",
            "Email match alerts",
            "Basic profile visibility",
        ],
        "max_interests": 10,
        "sort_order": 1,
    },
    {
        "name": "Gold",
        "tagline": "Grow your connections",
        "duration_months": 6,
        "base_price_inr": Decimal("999.00"),
        "description": "A 6-month membership for dedicated search with enhanced "
        "visibility and more connection opportunities.",
        "features": [
            "Browse unlimited profiles",
            "Send up to 30 interest requests",
            "Priority email & WhatsApp alerts",
            "Enhanced profile badge",
            "Horoscope matching access",
        ],
        "max_interests": 30,
        "sort_order": 2,
    },
    {
        "name": "Platinum",
        "tagline": "Your complete journey",
        "duration_months": 12,
        "base_price_inr": Decimal("1699.00"),
        "description": "Our premium 1-year membership for the complete matrimonial "
        "journey with all features unlocked.",
        "features": [
            "Browse unlimited profiles",
            "Unlimited interest requests",
            "Priority support",
            "Premium profile badge",
            "Horoscope matching access",
            "Contact details access",
            "Dedicated relationship manager",
        ],
        "max_interests": None,  # no limit
        "sort_order": 3,
    },
)


async def add_first_records(client: CatalystClient, *, apply: bool) -> bool:
    """
    Add what is missing, or say what it is. Return whether everything is there.

    Nothing that exists is changed, so prices and passwords set later are kept.
    """
    uow = ZohoUnitOfWork(client)
    plans_ready = await _add_plans(uow, apply=apply)
    return await _add_admin(client, uow, apply=apply) and plans_ready


async def _add_plans(uow: ZohoUnitOfWork, *, apply: bool) -> bool:
    ready = True
    store = uow.plans(EVERYONE)
    for plan in PLANS:
        # By length, as the name may have been changed and a length may not.
        if await store.find_plan_lasting(plan["duration_months"]):
            continue
        if apply:
            try:
                await store.create_plan(**plan)
            except NotUnique:
                print(f"plan {plan['name']}: another plan has this name")
                ready = False
            else:
                print(f"plan {plan['name']}: added")
        else:
            print(f"plan {plan['name']}: missing")
            ready = False
    return ready


async def _add_admin(
    client: CatalystClient, uow: ZohoUnitOfWork, *, apply: bool
) -> bool:
    if await ZohoTable(client, User, UndoLog()).find(role=UserRole.SUPER_ADMIN):
        return True
    if not apply:
        print("admin: missing")
        return False
    # The repository is public, so there is no default password.
    try:
        admin = UserCreate(
            email=os.getenv("SUPERADMIN_EMAIL", ""),
            password=os.getenv("SUPERADMIN_PASSWORD", ""),
            full_name=os.getenv("SUPERADMIN_NAME", "Platform Admin"),
        )
    except ValidationError as exc:
        # Only the reasons, as the full error repeats the password.
        for error in exc.errors():
            print(f"admin: SUPERADMIN_{str(error['loc'][0]).upper()}: {error['msg']}")
        return False
    try:
        await uow.accounts(EVERYONE).create(
            email=admin.email,
            hashed_password=bcrypt.hashpw(
                admin.password.encode(), bcrypt.gensalt(12)
            ).decode(),
            full_name=admin.full_name,
            role=UserRole.SUPER_ADMIN,
            is_active=True,
            is_verified=True,
        )
    except NotUnique:
        print("admin: SUPERADMIN_EMAIL already belongs to someone else")
        return False
    print("admin: added")
    return True
