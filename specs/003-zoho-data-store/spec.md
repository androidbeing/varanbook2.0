# Feature Specification: Varanbook on Catalyst Data Store

**Feature Branch**: set when work starts

**Created**: 2026-12-24 | **Changed**: 2026-12-24, after the owner's decision

**Status**: Decided. Building needs feature 002. Running against Zoho needs a Catalyst project in the
India data centre and its keys.

**Input**: "I am not currently using aws database, so henceforth we'll be taking the data store of
catalyst" (24 December 2026). This replaces the earlier choice to try it first and then decide.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Know early that it is fast and safe (Priority: P1)

Before every area is built, browsing, registration and interests are tried on Data Store with
invented members, so that its limits shape the design and not the other way round.

**Why this priority**: Data Store's limits affect browsing most, and late changes cost the most.

**Independent Test**: Run the proof and read its report.

**Acceptance Scenarios**:

1. **Given** 5,000 invented members, **When** 20 people browse at once, **Then** 95 of 100 requests
   finish within 1 second with the expected results.
2. **Given** two identical interests sent together, **When** both arrive, **Then** one is kept.
3. **Given** a registration that stops halfway, **When** repair runs, **Then** no half-made member is left.
4. **Given** two members without a phone number, **When** both are saved, **Then** both are accepted.

### User Story 2 - The whole service on Data Store (Priority: P1)

Members, centres and the admin use every feature, and all records are kept in Data Store.

**Why this priority**: This is the owner's request.

**Independent Test**: The store tests from feature 002 pass on Data Store.

**Acceptance Scenarios**:

1. **Given** the full set of store tests, **When** they run on Data Store, **Then** they pass.
2. **Given** the published API description, **When** it is compared before and after, **Then** it is
   identical.

### User Story 3 - Open with a clean database (Priority: P2)

The owner opens the service on a new, empty Data Store with an admin account and membership plans.

**Why this priority**: It comes last and is the only step that touches the live service.

**Independent Test**: Set up a second empty project from the written steps.

**Acceptance Scenarios**:

1. **Given** an empty Catalyst project, **When** the setup runs, **Then** the admin can sign in and
   create a centre.
2. **Given** the setup has already run, **When** it runs again, **Then** nothing is duplicated.
3. **Given** a day of use, **When** a copy is restored to a spare project, **Then** the counts match.

### Edge Cases

- Data Store refuses requests above its rate: the server waits and retries, then gives a clear error.
- Zoho cannot be reached: people see a "try again" message, not a wrong or empty list.
- Text longer than Data Store allows: it is refused with a clear message, not cut short.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Tests and the proof MUST use invented data and a Zoho project apart from the live one.
- **FR-002**: The proof MUST report pass or fail, with measured times, for each User Story 1 scenario.
  If one fails, the owner MUST be told before the remaining areas are built.
- **FR-003**: It MUST be confirmed that enabling public sign-up in Catalyst gives strangers no data.
- **FR-004**: The live service MUST NOT need any AWS database setting.
- **FR-005**: Table names, field names, record IDs and API answers MUST stay the same.
- **FR-006**: Prices MUST be exact.
- **FR-007**: Each centre's records MUST stay separate.
- **FR-008**: There MUST be a regular copy of the live data and a tested way to restore it.
- **FR-009**: Member data MUST stay in India.

### Key Entities

See [data-model.md](./data-model.md).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Each proof scenario has a pass or fail, with measured times and cost.
- **SC-002**: All three roles can do their main tasks with no AWS database running.
- **SC-003**: A copy has been restored once before real families join.

## Assumptions

- There is no live data to move, because the AWS database is not in use. If the owner has records to
  keep, an import is added before User Story 3.
- Only the database changes. The server and the photo storage stay on AWS until the owner says otherwise.
- Expected size: up to 50 centres and 25,000 members.
