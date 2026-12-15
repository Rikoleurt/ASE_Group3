// The copy editor with the real backend: mark a box, save, reload, find the change in the
// history and revert it. Started from HT 13's scholars' boxes.
import { expect, signIn, test } from '../helpers/test.js'

test.beforeEach(async ({ page, account }) => {
  await signIn(page, account)
  await page.goto('/tablets/HT-13')
  await page.getByTestId('correct-boxes').click()
  await expect(page).toHaveURL(/\/box-sets\/\d+$/)
  await expect(page.getByTestId('box-row').first()).toBeVisible()
  await expect(page.getByTestId('save-state')).toHaveText('All changes saved')
})

test('saves an edit, keeps it after a reload and reverts it from the history', async ({ page }) => {
  await page.getByTestId('box-row').first().click()
  const selected = page.getByTestId('selected-panel')
  await expect(selected).toBeVisible()
  await selected.getByText('Uncertain', { exact: true }).click()
  await expect(page.getByTestId('save-state')).toHaveText('1 unsaved change')

  const saved = page.waitForResponse((response) =>
    /\/api\/box-sets\/\d+$/.test(response.url()) && response.request().method() === 'PATCH')
  await page.getByTestId('save').click()
  expect((await saved).status()).toBe(200)
  await expect(page.getByTestId('save-state')).toHaveText('All changes saved')

  await page.reload()
  const history = page.getByTestId('history-panel')
  const change = history.getByTestId('history-change').first()
  await expect(change).toContainText(': uncertain')
  await page.getByTestId('box-row').first().click()
  await expect(page.getByTestId('certainty-uncertain')).toBeChecked()

  await history.getByTestId('history-undo').first().click()
  await expect(history.getByTestId('history-change')).toHaveCount(2)
  await page.reload()
  await page.getByTestId('box-row').first().click()
  await expect(page.getByTestId('certainty-uncertain')).not.toBeChecked()
})

test('undoes an unsaved edit without saving anything', async ({ page }) => {
  await page.getByTestId('box-row').first().click()
  await page.getByTestId('selected-panel').getByText('Uncertain', { exact: true }).click()
  await expect(page.getByTestId('save-state')).toHaveText('1 unsaved change')
  await page.getByTestId('undo').click()
  await expect(page.getByTestId('save-state')).toHaveText('All changes saved')
  await expect(page.getByTestId('history-panel')).toContainText('No changes saved yet.')
})
