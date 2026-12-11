<script setup lang="ts">
import { Toaster } from 'vue-sonner'
import 'vue-sonner/style.css'
import { useUiStore } from '@/stores/ui'
import { computed } from 'vue'
const ui = useUiStore()
const theme = computed(() => ui.theme)
</script>
<template><Toaster :theme="theme" position="bottom-right" rich-colors close-button /></template>

<style>
/* The library's light-theme status colours are below WCAG AA contrast on their tinted backgrounds. */
[data-sonner-toaster][data-sonner-theme='light'] {
  --success-text: hsl(140, 100%, 21%) !important; --info-text: hsl(210, 92%, 35%) !important;
  --warning-text: hsl(31, 92%, 30%) !important; --error-text: hsl(360, 100%, 37%) !important;
}
</style>
