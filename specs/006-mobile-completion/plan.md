# Implementation Plan: Mobile app completion

**Branch**: set when work starts | **Date**: 2026-12-24 | **Spec**: [spec.md](./spec.md)

## Summary

Continue the Flutter app from its merged pull request 1. Build alerts, analytics and crash reports first,
because they do not need the new design, then the screens, then the store releases.

## Technical Context

**Language/Version**: Dart with Flutter 3.50; Python 3.12 on the server

**Primary Dependencies**: Existing Firebase libraries, plus Firebase Messaging. The server uses the
installed `firebase-admin`.

**Storage**: `user_devices` exists. What a person switched off is kept on their account, so no
extra read is needed. New table: announcements

**Testing**: Flutter tests, builds and emulator starts on GitHub; pytest on the server; real devices for alerts

**Target Platform**: Android 7 and later, iOS 15.5 and later, phones and tablets

**Project Type**: Mobile app with web service

**Constraints**: Google requires Android 16 as target, and 16 KB memory pages from 1 February 2027. Apple
requires Xcode 26.

**Scale/Scope**: Members and Info Centres. No admin screens.

## Constitution Check

| Principle | Result |
| --- | --- |
| I. Privacy | Pass. Alerts name nobody, and the profile ID leaves analytics. |
| II. API contract | Pass. Additions only. |
| III. Tests first | Pass. |
| IV. Live systems | Pass. Uses a separate test app and test server. |
| V. Secrets | Pass. Signing keys stay in GitHub's secret settings. |
| VI. Simple | The server sends alerts straight to Firebase, which removes the queue. |

## Project Structure

```text
# androidbeing/varanbook_mobile
lib/, test/, android/, ios/, .github/workflows/

# this repository
app/services/notification.py
app/routers/notifications.py
app/stores/
```

**Structure Decision**: The specs stay here because the server work is here. App tasks name the app
repository.

## Complexity Tracking

No violations.
