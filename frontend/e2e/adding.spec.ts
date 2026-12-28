import { readFileSync } from 'node:fs'
import { expect, test, type Page } from '@playwright/test'
import { expectSound, signIn } from './server'

const PROFILE = {
  id: 'p9',
  user_id: 'u9',
  status: 'active',
  full_name: 'Lakshmi N',
  gender: 'female',
  date_of_birth: null,
  join_step: 0,
  filled_for: null,
  marital_status: 'never_married',
  mobile: '+919840011111',
  photo_keys: null,
  photo_visible: false,
  photos_centre_only: false,
  horoscope_key: null,
  created_at: '2026-12-28T06:00:00Z',
}
const ADDED = { user: { id: 'u9' }, temp_password: 'first-pass', profile_id: 'p9' }
const CENTRE = { 'GET /tenant/payment-info': { tenant_name: 'Sample Centre', contact_number: null } }
const press = (page: Page, name: string) => page.getByRole('button', { name, exact: true }).click()

async function open(page: Page, path: string, answers: Parameters<typeof signIn>[2] = {}) {
  await page.addInitScript(() => localStorage.getItem('language') ?? localStorage.setItem('language', 'en'))
  await signIn(page, 'admin', { ...CENTRE, ...answers })
  await page.goto(path)
}

async function fillIn(page: Page) {
  await page.getByLabel('Full name').fill('Lakshmi N')
  await press(page, 'Female')
  await page.getByLabel('Mobile number').fill('98400 11111')
}

test('a family gets a link to fill in their profile', async ({ page }) => {
  const sent: any[] = []
  await open(page, '/members/add', {
    'POST /users/onboard': (body) => {
      sent.push(body)
      return { status: 201, body: ADDED }
    },
  })
  await press(page, 'Add member')
  await expect(page.getByText('Enter a mobile number or an email')).toBeVisible()
  await expectSound(page)
  expect(sent).toEqual([])

  await fillIn(page)
  await press(page, 'Add member')
  await expect(page.getByRole('heading', { name: 'Lakshmi N is added' })).toBeFocused()
  expect(sent).toEqual([
    { full_name: 'Lakshmi N', gender: 'female', phone: '+919840011111', join_step: 0 },
  ])
  const link = await page.getByRole('link', { name: 'Send the link on WhatsApp' }).getAttribute('href')
  expect(link).toContain('https://wa.me/919840011111?text=')
  expect(decodeURIComponent(link!)).toContain('Sample Centre has added Lakshmi N')
  expect(decodeURIComponent(link!)).toContain('http://localhost:4173/login')
  await expect(page.getByText('First password: first-pass')).toBeVisible()
  await expectSound(page)

  await press(page, 'Add another')
  await expect(page.getByLabel('Full name')).toHaveValue('')
})

test('staff fill in the five steps themselves', async ({ page }) => {
  let profile: Record<string, any> = { ...PROFILE }
  await open(page, '/members/add', {
    'POST /users/onboard': () => ({ status: 201, body: ADDED }),
    'GET /profiles/p9': () => ({ status: 200, body: profile }),
    'PATCH /profiles/p9': (body) => {
      profile = { ...profile, ...body }
      return { status: 200, body: profile }
    },
    'GET /profiles/p9/preferences': () => ({ status: 200 }),
    'GET /centre/members/p9': () => ({ status: 404 }),
    'GET /castes/': ['Mudaliar'],
  })
  await fillIn(page)
  await page.getByText('I will do it now').click()
  await press(page, 'Add member')
  await expect(page).toHaveURL('/members/p9/steps/1')
  await expect(page.getByText('Lakshmi N')).toBeVisible()
  await expect(page.getByText('This profile is for')).toHaveCount(0)
  await page.getByLabel('Date of birth').fill('2000-08-09')
  await expectSound(page)
  for (const step of [2, 3, 4, 5]) {
    await press(page, 'Save and continue')
    await expect(page).toHaveURL(`/members/p9/steps/${step}`)
  }
  await press(page, 'Save and finish')
  await expect(page).toHaveURL('/members/p9')
  expect(profile).toMatchObject({ join_step: 5, date_of_birth: '2000-08-09' })
})

test('says when the person is registered already', async ({ page }) => {
  await open(page, '/members/add', { 'POST /users/onboard': () => ({ status: 409, body: { detail: 'x' } }) })
  await fillIn(page)
  await press(page, 'Add member')
  await expect(page.getByRole('alert')).toContainText('already registered')
  await expectSound(page)
})

test('an older server does not name the profile, so it is looked up', async ({ page }) => {
  await open(page, '/members/add', {
    'POST /users/onboard': () => ({ status: 201, body: { ...ADDED, profile_id: undefined } }),
    'GET /profiles/': { items: [{ ...PROFILE, id: 'x', user_id: 'other' }, PROFILE], total: 2, page: 1, size: 100, pages: 1 },
  })
  await fillIn(page)
  await press(page, 'Add member')
  await expect(page.getByRole('link', { name: 'Open the profile' })).toHaveAttribute('href', '/members/p9')
})

const row = (n: number, part = {}) => ({
  row: n,
  status: 'ready',
  problem: null,
  full_name: `Person "${n}", R`,
  email: null,
  phone: `+9198400${String(n).padStart(5, '0')}`,
  gender: 'female',
  ...part,
})
const CHECKED = {
  ready: 12,
  known: 1,
  fix: 2,
  rows: [
    ...Array.from({ length: 12 }, (_, i) => row(i + 2)),
    row(14, { status: 'known' }),
    row(15, { status: 'fix', problem: 'phone_wrong', full_name: 'Lakshmi N', phone: '98400 0000' }),
    row(16, { status: 'fix', problem: 'name_missing', full_name: '' }),
  ],
}
const choose = (page: Page, name = 'members.csv') =>
  page.locator('input[type=file]').setInputFiles({ name, mimeType: 'text/csv', buffer: Buffer.from('x') })

/** The posted file, which the pretend server does not read. */
const fileIn = (body: string | null) => body!.split('\r\n\r\n')[1].split('\r\n--')[0].trim().split('\r\n')

test('a list is checked first, and added a few at a time', async ({ page }) => {
  await open(page, '/members/import')
  await expect(page.getByText('How your file should look')).toBeVisible()
  await expectSound(page)
  const files: string[][] = []
  let answers = [200, 503, 200]
  await page.route('**/api/users/onboard/bulk', (route) => {
    const lines = fileIn(route.request().postData())
    files.push(lines)
    const status = answers.shift()!
    // The third one is the second again. Its first person was added before.
    const state = (i: number) => (files.length === 3 && i === 0 ? 'skipped' : 'created')
    const rows = lines.slice(1).map((_, i) => ({ row: i + 1, email: '—', status: state(i) }))
    return route.fulfill({ status, json: { rows } })
  })
  await page.route('**/api/users/onboard/bulk/check', (route) => route.fulfill({ json: CHECKED }))

  await choose(page, 'members.xlsx')
  await expect(page.getByRole('alert')).toContainText('save it as CSV first')
  await choose(page)
  await expect(page.getByRole('heading', { name: 'Check before you import' })).toBeVisible()
  await expect(page.getByText('members.csv · 15 rows')).toBeVisible()
  await expect(page.getByRole('row').filter({ hasText: 'Mobile number is not complete' })).toContainText('Lakshmi N')
  await expectSound(page)

  const downloading = page.waitForEvent('download')
  await press(page, 'Download the 2 rows to fix')
  const saved = readFileSync(await (await downloading).path(), 'utf-8')
  expect(saved).toContain('"Lakshmi N","98400 0000","","female","Mobile number is not complete"')
  expect(files).toEqual([])

  await press(page, 'Import 12 members')
  await expect(page.getByRole('alert')).toContainText('10 of 12 are added')
  await expectSound(page)
  await press(page, 'Go on')
  await expect(page.getByRole('heading', { name: '12 members are added' })).toBeVisible()
  await expectSound(page)
  expect(files.map((lines) => lines.length - 1)).toEqual([10, 2, 2])
  expect(files[0].slice(0, 2)).toEqual([
    'full_name,phone,email,gender',
    '"Person ""2"", R","+919840000002","","female"',
  ])
})

test('a file without the columns is explained', async ({ page }) => {
  await open(page, '/members/import')
  await page.route('**/api/users/onboard/bulk/check', (route) =>
    route.fulfill({ status: 422, json: { detail: 'x', code: 'columns_missing' } }),
  )
  await choose(page)
  await expect(page.getByRole('alert')).toContainText('first row must name the columns')
})

test('an older server cannot check, so the present page is offered', async ({ page }) => {
  await open(page, '/members/import')
  await page.route('**/api/users/onboard/bulk/check', (route) => route.fulfill({ status: 405, json: {} }))
  await choose(page)
  await page.getByRole('link', { name: 'Open the present page' }).click()
  await expect(page.getByRole('heading', { name: 'Onboard Members' })).toBeVisible()
})

test('both pages fit in Tamil', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('language', 'ta'))
  await open(page, '/members/add', { 'POST /users/onboard': () => ({ status: 201, body: ADDED }) })
  await expectSound(page)
  await page.locator('input').first().fill('Lakshmi N')
  await page.locator('fieldset button').first().click()
  await page.locator('input[type=tel]').fill('9840011111')
  await page.locator('button[type=submit]').click()
  await expect(page.getByText('first-pass')).toBeVisible()
  await expectSound(page)

  await page.route('**/api/users/onboard/bulk/check', (route) => route.fulfill({ json: CHECKED }))
  await page.goto('/members/import')
  await expectSound(page)
  await choose(page)
  await expect(page.getByRole('table')).toBeVisible()
  await expectSound(page)
})
