# Tasks: One data layer for all database calls

**Input**: [Design documents](./)

**Prerequisites**: plan.md, spec.md. Feature 001 merged.

**Tests**: Required by the constitution.

## Phase 1: Setup

- [x] T001 Save the current API description in `tests/snapshots/openapi.json`, with a comparison test in `tests/test_api_contract.py`
- [x] T002 [P] Add `tests/test_architecture.py`, which lists files that still use the database directly and fails when the list grows
- [x] T003 [P] Record the number of queries for browsing, profile and interest lists in `tests/test_query_counts.py`

## Phase 2: Foundational

- [x] T004 Create `Scope`, `NotUnique` and `OutsideScope` in `app/stores/base.py`
- [x] T005 Write the store interfaces and `UnitOfWork` in `app/stores/interfaces.py`
- [x] T006 Provide `get_uow` in `app/stores/__init__.py`, sharing `get_db`'s session during the change, and `open_uow` for work outside a request

**Checkpoint**: Areas can move one at a time while the rest still works.

## Phase 3: User Story 1 - Nothing changes (P1)

**Goal**: Every area moves with unchanged results. **Independent test**: the existing suite and T001.

- [x] T007 [US1] Move centres and communities to `app/stores/postgres/centres.py` from `app/routers/tenant.py`, `castes.py`, `public.py` and `app/middleware/tenant.py`
- [x] T008 [US1] Move accounts, sessions and password resets to `app/stores/postgres/accounts.py` from `app/routers/users.py`, `public.py`, `notifications.py` and `app/auth/dependencies.py`
- [x] T009 [US1] Move profiles and partner preferences to `app/stores/postgres/profiles.py` from `app/routers/profiles.py`, `partner_preference.py` and `app/services/profile_access.py`
- [x] T010 [US1] Move interests to `app/stores/postgres/interests.py` from `app/routers/shortlist.py`
- [x] T011 [US1] Move plans and memberships, with the hourly and daily jobs, to `app/stores/postgres/plans.py` from `app/routers/membership_plans.py` and `app/main.py`
- [x] T012 [P] [US1] Move files from `app/routers/files.py` (they are saved on profiles, accounts and centres, and nothing uses `file_records`, so no store of their own is needed)
- [x] T013 [P] [US1] Move blocks, reports, devices and account deletion to `app/stores/postgres/safety.py` from `app/routers/safety.py`, `app/services/devices.py` and `account_deletion.py`
- [x] T014 [P] [US1] Move the activity log to `app/stores/postgres/audit.py` from `app/middleware/audit.py`

## Phase 4: User Story 2 - Centres stay apart (P1)

**Goal**: The centre filter cannot be forgotten. **Independent test**: `tests/stores/test_separation.py`.

- [x] T015 [US2] For every centre-owned store, test that another centre cannot read, change or delete a record in `tests/stores/test_separation.py`, and every address of the server in `tests/test_centre_separation.py`
- [x] T016 [US2] Require a `Scope` when a store is created in `app/stores/base.py`, and mark each admin use of all centres
- [x] T017 [US2] Remove the unused `get_tenant_db` from `app/database.py`

## Phase 5: User Story 3 - The database can be exchanged (P2)

**Goal**: One contained place to replace. **Independent test**: `tests/test_architecture.py`.

- [x] T018 [US3] Empty the list in `tests/test_architecture.py`, so any database call outside `app/stores` fails
- [x] T019 [US3] Turn the store tests into suites that accept any version of a store in `tests/stores/`
- [x] T020 [US3] Describe each operation, with its uniqueness and all-or-nothing rules, in `specs/002-data-layer/contracts/stores.md`

## Phase 6: Polish

- [x] T021 Compare query counts with T003 and fix any increase
- [x] T022 Pass the full suite on both databases

## Dependencies & Execution Order

T001 to T006 come first, then T007 to T014 in order. Write the matching part of T015 before moving
each area. T012 to T014 touch separate files and can run side by side. T018 needs all moves.

## Implementation Strategy

Use one pull request for T001 to T007 to prove the pattern, then one for each large area.
