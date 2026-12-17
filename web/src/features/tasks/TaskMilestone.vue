<script setup lang="ts">
import { computed, ref } from 'vue'
import { Check, ChevronDown, Clock, ExternalLink } from 'lucide-vue-next'
import { RouterLink } from 'vue-router'
import Badge from '@/components/ui/Badge.vue'
import type { TaskMilestone } from '@/types/api'

/** One step of the project: collapsed it shows the title, time and state; expanded, the instructions that fit the learner's level. */
const props = defineProps<{ m: TaskMilestone; level: string; disabled: boolean; startOpen: boolean; skill: string }>()
const done = defineModel<boolean>({ required: true })
const open = ref(props.startOpen)
const id = computed(() => `milestone-${props.m.index}`)
const written = computed(() => !!(props.m.objective || props.m.steps.length || props.m.expected))
</script>

<template>
  <li class="relative pl-9" :data-test="`milestone-${m.index + 1}`" :data-done="done">
    <span class="absolute left-0 top-3 flex size-6 items-center justify-center rounded-full border text-xs font-medium"
      :class="done ? 'border-success bg-success text-white' : 'border-border bg-background text-muted-foreground'" aria-hidden="true">
      <Check v-if="done" class="size-3.5" /><template v-else>{{ m.index + 1 }}</template></span>
    <div class="rounded-md border">
      <button type="button" class="flex w-full items-center gap-2 px-3 py-2.5 text-left" :aria-expanded="open" :aria-controls="id" @click="open = !open">
        <span class="min-w-0 flex-1"><span class="block text-sm font-medium">{{ m.title }}</span>
          <span v-if="m.minutes" class="flex items-center gap-1 text-xs text-muted-foreground"><Clock class="size-3" aria-hidden="true" />About {{ m.minutes }} min</span></span>
        <Badge :tone="done ? 'success' : 'neutral'">{{ done ? 'Complete' : 'To do' }}</Badge>
        <ChevronDown class="size-4 shrink-0 text-muted-foreground transition-transform" :class="open && 'rotate-180'" aria-hidden="true" />
      </button>
      <div v-show="open" :id="id" class="space-y-3 border-t px-3 py-3 text-sm">
        <template v-if="written">
          <p v-if="m.objective"><span class="font-medium">Objective. </span>{{ m.objective }}</p>
          <p v-if="m.concepts.length" class="flex flex-wrap items-center gap-1"><span class="mr-1 text-xs font-medium text-muted-foreground">Concepts</span><Badge v-for="c in m.concepts" :key="c">{{ c }}</Badge></p>
          <div v-if="m.steps.length"><p class="mb-1 font-medium">Steps</p><ol class="list-decimal space-y-1 pl-5 text-muted-foreground"><li v-for="s in m.steps" :key="s">{{ s }}</li></ol></div>
          <div v-if="m.constraints.length"><p class="mb-1 font-medium">Constraints to design for</p><ul class="list-disc space-y-1 pl-5 text-muted-foreground"><li v-for="s in m.constraints" :key="s">{{ s }}</li></ul></div>
          <details v-if="m.starter" class="rounded-md bg-muted/50 px-3 py-2"><summary class="cursor-pointer text-xs font-medium">Starter example</summary>
            <pre class="mt-2 overflow-x-auto text-xs"><code>{{ m.starter }}</code></pre></details>
          <details v-if="m.hints.length" class="rounded-md bg-muted/50 px-3 py-2"><summary class="cursor-pointer text-xs font-medium">Hints</summary>
            <ul class="mt-2 list-disc space-y-1 pl-5 text-xs text-muted-foreground"><li v-for="h in m.hints" :key="h">{{ h }}</li></ul></details>
          <p v-if="m.expected"><span class="font-medium">Expected output. </span>{{ m.expected }}</p>
          <div v-if="m.acceptance.length"><p class="mb-1 font-medium">Acceptance criteria</p>
            <p class="mb-1 text-xs text-muted-foreground">Check these yourself. The app does not run or check your work.</p>
            <ul class="space-y-1"><li v-for="a in m.acceptance" :key="a" class="flex gap-2"><Check class="mt-0.5 size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />{{ a }}</li></ul></div>
          <ul v-if="m.resources.length" class="flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label="Resources">
            <li v-for="r in m.resources" :key="r.url"><a :href="r.url" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1 underline underline-offset-2">{{ r.title }}<ExternalLink class="size-3" aria-hidden="true" /></a></li></ul>
          <p class="text-xs text-muted-foreground">Stuck? <RouterLink :to="{ name: 'tutor', query: { skill } }" class="underline underline-offset-2">Ask the AI tutor about {{ skill }}</RouterLink>.</p>
        </template>
        <p v-else class="text-muted-foreground">Written instructions for this step are not available yet. Do it in your own way, then mark it complete when you are satisfied.</p>
        <label class="flex items-center gap-2 border-t pt-3 font-medium"><input v-model="done" type="checkbox" :disabled="disabled" />Mark this milestone complete</label>
      </div>
    </div>
  </li>
</template>
