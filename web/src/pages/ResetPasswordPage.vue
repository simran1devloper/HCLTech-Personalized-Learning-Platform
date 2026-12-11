<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useForm } from 'vee-validate'
import { toTypedSchema } from '@vee-validate/zod'
import { toast } from 'vue-sonner'
import Button from '@/components/ui/Button.vue'
import Input from '@/components/ui/Input.vue'
import FormField from '@/components/ui/FormField.vue'
import { resetSchema } from '@/schemas/auth'
import { authApi } from '@/services/api'
import { useAuthStore } from '@/stores/auth'

const route = useRoute(); const router = useRouter(); const auth = useAuthStore()
const token = computed(() => (typeof route.query.token === 'string' ? route.query.token : ''))
const { defineField, handleSubmit, errors, isSubmitting } = useForm({ validationSchema: toTypedSchema(resetSchema), initialValues: { password: '', confirm: '' } })
const [password, pwAttrs] = defineField('password'); const [confirm, confirmAttrs] = defineField('confirm')
const formError = ref('')
const submit = handleSubmit(async (v) => {
  formError.value = ''
  try {
    const { message } = await authApi.resetPassword({ token: token.value, password: v.password })
    auth.logout()                    // the server has just ended every session of this account
    toast.success(message)
    router.push({ name: 'login' })
  } catch (e) { formError.value = (e as Error).message }
})
</script>

<template>
  <div class="space-y-6">
    <div><h1 class="text-2xl font-semibold">Set a new password</h1><p class="mt-1 text-sm text-muted-foreground">You'll be signed out on all devices.</p></div>
    <p v-if="!token" role="alert" class="rounded-md bg-destructive/10 p-2.5 text-sm text-destructive">This link is incomplete. Request a new one.</p>
    <form v-else class="space-y-4" novalidate @submit.prevent="submit">
      <FormField v-slot="{ id, describedBy, invalid }" label="New password" :error="errors.password">
        <Input :id="id" v-model="password" v-bind="pwAttrs" type="password" autocomplete="new-password" :aria-invalid="invalid" :aria-describedby="describedBy" />
      </FormField>
      <FormField v-slot="{ id, describedBy, invalid }" label="Confirm password" :error="errors.confirm">
        <Input :id="id" v-model="confirm" v-bind="confirmAttrs" type="password" autocomplete="new-password" :aria-invalid="invalid" :aria-describedby="describedBy" />
      </FormField>
      <p v-if="formError" role="alert" class="rounded-md bg-destructive/10 p-2.5 text-sm text-destructive">{{ formError }}</p>
      <Button type="submit" class="w-full" :loading="isSubmitting">Update password</Button>
    </form>
    <p class="text-sm text-muted-foreground"><RouterLink class="text-primary underline" :to="{ name: 'forgot-password' }">Request a new link</RouterLink></p>
  </div>
</template>
