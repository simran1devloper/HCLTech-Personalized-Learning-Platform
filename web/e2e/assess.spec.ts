import { expect, test, type Page } from '@playwright/test'
import { answerAndSubmit, register, startQuiz } from './helpers'

const STATS = 'http://127.0.0.1:11999/__stats'
const generations = async (page: Page) => (await (await page.request.get(STATS)).json()).questionGenerations as number
const startBtn = (page: Page) => page.getByRole('button', { name: 'Start', exact: true })

test.describe('Assess & Learn: one path for any topic', () => {
  test('a listed skill starts with no model call, and nothing says where its questions came from', async ({ page }) => {
    await register(page); await page.goto('/assessments')
    await expect(page.getByText('This result counts toward your skill level.')).toBeVisible()
    const before = await generations(page)
    await startQuiz(page, '  python   programming ')
    expect(await generations(page)).toBe(before)
    await expect(page.getByRole('heading', { name: 'Python' })).toBeVisible()
    expect(await page.locator('main').innerText()).not.toMatch(/question bank|saved questions|newly generated/i)
    expect(await page.content()).not.toMatch(/correct_options|correct_answer|"correct"/)   // answers never reach the page before submission
  })

  test('a new topic is prepared, counts toward skills, and the next learner gets it with no further model call', async ({ page, browser }) => {
    await register(page)
    const before = await generations(page)
    await startQuiz(page, 'Rust Programming')
    await expect(page.getByText(/Fake question \d+ about Rust Programming/)).toBeVisible()
    const after = await generations(page); expect(after).toBeGreaterThan(before)
    await answerAndSubmit(page)
    await expect(page.getByText(/Current proficiency:/)).toBeVisible()

    const other = await browser.newContext(); const p2 = await other.newPage(); await register(p2)
    await startQuiz(p2, 'rust')                                                             // alias of the saved topic
    await expect(p2.getByText(/Fake question \d+ about Rust Programming/)).toBeVisible()
    expect(await generations(p2)).toBe(after)
    await other.close()
  })

  test('a tab left open across a redeploy still opens the quiz', async ({ page }) => {
    await register(page); await page.goto('/assessments')
    let missing = 0   // the quiz page's file from the old build is gone once; after a reload the current one is served
    await page.route('**/assets/AssessmentRunPage-*.js', (route) => (missing++ ? route.continue() : route.fulfill({ status: 404, body: 'Not found' })))
    await page.getByLabel('Skill or topic').fill('Python')
    await startBtn(page).click()
    await expect(page).toHaveURL(/\/assessments\/[0-9a-f-]+$/)
    await expect(page.locator('fieldset input, textarea').first()).toBeVisible()
    expect(missing).toBe(2)
  })

  test('input validation, one menu entry, and old Diagnostic Study links', async ({ page }) => {
    await register(page); await page.goto('/study?topic=Go%20channels')
    await expect(page).toHaveURL(/\/assessments\?topic=Go/); await expect(page.getByLabel('Skill or topic')).toHaveValue('Go channels')
    await expect(page.getByRole('link', { name: 'Diagnostic Study' })).toHaveCount(0); await expect(page.getByRole('link', { name: 'Assess & Learn' }).first()).toBeVisible()
    await page.getByLabel('Skill or topic').fill('x'); await expect(startBtn(page)).toBeDisabled(); await expect(page.getByText('at least two characters')).toBeVisible()
    await page.getByLabel('Skill or topic').fill('Go'); await expect(startBtn(page)).toBeEnabled()
  })
})
