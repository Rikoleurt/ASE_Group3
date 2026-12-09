import { describe, expect, it } from 'vitest'
import router from '../router'

describe('Router', () => {
  it('loads the page behind every route', async () => {
    // Lazy routes only fail when visited, so a route to a deleted page would otherwise go unnoticed.
    for (const route of router.getRoutes().filter((route) => !route.redirect)) {
      const page = await route.components.default()
      expect(page.default, route.path).toBeTruthy()
    }
  }, 30_000) // compiles every page on first import, which takes several seconds

  it('sends the old Tablet reading address to the demo, which now shows the reading', async () => {
    await router.push('/tablet-reading')
    expect(router.currentRoute.value.path).toBe('/tablet-demo')
  })

  it('serves the Analysis upload page', () => {
    expect(router.resolve('/analysis').name).toBe('analysis')
  })
})
