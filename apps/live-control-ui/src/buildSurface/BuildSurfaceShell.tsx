import {retainBuildSelection} from "./retainBuildSelection";
import {useLayoutEffect} from "react";
import {watchDocumentReceipts} from "../agentInteraction/documentReceipt";
import {resumeImageLibrary, useImageLibraryTarget} from "../media/useToolboxImages";
import { markdownDraftIssues } from "../tiptap/markdown/semanticMarkdownSafety";
import { compactBuild } from "./buildAuthoring";
import { BuildReferenceCapability } from "./reference/BuildReferenceCapability";
import {useWorkingTarget, type ReadWorkingTarget} from "../agentInteraction/workingTarget";
import {guestBuildActive} from "../guestWorld/guestBuildSession";
import { BuildOpening } from "./BuildOpening";
import {BuildTourObservations} from '../guidedTour/OwnerObservations';
import {BuildWorkPlanHost} from "./BuildWorkPlanHost";
import {BuildEditorToolsPanel, BuildSelectionTools} from './BuildEditorToolsPanel';
import { saveBuildProposal } from './saveBuildProposal';
import { mediaMarkdown } from "../media/mediaReferences";
import { DeferredMediaImageWizard } from "../media/DeferredMediaImageWizard";
import { createBuildComposeBridge, type BuildComposeBridge, type BuildComposeEditorState } from "./buildComposeBridge";
import { BUILD_STUDIO_ACTION, belongsToBuildScope, buildDraftScope, buildUnsavedStarterPrefix, type BuildStarterDraft, type BuildStudioAction, buildStarterTransferKey, deleteBuildDraft, isVolatileBuildDraft, readBuildDraft, readStoredBuildStarter, requestBuildStudioAction, retainBuildDraft } from "./buildStudioActions";
import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import type { JSONContent } from "@tiptap/core";
import { blankPage, MarkdownEditorCore } from "../tiptap/MarkdownEditorCore";
import { tiptapJsonToSemanticMarkdown } from "../tiptap/markdown/calloutMarkdown";
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { graphTagFromFragment } from "../documentReference/documentReference";
import { createPortal } from "react-dom";
import { SurfaceContextAction, SurfaceContextStatus } from "../surfaceInteraction/contextHost";

import { DocumentConversationDock, type PlanConversationPresentationHosts } from "../planSurface/components/PlanConversationDockAdapter";
import { usePublishWorldBuildConversation, type SavedWorldBuildConversationContext } from "../agentInteraction/WorldAgentConversation";
import { authenticatedApiFetch, getBuildSourceNavigation } from "../api/liveApi";
import { MarkdownCanvas } from "../markdownCanvas/MarkdownCanvas";
import {
  useMarkdownCanvasSession,
  useOptionalMarkdownCanvasSession,
  type MarkdownCanvasSessionValue,
} from "../markdownCanvas/MarkdownCanvasSession";
import type { MarkdownCanvasSlots } from "../markdownCanvas/MarkdownCanvas";
import { useAgentInteraction } from "../agentInteraction/useAgentInteraction";
import { parseBuildSourceNavigationQuery, resolveSavedPassage } from "../sourceNavigation/sourceNavigation";
import { getWorldIdForCampaign } from "../worldGraph/worldGraphSurfaceContext";
import { BuildGraphObjectContext, parseBuildGraphPointerFromLocation } from "./BuildGraphObjectContext";
import { buildSaveStateFor, useBuildAutosave } from "./useBuildAutosave";
import "./buildAutosave.css";
import { useBuildMarkdownCanvasSlots } from "./buildMarkdownCanvasAdapter";
import { BUILD_SURFACE_LABEL } from "./buildSurfaceConfig";
import { millExample } from "./buildStarterContent";
import {
  BuildSourceReader,
  type BuildSourceNavigationTarget,
} from "./BuildSourceReader";

/** Rejected authority diagnostics stay in the page UI; Agent Interaction gets no UUID/rev/path/hash. */
export const BUILD_AUTHORITY_REJECTION_AMBIENT = "Document rejected by Build authority";

function hasDraftBody(draft: BuildStarterDraft) {
  return Boolean(draft.content.content?.some(node => node.type !== "paragraph" || node.content?.length));
}

function isPresentableSourcePhase(phase: string): boolean {
  return !["unloaded", "loading", "load_error", "conflict"].includes(phase);
}

const IDLE_SOURCE_NAVIGATION_TARGET: BuildSourceNavigationTarget = { status: "none" };

function BuildPresentableSourceView({
  session,
  editSlots,
  navigationTarget,
  graphTag,
  composeBridge,
}: {
  composeBridge: BuildComposeBridge;
  session: MarkdownCanvasSessionValue;
  editSlots: MarkdownCanvasSlots;
  navigationTarget: BuildSourceNavigationTarget;
  graphTag?: string;
}) {
  useBuildAutosave(session);
  const { status: authStatus, subject } = useHostedAuthStatus();
  const appliedStarter = useRef<string | null>(null);
  const [mediaOpen, setMediaOpen] = useState(false);
  const [formatAndOutlineOpen, setFormatAndOutlineOpen] = useState(false);
  const [mediaError,setMediaError]=useState('');
  const mediaCapture=useRef<Awaited<ReturnType<BuildComposeBridge['capture']>>|null>(null);
  const openMedia = useCallback(async () => {
    try { mediaCapture.current=await composeBridge.capture();setMediaError('');setMediaOpen(true); }
    catch(reason) {setMediaError(reason instanceof Error?reason.message:'Open an editable page first.');}
  }, [composeBridge]);
  useImageLibraryTarget(Boolean(session.editor && session.record && navigationTarget.status === "none"), openMedia);
  useEffect(() => {
    const editor = session.editor;
    const record = session.record;
    if (!editor || !record || navigationTarget.status !== "none") return;
    const key = buildStarterTransferKey(record.document_id, buildDraftScope(authStatus, subject, record.world_id ?? null));
    let stored: string | null;
    try {
      stored = sessionStorage.getItem(key);
    } catch { return; }
    const draft = readStoredBuildStarter(stored);
    if (!draft || (!belongsToBuildScope(draft.storageKey, buildDraftScope(authStatus, subject, record.world_id ?? null))
        && (guestBuildActive() || !belongsToBuildScope(draft.storageKey, buildDraftScope(authStatus, subject, null))))) return;
    function clearDraftTransfer(loaded: BuildStarterDraft) {
      if (readBuildDraft(loaded.storageKey) === stored) deleteBuildDraft(loaded.storageKey);
      sessionStorage.removeItem(key);
    }
    if (!hasDraftBody(draft)) {
      clearDraftTransfer(draft);
      return;
    }
    if (buildSaveStateFor(session) === "saved" && (
      appliedStarter.current === key || session.snapshot?.committed_markdown === tiptapJsonToSemanticMarkdown(draft.content)
    )) {
      clearDraftTransfer(draft);
      return;
    }
    if (appliedStarter.current === key) return;
    // Wait for the editor's document-key hydration to settle before consuming
    // the explicit create intent. It must never target a replaced editor.
    const timer = window.setTimeout(() => {
      if (editor.isDestroyed) return;
      if (editor.isEmpty && !session.snapshot?.markdown.trim() && !session.dirty) {
        if (!editor.commands.setContent(draft.content, false)) return;
        appliedStarter.current = key;
        session.handleEditorUpdate(editor.getJSON(), editor, { programmatic: false });
        if (compactBuild() && record.require_processing_intent) editor.commands.focus("end");
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, [authStatus, subject, session.editor, session.documentKey, session.record, session.snapshot, session.dirty, session.handleEditorUpdate, navigationTarget.status]);
  useEffect(() => {
    const handle = (event: Event) => {
      const action = (event as CustomEvent<BuildStudioAction>).detail;
      if (action === "image" && !resumeImageLibrary()) void openMedia();
    };
    window.addEventListener(BUILD_STUDIO_ACTION, handle);
    return () => window.removeEventListener(BUILD_STUDIO_ACTION, handle);
  }, [openMedia]);

  const showEmptySourcePrompt = session.record?.kind === "worldbuilding_source"
    && navigationTarget.status === "none"
    && (session.editor?.isEmpty ?? !session.snapshot?.markdown.trim());
  const startWith = (heading: string) => {
    const editor = session.editor;
    if (!editor?.isEmpty) return;
    editor.chain().focus().insertContent([
      { type: "heading", attrs: { level: 2 }, content: [{ type: "text", text: heading }] },
      { type: "paragraph" },
    ]).run();
  };

  return <div className="build-surface-shell" data-testid="build-surface-shell">
    {navigationTarget.status !== "none" || graphTag ? <details className="build-source-evidence" open>
      <summary>{graphTag ? "Saved document tag" : "Saved passage"}</summary>
      <BuildSourceReader showOutline={false} title={session.record!.title}
        markdown={session.snapshot!.committed_markdown ?? ""} dirty={session.dirty}
        navigationTarget={navigationTarget} graphTag={graphTag} />
    </details> : null}
    {session.editor && <BuildSelectionTools editor={session.editor} title={session.record?.title ?? ""}
      world={session.record?.world_id ?? null} formatting={compactBuild()}/>}
    {session.editor && !compactBuild() && <details onToggle={event => setFormatAndOutlineOpen(event.currentTarget.open)}>
      <summary>Format and outline</summary>
      {formatAndOutlineOpen && <BuildEditorToolsPanel editor={session.editor} />}
    </details>}
    {!compactBuild() && showEmptySourcePrompt ? <section className="build-empty-document-prompt" data-testid="build-empty-document-prompt" aria-label="A beginning for this page">
      <div className="build-empty-document-prompt__art" aria-hidden="true">
        <svg viewBox="0 0 120 104" fill="none">
          <path d="M7 83c17-13 29-13 43 0s26 13 42 0 17-12 21-10" stroke="currentColor" strokeWidth="1.5" strokeDasharray="3 4" />
          <path d="M17 24 34 9l14 15" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M29 14v14m-7-7h14" stroke="currentColor" strokeWidth="1.25" strokeLinecap="round" />
          <rect x="42" y="20" width="53" height="68" rx="4" fill="#fffaf0" stroke="currentColor" strokeWidth="1.5" />
          <path d="M52 34h32M52 42h24M52 58c8-7 15-7 22 0s13 7 18 1" stroke="#c8ad72" strokeWidth="1.4" strokeLinecap="round" />
          <path d="m82 73 3.2 6.5 7.2 1-5.2 5 .9 7-6.1-3.4-6.3 3.4 1.2-7-5.3-5 7.1-1L82 73Z" fill="#e0b34d" stroke="currentColor" strokeWidth="1.1" strokeLinejoin="round" />
          <circle cx="103" cy="22" r="2" fill="#c58b33" />
          <circle cx="109" cy="32" r="1.25" fill="#c58b33" />
        </svg>
      </div>
      <div className="build-empty-document-prompt__copy">
        <p className="build-empty-document-prompt__eyebrow">A FRESH PAGE</p>
        <h2>Every world starts somewhere.</h2>
        <p>Pick a first thread—or skip the prompt and start typing below.</p>
        <div className="build-empty-document-prompt__starters" role="group" aria-label="Choose a first heading">
          {(["A place", "A person", "A mystery"] as const).map(heading =>
            <button key={heading} type="button" onClick={() => startWith(heading)}>{heading}</button>)}
        </div>
      </div>
    </section> : null}
    {mediaError&&<p role="alert">{mediaError}</p>}
    {mediaOpen && <aside className="build-media-studio"><DeferredMediaImageWizard initialView="library" onClose={() => setMediaOpen(false)} onChoose={async(image,_result,placement)=>{
      const origin=mediaCapture.current;
      if (!origin || !['staged','ready'].includes(image.state) || !composeBridge.pickInsertion) throw new Error('Open a retained image and an editable page first.');
      const target=await composeBridge.pickInsertion({...placement,assetId:image.asset_id});
      placement.signal.throwIfAborted();
      if (target.basis.world_id!==origin.basis.world_id || target.basis.document_id!==origin.basis.document_id || target.basis.registry_revision!==origin.basis.registry_revision || target.basis.content_sha256!==origin.basis.content_sha256) throw new Error('The page changed. Open Image Studio again on the intended page.');
      const {response}=await authenticatedApiFetch(`/api/live/media/images/${image.asset_id}/metadata`,{signal:placement.signal});
      const asset=await response.json();
      placement.signal.throwIfAborted();
      if(!response.ok || asset.asset_id!==image.asset_id || !['staged','ready'].includes(asset.state)) throw new Error('The retained image is unavailable. Reopen it before placing it.');
      composeBridge.insert(target,mediaMarkdown(image.asset_id,'Saved artwork'));
      setMediaOpen(false);setMediaError('');
    }} /></aside>}
    <MarkdownCanvas slots={editSlots} />
  </div>;
}

function BuildConversationBinding({ source, hosts, composeBridge, readWorkingTarget, localDraftKey }: { localDraftKey?: string; readWorkingTarget: ReadWorkingTarget; source: SavedWorldBuildConversationContext | null; hosts: PlanConversationPresentationHosts; composeBridge?: BuildComposeBridge }) {
  usePublishWorldBuildConversation(source, hosts, composeBridge, readWorkingTarget, localDraftKey);
  const session=useOptionalMarkdownCanvasSession();
  return <BuildTourObservations source={source} session={session}/>;
}

/** An editable local draft until the creator chooses to save it in a World. */
export function BuildEmptyLanding({ authenticated, loadStatus, saving, saveError, worldId, draftScope, unassignedKey, focusTitle = false, actionsHost }: {
  loadStatus: "idle" | "loading" | "ready" | "empty" | "error";
  saving: boolean;
  saveError?: string | null;
  worldId: string | null;
  authenticated: boolean;
  draftScope: string;
  unassignedKey?: string | null;
  focusTitle?: boolean;
  actionsHost: HTMLDivElement | null;
}) {
  const formId = useId();
  const isLoading = loadStatus === "idle" || loadStatus === "loading";
  const storageKey = buildUnsavedStarterPrefix + draftScope;
  const [draft, setDraft] = useState<BuildStarterDraft>(() => {
    try {
      const recovered = readStoredBuildStarter(readBuildDraft(storageKey));
      if (recovered?.storageKey === storageKey) return recovered;
    } catch {
      // Typing remains available if browser storage is restricted.
    }
    return { title: "", content: blankPage, storageKey };
  });
  const draftRef = useRef(draft);
  const titleInput = useRef<HTMLInputElement>(null);
  const [editor, setEditor] = useState<import("@tiptap/core").Editor | null>(null);
  const [unassigned] = useState(() => {
    if (!unassignedKey) return null;
    try {
      const old = readStoredBuildStarter(readBuildDraft(unassignedKey));
      return old?.storageKey === unassignedKey ? old : null;
    } catch { return null; }
  });
  function downloadUnassigned() {
    if (!unassigned) return;
    const text = [unassigned.title, tiptapJsonToSemanticMarkdown(unassigned.content)].join("\n\n");
    const link = document.createElement("a");
    link.download = "Unassigned Build draft.md";
    link.href = URL.createObjectURL(new Blob([text], {type: "text/markdown"}));
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }
  const [browserStorageUnavailable, setBrowserStorageUnavailable] = useState(() => isVolatileBuildDraft(storageKey));
  const [resetGeneration, setResetGeneration] = useState(0);
  const [discardError, setDiscardError] = useState(false);
  const hasBody = hasDraftBody(draft);
  const draftIssue = markdownDraftIssues(draft.content)[0];
  const populated = Boolean(hasBody || draft.title.trim());
  const canSave = !draftIssue && populated;
  const enrolled = !!worldId && !guestBuildActive() && (draft.allocation
    ? draft.allocation.enrolled === true : import.meta.env.VITE_BUILD_AUTOSAVE === "true");
  // Only a new edit can allocate a page. Opening a local draft or recovering
  // an interrupted allocation must never replay a creation request.
  const initialGeneration = useRef(draft.generation ?? 0);
  const automatic = !draftIssue && compactBuild() && enrolled && !draft.allocation && !unassigned &&
    loadStatus !== "error" && hasBody && (draft.generation ?? 0) !== initialGeneration.current;
  useEffect(() => {
    if (!automatic || saving || saveError || isLoading || browserStorageUnavailable || !editor) return;
    const submit = () => {
      if (editor.isDestroyed || draftRef.current !== draft || !navigator.onLine) return;
      if (editor.view.composing) {
        timer = window.setTimeout(submit, 250);
        return;
      }
      const form = document.getElementById(formId);
      if (form instanceof HTMLFormElement) form.requestSubmit();
    };
    let timer = window.setTimeout(submit, 950);
    const reconnect = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(submit, 950);
    };
    window.addEventListener("online", reconnect);
    return () => {
      window.removeEventListener("online", reconnect);
      window.clearTimeout(timer);
    };
  }, [automatic, saving, saveError, isLoading, browserStorageUnavailable, editor, draft, formId]);
  const changed = populated || !!draft.allocation;

  const editable = !isLoading && loadStatus !== "error" && !saving && !!editor?.isEditable;
  const readWorkingTarget = useWorkingTarget({
    editor, titleInput, title: draft.title, surface: "build", worldId, localId: draftScope, generation: draft.generation ?? 0,
    editable,
    populated, documentId: null, revision: null, dirty: changed,
  });

  function updateDraft(change: Partial<Pick<BuildStarterDraft, "title" | "content">>) {
    const next = { ...draftRef.current, ...change, generation: (draftRef.current.generation ?? 0) + 1 };
    draftRef.current = next;
    setDraft(next);
    setBrowserStorageUnavailable(!retainBuildDraft(next));
  }

  function discardDraft() {
    if (!window.confirm("Delete this browser draft and start over?")) return;
    try {
      deleteBuildDraft(storageKey);
    } catch {
      setDiscardError(true);
      return;
    }
    const fresh = { title: "", content: blankPage, storageKey, generation: (draftRef.current.generation ?? 0) + 1 };
    draftRef.current = fresh;
    setDraft(fresh);
    setDiscardError(false);
    setBrowserStorageUnavailable(false);
    setResetGeneration(previous => previous + 1);
  }

  const reader = isLoading ? <BuildOpening testId="build-surface-empty" /> : (
    <div className="build-surface-with-graph-context document-projection" data-document-surface="build">
      <main className="build-surface-shell build-empty-landing" data-testid="build-surface-empty"
        aria-label="New Build page" aria-busy={saving}>
        {loadStatus === "error" && <p role="alert">The requested page couldn’t open. You can write a new page or open a saved one.</p>}
        {draft.allocation && !saving && <p role="alert">
          {saveError ?? "First save interrupted."} Your draft is here. Choose {enrolled ? "Create page" : "Save page"} to retry with the same title.
        </p>}
        {draftIssue && <p role="status">Keep editing. {draftIssue}</p>}
        <form id={formId} className="build-starter-form" onSubmit={event => {
          event.preventDefault();
          if (!canSave || saving) return;
          let current = draftRef.current;
          if (worldId && !guestBuildActive()) {
            if (!current.allocation) {
              current = { ...current, allocation: { id: crypto.randomUUID(), title: current.title.trim() || "Untitled page", ...(enrolled ? {enrolled:true as const} : {}) } };
            }
            if (!retainBuildDraft(current)) {
              setBrowserStorageUnavailable(true);
              return;
            }
            draftRef.current = current;
            setDraft(current);
            setBrowserStorageUnavailable(false);
          }
          requestBuildStudioAction({ kind: "save-draft", draft: current, worldId });
        }}>
          <input ref={titleInput} type="text" aria-label="Page title" className="build-starter-title"
            placeholder="Give this page a title" value={draft.title} disabled={saving || !!draft.allocation} autoFocus={focusTitle}
            onChange={event => updateDraft({ title: event.target.value })} />
          <div className="build-starter-body" data-empty={!hasBody}>
            {!hasBody && <span aria-hidden="true">Start with a spark. What does the party notice first?</span>}
            <MarkdownEditorCore onEditorChange={setEditor} content={draft.content} documentKey={resetGeneration} editable={!saving || !!draft.allocation}
              className="build-surface-editor tiptap-spike-editor" dataTestId="build-starter-editor"
              ariaLabel="Page text"
              onUpdate={(content: JSONContent, _editor, meta) => {
                if (!meta.programmatic) updateDraft({ content });
              }} />
          </div>
        </form>
        {editor && worldId && <BuildSelectionTools key={resetGeneration} editor={editor} title={draft.title} world={worldId}/>}
      </main>
    </div>
  );

  return (
    <BuildReferenceCapability documentId={null} draft={authenticated && worldId ? { worldId, editor, editable } : undefined}>
    <div className="build-workspace-projection">
      {actionsHost && !isLoading && createPortal(<>
        {((!automatic && (!compactBuild() || !enrolled || changed)) || !!saveError || browserStorageUnavailable) && <SurfaceContextAction type="submit" form={formId} disabled={!canSave || isLoading || saving}>
          {saving ? "Creating page…" : enrolled ? "Create page" : "Save page"}
        </SurfaceContextAction>}
        {!hasBody && !draft.allocation && <SurfaceContextAction type="button" disabled={!editor || saving}
          onClick={() => {
            if (!editor?.isEditable || !editor.isEmpty) return;
            editor.chain().focus().setContent(millExample(), true).run();
          }}>Use mill example</SurfaceContextAction>}
        {unassigned && <SurfaceContextAction onClick={downloadUnassigned}>Download unassigned draft</SurfaceContextAction>}
        {changed && <SurfaceContextAction disabled={isLoading || saving} onClick={discardDraft}>Delete draft</SurfaceContextAction>}
        {changed && <SurfaceContextStatus tone={browserStorageUnavailable ? "warning" : "neutral"}>
          <span role="status">{browserStorageUnavailable ? "Unsaved. Browser draft recovery is unavailable." : "Draft on this device"}</span>
        </SurfaceContextStatus>}
        {discardError && <SurfaceContextStatus tone="error"><span role="alert">The browser couldn’t delete this draft. Your text is still here.</span></SurfaceContextStatus>}
      </>, actionsHost)}
      <DocumentConversationDock surface="build" contextLabel="Worldbuilding source" reader={reader}>
        {/* While opening a page, leave typing in the pending Build slot.
            The hidden starter owns neither the message nor its editor context. */}
        {hosts => isLoading ? null : <BuildConversationBinding readWorkingTarget={readWorkingTarget} localDraftKey={storageKey} source={null} hosts={hosts} />}
      </DocumentConversationDock>
    </div>
    </BuildReferenceCapability>
  );
}

/**
 * Build document workspace: shared authoring and conversation publication.
 * Document authority lives on MarkdownCanvasSession (provider is owned by BuildSurfacePage).
 * Saved evidence remains separate from the directly editable working document.
 */
export function BuildSurfaceShell({ onReviewTarget, onDocumentHeader, saveInToolbar = false }: {
  onReviewTarget?: (target: HTMLDivElement | null) => void;
  onDocumentHeader?: (target: HTMLDivElement | null) => void;
  saveInToolbar?: boolean;
}) {
  const session = useMarkdownCanvasSession();
  const { rehydrateScope, publishSurfaceContext } = useAgentInteraction();
  const slots = useBuildMarkdownCanvasSlots({ hideFooterSave: saveInToolbar, hideDraftTools: true });
  const conversationContext = useMemo(() => session.record?.world_id && session.snapshot?.committed_markdown != null
    && session.snapshot.committed_content_sha256 && isPresentableSourcePhase(session.phase) ? {
      worldId: session.record.world_id, documentId: session.record.document_id,
      revision: session.snapshot.loaded_revision, contentSha256: session.snapshot.committed_content_sha256,
      surfaceInstanceId: `build:${session.record.document_id}`, title: session.record.title, dirty: session.dirty,
    } : null, [session.record, session.snapshot, session.phase, session.dirty]);
  const composeGeneration = useRef({ draft: 0, selection: 0 });
  const composeCurrent = useRef<BuildComposeEditorState | null>(null);
  const saveOwner = useRef<MarkdownCanvasSessionValue|null>(session);
  saveOwner.current=session;
  useEffect(()=>{saveOwner.current=session;return()=>{saveOwner.current=null;};},[]);
  const composeChanged = useRef(session.handleEditorUpdate);
  composeChanged.current = session.handleEditorUpdate;
  composeCurrent.current = conversationContext && session.editor ? {
    editor: session.editor, worldId: conversationContext.worldId, documentId: conversationContext.documentId,
    revision: conversationContext.revision, contentSha256: conversationContext.contentSha256,
    visibility: session.record?.visibility_state === "player_safe" ? "player_safe" : "internal",
    pagePresentation: session.snapshot?.page_presentation,
    savedMarkdown: session.snapshot?.markdown,
    dirty: session.dirty,
    draftGeneration: composeGeneration.current.draft, selectionGeneration: composeGeneration.current.selection,
    canEdit: Boolean(session.lookupAdmission("editable").ok) && !session.activeCommand,
  } : null;
  useEffect(() => {
    const editor = session.editor;
    if (!editor) return;
    const draft = () => { composeGeneration.current.draft++; if (composeCurrent.current?.editor === editor) composeCurrent.current.draftGeneration = composeGeneration.current.draft; };
    const selection = () => { composeGeneration.current.selection++; if (composeCurrent.current?.editor === editor) composeCurrent.current.selectionGeneration = composeGeneration.current.selection; };
    editor.on("update", draft); editor.on("selectionUpdate", selection);
    const releaseSelection = retainBuildSelection(editor);
    return () => { releaseSelection(); editor.off("update", draft); editor.off("selectionUpdate", selection); };
  }, [session.editor]);
  const readWorkingTarget = useWorkingTarget({
    editor: session.editor, title: session.record?.title ?? "", surface: "build", worldId: conversationContext?.worldId ?? null,
    localId: conversationContext?.surfaceInstanceId ?? "", generation: composeGeneration.current.draft,
    editable: !!composeCurrent.current?.canEdit, populated: true,
    documentId: conversationContext?.documentId ?? null, revision: conversationContext?.revision ?? null,
    dirty: session.dirty,
  });
  const composeBridge = useMemo(() => ({
    ...createBuildComposeBridge(() => composeCurrent.current,
      editor => composeChanged.current(editor.getJSON(), editor, { programmatic: false }),
      (basis,afterEditor,afterDraft,savedProjection,proseTarget)=>saveBuildProposal(
        ()=>saveOwner.current,basis,afterEditor,afterDraft,savedProjection,proseTarget)),
    onSavedPassage(worldId: string, documentId: string) {
      const owner = saveOwner.current;
      const matches = () => {
        const live = saveOwner.current;
        return !!live && live.record?.world_id === worldId && live.record.document_id === documentId
          && live.editor === owner?.editor && !live.activeCommand && live.lookupAdmission("committed_clean").ok;
      };
      if (owner && matches()) void owner.refreshSavedPassage(worldId, matches);
    },
  }), []);
  useLayoutEffect(() => {
    const record = session.record;
    if (record?.world_id && record.document_id)
      return watchDocumentReceipts(record.world_id, record.document_id, composeBridge.onSavedPassage);
  }, [session.record?.world_id, session.record?.document_id, composeBridge]);
  const acceptedDocumentCampaignId = session.record?.campaign_id
    && (session.record.campaign_id === session.record.world_id
      || getWorldIdForCampaign(session.record.campaign_id) === session.record.world_id)
    ? session.record.campaign_id : null;
  const lastAcceptedCampaignRef = useRef<string>("build");
  const [navigationTarget, setNavigationTarget] = useState<BuildSourceNavigationTarget>(
    IDLE_SOURCE_NAVIGATION_TARGET,
  );

  const isPresentable =
    session.record != null
    && session.snapshot != null
    && isPresentableSourcePhase(session.phase);

  useEffect(() => {
    if (session.record) {
      lastAcceptedCampaignRef.current = acceptedDocumentCampaignId ?? "build";
    }
  }, [session.record, acceptedDocumentCampaignId]);

  useEffect(() => {
    const publishNeutral = (ambientSummary: string) => {
      rehydrateScope({
        campaignId: lastAcceptedCampaignRef.current || "build",
        sessionNumber: null,
        surfaceId: "build",
        documentId: null,
      });
      publishSurfaceContext({
        surfaceId: "build",
        label: BUILD_SURFACE_LABEL,
        campaignId: null,
        documentId: null,
        sessionNumber: null,
        ambientSummary,
        sourceEnvelope: null,
        updatedAt: new Date().toISOString(),
      });
    };

    if (session.phase === "unloaded" || session.phase === "loading") {
      publishNeutral("Loading worldbuilding source…");
      return;
    }

    if (session.phase === "load_error") {
      publishNeutral(BUILD_AUTHORITY_REJECTION_AMBIENT);
      return;
    }

    // No accepted record (including conflict after quarantined snapshot) must not
    // retain a prior UUID/path/hash in Agent Interaction.
    if (!session.record) {
      publishNeutral(
        session.phase === "conflict"
          ? "Document reconciliation required"
          : "Build surface idle",
      );
      return;
    }

    if (!acceptedDocumentCampaignId) {
      publishNeutral("This page has no admitted campaign context. Editing and Save remain available.");
      return;
    }
    rehydrateScope({
      campaignId: acceptedDocumentCampaignId,
      sessionNumber: null,
      surfaceId: "build",
      documentId: session.record.document_id,
    });
    const contentStatus = session.record.content_status;
    const loadedRevision = session.snapshot?.loaded_revision ?? session.record.revision;
    const contentSha = session.snapshot?.content_sha256 ?? null;
    publishSurfaceContext({
      surfaceId: "build",
      label: `${BUILD_SURFACE_LABEL} · ${session.record.title}`,
      campaignId: acceptedDocumentCampaignId,
      documentId: session.record.document_id,
      sessionNumber: null,
      ambientSummary: [
        session.record.document_class ?? "worldbuilding source",
        `rev ${loadedRevision}`,
        session.dirty ? "local dirty" : "local clean",
        contentStatus === "committed" ? "durable committed" : "durable draft",
        `phase ${session.phase}`,
      ].join(" · "),
      sourceEnvelope: {
        schema: "agent_interaction_source_envelope_v1",
        artifactRefs: [
          { kind: "workspace_document", value: session.record.document_id },
          ...(session.record.target_relpath
            ? [{ kind: "path" as const, value: session.record.target_relpath }]
            : []),
        ],
        provenanceSummary: [
          `revision=${loadedRevision}`,
          contentSha ? `content_sha256=${contentSha}` : null,
          `dirty=${session.dirty ? "true" : "false"}`,
          `content_status=${contentStatus}`,
          `phase=${session.phase}`,
        ].filter(Boolean).join("; "),
        warnings: session.error ? [session.error] : [],
      },
      updatedAt: new Date().toISOString(),
    });
  }, [
    session.dirty,
    session.error,
    session.phase,
    session.record,
    session.snapshot?.content_sha256,
    session.snapshot?.loaded_revision,
    publishSurfaceContext,
    rehydrateScope,
    acceptedDocumentCampaignId,
  ]);

  // Leaving Build (or remounting for a new documentId) must not leave prior accepted context.
  useEffect(() => {
    return () => {
      rehydrateScope({
        campaignId: lastAcceptedCampaignRef.current || "build",
        sessionNumber: null,
        surfaceId: "build",
        documentId: null,
      });
      publishSurfaceContext({
        surfaceId: "build",
        label: BUILD_SURFACE_LABEL,
        campaignId: null,
        documentId: null,
        sessionNumber: null,
        ambientSummary: "Build surface idle",
        sourceEnvelope: null,
        updatedAt: new Date().toISOString(),
      });
    };
  }, [publishSurfaceContext, rehydrateScope]);

  const sourceNavigationQuery = parseBuildSourceNavigationQuery(window.location.search);
  const savedTurn = new URLSearchParams(window.location.search).get("savedPassage");
  const savedWorld = session.record?.world_id;
  const committedDigest = session.snapshot?.committed_content_sha256;
  const acceptedDocumentId = session.record?.document_id ?? null;
  const savedContentSha256 = session.snapshot?.content_sha256 ?? null;

  useEffect(() => {
    if (savedTurn && !sourceNavigationQuery && acceptedDocumentId && savedWorld && committedDigest) {
      const controller = new AbortController();
      setNavigationTarget({status: "pending", targetKey: savedTurn});
      void resolveSavedPassage(savedWorld, savedTurn, acceptedDocumentId, committedDigest, controller.signal)
        .then(target => {
          if (!controller.signal.aborted) setNavigationTarget(target);
        })
        .catch(() => {
          if (!controller.signal.aborted) setNavigationTarget({status: "error", message: "The saved passage could not be verified."});
        });
      return () => controller.abort();
    }
    if (!sourceNavigationQuery) {
      setNavigationTarget(IDLE_SOURCE_NAVIGATION_TARGET);
      return;
    }

    const targetKey = `${sourceNavigationQuery.sourceArtifactId}:${sourceNavigationQuery.sourceSpanRefId}`;
    if (!acceptedDocumentId) {
      setNavigationTarget({ status: "pending", targetKey });
      return;
    }

    let cancelled = false;
    setNavigationTarget({ status: "pending", targetKey });

    void getBuildSourceNavigation(sourceNavigationQuery)
      .then((result) => {
        if (cancelled) return;

        const resolvedTargetKey = `${result.sourceArtifactId}:${result.sourceSpanRefId}`;
        if (result.documentId !== acceptedDocumentId) {
          setNavigationTarget({
            status: "document_mismatch",
            message:
              result.message
              || "This source passage belongs to a different Build document than the one currently open.",
            targetKey: resolvedTargetKey,
          });
          return;
        }

        const digestMatchesSaved =
          savedContentSha256 != null
          && result.currentContentSha256 === result.artifactContentSha256
          && savedContentSha256 === result.currentContentSha256;

        if (result.status === "stale" || !result.canHighlight || !digestMatchesSaved) {
          setNavigationTarget({
            status: "stale",
            message:
              result.message
              || "Source has changed since this evidence was admitted. The cited line range cannot be highlighted exactly.",
            targetKey: resolvedTargetKey,
          });
          return;
        }

        setNavigationTarget({
          status: "exact",
          startLine: result.startLine,
          endLine: result.endLine,
          targetKey: resolvedTargetKey,
        });
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setNavigationTarget({
          status: "error",
          message: error instanceof Error ? error.message : "Source navigation could not be resolved.",
          targetKey,
        });
      });

    return () => {
      cancelled = true;
    };
  }, [
    savedWorld, savedTurn, committedDigest,
    acceptedDocumentId,
    savedContentSha256,
    sourceNavigationQuery?.sourceArtifactId,
    sourceNavigationQuery?.sourceSpanRefId,
  ]);

  // Document-backed graph context must wait for an accepted record. While the
  // document is loading, conflicted, or rejected, session.record is null — mounting
  // then would skip scope admission and race a later rejection.
  const graphPointer = parseBuildGraphPointerFromLocation();
  const tagSearch = window.location.hash ? new URLSearchParams(window.location.search) : null;
  const graphTag = tagSearch?.get("documentId") === session.record?.document_id
    && tagSearch?.get("world") === session.record?.world_id ? graphTagFromFragment(window.location.hash) : undefined;

  const editSlots: MarkdownCanvasSlots = {
    ...slots,
    // Outer shell owns build-surface-shell when presentable; avoid nested duplicate.
    dataTestId: "build-surface-editor-shell",
    className: "build-surface-editor-shell",
  };

  const projection = (
    <BuildWorkPlanHost session={session} bridge={composeBridge}><div className="build-surface-with-graph-context document-projection" data-document-surface="build">
      {graphPointer && acceptedDocumentCampaignId ? (
        <BuildGraphObjectContext
          documentCampaignId={acceptedDocumentCampaignId}
          requireDocumentScope
        />
      ) : null}
      {isPresentable && onDocumentHeader && <div ref={onDocumentHeader} />}
      {!isPresentable ? (
        <MarkdownCanvas slots={slots} />
      ) : (
        <BuildPresentableSourceView
          key={session.record!.document_id}
          session={session}
          editSlots={editSlots}
          navigationTarget={navigationTarget}
          graphTag={graphTag}
          composeBridge={composeBridge}
        />
      )}
      <div className="build-run-review-host" ref={onReviewTarget} />
    </div></BuildWorkPlanHost>
  );
  return <div className="build-workspace-projection">
    <DocumentConversationDock surface="build" contextLabel={session.record?.title ?? "Worldbuilding source"} reader={projection}>
      {hosts => <BuildConversationBinding readWorkingTarget={readWorkingTarget} source={conversationContext} hosts={hosts} composeBridge={composeBridge} />}
    </DocumentConversationDock>
  </div>;
}
