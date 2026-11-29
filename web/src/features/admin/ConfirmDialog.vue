<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from '@/components/ui/Button.vue'
import Dialog from '@/components/ui/Dialog.vue'
/** Asks before a destructive change. With `typed`, the person must type that text first. */
const props = defineProps<{ title: string; description: string; action: string; busy?: boolean; error?: string; typed?: string }>()
const emit = defineEmits<{ confirm: [typed: string] }>()
const open = defineModel<boolean>('open', { default: false })
const entry = ref('')
watch(open, () => (entry.value = ''))
const ready = computed(() => !props.typed || entry.value.trim().toLowerCase() === props.typed.toLowerCase())
</script>
<template>
  <Dialog v-model:open="open" :title="title" :description="description">
    <form class="space-y-3" @submit.prevent="ready && emit('confirm', entry.trim())">
      <label v-if="typed" class="block space-y-1 text-sm">Type <strong class="break-all">{{ typed }}</strong> to confirm
        <input v-model="entry" class="field h-9 w-full px-3 text-sm" autocomplete="off" data-testid="confirm-text" /></label>
      <p v-if="error" role="alert" class="text-sm text-destructive">{{ error }}</p>
      <div class="flex justify-end gap-2">
        <Button variant="ghost" @click="open = false">Cancel</Button>
        <Button type="submit" variant="destructive" :disabled="!ready" :loading="busy">{{ action }}</Button>
      </div>
    </form>
  </Dialog>
</template>
