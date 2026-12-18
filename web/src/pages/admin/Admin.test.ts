import { describe, expect, it, vi } from 'vitest'
import AdminUserPage from './AdminUserPage.vue'
import AdminPerformancePage from './AdminPerformancePage.vue'
import AdminCoursesPage from './AdminCoursesPage.vue'
import AppShell from '@/layouts/AppShell.vue'
import { mountApp, settle } from '@/test-utils'
import * as api from '@/services/api'
import { adminApi, courseAdminApi, type AdminUserDetail } from '@/services/admin'
import { adminNav } from '@/composables/useNav'
import { createAppRouter } from '@/app/router'
import { createMemoryHistory } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '@/stores/auth'
import { TOKEN_KEY, USER_KEY } from '@/services/http'
import { formatValue } from '@/features/admin/comparison'

const me = (roles: string[]) => ({ id: 'a1', name: 'Admin', email: 'admin@e.com', status: 'active', roles })
function signIn() { localStorage.setItem(TOKEN_KEY, 't'); localStorage.setItem(USER_KEY, JSON.stringify({ id: 'a1', name: 'Admin', email: 'admin@e.com' })) }
const person: AdminUserDetail = { id: 'u2', name: 'Asha K', email: 'asha@e.com', status: 'active', roles: ['learner'], created_at: '2026-01-01T00:00:00Z', last_seen_at: null,
  goals: [], counts: { assessments_completed: 2, study_sessions: 1, tutor_conversations: 0 }, tokens: { study_content: { input: 1, output: 2 }, tutor: { input: 0, output: 0 } } }

describe('admin access in the browser', () => {
  async function visit(roles: string[], path: string) {
    signIn(); setActivePinia(createPinia())
    vi.spyOn(api.authApi, 'me').mockResolvedValue(me(roles))
    const router = createAppRouter(createMemoryHistory()); await router.push(path)
    return router.currentRoute.value.name
  }
  it('sends a learner away from every admin page', async () => {
    for (const p of ['/admin/users', '/admin/performance', '/admin/skills', '/admin/audit']) expect(await visit(['learner'], p)).toBe('dashboard')
  })
  it('lets a reviewer manage the catalogue and read performance and submissions, but not people', async () => {
    expect(await visit(['learner', 'reviewer'], '/admin/skills')).toBe('admin-skills')
    expect(await visit(['learner', 'reviewer'], '/admin/career-roles')).toBe('admin-roles')
    expect(await visit(['learner', 'reviewer'], '/admin/users')).toBe('dashboard')
    expect(await visit(['learner', 'reviewer'], '/admin/performance/u2')).toBe('admin-learner')
    expect(await visit(['learner', 'reviewer'], '/admin/submissions')).toBe('admin-submissions')
    expect(await visit(['learner', 'reviewer'], '/admin/audit')).toBe('dashboard')
  })
  it('lets an admin in, and stays closed when roles cannot be loaded', async () => {
    expect(await visit(['admin', 'learner'], '/admin/users')).toBe('admin-users')
    signIn(); setActivePinia(createPinia())
    vi.spyOn(api.authApi, 'me').mockRejectedValue(new Error('offline'))
    const router = createAppRouter(createMemoryHistory()); await router.push('/admin/users')
    expect(router.currentRoute.value.name).toBe('dashboard')
  })
  it('lists menu entries by role and forgets roles on sign-out', async () => {
    expect(adminNav(null)).toEqual([]); expect(adminNav(['learner'])).toEqual([])
    expect(adminNav(['reviewer']).map((n) => n.label)).toEqual(['Compare learners', 'Submitted projects', 'Manage skills', 'Career roles', 'Courses'])
    expect(adminNav(['admin']).length).toBe(7)
    signIn(); setActivePinia(createPinia()); vi.spyOn(api.authApi, 'me').mockResolvedValue(me(['admin']))
    const s = useAuthStore(); await s.loadRoles(); expect(s.isAdmin).toBe(true); s.logout(); expect(s.roles).toBeNull()
  })
  it('shows the administration menu only to staff', async () => {
    for (const [roles, shown] of [[['learner'], false], [['admin'], true]] as const) {
      signIn(); vi.spyOn(api.authApi, 'me').mockResolvedValue(me([...roles]))
      vi.spyOn(api.analyticsApi, 'summary').mockResolvedValue({ insights: [] } as never)
      const { wrapper } = await mountApp(AppShell)
      expect(wrapper.text().includes('Administration')).toBe(shown); wrapper.unmount()
    }
  })
})

describe('permanent deletion', () => {
  it('requires typing the email address', async () => {
    signIn(); vi.spyOn(api.authApi, 'me').mockResolvedValue(me(['admin']))
    vi.spyOn(adminApi, 'user').mockResolvedValue(person)
    const del = vi.spyOn(adminApi, 'deleteUser').mockResolvedValue(undefined)
    const { wrapper } = await mountApp(AdminUserPage, { route: '/admin/users/u2', attachTo: document.body })
    await settle()
    await wrapper.findAll('button').find((b) => b.text() === 'Delete user')!.trigger('click'); await settle()
    const input = document.querySelector<HTMLInputElement>('[data-testid=confirm-text]')!
    const submit = () => input.closest('form')!.dispatchEvent(new Event('submit', { cancelable: true }))
    input.value = 'someone@else.com'; input.dispatchEvent(new Event('input')); await settle(); submit(); await settle()
    expect(del).not.toHaveBeenCalled()
    input.value = 'ASHA@e.com'; input.dispatchEvent(new Event('input')); await settle(); submit(); await settle()
    expect(del).toHaveBeenCalledWith('u2', 'ASHA@e.com'); wrapper.unmount()
  })
})

describe('comparison', () => {
  const row = { user_id: 'u', name: 'n', email: 'e', status: 'active' as const, rank: 1, similar: false, why: null }
  it('formats figures by what they measure and never invents one', () => {
    expect(formatValue({ ...row, value: null }, { scope: 'role', tab: 'readiness' })).toBe('Not enough data')
    expect(formatValue({ ...row, value: 0.62 }, { scope: 'role', tab: 'readiness' })).toBe('62%')
    expect(formatValue({ ...row, value: 3.456 }, { scope: 'skill', tab: 'proficiency' })).toBe('3.5')
    expect(formatValue({ ...row, value: 0.8 }, { scope: 'skill', tab: 'improvement' })).toBe('+0.80')
    expect(formatValue({ ...row, value: 1 }, { scope: 'skill', tab: 'engagement' })).toBe('1 active day')
  })
  it('ranks the chosen role and compares the selected learners', async () => {
    signIn()
    vi.spyOn(api.careerApi, 'roles').mockResolvedValue([{ slug: 'ai-engineer', title: 'AI Engineer', requirements: [] }])
    vi.spyOn(api.skillsApi, 'list').mockResolvedValue({ items: [], total: 0, offset: 0, limit: 200 })
    const rank = vi.spyOn(adminApi, 'ranking').mockResolvedValue({ scope: 'role', title: 'AI Engineer', tab: 'readiness', days: 30, calculated_at: '2026-01-01T00:00:00Z', learners: 3,
      items: [{ ...row, user_id: 'u1', name: 'Asha', value: 0.7, confidence: 0.6 }, { ...row, user_id: 'u2', name: 'Bala', rank: 2, value: 0.4, confidence: 0.5 },
        { ...row, user_id: 'u3', name: 'Chen', rank: null, value: null, why: 'low confidence (20%)' }] })
    const compare = vi.spyOn(adminApi, 'compare').mockResolvedValue({ learners: [], skills: [], findings: ['Asha leads in 2 skills.'], days: 30 })
    const { wrapper } = await mountApp(AdminPerformancePage, { route: '/admin/performance' }); await settle()
    expect(rank).toHaveBeenCalledWith(expect.objectContaining({ scope: 'role', id: 'ai-engineer', tab: 'readiness', days: 30 }), expect.anything())
    expect(wrapper.find('[data-testid=ranking]').text()).toContain('low confidence (20%)')
    const button = () => wrapper.findAll('button').find((b) => b.text().startsWith('Compare selected'))!
    expect(button().attributes('disabled')).toBeDefined(); expect(compare).not.toHaveBeenCalled()
    await wrapper.find('input[aria-label="Select Asha"]').setValue(true); await wrapper.find('input[aria-label="Select Bala"]').setValue(true)
    await button().trigger('click'); await settle()
    expect(compare).toHaveBeenCalledWith(['u1', 'u2'], 30, 'ai-engineer', expect.anything())
    expect(wrapper.find('[data-testid=findings]').text()).toContain('Asha leads in 2 skills.')
  })
})

describe('course editing', () => {
  it('reorders and saves modules, keeping each module\'s key', async () => {
    const module = (key: string, title: string) => ({ key, title, topics: ['one', 'two'], concepts: [title], questions: 5 })
    vi.spyOn(courseAdminApi, 'list').mockResolvedValue({ items: [{ skill_slug: 'sap-hana', skill_name: 'SAP HANA', customised: false, has_default: true, modules: [module('a', 'Alpha'), module('b', 'Beta')] }] })
    vi.spyOn(courseAdminApi, 'concepts').mockResolvedValue({ items: [{ name: 'Alpha', questions: 5 }, { name: 'Beta', questions: 5 }] })
    vi.spyOn(adminApi, 'skills').mockResolvedValue({ items: [], total: 0, offset: 0, limit: 500 })
    const save = vi.spyOn(courseAdminApi, 'save').mockResolvedValue({} as never)
    const { wrapper } = await mountApp(AdminCoursesPage, { attachTo: document.body }); await settle()
    await wrapper.get('[aria-label="Edit SAP HANA"]').trigger('click'); await settle()
    const el = <T extends HTMLElement>(s: string) => document.querySelector(s) as T
    el('[aria-label="Move module 2 up"]').click(); await settle()
    el<HTMLFormElement>('[data-testid="course-form"]').dispatchEvent(new Event('submit')); await settle()
    expect(save).toHaveBeenCalledWith('sap-hana', [{ key: 'b', title: 'Beta', topics: ['one', 'two'], concepts: ['Beta'] }, { key: 'a', title: 'Alpha', topics: ['one', 'two'], concepts: ['Alpha'] }])
    wrapper.unmount()
  })
})
