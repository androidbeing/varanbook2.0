# Research: what the present mobile app does

Read from the code of `varanbook_mobile` (`main`) on 2026-12-26. Nothing was run on a phone.

| Question | Answer | Where |
| --- | --- | --- |
| Does an unknown profile status break the app? | No. The status is kept as text and shown as "Pending" or "Declined" on My Profile. | `lib/models/profile.dart:180`, `my_profile_screen.dart:990` |
| What does a waiting person see when they browse? | "Failed to load profiles" with a Retry button. The server's message is not shown. | `profiles_screen.dart:431` |
| What happens when an interest is refused? | The heart does not change. The app does not show the reason. | `shortlist_provider.dart:33` |
| Can staff approve in the app? | No. "Activate" and "Married" on a waiting person are refused, and the app shows nothing. | `profile_detail_screen.dart:296` |

**Decision**: Refuse with 403 and a `code` as planned. The app stays usable, but it does not explain the
refusal. Before the app is released it needs the waiting state, the server's message, and an approval
list for staff. Until then, staff approve on the website.

## Other decisions

- **A profile that a member creates also waits.** `POST /users/` followed by `POST /profiles/` is a second
  way to join without staff, so it would go around the approval.
- **A member without a profile counts as not approved**, for the same reason.
- **A saved draft becomes `pending`**, not `active` (FR-005). No screen creates drafts today.
- **Only approve and decline end the waiting.** `PATCH /profiles/{id}/status` refuses a waiting or declined
  person with 409 `not_approved`, because it does not record a decision.
- **Two staff at the same moment.** SQL changes the row only while it still waits. Data Store has no such
  change, so the row is read again just before it is saved. Two decisions within that fraction of a second
  could both be accepted, and the later one would then stand.
