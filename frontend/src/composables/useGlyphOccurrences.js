// The corpus occurrences of a selected sign, for the glyph pane: a tab for each of the reader's
// top three guesses, each sign's Unicode character, and the occurrences a page at a time.
// `selection()` returns { sign, candidates?: [{ sign, label, probability }], crop?: PNG data
// URL, reference?: { tablet, position } }.
import { computed, ref } from 'vue'
import { detailOr, failureMessage } from '../api'
import { sessionFetch, sessionUser } from '../state/session'

const PAGE = 30

export const occurrenceKey = (item) => `${item.tablet}#${item.position}`

export async function readError(response) {
  const data = await response.json().catch(() => null)
  return detailOr(data, `Request failed (${response.status}).`)
}

function dataUrlToBlob(url) {
  const unusable = new Error('The selected glyph image cannot be used for the comparison.')
  if (typeof url !== 'string' || !url.startsWith('data:')) throw unusable
  const [head, data] = url.split(',')
  try {
    const bytes = Uint8Array.from(atob(data), (char) => char.charCodeAt(0))
    return new Blob([bytes], { type: /^data:([^;]+)/.exec(head)?.[1] ?? 'image/png' })
  } catch {
    throw unusable
  }
}

export function useGlyphOccurrences(selection) {
  const tabs = computed(() => {
    const sel = selection()
    if (!sel?.sign) return []
    const seen = new Set()
    const list = []
    const given = sel.candidates ?? []
    // The sign the reader chose always comes first, with its own probability when it has one.
    const chosen = given.find((candidate) => candidate.sign === sel.sign) ?? { sign: sel.sign }
    for (const candidate of [chosen, ...given]) {
      if (!candidate.sign || seen.has(candidate.sign) || list.length === 3) continue
      seen.add(candidate.sign)
      // The reader's label is often already "AB45 (de)"; only add the sign ID when it is missing.
      const name = candidate.label && candidate.label !== candidate.sign ? candidate.label : ''
      const label = !name
        ? candidate.sign
        : name.startsWith(candidate.sign)
          ? name
          : `${candidate.sign} (${name})`
      list.push({ sign: candidate.sign, label, probability: candidate.probability })
    }
    return list
  })

  const active = ref('')
  // Sign ID -> its Unicode Linear A character (null where Unicode has none). Sign IDs only:
  // nothing that names a tablet gets a character. A failed lookup just leaves them off.
  const characters = ref({})
  const activeTab = computed(() => tabs.value.find((tab) => tab.sign === active.value) ?? null)
  const activeCharacter = computed(() => characters.value[active.value] ?? null)
  const charactersKnown = computed(() => active.value in characters.value)

  async function loadCharacters(asked) {
    characters.value = {}
    const signs = tabs.value.map((tab) => tab.sign)
    if (!signs.length) return
    try {
      const response = await fetch(`/api/glyphs/characters?signs=${signs.join(',')}`)
      if (!response.ok) return
      const data = await response.json()
      if (selection() === asked) characters.value = data
    } catch {
      // The characters are decoration: no banner.
    }
  }

  const items = ref([])
  const total = ref(0)
  const rankedBy = ref('none')
  const credit = ref(null)
  const loading = ref(false)
  const loadError = ref('')
  const missing = ref(false)
  const ticked = ref(new Set())
  let generation = 0

  const tickedItems = computed(() =>
    items.value.filter((item) => ticked.value.has(occurrenceKey(item))),
  )

  async function loadOccurrences(offset = 0) {
    const sign = active.value
    if (!sign) return
    const mine = ++generation
    loading.value = true
    loadError.value = ''
    if (offset === 0) {
      items.value = []
      total.value = 0
      missing.value = false
    }
    try {
      const sel = selection()
      let response
      // Comparing with a crop costs server inference, so it needs a login; anyone else gets
      // the reference glyph's order, or corpus order.
      if (sel.crop && sessionUser.value) {
        // The crop is embedded on the server; it is not stored.
        const form = new FormData()
        form.append('file', dataUrlToBlob(sel.crop), 'crop.png')
        form.append('limit', String(PAGE))
        form.append('offset', String(offset))
        try {
          response = await sessionFetch(`/api/glyphs/${sign}/occurrences/search`, {
            method: 'POST',
            body: form,
          })
        } catch (failure) {
          if (failure.status !== 401) throw failure // an expired session: sessionFetch refreshes it before a write
        }
      }
      if (!response || response.status === 401 || response.status === 403) {
        // Logged out (or the session lapsed): fall back to the reference or corpus order.
        const query = new URLSearchParams({ limit: String(PAGE), offset: String(offset) })
        if (sel.reference) {
          query.set('ref_tablet', sel.reference.tablet)
          query.set('ref_position', String(sel.reference.position))
        }
        response = await fetch(`/api/glyphs/${sign}/occurrences?${query}`)
      }
      if (mine !== generation) return
      if (response.status === 404) {
        missing.value = true
        return
      }
      if (!response.ok) throw new Error(await readError(response))
      const page = await response.json()
      if (mine !== generation) return
      items.value = offset === 0 ? page.items : [...items.value, ...page.items]
      total.value = page.total
      rankedBy.value = page.ranked_by
      credit.value = page.credit
      const next = new Set(offset === 0 ? [] : ticked.value)
      for (const item of page.items) next.add(occurrenceKey(item)) // every occurrence starts ticked
      ticked.value = next
    } catch (failure) {
      if (mine !== generation) return
      loadError.value = failureMessage(
        failure,
        'Unable to reach the server. Check your connection and try again.',
      )
    } finally {
      if (mine === generation) loading.value = false
    }
  }

  function toggle(item) {
    const next = new Set(ticked.value)
    if (!next.delete(occurrenceKey(item))) next.add(occurrenceKey(item))
    ticked.value = next
  }

  const selectAll = () => (ticked.value = new Set(items.value.map(occurrenceKey)))
  const selectNone = () => (ticked.value = new Set())

  // A new selection: answers still on their way belong to the previous one.
  function reset() {
    generation++
    active.value = ''
    items.value = []
    loading.value = false
    loadError.value = ''
    missing.value = false
    characters.value = {}
  }

  return {
    tabs,
    active,
    characters,
    activeTab,
    activeCharacter,
    charactersKnown,
    loadCharacters,
    items,
    total,
    rankedBy,
    credit,
    loading,
    loadError,
    missing,
    ticked,
    tickedItems,
    loadOccurrences,
    toggle,
    selectAll,
    selectNone,
    reset,
  }
}
