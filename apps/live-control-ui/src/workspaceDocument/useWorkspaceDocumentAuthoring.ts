import { requiresManualSave, releaseManualSave } from "./draftSavePolicy";
import "../tiptap/pageComposer/apiPresentation";
import { hydratePresentation, flattenPresentation, hasPresentation, hasEmptyParagraphs, projectPresentation, preserveRootImageInsertion, presentationFingerprint, composerDisabledReason, type PagePresentation } from "../tiptap/pageComposer/presentation";
import { guestBuildActive } from "../guestWorld/guestBuildSession";
import {useTourNavigationGuard} from '../guidedTour/Navigation';
import {WorkspaceDraftCoordinator, type DraftPersistenceStatus} from "./workspaceDraftCoordinator";
import { conflictCopiesKey, preserveConflictCopies, type WorkspaceConflictRecovery, type WorkspaceConflictReview } from "./workspaceConflictRecovery";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Editor, JSONContent } from "@tiptap/react";

import {
  commitTiptapMarkdownWrite,
  getWorkspaceDocumentSnapshot,
  LiveApiError,
  prepareTiptapMarkdownWrite,
  saveAuthoredPage,
} from "../api/liveApi";
import type {
  TiptapMarkdownWriteCommitResponse,
  WorkspaceDocumentRecord,
  WorkspaceDocumentSnapshot,
} from "../api/types";
import { tiptapJsonToSemanticMarkdown } from "../tiptap/markdown/calloutMarkdown";
import { hasBlockingMarkdownImportDiagnostics, hasImportWarnings, markdownToTiptapDoc, type MarkdownImportResult } from "../tiptap/markdown/markdownToTiptap";
import { markdownDraftIssues, semanticMarkdownSerializationDiagnostics } from "../tiptap/markdown/semanticMarkdownSafety";
import { plainBuildMarkdown, preserveLeadingYamlFrontmatter } from "../tiptap/markdown/stripLeadingYamlFrontmatter";
import {
  buildInitialWorkspaceDocumentLocalState,
  MANUAL_SAVE_DRAFT_SCHEMA,
  protectedLayoutDraftStorage,
  readWorkspaceDocumentLocalState,
  type WorkspaceDocumentLocalKind,
  type WorkspaceDocumentLocalSurface,
  isWorkspaceDocumentLocalState,
  workspaceDocumentStorageKey,
  type WorkspaceDocumentLocalState,
} from "../tiptap/state/tiptapLocalState";
import { assertPersistedDraft, readDraftRecovery, writeVerifiedLocalState, type WorkspaceDraftRecoveryReview, appendDraftRecoveryCopies, readDraftRecoveryCopies, draftRecoveryJournalKey, type WorkspaceDraftRestoreReview } from "./workspaceDocumentRecovery";
import { openWorkspaceDocumentAuthoringState } from "./openWorkspaceDocumentAuthoringState";
import { baseMatchesSnapshot, type ReconcileLocalDraftResult } from "./reconcileLocalDraft";
import { verifyCommitReceiptAgainstSnapshot } from "./verifyCommitReceiptAgainstSnapshot";
import {
  initialAuthoringMachineState,
  isEditorInteractive,
  isSaveDisabled,
  reduceAuthoringMachine,
  statusLabelForPhase,
  type WorkspaceDocumentAuthoringMachineState,
  type WorkspaceDocumentAuthoringPhase,
} from "./workspaceDocumentAuthoringMachine";

export type WorkspaceDocumentAuthoringStatus = WorkspaceDocumentAuthoringPhase;

export interface UseWorkspaceDocumentAuthoringArgs {
  /** Authorized editor snapshot for the first open of this document. */
  initialSnapshot?: WorkspaceDocumentSnapshot;
  readSnapshot?: typeof getWorkspaceDocumentSnapshot;
  prepareWrite?: typeof prepareTiptapMarkdownWrite;
  commitWrite?: typeof commitTiptapMarkdownWrite;
  supportsPagePresentation?: boolean;
  documentId: string;
  surface: WorkspaceDocumentLocalSurface;
  kind: WorkspaceDocumentLocalKind;
  storage?: Pick<Storage, "getItem" | "setItem" | "removeItem">;
  /** Starter TipTap JSON when snapshot markdown is empty (Plan/runbook drafts). */
  emptyMarkdownFallback?: unknown;
  /** When false, allow save even if local state is not dirty (Plan legacy UX). Default true. */
  requireDirtyToSave?: boolean;
  /** Optional extra save gate (e.g. Plan durable target path). */
  canSave?: () => boolean;
}

export interface WorkspaceDocumentLocalAdmission {
  documentId: string;
  surface: WorkspaceDocumentLocalSurface;
  kind: WorkspaceDocumentLocalKind;
  dirty: boolean;
  baseRevision: number;
  baseContentSha256: string;
}

export interface WorkspaceDocumentAuthoringValue {
  status: WorkspaceDocumentAuthoringStatus;
  phase: WorkspaceDocumentAuthoringPhase;
  error: string | null;
  snapshot: WorkspaceDocumentSnapshot | null;
  record: WorkspaceDocumentRecord | null;
  reconciliation: ReconcileLocalDraftResult | null;
  editorContent: unknown;
  documentKey: string;
  dirty: boolean;
  manualSaveRequired?: boolean;
  /** True while Save must wait for re-import/discard of a sealed source projection. */
  exportedMarkdownAuthoritative: boolean;
  pageComposerEnabled: boolean;
  pageComposerDisabledReason: string | null;
  /** In-memory local CAS fingerprint for canvas admission (not a second storage read). */
  localAdmission: WorkspaceDocumentLocalAdmission | null;
  statusLabel: string;
  saveDisabled: boolean;
  saveDisabledReason: string | null;
  conflictRecovery?: WorkspaceConflictRecovery;
  draftRecoveryAvailable: boolean;
  prepareDraftRecovery: () => WorkspaceDraftRecoveryReview;
  confirmDraftRecovery: (review: WorkspaceDraftRecoveryReview, mode?: "source" | "current" | "normalize") => Promise<void>;
  prepareDraftRestore: () => Promise<WorkspaceDraftRestoreReview>;
  restoreDraftRecovery: (review: WorkspaceDraftRestoreReview, copyId: string) => Promise<void>;
  lastCommitReceipt: TiptapMarkdownWriteCommitResponse | null;
  editor: Editor | null;
  setEditor: (editor: Editor | null) => void;
  handleEditorUpdate: (
    json: JSONContent,
    editor: Editor,
    meta: { programmatic: boolean },
  ) => void;
  markDirty: () => void;
  saveMarkdown: () => Promise<void>;
  flushLocalDraft: () => Promise<void>;
  reloadFromSnapshot: () => Promise<void>;
  refreshSavedPassage: (worldId: string, stillCurrent: () => boolean) => Promise<void>;
  discardLocalDraft: () => Promise<void>;
  /**
   * Adopt a successful metadata-only server mutation (e.g. title PATCH) without
   * remounting the editor or changing body/digest/dirty. Fail closed on identity
   * or revision invariant violations.
   */
  adoptMetadataUpdate: (args: {
    previousRevision: number;
    record: WorkspaceDocumentRecord;
  }) => AdoptMetadataUpdateResult;
}

export type AdoptMetadataUpdateResult =
  | { ok: true; record: WorkspaceDocumentRecord }
  | { ok: false; reason: string };

const ACCEPTED_RECORD_PHASES = new Set<WorkspaceDocumentAuthoringPhase>([
  "ready_clean",
  "ready_dirty",
  "preparing",
  "committing",
  "committed",
  "committed_verification_pending",
  "conflict",
  "save_error",
]);

function applyCommitReceiptToLocalState(args: {
  receipt: TiptapMarkdownWriteCommitResponse;
  surface: WorkspaceDocumentLocalSurface;
  kind: WorkspaceDocumentLocalKind;
  tiptapJson: unknown;
  markdown: string;
  presentation?: PagePresentation | null;
}): WorkspaceDocumentLocalState {
  const now = new Date().toISOString();
  const record = args.receipt.committed_record;
  return {
    ...buildInitialWorkspaceDocumentLocalState({
      documentId: record.document_id,
      title: record.title,
      campaignId: record.campaign_id,
      kind: args.kind,
      targetSession: record.target_session,
      surface: args.surface,
      baseRevision: args.receipt.committed_revision,
      baseContentSha256: args.receipt.normalized_content_sha256,
      starterContent: args.tiptapJson,
      now,
    }),
    base_page_presentation_sha256: args.receipt.page_presentation_sha256 ?? null,
    ...(args.receipt.layout_writer_profile ? {
      schema_version: MANUAL_SAVE_DRAFT_SCHEMA,
      layout_writer_profile: args.receipt.layout_writer_profile,
    } : {}),
    ...(args.presentation !== undefined ? {page_presentation: args.presentation} : {}),
    tiptap_json: args.tiptapJson,
    exported_markdown: args.markdown,
    exported_markdown_authoritative: false,
    dirty: false,
    updated_at: now,
    last_local_save_at: now,
  };
}

/** Advance the CAS base from a receipt while retaining editor content that landed during save. */
function applyCommitReceiptBaseRetainingEditorContent(args: {
  receipt: TiptapMarkdownWriteCommitResponse;
  current: WorkspaceDocumentLocalState;
}): WorkspaceDocumentLocalState {
  const now = new Date().toISOString();
  return {
    ...args.current,
    base_revision: args.receipt.committed_revision,
    base_content_sha256: args.receipt.normalized_content_sha256,
    base_page_presentation_sha256: args.receipt.page_presentation_sha256 ?? null,
    ...(args.receipt.layout_writer_profile ? {
      schema_version: MANUAL_SAVE_DRAFT_SCHEMA,
      layout_writer_profile: args.receipt.layout_writer_profile,
    } : {}),
    dirty: true,
    updated_at: now,
    last_local_save_at: now,
  };
}

// A plain projection can still contain the serializer's synthetic final LF.
// Retain exact unchanged bytes and never rewrite a layout-bound digest.
function retainedProjection(build: boolean, projected: {markdown: string; presentation: PagePresentation | null} | undefined, original: string) {
  if (build && projected?.presentation === null && projected.markdown !== original) return undefined;
  return projected?.markdown;
}

export function useWorkspaceDocumentAuthoring(
  args: UseWorkspaceDocumentAuthoringArgs,
): WorkspaceDocumentAuthoringValue {
  const readSnapshot = args.readSnapshot ?? getWorkspaceDocumentSnapshot;
  const prepareWrite = args.prepareWrite ?? prepareTiptapMarkdownWrite;
  const commitWrite = args.commitWrite ?? commitTiptapMarkdownWrite;
  const buildPage = args.kind === "worldbuilding_source" && args.surface === "build";
  const pageComposerEnabled = buildPage || args.supportsPagePresentation === true;
  const rawStorage = args.storage ?? window.localStorage;
  const useProtectedLayoutStorage = pageComposerEnabled;
  const storage = useMemo(() => useProtectedLayoutStorage
    ? protectedLayoutDraftStorage(rawStorage, args.documentId)
    : rawStorage, [rawStorage, args.documentId, useProtectedLayoutStorage]);
  const requestedDocument = useRef(args.documentId);
  requestedDocument.current = args.documentId;
  const [machine, setMachine] = useState<WorkspaceDocumentAuthoringMachineState>(
    initialAuthoringMachineState,
  );
  const phaseRef = useRef(machine.phase);
  phaseRef.current = machine.phase;
  const [snapshot, setSnapshot] = useState<WorkspaceDocumentSnapshot | null>(null);
  const [reconciliation, setReconciliation] = useState<ReconcileLocalDraftResult | null>(null);
  const [localState, setLocalState] = useState<WorkspaceDocumentLocalState | null>(null);
  const [editor, setEditor] = useState<Editor | null>(null);
  const [recoveryVersion, setRecoveryVersion] = useState(0);
  const [documentKey, setDocumentKey] = useState(args.documentId);
  const [lastCommitReceipt, setLastCommitReceipt] = useState<TiptapMarkdownWriteCommitResponse | null>(null);
  const expectedRevisionRef = useRef<number | null>(null);
  const recoveryMounted = useRef(true);
  useEffect(() => {
    recoveryMounted.current = true;
    return () => { recoveryMounted.current = false; };
  }, []);
  /** Monotonic generation so stale verification completions cannot clobber newer saves. */
  const verificationGenerationRef = useRef(0);
  /** Monotonic generation so a newer save supersedes an older save's prepare/commit/apply path. */
  const saveGenerationRef = useRef(0);
  /** Monotonic generation so superseded open/reload completions cannot clobber a newer document. */
  const openGenerationRef = useRef(0);
  /** Monotonic generation of non-programmatic editor mutations (detects edits during prepare/commit). */
  const editorMutationGenerationRef = useRef(0);
  const localDirtyRef = useRef(false);
  const snapshotRef = useRef<WorkspaceDocumentSnapshot | null>(null);
  const sourceDiagnostics = useRef<{ markdown: string; blocking: boolean; rootCount?: number } | null>(null);
  const sourceBlocksSave = useCallback((markdown: string) => {
    if (sourceDiagnostics.current?.markdown !== markdown) {
      sourceDiagnostics.current = { markdown, blocking: hasBlockingMarkdownImportDiagnostics(markdown) };
    }
    return sourceDiagnostics.current.blocking;
  }, []);
  const localStateRef = useRef<WorkspaceDocumentLocalState | null>(null);
  const requireDirtyToSave = args.requireDirtyToSave !== false;
  const emptyMarkdownFallback = args.emptyMarkdownFallback;
  const canSave = args.canSave;

  const dispatch = useCallback((event: Parameters<typeof reduceAuthoringMachine>[1]) => {
    setMachine((current) => reduceAuthoringMachine(current, event));
  }, []);

  useEffect(() => {
    localDirtyRef.current = localState?.dirty ?? false;
  }, [localState?.dirty]);

  useEffect(() => {
    snapshotRef.current = snapshot;
  }, [snapshot]);

  useEffect(() => {
    localStateRef.current = localState;
  }, [localState]);

  const [persistenceStatus, setPersistenceStatus] = useState<DraftPersistenceStatus>({pending:false,error:null});
  const draftWriter = useMemo(() => new WorkspaceDraftCoordinator(storage, args.documentId, status => {
    if (!recoveryMounted.current || requestedDocument.current !== args.documentId) return;
    setPersistenceStatus(status);
    if (status.error) dispatch({type:"SAVE_FAILED",message:status.error});
  }), [storage,args.documentId,dispatch]);
  const queueLocalState = useCallback((next:WorkspaceDocumentLocalState) => {
    void draftWriter.write(next,()=>localStateRef.current===next).catch(()=>{});
  },[draftWriter]);

  const [archivedDraft, setArchivedDraft] = useState<WorkspaceDocumentSnapshot | null>(null);
  const archived = !!snapshot && archivedDraft === snapshot;
  const archiveMessage = "This page was archived. Copy your unsaved edits to a new page before leaving.";
  const retainArchivedDraft = useCallback((basis: WorkspaceDocumentSnapshot, nextSnapshot: WorkspaceDocumentSnapshot) => {
    if (nextSnapshot.record.status !== "discarded") return false;
    const record = nextSnapshot.record;
    const verified = args.surface === "build" && record.kind === args.kind &&
      record.world_id === basis.record.world_id && record.document_id === args.documentId &&
      record.require_processing_intent && record.revision === nextSnapshot.loaded_revision &&
      Number.isSafeInteger(record.revision) && record.revision > basis.loaded_revision && snapshotRef.current === basis;
    if (verified) setArchivedDraft(basis);
    dispatch({type:"SAVE_FAILED",message:verified ? archiveMessage : "Couldn’t confirm the save. Your edits are still here."});
    return true;
  }, [args.documentId, args.kind, args.surface, dispatch]);

  const initialSnapshot = useRef(args.initialSnapshot);
  const openFromSnapshot = useCallback(async (options?: { clearLocalFirst?: boolean; useInitialSnapshot?: boolean; failedSaveBasis?: WorkspaceDocumentSnapshot }) => {
    dispatch({ type: options?.clearLocalFirst ? "DISCARD_STARTED" : "OPEN_STARTED" });
    saveGenerationRef.current += 1;
    verificationGenerationRef.current += 1;
    const openGeneration = ++openGenerationRef.current;
    setLastCommitReceipt(null);
    try {
      await draftWriter.settled();
      if (options?.clearLocalFirst) {
        const generation=editorMutationGenerationRef.current;
        await draftWriter.clear(()=>openGeneration===openGenerationRef.current && generation===editorMutationGenerationRef.current && requestedDocument.current===args.documentId);
      }
      if (openGeneration !== openGenerationRef.current || requestedDocument.current !== args.documentId || !recoveryMounted.current) return;
      const provided = options?.useInitialSnapshot ? initialSnapshot.current : undefined;
      initialSnapshot.current = undefined;
      const nextSnapshot = provided?.record.document_id === args.documentId
        ? provided
        : await readSnapshot(args.documentId);
      if (openGeneration !== openGenerationRef.current || requestedDocument.current!==args.documentId || !recoveryMounted.current) return;
      // The page may have been archived between the conflict check and this read.
      if (options?.failedSaveBasis && retainArchivedDraft(options.failedSaveBasis, nextSnapshot)) return;
      const admittedRaw = storage.getItem(workspaceDocumentStorageKey(args.documentId));
      if(options?.clearLocalFirst && admittedRaw!==null)throw new Error("Another tab wrote a draft during discard. Its copy was kept; reopen the page.");
      const stored = options?.clearLocalFirst
        ? null
        : readWorkspaceDocumentLocalState(storage, args.documentId);
      if (!options?.clearLocalFirst && useProtectedLayoutStorage && admittedRaw !== null && !stored) {
        throw new Error("This browser draft is unreadable or needs a newer editor. Its stored bytes were kept.");
      }
      const opened = openWorkspaceDocumentAuthoringState({
        documentId: args.documentId,
        snapshot: nextSnapshot,
        stored,
        surface: args.surface,
        kind: args.kind,
        emptyMarkdownFallback,
      });
      setReconciliation(opened.reconciliation);

      if (opened.status === "conflict") {
        await draftWriter.run(()=>{}, {expectedRaw:admittedRaw,guard:()=>openGeneration===openGenerationRef.current && requestedDocument.current===args.documentId});
        if(openGeneration!==openGenerationRef.current || requestedDocument.current!==args.documentId)return;
        expectedRevisionRef.current = nextSnapshot.loaded_revision;
        setSnapshot(nextSnapshot);
        snapshotRef.current = nextSnapshot;
        localStateRef.current = stored;
        setLocalState(stored);
        setDocumentKey(`${args.documentId}:conflict:${nextSnapshot.loaded_revision}`);
        dispatch({
          type: "OPEN_CONFLICT",
          reason: opened.reconciliation.conflictReason ?? "Local draft conflicts with server content.",
        });
        return;
      }

      if (opened.status === "reject" || !opened.localState) {
        expectedRevisionRef.current = null;
        setSnapshot(null);
        setLocalState(null);
        dispatch({
          type: "OPEN_FAILED",
          message: opened.reconciliation.rejectReason ?? "Local draft was rejected.",
        });
        return;
      }

      expectedRevisionRef.current = nextSnapshot.loaded_revision;
      setSnapshot(nextSnapshot);
      snapshotRef.current = nextSnapshot;
      const initial = opened.localState;
      const guard = () => openGeneration === openGenerationRef.current && requestedDocument.current === args.documentId;
      // Opening the same clean revision is a read. Re-serializing it can
      // change timestamps or Markdown formatting and invalidate a peer's save.
      if (opened.reconciliation.kind === "clean-match" && stored && !stored.dirty && !initial.dirty
          && stored.schema_version === initial.schema_version && stored.surface === initial.surface
          && baseMatchesSnapshot(stored, nextSnapshot)
          && (initial.exported_markdown_authoritative || stored.exported_markdown_authoritative
            ? JSON.stringify({...initial, created_at: stored.created_at, updated_at: stored.updated_at,
                last_local_save_at: stored.last_local_save_at}) === admittedRaw
            : true)) {
        await draftWriter.run(() => {}, {expectedRaw: admittedRaw, guard});
      } else {
        await draftWriter.write(initial, guard, admittedRaw);
      }
      if(openGeneration!==openGenerationRef.current || requestedDocument.current!==args.documentId)return;
      localStateRef.current = initial;
      setLocalState(initial);
      setDocumentKey(
        `${args.documentId}:${nextSnapshot.loaded_revision}:${initial.dirty ? "dirty" : "clean"}`,
      );
      dispatch({ type: "OPEN_READY", dirty: initial.dirty });
      return true;
    } catch (loadError) {
      if (openGeneration !== openGenerationRef.current || requestedDocument.current!==args.documentId || !recoveryMounted.current) return;
      expectedRevisionRef.current = null;
      setSnapshot(null);
      setReconciliation(null);
      setLocalState(null);
      dispatch({
        type: "OPEN_FAILED",
        message: loadError instanceof Error ? loadError.message : "Unable to load workspace document.",
      });
    }
  }, [args.documentId, args.kind, args.surface, dispatch, emptyMarkdownFallback, storage,draftWriter,useProtectedLayoutStorage,readSnapshot,retainArchivedDraft]);

  useEffect(() => {
    void openFromSnapshot({ useInitialSnapshot: true });
  }, [openFromSnapshot]);

  const markDirty = useCallback(() => {
    const current=localStateRef.current;
    if(current && !current.dirty){
      const now=new Date().toISOString();
      const next={...current,dirty:true,updated_at:now,last_local_save_at:now};
      localStateRef.current=next;localDirtyRef.current=true;setLocalState(next);queueLocalState(next);
    }
    dispatch({type:"EDIT"});
  },[dispatch,queueLocalState]);

  const persistEditorState = useCallback((tiptapJson: JSONContent, manualSave = false) => {
    const current = localStateRef.current;
    if (!current) return;
    const snap = snapshotRef.current;
    const retainedPlainBase = snap?.layout_writer_profile !== undefined
      || (snap?.page_presentation != null && (args.supportsPagePresentation || snap.page_presentation.items.every(item => item.kind === "block")));
    const composing = pageComposerEnabled
      && (retainedPlainBase || current.page_presentation !== undefined || hasPresentation(tiptapJson) || (buildPage && hasEmptyParagraphs(tiptapJson)));
    let projected: {markdown: string; presentation: PagePresentation | null} | undefined;
    let projectionError: unknown;
    try { if (composing) projected = projectPresentation(tiptapJson, current.exported_markdown, current.page_presentation_pending ? markdownToTiptapDoc(current.exported_markdown).doc : current.tiptap_json as JSONContent, current.page_presentation, retainedPlainBase); }
    catch (error) { projectionError = error; }
    const serializationUnsafe = markdownDraftIssues(flattenPresentation(tiptapJson)).length > 0;
    const projectionPending = Boolean(projectionError) && !serializationUnsafe;
    const sourceHasBlockingImport = snap != null && sourceBlocksSave(snap.markdown);
    // When editor JSON is outside the supported Markdown grammar, or the loaded
    // source already has blocking import diagnostics, preserve authoritative
    // snapshot markdown instead of a lossy TipTap serialization. Do not call the
    // serializer in that case: playable-identity failure is a throw, not a strip.
    const preservingAuthoritativeExport = serializationUnsafe || sourceHasBlockingImport;
    const exportedMarkdown = preservingAuthoritativeExport || projectionPending
      ? (sourceHasBlockingImport && snap ? snap.markdown : current.exported_markdown)
      : (!projected?.presentation && args.surface === "build" && args.kind === "worldbuilding_source" && snap
          ? preserveRootImageInsertion(snap.markdown, tiptapJson, sourceDiagnostics.current) : null)
        ?? retainedProjection(buildPage, projected, current.exported_markdown)
        ?? (buildPage ? plainBuildMarkdown : preserveLeadingYamlFrontmatter)(
        snap?.markdown ?? current.exported_markdown,
        tiptapJsonToSemanticMarkdown(tiptapJson),
      );
    const matchesSnapshot =
      !serializationUnsafe
      && snap != null
      && exportedMarkdown === snap.markdown
      && current.base_revision === snap.loaded_revision
      && current.base_content_sha256 === snap.content_sha256
      && presentationFingerprint(projected ? projected.presentation : current.page_presentation ?? null) === presentationFingerprint(snap.page_presentation ?? null);
    // Unsafe sources keep authoritative exported_markdown; TipTap may still hold
    // unsaved projection edits, so do not clear dirty just because export matches.
    const nextDirty = serializationUnsafe || sourceHasBlockingImport || projectionPending || !matchesSnapshot;
    const wasDirty = current.dirty;
    const now = new Date().toISOString();
    const next: WorkspaceDocumentLocalState = {
      ...current,
      ...((manualSave || current.manual_save_required) && useProtectedLayoutStorage
        ? {schema_version: MANUAL_SAVE_DRAFT_SCHEMA, manual_save_required: true as const}
        : {}),
      page_presentation_pending: projectionPending,
      ...(projected ? {page_presentation: projected.presentation} : {}),
      tiptap_json: tiptapJson,
      exported_markdown: exportedMarkdown,
      // Seal authority in localStorage so a future parser upgrade cannot flip the
      // live diagnostics guard and re-derive from this TipTap projection.
      exported_markdown_authoritative: preservingAuthoritativeExport
        || current.exported_markdown_authoritative,
      dirty: nextDirty,
      updated_at: now,
      last_local_save_at: now,
    };
    queueLocalState(next);
    localDirtyRef.current = nextDirty;
    localStateRef.current = next;
    setLocalState(next);
    if (nextDirty) {
      dispatch({ type: "EDIT" });
    } else if (wasDirty) {
      dispatch({ type: "OPEN_READY", dirty: false });
    }
  }, [sourceBlocksSave, dispatch, storage,queueLocalState,args.kind,args.surface,args.supportsPagePresentation,useProtectedLayoutStorage,pageComposerEnabled,buildPage]);

  const handleSetEditor = useCallback((nextEditor: Editor | null) => {
    setEditor(nextEditor);
  }, []);

  const handleEditorUpdate = useCallback((
    json: JSONContent,
    _nextEditor: Editor,
    meta: { programmatic: boolean },
  ) => {
    if (meta.programmatic) return;
    editorMutationGenerationRef.current += 1;
    persistEditorState(json, requiresManualSave(_nextEditor));
  }, [persistEditorState]);

  const conflictFence = useCallback(() => {
    const current = localStateRef.current;
    const saved = snapshotRef.current;
    if (!recoveryMounted.current || requestedDocument.current !== args.documentId || phaseRef.current !== "conflict" || !current || !saved
      || current.document_id !== args.documentId || saved.record.document_id !== args.documentId
      || current.surface !== args.surface || current.kind !== args.kind) {
      throw new Error("The document changed. Reopen the comparison before choosing a copy.");
    }
    assertPersistedDraft(storage, current);
    return JSON.stringify([current, saved]);
  }, [args.documentId, args.surface, args.kind, storage]);

  const prepareConflictRecovery = useCallback((): WorkspaceConflictReview => {
    const fence = conflictFence();
    return JSON.parse(JSON.stringify({ documentId: args.documentId, fence, local: localStateRef.current, saved: snapshotRef.current }));
  }, [args.documentId, conflictFence]);

  const resolveConflictRecovery = useCallback(async (review: WorkspaceConflictReview, choice: "local" | "saved") => {
    if (review.documentId !== args.documentId || review.fence !== conflictFence()) throw new Error("The copies changed. Reopen the comparison.");
    const generation = openGenerationRef.current;
    const fresh = await readSnapshot(args.documentId);
    if (generation !== openGenerationRef.current || review.fence !== conflictFence()
      || JSON.stringify(fresh) !== JSON.stringify(snapshotRef.current)) {
      throw new Error("The saved version or browser draft changed. Check the saved version again and reopen the comparison.");
    }
    const current = localStateRef.current!;
    const opened = openWorkspaceDocumentAuthoringState({ documentId: args.documentId, snapshot: fresh,
      stored: null, surface: args.surface, kind: args.kind, emptyMarkdownFallback });
    if (opened.status !== "ready" || !opened.localState) throw new Error("The saved document is no longer editable here. Both copies were kept.");
    // Preserve exact local JSON and sealed-source authority; existing save gates still apply.
    const replacement = choice === "saved" ? opened.localState : { ...current,
      base_revision: fresh.loaded_revision, base_content_sha256: fresh.content_sha256,
      base_page_presentation_sha256: fresh.page_presentation_sha256 ?? null,
      dirty: true, updated_at: new Date().toISOString() };
    const protectedReview = { ...review, local: current, saved: fresh };
    await draftWriter.run(()=>{
      if (review.fence !== conflictFence()) throw new Error("The browser draft changed. Both copies were kept; reopen the comparison.");
      preserveConflictCopies(storage, protectedReview);
      if (review.fence !== conflictFence()) throw new Error("The browser draft changed. Both copies were kept; reopen the comparison.");
      writeVerifiedLocalState(storage, replacement);
      expectedRevisionRef.current = fresh.loaded_revision;
      localStateRef.current = replacement; localDirtyRef.current = replacement.dirty;
      setLocalState(replacement); setReconciliation(null); setRecoveryVersion(value => value + 1);
      setDocumentKey(`${args.documentId}:${fresh.loaded_revision}:conflict-resolved:${Date.now()}`);
      phaseRef.current = replacement.dirty ? "ready_dirty" : "ready_clean";
      dispatch({ type: "OPEN_READY", dirty: replacement.dirty });
    });
  }, [args.documentId, args.surface, args.kind, conflictFence, dispatch, emptyMarkdownFallback, storage,draftWriter,readSnapshot]);

  const protectedConflictCopies = useMemo(() => {
    try { return storage.getItem(conflictCopiesKey(args.documentId)); } catch { return null; }
  }, [args.documentId, storage, recoveryVersion]);

  const recoveryFence = useCallback(() => {
    const current = localStateRef.current;
    const snap = snapshotRef.current;
    if (!current || !snap || !editor || current.document_id !== args.documentId
        || snap.record.document_id !== args.documentId || !isEditorInteractive(machine.phase)
        || isSaveDisabled(machine.phase) || current.base_revision !== snap.loaded_revision
        || current.base_content_sha256 !== snap.content_sha256) {
      throw new Error("The document changed or is not ready. Reopen recovery when it is ready.");
    }
    return JSON.stringify([current, editor.getJSON(), editorMutationGenerationRef.current,
      snap.loaded_revision, snap.content_sha256,
      assertPersistedDraft(storage, current)]);
  }, [args.documentId, editor, machine.phase, storage]);

  const currentPageRecovery = useCallback((source: string, preserved: MarkdownImportResult, allowSpacerNormalization: boolean) => {
    const snap = snapshotRef.current;
    if (!snap || !editor?.schema) throw new Error("The current page is still loading.");
    if (hasImportWarnings(preserved) || (source !== snap.markdown && hasBlockingMarkdownImportDiagnostics(snap.markdown))) {
      throw new Error("The preserved source still contains unsupported Markdown. Keep both copies until it can be preserved safely.");
    }
    const doc = editor.getJSON();
    const issues = semanticMarkdownSerializationDiagnostics(doc);
    if (issues.length) throw new Error(issues[0].message);
    const markdown = preserveLeadingYamlFrontmatter(source, tiptapJsonToSemanticMarkdown(doc));
    const imported = markdown === source ? preserved : markdownToTiptapDoc(markdown);
    if (hasImportWarnings(imported)) throw new Error("The current page cannot yet be reloaded without changes.");
    const normalized = editor.schema.nodeFromJSON(imported.doc).toJSON();
    const stable = (value: unknown): unknown => Array.isArray(value) ? value.map(stable)
      : value && typeof value === "object" ? Object.fromEntries(Object.entries(value).sort(([a], [b]) => a.localeCompare(b)).map(([key, item]) => [key, stable(item)])) : value;
    const equal = (a: unknown, b: unknown) => JSON.stringify(stable(a)) === JSON.stringify(stable(b));
    if (equal(doc, normalized)) return { doc, markdown, removedSpacers: 0 };
    const isSpacer = (node: typeof doc) => node.type === "paragraph"
      && !node.content?.length && !node.marks?.length
      && Object.values(node.attrs ?? {}).every(value => value == null);
    const withoutSpacers = (value: typeof doc) => ({ ...value, content: value.content?.filter(node => !isSpacer(node)) });
    const removedSpacers = (doc.content?.filter(isSpacer).length ?? 0) - (normalized.content?.filter(isSpacer).length ?? 0);
    if (allowSpacerNormalization && removedSpacers > 0 && equal(withoutSpacers(doc), withoutSpacers(normalized))) {
      return { doc: normalized, markdown, removedSpacers };
    }
    throw new Error("Some current page structure would change on reload. Both copies remain protected.");
  }, [editor]);

  const prepareDraftRecovery = useCallback((): WorkspaceDraftRecoveryReview => {
    if(draftWriter.status.pending)throw new Error("Wait for the local draft to finish saving before reviewing recovery.");
    const current = localStateRef.current;
    if (!current?.exported_markdown_authoritative) throw new Error("This draft does not require source recovery.");
    const fence = recoveryFence();
    const preserved = markdownToTiptapDoc(current.exported_markdown);
    let currentPageIssue: string | null = null;
    let removedSpacers = 0;
    try { removedSpacers = currentPageRecovery(current.exported_markdown, preserved, true).removedSpacers; } catch (reason) { currentPageIssue = reason instanceof Error ? reason.message : "The current page cannot be safely saved yet."; }
    return { documentId: args.documentId, fence, canKeepCurrent: currentPageIssue == null && removedSpacers === 0, currentPageIssue,
      canNormalizeCurrent: currentPageIssue == null && removedSpacers > 0, removedSpacers,
      canUsePreserved: !hasImportWarnings(preserved),
      preservedMarkdown: current.exported_markdown,
      editorText: editor?.getText?.() ?? "Preview unavailable. Your full editor data will be preserved." };
  }, [args.documentId, editor, recoveryFence, currentPageRecovery,draftWriter]);

  const confirmDraftRecovery = useCallback((review: WorkspaceDraftRecoveryReview, mode: "source" | "current" | "normalize" = "source") => {
    if (review.documentId !== args.documentId || review.fence !== recoveryFence()) {
      throw new Error("The draft changed after review. Review it again before replacing it.");
    }
    const current = localStateRef.current!;
    const imported = current.exported_markdown_authoritative ? markdownToTiptapDoc(current.exported_markdown) : null;
    if (!imported || hasImportWarnings(imported)) {
      throw new Error("The preserved Markdown still cannot be safely imported. Both versions remain unchanged.");
    }
    if (semanticMarkdownSerializationDiagnostics(imported.doc).length) throw new Error("The preserved source is still unsupported.");
    const kept = mode === "source" ? null : currentPageRecovery(current.exported_markdown, imported, mode === "normalize");
    let normalizedDoc = kept?.doc ?? (editor?.schema ? editor.schema.nodeFromJSON(imported.doc).toJSON() : imported.doc);
    let markdown = kept?.markdown ?? preserveLeadingYamlFrontmatter(current.exported_markdown, tiptapJsonToSemanticMarkdown(normalizedDoc));
    // Source recovery is explicit: restore the last valid source AND its layout,
    // never spread stale presentation onto an unrelated plain editor document.
    let recoveredPresentation = current.page_presentation;
    if (current.page_presentation !== undefined) {
      if (mode !== "source") throw new Error("Composed drafts must recover from their preserved source and layout. The protected copy is kept.");
      markdown = current.exported_markdown;
      normalizedDoc = current.page_presentation ? hydratePresentation(markdown, current.page_presentation) : imported.doc;
      recoveredPresentation = current.page_presentation;
    }
    const original = JSON.parse(JSON.stringify({ ...current, tiptap_json: editor!.getJSON() })) as WorkspaceDocumentLocalState;
    const next: WorkspaceDocumentLocalState = { ...current, tiptap_json: normalizedDoc,
      ...(recoveredPresentation !== undefined ? {page_presentation: recoveredPresentation} : {}),
      exported_markdown: markdown, exported_markdown_authoritative: false, page_presentation_pending: false,
      dirty: markdown !== snapshotRef.current!.markdown || presentationFingerprint(recoveredPresentation ?? null) !== presentationFingerprint(snapshotRef.current!.page_presentation ?? null),
      updated_at: new Date().toISOString(), last_local_save_at: new Date().toISOString() };
    return draftWriter.run(()=>{
      if(review.fence!==recoveryFence())throw new Error("The draft changed after review. Review it again before replacing it.");
      appendDraftRecoveryCopies(storage,args.documentId,[{label:"Protected draft",state:original},{label:"Recovered working draft",state:next}]);
      if(review.fence!==recoveryFence())throw new Error("The draft changed while recovery was being preserved. All copies were kept.");
      writeVerifiedLocalState(storage,next);
      localStateRef.current=next;localDirtyRef.current=next.dirty;setLocalState(next);setRecoveryVersion(v=>v+1);
      setDocumentKey(`${current.document_id}:${current.base_revision}:recovery:${crypto.randomUUID()}`);
      dispatch({type:"OPEN_READY",dirty:next.dirty});
    },{refusedSnapshot:original}).then(()=>{});
  }, [args.documentId, dispatch, editor, recoveryFence, storage, currentPageRecovery,draftWriter]);

  const restoreFence = useCallback(()=>{
    const current=localStateRef.current,snap=snapshotRef.current;
    if(!recoveryMounted.current || requestedDocument.current!==args.documentId || !current || !snap || !editor
      || current.document_id!==args.documentId || snap.record.document_id!==args.documentId || !isEditorInteractive(phaseRef.current)
      || isSaveDisabled(phaseRef.current))throw new Error("The page changed or is busy. Reopen recovery when it is ready.");
    return JSON.stringify([current,editor.getJSON(),editorMutationGenerationRef.current,snap.loaded_revision,snap.content_sha256,
      storage.getItem(workspaceDocumentStorageKey(args.documentId)),storage.getItem(draftRecoveryJournalKey(args.documentId))]);
  },[args.documentId,editor,storage]);
  const prepareDraftRestore = useCallback(async():Promise<WorkspaceDraftRestoreReview>=>{
    await draftWriter.settled();
    const before=restoreFence();
    const primaryRaw=storage.getItem(workspaceDocumentStorageKey(args.documentId));
    let result:WorkspaceDraftRestoreReview|undefined;
    await draftWriter.run(()=>{
      if(before!==restoreFence())throw new Error("The page changed while opening recovery. Reopen the copies.");
      const copies=appendDraftRecoveryCopies(storage,args.documentId,[]);
      result={documentId:args.documentId,fence:restoreFence(),copies:JSON.parse(JSON.stringify(copies))};
    },{expectedRaw:primaryRaw,preserveAdmission:true});
    return result!;
  },[args.documentId,draftWriter,restoreFence,storage]);
  const restoreDraftRecovery = useCallback((review:WorkspaceDraftRestoreReview,copyId:string):Promise<void>=>{
    if(review.documentId!==args.documentId || review.fence!==restoreFence())throw new Error("The page or recovery copies changed. Review them again before restoring.");
    const primaryRaw=storage.getItem(workspaceDocumentStorageKey(args.documentId));
    const incoming={...localStateRef.current!,tiptap_json:editor!.getJSON()};
    return draftWriter.run(()=>{
      if(review.fence!==restoreFence())throw new Error("The page or recovery copies changed. All copies were kept.");
      const selected=readDraftRecoveryCopies(storage,args.documentId).find(copy=>copy.id===copyId);
      const offered=review.copies.find(copy=>copy.id===copyId);
      const current=localStateRef.current!,snap=snapshotRef.current!;
      if(!selected || !offered || JSON.stringify(selected)!==JSON.stringify(offered)
        || selected.state.kind!==args.kind || selected.state.surface!==args.surface || selected.state.campaign_id!==current.campaign_id)throw new Error("The selected copy does not match this page. Nothing was restored.");
      const retained:Array<{label:string;state:WorkspaceDocumentLocalState}>=[{label:"Before restoring a copy",state:{...current,tiptap_json:editor!.getJSON()}}];
      if(primaryRaw!==null){
        const stored:unknown=JSON.parse(primaryRaw);
        if(!isWorkspaceDocumentLocalState(stored) || stored.document_id!==args.documentId)throw new Error("The stored page is unreadable. All copies were kept.");
        retained.push({label:"Stored draft before restore",state:stored});
      }
      appendDraftRecoveryCopies(storage,args.documentId,retained);
      // Appending changes only journal bytes; recheck every live/primary part of the reviewed fence.
      const reviewed=JSON.parse(review.fence) as unknown[];
      const now=JSON.parse(restoreFence()) as unknown[];
      if(JSON.stringify(reviewed.slice(0,-1))!==JSON.stringify(now.slice(0,-1)))throw new Error("The page changed during recovery. All copies were kept.");
      const next={...selected.state,title:snap.record.title,base_revision:snap.loaded_revision,base_content_sha256:snap.content_sha256,base_page_presentation_sha256:snap.page_presentation_sha256??null,
        dirty:true,updated_at:new Date().toISOString(),last_local_save_at:new Date().toISOString()};
      writeVerifiedLocalState(storage,next);
      expectedRevisionRef.current=snap.loaded_revision;localStateRef.current=next;localDirtyRef.current=true;setLocalState(next);
      setRecoveryVersion(v=>v+1);setDocumentKey(`${args.documentId}:restore:${crypto.randomUUID()}`);dispatch({type:"OPEN_READY",dirty:true});
    },{expectedRaw:primaryRaw,refusedSnapshot:incoming}).then(()=>{});
  },[args.documentId,args.kind,args.surface,dispatch,draftWriter,editor,restoreFence,storage]);

  const draftRecoveryAvailable = useMemo(() => {
    try { return readDraftRecovery(storage,args.documentId)!=null || readDraftRecoveryCopies(storage,args.documentId).length>0; } catch { return true; }
  }, [args.documentId, storage, recoveryVersion,persistenceStatus]);

  const saveMarkdown = useCallback(async () => {
    if (archived) return;
    if (!editor || !snapshot || !localState) return;
    const entryGeneration=editorMutationGenerationRef.current;
    try { await draftWriter.drain(); } catch(error) {dispatch({type:"SAVE_FAILED",message:error instanceof Error?error.message:"The local copy is not verified."});return;}
    if(entryGeneration!==editorMutationGenerationRef.current || requestedDocument.current!==args.documentId){dispatch({type:"SAVE_FAILED",message:"The page changed while its local copy was saving. Review the current page and Save again."});return;}
    if (localState.exported_markdown_authoritative) {
      dispatch({
        type: "SAVE_FAILED",
        message:
          "Local editor content is a sealed projection of source Markdown. "
          + "Re-import from the sealed source (or discard the local draft) before saving.",
      });
      return;
    }
    if (sourceBlocksSave(snapshot.markdown)) {
      dispatch({
        type: "SAVE_FAILED",
        message: "This source contains Markdown the rich editor cannot round-trip safely. Save is blocked until that syntax is supported.",
      });
      return;
    }

    const retainedPlainBase = snapshot.layout_writer_profile !== undefined
      || (snapshot.page_presentation != null && (args.supportsPagePresentation || snapshot.page_presentation.items.every(item => item.kind === "block")));
    const tiptapJson = editor.getJSON();
    const flat = flattenPresentation(tiptapJson);
    const serializationDiagnostics = markdownDraftIssues(flat);
    if (serializationDiagnostics.length > 0) {
      dispatch({
        type: "SAVE_FAILED",
        message: `This edit cannot be represented safely as Markdown. ${serializationDiagnostics[0]}`,
      });
      return;
    }

    let projected: {markdown: string; presentation: PagePresentation | null} | undefined;
    try {
      if (pageComposerEnabled
        && (retainedPlainBase || localState.page_presentation !== undefined || hasPresentation(tiptapJson) || (buildPage && hasEmptyParagraphs(tiptapJson)))) {
        projected = projectPresentation(tiptapJson, localState.exported_markdown, localState.page_presentation_pending ? markdownToTiptapDoc(localState.exported_markdown).doc : localState.tiptap_json as JSONContent, localState.page_presentation, retainedPlainBase);
      }
    } catch (error) {
      dispatch({type: "SAVE_FAILED", message: error instanceof Error ? error.message : "Layout cannot be saved safely. Your draft was kept."});
      return;
    }
    const editableBody = tiptapJsonToSemanticMarkdown(flat);
    // A null layout can still have a canonicalized projection. Keep the exact
    // saved bytes for an image-only insertion before using that plain projection.
    const exactImageMarkdown = !projected?.presentation && args.surface === "build" && args.kind === "worldbuilding_source"
      ? preserveRootImageInsertion(snapshot.markdown, tiptapJson, sourceDiagnostics.current) : null;
    const markdown = exactImageMarkdown ?? retainedProjection(buildPage, projected, localState.exported_markdown)
      ?? (buildPage ? plainBuildMarkdown : preserveLeadingYamlFrontmatter)(snapshot.markdown, editableBody);
    const profile = snapshot.layout_writer_profile ?? (buildPage && (localState.manual_save_required || projected?.presentation?.schema_version === "dmb_page_presentation_v2")
      && projected?.presentation && presentationFingerprint(projected.presentation) !== snapshot.page_presentation_sha256
      ? "dmb_page_layout_writer_v1" as const : undefined);
    if (!buildPage && projected?.presentation?.schema_version === "dmb_page_presentation_v2") {
      dispatch({ type: "SAVE_FAILED", message: "Remove empty layout blocks before saving this Plan. Your local draft was kept." });
      return;
    }
    const presentationFields = {
      ...(projected && (buildPage || projected.presentation) ? {page_presentation: projected.presentation} : {}),
      ...(profile ? {layout_writer_profile: profile} : {}),
    };
    if (!editableBody.trim()) {
      dispatch({ type: "SAVE_FAILED", message: "Document is empty; add content before saving." });
      return;
    }

    const expectedRevision = expectedRevisionRef.current ?? snapshot.loaded_revision;
    const saveGeneration = ++saveGenerationRef.current;
    const mutationGenerationAtSaveStart = editorMutationGenerationRef.current;
    verificationGenerationRef.current += 1;

    const verifyPageSave = buildPage && snapshot.record.require_processing_intent === true;
    const directWorld = verifyPageSave && snapshot.supports_direct_page_save
      && snapshot.record.document_id === args.documentId && expectedRevision === snapshot.loaded_revision
      && !guestBuildActive()
      ? snapshot.record.world_id
      : null;
    const workingCopyRevision = snapshot.working_copy_revision ?? null;
    const write = {
      document_id: args.documentId,
      markdown,
      ...presentationFields,
      expected_revision: expectedRevision,
    };
    const stillSavingDocument = () => recoveryMounted.current
      && requestedDocument.current === args.documentId && saveGeneration === saveGenerationRef.current;
    const canRetryExactPageCommit = buildPage ? () => stillSavingDocument() && snapshotRef.current === snapshot
      && mutationGenerationAtSaveStart === editorMutationGenerationRef.current && !editor.isDestroyed : undefined;

    try {
      let committed: TiptapMarkdownWriteCommitResponse;
      if (directWorld) {
        dispatch({ type: "COMMIT_STARTED" });
        committed = await saveAuthoredPage({
          ...write,
          world_id: directWorld,
          expected_working_copy_revision: workingCopyRevision,
          canRetryExactPageCommit,
        });
      } else {
        dispatch({ type: "PREPARE_STARTED" });
        const prepared = await prepareWrite(write);
        if (!stillSavingDocument()) return;
        if (!prepared.writer_ok || !prepared.writer_confirm_token) {
          const reason = [...(prepared.warnings ?? []), ...(prepared.diagnostics ?? [])].filter(Boolean).join(' ');
          dispatch({ type: "SAVE_FAILED", message: reason ? `Couldn’t save this page: ${reason}` : "The server could not prepare this save. Your draft is still here." });
          return;
        }
        dispatch({ type: "COMMIT_STARTED" });
        committed = await commitWrite({
          ...write,
          writer_confirm_token: prepared.writer_confirm_token,
          ...(verifyPageSave ? { verifyPageSave } : {}),
          ...(canRetryExactPageCommit ? { canRetryExactPageCommit } : {}),
        });
      }
      if (!stillSavingDocument()) return;
      setLastCommitReceipt(committed);
      if (profile !== committed.layout_writer_profile) {
        dispatch({type: "VERIFICATION_MISMATCH", reason: "The Save receipt did not confirm the layout writer profile. Your local draft was kept."});
        return;
      }
      if (projected && (profile || retainedPlainBase || localState.page_presentation?.items.every(item => item.kind === 'block'))
        && presentationFingerprint(projected.presentation) !== (committed.page_presentation_sha256 ?? null)) {
        dispatch({type: "VERIFICATION_MISMATCH", reason: "The Save receipt does not retain the submitted page presentation. Your local draft was kept."});
        return;
      }
      const receiptForThisSave = committed;
      const verificationGeneration = ++verificationGenerationRef.current;
      let editedDuringSave = editorMutationGenerationRef.current !== mutationGenerationAtSaveStart;
      dispatch({ type: "COMMIT_SUCCEEDED" });
      expectedRevisionRef.current = committed.committed_revision;
      await draftWriter.run(()=>{
        if(saveGeneration!==saveGenerationRef.current || requestedDocument.current!==args.documentId || !recoveryMounted.current)return;
        editedDuringSave=editorMutationGenerationRef.current!==mutationGenerationAtSaveStart;
        const current=localStateRef.current;
        const next=editedDuringSave&&current
          ? applyCommitReceiptBaseRetainingEditorContent({receipt:committed,current})
          : {...applyCommitReceiptToLocalState({receipt:committed,surface:args.surface,kind:args.kind,tiptapJson,markdown,presentation:projected?.presentation}),dirty:editedDuringSave};
        writeVerifiedLocalState(storage,next);
        if (!editedDuringSave) releaseManualSave(editor);
        localStateRef.current=next;localDirtyRef.current=next.dirty;setLocalState(next);
      },{refusedSnapshot:localStateRef.current??undefined});

      if(saveGeneration!==saveGenerationRef.current || requestedDocument.current!==args.documentId || !recoveryMounted.current)return;
      if (committed.writer_ok && (committed.file_fingerprint == null || committed.file_fingerprint === "")) {
        setSnapshot(null);
        dispatch({
          type: "VERIFICATION_MISMATCH",
          reason: "Commit receipt is missing file_fingerprint after successful write.",
        });
        return;
      }

      setSnapshot((current) => {
        if (!current) return current;
        const nextSnapshot: WorkspaceDocumentSnapshot = {
          ...current,
          record: committed.committed_record,
          // Only a verified snapshot can supply the next working-copy basis.
          supports_direct_page_save: false,
          ...presentationFields,
          page_presentation_sha256: committed.page_presentation_sha256 ?? null,
          markdown,
          content_sha256: committed.normalized_content_sha256,
          file_fingerprint: committed.file_fingerprint as string,
          file_exists: false,
          committed_markdown: markdown,
          committed_content_sha256: committed.normalized_content_sha256,
          loaded_revision: committed.committed_revision,
        };
        snapshotRef.current = nextSnapshot;
        return nextSnapshot;
      });
      // Saving acknowledges this live editor's content. Changing documentKey here
      // would recreate TipTap, dropping focus, selection and undo at each autosave.
      // Whole-document replacement remains explicit in load/import/recovery paths.

      dispatch({ type: "VERIFICATION_STARTED" });
      try {
        const refreshed = (verifyPageSave ? committed.verified_page_snapshot : undefined)
          ?? await readSnapshot(args.documentId);
        if (
          saveGeneration !== saveGenerationRef.current
          || verificationGeneration !== verificationGenerationRef.current
        ) {
          return;
        }
        const verification = verifyCommitReceiptAgainstSnapshot(receiptForThisSave, refreshed);
        if (profile !== refreshed.layout_writer_profile) {
          dispatch({type: "VERIFICATION_MISMATCH", reason: "The reopened Page did not retain its layout writer profile."});
          return;
        }
        if (!verification.ok) {
          dispatch({ type: "VERIFICATION_MISMATCH", reason: verification.reason });
          return;
        }
        if (snapshot.record.require_processing_intent) {
          if (refreshed.record.world_id !== snapshot.record.world_id || !refreshed.record.require_processing_intent ||
              refreshed.record.revision !== refreshed.loaded_revision || refreshed.record.content_status !== "committed" ||
              refreshed.content_sha256 !== refreshed.committed_content_sha256) {
            dispatch({type:"VERIFICATION_MISMATCH",reason:"The saved page changed. Review both copies."});
            return;
          }
          snapshotRef.current = refreshed;
          setSnapshot(refreshed);
        }
        dispatch({ type: "VERIFICATION_SUCCEEDED", dirty: localDirtyRef.current });
        expectedRevisionRef.current = receiptForThisSave.committed_revision;
      } catch (verifyError) {
        if (
          saveGeneration !== saveGenerationRef.current
          || verificationGeneration !== verificationGenerationRef.current
        ) {
          return;
        }
        dispatch({
          type: "VERIFICATION_FAILED",
          message: verifyError instanceof Error
            ? verifyError.message
            : "Commit succeeded; snapshot verification failed.",
          dirty: localDirtyRef.current,
        });
      }
    } catch (saveError) {
      if (saveGeneration !== saveGenerationRef.current || requestedDocument.current!==args.documentId || !recoveryMounted.current) return;
      if (snapshot.record.require_processing_intent) {
        // Compare against a new authorized snapshot after conflicts and lost
        // replies. Only re-open after the exact current draft reached storage.
        try {
          const fresh = await readSnapshot(args.documentId);
          if (saveGeneration !== saveGenerationRef.current || requestedDocument.current !== args.documentId || !recoveryMounted.current) return;
          if (fresh.record.world_id === snapshot.record.world_id && fresh.record.document_id === args.documentId &&
              fresh.record.require_processing_intent && (fresh.loaded_revision !== expectedRevision
                || (directWorld && (fresh.working_copy_revision ?? null) !== workingCopyRevision))) {
            if (retainArchivedDraft(snapshot, fresh)) return;
            await draftWriter.drain();
            if (saveGeneration !== saveGenerationRef.current || requestedDocument.current !== args.documentId || !recoveryMounted.current) return;
            await openFromSnapshot({failedSaveBasis:snapshot});
            return;
          }
        } catch { /* Keep the editor intact until the user can reconnect. */ }
      }
      dispatch({
        type: "SAVE_FAILED",
        message: directWorld && saveError instanceof LiveApiError && saveError.status === 422
          ? `Couldn’t save this page: ${saveError.message} Your edits are still here.`
          : snapshot.record.require_processing_intent
            ? "Couldn’t confirm the save. Check your connection or sign in again. Your edits are still here."
            : saveError instanceof Error ? saveError.message : "Markdown save failed.",
      });
    }
  }, [archived, retainArchivedDraft, openFromSnapshot, sourceBlocksSave, args.documentId, args.kind, args.surface, dispatch, editor, localState, snapshot, storage,draftWriter,queueLocalState,readSnapshot,prepareWrite,commitWrite,pageComposerEnabled,buildPage,args.supportsPagePresentation]);

  const discardLocalDraft = useCallback(async () => {
    if (await openFromSnapshot({ clearLocalFirst: true }) && editor) releaseManualSave(editor);
  }, [editor,openFromSnapshot]);

  // Unlike an explicit reload, keep the editor usable until a newer committed
  // snapshot has been verified. Never discard an intervening edit or save.
  const refreshGeneration = useRef(0);
  const refreshSavedPassage = useCallback(async (worldId: string, stillCurrent: () => boolean) => {
    const before = snapshotRef.current;
    const local = localStateRef.current;
    const generation = editorMutationGenerationRef.current;
    const opening = openGenerationRef.current;
    const saving = saveGenerationRef.current;
    const refresh = ++refreshGeneration.current;
    const current = () => refreshGeneration.current === refresh && recoveryMounted.current
      && requestedDocument.current === args.documentId && phaseRef.current === "ready_clean" && !localDirtyRef.current && !local?.dirty
      && snapshotRef.current === before && localStateRef.current === local
      && editorMutationGenerationRef.current === generation && openGenerationRef.current === opening
      && saveGenerationRef.current === saving && stillCurrent();
    if (!before || !local || before.record.world_id !== worldId || !current()) return;
    try {
      const next = await readSnapshot(args.documentId);
      if (!current() || next.record.document_id !== args.documentId || next.record.world_id !== worldId
        || next.loaded_revision <= before.loaded_revision || next.record.content_status !== "committed"
        || next.committed_content_sha256 !== next.content_sha256 || next.committed_markdown !== next.markdown) return;
      // Undo of creation archives the page. Only a newer authoritative snapshot
      // may retire a clean editor. Keep browser storage intact for recovery.
      if (next.record.status === "discarded") {
        if (args.surface !== "build" || next.record.kind !== args.kind
          || next.record.revision !== next.loaded_revision || !Number.isSafeInteger(next.loaded_revision)) return;
        expectedRevisionRef.current = null;
        snapshotRef.current = null;
        localStateRef.current = null;
        setSnapshot(null);
        setLocalState(null);
        setLastCommitReceipt(null);
        dispatch({type:"OPEN_FAILED",message:"This page was archived. Open another page from the library."});
        return;
      }
      const opened = openWorkspaceDocumentAuthoringState({
        documentId: args.documentId, snapshot: next, stored: local,
        surface: args.surface, kind: args.kind, emptyMarkdownFallback,
      });
      if (!opened.localState || opened.localState.dirty || opened.status === "conflict" || opened.status === "reject") return;
      await draftWriter.refreshClean(opened.localState, current);
      if (!current()) return;
      expectedRevisionRef.current = next.loaded_revision;
      snapshotRef.current = next;
      localStateRef.current = opened.localState;
      setSnapshot(next);
      setLocalState(opened.localState);
      setReconciliation(opened.reconciliation);
      setLastCommitReceipt(null);
      setDocumentKey(`${args.documentId}:${next.loaded_revision}:clean`);
      dispatch({type:"OPEN_READY",dirty:false});
    } catch {
      // The conversation still owns the saved link. Draft storage errors are
      // surfaced by the coordinator. Never retry the write or clear the editor.
    }
  }, [args.documentId, args.kind, args.surface, readSnapshot, draftWriter, emptyMarkdownFallback, dispatch]);

  const reloadFromSnapshot = useCallback(async () => {
    dispatch({ type: "RELOAD_STARTED" });
    await openFromSnapshot();
  }, [dispatch, openFromSnapshot]);

  const adoptMetadataUpdate = useCallback((update: {
    previousRevision: number;
    record: WorkspaceDocumentRecord;
  }): AdoptMetadataUpdateResult => {
    const snap = snapshotRef.current;
    const current = localStateRef.current;
    if (!snap || !current) {
      return { ok: false, reason: "No admitted snapshot for metadata adoption." };
    }
    if (
      update.record.document_id !== args.documentId
      || update.record.document_id !== snap.record.document_id
      || update.record.document_id !== current.document_id
    ) {
      return { ok: false, reason: "Metadata response document identity mismatch." };
    }
    if (snap.loaded_revision !== update.previousRevision) {
      return {
        ok: false,
        reason: `Metadata adoption launched from revision ${update.previousRevision}, snapshot is ${snap.loaded_revision}.`,
      };
    }
    if (current.base_revision !== update.previousRevision) {
      return {
        ok: false,
        reason: `Metadata adoption launched from revision ${update.previousRevision}, local base is ${current.base_revision}.`,
      };
    }
    if (update.record.revision !== update.previousRevision + 1) {
      return {
        ok: false,
        reason: `Expected metadata successor revision ${update.previousRevision + 1}, got ${update.record.revision}.`,
      };
    }
    if (update.record.kind !== args.kind) {
      return { ok: false, reason: "Metadata response kind is not admissible for this session." };
    }
    if (update.record.status !== "active") {
      return { ok: false, reason: "Metadata response status is not admissible for this session." };
    }

    const now = new Date().toISOString();
    const nextSnapshot: WorkspaceDocumentSnapshot = {
      ...snap,
      record: update.record,
      loaded_revision: update.record.revision,
      // Body / digest / file identity deliberately unchanged.
      markdown: snap.markdown,
      content_sha256: snap.content_sha256,
      file_fingerprint: snap.file_fingerprint,
      file_exists: snap.file_exists,
    };
    const nextLocal: WorkspaceDocumentLocalState = {
      ...current,
      title: update.record.title,
      base_revision: update.record.revision,
      // Digest, dirty, TipTap JSON, exported markdown, and authority bit unchanged.
      base_content_sha256: current.base_content_sha256,
      dirty: current.dirty,
      tiptap_json: current.tiptap_json,
      exported_markdown: current.exported_markdown,
      exported_markdown_authoritative: current.exported_markdown_authoritative,
      updated_at: now,
      last_local_save_at: now,
    };

    expectedRevisionRef.current = update.record.revision;
    snapshotRef.current = nextSnapshot;
    localStateRef.current = nextLocal;
    localDirtyRef.current = nextLocal.dirty;
    setSnapshot(nextSnapshot);
    setLocalState(nextLocal);
    queueLocalState(nextLocal);
    // documentKey intentionally unchanged — TipTap must not remount.
    return { ok: true, record: update.record };
  }, [args.documentId, args.kind, storage,queueLocalState]);

  const dirty = localState?.dirty ?? false;
  const localAdmission = useMemo<WorkspaceDocumentLocalAdmission | null>(() => {
    if (!localState) return null;
    return {
      documentId: localState.document_id,
      surface: localState.surface,
      kind: localState.kind,
      dirty: localState.dirty,
      baseRevision: localState.base_revision,
      baseContentSha256: localState.base_content_sha256,
    };
  }, [localState]);
  const phase = machine.phase;
  const statusLabel = useMemo(
    () => statusLabelForPhase({
      phase,
      contentStatus: snapshot?.record.content_status ?? null,
      conflictReason: machine.conflictReason ?? reconciliation?.conflictReason,
      error: machine.error,
      verificationStatus: machine.verificationStatus,
    }),
    [
      machine.conflictReason,
      machine.error,
      machine.verificationStatus,
      phase,
      reconciliation?.conflictReason,
      snapshot?.record.content_status,
    ],
  );

  const record = useMemo(() => {
    if (!ACCEPTED_RECORD_PHASES.has(phase)) return null;
    if (!snapshot || !localState) return null;
    return snapshot.record;
  }, [localState, phase, snapshot]);

  const layoutSource = localState?.exported_markdown;
  const pageComposerDisabledReason = useMemo(() => {
    if (layoutSource === undefined) return "Load a page first.";
    if (!pageComposerEnabled) return "Layout editing is unavailable here.";
    return composerDisabledReason(layoutSource);
  }, [layoutSource, pageComposerEnabled]);

  const saveDisabledReason = archived ? archiveMessage : persistenceStatus.pending ? "The latest local draft is still saving."
    : persistenceStatus.error ? persistenceStatus.error
    : phase === "conflict" ? "The browser draft and saved version differ. Review conflicting copies before saving."
    : !editor ? "The editor is still loading."
    : !isEditorInteractive(phase) || isSaveDisabled(phase)
      ? "The document is not ready to save."
    : localState?.exported_markdown_authoritative
      ? (hasBlockingMarkdownImportDiagnostics(localState.exported_markdown)
        ? "The preserved source uses Markdown this editor cannot save yet. Review the protected copies for details."
        : "This local copy was protected after an earlier editing problem. Review it once to resume saving.")
    : localState?.page_presentation_pending ? "Finish or remove the incomplete layout block before saving. Your draft is kept."
    : (requireDirtyToSave && !dirty) ? "No unsaved changes."
    : canSave && !canSave() ? "This document is read-only or cannot be saved here."
    : null;
  const tourDepartureReason = persistenceStatus.pending ? 'Wait for the local draft to finish saving.'
    : persistenceStatus.error ?? (dirty ? 'Wait for Saved, or resolve the retained document draft before navigating.'
    : phase !== 'ready_clean' ? 'Finish loading or resolve the document recovery before navigating.' : null);
  useTourNavigationGuard(snapshot?.record.world_id ? {worldId:snapshot.record.world_id,reason:impact=>impact==='departure'?tourDepartureReason:null}:null);
  const legacyStatus: WorkspaceDocumentAuthoringStatus = phase;

  return {
    status: legacyStatus,
    manualSaveRequired: localState?.manual_save_required === true,
    phase,
    error: archived ? archiveMessage : machine.error,
    snapshot,
    record,
    reconciliation,
    editorContent: localState?.tiptap_json ?? markdownToTiptapDoc(snapshot?.markdown ?? "").doc,
    documentKey,
    dirty,
    exportedMarkdownAuthoritative: Boolean(localState?.exported_markdown_authoritative),
    pageComposerEnabled,
    pageComposerDisabledReason,
    localAdmission,
    statusLabel:persistenceStatus.pending?"Saving local copy…":persistenceStatus.error?"Local copy needs attention":statusLabel,
    saveDisabled: archived || !editor
      || !isEditorInteractive(phase)
      || isSaveDisabled(phase)
      || (requireDirtyToSave && !dirty)
      || persistenceStatus.pending || Boolean(persistenceStatus.error)
      || Boolean(localState?.exported_markdown_authoritative) || Boolean(localState?.page_presentation_pending)
      || (canSave ? !canSave() : false),
    conflictRecovery: { prepare: prepareConflictRecovery, resolve: resolveConflictRecovery, protectedCopies: protectedConflictCopies },
    saveDisabledReason, draftRecoveryAvailable, prepareDraftRecovery, confirmDraftRecovery, prepareDraftRestore, restoreDraftRecovery,
    lastCommitReceipt,
    editor,
    setEditor: handleSetEditor,
    handleEditorUpdate,
    markDirty,
    saveMarkdown,
    flushLocalDraft: () => draftWriter.drain(),
    reloadFromSnapshot,
    refreshSavedPassage,
    discardLocalDraft,
    adoptMetadataUpdate,
  };
}
