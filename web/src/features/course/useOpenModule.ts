import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import { courseApi } from '@/services/api'

/** Opens a module's study session and writes whatever is still missing in it. */
export function useOpenModule() {
  const router = useRouter()
  const opening = ref('')
  async function open(slug: string, key: string) {
    if (opening.value) return
    opening.value = key
    try {
      const s = await courseApi.open(slug, key)
      await router.push({ name: 'study-learn', params: { id: s.id }, query: { resume: '1' } })
    } catch (e) {
      toast.error((e as Error).message)
    } finally {
      opening.value = ''
    }
  }
  return { opening, open }
}
