import { expect, test, type Page } from '@playwright/test'
import { expectNoA11yViolations, register } from './helpers'

const saveGoal = async (page: Page, slug: string) => {
  await page.locator(`input[name=role][value=${slug}]`).check(); await page.getByRole('button', { name: 'Save goal' }).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
}
const milestone = (page: Page, skill: string) => page.getByRole('article', { name: skill, exact: true })
const career = (page: Page) => page.getByRole('combobox', { name: 'Career', exact: true })
const makeGoal = (page: Page) => page.getByRole('button', { name: 'Make this my goal' })
const checklist = (page: Page) => page.getByRole('region', { name: 'Skill checklist' })
const summary = (page: Page) => page.getByRole('region', { name: 'Roadmap summary' })

test.describe('learning roadmap', () => {
  test('follows the career goal, persists it, and keeps each career its own plan', async ({ page }) => {
    await register(page)
    await page.getByRole('button', { name: 'Set career goal' }).first().click(); await saveGoal(page, 'ai-engineer')
    await page.goto('/roadmap')
    await expect(summary(page).getByRole('heading', { name: 'AI Engineer' })).toBeVisible(); await expect(milestone(page, 'RAG')).toBeVisible()
    await expect(checklist(page)).toContainText(/0 of \d+ done/)
    await expect(checklist(page).locator('[data-test=skill-totals]')).toContainText(/\d+ skills in this career: 0 done, \d+ on your plan/)
    await expect(milestone(page, 'RAG')).toContainText('Locked. First reach:')

    await career(page).selectOption('data-engineer'); await makeGoal(page).click()
    await expect(page.getByText('Data Engineer is now your career goal')).toBeVisible()
    await expect(summary(page).getByRole('heading', { name: 'Data Engineer' })).toBeVisible()
    await expect(milestone(page, 'RAG')).toHaveCount(0); await expect(checklist(page)).not.toContainText('RAG')

    await page.reload()
    await expect(summary(page).getByRole('heading', { name: 'Data Engineer' })).toBeVisible(); await expect(career(page)).toHaveValue('data-engineer')

    await career(page).selectOption('ai-engineer'); await makeGoal(page).click(); await expect(milestone(page, 'RAG')).toBeVisible()
    await expect(makeGoal(page)).toHaveCount(0)

    // editing starts from the current goal, and new weekly hours re-plan as a new version
    await page.getByRole('button', { name: 'Edit goal' }).click()
    await expect(page.locator('input[name=role][value=ai-engineer]')).toBeChecked()
    await page.getByLabel('Hours per week').fill('20'); await page.getByRole('button', { name: 'Save goal' }).click()
    await expect(summary(page)).toContainText('20 h a week')
    await page.getByText('Plan history').click()
    await expect(page.getByRole('list', { name: 'Plan versions' })).toContainText('weekly hours changed from 5 to 20')
    await expectNoA11yViolations(page, 'roadmap')
  })

  test('every career has a live roadmap that can be browsed without changing the goal', async ({ page }) => {
    await register(page)
    await page.getByRole('button', { name: 'Set career goal' }).first().click(); await saveGoal(page, 'data-engineer')
    await page.goto('/roadmap'); await expect(summary(page).getByRole('heading', { name: 'Data Engineer' })).toBeVisible()
    const options = await career(page).locator('option').evaluateAll((els) => els.map((e) => ({ slug: (e as HTMLOptionElement).value, title: e.textContent!.replace(' (my goal)', '').trim() })))
    expect(options.length).toBeGreaterThan(3)
    for (const o of options) {
      await career(page).selectOption(o.slug)
      await expect(summary(page).getByRole('heading', { name: o.title, exact: true })).toBeVisible()
      await expect(page.getByRole('article').first()).toBeVisible()
    }
    await career(page).selectOption('cloud-engineer')
    await expect(page.getByText('You are previewing Cloud Engineer. Your goal is still Data Engineer.')).toBeVisible()
    await page.getByRole('button', { name: 'Back to my goal' }).click(); await expect(career(page)).toHaveValue('data-engineer')

    // narrow screens switch between the plan and the skill list
    await page.setViewportSize({ width: 390, height: 800 })
    await expect(checklist(page)).toBeHidden()
    await page.getByRole('button', { name: 'Skills', exact: true }).click()
    await expect(checklist(page)).toBeVisible(); await expect(summary(page)).toBeHidden()
    await expectNoA11yViolations(page, 'roadmap skills tab')
  })

  test('a submitted quiz appears in the milestone checklist and survives a reload', async ({ page }) => {
    await register(page)
    await page.getByRole('button', { name: 'Set career goal' }).first().click(); await saveGoal(page, 'ai-engineer')
    await page.goto('/roadmap')
    const python = milestone(page, 'Python')
    await python.getByText(/Checklist:/).click()
    await expect(python.locator('[data-check=quiz]')).toContainText('Not attempted')

    await python.getByRole('button', { name: 'Take quiz on Python' }).click()
    await page.getByLabel('Questions').selectOption('3'); await page.getByRole('button', { name: 'Start', exact: true }).click()
    await expect(page.getByText('0 of 3 answered')).toBeVisible()
    await page.getByRole('button', { name: /Submit/ }).first().click()
    await page.getByRole('dialog').getByRole('button', { name: /Submit anyway|Submit assessment/ }).click()
    await expect(page.getByText('Score (computed by the backend)')).toBeVisible()

    // nothing was answered: the attempt is recorded with its score, and nothing is ticked
    for (let i = 0; i < 2; i++) {
      await page.goto('/roadmap')
      const quiz = milestone(page, 'Python').locator('[data-check=quiz]')
      if (!(await quiz.isVisible())) await milestone(page, 'Python').getByText(/Checklist:/).click()
      await expect(quiz).toContainText('Best 0%'); await expect(quiz).toHaveAttribute('data-done', 'false')
    }
    await milestone(page, 'Python').getByRole('button', { name: 'View last result' }).click()
    await expect(page.getByText('Score (computed by the backend)')).toBeVisible()
  })

  test('every page follows the saved goal, even after browsing another career', async ({ page }) => {
    const nav = (name: string) => page.getByRole('navigation').first().getByRole('link', { name }).click()
    const target = page.getByRole('combobox', { name: 'Target career' })
    await register(page)
    await page.getByRole('button', { name: 'Set career goal' }).first().click(); await saveGoal(page, 'data-engineer')
    await nav('Skill Explorer'); await expect(target).toHaveValue('data-engineer')
    await target.selectOption('ai-engineer')
    await nav('Roadmap'); await expect(career(page)).toHaveValue('data-engineer')          // browsing is not saving
    await nav('Skill Explorer'); await expect(target).toHaveValue('ai-engineer')

    await nav('Dashboard'); await page.getByRole('button', { name: 'Change career goal' }).click()
    await expect(page.locator('input[name=role][value=data-engineer]')).toBeChecked()     // never the first role in the list
    await saveGoal(page, 'cloud-engineer')
    await nav('Skill Explorer'); await expect(target).toHaveValue('cloud-engineer')
    await nav('Roadmap'); await expect(career(page)).toHaveValue('cloud-engineer')
    await nav('AI Tutor'); await expect(page.getByRole('combobox', { name: /Career goal/ })).toContainText('My goal: Cloud Engineer')
  })

  test('a slow save shows the new career at once, on every page', async ({ page }) => {
    const nav = (name: string) => page.getByRole('navigation').first().getByRole('link', { name }).click()
    await register(page)
    await page.getByRole('button', { name: 'Set career goal' }).first().click(); await saveGoal(page, 'data-engineer')
    await nav('Roadmap'); await expect(summary(page).getByRole('heading', { name: 'Data Engineer' })).toBeVisible()
    await page.route('**/api/v1/goals', async (route) => {
      if (route.request().method() === 'POST') await new Promise((r) => setTimeout(r, 6000))
      await route.continue()
    })
    await career(page).selectOption('cloud-engineer')
    await expect(summary(page).getByRole('heading', { name: 'Cloud Engineer' })).toBeVisible({ timeout: 3000 })   // browsing needs no save
    await makeGoal(page).click()
    await expect(career(page)).toHaveValue('cloud-engineer', { timeout: 1000 })          // does not snap back while saving
    await nav('Skill Explorer'); await expect(page.getByRole('combobox', { name: 'Target career' })).toHaveValue('cloud-engineer', { timeout: 2000 })
    await nav('Roadmap'); await expect(career(page)).toHaveValue('cloud-engineer', { timeout: 2000 })
    await expect(summary(page).getByRole('heading', { name: 'Cloud Engineer' })).toBeVisible({ timeout: 15_000 })
  })

  test('a failed save keeps the previous goal', async ({ page }) => {
    await register(page)
    await page.getByRole('button', { name: 'Set career goal' }).first().click(); await saveGoal(page, 'data-engineer')
    await page.goto('/roadmap'); await expect(career(page)).toHaveValue('data-engineer')
    await page.route('**/api/v1/goals', (route) => (route.request().method() === 'POST' ? route.fulfill({ status: 400, json: { error: { code: 'bad', message: 'Could not save' } } }) : route.continue()))
    await career(page).selectOption('cloud-engineer'); await makeGoal(page).click()
    await expect(page.getByText('Could not save')).toBeVisible()
    await expect(career(page)).toHaveValue('data-engineer'); await expect(summary(page).getByRole('heading', { name: 'Data Engineer' })).toBeVisible()
  })

  test('start learning writes a study guide, and both the guide and a quiz result lead back to the roadmap', async ({ page }) => {
    await register(page)
    await page.getByRole('button', { name: 'Set career goal' }).first().click(); await saveGoal(page, 'ai-engineer')
    await page.goto('/roadmap')
    await expect(milestone(page, 'Python')).toContainText('To complete: Score well on a quiz')
    await expect(milestone(page, 'Python')).toContainText(/Weeks \d+–\d+/)
    await expect(checklist(page).getByRole('button', { name: 'Test out of RAG' })).toBeVisible()

    await milestone(page, 'Python').getByRole('button', { name: 'Start learning Python' }).click()
    await expect(page).toHaveURL(/\/study\/learn\/[0-9a-f-]+/)
    const back = page.getByRole('region', { name: 'Your roadmap' })
    await expect(back).toContainText('Python on your roadmap')
    await back.getByRole('link', { name: 'Back to roadmap' }).click()
    await expect(milestone(page, 'Python').getByRole('button', { name: 'Continue learning Python' })).toBeVisible()

    await milestone(page, 'Python').getByRole('button', { name: 'Take quiz on Python' }).click()
    await page.getByLabel('Questions').selectOption('3'); await page.getByRole('button', { name: 'Start', exact: true }).click()
    await expect(page.getByText('0 of 3 answered')).toBeVisible()
    await page.getByRole('button', { name: /Submit/ }).first().click()
    await page.getByRole('dialog').getByRole('button', { name: /Submit anyway|Submit assessment/ }).click()
    await expect(back).toContainText('Python on your roadmap')
    await expectNoA11yViolations(page, 'quiz result with roadmap card')
    await back.getByRole('link', { name: 'Back to roadmap' }).click()
    await expect(summary(page)).toBeVisible()
  })
})
