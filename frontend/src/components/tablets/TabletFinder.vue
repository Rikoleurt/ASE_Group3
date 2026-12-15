<script setup>
// Find a corpus tablet (#82): by name, or by a sign sequence (workbench, story G: KU-RO,
// AB81-AB02, ku-*-ro, ku|ka-ro). Bookmarked and recently opened tablets come first. Admins can
// download missing corpus data onto the server from the corpus-v1 release.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { detailOr, failureMessage } from '../../api'
import { RECENT_TABLETS } from '../../state/preferences'
import { sessionAdmin, sessionFetch } from '../../state/session'
import SketchPad from '../signs/SketchPad.vue'

const PAGE = 50
const POLL_MS = 1500

defineProps({
  slug: { type: String, default: null }, // the tablet on show
  bookmarks: { type: Array, required: true },
})
const route = useRoute()
const router = useRouter()

const QUERY = ref('')
const MODE = ref('tablet') // tablet | sequence
const TABLETS = ref([])
const TOTAL = ref(0)
const WITHOUT_DRAWING = ref(0) // tablets hidden because their drawing is not downloaded on this server
const HINT = ref('')
const CORPUS_MISSING = ref(false) // no transcriptions at all: a fresh server
const LISTING = ref(false)
const LIST_ERROR = ref('')
const DOWNLOAD = ref(null) // { state, log, error } from /tablets/download
const DOWNLOAD_ERROR = ref('')
const DOWNLOADING = computed(() => DOWNLOAD.value?.state === 'running')
let poll = null
let searched = ''

const SEQUENCE = ref(null) // the last sequence search's results
const SEQUENCE_SOURCE = ref('scholar') // scholar | edition
const ACROSS_WORDS = ref(false)
const SEQUENCE_ERROR = ref('')
const SEARCHING = ref(false)
const SKETCHING = ref(false)

const nameOf = (slug) => slug.replaceAll('-', ' ')

async function searchSequence() {
  const q = QUERY.value.trim()
  SEQUENCE_ERROR.value = ''
  if (!q) return
  SEARCHING.value = true
  try {
    const query = new URLSearchParams({
      q,
      source: SEQUENCE_SOURCE.value,
      across_words: String(ACROSS_WORDS.value),
      limit: '100',
    })
    const response = await fetch(`/api/corpus/search?${query}`)
    const body = await response.json().catch(() => null)
    if (!response.ok) throw new Error(detailOr(body, 'The search failed.'))
    SEQUENCE.value = body
  } catch (failure) {
    SEQUENCE.value = null
    SEQUENCE_ERROR.value = failureMessage(failure)
  } finally {
    SEARCHING.value = false
  }
}

function openHit(item) {
  if (item.release_id) {
    router.push(`/editions/${item.release_id}`)
    return
  }
  const positions = item.hits.flatMap((hit) => hit.positions).filter((position) => position != null)
  router.push({
    path: `/tablets/${item.slug}`,
    query: positions.length ? { hl: positions.join(',') } : {},
  })
}

function addSketched(sign) {
  QUERY.value = QUERY.value.trim() ? `${QUERY.value.trim()}-${sign}` : sign
  SKETCHING.value = false
}

let listId = 0
async function list(more = false) {
  const mine = ++listId
  LISTING.value = true
  LIST_ERROR.value = ''
  try {
    const query = new URLSearchParams({
      q: searched,
      limit: PAGE,
      offset: more ? TABLETS.value.length : 0,
    })
    const response = await fetch(`/api/tablets?${query}`)
    if (mine === listId) CORPUS_MISSING.value = response.status === 503
    if (!response.ok)
      throw new Error(
        response.status === 503
          ? 'The corpus is not installed on this server.'
          : 'The tablets could not be loaded.',
      )
    const page = await response.json()
    if (mine !== listId) return
    TABLETS.value = more ? [...TABLETS.value, ...page.items] : page.items
    TOTAL.value = page.total
    WITHOUT_DRAWING.value = page.without_drawing ?? 0
    HINT.value = page.hint ?? ''
  } catch (failure) {
    if (mine === listId) LIST_ERROR.value = failureMessage(failure)
  } finally {
    if (mine === listId) LISTING.value = false
  }
}

function search() {
  searched = QUERY.value.trim()
  list()
}

function pick(slug) {
  router.push({
    path: `/tablets/${slug}`,
    query: route.query.boxes ? { boxes: route.query.boxes } : {},
  })
}

function track(status) {
  DOWNLOAD.value = status
  clearTimeout(poll)
  if (status.state === 'running') poll = setTimeout(checkDownload, POLL_MS)
  else if (status.state === 'done') list()
}

async function checkDownload() {
  const response = await sessionFetch('/api/tablets/download').catch(() => null)
  if (response?.ok) track(await response.json())
  else poll = setTimeout(checkDownload, POLL_MS * 2) // a blip: keep watching
}

async function download() {
  DOWNLOAD_ERROR.value = ''
  try {
    const response = await sessionFetch('/api/tablets/download', { method: 'POST' })
    const body = await response.json().catch(() => null)
    if (response.status === 409) return checkDownload() // already running (another admin, or another tab)
    if (!response.ok) throw new Error(detailOr(body, 'The download could not be started.'))
    track(body)
  } catch (failure) {
    DOWNLOAD_ERROR.value = failureMessage(failure)
  }
}

onBeforeUnmount(() => clearTimeout(poll))

onMounted(() => list())
</script>

<template>
  <nav class="md:w-64 md:shrink-0" aria-label="Tablets">
    <div class="mb-2 flex gap-1 text-sm" role="group" aria-label="Search by">
      <button
        v-for="option in [
          { value: 'tablet', label: 'Tablet' },
          { value: 'sequence', label: 'Sign sequence' },
        ]"
        :key="option.value"
        type="button"
        class="cursor-pointer rounded px-2 py-0.5 hover:bg-bar"
        :class="{ 'bg-bar font-semibold': MODE === option.value }"
        :aria-pressed="MODE === option.value"
        :data-testid="`search-${option.value}`"
        @click="MODE = option.value"
      >
        {{ option.label }}
      </button>
    </div>
    <form
      role="search"
      class="flex gap-2"
      @submit.prevent="MODE === 'sequence' ? searchSequence() : search()"
    >
      <label class="sr-only" for="tablet-search">{{
        MODE === 'sequence' ? 'Find a sign sequence' : 'Find a tablet'
      }}</label>
      <input
        id="tablet-search"
        v-model="QUERY"
        type="search"
        :placeholder="MODE === 'sequence' ? 'KU-RO, ku-*-ro, AB81' : 'HT 13'"
        class="min-w-0 flex-1 rounded border border-ink/30 bg-white px-3 py-1.5"
      />
      <button
        type="submit"
        class="cursor-pointer rounded bg-bar px-3 py-1.5 font-semibold hover:brightness-95"
      >
        Search
      </button>
    </form>
    <div v-if="MODE === 'sequence'" class="mt-2 text-sm" data-testid="sequence-options">
      <label class="flex items-center gap-1"
        ><input v-model="ACROSS_WORDS" type="checkbox" data-testid="across-words" /> Across word
        breaks</label
      >
      <label class="mt-1 flex items-center gap-1"
        >In
        <select
          v-model="SEQUENCE_SOURCE"
          class="rounded border border-ink/30 bg-white px-1"
          data-testid="sequence-source"
        >
          <option value="scholar">the scholars' transcriptions</option>
          <option value="edition">the community editions</option>
        </select>
      </label>
      <button
        type="button"
        class="mt-1 cursor-pointer underline"
        :aria-expanded="SKETCHING"
        data-testid="sequence-sketch"
        @click="SKETCHING = !SKETCHING"
      >
        ✎ Draw a sign to add
      </button>
      <SketchPad
        v-if="SKETCHING"
        class="mt-2 rounded-lg bg-card p-2"
        :limit="6"
        @pick="addSketched"
      />
      <p class="mt-1 text-xs text-ink/80">
        Signs by number or reading, joined by - ; * for any sign, | for either.
      </p>
    </div>
    <p v-if="LIST_ERROR" role="alert" class="mt-3 text-confidence-low">{{ LIST_ERROR }}</p>
    <p v-if="MODE === 'tablet'" class="mt-3 text-sm text-ink/80" role="status">
      {{ LISTING ? 'Loading…' : `${TOTAL} tablet${TOTAL === 1 ? '' : 's'}` }}
    </p>
    <div
      v-if="WITHOUT_DRAWING || CORPUS_MISSING || DOWNLOAD"
      class="mt-2 rounded-lg bg-card p-2 text-xs text-ink/80"
      data-testid="missing-drawings"
    >
      <p v-if="WITHOUT_DRAWING">
        {{ WITHOUT_DRAWING }} more tablet{{ WITHOUT_DRAWING === 1 ? ' is' : 's are' }} hidden:
        {{ WITHOUT_DRAWING === 1 ? 'its drawing is' : 'their drawings are' }} not downloaded on this
        server.
      </p>
      <template v-if="sessionAdmin">
        <button
          v-if="WITHOUT_DRAWING || CORPUS_MISSING || DOWNLOADING"
          type="button"
          class="mt-2 w-full cursor-pointer rounded bg-bar px-3 py-1.5 text-sm font-semibold hover:brightness-95 disabled:cursor-wait disabled:opacity-60"
          :disabled="DOWNLOADING"
          data-testid="download-corpus"
          @click="download"
        >
          {{ DOWNLOADING ? 'Downloading…' : 'Download the drawings (33 MB)' }}
        </button>
        <p
          v-if="DOWNLOADING && DOWNLOAD.log.length"
          class="mt-1 font-mono"
          role="status"
          data-testid="download-progress"
        >
          {{ DOWNLOAD.log.at(-1) }}
        </p>
        <p v-else-if="DOWNLOAD?.state === 'done'" class="mt-1" role="status">
          Downloaded. The tablets are listed now.
        </p>
        <p
          v-if="DOWNLOAD?.state === 'failed' || DOWNLOAD_ERROR"
          role="alert"
          class="mt-1 text-confidence-low"
        >
          {{ DOWNLOAD_ERROR || DOWNLOAD.error }}
        </p>
        <p v-if="WITHOUT_DRAWING || CORPUS_MISSING" class="mt-1 text-ink/80">
          From the corpus-v1 release on GitHub (CC BY-NC-SA 4.0). Or on the server: python
          scripts/fetch_corpus.py
        </p>
      </template>
      <p v-else-if="WITHOUT_DRAWING || CORPUS_MISSING" class="mt-1">
        An admin can download them from this page.
        {{ HINT || 'Download them with: python scripts/fetch_corpus.py' }}
      </p>
    </div>
    <div
      v-if="MODE === 'tablet' && !QUERY.trim() && (bookmarks.length || RECENT_TABLETS.length)"
      class="mt-3 text-sm"
      data-testid="quick-tablets"
    >
      <template
        v-for="group in [
          { name: 'Bookmarked', slugs: bookmarks, id: 'bookmarked' },
          {
            name: 'Recently opened',
            slugs: RECENT_TABLETS.filter((slug) => !bookmarks.includes(slug)).slice(0, 5),
            id: 'recent',
          },
        ]"
        :key="group.id"
      >
        <template v-if="group.slugs.length">
          <h2 class="mt-2 font-semibold text-ink/80">{{ group.name }}</h2>
          <ul :data-testid="`${group.id}-tablets`">
            <li v-for="quick in group.slugs" :key="quick">
              <button
                type="button"
                class="w-full cursor-pointer rounded px-2 py-0.5 text-left hover:bg-bar"
                :class="{ 'bg-bar font-semibold': quick === slug }"
                @click="pick(quick)"
              >
                {{ nameOf(quick) }}
              </button>
            </li>
          </ul>
        </template>
      </template>
      <h2 class="mt-2 font-semibold text-ink/80">All tablets</h2>
    </div>
    <template v-if="MODE === 'sequence'">
      <p v-if="SEQUENCE_ERROR" role="alert" class="mt-3 text-confidence-low">
        {{ SEQUENCE_ERROR }}
      </p>
      <p v-else-if="SEARCHING" role="status" class="mt-3 text-sm">Searching…</p>
      <template v-else-if="SEQUENCE">
        <p class="mt-3 text-sm text-ink/80" role="status" data-testid="sequence-count">
          {{ SEQUENCE.total_hits }} match{{ SEQUENCE.total_hits === 1 ? '' : 'es' }} on
          {{ SEQUENCE.total_tablets }} tablet{{ SEQUENCE.total_tablets === 1 ? '' : 's' }}
        </p>
        <ul class="mt-2 max-h-[60vh] overflow-auto" data-testid="sequence-results">
          <li v-for="item in SEQUENCE.items" :key="item.slug">
            <button
              type="button"
              class="w-full cursor-pointer rounded px-2 py-1 text-left hover:bg-bar"
              :class="{ 'bg-bar font-semibold': item.slug === slug }"
              @click="openHit(item)"
            >
              <span class="flex justify-between"
                ><span>{{ item.tablet }}</span
                ><span class="text-sm text-ink/80">{{ item.hits.length }}×</span></span
              >
              <span class="block text-xs text-ink/80"
                >{{ [...new Set(item.hits.map((hit) => hit.text))].join(', ')
                }}<template v-if="item.release_id"> · in the community edition</template></span
              >
            </button>
          </li>
        </ul>
      </template>
    </template>
    <ul v-else class="mt-2 max-h-[60vh] overflow-auto" data-testid="tablet-list">
      <li v-for="tablet in TABLETS" :key="tablet.slug">
        <button
          type="button"
          class="flex w-full cursor-pointer justify-between rounded px-2 py-1 text-left hover:bg-bar"
          :class="{ 'bg-bar font-semibold': tablet.slug === slug }"
          :aria-current="tablet.slug === slug ? 'page' : undefined"
          @click="pick(tablet.slug)"
        >
          <span>{{ tablet.tablet }}</span
          ><span class="text-sm text-ink/80"
            >{{ tablet.signs }} sign{{ tablet.signs === 1 ? '' : 's' }}</span
          >
        </button>
      </li>
    </ul>
    <button
      v-if="MODE === 'tablet' && TABLETS.length < TOTAL"
      type="button"
      class="mt-2 cursor-pointer underline"
      :disabled="LISTING"
      @click="list(true)"
    >
      More tablets
    </button>
  </nav>
</template>
