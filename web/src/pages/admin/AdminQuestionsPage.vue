<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { toast } from 'vue-sonner'
import Badge from '@/components/ui/Badge.vue'
import Button from '@/components/ui/Button.vue'
import Card from '@/components/ui/Card.vue'
import Dialog from '@/components/ui/Dialog.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import Pager from '@/features/admin/Pager.vue'
import { useAction } from '@/features/admin/useAction'
import { adminApi } from '@/services/admin'
import { useDebounced } from '@/composables/useDebounced'
import { pct } from '@/utils/format'

const LIMIT = 25
const search = ref(''); const skill = ref(''); const status = ref(''); const source = ref(''); const flagged = ref(false); const offset = ref(0)
const term = useDebounced(search, 300)
const selected = ref<string[]>([])
watch([term, skill, status, source, flagged], () => (offset.value = 0))
watch([term, skill, status, source, flagged, offset], () => (selected.value = []))
const params = computed(() => ({ q: term.value.trim(), skill_id: skill.value, status: status.value, source: source.value, flagged: flagged.value, offset: offset.value, limit: LIMIT }))
const list = useQuery({ queryKey: computed(() => ['admin', 'questions', params.value]), queryFn: ({ signal }) => adminApi.questions(params.value, { signal }), placeholderData: keepPreviousData })
const skills = useQuery({ queryKey: ['admin', 'skills', 'all'], queryFn: ({ signal }) => adminApi.skills({ limit: 500 }, { signal }) })
const { run, busy, error } = useAction()

const openId = ref('')
const editing = computed({ get: () => !!openId.value, set: (v) => { if (!v) openId.value = '' } })
const detail = useQuery({ queryKey: computed(() => ['admin', 'question', openId.value]), queryFn: ({ signal }) => adminApi.question(openId.value, { signal }), enabled: editing })
const form = reactive({ question_text: '', options: [] as string[], correct: [] as number[], explanation: '', difficulty: 2, concept: '', subtopic: '', code_snippet: '' })
watch(() => detail.data.value, (d) => { if (d) Object.assign(form, { ...d, options: [...d.options], correct: [...d.correct], code_snippet: d.code_snippet ?? '' }) }, { immediate: true })
const multiple = computed(() => detail.data.value?.question_type === 'multiple_select')
function mark(i: number, on: boolean) { form.correct = multiple.value ? (on ? [...form.correct, i].sort() : form.correct.filter((x) => x !== i)) : [i] }
function open(id: string) { error.value = ''; openId.value = id }
async function save() {
  const b: Record<string, unknown> = { question_text: form.question_text, options: form.options, correct: form.correct, explanation: form.explanation, difficulty: form.difficulty, concept: form.concept, subtopic: form.subtopic }
  if (detail.data.value?.code_snippet != null) b.code_snippet = form.code_snippet
  if (await run(() => adminApi.updateQuestion(openId.value, b), 'Question saved')) openId.value = ''
}
const setStatus = (id: string, s: 'validated' | 'deprecated') => run(() => adminApi.updateQuestion(id, { status: s }), s === 'deprecated' ? 'Question retired' : 'Question restored')
async function bulk(s: 'validated' | 'deprecated') {
  await run(async () => {
    const r = await adminApi.bulkStatus(selected.value, s)
    if (r.failed.length) toast.warning(`${r.updated} updated, ${r.failed.length} not updated: ${r.failed[0].reason}`)
    else toast.success(`${r.updated} updated`)
    selected.value = []
  })
}
const FLAGS = { rarely_correct: 'rarely answered correctly', almost_always_correct: 'almost always correct' }
</script>

<template>
  <div class="space-y-4">
    <div><h1 class="text-2xl font-semibold">Questions</h1><p class="text-sm text-muted-foreground">Questions that pass automatic checks are used without approval. Edit or retire them here; past results are not changed.</p></div>
    <div class="flex flex-wrap items-center gap-2">
      <input v-model="search" class="field h-9 w-full max-w-xs px-3 text-sm" placeholder="Search question text" aria-label="Search questions" maxlength="80" />
      <select v-model="skill" class="field h-9 px-2 text-sm" aria-label="Filter by skill"><option value="">All skills</option><option v-for="s in skills.data.value?.items" :key="s.skill_id" :value="s.skill_id">{{ s.name }}</option></select>
      <select v-model="status" class="field h-9 px-2 text-sm" aria-label="Filter by status"><option value="">Any status</option><option value="validated">In use</option><option value="deprecated">Retired</option><option value="rejected">Rejected by checks</option><option value="pending">Pending</option></select>
      <!-- Source filter hidden: the screens do not show whether a question was built in or generated.
      <select v-model="source" class="field h-9 px-2 text-sm" aria-label="Filter by source"><option value="">Any source</option><option value="seed">Built in</option><option value="llm">AI generated</option></select>
      -->
      <label class="flex items-center gap-2 text-sm"><input v-model="flagged" type="checkbox" />Unusual results only</label>
    </div>
    <div v-if="selected.length" class="flex flex-wrap items-center gap-2 text-sm"><span>{{ selected.length }} selected</span><Button variant="outline" size="sm" :loading="busy" @click="bulk('deprecated')">Retire</Button><Button variant="outline" size="sm" :loading="busy" @click="bulk('validated')">Restore</Button></div>
    <ErrorState v-if="list.isError.value" :message="(list.error.value as Error).message" @retry="list.refetch()" />
    <Skeleton v-else-if="list.isPending.value" class="h-64" />
    <EmptyState v-else-if="!list.data.value?.items.length" title="No questions match" />
    <template v-else>
      <Card :interactive="false" class="overflow-x-auto"><table class="w-full text-left text-sm">
        <thead class="text-xs text-muted-foreground"><tr class="border-b"><th class="p-3"><span class="sr-only">Select</span></th><th class="p-3">Question</th><th class="p-3">Skill</th><th class="p-3">Level</th><th class="p-3">Status</th><th class="p-3">Answered</th><th class="p-3"><span class="sr-only">Actions</span></th></tr></thead>
        <tbody><tr v-for="x in list.data.value.items" :key="x.id" class="border-b align-top last:border-0">
          <td class="p-3"><input v-model="selected" type="checkbox" :value="x.id" :aria-label="`Select question: ${x.question_text.slice(0, 60)}`" /></td>
          <td class="max-w-md p-3"><span class="line-clamp-2">{{ x.question_text }}</span><Badge v-if="x.flag" tone="warning">{{ FLAGS[x.flag] }}</Badge></td>
          <td class="p-3">{{ x.skill }}</td><td class="p-3">{{ x.difficulty }}</td>
          <td class="p-3"><Badge :tone="x.status === 'validated' ? 'success' : 'neutral'">{{ x.status === 'validated' ? 'in use' : x.status === 'deprecated' ? 'retired' : x.status }}</Badge></td>
          <td class="p-3 whitespace-nowrap">{{ x.answered }}<span v-if="x.answered" class="text-xs text-muted-foreground"> · {{ pct(x.correct_rate) }} correct</span></td>
          <td class="p-3 whitespace-nowrap"><Button variant="outline" size="sm" @click="open(x.id)">Edit</Button>
            <Button v-if="x.status === 'validated'" variant="ghost" size="sm" @click="setStatus(x.id, 'deprecated')">Retire</Button><Button v-else variant="ghost" size="sm" @click="setStatus(x.id, 'validated')">Restore</Button></td>
        </tr></tbody></table></Card>
      <Pager v-model:offset="offset" :total="list.data.value.total" :limit="LIMIT" />
    </template>

    <Dialog v-model:open="editing" title="Edit question" wide>
      <ErrorState v-if="detail.isError.value" :message="(detail.error.value as Error).message" @retry="detail.refetch()" />
      <Skeleton v-else-if="!detail.data.value" class="h-48" />
      <form v-else class="max-h-[65vh] space-y-3 overflow-y-auto pr-1 text-sm" data-testid="question-form" @submit.prevent="save">
        <label class="block space-y-1">Question<textarea v-model="form.question_text" rows="3" minlength="15" maxlength="1500" required class="field w-full px-3 py-2" name="question_text" /></label>
        <label v-if="detail.data.value.code_snippet != null" class="block space-y-1">Code<textarea v-model="form.code_snippet" rows="4" maxlength="4000" class="field w-full px-3 py-2 font-mono text-xs" /></label>
        <fieldset class="space-y-2"><legend>Options (mark the correct {{ multiple ? 'answers' : 'answer' }})</legend>
          <div v-for="(_, i) in form.options" :key="i" class="flex items-center gap-2"><input :type="multiple ? 'checkbox' : 'radio'" name="correct" :checked="form.correct.includes(i)" :aria-label="`Option ${i + 1} is correct`" @change="mark(i, ($event.target as HTMLInputElement).checked)" /><input v-model="form.options[i]" class="field h-9 w-full px-3" maxlength="400" required :aria-label="`Option ${i + 1}`" /></div>
        </fieldset>
        <label class="block space-y-1">Explanation<textarea v-model="form.explanation" rows="3" minlength="15" maxlength="4000" required class="field w-full px-3 py-2" /></label>
        <div class="grid gap-3 sm:grid-cols-3"><label class="space-y-1">Concept<input v-model="form.concept" class="field h-9 w-full px-3" required maxlength="120" /></label><label class="space-y-1">Subtopic<input v-model="form.subtopic" class="field h-9 w-full px-3" required maxlength="120" /></label><label class="space-y-1">Difficulty (1–5)<input v-model.number="form.difficulty" type="number" min="1" max="5" class="field h-9 w-full px-3" required /></label></div>
        <p v-if="error" role="alert" class="text-destructive">{{ error }}</p>
        <div class="flex justify-end gap-2"><Button variant="ghost" @click="openId = ''">Cancel</Button><Button type="submit" :loading="busy">Save</Button></div>
      </form>
    </Dialog>
  </div>
</template>
