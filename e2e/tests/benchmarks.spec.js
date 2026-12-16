// The Benchmarks page reads the committed benchmark history: a run, its signs and tablets.
import { expect, test } from '../helpers/test.js'

test('shows a benchmark run with its signs, tablets and cost', async ({ page }) => {
  await page.goto('/benchmarks')
  await expect(page.getByRole('heading', { name: 'Benchmarks', level: 1 })).toBeVisible()
  await expect(page.getByTestId('version-select')).toBeVisible()
  await expect(page.getByTestId('meta')).not.toBeEmpty()
  await expect(page.getByRole('heading', { name: 'Every sign' })).toBeVisible()
  await expect(page.getByTestId('glyph-grid').getByRole('button').first()).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Every tablet' })).toBeVisible()
  await expect(page.getByTestId('tablet-grid')).toBeVisible()
  await expect(page.getByTestId('cost')).toBeVisible()
})

test('opens a sign from the grid in the glyph pane', async ({ page }) => {
  await page.goto('/benchmarks')
  // The unidentified signs have no sign ID, so they open nothing; pick a real sign.
  const cell = page.getByTestId('glyph-grid').locator('button[data-sign]:not([data-sign="unidentified"])').first()
  await expect(cell).toBeVisible()
  const sign = await cell.getAttribute('data-sign')
  await cell.click()
  await expect(page.getByRole('heading', { name: `Every tablet with ${sign}` })).toBeVisible()
  await expect(page.getByTestId('glyph-pane')).toBeVisible()
  await expect(page.getByTestId('glyph-pane').getByTestId('glyph-count')).toContainText(`of ${sign}`)

  await page.getByTestId('close-pane').click()
  await expect(page.getByTestId('glyph-pane')).toBeHidden()
  await expect(page.getByTestId('tablet-grid')).toBeVisible()
})
