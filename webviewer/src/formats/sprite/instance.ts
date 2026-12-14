// A sprite instance (SPEC-VIEWER 6.1, R-VIEW-165): a camera-facing quad of
// the model's texture, alpha blended, standing on its ground point. The
// flipbook cell follows the playhead; a 1x1 grid holds the whole image.

import { vec3 } from 'gl-matrix';
import ModelInstance from '@renderer/viewer/modelinstance';
import Shader from '@renderer/viewer/gl/shader';
import type { SequenceInfo } from '../../page/core/plugin';
import type SpriteModel from './model';

const center = vec3.create();
const right = vec3.create();
const up = vec3.create();

/** The shader the sprite handler loaded into the viewer's shared cache. */
export function spriteShader(instance: SpriteInstance): Shader | null {
  const shader = instance.model.viewer.sharedCache.get('sprite');
  return shader instanceof Shader ? shader : null;
}

const at = (shader: Shader, name: string): WebGLUniformLocation | null => shader.uniforms[name] ?? null;

export default class SpriteInstance extends ModelInstance {
  declare model: SpriteModel;
  sequence = -1;
  frame = 0;
  loop = true;
  sequenceEnded = false;
  highlight = 0;
  solidOnly = false;

  get sequences(): readonly SequenceInfo[] {
    const { cells, grid } = this.model;
    return cells > 1 ? [{ name: 'flipbook', length: (cells / grid.fps) * 1000 }] : [];
  }

  setSequence(index: number): void {
    this.sequence = index === 0 && this.model.cells > 1 ? 0 : -1;
    this.frame = 0;
    this.sequenceEnded = false;
  }

  /** The flipbook cell the playhead shows. */
  get cellIndex(): number {
    const { cells, grid } = this.model;
    return cells > 1 ? Math.floor((this.frame / 1000) * grid.fps) % cells : 0;
  }

  override updateAnimations(dt: number): void {
    if (this.sequence < 0 || this.model.cells <= 1) return;
    const end = (this.model.cells / this.model.grid.fps) * 1000;
    this.frame += dt * 1000;
    if (this.frame >= end) {
      this.frame = this.loop && end > 0 ? this.frame % end : end;
      this.sequenceEnded = true;
    } else {
      this.sequenceEnded = false;
    }
  }

  /** Set the camera-facing quad's uniforms and vertex layout for a draw. */
  private use(shader: Shader): void {
    const model = this.model;
    const gl = model.viewer.gl;
    const scene = this.scene;
    if (!scene) throw new Error('a sprite is drawn outside a scene');
    const camera = scene.camera;
    const [sx = 1, sy = 1] = this.worldScale;
    const halfH = 0.5 * sy;
    const halfW = 0.5 * sx * model.aspect;
    // The quad stands on its ground point: its centre is half its height up.
    vec3.scale(up, camera.directionY, halfH);
    vec3.add(center, this.worldLocation, up);
    vec3.scale(right, camera.directionX, halfW);
    const { cols, rows } = model.grid;
    const cell = this.cellIndex;
    shader.use();
    gl.uniformMatrix4fv(at(shader, 'u_VP'), false, camera.viewProjectionMatrix);
    gl.uniform3fv(at(shader, 'u_center'), center);
    gl.uniform3fv(at(shader, 'u_right'), right);
    gl.uniform3fv(at(shader, 'u_up'), up);
    gl.uniform2f(at(shader, 'u_cell'), (cell % cols) / cols, Math.floor(cell / cols) / rows);
    gl.uniform2f(at(shader, 'u_cellSize'), 1 / cols, 1 / rows);
    gl.uniform1f(at(shader, 'u_highlight'), this.highlight);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, model.texture.webglResource);
    gl.uniform1i(at(shader, 'u_texture'), 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, model.quad);
    gl.vertexAttribPointer(shader.attribs['a_corner'] ?? 0, 2, gl.FLOAT, false, 0, 0);
  }

  private quad(shader: Shader): void {
    const gl = this.model.viewer.gl;
    gl.disable(gl.CULL_FACE);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    gl.enable(gl.CULL_FACE);
  }

  override renderOpaque(): void {
    // The sprite is alpha blended; it draws in the translucent pass.
  }

  override renderTranslucent(): void {
    if (this.solidOnly) return;
    const shader = spriteShader(this);
    if (!shader || !this.model.texture.webglResource) return;
    const gl = this.model.viewer.gl;
    this.use(shader);
    gl.uniform4f(at(shader, 'u_pick'), 0, 0, 0, 0);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.depthMask(false);
    this.quad(shader);
    gl.depthMask(true);
    gl.disable(gl.BLEND);
  }

  renderPick(r: number, g: number, b: number): void {
    const shader = spriteShader(this);
    if (!shader) return;
    const gl = this.model.viewer.gl;
    this.use(shader);
    gl.uniform4f(at(shader, 'u_pick'), r, g, b, 1);
    gl.disable(gl.BLEND);
    gl.depthMask(true);
    this.quad(shader);
    gl.uniform4f(at(shader, 'u_pick'), 0, 0, 0, 0);
  }
}