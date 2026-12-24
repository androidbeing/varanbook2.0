"""stores/zoho/dependants.py – Deleting a record with everything that needs it."""

from collections.abc import Sequence

from app.database import Base
from app.stores.zoho.client import CatalystClient
from app.stores.zoho.table import PAGE_LIMIT, UndoLog, ZohoTable


async def delete_with_dependants(
    client: CatalystClient, undo: UndoLog, records: Sequence[Base]
) -> None:
    """
    Do what the SQL database does by itself, following the models' foreign keys.

    Dependants go first, so if the server stops midway, nothing is left without
    its owner and the deletion can be repeated.
    """
    if not records:
        return
    model = type(records[0])
    ids = [record.id for record in records]
    for mapper in Base.registry.mappers:
        for column in mapper.local_table.columns:
            for key in column.foreign_keys:
                if key.column.table is not model.__table__:
                    continue
                table = ZohoTable(client, mapper.class_, undo)
                for start in range(0, len(ids), PAGE_LIMIT):
                    match = {column.name: ids[start : start + PAGE_LIMIT]}
                    if key.ondelete == "CASCADE":
                        dependants = await table.select_all(match)
                        await delete_with_dependants(client, undo, dependants)
                    elif key.ondelete == "SET NULL":
                        await table.update_all(match, {column.name: None})
                    elif await table.count(match):
                        raise RuntimeError(f"{table.name} still needs this record.")
    await ZohoTable(client, model, undo).delete_all(records)
