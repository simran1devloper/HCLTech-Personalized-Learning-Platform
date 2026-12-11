import type { MilestoneProgress } from '@/types/api'

export const pct = (score: number) => `${Math.round(score * 100)}%`
export const shortDate = (iso: string) => new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })

/** The study-guide level that fits a skill level (0–5); the bands match the backend's. */
export const studyLevel = (level: number) => ({
  level: level < 2 ? 'Beginner' as const : level < 3.75 ? 'Intermediate' as const : 'Expert' as const,
  score: Math.round(Math.min(5, Math.max(0, level)) * 2),
})

export interface Check { key: 'content' | 'quiz' | 'level'; label: string; done: boolean; detail: string }

/** Words for the backend's activity records. Nothing is decided here: every `done` is a stored fact. */
export function checks(m: MilestoneProgress): Check[] {
  const { content: c, quiz: q } = m
  const content = !c ? 'No study guide yet. Select Start learning to create one.'
    : c.completed && c.completed_at ? `All ${c.total_sections} sections understood on ${shortDate(c.completed_at)}`
      : `${c.done_sections} of ${c.total_sections} sections marked understood`
  const quiz = q.best_score == null ? `Not attempted. Pass mark ${pct(q.pass_score)}.`
    : `Best ${pct(q.best_score)}, latest ${pct(q.latest_score ?? q.best_score)}, ${q.attempts} attempt${q.attempts > 1 ? 's' : ''}${q.passed ? '' : `. Pass mark ${pct(q.pass_score)}, try again.`}`
  const done = m.status === 'completed'
  const level = done ? `Level ${m.current_level.toFixed(1)}, target ${m.target_level.toFixed(1)}`
    : m.level_reached ? 'Level reached, not yet confirmed'
      : `Level ${m.current_level.toFixed(1)} of ${m.target_level.toFixed(1)} needed`
  return [
    { key: 'content', label: 'Study the material (recommended)', done: !!c?.completed, detail: content },
    { key: 'quiz', label: 'Pass a quiz', done: q.passed, detail: quiz },
    { key: 'level', label: 'Skill level confirmed (completes the milestone)', done, detail: level },
  ]
}
