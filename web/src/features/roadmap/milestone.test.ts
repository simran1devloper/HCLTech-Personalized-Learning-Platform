import { describe, expect, it } from 'vitest'
import { checks, studyLevel } from './milestone'
import type { MilestoneProgress } from '@/types/api'

const m = (over: Partial<MilestoneProgress> = {}) => ({ status: 'up_next', current_level: 0, target_level: 3, level_reached: false, content: null,
  quiz: { attempts: 0, passed: false, pass_score: 0.7, best_score: null, latest_score: null, history: [] }, ...over }) as MilestoneProgress
const done = (x: MilestoneProgress) => checks(x).map((c) => c.done)

describe('milestone checklist', () => {
  it('ticks nothing without records', () => { expect(done(m())).toEqual([false, false, false]) })
  it('keeps a failed quiz unticked and shows its score', () => {
    const x = m({ quiz: { attempts: 1, passed: false, pass_score: 0.7, best_score: 0.4, latest_score: 0.4, history: [] } })
    expect(done(x)).toEqual([false, false, false]); expect(checks(x)[1].detail).toContain('Best 40%')
  })
  it('ticks each item from its own record', () => {
    const x = m({ status: 'completed', content: { session_id: 's', done_sections: 2, total_sections: 2, completed: true, completed_at: '2026-01-02T00:00:00Z' },
      quiz: { attempts: 1, passed: true, pass_score: 0.7, best_score: 0.9, latest_score: 0.9, history: [] } })
    expect(done(x)).toEqual([true, true, true])
  })
  it('explains a reached but unconfirmed level', () => { expect(checks(m({ level_reached: true }))[2].detail).toContain('not yet confirmed') })
  it('picks the study level from the skill level', () => {
    expect([0, 2.5, 4].map((l) => studyLevel(l).level)).toEqual(['Beginner', 'Intermediate', 'Expert'])
  })
})
