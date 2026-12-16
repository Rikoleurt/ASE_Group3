<script setup>
// The tablet's versions beside its drawing: tick two to six to compare them, or to merge them
// into an edition of your own. Your copies, and those shared with you, open from here.
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { versionName } from './versions'

const MAX_COMPARE = 6

const props = defineProps({
  slug: { type: String, required: true },
  versions: { type: Array, required: true },
})
const COMPARE = defineModel('compare', { type: Array, required: true })
const router = useRouter()

const COPIES = computed(() =>
  props.versions.filter((version) => version.kind === 'copy' || version.kind === 'edition'),
)

function mergeVersions() {
  router.push({ path: `/tablets/${props.slug}/merge`, query: { v: COMPARE.value } })
}

function compareVersions() {
  router.push({ path: `/tablets/${props.slug}/compare`, query: { v: COMPARE.value } })
}
</script>

<template>
  <section class="rounded-2xl bg-card p-4" aria-labelledby="versions-h" data-testid="versions">
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <h3 id="versions-h" class="font-bold">Versions of this tablet</h3>
      <button
        type="button"
        class="cursor-pointer rounded bg-bar px-3 py-1 text-sm font-semibold hover:brightness-95 disabled:cursor-not-allowed disabled:opacity-50"
        :disabled="COMPARE.length < 2"
        data-testid="compare-versions"
        @click="compareVersions"
      >
        Compare {{ COMPARE.length >= 2 ? COMPARE.length : '' }} versions
      </button>
      <button
        type="button"
        class="cursor-pointer rounded bg-bar px-3 py-1 text-sm font-semibold hover:brightness-95 disabled:cursor-not-allowed disabled:opacity-50"
        :disabled="COMPARE.length < 2"
        data-testid="merge-versions"
        @click="mergeVersions"
      >
        Merge into an edition
      </button>
    </div>
    <p class="text-sm text-ink/80">
      Tick two to {{ MAX_COMPARE }} to see where they agree and differ, or to merge them into an
      edition of your own.
    </p>
    <ul class="mt-2">
      <li
        v-for="version in versions"
        :key="version.key"
        class="flex items-center gap-3 py-1"
        data-testid="version"
      >
        <input
          :id="`compare-${version.key}`"
          v-model="COMPARE"
          type="checkbox"
          :value="version.key"
          :disabled="!COMPARE.includes(version.key) && COMPARE.length >= MAX_COMPARE"
          class="h-4 w-4"
        />
        <label :for="`compare-${version.key}`" class="flex-1">
          {{ versionName(version) }}
          <span v-if="version.box_count != null" class="ml-1 text-sm text-ink/80"
            >· {{ version.box_count }} box{{ version.box_count === 1 ? '' : 'es' }}</span
          >
          <span v-if="version.permission && !version.mine" class="ml-1 text-sm text-ink/80"
            >· you can {{ version.permission === 'manage' ? 'manage' : version.permission }}</span
          >
        </label>
        <RouterLink
          v-if="version.key.startsWith('copy:')"
          :to="`/box-sets/${version.key.slice(5)}`"
          class="inline-flex min-h-10 items-center px-1 text-sm underline"
          >Open</RouterLink
        >
      </li>
    </ul>
    <p v-if="!COPIES.length" class="mt-1 text-sm text-ink/80">
      No corrected copies yet: yours, and those shared with you, will be listed here.
    </p>
  </section>
</template>
