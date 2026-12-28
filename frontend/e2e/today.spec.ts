import { expect, test, type Page } from '@playwright/test'
import { expectSound, signIn } from './server'

const ago = (hours: number) => new Date(Date.now() - hours * 3_600_000).toISOString()
const born = (age: number) => `${new Date().getFullYear() - age}-01-01`

const WAITING = {
  id: 'p1',
  user_id: 'u1',
  status: 'pending',
  full_name: 'Kavitha R',
  date_of_birth: born(26),
  gender: 'female',
  marital_status: 'never_married',
  mobile: '+919876543210',
  filled_for: 'daughter',
  join_step: 5,
  caste: 'Mudaliar',
  city: 'Salem',
  state: 'Tamil Nadu',
  qualification: 'bachelors',
  profession: 'Teacher',
  photo_keys: ['a.jpg', 'b.jpg'],
  horoscope_key: null,
  decline_reason: null,
  decline_final: false,
  created_at: ago(74),
}
const MEMBER = { ...WAITING, id: 'p2', full_name: 'Senthil Kumar', status: 'active', gender: 'male' }
const PLAN = {
  id: 'plan-1',
  name: 'Gold',
  months: 6,
  price_paid_inr: '3500.00',
  status: 'active',
  starts_at: ago(900),
  expires_at: ago(-3000),
}
const OVERVIEW = {
  phone_checked: true,
  plans: [],
  interests: [],
  interests_used: null,
  interests_allowed: null,
  notes: [],
  duplicates: [],
}
const TODAY = {
  waiting: [
    { kind: 'approval', count: 4, oldest_at: ago(74) },
    { kind: 'report', count: 1, oldest_at: ago(5) },
    { kind: 'something_new', count: 9, oldest_at: ago(5) },
  ],
  plans_ending: 1,
  longest: [
    { kind: 'approval', id: 'p1', name: 'Kavitha R', since: ago(74) },
    { kind: 'report', id: 'r1', name: null, since: ago(5) },
    { kind: 'something_new', id: 'x', name: 'X', since: ago(5) },
  ],
  members: { visible: 212, hidden: 9, married: 31, new_this_month: 18 },
  setup: { logo: true, payment: true, communities: true, prices: true, joining: false },
}
const ROW = {
  profile_id: 'p2',
  name: 'Senthil Kumar',
  date_of_birth: born(31),
  city: 'Erode',
  status: 'active',
  created_at: ago(2000),
  plan: PLAN,
}
const REPORT = {
  id: 'r1',
  reported_name: 'Senthil Kumar',
  reporter_name: 'Priya S',
  reported_profile_id: 'p2',
  reason: 'asks_for_money',
  details: 'He asked us for money before a visit.',
  status: 'open',
  resolution_note: null,
  resolved_at: null,
  created_at: ago(5),
}
const ANSWERS = {
  'GET /centre/today': TODAY,
  'GET /centre/members': { items: [ROW, { ...ROW, profile_id: 'p1', name: 'Kavitha R', status: 'pending', plan: null }], total: 2, page: 1, size: 20, pages: 1 },
  'GET /profiles/p1': WAITING,
  'GET /profiles/p2': MEMBER,
  'GET /centre/members/p1': { ...OVERVIEW, duplicates: [{ profile_id: 'p2', name: 'Senthil Kumar', created_at: ago(2000) }] },
  'GET /centre/members/p2': {
    ...OVERVIEW,
    plans: [PLAN],
    interests: [{ id: 'i1', profile_id: 'p1', name: 'Kavitha R', sent: true, status: 'shortlisted', created_at: ago(30) }],
    interests_used: 6,
    interests_allowed: 20,
    notes: [{ id: 'n1', body: 'The father prefers calls after 6 pm.', created_at: ago(90) }],
  },
  'GET /safety/reports': { items: [REPORT], total: 1, page: 1, size: 100 },
}
const PICTURE = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')

const gone = () => ({ status: 404, body: { detail: 'Not Found' } })
const heading = (page: Page, name: string | RegExp) => page.getByRole('heading', { name, level: 1 })
const press = (page: Page, name: string) => page.getByRole('button', { name, exact: true }).click()

async function open(page: Page, path: string, answers: Parameters<typeof signIn>[2] = {}) {
  await page.addInitScript(() => localStorage.getItem('language') ?? localStorage.setItem('language', 'en'))
  await signIn(page, 'admin', {
    ...ANSWERS,
    'GET /files/presign-get': { url: 'http://localhost:4173/api/picture' },
    ...answers,
  })
  await page.route('**/api/picture', (route) => route.fulfill({ contentType: 'image/png', body: PICTURE }))
  await page.goto(path)
}

test('today shows what waits, the longest first', async ({ page }) => {
  await open(page, '/dashboard')
  await expect(page).toHaveURL('/today')
  await expect(page.getByRole('link', { name: '4 profiles to approve' })).toBeVisible()
  await expect(page.getByRole('link', { name: '1 report to read' })).toBeVisible()
  await expect(page.getByRole('row')).toHaveCount(3)
  await expect(page.getByRole('row').nth(1)).toContainText('3 days')
  await expect(page.getByText('4 of 5 steps are done.')).toBeVisible()
  await expectSound(page)

  await page.getByRole('link', { name: 'Review: Kavitha R' }).click()
  await expect(heading(page, 'Kavitha R, 26')).toBeVisible()
})

test('a new centre sees how to get ready', async ({ page }) => {
  await open(page, '/today', {
    'GET /centre/today': {
      waiting: [{ kind: 'approval', count: 0, oldest_at: null }],
      plans_ending: 0,
      longest: [],
      members: { visible: 0, hidden: 0, married: 0, new_this_month: 0 },
      setup: { logo: true, payment: false, communities: false, prices: false, joining: false },
    },
  })
  await expect(heading(page, /get your centre ready/)).toBeVisible()
  await expect(page.getByRole('link', { name: 'Add your logo Done' })).toBeVisible()
  await expectSound(page)
})

test('approving leads back to today, and says so', async ({ page }) => {
  let approved = false
  await open(page, '/members/p1', {
    'POST /profiles/p1/approve': () => {
      approved = true
      return { status: 200, body: { ...WAITING, status: 'active' } }
    },
  })
  await expect(page.getByText('+91 98765 43210').or(page.getByText('+919876543210'))).toBeVisible()
  await expect(page.getByText('Possible duplicate: Senthil Kumar', { exact: false })).toBeVisible()
  await expectSound(page)
  await press(page, 'Compare the two profiles')
  await expect(page.getByRole('row', { name: /Name Kavitha R Senthil Kumar/ })).toBeVisible()
  await expectSound(page)
  await press(page, 'Close')
  await press(page, 'Approve')
  await expect(page).toHaveURL('/today')
  await expect(page.getByRole('status').filter({ hasText: 'Kavitha R is approved' })).toBeVisible()
  expect(approved).toBe(true)
})

for (const [button, send, final] of [
  ['Ask for changes', 'Send', false],
  ['Do not approve', 'Do not approve', true],
] as const) {
  test(`"${button}" needs a message, and keeps it when it fails`, async ({ page }) => {
    const sent: any[] = []
    let online = false
    await open(page, '/members/p1', {
      'POST /profiles/p1/decline': (body) => {
        if (!online) return { status: 503 }
        sent.push(body)
        return { status: 200, body: { ...WAITING, status: 'declined' } }
      },
    })
    await press(page, button)
    const dialog = page.getByRole('dialog')
    await dialog.getByRole('button', { name: send, exact: true }).click()
    await expect(dialog.getByRole('alert')).toHaveText('Please write a few words')
    await dialog.getByLabel('Message to the family').fill('Please add a clearer photo.')
    await dialog.getByRole('button', { name: send, exact: true }).click()
    await expect(dialog.getByRole('alert')).toHaveText('That did not work. Please try again.')
    await expectSound(page)
    online = true
    await dialog.getByRole('button', { name: send, exact: true }).click()
    await expect(page).toHaveURL('/today')
    expect(sent).toEqual([{ reason: 'Please add a clearer photo.', final }])
  })
}

test('says when someone else has decided already', async ({ page }) => {
  await open(page, '/members/p1', {
    'POST /profiles/p1/approve': () => ({ status: 409, body: { detail: 'x', code: 'already_decided' } }),
  })
  await press(page, 'Approve')
  await expect(page.getByText('Someone has already decided about Kavitha R.')).toBeVisible()
})

test('members are found by status and by name, and "back" keeps both', async ({ page }) => {
  await open(page, '/admin/approvals')
  await expect(page).toHaveURL('/members?show=pending')
  await expect(page.getByRole('button', { name: 'To approve' })).toHaveAttribute('aria-pressed', 'true')
  const asked = page.waitForRequest((r) => r.url().includes('search=senthil'))
  await page.getByLabel('Search').fill('senthil')
  expect((await asked).url()).toContain('status=pending')
  await expect(page).toHaveURL('/members?show=pending&search=senthil')
  await expectSound(page)
  await page.getByRole('link', { name: 'Senthil Kumar, 31' }).click()
  await page.getByRole('link', { name: 'Back to members' }).click()
  await expect(page).toHaveURL('/members?show=pending&search=senthil')
  await expect(page.getByLabel('Search')).toHaveValue('senthil')
})

test('one member: plan, notes, interests, payments, hiding', async ({ page }) => {
  const notes: string[] = []
  await open(page, '/profiles/p2', {
    'POST /centre/members/p2/notes': (body) => {
      notes.push(body.body)
      return { status: 201, body: { id: 'n2', body: body.body, created_at: ago(0) } }
    },
    'PATCH /profiles/p2/status': (body) => ({ status: 200, body: { ...MEMBER, ...body } }),
  })
  await expect(page).toHaveURL('/members/p2')
  await expect(page.getByText('6 of 20')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Call' })).toHaveAttribute('href', 'tel:+919876543210')
  await expect(page.getByRole('link', { name: 'WhatsApp' })).toHaveAttribute('href', 'https://wa.me/919876543210')
  await expectSound(page)

  await press(page, 'Add a note')
  await page.getByLabel('Note', { exact: true }).fill('Called today.')
  await press(page, 'Save note')
  await expect(page.getByRole('button', { name: 'Add a note' })).toBeVisible()
  expect(notes).toEqual(['Called today.'])

  for (const [tab, text] of [
    ['Profile', 'Teacher'],
    ['Interests', 'Sent an interest to Kavitha R'],
    ['Payments', '₹3,500'],
  ]) {
    await page.getByRole('tab', { name: tab }).click()
    await expect(page.getByRole('tabpanel')).toContainText(text)
    await expectSound(page)
  }
  await press(page, 'Hide profile')
  await expect(page.getByRole('button', { name: 'Show profile again' })).toBeVisible()
})

test('a member is deleted only after a question', async ({ page }) => {
  let deleted = 0
  await open(page, '/members/p2', { 'DELETE /profiles/p2': () => ({ status: ++deleted && 200, body: {} }) })
  await page.getByRole('tab', { name: 'Profile' }).click()
  await press(page, 'Delete this member')
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('This cannot be undone.')
  expect(deleted).toBe(0)
  await dialog.getByRole('button', { name: 'Delete this member' }).click()
  await expect(page.getByText('Senthil Kumar is deleted.')).toBeVisible()
  expect(deleted).toBe(1)
})

test('a report is read and settled', async ({ page }) => {
  const sent: any[] = []
  await open(page, '/reports?open=r1', {
    'PATCH /safety/reports/r1': (body) => {
      sent.push(body)
      return { status: 200, body: REPORT }
    },
  })
  await expect(page.getByText('He asked us for money before a visit.')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Open the profile' })).toHaveAttribute('href', '/members/p2')
  await expectSound(page)
  await page.getByLabel('What did you do?').fill('Called the family.')
  await press(page, 'Mark as settled')
  await expect.poll(() => sent).toEqual([{ status: 'resolved', note: 'Called the family.' }])
})

test('the pages work with a server from before them', async ({ page }) => {
  await open(page, '/today', {
    'GET /centre/today': gone,
    'GET /centre/members': gone,
    'GET /centre/members/p2': gone,
    'GET /safety/reports': gone,
    'GET /profiles/': { items: [MEMBER], total: 1, page: 1, size: 20, pages: 1 },
  })
  await expect(page.getByText('Nothing is waiting')).toBeVisible()
  await page.getByRole('link', { name: 'Reports' }).click()
  await expect(page.getByText('No reports')).toBeVisible()
  await page.getByRole('link', { name: 'Members', exact: true }).click()
  await expect(page.getByRole('link', { name: 'Senthil Kumar, 26' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'No active plan' })).toHaveCount(0)
  await page.getByRole('link', { name: 'Senthil Kumar, 26' }).click()
  await expect(page.getByRole('tab', { name: 'Profile' })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByRole('tabpanel')).toContainText('Teacher')
})

test('these pages are only for staff of a centre', async ({ page }) => {
  await signIn(page, 'member')
  for (const path of ['/today', '/centre-setup', '/members', '/members/p1', '/reports']) {
    await page.goto(path)
    await expect(page).toHaveURL('/dashboard')
  }
})

test('every page fits in Tamil', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('language', 'ta'))
  for (const path of ['/today', '/centre-setup', '/members', '/members/p1', '/members/p2', '/reports']) {
    await open(page, path)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByRole('progressbar')).toHaveCount(0)
    await expectSound(page)
  }
})
