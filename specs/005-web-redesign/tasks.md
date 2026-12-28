# Tasks: Website redesign

**Input**: [Design documents](./)

**Prerequisites**: plan.md, spec.md. Features 001, 002 and 004 merged for the build.

**Tests**: Required by the constitution.

## Phase 1: Design (waits for the owner)

- [X] T001 Owner: approve the wireframes or say what to change
- [X] T002 Design one finished screen for each role, in English and Tamil, for approval, linked in `specs/005-web-redesign/design.md`
- [X] T003 Design the full set, with landing, privacy, password reset and the staff reports page, linked in `specs/005-web-redesign/design.md`
- [ ] T004 Owner: try the designs with three families and two staff members

**Gate**: The owner approves the full set.

## Phase 2: Foundational

- [X] T005 Add colours, type and shared parts in `frontend/src/design/` and `frontend/src/plugins/vuetify.ts`, and remove the undefined dark mode button
- [X] T006 [P] Add English and Tamil with a remembered choice in `frontend/src/locales/`
- [X] T007 [P] Add flow tests at three sizes, with accessibility checks, in `frontend/e2e/` and `.github/workflows/ci.yml`
- [X] T008 Build the bottom menu and side menu in `frontend/src/layouts/AppLayout.vue`. The side-by-side layout comes with the first screens that use it (T013, T017)

## Phase 3: User Story 1 - Join and create a profile (P1)

**Goal**: Five steps that save themselves. **Independent test**: `frontend/e2e/join.spec.ts`.

- [X] T009 [US1] Record who fills in the profile, and progress, in `app/models/profile.py` with a migration
- [X] T010 [US1] Build M01 to M05 in `frontend/src/flows/join/`
- [X] T011 [US1] Build M06 to M11 with automatic saving in `frontend/src/flows/join/`
- [ ] T011a [US1] After the server release: join on a real phone with a real code, and add a photo and a horoscope

## Phase 4: User Story 2 - The centre's day (P1)

**Goal**: One list of waiting work. **Independent test**: `frontend/e2e/today.spec.ts`.

- [X] T012 [US2] Provide the Today list in `app/routers/centre.py`
- [X] T013 [US2] Build C01 to C04 and C07 in `frontend/src/flows/today/`
- [X] T014 [US2] Build C05 and C06, adding one person or many, in `frontend/src/flows/adding/`
- [X] T014a [US2] Build a page where staff read and settle member reports (`GET` and `PATCH /reports`), in `frontend/src/flows/today/`. No page shows them today. The design is C16

## Phase 5: User Story 3 - Find and connect (P2)

**Goal**: Two families connect. **Independent test**: `frontend/e2e/connect.spec.ts`.

- [X] T015 [US3] Order matches by preferences, with full filters, in `app/services/matching.py`
- [X] T016 [P] [US3] Add private saving in `app/routers/matches.py`
- [X] T017 [US3] Build M12 to M17 in `frontend/src/flows/matches/`
- [X] T018 [US3] Build M18 to M22 in `frontend/src/flows/matches/`

## Phase 6: User Story 4 - Payments and settings (P3)

**Goal**: Proof beside Confirm. **Independent test**: `frontend/e2e/payment.spec.ts`.

- [X] T019 [US4] Add payment claims with private proof in `app/routers/payments.py`
- [X] T020 [US4] Build M23 and W03 to W05 in `frontend/src/flows/payments/`
- [X] T021 [US4] Build C09 to C11 in `frontend/src/flows/payments/`
- [X] T021a [US4] Build C08 in `frontend/src/flows/pairs/` and C12 in `frontend/src/flows/settings/`

## Phase 7: User Story 5 - Look after centres (P3)

**Goal**: Start and support centres. **Independent test**: `frontend/e2e/admin.spec.ts`.

- [ ] T022 [US5] Add staff invitations, and end the admin's access to profiles, in `app/routers/tenant.py` and `app/services/profile_access.py`
- [ ] T023 [US5] Build A01 to A09 in `frontend/src/flows/admin/`

## Phase 8: Polish

- [ ] T024 Build L01 to L05: the landing page without the horoscope matching claim in `frontend/src/views/LandingView.vue`, the privacy page and password reset
- [ ] T025 Remove replaced screens from `frontend/src/views/`
- [ ] T026 Owner: arrange a Tamil review of `frontend/src/locales/ta.json`

## Dependencies & Execution Order

Phase 1 blocks the build. Phase 2 blocks all flows. Flows then follow the order above, which is the
order agreed in the redesign plan. T015, T016, T019 and T012 can be built before their screens.

## Implementation Strategy

One pull request for each flow. After User Stories 1 and 2, a new member and their centre have a
complete new experience.
