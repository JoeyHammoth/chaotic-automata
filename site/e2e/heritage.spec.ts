import { expect, test } from '@playwright/test';

test('both fits and the interval are read from the product', async ({ page }) => {
  await page.goto('/heritage.html');
  await expect(page.locator('#provenance')).toContainText('commit', { timeout: 15_000 });
  await expect(page.locator('#provenance')).not.toContainText('loading');
  await expect(page.locator('#lattice option')).toHaveCount(3);
  const rows = page.locator('#fit-table tr');
  await expect(rows).toHaveCount(3);
  await expect(page.locator('#fit-table')).toContainText('1.369');
  await expect(page.locator('#fit-table')).toContainText('-0.785');
  await expect(page.locator('#fit-claim')).toContainText('rejected');
  await expect(page.locator('#fit-caption')).toContainText('with and without a cutoff');
});

test('the collapse is drawn from the product, not recomputed', async ({ page }) => {
  await page.goto('/heritage.html');
  await expect(page.locator('#collapse-claim')).toContainText('RMS scatter', { timeout: 15_000 });
  await expect(page.locator('#collapse-claim')).toContainText('not a fit');
  await expect(page.locator('#collapse-claim')).toContainText('64², 128², 256²');
  await expect(page.locator('#collapse-claim')).toContainText('95th percentile');
  await expect(page.locator('#collapse-claim')).toContainText('do not identify one');
  await expect(page.locator('#cutoff-claim')).toContainText('exponential cutoff');
  await expect(page.locator('#cutoff-claim')).toContainText('L^2.55');
  await expect(page.locator('#cutoff-claim')).toContainText('a band 0.18 wide');
  await expect(page.locator('#cutoff-claim')).toContainText('16,337');
  await expect(page.locator('#scan-chart')).toBeVisible();
  await expect(page.locator('#scan-caption')).toContainText('flat scan');
  await expect(page.locator('#scan-caption')).toContainText('band around it');
  await expect(page.locator('#scan-chart')).toHaveAttribute('aria-label', /band around it/);
});

test('the same counts are fitted at three thresholds', async ({ page }) => {
  await page.goto('/heritage.html');
  await expect(page.locator('#threshold-claim')).toContainText('rejected', { timeout: 15_000 });
  const rows = page.locator('#threshold-table tr');
  await expect(rows).toHaveCount(9);
  await expect(page.locator('#threshold-table')).toContainText('1.316');
  await expect(page.locator('#threshold-claim')).toContainText('not an artefact of one threshold');
});

test('the page states what the original lab did', async ({ page }) => {
  await page.goto('/heritage.html');
  await expect(page.locator('#lab-note')).toContainText('sets a site to');
  await expect(page.locator('#lab-note')).toContainText('not a clean power law');
  await expect(page.locator('#provenance')).toContainText('seeds 11, 23');
});
