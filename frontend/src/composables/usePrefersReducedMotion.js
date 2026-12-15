// Whether the reader asked for less motion, kept up to date while the page is open.
import { onBeforeUnmount, onMounted, ref } from 'vue'

export function usePrefersReducedMotion() {
  const reduceMotion = ref(false)
  let motionQuery = null
  const onMotionChange = (event) => {
    reduceMotion.value = event.matches
  }
  onMounted(() => {
    if (typeof window !== 'undefined' && window.matchMedia) {
      motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
      reduceMotion.value = motionQuery.matches
      motionQuery.addEventListener?.('change', onMotionChange)
    }
  })
  onBeforeUnmount(() => motionQuery?.removeEventListener?.('change', onMotionChange))
  return reduceMotion
}
