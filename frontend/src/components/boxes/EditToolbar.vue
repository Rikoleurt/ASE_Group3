<script setup>
// The copy editor's tools: select or draw, set the reading order, the shortcut list, undo,
// and whether there is anything to save.
const mode = defineModel('mode', { type: String, required: true }) // select | draw
defineProps({
  ordering: { type: Boolean, required: true }, // setting the reading order by hand
  locked: { type: Boolean, required: true }, // read only, or a save or an undo is on its way
  undoable: { type: Boolean, required: true },
  dirty: { type: Boolean, required: true },
  changeCount: { type: Number, required: true },
  saving: { type: Boolean, required: true },
})
const emit = defineEmits(['order', 'help', 'undo', 'discard', 'save'])
</script>

<template>
  <div class="mb-3 flex flex-wrap items-center gap-2" role="toolbar" aria-label="Editing tools">
    <button
      v-for="option in [
        { value: 'select', label: 'Select and move' },
        { value: 'draw', label: 'Draw a box' },
      ]"
      :key="option.value"
      type="button"
      class="cursor-pointer rounded px-3 py-1.5 text-sm hover:bg-bar"
      :class="{ 'bg-bar font-semibold': mode === option.value }"
      :aria-pressed="mode === option.value"
      :disabled="locked"
      :data-testid="`mode-${option.value}`"
      @click="mode = option.value"
    >
      {{ option.label }}
    </button>
    <button
      type="button"
      class="cursor-pointer rounded px-3 py-1.5 text-sm hover:bg-bar"
      :class="{ 'bg-bar font-semibold': ordering }"
      :aria-pressed="ordering"
      :disabled="locked"
      data-testid="mode-order"
      @click="emit('order')"
    >
      Reading order
    </button>
    <button
      type="button"
      class="cursor-pointer rounded px-2 py-1.5 text-sm hover:bg-bar"
      title="Keyboard shortcuts (?)"
      data-testid="shortcuts"
      @click="emit('help')"
    >
      ?
    </button>
    <button
      type="button"
      class="cursor-pointer rounded px-3 py-1.5 text-sm hover:bg-bar disabled:opacity-50"
      :disabled="!undoable || locked"
      :title="undoable ? 'Undo your last unsaved edit (Ctrl+Z)' : 'Nothing to undo'"
      data-testid="undo"
      @click="emit('undo')"
    >
      Undo last edit
    </button>
    <span
      class="ml-auto text-sm"
      :class="dirty ? 'font-semibold' : 'text-ink/80'"
      role="status"
      data-testid="save-state"
    >
      {{
        dirty ? `${changeCount} unsaved change${changeCount === 1 ? '' : 's'}` : 'All changes saved'
      }}
    </span>
    <button
      type="button"
      class="cursor-pointer rounded border border-ink/30 px-3 py-1.5 text-sm hover:bg-ink/5 disabled:opacity-50"
      :disabled="!dirty || saving"
      data-testid="discard"
      @click="emit('discard')"
    >
      Discard
    </button>
    <button
      type="button"
      class="cursor-pointer rounded bg-accent px-4 py-1.5 text-sm font-semibold text-white hover:brightness-95 disabled:opacity-50"
      :disabled="!dirty || saving"
      data-testid="save"
      title="Ctrl+S"
      @click="emit('save')"
    >
      {{ saving ? 'Saving…' : 'Save' }}
    </button>
  </div>
</template>
