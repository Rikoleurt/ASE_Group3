<script setup>
// Setting the reading order by hand (workbench, story F): click the boxes in order, line by line.
defineProps({
  lines: { type: Array, required: true }, // the box ids of each line, as clicked so far
})
const emit = defineEmits(['new-line', 'done', 'automatic', 'cancel'])
</script>

<template>
  <div
    class="mb-3 flex flex-wrap items-center gap-2 rounded-lg bg-card p-2 text-sm"
    role="status"
    data-testid="ordering"
  >
    <span
      >Click the boxes in reading order: line {{ lines.length }}, sign
      {{ lines.at(-1).length + 1 }}.</span
    >
    <button
      type="button"
      class="cursor-pointer rounded border border-ink/30 px-2 py-0.5 hover:bg-bar"
      data-testid="order-new-line"
      @click="emit('new-line')"
    >
      New line
    </button>
    <button
      type="button"
      class="cursor-pointer rounded bg-bar px-2 py-0.5 font-semibold"
      data-testid="order-done"
      @click="emit('done')"
    >
      Done
    </button>
    <button
      type="button"
      class="cursor-pointer underline"
      data-testid="order-automatic"
      @click="emit('automatic')"
    >
      Use the automatic order
    </button>
    <button type="button" class="cursor-pointer underline" @click="emit('cancel')">Cancel</button>
  </div>
</template>
