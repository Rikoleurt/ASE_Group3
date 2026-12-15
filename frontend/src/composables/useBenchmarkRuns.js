// The benchmark runs (benchmark/history, served by /benchmarks): the list of model versions,
// the one on show, and playing every version from worst to best, one every STEP_MS.
import { computed, onBeforeUnmount, ref } from 'vue'
import { bestVersion, worstToBest } from '../components/benchmarks/benchmarkData'

const STEP_MS = 1500

async function getJson(url, what) {
  let response
  try {
    response = await fetch(url)
  } catch {
    throw new Error(`The ${what} could not be loaded. Is the server running?`)
  }
  if (!response.ok) {
    let detail = ''
    try {
      detail = (await response.json()).detail ?? ''
    } catch {
      /* no body */
    }
    throw new Error(detail || `The ${what} could not be loaded (error ${response.status}).`)
  }
  return response.json()
}

export function useBenchmarkRuns() {
  const versions = ref([])
  const selected = ref('')
  const data = ref(null)
  const loading = ref(true)
  const error = ref('')
  const detailError = ref('')
  const cache = new Map()
  let loadToken = 0

  // Playback: 'idle' | 'playing' | 'paused'
  const mode = ref('idle')
  const order = ref([])
  const step = ref(-1)
  const finished = ref(false)
  let timer = null
  let restore = ''
  let playToken = 0
  const skipped = ref([])

  async function fetchVersion(name) {
    if (!cache.has(name))
      cache.set(
        name,
        await getJson(`/api/benchmarks/${encodeURIComponent(name)}`, `results for ${name}`),
      )
    return cache.get(name)
  }

  async function select(name) {
    selected.value = name
    const token = ++loadToken
    detailError.value = ''
    try {
      const doc = await fetchVersion(name)
      if (token === loadToken) data.value = doc
    } catch (failure) {
      if (token === loadToken) detailError.value = failure.message
    }
  }

  async function loadIndex() {
    loading.value = true
    error.value = ''
    try {
      const index = await getJson('/api/benchmarks', 'benchmark list')
      versions.value = index.versions ?? []
      const best = bestVersion(versions.value)
      if (best) await select(best.version)
    } catch (failure) {
      error.value = failure.message
    } finally {
      loading.value = false
    }
  }

  function clearTimer() {
    if (timer !== null) clearTimeout(timer)
    timer = null
  }

  function onPick(name) {
    if (mode.value !== 'idle') {
      playToken++
      halt()
    }
    finished.value = false
    step.value = -1
    select(name)
  }

  function halt() {
    clearTimer()
    mode.value = 'idle'
  }

  function schedule() {
    clearTimer()
    timer = setTimeout(advance, STEP_MS)
  }

  function show(index) {
    step.value = index
    const name = order.value[index].version
    selected.value = name
    const doc = cache.get(name)
    if (doc) {
      data.value = doc
      detailError.value = ''
    }
  }

  function advance() {
    if (mode.value !== 'playing') return
    if (step.value + 1 >= order.value.length) {
      halt()
      finished.value = true
      return
    }
    show(step.value + 1)
    schedule()
  }

  async function play() {
    if (mode.value !== 'idle' || !versions.value.length) return
    const token = ++playToken
    const wanted = worstToBest(versions.value)
    restore = selected.value
    finished.value = false
    detailError.value = ''
    skipped.value = []
    order.value = wanted
    mode.value = 'playing'
    step.value = -1
    const results = await Promise.allSettled(wanted.map((entry) => fetchVersion(entry.version)))
    if (token !== playToken || mode.value !== 'playing') return
    skipped.value = wanted
      .filter((_, i) => results[i].status === 'rejected')
      .map((entry) => entry.version)
    order.value = wanted.filter((_, i) => results[i].status === 'fulfilled')
    if (!order.value.length) {
      mode.value = 'idle'
      detailError.value = 'None of the versions could be loaded for playback.'
      return
    }
    loadToken++
    show(0)
    schedule()
  }

  function togglePause() {
    if (mode.value === 'playing') {
      clearTimer()
      mode.value = 'paused'
    } else if (mode.value === 'paused') {
      mode.value = 'playing'
      schedule()
    }
  }

  function stop() {
    playToken++
    halt()
    finished.value = false
    step.value = -1
    if (restore) select(restore)
  }

  onBeforeUnmount(() => {
    playToken++
    clearTimer()
  })

  const current = computed(() =>
    data.value && data.value.version === selected.value ? data.value : null,
  )
  const playing = computed(() => mode.value !== 'idle')
  const showProgress = computed(() => playing.value || finished.value)
  const progressEntry = computed(() => (step.value >= 0 ? order.value[step.value] : null))

  return {
    versions,
    selected,
    data,
    current,
    loading,
    error,
    detailError,
    loadIndex,
    onPick,
    mode,
    order,
    step,
    finished,
    skipped,
    play,
    togglePause,
    stop,
    playing,
    showProgress,
    progressEntry,
  }
}
