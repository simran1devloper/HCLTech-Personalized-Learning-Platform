import { afterEach, describe, expect, it, vi } from 'vitest'
import PracticalTask from './PracticalTask.vue'
import { projectFixture } from './fixture'
import { mountApp, flushPromises } from '@/test-utils'
import * as api from '@/services/api'

const base = { skill_id: 'sk1', skill_name: 'SQL', title: 'Build a Customer Sales Analytics Report', hours: 2, status: 'not_started' as const }
const ms = (i: number, title: string) => ({ index: i, title, done: false, objective: `Objective ${i + 1}`, minutes: 20, concepts: ['JOIN'], steps: ['Do this'], expected: 'Rows', acceptance: ['Counts match'], hints: ['A hint'], starter: 'SELECT 1', constraints: [], resources: [] })
const rich = (o = {}) => projectFixture(base, {
  rich: true, difficulty: 'Intermediate', scenario: 'A retailer wants answers.', outcome: 'A report.', technologies: ['SQL'],
  milestones: [ms(0, 'Database setup'), ms(1, 'Spending analysis'), ms(2, 'Top customers')], requirements: ['Database setup', 'Spending analysis', 'Top customers'],
  deliverables: [{ key: 'scripts', label: 'SQL scripts', required: true, needs: 'links', hint: '' }, { key: 'summary', label: 'Implementation summary', required: true, needs: 'notes', hint: '' }], ...o,
})
const mountTask = async (task = rich()) => {
  vi.spyOn(api.taskApi, 'get').mockResolvedValue(task)
  const save = vi.spyOn(api.taskApi, 'save').mockImplementation(async (_id, b) => ({ ...task, checked: b.checked, link: b.link, note: b.note, submission: { status: b.done ? 'submitted' : 'not_submitted', submitted_at: b.done ? now : null } }))
  const m = await mountApp(PracticalTask, { props: { skillId: 'sk1' } }); await flushPromises()
  return { ...m, save }
}
const now = '2026-01-01T00:00:00Z'
const find = (w: any, t: string) => w.findAll('button').find((b: any) => b.text().includes(t))

afterEach(() => { vi.restoreAllMocks(); vi.useRealTimers() })

describe('practical task project workspace', () => {
  it('explains the project, its scenario and its milestones before anything is asked of the learner', async () => {
    const { wrapper } = await mountTask()
    expect(wrapper.get('[data-test=scenario]').text()).toContain('A retailer wants answers.')
    expect(wrapper.text()).toContain('Intermediate'); expect(wrapper.text()).toContain('0 / 3 milestones completed'); expect(wrapper.text()).toContain('3 remaining')
    expect(wrapper.findAll('[data-test^=milestone-]').length).toBe(3)
  })
  it('opens the next milestone, collapses and expands on click, and counts completed milestones into the progress', async () => {
    const { wrapper } = await mountTask()
    const first = wrapper.get('[data-test=milestone-1]'), second = wrapper.get('[data-test=milestone-2]')
    expect(first.get('button').attributes('aria-expanded')).toBe('true'); expect(second.get('button').attributes('aria-expanded')).toBe('false')
    await second.get('button').trigger('click'); expect(second.get('button').attributes('aria-expanded')).toBe('true')
    await first.get('button').trigger('click'); expect(first.get('button').attributes('aria-expanded')).toBe('false')
    await first.get('input[type=checkbox]').setValue(true); await second.get('input[type=checkbox]').setValue(true)
    expect(wrapper.get('[data-test=project-progress]').text()).toContain('2 / 3 milestones completed'); expect(wrapper.get('[data-test=project-progress]').text()).toContain('67%')
  })
  it('saves progress by itself shortly after a change, and not before', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    const { wrapper, save } = await mountTask()
    await wrapper.get('[data-test=milestone-1] input[type=checkbox]').setValue(true)
    expect(save).not.toHaveBeenCalled(); await vi.advanceTimersByTimeAsync(900); await flushPromises()
    expect(save).toHaveBeenCalledWith('sk1', expect.objectContaining({ checked: [0], done: false })); expect(wrapper.text()).toContain('All changes saved')
  })
  it('restores saved milestones and write-up when the learner returns', async () => {
    const { wrapper } = await mountTask(rich({ checked: [0, 1], link: 'https://example.com/r', note: 'My notes' }))
    expect(wrapper.text()).toContain('2 / 3 milestones completed'); expect((wrapper.get('input[type=url]').element as HTMLInputElement).value).toBe('https://example.com/r')
  })
  it('keeps submitting separate from progress: it lists what is missing, validates the link, and submits only when complete', async () => {
    const { wrapper, save } = await mountTask()
    const submit = () => find(wrapper, 'Submit project')
    expect(submit().attributes('disabled')).toBeDefined(); expect(wrapper.text()).toContain('Complete 3 more milestones'); expect(wrapper.text()).toContain('Add: SQL scripts')
    for (const c of wrapper.findAll('[data-test^=milestone-] input[type=checkbox]')) await c.setValue(true)
    await wrapper.get('input[type=url]').setValue('ftp://nope'); expect(wrapper.text()).toContain('must start with http'); expect(submit().attributes('disabled')).toBeDefined()
    await wrapper.get('input[type=url]').setValue('https://example.com/r'); await wrapper.findAll('textarea')[0].setValue('Done it')
    expect(submit().attributes('disabled')).toBeUndefined()
    await submit().trigger('click'); await flushPromises()
    expect(save).toHaveBeenLastCalledWith('sk1', expect.objectContaining({ done: true }))
    expect(wrapper.get('[data-test=submission-status]').text()).toContain('Submitted'); expect(find(wrapper, 'Withdraw submission')).toBeTruthy()
  })
  it('never says the work was verified or reviewed', async () => {
    const { wrapper } = await mountTask()
    const text = wrapper.text()
    expect(text).toContain('does not run or check your work'); expect(text).toContain('Nobody reviews submissions yet'); expect(text).not.toMatch(/verified|approved|passed/i)
  })
  it('shows milestones as plain steps when a task has no written instructions, and an error state with a retry', async () => {
    const { wrapper } = await mountTask(projectFixture(base))
    expect(wrapper.text()).toContain('Do one thing'); expect(wrapper.text()).toContain('Written instructions for this step are not available yet')
    vi.restoreAllMocks(); vi.spyOn(api.taskApi, 'get').mockRejectedValue(new Error('x'))
    const failed = await mountApp(PracticalTask, { props: { skillId: 'sk2' } }); await flushPromises()
    expect(failed.wrapper.text()).toContain('could not be loaded'); expect(find(failed.wrapper, 'Try again')).toBeTruthy()
  })
})
