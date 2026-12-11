<script setup lang="ts">
import { ref } from 'vue'
import { useForm } from 'vee-validate'
import { toTypedSchema } from '@vee-validate/zod'
import Button from '@/components/ui/Button.vue'
import Input from '@/components/ui/Input.vue'
import FormField from '@/components/ui/FormField.vue'
import { forgotSchema } from '@/schemas/auth'
import { authApi } from '@/services/api'

const { defineField, handleSubmit, errors, isSubmitting } = useForm({ validationSchema: toTypedSchema(forgotSchema), initialValues: { email: '' } })
const [email, emailAttrs] = defineField('email')
const sent = ref(''); const formError = ref('')
const submit = handleSubmit(async (v) => {
  formError.value = ''
  try { sent.value = (await authApi.forgotPassword(v)).message } catch (e) { formError.value = (e as Error).message }
})
</script>

<template>
  <div class="space-y-6">
    <div><h1 class="text-2xl font-semibold">Forgot password</h1><p class="mt-1 text-sm text-muted-foreground">We'll email you a link to set a new one.</p></div>
    <div v-if="sent" role="status" class="space-y-1 rounded-md bg-accent p-3 text-sm text-accent-foreground">
      <p>{{ sent }}</p><p class="text-xs">The link works for 30 minutes. Check your spam folder too.</p>
    </div>
    <form v-else class="space-y-4" novalidate @submit.prevent="submit">
      <FormField v-slot="{ id, describedBy, invalid }" label="Email" :error="errors.email">
        <Input :id="id" v-model="email" v-bind="emailAttrs" type="email" autocomplete="email" :aria-invalid="invalid" :aria-describedby="describedBy" />
      </FormField>
      <p v-if="formError" role="alert" class="rounded-md bg-destructive/10 p-2.5 text-sm text-destructive">{{ formError }}</p>
      <Button type="submit" class="w-full" :loading="isSubmitting">Send reset link</Button>
    </form>
    <p class="text-sm text-muted-foreground"><RouterLink class="text-primary underline" :to="{ name: 'login' }">Back to sign in</RouterLink></p>
  </div>
</template>
