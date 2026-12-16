<script setup lang="ts">
import { ref } from 'vue'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { CheckCircle2, ClipboardCheck, XCircle } from 'lucide-vue-next'
import Badge from '@/components/ui/Badge.vue'
import Button from '@/components/ui/Button.vue'
import Card from '@/components/ui/Card.vue'
import QuestionInput from '@/features/assessment/QuestionInput.vue'
import { courseApi } from '@/services/api'
import type { ModuleQuiz, ModuleQuizResult } from '@/types/api'

/** The short quiz that completes a module. Graded on the server; a miss offers an explanation rewritten for the gap. */
const props = defineProps<{ sessionId: string }>()
const emit = defineEmits<{ rewrite: [] }>()
const client = useQueryClient()
const quiz = ref<ModuleQuiz | null>(null); const answers = ref<Record<string, unknown>>({}); const result = ref<ModuleQuizResult | null>(null)
const start = useMutation({ mutationFn: () => courseApi.startQuiz(props.sessionId), onSuccess: (q) => { quiz.value = q; answers.value = {}; result.value = null } })
const submit = useMutation({ mutationFn: () => courseApi.submitQuiz(quiz.value!.quiz_id, answers.value), onSuccess: (r) => { result.value = r; client.invalidateQueries({ queryKey: ['course'] }) } })
const byId = (id: string) => result.value?.results.find((r) => r.question_id === id)
const set = (id: string, v: unknown) => { const n = { ...answers.value }; if (v === undefined || (Array.isArray(v) && !v.length)) delete n[id]; else n[id] = v; answers.value = n }
</script>

<template>
  <Card class="space-y-3 p-4" aria-label="Module quiz" data-test="module-quiz">
    <div class="flex flex-wrap items-center justify-between gap-2"><h3 class="flex items-center gap-2 text-sm font-semibold"><ClipboardCheck class="size-4 text-primary" aria-hidden="true" />Module quiz</h3>
      <Button v-if="!quiz" size="sm" variant="outline" :loading="start.isPending.value" @click="start.mutate()">Take the module quiz</Button></div>
    <p v-if="!quiz" class="text-xs text-muted-foreground">Pass it to complete this module.</p>
    <p v-if="start.isError.value || submit.isError.value" role="alert" class="text-sm text-destructive">{{ ((start.error.value ?? submit.error.value) as Error).message }}</p>
    <template v-if="quiz">
      <ol class="space-y-4"><li v-for="(q, i) in quiz.questions" :key="q.question_id">
        <p class="mb-1 text-xs text-muted-foreground">Question {{ i + 1 }} of {{ quiz.questions.length }}</p>
        <QuestionInput :q="q" :model-value="answers[q.question_id]" :disabled="!!result" @update:model-value="set(q.question_id, $event)" />
        <div v-if="byId(q.question_id)" class="mt-2 rounded-md border p-2 text-sm" :class="byId(q.question_id)!.correct ? 'border-success/50 bg-success/10' : 'border-destructive/40 bg-destructive/5'">
          <p class="flex items-center gap-1.5 font-medium"><component :is="byId(q.question_id)!.correct ? CheckCircle2 : XCircle" class="size-4" aria-hidden="true" />{{ byId(q.question_id)!.correct ? 'Correct' : 'Not quite' }}</p>
          <p class="mt-1 text-muted-foreground">{{ byId(q.question_id)!.explanation }}</p></div></li></ol>
      <div v-if="result" class="flex flex-wrap items-center justify-between gap-2" role="status">
        <p class="text-sm"><Badge :tone="result.passed ? 'success' : 'warning'">{{ result.score }} / {{ result.total }}</Badge> {{ result.passed ? 'Passed.' : 'Not passed yet.' }}</p>
        <div class="flex gap-2"><Button v-if="!result.passed" size="sm" @click="emit('rewrite')">Rewrite the deep dive for my gaps</Button>
          <Button size="sm" variant="outline" :loading="start.isPending.value" @click="start.mutate()">Try again</Button></div></div>
      <div v-else class="flex justify-end"><Button size="sm" :loading="submit.isPending.value" :disabled="Object.keys(answers).length < quiz.questions.length" @click="submit.mutate()">Submit answers</Button></div>
    </template>
  </Card>
</template>
