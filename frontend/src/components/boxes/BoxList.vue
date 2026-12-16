<script setup>
// Every box of the copy, in reading order.
defineProps({
  boxes: { type: Array, required: true },
  selectedId: { type: Number, default: null },
  name: { type: Function, required: true },
  glyph: { type: Function, required: true },
})
const emit = defineEmits(['select'])
</script>

<template>
  <section class="rounded-3xl bg-card p-5" aria-labelledby="boxes-h">
    <h2 id="boxes-h" class="text-xl font-bold">Boxes ({{ boxes.length }})</h2>
    <ol class="mt-2 max-h-72 overflow-auto">
      <li v-for="box in boxes" :key="box.id">
        <button
          type="button"
          class="flex w-full cursor-pointer items-center gap-2 rounded px-2 py-1 text-left hover:bg-bar"
          :class="{ 'bg-bar font-semibold': box.id === selectedId }"
          :aria-pressed="box.id === selectedId"
          data-testid="box-row"
          @click="emit('select', box.id)"
        >
          <span class="linear-a w-8 text-xl" aria-hidden="true">{{ glyph(box.sign) }}</span>
          <span>{{ name(box.sign) }}</span>
          <span v-if="box.id < 0" class="ml-auto text-xs text-ink/80">new</span>
          <span v-else-if="box.changed" class="ml-auto text-xs text-ink/80">changed</span>
        </button>
      </li>
    </ol>
  </section>
</template>
