# Implementation Plan: Website redesign

**Branch**: set when work starts | **Date**: 2026-12-24 | **Spec**: [spec.md](./spec.md)

## Summary

Design first, then replace the website one flow at a time inside the present Vue project. Server work
for each flow is built just before its screens, and is shared with the mobile app.

## Technical Context

**Language/Version**: TypeScript, Vue 3, Vuetify 3; Python 3.12 on the server

**Primary Dependencies**: Add `vue-i18n` for two languages and Playwright for flow tests

**Storage**: Catalyst Data Store through the stores from 002. New tables: saved profiles, payment claims, invitations

**Testing**: pytest, Playwright at phone, tablet and desktop sizes, and axe for accessibility

**Project Type**: Website with web service

**Constraints**: Each flow replaces its old screens in one pull request. No separate second site.

**Scale/Scope**: 59 wireframes: 35 Member, 15 Info Centre, 9 Admin. Some are for the phone app only.

## Constitution Check

| Principle | Result |
| --- | --- |
| I. Privacy | Pass. Closes the admin's access to profiles. |
| II. API contract | Pass, except FR-008: the admin's profile access ends, as the owner decided. |
| III. Tests first | Pass. |
| IV. Live systems | Pass. |
| V. Secrets | Not affected. |
| VI. Simple | Two added tools, each required by a requirement. |

## Project Structure

```text
frontend/src/design/        # colours, type, shared parts
frontend/src/locales/       # en.json, ta.json
frontend/src/flows/         # join, today, matches, payments, admin
frontend/e2e/               # flow tests
app/routers, app/services, app/stores
```

**Structure Decision**: Group screens by flow, because the redesign is organised around flows.

## Complexity Tracking

No violations.
