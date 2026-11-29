import { ref } from 'vue'
import { useQueryClient } from '@tanstack/vue-query'
import { toast } from 'vue-sonner'
import { ApiError } from '@/services/http'

/** Runs one admin change: blocks double clicks, reports the outcome and reloads everything that may have changed. */
export function useAction() {
  const qc = useQueryClient()
  const busy = ref(false)
  const error = ref('')
  async function run(change: () => Promise<unknown>, success?: string): Promise<boolean> {
    if (busy.value) return false
    busy.value = true; error.value = ''
    try {
      await change()
      if (success) toast.success(success)
      // careers and skills are what learners (this browser included) choose from
      await Promise.all(['admin', 'careers', 'skills'].map((k) => qc.invalidateQueries({ queryKey: [k] })))
      return true
    } catch (e) {
      const err = e as ApiError
      const usage = err.details?.usage as Record<string, number> | undefined
      error.value = err.message + (usage ? ` Used by: ${Object.entries(usage).map(([k, v]) => `${v} ${k.replace(/_/g, ' ')}`).join(', ')}.` : '')
      toast.error(error.value)
      return false
    } finally { busy.value = false }
  }
  return { run, busy, error }
}
