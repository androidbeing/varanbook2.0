import { expect, test, type Page } from '@playwright/test'
import { expectSound, signIn } from './server'

async function fill(page: Page, current: string, next: string, again = next) {
  await page.getByLabel('Present password').fill(current)
  await page.getByLabel('New password', { exact: true }).fill(next)
  await page.getByLabel('New password again').fill(again)
  await page.getByRole('button', { name: 'Save password' }).click()
}

test('a good password is saved', async ({ page }) => {
  let sent: object | undefined
  await signIn(page, 'member', {
    'POST /auth/change-password': (body) => {
      sent = body
      return { status: 204 }
    },
  })
  await page.goto('/change-password')
  await fill(page, 'Old#1234', 'New#1234')
  await expect(page.getByRole('status')).toHaveText('Your password is changed')
  expect(sent).toEqual({ current_password: 'Old#1234', new_password: 'New#1234' })
  await expectSound(page)
})

test('a wrong present password is explained', async ({ page }) => {
  await signIn(page, 'member', { 'POST /auth/change-password': () => ({ status: 400 }) })
  await page.goto('/change-password')
  await fill(page, 'Wrong#123', 'New#1234')
  await expect(page.getByRole('status')).toHaveText('The present password is not right')
})

test('a weak or different password is not sent', async ({ page }) => {
  let sent = false
  await signIn(page, 'member', {
    'POST /auth/change-password': () => {
      sent = true
      return { status: 204 }
    },
  })
  await page.goto('/change-password')
  await fill(page, 'Old#1234', 'short', 'other')
  await expect(page.getByText('The two passwords are not the same')).toBeVisible()
  expect(sent).toBe(false)
})
