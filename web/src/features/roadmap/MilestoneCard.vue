<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useMutation } from '@tanstack/vue-query'
import { toast } from 'vue-sonner'
import { CheckCircle2, Circle, Clock, Lock } from 'lucide-vue-next'
import Card from '@/components/ui/Card.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Progress from '@/components/ui/Progress.vue'
import { checks, pct, shortDate, studyLevel } from './milestone'
import { historyApi } from '@/services/api'
import PracticalTask from '@/features/tasks/PracticalTask.vue'
import { STATUS_LABEL } from '@/features/tasks/status'
import { usePracticalTasks } from '@/features/tasks/usePracticalTasks'
import type { MilestoneProgress } from '@/types/api'

const props = defineProps<{ m: MilestoneProgress; next?: boolean; weeks?: string | null }>()
const router = useRouter()
const STATE = {
  completed: { label: 'Completed', tone: 'success', icon: CheckCircle2 }, in_progress: { label: 'In progress', tone: 'info', icon: Clock },
  up_next: { label: 'Up next', tone: 'neutral', icon: Circle }, locked: { label: 'Locked', tone: 'warning', icon: Lock },
} as const
const state = computed(() => STATE[props.m.status])
const tasks = usePracticalTasks()
const task = computed(() => tasks.value[props.m.skill_id])
const showTask = ref(false)
const list = computed(() => checks(props.m))
const ticked = computed(() => list.value.filter((c) => c.done).length)
const takeQuiz = () => router.push({ name: 'assessments', query: { skill: props.m.skill_name } })
// no guide yet: open a study session for this skill at the learner's level; the workspace then writes it
const startGuide = useMutation({
  mutationFn: () => historyApi.create({ topic: props.m.skill_name, ...studyLevel(props.m.current_level) }),
  onSuccess: (s) => router.push({ name: 'study-learn', params: { id: s.id }, query: { resume: '1' } }),
  onError: (e) => toast.error((e as Error).message),
})
const learn = () => (props.m.content ? router.push({ name: 'study-learn', params: { id: props.m.content.session_id } }) : startGuide.mutate())
const openResult = (id: string) => router.push({ name: 'assessment-run', params: { id } })
</script>

<template>
  <Card class="p-3" :class="next ? 'border-primary' : ''" role="article" :aria-label="m.skill_name" :data-status="m.status">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h3 class="flex flex-wrap items-center gap-2 font-medium">
        <component :is="state.icon" class="size-4" aria-hidden="true" />{{ m.order }}. {{ m.skill_name }}
        <Badge v-if="next" tone="info">Next step</Badge><Badge v-else :tone="state.tone">{{ state.label }}</Badge>
        <Badge v-if="m.kind === 'review'" tone="warning">Review</Badge>
      </h3>
      <span v-if="m.status !== 'locked'" class="text-sm font-semibold tabular-nums">{{ m.progress }}%</span>
      <span v-else class="text-xs text-muted-foreground">~{{ m.estimated_hours }} h<template v-if="weeks"> · {{ weeks }}</template></span>
    </div>

    <!-- locked skills stay short: what unlocks them, details on request -->
    <template v-if="m.status === 'locked'">
      <p class="mt-1 text-xs text-warning">
        Locked. First reach: <template v-for="(b, i) in m.locked_by" :key="b.skill_id">{{ i ? ', ' : '' }}{{ b.name }} level {{ b.required_level.toFixed(1) }} (now {{ b.current_level.toFixed(1) }})</template>
      </p>
      <details class="mt-1 text-xs text-muted-foreground">
        <summary class="w-fit cursor-pointer font-medium">About this skill</summary>
        <p v-if="m.description" class="mt-1">{{ m.description }}</p>
        <p v-if="m.why" class="mt-1">{{ m.why }}</p>
        <ul class="mt-1 list-disc pl-5"><li v-for="o in m.objectives" :key="o">{{ o }}</li></ul>
      </details>
    </template>

    <template v-else>
    <p class="mt-1 text-xs text-muted-foreground">Your level {{ m.current_level.toFixed(1) }} · target {{ m.target_level.toFixed(1) }} of 5 · ~{{ m.estimated_hours }} h<template v-if="weeks"> · {{ weeks }}</template><template v-if="m.completed_at"> · completed {{ shortDate(m.completed_at) }}</template></p>
    <Progress class="mt-2" :value="m.progress" :label="`${m.skill_name} progress`" />

    <p v-if="m.description" class="mt-2 text-sm text-muted-foreground">{{ m.description }}</p>
    <p v-if="m.why && m.status !== 'completed'" class="mt-1 text-xs text-muted-foreground">{{ m.why }}</p>
    <p v-if="m.remaining" class="mt-2 text-sm" data-test="remaining"><span class="font-medium">To complete:</span> {{ m.remaining }}</p>

    <details class="mt-2" :open="next || m.status === 'in_progress'">
      <summary class="w-fit cursor-pointer text-xs font-medium">Checklist: {{ ticked }} of {{ list.length }} done</summary>
      <ul class="mt-2 space-y-1.5">
        <li v-for="c in list" :key="c.key" :data-check="c.key" :data-done="c.done" class="flex items-start gap-2 text-sm">
          <component :is="c.done ? CheckCircle2 : Circle" class="mt-0.5 size-4 shrink-0" :class="c.done ? 'text-success' : 'text-muted-foreground'" aria-hidden="true" />
          <div class="min-w-0"><p>{{ c.label }}<span class="sr-only">: {{ c.done ? 'done' : 'not done' }}</span></p><p class="text-xs text-muted-foreground">{{ c.detail }}</p></div>
        </li>
      </ul>
      <div v-if="m.quiz.history.length" class="mt-2 text-xs text-muted-foreground">Attempts:
        <button v-for="h in m.quiz.history" :key="h.assessment_id" type="button" class="ml-2 underline underline-offset-2" @click="openResult(h.assessment_id)">{{ pct(h.score) }} on {{ shortDate(h.at) }}</button>
      </div>
      <div v-if="m.status !== 'completed' && m.objectives.length" class="mt-2 text-xs text-muted-foreground"><p class="font-medium">Learning objectives</p>
        <ul class="list-disc pl-5"><li v-for="o in m.objectives" :key="o">{{ o }}</li></ul></div>
      <p v-if="m.tutor_chats" class="mt-1 text-xs text-muted-foreground">{{ m.tutor_chats }} AI Tutor chat{{ m.tutor_chats > 1 ? 's' : '' }} on this skill (does not count toward completion).</p>
    </details>

    <details v-if="task" class="mt-2" @toggle="showTask = ($event.target as HTMLDetailsElement).open">
      <summary class="w-fit cursor-pointer text-xs font-medium">Practical task: {{ task.title }} · {{ STATUS_LABEL[task.status] }}</summary>
      <PracticalTask v-if="showTask" :skill-id="m.skill_id" class="mt-2" />
    </details>

    <div class="mt-3 flex flex-wrap gap-2">
      <Button v-if="m.status !== 'completed' || m.content" size="sm" :variant="next ? 'default' : 'outline'" :aria-label="`${m.content ? 'Continue' : 'Start'} learning ${m.skill_name}`" :loading="startGuide.isPending.value" @click="learn">{{ m.content ? 'Continue learning' : 'Start learning' }}</Button>
      <Button size="sm" variant="outline" :aria-label="`Take quiz on ${m.skill_name}`" @click="takeQuiz">Take quiz</Button>
      <Button size="sm" variant="ghost" :aria-label="`Ask the tutor about ${m.skill_name}`" @click="router.push({ name: 'tutor', query: { skill: m.skill_name } })">Ask the tutor</Button>
      <Button v-if="m.quiz.history.length" size="sm" variant="ghost" @click="openResult(m.quiz.history[0].assessment_id)">View last result</Button>
    </div>
    </template>
  </Card>
</template>
