import { test, expect } from '../fixtures.mjs';
import { open, idle, state, textureFrame } from '../page.mjs';

// Placing bare model files (R-VIEW-165, R-VIEW-166): a double-click opens the
// model's textures, and a drag into the view places the file with a preview.

const ZEALOT = 'protoss\\zealot\\zealot.m3';

async function showZealot(page) {
  await page.selectOption('#category-select', 'models');
  await page.fill('#search-models', ZEALOT);
  const row = page.locator('#models li').first();
  await expect(row).toBeVisible({ timeout: 30_000 });
  return row;
}

test('a double-click on a model file opens its textures', async ({ page }) => {
  test.setTimeout(120_000);
  const errors = await open(page);
  const row = await showZealot(page);
  await row.dblclick();
  await expect.poll(() => textureFrame(page) !== undefined, { timeout: 30_000 }).toBe(true);
  const frame = textureFrame(page);
  await frame.waitForFunction(() => window.hdtex && window.hdtex.entries().length > 0, null, { timeout: 30_000 });
  const entries = await frame.evaluate(() => window.hdtex.entries());
  expect(entries.length).toBeGreaterThan(0);
  // The window is on the zealot model: its entries name its texture files.
  expect(entries.some((entry) => entry.asset && entry.asset.includes('zealot'))).toBe(true);
  expect(errors).toEqual([]);
});

test('dragging a model file shows a preview; the drop places the file', async ({ page }) => {
  test.setTimeout(120_000);
  const errors = await open(page);
  await page.evaluate(() => window.scobaeditor.setGrid(false));
  const row = await showZealot(page);
  await row.hover();
  await page.mouse.down();
  const box = await page.locator('canvas#view').boundingBox();
  await page.mouse.move(box.x + 700, box.y + 450, { steps: 8 });
  await idle(page);
  await page.mouse.move(box.x + 701, box.y + 450, { steps: 2 });
  const preview = (await state(page)).dragPreview;
  expect(preview).toMatchObject({ kind: 'file', shown: true });
  expect(preview.unit).toContain('zealot.m3');
  // Negative: the preview is not a scene item yet.
  expect((await state(page)).items).toEqual([]);
  const at = await page.evaluate(([x, y]) => window.scobaeditor.groundUnder(x, y), [701, 450]);
  await page.mouse.up();
  await idle(page);
  const s = await state(page);
  expect(s.dragPreview).toBe(null);
  expect(s.items).toHaveLength(1);
  expect(s.items[0].path).toContain('zealot.m3');
  expect(s.items[0].x).toBeCloseTo(at[0], 2);
  expect(s.items[0].y).toBeCloseTo(at[1], 2);
  expect(errors).toEqual([]);
});