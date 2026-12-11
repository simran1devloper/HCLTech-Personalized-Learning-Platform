<script setup lang="ts">
import { computed, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import Skeleton from '@/components/ui/Skeleton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import { compareVersions } from './compare'
import { shortDate } from './milestone'
import { keys } from '@/composables/queries'
import { roadmapApi } from '@/services/api'

/** How the stored plan changed over time. Loaded only when opened. */
const props = defineProps<{ roadmapId: string }>()
const open = ref(false)
const q = useQuery({ queryKey: computed(() => keys.versions(props.roadmapId)), queryFn: ({ signal }) => roadmapApi.versions(props.roadmapId, { signal }), enabled: open })
const versions = computed(() => [...(q.data.value?.items ?? [])].reverse())
const compareWith = ref<number | null>(null)
const diff = computed(() => { const old = versions.value.find((v) => v.version === compareWith.value); return old ? compareVersions(old, versions.value[0]) : null })
</script>

<template>
  <details class="surface p-4 text-sm" @toggle="open = ($event.target as HTMLDetailsElement).open">
    <summary class="cursor-pointer font-medium">Plan history</summary>
    <ErrorState v-if="q.isError.value" class="mt-3" :message="(q.error.value as Error).message" @retry="q.refetch()" />
    <Skeleton v-else-if="!versions.length" class="mt-3 h-16" />
    <div v-else class="mt-3 space-y-3">
      <ol class="space-y-2" aria-label="Plan versions">
        <li v-for="(v, i) in versions" :key="v.version">
          <p class="text-xs font-semibold">Version {{ v.version }}{{ i ? '' : ' (latest)' }}<template v-if="v.created_at"> · {{ shortDate(v.created_at) }}</template></p>
          <ul class="list-disc pl-5 text-xs text-muted-foreground"><li v-for="c in v.change_summary" :key="c">{{ c }}</li></ul>
        </li>
      </ol>
      <label v-if="versions.length > 1" class="block text-xs">Compare the latest with
        <select v-model.number="compareWith" class="mt-1 h-9 w-full field px-2 text-sm"><option :value="null">Select a version…</option>
          <option v-for="v in versions.slice(1)" :key="v.version" :value="v.version">Version {{ v.version }}</option></select></label>
      <div v-if="diff" class="space-y-1 text-xs" aria-live="polite">
        <p class="text-muted-foreground">Remaining effort {{ diff.hoursDelta > 0 ? '+' : '' }}{{ diff.hoursDelta }} h</p>
        <p v-for="m in diff.added" :key="'a' + m.item_id">+ {{ m.skill_name }}</p>
        <p v-for="m in diff.removed" :key="'r' + m.item_id">− {{ m.skill_name }}</p>
        <p v-for="c in diff.statusChanged" :key="c.skill">{{ c.skill }}: {{ c.from }} → {{ c.to }}</p>
        <p v-if="!diff.added.length && !diff.removed.length && !diff.statusChanged.length" class="text-muted-foreground">No differences.</p>
      </div>
    </div>
  </details>
</template>
