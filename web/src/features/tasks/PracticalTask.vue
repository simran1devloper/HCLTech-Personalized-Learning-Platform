<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { toast } from 'vue-sonner'
import { CheckCircle2 } from 'lucide-vue-next'
import Button from '@/components/ui/Button.vue'
import Input from '@/components/ui/Input.vue'
import Badge from '@/components/ui/Badge.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import { STATUS_LABEL } from './status'
import { taskApi } from '@/services/api'

/** One skill's hands-on task. "Done" is the learner's own claim: nothing checks the work, so it changes no score. */
const props = defineProps<{ skillId: string }>()
const qc = useQueryClient()
const task = useQuery({ queryKey: ['practical-task', () => props.skillId], queryFn: ({ signal }) => taskApi.get(props.skillId, { signal }) })
const t = computed(() => task.data.value)
const form = reactive({ checked: [] as number[], link: '', note: '' })
const loaded = ref('')
// fill the form once per skill: a background refetch must not overwrite what is being typed
watch(() => task.data.value, (t) => { if (t && loaded.value !== t.skill_id) { loaded.value = t.skill_id; form.checked = [...t.checked]; form.link = t.link; form.note = t.note } }, { immediate: true })
const save = useMutation({
  mutationFn: (done: boolean) => taskApi.save(props.skillId, { ...form, done }),
  onSuccess: (t, done) => {
    qc.setQueryData(['practical-task', props.skillId], t)
    qc.invalidateQueries({ queryKey: ['practical-tasks'] })
    qc.invalidateQueries({ queryKey: ['session-task'] })
    toast.success(done ? 'Task marked as done' : 'Progress saved')
  },
  onError: (e) => toast.error((e as Error).message),
})
const ready = computed(() => !!task.data.value && form.checked.length === task.data.value.requirements.length && !!(form.link.trim() || form.note.trim()))
</script>

<template>
  <Skeleton v-if="task.isPending.value" class="h-24 w-full" />
  <p v-else-if="task.isError.value" class="text-sm text-muted-foreground" role="alert">The task could not be loaded.</p>
  <div v-else-if="t" class="space-y-3" data-test="practical-task">
    <div class="flex flex-wrap items-center justify-between gap-2"><h4 class="font-medium">{{ t.title }}</h4>
      <Badge :tone="t!.status === 'done' ? 'success' : 'neutral'">{{ STATUS_LABEL[t.status] }}</Badge></div>
    <p class="text-sm text-muted-foreground">{{ t.brief }} About {{ t.hours }} hour{{ t.hours > 1 ? 's' : '' }}.</p>
    <fieldset class="space-y-1.5"><legend class="sr-only">Requirements</legend>
      <label v-for="(r, i) in t!.requirements" :key="r" class="flex items-start gap-2 text-sm"><input v-model="form.checked" type="checkbox" :value="i" class="mt-1" :disabled="t!.status === 'done'" />{{ r }}</label></fieldset>
    <label class="block text-xs font-medium">Link to your work (optional if you write a note)
      <Input v-model="form.link" type="url" maxlength="500" placeholder="https://github.com/you/project" class="mt-1" :disabled="t!.status === 'done'" /></label>
    <label class="block text-xs font-medium">Note
      <textarea v-model="form.note" maxlength="2000" rows="2" placeholder="What did you build, and what did you learn?" class="mt-1 w-full field p-2 text-sm font-normal" :disabled="t!.status === 'done'"></textarea></label>
    <div class="flex flex-wrap items-center gap-2">
      <Button v-if="t!.status === 'done'" size="sm" variant="outline" :loading="save.isPending.value" @click="save.mutate(false)">Reopen task</Button>
      <template v-else>
        <Button size="sm" :disabled="!ready" :loading="save.isPending.value" @click="save.mutate(true)"><CheckCircle2 /> Mark task as done</Button>
        <Button size="sm" variant="outline" :disabled="save.isPending.value" @click="save.mutate(false)">Save progress</Button>
      </template>
    </div>
    <p class="text-xs text-muted-foreground">To mark it done, tick every requirement and add a link or a note. The app does not check your work, and it does not change your score.</p>
  </div>
</template>
