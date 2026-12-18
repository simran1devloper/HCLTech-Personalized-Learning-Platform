<script setup lang="ts">
import { computed, ref } from 'vue'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import Card from '@/components/ui/Card.vue'
import Button from '@/components/ui/Button.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import { submissionApi } from '@/services/admin'
import { relativeTime } from '@/utils/format'

/** Projects learners have submitted. Read-only: there is no grading or feedback yet. */
const SIZE = 20
const offset = ref(0)
const q = useQuery({ queryKey: computed(() => ['admin', 'submissions', offset.value]), queryFn: ({ signal }) => submissionApi.list(offset.value, SIZE, { signal }), placeholderData: keepPreviousData })
const FIELDS = [['note', 'Implementation notes'], ['decisions', 'Technical decisions'], ['challenges', 'Challenges'], ['learnings', 'Key learnings']] as const
const isWeb = (link: string) => /^https?:\/\//i.test(link)
</script>

<template>
  <div class="space-y-4">
    <div><h1 class="text-2xl font-semibold">Submitted projects</h1>
      <p class="text-sm text-muted-foreground">Practical tasks learners have submitted, newest first. The work is self-reported: the app has not run or checked it. Links open outside LearnAI.</p></div>
    <ErrorState v-if="q.isError.value" :message="(q.error.value as Error).message" @retry="q.refetch()" />
    <Skeleton v-else-if="!q.data.value" class="h-64" />
    <EmptyState v-else-if="!q.data.value.total" title="No submissions yet" description="Projects appear here when a learner submits one." />
    <template v-else>
      <Card v-for="s in q.data.value.items" :key="`${s.user_id}-${s.skill_id}`" :interactive="false" class="space-y-2 p-4" data-test="submission">
        <div class="flex flex-wrap items-baseline justify-between gap-2"><h2 class="font-semibold">{{ s.title }}</h2>
          <span class="text-xs text-muted-foreground">{{ s.submitted_at ? relativeTime(s.submitted_at) : '' }}</span></div>
        <p class="text-sm"><RouterLink :to="{ name: 'admin-learner', params: { id: s.user_id } }" class="text-primary hover:underline">{{ s.name }}</RouterLink>
          <span class="text-muted-foreground"> · {{ s.email }} · {{ s.skill }}</span></p>
        <p v-if="s.link" class="break-all text-sm"><a v-if="isWeb(s.link)" :href="s.link" target="_blank" rel="noopener noreferrer nofollow" class="underline">{{ s.link }}</a><span v-else>{{ s.link }}</span></p>
        <details v-if="FIELDS.some(([k]) => s[k])" class="text-sm"><summary class="cursor-pointer font-medium">Write-up</summary>
          <dl class="mt-2 space-y-2"><template v-for="[k, label] in FIELDS" :key="k"><div v-if="s[k]"><dt class="text-xs font-medium text-muted-foreground">{{ label }}</dt><dd class="whitespace-pre-wrap">{{ s[k] }}</dd></div></template></dl></details>
      </Card>
      <div class="flex items-center gap-2 text-sm">
        <Button size="sm" variant="outline" :disabled="offset === 0" @click="offset -= SIZE">Previous</Button>
        <Button size="sm" variant="outline" :disabled="offset + SIZE >= q.data.value.total" @click="offset += SIZE">Next</Button>
        <span class="text-muted-foreground">{{ offset + 1 }}–{{ Math.min(offset + SIZE, q.data.value.total) }} of {{ q.data.value.total }}</span>
      </div>
    </template>
  </div>
</template>
