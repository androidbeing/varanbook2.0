# Tasks: Mobile app completion

**Input**: [Design documents](./)

**Prerequisites**: plan.md, spec.md. Paths starting `mobile:` are in `androidbeing/varanbook_mobile`.

**Tests**: Required by the constitution.

Built before this list: the nine bug fixes, Flutter 3.50, iOS setup, automatic builds, phone code sign-in,
report and block, account deletion, partner preferences, clearing profile fields, and the full interests list with a status filter on
received interests. They pass 56 app tests against a stand-in server, not yet the live one.

## Phase 1: Setup (waits for the owner)

- [x] T001 Owner: merge app pull request 1 in `androidbeing/varanbook_mobile`
- [ ] T002 Owner: add the iOS app and the two test apps in Firebase, and provide their files for `mobile:ios/`, with its URL scheme for phone codes, and `mobile:android/app/`
- [ ] T003 Owner: approve a separate test server and its cost, recorded in `specs/006-mobile-completion/test-server.md`
- [ ] T004 Owner: say whether the Google Play account was opened after 13 November 2023, recorded in `specs/006-mobile-completion/release.md`

## Phase 2: Foundational

- [X] T005 Send alerts straight to Firebase for every device, and drop devices that no longer exist, in `app/services/notification.py`
- [X] T006 Add alert choices in `app/models/notification.py` and `app/models/user.py`, with a migration, and `app/routers/notifications.py`

## Phase 3: User Story 1 - Know at once (P1)

**Goal**: Private alerts that open the right screen. **Independent test**: `tests/test_notifications.py` and four devices.

- [X] T007 [US1] Write failing tests for each event, choice and signed-out device in `tests/test_notifications.py`
- [X] T008 [US1] Send alerts for interests, plan dates, approval, joining and reports from `app/routers/` and the scheduled jobs
- [ ] T009 [US1] Register, renew and remove the device in `mobile:lib/services/push_service.dart`
- [ ] T010 [US1] Open the right screen in all three app states in `mobile:lib/services/push_service.dart`
- [ ] T011 [US1] Ask after the first interest, and add the switches, in `mobile:lib/screens/`
- [ ] T011a [US1] Let a declined member ask the centre again from My Profile in `mobile:lib/screens/`
- [ ] T008a [US1] Add the new columns (`users.muted_alerts`, and `filled_for`, `join_step`, `photos_centre_only` and `decline_final` on `profiles`, `stage` and `stage_note` on `shortlists`) and the `announcements`, `staff_notes`, `saved_profiles` and `payment_claims` tables to the Zoho test project with `setup --tables-only --apply`, and send one real alert, when T002 is done and the free allowance renews
- [ ] T008b [US1] Owner: have the Tamil alerts in `app/services/notification.py` checked by a Tamil speaker
- [X] T012 [P] [US1] Add centre announcements in `app/routers/notifications.py`

## Phase 4: User Story 4 - Problems and progress (P2, does not need the design)

**Goal**: Useful, private reports. **Independent test**: the full journey and a test crash.

- [ ] T013 [P] [US4] Count the agreed steps, and stop sending profile IDs, in `mobile:lib/services/analytics_service.dart`
- [ ] T014 [P] [US4] Report handled failures, and keep test crashes apart, in `mobile:lib/services/`
- [ ] T015 [US4] Upload the files that make crashes readable in `mobile:.github/workflows/`

## Phase 5: User Story 2 - The member app (P1, waits for the approved design)

**Goal**: The full journey on four devices. **Independent test**: `mobile:integration_test/member_test.dart`.

- [ ] T016 [US2] Add English and Tamil in `mobile:lib/l10n/`
- [ ] T017 [US2] Build phone and tablet layouts in `mobile:lib/layout/`
- [ ] T018 [US2] Open join links and QR codes in `mobile:lib/router/`, `mobile:android/` and `mobile:ios/`
- [ ] T018a [US2] Serve `assetlinks.json` and `apple-app-site-association` at `/.well-known/` on the website, so that links open the app. Needs the owner's Android signing key fingerprint and Apple team
- [ ] T019 [US2] Rebuild joining and profile steps, M01 to M11, in `mobile:lib/screens/`
- [X] T020 [US2] Rebuild matches, interests and account, M12 to M31, in `mobile:lib/screens/`
- [X] T021 [US2] Show saved content without a connection in `mobile:lib/services/`
- [X] T022 [P] [US2] Create a horoscope through the server, only with the member's consent, in `app/routers/horoscope.py`
- [ ] T022a [US2] Ask for that consent and use the new address in `mobile:lib/screens/`, and in `frontend/src/views/MyProfileView.vue` after the server is released
- [X] T031 [US2] Add a status filter to sent interests in `app/routers/shortlist.py`
- [ ] T031a [US2] Use it in `mobile:lib/screens/`

## Phase 6: User Story 3 - Run a centre (P2, waits for the approved design)

**Goal**: A day's work without the website. **Independent test**: `mobile:integration_test/centre_test.dart`.

- [X] T023 [US3] Build Today, approval and the full member list, C13 to C15, in `mobile:lib/screens/admin/`
- [X] T024 [US3] Add members one by one or by file in `mobile:lib/screens/admin/`
- [X] T025 [US3] Build interests, plans and reports in `mobile:lib/screens/admin/`
- [X] T026 [US3] Build centre details, logo, communities and the join QR code in `mobile:lib/screens/admin/`

## Phase 7: User Story 5 - Get it from the stores (P3)

**Goal**: Both stores approve. **Independent test**: install from each store.

- [X] T027 [US5] Check accessibility, slow networks and security, recorded in `specs/006-mobile-completion/release.md`
- [X] T028 [US5] Prepare store pages, privacy answers and the account deletion page in `specs/006-mobile-completion/release.md` and `frontend/src/views/`
- [ ] T029 [US5] Owner: run a beta with one real centre, and Google's 14-day test if needed
- [ ] T030 [US5] Owner: approve each store release

## Dependencies & Execution Order

T005 to T010, T013 to T015 and T031 can be built now. Alerts and crash reports are tested on devices after T002 and T003. Phases 5
and 6 wait for the design approved in feature 005, and for feature 004. Phase 7 needs all the others.

## Implementation Strategy

Build alerts and reports while the design is being approved, then members, then centres.
