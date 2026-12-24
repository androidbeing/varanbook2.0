# Tasks: Zoho Data Store trial, then the move

**Input**: [Design documents](./)

**Prerequisites**: plan.md, spec.md, data-model.md

**Tests**: Required by the constitution.

## Phase 1: Setup (waits for the owner)

- [ ] T001 Owner: create the `varanbook-trial` Catalyst project in the India data centre and save `ZOHO_CLIENT_ID`, `ZOHO_CLIENT_SECRET`, `ZOHO_REFRESH_TOKEN` and `CATALYST_PROJECT_ID` in the project's environment settings

## Phase 2: Foundational

- [ ] T002 Connect, refresh the access token and retry when limited in `trials/zoho/client.py`
- [ ] T003 Create the trial tables from `data-model.md` and fill them with invented members in `trials/zoho/seed.py`

## Phase 3: User Story 1 - Decide from evidence (P1)

**Goal**: A report the owner can decide from. **Independent test**: `trials/zoho/scenarios.py`.

- [ ] T004 [US1] Compare browsing results with PostgreSQL for each filter in `trials/zoho/scenarios.py`
- [ ] T005 [US1] Test duplicate interests, blank phone numbers and interrupted registration in `trials/zoho/scenarios.py`
- [ ] T006 [P] [US1] Measure browsing with 20 simultaneous users in `trials/zoho/load.py`
- [ ] T007 [US1] Check what an outside sign-up can read in `trials/zoho/scenarios.py`
- [ ] T008 [US1] Write results, measured cost and open questions for Zoho in `specs/003-zoho-data-store/trial-report.md`

**Gate**: The owner decides. If the answer is no, delete `trials/zoho/` and close this feature.

## Phase 4: User Story 2 - The same service on Data Store (P2, needs 002)

**Goal**: Either database by one setting. **Independent test**: the store suites on both.

- [ ] T009 [US2] Add the `DATA_BACKEND` setting in `app/config.py` and choose the stores in `app/database.py`
- [ ] T010 [US2] Build centres and accounts in `app/stores/zoho/`, passing their suites
- [ ] T011 [US2] Build profiles, with `browse_key`, and interests, with `pair_key`, in `app/stores/zoho/`
- [ ] T012 [US2] Build plans, with prices in paise and `active_key`, in `app/stores/zoho/plans.py`
- [ ] T013 [P] [US2] Build files, safety and the activity log in `app/stores/zoho/`
- [ ] T014 [US2] Add the repair job for half-made records in `app/stores/zoho/repair.py`

## Phase 5: User Story 3 - Move without losing data (P3)

**Goal**: A rehearsed, reversible move. **Independent test**: `scripts/move/verify.py`.

- [ ] T015 [US3] Export and load, parents first, in `scripts/move/export.py` and `scripts/move/load.py`
- [ ] T016 [US3] Compare counts, links, prices and sample profiles in `scripts/move/verify.py`
- [ ] T017 [US3] Copy new records back to PostgreSQL in `scripts/move/copy_back.py`
- [ ] T018 [US3] Rehearse with a copy, and record the timing in `specs/003-zoho-data-store/rehearsal.md`
- [ ] T019 [US3] Owner: approve the date, then switch over and test all three roles

## Phase 6: Polish

- [ ] T020 Owner: approve deleting RDS after 30 days read-only and a final backup

## Dependencies & Execution Order

T001 blocks everything. T002 to T008 do not need feature 002. T009 onwards need the gate and 002.

## Implementation Strategy

The trial report is the first deliverable. Phases 4 to 6 are re-planned from its findings.
