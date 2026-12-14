import { test, expect } from '../fixtures.mjs';
import { open, textureFrame, state, idle } from '../page.mjs';

// The texture browser in the page (SPEC-VIEWER 17.9): a textures tab of the
// gallery, a group filter (button icons only, e.g.), decoded DDS thumbnails,
// a preview card with no add, and a double-click that opens the texture
// window on the one file. The routes: tests/unit/textures-api.spec.mjs.

const rows = (page) => page.locator('#textures li');
const names = (page) => rows(page).locator('.name').allTextContents();
const groupButton = (page, group) => page.locator(`#filter-textures-group button[data-group="${group}"]`);

/** Wait until the pane's first page is listed. */
async function listed(page) {
  await expect(rows(page).first()).toBeVisible({ timeout: 30_000 });
}

/** Wait until the relist after a filter or search settled: rows are there, every name starts with `prefix` and holds `word`. */
async function settled(page, prefix, word = '') {
  await expect
    .poll(async () => {
      const shown = await names(page);
      return shown.length > 0 && shown.every((name) => name.startsWith(prefix) && name.includes(word));
    }, { timeout: 30_000 })
    .toBe(true);
}

test('the textures tab loads when shown; the group filter shows button icons only, with decoded thumbnails', async ({ page }) => {
  // The first show extracts and decodes a page of files; that takes longer than the short default.
  test.setTimeout(120_000);
  const errors = await open(page);
  // Loads when shown: nothing is listed before the tab is shown, and no thumbnail was fetched.
  await expect(rows(page)).toHaveCount(0);
  await page.selectOption('#category-select', 'textures');
  await listed(page);
  await expect(page.locator('#count-textures')).toHaveText(/^\d+ textures$/, { timeout: 30_000 });
  // The group filter is a button bar; "all" is on first.
  await expect(groupButton(page, '')).toHaveClass(/on/);
  await groupButton(page, 'buttons').click();
  await expect(groupButton(page, 'buttons')).toHaveClass(/on/);
  await settled(page, 'btn-');
  const shown = await names(page);
  expect(shown.length).toBeGreaterThan(0);
  for (const name of shown) expect(name.startsWith('btn-'), name).toBe(true);
  // The thumbnails are decoded in the page: object URLs, not the icon route.
  await expect(page.locator('#textures li .tex-preview img').first()).toBeVisible({ timeout: 60_000 });
  const src = await page.locator('#textures li .tex-preview img').first().getAttribute('src');
  expect(src.startsWith('blob:'), src).toBe(true);
  // A texture row is placed as a sprite: it can be dragged.
  await expect(rows(page).first()).toHaveAttribute('draggable', 'true');
  // Negative: back on all groups, a name that is no button icon is listed.
  await groupButton(page, '').click();
  await expect.poll(async () => (await names(page)).some((name) => !name.startsWith('btn-')), { timeout: 30_000 }).toBe(true);
  expect(errors).toEqual([]);
});

test('the search narrows the group; a click previews the texture with add to scene', async ({ page }) => {
  test.setTimeout(120_000);
  const errors = await open(page);
  await page.selectOption('#category-select', 'textures');
  await listed(page);
  await groupButton(page, 'buttons').click();
  await page.fill('#search-textures', 'marine');
  await settled(page, 'btn-', 'marine');
  for (const name of await names(page)) {
    expect(name.startsWith('btn-'), name).toBe(true);
    expect(name).toContain('marine');
  }
  await rows(page).first().click();
  const name = await rows(page).first().locator('.name').textContent();
  await expect(page.locator('#preview-textures .name')).toHaveText(name, { timeout: 30_000 });
  await expect(page.locator('#preview-textures .facts')).toContainText('button icons');
  await expect(page.locator('#preview-textures .tex-preview img')).toBeVisible({ timeout: 60_000 });
  // A texture is placeable as a sprite: the card offers add.
  await expect(page.locator('#preview-add-textures')).toBeVisible();
  expect(errors).toEqual([]);
});

test('a thumbnail applies the file alpha: an icon shaped by its alpha keeps its shape', async ({ page }) => {
  test.setTimeout(120_000);
  const errors = await open(page);
  await page.selectOption('#category-select', 'textures');
  await listed(page);
  await groupButton(page, 'buttons').click();
  await page.fill('#search-textures', 'btn-command-move');
  // btn-command-move.dds: its colour is one white value; the arrow lives in the alpha.
  const target = rows(page).filter({ has: page.locator('.name:text-is("btn-command-move.dds")') });
  await expect(target).toHaveCount(1, { timeout: 30_000 });
  const img = target.locator('.tex-preview img');
  await expect(img).toBeVisible({ timeout: 60_000 });
  const pixels = await img.evaluate((el) => {
    const canvas = document.createElement('canvas');
    canvas.width = el.naturalWidth;
    canvas.height = el.naturalHeight;
    const context = canvas.getContext('2d');
    context.drawImage(el, 0, 0);
    const data = context.getImageData(0, 0, canvas.width, canvas.height).data;
    let transparent = 0;
    let opaque = 0;
    for (let i = 3; i < data.length; i += 4) {
      if (data[i] === 0) transparent++;
      else if (data[i] === 255) opaque++;
    }
    return { transparent, opaque };
  });
  // The alpha shape is there: holes and solid parts. An opaque colour plane would have no hole.
  expect(pixels.transparent).toBeGreaterThan(0);
  expect(pixels.opaque).toBeGreaterThan(0);
  expect(errors).toEqual([]);
});

test('a double-click on a button icon opens the texture window on that one file, bare', async ({ page }) => {
  test.setTimeout(120_000);
  const errors = await open(page);
  await page.selectOption('#category-select', 'textures');
  await listed(page);
  await groupButton(page, 'buttons').click();
  await settled(page, 'btn-');
  const name = await rows(page).first().locator('.name').textContent();
  await rows(page).first().dblclick();
  await expect.poll(() => textureFrame(page) !== undefined, { timeout: 30_000 }).toBe(true);
  const frame = textureFrame(page);
  // One entry per plane of the file (colour, and alpha when it is not one value all over).
  await frame.waitForFunction(() => window.hdtex && window.hdtex.state().total > 0, null, { timeout: 30_000 });
  const state = await frame.evaluate(() => window.hdtex.state());
  expect(state.current.texture).toBe(name);
  expect(state.total).toBeGreaterThanOrEqual(1);
  // The pipeline does not index it: no asset, no states, no tiles of variants.
  const entries = await frame.evaluate(() => window.hdtex.entries());
  expect(entries.length).toBeGreaterThanOrEqual(1);
  for (const entry of entries) {
    expect(entry.texture).toBe(name);
    expect(entry.asset).toBeNull();
    expect(entry.variants).toEqual([]);
  }
  expect(errors).toEqual([]);
});

test('a double-click on an indexed texture opens the window with its asset and tiles', async ({ page }) => {
  test.setTimeout(120_000);
  const errors = await open(page);
  await page.selectOption('#category-select', 'textures');
  await listed(page);
  await page.fill('#search-textures', 'marine_diffuse_blood');
  // The shadow variant holds the word too; the row wanted is the exact name.
  const target = rows(page).filter({ has: page.locator('.name:text-is("marine_diffuse_blood.dds")') });
  await expect(target).toHaveCount(1, { timeout: 30_000 });
  await target.dblclick();
  await expect.poll(() => textureFrame(page) !== undefined, { timeout: 30_000 }).toBe(true);
  const frame = textureFrame(page);
  await frame.waitForFunction(() => window.hdtex && window.hdtex.entries().length > 0 && window.hdtex.entries()[0].asset !== null, null, { timeout: 30_000 });
  const entries = await frame.evaluate(() => window.hdtex.entries());
  for (const entry of entries) expect(entry.asset).toBe('assets\\textures\\marine_diffuse_blood.dds');
  // Its states arrived: the window shows tiles beside the original (In game, Original at least).
  await expect.poll(() => frame.evaluate(() => window.hdtex.state().tiles.length), { timeout: 30_000 }).toBeGreaterThanOrEqual(2);
  expect(errors).toEqual([]);
});

test('a texture places as a sprite; a flipbook grid animates its cell', async ({ page }) => {
  test.setTimeout(120_000);
  const errors = await open(page);
  await page.selectOption('#category-select', 'textures');
  await listed(page);
  await page.fill('#search-textures', 'btn-command-move');
  const target = rows(page).filter({ has: page.locator('.name:text-is("btn-command-move.dds")') });
  await expect(target).toHaveCount(1, { timeout: 30_000 });
  await target.click();
  await page.locator('#preview-add-textures').click();
  await idle(page);
  await expect(page.locator('#scene li')).toHaveCount(1);
  const id = (await state(page)).items[0].id;
  const sprite = (i) => page.evaluate((n) => window.scobaeditor.probe('sprite', 'sprite', n), i);
  // A whole image at first: one cell, no animation.
  const before = await sprite(id);
  expect(before.cells).toBe(1);
  expect(before.sequence).toBe(-1);
  expect(before.cell).toBe(0);
  // A 2x2 grid at 4 fps animates: the cell advances past the first.
  await page.evaluate((n) => window.scobaeditor.probe('sprite', 'setGrid', n, 2, 2, 4), id);
  const animated = await sprite(id);
  expect(animated.cells).toBe(4);
  expect(animated.sequence).toBe(0);
  await expect.poll(() => sprite(id).then((s) => s.cell), { timeout: 10_000 }).toBeGreaterThan(0);
  // Negative: back to a whole image, the cell holds at 0 and does not animate.
  await page.evaluate((n) => window.scobaeditor.probe('sprite', 'setGrid', n, 1, 1, 1), id);
  const still = await sprite(id);
  expect(still.cells).toBe(1);
  expect(still.cell).toBe(0);
  expect(still.sequence).toBe(-1);
  expect(errors).toEqual([]);
});
