import { MANUAL_SAVE_DRAFT_SCHEMA } from "../tiptap/state/tiptapLocalState";
import "../tiptap/pageComposer/apiPresentation";
import { hydratePresentation } from "../tiptap/pageComposer/presentation";
import type { WorkspaceDocumentSnapshot } from "../api/types";
import { tiptapJsonToSemanticMarkdown } from "../tiptap/markdown/calloutMarkdown";
import { hasBlockingMarkdownImportDiagnostics, markdownToTiptapDoc } from "../tiptap/markdown/markdownToTiptap";
import { semanticMarkdownSerializationDiagnostics } from "../tiptap/markdown/semanticMarkdownSafety";
import {
  buildInitialWorkspaceDocumentLocalState,
  type WorkspaceDocumentLocalKind,
  type WorkspaceDocumentLocalSurface,
  type WorkspaceDocumentLocalState,
} from "../tiptap/state/tiptapLocalState";
import { reconcileLocalDraft, type ReconcileLocalDraftResult } from "./reconcileLocalDraft";
import { assertSurfaceAuthority } from "./surfaceAuthority";

export interface OpenWorkspaceDocumentAuthoringArgs {
  documentId: string;
  snapshot: WorkspaceDocumentSnapshot;
  stored: WorkspaceDocumentLocalState | null;
  surface: WorkspaceDocumentLocalSurface;
  kind: WorkspaceDocumentLocalKind;
  /** Used when snapshot markdown is empty (typical draft with no file yet). */
  emptyMarkdownFallback?: unknown;
  allowDiscarded?: boolean;
}

export interface OpenWorkspaceDocumentAuthoringResult {
  reconciliation: ReconcileLocalDraftResult;
  localState: WorkspaceDocumentLocalState | null;
  status: "ready" | "conflict" | "reject";
}

function chooseEditorContent(args: {
  reconciliation: ReconcileLocalDraftResult;
  snapshotMarkdown: string;
  emptyMarkdownFallback?: unknown;
}): {
  tiptapJson: unknown;
  exportedMarkdown: string;
  dirty: boolean;
  exportedMarkdownAuthoritative: boolean;
} {
  const { reconciliation, snapshotMarkdown } = args;

  if (reconciliation.kind === "dirty-match" && reconciliation.localState) {
    const localState = reconciliation.localState;
    if (localState.page_presentation_pending) {
      return {tiptapJson: localState.tiptap_json, exportedMarkdown: localState.exported_markdown, dirty: true, exportedMarkdownAuthoritative: localState.exported_markdown_authoritative};
    }
    if (
      localState.exported_markdown_authoritative
      || hasBlockingMarkdownImportDiagnostics(snapshotMarkdown)
    ) {
      // Keep local TipTap projection edits; save admission still uses the
      // authoritative source markdown (fail closed on durable write).
      // Reference labels are already semantic: v5+ local state migrates them
      // once at read time (schema provenance), never here.
      return {
        tiptapJson: localState.tiptap_json,
        exportedMarkdown: localState.exported_markdown_authoritative
          ? localState.exported_markdown
          : snapshotMarkdown,
        dirty: true,
        exportedMarkdownAuthoritative: true,
      };
    }
    // Parser upgrades should rehydrate from Markdown when that Markdown is a
    // lossless representation. If the local TipTap draft contains a structure
    // this serializer cannot represent, keep the richer local JSON instead of
    // destroying an unsaved edit during reload.
    if (semanticMarkdownSerializationDiagnostics(localState.tiptap_json).length > 0) {
      return {
        tiptapJson: localState.tiptap_json,
        exportedMarkdown: localState.exported_markdown,
        dirty: true,
        exportedMarkdownAuthoritative: false,
      };
    }
    return {
      tiptapJson: markdownToTiptapDoc(localState.exported_markdown).doc,
      exportedMarkdown: localState.exported_markdown,
      dirty: true,
      exportedMarkdownAuthoritative: false,
    };
  }

  if (snapshotMarkdown.trim()) {
    const tiptapJson = markdownToTiptapDoc(snapshotMarkdown).doc;
    return {
      tiptapJson,
      exportedMarkdown: snapshotMarkdown,
      dirty: false,
      exportedMarkdownAuthoritative: hasBlockingMarkdownImportDiagnostics(snapshotMarkdown),
    };
  }

  // Empty server file: keep an existing clean local draft when present.
  if (reconciliation.localState) {
    return {
      tiptapJson: reconciliation.localState.tiptap_json,
      exportedMarkdown: reconciliation.localState.exported_markdown,
      dirty: false,
      exportedMarkdownAuthoritative: reconciliation.localState.exported_markdown_authoritative,
    };
  }

  const tiptapJson = args.emptyMarkdownFallback ?? markdownToTiptapDoc("").doc;
  return {
    tiptapJson,
    exportedMarkdown: tiptapJsonToSemanticMarkdown(tiptapJson),
    dirty: false,
    exportedMarkdownAuthoritative: false,
  };
}

export function openWorkspaceDocumentAuthoringState(
  args: OpenWorkspaceDocumentAuthoringArgs,
): OpenWorkspaceDocumentAuthoringResult {
  const authority = assertSurfaceAuthority({
    requestedDocumentId: args.documentId,
    requestedKind: args.kind,
    surface: args.surface,
    record: args.snapshot.record,
    loadedRevision: args.snapshot.loaded_revision,
    allowDiscarded: args.allowDiscarded,
  });
  if (!authority.ok) {
    return {
      reconciliation: {
        kind: "reject",
        markdown: args.snapshot.markdown,
        localState: null,
        rejectReason: authority.rejectReason,
      },
      localState: null,
      status: "reject",
    };
  }

  const authoritativeKind = authority.authoritativeKind ?? args.kind;
  const reconciliation = reconcileLocalDraft(args.snapshot, args.stored);

  if (reconciliation.kind === "conflict") {
    return { reconciliation, localState: args.stored, status: "conflict" };
  }
  if (reconciliation.kind === "reject") {
    return { reconciliation, localState: null, status: "reject" };
  }

  const chosen = chooseEditorContent({
    reconciliation,
    snapshotMarkdown: args.snapshot.markdown,
    emptyMarkdownFallback: args.emptyMarkdownFallback,
  });
  const presentation = reconciliation.kind === "dirty-match"
    ? reconciliation.localState?.page_presentation
    : args.snapshot.page_presentation;
  if (presentation != null && !chosen.exportedMarkdownAuthoritative && !reconciliation.localState?.page_presentation_pending) {
    // Invalid composed state is a load error, never silently flattened. Caller
    // retains original local bytes and the immutable server revision.
    // A saved presentation is bound to the exact saved bytes, including an
    // empty Markdown body. The empty-page starter is only a fallback when
    // there is no authoritative presentation to hydrate.
    const presentationMarkdown = reconciliation.kind === "dirty-match"
      ? chosen.exportedMarkdown : args.snapshot.markdown;
    chosen.tiptapJson = hydratePresentation(presentationMarkdown, presentation);
    chosen.exportedMarkdown = presentationMarkdown;
  }
  const now = new Date().toISOString();
  const localState: WorkspaceDocumentLocalState = {
    ...buildInitialWorkspaceDocumentLocalState({
      documentId: args.snapshot.record.document_id,
      title: args.snapshot.record.title,
      campaignId: args.snapshot.record.campaign_id,
      kind: authoritativeKind,
      targetSession: args.snapshot.record.target_session,
      surface: args.surface,
      baseRevision: args.snapshot.loaded_revision,
      baseContentSha256: args.snapshot.content_sha256,
      starterContent: chosen.tiptapJson,
      now,
    }),
    base_page_presentation_sha256: args.snapshot.page_presentation_sha256 ?? null,
    ...(args.surface === "build" && args.snapshot.layout_writer_profile ? {
      schema_version: MANUAL_SAVE_DRAFT_SCHEMA,
      layout_writer_profile: args.snapshot.layout_writer_profile,
    } : {}),
    ...((reconciliation.kind === "dirty-match" || reconciliation.kind === "clean-match")
      && reconciliation.localState?.manual_save_required ? {schema_version: MANUAL_SAVE_DRAFT_SCHEMA, manual_save_required: true as const} : {}),
    page_presentation_pending: reconciliation.kind === "dirty-match" && reconciliation.localState?.page_presentation_pending === true,
    ...(presentation !== undefined ? { page_presentation: presentation } : {}),
    tiptap_json: chosen.tiptapJson,
    exported_markdown: chosen.exportedMarkdown,
    exported_markdown_authoritative: chosen.exportedMarkdownAuthoritative,
    dirty: chosen.dirty,
    updated_at: now,
    last_local_save_at: now,
  };

  return { reconciliation, localState, status: "ready" };
}
