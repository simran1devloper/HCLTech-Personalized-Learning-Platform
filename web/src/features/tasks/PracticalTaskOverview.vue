<script setup lang="ts">
import { Clock, Gauge } from 'lucide-vue-next'
import Badge from '@/components/ui/Badge.vue'
import { workLabel } from './status'
import type { PracticalTask } from '@/types/api'

/** What is being built, for whom and why. */
defineProps<{ task: PracticalTask; done: number }>()
const hours = (h: number) => `${h} hour${h > 1 ? 's' : ''}`
</script>

<template>
  <header class="space-y-3">
    <div class="flex flex-wrap items-start justify-between gap-2">
      <h4 class="text-base font-semibold leading-snug">{{ task.title }}</h4>
      <Badge :tone="done >= task.milestones.length ? 'success' : done ? 'info' : 'neutral'">{{ workLabel(done, task.milestones.length) }}</Badge>
    </div>
    <p class="text-sm text-muted-foreground">{{ task.brief }}</p>
    <blockquote v-if="task.scenario" class="rounded-md border-l-2 border-primary bg-muted/50 px-3 py-2 text-sm" data-test="scenario">
      <span class="mb-0.5 block text-xs font-medium uppercase tracking-wide text-muted-foreground">Business scenario</span>{{ task.scenario }}
    </blockquote>
    <p v-if="task.outcome" class="text-sm"><span class="font-medium">Expected outcome. </span>{{ task.outcome }}</p>
    <ul class="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-label="Project details">
      <li class="flex items-center gap-1"><Clock class="size-3.5" aria-hidden="true" />About {{ hours(task.hours) }}</li>
      <li v-if="task.difficulty" class="flex items-center gap-1"><Gauge class="size-3.5" aria-hidden="true" />{{ task.difficulty }}</li>
      <li v-if="task.technologies.length">{{ task.technologies.join(' · ') }}</li>
    </ul>
  </header>
</template>
