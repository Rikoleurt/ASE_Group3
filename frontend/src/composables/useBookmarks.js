// Bookmarked tablets, kept on the server for the logged-in reader (workbench, story K).
import { ref, watch } from 'vue'
import { sessionFetch, sessionUser } from '../state/session'

export function useBookmarks() {
  const BOOKMARKS = ref([])
  const BOOKMARKING = ref(false)

  async function loadBookmarks() {
    BOOKMARKS.value = []
    if (!sessionUser.value) return
    const response = await fetch('/api/bookmarks').catch(() => null)
    if (response?.ok) BOOKMARKS.value = (await response.json()).tablets
  }
  watch(() => sessionUser.value?.id, loadBookmarks, { immediate: true })

  async function toggleBookmark(slug) {
    BOOKMARKING.value = true
    try {
      const marked = BOOKMARKS.value.includes(slug)
      const response = await sessionFetch(`/api/bookmarks/${encodeURIComponent(slug)}`, {
        method: marked ? 'DELETE' : 'PUT',
      })
      if (response.ok) BOOKMARKS.value = (await response.json()).tablets
    } finally {
      BOOKMARKING.value = false
    }
  }

  return { BOOKMARKS, BOOKMARKING, toggleBookmark }
}
