"""stores/zoho/table.py – Reading and writing one Data Store table."""

import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable, Collection
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
import structlog

from app.database import Base
from app.stores.base import NotStorable, NotUnique, Unavailable
from app.stores.zoho.client import Catalyst
from app.stores.zoho.schema import COPIES, KEYS, decode, encode

log = structlog.get_logger(__name__)

PAGE_LIMIT = 300  # rows in one answer
_WRITE_LIMIT = 200  # rows in one change
_CONDITION_LIMIT = 5  # conditions in one query


class Unsearchable(ValueError):
    """The value cannot be put in a query safely."""


class UndoLog:
    """
    Steps that take back what a unit of work has saved.

    Data Store saves each change at once and cannot roll back. If the server
    stops before these steps finish, `repair.py` cleans up.
    """

    def __init__(self) -> None:
        self._steps: list[Callable[[], Awaitable[Any]]] = []

    def add(self, step: Callable[[], Awaitable[Any]]) -> None:
        self._steps.append(step)

    async def run(self) -> None:
        """Take back every change, newest first."""
        while self._steps:
            step = self._steps.pop()
            try:
                await step()
            except Exception as exc:
                log.error("catalyst_undo_failed", reason=type(exc).__name__)

    @asynccontextmanager
    async def savepoint(self) -> AsyncGenerator[None, None]:
        """Take back only the changes made inside, if it fails."""
        earlier, self._steps = self._steps, []
        try:
            yield
        except BaseException:
            await self.run()
            raise
        finally:
            self._steps = earlier + self._steps


def literal(value: Any) -> str:
    """Write a stored value into a ZCQL query, which has no separate parameters."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    # Zoho does not document a backslash's meaning, so none is ever sent.
    if "\\" in value or any(ord(char) < 32 for char in value):
        raise Unsearchable
    return "'" + value.replace("'", "''") + "'"


def holds(text: str | None, part: str | None) -> bool:
    return not part or part.casefold() in (text or "").casefold()


class ZohoTable[Model: Base]:
    """
    Rows of one table as model objects.

    The objects are not attached to an SQL session, so links such as
    `user.profile` are empty. A store must load them when they are needed.
    """

    def __init__(self, client: Catalyst, model: type[Model], undo: UndoLog) -> None:
        self._client = client
        self._model = model
        self._columns = model.__table__.columns
        self._undo = undo
        self.name = model.__tablename__

    # ── Reading ───────────────────────────────────────────────────────────────
    async def find(self, **equals: Any) -> Model | None:
        rows = await self.select(equals, limit=1)
        return rows[0] if rows else None

    async def select(
        self,
        equals: dict[str, Any],
        *,
        excluding: dict[str, Collection] | None = None,
        at_least: dict[str, Any] | None = None,
        before: dict[str, Any] | None = None,
        order_by: str | None = None,
        newest_first: bool = False,
        offset: int = 0,
        limit: int = PAGE_LIMIT,
    ) -> list[Model]:
        """Return the matching rows, by the given field and then by age."""
        try:
            where = self.where(equals, excluding, at_least, before)
        except (Unsearchable, NotStorable):
            return []  # no record can have such a value
        order = f"{order_by}, ROWID" if order_by else "ROWID"
        if newest_first:
            order += " DESC"
        rows = await self._client.query(
            f"SELECT * FROM {self.name}{where} ORDER BY {order} LIMIT {offset}, {limit}"
        )
        return [self._load(row[self.name]) for row in rows]

    async def select_all(
        self,
        equals: dict[str, Any],
        *,
        at_least: dict[str, Any] | None = None,
        before: dict[str, Any] | None = None,
    ) -> list[Model]:
        """Return every matching row, however many there are, oldest first."""
        found: list[Model] = []
        while True:
            page = await self.select(
                equals, at_least=at_least, before=before, offset=len(found)
            )
            found += page
            if len(page) < PAGE_LIMIT:
                return found

    async def every_row(self) -> AsyncGenerator[dict[str, Any], None]:
        """
        Give every row as it would be saved again, the oldest first.

        It continues after the last row seen, so rows that are added or deleted
        meanwhile do not make it skip or repeat others.
        """
        last = "0"
        while True:
            rows = await self._client.query(
                f"SELECT * FROM {self.name} WHERE ROWID > {last}"
                f" ORDER BY ROWID LIMIT 0, {PAGE_LIMIT}"
            )
            for row in rows:
                record = self._load(row[self.name])
                last = record._rowid
                yield self._stored(self._fields(record), record._copies)
            if len(rows) < PAGE_LIMIT:
                return

    async def insert_rows(self, rows: list[dict[str, Any]]) -> None:
        """Save rows given as `every_row` gives them. They cannot be taken back."""
        for start in range(0, len(rows), _WRITE_LIMIT):
            await self._client.call(
                "POST",
                f"/table/{self.name}/row",
                json=rows[start : start + _WRITE_LIMIT],
                repeatable=False,
            )

    async def select_any(
        self, column: str, values: Collection, **equals: Any
    ) -> list[Model]:
        """Return the rows with any of these values, however many there are."""
        values = list(dict.fromkeys(values))
        if column == "id" and len(values) == 1 and not equals:
            # The same question as `find` asks, so it may be remembered.
            record = await self.find(id=values[0])
            return [record] if record else []
        found: list[Model] = []
        for start in range(0, len(values), PAGE_LIMIT):
            some = values[start : start + PAGE_LIMIT]
            found += await self.select_all({column: some, **equals})
        return found

    async def select_containing(self, column: str, text: str) -> list[Model]:
        """
        Return rows whose long text holds the given part.

        A * in the text stands for anything, so check the result.
        """
        try:
            pattern = literal(f"*{text}*")
        except Unsearchable:
            return []
        rows = await self._client.query(
            f"SELECT * FROM {self.name} WHERE {column} LIKE {pattern}"
            f" ORDER BY ROWID LIMIT 0, {PAGE_LIMIT}"
        )
        return [self._load(row[self.name]) for row in rows]

    async def scan(
        self,
        columns: Collection[str],
        equals: dict[str, Any],
        excluding: dict[str, Collection] | None = None,
    ) -> list[dict[str, Any]]:
        """Return a few columns, as stored, of every matching row, newest first."""
        try:
            where = self.where(equals, excluding)
        except (Unsearchable, NotStorable):
            return []
        found: list[dict[str, Any]] = []
        while True:
            page = await self._client.query(
                f"SELECT {', '.join(columns)} FROM {self.name}{where}"
                f" ORDER BY ROWID DESC LIMIT {len(found)}, {PAGE_LIMIT}"
            )
            found += [row[self.name] for row in page]
            if len(page) < PAGE_LIMIT:
                return found

    async def count(
        self,
        equals: dict[str, Any],
        excluding: dict[str, Collection] | None = None,
        at_least: dict[str, Any] | None = None,
        before: dict[str, Any] | None = None,
    ) -> int:
        try:
            where = self.where(equals, excluding, at_least, before)
        except (Unsearchable, NotStorable):
            return 0
        rows = await self._client.query(f"SELECT COUNT(ROWID) FROM {self.name}{where}")
        return int(rows[0][self.name]["COUNT(ROWID)"]) if rows else 0

    async def count_by(self, column: str, equals: dict[str, Any]) -> dict[Any, int]:
        """Return the number of matching rows for each value of a column."""
        rows = await self._client.query(
            f"SELECT {column}, COUNT(ROWID) FROM {self.name}{self.where(equals)}"
            f" GROUP BY {column} LIMIT 0, {PAGE_LIMIT}"
        )
        return {
            decode(self._columns[column], row[self.name][column]): int(
                row[self.name]["COUNT(ROWID)"]
            )
            for row in rows
        }

    def where(
        self,
        equals: dict[str, Any],
        excluding: dict[str, Collection] | None = None,
        at_least: dict[str, Any] | None = None,
        before: dict[str, Any] | None = None,
    ) -> str:
        """Match every field. A list matches any of its values."""
        conditions = [
            f"{name} NOT IN ({self._list(name, unwanted)})"
            for name, unwanted in (excluding or {}).items()
        ]
        for sign, limits in ((">=", at_least), ("<", before)):
            for name, limit in (limits or {}).items():
                conditions.append(f"{name} {sign} {self._list(name, [limit])}")
        for name, wanted in equals.items():
            if wanted is None:
                conditions.append(f"{name} IS NULL")
            elif isinstance(wanted, Collection) and not isinstance(wanted, str):
                conditions.append(f"{name} IN ({self._list(name, wanted)})")
            else:
                conditions.append(f"{name} = {self._list(name, [wanted])}")
        if len(conditions) > _CONDITION_LIMIT:
            raise ValueError(f"Data Store allows {_CONDITION_LIMIT} conditions.")
        return " WHERE " + " AND ".join(conditions) if conditions else ""

    def _list(self, name: str, values: Collection) -> str:
        column = self._columns.get(name)  # fields in KEYS and COPIES are text
        return ", ".join(
            literal(value if column is None else encode(column, value))
            for value in values
        )

    # ── Writing ───────────────────────────────────────────────────────────────
    async def insert(
        self, fields: dict[str, Any], copies: dict[str, str] | None = None
    ) -> Model:
        """Raises NotUnique if a unique value is in use."""
        row = self._stored(self._with_defaults(fields), copies or {})
        path = f"/table/{self.name}/row"
        try:
            [saved] = await self._client.call(
                "POST", path, json=[row], repeatable=False
            )
            # A saved row has it as a number, but a found row as text.
            rowid = str(saved["ROWID"])
        except NotUnique:
            await self._undo.run()
            raise
        except Unavailable:
            # It may have been saved before the connection was lost.
            found = await self.find(id=uuid.UUID(row["id"]))
            if found is None:
                raise
            rowid = found._rowid
        self._undo.add(lambda: self._delete(rowid))
        return self._load({**row, "ROWID": rowid})

    async def update(
        self,
        record: Model,
        changes: dict[str, Any],
        copies: dict[str, str] | None = None,
    ) -> Model:
        """Save the changes to a record that came from this table."""
        if changes and "updated_at" in self._columns:
            changes = {**changes, "updated_at": datetime.now(UTC)}
        copies = {**record._copies, **(copies or {})}
        before = self._stored(self._fields(record), record._copies)
        after = self._stored({**self._fields(record), **changes}, copies)
        changed = {k: v for k, v in after.items() if v != before[k]}
        if changed:
            rowid = record._rowid
            previous = {name: before[name] for name in changed}
            try:
                await self._patch([{"ROWID": rowid, **changed}])
            except NotUnique:
                await self._undo.run()
                raise
            self._undo.add(lambda: self._patch([{"ROWID": rowid, **previous}]))
        for name in changed:
            if name in self._columns:
                setattr(record, name, decode(self._columns[name], after[name]))
        record._copies = copies
        return record

    async def update_all(self, equals: dict[str, Any], changes: dict[str, Any]) -> None:
        """Make the same changes to every matching row. Not for fields in KEYS."""
        after = {name: encode(self._columns[name], v) for name, v in changes.items()}
        records = await self.select_all(equals)
        for start in range(0, len(records), _WRITE_LIMIT):
            some = records[start : start + _WRITE_LIMIT]
            before = [
                {
                    "ROWID": record._rowid,
                    **{n: encode(self._columns[n], getattr(record, n)) for n in after},
                }
                for record in some
            ]
            # Added first, as part of the rows may be saved when a call fails.
            self._undo.add(lambda rows=before: self._patch(rows))
            await self._patch([{"ROWID": record._rowid, **after} for record in some])

    async def delete_all(self, records: Collection[Model]) -> None:
        """Delete these rows only. See delete_with_dependants."""
        records = list(records)
        for start in range(0, len(records), _WRITE_LIMIT):
            some = records[start : start + _WRITE_LIMIT]
            rows = [self._stored(self._fields(r), r._copies) for r in some]
            self._undo.add(lambda rows=rows: self._restore(rows))
            await self._client.call(
                "DELETE",
                f"/table/{self.name}/row",
                params={"ids": ",".join(record._rowid for record in some)},
            )

    async def _restore(self, rows: list[dict[str, Any]]) -> None:
        for row in rows:
            try:
                await self._client.call("POST", f"/table/{self.name}/row", json=[row])
            except NotUnique:
                pass  # it was never deleted

    async def _patch(self, rows: list[dict[str, Any]]) -> None:
        await self._client.call("PATCH", f"/table/{self.name}/row", json=rows)

    async def _delete(self, rowid: str) -> None:
        await self._client.call("DELETE", f"/table/{self.name}/row/{rowid}")

    # ── Conversion ────────────────────────────────────────────────────────────
    def _fields(self, record: Model) -> dict[str, Any]:
        return {column.name: getattr(record, column.name) for column in self._columns}

    def _with_defaults(self, fields: dict[str, Any]) -> dict[str, Any]:
        """Fill in what the SQL database would."""
        if unknown := fields.keys() - self._columns.keys():
            raise TypeError(f"{self.name} has no field {sorted(unknown)}")
        now = datetime.now(UTC)
        complete = {}
        for column in self._columns:
            value = fields.get(column.name)
            if column.name not in fields:
                if column.default is not None:
                    default = column.default.arg
                    value = default(None) if column.default.is_callable else default
                elif column.server_default is not None and isinstance(
                    column.type, sa.DateTime
                ):
                    value = now
            complete[column.name] = value
        return complete

    def _stored(self, fields: dict[str, Any], copies: dict[str, str]) -> dict[str, Any]:
        row = {name: encode(self._columns[name], v) for name, v in fields.items()}
        row.update(copies)
        if key := KEYS.get(self.name):
            row[key.column.name] = key.value(row)
        return row

    def _load(self, row: dict[str, Any]) -> Model:
        record = self._model(
            **{
                column.name: decode(column, row.get(column.name))
                for column in self._columns
            }
        )
        record._rowid = str(row["ROWID"])
        record._copies = {
            column.name: row.get(column.name) for column in COPIES.get(self.name, ())
        }
        return record
