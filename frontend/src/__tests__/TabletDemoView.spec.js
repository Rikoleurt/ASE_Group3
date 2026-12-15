import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TabletDemoView from '../views/TabletDemoView.vue'

let wrapper
const predictions = [{ id: 1, label: 'object', confidence: 72.34, imageUrl: 'data:image/png;base64,crop', box: { x: 0.1, y: 0.2, w: 0.3, h: 0.4 } }]
const response = (items = predictions) => ({ ok: true, json: async () => ({ width: 1000, height: 2000, predictions: items }) })

afterEach(() => {
  wrapper?.unmount()
  vi.unstubAllGlobals()
})

const reading = {
  id: 'HT 13',
  site: 'Haghia Triada',
  period: 'LM IB',
  scribe: 'HT Scribe 8',
  url: 'https://lineara.eu/documents/HT-13/',
  lines: [
    { number: 2, tokens: [
      { kind: 'sign', text: 're' }, { kind: 'sign', text: 'za' }, { kind: 'number', text: '5' },
      { kind: 'damage', text: '[ ]' }, { kind: 'fraction', text: 'J', value: '1/2' },
    ] },
    { number: 8, tokens: [{ kind: 'sign', text: 'ku' }, { kind: 'sign', text: 'ro' }, { kind: 'number', text: '130' }] },
  ],
  sections: [{
    entries: [
      { line: 2, word: 're-za', quantity: { value: '11/2', damaged: true } },
      { line: 4, word: 'te-ki', quantity: { value: '251/2', damaged: false } },
    ],
    total: { line: 8, marker: 'ku-ro', quantity: { integer: 130, value: '261/2' } },
    integer_sum: 130,
    entries_value: '131',
    residual: '-1/2',
    verdict: 'OVERFULL',
    means: 'Entries exceed an intact total; a break cannot subtract.',
  }],
  upstream_arithmetic: { status: 'balances', detail: 'integers balance 130 = 130' },
  credit: { licence: 'CC BY-NC-SA 4.0', url: 'https://creativecommons.org/licenses/by-nc-sa/4.0/', text: 'From SigLA.' },
}

const fractionSigns = {
  available: true,
  references: 306,
  signs: [
    { position: 9, transcribed: { label: 'J' }, correct: true, image: '/tablets/HT-13/signs/9.png',
      guesses: [{ label: 'J' }, { label: 'D' }, { label: 'B' }] },
    { position: 14, transcribed: { label: 'J' }, correct: false, image: '/tablets/HT-13/signs/14.png',
      guesses: [{ label: 'D' }, { label: 'J' }] },
  ],
}

function api({ predict = () => response(), readingOk = true, fractions = fractionSigns } = {}) {
  return vi.fn(async (url) => {
    if (url === '/api/tablet-demo/ht13/predictions') return predict()
    if (url === '/api/tablets/HT-13/reading') return readingOk ? { ok: true, json: async () => reading } : { ok: false, status: 503 }
    if (url === '/api/tablets/HT-13/fraction-signs') return { ok: true, json: async () => fractions }
    if (url.startsWith('/api/glyphs/characters?')) return { ok: true, json: async () => ({ A707: 'X' }) }
    if (url.includes('/occurrences?')) return { ok: true, json: async () => ({ total: 0, items: [] }) }
    if (url.includes('/annotations')) return { ok: true, json: async () => ({ items: [], next_before: null }) }
    if (url === '/api/users/me') return { ok: false, status: 401 }
    throw new Error(`unexpected ${url}`)
  })
}

async function render(options) {
  const fetch = api(options)
  vi.stubGlobal('fetch', fetch)
  wrapper = mount(TabletDemoView)
  await flushPromises()
  return fetch
}

describe('HT13 demo', () => {
  it('requests one prediction and shows its boxes beside the published reading', async () => {
    const fetch = await render()
    expect(fetch).toHaveBeenCalledWith('/api/tablet-demo/ht13/predictions')
    const image = wrapper.get('img')
    expect(image.attributes('src')).toBe('/api/tablet-demo/ht13?annotated=false')
    expect(wrapper.get('main > section').classes()).toContain('md:w-1/3')
    await image.trigger('load')
    const box = wrapper.get('[data-testid="sign-box"]')
    expect([box.attributes('x'), box.attributes('y'), box.attributes('width'), box.attributes('height')].map(Number))
      .toEqual([10, 20, 30, 40].map((v) => expect.closeTo(v, 5)))
    const right = wrapper.findAll('main > section')[1]
    expect(fetch.mock.calls.filter(([url]) => url.endsWith('/predictions'))).toHaveLength(1)
    expect(right.get('#transcription-title').text()).toBe('Transcription')
    expect(right.get('[data-testid="verdict"]').text()).toContain('Does not balance')
  })

  it('shows the empty prediction message below the tablet and preserves the right panel', async () => {
    await render({ predict: () => response([]) })
    await wrapper.get('img').trigger('load')
    const [left, right] = wrapper.findAll('main > section')
    const status = left.get('[role="status"]')
    expect(status.text()).toBe('No detections found on HT13.')
    expect(status.element.previousElementSibling.contains(left.get('img').element)).toBe(true)
    expect(right.text()).not.toContain('No detections found')
    expect(wrapper.findAll('[data-testid="sign-box"]')).toHaveLength(0)
    expect(right.get('h1').text()).toBe('HT 13')
  })

  it('shows inference loading separately from image loading', async () => {
    let resolve
    await render({ predict: () => new Promise((done) => { resolve = done }) })
    await wrapper.get('img').trigger('load')
    expect(wrapper.get('[role="status"]').text()).toBe('Loading predictions…')
    expect(wrapper.text()).not.toContain('No detections found')
    resolve(response())
    await flushPromises()
    expect(wrapper.find('[role="status"]').exists()).toBe(false)
  })

  it('allows retry after a prediction failure', async () => {
    const predict = vi.fn().mockResolvedValueOnce({ ok: false, status: 503 }).mockResolvedValue(response())
    const fetch = await render({ predict })
    expect(wrapper.get('[role="alert"]').text()).toContain('could not be loaded')
    expect(wrapper.get('#transcription-title').exists()).toBe(true)
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    expect(predict).toHaveBeenCalledTimes(2)
    expect(fetch.mock.calls.filter(([url]) => url.endsWith('/reading'))).toHaveLength(1)
    await wrapper.get('img').trigger('load')
    expect(wrapper.findAll('[data-testid="sign-box"]')).toHaveLength(1)
  })

  it('handles network errors', async () => {
    await render({ predict: vi.fn().mockRejectedValue(new TypeError('Failed to fetch')) })
    expect(wrapper.get('[role="alert"]').text()).toContain('Unable to reach the server')
  })

  it('keeps the reading visible if the tablet image fails', async () => {
    await render()
    await wrapper.get('img').trigger('error')
    expect(wrapper.get('[role="alert"]').text()).toContain('issue loading the tablet image')
    expect(wrapper.find('[data-testid="sign-box"]').exists()).toBe(false)
    expect(wrapper.get('#transcription-title').text()).toBe('Transcription')
  })

  it('opens the other-tablets pane from a box activated with Enter', async () => {
    const named = [{ ...predictions[0], candidates: [{ sign: 'AB77', label: 'ka', roles: [], probability: 90 }] }]
    const fetch = await render({ predict: () => response(named) })
    await wrapper.get('img').trigger('load')
    expect(wrapper.find('[data-testid="glyph-pane"]').exists()).toBe(false)
    const box = wrapper.get('[data-testid="sign-box"]')
    expect(box.attributes('role')).toBe('button')
    await box.trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(box.attributes('aria-pressed')).toBe('true')
    expect(wrapper.get('[data-testid="glyph-pane"]').exists()).toBe(true)
    // Logged out here, so the crop is not uploaded: corpus order.
    expect(fetch.mock.calls.some(([url]) => url === '/api/glyphs/AB77/occurrences?limit=30&offset=0')).toBe(true)
    expect(fetch.mock.calls.some(([url]) => url.includes('/search'))).toBe(false)
  })

  it('does not open the pane for a box the reader could not name', async () => {
    await render()
    await wrapper.get('img').trigger('load')
    await wrapper.get('[data-testid="sign-box"]').trigger('click')
    expect(wrapper.find('[data-testid="glyph-pane"]').exists()).toBe(false)
  })

  it('colours boxes by sign role and shows the hover card, as on the Analysis page', async () => {
    const named = [{ ...predictions[0], label: 'A707', candidates: [
      { sign: 'A707', label: 'A707 (J)', roles: ['fraction'], probability: 80 },
      { sign: 'AB01', label: 'AB01 (da)', roles: ['syllabogram'], probability: 15 },
    ] }]
    await render({ predict: () => response(named) })
    await wrapper.get('img').trigger('load')
    const box = wrapper.get('[data-testid="sign-box"]')
    expect(box.attributes('data-role')).toBe('fraction')
    await box.trigger('mouseenter')
    const card = wrapper.get('[data-testid="sign-card"]')
    expect(card.text()).toContain('J')
    expect(card.get('[data-testid="sign-glyph"]').text()).toBe('X')
    expect(card.text()).toContain('AB01 (da) (15%)')
  })
})

describe('Tablet reading', () => {
  it('shows the transcription with numbers, fractions and breaks', async () => {
    const fetch = await render()
    expect(fetch).toHaveBeenCalledWith('/api/tablets/HT-13/reading')
    expect(wrapper.get('h1').text()).toBe('HT 13')
    expect(wrapper.text()).toContain('Haghia Triada · LM IB · HT Scribe 8')
    const lines = wrapper.findAll('[data-testid="line"]')
    const tokens = lines[0].findAll('span span').map((t) => t.text())
    expect(tokens).toEqual(['re', 'za', '5', '[ ]', 'J'])
    expect(lines[0].find('[title="J = ½"]').exists()).toBe(true)
  })

  it('explains the arithmetic check, including what the integer-only check misses', async () => {
    await render()
    expect(wrapper.text()).toContain('The entries add up to 131; the scribe\'s total is 130½.')
    expect(wrapper.get('[data-testid="verdict"]').text()).toBe('Does not balance (off by −½)')
    expect(wrapper.text()).toContain('Line 2 is broken')
    expect(wrapper.text()).toContain('it checks whole numbers only')
    expect(wrapper.text()).toContain('5½ (broken)')
  })

  it('shows shape matches against the transcription', async () => {
    await render()
    const signs = wrapper.findAll('[data-testid="fraction-sign"]')
    expect(signs).toHaveLength(2)
    expect(signs[0].get('img').attributes('src')).toBe('/api/tablets/HT-13/signs/9.png')
    expect(signs[0].text()).toContain('Best match: J')
    expect(signs[0].text()).toContain('✓ matches transcription (J)')
    expect(signs[1].text()).toContain('✗ differs from transcription (J)')
    expect(wrapper.text()).toContain('306 drawings')
  })

  it('explains how to enable shape matching when drawings are not downloaded', async () => {
    await render({ fractions: { available: false, references: 0, signs: [] } })
    expect(wrapper.text()).toContain('python -m la.cli images')
    expect(wrapper.findAll('[data-testid="fraction-sign"]')).toHaveLength(0)
  })

  it('reports a backend that cannot read the tablet', async () => {
    await render({ readingOk: false })
    await wrapper.get('img').trigger('load')
    expect(wrapper.findAll('[data-testid="sign-box"]')).toHaveLength(1)
    expect(wrapper.get('[role="alert"]').text()).toContain('could not be loaded')
    expect(wrapper.find('[data-testid="verdict"]').exists()).toBe(false)
  })

  it('finds a fraction sign on other tablets, ordered by its own drawing', async () => {
    const withIds = {
      ...fractionSigns,
      signs: fractionSigns.signs.map((sign) => ({
        ...sign, transcribed: { sign: 'A707', label: 'J' },
        guesses: sign.guesses.map((guess) => ({ ...guess, sign: guess.label === 'J' ? 'A707' : `A70${guess.label}` })),
      })),
    }
    const named = [{ ...predictions[0], candidates: [{ sign: 'AB77', label: 'ka' }] }]
    const fetch = await render({ fractions: withIds, predict: () => response(named) })
    await wrapper.get('img').trigger('load')
    expect(wrapper.find('[data-testid="glyph-pane"]').exists()).toBe(false)
    await wrapper.findAll('[data-testid="fraction-sign"] button')[1].trigger('click')
    await flushPromises()
    expect(fetch.mock.calls.map(([url]) => url)).toContain('/api/glyphs/A707/occurrences?limit=30&offset=0&ref_tablet=HT-13&ref_position=14')
    expect(wrapper.findAll('[data-testid="glyph-tab"]').map((tab) => tab.attributes('id')))
      .toEqual(['glyph-tab-A707', 'glyph-tab-A70D'])
    await wrapper.get('[data-testid="sign-box"]').trigger('click')
    await flushPromises()
    expect(fetch.mock.calls.map(([url]) => url)).toContain('/api/glyphs/AB77/occurrences?limit=30&offset=0')
    expect(wrapper.findAll('[data-testid="glyph-pane"]')).toHaveLength(1)
    expect(wrapper.findAll('[data-testid="fraction-sign"] button')[1].attributes('aria-pressed')).toBe('false')
  })

  it('offers no sign search when the signs have no IDs', async () => {
    await render()
    expect(wrapper.find('[data-testid="fraction-sign"] button').exists()).toBe(false)
  })
})
