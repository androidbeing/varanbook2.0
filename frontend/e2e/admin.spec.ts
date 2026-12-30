import { expect, test, type Page } from '@playwright/test'
import { expectSound, serve, signIn } from './server'

const ago = (days: number) => new Date(Date.now() - days * 86_400_000).toISOString()
const centre = (id: string, name: string, members: number, more: object = {}) => ({
  id,
  name,
  slug: name.toLowerCase().replace(/ /g, '-'),
  contact_person: 'Selvi R',
  contact_number: '+919840011111',
  contact_email: 'centre@example.com',
  address: '12 Car Street, Salem',
  pin: '636001',
  plan: 'growth',
  max_users: 500,
  max_admins: 3,
  is_active: true,
  active_members_count: members,
  self_registration_enabled: true,
  can_override_plan_prices: false,
  turned_off_reason: null,
  staff_count: 2,
  staff_seen_at: ago(0),
  created_at: ago(100),
  ...more,
})
const CENTRES = [
  centre('c1', 'Sri Murugan Matrimony', 470),
  centre('c2', 'Kongu Mangalyam', 0, { created_at: ago(16), staff_seen_at: null, contact_number: '+919840022222' }),
  centre('c3', 'Nellai Varan', 120, { staff_seen_at: ago(41) }),
  centre('c4', 'Thanjai Thirumanam', 80),
  centre('c5', 'Madurai Mangalam', 60, { is_active: false, turned_off_reason: 'Payment is late' }),
]
const list = (items: object[]) => ({ items, total: items.length, page: 1, size: 100, pages: 1 })
const STAFF = {
  items: [
    { id: 's1', full_name: 'Selvi R', phone: '+919840011111', email: null, state: 'active', seen_at: ago(0) },
    { id: 's2', full_name: 'Mani K', phone: '+919840033333', email: 'mani@example.com', state: 'invited', seen_at: null },
    { id: 's3', full_name: 'Devi P', phone: '+919840044444', email: null, state: 'off', seen_at: ago(60) },
  ],
  most: 3,
}
const PLANS = [
  { id: 'p1', name: 'Silver', duration_months: 3, base_price_inr: '1500.00', max_interests: 10, is_active: true },
  { id: 'p2', name: 'Gold', duration_months: 6, base_price_inr: '2500.00', max_interests: null, is_active: false },
]

const gone = () => ({ status: 404, body: { detail: 'Not Found' } })
const heading = (page: Page, name: string | RegExp, level = 1) => page.getByRole('heading', { name, level })
const press = (page: Page, name: string) => page.getByRole('button', { name, exact: true }).click()
type Answers = NonNullable<Parameters<typeof signIn>[2]>

async function open(page: Page, path: string, answers: Answers = {}, language = 'en') {
  await page.addInitScript((l) => localStorage.setItem('language', l), language)
  await signIn(page, 'super_admin', {
    'GET /admin/tenants/': list(CENTRES),
    'GET /admin/tenants/c1/staff': STAFF,
    'GET /admin/plan-templates/': PLANS,
    ...answers,
  })
  await page.goto(path)
}

test('the overview names the centres that need someone', async ({ page }) => {
  await open(page, '/dashboard')
  await expect(page.getByText('94% of its member limit used')).toBeVisible()
  await expect(page.getByText('No members after 16 days')).toBeVisible()
  await expect(page.getByText('Its staff were not here for 41 days')).toBeVisible()
  await expect(page.getByText('Thanjai Thirumanam')).toHaveCount(0)
  await expect(page.locator('dd')).toHaveText(['3', '1', '1', '670'])
  await expectSound(page)
  await page.getByRole('link', { name: 'Open: Nellai Varan' }).click()
  await expect(heading(page, 'Nellai Varan')).toBeVisible()
})

test('the overview of an older server claims nothing about visits', async ({ page }) => {
  const old = CENTRES.map(({ staff_seen_at, staff_count, turned_off_reason, address, ...one }) => one)
  await open(page, '/dashboard', { 'GET /admin/tenants/': list(old) })
  await expect(page.getByText('94% of its member limit used')).toBeVisible()
  await expect(page.getByText('Nellai Varan')).toHaveCount(0)
})

test('centres are found by name, contact and phone', async ({ page }) => {
  await open(page, '/admin/tenants')
  await expect(page.getByText('5 centres')).toBeVisible()
  await expectSound(page)
  await page.getByLabel('Search', { exact: false }).first().fill('98400 22222')
  await expect(page.getByRole('link', { name: 'Kongu Mangalyam' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Nellai Varan' })).toHaveCount(0)
  await page.getByLabel('Search', { exact: false }).first().fill('')
  await page.getByText('Turned off').first().click()
  await expect(page.getByRole('row').filter({ hasText: 'Madurai Mangalam' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Nellai Varan' })).toHaveCount(0)
})

test('a new centre takes three steps, and its first staff member gets a link', async ({ page }) => {
  let sent: any
  let tries = 0
  let made = 0
  await open(page, '/admin/tenants', {
    'POST /admin/tenants/': (body) => {
      made++
      sent = body
      return { status: 201, body: centre('c1', body.name, 0) }
    },
    'POST /admin/tenants/c1/staff': (body) =>
      ++tries === 1
        ? { status: 503 }
        : { status: 201, body: { staff: { id: 's9', state: 'invited', seen_at: null, email: null, ...body }, token: 'abc' } },
  })
  await page.getByRole('link', { name: 'New centre' }).click()
  await press(page, 'Next: package')
  await expect(page.getByText('A PIN code has 6 digits')).toBeVisible()
  await expectSound(page)
  await page.getByLabel('Centre name').fill('Salem Varan Maiyam')
  await expect(page.getByLabel('Join link')).toHaveValue('salem-varan-maiyam')
  await page.getByLabel('Contact person').fill('Kala V')
  await page.getByLabel('Mobile number').fill('98400 55555')
  await page.getByLabel('Email of the centre').fill('salem@example.com')
  await page.getByLabel('PIN code').fill('636001')
  await press(page, 'Next: package')

  await expect(page).toHaveURL(/step=2/)
  await page.getByText('Starter').click()
  await expect(page.getByLabel('Most members')).toHaveValue('200')
  await expectSound(page)
  await page.goBack()
  await expect(page.getByLabel('Centre name')).toHaveValue('Salem Varan Maiyam')
  await press(page, 'Next: package')
  await press(page, 'Next: first staff member')

  await expect(page.getByLabel('Full name')).toHaveValue('Kala V')
  await expectSound(page)
  await press(page, 'Create centre and invitation')
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page.getByText('nobody is invited yet')).toBeVisible()
  await press(page, 'Create centre and invitation')
  await expect(heading(page, 'Salem Varan Maiyam is created', 2)).toBeFocused()
  expect(made).toBe(1)
  expect(sent).toMatchObject({ slug: 'salem-varan-maiyam', plan: 'starter', max_users: 200, max_admins: 1, contact_number: '+919840055555' })
  const whatsapp = await page.getByRole('link', { name: 'WhatsApp' }).getAttribute('href')
  expect(whatsapp).toMatch(/^https:\/\/wa\.me\/919840055555\?/)
  expect(decodeURIComponent(whatsapp!)).toContain('/invitation?token=abc')
  await expectSound(page)
})

test('a join link that is in use leads back to the first step', async ({ page }) => {
  await open(page, '/admin/tenants/new', { 'POST /admin/tenants/': () => ({ status: 409, body: { detail: 'x' } }) })
  await page.getByLabel('Centre name').fill('Salem Varan')
  await page.getByLabel('Contact person').fill('Kala V')
  await page.getByLabel('Mobile number').fill('9840055555')
  await page.getByLabel('Email of the centre').fill('salem@example.com')
  await page.getByLabel('PIN code').fill('636001')
  await press(page, 'Next: package')
  await press(page, 'Next: first staff member')
  await press(page, 'Create centre and invitation')
  await expect(page.getByText('Another centre has this link')).toBeVisible()
  await press(page, 'Next: package')
  await expect(page.getByLabel('Join link')).toBeVisible()
  await page.getByLabel('Join link').fill('salem-varan-2')
  await press(page, 'Next: package')
  await expect(page.getByLabel('Most members')).toBeVisible()
})

test('the page of a centre has its numbers, staff and limits', async ({ page }) => {
  const changes: any[] = []
  await open(page, '/admin/tenants/c1', {
    'PATCH /admin/tenants/c1': (body) => {
      changes.push(body)
      return { status: 200, body: CENTRES[0] }
    },
    'POST /admin/tenants/c1/staff/s2/invitation': () => ({ status: 200, body: { staff: STAFF.items[1], token: 'new' } }),
    'PATCH /admin/tenants/c1/staff/s1': (body) => {
      changes.push(body)
      return { status: 200, body: STAFF.items[0] }
    },
    'PATCH /admin/tenants/c1/staff/s3': () => ({ status: 409, body: { detail: 'x', code: 'staff_limit', most: 3 } }),
  })
  await expect(page.getByText('470 of 500')).toBeVisible()
  await expect(page.getByText('This centre reaches its member limit soon.')).toBeVisible()
  await expect(page.getByText('Invited, not joined yet')).toBeVisible()
  await expectSound(page)

  await press(page, 'New link: Mani K')
  await expect(page.getByText('We emailed the link to mani@example.com')).toBeVisible()
  await press(page, 'Turn on: Devi P')
  await expect(page.getByRole('alert')).toHaveText('The package has 3 staff accounts, and all are in use.')
  await press(page, 'Turn off: Selvi R')
  await expectSound(page)
  await page.getByRole('dialog').getByRole('button', { name: 'Turn off' }).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await page.getByLabel('May set its own plan prices').click()
  await expect.poll(() => changes).toEqual([{ is_active: false }, { can_override_plan_prices: true }])

  await page.getByRole('link', { name: 'Raise the limit' }).click()
  await page.getByLabel('Most members').fill('300')
  await expect(page.getByText('The centre has 470 members already')).toBeVisible()
  await page.getByLabel('Most members').fill('800')
  await expectSound(page)
  await press(page, 'Save')
  await expect(page.getByRole('status').filter({ hasText: 'Saved' })).toBeVisible()
  expect(changes[2]).toEqual({ plan: 'growth', max_users: 800, max_admins: 3 })

  await page.getByRole('link', { name: 'Change details' }).click()
  await page.getByLabel('Contact person').fill('Mani K')
  await expectSound(page)
  await press(page, 'Save')
  await expect.poll(() => changes[3]).toEqual({ contact_person: 'Mani K' })
})

test('a centre is turned off with a reason, and on again', async ({ page }) => {
  const centres = structuredClone(CENTRES)
  await open(page, '/admin/tenants/c1', {
    'GET /admin/tenants/': list(centres),
    'PATCH /admin/tenants/c1': (body) => {
      Object.assign(centres[0], body)
      return { status: 200, body: centres[0] }
    },
  })
  await page.getByRole('link', { name: 'Turn off centre' }).click()
  await expect(page.getByText('470 members and 2 staff will not be able to sign in.')).toBeVisible()
  await expectSound(page)
  await page.getByLabel('Reason').fill('Payment is late')
  await press(page, 'Turn off centre')
  await expect(heading(page, 'This centre is turned off', 2)).toBeVisible()
  await expect(page.getByText('Payment is late')).toBeVisible()
  await expectSound(page)
  await press(page, 'Turn on again')
  await expect(page.getByRole('link', { name: 'Turn off centre' })).toBeVisible()
})

test('the pages work with an older server', async ({ page }) => {
  const old = CENTRES.map(({ staff_seen_at, staff_count, turned_off_reason, address, ...one }) => one)
  let sent: any
  await open(page, '/admin/tenants/c1', {
    'GET /admin/tenants/': list(old),
    'GET /admin/tenants/c1/staff': gone,
    'POST /admin/tenants/c1/staff': gone,
    'POST /users/admin': (body) => {
      sent = body
      return { status: 201, body: { temp_password: 'Abc12345!' } }
    },
    'GET /admin/activity': gone,
  })
  await expect(page.getByText('The list of staff shows after the next server release')).toBeVisible()
  await page.getByRole('link', { name: 'Invite staff' }).click()
  await page.getByLabel('Full name').fill('Mani K')
  await page.getByLabel('Mobile number').fill('9840033333')
  await press(page, 'Make the invitation')
  await expect(page.getByText('Please add an email address')).toBeVisible()
  await page.getByLabel('Email').fill('mani@example.com')
  await press(page, 'Make the invitation')
  await expect(page.getByText('Abc12345!')).toBeVisible()
  expect(sent).toMatchObject({ tenant_id: 'c1', email: 'mani@example.com' })

  await page.goto('/admin/tenants/c1/turn-off')
  await expect(page.getByText('Nobody can join this centre by its link any more.')).toBeVisible()
  await expect(page.getByLabel('Reason')).toHaveCount(0)
  await page.goto('/admin/activity')
  await expect(page.getByText('This list starts with the next server release.')).toBeVisible()
})

test('plans are changed and added', async ({ page }) => {
  const sent: any[] = []
  let known = true
  await open(page, '/admin/plans', {
    'PATCH /admin/plan-templates/p1': (body) => {
      sent.push(body)
      return { status: 200, body: PLANS[0] }
    },
    'POST /admin/plan-templates/': (body) => {
      if (known) return { status: 409, body: { detail: 'x' } }
      sent.push(body)
      return { status: 201, body: PLANS[0] }
    },
  })
  await expect(page.getByRole('row').filter({ hasText: 'Silver' })).toContainText('₹1,500')
  await expect(page.getByText('Not offered')).toBeVisible()
  await expectSound(page)
  await page.getByRole('link', { name: 'Change: Silver' }).click()
  await page.getByLabel('Standard price').fill('1,800')
  await page.getByLabel('Interests in the plan').fill('')
  await expectSound(page)
  await press(page, 'Save')
  await expect(page.getByRole('status').filter({ hasText: 'Saved' })).toBeVisible()

  await page.getByRole('link', { name: 'New plan' }).click()
  await press(page, 'Save')
  await expect(page.getByText('Write an amount such as 2000')).toBeVisible()
  await page.getByLabel('Name of the plan').fill('Platinum')
  await page.getByText('12 months').click()
  await expect(page.getByText('6 months')).toHaveCount(0)
  await page.getByLabel('Standard price').fill('4000')
  await press(page, 'Save')
  await expect(page.getByText('Another plan has this name or length.')).toBeVisible()
  known = false
  await press(page, 'Save')
  await expect(page).toHaveURL('/admin/plans')
  expect(sent).toEqual([
    { name: 'Silver', base_price_inr: '1800', is_active: true, max_interests: null },
    { name: 'Platinum', base_price_inr: '4000', is_active: true, max_interests: null, duration_months: 12 },
  ])
})

test('the activity list says who did what', async ({ page }) => {
  const item = (id: string, action: string, by: string, about: object = {}, centre_id: string | null = 'c1') => ({
    id, action, about, centre_id, at: ago(1), by_id: by === 'me' ? 'user-1' : 'u2', by_name: by,
  })
  await open(page, '/admin/activity', {
    'GET /admin/activity': list([
      item('1', 'centre.limits', 'me', { plan: 'growth', max_users: 800, max_admins: 3 }),
      item('2', 'staff.invited', 'Selvi R', { name: 'Mani K' }),
      item('3', 'centre.turned_off', 'me', { reason: 'Payment is late' }, 'c5'),
      item('4', 'plan.changed', 'me', { name: 'Silver' }, null),
      item('5', 'something.new', 'me'),
    ]),
  })
  await expect(page.getByText('Set the package to Growth: 800 members, 3 staff')).toBeVisible()
  await expect(page.getByText('Invited Mani K as staff')).toBeVisible()
  await expect(page.getByText('Turned the centre off: Payment is late')).toBeVisible()
  await expect(page.getByText('something.new')).toBeVisible()
  await expectSound(page)
  const asked = page.waitForRequest((request) => request.url().includes('days=30'))
  await page.getByText('Last 30 days').click()
  await asked
})

test('the pages fit in Tamil', async ({ page }) => {
  await open(page, '/dashboard', {}, 'ta')
  for (const path of ['/dashboard', '/admin/tenants', '/admin/tenants/new', '/admin/tenants/c1', '/admin/tenants/c1/package', '/admin/tenants/c1/staff', '/admin/tenants/c1/turn-off', '/admin/plans', '/admin/plans/p1', '/admin/activity']) {
    await page.goto(path)
    await expect(page.getByRole('progressbar')).toHaveCount(0)
    await expectSound(page)
  }
})

test('others are kept out', async ({ page }) => {
  await signIn(page, 'admin')
  await page.goto('/admin/tenants')
  await expect(page).not.toHaveURL('/admin/tenants')
})

// ── The invitation ───────────────────────────────────────────────────────────

const INVITATION = { full_name: 'Mani K', centre_name: 'Sri Murugan Matrimony', phone: '+919840033333', email: null }

test('an invited person chooses a password and is in', async ({ page }) => {
  let sent: any
  await page.addInitScript(() => localStorage.setItem('language', 'en'))
  await serve(page, {
    'POST /auth/invitation': INVITATION,
    'POST /auth/invitation/accept': (body) => {
      sent = body
      return { status: 200, body: { access_token: 'a', refresh_token: 'r', token_type: 'bearer' } }
    },
    'GET /users/me': { id: 'user-2', full_name: 'Mani K', role: 'admin', is_active: true, tenant_id: 'c1' },
  })
  await page.goto('/invitation?token=abc')
  await expect(page.getByText('Mani K, you are invited to work with Sri Murugan Matrimony here.')).toBeVisible()
  await expectSound(page)
  await page.getByLabel('New password', { exact: true }).fill('Kovil2026!')
  await page.getByLabel(/again/i).fill('Kovil2026')
  await press(page, 'Save and start')
  expect(sent).toBeUndefined()
  await page.getByLabel(/again/i).fill('Kovil2026!')
  await press(page, 'Save and start')
  await expect(page).toHaveURL('/today')
  expect(sent).toEqual({ token: 'abc', new_password: 'Kovil2026!' })
})

test('an ended invitation says so', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('language', 'en'))
  await serve(page, { 'POST /auth/invitation': () => ({ status: 400, body: { detail: 'x', code: 'invitation_ended' } }) })
  await page.goto('/invitation?token=old')
  await expect(heading(page, 'This invitation has ended', 2)).toBeVisible()
  await expectSound(page)
  await page.getByRole('link', { name: 'Sign in' }).click()
  await expect(page).toHaveURL('/login')
})

test('staff of a centre that is turned off read the reason', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('language', 'en'))
  await serve(page, {
    'POST /auth/login': () => ({ status: 403, body: { detail: 'x', code: 'centre_off', is_staff: true, reason: 'Payment is late' } }),
  })
  await page.goto('/login')
  await page.getByRole('button', { name: /password/i }).first().click()
  await page.getByLabel(/mobile|email/i).first().fill('mani@example.com')
  await page.getByLabel('Password', { exact: true }).fill('Kovil2026!')
  await page.locator('button[type=submit]').click()
  await expect(page.getByText('The reason: Payment is late')).toBeVisible()
})
