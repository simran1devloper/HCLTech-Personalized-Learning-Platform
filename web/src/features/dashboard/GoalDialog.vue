<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { toast } from 'vue-sonner'
import Dialog from '@/components/ui/Dialog.vue'
import Button from '@/components/ui/Button.vue'
import Input from '@/components/ui/Input.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import { useSaveGoal } from '@/composables/useSaveGoal'
import { useGoals, useRoles } from '@/composables/queries'
import type { Goal } from '@/types/api'

const open = defineModel<boolean>('open', { default: false })
const emit = defineEmits<{ saved: [goal: Goal] }>()
const roles = useRoles(); const goals = useGoals()
const slug = ref(''); const hours = ref('5')
const save = useSaveGoal()
const choosable = computed(() => (roles.data.value ?? []).filter((r) => r.status !== 'archived'))   // retired roles cannot be newly chosen
// Each time it opens, start from the current goal so saving never changes the role by accident.
watch([open, () => goals.data.value?.at(-1)?.goal_id, () => choosable.value.length], () => {
  if (!open.value || save.isPending.value) return
  const g = goals.data.value?.at(-1)
  slug.value = choosable.value.find((r) => r.slug === g?.role_slug)?.slug ?? choosable.value[0]?.slug ?? ''
  hours.value = String(g?.hours_per_week ?? 5)
}, { immediate: true })
const hoursNum = () => Math.min(80, Math.max(1, Number(hours.value) || 5))
const submit = () => save.mutate({ role_slug: slug.value, hours_per_week: hoursNum() }, { onSuccess: (g) => { toast.success('Career goal saved'); open.value = false; emit('saved', g) } })
</script>
<template>
  <Dialog v-model:open="open" title="Set your career goal" description="Your roadmap and skill gaps are calculated against this role's requirements.">
    <Skeleton v-if="roles.isPending.value" class="h-24" />
    <ErrorState v-else-if="roles.isError.value" :message="(roles.error.value as Error).message" @retry="roles.refetch()" />
    <form v-else class="space-y-4" @submit.prevent="submit">
      <fieldset class="max-h-[40vh] space-y-2 overflow-y-auto p-0.5"><legend class="mb-1 text-sm font-medium">Target role</legend>
        <label v-for="r in choosable" :key="r.slug" class="flex cursor-pointer items-center gap-2 rounded-md border p-2.5 text-sm has-[:checked]:border-primary has-[:checked]:bg-accent">
          <input v-model="slug" type="radio" name="role" :value="r.slug" class="accent-[var(--primary)]" />{{ r.title }}<span class="ml-auto text-xs text-muted-foreground">{{ r.requirements.length }} skills</span>
        </label>
      </fieldset>
      <div class="space-y-1.5"><label for="hpw" class="text-sm font-medium">Hours per week</label><Input id="hpw" v-model="hours" type="number" min="1" max="80" inputmode="numeric" /></div>
      <div class="flex justify-end gap-2"><Button variant="ghost" @click="open = false">Cancel</Button><Button type="submit" :loading="save.isPending.value">Save goal</Button></div>
    </form>
  </Dialog>
</template>
