<script setup lang="ts">
import { computed, watch } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { ArrowLeft } from 'lucide-vue-next'
import Card from '@/components/ui/Card.vue'
import { keys } from '@/composables/queries'
import { roadmapApi } from '@/services/api'

/** The way back from a quiz or study guide: where this skill now stands on the current roadmap and what comes next.
 *  Shows nothing when there is no roadmap, or the skill is not on it. */
const props = defineProps<{ skillId?: string; skillName?: string; refreshKey?: unknown }>()
const qc = useQueryClient()
const q = useQuery({ queryKey: keys.progress('active'), queryFn: ({ signal }) => roadmapApi.progress('active', { signal }), retry: false, refetchOnMount: 'always' })
// reading progress changed (a section marked understood): the saved state is written first, so re-read shortly after
watch(() => JSON.stringify(props.refreshKey), (now, before) => { if (before !== undefined && now !== before) setTimeout(() => qc.invalidateQueries({ queryKey: keys.progress('active') }), 1500) })
const m = computed(() => q.data.value?.milestones.find((x) => x.skill_id === props.skillId || x.skill_name.toLowerCase() === props.skillName?.toLowerCase()))
const next = computed(() => q.data.value?.milestones.find((x) => x.item_id === q.data.value?.next_item_id && x.item_id !== m.value?.item_id))
</script>

<template>
  <Card v-if="m" :interactive="false" class="flex flex-wrap items-center justify-between gap-2 p-3 text-sm" role="region" aria-label="Your roadmap">
    <div class="min-w-0">
      <p class="font-medium">{{ m.skill_name }} on your roadmap: {{ m.status === 'completed' ? 'completed' : `${m.progress}% done` }}</p>
      <p v-if="m.remaining" class="text-xs text-muted-foreground">{{ m.remaining }}</p>
      <p v-if="next" class="text-xs text-muted-foreground">Next step: {{ next.skill_name }}</p>
    </div>
    <RouterLink :to="{ name: 'roadmap' }" class="inline-flex items-center gap-1 font-medium text-primary hover:underline"><ArrowLeft class="size-4" aria-hidden="true" />Back to roadmap</RouterLink>
  </Card>
</template>
