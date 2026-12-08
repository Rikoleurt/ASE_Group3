import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import AnalysisView from '../views/AnalysisView.vue'
import ConfidenceSlider from '../components/analysis/ConfidenceSlider.vue'
import ExportButton from '../components/analysis/ExportButton.vue'
import {
  drawAnnotated,
  exportJson,
  exportName,
  layout,
  MIN_WIDTH,
  visibleSigns,
} from '../components/analysis/analysisExport.js'
import { analysis, mismatch, signs } from './analysisFixture.js'

// Fixture confidences: 90 for every sign except 74 (sign 2) and 61 (sign 7).
const withCrop = {
  ...analysis,
  signs: signs.map((sign) => ({ ...sign, crop: 'data:image/png;base64,PIXELS' })),
}

let wrapper

afterEach(() => {
  wrapper?.unmount()
  wrapper = undefined
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

function readBlob(blob) {
  return new Promise((resolve) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result)
    reader.readAsText(blob)
  })
}

/** A canvas context that records every call as [name, ...arguments]. */
function recordingContext(charWidth = 6) {
  const calls = []
  const ctx = new Proxy(
    { measureText: (text) => ({ width: text.length * charWidth }) },
    {
      get: (target, name) => target[name] ?? ((...args) => calls.push([name, ...args])),
      set: (target, name, value) => {
        calls.push([`set ${String(name)}`, value])
        target[name] = value
        return true
      },
    },
  )
  return { ctx, calls }
}

describe('confidence filter and export helpers', () => {
  it('keeps the signs at or above the threshold', () => {
    expect(visibleSigns(signs, 0)).toHaveLength(8)
    expect(visibleSigns(signs, 75).map((sign) => sign.id)).toEqual([1, 3, 4, 5, 6, 8])
    expect(visibleSigns(signs, 90)).toHaveLength(6)
    expect(visibleSigns(signs, 100)).toEqual([])
  })

  it('exports the visible signs without their pixel crops, and records the threshold', () => {
    const result = exportJson(withCrop, 75)
    expect(result.confidence_threshold).toBe(75)
    expect(result.signs.map((sign) => sign.id)).toEqual([1, 3, 4, 5, 6, 8])
    expect(JSON.stringify(result)).not.toContain('PIXELS')
    expect(result.formulas).toEqual(analysis.formulas)
    expect(result.summary).toBe(analysis.summary)
  })

  it('names the file after the upload', () => {
    expect(exportName('tablet.png', 'json')).toBe('tablet-analysis.json')
    expect(exportName('HT 13.final.jpeg', 'png')).toBe('HT 13.final-analysis.png')
    expect(exportName('', 'png')).toBe('tablet-analysis.png')
  })

  it('draws the image, one box per visible sign, the formula, the legend and the steps', () => {
    const { ctx, calls } = recordingContext()
    const image = {}
    drawAnnotated(ctx, image, {
      width: 1000,
      height: 2000,
      signs: visibleSigns(signs, 75),
      formulas: [mismatch],
    })

    const names = calls.map(([name]) => name)
    expect(calls.find(([name]) => name === 'drawImage').slice(1)).toEqual([image, 0, 0, 1000, 2000])
    // 6 sign boxes + 1 formula box, plus the legend swatches (5 roles) drawn as filled rects.
    expect(names.filter((name) => name === 'strokeRect')).toHaveLength(7)
    expect(names).toContain('setLineDash')
    const text = calls.filter(([name]) => name === 'fillText').map(([, line]) => line)
    expect(text).toContain('Syllable')
    expect(text).toContain('KU-RO (total)')
    expect(text).toContain('The fractions do not balance')
    expect(text).toContain('The fractions are off by 1/2')
    // The dashed formula box comes first: its box padded by a quarter of the 20 px unit.
    expect(calls.find(([name]) => name === 'strokeRect').slice(1)).toEqual([95, 195, 310, 970])
  })

  it('makes room for the footer below the tablet', () => {
    const size = layout(recordingContext().ctx, 1000, 2000, [mismatch])
    expect(size.width).toBe(1000)
    expect(size.height).toBeGreaterThan(2000)
    expect(layout(recordingContext().ctx, 1000, 2000, []).height).toBeLessThan(size.height)
  })

  it('widens the canvas for a narrow tablet and centres the image on it', () => {
    const { ctx, calls } = recordingContext()
    const size = layout(ctx, 300, 600, [mismatch])
    expect(size.width).toBe(MIN_WIDTH)
    expect(size.left).toBe((MIN_WIDTH - 300) / 2)

    drawAnnotated(ctx, {}, { width: 300, height: 600, signs, formulas: [mismatch] })
    expect(calls.find(([name]) => name === 'drawImage').slice(2)).toEqual([210, 0, 300, 600])
  })

  it('wraps a long equation step instead of cutting it off', () => {
    const step = Array.from({ length: 60 }, (_, index) => `term${index}`).join(' + ')
    const formula = { ...mismatch, steps: [step] }
    const { ctx, calls } = recordingContext()
    const size = layout(ctx, 1000, 2000, [formula])

    const wrapped = size.text.filter(({ text }) => text.includes('term'))
    expect(wrapped.length).toBeGreaterThan(1)
    expect(wrapped.map(({ text }) => text).join(' ')).toBe(step)
    expect(Math.max(...wrapped.map(({ text }) => text.length * 6))).toBeLessThanOrEqual(
      1000 - 2 * size.unit,
    )
    // Every wrapped line is drawn, and the canvas is tall enough for the last one.
    drawAnnotated(ctx, {}, { width: 1000, height: 2000, signs: [], formulas: [formula] })
    const drawn = calls.filter(([name]) => name === 'fillText')
    expect(drawn.map(([, line]) => line)).toEqual(
      expect.arrayContaining(wrapped.map(({ text }) => text)),
    )
    expect(Math.max(...drawn.map(([, , , y]) => y))).toBeLessThan(size.height)
  })

  it('wraps the legend onto more rows when the labels are wide', () => {
    const { ctx } = recordingContext(60)
    const size = layout(ctx, 1000, 2000, [])
    expect(Math.max(...size.legend.map(({ row }) => row))).toBeGreaterThan(0)
    for (const { x, label } of size.legend) {
      expect(x + size.unit * 1.4 + label.length * 60).toBeLessThanOrEqual(size.width)
    }
  })
})

describe('confidence slider', () => {
  it('emits the new threshold as a number and shows how many signs remain', async () => {
    wrapper = mount(ConfidenceSlider, { props: { modelValue: 0, shown: 8, total: 8 } })
    expect(wrapper.get('[data-testid="confidence-count"]').text()).toBe('8 of 8 signs shown')

    await wrapper.get('input[type="range"]').setValue('80')
    expect(wrapper.emitted('update:modelValue')).toEqual([[80]])

    await wrapper.setProps({ modelValue: 80, shown: 6 })
    expect(wrapper.text()).toContain('80%')
    expect(wrapper.get('[data-testid="confidence-count"]').text()).toBe('6 of 8 signs shown')
  })
})

describe('export button', () => {
  let saved

  beforeEach(() => {
    saved = []
    let url = 0
    URL.createObjectURL = vi.fn((blob) => {
      saved.push({ blob })
      return `blob:${url++}`
    })
    URL.revokeObjectURL = vi.fn()
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function () {
      saved.at(-1).filename = this.download
    })
  })

  it('downloads the result as JSON, limited to the threshold', async () => {
    wrapper = mount(ExportButton, {
      props: { analysis: withCrop, threshold: 80, filename: 'tablet.png' },
    })
    await wrapper
      .findAll('button')
      .find((button) => button.text() === 'Export JSON')
      .trigger('click')

    expect(saved).toHaveLength(1)
    expect(saved[0].filename).toBe('tablet-analysis.json')
    expect(saved[0].blob.type).toBe('application/json')
    const exported = JSON.parse(await readBlob(saved[0].blob))
    expect(exported.confidence_threshold).toBe(80)
    expect(exported.signs).toHaveLength(6)
    expect(exported.signs[0]).not.toHaveProperty('crop')
  })

  it('downloads a PNG drawn from the tablet image', async () => {
    const { ctx, calls } = recordingContext()
    vi.stubGlobal(
      'Image',
      class {
        naturalWidth = 500
        naturalHeight = 1000
        set src(value) {
          this.url = value
          queueMicrotask(() => this.onload())
        }
      },
    )
    const canvases = []
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation(function () {
      canvases.push(this)
      return ctx
    })
    vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done) =>
      done(new Blob(['png'], { type: 'image/png' })),
    )
    wrapper = mount(ExportButton, {
      props: { analysis, threshold: 0, imageUrl: 'blob:tablet', filename: 'tablet.png' },
    })
    await wrapper
      .findAll('button')
      .find((button) => button.text() === 'Export PNG')
      .trigger('click')
    await flushPromises()

    expect(canvases[0].width).toBe(MIN_WIDTH)
    expect(canvases[0].height).toBe(layout(ctx, 500, 1000, analysis.formulas).height)
    expect(calls.filter(([name]) => name === 'strokeRect')).toHaveLength(signs.length + 1)
    expect(saved[0].filename).toBe('tablet-analysis.png')
    expect(saved[0].blob.type).toBe('image/png')
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })

  it('says so when the tablet image cannot be loaded', async () => {
    vi.stubGlobal(
      'Image',
      class {
        set src(value) {
          this.url = value
          queueMicrotask(() => this.onerror())
        }
      },
    )
    wrapper = mount(ExportButton, {
      props: { analysis, imageUrl: 'blob:gone', filename: 'tablet.png' },
    })
    await wrapper
      .findAll('button')
      .find((button) => button.text() === 'Export PNG')
      .trigger('click')
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toBe('The tablet image could not be loaded.')
    expect(saved).toHaveLength(0)
  })
})

describe('analysis page', () => {
  async function openResult() {
    URL.createObjectURL = vi.fn(() => 'blob:preview')
    URL.revokeObjectURL = vi.fn()
    vi.stubGlobal(
      'fetch',
      vi.fn((url) =>
        Promise.resolve(
          url === '/api/users/me'
            ? { ok: true, json: async () => ({ user: { id: 1 }, csrf_token: 'csrf' }) }
            : { ok: true, json: async () => analysis },
        ),
      ),
    )
    wrapper = mount(AnalysisView)
    const input = wrapper.get('input[type="file"]')
    Object.defineProperty(input.element, 'files', {
      value: [new File(['png'], 'tablet.png', { type: 'image/png' })],
    })
    await input.trigger('change')
    await flushPromises()
  }

  it('hides the boxes below the slider and brings them back', async () => {
    await openResult()
    const boxes = () => wrapper.findAll('[data-testid="sign-box"]')
    expect(boxes()).toHaveLength(8)
    expect(wrapper.get('[data-testid="confidence-count"]').text()).toBe('8 of 8 signs shown')

    await wrapper.get('#confidence-threshold').setValue('80')
    expect(boxes()).toHaveLength(6)
    expect(wrapper.get('[data-testid="confidence-count"]').text()).toBe('6 of 8 signs shown')
    // The fraction check still works from the full result.
    expect(wrapper.find('[data-testid="formula-box"]').exists()).toBe(true)

    await wrapper.get('#confidence-threshold').setValue('0')
    expect(boxes()).toHaveLength(8)
  })

  it('starts the next result with every box shown', async () => {
    await openResult()
    await wrapper.get('#confidence-threshold').setValue('95')
    expect(wrapper.findAll('[data-testid="sign-box"]')).toHaveLength(0)

    await wrapper
      .findAll('button')
      .find((button) => button.text() === 'Analyze another image')
      .trigger('click')
    const input = wrapper.get('input[type="file"]')
    Object.defineProperty(input.element, 'files', {
      value: [new File(['png'], 'again.png', { type: 'image/png' })],
    })
    await input.trigger('change')
    await flushPromises()

    expect(wrapper.get('#confidence-threshold').element.value).toBe('0')
    expect(wrapper.findAll('[data-testid="sign-box"]')).toHaveLength(8)
  })

  it('offers both exports next to the slider', async () => {
    await openResult()
    const labels = wrapper.findAll('button').map((button) => button.text())
    expect(labels).toEqual(expect.arrayContaining(['Export JSON', 'Export PNG']))
  })
})
