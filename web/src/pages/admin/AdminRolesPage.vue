<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import Badge from '@/components/ui/Badge.vue'
import Button from '@/components/ui/Button.vue'
import Card from '@/components/ui/Card.vue'
import CardContent from '@/components/ui/CardContent.vue'
import CardHeader from '@/components/ui/CardHeader.vue'
import Dialog from '@/components/ui/Dialog.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import ConfirmDialog from '@/features/admin/ConfirmDialog.vue'
import { useAction } from '@/features/admin/useAction'
import { adminApi, type AdminRole, type Requirement } from '@/services/admin'

const roles = useQuery({ queryKey: ['admin', 'career-roles'], queryFn: ({ signal }) => adminApi.roles({ signal }) })
const skills = useQuery({ queryKey: ['admin', 'skills', 'all'], queryFn: ({ signal }) => adminApi.skills({ limit: 500 }, { signal }) })
const { run, busy, error } = useAction()

const editing = ref(false); const current = ref<AdminRole | null>(null)
const form = reactive<{ title: string; description: string; requirements: Requirement[] }>({ title: '', description: '', requirements: [] })
const emptyRow = (): Requirement => ({ skill_id: '', target_level: 3, importance: 1, critical: false })
function open(role: AdminRole | null) {
  current.value = role; error.value = ''
  Object.assign(form, { title: role?.title ?? '', description: role?.description ?? '',
    requirements: role ? role.requirements.map(({ skill_id, target_level, importance, critical }) => ({ skill_id, target_level, importance, critical })) : [emptyRow()] })
  editing.value = true
}
const complete = computed(() => form.requirements.length > 0 && form.requirements.every((r) => r.skill_id))
async function save() {
  const slug = current.value?.slug
  const b = { title: form.title.trim(), description: form.description, requirements: form.requirements }
  if (await run(() => (slug ? adminApi.updateRole(slug, b) : adminApi.createRole(b)), slug ? 'Career role saved' : 'Career role added')) editing.value = false
}
const removing = ref<AdminRole | null>(null)
const confirmOpen = computed({ get: () => !!removing.value, set: (v) => { if (!v) removing.value = null } })
function ask(r: AdminRole) { error.value = ''; removing.value = r }
async function remove() {
  const r = removing.value!
  if (await run(() => adminApi.deleteRole(r.slug), r.learners ? 'Career role archived' : 'Career role removed')) removing.value = null
}
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center gap-3"><div><h1 class="text-2xl font-semibold">Career roles</h1><p class="text-sm text-muted-foreground">Job targets learners choose, and the skills each one requires.</p></div><Button class="ml-auto" @click="open(null)">Add career role</Button></div>
    <ErrorState v-if="roles.isError.value" :message="(roles.error.value as Error).message" @retry="roles.refetch()" />
    <Skeleton v-else-if="roles.isPending.value" class="h-64" />
    <EmptyState v-else-if="!roles.data.value?.items.length" title="No career roles" />
    <div v-else class="grid gap-4 lg:grid-cols-2">
      <Card v-for="r in roles.data.value.items" :key="r.slug" :interactive="false">
        <CardHeader :title="r.title" :description="r.description || undefined"><template #action><Badge :tone="r.status === 'active' ? 'success' : 'neutral'">{{ r.status }}</Badge></template></CardHeader>
        <CardContent class="space-y-3 text-sm">
          <p class="text-xs text-muted-foreground">{{ r.learners }} learner{{ r.learners === 1 ? '' : 's' }} · {{ r.requirements.length }} skills</p>
          <p class="flex flex-wrap gap-1"><Badge v-for="q in r.requirements" :key="q.skill_id" :tone="q.critical ? 'warning' : 'neutral'">{{ q.skill }} {{ q.target_level }}</Badge></p>
          <div class="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" :aria-label="`Edit ${r.title}`" @click="open(r)">Edit</Button>
            <Button v-if="r.status === 'archived'" variant="outline" size="sm" :loading="busy" @click="run(() => adminApi.updateRole(r.slug, { status: 'active' }), 'Career role restored')">Restore</Button>
            <Button variant="ghost" size="sm" :aria-label="`Delete ${r.title}`" @click="ask(r)">Delete</Button>
          </div>
        </CardContent>
      </Card>
    </div>

    <Dialog v-model:open="editing" :title="current ? `Edit ${current.title}` : 'Add career role'" :description="current?.learners ? `${current.learners} learner(s) use this role. Changing its skills changes their readiness figure.` : undefined" wide>
      <form class="max-h-[65vh] space-y-3 overflow-y-auto pr-1 text-sm" data-testid="role-form" @submit.prevent="save">
        <label class="block space-y-1">Title<input v-model="form.title" class="field h-9 w-full px-3" required minlength="2" maxlength="120" name="title" /></label>
        <label class="block space-y-1">Description<textarea v-model="form.description" rows="2" maxlength="2000" class="field w-full px-3 py-2" /></label>
        <fieldset class="space-y-2"><legend class="font-semibold">Required skills</legend>
          <div v-for="(q, i) in form.requirements" :key="i" class="flex flex-wrap items-end gap-2 rounded-md border p-2">
            <label class="space-y-1">Skill<select v-model="q.skill_id" class="field h-9 w-52 px-2" :aria-label="`Skill ${i + 1}`" required><option value="">Choose…</option><option v-for="s in skills.data.value?.items.filter((x) => x.status !== 'deprecated' || x.skill_id === q.skill_id)" :key="s.skill_id" :value="s.skill_id">{{ s.name }}</option></select></label>
            <label class="space-y-1">Target (0–5)<input v-model.number="q.target_level" type="number" min="0" max="5" step="0.5" class="field h-9 w-24 px-2" required /></label>
            <label class="space-y-1">Importance (0–1)<input v-model.number="q.importance" type="number" min="0" max="1" step="0.05" class="field h-9 w-24 px-2" required /></label>
            <label class="flex h-9 items-center gap-1"><input v-model="q.critical" type="checkbox" />Critical</label>
            <Button variant="ghost" size="sm" :disabled="form.requirements.length === 1" :aria-label="`Remove skill ${i + 1}`" @click="form.requirements.splice(i, 1)">Remove</Button>
          </div>
          <Button variant="outline" size="sm" @click="form.requirements.push(emptyRow())">Add skill</Button>
        </fieldset>
        <p v-if="error" role="alert" class="text-destructive">{{ error }}</p>
        <div class="flex justify-end gap-2"><Button variant="ghost" @click="editing = false">Cancel</Button><Button type="submit" :disabled="!complete" :loading="busy">Save</Button></div>
      </form>
    </Dialog>
    <ConfirmDialog v-model:open="confirmOpen" :title="`Delete ${removing?.title ?? 'career role'}?`"
      :description="removing?.learners ? 'Learners use this role, so it will be archived: hidden from new goals and still working for them.' : 'If no learner records refer to it, it is removed permanently.'"
      :action="removing?.learners ? 'Archive' : 'Delete'" :busy="busy" :error="error" @confirm="remove" />
  </div>
</template>
