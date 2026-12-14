// Drag a gallery row into the view: a record of a category, or a bare model
// file. While dragged, a preview stands on the ground under the pointer; a
// drop adds it there, looking as the preview did. The gallery rows call it
// through ui.setRowDrag. The tests read the preview as
// scobaeditor.state().dragPreview.

import type { AddOptions, DragPreviewState, Vec2 } from '../../core/types';
import type { Feature } from '../../core/context';
import type { GameRecord, Placement, ViewerInstance } from '../../core/plugin';

interface Preview {
  /** The drag type carried: a record category's, or the file type. */
  type: string;
  /** What the drop adds: the record's id, or the file path. */
  id: string;
  /** The state's kind: the category's noun, or "file". */
  kind: string;
  /** The game's placement, once read: its variant and angle are what a drop keeps. */
  placement: Placement | null;
  instance: ViewerInstance | null;
  pick: number;
  at: Vec2 | null;
  /** Add the dragged thing at the drop's options. */
  add: (options: AddOptions) => Promise<unknown>;
}

export const dragFeature: Feature = {
  id: 'drag',
  install({ render, scene: items, games, api, camera, status, ui, testApi }) {
    const { canvas, scene } = render;
    // The gallery game at call time: the game tabs change it.
    const game = games.plugin;

    // One drag type per record category; the data is the record's id.
    const dragType = (noun: string): string => `application/x-${game().id}-${noun}`;
    // A bare model file carries its path under one type of its own.
    const fileType = (): string => `application/x-${game().id}-file`;

    /** While a row is dragged: its preview; otherwise null. */
    let preview: Preview | null = null;

    /** Build the preview's instance from a placement, hidden until over the ground. */
    async function loadPreview(mine: Preview, placement: Placement, dataset: string, record: GameRecord | null): Promise<void> {
      // A backdrop is not placed (a drop sets it as the sky): no preview.
      if (placement.asBackdrop) return;
      mine.placement = placement;
      const model = await render.loadModel(api.modelUrl(placement.file, dataset), api.pathSolver(dataset));
      if (preview !== mine) return; // the drag ended meanwhile
      if (!model) throw new Error('cannot load ' + placement.file);
      const instance = model.addInstance();
      const sequence = game().restSequence(instance.sequences);
      instance.setSequence(sequence);
      instance.setLoop(true);
      instance.timeScale = game().playRate(record, instance.sequences[sequence]);
      instance.setScale(placement.scale);
      const half = (placement.rot * Math.PI) / 360;
      instance.setRotation([0, 0, Math.sin(half), Math.cos(half)]);
      const { teamColor } = render.formatOf(model).capabilities(instance);
      if (teamColor) teamColor.set(0);
      instance.hide();
      instance.attach(scene);
      mine.instance = instance;
      placePreview();
    }

    /** Load a dragged record's model. */
    async function startPreview(type: string, kind: string, id: string, read: () => Promise<{ placement: Placement; dataset: string; record: GameRecord | null }>, add: Preview['add']): Promise<void> {
      endPreview();
      const mine: Preview = { type, kind, id, placement: null, instance: null, pick: Math.random(), at: null, add };
      preview = mine;
      status.pending++;
      try {
        const { placement, dataset, record } = await read();
        // The variant and angle are chosen now, so the drop matches the preview.
        await loadPreview(mine, placement, dataset, record);
      } catch (error) {
        status.setStatus(error instanceof Error ? error.message : String(error), { failure: true });
        throw error;
      } finally {
        status.pending--;
      }
    }

    /** Show the preview at its ground point, or hide it when it has none. */
    function placePreview(): void {
      if (!preview || !preview.instance || !preview.placement) return;
      if (!preview.at) {
        preview.instance.hide();
        return;
      }
      preview.instance.setLocation([preview.at[0], preview.at[1], preview.placement.height]);
      preview.instance.show();
    }

    function endPreview(): void {
      if (preview && preview.instance) preview.instance.detach();
      preview = null;
    }

    /** dragstart on a record row: `noun` names the record's category ("unit"). */
    function startDrag(e: DragEvent, record: { id: string; name: string }, noun: string): void {
      const category = games.categoryOf(noun);
      const type = dragType(category.noun);
      if (e.dataTransfer) {
        e.dataTransfer.setData(type, record.id);
        e.dataTransfer.setData('text/plain', record.name);
        e.dataTransfer.effectAllowed = 'copy';
      }
      startPreview(
        type,
        category.noun,
        record.id,
        async () => {
          const read = await api.record(category.id, record.id);
          return { placement: game().place(category.id, read, { pick: preview?.pick ?? Math.random() }), dataset: read.dataset, record: read };
        },
        (options) => items.addRecord(category.id, record.id, options),
      ).catch(status.reportFailure);
    }

    /** dragstart on a model file row: the path is the data. */
    function startFile(e: DragEvent, path: string): void {
      const type = fileType();
      if (e.dataTransfer) {
        e.dataTransfer.setData(type, path);
        e.dataTransfer.setData('text/plain', path);
        e.dataTransfer.effectAllowed = 'copy';
      }
      startPreview(
        type,
        'file',
        path,
        async () => ({ placement: game().placeFile(path, { pick: preview?.pick ?? Math.random() }), dataset: api.requireDataset(api.currentDataset(game().id), game().id), record: null }),
        (options) => items.add(path, options),
      ).catch(status.reportFailure);
    }

    /** The drag type this view accepts, or null for any other drag. */
    function carried(e: DragEvent): string | null {
      if (!e.dataTransfer) return null;
      const types = [...e.dataTransfer.types];
      const file = fileType();
      if (types.includes(file)) return file;
      return game().categories.map((category) => dragType(category.noun)).find((type) => types.includes(type)) ?? null;
    }

    canvas.addEventListener('dragover', (e) => {
      if (!carried(e)) return;
      e.preventDefault();
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
      canvas.classList.add('drop');
      camera.setPointer(camera.eventGround(e));
      if (preview) {
        preview.at = camera.pointer();
        placePreview();
      }
    });
    canvas.addEventListener('dragleave', () => {
      canvas.classList.remove('drop');
      camera.setPointer(null);
      if (preview) {
        preview.at = null;
        placePreview();
      }
    });
    canvas.addEventListener('drop', (e) => {
      canvas.classList.remove('drop');
      const type = carried(e);
      if (!type) return;
      e.preventDefault();
      // The preview's choices, when it got as far as making them.
      const seen = preview && preview.placement ? preview.placement : null;
      const pick = preview ? preview.pick : undefined;
      const add = preview ? preview.add : null;
      const id = e.dataTransfer ? e.dataTransfer.getData(type) : '';
      endPreview();
      const point = camera.eventGround(e);
      if (!point) {
        status.setStatus('drop it on the ground, not above the horizon');
        return;
      }
      // The same scale pick as the preview, and its variant and angle, so it looks as it did.
      const options: AddOptions = { x: point[0], y: point[1] };
      if (pick !== undefined) options.pick = pick;
      if (seen) Object.assign(options, { variant: seen.variant, rot: seen.rot });
      if (add) add(options).catch(status.reportFailure);
      else if (type === fileType()) items.add(id, options).catch(status.reportFailure);
      else {
        const category = game().categories.find((one) => dragType(one.noun) === type);
        if (category) items.addRecord(category.id, id, options).catch(status.reportFailure);
      }
    });

    /** The drag preview, for the tests: null when nothing is dragged. */
    function previewState(): DragPreviewState | null {
      if (!preview) return null;
      return {
        kind: preview.kind,
        unit: preview.id,
        variation: preview.placement ? preview.placement.variant : null,
        rot: preview.placement ? preview.placement.rot : 0,
        loaded: Boolean(preview.instance),
        shown: Boolean(preview.instance && preview.instance.shown),
        location: preview.instance ? Array.from(preview.instance.location) : null,
      };
    }

    ui.setRowDrag({ start: startDrag, startFile, end: endPreview });
    testApi.statePart('dragPreview', previewState);
  },
};