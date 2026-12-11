import { describe, expect, it } from 'vitest'
import { compareVersions, weekBlocks } from './compare'
import type { Milestone, Roadmap } from '@/types/api'

const m = (skill: string, status: Milestone['status'] = 'pending', hours = 10, order = 1, kind = 'learn'): Milestone => ({ item_id: skill + kind, skill_id: skill, skill_name: skill, order, kind, from_level: 0, target_level: 3, prerequisites: [], estimated_hours: hours, objectives: [], resource_ids: [], checkpoint: '', completion_criteria: { min_proficiency: 3, min_confidence: 0.5 }, status, blocked_by: [], completed_at: null })
const rm = (ms: Milestone[], v = 1, per = 5): Roadmap => ({ roadmap_id: 'r', learner_id: 'u', goal: 'g', version: v, hours_per_week: per, milestones: ms, total_hours: ms.filter((x) => !['completed', 'skipped_mastered', 'superseded'].includes(x.status)).reduce((a, x) => a + x.estimated_hours, 0), estimated_weeks: 0, created_at: '', change_summary: [] })

describe('roadmap compare', () => {
  it('reports added, removed, status changes and hours delta', () => {
    const a = rm([m('py'), m('sql'), m('redis')]); const b = rm([m('py', 'completed'), m('sql'), m('docker')], 2)
    const d = compareVersions(a, b)
    expect(d.added.map((x) => x.skill_name)).toEqual(['docker']); expect(d.removed.map((x) => x.skill_name)).toEqual(['redis'])
    expect(d.statusChanged).toEqual([{ skill: 'py', from: 'pending', to: 'completed' }]); expect(d.hoursDelta).toBe(-10)
  })
  it('ignores superseded milestones', () => { expect(compareVersions(rm([m('a')]), rm([m('a'), m('b', 'superseded')])).added).toEqual([]) })
  const plan = (ms: Milestone[], per = 5) => weekBlocks(ms, per).map((b) => [b.label, b.items.map((i) => i.weeks)])
  it('groups milestones by the 4-week block they start in, with the weeks each one spans', () => {
    expect(plan([m('a', 'pending', 10, 1), m('b', 'pending', 10, 2), m('c', 'pending', 10, 3)])).toEqual([['Weeks 1–4', ['Weeks 1–2', 'Weeks 3–4']], ['Weeks 5–6', ['Weeks 5–6']]])
  })
  it('shows that a long skill runs past four weeks', () => {
    expect(plan([m('a', 'pending', 30, 1), m('b', 'pending', 5, 2)])).toEqual([['Weeks 1–6', ['Weeks 1–6']], ['Week 7', ['Week 7']]])
  })
  it('lists completed work separately without using schedule time', () => {
    expect(plan([m('a', 'completed', 100, 1), m('b', 'pending', 10, 2)])).toEqual([['Completed', [null]], ['Weeks 1–2', ['Weeks 1–2']]])
  })
})
