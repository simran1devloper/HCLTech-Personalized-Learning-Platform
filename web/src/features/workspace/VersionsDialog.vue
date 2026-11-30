<script setup lang="ts">
import { computed } from 'vue'
import { useMutation, useQuery } from '@tanstack/vue-query'
import { toast } from 'vue-sonner'
import Badge from '@/components/ui/Badge.vue'
import Button from '@/components/ui/Button.vue'
import Dialog from '@/components/ui/Dialog.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import { historyApi } from '@/services/api'
import { relativeTime } from '@/utils/format'

/** Earlier versions of one section; restoring one makes it the active version. */
const props = defineProps<{ sessionId: string }>()
const emit = defineEmits<{ restored: [] }>()
const sectionKey = defineModel<string>('sectionKey', { required: true })   // '' = closed
const open = computed({ get: () => !!sectionKey.value, set: (v: boolean) => { if (!v) sectionKey.value = '' } })
const versions = useQuery({ queryKey: computed(() => ['content-session', props.sessionId, 'versions', sectionKey.value]),
  queryFn: ({ signal }) => historyApi.versions(props.sessionId, sectionKey.value, { signal }), enabled: open })
const activate = useMutation({ mutationFn: (v: number) => historyApi.activateVersion(props.sessionId, sectionKey.value, v),
  onSuccess: () => { sectionKey.value = ''; emit('restored'); toast.success('Version restored') }, onError: (e) => toast.error((e as Error).message) })
</script>
<template>
  <Dialog v-model:open="open" title="Section versions" description="Earlier versions are kept. Restoring one makes it the active version.">
    <div v-if="versions.isPending.value" role="status"><Skeleton class="h-10" /></div>
    <ul v-else class="divide-y text-sm"><li v-for="v in versions.data.value?.items ?? []" :key="v.version" class="flex items-center justify-between py-2">
      <span>Version {{ v.version }} <Badge v-if="v.active" tone="success">Active</Badge><span class="ml-2 text-xs text-muted-foreground">{{ relativeTime(v.created_at) }}</span></span>
      <Button v-if="!v.active" size="sm" variant="outline" :loading="activate.isPending.value" @click="activate.mutate(v.version)">Restore</Button></li></ul>
  </Dialog>
</template>
