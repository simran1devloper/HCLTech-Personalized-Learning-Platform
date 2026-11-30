import type { Router } from 'vue-router'
import { toast } from 'vue-sonner'

// A redeploy renames the page files. A tab opened before it asks for files that no longer exist, and the router drops the navigation without a word.
const MISSING_PAGE = /dynamically imported module|importing a module script failed|unable to preload css/i
const KEY = 'learnai-reloaded-at'
const RETRY_AFTER_MS = 30_000

/** Opens the wanted page with a full load, which fetches the current build. At most once per 30s, so a lasting failure shows a message instead of a reload loop. */
export function reloadOnStaleBuild(router: Router, load: (url: string) => void = (url) => window.location.assign(url)) {
  router.onError((error, to) => {
    if (!MISSING_PAGE.test(String((error as Error)?.message))) return
    if (Date.now() - Number(sessionStorage.getItem(KEY)) < RETRY_AFTER_MS) {
      toast.error('This page could not be loaded. Check your connection and refresh the browser.')
      return
    }
    sessionStorage.setItem(KEY, String(Date.now()))
    load(router.resolve(to.fullPath).href)
  })
}
