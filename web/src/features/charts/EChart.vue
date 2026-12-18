<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, shallowRef, watch } from 'vue'
import { useResizeObserver } from '@vueuse/core'
import { useUiStore } from '@/stores/ui'
import Button from '@/components/ui/Button.vue'
import Skeleton from '@/components/ui/Skeleton.vue'

/** Lazy, theme-aware, responsive ECharts wrapper. `option` should be built from backend data only.
 *  `summary` is a text alternative (and optional table) for screen readers. */
const props = defineProps<{ option: Record<string, any>; label: string; summary: string; height?: number }>()
const el = shallowRef<HTMLDivElement>()
const chart = shallowRef<any>()
const loading = shallowRef(true)
const failed = shallowRef(false)
const ui = useUiStore()
const themeKey = computed(() => ui.theme)
let disposed = false

async function mount() {
  try {
    const [{ init }] = await Promise.all([import('./echarts'), import('./theme')])
    if (disposed || !el.value) return
    chart.value = init(el.value, undefined, { renderer: 'canvas' })
    await apply()
  } catch {
    failed.value = true // e.g. the chart files of an older deployment are gone, or the connection dropped
  }
  loading.value = false
}
// a browser may remember a failed import, so only a reload is sure to fetch it again
const reload = () => window.location.reload()
async function apply() {
  if (!chart.value) return
  const { baseOption } = await import('./theme')
  // notMerge:false merges for efficient updates; theme tokens are re-resolved on each apply.
  chart.value.setOption({ ...baseOption(), ...props.option }, { notMerge: true, lazyUpdate: true })
}
onMounted(mount)
watch(() => props.option, apply, { deep: false })
watch(themeKey, () => requestAnimationFrame(apply))
useResizeObserver(el, () => chart.value?.resize())
onBeforeUnmount(() => { disposed = true; chart.value?.dispose(); chart.value = undefined })
</script>

<template>
  <div v-if="failed" class="flex flex-col items-center justify-center gap-2 text-sm" :style="{ height: (height ?? 260) + 'px' }" role="alert">
    <p class="text-muted-foreground">The chart could not be loaded.</p>
    <Button size="sm" variant="outline" @click="reload">Reload page</Button>
  </div>
  <!-- The figure carries the text alternative; ECharts overwrites aria attributes on its own host, so that is hidden. -->
  <figure v-else class="m-0" role="img" :aria-label="`${label}. ${summary}`">
    <div class="relative" :style="{ height: (height ?? 260) + 'px' }">
      <Skeleton v-if="loading" class="absolute inset-0" />
      <div ref="el" aria-hidden="true" class="size-full" />
    </div>
  </figure>
</template>
