import type { Milestone, Roadmap } from '@/types/api'

export interface VersionDiff {
  added: Milestone[]; removed: Milestone[]
  statusChanged: { skill: string; from: string; to: string }[]
  hoursDelta: number
}
const live = (r: Roadmap) => r.milestones.filter((m) => m.status !== 'superseded')

/** Presentational comparison of two stored versions (what is in each), not a recomputation of priorities. */
export function compareVersions(a: Roadmap, b: Roadmap): VersionDiff {
  const key = (m: Milestone) => `${m.skill_id}:${m.kind}`
  const am = new Map(live(a).map((m) => [key(m), m])), bm = new Map(live(b).map((m) => [key(m), m]))
  return {
    added: [...bm].filter(([k]) => !am.has(k)).map(([, m]) => m),
    removed: [...am].filter(([k]) => !bm.has(k)).map(([, m]) => m),
    statusChanged: [...bm].filter(([k, m]) => am.has(k) && am.get(k)!.status !== m.status).map(([k, m]) => ({ skill: m.skill_name, from: am.get(k)!.status, to: m.status })),
    hoursDelta: +(b.total_hours - a.total_hours).toFixed(1),
  }
}

type Scheduled = { order: number; estimated_hours: number; status: string }
export interface WeekBlock<M> { label: string; scheduled: boolean; items: { m: M; weeks: string | null }[] }

const range = (a: number, b: number) => (a === b ? `Week ${a}` : `Weeks ${a}–${b}`)

/** Schedules open milestones one after another at the learner's weekly hours: each gets the weeks it really spans, and they are grouped
 *  by the N-week block they start in. Finished milestones take no time and are listed first. */
export function weekBlocks<M extends Scheduled>(milestones: M[], hoursPerWeek: number, blockWeeks = 4): WeekBlock<M>[] {
  const per = Math.max(0.5, hoursPerWeek)
  const done: WeekBlock<M>['items'] = []
  const blocks = new Map<number, { m: M; start: number; end: number }[]>()
  let hours = 0
  for (const m of [...milestones].sort((x, y) => x.order - y.order)) {
    if (m.status === 'completed' || m.status === 'skipped_mastered') { done.push({ m, weeks: null }); continue }
    const start = Math.floor(hours / per) + 1
    hours += m.estimated_hours
    const end = Math.max(start, Math.ceil(hours / per - 1e-9))
    const idx = Math.floor((start - 1) / blockWeeks)
    blocks.set(idx, [...(blocks.get(idx) ?? []), { m, start, end }])
  }
  const planned = [...blocks.values()].map((items) => ({
    label: range(items[0].start, Math.max(...items.map((i) => i.end))), scheduled: true,
    items: items.map((i) => ({ m: i.m, weeks: range(i.start, i.end) })),
  }))
  return done.length ? [{ label: 'Completed', scheduled: false, items: done }, ...planned] : planned
}
