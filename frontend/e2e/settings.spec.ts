import { expect, test, type Page } from '@playwright/test'
import { expectSound, signIn } from './server'

const ago = (hours: number) => new Date(Date.now() - hours * 3_600_000).toISOString()
const pair = (id: string, one: string, two: string, place: string, hours: number, note: string | null = null) => ({
  id,
  sender: { profile_id: `${id}-1`, name: one },
  recipient: { profile_id: `${id}-2`, name: two },
  place,
  note,
  created_at: ago(hours),
  updated_at: ago(hours),
})
const PAIRS = [
  pair('i1', 'Karthik R', 'Priya S', 'waiting', 75),
  pair('i2', 'Arun P', 'Divya M', 'waiting', 5),
  pair('i3', 'Vignesh S', 'Anu T', 'accepted', 100),
  pair('i4', 'Hari P', 'Nila R', 'meeting', 300, 'First visit 27 Dec'),
]
const CENTRE = {
  tenant_name: 'Sri Murugan Matrimony',
  upi_id: 'srimurugan@upi',
  upi_name: 'Sri Murugan',
  upi_qr_key: null,
  payment_whatsapp: '+919840011111',
  contact_number: '+914272222222',
}
const PICTURE = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')

const gone = () => ({ status: 404, body: { detail: 'Not Found' } })
const heading = (page: Page, name: string | RegExp, level = 1) => page.getByRole('heading', { name, level })
const press = (page: Page, name: string) => page.getByRole('button', { name, exact: true }).click()
type Answers = NonNullable<Parameters<typeof signIn>[2]>

async function open(page: Page, path: string, answers: Answers = {}) {
  await page.addInitScript(() => localStorage.getItem('language') ?? localStorage.setItem('language', 'en'))
  await signIn(page, 'admin', {
    'GET /tenant/payment-info': CENTRE,
    'GET /self-registration/status': { enabled: true, join_url_slug: 'sri-murugan' },
    'GET /public/tenant/sri-murugan': { name: CENTRE.tenant_name, slug: 'sri-murugan', logo_key: 'logo.png' },
    'GET /castes/': ['Mudaliar', 'Pillai'],
    'GET /castes/lock-status': { caste_locked: false },
    'GET /files/presign-get': { url: 'http://localhost:4173/api/picture' },
    ...answers,
  })
  await page.route('**/api/picture', (route) => route.fulfill({ contentType: 'image/png', body: PICTURE }))
  await page.goto(path)
}

/** Answers for each place, from a list that a test may change. */
async function openPairs(page: Page, pairs = PAIRS, answers: Answers = {}) {
  await open(page, '/today', answers)
  await page.route('**/api/centre/interests?*', (route) => {
    const query = new URL(route.request().url()).searchParams
    const all = pairs.filter((one) => one.place === query.get('place'))
    const number = Number(query.get('page'))
    const items = all.slice((number - 1) * 10, number * 10)
    return route.fulfill({
      json: { items, total: all.length, page: number, size: 10, pages: Math.max(1, Math.ceil(all.length / 10)) },
    })
  })
  await page.goto('/interests')
}

test('staff see the pairs and move one on', async ({ page }) => {
  const pairs = structuredClone(PAIRS)
  const sent: any[] = []
  let online = false
  await openPairs(page, pairs, {
    'PUT /centre/interests/i3/place': (body) => {
      if (!online) return { status: 503 }
      sent.push(body)
      Object.assign(pairs[2], body)
      return { status: 204 }
    },
  })
  await expect(page.getByRole('button', { name: /Karthik R → Priya S 3 days/ })).toBeVisible()
  await expect(page.getByText('First visit 27 Dec')).toBeVisible()
  await expect(page.getByText('No pairs')).toBeVisible()
  await expectSound(page)

  await page.getByRole('button', { name: /Vignesh S and Anu T/ }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByRole('link', { name: 'Open the page of Anu T' })).toHaveAttribute('href', '/members/i3-2')
  await dialog.getByText('Marriage fixed').click()
  await expect(dialog).toContainText('mark each of them as married')
  await dialog.getByLabel('Note (optional)').fill('February 2027')
  await expectSound(page)
  await dialog.getByRole('button', { name: 'Save' }).click()
  await expect(dialog.getByRole('alert')).toBeVisible()
  online = true
  await dialog.getByRole('button', { name: 'Save' }).click()
  await expect(dialog).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Vignesh S and Anu T February 2027' })).toBeVisible()
  expect(sent).toEqual([{ place: 'fixed', note: 'February 2027' }])
})

test('a pair that waits for an answer cannot be moved, and a long list has more', async ({ page }) => {
  const many = Array.from({ length: 12 }, (_, n) => pair(`w${n}`, `Sender ${n}`, `Recipient ${n}`, 'waiting', 100))
  await openPairs(page, many)
  const shown = page.getByRole('button', { name: /^Sender/ })
  await expect(shown).toHaveCount(10)
  await press(page, 'Show more')
  await expect(shown).toHaveCount(12)
  await shown.first().click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('has not answered yet')
  await expect(dialog.getByRole('radio')).toHaveCount(0)
  await expectSound(page)
  await dialog.getByRole('button', { name: 'Close' }).click()
  await expect(dialog).toHaveCount(0)
})

test('an older server knows two places', async ({ page }) => {
  const person = (id: string, name: string) => ({ id, full_name: name })
  const old = { id: 'i9', from_profile: person('a', 'Ravi K'), to_profile: person('b', 'Uma K'), status: 'accepted', note: 'Private words', created_at: ago(9), updated_at: ago(9) }
  await open(page, '/admin/shortlists', {
    'GET /centre/interests': gone,
    'GET /shortlists/admin/pairs': { items: [old], total: 1, page: 1, size: 10, pages: 1 },
  })
  await expect(page).toHaveURL('/interests')
  await expect(page.getByRole('heading', { level: 2 })).toHaveText(['Waiting for answer', 'Both accepted'])
  await expect(page.getByText('Private words')).toHaveCount(0)
  await page.getByRole('button', { name: /Ravi K and Uma K/ }).click()
  await expect(page.getByRole('dialog').getByRole('radio')).toHaveCount(0)
})

test('settings: each part can be reached', async ({ page }, { project }) => {
  await open(page, '/admin/profile')
  await expect(page).toHaveURL('/settings')
  await expectSound(page)
  await page.getByRole('link', { name: 'Payment details' }).click()
  await expect(page).toHaveURL('/settings/payment')
  if (project.name === 'phone') {
    await expect(heading(page, 'Payment details')).toBeVisible()
    await page.getByRole('banner').or(page.locator('main')).getByRole('link', { name: 'Settings' }).last().click()
    await expect(page).toHaveURL('/settings')
  }
  await page.getByRole('link', { name: 'Centre details' }).click()
  await expect(page.getByText('Sri Murugan Matrimony').last()).toBeVisible()
  await expect(page.getByRole('img', { name: 'Logo' })).toBeVisible()
  await expectSound(page)
})

test('payment details are checked and saved', async ({ page }) => {
  let sent: any
  const stored: string[] = []
  await open(page, '/settings/payment', {
    'PUT /tenant/payment-info': (body) => ((sent = body), { status: 200, body: { ...CENTRE, ...body } }),
    'POST /files/avatar/presign': (body) => {
      expect(body.purpose).toBe('upi_qr')
      return { status: 200, body: { upload_url: 'http://localhost:4173/api/store', object_key: 'qr.png' } }
    },
    'PATCH /files/tenant/upi-qr': () => (stored.push('qr'), { status: 204 }),
  })
  await expect(page.getByLabel('UPI ID')).toHaveValue('srimurugan@upi')
  await page.getByLabel('UPI ID').fill('wrong')
  await press(page, 'Save')
  await expect(page.getByText('A UPI ID looks like name@bank.', { exact: false })).toBeVisible()
  expect(sent).toBeUndefined()
  await expectSound(page)
  await page.getByLabel('UPI ID').fill('new@upi')
  await page.getByLabel('WhatsApp number for members').fill('98400 22222')
  await press(page, 'Save')
  await expect(page.getByRole('status')).toHaveText('Saved')
  expect(sent).toEqual({ upi_name: 'Sri Murugan', upi_id: 'new@upi', payment_whatsapp: '+919840022222' })

  await expect(page.getByText('No picture yet')).toBeVisible()
  await page.locator('input[type=file]').setInputFiles({ name: 'qr.png', mimeType: 'image/png', buffer: PICTURE })
  await expect(page.getByRole('img', { name: 'UPI QR code' })).toBeVisible()
  expect(stored).toEqual(['qr'])
})

test('the join link is shared, printed and closed', async ({ page }) => {
  let online = false
  await page.addInitScript(() => (window.print = () => document.body.setAttribute('data-printed', '')))
  await open(page, '/settings/join', {
    'PUT /self-registration/status': (body) =>
      online ? { status: 200, body: { ...body, join_url_slug: 'sri-murugan' } } : { status: 503 },
  })
  const link = page.getByText('http://localhost:4173/join/sri-murugan', { exact: true }).first()
  await expect(link).toBeVisible()
  await expect(page.getByRole('link', { name: 'Share on WhatsApp' })).toHaveAttribute('href', /wa\.me\/\?text=Join%20Sri%20Murugan.*join%2Fsri-murugan/)
  await expect(page.getByRole('img', { name: 'QR code of your join link' })).toBeVisible()
  await expectSound(page)
  await press(page, 'Print QR poster')
  await expect(page.locator('body')).toHaveAttribute('data-printed', '')

  await page.emulateMedia({ media: 'print' })
  await expect(page.locator('.vb-poster')).toBeVisible()
  await expect(page.locator('.vb-poster')).toContainText('Scan with your phone camera to join')
  await expect(page.locator('#app')).toBeHidden()
  await page.emulateMedia({ media: 'screen' })

  const allowed = page.getByRole('checkbox', { name: 'People can join by link' })
  await allowed.click()
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(allowed).toBeChecked()
  online = true
  await allowed.click()
  await expect(allowed).not.toBeChecked()
  await expect(link).toHaveCount(0)
  await expect(page.getByText('Nobody can join by link now.', { exact: false })).toBeVisible()
  await expectSound(page)
})

test('communities are added, removed and locked', async ({ page }) => {
  await open(page, '/settings/communities', {
    'POST /castes/': () => ({ status: 201, body: ['Mudaliar', 'Pillai', 'Nadar'] }),
    'DELETE /castes/Pillai': ['Mudaliar', 'Nadar'],
    'PUT /castes/lock-status': (body) => ({ status: 200, body }),
  })
  const field = page.getByLabel('New community')
  await field.fill('mudaliar')
  await press(page, 'Add')
  await expect(page.getByText('This one is in the list already')).toBeVisible()
  await expectSound(page)
  await field.fill('Nadar')
  await press(page, 'Add')
  await expect(page.getByRole('listitem').filter({ hasText: 'Nadar' })).toBeVisible()
  await expect(field).toHaveValue('')
  await press(page, 'Remove: Pillai')
  await expect(page.getByRole('listitem').filter({ hasText: 'Pillai' })).toHaveCount(0)
  const lock = page.getByRole('checkbox', { name: 'Members see only their own community' })
  await lock.click()
  await expect(lock).toBeChecked()
})

test('my account: name and phone', async ({ page }) => {
  const sent: any[] = []
  await open(page, '/settings/account', {
    'PATCH /users/me': (body) => {
      sent.push(body)
      return sent.length === 1 ? { status: 409, body: { detail: 'x' } } : { status: 200, body: {} }
    },
  })
  await page.getByLabel('Your name').fill('Priya Selvam')
  await page.getByLabel('Mobile number').fill('9840033333')
  await press(page, 'Save')
  await expect(page.getByText('Another account uses this phone number.')).toBeVisible()
  await expectSound(page)
  await press(page, 'Save')
  await expect(page.getByRole('status')).toHaveText('Saved')
  expect(sent[1]).toEqual({ full_name: 'Priya Selvam', phone: '+919840033333' })
  await expect(page.getByRole('link', { name: 'Change password' })).toHaveAttribute('href', '/change-password')
})

test('these pages are only for staff of a centre', async ({ page }) => {
  await signIn(page, 'member')
  for (const path of ['/interests', '/settings', '/settings/payment']) {
    await page.goto(path)
    await expect(page).toHaveURL('/home')
  }
})

test('every page fits in Tamil', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('language', 'ta'))
  await openPairs(page)
  await page.getByRole('button', { name: /Hari P/ }).click()
  await expectSound(page)
  for (const part of ['', '/centre', '/payment', '/join', '/communities', '/account']) {
    await page.goto(`/settings${part}`)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByRole('progressbar')).toHaveCount(0)
    await expectSound(page)
  }
})

test('staff invite a colleague', async ({ page }) => {
  const items: object[] = [
    { id: 'user-1', full_name: 'Priya S', phone: '+919840011111', email: null, state: 'active', seen_at: ago(1) },
  ]
  await open(page, '/settings/staff', {
    'GET /centre/staff': { items, most: 3 },
    'POST /centre/staff': (body) => {
      if (body.phone === '+919840011111') return { status: 409, body: { detail: 'x', code: 'known' } }
      const staff = { id: 's2', state: 'invited', seen_at: null, email: null, ...body }
      items.push(staff)
      return { status: 201, body: { staff, token: 'abc' } }
    },
  })
  await expect(page.getByText('You', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: /Turn off/ })).toHaveCount(0)
  await press(page, 'Invite staff')
  await page.getByLabel('Full name').fill('Mani K')
  await page.getByLabel('Mobile number').fill('9840011111')
  await press(page, 'Make the invitation')
  await expect(page.getByRole('alert')).toHaveText('This mobile number or email has an account already.')
  await page.getByLabel('Mobile number').fill('9840033333')
  await expectSound(page)
  await press(page, 'Make the invitation')
  await expect(heading(page, 'The invitation for Mani K is ready', 2)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Turn off: Mani K' })).toBeVisible()
  await expectSound(page)
})

test('an older server has no list of staff', async ({ page }) => {
  await open(page, '/settings/staff', { 'GET /centre/staff': gone })
  await expect(page.getByText('Inviting colleagues works here after the next server release')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Invite staff' })).toHaveCount(0)
})
