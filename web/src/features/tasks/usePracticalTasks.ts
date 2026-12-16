import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { taskApi } from '@/services/api'
import type { PracticalTaskSummary } from '@/types/api'

/** Every skill's task and the learner's progress on it, by skill id. One shared request however many places show it. */
export function usePracticalTasks() {
  const q = useQuery({ queryKey: ['practical-tasks'], queryFn: ({ signal }) => taskApi.list({ signal }) })
  return computed<Record<string, PracticalTaskSummary>>(() => Object.fromEntries((q.data.value?.items ?? []).map((t) => [t.skill_id, t])))
}
