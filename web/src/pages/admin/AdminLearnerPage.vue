<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { useRoute } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import Badge from '@/components/ui/Badge.vue'
import Card from '@/components/ui/Card.vue'
import CardContent from '@/components/ui/CardContent.vue'
import CardHeader from '@/components/ui/CardHeader.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import { describe, progressionOption } from '@/features/dashboard/analyticsOptions'
import { adminApi } from '@/services/admin'
import { useAuthStore } from '@/stores/auth'
import { dateShort, pct, relativeTime } from '@/utils/format'

const EChart = defineAsyncComponent(() => import('@/features/charts/EChart.vue'))
const route = useRoute()
const id = computed(() => String(route.params.id))
// every request is written to the audit log, so it is not repeated on window focus
const auth = useAuthStore()
const q = useQuery({ queryKey: computed(() => ['admin', 'performance', id.value]), queryFn: ({ signal }) => adminApi.performance(id.value, { signal }), staleTime: 60_000, refetchOnWindowFocus: false })
const s = computed(() => q.data.value?.summary)
</script>

<template>
  <div class="space-y-4">
    <RouterLink :to="{ name: 'admin-performance' }" class="text-sm text-primary hover:underline">← Compare learners</RouterLink>
    <ErrorState v-if="q.isError.value" :message="(q.error.value as Error).message" @retry="q.refetch()" />
    <Skeleton v-else-if="!q.data.value || !s" class="h-96" />
    <template v-else>
      <div class="flex flex-wrap items-center gap-3">
        <div><h1 class="text-2xl font-semibold">{{ q.data.value.user.name }}</h1>
          <p class="text-sm text-muted-foreground">Goal: {{ s.career?.title ?? 'Not set' }} · Last seen {{ q.data.value.user.last_seen_at ? relativeTime(q.data.value.user.last_seen_at) : 'never' }}. The same figures the learner sees.</p></div>
        <Badge v-if="q.data.value.user.status === 'disabled'" tone="danger">disabled</Badge>
        <RouterLink v-if="auth.isAdmin" :to="{ name: 'admin-user', params: { id } }" class="ml-auto text-sm text-primary hover:underline">Manage account</RouterLink>
      </div>
      <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Card :interactive="false" class="p-4"><p class="text-xs text-muted-foreground">Career readiness</p><p class="text-2xl font-semibold">{{ pct(s.career?.readiness) }}</p><p class="text-xs text-muted-foreground">{{ s.career ? `${pct(s.career.evidence_confidence)} evidence confidence` : 'No career goal' }}</p></Card>
        <Card :interactive="false" class="p-4"><p class="text-xs text-muted-foreground">Skills assessed</p><p class="text-2xl font-semibold">{{ s.skills_assessed }}</p></Card>
        <Card :interactive="false" class="p-4"><p class="text-xs text-muted-foreground">Assessments completed</p><p class="text-2xl font-semibold">{{ s.assessments_completed }}</p><p class="text-xs text-muted-foreground">{{ s.consistency.active_days_last_28 }} active days in the last 28</p></Card>
        <Card :interactive="false" class="p-4"><p class="text-xs text-muted-foreground">Roadmap completion</p><p class="text-2xl font-semibold">{{ pct(s.roadmap_completion.ratio) }}</p><p class="text-xs text-muted-foreground">{{ s.roadmap_completion.done }} of {{ s.roadmap_completion.total }} milestones</p></Card>
      </div>
      <div class="grid gap-4 lg:grid-cols-2">
        <Card :interactive="false"><CardHeader title="Proficiency over time" /><CardContent>
          <EmptyState v-if="!s.proficiency_series.length" title="No assessments yet" />
          <EChart v-else :option="progressionOption(s)" label="Proficiency over time" :summary="describe.progression(s)" /></CardContent></Card>
        <Card :interactive="false"><CardHeader title="Strongest and weakest skills" /><CardContent class="grid gap-4 sm:grid-cols-2">
          <div v-for="g in [{ t: 'Strongest', rows: s.strongest }, { t: 'Weakest', rows: s.weakest }]" :key="g.t"><h3 class="mb-1 text-xs font-semibold uppercase text-muted-foreground">{{ g.t }}</h3>
            <p v-if="!g.rows.length" class="text-xs text-muted-foreground">No assessed skills.</p>
            <ol v-else class="space-y-1 text-sm"><li v-for="r in g.rows" :key="r.skill_id" class="flex justify-between gap-2"><span>{{ r.skill }}</span><span class="tabular-nums text-muted-foreground">{{ r.proficiency.toFixed(1) }} · {{ pct(r.confidence) }}</span></li></ol></div>
          <div v-if="s.career?.critical_gaps.length" class="sm:col-span-2"><h3 class="mb-1 text-xs font-semibold uppercase text-muted-foreground">Critical gaps</h3>
            <p class="flex flex-wrap gap-1"><Badge v-for="g in s.career.critical_gaps" :key="g" tone="warning">{{ g }}</Badge></p></div>
        </CardContent></Card>
      </div>
      <Card :interactive="false" class="overflow-x-auto"><CardHeader title="Assessment and diagnostic history" /><CardContent>
        <EmptyState v-if="!q.data.value.attempts.length" title="Nothing taken yet" />
        <table v-else class="w-full text-left text-sm"><thead class="text-xs text-muted-foreground"><tr class="border-b"><th class="py-2 pr-3">Date</th><th class="py-2 pr-3">Skill</th><th class="py-2 pr-3">Type</th><th class="py-2 pr-3">Questions</th><th class="py-2">Score</th></tr></thead>
          <tbody><tr v-for="a in q.data.value.attempts" :key="a.attempt_id" class="border-b last:border-0"><td class="py-2 pr-3">{{ dateShort(a.started_at) }}</td><td class="py-2 pr-3">{{ a.skill }}</td><td class="py-2 pr-3 capitalize">{{ a.kind }}</td><td class="py-2 pr-3">{{ a.questions }}</td><td class="py-2">{{ a.status === 'completed' ? pct(a.score) : 'Not finished' }}</td></tr></tbody></table>
      </CardContent></Card>
    </template>
  </div>
</template>
