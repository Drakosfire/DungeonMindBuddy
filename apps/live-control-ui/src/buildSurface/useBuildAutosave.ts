import { requiresManualSave } from "../workspaceDocument/draftSavePolicy";
import { useEffect, useRef, useState } from "react";

import type { DurableSaveState } from "../components/DurableSaveStatus";
import type { MarkdownCanvasSessionValue } from "../markdownCanvas/MarkdownCanvasSession";
import { DOCUMENT_SAVE_COMMAND_ID } from "../markdownCanvas/markdownCanvasTypes";

const AUTOSAVE_DELAY_MS = 800;
const ISOLATED_EDIT_DELAY_MS = 350;

type EditorEdit = {
  documentKey: string;
  editor: NonNullable<MarkdownCanvasSessionValue["editor"]>;
  at: number;
  isolated: boolean;
};

export function buildSaveStateFor(session: MarkdownCanvasSessionValue): DurableSaveState {
  if (session.settings?.failed || session.settings?.storageError || session.settings?.invalid) return "needs-attention";
  if (session.phase === "load_error" || session.phase === "conflict" || session.phase === "save_error" || session.error) {
    return "needs-attention";
  }
  if (session.phase === "unloaded" || session.phase === "loading" || !session.record || !session.snapshot) {
    return "checking";
  }
  if (session.activeCommand?.id === DOCUMENT_SAVE_COMMAND_ID || session.phase === "preparing" || session.phase === "committing") {
    return "saving";
  }
  if (session.settings?.pending) return session.activeCommand ? "saving" : "unsaved";
  if (session.dirty) {
    if (session.activeCommand) return "unsaved";
    return session.saveDisabled ? "needs-attention" : "unsaved";
  }
  if (session.phase === "committed_verification_pending") return "checking";
  return hasMatchingCommittedSnapshot(session) ? "saved" : "draft";
}

function hasMatchingCommittedSnapshot(session: MarkdownCanvasSessionValue): boolean {
  return Boolean(
    session.record?.content_status === "committed"
    && session.snapshot?.record.content_status === "committed"
    && session.record.document_id === session.documentId
    && session.snapshot.record.document_id === session.documentId
    && session.record.revision === session.snapshot.loaded_revision,
  );
}

function hasVerifiedBuildBasis(session: MarkdownCanvasSessionValue): boolean {
  return Boolean(
    !session.manualSaveRequired
    && !requiresManualSave(session.editor)
    && session.record
    && session.snapshot
    && session.record.kind === "worldbuilding_source"
    && session.record.document_id === session.documentId
    && session.snapshot.record.document_id === session.documentId
    && session.snapshot.loaded_revision === session.record.revision
    && !session.settings?.offline
    && session.phase === "ready_dirty"
    && session.dirty
    && !session.saveDisabled
    && !session.error
    && !session.activeCommand
    && session.editor
    && !session.editor.isDestroyed,
  );
}

/** Debounced Build-only save orchestration over the shared authoring/CAS boundary. */
export function useBuildAutosave(session: MarkdownCanvasSessionValue): DurableSaveState {
  const latestSession = useRef(session);
  latestSession.current = session;
  const deadline = useRef<{key:string; at:number} | null>(null);
  const latestEdit = useRef<EditorEdit | null>(null);
  const [editGeneration, setEditGeneration] = useState(0);

  useEffect(() => {
    if (!session.record?.require_processing_intent) return;
    const reconnect = () => {
      const current = latestSession.current;
      if (current.phase === "save_error" && current.dirty && !current.activeCommand && !current.saveDisabled &&
          !current.manualSaveRequired && !requiresManualSave(current.editor)) void current.saveMarkdown();
    };
    window.addEventListener("online", reconnect);
    return () => window.removeEventListener("online", reconnect);
  }, [session.record?.require_processing_intent, session.documentId]);

  useEffect(() => {
    const editor = session.editor;
    if (!editor || editor.isDestroyed) return;
    const documentKey = session.documentKey;
    const onEditorUpdate = () => {
      const at = Date.now();
      const previous = latestEdit.current;
      const sameEditor = previous?.editor === editor && previous.documentKey === documentKey;
      const isolated = sameEditor
        ? at - previous.at >= AUTOSAVE_DELAY_MS
        : deadline.current?.key !== documentKey;
      latestEdit.current = { documentKey, editor, at, isolated: isolated && !editor.view?.composing };
      setEditGeneration(generation => generation + 1);
    };
    editor.on("update", onEditorUpdate);
    return () => {
      editor.off("update", onEditorUpdate);
      if (latestEdit.current?.editor === editor) latestEdit.current = null;
    };
  }, [session.documentId, session.documentKey, session.editor]);

  useEffect(() => {
    if (!session.dirty || deadline.current?.key !== session.documentKey) deadline.current = null;
    if (!hasVerifiedBuildBasis(session)) return;
    if (session.record?.require_processing_intent && !deadline.current) {
      deadline.current = {key:session.documentKey, at:Date.now()+5000};
    }

    const scheduledDocumentId = session.documentId;
    const scheduledDocumentKey = session.documentKey;
    const scheduledEditor = session.editor;
    const scheduledEdit = latestEdit.current;
    const now = Date.now();
    const delay = session.record?.require_processing_intent
      && scheduledEdit?.isolated
      && scheduledEdit.documentKey === scheduledDocumentKey
      && scheduledEdit.editor === scheduledEditor
      && now - scheduledEdit.at < AUTOSAVE_DELAY_MS
      ? ISOLATED_EDIT_DELAY_MS
      : AUTOSAVE_DELAY_MS;
    const timer = window.setTimeout(() => {
      const current = latestSession.current;
      if (
        current.documentId !== scheduledDocumentId
        || current.documentKey !== scheduledDocumentKey
        || current.editor !== scheduledEditor
        || latestEdit.current !== scheduledEdit
        || !hasVerifiedBuildBasis(current)
      ) return;

      deadline.current = null;
      void current.saveMarkdown();
    }, deadline.current ? Math.min(delay, Math.max(0, deadline.current.at - now)) : delay);

    return () => window.clearTimeout(timer);
  }, [
    session.settings?.offline,
    session.activeCommand,
    session.manualSaveRequired,
    session.documentId,
    session.documentKey,
    session.dirty,
    editGeneration,
    session.editor,
    session.error,
    session.phase,
    session.record,
    session.saveDisabled,
    session.snapshot,
  ]);

  return buildSaveStateFor(session);
}

export function buildSavedAt(session: MarkdownCanvasSessionValue): string | null {
  if (!hasMatchingCommittedSnapshot(session)) return null;
  return session.snapshot?.record.updated_at ?? null;
}
