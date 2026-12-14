// The sprite model and instance as the page's (SPEC-VIEWER 6.1). A sprite
// adopts the DDS texture the m3 format's DDS handler loaded; it adds no
// reader. `sprite` is the format code the probes reach it through.

import type { Vec3 } from '../../shared/records';
import type { Quat, RenderScene, SequenceInfo, ViewerInstance, ViewerModel } from '../../page/core/plugin';
import Texture from '@renderer/viewer/texture';
import SpriteModel from './model';
import SpriteInstance from './instance';

export const SPRITE_FORMAT = 'sprite';

export class SpriteView implements ViewerModel {
  readonly format = SPRITE_FORMAT;
  constructor(readonly sprite: SpriteModel) {}
  get bounds(): { readonly r: number } {
    return this.sprite.bounds;
  }
  get vertexMin(): ArrayLike<number> {
    return this.sprite.vertexMin;
  }
  get vertexMax(): ArrayLike<number> {
    return this.sprite.vertexMax;
  }
  get loaded(): boolean {
    return this.sprite.texture.webglResource !== null;
  }
  get undrawn(): readonly string[] {
    return [];
  }
  get textures(): readonly string[] {
    return this.sprite.textureFiles;
  }
  addInstance(): SpriteInstanceView {
    return new SpriteInstanceView(this, this.sprite.addInstance());
  }
}

export class SpriteInstanceView implements ViewerInstance {
  constructor(
    readonly model: SpriteView,
    readonly sprite: SpriteInstance,
  ) {}
  get sequences(): readonly SequenceInfo[] {
    return this.sprite.sequences;
  }
  setLocation(at: Vec3): void {
    this.sprite.setLocation(at);
  }
  setRotation(turn: Quat): void {
    this.sprite.setRotation(turn);
  }
  setScale(by: Vec3): void {
    this.sprite.setScale(by);
  }
  setSequence(index: number): void {
    this.sprite.setSequence(index);
  }
  setLoop(loop: boolean): void {
    this.sprite.loop = loop;
  }
  get timeScale(): number {
    return this.sprite.timeScale;
  }
  set timeScale(value: number) {
    this.sprite.timeScale = value;
  }
  get sequenceEnded(): boolean {
    return this.sprite.sequenceEnded;
  }
  get sequence(): number {
    return this.sprite.sequence;
  }
  get frame(): number {
    return this.sprite.frame;
  }
  get location(): ArrayLike<number> {
    return this.sprite.localLocation;
  }
  get rotation(): ArrayLike<number> {
    return this.sprite.localRotation;
  }
  get scaling(): ArrayLike<number> {
    return this.sprite.localScale;
  }
  show(): void {
    this.sprite.show();
  }
  hide(): void {
    this.sprite.hide();
  }
  get shown(): boolean {
    return this.sprite.rendered;
  }
  attach(scene: RenderScene): void {
    scene.addInstance(this.sprite);
  }
  detach(): void {
    this.sprite.detach();
  }
  get attached(): boolean {
    return Boolean(this.sprite.scene);
  }
  get drawn(): boolean {
    const scene = this.sprite.scene;
    return Boolean(scene && scene.instances.includes(this.sprite));
  }
  get highlight(): number {
    return this.sprite.highlight;
  }
  set highlight(value: number) {
    this.sprite.highlight = value;
  }
  get solidOnly(): boolean {
    return this.sprite.solidOnly;
  }
  set solidOnly(value: boolean) {
    this.sprite.solidOnly = value;
  }
  renderOpaque(): void {
    this.sprite.renderOpaque();
  }
  renderPick(r: number, g: number, b: number): void {
    this.sprite.renderPick(r, g, b);
  }
}

/** An instance's library object; an error when it is not a sprite one. */
export function spriteInstance(instance: ViewerInstance): SpriteInstance {
  if (!(instance instanceof SpriteInstanceView)) throw new Error(`not a sprite instance: ${instance.model.format}`);
  return instance.sprite;
}

const views = new WeakMap<Texture, SpriteView>();

/** The one view of a loaded DDS texture, or null when it is no texture. */
export function adoptSprite(resource: unknown): SpriteView | null {
  if (!(resource instanceof Texture)) return null;
  const known = views.get(resource);
  if (known) return known;
  const view = new SpriteView(new SpriteModel(resource));
  views.set(resource, view);
  return view;
}