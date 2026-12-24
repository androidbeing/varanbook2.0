"""Finding the centre from the request's header or web address."""

import uuid
from contextlib import asynccontextmanager

import pytest
from starlette.requests import Request

from app.middleware import tenant as middleware
from app.stores.postgres.unit_of_work import PostgresUnitOfWork
from tests.conftest import make_tenant

pytestmark = pytest.mark.asyncio


@pytest.fixture
def resolve(db, monkeypatch: pytest.MonkeyPatch):
    @asynccontextmanager
    async def _open_uow():
        yield PostgresUnitOfWork(db)

    monkeypatch.setattr(middleware, "open_uow", _open_uow)

    async def _resolve(**headers: str):
        scope = {
            "type": "http",
            "path": "/profiles/",
            "headers": [
                (name.replace("_", "-").encode(), value.encode())
                for name, value in headers.items()
            ],
        }
        return await middleware.TenantMiddleware(None)._resolve_tenant(Request(scope))

    return _resolve


async def test_finds_the_centre(resolve, db):
    centre = await make_tenant(db, slug="sharma")
    assert await resolve(x_tenant_id=str(centre.id)) is centre
    assert await resolve(host="sharma.varanbook.in") is centre


async def test_ignores_closed_and_unknown_centres(resolve, db):
    closed = await make_tenant(db, slug="closed", is_active=False)
    assert await resolve(x_tenant_id=str(closed.id)) is None
    assert await resolve(host="closed.varanbook.in") is None
    assert await resolve(x_tenant_id=str(uuid.uuid4())) is None
    assert await resolve(x_tenant_id="not-an-id") is None
    assert await resolve(host="varanbook.in") is None
