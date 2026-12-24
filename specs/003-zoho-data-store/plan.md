# Implementation Plan: Zoho Data Store trial, then the move

**Branch**: set when work starts | **Date**: 2026-12-24 | **Spec**: [spec.md](./spec.md)

## Summary

Phase A is a small, separate trial in `trials/zoho/`. Its report ends with a decision. Phase B, only if
the owner says yes, adds `app/stores/zoho` against the interfaces from feature 002, then a rehearsed move.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: Catalyst REST API through httpx, which is already installed. The Zoho Python
SDK is compared during the trial.

**Storage**: Catalyst Data Store, India data centre

**Testing**: The store suites from feature 002, and a load script with 20 simultaneous users

**Performance Goals**: 95 of 100 browsing requests within 1 second

**Constraints**: From Zoho's documentation, untested: five conditions and four joins per query, 30
columns and 300 rows per read, no documented rollback, and 5,000 rows per table in development

**Scale/Scope**: 3 tables in the trial, 15 in the move

## Constitution Check

| Principle | Result |
| --- | --- |
| I. Privacy | Tested. Includes the public sign-up check. |
| II. API contract | Pass. Checked by the API comparison from 002. |
| III. Tests first | Pass. The suites exist before the Zoho version. |
| IV. Live systems | Pass. Invented data first, and the owner approves the move. |
| V. Secrets | Pass. Keys come from environment settings. |
| VI. Simple | A second database version, only if the trial passes. |

## Project Structure

```text
trials/zoho/                 # Phase A, deleted after the decision
├── client.py
├── seed.py
├── scenarios.py
└── load.py
specs/003-zoho-data-store/trial-report.md
app/stores/zoho/             # Phase B
scripts/move/{export,load,verify,copy_back}.py
```

**Structure Decision**: Keep the trial out of `app/`, so it can never reach the live service.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
| --- | --- | --- |
| Repair job for half-made records | No rollback is documented | Leaving them would block a family from registering again |
