// The sprite format module (SPEC-VIEWER 6.3, R-VIEW-165): a texture placed
// as a camera-facing quad. It adopts the DDS texture the m3 format's DDS
// handler loaded, so it registers no reader of its own; its shaders load
// when its first model is made (model.ts). A flipbook grid animates it.

import type { Capabilities, FormatModule, ViewerInstance } from '../../page/core/plugin';
import { adoptSprite, SPRITE_FORMAT, spriteInstance } from './adapter';
import type { SpriteGrid } from './model';

function capabilities(): Capabilities {
  // A sprite takes no team colour, tint, texture override or edge draw.
  return {};
}

/** What the sprite alone knows of an instance, for the tests. */
function inspect(instance: ViewerInstance): Record<string, unknown> {
  const sprite = spriteInstance(instance);
  const { grid, cells } = sprite.model;
  return { grid: { ...grid }, cells, cell: sprite.cellIndex, frame: sprite.frame, sequence: sprite.sequence };
}

function probes({ scene }: { scene: { items: readonly { id: number; instance: ViewerInstance }[] } }) {
  const of = (id: number): ViewerInstance => {
    const item = scene.items.find((one) => one.id === id);
    if (!item) throw new Error(`no item ${id}`);
    return item.instance;
  };
  return {
    /** Set a sprite's flipbook grid: cells across, down, and cells a second. */
    setGrid(id: number, cols: number, rows: number, fps: number): SpriteGrid {
      const sprite = spriteInstance(of(id));
      if (!(Number.isInteger(cols) && cols >= 1 && Number.isInteger(rows) && rows >= 1 && fps > 0)) throw new Error('sprite grid: cols and rows are whole numbers >= 1, fps > 0');
      sprite.model.grid.cols = cols;
      sprite.model.grid.rows = rows;
      sprite.model.grid.fps = fps;
      sprite.setSequence(sprite.model.cells > 1 ? 0 : -1);
      return { ...sprite.model.grid };
    },
    sprite(id: number): Record<string, unknown> {
      return inspect(of(id));
    },
  };
}

export const spriteFormat: FormatModule = {
  id: SPRITE_FORMAT,
  extensions: ['.dds'],
  handlers: [],
  adopt: adoptSprite,
  capabilities,
  inspect,
  probes,
};