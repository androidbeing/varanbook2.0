import AxeBuilder from '@axe-core/playwright'
import { expect, type Page } from '@playwright/test'

export type Role = 'member' | 'admin' | 'super_admin'

/** An answer from the pretend server: a value, or a status with a body. */
type Answer = object | ((body: any) => { status: number; body?: object })

const empty = { items: [], total: 0, page: 1, size: 20, pages: 1 }

/**
 * Plays the server. Give it only the addresses that a test is about, as
 * "METHOD /path". Everything else gets an empty list, and no request leaves
 * this computer.
 */
export async function serve(page: Page, answers: Record<string, Answer> = {}) {
  await page.route('**/*', (route) => {
    const url = new URL(route.request().url())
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
