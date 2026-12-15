<script setup>
import { computed } from 'vue'
import { BAR_FILL, FEW_FILL, pct } from './benchmarkData'

// bars: [{ key, label, short (optional, used when compact), value (0..1 or null), count (number of signs, optional) }]
// One horizontal bar chart: categories down the left, every bar from the same
// zero line on a shared 0-100% scale with gridlines, the value at the bar's end.
const props = defineProps({
  title: { type: String, required: true },
  bars: { type: Array, required: true },
  countLabel: { type: String, default: 'signs' },
  reduceMotion: { type: Boolean, default: false },
  empty: { type: String, default: 'Not available for this version.' },
  // One line per category (label and n side by side), thinner rows: for narrow side columns.
  compact: { type: Boolean, default: false },
  // Groups with fewer signs than this are greyed: one sign moves them by many points.
  minCount: { type: Number, default: 20 },
})
const few = (b) => b.count != null && b.count < props.minCount
const anyFew = computed(() => props.bars.some(few))
const TICKS = [0, 25, 50, 75, 100]
const label = (b, countLabel) =>
  `${b.label}: ${pct(b.value, 0)}${b.count != null ? `, ${b.count} ${countLabel}` : ''}${few(b) ? ' (too few to compare)' : ''}`
const share = (v) => Math.max(0, Math.min(1, v ?? 0)) * 100
</script>

<template>
  <figure class="m-0">
    <figcaption class="text-sm font-semibold">{{ title }}</figcaption>
    <p
      v-if="!bars.length"
      class="mt-2 text-sm text-ink/80"
      :class="{ 'min-h-[8.4375rem]': compact }"
    >
      — {{ empty }}
    </p>
    <div v-else class="chart mt-2 text-xs" :class="{ compact }">
      <ul class="m-0 list-none p-0" :aria-label="title">
        <li
          v-for="b in bars"
          :key="b.key"
          class="row"
          :class="{ few: few(b) }"
          :data-bar="b.key"
          :data-few="few(b) || null"
        >
          <span class="cat">
            <span class="leading-tight"
              >{{ compact ? (b.short ?? b.label) : b.label
              }}<span v-if="compact && b.count != null" class="ml-1 text-ink/80 tabular-nums"
                >({{ b.count }})</span
              ></span
            >
            <span v-if="!compact && b.count != null" class="text-ink/80 tabular-nums"
              >n = {{ b.count }}</span
            >
          </span>
          <span
            class="plot"
            role="img"
            :aria-label="label(b, countLabel)"
            :title="label(b, countLabel)"
          >
            <span
              v-if="b.value != null"
              class="bar"
              :class="{ 'no-motion': reduceMotion }"
              :style="{
                width: `${share(b.value)}%`,
                backgroundColor: few(b) ? FEW_FILL : BAR_FILL,
              }"
              data-testid="bar-fill"
            />
            <span
              class="value font-semibold tabular-nums"
              :class="{ 'no-motion': reduceMotion }"
              :style="{ left: `${share(b.value)}%` }"
            >
              {{ pct(b.value, 0) }}
            </span>
          </span>
        </li>
      </ul>
      <div class="row axis" aria-hidden="true">
        <span />
        <span class="plot ticks">
          <span v-for="t in TICKS" :key="t" class="tick tabular-nums" :style="{ left: `${t}%` }"
            >{{ t }}%</span
          >
        </span>
      </div>
      <p v-if="anyFew" class="m-0 mt-0.5 text-[11px] text-ink/80" data-testid="few-note">
        Grey: fewer than {{ minCount }} signs, too few to compare versions.
      </p>
    </div>
  </figure>
</template>

<style scoped src="@/assets/styles/benchmarks/column-bars.css"></style>
