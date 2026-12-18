<script setup lang="ts">
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { toast } from 'vue-sonner'
import Card from '@/components/ui/Card.vue'
import Badge from '@/components/ui/Badge.vue'
import Button from '@/components/ui/Button.vue'
import { accessApi } from '@/services/admin'
import { relativeTime } from '@/utils/format'

/** The administrator's notification: people waiting for reviewer access. Hidden while nobody is. */
const qc = useQueryClient()
const q = useQuery({ queryKey: ['admin', 'access-requests'], queryFn: ({ signal }) => accessApi.list({ signal }), refetchInterval: 60_000, refetchOnMount: 'always' })
const decide = useMutation({
  mutationFn: (v: { id: string; decision: 'approve' | 'decline' }) => accessApi.decide(v.id, v.decision),
  onSuccess: (_r, v) => toast.success(v.decision === 'approve' ? 'Reviewer access granted' : 'Request declined'),
  onError: (e) => toast.error((e as Error).message),
  onSettled: () => qc.invalidateQueries({ queryKey: ['admin'] }),
})
</script>

<template>
  <p v-if="q.isError.value" class="text-sm text-muted-foreground" role="alert">Access requests could not be loaded.</p>
  <Card v-else-if="q.data.value?.items.length" :interactive="false" class="space-y-3 border-primary p-4" role="region" aria-label="Access requests">
    <h2 class="flex items-center gap-2 font-semibold">Reviewer access requests <Badge tone="warning">{{ q.data.value.items.length }}</Badge></h2>
    <ul class="divide-y">
      <li v-for="r in q.data.value.items" :key="r.user_id" class="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
        <span><span class="font-medium">{{ r.name }}</span> <span class="text-muted-foreground">{{ r.email }}</span>
          <span class="block text-xs text-muted-foreground">Asked {{ relativeTime(r.requested_at) }} · account created {{ relativeTime(r.account_created_at) }}</span></span>
        <span class="flex gap-2">
          <Button size="sm" :disabled="decide.isPending.value" :aria-label="`Approve ${r.name}`" @click="decide.mutate({ id: r.user_id, decision: 'approve' })">Approve</Button>
          <Button size="sm" variant="outline" :disabled="decide.isPending.value" :aria-label="`Decline ${r.name}`" @click="decide.mutate({ id: r.user_id, decision: 'decline' })">Decline</Button>
        </span>
      </li>
    </ul>
  </Card>
</template>
