# Implementation Plan: Reliable database setup, checks and releases

**Branch**: `claude/project-thread-x9amaq` | **Date**: 2026-12-24 | **Spec**: [spec.md](./spec.md)

## Summary

Repair migration 008, restore the membership rule in a new migration 016, make the checks pass and
cover PostgreSQL, separate releasing from merging, and take secrets out of the current files.

## Technical Context

**Language/Version**: Python 3.12, TypeScript with Vue 3, PowerShell for releases

**Primary Dependencies**: FastAPI 0.111, SQLAlchemy 2.0, Alembic 1.13, Ruff 0.17.8 (pinned)

**Storage**: PostgreSQL 16

**Testing**: pytest on SQLite and on PostgreSQL

**Target Platform**: AWS Lightsail container and CloudFront

**Project Type**: Web service with a website

**Constraints**: No API change. No change to databases that already ran 008.

**Scale/Scope**: 18 migrations, 97 existing tests

## Constitution Check

| Principle | Result |
| --- | --- |
| I. Privacy | Pass. No response changes. |
| II. API contract | Pass. A race that gave no error now gives the existing 409. |
| III. Tests first | Pass. Tests run on both databases from here on. |
| IV. Live systems | Pass. Merging stops releasing. Migration 016 stops on duplicates. |
| V. Secrets | Pass. Values move to the environment. History still holds the old ones. |
| VI. Simple | Pass. No new service or library. |

## Project Structure

### Documentation (this feature)

```text
specs/001-reliable-foundation/
├── spec.md
├── plan.md
├── research.md
├── quickstart.md
├── tasks.md
└── checklists/requirements.md
```

### Source Code (repository root)

```text
.github/workflows/ci.yml
alembic/versions/008_membership_plans.py
alembic/versions/016_restore_one_active_subscription.py
app/models/{membership_plan,tenant,user}.py
app/routers/membership_plans.py
scripts/{deploy.ps1,_do_deploy.py}
terraform/{variables.tf,terraform.tfvars.example}
tests/{conftest,test_membership_plans}.py
ruff.toml, .coveragerc
```

**Structure Decision**: Keep the present layout. No new packages.

## Complexity Tracking

No violations.
