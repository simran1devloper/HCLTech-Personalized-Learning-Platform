<script setup lang="ts">
import { computed } from 'vue'
import Progress from '@/components/ui/Progress.vue'

/** Milestones the learner has marked complete. Counted from their saved state, nothing is estimated. */
const props = defineProps<{ done: number; total: number }>()
const pct = computed(() => (props.total ? Math.round((props.done / props.total) * 100) : 0))
</script>

<template>
  <div class="space-y-1.5" data-test="project-progress">
    <div class="flex flex-wrap items-baseline justify-between gap-2 text-sm">
      <span class="font-medium">{{ done }} / {{ total }} milestones completed</span>
      <span class="text-muted-foreground">{{ pct }}% · {{ total - done }} remaining</span>
    </div>
    <Progress :value="pct" label="Project progress" />
  </div>
</template>
