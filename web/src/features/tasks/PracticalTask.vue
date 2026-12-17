<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { toast } from 'vue-sonner'
import Skeleton from '@/components/ui/Skeleton.vue'
import Button from '@/components/ui/Button.vue'
import PracticalTaskOverview from './PracticalTaskOverview.vue'
import ProjectProgress from './ProjectProgress.vue'
import TaskMilestone from './TaskMilestone.vue'
import DeliverablesList from './DeliverablesList.vue'
import ProjectSubmission from './ProjectSubmission.vue'
import { taskApi } from '@/services/api'

/** One skill's hands-on project. Milestones and the write-up save themselves; "Submit" is the learner's own claim, so nothing here changes a score. */
const props = defineProps<{ skillId: string }>()
const qc = useQueryClient()
const task = useQuery({ queryKey: ['practical-task', () => props.skillId], queryFn: ({ signal }) => taskApi.get(props.skillId, { signal }) })
const t = computed(() => task.data.value)
const form = reactive({ checked: [] as number[], link: '', note: '', decisions: '', challenges: '', learnings: '' })
const loaded = ref('')
const autosave = ref<'idle' | 'saving' | 'saved' | 'error'>('idle')
const dirty = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined

// fill the form once per skill: a background refetch must not overwrite what is being typed
watch(() => task.data.value, (d) => {
  if (d && loaded.value !== d.skill_id) {
    loaded.value = d.skill_id; Object.assign(form, { checked: [...d.checked], link: d.link, note: d.note, decisions: d.decisions, challenges: d.challenges, learnings: d.learnings })
    dirty.value = false
  }
}, { immediate: true })

const save = useMutation({
  mutationFn: (done: boolean) => taskApi.save(props.skillId, { ...form, done }),
  onSuccess: (d, done) => {
    qc.setQueryData(['practical-task', props.skillId], d)
    qc.invalidateQueries({ queryKey: ['practical-tasks'] }); qc.invalidateQueries({ queryKey: ['session-task'] })
    autosave.value = 'saved'; dirty.value = false
    if (done) toast.success('Project submitted')
  },
  onError: (e, done) => { autosave.value = 'error'; if (done) toast.error((e as Error).message) },
})

const submitted = computed(() => t.value?.submission.status === 'submitted')
const done = computed(() => form.checked.length)
const total = computed(() => t.value?.milestones.length ?? 0)
const linkError = computed(() => (form.link.trim() && !/^https?:\/\//i.test(form.link.trim()) ? 'The link must start with http:// or https://' : ''))
const covered = computed(() => {
  const have = { links: !!form.link.trim(), repository: !!form.link.trim(), notes: !!form.note.trim(), decisions: !!form.decisions.trim(), learnings: !!form.learnings.trim(), any: !!(form.link.trim() || form.note.trim()) }
  return Object.fromEntries((t.value?.deliverables ?? []).map((d) => [d.key, have[d.needs]]))
})
const firstOpen = computed(() => t.value?.milestones.find((x) => !form.checked.includes(x.index))?.index ?? -1)   // the next step to do starts expanded
const missing = computed(() => [
  ...(done.value < total.value ? [`Complete ${total.value - done.value} more milestone${total.value - done.value > 1 ? 's' : ''}`] : []),
  ...(t.value?.deliverables ?? []).filter((d) => d.required && !covered.value[d.key]).map((d) => `Add: ${d.label}`),
])

function flush() { clearTimeout(timer); if (dirty.value && !submitted.value && !linkError.value && !save.isPending.value) { autosave.value = 'saving'; save.mutate(false) } }
// auto-save shortly after the learner stops changing something
watch(form, () => {
  if (!t.value || loaded.value !== t.value.skill_id || submitted.value) return
  dirty.value = true; clearTimeout(timer); timer = setTimeout(flush, 800)
}, { deep: true })
onBeforeUnmount(flush)

function toggle(i: number, on: boolean) {
  const rest = form.checked.filter((x) => x !== i)
  form.checked = (on ? [...rest, i] : rest).sort((a, b) => a - b)
}
const manual = () => { clearTimeout(timer); autosave.value = 'saving'; save.mutate(false) }
const send = (done: boolean) => { clearTimeout(timer); dirty.value = false; if (!done) autosave.value = 'saving'; save.mutate(done) }   // an explicit action replaces any pending auto-save
</script>

<template>
  <Skeleton v-if="task.isPending.value" class="h-24 w-full" />
  <div v-else-if="task.isError.value" class="space-y-2 text-sm" role="alert">
    <p class="text-muted-foreground">The project could not be loaded.</p><Button size="sm" variant="outline" @click="task.refetch()">Try again</Button></div>
  <div v-else-if="t" class="space-y-6" data-test="practical-task">
    <PracticalTaskOverview :task="t" :done="done" />
    <section aria-labelledby="pt-roadmap" class="space-y-3">
      <h5 id="pt-roadmap" class="text-sm font-semibold">Implementation roadmap</h5>
      <ProjectProgress :done="done" :total="total" />
      <ol class="space-y-2" aria-label="Milestones">
        <TaskMilestone v-for="m in t.milestones" :key="m.index" :m="m" :level="t.level" :skill="t.skill_name" :disabled="submitted"
          :start-open="m.index === firstOpen"
          :model-value="form.checked.includes(m.index)" @update:model-value="toggle(m.index, $event)" />
      </ol>
      <p class="text-xs text-muted-foreground">Instructions are written for a {{ t.level.toLowerCase() }} in {{ t.skill_name }}. Your level comes from your assessments.</p>
    </section>
    <section aria-labelledby="pt-deliver" class="space-y-2"><h5 id="pt-deliver" class="text-sm font-semibold">Final deliverables</h5><DeliverablesList :items="t.deliverables" :covered="covered" /></section>
    <section aria-labelledby="pt-submit" class="space-y-2"><h5 id="pt-submit" class="text-sm font-semibold">Submit your work</h5>
      <ProjectSubmission v-model:link="form.link" v-model:note="form.note" v-model:decisions="form.decisions" v-model:challenges="form.challenges" v-model:learnings="form.learnings"
        :task="t" :missing="missing" :link-error="linkError" :saving="save.isPending.value" :submitting="save.isPending.value && save.variables.value !== false" :autosave="autosave"
        @save="manual" @submit="send(true)" @reopen="send(false)" /></section>
  </div>
</template>
