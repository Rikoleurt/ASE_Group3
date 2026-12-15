// The copy editor's keyboard shortcuts (workbench, story K); ? lists them. They wait while a
// drag, a save or an undo is on its way (#98), and never fire while typing in a text field.
import { onBeforeUnmount, onMounted } from 'vue'
import { marksOf } from './useBoxSet'

export function useEditorShortcuts({
  set,
  help,
  zoomer,
  editor,
  mode,
  ordered,
  selectedId,
  selected,
  canEdit,
  locked,
  pick,
  save,
}) {
  // Returns whether the key was one of the plain shortcuts.
  function shortcut(event) {
    const key = event.key
    if (key === '?') {
      help.value = !help.value
      return true
    }
    if (key === 'Escape' && help.value) {
      help.value = false
      return true
    }
    const zoom = { '+': 'zoomIn', '=': 'zoomIn', '-': 'zoomOut', 0: 'fit' }[key]
    if (zoom) {
      zoomer.value?.[zoom]()
      return true
    }
    const lower = key.toLowerCase()
    if (lower === 'n' || lower === 'p') {
      const order = ordered.value
      if (!order.length) return true
      const at = order.findIndex((box) => box.id === selectedId.value)
      const step = lower === 'n' ? 1 : -1
      selectedId.value =
        order[
          at < 0 ? (step > 0 ? 0 : order.length - 1) : (at + step + order.length) % order.length
        ].id
      return true
    }
    if (!canEdit.value) return false
    if (lower === 'v' || lower === 'd') {
      mode.value = lower === 'v' ? 'select' : 'draw'
      return true
    }
    if (/^[1-5]$/.test(key) && selected.value?.candidates?.[Number(key) - 1]) {
      pick(selected.value.candidates[Number(key) - 1].sign)
      return true
    }
    return false
  }

  function onKey(event) {
    // Typing in a text field is not a shortcut; a focused checkbox, radio or slider does not count.
    const target = event.target
    const typing =
      ['TEXTAREA', 'SELECT'].includes(target?.tagName) ||
      target?.isContentEditable ||
      (target?.tagName === 'INPUT' &&
        !['checkbox', 'radio', 'range', 'button'].includes(target.type))
    // Shortcuts wait for a drag, a save or an undo to finish (#98).
    if (typing || locked.value || editor.value?.busy()) return
    const plain = !event.ctrlKey && !event.metaKey && !event.altKey
    if (plain && shortcut(event)) {
      event.preventDefault()
      return
    }
    if (plain && canEdit.value && selected.value && ['u', 'w'].includes(event.key.toLowerCase())) {
      // U: uncertain reading on or off; W: a word ends after this sign (workbench, story F).
      event.preventDefault()
      const marks = marksOf(selected.value)
      set.setMarks(
        selected.value.id,
        event.key.toLowerCase() === 'u'
          ? { certainty: marks.certainty === 'uncertain' ? 'certain' : 'uncertain' }
          : { word_end: !marks.word_end },
      )
      return
    }
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'z') {
      event.preventDefault()
      set.undo()
    } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
      event.preventDefault()
      save()
    }
  }

  onMounted(() => window.addEventListener('keydown', onKey))
  onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
}
