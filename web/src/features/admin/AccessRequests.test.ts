import { describe, expect, it, vi } from 'vitest'
import AccessRequests from './AccessRequests.vue'
import { mountApp, settle } from '@/test-utils'
import { accessApi } from '@/services/admin'

describe('admin access requests', () => {
  it('shows who is waiting and approves them', async () => {
    const now = new Date().toISOString()
    vi.spyOn(accessApi, 'list').mockResolvedValueOnce({ items: [{ user_id: 'u9', name: 'Ravi K', email: 'ravi@e.com', account_created_at: now, requested_at: now }] }).mockResolvedValue({ items: [] })
    const decide = vi.spyOn(accessApi, 'decide').mockResolvedValue(null)
    const { wrapper } = await mountApp(AccessRequests); await settle()
    expect(wrapper.text()).toContain('Ravi K'); expect(wrapper.text()).toContain('ravi@e.com')
    await wrapper.get('button[aria-label="Approve Ravi K"]').trigger('click'); await settle()
    expect(decide).toHaveBeenCalledWith('u9', 'approve'); expect(wrapper.text()).not.toContain('Ravi K')
  })
})
