<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import Badge from '@/components/ui/Badge.vue'
import Card from '@/components/ui/Card.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import Pager from '@/features/admin/Pager.vue'
import { adminApi } from '@/services/admin'
import { useDebounced } from '@/composables/useDebounced'
import { dateShort, relativeTime } from '@/utils/format'

const LIMIT = 25
const search = ref(''); const role = ref(''); const status = ref(''); const offset = ref(0)
const term = useDebounced(search, 300)
watch([term, role, status], () => (offset.value = 0))
const params = computed(() => ({ q: term.value.trim(), role: role.value, status: status.value, offset: offset.value, limit: LIMIT }))
const users = useQuery({ queryKey: computed(() => ['admin', 'users', params.value]), queryFn: ({ signal }) => adminApi.users(params.value, { signal }), placeholderData: keepPreviousData })
</script>

<template>
  <div class="space-y-4">
    <div><h1 class="text-2xl font-semibold">Users</h1><p class="text-sm text-muted-foreground">Manage accounts and access roles, or open a learner's performance.</p></div>
    <div class="flex flex-wrap gap-2">
      <input v-model="search" class="field h-9 w-full max-w-xs px-3 text-sm" placeholder="Search name or email" aria-label="Search users" maxlength="80" />
      <select v-model="role" class="field h-9 px-2 text-sm" aria-label="Filter by role"><option value="">All roles</option><option value="admin">Admins</option><option value="reviewer">Reviewers</option></select>
      <select v-model="status" class="field h-9 px-2 text-sm" aria-label="Filter by status"><option value="">Any status</option><option value="active">Active</option><option value="disabled">Disabled</option></select>
    </div>
    <ErrorState v-if="users.isError.value" :message="(users.error.value as Error).message" @retry="users.refetch()" />
    <Skeleton v-else-if="users.isPending.value" class="h-64" />
    <EmptyState v-else-if="!users.data.value?.items.length" title="No users match" />
    <template v-else>
      <Card :interactive="false" class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <thead class="text-xs text-muted-foreground"><tr class="border-b"><th class="p-3">Name</th><th class="p-3">Email</th><th class="p-3">Roles</th><th class="p-3">Status</th><th class="p-3">Joined</th><th class="p-3">Last seen</th><th class="p-3"><span class="sr-only">Actions</span></th></tr></thead>
          <tbody>
            <tr v-for="u in users.data.value.items" :key="u.id" class="border-b last:border-0">
              <td class="p-3 font-medium"><RouterLink :to="{ name: 'admin-user', params: { id: u.id } }" class="text-primary hover:underline">{{ u.name }}</RouterLink></td>
              <td class="p-3">{{ u.email }}</td>
              <td class="p-3"><span class="flex flex-wrap gap-1"><Badge v-for="r in u.roles" :key="r" :tone="r === 'learner' ? 'neutral' : 'info'">{{ r }}</Badge></span></td>
              <td class="p-3"><Badge :tone="u.status === 'active' ? 'success' : 'danger'">{{ u.status }}</Badge></td>
              <td class="p-3 whitespace-nowrap">{{ dateShort(u.created_at) }}</td>
              <td class="p-3 whitespace-nowrap">{{ u.last_seen_at ? relativeTime(u.last_seen_at) : 'Never' }}</td>
              <td class="p-3"><RouterLink :to="{ name: 'admin-learner', params: { id: u.id } }" class="text-primary hover:underline">Performance</RouterLink></td>
            </tr>
          </tbody>
        </table>
      </Card>
      <Pager v-model:offset="offset" :total="users.data.value.total" :limit="LIMIT" />
    </template>
  </div>
</template>
