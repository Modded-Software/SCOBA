import { allowErrors, test, expect } from '../fixtures.mjs';
import { api } from '../api.mjs';
import { idle, open, state } from '../page.mjs';
import { reloadScene } from '../scene.mjs';

// Datasets in the page (src/page/core/datasets.ts, scene.ts): the dataset the
// gallery lists and new instances come from, and the dataset of each
// placed instance, which can be swapped to compare data and textures.
// Datasets here: scoba (default), stock, and the fixture fx (Marine at
// actor scale 2 with the Zealot's skin; scripts/test-fixture.sh).

const addUnit = (page, id, options = {}) => page.evaluate(([id, options]) => window.scobaeditor.addUnit(id, options), [id, options]);
const rowSelect = (page, id) => page.locator(`#scene li[data-id="${id}"] select.dataset`);
/** Asset requests the page made for a texture, by the dataset they named. */
const assetRequests = (page, name) =>
  page.evaluate((n) => performance.getEntriesByType('resource').map((e) => decodeURIComponent(e.name)).filter((u) => u.includes('/asset?') && u.toLowerCase().includes(n)).map((u) => new URL(u).searchParams.get('dataset')), name);

async function swap(page, id, dataset) {
  await rowSelect(page, id).selectOption(dataset);
  await page.waitForFunction(([i, d]) => window.scobaeditor.state().items.find((x) => x.id === i).dataset === d, [id, dataset]);
  await idle(page);
}

test('the gallery panel lists the datasets at its top left; the default one is chosen', async ({ page }) => {
  const errors = await open(page);
  const select = page.locator('#dataset');
  await expect(select).toBeVisible();
  expect(await select.locator('option').evaluateAll((o) => o.map((x) => [x.value, x.textContent]))).toEqual([
    ['scoba', 'SCOBA (map over stock)'],
    ['stock', 'Stock'],
    ['fx', 'Test fixture'],
  ]);
  await expect(select).toHaveValue('scoba');
  // It sits at the top left of the gallery panel, in one row with the tabs.
  // (A row of its own leaves the unit list under three rows: instances.spec.mjs.)
  await expect(page.locator('#gallery #dataset')).toHaveCount(1);
  const [box, tabs, panel, search] = [await select.boundingBox(), await page.locator('#tabs').boundingBox(), await page.locator('#gallery').boundingBox(), await page.locator('#search-units').boundingBox()];
  expect(box.y - panel.y).toBeLessThan(12);
  expect(box.x - panel.x).toBeLessThan(12);
  expect(box.x + box.width).toBeLessThanOrEqual(tabs.x);
  expect(Math.abs(box.y - tabs.y)).toBeLessThan(2);
  expect(box.y + box.height).toBeLessThanOrEqual(search.y);
  // The category dropdown still fits beside it.
  await expect(page.locator('#category-select option[value="models"]')).toHaveCount(1);
  expect(tabs.x + tabs.width).toBeLessThanOrEqual(panel.x + panel.width);
  // Negative: it is no longer among the view tools.
  await expect(page.locator('#view-tools #dataset')).toHaveCount(0);
  // A new instance comes from it.
  const id = await addUnit(page, 'Marine', { x: 0, y: 0, pick: 0.5 });
  await idle(page);
  const item = (await state(page)).items[0];
  expect(item).toMatchObject({ id, dataset: 'scoba' });
  expect(item.dataScale).toEqual([1.25, 1.25, 1.25]);
  expect(errors).toEqual([]);
});

test('choosing a dataset relists the gallery; new instances come from it; the choice survives a reload', async ({ page }) => {
  const errors = await open(page);
  await page.fill('#search-units', 'toshscoba');
  await expect(page.locator('#units li[data-id="ToshSCOBA"]')).toBeVisible();
  await page.selectOption('#dataset', 'stock');
  // The map's own unit is not in the stock data.
  await expect(page.locator('#count-units')).toHaveText('0 units');
  await expect(page.locator('#units li[data-id="ToshSCOBA"]')).toHaveCount(0);
  await page.fill('#search-units', 'marine');
  await expect(page.locator('#units li[data-id="Marine"]')).toBeVisible();
  // The preview card and the add button read the stock data.
  await page.locator('#units li[data-id="Marine"]').click();
  await expect(page.locator('#preview-units .facts')).toContainText('scale 1');
  await page.click('#preview-add-units');
  await idle(page);
  let item = (await state(page)).items[0];
  expect(item).toMatchObject({ unit: 'Marine', dataset: 'stock' });
  expect(item.dataScale).toEqual([1, 1, 1]);
  expect(item.path).toMatch(/\\marine\\marine\.m3$/);
  // Doodads follow too: the stock Zerus tree is not the map's.
  await page.selectOption('#category-select', 'doodads');
  await page.fill('#search-doodads', 'zerus tree');
  await expect(page.locator('#doodads li[data-id="ZerusTree"] .sub')).not.toContainText('in map');

  await reloadScene(page);
  await expect(page.locator('#dataset')).toHaveValue('stock');
  // The instance from the stored scene keeps its own dataset.
  item = (await state(page)).items[0];
  expect(item).toMatchObject({ unit: 'Marine', dataset: 'stock' });
  // Negative: back on scoba the map's unit is listed again.
  await page.selectOption('#dataset', 'scoba');
  await page.fill('#search-units', 'toshscoba');
  await expect(page.locator('#units li[data-id="ToshSCOBA"]')).toBeVisible();
  expect(errors).toEqual([]);
});

test('an instance can be swapped to another dataset: its data and model follow; place, angle and id stay', async ({ page }) => {
  const errors = await open(page);
  const id = await addUnit(page, 'Marine', { x: 3, y: -2, rot: 45, pick: 0.5, team: 3 });
  await idle(page);
  const select = rowSelect(page, id);
  await expect(select).toHaveValue('scoba');
  expect(await select.locator('option').evaluateAll((o) => o.map((x) => x.value))).toEqual(['scoba', 'stock', 'fx']);
  const before = (await state(page)).items[0];
  expect(before.path).toMatch(/marine_remastered\.m3$/);

  await swap(page, id, 'stock');
  let s = await state(page);
  expect(s.items).toHaveLength(1);
  expect(s.sceneInstances).toBe(1);
  expect(s.items[0]).toMatchObject({ id, unit: 'Marine', dataset: 'stock', x: 3, y: -2, rot: 45, team: 3, loaded: true, drawn: true });
  expect(s.items[0].path).toMatch(/\\marine\\marine\.m3$/);
  expect(s.items[0].dataScale).toEqual([1, 1, 1]);
  expect(s.items[0].engineScale).toEqual([1, 1, 1]);
  await expect(rowSelect(page, id)).toHaveValue('stock');

  await swap(page, id, 'fx');
  s = await state(page);
  expect(s.items[0]).toMatchObject({ id, dataset: 'fx', x: 3, y: -2, rot: 45 });
  expect(s.items[0].dataScale).toEqual([2, 2, 2]);
  expect(s.items[0].engineScale).toEqual([2, 2, 2]);

  // And back: the map's data again.
  await swap(page, id, 'scoba');
  s = await state(page);
  expect(s.items[0].path).toBe(before.path);
  expect(s.items[0].dataScale).toEqual([1.25, 1.25, 1.25]);
  expect(errors).toEqual([]);
});

test('textures come from the instance\'s dataset: the same model, the skin asked of its own dataset', async ({ page }) => {
  const errors = await open(page);
  const skin = 'marine_diffuse_blood.dds';
  // Stock Marine: the stock skin, asked from the stock dataset.
  const id = await addUnit(page, 'Marine', { x: 0, y: 0, rot: 0, pick: 0.5, dataset: 'stock' });
  await idle(page);
  const stock = (await state(page)).items[0];
  expect(stock).toMatchObject({ dataset: 'stock' });
  expect(stock.texturesLoaded).toBeGreaterThan(0);
  expect(await assetRequests(page, skin)).toEqual(['stock']);

  // The fixture: the same model file, its skin asked from fx (the Zealot's texture there).
  await swap(page, id, 'fx');
  const item = (await state(page)).items[0];
  expect(item.path).toBe(stock.path);
  expect(item.texturesLoaded).toBe(stock.texturesLoaded);
  expect((await assetRequests(page, skin)).sort()).toEqual(['fx', 'stock']);
  // The two files differ: fx serves the Zealot's skin under the Marine's name.
  const bytes = async (dataset) => {
    const response = await page.request.get(api.asset(`Assets\\Textures\\${skin}`, dataset));
    expect(response.status(), dataset).toBe(200);
    return response.body();
  };
  const [fromStock, fromFx] = [await bytes('stock'), await bytes('fx')];
  expect(fromFx.equals(fromStock)).toBe(false);
  expect(errors).toEqual([]);
});

test('negative: a unit the other dataset does not have stays as it is, and the reason is shown', async ({ page }) => {
  allowErrors(/^http 404 GET .*\/api\/sc2\/record\/units\?dataset=stock&id=ToshSCOBA$/, /^console\.error: Failed to load resource: the server responded with a status of 4\d\d/, 'scobaeditor: Error: ToshSCOBA is not in dataset "stock"');
  await open(page);
  const id = await addUnit(page, 'ToshSCOBA', { x: 0, y: 0, pick: 0.5 });
  await idle(page);
  const before = (await state(page)).items[0];
  await rowSelect(page, id).selectOption('stock');
  await expect(page.locator('#status')).toContainText('ToshSCOBA is not in dataset "stock"');
  await idle(page);
  const after = (await state(page)).items[0];
  expect(after).toMatchObject({ id, dataset: 'scoba', path: before.path });
  await expect(rowSelect(page, id)).toHaveValue('scoba');
  // Adding from a dataset that does not exist fails too.
  const error = await page.evaluate(() => window.scobaeditor.addUnit('Marine', { dataset: 'nosuch' }).then(() => null, (e) => e.message));
  expect(error).toContain('no dataset "nosuch"');
  expect((await state(page)).items).toHaveLength(1);
});

test('a doodad swaps dataset too and keeps its variation', async ({ page }) => {
  await open(page);
  const id = await page.evaluate(() => window.scobaeditor.addDoodad('ZerusTree', { x: 0, y: 0, pick: 0.5, variation: 7, rot: 30 }));
  await idle(page);
  expect((await state(page)).items[0].dataScale.map((v) => +v.toFixed(4))).toEqual([5, 5, 7]);
  await swap(page, id, 'stock');
  const item = (await state(page)).items[0];
  expect(item).toMatchObject({ id, doodad: 'ZerusTree', dataset: 'stock', variation: 7, rot: 30 });
  expect(item.path.toLowerCase()).toContain('zerustree_07.m3');
  expect(item.dataScale[0]).toBeLessThan(4);
  await expect(page.locator(`#scene li[data-id="${id}"] select.variation`)).toHaveValue('7');
});
