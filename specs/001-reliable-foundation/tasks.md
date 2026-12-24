# Tasks: Reliable database setup, checks and releases

**Input**: [Design documents](./)

**Prerequisites**: plan.md, spec.md, research.md

**Tests**: Required by the constitution.

## Phase 1: Setup

- [x] T001 Install Spec Kit 1.5.1 for Claude Code in `.specify/` and `.claude/skills/`
- [x] T002 [P] Pin Ruff 0.17.8 and record accepted exceptions in `ruff.toml`

## Phase 2: Foundational

- [x] T003 Close the test database at the end of the run, and allow PostgreSQL through `TEST_DATABASE_URL`, in `tests/conftest.py`
- [x] T004 [P] Measure coverage across greenlets in `.coveragerc`

**Checkpoint**: The test run ends by itself on both databases.

## Phase 3: User Story 1 - Set up a new database (P1)

**Goal**: One command prepares an empty database. **Independent test**: `alembic upgrade head`.

- [x] T005 [US1] Remove `max_interests` from the seed in `alembic/versions/008_membership_plans.py`
- [x] T006 [US1] Make the models agree with the migrations in `app/models/user.py` and `app/models/tenant.py`, so that `alembic check` finds nothing

## Phase 4: User Story 4 - One active membership (P2, before US2 because CI checks it)

**Goal**: The database refuses a second active plan. **Independent test**: `tests/test_membership_plans.py`.

- [x] T007 [US4] Write failing tests for two active plans, reassignment after cancelling, and the 409 answer in `tests/test_membership_plans.py`
- [x] T008 [US4] Declare the rule in `app/models/membership_plan.py`
- [x] T009 [US4] Restore the rule in `alembic/versions/016_restore_one_active_subscription.py`, stopping when duplicates exist
- [x] T010 [US4] Answer 409 when two assignments collide in `app/routers/membership_plans.py`

## Phase 5: User Story 5 - No secrets in the code (P2)

**Goal**: No live secret in current files. **Independent test**: search the files.

- [x] T011 [US5] Read the database address and signing key from the environment in `scripts/_do_deploy.py`

## Phase 6: User Story 3 - Release only on purpose (P1)

**Goal**: Merging releases nothing. **Independent test**: read the job conditions.

- [x] T012 [US3] Start the release jobs by hand only in `.github/workflows/ci.yml`
- [x] T013 [US3] Send the Firebase settings, and stop first when they are missing, in `scripts/deploy.ps1`
- [x] T014 [P] [US3] Add the settings to `terraform/variables.tf` and `terraform/terraform.tfvars.example`

## Phase 7: User Story 2 - Trust the checks (P1)

**Goal**: Checks pass and mean something. **Independent test**: the pull request's checks.

- [x] T015 [US2] Fix style findings and format `app/` and `tests/`
- [x] T016 [US2] Correct the settings, and add the upgrade, `alembic check`, both databases and the website build, in `.github/workflows/ci.yml`

## Phase 8: Polish

- [x] T017 [P] Describe the checks and the release settings in `README.md`
- [x] T018 Run every step in `specs/001-reliable-foundation/quickstart.md` before the live-release list
- [ ] T019 See all checks pass on the pull request

## Dependencies & Execution Order

T003 comes before every test task. T007 comes before T008 to T010. T005, T006 and T009 come before
T016. Phases 5 and 6 are independent of the others. T014 can run beside T013.

## Implementation Strategy

All stories ship in one pull request, because making the checks pass without T012 would start live
releases.
