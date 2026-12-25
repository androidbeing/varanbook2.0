"""
stores – The only part of the server that talks to the database.

Request handlers take `uow: Annotated[UnitOfWork, Depends(get_uow)]`. Code that
runs outside a request uses `async with open_uow() as uow`.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import AsyncSessionLocal, engine, get_db
from app.stores.base import (
    NotStorable,
    NotUnique,
    OutsideScope,
    Scope,
    Unavailable,
)
from app.stores.interfaces import UnitOfWork
from app.stores.postgres.unit_of_work import PostgresUnitOfWork
from app.stores.zoho.client import close_client, get_client
from app.stores.zoho.repair import repair_members
from app.stores.zoho.unit_of_work import zoho_unit_of_work

__all__ = [
    "NotStorable",
    "NotUnique",
    "OutsideScope",
    "Scope",
    "Unavailable",
    "UnitOfWork",
    "connect",
    "disconnect",
    "get_uow",
    "open_uow",
    "repair",
]


def _on_zoho() -> bool:
    return get_settings().DATA_BACKEND == "zoho"


async def get_uow(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AsyncGenerator[UnitOfWork, None]:
    """
    Give a request its unit of work.

    On SQL it shares the request's `get_db` session, so handlers whose calls have
    only partly moved here still save everything together.
    """
    if _on_zoho():
        async with zoho_unit_of_work(get_client()) as uow:
            yield uow
    else:
        yield PostgresUnitOfWork(db)


async def connect() -> None:
    """Raise an error if the database cannot be reached."""
    if _on_zoho():
        await get_client().query("SELECT ROWID FROM tenants LIMIT 0, 1")
        return
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))


async def disconnect() -> None:
    if _on_zoho():
        await close_client()
    else:
        await engine.dispose()


@asynccontextmanager
async def open_uow() -> AsyncGenerator[UnitOfWork, None]:
    """Open a unit of work outside a request."""
    if _on_zoho():
        async with zoho_unit_of_work(get_client()) as uow:
            yield uow
        return
    async with AsyncSessionLocal.begin() as session:
        yield PostgresUnitOfWork(session)


async def repair() -> None:
    """Clean up after a server that stopped midway. SQL databases do it themselves."""
    if _on_zoho():
        async with open_uow() as uow:
            await repair_members(uow)
