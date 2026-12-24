"""
Database calls belong in app/stores, so that the database can be exchanged and
each centre's records are kept apart in one place.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).parent.parent

_DATABASE_MODULES = ("sqlalchemy", "asyncpg", "app.database")


def _uses_database(path: Path) -> bool:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
        else:
            continue
        if any(
            module == name or module.startswith(f"{name}.")
            for module in modules
            if module
            for name in _DATABASE_MODULES
        ):
            return True
    return False


def test_database_calls_stay_in_the_data_layer():
    allowed = ("app/models/", "app/stores/", "app/database.py")
    direct = {
        name
        for path in (ROOT / "app").rglob("*.py")
        if not (name := path.relative_to(ROOT).as_posix()).startswith(allowed)
        and _uses_database(path)
    }
    assert not direct, "Move these database calls to app/stores"
