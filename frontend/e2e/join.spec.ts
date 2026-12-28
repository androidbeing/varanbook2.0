import { expect, test, type Page } from '@playwright/test'
import { CODE, expectSound, playFirebase, PROOF, serve, signIn } from './server'

const CENTRE = {
  name: 'Sample Matrimony Centre',
  slug: 'sample',
  logo_key: null,
  self_registration_enabled: true,
  phone_otp_enabled: true,
  code_only_joining: true,
}
const TOKENS = { access_token: 'a', refresh_token: 'r', token_type: 'bearer', expires_in: 900 }
const NEW = {
  id: 'profile-1',
  status: 'pending',
  join_step: 0,
  filled_for: null,
  gender: null,
  date_of_birth: null,
  marital_status: 'never_married',
  photo_visible: false,
  photos_centre_only: false,
  photo_keys: null,
}

/** A server that remembers the profile, and lets a test cut the connection. */
function memory(start: Record<string, unknown> = {}) {
  const kept = { profile: { ...NEW, ...start } as Record<string, any>, wishes: null as any }
  const sent: Record<string, any>[] = []
  const server = { online: true }
  const answers = {
    'GET /profiles/me': () => ({ status: 200, body: kept.profile }),
    'PATCH /profiles/me': (body: any) => {
      if (!server.online) return { status: 503 }
      sent.push(body)
      Object.assign(kept.profile, body)
      return { status: 200, body: kept.profile }
    },
    'GET /profiles/profile-1/preferences': () => ({ status: 200, body: kept.wishes }),
    'PUT /profiles/profile-1/preferences': (body: any) => {
      kept.wishes = body
      return { status: 200, body }
    },
    'GET /castes/': ['Mudaliar', 'Nadar'],
    'GET /tenant/payment-info': { tenant_name: CENTRE.name, contact_number: '+914412345678' },
  }
  return { kept, sent, server, answers }
}

const speakEnglish = (page: Page) =>
  page.addInitScript(() => localStorage.getItem('language') ?? localStorage.setItem('language', 'en'))
const speakTamil = (page: Page) => page.addInitScript(() => localStorage.setItem('language', 'ta'))
const press = (page: Page, name: string) => page.getByRole('button', { name, exact: true }).click()
const typeCode = async (page: Page, code: string) => {
  await page.getByLabel('Digit 1').click()
  await page.keyboard.type(code)
}

test('someone joins from the link and finishes the five steps', async ({ page }) => {
  const { kept, sent, answers } = memory()
  let joined: any
  await serve(page, {
    ...answers,
    'GET /public/tenant/sample': CENTRE,
    'POST /public/register/sample': (body) => {
      joined = body
      return { status: 201, body: { id: 'user-1' } }
    },
    'POST /auth/login-otp': TOKENS,
    'GET /users/me': { id: 'user-1', full_name: 'Priya S', role: 'member', tenant_id: 'centre-1' },
  })
  const asked = await playFirebase(page)

  await page.goto('/join/sample')
  await page.getByText('English').click()
  await press(page, 'Continue')

  await expect(page.getByText(CENTRE.name)).toBeVisible()
  await press(page, 'Send code')
  await expect(page.getByText('Please tick this to join')).toBeVisible()
  await expectSound(page)
  await page.getByLabel('Full name of the bride or groom').fill('Priya S')
  await page.getByLabel('Mobile number').fill('98765 43210')
  await page.getByLabel('I agree').check()
  await press(page, 'Send code')

  await expect(page.getByText('Sent by SMS to +919876543210')).toBeVisible()
  expect(asked).toEqual(['+919876543210'])
  await expectSound(page)
  await typeCode(page, '111111')
  await expect(page.getByRole('alert')).toContainText('That code does not match')
  expect(joined).toBeUndefined()
  await typeCode(page, CODE)
  await press(page, 'Continue')

  await expect(page).toHaveURL('/profile-steps/1')
  expect(joined).toEqual({
    full_name: 'Priya S',
    phone: '+919876543210',
    phone_firebase_token: PROOF,
    join_step: 0,
  })

  // Step 1. A daughter is a woman, so the gender follows.
  await press(page, 'Save and continue')
  await expect(page.getByText('Please add the date of birth')).toBeVisible()
  await press(page, 'My daughter')
  await expect(page.getByRole('button', { name: 'Female' })).toHaveAttribute('aria-pressed', 'true')
  await page.getByLabel('Date of birth').fill('2020-01-01')
  await expect(page.getByText('must be 18 or older')).toBeVisible()
  await page.getByLabel('Date of birth').fill('1999-03-14')
  await page.getByLabel('Height').selectOption({ label: '162 cm (5 ft 4 in)' })
  await expect(page.getByRole('status')).toHaveText('Saved')
  await expectSound(page)
  await press(page, 'Save and continue')

  await expect(page).toHaveURL('/profile-steps/2')
  await page.getByLabel('Community').selectOption('Nadar')
  await page.getByLabel('Raasi').selectOption('Kanni')
  await page.getByLabel('Birth time', { exact: true }).fill('06:40')
  await page.getByLabel('Birth place').fill('Madurai')
  await expectSound(page)
  await press(page, 'Save and continue')

  await expect(page).toHaveURL('/profile-steps/3')
  await page.getByLabel('Education').selectOption('Bachelor’s degree')
  await page.getByLabel('Lives in').fill('Chennai, Tamil Nadu')
  await expectSound(page)
  await press(page, 'Save and continue')

  await expect(page).toHaveURL('/profile-steps/4')
  await page.getByLabel('Only the centre').check()
  await expectSound(page)
  await press(page, 'Save and continue')

  await expect(page).toHaveURL('/profile-steps/5')
  await page.getByLabel('Age from').selectOption('32')
  await page.getByLabel('Age to').selectOption('27')
  await expect(page.getByLabel('Age from')).toHaveValue('27')
  await press(page, 'Same as mine')
  await page.getByLabel('Lives in').fill('Bengaluru, Chennai')
  await expectSound(page)
  await press(page, 'Send to my centre')

  await expect(page.getByRole('heading', { name: 'Your profile is with the centre' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Contact my centre' })).toHaveAttribute('href', 'tel:+914412345678')
  await expectSound(page)

  expect(kept.profile).toMatchObject({
    filled_for: 'daughter',
    gender: 'female',
    date_of_birth: '1999-03-14',
    height_cm: 162,
    caste: 'Nadar',
    rashi: 'kanya',
    time_of_birth: '06:40',
    birth_place: 'Madurai',
    qualification: 'bachelor',
    city: 'Chennai',
    state: 'Tamil Nadu',
    photo_visible: false,
    photos_centre_only: true,
    join_step: 5,
  })
  expect(kept.wishes).toMatchObject({
    age_min: 27,
    age_max: 27,
    castes: ['Nadar'],
    current_locations: ['Bengaluru', 'Chennai'],
  })
  // The date of a child was never sent.
  expect(sent.some((part) => part.date_of_birth === '2020-01-01')).toBe(false)
})

test('a server that wants a password still works', async ({ page }) => {
  await speakEnglish(page)
  const { answers } = memory({ join_step: undefined })
  let joined: any
  await serve(page, {
    ...answers,
    'GET /public/tenant/sample': { ...CENTRE, phone_otp_enabled: false, code_only_joining: undefined },
    'POST /public/register/sample': (body) => {
      joined = body
      return { status: 201, body: {} }
    },
    'POST /auth/login': TOKENS,
    'GET /users/me': { id: 'user-1', role: 'member' },
  })
  await page.goto('/join/sample')
  await page.getByLabel('Full name').fill('Priya S')
  await page.getByLabel('Mobile number').fill('9876543210')
  await page.getByLabel('Email').fill('priya@example.com')
  await page.getByLabel('Choose a password').fill('weak')
  await page.getByLabel('I agree').check()
  await press(page, 'Continue')
  await expect(page.getByText('At least 8 characters')).toBeVisible()
  await page.getByLabel('Choose a password').fill('Good#1234')
  await press(page, 'Female')
  await press(page, 'Continue')
  await expect(page).toHaveURL('/profile-steps/1')
  expect(joined).toMatchObject({ gender: 'female', password: 'Good#1234', email: 'priya@example.com' })
})

for (const [why, answer, text] of [
  ['closed', { ...CENTRE, self_registration_enabled: false }, 'This centre adds its members itself'],
  ['unknown', () => ({ status: 404 }), 'We do not know this centre'],
] as const) {
  test(`a link to a centre that is ${why} says so`, async ({ page }) => {
    await speakEnglish(page)
    await serve(page, { 'GET /public/tenant/sample': answer })
    await page.goto('/join/sample')
    await expect(page.getByRole('heading', { name: text })).toBeVisible()
    await expectSound(page)
  })
}

test('a number that has an account is led to sign in', async ({ page }) => {
  await speakEnglish(page)
  await serve(page, {
    'GET /public/tenant/sample': CENTRE,
    'POST /public/register/sample': () => ({ status: 409 }),
  })
  await playFirebase(page)
  await page.goto('/join/sample')
  await page.getByLabel('Full name').fill('Priya S')
  await page.getByLabel('Mobile number').fill('9876543210')
  await page.getByLabel('I agree').check()
  await press(page, 'Send code')
  await typeCode(page, CODE)
  await expect(page.getByRole('alert')).toContainText('already has an account')
  await page.getByRole('link', { name: 'Sign in' }).click()
  await expect(page).toHaveURL('/login')
})

test('a pasted link opens the centre', async ({ page }) => {
  await speakEnglish(page)
  await serve(page, { 'GET /public/tenant/sample': CENTRE })
  await page.goto('/join')
  await expectSound(page)
  await press(page, 'I have a link or code from my centre')
  await page.getByLabel('Link or code').fill('https://varanbook.in/join/Sample/')
  await press(page, 'Continue')
  await expect(page).toHaveURL('/join/sample')
})

test('signing in by phone goes on where the person stopped', async ({ page }) => {
  await speakEnglish(page)
  const { answers } = memory({ join_step: 2, gender: 'female', date_of_birth: '1999-03-14' })
  await serve(page, {
    ...answers,
    'POST /auth/login-otp': TOKENS,
    'GET /users/me': { id: 'user-1', role: 'member' },
  })
  await playFirebase(page)
  await page.goto('/login')
  await expectSound(page)
  await page.getByLabel('Mobile number').fill('9876543210')
  await press(page, 'Send code')
  await typeCode(page, CODE)
  await expect(page).toHaveURL('/profile-steps/3')
})

test('staff sign in by email', async ({ page }) => {
  await speakEnglish(page)
  let right = false
  await serve(page, {
    'POST /auth/login': () => (right ? { status: 200, body: TOKENS } : { status: 401 }),
    'GET /users/me': { id: 'user-2', role: 'admin', full_name: 'Meena', tenant_id: 'centre-1' },
  })
  await page.goto('/login')
  await press(page, 'Use email and password')
  await page.getByLabel('Email').fill('staff@example.com')
  await page.getByLabel('Password').fill('Good#1234')
  await press(page, 'Sign in')
  await expect(page.getByRole('alert')).toHaveText('The email or password is not right.')
  await expectSound(page)
  right = true
  await press(page, 'Sign in')
  await expect(page).toHaveURL('/dashboard')
})

test('a finished member goes to the home page', async ({ page }) => {
  await signIn(page, 'member', memory({ join_step: 5, status: 'active' }).answers)
  await page.goto('/')
  await expect(page).toHaveURL('/dashboard')
})

test('nothing typed is lost with the connection', async ({ page }) => {
  await speakEnglish(page)
  const { kept, server, answers } = memory({ join_step: 2, gender: 'female', date_of_birth: '1999-03-14' })
  await signIn(page, 'member', answers)
  await page.goto('/profile-steps/3')
  server.online = false
  await page.getByLabel('Work', { exact: true }).fill('Teacher')
  await expect(page.getByRole('status')).toContainText('kept on this device')
  await expectSound(page)

  await page.reload()
  await expect(page.getByLabel('Work', { exact: true })).toHaveValue('Teacher')
  server.online = true
  await page.evaluate(() => window.dispatchEvent(new Event('online')))
  await expect(page.getByRole('status')).toHaveText('Saved')
  expect(kept.profile.profession).toBe('Teacher')
  expect(await page.evaluate(() => Object.keys(localStorage).filter((k) => k.startsWith('unsaved')))).toEqual([])
})

test('a photo and a horoscope are added', async ({ page }) => {
  await speakEnglish(page)
  const { kept, answers } = memory({
    gender: 'female', date_of_birth: '1999-03-14', time_of_birth: '06:40:00', birth_place: 'Madurai',
  })
  let agreed: any
  await signIn(page, 'member', {
    ...answers,
    'POST /files/presign': { upload_url: 'http://localhost:4173/api/store', object_key: 'profile_photo/1' },
    'GET /files/presign-get': { url: '/logo.png' },
    'POST /profiles/me/horoscope': (body) => {
      agreed = body
      return { status: 200, body: { ...kept.profile, horoscope_key: 'h' } }
    },
  })
  await page.route('**/api/store', (route) => route.fulfill({ status: 200 }))
  await page.goto('/profile-steps/4')
  await page.locator('input[type=file]').setInputFiles({ name: 'a.jpg', mimeType: 'image/jpeg', buffer: Buffer.from('x') })
  await expect(page.getByRole('img', { name: 'Photo 1' })).toBeVisible()
  await press(page, 'Remove photo 1')
  await expect(page.getByRole('img', { name: 'Photo 1' })).toBeHidden()

  await page.goto('/profile-steps/2')
  await press(page, 'Create')
  await expect(page.getByText('to a horoscope service. Do you agree?')).toBeVisible()
  expect(agreed).toBeUndefined()
  await press(page, 'I agree, create it')
  await expect(page.getByText('Your horoscope is added')).toBeVisible()
  expect(agreed).toEqual({ consent: true })
})

test('an older server is not asked to hide photos from accepted people', async ({ page }) => {
  await speakEnglish(page)
  const { answers } = memory({ photos_centre_only: undefined })
  await signIn(page, 'member', answers)
  await page.goto('/profile-steps/4')
  await expect(page.getByLabel('Only people I accept')).toBeChecked()
  await expect(page.getByLabel('Only the centre')).toBeHidden()
})

test('every page fits in Tamil', async ({ page }) => {
  await speakTamil(page)
  await signIn(page, 'member', memory().answers)
  for (const step of [1, 2, 3, 4, 5]) {
    await page.goto(`/profile-steps/${step}`)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByRole('button', { name: 'சேமித்துத் தொடரவும்' }).or(page.getByRole('button', { name: 'என் மையத்துக்கு அனுப்பு' }))).toBeVisible()
    await expectSound(page)
  }
  await page.goto('/profile-sent')
  await expectSound(page)
})

test('the pages before signing in fit in Tamil', async ({ page }) => {
  await speakTamil(page)
  await serve(page, { 'GET /public/tenant/sample': CENTRE })
  await playFirebase(page)
  for (const address of ['/join', '/login', '/join/sample']) {
    await page.goto(address)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expectSound(page)
  }
})
