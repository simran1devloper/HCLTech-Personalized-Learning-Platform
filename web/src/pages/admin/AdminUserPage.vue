<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import Badge from '@/components/ui/Badge.vue'
import Button from '@/components/ui/Button.vue'
import Card from '@/components/ui/Card.vue'
import CardContent from '@/components/ui/CardContent.vue'
import CardHeader from '@/components/ui/CardHeader.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import ConfirmDialog from '@/features/admin/ConfirmDialog.vue'
import { useAction } from '@/features/admin/useAction'
import { adminApi, type AccessRole } from '@/services/admin'
import { useAuthStore } from '@/stores/auth'
import { dateShort, relativeTime } from '@/utils/format'

const route = useRoute(); const router = useRouter(); const auth = useAuthStore(); const qc = useQueryClient()
const id = computed(() => String(route.params.id))
const deleted = ref(false)
const user = useQuery({ queryKey: computed(() => ['admin', 'user', id.value]), queryFn: ({ signal }) => adminApi.user(id.value, { signal }), enabled: computed(() => !deleted.value) })
const self = computed(() => auth.user?.id === id.value)
const { run, busy, error } = useAction()
const confirmDisable = ref(false); const confirmDelete = ref(false)

async function toggleRole(role: AccessRole, held: boolean) { await run(() => adminApi.setRole(id.value, role, held), held ? `${role} role granted` : `${role} role removed`) }
async function disable() { if (await run(() => adminApi.setStatus(id.value, 'disabled'), 'Account disabled')) confirmDisable.value = false }
async function remove(email: string) {
  const ok = await run(async () => {
    await adminApi.deleteUser(id.value, email)
    deleted.value = true                                   // stop this page from reloading a user that no longer exists
    qc.removeQueries({ queryKey: ['admin', 'user', id.value] }); qc.removeQueries({ queryKey: ['admin', 'performance', id.value] })
  }, 'User permanently deleted')
  if (ok) router.push({ name: 'admin-users' })
}
</script>

<template>
  <div class="space-y-4">
    <RouterLink :to="{ name: 'admin-users' }" class="text-sm text-primary hover:underline">← All users</RouterLink>
    <ErrorState v-if="user.isError.value" :message="(user.error.value as Error).message" @retry="user.refetch()" />
    <Skeleton v-else-if="!user.data.value" class="h-72" />
    <template v-else>
      <div class="flex flex-wrap items-center gap-3">
        <div><h1 class="text-2xl font-semibold">{{ user.data.value.name }}</h1><p class="text-sm text-muted-foreground">{{ user.data.value.email }}</p></div>
        <Badge :tone="user.data.value.status === 'active' ? 'success' : 'danger'">{{ user.data.value.status }}</Badge>
        <Button class="ml-auto" size="sm" @click="router.push({ name: 'admin-learner', params: { id } })">View performance</Button>
      </div>
      <div class="grid gap-4 lg:grid-cols-2">
        <Card :interactive="false"><CardHeader title="Account" /><CardContent>
          <dl class="grid grid-cols-2 gap-3 text-sm">
            <div><dt class="text-xs text-muted-foreground">Joined</dt><dd>{{ dateShort(user.data.value.created_at) }}</dd></div>
            <div><dt class="text-xs text-muted-foreground">Last seen</dt><dd>{{ user.data.value.last_seen_at ? relativeTime(user.data.value.last_seen_at) : 'Never' }}</dd></div>
            <div><dt class="text-xs text-muted-foreground">Career goal</dt><dd>{{ user.data.value.goals[0]?.role_slug ?? 'Not set' }}</dd></div>
            <div><dt class="text-xs text-muted-foreground">Assessments completed</dt><dd>{{ user.data.value.counts.assessments_completed }}</dd></div>
            <div><dt class="text-xs text-muted-foreground">Study sessions</dt><dd>{{ user.data.value.counts.study_sessions }}</dd></div>
            <div><dt class="text-xs text-muted-foreground">Tutor conversations</dt><dd>{{ user.data.value.counts.tutor_conversations }}</dd></div>
            <div><dt class="text-xs text-muted-foreground">Study content tokens (in / out)</dt><dd>{{ user.data.value.tokens.study_content.input }} / {{ user.data.value.tokens.study_content.output }}</dd></div>
            <div><dt class="text-xs text-muted-foreground">Tutor tokens (in / out)</dt><dd>{{ user.data.value.tokens.tutor.input }} / {{ user.data.value.tokens.tutor.output }}</dd></div>
          </dl>
        </CardContent></Card>
        <Card :interactive="false"><CardHeader title="Access and security" :description="self ? 'You cannot change your own access.' : undefined" /><CardContent class="space-y-4 text-sm">
          <fieldset class="space-y-2" :disabled="self || busy"><legend class="text-xs text-muted-foreground">Access roles (everyone is a learner)</legend>
            <label v-for="r in (['admin', 'reviewer'] as AccessRole[])" :key="r" class="flex items-center gap-2 capitalize">
              <input type="checkbox" :checked="user.data.value.roles.includes(r)" :data-testid="`role-${r}`" @change="toggleRole(r, ($event.target as HTMLInputElement).checked).then(() => user.refetch())" />{{ r }}</label>
          </fieldset>
          <div class="flex flex-wrap gap-2">
            <Button v-if="user.data.value.status === 'active'" variant="outline" size="sm" :disabled="self" @click="confirmDisable = true">Disable account</Button>
            <Button v-else variant="outline" size="sm" :loading="busy" @click="run(() => adminApi.setStatus(id, 'active'), 'Account enabled')">Enable account</Button>
            <Button variant="outline" size="sm" :loading="busy" @click="run(() => adminApi.revokeSessions(id), self ? 'Signed out everywhere' : 'The user is signed out everywhere')">Sign out everywhere</Button>
          </div>
          <div class="rounded-md border border-destructive/40 p-3">
            <p class="font-medium">Delete permanently</p>
            <p class="text-xs text-muted-foreground">Removes the account and all of its learning data. This cannot be undone. Disable the account instead if you may need it again.</p>
            <Button class="mt-2" variant="destructive" size="sm" :disabled="self" @click="confirmDelete = true">Delete user</Button>
          </div>
        </CardContent></Card>
      </div>
      <ConfirmDialog v-model:open="confirmDisable" title="Disable this account?" description="The user is signed out and cannot sign in until you enable the account again. Their data is kept." action="Disable" :busy="busy" :error="error" @confirm="disable" />
      <ConfirmDialog v-model:open="confirmDelete" title="Delete this user permanently?" description="All of this user's learning data is removed. This cannot be undone." action="Delete permanently" :typed="user.data.value.email" :busy="busy" :error="error" @confirm="remove" />
    </template>
  </div>
</template>
