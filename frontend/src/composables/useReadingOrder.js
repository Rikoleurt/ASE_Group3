// Setting a copy's reading order by hand (workbench, story F): click the boxes in order, line
// by line. While ordering, a click on a box adds it to the current line instead of selecting it.
import { computed, ref } from 'vue'

export function useReadingOrder(set, selectedId) {
  const ORDERING = ref(null) // lines of box ids, clicked in order
  const ORDER_BADGES = computed(() =>
    Object.fromEntries(
      (ORDERING.value ?? []).flatMap((ids, line) =>
        ids.map((id, seq) => [id, `${line + 1}·${seq + 1}`]),
      ),
    ),
  )

  function startOrdering() {
    selectedId.value = null
    ORDERING.value = [[]]
  }

  function chooseBox(id) {
    if (!ORDERING.value) {
      selectedId.value = id
      return
    }
    if (id == null || ORDERING.value.some((ids) => ids.includes(id))) return
    const lines = ORDERING.value.map((ids) => [...ids])
    lines[lines.length - 1].push(id)
    ORDERING.value = lines
  }

  function newLine() {
    if (ORDERING.value.at(-1).length) ORDERING.value = [...ORDERING.value, []]
  }

  function finishOrdering(apply) {
    if (apply) set.setOrder(ORDERING.value.filter((ids) => ids.length))
    ORDERING.value = null
  }

  function useAutomaticOrder() {
    ORDERING.value = [[]]
    finishOrdering(true)
  }

  return {
    ORDERING,
    ORDER_BADGES,
    startOrdering,
    chooseBox,
    newLine,
    finishOrdering,
    useAutomaticOrder,
  }
}
