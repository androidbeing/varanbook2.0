# Varanbook Constitution

## Core Principles

### I. Families' privacy is enforced on the server

- Every response that carries a member's details MUST pass through `app/services/profile_access.py`,
  or its successor. Hiding data only on screen does not count.
- A phone number MUST NOT leave the server until both families accept.
- Every query on centre-owned data MUST be limited to the caller's centre.
- Names, phone numbers, caste, religion and horoscope details MUST NOT be sent to analytics, crash
  reports, logs or lock-screen notifications.

Rationale: profiles hold caste, religion and family details, and centres' reputations rest on trust.

### II. The API is a contract

- The website and the released mobile app use the same API. Existing addresses, fields and meanings
  MUST keep working. New fields and new addresses are allowed.
- A breaking change MUST raise the minimum supported app version, and its spec MUST say so.

Rationale: a phone app cannot be updated for everyone at once.

### III. Tests come first

- Behaviour changes MUST start with a test that fails for the expected reason.
- The server suite MUST pass on SQLite and on PostgreSQL before merge.
- Migrations MUST run on an empty database and on one at the previous version.

Rationale: SQLite alone has hidden broken migrations. When feature 003 ends, the store suites on
Catalyst Data Store replace the PostgreSQL and migration checks.

### IV. Real data and live systems change only on purpose

- Merging MUST NOT change the live API, its database or varanbook.in. A person starts those releases.
  Vercel's separate copy of the website updates on merge.
- A migration MUST NOT delete or rewrite members' data without the owner's approval. If it meets
  data that it cannot handle, it MUST stop and say what to fix.
- Trials and tests MUST use invented data.

Rationale: a mistake here reaches real families and may not be reversible.

### V. Secrets stay out of the repository

- Passwords, keys and tokens MUST come from the environment or an ignored file. The repository is
  public, so anything committed is treated as leaked and MUST be replaced.

### VI. Simple, bilingual and usable on any device

- Screens MUST work on phone, tablet and desktop, and text MUST be ready for English and Tamil.
- Wording MUST be plain. Members and centre staff never see words such as "tenant" or "slug".
- Choose the simplest design that meets the spec. New services or libraries need a reason in the plan.

## Business Rules Already Decided

Decided by the owner on 23 December 2026. A spec that changes one MUST name it.

- Members pay at the centre. The phone app shows plan status only, with no price or payment button.
- A centre approves a new member before other members see the profile.
- A member without a plan may browse and answer interests. Sending an interest needs a plan.
- The first mobile release serves Members and Info Centres. Admin stays on the website.
- Admin sees counts, limits and staff, not member profiles.
- No automatic horoscope matching in the first release.
- Catalyst Data Store is the live database from now on (decided 24 December 2026). The AWS database is
  not in use, so there is no data to move. PostgreSQL and SQLite remain for tests until feature 003 ends.

## Development Workflow

1. Each piece of work has a folder in `specs/` with `spec.md`, `plan.md` and `tasks.md`.
2. Work is taken in the order given in `specs/README.md`, one feature and one pull request at a time.
3. A task is ticked only when its code is written and its check has passed.
4. A feature that waits for the owner is marked blocked, and the next unblocked one is taken.

## Governance

This constitution takes precedence over other practices in this repository. The owner approves
amendments through a pull request that explains the change. Versions follow semantic versioning:
major for removing or redefining a principle, minor for a new principle or section, patch for
wording. Every plan includes a Constitution Check, and every pull request review confirms it.

**Version**: 1.1.0 | **Ratified**: 2026-12-24 | **Last Amended**: 2026-12-24
