import { afterEach, describe, expect, it, vi } from 'vitest'
import CourseModules from './CourseModules.vue'
import ModuleQuiz from './ModuleQuiz.vue'
import { mountApp, flushPromises } from '@/test-utils'
import * as api from '@/services/api'
import type { Course, CourseModule } from '@/types/api'

const mod = (position: number, key: string, o: Partial<CourseModule> = {}): CourseModule => ({ position, key, title: key.toUpperCase(), topics: [], gap_status: 'unassessed', quiz_accuracy: null, session_id: null, progress: 0, completed: false, ...o })
const course: Course = { skill: 'sap-hana', assessed: true, recommended_module: 'database', modules: [mod(1, 'fundamentals', { completed: true, progress: 1 }), mod(2, 'database', { gap_status: 'focus' }), mod(3, 'sql', { gap_status: 'review' })] }

afterEach(() => vi.restoreAllMocks())

describe('course modules', () => {
  it('shows the sequence with each gap, and opens the recommended or any other module', async () => {
    const open = vi.spyOn(api.courseApi, 'open').mockResolvedValue({ id: 's9' })
    const { wrapper } = await mountApp(CourseModules, { props: { course } })
    const text = wrapper.text()
    expect(text).toContain('1 of 3 completed'); expect(text).toContain('Start: DATABASE'); expect(text).toContain('Needs work'); expect(text).toContain('Strong')
    await wrapper.findAll('button')[0].trigger('click'); await flushPromises()
    expect(open).toHaveBeenLastCalledWith('sap-hana', 'database')
    await wrapper.findAll('li button')[2].trigger('click'); await flushPromises()
    expect(open).toHaveBeenLastCalledWith('sap-hana', 'sql')
  })
})

describe('module quiz', () => {
  const q = { question_id: 'q1', type: 'multiple_choice' as const, prompt: 'Which?', options: ['a', 'b'], difficulty: 1, objective: 'SQL' }
  it('is submitted only when fully answered, and a miss offers a rewrite for the gap', async () => {
    vi.spyOn(api.courseApi, 'startQuiz').mockResolvedValue({ quiz_id: 'z', pass_pct: 70, passed_before: false, questions: [q] })
    const submit = vi.spyOn(api.courseApi, 'submitQuiz').mockResolvedValue({ quiz_id: 'z', score: 0, total: 1, passed: false, results: [{ question_id: 'q1', correct: false, selected: 1, correct_options: [0], explanation: 'Because a.' }] })
    const { wrapper } = await mountApp(ModuleQuiz, { props: { sessionId: 's1' } })
    const button = (t: string) => wrapper.findAll('button').find((b) => b.text().includes(t))!
    await button('Take the module quiz').trigger('click'); await flushPromises()
    expect(button('Submit answers').attributes('disabled')).toBeDefined()
    await wrapper.findAll('input[type=radio]')[1].trigger('change'); await button('Submit answers').trigger('click'); await flushPromises()
    expect(submit).toHaveBeenCalledWith('z', { q1: 1 }); expect(wrapper.text()).toContain('Not passed yet'); expect(wrapper.text()).toContain('Because a.')
    await button('Rewrite the deep dive').trigger('click')
    expect(wrapper.emitted('rewrite')).toHaveLength(1)
  })
})
