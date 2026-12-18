<script setup lang="ts">
import { computed } from 'vue'
import Button from '@/components/ui/Button.vue'
import Input from '@/components/ui/Input.vue'
import Textarea from '@/components/ui/Textarea.vue'
import Badge from '@/components/ui/Badge.vue'
import { Send } from 'lucide-vue-next'
import type { PracticalTask } from '@/types/api'

/** The learner's write-up and the actions that save or submit it. Submitting is a claim by the learner: no one and nothing checks the work. */
const props = defineProps<{ task: PracticalTask; missing: string[]; linkError: string; saving: boolean; submitting: boolean; autosave: 'idle' | 'saving' | 'saved' | 'error' }>()
const emit = defineEmits<{ save: []; submit: []; reopen: [] }>()
const link = defineModel<string>('link', { required: true })
const note = defineModel<string>('note', { required: true })
const decisions = defineModel<string>('decisions', { required: true })
const challenges = defineModel<string>('challenges', { required: true })
const learnings = defineModel<string>('learnings', { required: true })
const submitted = computed(() => props.task.submission.status === 'submitted')
const req = (needs: string) => props.task.deliverables.some((d) => d.required && (d.needs === needs || (needs === 'links' && d.needs === 'repository') || d.needs === 'any'))
const saveText = computed(() => ({ idle: '', saving: 'Saving…', saved: 'All changes saved', error: 'Not saved. Check your connection, then use Save progress.' })[props.autosave])
</script>

<template>
  <div class="space-y-4">
    <div class="grid gap-3">
      <label class="block text-xs font-medium">Link to your work <span class="font-normal text-muted-foreground">{{ req('links') ? 'Required for the deliverables above' : 'Optional' }}</span>
        <Input v-model="link" type="url" maxlength="500" placeholder="https://github.com/you/project" class="mt-1" :disabled="submitted" :aria-invalid="!!linkError" aria-describedby="link-error" />
        <span v-if="linkError" id="link-error" class="mt-1 block font-normal text-destructive" role="alert">{{ linkError }}</span></label>
      <label class="block text-xs font-medium">Implementation notes <span class="font-normal text-muted-foreground">{{ req('notes') ? 'Required' : 'Optional' }}</span>
        <Textarea v-model="note" maxlength="2000" rows="3" placeholder="What did you build, and how?" class="mt-1" :disabled="submitted" /></label>
      <label class="block text-xs font-medium">Technical decisions <span class="font-normal text-muted-foreground">{{ req('decisions') ? 'Required' : 'Optional' }}</span>
        <Textarea v-model="decisions" maxlength="2000" rows="3" placeholder="What did you choose, and why?" class="mt-1" :disabled="submitted" /></label>
      <label class="block text-xs font-medium">Challenges <span class="font-normal text-muted-foreground">Optional</span>
        <Textarea v-model="challenges" maxlength="2000" rows="2" placeholder="What was hard, and how did you get past it?" class="mt-1" :disabled="submitted" /></label>
      <label class="block text-xs font-medium">Key learnings <span class="font-normal text-muted-foreground">Optional</span>
        <Textarea v-model="learnings" maxlength="2000" rows="2" placeholder="What would you do differently next time?" class="mt-1" :disabled="submitted" /></label>
      <p v-if="!task.capabilities.attachments" class="text-xs text-muted-foreground">File and screenshot uploads are not available yet. Put them in your repository or a shared file and add the link above.</p>
    </div>

    <div class="space-y-2 border-t pt-3" data-test="submission-status">
      <div class="flex flex-wrap items-center gap-2 text-sm"><span class="font-medium">Submission</span>
        <Badge :tone="submitted ? 'success' : 'neutral'">{{ submitted ? 'Submitted' : 'Not submitted' }}</Badge>
        <span v-if="submitted && task.submission.submitted_at" class="text-xs text-muted-foreground">{{ new Date(task.submission.submitted_at).toLocaleDateString() }}</span></div>
      <p class="text-xs text-muted-foreground">{{ submitted ? 'You marked this project as submitted.' : '' }} Reviewers can read submitted projects. There is no grading or feedback yet, and the app does not run or check your work. Submitting records your own claim and does not change your skill score.</p>
      <ul v-if="!submitted && missing.length" class="list-disc pl-5 text-xs text-muted-foreground" aria-label="Still needed to submit"><li v-for="x in missing" :key="x">{{ x }}</li></ul>
      <div class="flex flex-wrap items-center gap-2">
        <Button v-if="submitted" size="sm" variant="outline" :loading="submitting" @click="emit('reopen')">Withdraw submission to edit</Button>
        <template v-else>
          <Button size="sm" :disabled="!!missing.length || !!linkError || saving" :loading="submitting" @click="emit('submit')"><Send /> Submit project</Button>
          <Button size="sm" variant="outline" :disabled="saving || !!linkError" @click="emit('save')">Save progress</Button>
        </template>
        <span class="text-xs text-muted-foreground" role="status" aria-live="polite">{{ saveText }}</span>
      </div>
    </div>
  </div>
</template>
