<script setup lang="ts">
import { computed } from 'vue'
import Button from '@/components/ui/Button.vue'
const props = defineProps<{ total: number; limit: number }>()
const offset = defineModel<number>('offset', { required: true })
const to = computed(() => Math.min(offset.value + props.limit, props.total))
</script>
<template>
  <nav class="flex items-center justify-between gap-3 text-sm text-muted-foreground" aria-label="Pagination">
    <span>{{ total ? `${offset + 1}–${to} of ${total}` : 'No results' }}</span>
    <span class="flex gap-2">
      <Button variant="outline" size="sm" :disabled="offset === 0" @click="offset = Math.max(0, offset - limit)">Previous</Button>
      <Button variant="outline" size="sm" :disabled="to >= total" @click="offset += limit">Next</Button>
    </span>
  </nav>
</template>
