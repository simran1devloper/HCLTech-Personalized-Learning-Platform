<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { toast } from 'vue-sonner'
import { AlertTriangle, Check, CircleDashed, ClipboardCheck, Clock, Loader2, Sparkles, Square } from 'lucide-vue-next'
import Card from '@/components/ui/Card.vue'
import CardHeader from '@/components/ui/CardHeader.vue'
import CardContent from '@/components/ui/CardContent.vue'
import Button from '@/components/ui/Button.vue'
import Input from '@/components/ui/Input.vue'
import Badge from '@/components/ui/Badge.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import { normalizeTopic, topicError } from '@/features/assessment/topic'
import { assessmentApi, questionBankApi } from '@/services/api'
import { STAGE_LABELS, useAssessmentGeneration } from '@/features/assessment/useAssessmentGeneration'
import { ApiError } from '@/services/http'
import { uuid } from '@/utils/id'
import { pct, relativeTime } from '@/utils/format'
import type { Assessment, BankSkill } from '@/types/api'

const route = useRoute(); const router = useRouter(); const qc = useQueryClient()
const COUNTS = [3, 5, 10, 15, 20]
const asText = (v: unknown) => (typeof v === 'string' ? v : '')
// Skills come with the learner's previous level and a recommendation flag. They are suggestions: any topic can be typed.
const skills = useQuery({ queryKey: ['bank-skills'], queryFn: ({ signal }) => questionBankApi.skills(undefined, { signal }), staleTime: 60_000 })
const all = computed(() => skills.data.value?.items ?? [])
// ?skill=<id or name> (dashboard, roadmap, Skill Explorer) or ?topic=<text> (links from the tutor and old study links) only prefill: nothing starts by itself
const wantedSkill = asText(route.query.skill)
const topic = ref((asText(route.query.topic) || wantedSkill).slice(0, 80)); const n = ref(10)
watch(all, (items) => {   // a skill id in the address becomes its readable name once the list has loaded
  const hit = items.find((s) => s.skill_id === topic.value || s.skill_id === wantedSkill)
  if (hit && (topic.value === wantedSkill || topic.value === hit.skill_id)) topic.value = hit.name
}, { immediate: true })
const typed = computed(() => normalizeTopic(topic.value))
const skill = computed<BankSkill | undefined>(() => all.value.find((s) => s.name.toLowerCase() === typed.value.toLowerCase()))
const invalid = computed(() => (!topic.value || skill.value ? null : topicError(topic.value)))
const ready = computed(() => !!skill.value || !topicError(topic.value))
const recommended = computed(() => all.value.filter((s) => s.recommended))
const minutes = computed(() => Math.max(1, Math.round((n.value * (skill.value?.est_seconds_per_question || 60)) / 60)))
/** Context handed over by the Skill Explorer (?career=<slug>&intent=learn|revise). */
const explorer = computed(() => (asText(route.query.intent) && wantedSkill ? { skill: wantedSkill, career: asText(route.query.career), revise: route.query.intent === 'revise' } : null))

const offset = ref(0); const limit = 10
const list = useQuery({ queryKey: computed(() => ['assessments', { offset: offset.value, limit }]), queryFn: ({ signal }) => assessmentApi.list({ offset: offset.value, limit }, { signal }), placeholderData: (p) => p })
const idemKey = ref(uuid()) // double-click / retry safe: the same key always maps to the same assessment, even after a server restart
const startError = ref<string | null>(null)
const startNotice = ref<string | null>(null)
const finished = ref<{ id: string; status: 'failed' | 'cancelled'; completed: number; requested: number } | null>(null) // a generation that ended before the requested count
const skillName = ref('')

/** Open the quiz: prime the cache from the persisted attempt, then go to the run page. */
async function openAttempt(id: string) {
  try {
    const d = await assessmentApi.get(id)
    qc.setQueryData(['assessment', id], d)
  } catch { /* the run page loads it itself */ }
  qc.invalidateQueries({ queryKey: ['assessments'] }); qc.invalidateQueries({ queryKey: ['bank-skills'] })
  router.push({ name: 'assessment-run', params: { id } })
}
// Live generation: SSE from the backend (persisted, replayable). Progress is saved questions / requested, never a timer.
const gen = useAssessmentGeneration({
  onTerminal: (s) => {
    qc.invalidateQueries({ queryKey: ['bank-skills'] })
    if (s.status === 'completed') { idemKey.value = uuid(); void openAttempt(s.assessment_id); return }
    finished.value = { id: s.assessment_id, status: s.status as 'failed' | 'cancelled', completed: s.completed, requested: s.requested }
    if (s.status === 'failed') startError.value = gen.message.value || (s.completed ? `Only ${s.completed} of ${s.requested} questions could be prepared.` : 'Questions could not be generated. Please try again.')
    else startNotice.value = s.completed ? `Generation stopped. ${s.completed} of ${s.requested} questions were saved.` : 'Generation stopped.'
    idemKey.value = uuid()
  },
})
const busy = computed(() => gen.active.value) // one generation at a time: the Start button and Enter key are disabled meanwhile
// A refresh (or a second tab) finds the generation that is still running and re-attaches to it.
onMounted(async () => {
  try {
    const { active } = await assessmentApi.activeGeneration()
    if (active && !gen.active.value) { skillName.value = active.skill ?? ''; if (active.skill) topic.value = active.skill; n.value = active.requested ?? n.value; gen.attach(active) }
  } catch { /* not signed in yet / offline: the Start button still works */ }
})
const stageText = computed(() => gen.stopping.value ? 'Stopping…' : gen.reconnecting.value ? 'Connection lost — reconnecting…' : STAGE_LABELS[gen.stage.value] || 'Starting…')
const start = useMutation({
  mutationFn: () => {
    if (!ready.value) throw new Error(topicError(topic.value) ?? 'Choose a skill or type a topic first.')
    if (!COUNTS.includes(n.value)) throw new Error('Choose how many questions you want.')
    return assessmentApi.create(skill.value ? { skill: skill.value.name, n_questions: n.value } : { topic: typed.value, n_questions: n.value }, idemKey.value)
  },
  onMutate: () => { startError.value = null; startNotice.value = null; finished.value = null; skillName.value = skill.value?.name ?? typed.value },
  onSuccess: (a: Assessment) => {
    if (a.status === 'generating') { gen.attach(a); return } // 202: the attempt exists; questions arrive over SSE
    idemKey.value = uuid()
    if (a.status && a.status !== 'open') { gen.attach(a); return }
    // the bank had everything: render the quiz instantly from the response; the page still re-validates against the server
    qc.setQueryData(['assessment', a.assessment_id], { assessment_id: a.assessment_id, skill_id: a.skill_id, skill: a.skill ?? skillName.value, status: 'open', counted: true, started_at: new Date().toISOString(),
      questions: a.questions, total_questions: a.total_questions ?? a.questions.length, answered_questions: 0, answers: {} })
    qc.invalidateQueries({ queryKey: ['assessments'] }); qc.invalidateQueries({ queryKey: ['bank-skills'] })
    if (a.note) toast.info(a.note)
    router.push({ name: 'assessment-run', params: { id: a.assessment_id } })
  },
  onError: (e) => {
    // never silent: an inline, persistent message (a toast alone disappears) that says what happened and what to do
    startError.value = e instanceof ApiError && e.isNetwork ? 'Could not reach the server. Check your connection and try again.' : (e as Error).message || 'The assessment could not be started.'
    idemKey.value = uuid()
  },
})
const total = computed(() => list.data.value?.total ?? 0)
const submitStart = () => { if (!start.isPending.value && !busy.value) start.mutate() } // ignores a second click while a request or a generation is running
</script>

<template>
  <div class="space-y-5">
    <div><h1 class="text-2xl font-semibold">Assess &amp; Learn</h1><p class="text-sm text-muted-foreground">Take a short quiz on a skill or any topic, see where you stand, then get learning content matched to your result.</p></div>
    <p v-if="explorer" class="flex flex-wrap items-center gap-x-2 rounded-lg border bg-accent/50 px-3 py-2 text-sm" data-test="explorer-context">
      <span>{{ explorer.revise ? 'Revising' : 'Learning' }} a skill from the Skill Explorer<template v-if="explorer.career"> for the <strong>{{ explorer.career.replace(/-/g, ' ') }}</strong> career</template>.</span>
      <RouterLink :to="{ name: 'skills', query: { skill: explorer.skill, ...(explorer.career ? { role: explorer.career } : {}) } }" class="text-primary hover:underline">Back to Skill Explorer</RouterLink></p>
    <Card>
      <CardHeader title="Start a quiz" description="This result counts toward your skill level." />
      <CardContent>
        <form class="space-y-4" @submit.prevent="submitStart">
          <div v-if="skills.isPending.value" role="status" aria-label="Loading skills"><Skeleton class="h-9 w-full max-w-xl" /></div>
          <ErrorState v-else-if="skills.isError.value" :message="(skills.error.value as Error).message" @retry="skills.refetch()" />
          <template v-else>
            <div v-if="recommended.length" class="flex flex-wrap items-center gap-2"><span class="inline-flex items-center gap-1 text-xs text-muted-foreground"><Sparkles class="size-3.5" aria-hidden="true" />Recommended</span>
              <button v-for="r in recommended" :key="r.skill_id" type="button" :aria-pressed="r.skill_id === skill?.skill_id" :class="['rounded-full border px-3 py-1 text-xs', r.skill_id === skill?.skill_id ? 'border-primary bg-accent font-medium' : 'hover:bg-accent']" @click="topic = r.name">{{ r.name }}</button></div>
            <div class="flex flex-wrap items-end gap-3">
              <label class="text-sm">Skill or topic<Input v-model="topic" list="topic-suggestions" autocomplete="off" maxlength="80" placeholder="e.g. Python, REST API design…" class="mt-1 block w-72" :aria-invalid="!!invalid" />
                <datalist id="topic-suggestions"><option v-for="s in all" :key="s.skill_id" :value="s.name">{{ s.category }}</option></datalist></label>
              <label class="text-sm">Questions<select v-model.number="n" class="mt-1 block h-9 w-24 field px-2"><option v-for="x in COUNTS" :key="x" :value="x">{{ x }}</option></select></label>
              <Button type="submit" :loading="start.isPending.value" :disabled="!ready || busy">Start</Button>
            </div>
            <p v-if="invalid" class="text-xs text-destructive" role="status">{{ invalid }}</p>
            <div v-if="ready" class="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <span class="inline-flex items-center gap-1"><Clock class="size-3.5" aria-hidden="true" />About {{ minutes }} min</span>
              <Badge v-if="skill?.proficiency != null" tone="info">Your level: {{ skill.proficiency.toFixed(1) }} / 5</Badge><Badge v-else>Not assessed yet</Badge>
            </div>
          </template>
          <div v-if="start.isPending.value && !busy" class="rounded-md border bg-muted/30 p-3 text-sm" role="status" aria-live="polite">Starting {{ skillName }}…</div>
          <div v-if="busy || (finished && gen.requested.value)" class="space-y-3 rounded-md border bg-muted/30 p-3" role="status" aria-live="polite" data-testid="generation-panel">
            <div class="flex items-center justify-between gap-3 text-sm">
              <span class="font-medium">{{ skillName }}: <span data-testid="generation-count" class="tabular-nums">{{ gen.completed.value }} of {{ gen.requested.value }}</span> questions ready<span class="text-muted-foreground"> · {{ gen.progress.value }}%</span></span>
              <Button v-if="busy" size="sm" variant="outline" type="button" :loading="gen.stopping.value" @click="gen.cancel()"><Square class="size-3.5" aria-hidden="true" />Stop</Button>
            </div>
            <div class="h-2 w-full overflow-hidden rounded-full bg-muted" role="progressbar" aria-label="Questions saved" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="gen.progress.value">
              <div class="h-full rounded-full bg-primary transition-all duration-300" :style="{ width: gen.progress.value + '%' }" />
            </div>
            <p v-if="busy" class="text-xs text-muted-foreground" data-testid="generation-stage">{{ stageText }}<span v-if="gen.streamed.value"> · the model has written {{ gen.streamed.value }} question{{ gen.streamed.value === 1 ? '' : 's' }} in this step (checking them now; not counted until saved)</span></p>
            <ol class="flex flex-wrap gap-1.5" aria-label="Question status">
              <li v-for="q in gen.slots.value" :key="q.index" :title="q.concept || undefined" :data-state="q.state"
                :class="['inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs', q.state === 'saved' ? 'border-primary/40 bg-accent' : 'text-muted-foreground']">
                <Check v-if="q.state === 'saved'" class="size-3" aria-hidden="true" /><Loader2 v-else-if="q.state === 'working'" class="size-3 animate-spin" aria-hidden="true" /><CircleDashed v-else class="size-3" aria-hidden="true" />
                <span>Q{{ q.index + 1 }}</span><span class="sr-only">{{ q.state === 'saved' ? 'saved' : q.state === 'working' ? 'in progress' : 'waiting' }}</span>
              </li>
            </ol>
            <p v-if="gen.rejected.value || gen.duplicates.value" class="text-xs text-muted-foreground">{{ gen.rejected.value }} invalid and {{ gen.duplicates.value }} duplicate question(s) were discarded and are being replaced.</p>
            <p v-if="busy" class="text-xs text-muted-foreground">Each question is saved as soon as it is checked, so stopping keeps the ones already prepared.</p>
            <div v-else-if="finished && finished.completed" class="flex flex-wrap items-center gap-2 text-sm">
              <span>{{ finished.completed }} of {{ finished.requested }} questions are saved.</span>
              <Button size="sm" type="button" @click="openAttempt(finished.id)">Continue with {{ finished.completed }}</Button>
              <Button size="sm" variant="outline" type="button" @click="finished = null; submitStart()">Generate again</Button>
            </div>
          </div>
          <p v-if="startNotice" role="status" class="rounded-md border bg-muted/30 p-3 text-sm">{{ startNotice }}</p>
          <div v-if="startError" role="alert" class="flex flex-wrap items-center gap-2 rounded-md border border-destructive/40 bg-destructive/5 p-3 text-sm"><AlertTriangle class="size-4 text-destructive" aria-hidden="true" /><span class="flex-1">{{ startError }}</span>
            <Button v-if="!finished?.completed" size="sm" variant="outline" type="button" @click="submitStart">Try again</Button></div>
        </form>
        <p class="mt-3 text-xs text-muted-foreground">Recently seen questions are avoided where possible. A short quiz samples only part of a skill, so treat results as a guide.</p>
      </CardContent>
    </Card>

    <Card>
      <CardHeader title="History" :description="total ? `${total} quizzes` : undefined" />
      <CardContent>
        <Skeleton v-if="list.isPending.value" class="h-40" />
        <ErrorState v-else-if="list.isError.value" :message="(list.error.value as Error).message" @retry="list.refetch()" />
        <EmptyState v-else-if="!list.data.value?.items.length" :icon="ClipboardCheck" title="No quizzes yet" description="Start one above to build evidence for a skill." />
        <template v-else>
          <div class="overflow-x-auto"><table class="w-full text-sm"><caption class="sr-only">Quiz history</caption>
            <thead><tr class="border-b text-left text-xs text-muted-foreground"><th scope="col" class="py-2 pr-3 font-medium">Skill</th><th scope="col" class="px-3 font-medium">Status</th><th scope="col" class="px-3 font-medium">Score</th><th scope="col" class="px-3 font-medium">Questions</th><th scope="col" class="px-3 font-medium">When</th><th scope="col" class="pl-3"><span class="sr-only">Open</span></th></tr></thead>
            <tbody><tr v-for="a in list.data.value.items" :key="a.assessment_id" class="border-b last:border-0">
              <th scope="row" class="py-2 pr-3 text-left font-medium">{{ a.skill }} <Badge v-if="a.counted === false">Not counted</Badge></th>
              <td class="px-3"><Badge :tone="a.status === 'completed' ? 'success' : 'warning'">{{ a.status === 'completed' ? 'Completed' : 'In progress' }}</Badge></td>
              <td class="px-3 tabular-nums">{{ a.status === 'completed' ? pct(a.score) : '—' }}</td><td class="px-3 tabular-nums">{{ a.n_questions }}</td>
              <td class="px-3 text-muted-foreground">{{ relativeTime(a.completed_at ?? a.started_at) }}</td>
              <td class="pl-3 text-right"><RouterLink :to="{ name: 'assessment-run', params: { id: a.assessment_id } }" class="text-primary hover:underline">{{ a.status === 'completed' ? 'Review' : 'Resume' }}<span class="sr-only"> {{ a.skill }}</span></RouterLink></td></tr></tbody></table></div>
          <div v-if="total > limit" class="mt-3 flex items-center justify-between text-xs text-muted-foreground"><span>{{ offset + 1 }}–{{ Math.min(offset + limit, total) }} of {{ total }}</span>
            <span class="flex gap-2"><Button size="sm" variant="outline" :disabled="offset === 0" @click="offset = Math.max(0, offset - limit)">Previous</Button><Button size="sm" variant="outline" :disabled="offset + limit >= total" @click="offset += limit">Next</Button></span></div>
        </template>
      </CardContent>
    </Card>
  </div>
</template>
