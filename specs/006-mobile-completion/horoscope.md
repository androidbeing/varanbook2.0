# Horoscopes: what the app calls

`POST /profiles/me/horoscope` with `{"consent": true}`. It uses the birth details saved on the profile, so
save them first. It answers with the profile, whose `horoscope_key` is new, and can take up to a minute.

Before that, the app shows this and waits for a clear yes:

> To create your horoscope, we send your place of birth to OpenStreetMap, and your name, your parents' names
> and your date, time and place of birth to our horoscope service. Do you agree?

| Answer | `code` | Meaning |
| --- | --- | --- |
| 422 | none | No consent was given |
| 422 | `birth_details_missing` | Date, time or place of birth is not saved |
| 422 | `place_not_found` | The place is not on the map |
| 502 | `horoscope_unavailable` | An outside service or the file storage failed. The old horoscope stays |
| 429 | none | More than 10 in an hour |

The website and the present app still send these details to the outside services themselves, until T022a.
