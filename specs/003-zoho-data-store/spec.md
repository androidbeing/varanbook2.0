# Feature Specification: Zoho Data Store trial, then the move

**Feature Branch**: set when work starts

**Created**: 2026-12-24

**Status**: Blocked. The trial needs a Zoho Catalyst project in the India data centre and its keys. The
move also needs the owner's decision after the trial, and feature 002.

**Input**: "AWS RDS DB used, we need to make it point to Zoho Catalyst Data Store keeping the same data
models." On 23 December 2026 the owner chose to try it first, then decide.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Decide from evidence (Priority: P1)

The owner receives a short report showing whether browsing, registration and interests work correctly
and quickly on Data Store, using invented members, and decides whether to move.

**Why this priority**: Data Store cannot keep the models exactly, and its limits affect browsing most.

**Independent Test**: Run the trial and read the report. Nothing live is touched.

**Acceptance Scenarios**:

1. **Given** 5,000 invented members, **When** 20 people browse at once, **Then** 95 of 100 requests
   finish within 1 second with the same results as PostgreSQL.
2. **Given** two identical interests sent together, **When** both arrive, **Then** one is kept.
3. **Given** a registration that stops halfway, **When** repair runs, **Then** no half-made member is left.
4. **Given** two members without a phone number, **When** both are saved, **Then** both are accepted.

### User Story 2 - The same service on Data Store (Priority: P2)

After the owner decides to move, the server works on either database, chosen by one setting.

**Why this priority**: It allows a rehearsal and a safe way back.

**Independent Test**: Run the same tests against both databases.

**Acceptance Scenarios**:

1. **Given** the full set of store tests, **When** they run on Data Store, **Then** they pass.

### User Story 3 - Move without losing a family's data (Priority: P3)

In one announced window, the owner moves the records, checks them and reopens.

**Why this priority**: It comes last and is the only step that touches real data.

**Independent Test**: Rehearse with a copy, then compare counts, links, prices and sample profiles.

**Acceptance Scenarios**:

1. **Given** a rehearsal copy, **When** it is moved, **Then** every count and link matches.
2. **Given** a problem before reopening, **When** the owner goes back, **Then** nothing is lost.
3. **Given** a problem after reopening, **When** the owner goes back, **Then** new records are copied back.

### Edge Cases

- Data Store refuses requests above its rate: the server waits and retries, then gives a clear error.
- Zoho cannot be reached: people see a "try again" message, not a wrong or empty list.
- Text longer than Data Store allows: it is found in rehearsal, before the move.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The trial MUST use invented data and a separate Zoho project.
- **FR-002**: The trial MUST measure the four User Story 1 scenarios and report pass or fail for each.
- **FR-003**: The trial MUST confirm that enabling public sign-up in Catalyst gives strangers no data.
- **FR-004**: Work on User Stories 2 and 3 MUST NOT start before the owner decides.
- **FR-005**: Table names, field names, record IDs and API answers MUST stay the same.
- **FR-006**: Prices MUST be exact.
- **FR-007**: Each centre's records MUST stay separate, as on PostgreSQL.
- **FR-008**: The move MUST have a tested way back.
- **FR-009**: Member data MUST stay in India.

### Key Entities

See [data-model.md](./data-model.md).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The owner has a pass or fail for each trial scenario, with measured times and cost.
- **SC-002**: After a move, all counts, links and prices match, and all three roles can do their main tasks.
- **SC-003**: The service is closed for no longer than the agreed window, proposed as 4 hours.

## Assumptions

- The ten questions in the database plan are unanswered. Their recommended answers are used until the
  owner replies: up to 50 centres and 25,000 members, files stay in S3, and the server stays on AWS.
- If the trial fails, PostgreSQL is kept, and feature 002 is still useful.
