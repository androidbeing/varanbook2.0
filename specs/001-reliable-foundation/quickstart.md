# Quickstart: check this feature

Use an empty local PostgreSQL database, never the live one.

```bash
pip install -r requirements.txt aiosqlite ruff==0.17.8
export SECRET_KEY=local-secret-key-32-chars-minimum APP_ENV=development
export DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@localhost:5432/EMPTY_DB

alembic upgrade head     # finishes at 016
alembic check            # "No new upgrade operations detected."
ruff check app tests && ruff format --check app tests
pytest                   # on SQLite

# On PostgreSQL. The tests drop every table when they finish, so use a second, empty database.
TEST_DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@localhost:5432/TEST_DB pytest
```

Before the first live release:

1. Replace the database password and `app_secret_key`, because the old ones are public.
2. In `terraform.tfvars`, set `firebase_otp_enabled` and `firebase_service_account_file`.
3. Back up the database, then run `alembic upgrade head` against it.
4. Run `scripts\deploy.ps1`.
