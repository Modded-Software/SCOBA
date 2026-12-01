import { test, expect } from '../fixtures.mjs';
import { source } from './source.mjs';

// What a pick changes against and what the In game tile's amber line says
// (shared/textures.ts applyBase, bakeStands; page/core/tiles.ts gameNote,
// inGameOf; SPEC-VIEWER 17.6.1, 17.6.2, R-VIEW-131, 133, operator
// 2026-11-29). Without a browser: the logic only. The window's bar and the
// save dialog: tests/e2e/texture-save-apply.spec.mjs.

const shared = () => source('src/shared/textures.ts');
const tiles = () => source('src/page/core/tiles.ts');

const ASSET = 'a.dds';
const owner = (fields = {}) => ({
  owner: 'unit:Medic',
  shows: { [ASSET]: 'fast@2048' },
  bake: { skin: 'hd', textures: { [ASSET]: 'fast@2048' } },
  below: [],
  held: false,
  packaged: false,
  skins: [{ name: 'hd', textures: { [ASSET]: 'fast@2048' } }],
  ...fields,
});

test('a bake stands with the owner\'s own bake or one below; none stands without either', async () => {
  const { bakeStands } = await shared();
  expect(bakeStands(owner())).toBe(true);
  expect(bakeStands(owner({ bake: null, below: [{ owner: 'model:m.m3', bake: 'hd' }] }))).toBe(true);
  // Negative: skins alone are no bake.
  expect(bakeStands(owner({ bake: null }))).toBe(false);
});

test('while a bake stands a pick changes against what the game shows; else against what the target names', async () => {
  const { applyBase, namedInto } = await shared();
  const baked = owner();
  expect(applyBase(baked, { kind: 'new' }, ASSET)).toBe('fast@2048');
  expect(applyBase(baked, { kind: 'existing', skin: 'hd' }, ASSET)).toBe('fast@2048');
  // Negative: no bake, the target's own naming decides, as before.
  const plain = owner({ bake: null, shows: { [ASSET]: 'original' } });
  expect(applyBase(plain, { kind: 'new' }, ASSET)).toBe('original');
  expect(applyBase(plain, { kind: 'existing', skin: 'hd' }, ASSET)).toBe('fast@2048');
  expect(namedInto(plain, { kind: 'new' }, ASSET)).toBe('original');
});

test('the amber line: a bake the package holds another of was modified externally; one it holds none of is not in the package yet', async () => {
  const { gameNote, inGameOf, NOT_PACKAGED, EXTERNAL_BAKE } = await tiles();
  expect(gameNote({ variant: 'fast@2048', baked: true, held: false, packaged: true })).toBe(EXTERNAL_BAKE);
  expect(gameNote({ variant: 'fast@2048', baked: true, held: false, packaged: false })).toBe(NOT_PACKAGED);
  // Negative: held, or not baked: no line.
  expect(gameNote({ variant: 'fast@2048', baked: true, held: true, packaged: true })).toBe('');
  expect(gameNote({ variant: 'original', baked: false, held: false, packaged: true })).toBe('');
  expect(EXTERNAL_BAKE).toContain('modified externally');
  // The owner's packaged flag reaches the tile; without an owner the texture's package record does.
  expect(inGameOf(ASSET, undefined, owner({ packaged: true })).packaged).toBe(true);
  expect(inGameOf(ASSET, { bake: 'fast@2048', terrainPackage: { variant: 'fast@1024', held: false } }, null)).toMatchObject({ variant: 'fast@2048', baked: true, held: false, packaged: true });
  expect(inGameOf(ASSET, { bake: null, terrainPackage: null }, null).packaged).toBe(false);
});

test('baked is per asset: a bake that names the original for it shows no bake and names no baker (D40)', async () => {
  const { inGameOf } = await tiles();
  // The owner has a bake, but for this asset it names the original: not baked.
  const showsOriginal = owner({ shows: { [ASSET]: 'original' }, baker: { owner: 'unit:Medic', skin: 'hd' } });
  expect(inGameOf(ASSET, undefined, showsOriginal)).toMatchObject({ variant: 'original', baked: false, baker: null });
  // A baked variant: baked, and the baker is named.
  const baked = owner({ baker: { owner: 'unit:Medic', skin: 'hd' } });
  expect(inGameOf(ASSET, undefined, baked)).toMatchObject({ variant: 'fast@2048', baked: true, baker: { owner: 'unit:Medic', skin: 'hd' } });
});
