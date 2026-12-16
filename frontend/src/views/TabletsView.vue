<script setup>
// Corpus tablets (#82): find a tablet, see its tracing with the scholars' published boxes or
// the reader's own, and start correcting them (#83, #85). The tablet is in the URL
// (/tablets/HT-13), and so is the source (?boxes=model).
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { detailOr, failureMessage } from '../api'
import FractionCheck from '../components/analysis/FractionCheck.vue'
import TabletOverlay from '../components/analysis/TabletOverlay.vue'
import TabletFinder from '../components/tablets/TabletFinder.vue'
import EditionsPanel from '../components/versions/EditionsPanel.vue'
import TabletVersions from '../components/versions/TabletVersions.vue'
import { useBookmarks } from '../composables/useBookmarks'
import { useGlyphActivity } from '../composables/useGlyphActivity'
import { useTabletVersions } from '../composables/useTabletVersions'
import { openedTablet } from '../state/preferences'
import { loadSession, sessionFetch, sessionUser } from '../state/session'

const SOURCES = [
  { value: 'scholar', label: "Scholars' boxes" },
  { value: 'model', label: "Model's boxes" },
]

const route = useRoute()
const router = useRouter()
const BOXES = ref(null)
const LOADING = ref(false)
const ERROR = ref('')
const COPY_ID = ref(null) // your corrected copy of this tablet, if you made one
const OPENING = ref(false)
const OPEN_ERROR = ref('')
let request = 0

const SLUG = computed(() => route.params.slug || null)
// The signs a sequence search found on this tablet (?hl=3,4).
const HIGHLIGHT = computed(() =>
  String(route.query.hl ?? '')
    .split(',')
    .filter(Boolean)
    .map(Number),
)

// Opened from a sequence search: bring the first highlighted sign into view once the drawing has
// loaded (before that, the boxes are not where they will be).
async function showFound() {
  if (!HIGHLIGHT.value.length) return
  await nextTick()
  document
    .querySelector('[data-testid="sign-box"].found')
    ?.scrollIntoView?.({ block: 'center', behavior: 'smooth' })
}

// Bubbles with new activity on the scholars' glyphs (their sign ids are positions); opening one clears it.
const { COUNTS: ACTIVITY, seen } = useGlyphActivity(SLUG)
// Bookmarks (kept on the server) and recently opened tablets (in this browser): workbench, story K.
const { BOOKMARKS, BOOKMARKING, toggleBookmark } = useBookmarks()
watch(SLUG, (slug) => openedTablet(slug), { immediate: true })
const SOURCE = computed(() => (route.query.boxes === 'model' ? 'model' : 'scholar'))

async function show() {
  const mine = ++request
  BOXES.value = null
  ERROR.value = ''
  if (!SLUG.value) return
  LOADING.value = true
  try {
    const response = await fetch(
      `/api/tablets/${encodeURIComponent(SLUG.value)}/boxes?source=${SOURCE.value}`,
    )
    if (mine !== request) return
    if (!response.ok) {
      const body = await response.json().catch(() => null)
      throw new Error(
        detailOr(
          body,
          response.status === 404 ? 'Tablet not found.' : 'The boxes could not be loaded.',
        ),
      )
    }
    BOXES.value = await response.json()
  } catch (failure) {
    if (mine === request) ERROR.value = failureMessage(failure)
  } finally {
    if (mine === request) LOADING.value = false
  }
}

// Whether you already have a corrected copy of this tablet; checked again once the session loads.
async function checkCopy() {
  COPY_ID.value = null
  const slug = SLUG.value
  if (!slug || !sessionUser.value) return
  const response = await sessionFetch(`/api/tablets/${encodeURIComponent(slug)}/box-set`).catch(
    () => null,
  )
  if (slug === SLUG.value && response?.ok) COPY_ID.value = (await response.json()).id
}

function setSource(source) {
  router.replace({ path: route.path, query: source === 'model' ? { boxes: 'model' } : {} })
}

// Open your latest copy, or (`another`, or when you have none) start a new one from the boxes on show.
async function correct(another = false) {
  if (COPY_ID.value && !another) {
    await router.push(`/box-sets/${COPY_ID.value}`)
    return
  }
  OPENING.value = true
  OPEN_ERROR.value = ''
  try {
    const response = await sessionFetch('/api/box-sets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tablet: SLUG.value,
        start: SOURCE.value,
        ...(another ? { new: true } : {}),
      }),
    })
    if (response.status === 401) {
      await router.push({ path: '/login', query: { redirect: route.fullPath } })
      return
    }
    const body = await response.json().catch(() => null)
    if (!response.ok) throw new Error(detailOr(body, 'The boxes could not be opened for editing.'))
    await router.push(`/box-sets/${body.id}`)
  } catch (failure) {
    OPEN_ERROR.value = failureMessage(failure)
  } finally {
    OPENING.value = false
  }
}

onMounted(async () => {
  await loadSession().catch(() => {}) // logged-out visitors can look; correcting needs a login
})
watch([SLUG, SOURCE], show, { immediate: true })
watch([SLUG, () => sessionUser.value?.id], checkCopy, { immediate: true })
// The tablet's versions (workbench): the scholars', the model's and the copies you can open.
const { VERSIONS, COMPARE } = useTabletVersions(SLUG)
</script>

<template>
  <main class="page-layout max-w-6xl">
    <h1 class="text-3xl font-bold">Tablets</h1>
    <p class="mt-1 text-ink/80">
      Every corpus tablet with the scholars' sign boxes. Compare them with the model's boxes, and
      correct either.
    </p>

    <div class="mt-6 flex flex-col gap-8 md:flex-row">
      <TabletFinder :slug="SLUG" :bookmarks="BOOKMARKS" />

      <section class="min-w-0 flex-1" aria-live="polite">
        <p v-if="!SLUG" class="rounded-2xl bg-card p-6">Pick a tablet to see its boxes.</p>
        <template v-else>
          <div class="flex flex-wrap items-center gap-3">
            <h2 class="text-2xl font-bold">{{ BOXES?.tablet || SLUG.replaceAll('-', ' ') }}</h2>
            <button
              v-if="sessionUser"
              type="button"
              class="cursor-pointer rounded px-2 py-0.5 text-xl leading-none hover:bg-bar disabled:opacity-50"
              :aria-pressed="BOOKMARKS.includes(SLUG)"
              :aria-label="
                BOOKMARKS.includes(SLUG) ? 'Remove the bookmark' : 'Bookmark this tablet'
              "
              :title="
                BOOKMARKS.includes(SLUG) ? 'Bookmarked: click to remove' : 'Bookmark this tablet'
              "
              :disabled="BOOKMARKING"
              data-testid="bookmark"
              @click="toggleBookmark(SLUG)"
            >
              {{ BOOKMARKS.includes(SLUG) ? '★' : '☆' }}
            </button>
            <div class="flex gap-1" role="group" aria-label="Which boxes">
              <button
                v-for="option in SOURCES"
                :key="option.value"
                type="button"
                class="cursor-pointer rounded px-3 py-1 text-sm hover:bg-bar"
                :class="{ 'bg-bar font-semibold': SOURCE === option.value }"
                :aria-pressed="SOURCE === option.value"
                :data-testid="`source-${option.value}`"
                @click="setSource(option.value)"
              >
                {{ option.label }}
              </button>
            </div>
          </div>

          <p v-if="LOADING" role="status" class="mt-4">
            {{
              SOURCE === 'model'
                ? 'The model is reading this tablet… the first reading can take half a minute.'
                : 'Loading…'
            }}
          </p>
          <p v-else-if="ERROR" role="alert" class="mt-4 text-confidence-low">{{ ERROR }}</p>

          <template v-if="BOXES">
            <div class="mt-4 flex flex-wrap items-center gap-3">
              <button
                v-if="sessionUser"
                type="button"
                class="cursor-pointer rounded bg-bar px-5 py-1.5 font-semibold hover:brightness-95 disabled:opacity-60"
                :disabled="OPENING"
                data-testid="correct-boxes"
                @click="correct()"
              >
                {{
                  COPY_ID
                    ? 'Open your corrected copy'
                    : OPENING
                      ? 'Opening…'
                      : `Correct the ${SOURCE === 'model' ? "model's" : "scholars'"} boxes`
                }}
              </button>
              <button
                v-if="sessionUser && COPY_ID"
                type="button"
                class="cursor-pointer rounded px-3 py-1.5 underline hover:bg-bar disabled:opacity-60"
                :disabled="OPENING"
                data-testid="new-copy"
                @click="correct(true)"
              >
                New copy from the {{ SOURCE === 'model' ? "model's" : "scholars'" }} boxes
              </button>
              <RouterLink
                v-else-if="!sessionUser"
                :to="{ path: '/login', query: { redirect: route.fullPath } }"
                class="underline"
                >Log in to correct the boxes</RouterLink
              >
              <p v-if="OPEN_ERROR" role="alert" class="text-confidence-low">{{ OPEN_ERROR }}</p>
            </div>

            <!-- The drawing first; beside it on wide screens, below it on narrow ones: the versions and editions. -->
            <div class="mt-4 grid items-start gap-4 xl:grid-cols-[minmax(0,3fr)_minmax(18rem,2fr)]">
              <div class="min-w-0">
                <TabletOverlay
                  :signs="BOXES.signs"
                  :formulas="BOXES.formulas"
                  :badges="SOURCE === 'scholar' ? ACTIVITY : {}"
                  :highlight="SOURCE === 'scholar' ? HIGHLIGHT : []"
                  @select="(sign) => SOURCE === 'scholar' && seen(sign.id)"
                >
                  <img
                    :src="`/api${BOXES.image_url}`"
                    @load="showFound"
                    :alt="`${BOXES.tablet} tracing`"
                    class="w-full rounded-lg bg-white"
                  />
                </TabletOverlay>
              </div>
              <div class="flex min-w-0 flex-col gap-4">
                <TabletVersions
                  v-if="sessionUser && VERSIONS.length"
                  v-model:compare="COMPARE"
                  :slug="SLUG"
                  :versions="VERSIONS"
                />
                <EditionsPanel :slug="SLUG" />
              </div>
            </div>
            <p class="mt-4">{{ BOXES.summary }}</p>
            <p class="mt-1">
              <span class="text-ink/80">Transliteration:</span> {{ BOXES.symbol_interpretation }}
            </p>
            <FractionCheck :analysis="{ ...BOXES, trained: true }" class="mt-6" />
            <p class="mt-6 text-sm text-ink/80" data-testid="credit">
              {{ BOXES.credit.text }}
              <a :href="BOXES.credit.url" class="underline" rel="noopener" target="_blank">{{
                BOXES.credit.licence
              }}</a>
            </p>
          </template>
        </template>
      </section>
    </div>
  </main>
</template>
