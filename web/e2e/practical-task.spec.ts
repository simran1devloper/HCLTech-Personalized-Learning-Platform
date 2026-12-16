import { expect, test, type Page } from '@playwright/test'
import { expectNoA11yViolations, openGuide, register } from './helpers'

const API = 'http://127.0.0.1:8100'
const auth = async (page: Page) => ({ Authorization: `Bearer ${await page.evaluate(() => localStorage.getItem('learnai_token'))}` })

test('the practical task is previewed, suggested after the guide, saved, and shown on the roadmap without changing the score', async ({ page }) => {
  await register(page)
  const goal = await page.request.post(`${API}/api/v1/goals`, { data: { role_slug: 'ai-engineer', hours_per_week: 5 }, headers: await auth(page) }); expect(goal.ok()).toBeTruthy()
  await page.goto('/roadmap'); await expect(page.getByRole('article', { name: 'SQL', exact: true })).toBeVisible()
  await openGuide(page, 'SQL')
  await expect(page.locator('[data-test=task-preview]')).toContainText('Small sales report')

  const id = page.url().match(/study\/learn\/([0-9a-f-]+)/)![1]
  const session = await (await page.request.get(`${API}/api/v1/content-sessions/${id}`, { headers: await auth(page) })).json()
  for (const s of session.sections) {
    const r = await page.request.put(`${API}/api/v1/content-sessions/${id}/sections/${s.section_key}/state`, { data: { understood: true }, headers: await auth(page) })
    expect(r.ok()).toBeTruthy()
  }
  await page.reload()
  const task = page.getByRole('region', { name: 'Practical task' })
  await expect(task).toContainText('Now try it yourself')
  const done = task.getByRole('button', { name: 'Mark task as done' }); await expect(done).toBeDisabled()
  for (const box of await task.getByRole('checkbox').all()) await box.check()
  await expect(done).toBeDisabled()                                                   // still needs a link or a note
  await task.getByLabel(/Link to your work/).fill('https://example.com/sales-report'); await done.click()
  await expect(task.getByRole('button', { name: 'Reopen task' })).toBeVisible()
  await expectNoA11yViolations(page, 'study workspace with a practical task')
  await page.reload(); await expect(task.getByLabel(/Link to your work/)).toHaveValue('https://example.com/sales-report')

  await page.goto('/roadmap')
  const sql = page.getByRole('article', { name: 'SQL', exact: true })
  await expect(sql).toContainText('Practical task: Small sales report · Done')
  await expect(sql).not.toHaveAttribute('data-status', 'completed')                    // a claim, not proof
  await expect(page.getByRole('region', { name: 'Skill checklist' }).locator('[data-test=task-done]')).toHaveCount(1)
  await sql.getByText('Practical task:').click(); await expect(sql.getByRole('button', { name: 'Reopen task' })).toBeVisible()
})
