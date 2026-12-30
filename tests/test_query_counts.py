"""
The number of database queries behind the busiest screens may not grow.

Data Store is reached over the network, so each extra query costs more there.
"""

from contextlib import contextmanager

import pytest
from httpx import AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.shortlist import ShortlistStatus
from tests.conftest import make_tenant
from tests.helpers import connect, join_plan, make_admin, make_member


@contextmanager
def count_queries(db: AsyncSession):
    statements: list[str] = []

    def record(_conn, _cursor, statement, *_args):
        statements.append(statement)

    engine = db.bind.sync_engine
    event.listen(engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", record)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path, most",
    [
        ("/profiles/", 8),
        ("/profiles/{other}", 9),
        ("/shortlists/sent", 3),
        ("/shortlists/received", 3),
        ("/shortlists/sent-interests", 8),
        ("/shortlists/received-interests", 8),
        ("/matches", 10),
        ("/matches/{other}", 14),
        ("/saved", 10),
        ("/messages", 13),
        ("/payments/mine", 6),
    ],
)
async def test_queries_do_not_grow(
    client: AsyncClient, db: AsyncSession, path: str, most: int
):
    tenant = await make_tenant(db)
    me = await make_member(db, tenant, "male")
    others = [await make_member(db, tenant, "female") for _ in range(3)]
    for other in others:
        await connect(db, me, other, ShortlistStatus.SHORTLISTED)
        await connect(db, other, me, ShortlistStatus.SHORTLISTED)
    path = path.format(other=others[0].profile.id)
    # A real request starts with an empty session.
    db.expunge_all()

    with count_queries(db) as queries:
        response = await client.get(path, headers=me.headers)

    assert response.status_code == 200, response.text
    assert len(queries) <= most, "\n\n".join(queries)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path, most",
    [
        ("/centre/today", 13),
        ("/centre/members", 5),
        ("/centre/members/{one}", 11),
        ("/centre/interests", 3),
        ("/centre/staff", 3),
    ],
)
async def test_queries_of_staff_do_not_grow(
    client: AsyncClient, db: AsyncSession, path: str, most: int
):
    tenant = await make_tenant(db)
    staff = await make_admin(db, tenant)
    people = [await make_member(db, tenant, "male") for _ in range(4)]
    for person in people[1:]:
        await connect(db, people[0], person)
        await join_plan(db, person.user)
    path = path.format(one=people[0].profile.id)
    db.expunge_all()

    with count_queries(db) as queries:
        response = await client.get(path, headers=staff)

    assert response.status_code == 200, response.text
    assert len(queries) <= most, "\n\n".join(queries)
