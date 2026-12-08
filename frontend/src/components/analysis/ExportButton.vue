<script setup>
// Downloads the result as JSON, or as a PNG of the tablet with the boxes, legend and
// equation drawn on it. Both respect the confidence threshold.
import { ref } from 'vue'
import {
  download,
  drawAnnotated,
  exportJson,
  exportName,
  layout,
  visibleSigns,
} from './analysisExport.js'

const props = defineProps({
  analysis: { type: Object, required: true },
  threshold: { type: Number, default: 0 },
  imageUrl: { type: String, default: '' },
  filename: { type: String, default: '' },
})

const ERROR = ref('')

function exportAsJson() {
  ERROR.value = ''
  const text = JSON.stringify(exportJson(props.analysis, props.threshold), null, 2)
  download(new Blob([text], { type: 'application/json' }), exportName(props.filename, 'json'))
}

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const image = new Image()
    image.onload = () => resolve(image)
    image.onerror = () => reject(new Error('The tablet image could not be loaded.'))
    image.src = url
  })
}

async function exportAsPng() {
  ERROR.value = ''
  try {
    const image = await loadImage(props.imageUrl)
    const width = image.naturalWidth || props.analysis.width
    const height = image.naturalHeight || props.analysis.height
    const formulas = props.analysis.formulas ?? []
    const canvas = document.createElement('canvas')
    const size = layout(canvas.getContext('2d'), width, height, formulas)
    canvas.width = size.width
    canvas.height = size.height
    drawAnnotated(canvas.getContext('2d'), image, {
      width,
      height,
      signs: visibleSigns(props.analysis.signs, props.threshold),
      formulas,
    })
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'))
    if (!blob) throw new Error('The PNG could not be created.')
    download(blob, exportName(props.filename, 'png'))
  } catch (error) {
    ERROR.value = error.message
  }
}
</script>

<template>
  <div class="mt-6">
    <div class="flex flex-wrap justify-center gap-3">
      <button
        type="button"
        class="cursor-pointer rounded bg-bar px-6 py-1.5 hover:brightness-95"
        @click="exportAsJson"
      >
        Export JSON
      </button>
      <button
        type="button"
        class="cursor-pointer rounded bg-bar px-6 py-1.5 hover:brightness-95"
        @click="exportAsPng"
      >
        Export PNG
      </button>
    </div>
    <p v-if="ERROR" role="alert" class="mt-2 text-center text-conf-low">{{ ERROR }}</p>
  </div>
</template>
