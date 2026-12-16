<script setup>
// Your corrected copy of a tablet's boxes (#85): move, resize, draw and delete boxes, name
// each box's sign, then save. Saving sends every change as one batch; the reading below
// (lines, transliteration, fraction check) is worked out again from the saved boxes.
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import FractionCheck from '../components/analysis/FractionCheck.vue'
import BoxComments from '../components/boxes/BoxComments.vue'
import BoxEditor from '../components/boxes/BoxEditor.vue'
import BoxList from '../components/boxes/BoxList.vue'
import EditToolbar from '../components/boxes/EditToolbar.vue'
import HistoryPanel from '../components/boxes/HistoryPanel.vue'
import ReadingOrderBar from '../components/boxes/ReadingOrderBar.vue'
import SelectedBoxPanel from '../components/boxes/SelectedBoxPanel.vue'
import ShareDialog from '../components/boxes/ShareDialog.vue'
import ShortcutHelp from '../components/boxes/ShortcutHelp.vue'
import ZoomFrame from '../components/boxes/ZoomFrame.vue'
import ReleasePanel from '../components/versions/ReleasePanel.vue'
import { positionOf, useBoxSet } from '../composables/useBoxSet'
import { useCatalogue } from '../composables/useCatalogue'
import { useEditorShortcuts } from '../composables/useEditorShortcuts'
import { useGlyphActivity } from '../composables/useGlyphActivity'
import { useReadingOrder } from '../composables/useReadingOrder'
import { useUnsavedGuard } from '../composables/useUnsavedGuard'

const route = useRoute()
const router = useRouter()
const set = useBoxSet()
const { copy, boxes, loading, saving, error, conflict, changes, dirty, history } = set
const SELECTED_ID = ref(null)
const ZOOMER = ref(null)
const HELP = ref(false) // the shortcut list (?)
// Setting the reading order by hand (workbench, story F).
const {
  ORDERING,
  ORDER_BADGES,
  startOrdering,
  chooseBox,
  newLine,
  finishOrdering,
  useAutomaticOrder,
} = useReadingOrder(set, SELECTED_ID)

function loadLatest() {
  set.takeNewer()
  SELECTED_ID.value = null
}

// Bubbles with new activity on boxes that started as a scholars' sign (workbench, story I).
const TABLET = computed(() => copy.value?.source.tablet ?? null)
const { COUNTS: ACTIVITY, seen } = useGlyphActivity(TABLET)
const BADGES = computed(() =>
  Object.fromEntries(
    boxes.value
      .filter((box) => ACTIVITY.value[positionOf(box)])
      .map((box) => [box.id, ACTIVITY.value[positionOf(box)]]),
  ),
)
watch(SELECTED_ID, (id) => seen(positionOf(boxes.value.find((box) => box.id === id))))
const MODE = ref('select')
const CATALOGUE = useCatalogue()
const IMAGE_MISSING = ref(false)
const NOTICE = ref('')
const SHARING = ref(false)
const RANK = { view: 1, comment: 2, edit: 3, manage: 4, owner: 5 }
// What you may do with this copy (#84): below edit, the page is read only.
const CAN_EDIT = computed(() => RANK[copy.value?.permission] >= RANK.edit)
const CAN_SHARE = computed(() => RANK[copy.value?.permission] >= RANK.manage)
const CAN_COMMENT = computed(() => RANK[copy.value?.permission] >= RANK.comment)
const GHOST = ref(null) // the box as it was before the change picked in the history
const EDITOR = ref(null)
const HISTORY_BUSY = ref(false) // an undo from the history is on its way
// Editing pauses while a save or an undo is in flight: their reply replaces the boxes, and
// anything changed meanwhile would be silently lost (#98).
const LOCKED = computed(() => !CAN_EDIT.value || saving.value || HISTORY_BUSY.value)
const EVERYONE_TEXT = { view: 'view', comment: 'comment', edit: 'edit' }

// A change picked in the history: select its box if it is still there, and outline where it was.
function showChange(change) {
  if (!change) {
    GHOST.value = null
    return
  }
  const now = boxes.value.find((box) => box.id === change.box_id)
  SELECTED_ID.value = now ? now.id : null
  const before = change.before && !change.before.deleted ? change.before.box : null
  const moved =
    before &&
    (!now || ['x', 'y', 'w', 'h'].some((key) => Math.abs(before[key] - now.box[key]) > 1e-9))
  GHOST.value = moved ? before : null
}

function reverted(newer) {
  set.accept(newer)
  GHOST.value = null
  if (!boxes.value.some((box) => box.id === SELECTED_ID.value)) SELECTED_ID.value = null
  NOTICE.value = 'The change was reverted.'
}
const LEVEL_TEXT = {
  view: 'can view',
  comment: 'can view and comment',
  edit: 'can edit',
  manage: 'can manage',
}

const SELECTED = computed(() => boxes.value.find((box) => box.id === SELECTED_ID.value) ?? null)
// The reading's sign for each box whose sign has not changed since the last save; boxes
// drawn or renamed since are shown grey until saved, since their role is not known yet.
const READ = computed(() => {
  const now = new Map(boxes.value.map((box) => [box.id, box]))
  return Object.fromEntries(
    (copy.value?.reading.signs ?? [])
      .filter((sign) => now.get(sign.id)?.sign === sign.sign)
      .map((sign) => [sign.id, sign]),
  )
})
const MARKERS = computed(
  () => new Set((copy.value?.reading.formulas ?? []).flatMap((formula) => formula.marker_ids)),
)
const GLYPHS = computed(() => Object.fromEntries(CATALOGUE.value.map((sign) => [sign.sign, sign])))
const READING = computed(
  () =>
    copy.value && {
      ...copy.value.reading,
      width: copy.value.width,
      height: copy.value.height,
      trained: true,
    },
)
const ORDERED = computed(() => {
  // The box list follows reading order; boxes not read yet (new since the save) come last.
  const order = new Map((copy.value?.reading.signs ?? []).map((sign, index) => [sign.id, index]))
  return [...boxes.value].sort(
    (a, b) => (order.get(a.id) ?? 1e9) - (order.get(b.id) ?? 1e9) || a.id - b.id,
  )
})

// How an edition names one of the versions it was merged from.
function mergedName(source) {
  if (source.kind === 'scholar') return "the scholars' boxes"
  if (source.kind === 'model') return "the model's boxes"
  const what = `${source.owner}'s ${source.kind === 'edition' ? 'edition' : 'copy'}`
  return source.title ? `${what} “${source.title}”` : what
}

// "No sign yet" in lists and headings; HistoryPanel and the screen-reader labels use it too.
const signName = (sign) => (sign ? (GLYPHS.value[sign]?.name ?? sign) : 'No sign yet')
const glyphOf = (sign) => (sign ? (GLYPHS.value[sign]?.glyph ?? '') : '')
const previewUrl = (sign) => GLYPHS.value[sign]?.preview_url ?? null

let loadId = 0
async function load() {
  const mine = ++loadId
  // A different copy (or a reload) starts clean (#98).
  SELECTED_ID.value = null
  GHOST.value = null
  NOTICE.value = ''
  SHARING.value = false
  IMAGE_MISSING.value = false
  MODE.value = 'select'
  try {
    await set.load(route.params.id)
  } catch (failed) {
    if (mine === loadId && failed.status === 401)
      await router.push({ path: '/login', query: { redirect: route.fullPath } })
  }
}

function draw(box) {
  NOTICE.value = ''
  SELECTED_ID.value = set.addBox(box)
  MODE.value = 'select' // name the new box next
}

function remove(id) {
  NOTICE.value = ''
  set.removeBox(id)
  if (SELECTED_ID.value === id) SELECTED_ID.value = null
}

function pick(sign) {
  NOTICE.value = ''
  if (SELECTED.value) set.setSign(SELECTED.value.id, sign)
}

async function save() {
  NOTICE.value = ''
  const count = changes.value.length
  if (await set.save()) {
    NOTICE.value = `Saved ${count} change${count === 1 ? '' : 's'}.`
    if (!boxes.value.some((box) => box.id === SELECTED_ID.value)) SELECTED_ID.value = null
  }
}

function discard() {
  if (window.confirm('Throw away your unsaved changes?')) {
    set.discard()
    SELECTED_ID.value = null
    NOTICE.value = ''
  }
}

useEditorShortcuts({
  set,
  help: HELP,
  zoomer: ZOOMER,
  editor: EDITOR,
  mode: MODE,
  ordered: ORDERED,
  selectedId: SELECTED_ID,
  selected: SELECTED,
  canEdit: CAN_EDIT,
  locked: LOCKED,
  pick,
  save,
})
useUnsavedGuard(dirty)
watch(() => route.params.id, load, { immediate: true })
</script>

<template>
  <main class="page-layout max-w-6xl">
    <RouterLink
      v-if="copy?.source.analysis_id && copy.permission === 'owner'"
      :to="`/profile/history/${copy.source.analysis_id}`"
      class="underline"
      >← Saved analysis</RouterLink
    >
    <RouterLink v-else-if="copy?.source.analysis_id" to="/shared" class="underline"
      >← Shared with me</RouterLink
    >
    <RouterLink
      v-else-if="copy?.source.tablet"
      :to="`/tablets/${copy.source.tablet}`"
      class="underline"
      >← {{ copy.source.tablet.replaceAll('-', ' ') }}</RouterLink
    >
    <div class="mt-4 flex flex-wrap items-center gap-4">
      <h1 class="text-3xl font-bold">
        {{ copy && !CAN_EDIT ? 'Corrected boxes' : 'Correct the boxes' }}
      </h1>
      <button
        v-if="CAN_SHARE"
        type="button"
        class="cursor-pointer rounded border border-ink/30 px-4 py-1.5 hover:bg-ink/5"
        :aria-expanded="SHARING"
        data-testid="share"
        @click="SHARING = !SHARING"
      >
        Share<template v-if="copy.everyone !== 'none'">
          · everyone logged in can {{ EVERYONE_TEXT[copy.everyone] }}</template
        >
      </button>
    </div>
    <p v-if="copy" class="mt-1 text-ink/80" data-testid="copy-owner">
      {{ copy.source.filename || copy.source.tablet.replaceAll('-', ' ') }} ·
      <template v-if="copy.title">“{{ copy.title }}” · </template>
      <template v-if="copy.permission === 'owner'"
        >your {{ copy.kind === 'edition' ? 'edition' : 'corrected copy' }}</template
      >
      <template v-else
        >{{ copy.owner }}'s {{ copy.kind === 'edition' ? 'edition' : 'corrected copy' }}, shared
        with you: you {{ LEVEL_TEXT[copy.permission] }}</template
      ><template v-if="copy.source.tablet && copy.kind !== 'edition'"
        >, started from the {{ copy.start === 'scholar' ? "scholars'" : "model's" }} boxes</template
      >
    </p>
    <ReleasePanel
      v-if="copy?.kind === 'edition' && copy.source.tablet"
      :key="copy.id"
      :set-id="copy.id"
      :can-release="CAN_SHARE"
      :dirty="dirty"
      class="mt-4 max-w-xl"
      @released="copy.everyone = copy.everyone === 'none' ? 'view' : copy.everyone"
    />
    <p
      v-if="copy?.kind === 'edition' && copy.merged_from.length"
      class="mt-1 text-sm text-ink/80"
      data-testid="merged-from"
    >
      Merged from {{ copy.merged_from.map(mergedName).join(', ') }}.
      <template v-if="copy.contributors.length"
        >Contributors: {{ copy.contributors.join(', ') }}.</template
      >
    </p>
    <ShareDialog
      v-if="SHARING && copy"
      :set-id="copy.id"
      :is-owner="copy.permission === 'owner'"
      class="mt-4 max-w-xl"
      @close="SHARING = false"
      @changed="copy.everyone = $event.everyone"
    />

    <p v-if="loading" role="status" class="mt-6">Loading…</p>
    <p v-else-if="error && !copy" role="alert" class="mt-6">{{ error }}</p>

    <div v-if="copy" class="mt-6 flex flex-col gap-8 lg:flex-row">
      <section class="lg:w-3/5" aria-label="Tablet">
        <ShortcutHelp v-if="HELP" @close="HELP = false" />
        <EditToolbar
          v-if="CAN_EDIT"
          v-model:mode="MODE"
          :ordering="Boolean(ORDERING)"
          :locked="LOCKED"
          :undoable="history.length > 0"
          :dirty="dirty"
          :change-count="changes.length"
          :saving="saving"
          @order="ORDERING ? finishOrdering(false) : startOrdering()"
          @help="HELP = true"
          @undo="set.undo()"
          @discard="discard"
          @save="save"
        />

        <ReadingOrderBar
          v-if="ORDERING"
          :lines="ORDERING"
          @new-line="newLine"
          @done="finishOrdering(true)"
          @automatic="useAutomaticOrder"
          @cancel="finishOrdering(false)"
        />
        <p v-if="IMAGE_MISSING" role="alert" class="rounded-lg bg-card p-4">
          The tablet image could not be loaded.
        </p>
        <ZoomFrame v-else ref="ZOOMER">
          <BoxEditor
            ref="EDITOR"
            :badges="ORDERING ? ORDER_BADGES : BADGES"
            :image-url="`/api${copy.image_url}`"
            :alt="copy.source.filename || 'Tablet'"
            :boxes="boxes"
            :roles="READ"
            :markers="MARKERS"
            :selected-id="SELECTED_ID"
            :mode="MODE"
            :read-only="LOCKED"
            :ghost="GHOST"
            :name="signName"
            @select="chooseBox"
            @begin="set.beginGesture()"
            @place="set.place"
            @end="set.endGesture()"
            @draw="draw"
            @remove="remove"
            @nudge="set.setBox"
            @image-error="IMAGE_MISSING = true"
          />
        </ZoomFrame>
        <p v-if="!CAN_EDIT" class="mt-2 text-sm text-ink/80" data-testid="read-only">
          You can look at these boxes but not change them. Click a box to see its sign.
        </p>
        <p v-else class="mt-2 text-sm text-ink/80">
          Drag a box to move it and its corners to resize it. In <em>Draw a box</em> mode, drag on
          the tablet. Dashed boxes differ from where this copy started; boxes you drew or renamed
          stay grey until you save. Arrow keys move the selected box, Shift with arrows resizes it,
          Delete removes it, Ctrl+Z undoes your last edit.
        </p>
      </section>

      <aside class="flex flex-col gap-6 lg:flex-1">
        <div
          v-if="conflict"
          role="alert"
          class="rounded-2xl border border-confidence-low p-4"
          data-testid="conflict"
        >
          <p>{{ error }}</p>
          <button type="button" class="mt-2 cursor-pointer underline" @click="loadLatest">
            Load the latest saved version (your unsaved changes will be lost)
          </button>
        </div>
        <p v-else-if="error" role="alert" class="text-confidence-low">{{ error }}</p>
        <p v-if="NOTICE && !dirty" role="status" class="rounded-lg bg-accent/10 p-3">
          {{ NOTICE }}
        </p>

        <SelectedBoxPanel
          :box="SELECTED"
          :kind="copy.kind"
          :tablet="copy.source.tablet"
          :can-edit="CAN_EDIT"
          :locked="LOCKED"
          :name="signName"
          :glyph="glyphOf"
          :preview-url="previewUrl"
          @pick="pick"
          @remove="remove"
          @marks="(marks) => set.setMarks(SELECTED.id, marks)"
        />

        <BoxList
          :boxes="ORDERED"
          :selected-id="SELECTED_ID"
          :name="signName"
          :glyph="glyphOf"
          @select="(id) => (SELECTED_ID = id)"
        />
        <BoxComments
          :set-id="copy.id"
          :box-id="SELECTED_ID"
          :box-name="
            SELECTED ? (SELECTED.sign ? signName(SELECTED.sign) : 'this box with no sign') : ''
          "
          :can-comment="CAN_COMMENT"
        />
        <HistoryPanel
          :set-id="copy.id"
          :version="copy.version"
          :can-revert="CAN_EDIT"
          :unsaved="dirty || saving"
          :selected-box-id="SELECTED_ID"
          :name="signName"
          @select="showChange"
          @reverted="reverted"
          @conflict="set.showConflict"
          @busy="HISTORY_BUSY = $event"
        />
      </aside>
    </div>

    <section v-if="copy" class="mt-10" aria-labelledby="reading-h">
      <h2 id="reading-h" class="text-2xl font-bold">Reading of the saved boxes</h2>
      <p class="mt-1 text-ink/80">
        {{ dirty ? 'Save to update the reading with your latest changes.' : copy.reading.summary }}
      </p>
      <p class="mt-2">
        <span class="text-ink/80">Transliteration:</span> {{ copy.reading.symbol_interpretation }}
      </p>
      <FractionCheck :analysis="READING" class="mt-6" />
      <p v-if="CAN_EDIT" class="mt-8 text-sm text-ink/80" data-testid="training-note">
        Corrected boxes may be used to train the sign reader. Admins export them with an account
        number, not a name.
      </p>
    </section>
  </main>
</template>
