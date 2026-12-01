// The texture service of SPEC-VIEWER section 17: what the server says of a
// texture and of an owner, and what the page asks of it. The words variant,
// recipe, skin, owner and bake are those of SPEC-HD-TEXTURES. The pipeline
// writes these shapes (scripts/hdtex/core/view.py); the server passes them on.

import type { DatasetId, GameId } from './protocol';

/** The variant id of the original: no step. */
export const ORIGINAL = 'original';
/** The Original skin: names nothing, every texture shows its original (R-HD-132). */
export const ORIGINAL_SKIN = 'original';
/** What a list shows for a skin name. */
export const skinLabel = (name: string): string => (name === ORIGINAL_SKIN ? 'Original' : name);
/** A skin name: the canonical pattern of hdtex.core skin_names.json (D43, single source). skins.check_name reads that file; this regex is proven equal to it by tests/unit/skin-choices.spec.mjs. */
export const SKIN_NAME = /^(?=.{1,40}$)[A-Za-z0-9_-]+(?: [A-Za-z0-9_-]+)*$/;
/** Why `name` is no skin name; empty: it is one. */
export function skinNameRefusal(name: string): string {
  if (!SKIN_NAME.test(name)) return 'a name is 1 to 40 letters, digits, - or _, with one space between words';
  if (name.toLowerCase() === ORIGINAL_SKIN) return 'Original is the skin that names nothing';
  return '';
}
/** Whether an owner has a skin: Original always. */
export const hasSkin = (owner: { skins: readonly { name: string }[] }, skin: string): boolean => skin === ORIGINAL_SKIN || owner.skins.some((one) => one.name === skin);
/** What a skin of an owner names for a texture now; a texture it does not name shows its original (R-HD-131). The skin must exist (`hasSkin`). */
export function namedIn(owner: { owner: string; skins: readonly { name: string; textures: Record<string, string> }[] }, skin: string, asset: string): string {
  if (skin === ORIGINAL_SKIN) return ORIGINAL;
  const found = owner.skins.find((one) => one.name === skin);
  if (!found) throw new Error(`${owner.owner} has no skin "${skin}"`);
  return found.textures[asset] ?? ORIGINAL;
}
/** Where Save to Skin… sets the picks (R-VIEW-133): a skin made by the save (its name comes from the pipeline), or a skin the owner has. The save changes no bake (R-HD-136, R-PC-56); the Original target and auto re-bake of 2026-11-29 were reverted. */
export type SaveInto = { kind: 'new' } | { kind: 'existing'; skin: string };
/** The target Save to Skin… offers first: the skin the instance shows when the owner has it and it is not Original; else a new skin. */
export const firstSaveInto = (owner: { skins: readonly { name: string }[] }, shown: string | null): SaveInto =>
  shown !== null && shown !== ORIGINAL_SKIN && hasSkin(owner, shown) ? { kind: 'existing', skin: shown } : { kind: 'new' };
/** What a save target names for a texture before the save. A new skin is made from Original, so it names the original. */
export const namedInto = (owner: { owner: string; skins: readonly { name: string; textures: Record<string, string> }[] }, into: SaveInto, asset: string): string =>
  into.kind === 'existing' ? namedIn(owner, into.skin, asset) : ORIGINAL;
/** A bake stands in the owner's chain: its own, or one below (SPEC-VIEWER 17.6.2). */
export const bakeStands = (owner: Pick<OwnerState, 'bake' | 'below'>): boolean => owner.bake !== null || owner.below.some((one) => one.bake !== null);
/**
 * What a pick changes against (R-VIEW-133, operator 2026-11-29): while a bake stands, what the game shows now,
 * for the window's bar and the save dialog alike; else what the target names.
 */
export const applyBase = (owner: Pick<OwnerState, 'owner' | 'bake' | 'below' | 'shows' | 'skins'>, into: SaveInto, asset: string): string =>
  bakeStands(owner) ? (owner.shows[asset] ?? ORIGINAL) : namedInto(owner, into, asset);
/** Joins the steps of a recipe; `@` parts a step's model from its size. */
const JOIN = '+';
const AT = '@';
/** Parts a step's model from its revision: `pbrify~2` is the second make of `pbrify` (SPEC-HD-TEXTURES 4.7). */
const REVISION = '~';

/** A model of the pipeline (SPEC-HD-TEXTURES 4.3). */
export interface TextureModel {
  id: string;
  title: string;
  /** What it does, in one line. */
  note: string;
}

/** How a number stands against its bound (R-VIEW-120). `none`: no limit binds it: the variant is user-made (R-PC-80). */
export type Band = 'ok' | 'near' | 'problem' | 'none';

/** One number of a variant against its bound. A value of null has no finite number. */
export interface TextureNumber {
  limit: string;
  value: number | null;
  bound: number;
  band: Band;
}

/** One variant of a texture: one recipe at one size. */
export interface TextureVariant {
  id: string;
  /** The variant it was made from: `original`, or an id. */
  input: string;
  title: string;
  recipe: string;
  /** By plane: the model its last step ran, or null for a plane it kept. */
  models: Record<string, string | null>;
  size: number;
  /** The recipe's own size: the largest it was made at. */
  own: number;
  /** It must be made again: its original changed since. */
  stale: boolean;
  /** Why it is stale, in words; empty: it is not. */
  staleWhy: string;
  /** Its edges were made for the other rule (tiles or not). It is shown; a request makes a revision beside it. */
  edgesOff: boolean;
  /**
   * The id that serves a request of it (SPEC-HD-TEXTURES 4.7, R-HD-158): its own while it is sound; else the
   * revision the pipeline makes or finds beside it (`pbrify~2@512`). A kept variant is never made again.
   */
  remake: string;
  numbers: TextureNumber[];
  /** The limits it misses, each with its number and bound. */
  problems: { limit: string; value: number | null; bound: number }[];
  /** Why the limits it misses do not block it; empty: they do (O-HD-9). */
  accepted: string;
  /** A person made it, by the transfer of an edit: its numbers have the band `none` and make no problem (R-PC-80). */
  edited: boolean;
  /** The variant its numbers compare with: the nearest user-made one among its inputs; empty: the original (R-PC-83). */
  reference: string;
  /** The hash of its file: the `v` of its URL. */
  sha256: string;
}

/** What one factor of the input's side gives: the side, at most the head's maxSide, and why it cannot be asked for (empty: it can). */
export interface FactorAsk {
  size: number;
  reason: string;
}

/** What a request may ask for from one input: per model, why it is refused (empty: it is not), and per factor what it gives. */
export interface TextureAsk {
  input: string;
  models: Record<string, { reason: string; factors: Record<string, FactorAsk> }>;
}

/** A request that is not done, by its recipe. */
export interface TextureRequest {
  state: 'queued' | 'upscaling' | 'encoding' | 'failed';
  /** Why it failed; empty otherwise. */
  reason: string;
  step: number;
  steps: number;
  planes: number;
  /** The planes of this step whose job is done. */
  done: number;
  /** The id it was asked as: what Ask Again asks for (R-VIEW-146). Empty: the transfer of an edit, which no request makes again. */
  variant: string;
  /** Its start, in seconds since 1970; null: not known. */
  since: number | null;
}

/** What the server says of one texture (17.2). */
export interface TextureState {
  asset: string;
  kind: string;
  users: string[];
  tiles: boolean;
  /** The pipeline has read its role and size. False: `reason` and `asks` are empty; the judge route reads them. */
  judged: boolean;
  /** Why it cannot be upscaled; empty: it can. */
  reason: string;
  /** It has a colour plane: without one, every model is `fast` (R-HD-122). */
  colour: boolean;
  /** Largest first within each recipe. */
  variants: TextureVariant[];
  asks: TextureAsk[];
  /** By recipe: the requests that are not done. */
  requests: Record<string, TextureRequest>;
  /** A texture baked on its own (terrain): its variant id; null: none. */
  bake: string | null;
  /** Why that bake would be refused; empty: it would not. */
  bakeProblem: string;
  /** What the package holds of that terrain bake, and whether it is the file the bake names. Null: nothing. (D38: distinct from an owner's `packaged` boolean.) */
  terrainPackage: { variant: string | null; held: boolean } | null;
  /**
   * Each owner of the dataset whose bake or skin names a variant of it other than the original (R-HD-156):
   * sorted by owner, the bake before the skins. The pipeline works it out; nothing here does.
   */
  namedBy: TextureNamedBy[];
}

/** One owner that names a variant of a texture: by its bake (`baked`), or by a skin. */
export interface TextureNamedBy {
  owner: string;
  skin: string;
  variant: string;
  baked: boolean;
}

/** The users badge of a row's thumbnail (R-VIEW-160, R-VIEW-161). */
export interface UsersBadge {
  /** The model files that read the texture, from 2 up; null: one file reads it, and the badge only says who bakes it. */
  count: number | null;
  /** Its hover: the model files, then the other owners that bake a variant, one per line. */
  title: string;
  /** Another owner than the window's bakes a variant of it: the badge is amber. */
  sharedBake: boolean;
}

/**
 * The badge of a texture in a window on `owner` (null: on no owner, so every bake is another's). Null: no badge:
 * fewer than 2 model files read it and no other owner bakes a variant of it.
 */
export function usersBadge(state: Pick<TextureState, 'users' | 'namedBy'>, owner: string | null): UsersBadge | null {
  const bakers = [...new Set(state.namedBy.filter((one) => one.baked && one.owner !== owner).map((one) => one.owner))];
  const count = state.users.length >= 2 ? state.users.length : null;
  if (count === null && bakers.length === 0) return null;
  const lines = [
    ...(count === null ? [] : [`read by ${count} model files`, ...state.users]),
    ...(bakers.length ? [`baked by ${bakers.length} other owner${bakers.length === 1 ? '' : 's'}`, ...bakers] : []),
  ];
  return { count, title: lines.join('\n'), sharedBake: bakers.length > 0 };
}

/** The lines of "named by" (R-VIEW-161): "<owner> · <skin> · <variant>", the bakes first, each marked "baked". */
export function namedByLines(state: Pick<TextureState, 'namedBy'>): string[] {
  const line = (one: TextureNamedBy): string => `${one.owner} · ${one.skin} · ${one.variant}${one.baked ? ' · baked' : ''}`;
  return [...state.namedBy.filter((one) => one.baked), ...state.namedBy.filter((one) => !one.baked)].map(line);
}

/** What the Delete Variant dialog says of other owners (R-VIEW-162): a head line, and one line per skin or bake. */
export interface RemovalWarning {
  head: string;
  lines: string[];
}

/**
 * Who else names `variant` of a texture, for a window on `owner` (null: on no owner, so every entry is another's):
 * "<owner> · <skin>", the bakes first, each marked "(baked)". Nobody: the head says so, and there is no line.
 */
export function removalWarning(state: Pick<TextureState, 'namedBy'>, variant: string, owner: string | null): RemovalWarning {
  const others = state.namedBy.filter((one) => one.variant === variant && one.owner !== owner);
  const lines = [...others.filter((one) => one.baked), ...others.filter((one) => !one.baked)].map((one) => `${one.owner} · ${one.skin}${one.baked ? ' (baked)' : ''}`);
  if (lines.length === 0) return { head: 'No other owner names it.', lines };
  return { head: lines.length === 1 ? '1 skin or bake of another owner names it:' : `${lines.length} skins or bakes of other owners name it:`, lines };
}

/** One skin of an owner. */
export interface TextureSkin {
  name: string;
  /** Asset to variant id; an asset it does not name shows its original. */
  textures: Record<string, string>;
}

/** What the server says of one owner (17.2). */
export interface OwnerState {
  owner: string;
  title: string;
  layer: 'unit' | 'actor' | 'model';
  textures: string[];
  /** The owners below it, nearest first, each with its baked skin. */
  below: { owner: string; bake: string | null }[];
  skins: TextureSkin[];
  /** The name the pipeline gives the next skin made without one (scripts/hdtex/core/skins.py `next_new`). */
  next: string;
  /** Per asset: what the owner shows now: its bake, else the nearest bake below, else the original. */
  shows: Record<string, string>;
  bake: { skin: string; textures: Record<string, string> } | null;
  /** The package holds the bake as it is: its map matches and its files' hashes match the variant files now (R-HD-160). */
  held: boolean;
  /** The package holds the bake the owner shows (its own or one below); false: none (O-VSPEC-7). */
  packaged: boolean;
  /** Whose bake the owner shows: the owner and skin; null: no bake. The In game tile names it (O-VSPEC-7). */
  baker: { owner: string; skin: string } | null;
}

/** What holds for every texture of a dataset. */
export interface TexturesHead {
  /** How many times its input's side a request may ask for (R-HD-123). */
  factors: number[];
  /** The largest side a request may ask for: the setting TEXTURE_MAX_SIDE. */
  maxSide: number;
  models: TextureModel[];
  limits: { limit: string; info: string }[];
  /** Why the game bakes nothing (R-VIEW-151); empty: it bakes. */
  bake: string;
  /** The hash of the code that wrote its states (scripts/hdtex/core/view.py `code`). At its start the server indexes a head of other code again. */
  code: string;
}

/** A head before the first answer: nothing offered, nothing refused. */
export const EMPTY_HEAD: TexturesHead = { factors: [], maxSide: 0, models: [], limits: [], bake: '', code: '' };

/** The head of an answer, without its body. */
export const headPart = (body: TexturesHead): TexturesHead => ({ factors: body.factors, maxSide: body.maxSide, models: body.models, limits: body.limits, bake: body.bake, code: body.code });

/** GET /api/<game>/textures. */
export interface TexturesBody extends TexturesHead {
  textures: TextureState[];
  /** The assets asked for that are no texture of the dataset. */
  unknown: string[];
}

/** What a skin change or a bake answers: the owner's state. */
export interface OwnerBody extends TexturesHead {
  owner: OwnerState;
}

/** GET /api/<game>/textures/owner. Null: the index holds no such owner with textures. That is an answer, not an error. */
export interface OwnerLookup extends TexturesHead {
  owner: OwnerState | null;
}

/** POST /api/<game>/textures/judge: the textures whose role and size the pipeline is to read. */
export interface TextureJudgeAsk {
  assets: string[];
}

/** POST /api/<game>/textures/request: one variant, from an input, by a model, at a factor of the input's side; or at the size of a known variant id (Ask Again). One of the two. */
export interface TextureRequestAsk {
  asset: string;
  input: string;
  model: string;
  factor?: number;
  size?: number;
}

/** POST /api/<game>/textures/remove: one variant of an asset (R-HD-146). */
export interface TextureRemoveAsk {
  asset: string;
  variant: string;
}

/** POST /api/<game>/textures/skin: one change of SPEC-HD-TEXTURES 4.8. */
export type SkinAsk =
  /** `name` null: the next New Skin N (R-HD-137). */
  | { owner: string; action: 'copy'; name: string | null; from: string }
  | { owner: string; action: 'rename'; name: string; new: string }
  | { owner: string; action: 'delete'; name: string }
  | { owner: string; action: 'set'; name: string; asset: string; variant: string | null }
  /** `name` null: the next New Skin N. */
  | { owner: string; action: 'upscale'; name: string | null; from: string; model: string; factor: number };

/** What a skin upscale did: the variants it requested, and the textures that keep what the source shows, with why. */
export interface SkinUpscaled {
  requests: Record<string, string>;
  kept: Record<string, string>;
  /** The requests that did not start. */
  failed: { asset: string; variant: string; error: string }[];
}

/** POST /api/<game>/textures/skin: the owner, and for an upscale what it did. */
export interface SkinBody extends OwnerBody {
  upscaled: SkinUpscaled | null;
  /** The skin a copy or an upscale made; null for the other changes. */
  made: string | null;
}

/** POST /api/<game>/textures/bake: an owner's skin, or a texture's variant. */
export type BakeAsk = { owner: string; skin: string } | { asset: string; variant: string };

/** POST /api/<game>/textures/unbake. */
export type UnbakeAsk = { owner: string } | { asset: string };

/** The reply of bake and unbake: the owner's state, or the texture's. */
export type BakeBody = OwnerBody | TexturesBody;

/** A variant id: the input's steps, then the model at the size. */
export const variantId = (input: string, model: string, size: number): string => `${input === ORIGINAL ? '' : input + JOIN}${model}${AT}${size}`;

/**
 * The input, model and size a variant id was asked as; null: its last step is no model and size (an edit).
 * The model is the step's without its revision (`pbrify` of `pbrify~2@512`): the pipeline picks the id that
 * serves the request (R-HD-158).
 */
export function askOf(asset: string, variant: string): TextureRequestAsk | null {
  const at = variant.lastIndexOf(AT);
  const join = variant.lastIndexOf(JOIN);
  const size = Number(variant.slice(at + 1));
  if (at < 0 || at < join || !Number.isInteger(size) || size <= 0) return null;
  const [model = ''] = variant.slice(join + 1, at).split(REVISION);
  return { asset, input: join < 0 ? ORIGINAL : variant.slice(0, join), model, size };
}

/** The recipe of a variant: the id without its last size. */
export function recipeOf(variant: string): string {
  const at = variant.lastIndexOf(AT);
  return at < 0 ? variant : variant.slice(0, at);
}

/** The order the page shows variants in: by recipe name, then by size, smallest first (SPEC-VIEWER 17.6.1). */
export function shownOrder<T extends Pick<TextureVariant, 'recipe' | 'size'>>(variants: readonly T[]): T[] {
  return [...variants].sort((a, b) => a.recipe.localeCompare(b.recipe) || a.size - b.size);
}

/** A variant that may be shown or baked (R-HD-90, R-HD-102). */
export const isUsable = (variant: TextureVariant): boolean => !variant.stale && (variant.problems.length === 0 || Boolean(variant.accepted));

/** The worst band of a variant's numbers. A user-made variant has none. */
export function bandOf(variant: TextureVariant): Band {
  if (variant.edited) return 'none';
  if (variant.numbers.some((number) => number.band === 'problem')) return 'problem';
  return variant.numbers.some((number) => number.band === 'near') ? 'near' : 'ok';
}

/** The models a request from `input` may use, and what each factor gives. Empty: none (not judged, or no such input). */
export const asksFrom = (state: TextureState, input: string): TextureAsk['models'] => state.asks.find((ask) => ask.input === input)?.models ?? {};

/** The routes of the texture service, as the page builds them. */
export const textureRoutes = {
  states: (game: GameId, dataset: DatasetId, assets: readonly string[]): string => {
    const query = new URLSearchParams({ dataset });
    for (const asset of assets) query.append('asset', asset);
    return `/api/${game}/textures?${query}`;
  },
  owner: (game: GameId, dataset: DatasetId, owner: string): string => `/api/${game}/textures/owner?${new URLSearchParams({ dataset, owner })}`,
  judge: (game: GameId, dataset: DatasetId): string => `/api/${game}/textures/judge?${new URLSearchParams({ dataset })}`,
  request: (game: GameId, dataset: DatasetId): string => `/api/${game}/textures/request?${new URLSearchParams({ dataset })}`,
  remove: (game: GameId, dataset: DatasetId): string => `/api/${game}/textures/remove?${new URLSearchParams({ dataset })}`,
  log: (game: GameId, dataset: DatasetId, asset: string, recipe: string): string => `/api/${game}/textures/log?${new URLSearchParams({ dataset, asset, recipe })}`,
  skin: (game: GameId, dataset: DatasetId): string => `/api/${game}/textures/skin?${new URLSearchParams({ dataset })}`,
  bake: (game: GameId, dataset: DatasetId): string => `/api/${game}/textures/bake?${new URLSearchParams({ dataset })}`,
  unbake: (game: GameId, dataset: DatasetId): string => `/api/${game}/textures/unbake?${new URLSearchParams({ dataset })}`,
  file: (game: GameId, dataset: DatasetId, asset: string, variant: string, version: string): string => `/api/${game}/textures/file?${new URLSearchParams({ dataset, asset, variant, v: version })}`,
};
