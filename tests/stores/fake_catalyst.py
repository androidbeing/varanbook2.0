"""
A stand-in for Zoho Catalyst, so the Data Store code can be tested offline.

It follows Zoho's documentation and what `scripts/catalyst/probe.py` found on the
real service: numbers come back as text, a query has at most five conditions and
300 rows, a table has at most two unique varchar columns, and there is no rollback.
"""

import json
import re
import sqlite3
from collections.abc import Callable
from urllib.parse import parse_qs

import httpx

from app.stores.zoho.client import API_URL, TOKEN_URL, CatalystClient
from app.stores.zoho.schema import UNIQUE_VARCHAR_LIMIT, tables

PROJECT = "1234"


class FakeCatalyst:
    def __init__(self, *, with_tables: bool = True) -> None:
        self.columns: dict[str, dict[str, dict]] = {}
        self.requests: list[httpx.Request] = []
        self.tokens = 0
        # Tests may put answers here. Each is used once, before the normal one.
        self.answers: list[httpx.Response | Exception | Callable] = []
        self._db = sqlite3.connect(":memory:")
        self._db.row_factory = sqlite3.Row
        if with_tables:
            for name, columns in tables().items():
                self._create_table(name)
                for column in columns:
                    self._add_column(
                        name,
                        {
                            "column_name": column.name,
                            "data_type": column.data_type,
                            "max_length": column.length,
                            "is_unique": column.unique,
                            "is_mandatory": column.mandatory,
                        },
                    )

    def client(self) -> CatalystClient:
        return CatalystClient(
            client_id="id",
            client_secret="secret",
            refresh_token="refresh",
            project_id=PROJECT,
            environment="Development",
            http=httpx.AsyncClient(transport=httpx.MockTransport(self._handle)),
        )

    def rows(self, table: str) -> list[dict]:
        return [dict(r) for r in self._db.execute(f"SELECT * FROM {table}")]

    # ── Tables ────────────────────────────────────────────────────────────────
    def _create_table(self, name: str) -> dict:
        self._db.execute(f"CREATE TABLE {name} (ROWID INTEGER PRIMARY KEY)")
        self.columns[name] = {}
        return {"table_id": name, "table_name": name}

    def _add_column(self, table: str, column: dict) -> None:
        name = column["column_name"]
        in_table = [*self.columns[table].values(), column]
        unique = [
            c
            for c in in_table
            if c["data_type"] == "varchar" and str(c.get("is_unique")).lower() == "true"
        ]
        if len(unique) > UNIQUE_VARCHAR_LIMIT:
            raise PermissionError("Reached max number of columns of Unique varchar")
        self._db.execute(f"ALTER TABLE {table} ADD COLUMN {name}")
        if str(column.get("is_unique")).lower() == "true":
            self._db.execute(f"CREATE UNIQUE INDEX {table}_{name} ON {table} ({name})")
        self.columns[table][name] = column

    # ── Requests ──────────────────────────────────────────────────────────────
    def _handle(self, request: httpx.Request) -> httpx.Response:
        if str(request.url) == TOKEN_URL:
            assert parse_qs(request.content.decode())["refresh_token"] == ["refresh"]
            self.tokens += 1
            return httpx.Response(
                200, json={"access_token": f"token-{self.tokens}", "expires_in": 3600}
            )
        self.requests.append(request)
        if self.answers:
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            if isinstance(answer, httpx.Response):
                return answer
            return answer(lambda: self._answer(request))
        return self._answer(request)

    def _answer(self, request: httpx.Request) -> httpx.Response:
        prefix = f"{API_URL}/baas/v1/project/{PROJECT}"
        assert str(request.url).startswith(prefix)
        assert (
            request.headers["Authorization"] == f"Zoho-oauthtoken token-{self.tokens}"
        )
        assert request.headers["Environment"] == "Development"
        parts = str(request.url).removeprefix(prefix).strip("/").split("/")
        body = json.loads(request.content) if request.content else None
        try:
            match request.method, parts:
                case "POST", ["query"]:
                    data = self._query(body["query"])
                case "GET", ["table"]:
                    data = [{"table_id": n, "table_name": n} for n in self.columns]
                case "POST", ["table"]:
                    data = self._create_table(body["table_name"])
                case "GET", ["table", table, "column"]:
                    data = list(self.columns[table].values())
                case "POST", ["table", table, "column"]:
                    for column in body:
                        self._add_column(table, column)
                    data = body
                case "POST", ["table", table, "row"]:
                    data = [self._insert(table, row) for row in body]
                case "PATCH", ["table", table, "row"]:
                    if len(body) > 200:
                        raise ValueError("at most 200 rows")
                    data = [self._update(table, row) for row in body]
                case "DELETE", ["table", table, row]:
                    ids = row.removeprefix("row?ids=").replace("%2C", ",").split(",")
                    if len(ids) > 200:
                        raise ValueError("at most 200 rows")
                    marks = ", ".join("?" * len(ids))
                    self._db.execute(
                        f"DELETE FROM {table} WHERE ROWID IN ({marks})", ids
                    )
                    data = []
                case "DELETE", ["table", table, "row", rowid]:
                    self._db.execute(f"DELETE FROM {table} WHERE ROWID = ?", [rowid])
                    data = {"ROWID": rowid}
                case _:
                    return refusal(404, "INVALID_ID")
        except sqlite3.IntegrityError:
            return refusal(409, "DUPLICATE_VALUE")
        except PermissionError as exc:
            return refusal(403, "INVALID_OPERATION", str(exc))
        except (ValueError, sqlite3.Error) as exc:
            return refusal(400, "INVALID_INPUT", str(exc))
        return httpx.Response(200, json={"status": "success", "data": data})

    def _check(self, table: str, row: dict) -> None:
        for name, value in row.items():
            column = self.columns[table][name]
            if value is None:
                if str(column["is_mandatory"]).lower() == "true":
                    raise ValueError(f"{name} is mandatory")
                continue
            limit = {"varchar": column.get("max_length"), "text": 10_000}.get(
                column["data_type"]
            )
            if limit and len(value) > limit:
                raise ValueError(f"{name} is too long")
            if column["data_type"] == "datetime" and not re.fullmatch(
                r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", value
            ):
                raise ValueError(f"datetime value expected for {name}")

    def _insert(self, table: str, row: dict) -> dict:
        missing = {n: None for n in self.columns[table] if n not in row}
        self._check(table, {**missing, **row})
        names, marks = ", ".join(row), ", ".join("?" * len(row))
        cursor = self._db.execute(
            f"INSERT INTO {table} ({names}) VALUES ({marks})", list(row.values())
        )
        return {**self._row(table, cursor.lastrowid), "ROWID": cursor.lastrowid}

    def _update(self, table: str, row: dict) -> dict:
        row = dict(row)
        rowid = row.pop("ROWID")
        self._check(table, row)
        changes = ", ".join(f"{name} = ?" for name in row)
        self._db.execute(
            f"UPDATE {table} SET {changes} WHERE ROWID = ?", [*row.values(), rowid]
        )
        return self._row(table, rowid)

    def _row(self, table: str, rowid: int) -> dict:
        found = self._db.execute(f"SELECT * FROM {table} WHERE ROWID = ?", [rowid])
        return self._as_text(table, found.fetchone())

    def _query(self, zcql: str) -> list[dict]:
        table = re.search(r"\bFROM (\w+)", zcql)[1]
        without_text = re.sub(r"'(?:[^']|'')*'", "''", zcql)
        where = re.search(r" WHERE (.*?)( GROUP| ORDER| LIMIT|$)", without_text)
        if where and len(re.split(r" (?:AND|OR) ", where[1])) > 5:
            raise ValueError("at most five conditions")
        if " IN ()" in without_text:
            raise ValueError("an empty list")
        limit = re.search(r" LIMIT (\d+), (\d+)$", without_text)
        if limit and int(limit[2]) > 300:
            raise ValueError("at most 300 rows")
        # GLOB is SQLite's search with * for any text.
        zcql = zcql.replace(" LIKE '", " GLOB '")
        rows = self._db.execute(zcql).fetchall()[:300]
        return [{table: self._as_text(table, row)} for row in rows]

    def _as_text(self, table: str, row: sqlite3.Row) -> dict:
        result = {}
        for name in row.keys():  # noqa: SIM118 - a Row iterates over its values
            value = row[name]
            column = self.columns[table].get(name, {})
            if value is not None:
                is_boolean = column.get("data_type") == "boolean"
                value = bool(value) if is_boolean else str(value)
            result[name] = value
        return result


def refusal(status: int, code: str, message: str = "") -> httpx.Response:
    return httpx.Response(
        status,
        json={"status": "failure", "data": {"error_code": code, "message": message}},
    )
