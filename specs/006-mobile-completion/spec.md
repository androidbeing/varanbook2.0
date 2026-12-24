# Feature Specification: Mobile app completion

**Feature Branch**: set when work starts, in `androidbeing/varanbook_mobile`

**Created**: 2026-12-24

**Status**: Part blocked. The base and the first member screens are merged in the app
repository. New layouts wait for the approved design.

**Input**: "varanbook_mobile is half done, that has to be covered fully for native experience users,
should support mobile and tablets on both iOS and Android with push, analytics, crashlytics."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Know at once (Priority: P1)

A member receives a private alert when someone sends or accepts an interest, and opens the right screen
from it.

**Why this priority**: Without alerts, families miss answers. The app shows none today.

**Independent Test**: Send an interest to a member whose app is open, in the background, and closed.

**Acceptance Scenarios**:

1. **Given** a phone and a tablet, **When** an interest arrives, **Then** both show "You have a new
   interest", with no name, and it opens Received interests.
2. **Given** a type of alert switched off, **When** its event happens, **Then** no alert arrives.
3. **Given** a signed-out phone, **When** an interest arrives, **Then** that phone shows nothing.

### User Story 2 - The member app in the approved design (Priority: P1)

A member joins, completes a profile, finds someone and connects, on a phone or tablet, in English or Tamil.

**Why this priority**: This is the main reason to have an app.

**Independent Test**: The full journey on four devices in both languages.

**Acceptance Scenarios**:

1. **Given** a tablet, **When** the member browses, **Then** list and profile are side by side.
2. **Given** no connection, **When** the member opens the app, **Then** saved content shows and they stay signed in.
3. **Given** a join link or QR code, **When** it is opened, **Then** the app opens at joining that centre.

### User Story 3 - Run a centre from a phone or tablet (Priority: P2)

Staff approve, add and find members, assign plans, and handle interests and reports without the website.

**Why this priority**: Both roles are in the first release. Staff can still use the website meanwhile.

**Independent Test**: A centre with 25 or more members completes one day's work in the app.

**Acceptance Scenarios**:

1. **Given** more than 20 members, **When** staff scroll the list, **Then** all can be reached.
2. **Given** a report, **When** staff open it, **Then** they can act on it and close it.

### User Story 4 - The owner sees problems and progress (Priority: P2)

The owner sees where people stop between joining and connecting, and is told when a new crash affects people.

**Why this priority**: It guides the beta.

**Independent Test**: Complete the journey and cause a test crash on both systems.

**Acceptance Scenarios**:

1. **Given** the journey, **When** reports are opened, **Then** each step is counted by role, platform and device size.
2. **Given** recorded events, **When** they are inspected, **Then** none holds a name, phone, profile ID,
   caste, religion or horoscope detail.
3. **Given** a crash, **When** it is reported, **Then** it shows readable lines of code.

### User Story 5 - Get it from the stores (Priority: P3)

Families install Varanbook from Google Play and the App Store.

**Why this priority**: It needs all the others.

**Independent Test**: Install the released app on all four device types.

**Acceptance Scenarios**:

1. **Given** the store builds, **When** they are reviewed, **Then** both stores approve them.

### Edge Cases

- A person refuses alerts: the app works, and explains how to allow them later.
- The same phone is used by two members in turn: alerts and hearts never cross over.
- Apple asks for in-app purchase despite the status-only screen: adding it on iOS needs the owner's decision.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Alerts MUST reach every signed-in device, name nobody, and be switchable by type.
- **FR-002**: The app MUST ask to send alerts after the first interest is sent, not at launch.
- **FR-003**: Phones MUST have a bottom menu. Tablets MUST have a side menu, and list and detail side by side.
- **FR-004**: All text MUST be available in English and Tamil.
- **FR-005**: The app MUST show plan status only, with no price, UPI ID or payment button.
- **FR-006**: Analytics and crash reports MUST hold no personal detail, and test use MUST be kept apart.
- **FR-007**: The app MUST pass both stores' rules on reporting, blocking and account deletion.
- **FR-008**: Horoscope requests to outside services MUST need the member's consent and go through the server.

### Key Entities

- **Alert choice**: a member, a type of alert, on or off.
- **Announcement**: a centre's message to its members.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A new member completes the full journey on an Android phone and tablet, an iPhone and an iPad,
  in both languages.
- **SC-002**: At least 99.5% of beta sessions are free of crashes.
- **SC-003**: Every kind of alert arrives and opens the right screen with the app open, in the background and closed.
- **SC-004**: Both stores approve the app.

## Assumptions

- Store accounts exist and are personal. If the Google account was opened after 13 November 2023, a
  14-day test with 12 testers is needed first. The owner has not said which.
- The live server has the merged privacy and safety update before any beta.
- Centre approval and the plan rule come from feature 004.
