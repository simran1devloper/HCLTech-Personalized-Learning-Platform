import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'
import { expectNoA11yViolations, register } from './helpers'

const BACKEND = fileURLToPath(new URL('../../backend/', import.meta.url))
/** Builds the link the email would carry (the test server sends no email). */
const linkFor = (email: string) => execFileSync(`${BACKEND}.venv/bin/python`, ['-c', `
import sys
from sqlalchemy import select
from app.core import password_reset
from app.infrastructure.database import tables as T
from app.infrastructure.database.session import get_database
with get_database().begin() as c:
    r = c.execute(select(T.users.c.id, T.users.c.password_hash).where(T.users.c.email == sys.argv[1])).one()
print(password_reset.make_token(r.id, r.password_hash))
`, email], { cwd: BACKEND, env: { ...process.env, PYTHONPATH: BACKEND, ENVIRONMENT: 'test', SECRET_KEY: 'e2e-secret-key-e2e-secret-key-0123456789', DATABASE_PATH: process.env.E2E_DB!, DB_BACKEND: 'sqlite', STORE_BACKEND: 'sqlite', DATABASE_URL: '' } }).toString().trim().split('\n').at(-1)!

test('forgot password: request a link, set a new password, sign in with it', async ({ page }) => {
  const email = await register(page)
  await page.evaluate(() => localStorage.clear())

  await page.goto('/login'); await page.getByRole('link', { name: 'Forgot password?' }).click()
  await expectNoA11yViolations(page, 'forgot password')
  await page.getByLabel('Email').fill(email); await page.getByRole('button', { name: 'Send reset link' }).click()
  await expect(page.getByRole('status')).toContainText('If an account exists')

  await page.goto(`/reset-password?token=${linkFor(email)}`)
  await expectNoA11yViolations(page, 'reset password')
  await page.getByLabel('New password').fill('brand-new-pass'); await page.getByLabel('Confirm password').fill('something-else')
  await page.getByRole('button', { name: 'Update password' }).click()
  await expect(page.getByText('Passwords do not match')).toBeVisible()
  await page.getByLabel('Confirm password').fill('brand-new-pass'); await page.getByRole('button', { name: 'Update password' }).click()

  await expect(page).toHaveURL(/\/login$/)
  await page.getByLabel('Email').fill(email); await page.getByLabel('Password').fill('brand-new-pass'); await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: /Welcome/ })).toBeVisible()
})

test('a bad reset link explains what to do', async ({ page }) => {
  await page.goto('/reset-password?token=not-a-real-token-at-all-123456')
  await page.getByLabel('New password').fill('brand-new-pass'); await page.getByLabel('Confirm password').fill('brand-new-pass')
  await page.getByRole('button', { name: 'Update password' }).click()
  await expect(page.getByRole('alert')).toContainText('invalid or has expired')
})
