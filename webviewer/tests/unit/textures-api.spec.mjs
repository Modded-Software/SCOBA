import { test, expect } from '../fixtures.mjs';
import { api } from '../api.mjs';

// The texture browser's routes (SPEC-VIEWER 17.9): every DDS file the dataset
// can serve, in groups (button icons, ui, terrain, other), searched and paged.
// Each file lies where the pipeline's origin table says (R-VIEW-112). A
// texture the state index holds is `indexed`; a button icon is not, and the
// states route reports it unknown. The page part:
// tests/e2e/texture-browser.spec.mjs.

/** A texture the pipeline indexes in every dataset: the stock Marine's blood skin. */
const INDEXED = 'assets\\textures\\marine_diffuse_blood.dds';
/** A file the pipeline does not index: a button icon of the game storage. */
const BTN_PREFIX = 'btn-';

const list = (request, query = {}, dataset = 'stock') => request.get(api.records('textures', query, dataset));
const page = async (request, query = {}, dataset = 'stock') => {
  const answer = await list(request, query, dataset);
  expect(answer.status(), await answer.text()).toBe(200);
  return answer.json();
};

test('the listing groups every servable DDS file; the group filter shows only that group', async ({ request }) => {
  test.setTimeout(120_000);
  const all = await page(request, { limit: '5' });
  expect(all.total).toBeGreaterThan(10000);
  expect(all.items).toHaveLength(5);
  for (const row of all.items) {
    expect(row).toMatchObject({ icon: null, placeable: true, notPlaceableAs: null });
    expect(row.id).toMatch(/^assets\\textures\\.*\.dds$/);
    expect(row.name).toBe(row.id.split('\\').pop());
    expect(row.texture).toBe(row.file);
    expect(typeof row.indexed).toBe('boolean');
    expect(row.sub).toContain(row.group === 'buttons' ? 'button icons' : row.group);
  }
  // Sorted by asset, and the pages do not overlap.
  const first = await page(request, { limit: '10' });
  const second = await page(request, { offset: '10', limit: '10' });
  const ids = [...first.items, ...second.items].map((row) => row.id);
  expect(ids).toEqual([...ids].sort());
  expect(new Set(ids).size).toBe(20);
  expect(second.total).toBe(first.total);

  const buttons = await page(request, { group: 'buttons', limit: '500' });
  expect(buttons.total).toBeGreaterThan(100);
  expect(buttons.items.length).toBeGreaterThan(0);
  for (const row of buttons.items) {
    expect(row.name.startsWith(BTN_PREFIX), row.id).toBe(true);
    expect(row.group).toBe('buttons');
    // A button icon is no texture of the pipeline: the game's own file is shown.
    expect(row.indexed, row.id).toBe(false);
    expect(row.sub).toContain('not in the texture index');
  }
  const ui = await page(request, { group: 'ui', limit: '20' });
  expect(ui.total).toBeGreaterThan(100);
  for (const row of ui.items) expect(row.name.startsWith('ui_'), row.id).toBe(true);

  const terrain = await page(request, { group: 'terrain', limit: '20' });
  expect(terrain.total).toBeGreaterThan(0);
  for (const row of terrain.items) {
    expect(row.group).toBe('terrain');
    expect(row.indexed, row.id).toBe(true);
  }
  // One terrain row is a terrain texture of the pipeline's own listing.
  const states = await (await request.get(`/api/sc2/textures?${new URLSearchParams({ dataset: 'stock', asset: terrain.items[0].id })}`)).json();
  expect(states.textures[0].kind).toBe('terrain');

  const other = await page(request, { group: 'other', limit: '20' });
  expect(other.total).toBeGreaterThan(1000);
  for (const row of other.items) {
    expect(row.name.startsWith(BTN_PREFIX), row.id).toBe(false);
    expect(row.name.startsWith('ui_'), row.id).toBe(false);
    expect(row.group).toBe('other');
  }
  // Negative: a group is exact; a search word no button icon holds finds none.
  const none = await page(request, { group: 'buttons', q: 'ui_' });
  expect(none.total).toBe(0);
  expect(none.items).toEqual([]);
});

test('the search holds every word in the asset path; the group filter narrows it', async ({ request }) => {
  const hits = await page(request, { group: 'buttons', q: 'btn-unit marine', limit: '20' });
  expect(hits.total).toBeGreaterThan(0);
  for (const row of hits.items) {
    expect(row.id).toContain('btn-unit');
    expect(row.id).toContain('marine');
  }
  const wider = await page(request, { q: 'marine_diffuse', limit: '50' });
  expect(wider.items.map((row) => row.id)).toContain(INDEXED);
});

test('a record names its group and file; the file route serves it; an indexed texture is one the states route knows', async ({ request }) => {
  const buttons = await page(request, { group: 'buttons', limit: '1' });
  const row = buttons.items[0];
  const answer = await request.get(api.record('textures', row.id, 'stock'));
  expect(answer.status(), await answer.text()).toBe(200);
  const record = await answer.json();
  expect(record).toMatchObject({ id: row.id, name: row.name, group: 'buttons', indexed: false, dataset: 'stock', file: row.file, texture: row.file });
  const file = await request.get(api.file(record.file, 'stock'));
  expect(file.status(), await file.text()).toBe(200);
  expect((await file.body()).subarray(0, 4).toString()).toBe('DDS ');
  // The pipeline holds no state of a button icon: the states route reports it unknown.
  const states = await (await request.get(`/api/sc2/textures?${new URLSearchParams({ dataset: 'stock', asset: row.id })}`)).json();
  expect(states.unknown).toEqual([row.id]);
  // An indexed texture's original is served by the asset route, and the browser names the same file.
  const indexed = await (await request.get(api.record('textures', INDEXED, 'stock'))).json();
  expect(indexed.indexed).toBe(true);
  expect(indexed.sub).not.toContain('not in the texture index');
  expect((await request.get(api.asset(INDEXED, 'stock'))).status()).toBe(200);
  const served = await request.get(api.file(indexed.file, 'stock'));
  expect(served.status()).toBe(200);
  expect((await served.body()).subarray(0, 4).toString()).toBe('DDS ');
});

test('a map layer texture is the layer\'s file, indexed; the storage\'s is not', async ({ request }) => {
  // The fx fixture's map layer holds the Zealot texture as the Marine's blood skin.
  const record = await (await request.get(api.record('textures', INDEXED, 'fx'))).json();
  expect(record.indexed).toBe(true);
  expect(record.sub).toContain('map layer');
  expect(record.file.startsWith('ds\\fx\\'), record.file).toBe(true);
  const file = await request.get(api.file(record.file, 'fx'));
  expect(file.status()).toBe(200);
  expect((await file.body()).subarray(0, 4).toString()).toBe('DDS ');
  // The stock dataset has no such layer: the same asset is the storage's file.
  const stock = await (await request.get(api.record('textures', INDEXED, 'stock'))).json();
  expect(stock.sub).not.toContain('map layer');
  expect(stock.file.startsWith('ds\\fx\\')).toBe(false);
});

test('negative: an unknown id, an unknown group and a file that is no texture are refused', async ({ request }) => {
  expect((await request.get(api.record('textures', 'assets\\textures\\no_such_texture.dds'))).status()).toBe(404);
  expect((await request.get(api.record('textures', 'assets\\textures\\marine.m3'))).status()).toBe(404);
  const bad = await list(request, { group: 'nosuch' });
  expect(bad.status()).toBe(400);
  expect((await bad.json()).error).toContain('group');
  // A name with slashes is the same asset, lower case.
  const upper = await request.get(api.record('textures', 'Assets/Textures/Marine_Diffuse_Blood.dds'));
  expect(upper.status()).toBe(200);
  expect((await upper.json()).id).toBe(INDEXED);
});
