import type { Editor } from '@tiptap/core';
import { admitMarkdownInsertion, insertReviewedMarkdownAtAnchor } from '../documentEditing/markdownInsertion';
import { pickMediaInsertion } from '../documentEditing/pickMediaInsertion';
import { mediaMarkdown, MEDIA_ASSET_ID } from './mediaReferences';

export type DocumentMediaState = { editor: Editor; identity: string; version: string; canEdit: boolean };
export type DocumentMediaCapture = { editor: Editor; identity: string; version: string; caret: number; fixed?: boolean; editorJson: string };
export type DocumentMediaBridge = {
  pickInsertion: (options: { assetId: string; signal: AbortSignal; mode: 'click' | 'drag' }) => Promise<DocumentMediaCapture>;
  captureAt?: (position: number) => DocumentMediaCapture;
  insert: (capture: DocumentMediaCapture, assetId: string, alt: string) => void;
};

/** No document/store semantics here: the mounted host owns its writer and version. */
export function createDocumentMediaBridge(getCurrent: (position?: number) => DocumentMediaState | null): DocumentMediaBridge {
  const applied = new WeakSet<DocumentMediaCapture>();
  function same(start: DocumentMediaState, position?: number) {
    const now = getCurrent(position);
    return !!now?.canEdit && !now.editor.isDestroyed && now.editor.isEditable && now.editor === start.editor
      && now.identity === start.identity && now.version === start.version;
  }
  return {
    captureAt(position) {
      const start = getCurrent(position);
      if (!start || !same(start, position)) throw new Error('Open the editable document before placing this image.');
      return { ...start, fixed: true, caret: position, editorJson: JSON.stringify(start.editor.getJSON()) };
    },
    async pickInsertion(options) {
      const current = getCurrent(); const start = current ? { ...current } : null;
      if (!start || !same(start)) throw new Error('Open the editable document before placing this image.');
      return pickMediaInsertion({ ...options, editor: start.editor, isCurrent: () => same(start), capture: async () => {
        if (!same(start) || !start.editor.state.selection.empty) throw new Error('The document or insertion point changed. Place the image again.');
        return { editor: start.editor, identity: start.identity, version: start.version,
          caret: start.editor.state.selection.from, editorJson: JSON.stringify(start.editor.getJSON()) };
      } });
    },
    insert(capture, assetId, alt) {
      if (applied.has(capture)) throw new Error('This image has already been placed.');
      if (!same({ ...capture, canEdit: true }, capture.fixed ? capture.caret : undefined) || !MEDIA_ASSET_ID.test(assetId)) throw new Error('The document changed. Place the image again.');
      const admitted = admitMarkdownInsertion(mediaMarkdown(assetId, alt));
      if (!capture.fixed && (!capture.editor.state.selection.empty || capture.editor.state.selection.from !== capture.caret)) {
        throw new Error('The page or insertion point changed. Place the image again.');
      }
      // Artwork follows the clicked top-level block; splitting prose can change its Markdown.
      const point = capture.editor.state.doc.resolve(capture.caret);
      const afterBlock = point.depth > 0 ? point.after(1) : capture.caret;
      insertReviewedMarkdownAtAnchor(capture.editor, afterBlock, admitted.content, capture.editorJson);
      applied.add(capture);
    },
  };
}
