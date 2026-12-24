"""Records made through the stores, so they exist in whichever is tested."""

import uuid
from datetime import UTC, datetime, timedelta

from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.stores import Scope, UnitOfWork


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
