<script lang="ts">
const FOLLOWUPS = 'followups'
</script>
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useOnline } from '@vueuse/core'
import { toast } from 'vue-sonner'
import { AlertTriangle, ArrowLeft, ArrowRight, Bookmark, CheckCircle2, Clock, Layers, Play, RefreshCw, Send, WifiOff } from 'lucide-vue-next'
import Input from '@/components/ui/Input.vue'
import VersionsDialog from '@/features/workspace/VersionsDialog.vue'
import SectionBody from '@/features/history/SectionBody.vue'
import { isExtra } from '@/features/history/historyUi'
import { useContentHistoryStore } from '@/stores/contentHistory'
import Card from '@/components/ui/Card.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import PipelineMonitor from '@/features/workspace/PipelineMonitor.vue'
import WorkspaceHeader from '@/features/workspace/WorkspaceHeader.vue'
import SectionNav from '@/features/workspace/SectionNav.vue'
import SectionRail from '@/features/workspace/SectionRail.vue'
import RichSection from '@/features/workspace/RichSection.vue'
import KnowledgeCheck from '@/features/workspace/KnowledgeCheck.vue'
import NotesBox from '@/features/workspace/NotesBox.vue'
import SessionTask from '@/features/tasks/SessionTask.vue'
import ModuleNav from '@/features/course/ModuleNav.vue'
import { useWorkspace } from '@/features/workspace/useWorkspace'
import RoadmapReturn from '@/features/roadmap/RoadmapReturn.vue'
import { conceptsOf, readMinutes } from '@/features/workspace/derive'

/** The study workspace: every saved study guide and learning plan opens here. A refresh restores it; nothing is generated unless the learner asks
 *  (or arrives with ?resume=1 from "Generate" / "Continue"). */
const route = useRoute(); const router = useRouter()
const pointer = useContentHistoryStore(); const online = useOnline()
const routeId = computed(() => String(route.params.id))
const ws = useWorkspace(routeId)
const q = route.query
const current = ref(typeof q.s === 'string' ? q.s : '')
const topic = computed(() => ws.plan.value?.skill ?? ws.detail.data.value?.topic ?? '')
const level = computed(() => ws.level.value)

watch(() => ws.detail.data.value, (d) => { if (d) pointer.remember(d.id, d.title) })
watch(() => ws.notFound.value, (gone) => { if (gone) pointer.forget(routeId.value) })
watch(() => ws.core.value, (c) => { if (c.length && current.value !== FOLLOWUPS && !c.some((x) => x.key === current.value)) current.value = c[0].key }, { immediate: true })
watch(current, (k) => { if (k) router.replace({ query: { ...route.query, s: k } }) })

// ?resume=1: write what is missing exactly once, only after the saved state has loaded and only if nobody else is writing it
const resumed = ref(false)
watch(() => ws.detail.data.value, async (d) => {
  if (!d || !route.query.resume || resumed.value) return
  resumed.value = true
  const query = { ...route.query }; delete query.resume
  await router.replace({ query })
  if (d.sections.some((s) => !isExtra(s.section_key) && s.status !== 'COMPLETED') && !d.active_jobs.length) await ws.generateMissing()
}, { immediate: true })

const versionsFor = ref('')
const ask = ref('')
async function followUp() {
  const text = ask.value.trim(); if (text.length < 3) return
  if (await ws.followUp(text)) { ask.value = ''; toast.success('Added to this session') }
}
const busy = computed(() => ws.stream.running.value || !online.value)
const version = computed(() => ws.detail.data.value?.sections.find((s) => s.section_key === current.value)?.content_version ?? 1)

const hasContent = (k: string) => k in ws.sections.value
const NO_CHECK = ['real_world_applications', 'interview_qa', 'viva_voice', 'learning_roadmap', 'flashcards', 'recommendations']   // nothing to quiz, or already question-and-answer
// A section that is still being written shows its provisional text as it arrives; the validated section replaces it. Only finished sections count as content.
const previewing = computed(() => !hasContent(current.value) && current.value in ws.previews.value)
const shownValue = computed(() => (hasContent(current.value) ? ws.sections.value[current.value] : ws.previews.value[current.value]))
const row = computed(() => ws.rows.value.find((r) => r.key === current.value))
const idx = computed(() => ws.core.value.findIndex((c) => c.key === current.value))
const prev = computed(() => ws.core.value[idx.value - 1] ?? null)
const nextSec = computed(() => ws.core.value[idx.value + 1] ?? null)
const recommended = computed(() => ws.core.value.find((c, i) => i > idx.value && !ws.stateOf(c.key).understood && hasContent(c.key)) ?? ws.core.value.find((c) => !ws.stateOf(c.key).understood && c.key !== current.value && hasContent(c.key)) ?? null)
const st = computed(() => ws.stateOf(current.value))
const minutes = computed(() => readMinutes(ws.sections.value[current.value]))
const conceptCount = computed(() => conceptsOf(ws.sections.value.key_concepts).length)
const states = computed(() => ws.stateQ.data.value?.sections ?? {})

// reading progress: opening a section that has content marks it as read (once)
watch([current, () => hasContent(current.value)], ([k, has]) => { if (k && has && k !== FOLLOWUPS && !ws.stateOf(k).opened_at) ws.setState(k, { opened: true }) }, { immediate: true })
function onKey(e: KeyboardEvent) {
  if (!e.altKey || (e.target as HTMLElement)?.matches?.('input,textarea,select')) return
  if (e.key === 'ArrowRight' && nextSec.value) { e.preventDefault(); current.value = nextSec.value.key }
  if (e.key === 'ArrowLeft' && prev.value) { e.preventDefault(); current.value = prev.value.key }
}
onMounted(() => window.addEventListener('keydown', onKey)); onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
const askTutor = () => router.push({ name: 'tutor', query: { skill: topic.value, ask: `Help me understand “${row.value?.title ?? ''}” in ${topic.value}. What should I focus on?` } })
const tokens = computed(() => (ws.report.data.value ? { input: ws.report.data.value.totals.input_tokens, output: ws.report.data.value.totals.output_tokens } : undefined))
</script>

<template>
  <div class="mx-auto max-w-7xl space-y-4">
    <div class="flex items-center gap-2"><Button size="icon" variant="ghost" aria-label="Back to Content History" @click="router.push({ name: 'history' })"><ArrowLeft /></Button>
      <div class="min-w-0"><h1 class="truncate text-xl font-semibold leading-tight">{{ ws.detail.data.value?.title ?? 'Study workspace' }}</h1><p class="text-xs text-muted-foreground">Your learning workspace. Saved automatically.</p></div></div>
    <div v-if="!online" role="status" class="flex items-center gap-2 rounded-md border border-warning bg-warning/10 p-3 text-sm"><WifiOff class="size-4" aria-hidden="true" />You are offline. Saved content stays readable; generation needs a connection.</div>

    <ErrorState v-if="ws.notFound.value" message="This study session no longer exists." :retryable="false" />
    <template v-else>
      <Skeleton v-if="!topic" class="h-24" role="status" aria-label="Loading study session" />
      <WorkspaceHeader v-else :topic="topic" :level="level" :profile="ws.profile.value" :progress="ws.reading.value" />

      <Card v-if="ws.plan.value" class="flex flex-wrap items-center justify-between gap-2 p-3 text-sm" data-test="plan-source"><span>Built from your <strong>{{ ws.plan.value.skill }}</strong> quiz ({{ ws.plan.value.overall_score }}%). Targets: {{ ws.plan.value.recommended_concepts.join(', ') }}.</span>
        <RouterLink class="font-medium text-primary hover:underline" :to="{ name: 'assessment-run', params: { id: ws.plan.value.source_assessment_id } }">View quiz results</RouterLink></Card>
      <p v-if="ws.detail.data.value?.active_jobs.length && !ws.stream.running.value" role="status" class="rounded-md border bg-muted/40 p-3 text-sm">Generation is in progress for this session. This page updates automatically.</p>

      <RoadmapReturn v-if="topic" :skill-name="topic" :refresh-key="ws.reading.value" />

      <PipelineMonitor :rows="ws.rows.value" :running="ws.stream.running.value" :topic="topic" :tokens="tokens" :error="ws.stream.error.value"
        @cancel="ws.cancel()" @retry="ws.retry($event)" @continue="ws.generateMissing()" />

      <div class="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_17rem]">
        <div class="min-w-0 space-y-3">
          <ModuleNav :session-id="routeId" @rewrite="current = 'deep_dive'; ws.regenerate('deep_dive')" />
          <SessionTask :session-id="routeId" :understood="ws.stateQ.data.value?.progress.understood ?? 0" :total="ws.stateQ.data.value?.progress.total ?? 0" />
          <SectionNav :rows="ws.rows.value" :current="current" :states="states" @select="current = $event" />
          <Button v-if="ws.extras.value.length" size="sm" :variant="current === FOLLOWUPS ? 'secondary' : 'outline'" :aria-pressed="current === FOLLOWUPS" @click="current = FOLLOWUPS">Follow-ups ({{ ws.extras.value.length }})</Button>
          <Card :id="`panel-${current}`" role="tabpanel" :aria-labelledby="`tab-${current}`" tabindex="0" class="space-y-4 p-5">
            <template v-if="current === FOLLOWUPS">
              <h2 class="text-xl font-semibold">Follow-ups</h2>
              <section v-for="x in ws.extras.value" :key="x.section_key" class="space-y-2 border-t pt-3"><h3 class="text-sm font-semibold">{{ x.section_title }}</h3><SectionBody :section-key="x.section_key" :value="ws.sections.value[x.section_key]" /></section>
            </template>
            <template v-else-if="row">
              <div class="flex flex-wrap items-start justify-between gap-3">
                <div class="min-w-0"><h2 class="text-xl font-semibold" data-test="section-title">{{ row.title }}</h2>
                  <p class="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground"><span v-if="minutes" class="inline-flex items-center gap-1"><Clock class="size-3.5" aria-hidden="true" />{{ minutes }} min read</span>
                    <span v-if="conceptCount" class="inline-flex items-center gap-1"><Layers class="size-3.5" aria-hidden="true" />{{ conceptCount }} key concepts</span><Badge v-if="level">{{ level }}</Badge></p></div>
                <div v-if="hasContent(current)" class="flex items-center gap-2">
                  <Button size="sm" variant="outline" :aria-pressed="st.bookmarked" @click="ws.setState(current, { bookmarked: !st.bookmarked })"><Bookmark :class="st.bookmarked && 'fill-current'" /> {{ st.bookmarked ? 'Bookmarked' : 'Bookmark' }}</Button>
                  <Button size="sm" :variant="st.understood ? 'secondary' : 'default'" :aria-pressed="st.understood" @click="ws.setState(current, { understood: !st.understood })"><CheckCircle2 /> {{ st.understood ? 'Understood' : 'Mark as Understood' }}</Button></div>
              </div>

              <div v-if="hasContent(current)" class="flex flex-wrap items-center gap-2 text-xs text-muted-foreground"><span>Version {{ version }}</span>
                <Button size="sm" variant="outline" :disabled="busy" @click="ws.regenerate(current)"><RefreshCw /> Regenerate</Button>
                <Button size="sm" variant="ghost" @click="versionsFor = current">Versions</Button></div>

              <p v-if="previewing" class="text-xs text-muted-foreground" role="status" data-testid="section-writing">Writing this section now… the text below is a live preview and is checked when it finishes.</p>
              <RichSection v-if="hasContent(current) || previewing" :section-key="current" :value="shownValue" :concepts="ws.sections.value.key_concepts" :streaming="previewing || (ws.stream.running.value && row.status === 'running')" />
              <div v-else-if="row.status === 'running' || row.status === 'queued'" class="space-y-2" role="status"><p class="text-sm text-muted-foreground">{{ row.status === 'running' ? 'Writing this section now…' : 'Queued. It will appear here as soon as it is written.' }} You can read finished sections meanwhile.</p><Skeleton class="h-4 w-3/4" /><Skeleton class="h-4 w-full" /><Skeleton class="h-4 w-5/6" /></div>
              <EmptyState v-else :icon="row.status === 'failed' ? AlertTriangle : Play" :title="row.status === 'failed' ? 'This section could not be generated' : 'This section has not been generated yet'" :description="row.error ?? 'Nothing else is regenerated.'">
                <Button :disabled="busy" @click="ws.retry(current)"><RefreshCw /> {{ row.status === 'failed' ? 'Retry this section' : 'Generate this section' }}</Button></EmptyState>

              <template v-if="hasContent(current)">
                <KnowledgeCheck v-if="!NO_CHECK.includes(current)" :key="`kc-${current}-${version}`" :session-id="routeId" :section-key="current" />
                <NotesBox :key="`n-${current}`" :section-key="current" :saved="st.note" @save="ws.setState(current, { note: $event })" />
              </template>
              <div class="flex items-center justify-between border-t pt-3">
                <Button variant="outline" :disabled="!prev" @click="prev && (current = prev.key)"><ArrowLeft /> {{ prev ? prev.title : 'Previous' }}</Button>
                <Button variant="outline" :disabled="!nextSec" @click="nextSec && (current = nextSec.key)">{{ nextSec ? nextSec.title : 'Next' }} <ArrowRight /></Button></div>
            </template>
          </Card>
          <Card class="p-4"><form class="flex flex-wrap gap-2" data-test="follow-up" @submit.prevent="followUp"><Input v-model="ask" aria-label="Ask a follow-up" maxlength="500" class="flex-1" :disabled="busy" placeholder="Ask for more: “Explain idempotency with a practical example…”" />
            <Button type="submit" :disabled="ask.trim().length < 3 || busy"><Send /> Add to this session</Button></form>
            <p class="mt-2 text-xs text-muted-foreground">New content is added alongside your existing sections; nothing already saved is overwritten.</p></Card>
          <p class="text-xs text-muted-foreground">AI-generated material can contain errors — verify important facts against official documentation. Alt+←/→ moves between sections.</p>
        </div>
        <SectionRail :rows="ws.rows.value" :current="current" :states="states" :progress="ws.reading.value" :next="recommended" @select="current = $event" @tutor="askTutor" />
      </div>
    </template>
    <VersionsDialog v-model:section-key="versionsFor" :session-id="routeId" @restored="ws.reload()" />
  </div>
</template>
