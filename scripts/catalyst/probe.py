"""
Check the things about Data Store that its documentation leaves open.

It uses invented values in a table of its own, `zz_probe`, and removes its rows.
Run it on the test project only:

    python -m scripts.catalyst.probe
"""

import asyncio
import sys
import uuid

from app.stores.base import NotUnique
from app.stores.zoho.client import CatalystClient, CatalystError, get_client
from app.stores.zoho.schema import Column
from app.stores.zoho.table import literal
from scripts.catalyst.setup import column_body

TABLE = "zz_probe"
COLUMNS = [
    Column("label", "varchar", 100, mandatory=True, unique=True),
    Column("maybe", "varchar", 100, unique=True),
    Column("flag", "boolean"),
    Column("moment", "datetime"),
    Column("amount", "bigint"),
    Column("note", "text"),
    # Beside two unique varchar columns, as in the users table.
    Column("number", "bigint", unique=True),
]


async def prepare(client: CatalystClient) -> None:
    existing = {t["table_name"]: t for t in await client.call("GET", "/table") or []}
    table = existing.get(TABLE)
    if table is None:
        table = await client.call(
            "POST", "/table", json={"table_name": TABLE}, repeatable=False
        )
    path = f"/table/{table['table_id']}/column"
    found = {c["column_name"] for c in await client.call("GET", path) or []}
    if missing := [column for column in COLUMNS if column.name not in found]:
        await client.call(
            "POST",
            path,
            json=[column_body(column) for column in missing],
            repeatable=False,
        )


async def probe(client: CatalystClient) -> bool:
    run = uuid.uuid4().hex[:8]
    added: list[str] = []
    results: list[bool] = []

    def report(question: str, passed: bool, seen: object = "") -> None:
        results.append(passed)
        print(f"{'pass' if passed else 'FAIL'}  {question}  {seen}")

    async def add(label: str, **values) -> dict:
        [row] = await client.call(
            "POST",
            f"/table/{TABLE}/row",
            json=[{"label": f"{run} {label}", **values}],
            repeatable=False,
        )
        # A saved row has it as a number, but a found row as text.
        added.append(str(row["ROWID"]))
        return row

    async def find(condition: str, rest: str = "") -> list[dict]:
        rows = await client.query(f"SELECT * FROM {TABLE} WHERE {condition}{rest}")
        return [row[TABLE] for row in rows]

    try:
        first = await add(
            "O'Brien",
            flag=False,
            moment="2026-12-24 02:07:34",
            amount=149900,
            note="தமிழ்",
        )
        found = await find(f"label = {literal(f"{run} O'Brien")}")
        report("A quote in a search is doubled", len(found) == 1)
        row = found[0] if found else first
        report(
            "False is returned as false",
            str(row["flag"]).lower() == "false",
            repr(row["flag"]),
        )
        report(
            "A date and time comes back unchanged",
            str(row["moment"])[:19] == "2026-12-24 02:07:34",
            repr(row["moment"]),
        )
        report("Paise are exact", int(row["amount"]) == 149900, repr(row["amount"]))
        report("Tamil is kept", row["note"] == "தமிழ்")
        hits = await find(f"label = {literal(f"{run} O'Brien")} AND flag = false")
        report("A search on false works", len(hits) == 1)

        try:
            await add("O'Brien")
            report("A repeated unique value is refused", False)
        except NotUnique:
            report("A repeated unique value is refused", True)
        except CatalystError as exc:
            report("A repeated unique value is refused", False, exc)

        try:
            await add("blank 1")
            await add("blank 2")
            report("Many rows may leave a unique field blank", True)
        except (NotUnique, CatalystError) as exc:
            report("Many rows may leave a unique field blank", False, repr(exc))

        await client.call(
            "PATCH",
            f"/table/{TABLE}/row",
            json=[{"ROWID": added[0], "note": None}],
        )
        [row] = await find(f"ROWID = {added[0]}")
        report("A field can be emptied", row["note"] is None, repr(row["note"]))

        page = await find(
            f"ROWID IN ({', '.join(added)})", " ORDER BY ROWID LIMIT 0, 1"
        )
        report(
            "The first page starts at 0",
            [r["ROWID"] for r in page] == added[:1],
        )

        try:
            await add("number 1", number=919100000001)
            await add("number 2", number=919100000002)
            report("Different unique numbers are accepted", True)
            await add("number 3", number=919100000002)
            report("A repeated unique number is refused", False)
        except NotUnique:
            report("A repeated unique number is refused", True)
        except CatalystError as exc:
            report("Unique numbers work", False, exc)

        mine = f"ROWID IN ({', '.join(added)})"
        await client.call(
            "PATCH",
            f"/table/{TABLE}/row",
            json=[{"ROWID": rowid, "flag": True} for rowid in added],
        )
        changed = await find(f"{mine} AND flag = true")
        report("Many rows change in one call", len(changed) == len(added))
        blank = await find(f"{mine} AND moment IS NULL")
        report("A search for blank works", len(blank) == len(added) - 1, len(blank))
        await client.call(
            "PATCH",
            f"/table/{TABLE}/row",
            json=[{"ROWID": added[0], "amount": 2}, {"ROWID": added[1], "amount": 1}],
        )
        ordered = await find(
            f"ROWID IN ({', '.join(added[:2])})", " ORDER BY amount, ROWID LIMIT 0, 300"
        )
        report(
            "Sorting by a field and then ROWID works",
            [r["ROWID"] for r in ordered] == [added[1], added[0]],
        )

        late = await find(f"{mine} AND moment >= '2026-12-24 02:07:34'")
        later = await find(f"{mine} AND moment >= '2026-12-24 02:07:35'")
        report("Moments can be compared", (len(late), len(later)) == (1, 0))
        early = await find(f"{mine} AND moment < '2026-12-24 02:07:34'")
        earlier = await find(f"{mine} AND moment < '2026-12-24 02:07:35'")
        # Rows with no moment must not count as early.
        report("Only earlier moments are found", (len(early), len(earlier)) == (0, 1))
        both = f"ROWID IN ({', '.join(added[:2])})"
        latest = await find(both, " ORDER BY ROWID DESC LIMIT 0, 300")
        report("Newest first works", [r["ROWID"] for r in latest] == added[1::-1])
        rest = await find(f"{both} AND label NOT IN ({literal(f'{run} blank 1')})")
        report("NOT IN works", [r["ROWID"] for r in rest] == added[:1], len(rest))
        many = ", ".join(literal(str(uuid.uuid4())) for _ in range(300))
        rest = await find(f"{both} AND label NOT IN ({many})")
        report("A list of 300 values is accepted", len(rest) == 2, len(rest))

        photo = "profile_photo/abc/2026/a_1.jpg"
        await client.call(
            "PATCH",
            f"/table/{TABLE}/row",
            json=[{"ROWID": added[0], "note": f'["x", "{photo}"]'}],
        )
        for name, condition in (
            ("LIKE finds part of a long text", f"note LIKE '*{photo}*'"),
            ("LIKE does not find other text", "note LIKE '*profile_photo/abd*'"),
            ("= works on a long text", f'note = \'["x", "{photo}"]\''),
        ):
            hits = await find(f"{both} AND {condition}")
            expected = 0 if "not" in name.split() else 1
            report(name, len(hits) == expected, len(hits))

        spare = [str((await add(f"spare {n}"))["ROWID"]) for n in range(2)]
        await client.call(
            "DELETE", f"/table/{TABLE}/row", params={"ids": ",".join(spare)}
        )
        left = await find(f"ROWID IN ({', '.join(spare)})")
        report("Many rows are deleted in one call", left == [], len(left))
        if not left:
            del added[-2:]
        counted = await client.query(
            f"SELECT flag, COUNT(ROWID) FROM {TABLE} GROUP BY flag"
        )
        report(
            "Counts are named COUNT(ROWID)",
            bool(counted) and "COUNT(ROWID)" in counted[0].get(TABLE, {}),
            counted[:1],
        )
    finally:
        for rowid in added:
            await client.call("DELETE", f"/table/{TABLE}/row/{rowid}")
    return all(results)


async def main() -> int:
    client = get_client()
    try:
        await prepare(client)
        return 0 if await probe(client) else 1
    finally:
        await client.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
