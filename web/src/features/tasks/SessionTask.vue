<script setup lang="ts">
import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { Hammer } from 'lucide-vue-next'
import Card from '@/components/ui/Card.vue'
import PracticalTask from './PracticalTask.vue'
import { taskApi } from '@/services/api'

/** Suggests the skill's practical task under a study guide: a one-line preview while reading, the task itself once every section is understood
 *  (or once it has been started). Shows nothing for topics without a task. */
const props = defineProps<{ sessionId: string; understood: number; total: number }>()
const link = useQuery({ queryKey: ['session-task', () => props.sessionId], queryFn: ({ signal }) => taskApi.forSession(props.sessionId, { signal }) })
const task = computed(() => (link.data.value?.skill_id ? link.data.value : null))
const finished = computed(() => props.total > 0 && props.understood >= props.total)
const open = computed(() => finished.value || (!!task.value && task.value.status !== 'not_started'))
</script>

<template>
  <Card v-if="task && open" class="border-primary p-4" :interactive="false" role="region" aria-label="Practical task">
    <h3 class="mb-2 flex items-center gap-2 text-sm font-semibold"><Hammer class="size-4 text-primary" aria-hidden="true" />{{ finished ? 'You finished the guide. Now try it yourself' : 'Practical task' }}</h3>
    <PracticalTask :skill-id="task.skill_id!" />
  </Card>
  <p v-else-if="task" class="flex items-center gap-2 text-sm text-muted-foreground" data-test="task-preview"><Hammer class="size-4" aria-hidden="true" />When you finish this guide, try the practical task: {{ task.title }}.</p>
</template>
