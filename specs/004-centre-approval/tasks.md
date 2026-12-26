# Tasks: Centre approval and plan rules on the server

**Input**: [Design documents](./)

**Prerequisites**: plan.md, spec.md, data-model.md. Features 001 and 002 merged.

**Tests**: Required by the constitution.

## Phase 1: Setup

- [X] T001 Check how the mobile app treats an unknown profile status and a 403 with a `code`, and record it in `specs/004-centre-approval/research.md`

## Phase 2: Foundational

- [X] T002 Add the states and fields from `data-model.md` (`Profile.status`, `Profile.reviewed_by_id`, `Profile.reviewed_at`, `Profile.decline_reason`) in `app/models/profile.py` and `alembic/versions/017_centre_approval.py`
- [X] T003 Let refusals carry a fixed `code` beside `detail` in `app/main.py`

## Phase 3: User Story 1 - The centre approves (P1)

**Goal**: Nobody is visible before approval. **Independent test**: `tests/test_approval.py`.

- [X] T004 [US1] Write failing tests for each scenario and each address that shows members in `tests/test_approval.py`
- [X] T005 [US1] Start people who join by link as `pending` in `app/routers/public.py`
- [X] T006 [US1] Hide `pending` and `declined` people, and stop them browsing, in `app/services/profile_access.py`
- [X] T007 [US1] Stop profile editing from changing `Profile.status` (`data-model.md`) in `app/routers/profiles.py`
- [X] T008 [US1] Add the waiting list, approve, decline and ask-again addresses in `app/routers/profiles.py`
- [X] T009 [P] [US1] Add approval and decline emails in `app/services/email.py`
- [X] T010 [US1] Add a basic approval list for staff in `frontend/src/views/ApprovalsView.vue` and `frontend/src/router/index.ts`
- [X] T011 [US1] Show the waiting or declined state to the person in `frontend/src/views/MyProfileView.vue`

## Phase 4: User Story 2 - Sending needs a plan (P2)

**Goal**: No plan, no sending. **Independent test**: `tests/test_plan_rules.py`.

- [X] T012 [US2] Write failing tests for no plan, ended plan, limit reached, and answering without a plan in `tests/test_plan_rules.py`
- [X] T013 [US2] Decide in one place whether a member may send in `app/services/membership.py`
- [X] T014 [US2] Use it when sending an interest in `app/routers/shortlist.py`
- [X] T015 [US2] Show the reason and the centre's contact in `frontend/src/views/ProfilesView.vue` (`ProfileDetailView.vue` has no button to send)

## Phase 5: Polish

- [X] T016 Pass the full suite on both databases, and check both flows in a browser
- [X] T017 Write a short notice for centres about both changes in `specs/004-centre-approval/notice.md`

## Dependencies & Execution Order

T002 and T003 come first. Tests come before code in each story. The stories are independent. T010 must
ship with T005.

## Implementation Strategy

User Story 1 alone is a useful release. Release User Story 2 after centres have been told.
