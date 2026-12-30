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


# Where the server may look at all centres at once, and how often per file.
# Prefer Scope.centre(). Raise a number only for work that has no single centre,
# or that finds a record first and then checks who may see it.
_ALL_CENTRES = {
    # Signing in, one's own account and one's own profile
    "app/auth/dependencies.py": 1,
    "app/routers/users.py": 7,
    "app/routers/matches.py": 1,
    "app/routers/shortlist.py": 1,
    "app/routers/horoscope.py": 1,
    "app/services/devices.py": 2,
    # Finding the centre itself, from its address or for the platform admin
    "app/middleware/tenant.py": 1,
    "app/routers/public.py": 1,
    "app/routers/tenant.py": 6,
    "app/routers/staff.py": 2,
    # Invitations: a phone or email is unique everywhere, like signing in
    "app/services/staff.py": 5,
    "app/services/activity.py": 1,
    # Plans belong to the platform
    "app/routers/membership_plans.py": 4,
    # The platform admin handles the reports of every centre
    "app/routers/safety.py": 1,
    # Found first, then checked: tests/test_centre_separation.py
    "app/routers/files.py": 2,
    "app/routers/notifications.py": 3,
    "app/routers/profiles.py": 1,
    "app/services/profile_access.py": 6,
    # Work for every centre that nobody asks for
    "app/middleware/audit.py": 1,
    "app/services/account_deletion.py": 3,
    "app/services/membership_jobs.py": 2,
}


def test_looking_at_all_centres_is_rare():
    found = {}
    for path in (ROOT / "app").rglob("*.py"):
        name = path.relative_to(ROOT).as_posix()
        uses = path.read_text(encoding="utf-8").count("all_centres()")
        if uses and not name.startswith("app/stores/"):
            found[name] = uses
    assert found == _ALL_CENTRES
