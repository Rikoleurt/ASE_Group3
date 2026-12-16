// Comments on a sign, for the glyph pane: each comment is saved against the occurrences that
// were ticked when it was written. Anyone can read them; writing one needs a login.
import { computed, ref } from 'vue'
import { failureMessage } from '../api'
import { sessionFetch } from '../state/session'
import { readError } from './useGlyphOccurrences'

export const MAX_COMMENT = 2000

export function useGlyphComments(active, tickedItems) {
  const body = ref('')
  const posting = ref(false)
  const postError = ref('')
  const notice = ref('')
  const comments = ref([])
  const commentsError = ref('')
  const commentsMore = ref(null)
  let commentsGeneration = 0

  const trimmed = computed(() => body.value.trim())
  const canSubmit = computed(
    () =>
      tickedItems.value.length > 0 &&
      trimmed.value.length > 0 &&
      trimmed.value.length <= MAX_COMMENT &&
      !posting.value,
  )

  async function loadComments(before = null) {
    const sign = active.value
    if (!sign) return
    const mine = ++commentsGeneration
    commentsError.value = ''
    try {
      const response = await fetch(
        `/api/glyphs/${sign}/annotations${before ? `?before=${before}` : ''}`,
        { cache: 'no-store' },
      )
      if (!response.ok) throw new Error(await readError(response))
      const page = await response.json()
      if (mine !== commentsGeneration) return
      comments.value = before ? [...comments.value, ...page.items] : page.items
      commentsMore.value = page.next_before
    } catch (failure) {
      if (mine !== commentsGeneration) return
      commentsError.value = failureMessage(failure, 'Comments could not be loaded.')
    }
  }

  async function submit() {
    if (!canSubmit.value) return
    posting.value = true
    postError.value = notice.value = ''
    const count = tickedItems.value.length
    const sign = active.value
    try {
      const response = await sessionFetch(`/api/glyphs/${sign}/annotations`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          body: trimmed.value,
          targets: tickedItems.value.map((item) => ({
            tablet: item.tablet,
            position: item.position,
          })),
        }),
      })
      if (response.status === 401) {
        postError.value = 'Please log in to comment.'
        return
      }
      if (!response.ok) throw new Error(await readError(response))
      const saved = await response.json()
      body.value = ''
      // Only show it where it belongs: the tabs are locked while posting, but never trust that.
      if (sign === active.value) comments.value = [saved, ...comments.value]
      notice.value = `Saved on ${count} occurrence${count === 1 ? '' : 's'}.`
    } catch (failure) {
      postError.value =
        failure.status === 401
          ? 'Please log in to comment.'
          : failureMessage(failure, 'Unable to reach the server. Your comment was not saved.')
    } finally {
      posting.value = false
    }
  }

  async function remove(comment) {
    postError.value = notice.value = ''
    try {
      const response = await sessionFetch(`/api/glyphs/annotations/${comment.id}`, {
        method: 'DELETE',
      })
      if (!response.ok && response.status !== 404) throw new Error(await readError(response))
      comments.value = comments.value.filter((other) => other.id !== comment.id)
    } catch (failure) {
      postError.value = failureMessage(
        failure,
        'Unable to reach the server. The comment was not deleted.',
      )
    }
  }

  // Another sign's comments: the list starts again, and the last message goes.
  function clear() {
    notice.value = postError.value = ''
    comments.value = []
    commentsMore.value = null
  }

  // A new selection: answers still on their way belong to the previous one.
  function reset() {
    commentsGeneration++
    clear()
    commentsError.value = ''
  }

  return {
    body,
    posting,
    postError,
    notice,
    comments,
    commentsError,
    commentsMore,
    trimmed,
    canSubmit,
    loadComments,
    submit,
    remove,
    clear,
    reset,
  }
}
