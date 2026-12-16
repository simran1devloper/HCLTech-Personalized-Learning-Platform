<script setup lang="ts">
import { computed } from 'vue'
import { CheckCircle2, PlayCircle } from 'lucide-vue-next'
import Badge from '@/components/ui/Badge.vue'
import Button from '@/components/ui/Button.vue'
import type { Course, CourseModule } from '@/types/api'
import { useOpenModule } from './useOpenModule'

/** A skill's course: its modules in order, the learner's gap in each, and the one to study next. The order is a suggestion; any module can be opened. */
const props = defineProps<{ course: Course }>()
const { opening, open } = useOpenModule()
const next = computed(() => props.course.modules.find((m) => m.key === props.course.recommended_module))
const done = computed(() => props.course.modules.filter((m) => m.completed).length)
const gap = (m: CourseModule) => (m.gap_status === 'focus' ? 'Needs work' : m.gap_status === 'review' ? 'Strong' : '')
</script>

<template>
  <section aria-label="Course modules" data-test="course-modules" class="space-y-2">
    <div class="flex items-center justify-between text-xs"><h3 class="font-semibold uppercase text-muted-foreground">Course modules</h3><span class="tabular-nums text-muted-foreground">{{ done }} of {{ course.modules.length }} completed</span></div>
    <Button v-if="next" class="w-full" :loading="opening === next.key" @click="open(course.skill, next.key)"><PlayCircle />{{ next.session_id ? 'Continue' : 'Start' }}: {{ next.title }}</Button>
    <ol class="space-y-1">
      <li v-for="m in course.modules" :key="m.key">
        <button type="button" class="flex w-full items-center gap-2 rounded-md border px-2.5 py-2 text-left text-xs hover:bg-accent" :class="m.key === course.recommended_module && 'border-primary'"
          :disabled="!!opening" :title="m.topics.join(', ')" :aria-current="m.key === course.recommended_module ? 'step' : undefined" @click="open(course.skill, m.key)">
          <CheckCircle2 v-if="m.completed" class="size-4 shrink-0 text-success" aria-label="Completed" />
          <span v-else class="grid size-4 shrink-0 place-items-center tabular-nums text-muted-foreground">{{ m.position }}</span>
          <span class="min-w-0 flex-1 truncate">{{ m.title }}</span>
          <Badge v-if="gap(m)" :tone="m.gap_status === 'focus' ? 'danger' : undefined">{{ gap(m) }}</Badge>
          <span v-if="m.progress > 0 && !m.completed" class="tabular-nums text-muted-foreground">{{ Math.round(m.progress * 100) }}%</span>
        </button>
      </li>
    </ol>
    <p v-if="!course.assessed" class="text-xs text-muted-foreground">Take the assessment so each module can be adapted to what you already know.</p>
  </section>
</template>
