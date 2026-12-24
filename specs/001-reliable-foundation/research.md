# Research: findings behind the plan

Each finding was reproduced on 24 December 2026 with PostgreSQL 16 and Python 3.12.

| Finding | Decision | Rejected alternative |
| --- | --- | --- |
| Migration 008 fills `max_interests`, a column that 010 adds. An empty database stops there. | Remove it from the 008 seed. 010 already fills the same values. | A new migration cannot help, because 008 fails first. |
| Migration `f52613eb5836` dropped the one-active-membership index, because the model did not declare it. `alembic check` shows `uq_users_phone` would be dropped the same way next time. | Declare both indexes in the models, restore the first in 016, and run `alembic check` in CI. | Restoring the index alone would let it be lost again. |
| Duplicate active memberships may exist in production. | 016 counts them and stops with a clear message. | Cancelling one automatically would change what a family paid for. |
| The test process never exits, because the SQLite connection is left open. | Close it at the end of the run. | A time limit would hide the cause. |
| CI sets `APP_ENV: test`, which the app refuses. | Use `development`. | Allowing `test` adds a mode that production code must handle. |
| Coverage reads 67% against a required 75%, because it does not follow the database library's greenlets. | Set `concurrency = greenlet, thread`. | Lowering the requirement. |
| CI installs the newest Ruff each time, so its rules change without warning. | Pin the version, format once, and record accepted exceptions in `ruff.toml`. | Removing the style check. |
| `scripts/deploy.ps1` sends no Firebase settings, so releasing the merged phone sign-in change would break phone sign-in. | Send them, and stop first if they are missing. | A note in the README is easy to miss. |
| The workflow releases to a Lambda function, but the README and release script use Lightsail. | Keep the workflow release for manual use only. | Deleting it, which is the owner's choice. |
