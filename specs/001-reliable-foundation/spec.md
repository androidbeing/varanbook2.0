# Feature Specification: Reliable database setup, checks and releases

**Feature Branch**: `claude/project-thread-x9amaq`

**Created**: 2026-12-24

**Status**: Done, merged 24 December 2026

**Input**: "Prepare the tasks using Spec Kit and take one after another." This is the first step of
the database plan ("make today's system safe"), and the redesign and mobile work rely on it too.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Set up a new database (Priority: P1)

The owner creates an empty database, for testing, for a rehearsal or after a disaster, and the
upgrade command prepares it completely.

**Why this priority**: Today it stops halfway, so no test server or rehearsal of a move is possible.

**Independent Test**: Run the upgrade on an empty PostgreSQL database.

**Acceptance Scenarios**:

1. **Given** an empty database, **When** the upgrade runs, **Then** it finishes and holds the three
   plans, with 10, 30 and unlimited interests.
2. **Given** a database at the previous version, **When** the upgrade runs, **Then** only new steps
   run and no member data changes.

### User Story 2 - Trust the automatic checks (Priority: P1)

The owner opens a pull request and sees whether it is safe, because checks pass for good code and
fail for bad code.

**Why this priority**: Checks have failed on every recent run, so they say nothing about a change.

**Independent Test**: Open a pull request and see all checks finish and pass.

**Acceptance Scenarios**:

1. **Given** this change, **When** the checks run, **Then** style, server tests, the full database
   upgrade and the website build all pass.
2. **Given** a model that no longer matches the migrations, **When** the checks run, **Then** they fail.

### User Story 3 - Release only on purpose (Priority: P1)

The owner merges when ready and releases later. Merging never changes the live service.

**Why this priority**: Once the checks pass, today's setup would release every merge at once. The
merged phone sign-in change needs Firebase settings on the live server first.

**Independent Test**: Read the workflow and confirm that a push cannot start a release job.

**Acceptance Scenarios**:

1. **Given** passing checks, **When** a pull request is merged, **Then** the live API, its database and varanbook.in do not change.
2. **Given** missing Firebase settings, **When** the owner runs the release script, **Then** it stops
   before changing anything and names what is missing.

### User Story 4 - One active membership per member (Priority: P2)

Two staff members assign a plan to the same member at the same moment. One succeeds. The other is
told that the member already has a plan.

**Why this priority**: The database rule was removed by accident, so a member can get two plans.

**Independent Test**: Try to store two active memberships for one member.

**Acceptance Scenarios**:

1. **Given** a member with an active plan, **When** a second is stored at the same moment, **Then** it
   is refused with "already has an active subscription".
2. **Given** a cancelled plan, **When** a new one is assigned, **Then** it succeeds.

### User Story 5 - No secrets in the code (Priority: P2)

Someone reading the public repository finds no working password or key in the current files.

**Why this priority**: The production database password and signing key are in a script today.

**Independent Test**: Search the current files for them.

**Acceptance Scenarios**:

1. **Given** the current files, **When** they are searched, **Then** no live password or key is found.

### Edge Cases

- A database already holds two active memberships for a member: the upgrade stops, says how many
  members are affected, and changes nothing.
- The old password and key stay in the repository's history. Only replacing them makes them harmless,
  and only the owner can do that.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The upgrade MUST complete on an empty database.
- **FR-002**: Databases that have already run the existing steps MUST NOT need any repair.
- **FR-003**: Checks MUST run on every pull request and cover style, server tests on both supported
  databases, the full upgrade, model and migration agreement, and the website build.
- **FR-004**: Pushing or merging MUST NOT change the live API, its database or varanbook.in.
- **FR-005**: The release script MUST pass the phone verification settings to the live server, and
  MUST stop before any change when they are missing in production.
- **FR-006**: The database MUST refuse a second active membership for a member in a centre, and the
  API MUST answer 409 with the existing message.
- **FR-007**: Current files MUST NOT contain a live password or key.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An empty database is ready with one command and no manual repair.
- **SC-002**: All checks pass on the pull request, for the first time since at least June 2026.
- **SC-003**: No release to the live service starts without a person starting it.
- **SC-004**: Two simultaneous plan assignments never leave a member with two active plans.

## Assumptions

- The live server is the Lightsail service that `scripts/deploy.ps1` releases to. The workflow's
  Lambda release has never succeeded in the visible runs, so it is kept but started by hand only.
- The owner replaces the exposed password and signing key. Replacing the signing key signs everyone out.
- Vercel builds its own copy of the website on every merge to `main`. It does not serve varanbook.in, and
  it is left as it is.
- Replacing secrets, releasing and running the live upgrade are outside this feature.
