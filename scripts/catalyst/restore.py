"""
Put a copy made by `scripts.catalyst.backup` into an empty Catalyst project.

First prepare the project's tables with `scripts.catalyst.setup --tables-only
--apply`. Nothing is ever replaced: it refuses a project that has records, unless
an earlier restore of the same copy stopped midway and `--resume` is given. Zoho
counts every added row:

    python -m scripts.catalyst.restore FILE           # show what would be added
    python -m scripts.catalyst.restore FILE --apply
"""

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.stores import get_client
from app.stores.zoho.client import CatalystClient
from scripts.catalyst.backup import read, tables_in_order


async def restore(
    client: CatalystClient,
    rows: dict[str, list[dict[str, Any]]],
    *,
    apply: bool,
    resume: bool = False,
) -> bool:
    """Return whether the project now holds exactly the copy."""
    tables = tables_in_order(client)
    if unknown := rows.keys() - {table.name for table in tables}:
        print(f"This version has no table {', '.join(sorted(unknown))}.")
        return False

    present = {
        table.name: {row["id"] for row in await table.scan(["id"], {})}
        for table in tables
    }
    filled = sorted(name for name, ids in present.items() if ids)
    if filled and not resume:
        print(f"This project already has records in {', '.join(filled)}.")
        return False
    for name in filled:
        if present[name] - {row["id"] for row in rows.get(name, [])}:
            print(f"{name} has records that are not in the copy.")
            return False

    complete = True
    for table in tables:
        wanted = rows.get(table.name, [])
        missing = [row for row in wanted if row["id"] not in present[table.name]]
        if not apply:
            print(f"{len(missing):7} {table.name}")
            continue
        await table.insert_rows(missing)
        found = await table.count({})
        print(f"{found:7} of {len(wanted)} {table.name}")
        complete = complete and found == len(wanted)
    return apply and complete


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--apply", action="store_true", help="add the records")
    parser.add_argument("--resume", action="store_true", help="continue a restore")
    options = parser.parse_args()
    rows = read(options.file)
    print(f"Catalyst environment: {get_settings().CATALYST_ENVIRONMENT}")
    client = get_client()
    try:
        done = await restore(client, rows, apply=options.apply, resume=options.resume)
    finally:
        await client.close()
    print("Everything is restored." if done else "Nothing is confirmed as restored.")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
