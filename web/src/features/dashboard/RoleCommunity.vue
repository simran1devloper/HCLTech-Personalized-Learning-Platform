<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import Card from '@/components/ui/Card.vue'
import CardHeader from '@/components/ui/CardHeader.vue'
import CardContent from '@/components/ui/CardContent.vue'
import Progress from '@/components/ui/Progress.vue'
import Badge from '@/components/ui/Badge.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import { careerApi } from '@/services/api'

/** How many learners are upskilling towards each focus role. Real counts from saved career goals; nothing is padded. */
const q = useQuery({ queryKey: ['role-community'], queryFn: ({ signal }) => careerApi.community({ signal }) })
const plural = (n: number) => `${n} learner${n === 1 ? '' : 's'}`
</script>

<template>
  <Card data-test="role-community">
    <CardHeader title="Who is upskilling" description="Learners by current career goal, across the platform">
      <template #action><Badge v-if="q.data.value?.sample" tone="warning">Sample data</Badge></template>
    </CardHeader>
    <CardContent class="space-y-3">
      <Skeleton v-if="q.isPending.value" class="h-32" />
      <ErrorState v-else-if="q.isError.value" :message="(q.error.value as Error).message" @retry="q.refetch()" />
      <template v-else-if="q.data.value">
        <p class="text-sm"><span class="font-semibold">{{ plural(q.data.value.total_learners) }}</span> {{ q.data.value.total_learners === 1 ? 'has' : 'have' }} set a career goal.</p>
        <ul class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <li v-for="r in q.data.value.focus" :key="r.slug">
            <div class="mb-1 flex items-baseline justify-between gap-2 text-sm"><span class="font-medium">{{ r.title }}</span><span class="text-xs tabular-nums text-muted-foreground">{{ plural(r.learners) }}</span></div>
            <Progress :value="r.learners" :max="Math.max(1, q.data.value.total_learners)" :label="`${r.title}: ${plural(r.learners)}`" />
          </li>
        </ul>
        <p class="text-xs text-muted-foreground">Other roles: {{ q.data.value.other_learners }}. {{ q.data.value.sample ? 'These numbers are illustrative, not real usage.' : 'Each learner is counted once, under their latest goal.' }}</p>
      </template>
    </CardContent>
  </Card>
</template>
