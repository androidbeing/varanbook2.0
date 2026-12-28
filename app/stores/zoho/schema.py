"""
stores/zoho/schema.py – How each model is kept in Data Store.

The tables are worked out from the models, so names and fields cannot drift
apart. The rules are listed in specs/003-zoho-data-store/data-model.md.
"""

import enum
import hashlib
import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal
from functools import lru_cache
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

import app.models.audit_log
import app.models.file_record
import app.models.membership_plan
import app.models.notification
import app.models.partner_preference
import app.models.password_reset
import app.models.payment
import app.models.profile
import app.models.refresh_token
import app.models.safety
import app.models.saved_profile
import app.models.shortlist
import app.models.staff_note
import app.models.tenant
import app.models.user  # noqa: F401
from app.database import Base
from app.stores.base import NotStorable

VARCHAR_LIMIT = 255
TEXT_LIMIT = 10_000
UNIQUE_VARCHAR_LIMIT = 2  # in one table; found by trying, as it is not documented

# Unique fields must be short in Data Store. No real value here is longer.
_SHORTENED = {
    ("users", "email"): 255,
    ("membership_plan_templates", "name"): 255,
    ("file_records", "object_key"): 255,
    ("refresh_tokens", "token_hash"): 255,
}


# Made unique by a field in KEYS, as the table has no unique varchar left.
_UNIQUE_BY_KEY = {("users", "phone")}


@dataclass(frozen=True)
class Column:
    name: str
    data_type: str
    length: int | None = None
    mandatory: bool = False
    unique: bool = False


@dataclass(frozen=True)
class Key:
    """An extra field worked out from the others, for uniqueness or searching."""

    column: Column
    value: Callable[[dict[str, Any]], str | int | None]


def _joined(*names: str) -> Callable[[dict[str, Any]], str]:
    return lambda row: "|".join(str(row[name] or "") for name in names)


def _while_active(row: dict[str, Any]) -> str | None:
    if row["status"] != "active":
        return None
    return _joined("user_id", "tenant_id")(row)


def _while_waiting(row: dict[str, Any]) -> str | None:
    return row["user_id"] if row["status"] == "waiting" else None


# Copies kept only in Data Store, so that browsing needs one search. The account
# store changes them together with the account.
COPIES: dict[str, tuple[Column, ...]] = {
    "profiles": (
        Column("member_name", "varchar", 200),
        Column("account_state", "varchar", 10),
    ),
}


def _digits_of_phone(row: dict[str, Any]) -> int | None:
    """Also makes +91… and 91…, which reach the same person, count as one."""
    digits = "".join(c for c in row["phone"] or "" if c in "0123456789")
    if len(digits) > 18:
        raise NotStorable("phone", "has too many digits.")
    return int(digits) if digits else None


def _key(name: str, unique: bool, value: Callable, mandatory: bool = True) -> Key:
    return Key(Column(name, "varchar", VARCHAR_LIMIT, mandatory, unique), value)


# Each function receives the row as it is stored.
KEYS: dict[str, Key] = {
    "users": Key(Column("phone_key", "bigint", unique=True), _digits_of_phone),
    "profiles": _key(
        "browse_key", False, _joined("tenant_id", "status", "gender", "account_state")
    ),
    "shortlists": _key("pair_key", True, _joined("from_profile_id", "to_profile_id")),
    "saved_profiles": _key("pair_key", True, _joined("profile_id", "saved_profile_id")),
    "tenant_plan_overrides": _key(
        "centre_plan_key", True, _joined("tenant_id", "plan_template_id")
    ),
    # Only one membership may be active, but many may have ended.
    "member_subscriptions": _key("active_key", True, _while_active, mandatory=False),
    # A member waits for one payment at a time.
    "payment_claims": _key("waiting_key", True, _while_waiting, mandatory=False),
    "user_devices": _key(
        "token_key",
        True,
        lambda row: hashlib.sha256(row["token"].encode()).hexdigest(),
    ),
}


# ── Values ────────────────────────────────────────────────────────────────────
def _text(value: str, limit: int, field: str) -> str:
    if len(value) > limit:
        raise NotStorable(field, f"must be at most {limit} characters.")
    # Data Store would keep these as question marks, without an error.
    if any(ord(char) > 0xFFFF for char in value):
        raise NotStorable(field, "emoji cannot be saved.")
    return value


def encode(column: sa.Column, value: Any) -> Any:
    """Turn a model's value into what Data Store keeps."""
    kind, name = column.type, column.name
    if value is None:
        return None
    if isinstance(kind, (ARRAY, JSONB, sa.JSON)):
        # Emoji are escaped here, so lists and settings may contain them.
        text = "".join(
            c if ord(c) <= 0xFFFF else json.dumps(c)[1:-1]
            for c in json.dumps(value, ensure_ascii=False, default=str)
        )
        return _text(text, TEXT_LIMIT, name)
    if isinstance(kind, sa.Uuid):
        return str(value)
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(kind, sa.Boolean):
        return bool(value)
    if isinstance(kind, sa.Numeric):
        paise = Decimal(str(value)) * 100
        if paise != int(paise):
            raise NotStorable(name, "must be in whole paise.")
        return int(paise)
    if isinstance(kind, sa.Integer):
        return int(value)
    if isinstance(kind, sa.DateTime):
        moment = value if value.tzinfo else value.replace(tzinfo=UTC)
        return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(kind, (sa.Date, sa.Time)):
        return value.isoformat()
    limit = column_for(column).length or TEXT_LIMIT
    return _text(str(value), min(limit, kind_length(kind) or limit), name)


def decode(column: sa.Column, value: Any) -> Any:
    """Turn what Data Store returns, usually text, back into a model's value."""
    kind = column.type
    if value is None:
        return None
    if isinstance(kind, (ARRAY, JSONB, sa.JSON)):
        return json.loads(value)
    if isinstance(kind, sa.Uuid):
        return uuid.UUID(value)
    if isinstance(kind, sa.Enum):
        return kind.enum_class(value) if kind.enum_class else value
    if isinstance(kind, sa.Boolean):
        # "false" is text, which Python would treat as true.
        return str(value).lower() == "true"
    if isinstance(kind, sa.Numeric):
        return Decimal(int(value)).scaleb(-2)  # keeps both decimals
    if isinstance(kind, sa.Integer):
        return int(value)
    if isinstance(kind, sa.DateTime):
        return datetime.fromisoformat(value[:19]).replace(tzinfo=UTC)
    if isinstance(kind, sa.Date):
        return date.fromisoformat(value[:10])
    if isinstance(kind, sa.Time):
        return time.fromisoformat(value)
    return value


# ── Tables ────────────────────────────────────────────────────────────────────
def kind_length(kind: sa.types.TypeEngine) -> int | None:
    return getattr(kind, "length", None)


def _is_unique(column: sa.Column) -> bool:
    if column.primary_key or column.unique:
        return True
    return any(
        index.unique
        and list(index.columns) == [column]
        # Unique only among some rows. KEYS has a field for each of these.
        and index.dialect_options["postgresql"]["where"] is None
        for index in column.table.indexes
    )


def column_for(column: sa.Column) -> Column:
    """Describe the Data Store column for a model's column."""
    kind = column.type
    unique = _is_unique(column)
    data_type, length = "text", None
    if isinstance(kind, sa.Uuid):
        data_type, length = "varchar", 36
    elif isinstance(kind, sa.Boolean):
        data_type = "boolean"
    elif isinstance(kind, (sa.BigInteger, sa.Numeric)):
        data_type = "bigint"
    elif isinstance(kind, sa.Integer):
        data_type = "int"
    elif isinstance(kind, sa.DateTime):
        data_type = "datetime"
    elif isinstance(kind, sa.Date):
        data_type = "date"
    elif isinstance(kind, sa.Time):
        data_type, length = "varchar", 20
    elif isinstance(kind, sa.String):  # includes Enum
        wanted = _SHORTENED.get((column.table.name, column.name), kind_length(kind))
        if wanted and wanted <= VARCHAR_LIMIT:
            data_type, length = "varchar", wanted
        elif unique:
            # KEYS holds a short unique field in its place.
            unique = False
    if (column.table.name, column.name) in _UNIQUE_BY_KEY:
        unique = False
    return Column(column.name, data_type, length, not column.nullable, unique)


@lru_cache
def tables() -> dict[str, list[Column]]:
    """Every table with its columns, as they must exist in Data Store."""
    return {
        table.name: [
            *(column_for(column) for column in table.columns),
            *COPIES.get(table.name, ()),
            *([KEYS[table.name].column] if table.name in KEYS else []),
        ]
        for table in Base.metadata.sorted_tables
    }
