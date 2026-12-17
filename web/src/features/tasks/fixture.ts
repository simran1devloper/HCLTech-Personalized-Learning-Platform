import type { PracticalTask, PracticalTaskSummary } from '@/types/api'

/** A project as the API returns it, for tests. */
export function projectFixture(base: PracticalTaskSummary, o: Partial<PracticalTask> = {}): PracticalTask {
  const m = (i: number, title: string, extra = {}) => ({ index: i, title, done: false, objective: '', minutes: 0, concepts: [], steps: [], expected: '', acceptance: [], hints: [], starter: '', constraints: [], resources: [], ...extra })
  return {
    ...base, brief: 'Build it.', requirements: ['Do one thing'], checked: [], link: '', note: '', decisions: '', challenges: '', learnings: '', completed_at: null,
    rich: false, level: 'Beginner', difficulty: '', scenario: '', outcome: '', technologies: [], milestones: [m(0, 'Do one thing')],
    deliverables: [{ key: 'work', label: 'Your finished work', required: true, needs: 'any', hint: '' }],
    submission: { status: 'not_submitted', submitted_at: null }, capabilities: { attachments: false, review: false, verification: false }, ...o,
  }
}
export { }
