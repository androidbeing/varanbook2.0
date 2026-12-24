# Implementation Plan: Varanbook on Catalyst Data Store

**Branch**: set when work starts | **Date**: 2026-12-24 | **Spec**: [spec.md](./spec.md)

## Summary

Add `app/stores/zoho` behind the interfaces from feature 002. Prove the three hardest tables first,
then build the rest, then set up an empty live project. No data is moved.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: Catalyst REST API through httpx, which is already installed. The Zoho Python
SDK was compared and not used: it blocks while it waits, and it expects to run inside Catalyst.

**Storage**: Catalyst Data Store, India data centre

**Testing**: The store suites from feature 002, and a load script with 20 simultaneous users

**Performance Goals**: 95 of 100 browsing requests within 1 second

**Constraints**: From Zoho's documentation, untested: five conditions and four joins per query, 300
rows per read, no rollback, no safe `+ 1`, and 5,000 rows per table in development. A change that
fails is taken back step by step by the server, and the repair job covers a server that stops midway

**Scale/Scope**: 15 tables, 3 of them in the proof

## Constitution Check

| Principle | Result |
| --- | --- |
| I. Privacy | Tested. Includes the public sign-up check. |
| II. API contract | Pass. Checked by the API comparison from 002. |
| III. Tests first | Pass. The suites exist before the Data Store version. |
| IV. Live systems | Pass. Invented data first. The owner starts the live setup. |
| V. Secrets | Pass. Keys come from environment settings. |
| VI. Simple | One live database. The SQL version stays only for fast tests without a connection. |

## Project Structure

```text
app/stores/zoho/
├── client.py                # sign-in, retries, errors
├── schema.py                # tables and values, worked out from the models
├── table.py                 # reading, writing and taking back changes
├── centres.py ...           # one file per store
└── repair.py                # removes half-made records
scripts/catalyst/{setup,probe,seed_invented,load_test,backup,restore}.py
specs/003-zoho-data-store/proof-report.md
```

**Structure Decision**: The proof uses the real `app/stores/zoho` code, so nothing is thrown away.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
| --- | --- | --- |
| Repair job for half-made records | No rollback is documented | Leaving them would block a family from registering again |
