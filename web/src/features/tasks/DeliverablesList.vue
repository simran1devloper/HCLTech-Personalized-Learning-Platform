<script setup lang="ts">
import type { TaskDeliverable } from '@/types/api'

/** What to hand in. Which ones are covered is read from the submission fields, so the list is a live checklist. */
defineProps<{ items: TaskDeliverable[]; covered: Record<string, boolean> }>()
</script>

<template>
  <ul class="space-y-1.5" aria-label="Final deliverables">
    <li v-for="d in items" :key="d.key" class="flex items-start gap-2 text-sm" :data-covered="covered[d.key]">
      <span class="mt-1 size-3 shrink-0 rounded-full border" :class="covered[d.key] ? 'border-success bg-success' : 'border-muted-foreground'" aria-hidden="true" />
      <span><span class="font-medium">{{ d.label }}</span> <span class="text-xs text-muted-foreground">{{ d.required ? 'Required' : 'Optional' }}{{ covered[d.key] ? ' · added' : '' }}</span>
        <span v-if="d.hint" class="block text-xs text-muted-foreground">{{ d.hint }}</span></span>
    </li>
  </ul>
</template>
