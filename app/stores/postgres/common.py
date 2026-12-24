"""stores/postgres/common.py – Helpers for the SQL stores."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.stores.base import NotUnique


async def flush_unique(session: AsyncSession) -> None:
    """Send pending changes, turning a refused value into NotUnique."""
    try:
        await session.flush()
    except IntegrityError as exc:
        # Inside a savepoint, leaving it undoes the changes.
        if not session.in_nested_transaction():
            await session.rollback()
        raise NotUnique from exc
