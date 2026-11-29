<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import Badge from '@/components/ui/Badge.vue'
import Button from '@/components/ui/Button.vue'
import Card from '@/components/ui/Card.vue'
import Dialog from '@/components/ui/Dialog.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import ConfirmDialog from '@/features/admin/ConfirmDialog.vue'
import Pager from '@/features/admin/Pager.vue'
import { useAction } from '@/features/admin/useAction'
import { adminApi, type AdminSkill, type SkillStatus } from '@/services/admin'
import { useDebounced } from '@/composables/useDebounced'

const LIMIT = 25
const search = ref(''); const status = ref(''); const offset = ref(0)
const term = useDebounced(search, 300)
watch([term, status], () => (offset.value = 0))
const params = computed(() => ({ q: term.value.trim(), status: status.value, offset: offset.value, limit: LIMIT }))
const list = useQuery({ queryKey: computed(() => ['admin', 'skills', params.value]), queryFn: ({ signal }) => adminApi.skills(params.value, { signal }), placeholderData: keepPreviousData })
const all = useQuery({ queryKey: ['admin', 'skills', 'all'], queryFn: ({ signal }) => adminApi.skills({ limit: 500 }, { signal }) })
const { run, busy, error } = useAction()

const editing = ref(false); const current = ref<AdminSkill | null>(null)
const blank = { name: '', description: '', category: 'general', difficulty: 2, estimated_hours: 10, aliases: '', status: 'active' as SkillStatus }
const form = reactive({ ...blank })
const prerequisite = reactive({ id: '', level: 2 }); const mergeInto = ref('')
function open(skill: AdminSkill | null) {
  current.value = skill; error.value = ''; prerequisite.id = ''; mergeInto.value = ''
  Object.assign(form, skill ? { ...skill, aliases: skill.aliases.join(', ') } : blank)
  editing.value = true
}
const body = () => ({ name: form.name.trim(), description: form.description, category: form.category.trim(), difficulty: form.difficulty, estimated_hours: form.estimated_hours,
  aliases: form.aliases.split(',').map((a) => a.trim()).filter(Boolean), status: form.status })
async function save() {
  const k = current.value?.skill_id
  if (await run(() => (k ? adminApi.updateSkill(k, body()) : adminApi.createSkill(body())), k ? 'Skill saved' : 'Skill added')) editing.value = false
}
/** The dialog stays open while prerequisites change, so show the stored list after each change. */
async function refreshCurrent() {
  const { data } = await all.refetch()
  const fresh = data?.items.find((s) => s.skill_id === current.value?.skill_id)
  if (fresh) current.value = fresh
}
async function addPrerequisite() { if (await run(() => adminApi.setPrerequisite(current.value!.skill_id, prerequisite.id, prerequisite.level), 'Prerequisite added')) { prerequisite.id = ''; await refreshCurrent() } }
async function removePrerequisite(p: string) { if (await run(() => adminApi.removePrerequisite(current.value!.skill_id, p), 'Prerequisite removed')) await refreshCurrent() }
async function merge() { if (await run(() => adminApi.mergeSkill(current.value!.skill_id, mergeInto.value), 'Skill merged')) editing.value = false }

const removing = ref<AdminSkill | null>(null)
const confirmOpen = computed({ get: () => !!removing.value, set: (v) => { if (!v) removing.value = null } })
function ask(s: AdminSkill) { error.value = ''; removing.value = s }
async function remove() { if (await run(() => adminApi.deleteSkill(removing.value!.skill_id), 'Skill deleted')) removing.value = null }
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center gap-3"><div><h1 class="text-2xl font-semibold">Skills</h1><p class="text-sm text-muted-foreground">Add, edit and delete skills and their prerequisites. A skill in use can be deprecated, not deleted.</p></div><Button class="ml-auto" @click="open(null)">Add skill</Button></div>
    <div class="flex flex-wrap gap-2">
      <input v-model="search" class="field h-9 w-full max-w-xs px-3 text-sm" placeholder="Search skills" aria-label="Search skills" maxlength="80" />
      <select v-model="status" class="field h-9 px-2 text-sm" aria-label="Filter by status"><option value="">Any status</option><option value="active">Active</option><option value="proposed">Proposed (to review)</option><option value="deprecated">Deprecated</option></select>
    </div>
    <ErrorState v-if="list.isError.value" :message="(list.error.value as Error).message" @retry="list.refetch()" />
    <Skeleton v-else-if="list.isPending.value" class="h-64" />
    <EmptyState v-else-if="!list.data.value?.items.length" title="No skills match" />
    <template v-else>
      <Card :interactive="false" class="overflow-x-auto"><table class="w-full text-left text-sm">
        <thead class="text-xs text-muted-foreground"><tr class="border-b"><th class="p-3">Skill</th><th class="p-3">Category</th><th class="p-3">Status</th><th class="p-3">Questions</th><th class="p-3">Prerequisites</th><th class="p-3"><span class="sr-only">Actions</span></th></tr></thead>
        <tbody><tr v-for="s in list.data.value.items" :key="s.skill_id" class="border-b align-top last:border-0">
          <td class="p-3 font-medium">{{ s.name }}</td><td class="p-3">{{ s.category }}</td><td class="p-3"><Badge :tone="s.status === 'active' ? 'success' : s.status === 'proposed' ? 'warning' : 'neutral'">{{ s.status }}</Badge></td>
          <td class="p-3">{{ s.questions }}</td><td class="p-3 text-xs">{{ s.prerequisites.map((p) => p.name).join(', ') || '—' }}</td>
          <td class="p-3 whitespace-nowrap"><Button variant="outline" size="sm" :aria-label="`Edit ${s.name}`" @click="open(s)">Edit</Button> <Button variant="ghost" size="sm" :aria-label="`Delete ${s.name}`" @click="ask(s)">Delete</Button></td>
        </tr></tbody></table></Card>
      <Pager v-model:offset="offset" :total="list.data.value.total" :limit="LIMIT" />
    </template>

    <Dialog v-model:open="editing" :title="current ? `Edit ${current.name}` : 'Add skill'" wide>
      <div class="max-h-[65vh] space-y-4 overflow-y-auto pr-1 text-sm">
        <form class="grid gap-3 sm:grid-cols-2" data-testid="skill-form" @submit.prevent="save">
          <label class="space-y-1">Name<input v-model="form.name" class="field h-9 w-full px-3" required minlength="2" maxlength="120" name="name" /></label>
          <label class="space-y-1">Category<input v-model="form.category" class="field h-9 w-full px-3" required minlength="2" maxlength="80" /></label>
          <label class="space-y-1">Difficulty (1–5)<input v-model.number="form.difficulty" type="number" min="1" max="5" class="field h-9 w-full px-3" required /></label>
          <label class="space-y-1">Estimated hours<input v-model.number="form.estimated_hours" type="number" min="0.5" step="0.5" max="2000" class="field h-9 w-full px-3" required /></label>
          <label class="space-y-1 sm:col-span-2">Other names, separated by commas<input v-model="form.aliases" class="field h-9 w-full px-3" /></label>
          <label class="space-y-1 sm:col-span-2">Description<textarea v-model="form.description" rows="2" maxlength="2000" class="field w-full px-3 py-2" /></label>
          <label class="space-y-1">Status<select v-model="form.status" class="field h-9 w-full px-2"><option value="active">Active</option><option value="proposed">Proposed</option><option value="deprecated">Deprecated (hidden from new work)</option></select></label>
          <p v-if="error" role="alert" class="text-destructive sm:col-span-2">{{ error }}</p>
          <div class="flex justify-end gap-2 sm:col-span-2"><Button variant="ghost" @click="editing = false">Close</Button><Button type="submit" :loading="busy">{{ current ? 'Save' : 'Add' }}</Button></div>
        </form>
        <template v-if="current">
          <section class="space-y-2 border-t pt-3"><h3 class="font-semibold">Prerequisites</h3>
            <p v-if="!current.prerequisites.length" class="text-xs text-muted-foreground">None.</p>
            <ul class="space-y-1"><li v-for="p in current.prerequisites" :key="p.skill_id" class="flex items-center justify-between"><span>{{ p.name }} <span class="text-xs text-muted-foreground">(level {{ p.min_proficiency }})</span></span><Button variant="ghost" size="sm" :aria-label="`Remove prerequisite ${p.name}`" @click="removePrerequisite(p.skill_id)">Remove</Button></li></ul>
            <div class="flex flex-wrap items-end gap-2">
              <select v-model="prerequisite.id" class="field h-9 px-2" aria-label="New prerequisite"><option value="">Choose a skill…</option><option v-for="s in all.data.value?.items.filter((x) => x.skill_id !== current!.skill_id)" :key="s.skill_id" :value="s.skill_id">{{ s.name }}</option></select>
              <label class="flex items-center gap-1">Level<input v-model.number="prerequisite.level" type="number" min="0" max="5" step="0.5" class="field h-9 w-20 px-2" /></label>
              <Button variant="outline" size="sm" :disabled="!prerequisite.id" @click="addPrerequisite">Add prerequisite</Button>
            </div>
          </section>
          <section v-if="current.status === 'proposed'" class="space-y-2 border-t pt-3"><h3 class="font-semibold">Merge into an existing skill</h3>
            <p class="text-xs text-muted-foreground">Moves its questions and learner records, keeps its name as another name of the chosen skill, then removes it. This cannot be undone.</p>
            <div class="flex flex-wrap gap-2"><select v-model="mergeInto" class="field h-9 px-2" aria-label="Merge into"><option value="">Choose a skill…</option><option v-for="s in all.data.value?.items.filter((x) => x.status === 'active')" :key="s.skill_id" :value="s.skill_id">{{ s.name }}</option></select>
              <Button variant="outline" size="sm" :disabled="!mergeInto" :loading="busy" @click="merge">Merge</Button></div>
          </section>
        </template>
      </div>
    </Dialog>
    <ConfirmDialog v-model:open="confirmOpen" :title="`Delete ${removing?.name ?? 'skill'}?`" description="Only a skill that nothing refers to can be deleted. This cannot be undone." action="Delete skill" :busy="busy" :error="error" @confirm="remove" />
  </div>
</template>
