"""
Database calls belong in app/stores, so that the database can be exchanged and
each centre's records are kept apart in one place.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).parent.parent

# Files that still use the database directly. This list may only get shorter:
# remove a file here when its calls have moved to app/stores.
STILL_DIRECT = {
    "app/auth/dependencies.py",
    "app/main.py",
    "app/middleware/audit.py",
    "app/routers/files.py",
    "app/routers/membership_plans.py",
    "app/routers/notifications.py",
    "app/routers/partner_preference.py",
    "app/routers/profiles.py",
    "app/routers/public.py",
    "app/routers/safety.py",
    "app/routers/shortlist.py",
    "app/routers/users.py",
    "app/services/account_deletion.py",
    "app/services/devices.py",
    "app/services/profile_access.py",
}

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
    assert not direct - STILL_DIRECT, "Move these database calls to app/stores"
    assert not STILL_DIRECT - direct, "Remove these finished files from STILL_DIRECT"
