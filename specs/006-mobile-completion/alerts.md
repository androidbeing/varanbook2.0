# Alerts: what the app receives

Each alert has a title, and `type` in its data. The app opens a screen by `type`. Titles come in Tamil if
the device was registered with a `locale` that starts with `ta`, and in English otherwise.

| `type` | Who | When | Switch |
| --- | --- | --- | --- |
| `interest_received` | Member | Someone sends an interest | `interest_received` |
| `interest_accepted` | Member | Their interest is accepted | `interest_accepted` |
| `plan_ending` | Member | Their plan ends within three days | `plan` |
| `plan_ended` | Member | Their plan has ended | `plan` |
| `profile_approved` | Member | The centre approves them | `approval` |
| `profile_declined` | Member | The centre declines them | `approval` |
| `member_waiting` | Staff | Someone joins by link, or asks again | `new_member` |
| `report_received` | Staff | A member reports someone | `report` |
| `announcement` | Everyone | The centre writes a message, which also has a body | `announcement` |

- `GET /notifications/choices` gives the switches for the person's role, such as `{"plan": true}`.
- `PATCH /notifications/choices` changes the ones it names.
- Register a device with `POST /users/me/devices` after each sign-in, and send its `device_token` to
  `POST /auth/logout`. A password reset signs out every device, so it stops alerts to all of them.

## Announcements

- `GET /notifications/announcements` lists the centre's announcements, newest first, with `page` and `size`.
  A person whom the centre has not approved gets 403 `not_approved`, and no alert either.
- Staff add one with `POST /notifications/announcements` (`title` up to 100 characters, `body` up to 1,000),
  and remove one with `DELETE /notifications/announcements/{id}`. Alerts that already arrived stay.
