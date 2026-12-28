import { readFileSync } from 'node:fs'
import AxeBuilder from '@axe-core/playwright'
import { expect, type Page } from '@playwright/test'

export type Role = 'member' | 'admin' | 'super_admin'

/** An answer from the pretend server: a value, or a status with a body. */
type Answer = object | ((body: any) => { status: number; body?: object })

const empty = { items: [], total: 0, page: 1, size: 20, pages: 1 }

// The site's real letters, because Tamil ones are wider than most others.
const LETTERS = ['latin', 'tamil']
  .map((part) => {
    const file = `node_modules/@fontsource-variable/anek-tamil/files/anek-tamil-${part}-wght-normal.woff2`
    const range = part === 'tamil' ? 'U+0964-0965,U+0B82-0BFA,U+200C-200D,U+20B9,U+25CC' : 'U+0000-00FF,U+2000-206F'
    return `@font-face {
      font-family: 'Anek Tamil';
      font-weight: 100 800;
      src: url(data:font/woff2;base64,${readFileSync(file, 'base64')});
      unicode-range: ${range};
    }`
  })
  .join('')

/**
 * Plays the server. Give it only the addresses that a test is about, as
 * "METHOD /path". Everything else gets an empty list, and no request leaves
 * this computer.
 */
export async function serve(page: Page, answers: Record<string, Answer> = {}) {
  await page.route('**/*', (route) => {
    const url = new URL(route.request().url())
    if (url.hostname === 'fonts.googleapis.com') {
      return route.fulfill({ contentType: 'text/css', body: LETTERS })
    }
    if (url.hostname !== 'localhost') return route.abort()
    if (!url.pathname.startsWith('/api/')) return route.continue()

    const path = url.pathname.slice('/api'.length)
    const answer = answers[`${route.request().method()} ${path}`]
    if (typeof answer === 'function') {
      const { status, body } = answer(route.request().postDataJSON())
      return route.fulfill({ status, json: body })
    }
    return route.fulfill({ json: answer ?? empty })
  })
}

/**
 * Plays Firebase, which sends the SMS and checks the code. Only CODE is right.
 * Call it after `serve`. Returns the numbers that a code was sent to.
 */
export async function playFirebase(page: Page) {
  const asked: string[] = []
  await page.route('https://www.google.com/recaptcha/**', (route) => {
    const ready = new URL(route.request().url()).searchParams.get('onload')
    return route.fulfill({
      contentType: 'text/javascript',
      body: `
        const shown = []
        window.grecaptcha = {
          render: (_box, options) => shown.push(options) - 1,
          execute: (id) => { setTimeout(() => shown[id].callback('person')); return Promise.resolve('person') },
          getResponse: () => '', reset: () => {}, ready: (work) => work(),
        }
        window[${JSON.stringify(ready)}]?.()`,
    })
  })
  await page.route('https://identitytoolkit.googleapis.com/**', (route) => {
    const url = route.request().url()
    const body = route.request().postDataJSON()
    if (url.includes(':sendVerificationCode')) {
      asked.push(body.phoneNumber)
      return route.fulfill({ json: { sessionInfo: 'session' } })
    }
    if (url.includes(':signInWithPhoneNumber')) {
      if (body.code === CODE) return route.fulfill({ json: { idToken: PROOF, refreshToken: 'r', expiresIn: '3600', localId: 'f1' } })
      return route.fulfill({ status: 400, json: { error: { code: 400, message: 'INVALID_CODE' } } })
    }
    if (url.includes(':lookup')) return route.fulfill({ json: { users: [{ localId: 'f1' }] } })
    return route.fulfill({ json: { recaptchaSiteKey: 'key' } })
  })
  return asked
}

export const CODE = '482913'
const part = (value: object) => Buffer.from(JSON.stringify(value)).toString('base64url')
/** A token of the kind that Firebase gives for a phone. */
export const PROOF = `${part({ alg: 'none' })}.${part({ sub: 'f1', iat: 1, exp: 4102444800 })}.x`

/** Opens the site as someone who has signed in before. */
export async function signIn(page: Page, role: Role, answers: Record<string, Answer> = {}) {
  await serve(page, {
    'GET /users/me': {
      id: 'user-1',
      email: 'priya@example.com',
      full_name: 'Priya S',
      role,
      is_active: true,
      tenant_id: role === 'super_admin' ? null : 'centre-1',
    },
    ...answers,
  })
  await page.addInitScript(() => {
    localStorage.setItem('access_token', 'test')
    localStorage.setItem('refresh_token', 'test')
  })
}

/** Nothing may be cut off sideways, and no serious accessibility problem may remain. */
export async function expectSound(page: Page) {
  await page.evaluate(() => document.fonts.ready.then(() => undefined))
  // Whatever still fades in has too little contrast. It starts a frame later.
  await page.evaluate(
    () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))),
  )
  await page.waitForFunction(() =>
    document
      .getAnimations()
      .every((a) => a.playState !== 'running' || a.effect?.getTiming().iterations === Infinity),
  )
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  )
  expect(overflow, 'the page scrolls sideways').toBeLessThanOrEqual(0)

  const { violations } = await new AxeBuilder({ page }).analyze()
  const serious = violations
    .filter((v) => v.impact === 'serious' || v.impact === 'critical')
    .map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(', ')}`)
  expect(serious).toEqual([])
}
