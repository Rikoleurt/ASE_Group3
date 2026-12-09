import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TabletDemoView from '../views/TabletDemoView.vue'

let wrapper
const reading = {
  id: 'HT 13', site: 'Haghia Triada', lines: [], sections: [],
  credit: { licence: 'CC BY-NC-SA 4.0', url: 'https://creativecommons.org/licenses/by-nc-sa/4.0/', text: 'From SigLA.' },
}
const fractionSigns = {
  available: true, references: 306,
  signs: [{ position: 14, transcribed: { sign: 'A707', label: 'J' }, correct: true, image: '/tablets/HT-13/signs/14.png',
    guesses: [{ sign: 'A707', label: 'J' }, { sign: 'A708', label: 'D' }] }],
}
const predictions = [{ id: 1, label: 'object', confidence: 72.34, imageUrl: 'data:image/png;base64,crop', box: { x: 0.1, y: 0.2, w: 0.3, h: 0.4 } }]
const response = (items = predictions) => ({ ok: true, json: async () => ({ width: 1000, height: 2000, predictions: items }) })

afterEach(() => {
  wrapper?.unmount()
  vi.unstubAllGlobals()
})

// The reading's two routes answer the same way in every test; `fetch` stubs the rest.
function withReading(fetch) {
  return vi.fn(async (url, options) => {
    if (url === '/api/tablets/HT-13/reading') return { ok: true, json: async () => reading }
    if (url === '/api/tablets/HT-13/fraction-signs') return { ok: true, json: async () => fractionSigns }
    return options === undefined ? fetch(url) : fetch(url, options)
  })
}

const left = () => wrapper.get('section[aria-label="Detected signs"]')

async function render(stub = vi.fn().mockResolvedValue(response())) {
  const fetch = withReading(stub)
  vi.stubGlobal('fetch', fetch)
  wrapper = mount(TabletDemoView)
  await flushPromises()
  return stub
}

describe('HT13 demo', () => {
  it('shows the detected boxes on the left and the published reading on the right', async () => {
    const fetch = await render()
    expect(fetch).toHaveBeenCalledWith('/api/tablet-demo/ht13/predictions')
    const image = left().get('img')
    expect(image.attributes('src')).toBe('/api/tablet-demo/ht13?annotated=false')
    expect(left().classes()).toContain('md:w-1/3')
    await image.trigger('load')
    const box = wrapper.get('[data-testid="sign-box"]')
    expect([box.attributes('x'), box.attributes('y'), box.attributes('width'), box.attributes('height')].map(Number))
      .toEqual([10, 20, 30, 40].map((v) => expect.closeTo(v, 5)))
    const right = wrapper.get('[data-testid="tablet-reading"]')
    expect(right.get('h1').text()).toBe('HT 13')
    expect(right.findAll('[data-testid="fraction-sign"]')).toHaveLength(1)
    // The placeholder symbol cards are gone.
    expect(wrapper.text()).not.toContain('Learn More')
  })

  it('shows the empty prediction message below the tablet', async () => {
    await render(vi.fn().mockResolvedValue(response([])))
    await left().get('img').trigger('load')
    const status = left().get('[role="status"]')
    expect(status.text()).toBe('No detections found on HT13.')
    expect(wrapper.get('[data-testid="tablet-reading"]').text()).not.toContain('No detections found')
    expect(wrapper.findAll('[data-testid="sign-box"]')).toHaveLength(0)
  })

  it('shows inference loading separately from image loading', async () => {
    let resolve
    await render(vi.fn().mockReturnValue(new Promise((done) => { resolve = done })))
    await left().get('img').trigger('load')
    expect(left().get('[role="status"]').text()).toBe('Loading predictions…')
    expect(wrapper.text()).not.toContain('No detections found')
    resolve(response())
    await flushPromises()
    expect(left().find('[role="status"]').exists()).toBe(false)
  })

  it('allows retry after a prediction failure', async () => {
    const fetch = await render(vi.fn().mockResolvedValue({ ok: false, status: 503 }))
    expect(left().get('[role="alert"]').text()).toContain('could not be loaded')
    fetch.mockResolvedValue(response())
    await left().get('button').trigger('click')
    await flushPromises()
    expect(left().find('[role="alert"]').exists()).toBe(false)
    await left().get('img').trigger('load')
    expect(wrapper.findAll('[data-testid="sign-box"]')).toHaveLength(1)
  })

  it('handles network errors', async () => {
    await render(vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    expect(left().get('[role="alert"]').text()).toContain('Unable to reach the server')
  })

  it('shows a placeholder when the tablet image fails, and keeps the reading', async () => {
    await render()
    await left().get('img').trigger('error')
    expect(left().get('[role="alert"]').text()).toContain('issue loading the tablet image')
    expect(wrapper.find('[data-testid="sign-box"]').exists()).toBe(false)
    expect(wrapper.get('[data-testid="tablet-reading"] h1').text()).toBe('HT 13')
  })

  it('opens the other-tablets pane from a box activated with Enter', async () => {
    const named = [{ ...predictions[0], candidates: [{ sign: 'AB77', label: 'ka', roles: [], probability: 90 }] }]
    const fetch = vi.fn(async (url) => {
      if (url.includes('/occurrences')) return { ok: true, json: async () => ({ sign: 'AB77', total: 0, limit: 30, offset: 0, ranked_by: 'glyph', items: [], credit: null }) }
      if (url.includes('/annotations')) return { ok: true, json: async () => ({ items: [], next_before: null }) }
      if (url === '/api/users/me') return { ok: false, status: 401, json: async () => ({}) }
      return response(named)
    })
    await render(fetch)
    await left().get('img').trigger('load')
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
    await left().get('img').trigger('load')
    await wrapper.get('[data-testid="sign-box"]').trigger('click')
    expect(wrapper.find('[data-testid="glyph-pane"]').exists()).toBe(false)
  })

  it('colours boxes by sign role and shows the hover card, as on the Analysis page', async () => {
    const named = [{ ...predictions[0], label: 'A707', candidates: [
      { sign: 'A707', label: 'A707 (J)', roles: ['fraction'], probability: 80 },
      { sign: 'AB01', label: 'AB01 (da)', roles: ['syllabogram'], probability: 15 },
    ] }]
    const fetch = vi.fn(async (url) => (url.includes('/glyphs/characters')
      ? { ok: true, json: async () => ({ A707: 'X' }) }
      : response(named)))
    await render(fetch)
    await left().get('img').trigger('load')
    const box = wrapper.get('[data-testid="sign-box"]')
    expect(box.attributes('data-role')).toBe('fraction')
    await box.trigger('mouseenter')
    const card = wrapper.get('[data-testid="sign-card"]')
    expect(card.text()).toContain('J')
    expect(card.get('[data-testid="sign-glyph"]').text()).toBe('X')
    expect(card.text()).toContain('AB01 (da) (15%)')
  })

  it('points the other-tablets pane at the last choice: a fraction sign of the reading or a box', async () => {
    const named = [{ ...predictions[0], candidates: [{ sign: 'AB77', label: 'ka', roles: [], probability: 90 }] }]
    const fetch = await render(vi.fn(async (url) => {
      if (url.includes('/occurrences')) return { ok: true, json: async () => ({ sign: 'AB77', total: 0, limit: 30, offset: 0, ranked_by: 'glyph', items: [], credit: null }) }
      if (url.includes('/annotations')) return { ok: true, json: async () => ({ items: [], next_before: null }) }
      if (url === '/api/users/me') return { ok: false, status: 401, json: async () => ({}) }
      return response(named)
    }))
    await left().get('img').trigger('load')
    const box = wrapper.get('[data-testid="sign-box"]')
    const find = wrapper.get('[data-testid="fraction-sign"] button')

    await find.trigger('click')
    await flushPromises()
    expect(find.attributes('aria-pressed')).toBe('true')
    expect(box.attributes('aria-pressed')).toBe('false')
    expect(fetch.mock.calls.some(([url]) => url === '/api/glyphs/A707/occurrences?limit=30&offset=0&ref_tablet=HT-13&ref_position=14')).toBe(true)
    expect(wrapper.findAll('[data-testid="glyph-tab"]').map((tab) => tab.text())).toEqual(['A707 (J)', 'A708 (D)'])

    await box.trigger('click')
    await flushPromises()
    expect(box.attributes('aria-pressed')).toBe('true')
    expect(find.attributes('aria-pressed')).toBe('false')
    expect(fetch.mock.calls.some(([url]) => url === '/api/glyphs/AB77/occurrences?limit=30&offset=0')).toBe(true)
  })
})
