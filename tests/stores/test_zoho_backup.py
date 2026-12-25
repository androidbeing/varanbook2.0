"""A copy of Data Store, and putting it into an empty project."""

import re
import stat
from datetime import date, datetime

import pytest

from app.models.audit_log import AuditLog
from app.stores.zoho import table as table_module
from app.stores.zoho.unit_of_work import ZohoUnitOfWork
from scripts.catalyst import backup
from scripts.catalyst.backup import back_up, read
from scripts.catalyst.first_records import add_first_records
from scripts.catalyst.restore import restore
from scripts.catalyst.seed_invented import fill
from tests.stores.builders import (
    add_account,
    add_block,
    add_centre,
    add_membership,
    add_plan,
    add_profile,
    add_row,
)
from tests.stores.fake_catalyst import FakeCatalyst

pytestmark = pytest.mark.asyncio


def content(catalyst: FakeCatalyst) -> dict[str, list[dict]]:
    """Every table in its order, without the numbers that Zoho gives."""
    return {
        table: [
            {k: v for k, v in row.items() if k != "ROWID"}
            for row in sorted(catalyst.rows(table), key=lambda row: row["ROWID"])
        ]
        for table in catalyst.columns
    }


@pytest.fixture
async def filled(catalyst, monkeypatch) -> FakeCatalyst:
    monkeypatch.setenv("SUPERADMIN_EMAIL", "owner@example.com")
    monkeypatch.setenv("SUPERADMIN_PASSWORD", "Strong@Pass1")
    client = catalyst.client()
    await add_first_records(client, apply=True)
    await fill(client, members=60)
    uow = ZohoUnitOfWork(client)
    centre = await add_centre(uow, name="வரன் மையம்", castes=["ஐயர்", "O'Brien"])
    anu = await add_profile(uow, centre, "Anu", date_of_birth=date(1999, 1, 31))
    ravi = await add_profile(uow, centre, "Ravi", account={"is_active": False})
    await add_account(uow, centre, phone="+919100000001", last_login_at=None)
    await add_block(uow, anu, ravi)
    plan = await add_plan(uow, duration_months=9)
    await add_membership(uow, anu.user, plan, expires_at=datetime(2027, 1, 1))
    await add_row(uow, AuditLog, action="post:/x", payload={"smile": "😀"})
    return catalyst


async def test_a_restored_copy_is_the_same(filled, tmp_path, monkeypatch):
    monkeypatch.setattr(table_module, "PAGE_LIMIT", 25)
    file = tmp_path / "a.varanbook-backup"
    filled.requests.clear()
    counts = await back_up(filled.client(), file)
    assert all(b"SELECT" in request.content for request in filled.requests)
    assert (counts["users"], counts["profiles"]) == (64, 62)
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    assert [path.name for path in tmp_path.iterdir()] == [file.name]

    empty = FakeCatalyst()
    assert not await restore(empty.client(), read(file), apply=False)
    assert empty.rows("users") == []
    assert await restore(empty.client(), read(file), apply=True)
    assert content(empty) == content(filled)


async def test_a_project_with_records_is_refused(filled, tmp_path, capsys):
    file = tmp_path / "a.varanbook-backup"
    await back_up(filled.client(), file)
    before = content(filled)
    assert not await restore(filled.client(), read(file), apply=True)
    assert "already has records" in capsys.readouterr().out

    other = FakeCatalyst()
    await add_centre(ZohoUnitOfWork(other.client()))
    assert not await restore(other.client(), read(file), apply=True, resume=True)
    assert "not in the copy" in capsys.readouterr().out
    assert (len(other.rows("tenants")), other.rows("users")) == (1, [])
    assert content(filled) == before


async def test_a_restore_that_stopped_can_continue(filled, tmp_path):
    file = tmp_path / "a.varanbook-backup"
    await back_up(filled.client(), file)
    empty, rows = FakeCatalyst(), read(file)
    first = {name: some[: len(some) // 2] for name, some in rows.items()}
    assert await restore(empty.client(), first, apply=True)
    assert await restore(empty.client(), rows, apply=True, resume=True)
    assert content(empty) == content(filled)


async def test_a_copy_that_failed_leaves_no_file(filled, tmp_path):
    client = filled.client()
    filled.columns.pop("tenants")
    filled._db.execute("DROP TABLE tenants")
    with pytest.raises(Exception, match="tenants"):
        await back_up(client, tmp_path / "a.varanbook-backup")
    assert list(tmp_path.iterdir()) == []


async def test_a_damaged_copy_is_noticed(filled, tmp_path):
    file = tmp_path / "a.varanbook-backup"
    await back_up(filled.client(), file)
    whole = file.read_bytes()
    file.write_bytes(whole[: len(whole) // 2])
    with pytest.raises(ValueError, match="cannot be read"):
        read(file)
    with pytest.raises(FileExistsError):
        await back_up(filled.client(), file)


async def test_the_command_names_each_copy_by_its_time(filled, tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "get_client", filled.client)
    monkeypatch.setattr("sys.argv", ["backup", str(tmp_path)])
    await backup.main()
    [file] = tmp_path.iterdir()
    assert re.fullmatch(r"varanbook-[\d-]{17}\.varanbook-backup", file.name)
    assert len(read(file)["users"]) == 64

    monkeypatch.setattr("sys.argv", ["backup", str(tmp_path / "missing")])
    with pytest.raises(SystemExit, match="no folder"):
        await backup.main()
