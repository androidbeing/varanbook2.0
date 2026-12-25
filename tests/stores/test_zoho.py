"""How the Data Store version signs in, copes with trouble and keeps values."""

import asyncio
import json
import os
import subprocess
import sys
import uuid
from datetime import UTC, date, datetime, time
from decimal import Decimal

import httpx
import pytest
import sqlalchemy as sa

from app.config import Settings
from app.database import Base
from app.models.membership_plan import MembershipPlanTemplate
from app.models.profile import Gender, Profile
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.stores import NotStorable, NotUnique, Scope, Unavailable
from app.stores.zoho import client as client_module
from app.stores.zoho.client import CatalystError
from app.stores.zoho.schema import (
    KEYS,
    UNIQUE_VARCHAR_LIMIT,
    column_for,
    decode,
    encode,
    tables,
)
from app.stores.zoho.table import UndoLog, Unsearchable, ZohoTable, literal
from app.stores.zoho.unit_of_work import ZohoUnitOfWork, zoho_unit_of_work
from scripts.catalyst.probe import prepare, probe
from scripts.catalyst.setup import set_up
from tests.stores.builders import (
    add_account,
    add_centre,
    add_interest,
    add_profile,
    add_session,
)
from tests.stores.fake_catalyst import FakeCatalyst, refusal


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(client_module, "_FIRST_WAIT", 0)


# ── Connection ────────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_signs_in_once_for_many_calls(catalyst: FakeCatalyst):
    client = catalyst.client()
    await asyncio.gather(*(client.call("GET", "/table") for _ in range(5)))
    assert catalyst.tokens == 1


@pytest.mark.asyncio
async def test_signs_in_again_when_the_token_is_withdrawn(catalyst: FakeCatalyst):
    client = catalyst.client()
    catalyst.answers = [refusal(401, "AUTHENTICATION_FAILURE")]
    assert await client.call("GET", "/table")
    assert catalyst.tokens == 2

    catalyst.answers = [refusal(401, "NO_ACCESS"), refusal(401, "NO_ACCESS")]
    with pytest.raises(CatalystError):
        await client.call("GET", "/table")


@pytest.mark.asyncio
async def test_wrong_keys_are_reported(catalyst: FakeCatalyst):
    client = catalyst.client()
    client._http = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json={"error": "invalid_client"})
        )
    )
    with pytest.raises(Unavailable, match="invalid_client"):
        await client.call("GET", "/table")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "trouble",
    [
        refusal(429, "TOO_MANY_REQUESTS"),
        refusal(500, "INTERNAL_SERVER_ERROR"),
        httpx.ConnectError("no route"),
        httpx.ReadTimeout("slow"),
    ],
)
async def test_tries_again_and_then_gives_up(catalyst: FakeCatalyst, trouble):
    client = catalyst.client()
    catalyst.answers = [trouble] * 3
    assert await client.call("GET", "/table")
    catalyst.answers = [trouble] * 4
    with pytest.raises(Unavailable):
        await client.call("GET", "/table")


@pytest.mark.asyncio
async def test_a_lost_answer_does_not_save_twice(catalyst: FakeCatalyst):
    def save_but_lose_the_answer(save):
        save()
        raise httpx.ReadTimeout("slow")

    async with zoho_unit_of_work(catalyst.client()) as uow:
        catalyst.answers = [save_but_lose_the_answer]
        centre = await add_centre(uow)
        await uow.centres(Scope.all_centres()).update(centre, name="Renamed")
    assert [row["name"] for row in catalyst.rows("tenants")] == ["Renamed"]


@pytest.mark.asyncio
async def test_a_save_that_never_arrived_is_reported(catalyst: FakeCatalyst):
    with pytest.raises(Unavailable):
        async with zoho_unit_of_work(catalyst.client()) as uow:
            catalyst.answers = [httpx.ReadTimeout("slow")]
            await add_centre(uow)
    assert catalyst.rows("tenants") == []


# ── Saving together ───────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_failed_work_is_taken_back(catalyst: FakeCatalyst):
    async with zoho_unit_of_work(catalyst.client()) as uow:
        kept = await add_centre(uow, name="Before", castes=["Iyer"])
    before = catalyst.rows("tenants")

    with pytest.raises(RuntimeError):
        async with zoho_unit_of_work(catalyst.client()) as uow:
            centres = uow.centres(Scope.all_centres())
            centre = await centres.get(kept.id)
            await centres.update(centre, name="After", castes=None)
            await add_account(uow, await add_centre(uow))
            raise RuntimeError

    assert catalyst.rows("tenants") == before
    assert catalyst.rows("users") == []


@pytest.mark.asyncio
async def test_duplicate_reported_as_text_is_recognised(catalyst: FakeCatalyst):
    async with zoho_unit_of_work(catalyst.client()) as uow:
        catalyst.answers = [
            refusal(400, "ZCQL QUERY ERROR", "Duplicate value for slug. Please ...")
        ]
        with pytest.raises(NotUnique):
            await add_centre(uow)


@pytest.mark.asyncio
async def test_many_sessions_end_and_come_back_on_failure(catalyst: FakeCatalyst):
    async with zoho_unit_of_work(catalyst.client()) as uow:
        user = await add_account(uow, await add_centre(uow))
        for number in range(301):
            await add_session(uow, user, f"hash-{number}")

    def ended() -> int:
        return sum(row["is_revoked"] for row in catalyst.rows("refresh_tokens"))

    with pytest.raises(Unavailable):
        async with zoho_unit_of_work(catalyst.client()) as uow:
            accounts = uow.accounts(Scope.all_centres())
            await accounts.end_all_sessions(user.id)
            assert ended() == 301
            raise Unavailable
    assert ended() == 0


@pytest.mark.asyncio
async def test_a_failed_deletion_brings_everything_back(catalyst: FakeCatalyst):
    async with zoho_unit_of_work(catalyst.client()) as uow:
        centre = await add_centre(uow)
        one, two = await add_profile(uow, centre), await add_profile(uow, centre)
        await add_interest(uow, one, two)
        await uow.profiles(Scope.centre(centre.id)).save_preference(one, age_min=20)

    def everything() -> dict:
        return {
            table: sorted(
                [
                    {k: v for k, v in r.items() if k != "ROWID"}
                    for r in catalyst.rows(table)
                ],
                key=lambda r: r["id"],
            )
            for table in tables()
        }

    before = everything()
    with pytest.raises(RuntimeError):
        async with zoho_unit_of_work(catalyst.client()) as uow:
            await uow.accounts(Scope.all_centres()).delete(one.user)
            assert [r["id"] for r in catalyst.rows("profiles")] == [str(two.id)]
            assert catalyst.rows("shortlists") == []
            raise RuntimeError
    assert everything() == before


@pytest.mark.asyncio
async def test_a_profile_without_an_account_is_never_shown(catalyst: FakeCatalyst):
    async with zoho_unit_of_work(catalyst.client()) as uow:
        centre = await add_centre(uow)
        profile = await add_profile(uow, centre)
        staff = await add_account(uow, centre, role=UserRole.ADMIN)
        catalyst._db.execute("DELETE FROM users WHERE id = ?", [str(profile.user_id)])
        profiles = uow.profiles(Scope.centre(centre.id))
        assert await profiles.get(profile.id) is None
        assert (await profiles.browse(staff, page=1, page_size=9))[0] == []


# ── Queries ───────────────────────────────────────────────────────────────────
def test_values_in_queries_are_quoted():
    assert literal("O'Brien") == "'O''Brien'"
    assert literal("தமிழ்") == "'தமிழ்'"
    assert (literal(True), literal(5), literal(None)) == ("true", "5", "NULL")
    for value in ("a\\", "a\nb", "a\0"):
        with pytest.raises(Unsearchable):
            literal(value)


def test_condition_limit(catalyst: FakeCatalyst):
    users = ZohoTable(catalyst.client(), User, UndoLog())
    six = ("email", "phone", "full_name", "is_active", "is_verified", "fcm_token")
    with pytest.raises(ValueError, match="5 conditions"):
        users.where(dict.fromkeys(six))


# ── Values and tables ─────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "column, value, stored",
    [
        (User.__table__.c.id, uuid.UUID(int=1), str(uuid.UUID(int=1))),
        (Tenant.__table__.c.castes, ["ஐயர்", "😀"], '["ஐயர்", "\\ud83d\\ude00"]'),
        (Tenant.__table__.c.is_active, False, False),
        (
            User.__table__.c.last_login_at,
            datetime(2026, 12, 24, 2, 7, 34, tzinfo=UTC),
            "2026-12-24 02:07:34",
        ),
        (
            MembershipPlanTemplate.__table__.c.base_price_inr,
            Decimal("1499.05"),
            149905,
        ),
        (Profile.__table__.c.gender, Gender.FEMALE, "female"),
        (Profile.__table__.c.date_of_birth, date(1999, 1, 31), "1999-01-31"),
        (Profile.__table__.c.time_of_birth, time(6, 45), "06:45:00"),
        (Profile.__table__.c.height_cm, 170, 170),
    ],
)
def test_values_survive(column, value, stored):
    assert encode(column, value) == stored
    # Data Store returns text, and true or false itself in some answers.
    assert not isinstance(stored, bool) or decode(column, stored) == value
    answer = str(stored).lower() if isinstance(stored, bool) else str(stored)
    assert decode(column, answer) == value


def test_values_that_would_be_damaged_are_refused():
    tenants = Tenant.__table__.c
    with pytest.raises(NotStorable, match="emoji"):
        encode(tenants.name, "Centre 😀")
    with pytest.raises(NotStorable, match="at most 200"):
        encode(tenants.name, "x" * 201)
    with pytest.raises(NotStorable, match="at most 10000"):
        encode(tenants.address, "x" * 10_001)
    with pytest.raises(NotStorable, match="paise"):
        encode(MembershipPlanTemplate.__table__.c.base_price_inr, Decimal("1.005"))


def test_every_uniqueness_rule_is_kept():
    for table in Base.metadata.sorted_tables:
        groups = [list(i.columns) for i in table.indexes if i.unique] + [
            list(c.columns)
            for c in table.constraints
            if isinstance(c, sa.UniqueConstraint)
        ]
        for columns in groups:
            kept = len(columns) == 1 and column_for(columns[0]).unique
            by_key = table.name in KEYS and KEYS[table.name].column.unique
            assert kept or by_key, (table.name, [c.name for c in columns])


def test_unique_varchar_columns_fit_in_each_table():
    for name, columns in tables().items():
        unique = [c.name for c in columns if c.unique and c.data_type == "varchar"]
        assert len(unique) <= UNIQUE_VARCHAR_LIMIT, (name, unique)


def test_phone_numbers_are_compared_by_their_digits():
    key = KEYS["users"].value
    assert key({"phone": "+91 91000-00009"}) == key({"phone": "919100000009"})
    assert key({"phone": None}) is key({"phone": "none"}) is None
    with pytest.raises(NotStorable):
        key({"phone": "9" * 19})


def test_ended_memberships_do_not_block_a_new_one():
    row = {"user_id": "u", "tenant_id": "t", "status": "active"}
    key = KEYS["member_subscriptions"].value
    assert key(row) == "u|t"
    assert key({**row, "status": "expired"}) is None


# ── Scripts ───────────────────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_setup_creates_what_is_missing_once(capsys):
    catalyst = FakeCatalyst(with_tables=False)
    client = catalyst.client()

    assert not await set_up(client, apply=False)
    assert catalyst.columns == {}
    assert await set_up(client, apply=True)
    assert {n: list(c) for n, c in catalyst.columns.items()} == {
        n: [c.name for c in columns] for n, columns in tables().items()
    }
    catalyst.requests.clear()
    assert await set_up(client, apply=True)
    assert {r.method for r in catalyst.requests} == {"GET"}

    # A wrong column is reported and left alone.
    catalyst.columns["users"]["email"]["is_unique"] = "false"
    capsys.readouterr()
    assert not await set_up(client, apply=True)
    assert "users.email: must be unique" in capsys.readouterr().out


@pytest.mark.asyncio
async def test_probe_cleans_up():
    catalyst = FakeCatalyst(with_tables=False)
    client = catalyst.client()
    await prepare(client)
    assert await probe(client)
    assert catalyst.rows("zz_probe") == []


@pytest.mark.asyncio
async def test_a_unit_of_work_asks_once_until_something_changes(catalyst):
    centres = ZohoUnitOfWork(catalyst.client()).centres(Scope.all_centres())
    centre = await centres.create(
        name="Centre",
        slug="centre",
        contact_person="Ravi",
        contact_email="c@example.com",
        contact_number="+919876543210",
    )
    asked = len(catalyst.requests)
    first, second = await centres.get(centre.id), await centres.get(centre.id)
    assert len(catalyst.requests) == asked + 1
    assert first is not second
    await centres.update(first, name="Renamed")
    assert (await centres.get(centre.id)).name == "Renamed"


@pytest.mark.asyncio
async def test_a_used_up_allowance_is_not_tried_again(catalyst):
    catalyst.answers = [refusal(400, "FREE_USAGE_LIMIT_REACHED", "Please pay")]
    with pytest.raises(Unavailable, match="allowance"):
        await catalyst.client().query("SELECT * FROM users")
    assert len(catalyst.requests) == 1


# ── Settings ──────────────────────────────────────────────────────────────────
def test_zoho_needs_its_keys_and_keeps_test_and_real_members_apart():
    basics = {
        "_env_file": None,
        "SECRET_KEY": "x" * 32,
        "DATABASE_URL": "",
        "DATA_BACKEND": "zoho",
    }
    keys = {
        name: "x"
        for name in (
            "ZOHO_CLIENT_ID",
            "ZOHO_CLIENT_SECRET",
            "ZOHO_REFRESH_TOKEN",
            "CATALYST_PROJECT_ID",
        )
    }
    with pytest.raises(ValueError, match="ZOHO_REFRESH_TOKEN"):
        Settings(**{**basics, **keys, "ZOHO_REFRESH_TOKEN": "", "APP_ENV": "staging"})
    for app, catalyst in (("production", "Development"), ("staging", "Production")):
        with pytest.raises(ValueError, match="apart"):
            Settings(**basics, **keys, APP_ENV=app, CATALYST_ENVIRONMENT=catalyst)
    Settings(**basics, **keys, APP_ENV="production", CATALYST_ENVIRONMENT="Production")
    settings = Settings(**basics, **keys, APP_ENV="development")
    assert (settings.DATA_BACKEND, settings.DATABASE_URL) == ("zoho", None)


def test_postgres_needs_its_address(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(_env_file=None, SECRET_KEY="x" * 32, DATA_BACKEND="postgres")


def test_the_server_loads_without_a_database_address():
    """In a process of its own, as the engine is made when the code is loaded."""
    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
    keys = ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN")
    env |= {f"ZOHO_{key}": "x" for key in keys}
    env |= {"CATALYST_PROJECT_ID": "1", "DATA_BACKEND": "zoho", "DATABASE_URL": ""}
    code = "import lambda_handler, app.database as d; assert d.engine is None"
    subprocess.run([sys.executable, "-c", code], env=env, check=True)


@pytest.mark.asyncio
async def test_no_secret_or_member_detail_is_logged(catalyst: FakeCatalyst, capsys):
    client = catalyst.client()
    catalyst.answers = [refusal(500, "X", "value priya@example.com")] * 4
    with pytest.raises(Unavailable):
        await client.query("SELECT * FROM users WHERE email = 'priya@example.com'")
    printed = capsys.readouterr().out
    assert "catalyst_call_failed" in printed
    assert "priya" not in printed and "token-1" not in printed
    assert json.loads(catalyst.requests[0].content)["query"]
