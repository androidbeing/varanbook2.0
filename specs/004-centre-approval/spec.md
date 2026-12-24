# Feature Specification: Centre approval and plan rules on the server

**Feature Branch**: set when work starts

**Created**: 2026-12-24

**Status**: Ready after 002

**Input**: Decisions 1 and 3 of the redesign plan, agreed on 23 December 2026. The new website and the
app both need them, and they do not depend on the visual design.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The centre approves a new member (Priority: P1)

A person joins by the centre's link. They can complete their profile, but no other member sees it until
the centre approves. Staff see who is waiting, then approve or decline with a reason.

**Why this priority**: Today anyone who joins by link is visible to all members at once.

**Independent Test**: Join by link, look for the person as another member, approve, then look again.

**Acceptance Scenarios**:

1. **Given** a person who just joined by link, **When** another member browses or opens the profile,
   **Then** it is not shown.
2. **Given** a waiting person, **When** they sign in, **Then** they can edit their own profile and see
   that they are waiting, but cannot browse or send interests.
3. **Given** a waiting person, **When** staff approve, **Then** the person is visible and is told.
4. **Given** a waiting person, **When** staff decline with a reason, **Then** the person sees the reason
   and can correct the profile and ask again.
5. **Given** a person whom staff added themselves, **When** they are added, **Then** no approval is needed.

### User Story 2 - Sending an interest needs a plan (Priority: P2)

A member without an active plan can browse and answer interests, and is told to contact the centre when
they try to send one.

**Why this priority**: Today a member without a plan has no limit, while a Silver member is limited to 10.

**Independent Test**: Send and answer interests with and without a plan.

**Acceptance Scenarios**:

1. **Given** no active plan, **When** the member sends an interest, **Then** it is refused with a clear reason.
2. **Given** no active plan, **When** the member accepts or declines a received interest, **Then** it works.
3. **Given** a plan whose end date has passed, **When** the member sends an interest, **Then** it is
   refused, even if the hourly job has not run.
4. **Given** a plan limited to 10, **When** the 11th is sent, **Then** it is refused, as today.

### Edge Cases

- Members already visible on release day stay visible.
- Two staff decide on the same person at the same moment: the first decision stands.
- A centre has nobody to approve: its waiting list is empty, not an error.
- An older app sends an interest without a plan: it must show the server's message.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A person who joins by link MUST start as waiting for approval.
- **FR-002**: Waiting and declined people MUST be hidden from other members everywhere: browsing, direct
  links, interests, files and notifications.
- **FR-003**: Staff MUST be able to list waiting people, oldest first, and approve or decline with a reason.
- **FR-004**: Each decision MUST record who made it and when.
- **FR-005**: Editing a profile MUST NOT approve it. Today, editing a draft makes it active.
- **FR-006**: Sending an interest MUST need a plan that is active and within its dates.
- **FR-007**: Refusals MUST carry a fixed code, so the app and website can show their own wording in
  English and Tamil.
- **FR-008**: Existing members MUST keep their present visibility.

### Key Entities

See [data-model.md](./data-model.md).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: No unapproved person appears to another member through any address.
- **SC-002**: Staff can approve or decline a person in one step from the waiting list.
- **SC-003**: No interest is sent without a valid plan.

## Assumptions

- Release this together with a screen where staff can approve. Without one, new members would wait
  with nobody able to help. A simple list is added to the present website for this.
- Members without a plan lose the unlimited sending they have today. Centres should be told before release.
- People are told of a decision by email now, and by push when feature 006 adds it.
