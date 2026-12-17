import {useBuildSettings} from "../buildSurface/useBuildSettings";
import {useTourNavigationGuard} from '../guidedTour/Navigation';
import {useGuidedTour} from '../guidedTour/GuidedTour';
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { LiveApiError, getWorkspaceDocumentSnapshot, updateWorkspaceDocumentMetadata } from "../api/liveApi";
import type { WorkspaceDocumentRecord } from "../api/types";
import { useWorkspaceDocumentAuthoring } from "../workspaceDocument/useWorkspaceDocumentAuthoring";
import { isEditorInteractive } from "../workspaceDocument/workspaceDocumentAuthoringMachine";
import type {
  AdmissionLookupResult,
  AdmittedDocumentEnvelope,
  DocumentAdmissionPolicy,
  DocumentCommandResult,
  MarkdownCanvasSessionProviderProps,
  MarkdownCanvasSessionValue,
} from "./markdownCanvasTypes";
import {
  DOCUMENT_METADATA_UPDATE_COMMAND_ID,
  DOCUMENT_SAVE_COMMAND_ID,
} from "./markdownCanvasTypes";
import { useCanvasCommand } from "./useCanvasCommand";const MarkdownCanvasSessionContext = createContext<MarkdownCanvasSessionValue | null>(null);

export function useMarkdownCanvasSession(): MarkdownCanvasSessionValue {
  const value = useContext(MarkdownCanvasSessionContext);
  if (!value) {
    throw new Error("useMarkdownCanvasSession requires MarkdownCanvasSessionProvider");
  }
  return value;
}

export function useOptionalMarkdownCanvasSession(): MarkdownCanvasSessionValue | null {
  return useContext(MarkdownCanvasSessionContext);
}

function admitDocument(args: {
  documentId: string;
  surface: MarkdownCanvasSessionProviderProps["surface"];
  kind: MarkdownCanvasSessionProviderProps["kind"];
  policy: DocumentAdmissionPolicy;
  phase: MarkdownCanvasSessionValue["phase"];
  dirty: boolean;
  snapshot: MarkdownCanvasSessionValue["snapshot"];
  record: MarkdownCanvasSessionValue["record"];
  localBaseRevision: number | null;
  localBaseContentSha256: string | null;
  localSurface: string | null;
  localDocumentId: string | null;
}): AdmissionLookupResult {
  const {
    documentId,
    surface,
    kind,
    policy,
    phase,
    dirty,
    snapshot,
    record,
    localBaseRevision,
    localBaseContentSha256,
    localSurface,
    localDocumentId,
  } = args;

  if (!snapshot || !record) {
    return { ok: false, code: "document_missing" };
  }
  if (record.document_id !== documentId) {
    return { ok: false, code: "document_identity_mismatch" };
  }

  const baseEnvelope = {
    documentId,
    revision: snapshot.loaded_revision,
    contentSha256: snapshot.content_sha256,
    contentStatus: record.content_status,
    documentKind: kind,
    surfaceId: surface,
  } as const;

  if (policy === "loaded") {
    if (phase === "unloaded" || phase === "loading" || phase === "load_error") {
      return { ok: false, code: "document_not_loaded" };
    }
    return { ok: true, envelope: { ...baseEnvelope } };
  }

  if (policy === "editable") {
    if (!isEditorInteractive(phase)) {
      return { ok: false, code: "document_not_editable" };
    }
    return { ok: true, envelope: { ...baseEnvelope } };
  }

  // committed_clean
  if (localDocumentId == null) {
    return { ok: false, code: "document_missing" };
  }
  if (localDocumentId !== documentId || localSurface !== surface) {
    return { ok: false, code: "authority_mismatch" };
  }
  if (dirty) {
    return { ok: false, code: "document_dirty" };
  }
  if (record.content_status !== "committed") {
    return { ok: false, code: "document_not_committed" };
  }
  if (localBaseRevision == null || localBaseContentSha256 == null) {
    return { ok: false, code: "document_missing" };
  }
  if (localBaseRevision !== snapshot.loaded_revision) {
    return {
      ok: false,
      code: "revision_mismatch",
      detail: `${localBaseRevision}!=${snapshot.loaded_revision}`,
    };
  }
  if (localBaseContentSha256 !== snapshot.content_sha256) {
    return { ok: false, code: "digest_mismatch" };
  }
  if (phase === "conflict" || phase === "load_error" || phase === "loading" || phase === "unloaded") {
    return { ok: false, code: "document_not_ready" };
  }

  return {
    ok: true,
    envelope: {
      documentId,
      revision: snapshot.loaded_revision,
      contentSha256: snapshot.content_sha256,
      contentStatus: "committed",
      documentKind: kind,
      surfaceId: surface,
    },
  };
}

export function MarkdownCanvasSessionProvider(props: MarkdownCanvasSessionProviderProps) {
  const tour=useGuidedTour();
  const [tourSaveScope,setTourSaveScope]=useState<ReturnType<NonNullable<typeof tour>['captureScope']>>(null);
  const {
    documentId,
    surface,
    kind,
    children,
    storage,
    emptyMarkdownFallback,
    requireDirtyToSave,
    canSave,
    saveConflictsWith = [],
  } = props;

  const saveConflicts = useMemo(
    () => [...saveConflictsWith],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [saveConflictsWith.join("\0")],
  );

  const authoring = useWorkspaceDocumentAuthoring({
    documentId,
    initialSnapshot: props.initialSnapshot,
    surface,
    kind,
    storage,
    emptyMarkdownFallback,
    requireDirtyToSave,
    canSave,
  });

  const lookupAdmission = useCallback(
    (policy: DocumentAdmissionPolicy): AdmissionLookupResult => admitDocument({
      documentId,
      surface,
      kind,
      policy,
      phase: authoring.phase,
      dirty: authoring.dirty,
      snapshot: authoring.snapshot,
      record: authoring.record,
      localBaseRevision: authoring.localAdmission?.baseRevision ?? null,
      localBaseContentSha256: authoring.localAdmission?.baseContentSha256 ?? null,
      localSurface: authoring.localAdmission?.surface ?? null,
      localDocumentId: authoring.localAdmission?.documentId ?? null,
    }),
    [
      authoring.dirty,
      authoring.localAdmission,
      authoring.phase,
      authoring.record,
      authoring.snapshot,
      documentId,
      kind,
      surface,
    ],
  );

  const getAdmittedDocument = useCallback(
    (policy: DocumentAdmissionPolicy): AdmittedDocumentEnvelope | null => {
      const result = lookupAdmission(policy);
      return result.ok ? result.envelope : null;
    },
    [lookupAdmission],
  );

  const { activeCommand, runDocumentCommand } = useCanvasCommand({
    documentId,
    lookupAdmission,
  });

  const saveMarkdown = useCallback(async () => {
    const result = await runDocumentCommand(
      {
        id: DOCUMENT_SAVE_COMMAND_ID,
        conflictsWith: saveConflicts,
        admission: "none",
        invalidateOnDocumentChange: true,
      },
      async ({ signal }) => {
        if (signal.aborted) throw new Error("Save aborted.");
        setTourSaveScope(tour?.captureScope()??null);
        await authoring.saveMarkdown();
      },
    );
    if (!result.ok && result.code !== "duplicate_command" && result.code !== "conflict") {
      // Authoring already surfaces save errors on the session; conflict/duplicate are silent no-ops
      // matching prior disabled-button races. Other failures remain visible via authoring.error.
    }
  }, [authoring, runDocumentCommand, saveConflicts, tour?.captureScope]);

  const updateDocumentMetadata = useCallback(
    async (patch: Parameters<MarkdownCanvasSessionValue["updateDocumentMetadata"]>[0]):
      Promise<DocumentCommandResult<WorkspaceDocumentRecord>> => {
      return runDocumentCommand(
        {
          id: DOCUMENT_METADATA_UPDATE_COMMAND_ID,
          conflictsWith: [DOCUMENT_SAVE_COMMAND_ID, ...saveConflicts],
          admission: "editable",
          invalidateOnDocumentChange: true,
        },
        async ({ envelope, signal, documentId: commandDocumentId }) => {
          if (!envelope) {
            throw new Error("Metadata update requires an admitted editable document.");
          }
          if (signal.aborted) {
            throw new Error("Metadata update aborted.");
          }
          const previousRevision = envelope.revision;
          let record: WorkspaceDocumentRecord;
          try {
            record = await updateWorkspaceDocumentMetadata(commandDocumentId, {
              ...("title" in patch ? { title: patch.title.trim() } : patch),
              expected_revision: previousRevision,
            });
          } catch (error) {
            if (error instanceof LiveApiError && error.status === 409) {
              throw new Error("Source changed elsewhere. Reload before retrying.");
            }
            if (signal.aborted || !authoring.record?.require_processing_intent ||
                (error instanceof LiveApiError && error.status >= 400 && error.status < 500)) throw error;
            // A gateway can lose a successful PATCH. Accept only the exact
            // successor with the same body and layout. Never repeat the PATCH.
            const fresh = await getWorkspaceDocumentSnapshot(commandDocumentId);
            if (fresh.loaded_revision !== previousRevision + 1 || fresh.record.revision !== fresh.loaded_revision ||
                fresh.content_sha256 !== envelope.contentSha256 ||
                fresh.page_presentation_sha256 !== authoring.snapshot?.page_presentation_sha256 ||
                fresh.working_copy_revision !== authoring.snapshot?.working_copy_revision) throw error;
            record = fresh.record;
          }
          if (signal.aborted) {
            throw new Error("Metadata update aborted.");
          }
          if (authoring.record?.require_processing_intent &&
              (!record.require_processing_intent || record.world_id !== authoring.record.world_id ||
                ("title" in patch ? record.title !== patch.title.trim()
                  : "document_class" in patch ? record.document_class !== "lore" || record.recap_session != null || record.recap_campaign_id != null
                  : record.recap_campaign_id !== patch.recap_campaign_id || record.recap_session !== patch.recap_session))) {
            throw new Error("The saved settings could not be confirmed.");
          }
          // Re-registering a missing campaign can update Core alone. Keep the
          // existing canvas and dirty draft when no page revision was written.
          const current = authoring.record;
          if ("register_recap_campaign" in patch && patch.register_recap_campaign &&
              current?.document_id === commandDocumentId && record.document_id === commandDocumentId &&
              current.world_id && record.world_id === current.world_id && record.kind === current.kind &&
              record.status === "active" && record.revision === previousRevision && current.revision === previousRevision &&
              current.recap_campaign_id === patch.recap_campaign_id && record.recap_campaign_id === patch.recap_campaign_id &&
              current.recap_session === patch.recap_session && record.recap_session === patch.recap_session) {
            return current;
          }
          const adopted = authoring.adoptMetadataUpdate({
            previousRevision,
            record,
          });
          if (!adopted.ok) {
            throw new Error(adopted.reason);
          }
          return adopted.record;
        },
      );
    },
    [authoring, runDocumentCommand, saveConflicts],
  );

  useTourNavigationGuard(authoring.record?.world_id?{worldId:authoring.record.world_id,reason:()=>activeCommand?'Finish the current document action before opening other controls.':null}:null);
  const saveBlockedByCommand = Boolean(
    activeCommand && saveConflicts.includes(activeCommand.id),
  );

  const settings = useBuildSettings({
    record:authoring.record, phase:authoring.phase, error:authoring.error,
    lastCommitReceipt:authoring.lastCommitReceipt, activeCommand, updateDocumentMetadata,
  });
  const value = useMemo<MarkdownCanvasSessionValue>(
    () => ({
      documentId,
      settings,
      phase: authoring.phase,
      record: authoring.record,
      snapshot: authoring.snapshot,
      dirty: authoring.dirty,
      exportedMarkdownAuthoritative: authoring.exportedMarkdownAuthoritative,
      pageComposerEnabled: authoring.pageComposerEnabled,
      pageComposerDisabledReason: authoring.pageComposerDisabledReason,
      error: authoring.error,
      statusLabel: authoring.statusLabel,
      reconciliation: authoring.reconciliation,
      editorContent: authoring.editorContent,
      documentKey: authoring.documentKey,
      saveDisabled: authoring.saveDisabled || saveBlockedByCommand,
      saveDisabledReason: saveBlockedByCommand ? "Wait for the current document action to finish." : authoring.saveDisabledReason,
      conflictRecovery: authoring.conflictRecovery ? {
        ...authoring.conflictRecovery,
        prepare: () => {
          if (activeCommand) throw new Error("Wait for the current document action to finish.");
          return authoring.conflictRecovery!.prepare();
        },
        resolve: async (review, choice) => {
          if (activeCommand) throw new Error("Wait for the current document action to finish.");
          await authoring.conflictRecovery!.resolve(review, choice);
        },
      } : undefined,
      draftRecoveryAvailable: authoring.draftRecoveryAvailable,
      prepareDraftRecovery: () => {
        if (activeCommand) throw new Error("Wait for the current document action to finish.");
        return authoring.prepareDraftRecovery();
      },
      confirmDraftRecovery: (review, mode) => {
        if (activeCommand) throw new Error("Wait for the current document action to finish.");
        return authoring.confirmDraftRecovery(review, mode);
      },
      prepareDraftRestore: () => {
        if (activeCommand) throw new Error("Wait for the current document action to finish.");
        return authoring.prepareDraftRestore();
      },
      restoreDraftRecovery: (review, copyId) => {
        if (activeCommand) throw new Error("Wait for the current document action to finish.");
        return authoring.restoreDraftRecovery(review, copyId);
      },
      tourSaveScope,
      manualSaveRequired: authoring.manualSaveRequired,
      lastCommitReceipt: authoring.lastCommitReceipt,
      activeCommand,
      editor: authoring.editor,
      setEditor: authoring.setEditor,
      handleEditorUpdate: authoring.handleEditorUpdate,
      markDirty: authoring.markDirty,
      saveMarkdown,
      reloadFromSnapshot: authoring.reloadFromSnapshot,
      refreshSavedPassage: authoring.refreshSavedPassage,
      discardLocalDraft: authoring.discardLocalDraft,
      getAdmittedDocument,
      lookupAdmission,
      runDocumentCommand,
      updateDocumentMetadata,
    }),
    [
      activeCommand,
      settings,
      authoring,
      tourSaveScope,
      documentId,
      getAdmittedDocument,
      lookupAdmission,
      runDocumentCommand,
      saveBlockedByCommand,
      saveMarkdown,
      updateDocumentMetadata,
    ],
  );

  return (
    <MarkdownCanvasSessionContext.Provider value={value}>
      {children}
    </MarkdownCanvasSessionContext.Provider>
  );
}

/** Test/helper escape hatch: evaluate admission without React. */
export function evaluateAdmissionForTests(
  args: Parameters<typeof admitDocument>[0],
): AdmittedDocumentEnvelope | null {
  const result = admitDocument(args);
  return result.ok ? result.envelope : null;
}

export type { MarkdownCanvasSessionValue };
export type MarkdownCanvasSessionChildren = ReactNode;
