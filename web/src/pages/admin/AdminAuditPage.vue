<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import Card from '@/components/ui/Card.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import Pager from '@/features/admin/Pager.vue'
import { adminApi } from '@/services/admin'

const LIMIT = 50
const action = ref(''); const offset = ref(0)
watch(action, () => (offset.value = 0))
const params = computed(() => ({ action: action.value, offset: offset.value, limit: LIMIT }))
const log = useQuery({ queryKey: computed(() => ['admin', 'audit', params.value]), queryFn: ({ signal }) => adminApi.audit(params.value, { signal }), placeholderData: keepPreviousData })
</script>

<template>
  <div class="space-y-4">
    <div><h1 class="text-2xl font-semibold">Audit log</h1><p class="text-sm text-muted-foreground">Who did what, and when. Entries cannot be edited here.</p></div>
    <label class="flex w-fit items-center gap-2 text-sm">Area<select v-model="action" class="field h-9 px-2"><option value="">Everything</option><option value="user">Users</option><option value="role">Access roles</option><option value="performance">Performance views</option><option value="skill">Skills</option><option value="career_role">Career roles</option><!-- <option value="question">Questions</option> --></select></label>
    <ErrorState v-if="log.isError.value" :message="(log.error.value as Error).message" @retry="log.refetch()" />
    <Skeleton v-else-if="log.isPending.value" class="h-64" />
    <EmptyState v-else-if="!log.data.value?.items.length" title="Nothing recorded yet" />
    <template v-else>
      <Card :interactive="false" class="overflow-x-auto"><table class="w-full text-left text-sm">
        <thead class="text-xs text-muted-foreground"><tr class="border-b"><th class="p-3">When</th><th class="p-3">Who</th><th class="p-3">Action</th><th class="p-3">Record</th><th class="p-3">Details</th></tr></thead>
        <tbody><tr v-for="e in log.data.value.items" :key="e.id" class="border-b align-top last:border-0">
          <td class="p-3 whitespace-nowrap">{{ new Date(e.created_at).toLocaleString() }}</td><td class="p-3">{{ e.actor_name ?? (e.actor_id ? 'Unknown' : 'System or deleted user') }}</td><td class="p-3">{{ e.action }}</td>
          <td class="p-3 break-all text-xs">{{ e.entity }}<template v-if="e.entity_id"> · {{ e.entity_id }}</template></td>
          <td class="p-3"><details v-if="Object.keys(e.details).length"><summary class="cursor-pointer text-primary">Show</summary><pre class="mt-1 max-w-md overflow-x-auto whitespace-pre-wrap text-xs">{{ JSON.stringify(e.details, null, 2) }}</pre></details><span v-else class="text-muted-foreground">—</span></td>
        </tr></tbody></table></Card>
      <Pager v-model:offset="offset" :total="log.data.value.total" :limit="LIMIT" />
    </template>
  </div>
</template>
