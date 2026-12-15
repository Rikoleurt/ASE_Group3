<script setup>
// The box picked on the tablet or in the list: its sign and where it came from, and for
// editors the sign picker, its marks and deleting it.
import { positionOf } from '../../composables/useBoxSet'
import DiscussionLinks from '../DiscussionLinks.vue'
import SignPicker from '../signs/SignPicker.vue'
import SignPreview from '../signs/SignPreview.vue'
import MarksPanel from './MarksPanel.vue'

defineProps({
  box: { type: Object, default: null },
  kind: { type: String, required: true }, // the copy's kind: copy or edition
  tablet: { type: String, default: null }, // the corpus tablet it is a copy of, if any
  canEdit: { type: Boolean, required: true },
  locked: { type: Boolean, required: true },
  name: { type: Function, required: true }, // a sign's name, or "No sign yet"
  glyph: { type: Function, required: true }, // a sign's Unicode character, if it has one
  previewUrl: { type: Function, required: true },
})
const emit = defineEmits(['pick', 'remove', 'marks'])
</script>

<template>
  <section
    class="rounded-3xl bg-card p-5"
    aria-labelledby="selected-h"
    data-testid="selected-panel"
  >
    <h2 id="selected-h" class="text-xl font-bold">Selected box</h2>
    <p v-if="!box" class="mt-2 text-ink/80">Click a box on the tablet, or one in the list below.</p>
    <template v-else>
      <p class="mt-2 text-lg">
        <SignPreview
          v-if="box.sign"
          :sign="box.sign"
          :glyph="glyph(box.sign)"
          :preview-url="previewUrl(box.sign)"
          :size="48"
          class="mr-2 align-middle"
        />
        <span class="linear-a mr-2 text-3xl" aria-hidden="true">{{ glyph(box.sign) }}</span>
        <span class="font-semibold" data-testid="selected-sign">{{ name(box.sign) }}</span>
      </p>
      <p v-if="box.model_sign && box.model_sign !== box.sign" class="text-sm text-ink/80">
        The model read {{ name(box.model_sign)
        }}<template v-if="box.model_confidence"> ({{ Math.round(box.model_confidence) }}%)</template
        >.
      </p>
      <p v-else-if="box.origin === 'user' || box.id < 0" class="text-sm text-ink/80">
        Drawn by hand.
      </p>
      <p
        v-if="
          kind === 'edition' && (box.source?.kind === 'scholar' || box.source?.kind === 'model')
        "
        class="text-sm text-ink/80"
        data-testid="box-source"
      >
        From the {{ box.source.kind === 'scholar' ? "scholars'" : "model's" }} boxes.
      </p>
      <p
        v-else-if="box.source?.kind === 'copy'"
        class="text-sm text-ink/80"
        data-testid="box-source"
      >
        From {{ box.source.author ?? 'a' }}'s copy<template v-if="box.source.version != null">
          (version {{ box.source.version }})</template
        >.
      </p>

      <template v-if="canEdit">
        <SignPicker
          :selected="box.sign"
          :candidates="box.candidates ?? []"
          @pick="emit('pick', $event)"
        />

        <div class="mt-4 flex flex-wrap gap-3">
          <button
            v-if="box.sign"
            type="button"
            class="cursor-pointer text-sm underline"
            data-testid="clear-sign"
            @click="emit('pick', null)"
          >
            Clear the sign
          </button>
          <button
            type="button"
            class="cursor-pointer text-sm text-confidence-low underline"
            data-testid="delete-box"
            @click="emit('remove', box.id)"
          >
            Delete this box
          </button>
        </div>
      </template>
      <MarksPanel :box="box" :disabled="!canEdit || locked" @update="emit('marks', $event)" />
      <DiscussionLinks
        v-if="tablet && positionOf(box) != null"
        :target="`glyph:${tablet}:${positionOf(box)}`"
        :label="`${tablet.replaceAll('-', ' ')} · ${name(box.sign)}`"
      />
    </template>
  </section>
</template>
