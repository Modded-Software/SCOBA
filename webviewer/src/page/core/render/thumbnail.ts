// A model's thumbnail (R-VIEW-166): the model drawn alone into a small
// offscreen buffer, read back as a data URL. One temporary scene frames the
// model's bounds; it is removed again, so the main loop never draws it.

import { vec3 } from 'gl-matrix';
import type ModelViewer from '@renderer/viewer/viewer';
import type Model from '@renderer/viewer/model';
import type ModelInstance from '@renderer/viewer/modelinstance';

const SIZE = 64;
const BACKGROUND: [number, number, number] = [26 / 255, 26 / 255, 31 / 255];

/** A format instance that can take a rest animation; the base class does not declare one. */
type Posed = ModelInstance & { setSequence?(index: number): void; setLoop?(loop: boolean): void };

export interface Thumbnails {
  /** The model drawn as a small picture; null when it has no geometry. */
  of(model: Model, sequence: number): string | null;
}

export function createThumbnails(viewer: ModelViewer): Thumbnails {
  const gl = viewer.gl;
  const texture = gl.createTexture();
  const depth = gl.createRenderbuffer();
  const frame = gl.createFramebuffer();
  gl.bindTexture(gl.TEXTURE_2D, texture);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, SIZE, SIZE, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.bindRenderbuffer(gl.RENDERBUFFER, depth);
  gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, SIZE, SIZE);
  gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
  gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, depth);
  const status = gl.checkFramebufferStatus(gl.FRAMEBUFFER);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  if (status !== gl.FRAMEBUFFER_COMPLETE) throw new Error(`thumbnail: framebuffer incomplete: ${status}`);

  const pixels = new Uint8Array(SIZE * SIZE * 4);
  const canvas = document.createElement('canvas');
  canvas.width = SIZE;
  canvas.height = SIZE;
  const context = canvas.getContext('2d');
  if (!context) throw new Error('thumbnail: no 2d context');
  const image = context.createImageData(SIZE, SIZE);
  const center = vec3.create();
  const eye = vec3.create();

  return {
    of(model, sequence) {
      const scene = viewer.addScene();
      scene.alpha = false;
      vec3.copy(scene.color, BACKGROUND);
      scene.viewport[0] = 0;
      scene.viewport[1] = 0;
      scene.viewport[2] = SIZE;
      scene.viewport[3] = SIZE;
      scene.camera.perspective(Math.PI / 4, 1, 0.05, 100000);
      const instance = model.addInstance() as Posed;
      instance.setSequence?.(sequence);
      instance.setLoop?.(false);
      scene.addInstance(instance);
      // Frame the rest box from above and in front, as the view's default camera does.
      const b = model.bounds;
      const r = Math.max(b.r, 0.5);
      vec3.set(center, b.x, b.y, b.z);
      vec3.set(eye, b.x + r * 2.2, b.y - r * 2.2, b.z + r * 1.6);
      scene.camera.moveToAndFace(eye, center, [0, 0, 1]);
      vec3.copy(scene.lightPosition, eye);
      // Pose the instance and draw it directly: the offscreen scene has no grid
      // pass, so culling must not decide whether the rest pose is computed.
      instance.updateAnimations(0);
      instance.recalculateTransformation();
      gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
      gl.enable(gl.DEPTH_TEST);
      gl.depthMask(true);
      gl.enable(gl.CULL_FACE);
      scene.startFrame();
      instance.renderOpaque();
      instance.renderTranslucent();
      gl.readPixels(0, 0, SIZE, SIZE, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      instance.detach();
      viewer.removeScene(scene);
      // GL counts rows from the bottom; the canvas from the top.
      for (let y = 0; y < SIZE; y++) {
        const from = (SIZE - 1 - y) * SIZE * 4;
        image.data.set(pixels.subarray(from, from + SIZE * 4), y * SIZE * 4);
      }
      context.putImageData(image, 0, 0);
      return canvas.toDataURL();
    },
  };
}