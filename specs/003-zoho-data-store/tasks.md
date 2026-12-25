# Tasks: Varanbook on Catalyst Data Store

**Input**: [Design documents](./)

**Prerequisites**: plan.md, spec.md, data-model.md

**Tests**: Required by the constitution.

## Phase 1: Setup

- [x] T001 Owner: create a Catalyst project for testing in the India data centre and save `ZOHO_CLIENT_ID`, `ZOHO_CLIENT_SECRET`, `ZOHO_REFRESH_TOKEN` and `CATALYST_PROJECT_ID` in the project's environment settings

## Phase 2: Foundational

- [x] T002 Sign in, refresh the access token, and retry when limited, in `app/stores/zoho/client.py`, tested without a connection
- [x] T003 Add the `DATA_BACKEND` setting in `app/config.py` and choose the stores in `app/stores/__init__.py`
- [x] T004 Create and check the tables with `scripts/catalyst/setup.py` (all 15 tables are complete on the test project)
- [x] T004a Settle what Zoho's documentation leaves open with `scripts/catalyst/probe.py` (all 23 checks passed on 24 December 2026)

## Phase 3: User Story 1 - Know early that it is fast and safe (P1)

**Goal**: Limits known before the rest is built. **Independent test**: `proof-report.md`.

- [x] T005 [US1] Build centres and accounts in `app/stores/zoho/`, passing their suites
- [x] T006 [US1] Build profiles, with `browse_key`, and interests, with `pair_key`, in `app/stores/zoho/`, passing their suites
- [x] T007 [US1] Remove half-made records in `app/stores/zoho/repair.py`, and save a new member's account last, so a registration that stops keeps no email or phone in use
- [ ] T008 (both scripts are written; the free allowance of 5,000 added rows a month ended after 4,900 accounts and no profiles, so the test needs a payment method or the next month) [US1] Fill the test project with invented members in `scripts/catalyst/seed_invented.py`, and measure 20 people browsing in `scripts/catalyst/load_test.py`. Run it near Zoho's data centre: from the development container one question takes 0.25 s, nearly all of it distance
- [ ] T009 [US1] Check what an outside sign-up can read
- [ ] T010 [US1] Write results and measured cost in `specs/003-zoho-data-store/proof-report.md`

**Checkpoint**: If a scenario fails, tell the owner before going on.

## Phase 4: User Story 2 - The whole service on Data Store (P1)

**Goal**: No AWS database needed. **Independent test**: the store suites on Data Store.

- [x] T011 [US2] Build plans, with prices in paise and `active_key`, in `app/stores/zoho/plans.py`
- [x] T012 [P] [US2] Build safety and the activity log in `app/stores/zoho/` (files need no store, see 002 T012)
- [x] T013 [US2] Start the server without `DATABASE_URL` when Data Store is chosen, in `app/config.py` and `app/database.py`
- [x] T013a [US2] Use the whole app on the test project with `scripts/catalyst/check_app.py`, and ask Zoho each question only once per request (all 22 checks passed on 24 December 2026)
- [x] T014 [US2] Send the Catalyst settings instead of the AWS database settings in `scripts/deploy.ps1`, `scripts/_do_deploy.py` and `terraform/`
- [x] T014a [US2] Run the regular jobs once, in a container of their own, in `app/jobs.py`, and erase deleted accounts there too

## Phase 5: User Story 3 - Open with a clean database (P2)

**Goal**: An empty live project, ready for the first centre. **Independent test**: a second empty project.

- [x] T015 [US3] Create the first admin and the membership plans, safely repeatable, in `scripts/catalyst/setup.py` and `first_records.py`
- [x] T016 [US3] Copy and restore the data in `scripts/catalyst/backup.py` and `scripts/catalyst/restore.py`, and try it once
- [ ] T016a [US3] Restore a copy from the real test project into a spare one, when the free allowance renews
- [ ] T016b [US3] Make a copy of the live data every day into the folder on the owner's computer, when the live project exists
- [ ] T017 [US3] Owner: create the live Catalyst project, approve the date and start the release

## Phase 6: Polish

- [ ] T018 Remove the PostgreSQL checks and migrations, and describe Data Store in `README.md`
- [ ] T019 Owner: delete the unused AWS database, if one still exists

## Dependencies & Execution Order

T002 and T003 need only the first part of 002. T005 onwards each need their area from 002, and their
suites run against Zoho only after T001. T018 waits until the live service has run on Data Store.
