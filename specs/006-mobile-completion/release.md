# Release: what the stores need

Checked on 28 December 2026 against the store pages linked below. Read them again before each release.

## 1. Risks

| Risk | Why | What can be done |
| --- | --- | --- |
| Apple may refuse a **personal account** | Guideline [5.1.1(ix)](https://developer.apple.com/app-store/review/guidelines/): apps that need sensitive personal details should come from a legal entity. Varanbook keeps religion, caste and horoscopes. | Decided on 29 December 2026: submit from the personal account. If Apple refuses for this reason, change it to an organisation account and submit again. |
| Apple may ask for **in-app purchase** | Guidelines 3.1.1 and 3.1.3(b): what a plan unlocks in the app must also be for sale in the app. Sending interests needs a plan. | The app shows only the plan's state. The answer to Apple is in section 6. If they insist, the owner decides. |
| Google asks for a **14-day test** | Personal accounts opened after 13 November 2023 [need 12 testers](https://support.google.com/googleplay/android-developer/answer/14151465?hl=en) who stay for 14 days in a row. Review then takes up to about 7 days. | Tell us when the account was opened. |

## 2. Checks of the app (T027)

| Check | Result |
| --- | --- |
| Touch size, names for screen readers, contrast | `test/accessibility/` opens 42 pages on a phone and a tablet. Boxes without a name, and buttons that were a little small, are fixed. |
| Large letters | Each page is opened with letters at twice the size, in Tamil. |
| No connection | Pages seen before still show, for 7 days. Members stay signed in. |
| Slow connection | Requests end after 15 seconds and uploads after 3 minutes, and both can be tried again. Photos are made smaller first. |
| What stays on the phone | Sign-in in the secure storage. Horoscope files go when closed. Nothing goes into backups. All of it goes at sign-out. |
| Connections | Only https in the released app. |
| Statistics and crash reports | No name, phone, ID, caste, religion or horoscope. A test checks this. |
| **Not checked yet** | TalkBack and VoiceOver by a person, real alerts, backups and reinstalling on real devices, the live server. |

## 3. Before the first upload

- [ ] Release the server and the website. The app's new pages need both, and the stores open the links below.
- [ ] Check that someone reads `support@varanbook.in`. Both pages below send people there.
- [ ] Add the missing Firebase files, and the APNs key for alerts on iPhones.
- [ ] Create the Android upload key and add it to GitHub's secrets, as the app's README says.
- [ ] Add the Android key's fingerprint and the Apple team ID, so that join links open the app.
- [ ] Let a Tamil speaker read the app and the texts below.
- [ ] Try everything once on an Android phone, an Android tablet, an iPhone and an iPad.

| Page | Used for |
| --- | --- |
| https://varanbook.in/privacy-policy | Both stores |
| https://varanbook.in/delete-account | Google: [deletion without the app](https://support.google.com/googleplay/android-developer/answer/13327111?hl=en) |
| https://varanbook.in/child-safety | Google: [child safety rules](https://support.google.com/googleplay/android-developer/answer/14747720?hl=en) for dating and social apps. Also name a person as the contact in Play Console. |

## 4. Store texts

**Name**: Varanbook

**Short description** (Google, 80 characters) and **subtitle** (Apple, 30 characters)

| | English | Tamil |
| --- | --- | --- |
| Google | Find a match through a marriage centre your family trusts | உங்கள் குடும்பம் நம்பும் திருமண மையம் மூலம் வரன் தேடுங்கள் |
| Apple | Matches from your own centre | உங்கள் மையம் மூலம் வரன் |

Both stores have Tamil pages. Apple [added Tamil](https://developer.apple.com/news/?id=97t4mt64) in 2026.

**Description, English**

> Varanbook is the app of your marriage information centre. You see only people whom your centre has approved, and only they see you.
>
> For members
> • Join with the link or QR code of your centre
> • Add photos and your horoscope, and choose who sees what
> • Send an interest, and get an answer. Phone numbers show only when both sides accept
> • Report or block anyone
>
> For centres
> • Approve new members, and add them one by one or from a file
> • See which families are waiting, meeting, or have fixed a marriage
> • Keep plans and payments in order
>
> In English and Tamil, on phones and tablets. For adults only. You need a centre that uses Varanbook.

**Description, Tamil**

> Varanbook உங்கள் திருமணத் தகவல் மையத்தின் செயலி. உங்கள் மையம் ஒப்புதல் அளித்தவர்களை மட்டுமே நீங்கள் பார்ப்பீர்கள். அவர்கள் மட்டுமே உங்களைப் பார்ப்பார்கள்.
>
> உறுப்பினர்களுக்கு
> • உங்கள் மையத்தின் இணைப்பு அல்லது QR குறியீடு மூலம் சேருங்கள்
> • படங்களையும் ஜாதகத்தையும் சேர்த்து, யார் எதைப் பார்க்கலாம் என்று தேர்ந்தெடுங்கள்
> • விருப்பம் அனுப்பி, பதில் பெறுங்கள். இருவரும் ஏற்றால் மட்டுமே தொலைபேசி எண்கள் தெரியும்
> • யாரையும் புகார் செய்யலாம், தடை செய்யலாம்
>
> மையங்களுக்கு
> • புதிய உறுப்பினர்களுக்கு ஒப்புதல் அளியுங்கள்; ஒவ்வொருவராகவோ கோப்பிலிருந்தோ சேருங்கள்
> • எந்தக் குடும்பங்கள் காத்திருக்கின்றன, சந்திக்கின்றன, திருமணம் உறுதி செய்தன என்று பாருங்கள்
> • திட்டங்களையும் கட்டணங்களையும் ஒழுங்காக வைத்திருங்கள்
>
> தமிழிலும் ஆங்கிலத்திலும், தொலைபேசியிலும் டேப்லெட்டிலும். பெரியவர்களுக்கு மட்டும். Varanbook பயன்படுத்தும் மையம் ஒன்று தேவை.

**Keywords** (Apple, 100 characters): `matrimony,marriage,tamil,horoscope,jathagam,bride,groom,wedding,centre,varan,thirumanam`

**Pictures**: made by `flutter test tool/store_pictures.dart` in the app's repository, for an iPhone
(1206 × 2622), an iPad (2064 × 2752), an Android phone and an Android tablet, with Google's banner
(1024 × 500). They show no faces. Photos of real people need their written consent.
Sizes: [Apple](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications),
[Google](https://support.google.com/googleplay/android-developer/answer/9866151?hl=en).

## 5. Forms

**Category and age**

| Question | Answer |
| --- | --- |
| Google category | Dating |
| Google "Restrict Minor Access" | On. Google [requires it](https://support.google.com/googleplay/android-developer/answer/16838200) for matchmaking apps. |
| Google target age | 18 and over |
| Apple category | Lifestyle, then Social Networking |
| Apple age questions | Dating and Relationships: yes, which gives [18+](https://developer.apple.com/help/app-store-connect/reference/age-ratings). User-generated content: yes. Messaging and chat: no; a short note goes with an interest. |
| Ads | None |
| Countries | India first |

**Data** (Google "Data safety" and Apple "App Privacy"). For every line: collected, sent encrypted, can
be deleted, not sold, and not used to follow people across apps.

| What | Google | Apple | For |
| --- | --- | --- | --- |
| Name, email, phone | Personal info | Contact Info | The app itself |
| Birth details, family, education, town | Other personal info | Other User Content | The app itself |
| Religion, caste | Religious beliefs; race and ethnicity | Sensitive Info | The app itself |
| Blood group, disability (optional) | Health info | Health | The app itself |
| Income range (optional) | Other financial info | Other Financial Info | The app itself |
| Photos, horoscope file | Photos; files and docs | Photos or Videos; Other User Content | The app itself |
| Note with an interest, report | Other user-generated content | Other User Content | The app itself |
| Account number, address for alerts | User IDs; device IDs | User ID; Device ID | The app itself |
| Steps used, without who | App interactions | Product Interaction, not linked | Statistics |
| Crashes, without who | Crash logs | Crash Data, not linked | Repair |

Google also asks what is **shared**: a horoscope service gets the birth details and names, only after
the member agrees. The app keeps a manifest with Apple's answers in `ios/Runner/PrivacyInfo.xcprivacy`;
change both together.

## 6. Notes for the reviewers

Create a centre with made-up members on the live server, with one member and one staff account that sign
in with a password. Send the passwords in the stores' own form, never in this repository.

> Varanbook is used by marriage information centres in India and their members. People can join only with a
> link from their centre, and staff approve each profile before others see it. Please use the two accounts
> below: one is a member, one is centre staff.
>
> Reporting and blocking: open any profile, then "Report or block". Deleting the account: Settings, then
> "Delete my account".
>
> Plans are a service of each centre, agreed and paid at the centre in person, together with its help in
> bringing families together. The app sells nothing and does not lead to a payment.

## 7. Release steps

1. Upload the live builds: Android to a closed test, iOS to TestFlight.
2. Run a beta with one real centre for two weeks. Goal: 99.5% of sessions without a crash.
3. If Google needs the 14-day test, use the same two weeks, with at least 12 testers.
4. Fix what the beta shows, then send both for review.
5. **The owner approves each release.** On Google, start with 10% of people.
