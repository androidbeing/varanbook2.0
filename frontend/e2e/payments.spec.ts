import { expect, test, type Page } from '@playwright/test'
import { expectSound, signIn } from './server'

const ago = (hours: number) => new Date(Date.now() - hours * 3_600_000).toISOString()

const plan = (id: string, name: string, price: string, change = {}) => ({
  id,
  name,
  duration_months: 6,
  base_price_inr: price,
  effective_price_inr: price,
  has_override: false,
  max_interests: 20,
  may_set_price: true,
  features: ['Contacts after acceptance'],
  ...change,
})
const PLANS = [
  plan('gold', 'Gold', '3000.00'),
  plan('silver', 'Silver', '1800.00', { duration_months: 1, max_interests: 1, features: null }),
  plan('open', 'Platinum', '6000.50', { max_interests: null, has_override: true, base_price_inr: '6500.00' }),
]
const CENTRE = {
  tenant_name: 'Sri Murugan Matrimony',
  upi_id: 'srimurugan@upi',
  upi_name: 'Sri Murugan Info Centre',
  upi_qr_key: 'qr.png',
  payment_whatsapp: '+91 98400 11111',
  contact_number: '+914272222222',
}
const CLAIM = {
  id: 'c1',
  plan_name: 'Gold',
  duration_months: 6,
  price_inr: '3000.00',
  reference: '535412345678',
  has_proof: true,
  status: 'waiting',
  created_at: ago(74),
  decided_at: null,
}
const OWN = {
  id: 's1',
  user_id: 'user-1',
  plan_template_id: 'gold',
  plan_name: 'Gold',
  duration_months: 6,
  price_paid_inr: '3000.00',
  status: 'active',
  starts_at: ago(900),
  expires_at: ago(-3000),
  interests_used: 6,
  interests_allowed: 20,
}
const list = (...items: object[]) => ({ items, total: items.length, page: 1, size: 20, pages: 1 })
const TODAY = {
  waiting: [{ kind: 'payment', count: 2, oldest_at: ago(74) }],
  plans_ending: 7,
  longest: [{ kind: 'payment', id: 'c1', name: 'Priya S', since: ago(74) }],
  members: { visible: 212, hidden: 9, married: 31, new_this_month: 18 },
  setup: { logo: true, payment: true, communities: true, prices: true, joining: true },
}
const DETAIL = {
  ...CLAIM,
  member_name: 'Priya S',
  profile_id: 'p1',
  proof_url: 'http://localhost:4173/api/picture',
  note: null,
  starts_at: ago(0),
  ends_at: ago(-4400),
  days_added: 12,
  same_reference: [{ member_name: 'Mohan P', status: 'refused', created_at: ago(500) }],
}
const PICTURE = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')

const gone = () => ({ status: 404, body: { detail: 'Not Found' } })
const heading = (page: Page, name: string | RegExp) => page.getByRole('heading', { name, level: 1 })
const press = (page: Page, name: string) => page.getByRole('button', { name, exact: true }).click()
type Answers = NonNullable<Parameters<typeof signIn>[2]>

async function open(page: Page, role: 'member' | 'admin', path: string, answers: Answers) {
  await page.addInitScript(() => localStorage.getItem('language') ?? localStorage.setItem('language', 'en'))
  await signIn(page, role, {
    'GET /plans': PLANS,
    'GET /tenant/payment-info': CENTRE,
    'GET /files/presign-get': { url: 'http://localhost:4173/api/picture' },
    ...answers,
  })
  await page.route('**/api/picture', (route) => route.fulfill({ contentType: 'image/png', body: PICTURE }))
  await page.goto(path)
}
const asMember = (page: Page, path: string, answers: Answers = {}) =>
  open(page, 'member', path, {
    'GET /payments/mine': [],
    'GET /subscriptions/me': () => ({ status: 200, body: null as any }),
    ...answers,
  })
const asStaff = (page: Page, path: string, answers: Answers = {}) =>
  open(page, 'admin', path, {
    'GET /centre/today': TODAY,
    'GET /payments': list({ ...CLAIM, member_name: 'Priya S', profile_id: 'p1' }, { ...CLAIM, id: 'c2', reference: null, member_name: 'Mohan P', profile_id: 'p2', created_at: ago(5) }),
    'GET /payments/c1': DETAIL,
    'GET /subscriptions': list({ ...OWN, member_name: 'Kavitha R', profile_id: 'p3' }),
    'GET /users/members': list({ id: 'u1', full_name: 'Kavitha R', phone: '+919876543210' }, { id: 'u2', full_name: 'Arun P' }),
    ...answers,
  })

test('a member chooses a plan, pays, and sends the number and the screenshot', async ({ page }) => {
  let sent: any
  let uploaded = 0
  const mine: object[] = []
  await asMember(page, '/membership', {
    'GET /payments/mine': () => ({ status: 200, body: mine }),
    'POST /files/presign': (body) => {
      expect(body.upload_purpose).toBe('payment_proof')
      return { status: 200, body: { upload_url: 'http://localhost:4173/api/upload', object_key: 'proof.png' } }
    },
    'POST /payments': (body) => {
      sent = body
      mine.push(CLAIM)
      return { status: 201, body: CLAIM }
    },
  })
  await page.route('**/api/upload', (route) => {
    uploaded++
    return route.fulfill({ status: 200 })
  })
  await expect(heading(page, 'Choose a plan')).toBeVisible()
  await expect(page.getByText('Prices are set by Sri Murugan Matrimony')).toBeVisible()
  await expect(page.getByText('1 month · 1 interest')).toBeVisible()
  await expect(page.getByText('6 months · No limit on interests')).toBeVisible()
  await expectSound(page)
  await page.getByText('Silver').click()
  await expect(page.getByRole('button', { name: 'Continue with Silver' })).toBeVisible()
  await page.getByText('Gold').click()
  await press(page, 'Continue with Gold')

  await expect(heading(page, 'Pay ₹3,000')).toBeVisible()
  await expect(page.getByRole('img', { name: 'QR code to pay your centre' })).toBeVisible()
  await expect(page.getByText('srimurugan@upi')).toBeVisible()
  await expectSound(page)
  await press(page, 'I have paid')
  await expect(page.getByText('Enter the reference number, or add a screenshot')).toBeVisible()
  await page.getByLabel('UPI reference number').fill('12')
  await expect(page.getByText('Check this number.', { exact: false })).toBeVisible()
  await expectSound(page)
  await page.getByLabel('UPI reference number').fill('5354 1234 5678')
  await page.locator('input[type=file]').setInputFiles({ name: 'paid.png', mimeType: 'image/png', buffer: PICTURE })
  await expect(page.getByRole('img', { name: 'Screenshot' })).toBeVisible()
  await press(page, 'I have paid')

  await expect(page).toHaveURL('/membership')
  await expect(heading(page, 'Payment sent for checking')).toBeVisible()
  await expect(page.getByText('535412345678')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Contact my centre' })).toHaveAttribute('href', /wa\.me\/919840011111/)
  await expectSound(page)
  expect(sent).toEqual({ plan_template_id: 'gold', reference: '5354 1234 5678', proof_key: 'proof.png' })
  expect(uploaded).toBe(1)
})

test('a failed payment report keeps what was typed', async ({ page }) => {
  let online = false
  const mine: object[] = []
  await asMember(page, '/membership/pay/gold', {
    'GET /payments/mine': () => ({ status: 200, body: mine }),
    'POST /payments': () => {
      if (!online) return { status: 503 }
      mine.push(CLAIM)
      return { status: 409, body: { detail: 'x', code: 'payment_waiting' } }
    },
  })
  await page.getByLabel('UPI reference number').fill('535412345678')
  await press(page, 'I have paid')
  await expect(page.getByRole('alert').filter({ hasText: 'That did not work.' })).toBeVisible()
  await expect(page.getByLabel('UPI reference number')).toHaveValue('535412345678')
  online = true
  // It had arrived before the connection broke.
  await press(page, 'I have paid')
  await expect(heading(page, 'Payment sent for checking')).toBeVisible()
})

test('my plan, and a payment that the centre did not find', async ({ page }) => {
  await asMember(page, '/membership', {
    'GET /subscriptions/me': OWN,
    'GET /payments/mine': [{ ...CLAIM, status: 'refused', decided_at: ago(1) }],
  })
  await expect(heading(page, 'My plan')).toBeVisible()
  await expect(page.getByText('6 of 20 interests used')).toBeVisible()
  await expect(page.getByText('Your centre could not find your payment')).toBeVisible()
  await expectSound(page)
  await page.getByRole('link', { name: 'Renew or change plan' }).click()
  await expect(heading(page, 'Choose a plan')).toBeVisible()
  await page.getByRole('link', { name: 'My plan' }).first().click()
  await expect(page).toHaveURL('/membership')
})

test('a centre without UPI details, and a plan that is gone', async ({ page }) => {
  await asMember(page, '/membership/pay/gold', {
    'GET /tenant/payment-info': { ...CENTRE, upi_id: null, upi_qr_key: null },
  })
  await expect(page.getByText('Pay at your centre')).toBeVisible()
  await expect(page.getByRole('button', { name: 'I have paid' })).toHaveCount(0)
  await expectSound(page)
  await page.goto('/membership/pay/other')
  await expect(page.getByText('This plan is not offered any more')).toBeVisible()
})

test('with an older server, a member sends the proof by WhatsApp', async ({ page }) => {
  const older = PLANS.map(({ max_interests: _, may_set_price: __, ...rest }) => rest)
  await asMember(page, '/membership', { 'GET /payments/mine': gone, 'GET /plans': older })
  await press(page, 'Continue with Gold')
  await expect(page.getByRole('link', { name: 'Send screenshot' })).toHaveAttribute('href', /wa\.me.*Gold/)
  await expect(page.getByRole('button', { name: 'I have paid' })).toHaveCount(0)
})

test('staff confirm a payment with the proof beside the facts', async ({ page }) => {
  let sent: any
  await asStaff(page, '/today', {
    'POST /payments/c1/confirm': (body) => {
      sent = body
      return { status: 200, body: { ...CLAIM, status: 'confirmed' } }
    },
  })
  await expect(page.getByRole('link', { name: '2 payments to confirm' })).toHaveAttribute('href', '/payments')
  await page.getByRole('link', { name: 'Check: Priya S' }).click()
  await expect(heading(page, 'Priya S paid ₹3,000')).toBeVisible()
  await expect(page.getByRole('img', { name: /Payment screenshot/ })).toBeVisible()
  await expect(page.getByText('This reference was sent before')).toBeVisible()
  await expect(page.getByText('Its 12 days that are left are added to the new one.', { exact: false })).toBeVisible()
  await expectSound(page)
  await page.getByLabel('Note (optional)').fill('Seen in the bank app.')
  await press(page, 'Confirm and start plan')
  await expect(page).toHaveURL('/payments')
  await expect(page.getByRole('status').filter({ hasText: 'The plan of Priya S has started.' })).toBeVisible()
  expect(sent).toEqual({ note: 'Seen in the bank app.' })
  await expect(page.getByRole('tab', { name: 'To confirm 2' })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByText('Screenshot only')).toBeVisible()
  await expectSound(page)
})

test('a payment is refused only after a question', async ({ page }) => {
  let refused = 0
  await asStaff(page, '/payments/c1', {
    'POST /payments/c1/refuse': () => ({ status: ++refused && 200, body: { ...CLAIM, status: 'refused' } }),
    'POST /payments/c1/confirm': () => ({ status: 409, body: { detail: 'x', code: 'payment_decided' } }),
  })
  await press(page, 'Confirm and start plan')
  await expect(page.getByText('Someone in your centre has already settled this payment.')).toBeVisible()
  await press(page, 'Cannot find this payment')
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('Priya S is told')
  await expectSound(page)
  expect(refused).toBe(0)
  await dialog.getByRole('button', { name: 'Tell the member' }).click()
  await expect(page.getByText('Priya S is told that you could not find the payment.')).toBeVisible()
})

test('a settled payment shows no buttons', async ({ page }) => {
  await asStaff(page, '/payments/c1', {
    'GET /payments/c1': { ...DETAIL, status: 'confirmed', decided_at: ago(3), proof_url: null, same_reference: [], days_added: 0, note: 'ok' },
  })
  await expect(page.getByText(/^Confirmed on/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Confirm and start plan' })).toHaveCount(0)
  await page.route('**/api/payments/c9', (route) => route.fulfill({ status: 404, json: {} }))
  await page.goto('/payments/c9')
  await expect(page.getByText('This payment was not found.')).toBeVisible()
})

test('plans are found by state and name, and one is ended', async ({ page }) => {
  let ended = 0
  await asStaff(page, '/admin/membership', { 'PATCH /subscriptions/s1': (body) => ({ status: ++ended && 200, body: { ...OWN, ...body } }) })
  await expect(page).toHaveURL('/payments')
  const soon = page.waitForRequest((r) => r.url().includes('status=ending'))
  await page.getByRole('tab', { name: 'Ending this month 7' }).click()
  await soon
  await page.getByRole('tab', { name: 'Active plans' }).click()
  await expect(page).toHaveURL('/payments?show=active')
  const asked = page.waitForRequest((r) => r.url().includes('search=kavi'))
  await page.getByLabel('Search').fill('kavi')
  expect((await asked).url()).toContain('status=active')
  await expect(page.getByRole('link', { name: 'Kavitha R' })).toHaveAttribute('href', '/members/p3')
  await expectSound(page)
  await page.getByRole('button', { name: 'End plan: Kavitha R' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('This cannot be undone.')
  expect(ended).toBe(0)
  await dialog.getByRole('button', { name: 'End plan' }).click()
  await expect(dialog).toHaveCount(0)
  expect(ended).toBe(1)
})

test('prices: one is set, one goes back to the standard price', async ({ page }) => {
  const sent: any[] = []
  const note = (id: string) => (body: any) => (sent.push([id, body]), { status: 200, body: PLANS[0] })
  await asStaff(page, '/payments/prices', {
    'PUT /plans/silver/price': note('silver'),
    'PUT /plans/open/price': note('open'),
    'PUT /plans/gold/price': note('gold'),
  })
  const silver = page.getByLabel('Your price: Silver')
  await silver.fill('abc')
  await press(page, 'Save prices')
  await expect(page.getByRole('alert').filter({ hasText: 'Write each price as a number' })).toBeVisible()
  await expectSound(page)
  await silver.fill('1,500')
  await page.getByLabel('Your price: Platinum').fill('')
  await press(page, 'Save prices')
  await expect(page.getByText('The prices are saved.')).toBeVisible()
  expect(sent).toEqual([
    ['silver', { custom_price_inr: '1500', is_active: true }],
    ['open', { custom_price_inr: '6500', is_active: false }],
  ])
})

test('a centre with the standard prices only reads them', async ({ page }) => {
  await asStaff(page, '/payments/prices', { 'GET /plans': PLANS.map((p) => ({ ...p, may_set_price: false })) })
  await expect(page.getByText('Your centre uses the standard prices.', { exact: false })).toBeVisible()
  await expect(page.getByRole('textbox')).toHaveCount(0)
  await expectSound(page)
})

test('cash is recorded, and a present plan is replaced only after a question', async ({ page }) => {
  const sent: any[] = []
  await asStaff(page, '/payments/cash', {
    'POST /subscriptions': (body) => {
      sent.push(body)
      return body.replace_active ? { status: 201, body: OWN } : { status: 409, body: { code: 'already_subscribed' } }
    },
  })
  await press(page, 'Start the plan')
  await expect(page.getByText('Please fill this in').first()).toBeVisible()
  await page.getByRole('combobox', { name: 'Member' }).fill('kavi')
  await page.getByRole('option', { name: /Kavitha R/ }).click()
  await page.getByLabel('Plan', { exact: true }).selectOption('gold')
  await expectSound(page)
  await press(page, 'Start the plan')
  await expect(page.getByText('Kavitha R has a plan now')).toBeVisible()
  await expectSound(page)
  await press(page, 'Start the new plan')
  await expect(page).toHaveURL('/payments?show=active')
  await expect(page.getByText('The plan of Kavitha R has started.')).toBeVisible()
  expect(sent.map((one) => [one.user_id, one.plan_template_id, one.replace_active])).toEqual([
    ['u1', 'gold', false],
    ['u1', 'gold', true],
  ])
})

test('with an older server, staff see plans with names', async ({ page }) => {
  await asStaff(page, '/payments', {
    'GET /payments': gone,
    'GET /centre/today': gone,
    'GET /subscriptions': list({ ...OWN, user_id: 'u1', interests_used: undefined, interests_allowed: undefined }),
  })
  await expect(page.getByRole('tab')).toHaveText(['Active plans', 'Ended'])
  await expect(page.getByText('Kavitha R')).toBeVisible()
  const asked = page.waitForRequest((r) => r.url().includes('status=expired'))
  await page.getByRole('tab', { name: 'Ended' }).click()
  await asked
})

test('each page is only for the right people', async ({ page }) => {
  await asMember(page, '/payments/c1')
  await expect(page).toHaveURL('/home')
  await asStaff(page, '/membership')
  await expect(page).toHaveURL('/payments')
})

test('every page fits in Tamil', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('language', 'ta'))
  const looks = async () => {
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByRole('progressbar')).toHaveCount(0)
    await expectSound(page)
  }
  for (const path of ['/membership/plans', '/membership/pay/gold', '/membership']) {
    await asMember(page, path, { 'GET /payments/mine': [CLAIM], 'GET /subscriptions/me': OWN })
    await looks()
  }
  for (const path of ['/payments', '/payments?show=active', '/payments/c1', '/payments/prices', '/payments/cash']) {
    await asStaff(page, path)
    await looks()
  }
})
