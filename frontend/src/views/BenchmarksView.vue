<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import ColumnBars from '../components/benchmarks/ColumnBars.vue'
import CoverageChart from '../components/benchmarks/CoverageChart.vue'
import GlyphGrid from '../components/benchmarks/GlyphGrid.vue'
import MetricTiles from '../components/benchmarks/MetricTiles.vue'
import TabletGrid from '../components/benchmarks/TabletGrid.vue'
import VersionControls from '../components/benchmarks/VersionControls.vue'
import GlyphOccurrencesPane from '../components/glyphs/GlyphOccurrencesPane.vue'
import {
  GRADIENT,
  NO_DATA,
  aboutVersion as describeVersion,
  bucketBars as bucketRows,
  costRows,
  gridMode,
  rankVersions,
  roleBars as roleRows,
} from '../components/benchmarks/benchmarkData'
import { useAlignedGrids } from '../composables/useAlignedGrids'
import { useBenchmarkRuns } from '../composables/useBenchmarkRuns'
import { usePrefersReducedMotion } from '../composables/usePrefersReducedMotion'

const reduceMotion = usePrefersReducedMotion()
const {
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
} = useBenchmarkRuns()
const { gridsRow, tabletPad, glyphPad, rowMin, tabletMin } = useAlignedGrids(current)

// Clicking a sign opens its occurrences and comments (the same pane as on the tablet pages).
// Its tabs offer the sign and the signs it is most often confused with in this version.
const picked = ref(null)
function pick(s) {
  if (s.sign === 'unidentified') return // no sign ID, so no occurrences to list
  picked.value = picked.value?.sign === s.sign ? null : s
}
function unpick() {
  picked.value = null
}
const selection = computed(() => {
  const s = picked.value
  if (!s) return null
  const candidates = [
    { sign: s.sign, label: s.sign },
    ...(s.confused_with ?? []).map((c) => ({ sign: c.sign, label: c.sign })),
  ]
  return { sign: s.sign, candidates, ...(s.drawing ? { reference: s.drawing } : {}) }
})
// The pane scrolls inside the column rather than lengthening the page.
const paneMax = 'max(20rem, calc(100vh - 8.5rem))' // the window below the header, minus the pane title
function onKey(e) {
  if (e.key === 'Escape' && picked.value) unpick()
}

onMounted(() => {
  window.addEventListener?.('keydown', onKey)
  loadIndex()
})
onBeforeUnmount(() => window.removeEventListener?.('keydown', onKey))

const aboutVersion = computed(() => describeVersion(current.value))
const grids = computed(() => gridMode(data.value))
const tiers = computed(() => rankVersions(versions.value))
const bucketBars = computed(() => bucketRows(current.value))
const roleBars = computed(() => roleRows(current.value))
const cost = computed(() => costRows(current.value))
</script>

<template>
  <main
    class="mx-auto max-w-[1800px] px-3 py-3 sm:px-4"
    :class="{ 'reduce-motion': reduceMotion }"
    :data-reduce-motion="reduceMotion"
  >
    <h1 class="sr-only">Benchmarks</h1>

    <p v-if="loading" role="status">Loading benchmark results…</p>
    <div v-else-if="error" role="alert" class="rounded-2xl bg-card p-4">
      <p>{{ error }}</p>
      <button
        type="button"
        class="mt-2 cursor-pointer rounded bg-bar px-4 py-1.5 hover:brightness-95"
        @click="loadIndex"
      >
        Try again
      </button>
    </div>
    <p v-else-if="!versions.length" class="rounded-2xl bg-card p-4">
      No benchmark results have been published yet.
    </p>

    <template v-else>
      <!-- Two columns from the top: header and sign grid on the left; on the right the tablet grid
           and charts (aligned with the sign grid), or a picked sign's pane at full height. -->
      <div
        ref="gridsRow"
        class="grid content-start gap-3 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]"
        :style="rowMin ? { minHeight: `${rowMin}px` } : null"
      >
        <div class="min-w-0">
          <!-- Fixed slots, so switching or playing versions never moves the page: controls and
                   progress, then the metric squares (fixed size) beside them. -->
          <section
            class="flex flex-wrap items-start gap-x-4 gap-y-2"
            aria-label="Version and playback"
          >
            <VersionControls
              :selected="selected"
              :tiers="tiers"
              :about="aboutVersion"
              :playing="playing"
              :mode="mode"
              :show-progress="showProgress"
              :step="step"
              :order="order"
              :progress-entry="progressEntry"
              :finished="finished"
              @pick="onPick"
              @play="play"
              @pause="togglePause"
              @stop="stop"
            />
            <!-- The description is hover text on the dropdown (and each option); kept here for screen readers. -->
            <p id="version-about" class="sr-only" data-testid="meta">{{ aboutVersion }}</p>
            <div class="sm:h-[5.5rem]">
              <MetricTiles v-if="current" :version="current" />
            </div>
          </section>

          <p v-if="skipped.length" role="status" class="mt-1 text-xs" data-testid="skipped">
            Skipped in playback (could not be loaded): {{ skipped.join(', ') }}
          </p>
          <p v-if="detailError" role="alert" class="mt-2 rounded-2xl bg-card p-3">
            {{ detailError }}
          </p>

          <section
            v-if="current"
            aria-labelledby="glyphs-h"
            class="mt-3 min-w-0"
            :style="glyphPad ? { paddingTop: `${glyphPad}px` } : null"
          >
            <h2 id="glyphs-h" class="text-sm font-bold">Every sign</h2>
            <p v-if="!grids" class="mt-1 rounded-2xl bg-card p-3 text-sm" data-testid="grid-note">
              Not measured: this version finds signs but does not name them, so there is no per-sign
              result.
            </p>
            <template v-else>
              <div
                class="flex flex-wrap items-center gap-2 text-xs"
                aria-label="Colour legend"
                data-testid="legend"
              >
                <span>{{ grids === 'id' ? 'Named correctly' : 'Read correctly' }}: 0%</span>
                <span
                  class="inline-block h-2.5 w-28 rounded border border-ink/25"
                  :style="{ backgroundImage: GRADIENT }"
                  role="img"
                  aria-label="Colour scale from 0% accuracy (light) to 100% (dark)"
                />
                <span>100%</span>
                <span class="inline-flex items-center gap-1"
                  ><span
                    class="inline-block h-2.5 w-2.5 rounded-sm border border-dashed border-ink/40"
                    :style="{ backgroundColor: NO_DATA.bg }"
                  />no examples</span
                >
              </div>
              <div class="mt-1">
                <GlyphGrid
                  :signs="current.signs ?? []"
                  :mode="grids"
                  :reduce-motion="reduceMotion"
                  :picked="picked?.sign ?? null"
                  @pick="pick"
                />
              </div>
            </template>
          </section>
          <p v-if="!current && !detailError" role="status" class="mt-4">Loading {{ selected }}…</p>
        </div>
        <div v-if="current" class="min-w-0">
          <!-- A picked sign's corpus occurrences and shared comments take the place of the
               tablet grid and charts, so the page still fits on one screen. -->
          <section
            v-if="picked"
            aria-label="Occurrences of the picked sign"
            class="min-w-0"
            data-testid="picked-pane"
          >
            <div class="flex items-center justify-between gap-2">
              <h2 class="text-sm font-bold">Every tablet with {{ picked.sign }}</h2>
              <button
                type="button"
                class="cursor-pointer rounded bg-card px-3 py-1 text-sm font-semibold hover:brightness-95 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
                data-testid="close-pane"
                @click="unpick"
              >
                Back to charts
              </button>
            </div>
            <div class="mt-1 overflow-y-auto" :style="{ maxHeight: paneMax }">
              <GlyphOccurrencesPane compact :selection="selection" />
            </div>
          </section>
          <!-- From the top: the two bar charts, then the tablet grid level with the sign grid
               (alignGrids pads whichever side is higher), then the coverage chart and cost. -->
          <section v-show="!picked" aria-labelledby="tablets-h" class="min-w-0">
            <div class="grid gap-x-4 gap-y-3 sm:grid-cols-2" data-testid="side-charts">
              <ColumnBars
                compact
                title="Named correctly, by training examples"
                :bars="bucketBars"
                :reduce-motion="reduceMotion"
                empty="This version does not identify signs."
              />
              <ColumnBars
                compact
                title="Named correctly, by sign role"
                :bars="roleBars"
                :reduce-motion="reduceMotion"
                empty="This version does not identify signs."
              />
            </div>
            <div class="mt-2" :style="tabletPad ? { paddingTop: `${tabletPad}px` } : null">
              <h2 id="tablets-h" class="text-sm font-bold">Every tablet</h2>
              <div
                data-testid="tablet-block"
                :style="tabletMin ? { minHeight: `${tabletMin}px` } : null"
              >
                <template v-if="grids">
                  <p class="text-xs text-ink/80">
                    Share of its signs {{ grids === 'id' ? 'named correctly' : 'read correctly' }},
                    same scale. Hover for counts.
                  </p>
                  <div class="mt-1" data-testid="tablet-grid-wrap">
                    <TabletGrid
                      :tablets="current.tablet_results ?? []"
                      :mode="grids"
                      :reduce-motion="reduceMotion"
                    />
                  </div>
                </template>
                <p v-else class="rounded-2xl bg-card p-3 text-sm" data-testid="tablet-note">
                  Not measured: no per-tablet result without sign names.
                </p>
              </div>
            </div>
            <div class="mt-3 grid gap-x-4 gap-y-3 sm:grid-cols-2" data-testid="side-extra">
              <CoverageChart
                v-if="current.coverage_curve?.length"
                compact
                :points="current.coverage_curve"
              />
              <figure v-else class="m-0 sm:min-h-[12.5rem]" data-testid="coverage-empty">
                <figcaption class="text-sm leading-tight font-semibold">
                  Accuracy when answering only the most confident signs
                </figcaption>
                <p class="mt-2 text-sm text-ink/80">— Not measured for this version.</p>
              </figure>
              <section aria-labelledby="cost-h">
                <h2 id="cost-h" class="text-sm font-semibold">Cost</h2>
                <dl class="mt-1 grid gap-y-1 text-sm" data-testid="cost">
                  <div v-for="c in cost" :key="c.key" class="flex gap-1">
                    <dt class="text-ink/80">{{ c.label }}:</dt>
                    <dd class="font-semibold tabular-nums">{{ c.value ?? '—' }}</dd>
                  </div>
                </dl>
              </section>
            </div>
          </section>
        </div>
      </div>
    </template>
  </main>
</template>
