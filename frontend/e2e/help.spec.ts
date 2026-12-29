import { expect, test } from '@playwright/test'
import en from '../src/locales/en.json' with { type: 'json' }
import ta from '../src/locales/ta.json' with { type: 'json' }
import { expectSound, serve } from './server'

// Both app stores link to these pages, so they open without signing in.
const pages = { '/delete-account': 'deleteAccount', '/child-safety': 'childSafety' } as const

for (const [path, name] of Object.entries(pages) as [string, (typeof pages)[keyof typeof pages]][]) {
  test(`${path} opens for everyone, in both languages`, async ({ page }) => {
    await serve(page)
    await page.goto(path)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(en[name].title)
    await expect(page.getByText('Varanbook').first()).toBeVisible()
    await expect(page.locator('meta[name=robots]')).toHaveAttribute('content', 'index, follow')
    await expectSound(page)
    await page.getByRole('button', { name: 'தமிழ்' }).click()
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(ta[name].title)
    await expectSound(page)
  })
}

test('someone without the app can ask for deletion', async ({ page }) => {
  await serve(page)
  await page.goto('/delete-account')
  const link = page.getByRole('link', { name: en.deleteAccount.write })
  await expect(link).toHaveAttribute('href', /^mailto:support@varanbook\.in\?subject=/)
})

test('the privacy policy leads to both', async ({ page }) => {
  await serve(page)
  await page.goto('/privacy-policy')
  for (const path of Object.keys(pages)) {
    await expect(page.locator(`a[href="${path}"]`)).toBeVisible()
  }
})
