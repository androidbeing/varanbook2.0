# Data Model: how today's records fit Data Store

Names and IDs stay the same. `app/stores/zoho/schema.py` works the tables out from the models with
these rules, and `scripts/catalyst/setup.py` creates them.

| Today | In Data Store |
| --- | --- |
| UUID | Text of 36 characters. `id` is unique, beside Zoho's own `ROWID` |
| Text up to 255 characters | `varchar` |
| Longer text | `text`, up to 10,000 characters or the model's own limit |
| List or JSON | JSON in `text`, up to 10,000 characters |
| Exact price | Whole paise in `bigint` |
| Fixed choices | Text, checked by the server |
| Date and time | UTC, to the second |
| Time of day | Text |
| Uniqueness on two fields | One extra unique field that joins them |

Emoji are refused with a clear message, because Data Store would silently turn them into `?`.
Unique fields can hold at most 255 characters, so `users.email`, `file_records.object_key`,
`refresh_tokens.token_hash` and `membership_plan_templates.name` are limited to that. A table can have
only two unique text fields. Zoho does not document this; it refused a third on 24 December 2026.

## Extra fields

| Table | Field | Holds | Unique |
| --- | --- | --- | --- |
| `users` | `phone_key` | Digits of the phone as a number, as `id` and `email` use the two unique text fields | Yes |
| `profiles` | `browse_key` | Centre, status and gender, to save query conditions | No |
| `shortlists` | `pair_key` | Sender and recipient | Yes |
| `tenant_plan_overrides` | `centre_plan_key` | Centre and plan | Yes |
| `member_subscriptions` | `active_key` | Member and centre while active, blank otherwise | Yes |
| `user_devices` | `token_key` | Hash of the push token, which is too long to be unique | Yes |

`audit_logs` are deleted after the agreed period.

## Checked by `scripts/catalyst/probe.py` before relying on them

- A quote inside a searched value is written twice. A backslash is never sent.
- Many rows may leave a unique field blank.
- The first page starts at 0. Zoho's examples disagree.
- Yes and no values may come back as text or as true and false. Both are understood.
- A saved row returns its `ROWID` as a number, but a query returns it as text.
