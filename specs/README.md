# Varanbook roadmap

Work is taken from top to bottom, one pull request at a time. Each folder holds a `spec.md` (what
and why), a `plan.md` (how) and a `tasks.md` (the steps, ticked as they are finished).

| # | Feature | Owner's request | State |
| --- | --- | --- | --- |
| [001](001-reliable-foundation/spec.md) | Reliable database setup, checks and releases | Needed by all three | Done |
| [002](002-data-layer/spec.md) | One data layer for all database calls | 1. Zoho Data Store | Finished |
| [003](003-zoho-data-store/spec.md) | Varanbook on Catalyst Data Store | 1. Zoho Data Store | Built. The speed test, a real restore and the live project remain |
| [004](004-centre-approval/spec.md) | Centre approval and plan rules on the server | 2. UX, 3. Mobile | Built. Centres need the [notice](004-centre-approval/notice.md) before the release |
| [005](005-web-redesign/spec.md) | Website redesign | 2. UX | In progress. The [design](005-web-redesign/design.md) is approved. The base, sign in and joining are built |
| [006](006-mobile-completion/spec.md) | Mobile app completion | 3. Mobile | In progress on the server. Part blocked: see its tasks |

If a blocked feature is reached, the next ready one is taken instead.

## Working with Spec Kit

The files come from [Spec Kit](https://github.com/github/spec-kit) 1.5.1. In Claude Code, the
commands are `/speckit-specify`, `/speckit-plan`, `/speckit-tasks` and `/speckit-implement`. Project
rules are in [`.specify/memory/constitution.md`](../.specify/memory/constitution.md).
Before starting a feature, point your local `.specify/feature.json` at its folder:
`{"feature_directory": "specs/002-data-layer"}`.

## Background

- [Database plan](https://claude.ai/artifact/4G4mwvrzEBLfS8Dokmu2PC)
- [Redesign plan](https://claude.ai/artifact/VoaxNwNNLR2Qt4gBXSN9qX) and
  [wireframes](https://claude.ai/artifact/NjPnrsdwkWAcA85qFWHgQR)
- [Mobile plan](https://claude.ai/artifact/ApsvTYu2kRnccLaP39wGoW)

These pages are private to the owner. The specs repeat what is needed to do the work.
