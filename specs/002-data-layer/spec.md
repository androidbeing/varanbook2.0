# Feature Specification: One data layer for all database calls

**Feature Branch**: set when work starts

**Created**: 2026-12-24

**Status**: Ready

**Input**: "AWS RDS DB used, we need to make it point to Zoho Catalyst Data Store keeping the same data
models." On 24 December 2026 the owner chose Catalyst Data Store. This feature puts all database calls
in one place, so that feature 003 can replace them.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Nothing changes for families and staff (Priority: P1)

Members, centres and the admin use the website and app exactly as before while the inside is rebuilt.

**Why this priority**: The work has no value if it breaks what people use.

**Independent Test**: The existing API tests pass with their expected results unchanged.

**Acceptance Scenarios**:

1. **Given** the existing tests, **When** they run after the change, **Then** every one passes with no
   edited expectation.
2. **Given** the published API description, **When** it is compared before and after, **Then** it is
   identical.

### User Story 2 - One centre can never read another's records (Priority: P1)

A centre's staff member asks for a record that belongs to another centre and is refused, whichever
screen or address is used.

**Why this priority**: Each address filters by centre on its own today, so one forgotten filter leaks data.

**Independent Test**: For every kind of centre-owned record, try to read, change and delete it as
another centre.

**Acceptance Scenarios**:

1. **Given** two centres, **When** staff of one ask for any record of the other by its ID, **Then** the
   answer is "not found" or "access denied", as today.
2. **Given** new code that forgets to name a centre, **When** the checks run, **Then** they fail.

### User Story 3 - The database can be exchanged (Priority: P2)

Varanbook changes to Catalyst Data Store, and only the data layer needs a second version.

**Why this priority**: It turns a rewrite of the whole server into one contained piece of work.

**Independent Test**: Confirm that no address handler contains a database call.

**Acceptance Scenarios**:

1. **Given** the finished work, **When** handlers and services are searched, **Then** no database query
   is found outside the data layer.

### Edge Cases

- Actions that change several records, such as registering, must still succeed or fail as a whole.
- The admin works across centres, so those calls must say so openly.
- Background jobs for expiry and account deletion act across centres.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: All database reads and writes MUST go through the data layer.
- **FR-002**: Every data-layer call on centre-owned records MUST require a centre, or an explicit
  "all centres" choice.
- **FR-003**: API addresses, fields, status codes and messages MUST NOT change.
- **FR-004**: Actions that save together today MUST still save together.
- **FR-005**: An automatic check MUST fail when a database call appears outside the data layer.
- **FR-006**: The data layer MUST be described well enough to write a second version against it.

### Key Entities

- **Centre scope**: which centre a call may touch, or all centres for admin work.
- **Store**: the set of allowed operations for one kind of record, such as profiles.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All existing tests pass with unchanged expectations on both test databases.
- **SC-002**: No database call remains outside the data layer.
- **SC-003**: Every centre-owned record type has a test that another centre cannot read, change or delete it.
- **SC-004**: Browsing uses no more database queries per request than before.

## Assumptions

- No AWS database is in use. The existing SQL code moves first, so that today's tests prove each area
  before its Data Store version is written.
- Work is merged one area at a time, so each pull request stays reviewable.
