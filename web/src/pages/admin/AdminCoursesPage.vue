<script setup lang="ts">
import { computed, ref } from 'vue'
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
import { adminApi, courseAdminApi, type AdminCourse } from '@/services/admin'

/** The modules learners work through for a skill, in order. A module's quiz draws on the question areas ticked for it. */
const courses = useQuery({ queryKey: ['admin', 'courses'], queryFn: ({ signal }) => courseAdminApi.list({ signal }) })
const skills = useQuery({ queryKey: ['admin', 'skills', 'all'], queryFn: ({ signal }) => adminApi.skills({ limit: 500 }, { signal }) })
const { run, busy, error } = useAction()

interface Row { key: string | null; title: string; topics: string; concepts: string[] }
const editing = ref(false); const slug = ref(''); const current = ref<AdminCourse | null>(null); const rows = ref<Row[]>([])
const concepts = useQuery({ queryKey: computed(() => ['admin', 'course-concepts', slug.value]), queryFn: ({ signal }) => courseAdminApi.concepts(slug.value, { signal }), enabled: computed(() => editing.value && !!slug.value) })
const without = computed(() => skills.data.value?.items.filter((s) => s.status !== 'deprecated' && !courses.data.value?.items.some((c) => c.skill_slug === s.slug)) ?? [])
const emptyRow = (): Row => ({ key: null, title: '', topics: '', concepts: [] })
function open(course: AdminCourse | null) {
  current.value = course; error.value = ''; slug.value = course?.skill_slug ?? ''
  rows.value = course ? course.modules.map((m) => ({ key: m.key, title: m.title, topics: m.topics.join('\n'), concepts: [...m.concepts] })) : [emptyRow()]
  editing.value = true
}
function move(i: number, by: number) { const next = [...rows.value]; const [r] = next.splice(i, 1); next.splice(i + by, 0, r); rows.value = next }
const lines = (t: string) => t.split('\n').map((x) => x.trim()).filter(Boolean)
const complete = computed(() => !!slug.value && rows.value.length > 0 && rows.value.every((r) => r.title.trim().length >= 2 && lines(r.topics).length))
async function save() {
  const modules = rows.value.map((r) => ({ key: r.key, title: r.title.trim(), topics: lines(r.topics), concepts: r.concepts }))
  if (await run(() => courseAdminApi.save(slug.value, modules), 'Course saved')) editing.value = false
}
const resetting = ref<AdminCourse | null>(null)
const confirmOpen = computed({ get: () => !!resetting.value, set: (v) => { if (!v) resetting.value = null } })
function ask(c: AdminCourse) { error.value = ''; resetting.value = c }
async function reset() {
  const c = resetting.value!
  if (await run(() => courseAdminApi.reset(c.skill_slug), c.has_default ? 'Default course restored' : 'Course removed')) resetting.value = null
}
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center gap-3"><div><h1 class="text-2xl font-semibold">Courses</h1><p class="text-sm text-muted-foreground">The modules learners study for a skill, in order.</p></div><Button class="ml-auto" @click="open(null)">Add course</Button></div>
    <ErrorState v-if="courses.isError.value" :message="(courses.error.value as Error).message" @retry="courses.refetch()" />
    <Skeleton v-else-if="courses.isPending.value" class="h-64" />
    <EmptyState v-else-if="!courses.data.value?.items.length" title="No courses" />
    <div v-else class="grid gap-4 lg:grid-cols-2">
      <Card v-for="c in courses.data.value.items" :key="c.skill_slug" :interactive="false">
        <CardHeader :title="c.skill_name"><template #action><Badge :tone="c.customised ? 'warning' : 'neutral'">{{ c.customised ? 'edited' : 'default' }}</Badge></template></CardHeader>
        <CardContent class="space-y-3 text-sm">
          <ol class="list-decimal pl-5"><li v-for="m in c.modules" :key="m.key ?? m.title">{{ m.title }} <span class="text-xs text-muted-foreground">{{ m.questions ? `${m.questions} questions` : 'no quiz' }}</span></li></ol>
          <div class="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" :aria-label="`Edit ${c.skill_name}`" @click="open(c)">Edit</Button>
            <Button v-if="c.customised" variant="ghost" size="sm" @click="ask(c)">{{ c.has_default ? 'Restore default' : 'Delete' }}</Button>
          </div>
        </CardContent>
      </Card>
    </div>

    <Dialog v-model:open="editing" :title="current ? `Edit ${current.skill_name}` : 'Add course'" description="Changes apply to guides written from now on. Guides learners already have are kept." wide>
      <form class="max-h-[65vh] space-y-3 overflow-y-auto pr-1 text-sm" data-testid="course-form" @submit.prevent="save">
        <label v-if="!current" class="block space-y-1">Skill<select v-model="slug" class="field h-9 w-full px-2" aria-label="Skill" required><option value="">Choose…</option><option v-for="s in without" :key="s.skill_id" :value="s.slug">{{ s.name }}</option></select></label>
        <fieldset v-for="(r, i) in rows" :key="i" class="space-y-2 rounded-md border p-3"><legend class="px-1 font-semibold">Module {{ i + 1 }}</legend>
          <label class="block space-y-1">Title<input v-model="r.title" class="field h-9 w-full px-3" :aria-label="`Title of module ${i + 1}`" required minlength="2" maxlength="60" /></label>
          <label class="block space-y-1">Topics to cover, one per line<textarea v-model="r.topics" rows="4" class="field w-full px-3 py-2" :aria-label="`Topics of module ${i + 1}`" required /></label>
          <div v-if="concepts.data.value?.items.length" class="space-y-1"><p>Quiz questions come from</p>
            <div class="flex flex-wrap gap-x-4 gap-y-1"><label v-for="k in concepts.data.value.items" :key="k.name" class="flex items-center gap-1"><input v-model="r.concepts" type="checkbox" :value="k.name" />{{ k.name }} ({{ k.questions }})</label></div></div>
          <p v-else-if="slug && !concepts.isPending.value" class="text-xs text-muted-foreground">This skill has no questions yet, so its modules have no quiz.</p>
          <div class="flex flex-wrap gap-2">
            <Button variant="ghost" size="sm" :disabled="i === 0" :aria-label="`Move module ${i + 1} up`" @click="move(i, -1)">Move up</Button>
            <Button variant="ghost" size="sm" :disabled="i === rows.length - 1" :aria-label="`Move module ${i + 1} down`" @click="move(i, 1)">Move down</Button>
            <Button variant="ghost" size="sm" :disabled="rows.length === 1" :aria-label="`Remove module ${i + 1}`" @click="rows.splice(i, 1)">Remove</Button>
          </div>
        </fieldset>
        <Button variant="outline" size="sm" @click="rows.push(emptyRow())">Add module</Button>
        <p v-if="error" role="alert" class="text-destructive">{{ error }}</p>
        <div class="flex justify-end gap-2"><Button variant="ghost" @click="editing = false">Cancel</Button><Button type="submit" :disabled="!complete" :loading="busy">Save</Button></div>
      </form>
    </Dialog>
    <ConfirmDialog v-model:open="confirmOpen" :title="resetting?.has_default ? `Restore the default ${resetting?.skill_name} course?` : `Delete the ${resetting?.skill_name} course?`"
      description="Your changes are discarded. Study guides stay in learners' history, but guides for renamed or added modules no longer count towards the course."
      :action="resetting?.has_default ? 'Restore' : 'Delete'" :busy="busy" :error="error" @confirm="reset" />
  </div>
</template>
