# Implementation Plan: One data layer for all database calls

**Branch**: set when work starts | **Date**: 2026-12-24 | **Spec**: [spec.md](./spec.md)

## Summary

Move about 230 lines of database access from `app/routers`, `app/services`, `app/auth` and
`app/middleware` into `app/stores`. Each store has an interface and a PostgreSQL version. Handlers
receive the stores through one unit of work.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: FastAPI, SQLAlchemy 2.0. No new library.

**Storage**: The existing SQL code now, Catalyst Data Store in feature 003. The interface is shaped for Data Store.

**Testing**: pytest on SQLite and PostgreSQL

**Project Type**: Web service

**Constraints**: No API change. Data Store allows five conditions and four joins per query, and has
no rollback, so store operations are named after a purpose, such as `find_matches`, and never accept
free-form queries.

**Scale/Scope**: 12 routers, 80 addresses, 15 tables

## Constitution Check

| Principle | Result |
| --- | --- |
| I. Privacy | Improves. The centre filter moves to one place. |
| II. API contract | Pass. The API description is compared automatically. |
| III. Tests first | Pass. Separation tests are written before each area moves. |
| IV. Live systems | Pass. No migration. |
| V. Secrets | Not affected. |
| VI. Simple | One new layer. The approved database plan requires it. |

## Design

- `Scope` is either `Scope.centre(id)` or `Scope.all_centres()`. Stores for centre-owned records take
  it when they are created, so a call cannot forget it.
- `UnitOfWork` holds the stores and the transaction. `get_uow` replaces `get_db` in handlers.
- Stores return the existing model objects at first. The Data Store version will build the same
  objects, so handlers and response schemas stay as they are.
- Store operations load what a response needs, because Data Store cannot load links on demand.

## Project Structure

```text
app/stores/
├── __init__.py        # get_uow, open_uow
├── base.py            # Scope, errors (NotUnique, OutsideScope)
├── interfaces.py      # one interface per store, and UnitOfWork
└── postgres/          # accounts, centres, profiles, interests, plans, files, safety, audit
tests/stores/          # one contract suite per store, reused for Data Store later
tests/test_architecture.py
tests/snapshots/openapi.json
```

**Structure Decision**: Group stores by what is saved together, not one per table.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
| --- | --- | --- |
| A layer between handlers and database | It allows a second database and one centre filter | Editing each handler twice would repeat the filter 80 times |
