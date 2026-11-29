<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import Badge from '@/components/ui/Badge.vue'
import Button from '@/components/ui/Button.vue'
import Card from '@/components/ui/Card.vue'
import CardContent from '@/components/ui/CardContent.vue'
import CardHeader from '@/components/ui/CardHeader.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import { comparisonOption, formatValue } from '@/features/admin/comparison'
import { careerApi, skillsApi } from '@/services/api'
import { adminApi, type Scope, type Tab } from '@/services/admin'
import { pct } from '@/utils/format'

const EChart = defineAsyncComponent(() => import('@/features/charts/EChart.vue'))
const scope = ref<Scope>('role'); const target = ref(''); const tab = ref<Tab>('readiness'); const days = ref(30); const includeDisabled = ref(false)
const picked = ref<string[]>([]); const compared = ref<string[]>([])

const roles = useQuery({ queryKey: ['careers'], queryFn: ({ signal }) => careerApi.roles({ signal }) })
const skills = useQuery({ queryKey: ['skills', 'all'], queryFn: ({ signal }) => skillsApi.list({}, { signal }) })
const options = computed(() => scope.value === 'role' ? (roles.data.value ?? []).map((r) => ({ id: r.slug, name: r.title }))
  : [...(skills.data.value?.items ?? [])].sort((a, b) => a.name.localeCompare(b.name)).map((s) => ({ id: s.skill_id, name: s.name })))
const TABS = computed<{ value: Tab; label: string }[]>(() => [
  scope.value === 'role' ? { value: 'readiness', label: 'Career readiness' } : { value: 'proficiency', label: 'Skill proficiency' },
  { value: 'improvement', label: 'Improvement' }, { value: 'engagement', label: 'Engagement' }])
watch(scope, (s) => { target.value = ''; tab.value = s === 'role' ? 'readiness' : 'proficiency' })
watch(options, (o) => { if (o.length && !o.some((x) => x.id === target.value)) target.value = o[0].id }, { immediate: true })
watch([scope, target], () => { picked.value = []; compared.value = [] })
watch([tab, days, includeDisabled], () => (compared.value = []))

const params = computed(() => ({ scope: scope.value, id: target.value, tab: tab.value, days: days.value, include_disabled: includeDisabled.value }))
const ranking = useQuery({ queryKey: computed(() => ['admin', 'ranking', params.value]), queryFn: ({ signal }) => adminApi.ranking(params.value, { signal }),
  enabled: computed(() => options.value.some((o) => o.id === target.value) && TABS.value.some((t) => t.value === tab.value)), refetchOnWindowFocus: false, staleTime: 60_000 })
const comparison = useQuery({ queryKey: computed(() => ['admin', 'compare', compared.value, days.value, scope.value === 'role' ? target.value : '']),
  queryFn: ({ signal }) => adminApi.compare(compared.value, days.value, scope.value === 'role' ? target.value : undefined, { signal }),
  enabled: computed(() => compared.value.length >= 2), refetchOnWindowFocus: false, staleTime: 60_000 })
function pick(id: string, on: boolean) { picked.value = on ? [...picked.value, id].slice(0, 4) : picked.value.filter((x) => x !== id) }
</script>

<template>
  <div class="space-y-4">
    <div><h1 class="text-2xl font-semibold">Compare learners</h1>
      <p class="text-sm text-muted-foreground">Learners are compared on one career role or one skill, using graded assessments only. These are learning indicators, not hiring or appraisal judgements.</p></div>
    <div class="flex flex-wrap items-end gap-3 text-sm">
      <label class="flex flex-col gap-1">Compare by<select v-model="scope" class="field h-9 px-2"><option value="role">Career role</option><option value="skill">Skill</option></select></label>
      <label class="flex flex-col gap-1">{{ scope === 'role' ? 'Career role' : 'Skill' }}<select v-model="target" class="field h-9 min-w-52 px-2" data-testid="target"><option v-for="o in options" :key="o.id" :value="o.id">{{ o.name }}</option></select></label>
      <label class="flex flex-col gap-1">Period<select v-model.number="days" class="field h-9 px-2"><option :value="7">7 days</option><option :value="30">30 days</option><option :value="90">90 days</option><option :value="365">1 year</option></select></label>
      <label class="flex h-9 items-center gap-2"><input v-model="includeDisabled" type="checkbox" />Include disabled accounts</label>
    </div>
    <div class="inline-flex flex-wrap gap-1 surface-inset p-1" role="group" aria-label="Rank by">
      <button v-for="t in TABS" :key="t.value" type="button" :aria-pressed="tab === t.value" :class="['cursor-pointer rounded-md px-3 py-1.5 text-sm font-medium', tab === t.value ? 'bg-card shadow-[var(--shadow-1)]' : 'text-muted-foreground']" @click="tab = t.value">{{ t.label }}</button>
    </div>

    <ErrorState v-if="ranking.isError.value" :message="(ranking.error.value as Error).message" @retry="ranking.refetch()" />
    <Skeleton v-else-if="ranking.isLoading.value" class="h-64" />
    <template v-else-if="ranking.data.value">
      <EmptyState v-if="!ranking.data.value.items.length" title="No learners to compare" :description="scope === 'role' ? 'No learner has this career goal yet.' : 'No learner has evidence for this skill yet.'" />
      <template v-else>
        <Card :interactive="false" class="overflow-x-auto">
          <table class="w-full text-left text-sm" data-testid="ranking">
            <thead class="text-xs text-muted-foreground"><tr class="border-b"><th class="p-3"><span class="sr-only">Select</span></th><th class="p-3">Rank</th><th class="p-3">Learner</th><th class="p-3">{{ TABS.find((t) => t.value === ranking.data.value!.tab)?.label }}</th>
              <th v-if="tab === 'readiness' || tab === 'proficiency'" class="p-3">Confidence</th><th v-if="tab === 'proficiency'" class="p-3">Change</th><th v-if="tab === 'readiness'" class="p-3">Critical gaps</th><th class="p-3">Assessments</th><th v-if="tab === 'engagement'" class="p-3">Study sessions</th></tr></thead>
            <tbody>
              <tr v-for="r in ranking.data.value.items" :key="r.user_id" class="border-b last:border-0">
                <td class="p-3"><input type="checkbox" :aria-label="`Select ${r.name}`" :checked="picked.includes(r.user_id)" :disabled="!picked.includes(r.user_id) && picked.length >= 4" @change="pick(r.user_id, ($event.target as HTMLInputElement).checked)" /></td>
                <td class="p-3 font-semibold">{{ r.rank ?? '—' }} <Badge v-if="r.similar" tone="neutral">similar</Badge></td>
                <td class="p-3"><RouterLink :to="{ name: 'admin-learner', params: { id: r.user_id } }" class="text-primary hover:underline">{{ r.name }}</RouterLink> <Badge v-if="r.status === 'disabled'" tone="danger">disabled</Badge></td>
                <td class="p-3 tabular-nums">{{ formatValue(r, ranking.data.value) }}<p v-if="r.why" class="text-xs text-muted-foreground">{{ r.why }}</p></td>
                <td v-if="tab === 'readiness' || tab === 'proficiency'" class="p-3">{{ r.why ? '—' : pct(r.confidence) }}</td>
                <td v-if="tab === 'proficiency'" class="p-3 tabular-nums">{{ r.change == null ? '—' : (r.change > 0 ? '+' : '') + r.change.toFixed(2) }}</td>
                <td v-if="tab === 'readiness'" class="p-3 text-xs">{{ r.critical_gaps?.join(', ') || '—' }}</td>
                <td class="p-3">{{ r.assessments ?? 0 }}</td><td v-if="tab === 'engagement'" class="p-3">{{ r.study_sessions }}</td>
              </tr>
            </tbody>
          </table>
        </Card>
        <div class="flex flex-wrap items-center gap-3"><Button :disabled="picked.length < 2" @click="compared = [...picked]">Compare selected ({{ picked.length }})</Button>
          <p class="text-xs text-muted-foreground">Select 2 to 4 learners. Calculated {{ new Date(ranking.data.value.calculated_at).toLocaleString() }}.</p></div>
      </template>
    </template>

    <template v-if="compared.length >= 2">
      <ErrorState v-if="comparison.isError.value" :message="(comparison.error.value as Error).message" @retry="comparison.refetch()" />
      <Skeleton v-else-if="!comparison.data.value" class="h-64" />
      <Card v-else :interactive="false"><CardHeader title="Side by side" description="Findings are produced by fixed rules from graded assessments, not by an AI model." /><CardContent class="space-y-4">
        <ul class="list-disc space-y-1 pl-5 text-sm" data-testid="findings"><li v-for="f in comparison.data.value.findings" :key="f">{{ f }}</li></ul>
        <EChart v-if="comparison.data.value.skills.length" :option="comparisonOption(comparison.data.value)" label="Proficiency by skill for the selected learners" :summary="comparison.data.value.findings.join(' ')" :height="Math.max(240, comparison.data.value.skills.length * 22 * comparison.data.value.learners.length + 70)" />
        <div class="overflow-x-auto"><table class="w-full text-left text-sm">
          <thead class="text-xs text-muted-foreground"><tr class="border-b"><th class="py-2 pr-3">Skill</th><th v-for="l in comparison.data.value.learners" :key="l.user_id" class="py-2 pr-3">{{ l.name }}</th></tr></thead>
          <tbody>
            <tr v-for="s in comparison.data.value.skills" :key="s.skill_id" class="border-b"><th scope="row" class="py-2 pr-3 font-medium">{{ s.skill }}</th>
              <td v-for="l in comparison.data.value.learners" :key="l.user_id" class="py-2 pr-3 tabular-nums"><template v-if="s.cells[l.user_id]">{{ s.cells[l.user_id]!.proficiency.toFixed(1) }} <span class="text-xs text-muted-foreground">({{ s.cells[l.user_id]!.assessments }} assessed<template v-if="!s.cells[l.user_id]!.enough">, low data</template>)</span></template><span v-else class="text-muted-foreground">—</span></td></tr>
            <tr><th scope="row" class="py-2 pr-3 font-medium">Active days</th><td v-for="l in comparison.data.value.learners" :key="l.user_id" class="py-2 pr-3">{{ l.active_days }}</td></tr>
          </tbody></table></div>
      </CardContent></Card>
    </template>
  </div>
</template>
