<script setup lang="ts">
import { uuid } from '@/utils/id'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { toast } from 'vue-sonner'
import { Flag, Target } from 'lucide-vue-next'
import Card from '@/components/ui/Card.vue'
import Button from '@/components/ui/Button.vue'
import Badge from '@/components/ui/Badge.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import GoalDialog from '@/features/dashboard/GoalDialog.vue'
import SkillChecklist from '@/features/roadmap/SkillChecklist.vue'
import MilestoneCard from '@/features/roadmap/MilestoneCard.vue'
import RoadmapSummary from '@/features/roadmap/RoadmapSummary.vue'
import RoadmapHistory from '@/features/roadmap/RoadmapHistory.vue'
import { weekBlocks } from '@/features/roadmap/compare'
import { useGoals, useLiveRoadmap, useRoles } from '@/composables/queries'
import { useGoalSaving, useSaveGoal } from '@/composables/useSaveGoal'
import { roadmapApi } from '@/services/api'

const route = useRoute(); const router = useRouter(); const qc = useQueryClient()
const goals = useGoals(); const roles = useRoles()
const goalOpen = ref(false)
const goal = computed(() => goals.data.value?.at(-1))
const goalSlug = computed(() => goal.value?.role_slug)
const titleOf = (slug?: string) => roles.data.value?.find((r) => r.slug === slug)?.title ?? slug?.replace(/-/g, ' ') ?? ''
const choosable = computed(() => (roles.data.value ?? []).filter((r) => r.status !== 'archived' || r.slug === goalSlug.value))

// Like the Skill Explorer: the page shows the saved goal, and any other career can be browsed (?role=) without changing the goal.
const slug = computed(() => {
  const asked = route.query.role
  if (typeof asked === 'string' && choosable.value.some((r) => r.slug === asked)) return asked
  return goals.isPending.value ? undefined : goalSlug.value
})
const browsing = computed(() => !!slug.value && slug.value !== goalSlug.value)
const show = (s?: string) => router.replace({ query: s && s !== goalSlug.value ? { role: s } : {} })
// a newly saved goal, from any page, ends the browsing
watch(goalSlug, (now, before) => { if (before !== undefined && now !== before && route.query.role) router.replace({ query: {} }) })

const live = useLiveRoadmap(slug)
const data = computed(() => live.data.value)
const blocks = computed(() => (data.value ? weekBlocks(data.value.milestones, data.value.hours_per_week) : []))
const locked = computed(() => (data.value?.milestones ?? []).filter((m) => m.status === 'locked').map((m) => m.skill_id))
const planned = computed(() => (data.value?.milestones ?? []).filter((m) => m.status !== 'completed').map((m) => m.skill_id))
const tab = ref<'plan' | 'skills'>('plan')   // narrow screens show one at a time

const saveGoal = useSaveGoal(); const saving = useGoalSaving()
function makeGoal() {
  const role_slug = slug.value!
  saveGoal.mutate({ role_slug, hours_per_week: goal.value?.hours_per_week ?? 5 }, { onSuccess: () => toast.success(`${titleOf(role_slug)} is now your career goal`) })
}

// The page itself never depends on a stored plan. The dashboard and tutor do, so store the goal's plan when it is missing or behind.
const store = useMutation({
  mutationFn: (g: { role_slug: string; hours_per_week: number }) => roadmapApi.generate(g, uuid()),
  onSuccess: () => { for (const k of ['roadmap', 'analytics']) qc.invalidateQueries({ queryKey: [k] }) },
})
const stored = new Set<string>()   // once per career per visit, so a failure cannot loop
watch([data, saving], () => {
  const d = data.value
  if (!d?.is_goal || !d.stale || saving.value || d.goal !== goalSlug.value || stored.has(d.goal)) return
  stored.add(d.goal)
  store.mutate({ role_slug: d.goal, hours_per_week: goal.value!.hours_per_week })
}, { immediate: true })
</script>

<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div><h1 class="text-2xl font-semibold">Learning roadmap</h1>
        <p class="text-sm text-muted-foreground">The skills each career needs, in the order to learn them, based on what you already know.</p></div>
      <div class="flex flex-wrap items-end gap-2">
        <label class="text-xs text-muted-foreground">Career
          <select :value="slug ?? ''" aria-label="Career" class="mt-1 block h-10 min-w-52 field px-2 text-sm text-foreground" @change="show(($event.target as HTMLSelectElement).value)">
            <option v-if="!slug" value="" disabled>Choose a career…</option>
            <option v-for="r in choosable" :key="r.slug" :value="r.slug">{{ r.title }}{{ r.slug === goalSlug ? ' (my goal)' : '' }}</option></select></label>
        <Button v-if="browsing" :loading="saving" @click="makeGoal"><Target /> Make this my goal</Button>
        <Button variant="outline" @click="goalOpen = true">{{ goal ? 'Edit goal' : 'Set career goal' }}</Button>
      </div>
    </div>

    <p v-if="browsing && goal" role="status" class="rounded-lg border bg-accent/50 px-3 py-2 text-sm">
      You are previewing {{ titleOf(slug) }}. Your goal is still {{ titleOf(goalSlug) }}.
      <button type="button" class="ml-1 font-medium text-primary hover:underline" @click="show()">Back to my goal</button>
    </p>

    <ErrorState v-if="goals.isError.value" :message="(goals.error.value as Error).message" @retry="goals.refetch()" />
    <Skeleton v-else-if="goals.isPending.value" class="h-64" />
    <EmptyState v-else-if="!slug" :icon="Flag" title="Choose a career" description="Pick a career above to preview its roadmap, or set one as your goal.">
      <Button @click="goalOpen = true">Set career goal</Button>
    </EmptyState>
    <ErrorState v-else-if="live.isError.value && !data" :message="(live.error.value as Error).message" @retry="live.refetch()" />
    <div v-else-if="!data" role="status" class="space-y-2"><p class="text-sm text-muted-foreground">Preparing your {{ titleOf(slug) }} roadmap…</p><Skeleton class="h-64" /></div>

    <template v-else>
      <div class="inline-flex rounded-lg border bg-card p-0.5 xl:hidden" role="group" aria-label="Show">
        <Button size="sm" :variant="tab === 'plan' ? 'secondary' : 'ghost'" :aria-pressed="tab === 'plan'" @click="tab = 'plan'">Plan</Button>
        <Button size="sm" :variant="tab === 'skills' ? 'secondary' : 'ghost'" :aria-pressed="tab === 'skills'" @click="tab = 'skills'">Skills</Button>
      </div>
      <div class="grid items-start gap-4 xl:grid-cols-[1fr_22rem]">
        <div class="min-w-0 space-y-4" :class="tab === 'plan' ? '' : 'hidden xl:block'">
          <RoadmapSummary :p="data" />
          <p v-if="!data.milestones.length" class="text-sm text-muted-foreground">Nothing left to plan: you already have every skill for this role.</p>
          <section v-for="b in blocks" :key="b.label" :aria-label="b.label">
            <h2 v-if="b.scheduled" class="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{{ b.label }} <span class="font-normal normal-case">(estimated)</span></h2>
            <component :is="b.scheduled ? 'div' : 'details'">
              <summary v-if="!b.scheduled" class="mb-2 cursor-pointer text-xs font-semibold uppercase tracking-wide text-muted-foreground">{{ b.label }} ({{ b.items.length }})</summary>
              <ol class="space-y-2">
                <li v-for="i in b.items" :key="i.m.item_id"><MilestoneCard :m="i.m" :weeks="i.weeks" :next="i.m.item_id === data.next_item_id" /></li>
              </ol>
            </component>
          </section>
          <RoadmapHistory v-if="data.is_goal && data.roadmap_id" :key="data.roadmap_id" :roadmap-id="data.roadmap_id" />
        </div>

        <aside class="min-w-0 space-y-4" :class="tab === 'skills' ? '' : 'hidden xl:block'">
          <SkillChecklist :nodes="data.skills" :locked="locked" :planned="planned" />
          <Card v-if="data.achievements.length" class="p-4" :interactive="false" role="region" aria-label="Earlier achievements">
            <h2 class="font-semibold">Earlier achievements</h2>
            <p class="text-xs text-muted-foreground">Skills you have proven that this career does not require.</p>
            <ul class="mt-2 flex flex-wrap gap-1.5"><li v-for="a in data.achievements" :key="a.skill_id"><Badge tone="success">{{ a.name }}</Badge></li></ul>
          </Card>
        </aside>
      </div>
    </template>
    <GoalDialog v-model:open="goalOpen" @saved="show()" />
  </div>
</template>
