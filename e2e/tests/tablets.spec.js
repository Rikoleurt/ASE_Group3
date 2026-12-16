// The Tablets page with the real corpus: open a tablet, switch between the scholars' and
// the model's boxes, bookmark it, search by sign sequence and start correcting its boxes.
// Asserts what is shown, not corpus counts, which change when the corpus is updated.
import { expect, signIn, test } from '../helpers/test.js'

test('shows a tablet with the scholars\' boxes to a visitor, and the model\'s boxes after a login', async ({ page, account }) => {
  await page.goto('/tablets/HT-13')
  await expect(page.getByRole('heading', { name: 'HT 13', level: 2 })).toBeVisible()
  await expect(page.getByTestId('sign-box').first()).toBeVisible()
  await expect(page.getByTestId('source-scholar')).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByRole('link', { name: 'Log in to correct the boxes' })).toBeVisible()

  // Reading with the model is for logged-in readers.
  await page.getByTestId('source-model').click()
  await expect(page).toHaveURL(/\/tablets\/HT-13\?boxes=model$/)
  await expect(page.getByRole('alert')).toHaveText('Please log in.')

  // The model reads the tablet on the server; the first reading can take half a minute.
  await signIn(page, account)
  const read = page.waitForResponse((response) =>
    response.url().includes('/api/tablets/HT-13/boxes?source=model'))
  await page.goto('/tablets/HT-13?boxes=model')
  expect((await read).status()).toBe(200)
  await expect(page.getByTestId('source-model')).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByTestId('sign-box').first()).toBeVisible()
})

test('lists the tablets and opens one from the list', async ({ page }) => {
  await page.goto('/tablets')
  const list = page.getByTestId('tablet-list')
  await expect(list.getByRole('button').first()).toBeVisible()
  await page.getByRole('searchbox').fill('HT 13')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await list.getByRole('button', { name: /^HT 13\b/ }).first().click()
  await expect(page).toHaveURL(/\/tablets\/HT-13$/)
  await expect(page.getByTestId('sign-box').first()).toBeVisible()
})

test('finds a sign sequence and opens a tablet with the signs highlighted', async ({ page }) => {
  await page.goto('/tablets')
  await page.getByTestId('search-sequence').click()
  await page.getByRole('searchbox').fill('KU-RO')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page.getByTestId('sequence-count')).toBeVisible()
  const results = page.getByTestId('sequence-results').getByRole('button')
  await expect(results.first()).toBeVisible()

  await results.first().click()
  await expect(page).toHaveURL(/\/tablets\/[^?]+\?hl=[\d,]+$/)
  await expect(page.locator('[data-testid="sign-box"].found').first()).toBeVisible()
})

test('bookmarks a tablet and starts a corrected copy of its boxes', async ({ page, account }) => {
  await signIn(page, account)
  await page.goto('/tablets/HT-13')
  await expect(page.getByTestId('sign-box').first()).toBeVisible()

  const bookmark = page.getByTestId('bookmark')
  await expect(bookmark).toHaveAttribute('aria-label', 'Bookmark this tablet')
  await bookmark.click()
  await expect(bookmark).toHaveAttribute('aria-label', /Remove/)
  await page.reload()
  await expect(page.getByTestId('bookmark')).toHaveAttribute('aria-label', /Remove/)

  await page.getByTestId('correct-boxes').click()
  await expect(page).toHaveURL(/\/box-sets\/\d+$/)
  await expect(page.getByTestId('box-row').first()).toBeVisible()

  // The copy is listed with the tablet's versions and opens again from there.
  const copy = page.url()
  await page.goto('/tablets/HT-13')
  await page.getByTestId('versions').getByRole('link', { name: 'Open' }).click()
  await expect(page).toHaveURL(copy)
})
