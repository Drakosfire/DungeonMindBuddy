import type { Content } from "@tiptap/core";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { getCommittedPageSnapshot, getNativeGraphAccessGeneration } from '../api/liveApi';
import { slugifyHeading } from '../markdownReader/markdownReaderHeadingId';
import { PAGE_COMPOSER_EXTENSIONS, PageComposerTools } from '../tiptap/pageComposer/PageRow';
import { MarkdownEditorCore } from '../tiptap/MarkdownEditorCore';
import { useWorkspaceDocumentAuthoring } from '../workspaceDocument/useWorkspaceDocumentAuthoring';
import { BuildDraftRecovery } from '../buildSurface/buildMarkdownCanvasAdapter';
import type { DocumentReference } from './documentReference';

export default function DocumentReferenceEditor({ target, account, expectedDigest, onDismiss, onHold }: {
  target: DocumentReference;
  account: string;
  expectedDigest?: string;
  onDismiss: () => void;
  onHold: (hold: boolean) => void;
}) {
  const [leaveError, setLeaveError] = useState<string>();
  const [leaving, setLeaving] = useState(false);
  const opening = useRef(true);
  const storage = useMemo(() => {
    const scope = JSON.stringify(['buddy:document-window', account, target.worldId]);
    const key = (value: string) => scope + value;
    return {
      getItem: (value: string) => window.localStorage.getItem(key(value)),
      setItem: (value: string, data: string) => window.localStorage.setItem(key(value), data),
      removeItem: (value: string) => window.localStorage.removeItem(key(value)),
    };
  }, [account, target.worldId]);
  const readSnapshot = useCallback(async (id: string) => {
    const generation = getNativeGraphAccessGeneration();
    const snapshot = await getCommittedPageSnapshot(id);
    if (generation !== getNativeGraphAccessGeneration() || snapshot.record.document_id !== target.documentId
      || snapshot.record.world_id !== target.worldId || snapshot.record.kind !== 'worldbuilding_source'
      || snapshot.record.status !== 'active' || snapshot.record.content_status !== 'committed'
      || snapshot.loaded_revision !== snapshot.record.revision) {
      throw new Error('The saved page is no longer available to edit.');
    }
    if (opening.current && expectedDigest && snapshot.content_sha256 !== expectedDigest) {
      throw new Error('The saved page changed since you opened it. Return to the reader and reopen the latest page.');
    }
    opening.current = false;
    return snapshot;
  }, [target.documentId, target.worldId, expectedDigest]);
  const editor = useWorkspaceDocumentAuthoring({
    documentId: target.documentId, surface: 'build', kind: 'worldbuilding_source', storage, readSnapshot,
  });
  const writing = ['preparing', 'committing', 'committed'].includes(editor.phase)
    || (editor.phase === 'committed_verification_pending' && !editor.error);
  const ready = Boolean(editor.editorContent && editor.snapshot) && !['loading', 'unloaded', 'load_error', 'conflict'].includes(editor.phase);
  useLayoutEffect(() => {
    onHold(Boolean(editor.dirty || writing || editor.error || leaving));
  }, [editor.dirty, editor.error, writing, leaving, onHold]);
  useEffect(() => {
    if (!editor.dirty && !writing) return;
    const protect = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener('beforeunload', protect);
    return () => window.removeEventListener('beforeunload', protect);
  }, [editor.dirty, writing]);
  useEffect(() => {
    const instance = editor.editor;
    if (!instance || !ready) return;
    let heading = target.heading;
    try { if (heading) heading = decodeURIComponent(heading); } catch { /* Use the start of the page. */ }
    let found: number | undefined;
    instance.state.doc.descendants((node, offset) => {
      if (found === undefined && heading && node.type.name === 'heading' && slugifyHeading(node.textContent) === heading) found = offset + 1;
    });
    instance.commands.focus(found ?? 1, { scrollIntoView: true });
  }, [editor.editor, target.heading, Boolean(ready)]);

  async function returnToReader() {
    if (writing || leaving) return;
    if (!editor.dirty) { onDismiss(); return; }
    setLeaving(true);
    setLeaveError(undefined);
    try {
      await editor.flushLocalDraft();
      onDismiss();
    } catch (error) {
      setLeaveError(error instanceof Error ? error.message : 'The local draft could not be verified. Keep this editor open.');
      setLeaving(false);
    }
  }

  async function checkSavedVersion() {
    if (writing || leaving) return;
    setLeaving(true);
    setLeaveError(undefined);
    try {
      await editor.flushLocalDraft();
      await editor.reloadFromSnapshot();
    } catch (error) {
      setLeaveError(error instanceof Error ? error.message : 'The local draft could not be verified. Keep this editor open.');
    } finally {
      setLeaving(false);
    }
  }

  return <section className="document-window-editor" aria-label="Edit saved Build page">
    <p role="status">{editor.statusLabel}</p>
    {editor.error && <p role="alert">{editor.error}</p>}
    {leaveError && <p role="alert">{leaveError}</p>}
    {ready && editor.pageComposerEnabled && <PageComposerTools editor={editor.editor}
      disabledReason={editor.pageComposerDisabledReason ?? undefined} />}
    {ready && <MarkdownEditorCore extensions={editor.pageComposerEnabled ? PAGE_COMPOSER_EXTENSIONS : undefined} documentKey={editor.documentKey} content={editor.editorContent as Content}
      ariaLabel="Saved page body" onEditorChange={editor.setEditor} onUpdate={editor.handleEditorUpdate}
      editable={!writing && !leaving} />}
    <BuildDraftRecovery session={{ ...editor, documentId: target.documentId, activeCommand: null }} />
    {editor.phase === 'save_error' && <button type="button" disabled={leaving} onClick={() => void checkSavedVersion()}>
      Check current saved version
    </button>}
    <div className="document-window-editor__actions">
      {ready && <button type="button" onClick={() => void editor.saveMarkdown()} disabled={editor.saveDisabled || leaving}
        title={editor.saveDisabledReason ?? undefined}>Save page</button>}
      <button type="button" onClick={() => void returnToReader()} disabled={writing || leaving}>
        {editor.dirty ? 'Keep draft and return' : 'Return to document'}
      </button>
    </div>
  </section>;
}
