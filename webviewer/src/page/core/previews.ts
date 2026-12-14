// Small pictures of texture files (the skin editor, the ground picker, the
// texture browser's rows), decoded in the page from the file itself
// (core/ddsdecode.ts) with the file's alpha applied, one per URL, until cleared.

import { decodeDdsThumbnail, fetchTexture } from './ddsdecode';
import { make, messageOf } from './dom';

export interface Previews {
  /** An image of the file at `url`, its alpha applied; on a failure, a box that says why. */
  node(url: string): HTMLElement;
  /** Forget every picture and free its object URL. */
  clear(): void;
}

export function createPreviews(): Previews {
  let urls: string[] = [];
  let made = new Map<string, Promise<string>>();

  function image(url: string): Promise<string> {
    let found = made.get(url);
    if (!found) {
      found = fetchTexture(url).then(async (response) => decodeDdsThumbnail(await response.arrayBuffer(), urls));
      made.set(url, found);
    }
    return found;
  }

  function node(url: string): HTMLElement {
    const box = make('span', { className: 'tex-preview loading' });
    image(url).then(
      (src) => {
        box.className = 'tex-preview';
        box.replaceChildren(make('img', { src, alt: '', draggable: false }));
      },
      (error: unknown) => {
        box.className = 'tex-preview failed';
        box.title = `no picture: ${messageOf(error)}`;
        box.textContent = '?';
      },
    );
    return box;
  }

  function clear(): void {
    for (const url of urls) URL.revokeObjectURL(url);
    urls = [];
    made = new Map();
  }

  return { node, clear };
}
