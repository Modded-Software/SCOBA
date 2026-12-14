// The gallery: one category dropdown and one pane per category of the
// current dataset, built from what the server sends (/api/<game>/categories,
// SPEC-VIEWER 10.1). No game has gallery code of its own (R-VIEW-25): the
// rows, the filters and the preview card come from the categories, the
// record rows and the game's describe. Built again when the dataset changes;
// the category shown stays when the new dataset has it. The scene list is
// ui/instances.ts.

import type { GalleryTool, RowDrag, UiService } from '../../core/context';
import type { EventBus, ViewerEvents } from '../../core/bus';
import { byId, make } from '../../core/dom';
import { stepSelect } from '../components/stepper';
import { buildPane, type Pane, type PaneDeps } from './pane';

export type GalleryApi = Pick<UiService, 'galleryQuery' | 'addGalleryTool' | 'setRowDrag'>;

export type GalleryDeps = Omit<PaneDeps, 'tools' | 'drag'> & { readonly events: EventBus<ViewerEvents> };

export function installGallery(deps: GalleryDeps): GalleryApi {
  const tools: GalleryTool[] = [];
  let drag: RowDrag | null = null;
  const tabs = byId('tabs');
  const panel = byId('gallery');
  const panes = new Map<string, Pane>();
  let shown: string | null = null;
  /** The one category dropdown of every game (R-VIEW-164): its options are the current dataset's categories. */
  let picker: HTMLSelectElement | null = null;
  /** The panes whose first page was asked for: each loads when its tab is first shown. */
  const started = new Set<string>();
  /** Counts the builds, so a slow categories answer for an earlier dataset is dropped. */
  let build = 0;

  function showTab(id: string): void {
    shown = id;
    if (picker) picker.value = id;
    for (const [other, pane] of panes) {
      pane.node.hidden = other !== id;
    }
    const pane = panes.get(id);
    if (pane?.loadsWhenShown && !started.has(id)) {
      started.add(id);
      pane.relist().catch(deps.status.reportFailure);
    }
  }

  async function setupGallery(): Promise<void> {
    const mine = ++build;
    // A ground category has no tab: its records are chosen with the ground
    // button only (R-VIEW-107, operator 2026-11-25).
    const ground = new Set(deps.games.plugin().categories.filter((category) => category.ground).map((category) => category.id));
    const categories = (await deps.api.categories()).filter((category) => !ground.has(category.id));
    if (mine !== build) return;
    // The search text stays over a rebuild; the filters start at "any" (their values are the new dataset's).
    const searches = new Map([...panes].map(([id, pane]) => [id, pane.query()['q'] ?? '']));
    for (const pane of panes.values()) {
      pane.node.remove();
      pane.dispose();
    }
    panes.clear();
    started.clear();
    // One dropdown for every game's categories (R-VIEW-164), not a row of tabs.
    picker = stepSelect(make('select', { id: 'category-select', title: 'category' }));
    picker.replaceChildren(...categories.map((category) => make('option', { value: category.id, textContent: category.label })));
    picker.addEventListener('change', () => showTab(picker!.value));
    tabs.replaceChildren(picker);
    for (const category of categories) {
      const pane = buildPane({ ...deps, tools, drag }, category, searches.get(category.id) ?? '');
      panes.set(category.id, pane);
      panel.append(pane.node);
    }
    const first = categories[0];
    if (first) showTab(shown !== null && panes.has(shown) ? shown : first.id);
    // A pane that loads when shown starts in showTab; here it loads nothing.
    await Promise.all([...panes.values()].filter((pane) => !pane.loadsWhenShown).map((pane) => pane.relist()));
  }

  // Built at startup, and again for each dataset (and game) change.
  deps.events.on('startup', ({ wait }) => wait(setupGallery()));
  deps.events.on('dataset-changed', () => {
    setupGallery().catch(deps.status.reportFailure);
  });

  function galleryQuery(category: string): Record<string, string> {
    const pane = panes.get(category);
    if (!pane) throw new Error(`gallery: no category "${category}"`);
    return pane.query();
  }

  return {
    galleryQuery,
    addGalleryTool(tool) {
      if (tools.some((t) => t.id === tool.id)) throw new Error(`gallery: two tools "${tool.id}"`);
      tools.push(tool);
    },
    setRowDrag(next) {
      if (drag) throw new Error('gallery: the row drag is set already');
      drag = next;
    },
  };
}
