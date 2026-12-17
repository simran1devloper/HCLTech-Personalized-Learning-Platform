export const STATUS_LABEL = { not_started: 'Not started', in_progress: 'In progress', done: 'Done' } as const
/** What the learner has done, from the milestones they have completed. Separate from whether the project has been submitted. */
export function workLabel(done: number, total: number) {
  return done === 0 ? 'Not started' : done >= total ? 'All milestones complete' : 'In progress'
}
