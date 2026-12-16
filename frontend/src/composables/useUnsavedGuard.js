// Ask before leaving a page with unsaved changes: closing the tab, or going to another page
// (including another copy at the same route).
import { onBeforeUnmount, onMounted } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'

export function useUnsavedGuard(dirty) {
  function warnBeforeClosing(event) {
    if (!dirty.value) return
    event.preventDefault()
    event.returnValue = ''
  }

  const leave = () =>
    !dirty.value || window.confirm('You have unsaved changes. Leave without saving?')
  onBeforeRouteLeave(leave)
  onBeforeRouteUpdate(leave)
  onMounted(() => window.addEventListener('beforeunload', warnBeforeClosing))
  onBeforeUnmount(() => window.removeEventListener('beforeunload', warnBeforeClosing))
}
