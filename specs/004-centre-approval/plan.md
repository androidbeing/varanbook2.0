# Implementation Plan: Centre approval and plan rules on the server

**Branch**: set when work starts | **Date**: 2026-12-24 | **Spec**: [spec.md](./spec.md)

## Summary

Add two profile states, a waiting list and two decisions for staff, and one shared check for a valid plan
before an interest is sent. Add a basic approval list to the present website.

## Technical Context

**Language/Version**: Python 3.12, TypeScript with Vue 3

**Primary Dependencies**: Existing only

**Storage**: Through the stores from 002. New fields go in 003's data-model.md, and in migration 017 while tests use SQL

**Testing**: pytest on both databases, and the website type check and build

**Project Type**: Web service with a website

**Constraints**: Older apps must keep working, so refusals keep the text in `detail` and add a `code`

**Scale/Scope**: 4 new addresses, 1 changed address, 1 screen

## Constitution Check

| Principle | Result |
| --- | --- |
| I. Privacy | Improves. Uses the existing visibility check in `profile_access.py`. |
| II. API contract | Pass. New status values reach only the person and their centre. The app must accept unknown values. |
| III. Tests first | Pass. |
| IV. Live systems | Pass. The migration changes no rows. |
| V. Secrets | Not affected. |
| VI. Simple | Pass. |

## API

| Address | Who | Result |
| --- | --- | --- |
| `GET /profiles/waiting` | Staff | People waiting, oldest first, in pages |
| `POST /profiles/{id}/approve` | Staff | 200, or 409 `already_decided` |
| `POST /profiles/{id}/decline` with `reason` | Staff | 200, or 409 `already_decided` |
| `POST /profiles/me/request-approval` | Declined person | 200 |
| `POST /shortlists/` | Member | Adds 403 `plan_required` with the centre's name and number, 403 `not_approved`, and the code `interest_limit_reached` to the present 429 |

## Project Structure

```text
alembic/versions/017_centre_approval.py
app/models/profile.py
app/routers/{profiles,shortlist,public}.py
app/services/{profile_access,membership}.py
frontend/src/views/ApprovalsView.vue
tests/{test_approval,test_plan_rules}.py
```

**Structure Decision**: Keep the rules in services, so the website, app and later stores share them.

## Complexity Tracking

No violations.
