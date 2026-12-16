<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { CheckCircle2, Circle, CircleDot, Lock, RotateCcw, Timer } from 'lucide-vue-next'
import Card from '@/components/ui/Card.vue'
import Button from '@/components/ui/Button.vue'
import Progress from '@/components/ui/Progress.vue'
import { checklist, type CheckItem, type CheckState } from './checklist'
import { usePracticalTasks } from '@/features/tasks/usePracticalTasks'
import type { GraphNode } from '@/types/api'

const props = defineProps<{ nodes: GraphNode[]; locked?: string[]; planned?: string[] }>()
const isLocked = (i: CheckItem) => i.state !== 'done' && !!props.locked?.includes(i.node.skill_id)
const router = useRouter()
const tasks = usePracticalTasks()
// on narrow screens the checklist sits above the plan, so the long "To do" list starts closed there
const wide = window.matchMedia?.('(min-width: 1280px)').matches ?? true
const groups = computed(() => checklist(props.nodes))
const done = computed(() => props.nodes.filter((n) => n.status === 'mastered').length)
// why this count differs from the number of milestones: done skills and ones already strong enough are not planned
const onPlan = computed(() => props.nodes.filter((n) => n.status !== 'mastered' && props.planned?.includes(n.skill_id)).length)
const known = computed(() => props.nodes.length - done.value - onPlan.value)
const LOOK: Record<CheckState, { icon: any; tone: string }> = {
  done: { icon: CheckCircle2, tone: 'text-success' }, confirm: { icon: CircleDot, tone: 'text-primary' }, revise: { icon: RotateCcw, tone: 'text-warning' },
  progress: { icon: Timer, tone: 'text-primary' }, todo: { icon: Circle, tone: 'text-muted-foreground' },
}
function detail(i: CheckItem) {
  const { node: n, state } = i
  if (isLocked(i)) return 'Locked. Already know it? Take the quiz to skip ahead.'
  const level = `Level ${n.proficiency.toFixed(1)} of ${n.target.toFixed(1)}`
  if (state === 'done') return level
  if (state === 'confirm') return 'Level reached. Take another quiz to confirm.'
  if (state === 'revise') return 'Needs revision'
  if (state === 'progress') return level
  return `Target level ${n.target.toFixed(1)}`
}
</script>

<template>
  <Card class="h-fit p-4" :interactive="false" role="region" aria-label="Skill checklist">
    <div class="flex items-baseline justify-between gap-2"><h2 class="font-semibold">Skill checklist</h2><p class="text-sm tabular-nums text-muted-foreground">{{ done }} of {{ nodes.length }} done</p></div>
    <Progress class="mt-2" :value="done" :max="Math.max(1, nodes.length)" label="Skills done" />
    <p v-if="planned" class="mt-2 text-xs" data-test="skill-totals">{{ nodes.length }} skills in this career: {{ done }} done, {{ onPlan }} on your plan<template v-if="known > 0">, {{ known }} you already know well enough</template>.</p>
    <p class="mt-1 text-xs text-muted-foreground">Skills are ticked automatically from your quiz results.</p>
    <details v-for="g in groups" :key="g.key" class="mt-3" :open="wide || g.key !== 'todo'">
      <summary class="cursor-pointer text-xs font-semibold uppercase tracking-wide text-muted-foreground">{{ g.label }} ({{ g.items.length }})</summary>
      <ul class="mt-1 divide-y">
        <li v-for="i in g.items" :key="i.node.skill_id" :data-state="i.state" class="flex items-center gap-2 py-2">
          <component :is="isLocked(i) ? Lock : LOOK[i.state].icon" class="size-4 shrink-0" :class="isLocked(i) ? 'text-muted-foreground' : LOOK[i.state].tone" aria-hidden="true" />
          <div class="min-w-0 flex-1"><p class="text-sm font-medium">{{ i.node.name }}</p><p class="text-xs text-muted-foreground">{{ detail(i) }}<span v-if="tasks[i.node.skill_id]?.status === 'done'" data-test="task-done"> · Practical task done</span></p></div>
          <Button v-if="i.state !== 'done'" size="sm" variant="ghost" :aria-label="isLocked(i) ? `Test out of ${i.node.name}` : `Quiz on ${i.node.name}`" @click="router.push({ name: 'assessments', query: { skill: i.node.name } })">{{ isLocked(i) ? 'Test out' : 'Quiz' }}</Button>
        </li>
      </ul>
    </details>
  </Card>
</template>
