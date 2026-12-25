"""
Prepare a Catalyst project for Varanbook, or show what differs.

It adds the tables, the membership plans and the first admin, whose email and
password come from SUPERADMIN_EMAIL and SUPERADMIN_PASSWORD. It only adds what is
missing and never changes or deletes anything. A wrong column is reported so that
a person can decide.

    python -m scripts.catalyst.setup           # show what is missing
    python -m scripts.catalyst.setup --apply   # create it
"""

import argparse
import asyncio
import sys
from typing import Any

from app.stores.zoho.client import CatalystClient, CatalystError, get_client
from app.stores.zoho.schema import Column, tables
from scripts.catalyst.first_records import add_first_records


def column_body(column: Column) -> dict[str, Any]:
    """Describe a column as Catalyst's API expects it, with yes and no as text."""
    body: dict[str, Any] = {
        "column_name": column.name,
        "data_type": column.data_type,
        "is_mandatory": str(column.mandatory).lower(),
        "audit_consent": "false",
    }
    if column.length:
        body["max_length"] = column.length
    if column.data_type != "text":
        body["is_unique"] = str(column.unique).lower()
        body["search_index_enabled"] = "false"
    return body


def differences(wanted: Column, found: dict[str, Any]) -> list[str]:
    def yes(value: Any) -> bool:
        return str(value).lower() == "true"

    problems = []
    if str(found.get("data_type")).lower() != wanted.data_type:
        problems.append(f"type is {found.get('data_type')}, not {wanted.data_type}")
    if wanted.length and int(found.get("max_length") or 0) != wanted.length:
        problems.append(f"length is {found.get('max_length')}, not {wanted.length}")
    if yes(found.get("is_unique")) != wanted.unique:
        problems.append("must be unique" if wanted.unique else "must not be unique")
    if yes(found.get("is_mandatory")) != wanted.mandatory:
        problems.append("must be mandatory" if wanted.mandatory else "must be optional")
    return problems


async def set_up(client: CatalystClient, *, apply: bool) -> bool:
    """Return whether the project has everything it needs."""
    existing = {t["table_name"]: t for t in await client.call("GET", "/table") or []}
    ready = True
    if others := sorted(existing.keys() - tables().keys()):
        print(f"Also in this project: {', '.join(others)}")
    for name, wanted in tables().items():
        table = existing.get(name)
        if table is None:
            print(f"{name}: missing")
            if not apply:
                ready = False
                continue
            table = await client.call(
                "POST", "/table", json={"table_name": name}, repeatable=False
            )
            print(f"{name}: created")
        path = f"/table/{table['table_id']}/column"
        found = {c["column_name"]: c for c in await client.call("GET", path) or []}
        missing = [column for column in wanted if column.name not in found]
        for column in wanted:
            if column.name in found:
                for problem in differences(column, found[column.name]):
                    print(f"{name}.{column.name}: {problem}")
                    ready = False
        if missing and not apply:
            print(f"{name}: missing {', '.join(c.name for c in missing)}")
            ready = False
        elif missing:
            added = []
            # One at a time, so an error names the column that caused it.
            for column in missing:
                try:
                    await client.call(
                        "POST", path, json=[column_body(column)], repeatable=False
                    )
                except CatalystError as exc:
                    print(f"{name}.{column.name}: refused, {exc}")
                    ready = False
                else:
                    added.append(column.name)
            print(f"{name}: added {', '.join(added) or 'nothing'}")
    return ready


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="create what is missing")
    parser.add_argument(
        "--tables-only", action="store_true", help="no records, before a restore"
    )
    client = get_client()
    try:
        options = parser.parse_args()
        ready = await set_up(client, apply=options.apply)
        # Without the right tables, records cannot be read or saved.
        if ready and not options.tables_only:
            ready = await add_first_records(client, apply=options.apply)
    finally:
        await client.close()
    print("Ready." if ready else "Not ready yet.")
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
