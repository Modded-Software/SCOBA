// A texture placed as a sprite (SPEC-VIEWER 6.3, R-VIEW-165): one DDS file
// shown on a camera-facing quad. The model wraps the texture the DDS handler
// loaded; it adds no reader of its own. A flipbook grid (cols x rows cells at
// fps) animates the quad through the cells; a 1x1 grid shows the whole image.

import Model from '@renderer/viewer/model';
import type Texture from '@renderer/viewer/texture';
import { loadShader, quadBuffer } from '../../page/core/render/gl';
import SpriteInstance from './instance';

/** The flipbook grid of a sprite: cells across and down, and cells a second. */
export interface SpriteGrid {
  cols: number;
  rows: number;
  fps: number;
}

export const WHOLE: SpriteGrid = { cols: 1, rows: 1, fps: 1 };

export default class SpriteModel extends Model {
  readonly grid: SpriteGrid = { ...WHOLE };
  readonly quad: WebGLBuffer;
  /** Wide over tall, from the texture's pixels. */
  readonly aspect: number;
  readonly vertexMin = Float32Array.from([-0.5, -0.5, 0]);
  readonly vertexMax = Float32Array.from([0.5, 0.5, 0]);
  readonly textureFiles: string[];

  constructor(readonly texture: Texture) {
    super({ viewer: texture.viewer, fetchUrl: texture.fetchUrl, pathSolver: texture.pathSolver });
    const gl = this.viewer.gl;
    // The sprite shaders load once for the viewer; every sprite waits for them.
    const cache = this.viewer.sharedCache;
    if (!cache.has('sprite-loading')) {
      const loading = loadShader(this.viewer, 'sprite', '/shaders/sprite.vert', '/shaders/sprite.frag').then((shader) => {
        cache.set('sprite', shader);
      });
      cache.set('sprite-loading', loading);
      loading.catch((error: unknown) => {
        console.error(`viewer: the sprite shaders did not load: ${error instanceof Error ? error.message : String(error)}`);
      });
    }
    const quad = quadBuffer(gl);
    if (!quad) throw new Error('sprite: no WebGL buffer');
    this.quad = quad;
    this.aspect = texture.height > 0 ? texture.width / texture.height : 1;
    this.textureFiles = [texture.fetchUrl];
    // A unit quad's culling sphere, a little room for the scale.
    this.bounds.r = 0.75;
  }

  get cells(): number {
    return Math.max(1, this.grid.cols * this.grid.rows);
  }

  addInstance(): SpriteInstance {
    return new SpriteInstance(this);
  }
}