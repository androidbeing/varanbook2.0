# Data Model: how today's records fit Data Store

Names and IDs stay the same. These rules apply to every table.

| Today | In Data Store |
| --- | --- |
| UUID primary key | `id` as unique text, beside Zoho's own `ROWID` |
| Link to another record | The UUID, plus `<name>_rowid` for joins |
| List or JSON | JSON text, up to 10,000 characters |
| Exact price | Whole paise as an integer |
| Fixed choices | Text, checked by the server |
| Date and time | UTC |
| Uniqueness on two fields | One combined unique text field |

## Trial tables

| Table | Fields that change |
| --- | --- |
| `users` | `email` and `phone` unique but may be blank; `tenant_rowid` |
| `profiles` | `photo_keys` as JSON text; `time_of_birth` as text; `browse_key` = centre, status and gender; `user_rowid`, `tenant_rowid` |
| `shortlists` | `pair_key` = sender and recipient, unique; `from_profile_rowid`, `to_profile_rowid` |

## Remaining tables, only after the decision

| Table | Fields that change |
| --- | --- |
| `tenants` | `castes` as JSON text |
| `partner_preferences` | 10 lists as JSON text |
| `membership_plan_templates` | `base_price_inr` in paise; `features` as JSON text |
| `tenant_plan_overrides` | `custom_price_inr` in paise; `centre_plan_key` unique |
| `member_subscriptions` | `price_paid_inr` in paise; `active_key` = member and centre while active, blank otherwise, unique |
| `file_records` | `object_key` limited to 255 characters |
| `refresh_tokens`, `password_reset_tokens` | `token_hash` stays unique |
| `user_devices` | Push token unique, so it needs a hash field if longer than 255 characters |
| `member_blocks` | Combined unique key: blocker and blocked |
| `member_reports` | Long text as Text |
| `audit_logs` | `payload` as JSON text; deleted after the agreed period |
