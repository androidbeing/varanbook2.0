import { expect, test, type Page } from '@playwright/test'
import { expectSound, signIn } from './server'

const ago = (hours: number) => new Date(Date.now() - hours * 3_600_000).toISOString()
const born = (age: number) => `${new Date().getFullYear() - age}-01-01`

const ME = {
  id: 'me',
  status: 'active',
  full_name: 'Priya S',
  date_of_birth: born(27),
  gender: 'female',
  join_step: 5,
  photo_keys: ['me.jpg'],
  horoscope_key: null,
}
const person = (id: string, name: string, change = {}) => ({
  ...ME,
  id,
  full_name: name,
  gender: 'male',
  date_of_birth: born(30),
  profession: 'Doctor',
  city: 'Madurai',
  photo_keys: [],
  mobile: null,
  ...change,
})
const entry = (id: string, name: string, status: string, hours: number, change = {}) => ({
  shortlist_id: `i-${id}`,
  status,
  note: null,
  created_at: ago(hours),
  profile: person(id, name),
  photo_url: null,
  ...change,
})
const list = (...items: object[]) => ({ items, total: items.length, page: 1, size: 20, pages: 1 })

const RECEIVED = [
  entry('p1', 'Karthik R', 'shortlisted', 75, { note: 'We liked your profile.' }),
  entry('p2', 'Suresh K', 'shortlisted', 26),
]
const PHONE = '+919840000000'
const VIGNESH = entry('p4', 'Vignesh S', 'accepted', 300, { profile: person('p4', 'Vignesh S', { mobile: PHONE }) })
const SENT = [entry('p3', 'Arun P', 'shortlisted', 50), VIGNESH, entry('p5', 'Naveen T', 'rejected', 500)]
const connected = (id: string, name: string, sent = true) => ({
  profile: person(id, name, { mobile: PHONE }),
  photo_url: null,
  fit: [],
  interest: { id: `i-${id}`, sent, status: 'accepted', note: null, created_at: ago(300) },
  saved: false,
})
const MESSAGES = [
  { kind: 'interest_received', at: ago(0), profile_id: 'p1', name: 'Karthik R' },
  { kind: 'interest_accepted', at: ago(60), profile_id: 'p4', name: 'Vignesh S' },
  { kind: 'announcement', at: ago(90), title: 'Closed on Monday', body: 'See you on Tuesday.' },
  { kind: 'plan_ending', at: ago(100), ends_at: ago(-60) },
  { kind: 'something_new', at: ago(110) },
]
const ANSWERS = {
  'GET /profiles/me': ME,
  'GET /shortlists/received-interests': list(...RECEIVED),
  'GET /shortlists/sent-interests': list(...SENT),
  'GET /matches/p1': connected('p1', 'Karthik R', false),
  'GET /matches/p4': connected('p4', 'Vignesh S'),
  'GET /messages': MESSAGES,
  'GET /saved': [{ ...connected('p6', 'Manoj V'), interest: null, saved: true, saved_at: ago(30) }],
  'GET /tenant/payment-info': { tenant_name: 'Sample Matrimony Centre', payment_whatsapp: '+91 99999 00000', contact_number: '+919999900000' },
  'GET /files/presign-get': { url: 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==' },
}

const gone = () => ({ status: 404, body: { detail: 'Not Found' } })
const press = (page: Page, name: string) => page.getByRole('button', { name, exact: true }).click()
const item = (page: Page, name: string) => page.getByRole('listitem').filter({ hasText: name })

async function open(page: Page, path: string, answers: Parameters<typeof signIn>[2] = {}) {
  await page.addInitScript(() => localStorage.getItem('language') ?? localStorage.setItem('language', 'en'))
  await signIn(page, 'member', { ...ANSWERS, ...answers })
  await page.goto(path)
}

test('accepting leads to the phone number', async ({ page }) => {
  let answer: object | null = null
  await open(page, '/my-interests', {
    'PATCH /shortlists/i-p1': (body) => {
      answer = body
      return { status: 200, body: {} }
    },
  })
  await expect(page.getByRole('tab', { name: 'Received 2' })).toHaveAttribute('aria-selected', 'true')
  await expect(item(page, 'Karthik R')).toContainText('Received 3 days ago')
  await expect(item(page, 'Karthik R')).toContainText('We liked your profile.')
  await expectSound(page)

  await item(page, 'Karthik R').getByRole('button', { name: 'Accept' }).click()
  await expect(page).toHaveURL('/my-interests/p1')
  expect(answer).toEqual({ status: 'accepted' })
  await expect(page.getByText('You and Karthik R have both accepted')).toBeVisible()
  await expect(page.getByRole('link', { name: `Call ${PHONE}` })).toHaveAttribute('href', `tel:${PHONE}`)
  await expectSound(page)
})

test('declining takes a family off the list, and a failure is said', async ({ page }) => {
  let answers = 0
  let waiting = RECEIVED
  await open(page, '/my-interests', {
    'GET /shortlists/received-interests': () => ({ status: 200, body: list(...waiting) }),
    'PATCH /shortlists/i-p2': () => {
      if (++answers === 1) return { status: 500, body: {} }
      waiting = RECEIVED.slice(0, 1)
      return { status: 200, body: {} }
    },
  })
  const decline = item(page, 'Suresh K').getByRole('button', { name: 'Decline' })
  await decline.click()
  await expect(item(page, 'Suresh K').getByRole('alert')).toBeVisible()
  await decline.click()
  await expect(item(page, 'Suresh K')).toHaveCount(0)
  await expect(page.getByRole('tab', { name: 'Received 1' })).toBeVisible()
})

test('a sent interest is taken back', async ({ page }) => {
  let sent = SENT
  await open(page, '/my-interests', {
    'GET /shortlists/sent-interests': () => ({ status: 200, body: list(...sent) }),
    'DELETE /shortlists/i-p3': () => {
      sent = SENT.slice(1)
      return { status: 204 }
    },
  })
  await page.getByRole('tab', { name: 'Sent' }).click()
  await expect(page).toHaveURL('/my-interests?tab=sent')
  await expect(item(page, 'Arun P')).toContainText('Waiting for answer')
  await expect(item(page, 'Naveen T')).toContainText('Not going ahead')
  await expect(item(page, 'Vignesh S').getByRole('link', { name: 'See contact' })).toBeVisible()
  await expectSound(page)

  await item(page, 'Arun P').getByRole('button', { name: 'Take back' }).click()
  await expectSound(page)
  await page.getByRole('dialog').getByRole('button', { name: 'Take back' }).click()
  await expect(item(page, 'Arun P')).toHaveCount(0)
})

test('a connected family is shown once, and the connection can end', async ({ page }) => {
  let ended = false
  await open(page, '/my-interests?tab=connected', {
    // Each wrote to the other.
    'GET /shortlists/received-interests': () => ({ status: 200, body: list(...(ended ? [] : [VIGNESH])) }),
    'GET /shortlists/sent-interests': () => ({ status: 200, body: list(...(ended ? [] : SENT)) }),
    'POST /shortlists/connections/p4/end': () => {
      ended = true
      return { status: 204 }
    },
  })
  await expect(page.getByRole('listitem')).toHaveCount(1)
  await expect(item(page, 'Vignesh S')).toContainText(PHONE)
  await expectSound(page)
  await item(page, 'Vignesh S').getByRole('link').click()

  const ask = await page.getByRole('link', { name: 'Ask my centre' }).getAttribute('href')
  expect(ask).toMatch(/^https:\/\/wa\.me\/919999900000\?text=/)
  expect(decodeURIComponent(ask!)).toContain('Vignesh S and I have both accepted')
  await press(page, 'End this connection')
  await expectSound(page)
  await page.getByRole('dialog').getByRole('button', { name: 'End this connection' }).click()
  await expect(page).toHaveURL('/my-interests?tab=connected')
  await expect(page.getByText('No connected families yet')).toBeVisible()
})

test('older servers: only the family that wrote can end it', async ({ page }) => {
  let deleted = false
  const old = (id: string, sent: boolean) => ({ ...connected(id, 'Vignesh S', sent), saved: undefined })
  await open(page, '/my-interests/p1', {
    'GET /matches/p1': old('p1', false),
    'GET /matches/p4': old('p4', true),
    'DELETE /shortlists/i-p4': () => {
      deleted = true
      return { status: 204 }
    },
  })
  await expect(page.getByRole('link', { name: 'Ask my centre' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'End this connection' })).toHaveCount(0)
  await page.goto('/my-interests/p4')
  await press(page, 'End this connection')
  await page.getByRole('dialog').getByRole('button', { name: 'End this connection' }).click()
  await expect(page).toHaveURL('/my-interests?tab=connected')
  expect(deleted).toBe(true)
})

test('without an accepted interest, the page says so', async ({ page }) => {
  await open(page, '/my-interests/p4', { 'GET /matches/p4': { ...connected('p4', 'Vignesh S'), interest: null } })
  await expect(page.getByText('You and Vignesh S are not connected')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Open the profile' })).toHaveAttribute('href', '/profiles/p4')
})

test('empty lists say what will come', async ({ page }) => {
  await open(page, '/my-interests', {
    'GET /shortlists/received-interests': list(),
    'GET /shortlists/sent-interests': list(),
    'GET /saved': gone,
    'GET /messages': gone,
  })
  await expect(page.getByText('Nothing is waiting for you')).toBeVisible()
  for (const [tab, text] of [
    ['Sent', 'You have not sent an interest yet'],
    ['Connected', 'No connected families yet'],
    ['Saved', 'Nothing saved yet'],
  ]) {
    await page.getByRole('tab', { name: tab }).click()
    await expect(page.getByText(text)).toBeVisible()
  }
  await page.goto('/messages')
  await expect(page.getByText('No messages yet')).toBeVisible()
})

test('messages lead to what they are about', async ({ page }) => {
  await open(page, '/home', { 'GET /matches': { items: [], total: 0, page: 1, size: 4, pages: 1 } })
  await page.getByRole('link', { name: 'Messages' }).click()
  await expect(page.getByRole('heading', { name: 'Today' })).toBeVisible()
  await expect(page.getByRole('listitem')).toHaveCount(4)
  await expect(page.getByText('See you on Tuesday.')).toBeVisible()
  await expect(page.getByRole('link', { name: /Your plan ends on/ })).toHaveAttribute('href', '/membership')
  await expectSound(page)
  await page.getByRole('link', { name: /Vignesh S accepted your interest/ }).click()
  await expect(page).toHaveURL('/my-interests/p4')
})

test('every page fits in Tamil', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('language', 'ta'))
  for (const path of ['/my-interests', '/my-interests?tab=sent', '/my-interests?tab=connected', '/my-interests?tab=saved', '/my-interests/p4', '/messages']) {
    await open(page, path)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByRole('progressbar')).toHaveCount(0)
    await expectSound(page)
  }
})
