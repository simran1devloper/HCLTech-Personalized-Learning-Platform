import { useIsMutating, useMutation, useQueryClient } from '@tanstack/vue-query'
import { computed } from 'vue'
import { toast } from 'vue-sonner'
import { careerApi } from '@/services/api'
import { keys } from '@/composables/queries'
import type { Goal } from '@/types/api'

/** The one way to change the career goal. Every page reads the goal from the same cache, which is updated here *before* the
 *  server answers, so switching pages during a slow save never shows the old career. A failed save restores it. */
export function useSaveGoal() {
  const qc = useQueryClient()
  return useMutation({
    mutationKey: keys.saveGoal,
    mutationFn: (g: { role_slug: string; hours_per_week: number }) => careerApi.createGoal(g),
    onMutate: async (g) => {
      await qc.cancelQueries({ queryKey: keys.goals })
      const before = qc.getQueryData<Goal[]>(keys.goals)
      qc.setQueryData<Goal[]>(keys.goals, [...(before ?? []), { ...g, goal_id: `saving-${Date.now()}`, created_at: new Date().toISOString() }])
      return { before }
    },
    onError: (e: Error, _g, ctx) => { qc.setQueryData(keys.goals, ctx?.before); toast.error(e.message) },
    onSettled: () => {
      // Dashboard figures and the skill graph reload in the background; the save only waits for what the pages switch on.
      for (const k of ['analytics', 'career-graph']) qc.invalidateQueries({ queryKey: [k] })
      return Promise.all(['goals', 'roadmap'].map((k) => qc.invalidateQueries({ queryKey: [k] })))
    },
  })
}

/** True while a goal save (and the reload after it) is in progress, whichever page started it. */
export function useGoalSaving() {
  const n = useIsMutating({ mutationKey: keys.saveGoal })
  return computed(() => n.value > 0)
}
