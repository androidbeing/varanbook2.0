# Visual design: Website redesign

The owner approved the 59 [wireframes](https://claude.ai/artifact/NjPnrsdwkWAcA85qFWHgQR) on 28 December 2026.

The full set is drawn in the [Varanbook visual design](https://claude.ai/artifact/8NZXdEMgrGLgua5b7CnfNh),
which is private to the owner. It has 65 screens, each in English and Tamil. The owner approved the look
and the full set on 28 December 2026.

| Area | Screens |
| --- | --- |
| Member | M01 to M24, M26 to M31, T01, W01, W03 to W05 |
| Info Centre | C01 to C16 |
| Admin | A01 to A09 |
| Public | L01 landing, L02 privacy, L03 to L05 password reset |

C16, where staff read member reports, and L01 to L05 are new and have no wireframe. Phone screens were
checked at 390 px. Web pages were checked for overflow at 390, 768 and 1280 px, in both languages.

## Colours

| Use | Value |
| --- | --- |
| Main blue: buttons, links, the open page, the member header | `#1565C0` |
| Deep blue: header for staff and admin | `#0B3D7A` |
| Pale blue: panels, the chosen menu item | `#EAF2FC` |
| Rose: a family is waiting, or something is late | `#B0154F`, pale `#FDE9F0` |
| Text, quieter text, lines | `#14233A`, `#50607A`, `#D9E3F0` |

Rose is only for what needs an answer. A late item also shows its age in words, so colour is never the
only sign.

## Type

Anek Tamil, from Google Fonts, for both languages. Titles 28 px on phones and 36 px on staff pages,
section headings 19 to 23 px, text 16 to 17 px. Nothing is smaller than 13 px. Text wraps and is never
cut off, because Tamil is often longer.

## Shared parts

- Buttons, links in rows and menu items are at least 44 px high.
- Corners: 10 to 12 px on buttons and photos, 16 px on panels.
- The kolam pattern appears only in page headers and fades out behind text.
- Side menu above 840 px. Below that it becomes a row that scrolls sideways.
- Staff tables become a list on phones, with the button always in view.
- Names are shown as each family typed them, in either language.
- The bottom menu says "உறுப்பினர்" for Members on phones, because the plural does not fit.
- Staff tables with five or more columns become a list below 1100 px in Tamil, and below 600 px in English.
- When the menu scrolls sideways, the open page is scrolled into view.

## Changes made while building

- Every page before the menu has a button for the other language, because nobody has settings there.
- Sign in has a link to join, and M04's "Contact my centre" is text only: the site cannot know the centre yet.
- Each parent's name and work are two fields, as the profile stores them apart.
- Places in the wishes are typed, with commas, because the centres' towns are not known.
- M11 says that the answer can be seen on the site. Only the phone app gets messages.
- "Saved" stands above the button at the foot, so that it is always in view.
- "Only the centre" for photos appears once the server that enforces it is released.
- C02 lists profiles and reports. "Payments to confirm" joins with T019, and "families who asked for help" is left out, as families cannot ask in the site yet. "Marriages" is a total, because no marriage date is stored.
- C01 says "Do the first three before families join", as nothing stops a family from joining earlier. Its first step is the logo alone, because only Varanbook can change a centre's address.
- C03 searches by name or phone, as profiles have no number. "Paused" is called "Hidden".
- C07's "Ask for changes" lets the family ask again, and "Do not approve" does not (`decline_final`).
- C05 sends the link by WhatsApp, from the staff's own phone or computer, because there is no SMS service yet. The first password is shown once, for signing in without a code.
- Staff who fill in a profile use the five steps of M06 to M10, without "This profile is for" and without creating a horoscope, which the family must agree to.
- C06 reads CSV files only. The file is chosen on a page of its own, which explains the columns.
- M12 says "Best matches for you" and not "new", because what a member has seen is not stored. The bell is a button with the word "Messages".
- M13 searches by name only. M14's button has no live count, because every count would cost Zoho queries. Filtering by a detail leaves out profiles that do not show it, and says so.
- M15 says which choices the family does not show, and shows what the other family looks for when asked. Report and block are two buttons (M31).
- M16 is a dialog over the profile, so that the profile stays in view.
- M20: "Ask my centre" opens WhatsApp or a call to the centre, so C02 needs no list of families who asked. "We found our match" comes with M29. Ending a connection hides both phone numbers, and no message is sent.
- M22 is read from interests, announcements and the plan, and nothing is stored. So it has no mark for unread messages, and leaves out new matches and the approval, whose date is not kept.
- Super admins no longer open the members' pages. Whether they may see profiles at all is an open question (T022).
- M23 and W05 are one page, "My plan". Contacts after acceptance are left out there, as every member has them.
- W03 lists the plans as they are, with "Free" as the last choice, which leads to Home.
- W04 needs the reference number or the screenshot, so that the centre can find the payment. A member may have one waiting payment at a time.
- C10 starts the plan on the day it is confirmed. A present plan ends then, and its days that are left are added to the new one. It warns if the same reference was sent before.
- C11 has no "Not offered", as a centre cannot leave out a plan. An empty price means the standard one. Only centres that Varanbook allows can set prices.
- "Record cash payment" is a page of its own, and works like C10.
- C08: staff move a pair to "Families meeting" or "Marriage fixed" in a dialog, with a short note. The families do not see it. "Asked for help" is left out, as M20 opens WhatsApp or a call instead.
- C12: a phone shows the list of parts first, and then one part. "Staff" comes with invitations (T022). There is no switch for approval, because every new profile needs it.
- The QR poster is printed from the browser, in Tamil and English.
- Approving is for the centre's own staff, not for the admin.
- Staff invitations: whoever invites sends the link by WhatsApp. It also goes by email if there is an address. The link works for 7 days, and only until the first sign-in.
- A03 also asks for the centre's email, which the server needs.
- A05 shows the last visit instead of the last sign-in, because people stay signed in. No staff member is called "Owner", as there is no such role.
- A06 shows whether a plan is offered instead of how many centres use it. There is one plan for each length: 3, 6 and 12 months.
- A08: a centre that is turned off lets nobody sign in. Staff read the reason, members do not.

## Still open

- The owner checks the privacy text (L02), which is a draft. It says Varanbook
  staff cannot see member profiles, which is true once the server is released. They still see the names in
  member reports that a centre left unread.
- The landing page (L01) leaves out the testimonial, "50+ centres" and "Free to start" until the owner
  confirms them.
- A Tamil speaker checks the wording (T026).
