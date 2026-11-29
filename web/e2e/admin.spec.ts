import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { expect, test, type Page } from '@playwright/test'
import { expectNoA11yViolations, register, uniqueEmail } from './helpers'

const API = 'http://127.0.0.1:8100'
const BACKEND = fileURLToPath(new URL('../../backend/', import.meta.url))
const grant = (email: string, role: 'admin' | 'reviewer') => execFileSync(process.env.E2E_PYTHON || `${BACKEND}.venv/bin/python`, ['scripts/grant_admin.py', email, '--role', role], {
  cwd: BACKEND,
  env: { ...process.env, ENVIRONMENT: 'test', SECRET_KEY: 'e2e-secret-key-e2e-secret-key-0123456789', DATABASE_PATH: process.env.E2E_DB!, DB_BACKEND: 'sqlite', STORE_BACKEND: 'sqlite', DATABASE_URL: '' },
})
const signOut = async (page: Page) => { await page.getByRole('button', { name: 'Account menu' }).click(); await page.getByRole('menuitem', { name: 'Sign out' }).click() }
const signIn = async (page: Page, email: string) => {
  await page.goto('/login'); await page.getByLabel('Email').fill(email); await page.getByLabel('Password').fill('password-123'); await page.getByRole('button', { name: 'Sign in' }).click()
}

test.describe('administration', () => {
  test('a learner has no admin menu and cannot open admin pages', async ({ page }) => {
    await register(page)
    await expect(page.getByRole('link', { name: 'Compare learners' })).toHaveCount(0)
    await page.goto('/admin/users'); await expect(page).toHaveURL(/\/$/)
  })

  test('an admin compares two learners, disables one and permanently deletes the other', async ({ page, request }) => {
    const people: { name: string; email: string }[] = []
    for (const [name, answer] of [['Ranked Alpha', 0], ['Ranked Beta', 1]] as const) {
      const email = uniqueEmail()
      const { access_token } = await (await request.post(`${API}/auth/register`, { data: { name, email, password: 'password-123' } })).json()
      const headers = { Authorization: `Bearer ${access_token}` }
      await request.post(`${API}/api/v1/goals`, { headers, data: { role_slug: 'python-backend-engineer', hours_per_week: 5 } })
      const a = await (await request.post(`${API}/api/v1/assessments`, { headers, data: { skill: 'python', n_questions: 5 } })).json()
      const answers = Object.fromEntries(a.questions.map((q: { question_id: string }) => [q.question_id, answer]))
      expect((await request.post(`${API}/api/v1/assessments/${a.assessment_id}/submit`, { headers, data: { answers } })).ok()).toBeTruthy()
      people.push({ name, email })
    }
    const adminEmail = await register(page, 'E2E Admin'); grant(adminEmail, 'admin')
    await signOut(page); await signIn(page, adminEmail)

    await page.getByRole('link', { name: 'Compare learners' }).click()
    await page.getByTestId('target').selectOption('python-backend-engineer')
    await page.getByRole('button', { name: 'Engagement' }).click()
    await page.getByLabel('Select Ranked Alpha').check(); await page.getByLabel('Select Ranked Beta').check()
    await page.getByRole('button', { name: /Compare selected \(2\)/ }).click()
    await expect(page.getByRole('heading', { name: 'Side by side' })).toBeVisible()
    await expect(page.getByTestId('findings')).not.toBeEmpty()
    await expectNoA11yViolations(page, 'compare learners')
    await page.getByTestId('ranking').getByRole('link', { name: 'Ranked Alpha' }).click()
    await expect(page.getByRole('heading', { name: 'Ranked Alpha' })).toBeVisible(); await expect(page.getByText('Python').first()).toBeVisible()
    await expectNoA11yViolations(page, 'learner performance')

    await page.getByRole('link', { name: 'Users', exact: true }).click()
    await page.getByLabel('Search users').fill(people[0].email); await page.getByRole('link', { name: 'Ranked Alpha' }).click()
    await expectNoA11yViolations(page, 'user detail')
    await page.getByRole('button', { name: 'Disable account' }).click(); await page.getByRole('button', { name: 'Disable', exact: true }).click()
    await expect(page.getByRole('button', { name: 'Enable account' })).toBeVisible()
    expect((await request.post(`${API}/auth/login`, { data: { email: people[0].email, password: 'password-123' } })).status()).toBe(403)

    await page.getByRole('link', { name: 'Users', exact: true }).click()
    await page.getByLabel('Search users').fill(people[1].email); await page.getByRole('link', { name: 'Ranked Beta' }).click()
    await page.getByRole('button', { name: 'Delete user' }).click()
    await expect(page.getByRole('button', { name: 'Delete permanently' })).toBeDisabled()
    await page.getByTestId('confirm-text').fill(people[1].email); await page.getByRole('button', { name: 'Delete permanently' }).click()
    await expect(page).toHaveURL(/\/admin\/users$/)
    expect((await request.post(`${API}/auth/login`, { data: { email: people[1].email, password: 'password-123' } })).status()).toBe(401)

    await page.getByRole('link', { name: 'Audit log' }).click()
    await expect(page.getByRole('cell', { name: 'user.delete' }).first()).toBeVisible()
    await expectNoA11yViolations(page, 'audit log')
  })

  test('a reviewer adds a skill and a career role, and a learner can choose the new role', async ({ page }) => {
    const email = await register(page, 'E2E Reviewer'); grant(email, 'reviewer')
    await signOut(page); await signIn(page, email)
    await expect(page.getByRole('link', { name: 'Users', exact: true })).toHaveCount(0)

    await page.getByRole('link', { name: 'Manage skills' }).click()
    await page.getByRole('button', { name: 'Add skill' }).click()
    const skillForm = page.getByTestId('skill-form')
    await skillForm.locator('input[name=name]').fill('E2E Testing Craft'); await skillForm.getByRole('button', { name: 'Add' }).click()
    await expect(page.getByRole('dialog')).toHaveCount(0)
    await page.getByLabel('Search skills').fill('E2E Testing'); await expect(page.getByRole('cell', { name: 'E2E Testing Craft', exact: true })).toBeVisible()
    await page.getByRole('button', { name: 'Edit E2E Testing Craft' }).click(); await expectNoA11yViolations(page, 'edit skill dialog'); await page.keyboard.press('Escape')
    await expectNoA11yViolations(page, 'manage skills')

    await page.getByRole('link', { name: 'Career roles' }).click()
    await page.getByRole('button', { name: 'Add career role' }).click()
    const roleForm = page.getByTestId('role-form')
    await roleForm.locator('input[name=title]').fill('E2E Quality Engineer'); await roleForm.getByRole('combobox', { name: 'Skill 1' }).selectOption({ label: 'E2E Testing Craft' })
    await roleForm.getByRole('button', { name: 'Save' }).click()
    await expect(page.getByRole('heading', { name: 'E2E Quality Engineer' })).toBeVisible()
    await expectNoA11yViolations(page, 'career roles')

    // The Questions screen is hidden: it must not be offered (restore the steps below together with it)
    await expect(page.getByRole('link', { name: 'Questions' })).toHaveCount(0)
    // await page.getByRole('link', { name: 'Questions' }).click()
    // await page.getByRole('button', { name: 'Edit' }).first().click()
    // const form = page.getByTestId('question-form')
    // await form.locator('textarea[name=question_text]').fill('Edited by a reviewer: which option is correct here?')
    // await form.getByRole('button', { name: 'Save' }).click(); await expect(page.getByRole('dialog')).toHaveCount(0)
    // await expect(page.getByText('Edited by a reviewer: which option is correct here?')).toBeVisible()
    // await page.getByRole('button', { name: 'Retire' }).first().click(); await expect(page.getByRole('cell', { name: 'retired' }).first()).toBeVisible()
    // await expectNoA11yViolations(page, 'questions')

    await signOut(page); await register(page)
    await page.getByRole('button', { name: /goal/i }).first().click()
    await expect(page.getByRole('dialog').getByText('E2E Quality Engineer')).toBeVisible()
  })
})
