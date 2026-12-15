<script setup>
// Pick a model version, or play them all from worst to best (one every 1.5 s) and watch the
// grids change. Versions are grouped by whether their score compares with the others.
import { optionText, scoreText } from './benchmarkData'

defineProps({
  selected: { type: String, required: true },
  tiers: { type: Object, required: true }, // rankVersions: endToEnd, idOnly, unscored
  about: { type: String, required: true }, // the selected version in one line
  playing: { type: Boolean, required: true },
  mode: { type: String, required: true }, // idle | playing | paused
  showProgress: { type: Boolean, required: true },
  step: { type: Number, required: true },
  order: { type: Array, required: true }, // the versions being played, worst first
  progressEntry: { type: Object, default: null },
  finished: { type: Boolean, required: true },
})
const emit = defineEmits(['pick', 'play', 'pause', 'stop'])
</script>

<template>
  <div class="w-full min-w-0 sm:w-[27rem]">
    <label class="block text-xs font-semibold" for="version-select">Model version</label>
    <div class="mt-0.5 flex items-center gap-2">
      <select
        :value="selected"
        id="version-select"
        :title="about || null"
        aria-describedby="version-about"
        class="min-w-0 flex-1 rounded border border-ink/30 bg-page px-2 py-1 text-sm font-normal"
        data-testid="version-select"
        @change="emit('pick', $event.target.value)"
      >
        <optgroup v-if="tiers.endToEnd.length" label="Read end to end (played)">
          <option
            v-for="v in tiers.endToEnd"
            :key="v.version"
            :value="v.version"
            :title="v.description || null"
          >
            {{ optionText(v) }}
          </option>
        </optgroup>
        <optgroup
          v-if="tiers.idOnly.length"
          label="Named on true boxes only (not comparable, not played)"
        >
          <option
            v-for="v in tiers.idOnly"
            :key="v.version"
            :value="v.version"
            :title="v.description || null"
          >
            {{ optionText(v) }}
          </option>
        </optgroup>
        <optgroup v-if="tiers.unscored.length" label="No score (not played)">
          <option
            v-for="v in tiers.unscored"
            :key="v.version"
            :value="v.version"
            :title="v.description || null"
          >
            {{ optionText(v) }}
          </option>
        </optgroup>
      </select>
      <button
        v-if="!playing"
        type="button"
        class="cursor-pointer rounded bg-bar px-3 py-1 text-sm font-semibold hover:brightness-95 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
        title="Play every version, worst to best"
        aria-label="Play worst to best"
        data-testid="play"
        @click="emit('play')"
      >
        <span aria-hidden="true">▶︎</span>
      </button>
      <template v-else>
        <button
          type="button"
          class="cursor-pointer rounded bg-bar px-3 py-1 text-sm font-semibold hover:brightness-95 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
          data-testid="pause"
          :title="mode === 'paused' ? 'Resume' : 'Pause'"
          :aria-label="mode === 'paused' ? 'Resume' : 'Pause'"
          @click="emit('pause')"
        >
          <span aria-hidden="true">{{ mode === 'paused' ? '▶︎' : '⏸︎' }}</span>
        </button>
        <button
          type="button"
          class="cursor-pointer rounded bg-card px-3 py-1 text-sm font-semibold hover:brightness-95 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
          title="Stop"
          aria-label="Stop"
          data-testid="stop"
          @click="emit('stop')"
        >
          <span aria-hidden="true">■︎</span>
        </button>
      </template>
    </div>
    <div class="mt-1 h-5" data-testid="progress-slot">
      <div v-if="showProgress" class="flex min-w-0 items-center gap-2" data-testid="progress">
        <progress
          class="h-2 w-24"
          :value="Math.max(step + 1, 0)"
          :max="order.length"
          aria-label="Progress through the versions"
        />
        <p role="status" class="min-w-0 truncate text-xs">
          <template v-if="progressEntry">
            <strong
              >Version {{ step + 1 }} of {{ order.length }}: {{ progressEntry.version }}</strong
            >, {{ scoreText(progressEntry) }}
            <span v-if="mode === 'paused'"> (paused)</span>
            <span v-if="finished"> (done, best version)</span>
          </template>
          <template v-else>Loading all versions…</template>
        </p>
      </div>
    </div>
  </div>
</template>
