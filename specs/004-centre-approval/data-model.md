# Data Model: Centre approval

## Profile (changed)

| Field | Rule |
| --- | --- |
| `Profile.status` | Adds `pending` and `declined` to `draft`, `active`, `suspended` and `matched` |
| `Profile.reviewed_by_id` | The staff member, blank until decided, kept blank if that account is erased |
| `Profile.reviewed_at` | UTC, blank until decided |
| `Profile.decline_reason` | Up to 500 characters, required when declined, otherwise blank |

## Status changes

| From | To | Who |
| --- | --- | --- |
| none | `pending` | A person joining by link |
| none | `active` | Staff adding a person |
| `pending` | `active` | Staff |
| `pending` | `declined` | Staff, with a reason |
| `declined` | `pending` | The person, asking again |

All other changes stay as they are today. Existing rows do not change.
