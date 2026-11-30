import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import { reloadOnStaleBuild } from './staleBuild'

function setup(message: string) {
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/', component: { render: () => null } },
    { path: '/quiz/:id', component: () => Promise.reject(new TypeError(message)) },
  ] })
  const load = vi.fn()
  reloadOnStaleBuild(router, load)
  return { router, load }
}

describe('reloadOnStaleBuild', () => {
  beforeEach(() => { sessionStorage.clear(); vi.restoreAllMocks() })

  it('loads the wanted page in full when its file is gone', async () => {
    const { router, load } = setup('Failed to fetch dynamically imported module: /assets/AssessmentRunPage-old.js')
    await expect(router.push('/quiz/42')).rejects.toThrow()
    expect(load).toHaveBeenCalledWith('/quiz/42')
  })

  it('shows a message instead of reloading again and again', async () => {
    const error = vi.spyOn(toast, 'error')
    const { router, load } = setup('error loading dynamically imported module')
    await expect(router.push('/quiz/1')).rejects.toThrow()
    await expect(router.push('/quiz/1')).rejects.toThrow()
    expect(load).toHaveBeenCalledTimes(1)
    expect(error).toHaveBeenCalledOnce()
  })

  it('leaves other navigation errors alone', async () => {
    const { router, load } = setup('boom')
    await expect(router.push('/quiz/1')).rejects.toThrow('boom')
    expect(load).not.toHaveBeenCalled()
  })
})
