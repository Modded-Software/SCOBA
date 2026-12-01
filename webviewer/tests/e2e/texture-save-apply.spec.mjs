import { test, expect } from '../fixtures.mjs';
import { chooseRow, textureFrame } from '../page.mjs';
import { cleanOwner, colourTexture, madeVariant, makeSkin, menu, openPage, ownerOf, pickRow, place, post, setSkin, skinDialog } from '../skins.mjs';

// Save to Skin sets the picks in the target skin and writes no bake
// (SPEC-VIEWER 17.6.2, R-VIEW-133, R-HD-136, R-PC-56; operator 2026-11-29
// reverted the auto re-bake and the Original save target). While a bake
// stands, the picks count against what the game shows (applyBase). The
// In game tile's amber line names a bake the package holds another of
// (R-VIEW-131); the tests' store holds no package record, so here it is the
// not-in-the-package line. The external line: the unit spec texture-apply
// and the host test_view_owner. One texture of the Medic gets a fast
// variant (HDTEX_RUNNER=repeat); no other spec uses this owner.

const UNIT = 'Medic';
const OWNER = `unit:${UNIT}`;
const SKIN = 'hd';
let ASSET = '';

const tilesOf = (frame) => frame.evaluate(() => window.hdtex.state());

/** Open the texture window on the instance and choose the texture's row. */
async function opened(page, id) {
  await menu(page, id);
  await pickRow(page, SKIN, 'edit');
  // The window reads and decodes the textures before its page holds tiles.
  await expect
    .poll(() => {
      const frame = textureFrame(page);
      return frame ? frame.evaluate(() => (window.hdtex ? window.hdtex.state().tiles.length : 0)).catch(() => 0) : 0;
    }, { timeout: 60_000 })
    .toBeGreaterThan(0);
  const frame = textureFrame(page);
  await chooseRow(frame, ASSET);
  return frame;
}

async function saveDialog(page, frame) {
  await frame.locator('#draft button.skin-draft-save').click();
  const dialog = page.locator('#skin-draft-dialog');
  await expect(dialog).toBeVisible();
  return dialog;
}

test('a pick of Original against a bake is a change; the save sets the skin picks and writes no bake; cancel changes nothing', async ({ page, request }) => {
  test.setTimeout(180_000);
  ASSET = await colourTexture(request, 'scoba', OWNER);
  const made = await madeVariant(request, 'scoba', ASSET);
  await cleanOwner(request, 'scoba', OWNER);
  await cleanOwner(request, 'stock', OWNER);
  await makeSkin(request, 'scoba', OWNER, SKIN, { [ASSET]: made.variant });
  const baked = await post(request, 'bake', 'scoba', { owner: OWNER, skin: SKIN });
  expect(baked.status(), await baked.text()).toBe(200);
  const errors = await openPage(page);
  const id = await place(page, UNIT);
  await setSkin(page, id, SKIN);
  const frame = await opened(page, id);

  // In game is the bake, with the amber line: the package holds none of it.
  let now = await tilesOf(frame);
  expect(now.tiles[0]).toMatchObject({ id: 'in-game', variant: made.variant, note: 'not in the package yet: build the map' });
  await expect(frame.locator('#cards .skin-tile[data-tile="in-game"]')).toContainText('baked');
  // Negative: a click on In game is no change against itself.
  await frame.locator('#cards .skin-tile[data-tile="in-game"]').click();
  expect(await tilesOf(frame)).toMatchObject({ picks: {}, draft: { shown: false } });

  // The original is a change now: the bar shows it (O-VSPEC-8, applyBase).
  await frame.locator('#cards .skin-tile[data-tile="original"]').click();
  now = await tilesOf(frame);
  expect(now.picks).toEqual({ [ASSET]: 'original' });
  expect(now.draft).toMatchObject({ shown: true, text: '1 texture picked, not saved' });
  expect(now.tiles.find((tile) => tile.id === 'original').highlighted).toBe(true);
  expect(now.tiles[0].highlighted).toBe(false);

  // The dialog counts the same change and says the save writes no bake. There is no Original target.
  let dialog = await saveDialog(page, frame);
  expect(await skinDialog(page)).toMatchObject({ into: { kind: 'existing', skin: SKIN } });
  await expect(dialog.locator('ul.skin-changes li.change')).toHaveCount(1);
  await expect(dialog.locator('ul.skin-changes li.change')).toContainText('→ original');
  await expect(dialog.locator('p.skin-question')).toContainText('The save changes no bake');
  await expect(dialog.locator('#skin-save-original')).toHaveCount(0);
  // Negative: cancel changes nothing.
  await dialog.locator('#skin-draft-no').click();
  await expect(dialog).toBeHidden();
  expect((await ownerOf(request, 'scoba', OWNER)).bake.textures[ASSET]).toBe(made.variant);
  expect((await tilesOf(frame)).picks).toEqual({ [ASSET]: 'original' });

  // Saved: the skin names the original, but the bake is unchanged, so the game still shows the bake.
  dialog = await saveDialog(page, frame);
  await dialog.locator('#skin-draft-yes').click();
  await expect(dialog).toBeHidden();
  await expect.poll(async () => (await ownerOf(request, 'scoba', OWNER)).skins.find((skin) => skin.name === SKIN).textures[ASSET], { timeout: 15_000 }).toBeUndefined();
  const owner = await ownerOf(request, 'scoba', OWNER);
  // Negative: the save wrote no bake. The bake still names the made variant; the game still shows it.
  expect(owner.bake.skin).toBe(SKIN);
  expect(owner.bake.textures[ASSET]).toBe(made.variant);
  expect(owner.shows[ASSET]).toBe(made.variant);
  expect((await tilesOf(frame)).picks).toEqual({});

  // A second save to a new skin writes skins only and leaves the bake alone.
  // Original is a change against the bake (which still shows fast@2048).
  await frame.locator('#cards .skin-tile[data-tile="original"]').click();
  expect((await tilesOf(frame)).picks).toEqual({ [ASSET]: 'original' });
  dialog = await saveDialog(page, frame);
  await dialog.locator('#skin-save-new').check();
  await expect(dialog.locator('p.skin-question')).toContainText('The save changes no bake');
  await dialog.locator('#skin-draft-yes').click();
  await expect(dialog).toBeHidden();
  await expect.poll(async () => (await ownerOf(request, 'scoba', OWNER)).skins.length, { timeout: 15_000 }).toBe(2);
  expect((await ownerOf(request, 'scoba', OWNER)).bake.textures[ASSET]).toBe(made.variant);
  expect(errors).toEqual([]);
});

test('Include in preview: a box shows a variant in the picture and picks nothing; the original box is checked and fixed; a tile click picks and checks its box (R-VIEW-130)', async ({ page, request }) => {
  test.setTimeout(180_000);
  ASSET = await colourTexture(request, 'scoba', OWNER);
  const made = await madeVariant(request, 'scoba', ASSET);
  await cleanOwner(request, 'scoba', OWNER);
  await cleanOwner(request, 'stock', OWNER);
  await makeSkin(request, 'scoba', OWNER, SKIN, { [ASSET]: made.variant });
  const errors = await openPage(page);
  const id = await place(page, UNIT);
  await setSkin(page, id, SKIN);
  const frame = await opened(page, id);
  // On Original the variant is not in the picture yet: clean box mechanics.
  await setSkin(page, id, 'original');
  await chooseRow(frame, ASSET);
  await expect.poll(async () => (await tilesOf(frame)).shown, { timeout: 15_000 }).toEqual(['original']);

  // The original's box is checked and fixed; the variant's box is not checked yet.
  const originalBox = frame.locator('#cards .skin-tile[data-tile="original"] input.tile-include');
  await expect(originalBox).toBeChecked();
  await expect(originalBox).toBeDisabled();
  const variantBox = frame.locator(`#cards .skin-tile[data-tile="${made.variant}"] input.tile-include`);
  await expect(variantBox).not.toBeChecked();
  expect((await tilesOf(frame)).shown).toEqual(['original']);

  // A change of the box shows the variant in the picture and picks nothing.
  await variantBox.check();
  await expect.poll(async () => (await tilesOf(frame)).shown, { timeout: 15_000 }).toEqual(['original', made.variant]);
  expect((await tilesOf(frame)).picks).toEqual({});
  expect((await tilesOf(frame)).draft).toMatchObject({ shown: false });

  // Negative: unchecking takes it out of the picture, still no pick.
  await variantBox.uncheck();
  await expect.poll(async () => (await tilesOf(frame)).shown, { timeout: 15_000 }).toEqual(['original']);
  expect((await tilesOf(frame)).picks).toEqual({});

  // A click on the tile picks it and checks its box.
  await frame.locator(`#cards .skin-tile[data-tile="${made.variant}"]`).click();
  expect((await tilesOf(frame)).picks).toEqual({ [ASSET]: made.variant });
  await expect(variantBox).toBeChecked();
  expect(errors).toEqual([]);
});
