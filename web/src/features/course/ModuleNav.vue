<script setup lang="ts">
import { computed } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { ArrowRight } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Card from '@/components/ui/Card.vue'
import { courseApi } from '@/services/api'
import ModuleQuiz from './ModuleQuiz.vue'
import { useOpenModule } from './useOpenModule'

/** Under a study guide that is a course module: its place in the course and the way to the next one. Shows nothing for other guides. */
const props = defineProps<{ sessionId: string }>()
const emit = defineEmits<{ rewrite: [] }>()
const query = useQuery({ queryKey: ['session-module', () => props.sessionId], queryFn: ({ signal }) => courseApi.forSession(props.sessionId, { signal }) })
const module = computed(() => query.data.value?.module ?? null)
const { opening, open } = useOpenModule()
</script>

<template>
  <div v-if="module" class="space-y-3">
  <Card class="flex flex-wrap items-center justify-between gap-2 p-3 text-sm" data-test="module-nav">
    <span>Module {{ module.position }} of {{ module.total }} in the <strong>{{ module.skill_name }}</strong> course: {{ module.title }}</span>
    <Button v-if="module.next" size="sm" :loading="opening === module.next.key" @click="open(module.skill, module.next.key)">Next module: {{ module.next.title }} <ArrowRight /></Button>
    <span v-else class="text-muted-foreground">This is the last module.</span>
  </Card>
  <ModuleQuiz v-if="module.has_quiz !== false" :session-id="sessionId" @rewrite="emit('rewrite')" />
  </div>
</template>
