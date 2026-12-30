import { expect, test } from '@playwright/test'
import en from '../src/locales/en.json' with { type: 'json' }
import ta from '../src/locales/ta.json' with { type: 'json' }
import { expectSound, signIn, type Role } from './server'

const menus: Record<Role, string[]> = {
  member: ['Home', 'Matches', 'Interests', 'Profile'],
  admin: ['Today', 'Members', 'Interests', 'Payments', 'Reports', 'Settings'],
  super_admin: ['Overview', 'Centres', 'Plans', 'Activity'],
}

for (const [role, items] of Object.entries(menus) as [Role, string[]][]) {
  test(`${role} sees their own menu`, async ({ page }) => {
    await signIn(page, role)
    await page.goto('/change-password')
    const menu = page.getByRole('navigation', { name: 'Main menu' })
    await expect(menu.getByRole('link')).toHaveText(items)
    await expectSound(page)
  })
}

test('members get a bottom menu, except on a computer', async ({ page }, info) => {
  await signIn(page, 'member')
  await page.goto('/change-password')
  const box = (await page.getByRole('navigation').boundingBox())!
  const height = page.viewportSize()!.height
  expect(box.y > height / 2).toBe(info.project.name !== 'desktop')
})

test('the open page is marked, and in view', async ({ page }) => {
  await signIn(page, 'admin')
  await page.goto('/admin/profile')
  const settings = page.getByRole('link', { name: 'Settings' })
  await expect(settings).toHaveAttribute('aria-current', 'page')
  await expect(settings).toBeInViewport({ ratio: 0.99 })
})

test('the menu moves between pages', async ({ page }) => {
  await signIn(page, 'member')
  await page.goto('/change-password')
  await page.getByRole('link', { name: 'Interests' }).click()
  await expect(page).toHaveURL('/my-interests')
})

test('the language is changed once and remembered', async ({ page }) => {
  await signIn(page, 'member')
  await page.goto('/change-password')
  await page.getByRole('button', { name: 'Your account' }).click()
  await page.getByText('தமிழ்').click()
  await expect(page.getByRole('link', { name: ta.nav.matches })).toBeVisible()

  await page.reload()
  await expect(page.getByRole('heading', { name: ta.password.title })).toBeVisible()
  await expect(page.locator('html')).toHaveAttribute('lang', 'ta')
  await expectSound(page)
})

test('staff menu fits in Tamil', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('language', 'ta'))
  await signIn(page, 'admin')
  await page.goto('/change-password')
  await expect(page.getByRole('link', { name: ta.nav.today })).toBeVisible()
  await expectSound(page)
})

test('signing out clears the session', async ({ page }) => {
  await signIn(page, 'member')
  await page.goto('/change-password')
  await page.getByRole('button', { name: 'Your account' }).click()
  await page.getByText('Sign out').click()
  await expect(page).toHaveURL('/login')
  expect(await page.evaluate(() => localStorage.getItem('access_token'))).toBeNull()
})

test('every sentence exists in both languages', () => {
  const keys = (part: object, path = ''): string[] =>
    Object.entries(part).flatMap(([key, value]) =>
      typeof value === 'string' ? [path + key] : keys(value, `${path}${key}.`),
    )
  expect(keys(ta)).toEqual(keys(en))
})
