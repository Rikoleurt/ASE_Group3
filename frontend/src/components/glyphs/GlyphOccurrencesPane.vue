<script setup>
// Every corpus tablet that has the selected sign, in a strip you scroll sideways.
// "Same sign" means the same SigLA sign ID. The reader can be wrong, so there is one
// tab for each of its top three guesses. Cards are ordered by how much each corpus
// glyph looks like the one you picked, and ones far from their sign's usual look are
// flagged. Tick occurrences and write one comment that is saved against all of them.
//
// `selection`: { sign, candidates?: [{ sign, label, probability }], crop?: PNG data URL,
// reference?: { tablet, position } }. Nothing is fetched until a selection arrives.
import { computed, nextTick, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { MAX_COMMENT, useGlyphComments } from '../../composables/useGlyphComments'
import { occurrenceKey, useGlyphOccurrences } from '../../composables/useGlyphOccurrences'
import { loadSession, sessionUser } from '../../state/session'
import SignPreview from '../signs/SignPreview.vue'
import GlyphCard from './GlyphCard.vue'

const props = defineProps({
  selection: { type: Object, default: null },
  // Tighter spacing and smaller images, for a narrow column that must fit one screen.
  compact: { type: Boolean, default: false },
})

const {
  tabs,
  active,
  characters,
  activeTab,
  activeCharacter,
  charactersKnown,
  loadCharacters,
  items,
  total,
  rankedBy,
  credit,
  loading,
  loadError,
  missing,
  ticked,
  tickedItems,
  loadOccurrences,
  toggle,
  selectAll,
  selectNone,
  reset: resetOccurrences,
} = useGlyphOccurrences(() => props.selection)
const {
  body,
  posting,
  postError,
  notice,
  comments,
  commentsError,
  commentsMore,
  trimmed,
  canSubmit,
  loadComments,
  submit,
  remove,
  clear: clearComments,
  reset: resetComments,
} = useGlyphComments(active, tickedItems)
const root = ref(null)

// Probabilities are percentages; a small one is not zero, so say so.
function percent(value) {
  if (value > 0 && value < 0.5) return '<1%'
  return `${Math.round(value)}%`
}

// What was clicked: the crop of the box, or, for a corpus reference, that glyph's own drawing.
const clickedImage = computed(() => {
  const sel = props.selection
  if (sel?.crop?.startsWith?.('data:')) return sel.crop
  return sel?.reference
    ? `/api/tablets/${sel.reference.tablet}/signs/${sel.reference.position}.png`
    : null
})

// The page the reader is on, so logging in brings them back to it.
const loginTarget = computed(() => ({
  path: '/login',
  query: { redirect: `${window.location.pathname}${window.location.search}` },
}))

function openTab(sign) {
  if (sign === active.value) return
  active.value = sign
  clearComments()
  loadOccurrences()
  loadComments()
}

function moveTab(event, index) {
  const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
  if (!step) return
  event.preventDefault()
  const next = tabs.value[(index + step + tabs.value.length) % tabs.value.length]
  openTab(next.sign)
  document.getElementById(`glyph-tab-${next.sign}`)?.focus()
}

watch(
  () => props.selection,
  async (selection) => {
    resetOccurrences()
    resetComments()
    if (!selection?.sign) return
    loadCharacters(selection)
    // Know whether the reader is logged in before choosing how to order the occurrences.
    if (!sessionUser.value) await loadSession().catch(() => {})
    if (props.selection !== selection) return
    openTab(tabs.value[0].sign)
    nextTick(() => root.value?.scrollIntoView?.({ block: 'nearest' }))
  },
  { immediate: true },
)

// The selected sign's reading (e.g. "de"), from the reader's label "AB45 (de)".
const reading = computed(() => /\((.+)\)$/.exec(activeTab.value?.label ?? '')?.[1] ?? null)
const when = (iso) => new Date(iso).toISOString().slice(0, 10)
</script>

<template>
  <section
    v-if="tabs.length"
    ref="root"
    class="rounded-3xl bg-card p-4 sm:p-6"
    :class="{ compact }"
    aria-labelledby="glyph-pane-title"
    data-testid="glyph-pane"
  >
    <!-- Compact: the selected glyph sits on the title row instead of in its own block. -->
    <div :class="{ 'pane-head': compact }">
      <h2 id="glyph-pane-title" class="text-xl font-bold">Other tablets with this sign</h2>

      <div
        v-if="active"
        class="picked-row mt-3 flex flex-wrap items-center gap-4 rounded-xl bg-page p-3"
        data-testid="glyph-selected"
        aria-labelledby="glyph-selected-title"
      >
        <h3 id="glyph-selected-title" class="sr-only">Selected glyph</h3>
        <!-- The clicked crop; when there is none but a Unicode character is shown, the empty box is left out. -->
        <div
          v-if="clickedImage || !activeCharacter"
          class="picked-box flex h-24 w-24 shrink-0 items-center justify-center rounded bg-white"
        >
          <img
            v-if="clickedImage"
            :src="clickedImage"
            :alt="`The glyph you selected, read as ${active}`"
            class="max-h-full max-w-full"
            data-testid="glyph-selected-crop"
          />
          <span v-else class="px-1 text-center text-xs text-ink/80">No image of the glyph</span>
        </div>
        <div
          v-if="activeCharacter"
          class="picked-box linear-a flex h-24 w-24 shrink-0 items-center justify-center rounded bg-white text-7xl"
          role="img"
          :aria-label="`Unicode character for ${active}`"
          data-testid="glyph-selected-character"
        >
          {{ activeCharacter }}
        </div>
        <div class="min-w-0">
          <p class="text-lg font-bold" data-testid="glyph-selected-sign">
            {{ active }}<span v-if="reading" class="font-normal"> ({{ reading }})</span>
          </p>
          <p v-if="activeTab?.probability !== undefined" class="text-sm">
            The reader's confidence: {{ percent(activeTab.probability) }}
          </p>
          <p
            v-if="charactersKnown && !activeCharacter"
            class="text-sm text-ink/80"
            data-testid="glyph-selected-no-character"
          >
            This sign has no Unicode character.
          </p>
        </div>
      </div>
    </div>

    <div
      role="tablist"
      aria-label="The reader's best guesses for this sign"
      class="mt-3 flex flex-wrap gap-2"
    >
      <button
        v-for="(tab, index) in tabs"
        :id="`glyph-tab-${tab.sign}`"
        :key="tab.sign"
        type="button"
        role="tab"
        data-testid="glyph-tab"
        :aria-selected="tab.sign === active"
        :aria-label="
          characters[tab.sign]
            ? `${tab.label}${tab.probability !== undefined ? `, ${percent(tab.probability)}` : ''}`
            : undefined
        "
        :disabled="posting"
        :tabindex="tab.sign === active ? 0 : -1"
        class="cursor-pointer rounded px-3 py-1.5 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        :class="tab.sign === active ? 'bg-ink text-page' : 'bg-bar hover:brightness-95'"
        @click="openTab(tab.sign)"
        @keydown="moveTab($event, index)"
      >
        <SignPreview
          :sign="tab.sign"
          :glyph="characters[tab.sign] || ''"
          :preview-url="`/glyphs/${encodeURIComponent(tab.sign)}/preview.png`"
          :size="28"
          class="mr-2 align-middle"
        />
        <span
          v-if="characters[tab.sign]"
          class="linear-a mr-1 text-lg align-middle"
          aria-hidden="true"
          data-testid="glyph-tab-character"
          >{{ characters[tab.sign] }}</span
        >{{ tab.label
        }}<span v-if="tab.probability !== undefined"> · {{ percent(tab.probability) }}</span>
      </button>
    </div>
    <p v-if="tabs.length > 1" class="mt-1 text-sm text-ink/80">
      The reader can be wrong: check its other guesses too.
    </p>

    <p v-if="loading && !items.length" role="status" class="mt-4">Loading tablets…</p>
    <div v-if="loadError" role="alert" class="mt-4 text-confidence-low">
      {{ loadError }}
      <button type="button" class="ml-2 cursor-pointer underline" @click="loadOccurrences()">
        Try again
      </button>
    </div>
    <p v-else-if="missing" class="mt-4">No corpus tablet has {{ active }}.</p>

    <template v-if="items.length">
      <div class="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
        <p data-testid="glyph-count">
          {{ total }} occurrence{{ total === 1 ? '' : 's' }} of {{ active }},
          {{
            rankedBy === 'glyph'
              ? 'most similar to your glyph first'
              : rankedBy === 'centre'
                ? 'most typical first'
                : 'in corpus order'
          }}
        </p>
        <button type="button" class="cursor-pointer underline" @click="selectAll">
          Select all
        </button>
        <button type="button" class="cursor-pointer underline" @click="selectNone">
          Select none
        </button>
      </div>

      <ul
        class="mt-3 flex snap-x snap-mandatory gap-3 overflow-x-auto pb-3"
        aria-label="Occurrences, scroll sideways"
        tabindex="0"
        data-testid="glyph-strip"
      >
        <GlyphCard
          v-for="item in items"
          :key="occurrenceKey(item)"
          :item="item"
          :ticked="ticked.has(occurrenceKey(item))"
          @toggle="toggle(item)"
        />
        <li
          v-if="items.length < total"
          class="flex w-40 shrink-0 snap-start items-center justify-center"
        >
          <button
            type="button"
            class="cursor-pointer rounded bg-bar px-4 py-2 font-medium hover:brightness-95"
            :disabled="loading"
            @click="loadOccurrences(items.length)"
          >
            {{ loading ? 'Loading…' : `Load more (${total - items.length})` }}
          </button>
        </li>
      </ul>

      <form
        class="mt-4 flex flex-col gap-2"
        data-testid="glyph-comment-form"
        @submit.prevent="submit"
      >
        <template v-if="sessionUser">
          <label for="glyph-comment" class="font-bold">Your comment</label>
          <textarea
            id="glyph-comment"
            v-model="body"
            rows="3"
            :maxlength="MAX_COMMENT"
            class="w-full rounded bg-page p-2 focus-visible:outline-2 focus-visible:outline-accent"
            placeholder="What do these occurrences have in common?"
          />
          <div class="flex flex-wrap items-center gap-3">
            <button
              type="submit"
              class="cursor-pointer rounded bg-bar px-4 py-1.5 font-medium hover:brightness-95 disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="!canSubmit"
            >
              Comment on {{ tickedItems.length }} occurrence{{
                tickedItems.length === 1 ? '' : 's'
              }}
            </button>
            <span class="text-sm text-ink/80">{{ trimmed.length }}/{{ MAX_COMMENT }}</span>
          </div>
        </template>
        <p v-else>
          <RouterLink
            :to="loginTarget"
            class="font-bold underline hover:text-accent"
            data-testid="glyph-login-link"
            >Log in</RouterLink
          >
          to comment on the occurrences you ticked.
        </p>
        <p v-if="postError" role="alert" class="text-confidence-low">{{ postError }}</p>
        <p v-if="notice" role="status">{{ notice }}</p>
      </form>
    </template>

    <div v-if="active && !missing" class="mt-4" data-testid="glyph-comments">
      <h3 class="font-bold">Comments on {{ active }}</h3>
      <p v-if="commentsError" role="alert" class="text-confidence-low">{{ commentsError }}</p>
      <p v-else-if="!comments.length" class="text-sm text-ink/80">No comments yet.</p>
      <ul class="mt-2 space-y-3">
        <li
          v-for="comment in comments"
          :key="comment.id"
          class="rounded-xl bg-page p-3 text-sm"
          data-testid="glyph-comment"
        >
          <p class="whitespace-pre-wrap break-words">{{ comment.body }}</p>
          <p class="mt-1 text-ink/80">
            {{ comment.author.username }} · {{ when(comment.created_at) }} · on
            {{ comment.targets.length }} occurrence{{ comment.targets.length === 1 ? '' : 's' }}
            <span class="sr-only"
              >: {{ comment.targets.map((t) => `${t.tablet} ${t.position}`).join(', ') }}</span
            >
          </p>
          <button
            v-if="sessionUser && sessionUser.id === comment.author.id"
            type="button"
            class="mt-1 cursor-pointer underline hover:text-accent"
            @click="remove(comment)"
          >
            Delete
          </button>
        </li>
      </ul>
      <button
        v-if="commentsMore"
        type="button"
        class="mt-2 cursor-pointer underline"
        @click="loadComments(commentsMore)"
      >
        Older comments
      </button>
    </div>

    <p v-if="credit" class="mt-4 text-xs text-ink/80">
      {{ credit.text }}
      <a :href="credit.url" target="_blank" rel="noopener" class="underline">{{ credit.licence }}</a
      >.
    </p>
  </section>
</template>

<style scoped src="@/assets/styles/glyphs/glyph-occurrences-pane.css"></style>
