// The glyph pane: read a tablet, pick one of its signs and see the corpus tablets with the
// same sign. Needs the trained reader and the corpus; asserts what is shown, not counts.
import { FIXTURE } from '../helpers/fixture.js'
import { expect, signIn, test } from '../helpers/test.js'

test('lists the corpus tablets with a sign picked on an uploaded tablet', async ({ page, account }) => {
  await signIn(page, account)
  await page.goto('/analysis')
  const analysed = page.waitForResponse((response) =>
    response.url().endsWith('/api/analysis') && response.request().method() === 'POST')
  await page.locator('input[type="file"]').setInputFiles(FIXTURE)
  const result = await (await analysed).json()
  // A sign the reader named; unread signs have no occurrences to list.
  const index = result.signs.findIndex((sign) => sign.sign)
  expect(index).toBeGreaterThanOrEqual(0)

  // With the box's crop, the pane orders the corpus by likeness: POST .../occurrences/search.
  const occurrences = page.waitForResponse((response) =>
    /\/api\/glyphs\/[^/]+\/occurrences(\?|\/search)/.test(response.url()))
  await page.getByTestId('sign-box').nth(index).click()
  expect((await occurrences).status()).toBe(200)

  const pane = page.getByTestId('glyph-pane')
  await expect(pane.getByRole('heading', { name: 'Other tablets with this sign' })).toBeVisible()
  await expect(pane.getByTestId('glyph-selected-sign')).not.toBeEmpty()
  await expect(pane.getByTestId('glyph-count')).toContainText(/\d+ occurrences? of /)
  await expect(pane.getByTestId('glyph-card').first()).toBeVisible()
  await expect(pane.getByTestId('glyph-comment-form')).toBeVisible()
})
