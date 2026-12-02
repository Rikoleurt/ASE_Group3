<script setup>
// Hides the boxes the reader is less sure about, live, without running the model again.
defineProps({
  modelValue: { type: Number, required: true },
  shown: { type: Number, required: true },
  total: { type: Number, required: true },
})
defineEmits(['update:modelValue'])
</script>

<template>
  <div class="mt-6">
    <label for="confidence-threshold" class="flex justify-between gap-4 text-ink/70">
      <span>Minimum confidence</span>
      <span class="font-medium text-ink">{{ modelValue }}%</span>
    </label>
    <input
      id="confidence-threshold"
      type="range"
      min="0"
      max="100"
      step="5"
      :value="modelValue"
      class="mt-2 w-full cursor-pointer accent-accent"
      @input="$emit('update:modelValue', Number($event.target.value))"
    />
    <p class="mt-1 text-sm text-ink/70" data-testid="confidence-count" aria-live="polite">
      {{ shown }} of {{ total }} signs shown
    </p>
  </div>
</template>
