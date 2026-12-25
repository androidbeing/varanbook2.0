"""
Copy everything in a Catalyst project's Data Store into one file.

It only reads. Give the folder that keeps the copies, and each gets a name with
its date and time:

    python -m scripts.catalyst.backup FOLDER

A copy holds families' details, so only its owner may open it. On Windows that
depends on the folder, so use one inside your own user folder. Keep copies in
India, never in the repository, and delete those that are not needed.

Uploaded photos and horoscopes are not part of it, as they are not in Data Store.
"""

import argparse
import asyncio
import gzip
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.database import Base
from app.stores import get_client
from app.stores.zoho.client import CatalystClient
from app.stores.zoho.table import UndoLog, ZohoTable

ENDING = ".varanbook-backup"
FORMAT = 1


def name_at(moment: datetime) -> str:
    return f"varanbook-{moment:%Y-%m-%d-%H%M%S}{ENDING}"


def tables_in_order(client: CatalystClient) -> list[ZohoTable]:
    """Every table, with those that others refer to first."""
    models = {mapper.local_table: mapper.class_ for mapper in Base.registry.mappers}
    return [
        ZohoTable(client, models[table], UndoLog())
        for table in Base.metadata.sorted_tables
    ]


async def back_up(client: CatalystClient, target: Path) -> dict[str, int]:
    """Write the file and return the number of rows of each table."""
    counts: dict[str, int] = {}
    unfinished = target.with_name(target.name + ".part")
    # The permissions are set before anything is written.
    descriptor = os.open(unfinished, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with (
            os.fdopen(descriptor, "wb") as raw,
            gzip.open(raw, "wt", encoding="utf-8") as file,
        ):

            def write(entry: Any) -> None:
                file.write(json.dumps(entry, ensure_ascii=False) + "\n")

            write({"format": FORMAT, "started": datetime.now(UTC).isoformat()})
            # Those that refer to others first. Then whatever a row refers to is
            # in the copy too, even if it was added while this ran.
            for table in reversed(tables_in_order(client)):
                counts[table.name] = 0
                async for row in table.every_row():
                    write([table.name, row])
                    counts[table.name] += 1
            write({"counts": counts})  # shows that the file is complete
        # Unlike a rename, this never replaces an earlier copy.
        os.link(unfinished, target)
    finally:
        unfinished.unlink()
    return counts


def read(source: Path) -> dict[str, list[dict[str, Any]]]:
    """Return the rows of each table. Raises ValueError if the file is damaged."""
    rows: dict[str, list[dict[str, Any]]] = {}
    end = None
    try:
        with gzip.open(source, "rt", encoding="utf-8") as file:
            if json.loads(file.readline()).get("format") != FORMAT:
                raise ValueError("This is not a copy that this version can read.")
            for line in file:
                entry = json.loads(line)
                if isinstance(entry, dict):
                    end = entry["counts"]
                else:
                    rows.setdefault(entry[0], []).append(entry[1])
    except (EOFError, OSError) as exc:
        raise ValueError(f"The copy cannot be read: {exc}") from exc
    if end is None or any(len(rows.get(name, [])) != n for name, n in end.items()):
        raise ValueError("The copy is not complete.")
    return {name: rows.get(name, []) for name in end}


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="where copies are kept")
    folder = parser.parse_args().folder.resolve()
    if not folder.is_dir():
        sys.exit(f"There is no folder {folder}.")
    target = folder / name_at(datetime.now())
    client = get_client()
    try:
        counts = await back_up(client, target)
    finally:
        await client.close()
    read(target)  # a copy that cannot be read is no copy
    for name, count in counts.items():
        print(f"{count:7} {name}")
    print(f"Saved {sum(counts.values())} rows in {target}")


if __name__ == "__main__":
    asyncio.run(main())
