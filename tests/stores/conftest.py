import pytest

from app.stores import UnitOfWork
from app.stores.postgres.unit_of_work import PostgresUnitOfWork


@pytest.fixture
def uow(db) -> UnitOfWork:
    return PostgresUnitOfWork(db)
