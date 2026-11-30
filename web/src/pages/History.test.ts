import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import HistoryPage from './HistoryPage.vue'
import { mountApp, flushPromises } from '@/test-utils'
import * as api from '@/services/api'
import { ApiError } from '@/services/http'
import { NAV } from '@/composables/useNav'
import { sectionStatus, sessionStatus, progressText, contentTypeLabel } from '@/features/history/historyUi'
import type { ContentSessionSummary } from '@/types/api'
import { createAppRouter } from '@/app/router'
import { createMemoryHistory } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'

const now = new Date().toISOString()
const item = (o: Partial<ContentSessionSummary> = {}): ContentSessionSummary => ({
  id: 's1', title: 'Machine Learning Fundamentals', description: 'Study guide for ML', topic: 'Machine Learning', content_type: 'study_guide', learning_level: 'Intermediate', language: 'en',
  status: 'active', total_sections: 9, completed_sections: 8, created_at: now, updated_at: now, last_accessed_at: null, archived_at: null, tags: ['ml'], ...o })
const page = (items: ContentSessionSummary[]) => ({ items, total: items.length, offset: 0, limit: 12 })

beforeEach(() => localStorage.setItem('learnai_token', 'test-token')) // the router guard only lets signed-in users reach these routes
afterEach(() => { vi.restoreAllMocks(); localStorage.clear() })

describe('navigation and helpers', () => {
  it('has a Content History entry between AI Tutor and Analytics', () => {
    const names = NAV.map((n) => n.label)
    expect(names).toEqual(['Dashboard', 'Skill Explorer', 'Roadmap', 'Assess & Learn', 'AI Tutor', 'Content History', 'Analytics'])
    expect(NAV.find((n) => n.name === 'history')?.icon).toBeTruthy()
  })
  it('labels statuses, progress and content types', () => {
    expect(progressText(8, 9)).toBe('8/9 sections completed'); expect(sessionStatus('failed').tone).toBe('danger'); expect(sectionStatus('NOT_STARTED').label).toBe('Not generated')
    expect(contentTypeLabel('technical_deep_dive')).toBe('Technical Deep Dive'); expect(contentTypeLabel('nope')).toBe('Other generated content')
  })
})

describe('History list', () => {
  it('shows each saved session with its progress, type, level and status — no generation calls', async () => {
    const list = vi.spyOn(api.historyApi, 'list').mockResolvedValue(page([item(), item({ id: 's2', title: 'REST API Design', learning_level: 'Advanced', content_type: 'technical_deep_dive', status: 'completed', completed_sections: 9 })]))
    const { wrapper } = await mountApp(HistoryPage)
    const t = wrapper.text()
    expect(t).toContain('My Learning History'); expect(t).toContain('Access and continue your previously generated learning content.')
    expect(t).toContain('Machine Learning Fundamentals'); expect(t).toContain('8/9 sections completed'); expect(t).toContain('Intermediate · Study Guide'); expect(t).toContain('In progress')
    expect(t).toContain('REST API Design'); expect(t).toContain('Advanced · Technical Deep Dive'); expect(t).toContain('9/9 sections completed'); expect(t).toContain('Completed')
    expect(list).toHaveBeenCalledWith(expect.objectContaining({ status: 'all', sort: 'updated', offset: 0, limit: 12 }), expect.anything())
  })
  it('debounces search and sends it to the server together with filters and sort', async () => {
    const list = vi.spyOn(api.historyApi, 'list').mockResolvedValue(page([item()]))
    const { wrapper } = await mountApp(HistoryPage)
    list.mockClear()
    const box = wrapper.get('input[type=search]')
    await box.setValue('m'); await box.setValue('ml'); await box.setValue('mach')
    await flushPromises(); expect(list).not.toHaveBeenCalled()                       // still typing
    await new Promise((r) => setTimeout(r, 350)); await flushPromises()
    expect(list).toHaveBeenCalledTimes(1); expect(list.mock.calls[0][0]).toMatchObject({ q: 'mach', offset: 0 })
    await wrapper.get('select[aria-label="Filter by status"]').setValue('failed'); await wrapper.get('select[aria-label="Sort by"]').setValue('alphabetical'); await flushPromises()
    expect(list.mock.lastCall![0]).toMatchObject({ q: 'mach', status: 'failed', sort: 'alphabetical' })
  })
  it('renders an empty state for a new learner, a no-match state for a search, and a retryable error state', async () => {
    vi.spyOn(api.historyApi, 'list').mockResolvedValue(page([]))
    let m = await mountApp(HistoryPage)
    expect(m.wrapper.text()).toContain('No saved content yet'); expect(m.wrapper.text()).toContain('Generate your first study guide')
    await m.wrapper.get('input[type=search]').setValue('zzz'); await new Promise((r) => setTimeout(r, 350)); await flushPromises()
    expect(m.wrapper.text()).toContain('Nothing matches')
    vi.restoreAllMocks(); vi.spyOn(api.historyApi, 'list').mockRejectedValue(new ApiError('The server had a problem.', 500))
    m = await mountApp(HistoryPage); await flushPromises()
    expect(m.wrapper.find('[role=alert]').text()).toContain('The server had a problem.'); expect(m.wrapper.text()).toContain('Try again')
  })
  it('paginates on the server', async () => {
    const list = vi.spyOn(api.historyApi, 'list').mockResolvedValue({ items: [item()], total: 30, offset: 0, limit: 12 })
    const { wrapper } = await mountApp(HistoryPage)
    expect(wrapper.text()).toContain('1–12 of 30')
    await wrapper.findAll('button').find((b) => b.text() === 'Next')!.trigger('click'); await flushPromises()
    expect(list.mock.lastCall![0]).toMatchObject({ offset: 12 })
  })
})

describe('old addresses', () => {
  async function go(path: string) { setActivePinia(createPinia()); const r = createAppRouter(createMemoryHistory()); await r.push(path); return r.currentRoute.value }
  it('saved content and Diagnostic Study links land on the merged screens, keeping what they carried', async () => {
    let r = await go('/history/s1?resume=1'); expect([r.name, r.params.id, r.query.resume]).toEqual(['study-learn', 's1', '1'])
    r = await go('/study'); expect(r.name).toBe('assessments')
    r = await go('/study?topic=Rust'); expect([r.name, r.query.topic]).toEqual(['assessments', 'Rust'])
    r = await go('/study?skill=sk-1&topic=RAG&career=ai-engineer&intent=learn'); expect(r.query).toMatchObject({ skill: 'sk-1', intent: 'learn', career: 'ai-engineer' })
    r = await go('/study?session=old1'); expect([r.name, r.params.id]).toEqual(['assessment-run', 'old1'])
    r = await go('/study/learn?topic=Rust&level=Beginner&score=3'); expect([r.name, r.query.topic]).toEqual(['assessments', 'Rust'])
    r = await go('/study/learn/s9?s=summary'); expect([r.name, r.params.id]).toEqual(['study-learn', 's9'])
  })
})
