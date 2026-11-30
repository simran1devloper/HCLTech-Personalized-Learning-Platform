import { computed, ref, type Ref } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { toast } from 'vue-sonner'
import { historyApi, workspaceApi } from '@/services/api'
import { ApiError } from '@/services/http'
import { useContentStream } from '@/features/study/useContentStream'
import { isExtra } from '@/features/history/historyUi'
import { titleOf, WORKSPACE_TITLES } from './titles'
import { monitorRows, summarizeRows } from './monitor'
import { progressOf } from './derive'
import type { SectionState, StudyProfile } from '@/types/api'

export interface PlanMeta { skill: string; source_assessment_id: string; recommended_concepts: string[]; overall_score: number; focus?: string }

/** The study workspace state machine, for every saved session (full study guide or learning plan). Server state (session, content, reading state,
 *  pipeline report) comes from TanStack Query and survives a refresh; the SSE stream only adds the sections still being written. Completed sections are
 *  never regenerated unless the learner asks for a new version. */
export function useWorkspace(sessionId: Ref<string>) {
  const qc = useQueryClient()
  const stream = useContentStream()
  const id = sessionId

  // while another tab or device is generating, keep asking until it settles
  const polling = (jobs?: unknown[]) => (!stream.running.value && jobs?.length ? 3000 : false)
  const detail = useQuery({ queryKey: computed(() => ['content-session', id.value]), queryFn: ({ signal }) => historyApi.get(id.value, { signal }),
    retry: (n, e) => !(e instanceof ApiError && e.status === 404) && n < 2, refetchInterval: (q) => polling(q.state.data?.active_jobs) })
  const content = useQuery({ queryKey: computed(() => ['content-session', id.value, 'content']), queryFn: ({ signal }) => historyApi.content(id.value, { signal }), retry: false,
    refetchInterval: () => polling(detail.data.value?.active_jobs) })
  const stateQ = useQuery({ queryKey: computed(() => ['workspace-state', id.value]), queryFn: ({ signal }) => workspaceApi.state(id.value, { signal }) })
  const report = useQuery({ queryKey: computed(() => ['workspace-pipeline', id.value]), queryFn: ({ signal }) => workspaceApi.pipeline(id.value, { signal }),
    refetchInterval: () => polling(detail.data.value?.active_jobs) })

  const sections = computed<Record<string, unknown>>(() => ({ ...(content.data.value?.sections ?? {}), ...Object.fromEntries(Object.entries(stream.sections).filter(([k]) => !stream.failed.value.includes(k))) }))
  // Provisional text/items of sections that are still being written (from `chunk` events). Never authoritative: a completed section always wins and
  // replaces the preview, and previews never count as "content" for navigation, reading time or knowledge checks.
  const previews = computed<Record<string, unknown>>(() => {
    const out: Record<string, unknown> = {}
    for (const [k, p] of Object.entries(stream.partial)) {
      if (k in sections.value) continue
      if (p.items.length) out[k] = p.items
      else if (p.text.trim()) out[k] = p.text
    }
    return out
  })
  const core = computed(() => (detail.data.value?.sections ?? Object.keys(WORKSPACE_TITLES).map((k) => ({ section_key: k, section_title: titleOf(k), status: 'NOT_STARTED' }))).filter((s) => !isExtra(s.section_key))
    .map((s) => ({ key: s.section_key, title: titleOf(s.section_key, s.section_title) })))
  /** Content added by follow-up questions. */
  const extras = computed(() => (detail.data.value?.sections ?? []).filter((s) => isExtra(s.section_key) && s.section_key in sections.value))
  const rows = computed(() => monitorRows(core.value, stream.pipeline.stages.value, report.data.value?.sections, stream.running.value))
  const summary = computed(() => summarizeRows(rows.value))
  const profile = computed<StudyProfile | null>(() => ((detail.data.value?.context as { profile?: StudyProfile } | undefined)?.profile) ?? null)
  const plan = computed(() => (detail.data.value?.metadata as { plan?: PlanMeta } | undefined)?.plan)
  const level = computed(() => (detail.data.value?.metadata as { request?: { level: string } } | undefined)?.request?.level ?? detail.data.value?.learning_level ?? '')
  const reading = computed(() => progressOf(core.value.map((c) => c.key), stateQ.data.value?.sections ?? {}))

  // ---- generation: always through the saved session's own endpoints
  const refresh = () => Promise.all(['content-session', 'workspace-state', 'workspace-pipeline', 'content-sessions'].map((k) => qc.invalidateQueries({ queryKey: [k] })))
  const asked = ref(false)
  async function run(path: string, body: unknown = {}, only?: string[]) {
    asked.value = true
    const ok = await stream.run(path, body, only)
    await refresh()
    if (stream.error.value) toast.error(stream.error.value)
    return ok
  }
  /** After the stored version changed outside a run (a version was restored), the stored copy is the only truth. */
  const reload = () => { for (const k of Object.keys(stream.sections)) delete stream.sections[k]; return refresh() }
  const generateMissing = () => run(historyApi.path.cont(id.value))
  const retry = (key: string) => run(historyApi.path.generate(id.value, key), {}, [key])
  const regenerate = (key: string) => run(historyApi.path.regenerate(id.value, key), {}, [key])
  const followUp = (instruction: string) => run(historyApi.path.cont(id.value), { instruction })
  const cancel = () => { stream.stop(); toast.info('Stopped. Finished sections are saved; you can continue any time.') }

  // ---- reading state (optimistic, persisted)
  const blank: SectionState = { understood: false, bookmarked: false, note: '', opened_at: null }
  const mutate = useMutation({
    mutationFn: ({ key, patch }: { key: string; patch: { understood?: boolean; bookmarked?: boolean; note?: string; opened?: boolean } }) => workspaceApi.setState(id.value, key, patch),
    onMutate: async ({ key, patch }) => {
      await qc.cancelQueries({ queryKey: ['workspace-state', id.value] })
      const prev = qc.getQueryData<{ sections: Record<string, SectionState>; progress: unknown }>(['workspace-state', id.value])
      if (prev) qc.setQueryData(['workspace-state', id.value], { ...prev, sections: { ...prev.sections, [key]: { ...blank, ...prev.sections[key], ...(patch.understood !== undefined && { understood: patch.understood }), ...(patch.bookmarked !== undefined && { bookmarked: patch.bookmarked }), ...(patch.note !== undefined && { note: patch.note }), ...(patch.opened && { opened_at: new Date().toISOString() }) } } })
      return { prev }
    },
    onError: (e, _v, ctx) => { if (ctx?.prev) qc.setQueryData(['workspace-state', id.value], ctx.prev); toast.error((e as Error).message) },
    onSettled: () => qc.invalidateQueries({ queryKey: ['workspace-state', id.value] }),
  })
  const setState = (key: string, patch: { understood?: boolean; bookmarked?: boolean; note?: string; opened?: boolean }) => { mutate.mutate({ key, patch }) }
  const stateOf = (key: string): SectionState => stateQ.data.value?.sections[key] ?? { understood: false, bookmarked: false, note: '', opened_at: null }

  const notFound = computed(() => detail.error.value instanceof ApiError && detail.error.value.status === 404)
  return { id, stream, detail, content, report, sections, previews, core, extras, rows, summary, profile, plan, level, reading, reload, generateMissing, retry, regenerate, followUp, cancel, setState, stateOf, notFound, stateQ }
}
