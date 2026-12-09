<script setup>
import { computed, onMounted, ref } from 'vue'
import TabletOverlay from '../components/analysis/TabletOverlay.vue'
import TabletReading from '../components/analysis/TabletReading.vue'
import GlyphOccurrencesPane from '../components/glyphs/GlyphOccurrencesPane.vue'

// HT 13 in one place: the reader's boxes on the drawing, next to the published reading.
const slug = 'HT-13'

const tablet = ref({ imageUrl: '/api/tablet-demo/ht13?annotated=false' })
const predictions = ref([])
const activeId = ref(null)
const pickedFraction = ref(null)
const loading = ref(false)
const error = ref('')
const imageLoaded = ref(false)

// The other-tablets pane follows the last choice: a detected box (the sign the reader chose)
// or a fraction sign of the reading (its transcribed sign, ordered by its own drawing).
const selection = computed(() => {
  const fraction = pickedFraction.value
  if (fraction?.transcribed?.sign) {
    const guesses = (fraction.guesses ?? []).filter((guess) => guess.sign).map((guess) => ({ sign: guess.sign, label: guess.label }))
    return {
      sign: fraction.transcribed.sign,
      candidates: [{ sign: fraction.transcribed.sign, label: fraction.transcribed.label }, ...guesses],
      reference: { tablet: slug, position: fraction.position },
    }
  }
  const symbol = predictions.value.find((item) => item.id === activeId.value)
  const sign = symbol?.candidates?.[0]?.sign
  return sign ? { sign, candidates: symbol.candidates, crop: symbol.imageUrl || null } : null
})

function select(symbol) {
  activeId.value = symbol.id
  pickedFraction.value = null
}

function pickFraction(sign) {
  pickedFraction.value = sign
  activeId.value = null
}

// The predictions as the Analysis page's overlay draws them: one box per sign, coloured by
// role, with the hover card (glyph, reading, confidence, runner-up readings).
const characters = ref({})
const ROLE_ORDER = ['fraction', 'syllabogram', 'logogram']
const overlaySigns = computed(() => predictions.value.map((symbol) => {
  const top = symbol.candidates?.[0] ?? null
  const roles = top?.roles ?? []
  const reading = /\(([^)]+)\)$/.exec(top?.label ?? '')?.[1] ?? null
  return {
    id: symbol.id,
    box: symbol.box,
    sign: top?.sign ?? null,
    label: symbol.label,
    reading,
    role: ROLE_ORDER.find((role) => roles.includes(role)) ?? roles[0] ?? 'other',
    glyph: top ? characters.value[top.sign] ?? null : null,
    confidence: symbol.confidence,
    candidates: symbol.candidates ?? [],
  }
}))

async function loadCharacters() {
  const signs = [...new Set(predictions.value.map((symbol) => symbol.candidates?.[0]?.sign).filter(Boolean))]
  if (!signs.length) return
  try {
    const response = await fetch(`/api/glyphs/characters?signs=${signs.join(',')}`)
    if (response.ok) characters.value = await response.json()
  } catch {
    // The glyphs are decoration: the boxes and readings stand without them.
  }
}

async function loadPredictions() {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    const response = await fetch('/api/tablet-demo/ht13/predictions')
    if (!response.ok) {
      error.value = 'Predictions could not be loaded. Please try again.'
      return
    }
    const data = await response.json()
    predictions.value = data.predictions.map((symbol) => ({
      ...symbol, confidence: Number(symbol.confidence.toFixed(1)),
    }))
    loadCharacters()
  } catch {
    error.value = 'Unable to reach the server. Check your connection and try again.'
  } finally {
    loading.value = false
  }
}

onMounted(loadPredictions)
</script>

<template>
  <main class="flex flex-col gap-6 p-6 md:flex-row md:items-start">
    <section class="md:sticky md:top-6 md:max-h-[calc(100vh-3rem)] md:w-1/3 md:overflow-y-auto" aria-label="Detected signs">
      <TabletOverlay
        v-if="tablet.imageUrl"
        :signs="imageLoaded ? overlaySigns : []"
        :formulas="[]"
        :selected-id="activeId"
        @select="select"
      >
        <img
          :src="tablet.imageUrl"
          alt="HT 13 tablet drawing"
          width="1367"
          height="2253"
          @load="imageLoaded = true"
          @error="tablet.imageUrl = ''; imageLoaded = false"
          class="block h-auto w-full bg-white"
        />
      </TabletOverlay>
      <div
        v-else
        role="alert"
        class="flex aspect-[3/4] w-full items-center justify-center rounded-lg bg-card p-4 text-center text-ink/80"
      >
        There was an issue loading the tablet image.
      </div>
      <p v-if="loading" role="status" class="mt-3">Loading predictions…</p>
      <template v-else-if="error">
        <p role="alert" class="mt-3">{{ error }}</p>
        <button type="button" class="font-bold underline hover:text-accent" @click="loadPredictions">Try again</button>
      </template>
      <p v-else-if="!predictions.length" role="status" class="mt-3">No detections found on HT13.</p>
      <p v-else class="mt-3 text-sm text-ink/80">
        Boxes are the sign reader's detections. Select one to find the sign on other tablets.
      </p>
    </section>

    <div class="hidden w-0.5 self-stretch bg-ink md:block" />

    <TabletReading :slug="slug" :picked-position="pickedFraction?.position ?? null" class="md:flex-1" @pick="pickFraction" />
  </main>
  <GlyphOccurrencesPane :selection="selection" class="mx-6 mb-6" />
</template>
