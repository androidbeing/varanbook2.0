"""
stores – The only part of the server that talks to the database.

Request handlers take `uow: Annotated[UnitOfWork, Depends(get_uow)]`. Code that
runs outside a request uses `async with open_uow() as uow`.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal, get_db
from app.stores.base import NotUnique, OutsideScope, Scope
from app.stores.interfaces import UnitOfWork
from app.stores.postgres.unit_of_work import PostgresUnitOfWork

__all__ = ["NotUnique", "OutsideScope", "Scope", "UnitOfWork", "get_uow", "open_uow"]


async def get_uow(db: Annotated[AsyncSession, Depends(get_db)]) -> UnitOfWork:
    """
    Give a request its unit of work.

    It shares the request's `get_db` session, so handlers whose calls have only
    partly moved here still save everything together.
    """
    return PostgresUnitOfWork(db)


@asynccontextmanager
async def open_uow() -> AsyncGenerator[UnitOfWork, None]:
    """Open a unit of work outside a request."""
    async with AsyncSessionLocal.begin() as session:
        yield PostgresUnitOfWork(session)
