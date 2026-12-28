import { expect, test, type Page } from '@playwright/test'
import { expectSound, signIn } from './server'

const ago = (hours: number) => new Date(Date.now() - hours * 3_600_000).toISOString()
const born = (age: number) => `${new Date().getFullYear() - age}-01-01`

const ME = {
  id: 'me',
  user_id: 'user-1',
  status: 'active',
  full_name: 'Priya S',
  date_of_birth: born(27),
  gender: 'female',
  marital_status: 'never_married',
  join_step: 5,
  caste: 'Mudaliar',
  height_cm: 160,
  city: 'Chennai',
  photo_keys: ['me.jpg'],
  horoscope_key: null,
}
const HIM = {
  ...ME,
  id: 'p1',
  user_id: 'u1',
  full_name: 'Karthik R',
  date_of_birth: born(31),
  gender: 'male',
  height_cm: 175,
  profession: 'Engineer',
  qualification: 'bachelor',
  dhosam: 'none',
  photo_keys: ['a.jpg', 'b.jpg'],
  mobile: null,
  professional_visible: true,
  family_visible: false,
  birth_visible: true,
  photo_visible: true,
  horoscope_visible: true,
}
const FIT = [
  { choice: 'age', fits: true },
  { choice: 'height', fits: true },
  { choice: 'education', fits: true },
  { choice: 'community', fits: true },
  { choice: 'lives_in', fits: false },
  { choice: 'star', fits: null },
]
const PICTURE_URL = 'http://localhost:4173/api/picture'
const match = (id: string, name: string, change = {}) => ({
  profile: { ...HIM, id, full_name: name },
  photo_url: PICTURE_URL,
  fit: FIT,
  interest: null,
  saved: false,
  ...change,
})
const KARTHIK = match('p1', 'Karthik R')
const VIGNESH = match('p2', 'Vignesh S', {
  photo_url: null,
  interest: { id: 'i2', sent: true, status: 'shortlisted', note: null, created_at: ago(50) },
})
const FROM_ARUN = { id: 'i3', sent: false, status: 'shortlisted', note: 'We would be glad to talk.', created_at: ago(75) }
const ARUN = match('p3', 'Arun M', { interest: FROM_ARUN })
const PAGE = { items: [KARTHIK, VIGNESH, ARUN], total: 48, page: 1, size: 20, pages: 3, caste_missing: false, wider_ages: null }
const ANSWERS = {
  'GET /profiles/me': ME,
  'GET /matches': PAGE,
  'GET /matches/p1': KARTHIK,
  'GET /matches/p2': VIGNESH,
  'GET /matches/p3': ARUN,
  'GET /matches/allowance': { has_plan: true, left: 7 },
  'GET /saved': [{ ...KARTHIK, saved: true, saved_at: ago(30) }],
  'GET /profiles/p1/preferences': { age_min: 25, age_max: 30, height_min_cm: null, height_max_cm: null, marital_statuses: ['never_married'], qualifications: [], current_locations: ['Chennai'], castes: [], dhosam: [], rashi: [], star: [] },
  'GET /tenant/payment-info': { tenant_name: 'Sample Matrimony Centre' },
  'GET /files/presign-get': { url: PICTURE_URL },
}
const PICTURE = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')

const gone = () => ({ status: 404, body: { detail: 'Not Found' } })
const heading = (page: Page, name: string | RegExp, level = 1) => page.getByRole('heading', { name, level })
const press = (page: Page, name: string) => page.getByRole('button', { name, exact: true }).click()
const isWide = (page: Page) => page.viewportSize()!.width > 960

async function open(page: Page, path: string, answers: Parameters<typeof signIn>[2] = {}) {
  await page.addInitScript(() => localStorage.getItem('language') ?? localStorage.setItem('language', 'en'))
  await signIn(page, 'member', { ...ANSWERS, ...answers })
  await page.route('**/api/picture', (route) => route.fulfill({ contentType: 'image/png', body: PICTURE }))
  await page.goto(path)
}

/** The questions put to the server for the list. */
function asked(page: Page): URLSearchParams[] {
  const all: URLSearchParams[] = []
  page.on('request', (request) => {
    const url = new URL(request.url())
    if (url.pathname === '/api/matches') all.push(url.searchParams)
  })
  return all
}

test('home shows who waits, the best matches and what is missing', async ({ page }) => {
  await open(page, '/dashboard', {
    'GET /shortlists/received-interests': {
      items: [{ created_at: ago(5) }, { created_at: ago(75) }],
      total: 2,
      page: 1,
      size: 100,
      pages: 1,
    },
  })
  await expect(page).toHaveURL('/home')
  await expect(heading(page, /^Good .*, Priya$/)).toBeVisible()
  await expect(page.getByText('Sample Matrimony Centre')).toBeVisible()
  await expect(page.getByText('The oldest came 3 days ago')).toBeVisible()
  await expect(page.getByRole('link', { name: /Karthik R, 31/ })).toContainText('Fits 4 of your 6 choices')
  await expect(heading(page, 'Add your horoscope', 2)).toBeVisible()
  await expect(page.getByRole('link', { name: 'Add now' })).toBeVisible()
  await expectSound(page)

  await page.getByRole('link', { name: /2 families are waiting/ }).click()
  await expect(page).toHaveURL('/my-interests')
  await expect(page.getByRole('tab', { name: /Received/ })).toHaveAttribute('aria-selected', 'true')
})

test('a profile opens from the list, beside it on a computer', async ({ page }) => {
  await open(page, '/profiles')
  await expect(page.getByText('48 profiles')).toBeVisible()
  await expect(page.getByRole('link', { name: /Vignesh S/ })).toContainText('Interest sent 2 days ago')
  await expect(page.getByRole('article', { name: 'Karthik R' })).toHaveCount(isWide(page) ? 1 : 0)
  await expectSound(page)

  await page.getByRole('link', { name: /Karthik R/ }).click()
  await expect(page).toHaveURL('/profiles/p1')
  await expect(page.getByRole('link', { name: /Vignesh S/ })).toHaveCount(isWide(page) ? 1 : 0)
  const profile = page.getByRole('article', { name: 'Karthik R' })
  await expect(profile).toContainText('Engineer · Chennai · 175 cm')
  await expect(profile).toContainText('Does not fit: Lives in (Chennai)')
  await expect(profile).toContainText('Not shown by the family: Star')
  await expect(profile).toContainText('with the other details that this family keeps private')
  await expect(profile.getByRole('button', { name: 'Send interest' })).toBeInViewport({ ratio: 0.99 })
  await expectSound(page)

  await profile.getByRole('button', { name: 'Show', exact: true }).click()
  await expect(profile).toContainText('25 to 30')
})

test('filters, order and search are in the address, and "back" keeps them', async ({ page }) => {
  const questions = asked(page)
  await open(page, '/profiles')
  await press(page, 'Filters')
  const dialog = page.getByRole('dialog', { name: 'Filters' })
  await dialog.getByLabel('Age from').selectOption('27')
  await dialog.getByRole('button', { name: 'Divorced', exact: true }).click()
  await dialog.getByRole('button', { name: 'Widowed', exact: true }).click()
  await dialog.getByLabel('Lives in').fill('Chennai, Salem')
  await dialog.getByRole('button', { name: 'With photo' }).click()
  await expectSound(page)
  await press(page, 'Show profiles')

  await expect(page.getByRole('button', { name: 'Filters (6)' })).toBeVisible()
  const last = () => questions[questions.length - 1]
  await expect.poll(() => last().getAll('marital')).toEqual(['divorced', 'widowed'])
  expect(last().getAll('lives_in')).toEqual(['Chennai', 'Salem'])
  expect(last().get('age_min')).toBe('27')
  expect(last().get('with_photo')).toBe('true')
  await expectSound(page)

  await press(page, 'Remove the filter Salem')
  await press(page, 'Best fit first')
  await page.getByText('Newest first').click()
  await page.getByLabel('Search').fill('kar')
  await expect(page).toHaveURL(/search=kar/)
  await expect(page).toHaveURL(/sort=newest/)
  await press(page, 'Next')
  await expect(page).toHaveURL(/page=2/)

  await page.getByRole('link', { name: /Arun M/ }).click()
  await expect(page).toHaveURL(/profiles\/p3\?.*search=kar/)
  if (!isWide(page)) await page.getByRole('main').getByRole('link', { name: 'Matches' }).click()
  else await page.goBack()
  await expect(page).toHaveURL(/profiles\?.*search=kar.*page=2/)
  await expect(page.getByRole('button', { name: 'Filters (5)' })).toBeVisible()
})

test('when nobody fits, a wider age helps', async ({ page }) => {
  const questions = asked(page)
  await open(page, '/profiles?age_min=27&age_max=32', {
    'GET /matches': { ...PAGE, items: [], total: 0, pages: 0, wider_ages: { age_min: 25, age_max: 34, more: 14 } },
  })
  await expect(heading(page, 'No profiles fit all your choices', 2)).toBeVisible()
  await expect(page.getByText('would show 14 more')).toBeVisible()
  await expectSound(page)
  await press(page, 'Change age: 25 to 34')
  await expect(page).toHaveURL('/profiles?age_min=25&age_max=34')
  await expect.poll(() => questions[questions.length - 1].get('age_max')).toBe('34')
})

test('an interest is sent once, with a note', async ({ page }) => {
  let sent: any = null
  await open(page, '/profiles/p1', {
    'GET /matches/p1': () => ({
      status: 200,
      body: sent
        ? { ...KARTHIK, interest: { id: 'i1', sent: true, status: 'shortlisted', note: sent.note, created_at: ago(0) } }
        : KARTHIK,
    }),
    'POST /shortlists/': (body) => {
      sent = body
      return { status: 201, body: {} }
    },
  })
  await press(page, 'Send interest')
  const dialog = page.getByRole('dialog', { name: 'Send interest to Karthik R?' })
  await expect(dialog).toContainText('You have 7 interests left on your plan.')
  await expectSound(page)
  await dialog.getByLabel('Add a short note (optional)').fill('We liked your profile.')
  await dialog.getByRole('button', { name: 'Send interest' }).click()
  await expect(page.getByText('Waiting for their answer')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Send interest' })).toHaveCount(0)
  expect(sent).toEqual({ to_profile_id: 'p1', note: 'We liked your profile.' })
})

test('without a plan, the plans are shown', async ({ page }) => {
  // This server does not say it in advance.
  await open(page, '/profiles/p1', {
    'GET /matches/allowance': gone,
    'POST /shortlists/': () => ({ status: 403, body: { detail: 'No plan', code: 'plan_required' } }),
  })
  await press(page, 'Send interest')
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: 'Send interest' }).click()
  await expect(dialog).toContainText('You need a plan to send interests.')
  await dialog.getByRole('button', { name: 'See the plans' }).click()
  await expect(page).toHaveURL('/membership')
})

test('a family that wrote is answered, and then has a phone number', async ({ page }) => {
  let accepted = false
  await open(page, '/profiles/p3', {
    'GET /matches/p3': () => ({
      status: 200,
      body: accepted
        ? { ...ARUN, profile: { ...ARUN.profile, mobile: '+919876543210' }, interest: { ...FROM_ARUN, status: 'accepted' } }
        : ARUN,
    }),
    'PATCH /shortlists/i3': () => {
      accepted = true
      return { status: 200, body: {} }
    },
  })
  await expect(page.getByText('We would be glad to talk.')).toBeVisible()
  await expectSound(page)
  await press(page, 'Accept')
  await expect(page.getByRole('link', { name: 'Call +919876543210' })).toHaveAttribute('href', 'tel:+919876543210')
  await expect(page.getByRole('link', { name: 'WhatsApp' })).toHaveAttribute('href', 'https://wa.me/919876543210')
  await expectSound(page)
})

test('a profile is saved for oneself', async ({ page }) => {
  const calls: string[] = []
  const done = (name: string) => () => {
    calls.push(name)
    return { status: 204 }
  }
  await open(page, '/profiles/p1', { 'PUT /saved/p1': done('put'), 'DELETE /saved/p1': done('delete') })
  await press(page, 'Save')
  await expect(page.getByRole('button', { name: 'Saved', exact: true })).toHaveAttribute('aria-pressed', 'true')
  await press(page, 'Saved')
  await expect(page.getByRole('button', { name: 'Save', exact: true })).toBeVisible()
  expect(calls).toEqual(['put', 'delete'])

  await page.goto('/profiles')
  await page.getByRole('link', { name: 'Saved', exact: true }).click()
  await expect(page.getByText('Only you can see this list.')).toBeVisible()
  await expect(page.getByRole('link', { name: /Karthik R/ })).toContainText('Saved 1 day ago')
  await expectSound(page)
})

test('a profile is reported and blocked', async ({ page }) => {
  const sent: object[] = []
  const take = (body: object) => {
    sent.push(body)
    return { status: 201, body: {} }
  }
  await open(page, '/profiles/p1', { 'POST /safety/reports': take, 'POST /safety/blocks': take })
  await press(page, 'Report this profile')
  await page.getByText('They ask for money').click()
  await expectSound(page)
  await press(page, 'Send')
  await expect(page.getByRole('button', { name: 'Reported to your centre' })).toBeDisabled()
  await press(page, 'Block this profile')
  await page.getByRole('dialog').getByRole('button', { name: 'Block this profile' }).click()
  await expect(page).toHaveURL('/profiles')
  expect(sent).toEqual([{ profile_id: 'p1', reason: 'asks_for_money', details: null }, { profile_id: 'p1' }])
})

test('who waits for approval is told so', async ({ page }) => {
  const questions = asked(page)
  await open(page, '/profiles', { 'GET /profiles/me': { ...ME, status: 'pending' } })
  await expect(page.getByText('Until then, other members cannot see you')).toBeVisible()
  await page.getByRole('link', { name: 'Home', exact: true }).click()
  await expect(page.getByText('Until then, other members cannot see you')).toBeVisible()
  await expectSound(page)
  expect(questions).toHaveLength(0)
})

test('a lost connection is said', async ({ page, context }) => {
  await open(page, '/profiles')
  await expect(page.getByText('48 profiles')).toBeVisible()
  await context.setOffline(true)
  await expect(page.getByText('You are offline')).toBeVisible()
  await expect(page.getByText('48 profiles')).toBeVisible()
  await context.setOffline(false)
  await expect(page.getByText('You are offline')).toHaveCount(0)
})

test('a hidden profile says so', async ({ page }) => {
  await open(page, '/profiles/p9', { 'GET /matches/p9': gone, 'GET /profiles/p9': gone })
  await expect(page.getByText('This profile is not shown any more.')).toBeVisible()
})

test('older servers still show and connect people', async ({ page }) => {
  await open(page, '/profiles', {
    'GET /matches': gone,
    'GET /matches/p1': gone,
    'GET /matches/allowance': gone,
    'GET /profiles/': { items: [HIM], total: 1, page: 1, size: 20, pages: 1 },
    'GET /profiles/p1': HIM,
    'GET /shortlists/sent': { items: [{ id: 'i1', to_profile_id: 'p1', status: 'shortlisted', note: null, created_at: ago(50) }], total: 1 },
  })
  await expect(page.getByRole('link', { name: /Karthik R/ })).toContainText('Interest sent 2 days ago')
  await expect(page.getByRole('button', { name: 'Filters' })).toHaveCount(0)
  await page.getByRole('link', { name: /Karthik R/ }).click()
  await expect(page.getByText('Waiting for their answer')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Save', exact: true })).toHaveCount(0)
})

test('these pages are only for members', async ({ page }) => {
  await signIn(page, 'admin')
  for (const [path, own] of [['/home', '/today'], ['/profiles', '/members'], ['/profiles/p1', '/members/p1'], ['/my-interests', '/admin/shortlists'], ['/my-interests/p1', '/members/p1'], ['/messages', '/today']]) {
    await page.goto(path)
    await expect(page).toHaveURL(own)
  }
  await signIn(page, 'super_admin')
  for (const path of ['/home', '/profiles', '/profiles/p1', '/my-interests', '/messages']) {
    await page.goto(path)
    await expect(page).toHaveURL('/dashboard')
  }
})

test('every page fits in Tamil', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('language', 'ta'))
  for (const path of ['/home', '/profiles?age_min=27&marital=divorced', '/profiles/p1', '/profiles/p2', '/profiles/p3']) {
    await open(page, path)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByRole('progressbar')).toHaveCount(0)
    await expectSound(page)
  }
})
