# Feature Specification: Website redesign

**Feature Branch**: set when work starts

**Created**: 2026-12-24

**Status**: In design. The owner approved the 59 wireframes on 28 December 2026. Building waits for the
approved visual design, in [design.md](./design.md).

**Input**: "UX/UI has to be upgraded for smoother experience on end to end, please use Figma for designing
and making the flow as wireframe, then we'll do it on real app."

## User Scenarios & Testing *(mandatory)*

Codes such as M15 name the wireframe.

### User Story 1 - Join and create a profile in small steps (Priority: P1)

A person or parent opens the centre's link, proves their phone number and completes five short steps that
save by themselves (M01 to M11).

**Why this priority**: Today a new member lands on an empty page with eight sections and many Save buttons.

**Independent Test**: A person who has never seen the site joins on a phone without help.

**Acceptance Scenarios**:

1. **Given** a join link, **When** the person finishes the steps, **Then** they see that their centre will approve them.
2. **Given** a half-finished profile, **When** they return, **Then** they continue where they stopped.

### User Story 2 - The centre's day starts with what is waiting (Priority: P1)

Staff see people to approve, payments to confirm and families to follow up in one list (C01 to C07).

**Why this priority**: Today's dashboard shows totals, not work.

**Independent Test**: Staff approve a person and reach the member list from the Today page.

**Acceptance Scenarios**:

1. **Given** waiting items, **When** staff open the site, **Then** each item leads to the page that settles it.

### User Story 3 - Find someone and connect (Priority: P2)

A member sees matches ordered by their own preferences, saves some privately, sends interest from the open
profile, and sees phone numbers once both accept (M12 to M22).

**Why this priority**: Preferences are saved today but unused, and the heart sends interest by surprise.

**Independent Test**: Two members connect from start to finish.

**Acceptance Scenarios**:

1. **Given** saved preferences, **When** the member opens matches, **Then** the best fits come first.
2. **Given** a profile, **When** the member taps Save, **Then** the other family is not told.

### User Story 4 - Pay at the centre with proof beside the button (Priority: P3)

A member chooses a plan, pays by UPI and sends proof. Staff confirm it, and the plan starts (W03 to W05,
C08 to C12).

**Why this priority**: Today proof goes to WhatsApp and staff assign the plan on another screen.

**Independent Test**: One payment from choice to active plan.

**Acceptance Scenarios**:

1. **Given** proof of payment, **When** staff confirm, **Then** the plan becomes active and the member is told.

### User Story 5 - Look after centres (Priority: P3)

The admin starts a centre in three steps, invites its staff and sees which centres need attention (A01 to A09).

**Why this priority**: Few people use it, and the present screens work.

**Independent Test**: Create a centre and sign in as its invited staff member.

**Acceptance Scenarios**:

1. **Given** a new centre, **When** staff open the invitation, **Then** they set their own password.
2. **Given** the admin, **When** they open any centre, **Then** they see counts, not member profiles.

### Edge Cases

- Tamil text is often longer than English, and must not be cut off.
- A slow or lost connection during a step must not lose what was typed.
- Existing members with incomplete profiles must be able to continue.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Screens MUST follow the approved wireframes and visual design.
- **FR-002**: Every screen MUST work on phone, tablet and desktop, by keyboard, and with readable contrast.
- **FR-003**: All text MUST be available in English and Tamil, and the choice MUST be remembered.
- **FR-004**: Profile steps MUST save by themselves and show that they saved.
- **FR-005**: Saving a profile privately and sending an interest MUST be separate actions.
- **FR-006**: Matches MUST be ordered by how many of the member's preferences they fit.
- **FR-007**: Payment proof MUST be visible only to the member and their centre's staff.
- **FR-008**: The admin MUST NOT be able to open member profiles.
- **FR-009**: The claim of automatic horoscope matching MUST be removed from the landing page.
- **FR-010**: The present site MUST keep working until each new flow replaces it.

### Key Entities

- **Saved profile**: a member's private bookmark of another profile.
- **Payment claim**: a member, a plan, proof, and a state of waiting, confirmed or refused.
- **Staff invitation**: a centre, a contact, an end date, used once.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Three families and two staff members complete their main tasks without help.
- **SC-002**: A new member completes the first profile on a phone within 10 minutes.
- **SC-003**: Staff approve a waiting person within three taps of signing in.
- **SC-004**: Every new screen passes an automatic accessibility check with no serious problem.

## Assumptions

- The Varanbook name and today's blue stay. A Tamil speaker reviews the wording before release.
- The landing page, privacy policy and password reset are not drawn yet and come with the visual design.
