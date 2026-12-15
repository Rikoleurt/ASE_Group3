<script setup>
// One corpus occurrence in the glyph pane's strip: tick it to include it in a comment.
defineProps({
  item: { type: Object, required: true },
  ticked: { type: Boolean, required: true },
})
const emit = defineEmits(['toggle'])
const apiUrl = (url) => `/api${url}`
</script>

<template>
  <li class="w-52 shrink-0 snap-start rounded-xl bg-page p-2 text-sm" data-testid="glyph-card">
    <label class="flex cursor-pointer items-center gap-2 font-bold">
      <input
        type="checkbox"
        class="h-5 w-5 accent-accent"
        :checked="ticked"
        :aria-label="`Include ${item.title}, position ${item.position}`"
        @change="emit('toggle')"
      />
      {{ item.title }} <span class="font-normal text-ink/80">#{{ item.position }}</span>
    </label>
    <div class="card-crop mt-2 flex h-24 items-center justify-center rounded bg-white">
      <img
        v-if="item.crop_url"
        :src="apiUrl(item.crop_url)"
        :alt="`${item.sign} as drawn on ${item.title}`"
        loading="lazy"
        decoding="async"
        class="max-h-full max-w-full"
      />
      <span v-else class="px-2 text-center text-ink/80">No drawing of this sign</span>
    </div>
    <img
      :src="apiUrl(item.thumbnail_url)"
      :alt="`${item.title}, with the sign outlined`"
      loading="lazy"
      decoding="async"
      class="card-thumb mt-2 h-32 w-full rounded bg-white object-contain"
    />
    <p class="mt-2">
      <span v-if="item.similarity !== null">Similarity {{ item.similarity.toFixed(2) }}</span>
      <span v-else class="text-ink/80">Similarity unavailable</span>
      <span v-if="item.reading" class="text-ink/80"> · {{ item.reading }}</span>
    </p>
    <p
      v-if="item.outlier"
      class="mt-1 inline-block rounded bg-confidence-low px-2 py-0.5 text-xs font-bold text-white"
      data-testid="outlier-badge"
    >
      Possible mislabel
    </p>
  </li>
</template>

<style scoped src="@/assets/styles/glyphs/glyph-card.css"></style>
