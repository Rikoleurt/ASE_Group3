// A tablet's versions (workbench): the scholars', the model's and the copies you can open, and
// the ones ticked for comparing. Loaded again when the tablet or the reader changes.
import { ref, watch } from 'vue'
import { sessionUser } from '../state/session'

export function useTabletVersions(slug) {
  const VERSIONS = ref([])
  const COMPARE = ref([]) // version keys ticked for comparing, 2 to 6

  let versionsId = 0
  async function loadVersions() {
    const mine = ++versionsId
    VERSIONS.value = []
    COMPARE.value = []
    if (!slug.value) return
    const response = await fetch(`/api/tablets/${encodeURIComponent(slug.value)}/versions`).catch(
      () => null,
    )
    if (mine === versionsId && response?.ok) VERSIONS.value = (await response.json()).items
  }
  watch([slug, () => sessionUser.value?.id], loadVersions, { immediate: true })

  return { VERSIONS, COMPARE }
}
