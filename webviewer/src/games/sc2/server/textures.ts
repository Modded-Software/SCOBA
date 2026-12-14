// The texture browser's listing (SPEC-VIEWER 17.9): every DDS file the
// dataset can serve, one record per in-model asset path, in groups so a
// person can look at e.g. button icons only. The files are the game
// storage's and the dataset's map layer. Each lies where the pipeline's
// origin table says (R-VIEW-112). The groups: button icons (btn-), ui
// (ui_), terrain (the pipeline's terrain kind), other (the rest). A
// texture the pipeline's state index holds is `indexed`: the texture
// window shows its states and variants; one it does not hold (a button
// icon) is shown bare.

import type { Page } from '../../../shared/records';
import { HttpError } from '../../../server/core/backend';
import type { TextureService } from '../../../server/core/textures';
import type { TextureBrowseRecord } from '../shared/records';
import type { Dataset } from './loaded';
import type { Storage } from './storage';

/** The category id, as the page names it too. */
export const TEXTURES = 'textures';

/** How the pipeline begins the origin of a file of a dataset's own layer (scripts/hdtex/sc2/storage.py). */
export const OWN = 'dataset\\';

/** The groups a texture may be in, in the filter's order. */
export const GROUPS: readonly { value: string; label: string }[] = [
  { value: 'buttons', label: 'button icons' },
  { value: 'ui', label: 'ui' },
  { value: 'terrain', label: 'terrain' },
  { value: 'other', label: 'other' },
];

const labelOf = (group: string): string => GROUPS.find((one) => one.value === group)?.label ?? group;

/** The group of one file: its name first, then the pipeline's kind. */
function groupOf(name: string, kind: string | undefined): string {
  if (name.startsWith('btn-')) return 'buttons';
  if (name.startsWith('ui_')) return 'ui';
  return kind === 'terrain' ? 'terrain' : 'other';
}

/** The sorted DDS keys of a dataset, kept until its reload: the files change only then. */
const keysOf = new Map<string, string[]>();

/** Forget a dataset's kept keys: its files were loaded again. */
export function forgetTextures(dataset: string): void {
  keysOf.delete(dataset);
}

function keys(data: Dataset, storage: Storage): string[] {
  let found = keysOf.get(data.id);
  if (!found) {
    found = [...new Set([...data.assets.overlay.keys(), ...storage.stored.keys()])].filter((key) => key.endsWith('.dds')).sort();
    keysOf.set(data.id, found);
  }
  return found;
}

/** One record of a DDS key; null when the dataset cannot serve it. */
function recordOf(data: Dataset, origins: ReadonlyMap<string, string>, kinds: ReadonlyMap<string, string>, key: string): TextureBrowseRecord | null {
  const origin = origins.get(key);
  const servable = origin === undefined ? data.assets.get(key) : origin.startsWith(OWN) ? data.assets.overlay.get(key) : origin;
  if (servable === undefined) return null;
  const name = key.split('\\').pop() ?? key;
  const kind = kinds.get(key);
  const group = groupOf(name, kind);
  const notes = [labelOf(group)];
  if (data.assets.overlay.has(key)) notes.push('map layer');
  if (kind === undefined) notes.push('not in the texture index');
  return { id: key, name, sub: notes.join(' · '), icon: null, placeable: true, notPlaceableAs: null, file: servable, texture: servable, group, indexed: kind !== undefined, dataset: data.id };
}

/** One page of the dataset's textures that hold every query word, in the group asked (null: any). */
export function searchTextures(data: Dataset, storage: Storage, service: TextureService, query: string, group: string | null, offset: number, limit: number): Page<TextureBrowseRecord> {
  if (group !== null && !GROUPS.some((one) => one.value === group)) throw new HttpError(400, { error: `group is one of ${GROUPS.map((one) => one.value).join(', ')}`, group });
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const kinds = service.assets(data.id);
  const hits = keys(data, storage).filter((key) => {
    const name = key.split('\\').pop() ?? key;
    if (group === 'buttons' && !name.startsWith('btn-')) return false;
    if (group === 'ui' && !name.startsWith('ui_')) return false;
    if (group === 'terrain' && kinds.get(key) !== 'terrain') return false;
    if (group === 'other' && (name.startsWith('btn-') || name.startsWith('ui_') || kinds.get(key) === 'terrain')) return false;
    return words.every((word) => key.includes(word));
  });
  const origins = service.origins(data.id);
  const items = hits.slice(offset, offset + limit).flatMap((key) => {
    const record = recordOf(data, origins, kinds, key);
    return record === null ? [] : [record];
  });
  return { total: hits.length, items };
}

/** One texture record; 404 when the dataset serves no such DDS file. */
export function textureRecord(data: Dataset, storage: Storage, service: TextureService, id: string): TextureBrowseRecord {
  const key = id.toLowerCase().replaceAll('/', '\\');
  const notFound = new HttpError(404, { error: 'not found', id, dataset: data.id });
  if (!keys(data, storage).includes(key)) throw notFound;
  const record = recordOf(data, service.origins(data.id), service.assets(data.id), key);
  if (record === null) throw notFound;
  return record;
}
