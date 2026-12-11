<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight } from 'lucide-vue-next'
import Card from '@/components/ui/Card.vue'
import Button from '@/components/ui/Button.vue'
import Progress from '@/components/ui/Progress.vue'
import { shortDate } from './milestone'
import type { LiveRoadmap } from '@/types/api'

const props = defineProps<{ p: LiveRoadmap }>()
const router = useRouter()
const s = computed(() => props.p.summary)
const next = computed(() => props.p.milestones.find((m) => m.item_id === props.p.next_item_id))
const stats = computed(() => [
  { label: 'Milestones done', value: `${s.value.completed} of ${s.value.total}` },
  { label: 'Hours left', value: String(s.value.remaining_hours) },
  { label: `Finish at ${props.p.hours_per_week} h a week`, value: s.value.estimated_completion ? shortDate(s.value.estimated_completion) : 'Done' },
])
</script>

<template>
  <Card class="p-4" :interactive="false" role="region" aria-label="Roadmap summary">
    <h2 class="text-lg font-semibold">{{ p.goal_title }}</h2>
    <div class="mt-2 mb-1 flex justify-between text-sm"><span>Overall progress</span><span class="font-semibold tabular-nums">{{ s.percent }}%</span></div>
    <Progress :value="s.percent" label="Roadmap completion" />
    <dl class="mt-3 grid grid-cols-3 gap-3">
      <div v-for="x in stats" :key="x.label"><dt class="text-xs text-muted-foreground">{{ x.label }}</dt><dd class="text-sm font-semibold tabular-nums">{{ x.value }}</dd></div>
    </dl>
    <p v-if="s.estimated_completion" class="mt-2 text-xs text-muted-foreground">The finish date assumes you study {{ p.hours_per_week }} hours every week.</p>
    <div v-if="next" class="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-md bg-accent p-3 text-accent-foreground">
      <p class="text-sm"><span class="font-semibold">Next: {{ next.skill_name }}</span> · ~{{ next.estimated_hours }} h</p>
      <Button size="sm" @click="router.push({ name: 'assessments', query: { skill: next.skill_name } })">Take quiz <ArrowRight /></Button>
    </div>
  </Card>
</template>
