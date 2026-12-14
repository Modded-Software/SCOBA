import { test, expect } from '../fixtures.mjs';
import { open } from '../page.mjs';

// Model thumbnails in the models list (R-VIEW-166): each file row draws its
// model offscreen into a small picture, lazily when the row scrolls into view.

test('a model file row shows a rendered thumbnail of the model', async ({ page }) => {
  test.setTimeout(120_000);
  const errors = await open(page);
  await page.selectOption('#category-select', 'models');
  await page.fill('#search-models', 'protoss\\zealot\\zealot.m3');
  const row = page.locator('#models li').first();
  await expect(row).toBeVisible({ timeout: 30_000 });
  const img = row.locator('img.thumb');
  // The thumbnail is drawn in the page: a data URL, not the icon route, and the empty box is gone.
  await expect.poll(() => img.getAttribute('src'), { timeout: 60_000 }).toMatch(/^data:image\//);
  await expect(img).not.toHaveClass(/none/);
  const size = await img.evaluate((el) => ({ w: el.naturalWidth, h: el.naturalHeight }));
  expect(size.w).toBeGreaterThan(0);
  expect(size.h).toBeGreaterThan(0);
  // It has drawn pixels: not a blank frame.
  const drawn = await img.evaluate((el) => {
    const canvas = document.createElement('canvas');
    canvas.width = el.naturalWidth;
    canvas.height = el.naturalHeight;
    const context = canvas.getContext('2d');
    context.drawImage(el, 0, 0);
    const data = context.getImageData(0, 0, canvas.width, canvas.height).data;
    let lit = 0;
    for (let i = 0; i < data.length; i += 4) if (data[i] + data[i + 1] + data[i + 2] > 90) lit++;
    return lit;
  });
  expect(drawn).toBeGreaterThan(0);
  expect(errors).toEqual([]);
});