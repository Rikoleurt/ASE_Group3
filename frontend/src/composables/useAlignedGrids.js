// Benchmarks: side by side, the tablet grid starts at the same height as the sign grid. Measure
// where each would start and pad the higher one (usually the tablet grid, below the bar charts).
// The grids row keeps the tallest height it has had (versions differ in sign count), so the page
// below it does not jump while switching or playing; a window resize starts over.
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

export function useAlignedGrids(current) {
  const gridsRow = ref(null)
  const tabletPad = ref(0)
  const glyphPad = ref(0)
  const rowMin = ref(0)
  const tabletMin = ref(0) // likewise for the tablet grid, so the charts under it stay put
  let resizer = null

  function onWindowResize() {
    rowMin.value = 0
    tabletMin.value = 0
  }

  function alignGrids() {
    const row = gridsRow.value
    if (row) rowMin.value = Math.max(rowMin.value, Math.round(row.getBoundingClientRect().height))
    const block = row?.querySelector('[data-testid="tablet-block"]')
    if (block)
      tabletMin.value = Math.max(tabletMin.value, Math.round(block.getBoundingClientRect().height))
    const glyphs = row?.querySelector('[data-testid="glyph-grid"]')
    const tablets = row?.querySelector('[data-testid="tablet-grid"]')
    // Hidden while a sign's pane is open: keep the last alignment, so the sign grid does not move.
    if (!glyphs || !tablets || !tablets.getClientRects().length) return
    const sideBySide =
      glyphs.getBoundingClientRect().left < tablets.getBoundingClientRect().left - 1
    // Where each grid would start unpadded; pad the higher one down to the other.
    const diff =
      glyphs.getBoundingClientRect().top -
      glyphPad.value -
      (tablets.getBoundingClientRect().top - tabletPad.value)
    tabletPad.value = sideBySide ? Math.max(0, Math.round(diff)) : 0
    glyphPad.value = sideBySide ? Math.max(0, Math.round(-diff)) : 0
  }

  // The row appears once a version has loaded; observe it from then on, and re-align on every version.
  watch(gridsRow, (el, old) => {
    if (old) resizer?.unobserve(old)
    if (el) resizer?.observe(el)
  })
  watch(
    () => current.value,
    () => nextTick(alignGrids),
  )

  onMounted(() => {
    if (typeof ResizeObserver !== 'undefined') resizer = new ResizeObserver(() => alignGrids())
    window.addEventListener?.('resize', onWindowResize)
  })
  onBeforeUnmount(() => {
    resizer?.disconnect()
    window.removeEventListener?.('resize', onWindowResize)
  })

  return { gridsRow, tabletPad, glyphPad, rowMin, tabletMin }
}
