import pytest

from app.stores import UnitOfWork
from app.stores.postgres.unit_of_work import PostgresUnitOfWork
from app.stores.zoho.unit_of_work import ZohoUnitOfWork
from tests.stores.fake_catalyst import FakeCatalyst


@pytest.fixture
def catalyst() -> FakeCatalyst:
    return FakeCatalyst()


@pytest.fixture(params=["sql", "zoho"])
def uow(request) -> UnitOfWork:
    """Every store test runs on each version of the stores."""
    if request.param == "sql":
        return PostgresUnitOfWork(request.getfixturevalue("db"))
    return ZohoUnitOfWork(request.getfixturevalue("catalyst").client())
