/** The complete learner journey of docs/test-case-learner-journey.md, step by step, against the real backend (only the AI model is faked). */
import { execFileSync } from 'node:child_process'
import { expect, test, type Page } from '@playwright/test'
import { register } from './helpers'

const py = process.env.E2E_PYTHON || '../backend/.venv/bin/python'
/** The answer key of one attempt, read from the throwaway test database: the app never sends it to the browser. */
const answerKey = (attempt: string): number[][] => JSON.parse(execFileSync(py, ['-c',
  'import json,sqlite3,sys; r=sqlite3.connect(sys.argv[1]).execute("select question_snapshot from assessment_attempt_questions where attempt_id=? order by displayed_order",(sys.argv[2],)); print(json.dumps([json.loads(x[0])["correct"] for x in r]))',
  process.env.E2E_DB!, attempt]).toString())

const milestone = (page: Page, skill: string) => page.getByRole('article', { name: skill, exact: true })
const summary = (page: Page) => page.getByRole('region', { name: 'Roadmap summary' })

/** Takes a 10-question quiz on the skill, already open in Assess & Learn, and answers every question correctly. */
async function passQuiz(page: Page) {
  await page.getByLabel('Questions').selectOption('10'); await page.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(page).toHaveURL(/\/assessments\/[0-9a-f-]+$/)
  const key = answerKey(page.url().split('/').pop()!)
  const nav = page.getByRole('navigation', { name: 'Question navigation' }).getByRole('button')
  await expect(nav).toHaveCount(key.length)
  for (const [i, correct] of key.entries()) {
    await nav.nth(i).click()
    const options = page.locator('fieldset input')
    for (const choice of correct) await options.nth(choice).check()
  }
  await page.getByRole('button', { name: 'Submit', exact: true }).click()
  await page.getByRole('dialog').getByRole('button', { name: /Submit anyway|Submit assessment/ }).click()
  await expect(page.getByText('Score (computed by the backend)')).toBeVisible()
  await expect(page.getByText('100%').first()).toBeVisible()
}

test('TC-E2E-01: register → goal → assessment → roadmap → study & tutor → quiz → progress', async ({ page }) => {
  test.setTimeout(120_000)

  await test.step('1. Register and reach the personal dashboard', async () => {
    await register(page, 'E2E Priya')
    await expect(page.getByText('set a career goal').first()).toBeVisible()
  })

  await test.step('2. Choose a career goal', async () => {
    await page.getByRole('button', { name: 'Set career goal' }).first().click()
    await page.locator('input[name=role][value=ai-engineer]').check(); await page.getByLabel('Hours per week').fill('5')
    await page.getByRole('button', { name: 'Save goal' }).click()
    await expect(page.getByRole('dialog')).toHaveCount(0)
    await expect(page.getByText(/AI Engineer/).first()).toBeVisible()
    await page.goto('/roadmap')                                                       // before any evidence
    await expect(milestone(page, 'SQL')).toHaveAttribute('data-status', 'up_next')
    await expect(milestone(page, 'PostgreSQL')).toHaveAttribute('data-status', 'locked')
  })

  await test.step('3. Assess current SQL knowledge', async () => {
    await page.goto('/assessments?skill=SQL'); await passQuiz(page)
    await expect(page.getByRole('region', { name: 'Your roadmap' })).toContainText('1 more quiz')
  })

  await test.step('4. The roadmap reflects the result', async () => {
    await page.getByRole('link', { name: 'Back to roadmap' }).click()
    await expect(summary(page).getByRole('heading', { name: 'AI Engineer' })).toBeVisible()
    await expect(milestone(page, 'SQL')).toHaveAttribute('data-status', 'in_progress')
    await expect(milestone(page, 'SQL')).toContainText('1 more quiz')
    // PostgreSQL only needs a level in SQL, not a finished SQL milestone, so the first good quiz unlocks it
    await expect(milestone(page, 'PostgreSQL')).not.toHaveAttribute('data-status', 'locked')
  })

  await test.step('5. Study the material and ask the tutor', async () => {
    await milestone(page, 'SQL').getByRole('button', { name: 'Start learning SQL' }).click()
    await expect(page).toHaveURL(/\/study\/learn\/[0-9a-f-]+/)
    await expect(page.getByRole('region', { name: 'Study material pipeline' }).getByText('Complete', { exact: true })).toBeVisible({ timeout: 40_000 })
    await page.getByRole('button', { name: 'Mark as Understood' }).click()
    await expect(page.getByRole('button', { name: 'Understood', exact: true })).toBeVisible()
    await page.goto('/tutor'); await page.getByLabel('Message the tutor').fill('Explain SQL joins'); await page.keyboard.press('Enter')
    await expect(page.getByRole('button', { name: 'Send message' })).toBeVisible({ timeout: 20_000 })
    await expect(page.getByText('Copy explanation').first()).toBeVisible()
  })

  await test.step('6. A second quiz confirms the skill', async () => {
    await page.goto('/assessments?skill=SQL'); await passQuiz(page)
    await expect(page.getByRole('region', { name: 'Your roadmap' })).toContainText('completed')
  })

  await test.step('7. Progress is updated everywhere', async () => {
    await page.getByRole('link', { name: 'Back to roadmap' }).click()
    await expect(summary(page)).toContainText(/1 of \d+/)
    await page.goto('/')
    await expect(page.getByText('Assessments done').locator('xpath=following::p[1]')).toHaveText('2')
    await page.goto('/analytics'); await expect(page.locator('figure[aria-label^="Skill progression chart"] canvas')).toBeVisible()
  })
})
