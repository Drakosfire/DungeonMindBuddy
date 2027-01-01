import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import { DirectionEditor } from "./DirectionEditor";
import { WorkspaceToolbox } from "../chrome/WorkspacePrimaryNavigation";
import { LOOSE_ENDS_TOOLBOX_ITEM, useLooseEndsToolbox } from "../adventure/looseEnds/useLooseEndsToolbox";
import { compactBuild } from "./buildAuthoring";
import { guestBuildActive } from "../guestWorld/guestBuildSession";
import { createPortal } from "react-dom";
import {useTourNavigationOwner,useTourNavigationGuard} from '../guidedTour/Navigation';
import { useOptionalAgentInteraction } from "../agentInteraction/AgentInteractionProvider";
import { RULES_LOOKUP_TOOL } from "../rulesLookup/rulesLookupProjection";
import { STATBLOCK_WORKBENCH_TOOL } from "../statblocks/statblockWorkbenchProjection";
import { BUILD_FIND_EXISTING_TOOL_ID } from "./reference/buildReferenceIds";
import { SurfaceNavbarIconButton } from "../surfaceInteraction/contextHost/SurfaceNavbarIconButton";
import { useWorkspaceInventoryVersion } from "../workspaceLifecycle/workspaceInventoryChange";
import { WorkspaceTrashControl } from "../workspaceLifecycle/WorkspaceTrashControl";
import { useSelectedWorld } from "../selectedWorld/SelectedWorldContext";
import { BuildDraftRecovery } from "./buildMarkdownCanvasAdapter";
import { requestBuildStudioAction } from "./buildStudioActions";
import { useEffect, useMemo, useRef, useState, type Ref } from "react";

import { buildBuildSurfaceIdentity } from "../agentInteraction/projectionSurfacePublication";
import { formatReviewCampaignLabel } from "../graphLens/sessionCampaignContext";
import {
  DOCUMENT_METADATA_UPDATE_COMMAND_ID,
  DOCUMENT_SAVE_COMMAND_ID,
} from "../markdownCanvas/markdownCanvasTypes";
import { useOptionalMarkdownCanvasSession } from "../markdownCanvas/MarkdownCanvasSession";
import { DurableSaveStatus } from "../components/DurableSaveStatus";
import { buildSurfaceInteractionIdentity } from "../surfaceInteraction/surfaceIdentity";
import {
  SurfaceContextPopover,
  SurfaceContextBadge,
  SurfaceContextModule,
  SurfaceContextStatus,
  useSurfaceContextContribution,
} from "../surfaceInteraction/contextHost";
import { BuildCopyForPlan } from "./BuildCopyForPlan";
import { BuildConnectedPageControl } from "./BuildConnectedPageControl";
import { BuildDocumentCreateControl } from "./BuildDocumentCreateControl";
import { BuildDocumentRenameControl } from "./BuildDocumentRenameControl";
import { BuildDocumentSelector } from "./BuildDocumentSelector";
import { buildSavedAt, buildSaveStateFor } from "./useBuildAutosave";
import type { BuildWorkspaceDocumentController } from "./useBuildWorkspaceDocumentController";

export type BuildSurfaceContextProps = Pick<
  BuildWorkspaceDocumentController,
  | "activeRecord"
  | "activeDocumentId"
  | "documents"
  | "listStatus"
  | "switching"
  | "switchError"
  | "creating"
  | "createError"
  | "activationError"
  | "importError"
  | "pendingImportDocumentId"
  | "selectDocument"
  | "createDocument"
  | "importSourceDocument"
  | "retryImportSource"
  | "retryCreatedDocument"
  | "loadDocuments"
  | "refreshDocuments"
  | "hasMoreDocuments"
  | "loadMoreDocuments"
  | "loadDestinationOptions"
  | "destinationOptions"
  | "suggestedDestinationValue"
  | "suggestedCreateCampaignId"
> & { pageDetailsRef?: Ref<HTMLDivElement>; extractionTargetRef?: Ref<HTMLDivElement>; documentHeaderHost?: HTMLDivElement | null; draftActionsRef?: Ref<HTMLDivElement> };

export function BuildSurfaceContext({
  activeRecord,
  activeDocumentId,
  documents,
  listStatus,
  switching,
  switchError,
  creating,
  createError,
  activationError,
  importError,
  pendingImportDocumentId,
  selectDocument,
  createDocument,
  importSourceDocument,
  retryImportSource,
  retryCreatedDocument,
  loadDocuments,
  refreshDocuments,
  hasMoreDocuments,
  loadMoreDocuments,
  loadDestinationOptions,
  destinationOptions,
  suggestedDestinationValue,
  suggestedCreateCampaignId,
  extractionTargetRef,
  pageDetailsRef,
  documentHeaderHost,
  draftActionsRef,
}: BuildSurfaceContextProps) {
  const session = useOptionalMarkdownCanvasSession();
  const [relationshipsHost,setRelationshipsHost]=useState<HTMLDivElement|null>(null);
  const agentInteraction = useOptionalAgentInteraction();
  const openReferenceTool = agentInteraction?.openTool;
  const publication = agentInteraction?.surfaceInteractionPublication;
  const tools = publication?.surfaceId === "build" ? publication.tools : [];
  const rulesAvailable = tools.some(tool => tool.id === RULES_LOOKUP_TOOL.id && tool.availability.status === "enabled");
  const statblocksAvailable = tools.some(tool => tool.id === STATBLOCK_WORKBENCH_TOOL.id && tool.availability.status === "enabled");
  const linkAvailable = agentInteraction?.surfaceInteractionPublication?.tools.some(tool => tool.id === BUILD_FIND_EXISTING_TOOL_ID && tool.availability.status === "enabled") ?? false;
  const selectedWorld = useSelectedWorld();
  const guest = guestBuildActive();
  const documentWorldId = selectedWorld.kind === "managed" ? selectedWorld.worldId : null;
  const trashWorldId = selectedWorld.kind === "managed" ? selectedWorld.worldId : null;
  const tourSelection=useRef<symbol|null>(null);
  useTourNavigationGuard(trashWorldId?{worldId:trashWorldId,reason:(_impact,reservation)=>creating?'Finish creating or importing the current source first.':switching&&reservation!==tourSelection.current?'Wait for source selection to finish.':null}:null);
  useTourNavigationOwner(trashWorldId?{worldId:trashWorldId,surface:'build',objectId:activeDocumentId,targets:session?.snapshot&&activeRecord?.world_id?(['source','page'] as const).map(kind=>({kind,worldId:activeRecord.world_id!,objectId:activeRecord.document_id,revision:session.snapshot!.loaded_revision,digest:session.snapshot!.content_sha256})):[],inspections:[],select:async(pin,request)=>{
    if(!request.isCurrent())return;tourSelection.current=request.reservation;
    try{const opened=await selectDocument(pin.objectId,request.isCurrent,{worldId:pin.worldId,revision:pin.revision,digest:pin.digest});if(!opened&&request.isCurrent())throw new Error('The bound source could not be opened. Your current page is retained.');}
    finally{if(tourSelection.current===request.reservation)tourSelection.current=null;}
  }}:null);
  const trashInventoryVersion = useWorkspaceInventoryVersion(trashWorldId);
  const consumedTrashInventory = useRef<{worldId:string|null; version:number} | null>(null);
  useEffect(() => {
    if (trashInventoryVersion === 0 || (consumedTrashInventory.current?.worldId === trashWorldId
      && consumedTrashInventory.current.version === trashInventoryVersion)) return;
    // Mark consumed before refresh: the controller may return a new callback after its list update.
    consumedTrashInventory.current = {worldId:trashWorldId, version:trashInventoryVersion};
    refreshDocuments();
  }, [trashWorldId, trashInventoryVersion, refreshDocuments]);

  const surfaceIdentity = useMemo(() => {
    if (activeDocumentId) {
      return buildBuildSurfaceIdentity({ documentId: activeDocumentId });
    }
    return buildSurfaceInteractionIdentity({
      surfaceId: "build",
      instanceParts: ["build", "empty"],
    });
  }, [activeDocumentId]);

  // Live Canvas record wins for title/status when admitted; controller is preflight only.
  const liveRecord = session?.record ?? activeRecord;
  const displayTitle = liveRecord?.title ?? activeRecord?.title ?? null;
  const authoringStatusLabel = session?.statusLabel ?? null;
  const campaignId = liveRecord?.campaign_id ?? activeRecord?.campaign_id ?? null;
  const documentClass = liveRecord?.document_class ?? activeRecord?.document_class ?? null;
  const campaignBadge = campaignId
    ? selectedWorld.kind === "managed" && campaignId === selectedWorld.worldId
      ? selectedWorld.name : formatReviewCampaignLabel(campaignId).replace(/^Longmont /, "")
    : null;

  const metadataBusy =
    session?.activeCommand?.id === DOCUMENT_METADATA_UPDATE_COMMAND_ID;
  const saveBusy = session?.activeCommand?.id === DOCUMENT_SAVE_COMMAND_ID;
  const documentMutationBusy = metadataBusy || saveBusy || switching || creating;
  const needsRecovery = session?.phase === "conflict" || session?.exportedMarkdownAuthoritative === true;
  const savedPage = session?.snapshot;
  const renameAdmitted = Boolean(session?.lookupAdmission("editable").ok);

  const toolbox = useRef<HTMLButtonElement>(null);
  const compact = compactBuild() && Boolean(extractionTargetRef || draftActionsRef);
  const [toolsOpen, setToolsOpen] = useState(false);
  const [directionWorld, setDirectionWorld] = useState<string | null>(null);
  const creator = useHostedAuthStatus();
  const [startWizard, setStartWizard] = useState(false);
  useEffect(() => {
    setDirectionWorld(null);
    setStartWizard(false);
    const url = new URL(window.location.href);
    if (!guest && documentWorldId && url.searchParams.get("world") === documentWorldId
        && url.hash === "#creative-direction") {
      setStartWizard(true);
      setDirectionWorld(documentWorldId);
    }
  }, [documentWorldId, guest, creator.subject]);
  const { openLedger, ledger } = useLooseEndsToolbox();
  useEffect(() => setToolsOpen(false), [documentWorldId, activeDocumentId]);
  const content = useMemo(
    () => {
      function closeToolbox() {
        // The projection host restores the launcher after its menu unmounts.
        toolbox.current?.focus({preventScroll: true});
        setToolsOpen(false);
      }
      const rename = session?.settings && !guest ? (
        <input aria-label="Page title" className="build-starter-title" value={session.settings.fields.title}
          onChange={event => session.settings?.change({title:event.target.value})} />
      ) : session && !guest ? (
        <BuildDocumentRenameControl
          currentTitle={displayTitle ?? ""}
          renaming={metadataBusy}
          disabled={!renameAdmitted || (documentMutationBusy && !metadataBusy)}
          onRename={async (title) => {
            const result = await session.updateDocumentMetadata({ title });
            if (result.ok) refreshDocuments();
            return result;
          }}
        />
      ) : null;

      return (
      <SurfaceContextModule label="" className={compact ? "build-surface-context build-compact" : "build-surface-context"}>
        {documentHeaderHost && displayTitle && createPortal(
          <header className="build-document-header" aria-label="Document title">
            {!session?.settings && <h1>{displayTitle}</h1>}
            {rename}
          </header>,
          documentHeaderHost,
        )}
        <div className="build-surface-context__row">
          <BuildDocumentCreateControl
            openDocumentControl={<BuildDocumentSelector
              worldId={documentWorldId}
              documents={documents}
              listStatus={listStatus}
              activeDocumentId={activeDocumentId}
              activeRecord={liveRecord}
              preferredCampaignId={campaignId ?? suggestedCreateCampaignId}
              switching={documentMutationBusy}
              onOpenPages={loadDocuments}
              loadMorePages={hasMoreDocuments ? loadMoreDocuments : undefined}
              activePageTrashBlocked={!session || session.dirty || buildSaveStateFor(session) !== "saved"}
              onPageTrashed={id => {
                if (id === activeDocumentId && documentWorldId) {
                  window.location.assign(`/build?world=${encodeURIComponent(documentWorldId)}`);
                } else void refreshDocuments();
              }}
              onSelect={selectDocument}
            />}
            loadDestinationOptions={loadDestinationOptions}
            destinationOptions={destinationOptions}
            suggestedDestinationValue={suggestedDestinationValue}
            creating={creating}
            createError={createError}
            activationError={activationError}
            importError={importError}
            pendingImportDocumentId={pendingImportDocumentId}
            onSubmit={createDocument}
            onImportSubmit={importSourceDocument}
            onRetryOpen={activationError ? retryCreatedDocument : undefined}
            onRetryImport={importError ? retryImportSource : undefined}
            disabled={documentMutationBusy}
          />
          {compact && activeDocumentId && liveRecord && <div className="build-title-slot">
            {session?.settings && !guest ? rename : <strong title={displayTitle ?? ""}>{displayTitle}</strong>}
          </div>}
          {draftActionsRef && <div ref={draftActionsRef} style={{ display: "contents" }} />}
          {activeDocumentId && liveRecord ? (
            <>
              <span data-testid="build-canvas-title" hidden>
                {displayTitle}
              </span>
              {authoringStatusLabel ? (
                <>
                  <SurfaceContextStatus
                    data-testid="build-document-status"
                    className="build-surface-context__save-status"
                    tone={/unsaved|error|fail/i.test(authoringStatusLabel) ? "warning" : "neutral"}
                  >
                    {session?.settings?.offline && session.dirty && !session.error && !session.settings.storageError && session.phase === "ready_dirty"
                      ? <span role="status">{session.statusLabel === "Saving local copy…" ? session.statusLabel : "Saved locally · Offline"}</span>
                      : session ? <DurableSaveStatus state={buildSaveStateFor(session)} savedAt={buildSavedAt(session)} /> : authoringStatusLabel}
                  </SurfaceContextStatus>
                  <span data-testid="build-authoring-status" hidden>
                    {authoringStatusLabel}
                  </span>
                </>
              ) : null}
              {session && (!session.record?.require_processing_intent || session.manualSaveRequired || session.error) ? <SurfaceNavbarIconButton icon="save" label={saveBusy ? "Saving…" : "Save"} className="build-navbar-save" data-testid="build-navbar-save" data-guided-control="save"
                disabled={session.saveDisabled || documentMutationBusy}
                title={documentMutationBusy ? "Wait for the current document action to finish." : (session.phase === "conflict" ? "Resolve the browser draft conflict before saving." : session.saveDisabledReason) ?? undefined}
                aria-describedby={needsRecovery && session.saveDisabled && session.dirty ? "build-save-reason" : undefined}
                onClick={() => void session.saveMarkdown()} /> : null}
              {needsRecovery && session ? <details className="surface-navbar-recovery">
                <summary>Draft recovery</summary><div className="surface-navbar-recovery__panel">
                  {session.saveDisabled && session.dirty && session.saveDisabledReason ? <p id="build-save-reason" role="status">{session.phase === "conflict" ? "The browser draft and saved document differ. Review conflicting copies to compare them and choose a working copy. Both complete copies are protected before anything is replaced." : session.saveDisabledReason}</p> : null}
                  <BuildDraftRecovery session={session} />
                </div>
              </details> : null}
            </>
          ) : null}
          {compact && activeDocumentId && extractionTargetRef &&
            <div className="build-extraction-slot" ref={extractionTargetRef} data-testid="build-extraction-slot" />}
          {(session || campaignBadge || documentClass) && <details className="build-source-actions" onKeyDown={event => {
            if (event.key === "Escape") {
              event.currentTarget.open = false;
              event.currentTarget.querySelector("summary")?.focus();
            }
          }} onBlur={event => {
            if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false;
          }}>
            <summary aria-label="Page details" title="Page details">{compact ? "•••" : "Page details"}</summary>
            <div className="build-source-actions__menu">
              <div ref={setRelationshipsHost}/>
              {campaignBadge ? <SurfaceContextBadge>{campaignBadge}</SurfaceContextBadge> : null}
              {documentClass ? <SurfaceContextBadge>{documentClass}</SurfaceContextBadge> : null}
              {!needsRecovery && session && (session.dirty || session.draftRecoveryAvailable || session.conflictRecovery?.protectedCopies) ?
                <details className="build-source-recovery"><summary>Draft and recovery copies</summary><BuildDraftRecovery session={session} /></details> : null}
              {!documentHeaderHost && (compact && session?.settings ? <div className="build-mobile-title">{rename}</div> : rename)}
              {compact && <div ref={pageDetailsRef} />}
          {compact && session && !guest && trashWorldId ? <WorkspaceTrashControl showTrash={false} worldId={trashWorldId}
            current={liveRecord && activeDocumentId ? {kind:"document", id:activeDocumentId, title:displayTitle ?? "Build document", surface:"build", revision:liveRecord.revision} : null}
            blocked={documentMutationBusy || !session || session.dirty || buildSaveStateFor(session) !== "saved"}
            onTrashed={() => window.location.assign(`/build?world=${encodeURIComponent(trashWorldId)}`)} /> : null}

            </div>
          </details>}
          {!compact && !guest && documentWorldId && savedPage?.record?.world_id === documentWorldId
            && savedPage.record.document_id === activeDocumentId && savedPage.record.kind === "worldbuilding_source"
            && savedPage.committed_markdown?.trim() ? <BuildCopyForPlan
              key={`${documentWorldId}:${activeDocumentId}:${savedPage.loaded_revision}`}
              worldId={documentWorldId}
              markdown={savedPage.committed_markdown}
              disabled={documentMutationBusy || !session || session.dirty || buildSaveStateFor(session) !== "saved"}
            /> : null}
          {(rulesAvailable || statblocksAvailable || activeDocumentId || openLedger || (!guest && documentWorldId)) &&
            <WorkspaceToolbox><SurfaceContextPopover open={toolsOpen} onOpenChange={setToolsOpen}
              align="end" className="build-command-menu" title="Toolbox"
              trigger={<SurfaceNavbarIconButton ref={toolbox} icon="toolbox" label="Toolbox" aria-haspopup="dialog"
                aria-expanded={toolsOpen} onClick={() => setToolsOpen(!toolsOpen)} />}>
              {!guest && documentWorldId && <SurfaceNavbarIconButton icon="outline" label="Creative Direction" showLabel
                aria-haspopup="dialog" onClick={() => { closeToolbox(); setStartWizard(false); setDirectionWorld(documentWorldId); }} />}
              {rulesAvailable && <SurfaceNavbarIconButton icon="lookup" label={RULES_LOOKUP_TOOL.label} showLabel
                onClick={() => { closeToolbox(); openReferenceTool?.(RULES_LOOKUP_TOOL.id); }} />}
              {statblocksAvailable && <SurfaceNavbarIconButton icon="statblock" label={STATBLOCK_WORKBENCH_TOOL.label} showLabel
                onClick={() => { closeToolbox(); openReferenceTool?.(STATBLOCK_WORKBENCH_TOOL.id); }} />}
              {openLedger && <SurfaceNavbarIconButton icon="outline" label={LOOSE_ENDS_TOOLBOX_ITEM.label}
                showLabel aria-haspopup="dialog" onClick={() => { closeToolbox(); openLedger(); }} />}
              {activeDocumentId ? <>
                <SurfaceNavbarIconButton icon="link" label="Link existing node" visibleLabel="Link node" showLabel title={guest ? "Node linking in Build is not yet available to guests" : "Link an existing graph node"} disabled={guest || !linkAvailable || !renameAdmitted || documentMutationBusy}
                  onClick={() => { closeToolbox(); if (linkAvailable) openReferenceTool?.(BUILD_FIND_EXISTING_TOOL_ID); }} />
                <SurfaceNavbarIconButton icon="image" label="Image Library" showLabel title={guest && import.meta.env.VITE_HOSTED_GUEST_MEDIA !== "1" ? "Image creation is not yet available to guests" : "Create or place an image"} disabled={guest && import.meta.env.VITE_HOSTED_GUEST_MEDIA !== "1" || !renameAdmitted || documentMutationBusy}
                  onClick={() => { closeToolbox(); requestBuildStudioAction("image"); }} />
              </> : null}
            </SurfaceContextPopover></WorkspaceToolbox>}
          {(!compact || !session) && !guest && trashWorldId ? <WorkspaceTrashControl showTrash={false} worldId={trashWorldId}
            current={liveRecord && activeDocumentId ? {kind:"document", id:activeDocumentId, title:displayTitle ?? "Build document", surface:"build", revision:liveRecord.revision} : null}
            blocked={documentMutationBusy || !session || session.dirty || buildSaveStateFor(session) !== "saved"}
            onTrashed={() => window.location.assign(`/build?world=${encodeURIComponent(trashWorldId)}`)} /> : null}
          {!compact && activeDocumentId && extractionTargetRef ? (
            <div className="build-extraction-slot" ref={extractionTargetRef} data-testid="build-extraction-slot" />
          ) : null}
        </div>
        {listStatus === "error" ? (
          <SurfaceContextStatus tone="error">
            Document list unavailable.{" "}
            <button type="button" className="build-surface-context__retry" onClick={refreshDocuments}>
              Retry
            </button>
          </SurfaceContextStatus>
        ) : null}
        {switching ? <SurfaceContextStatus>Switching…</SurfaceContextStatus> : null}
        {switchError ? (
          <SurfaceContextStatus tone="error">{switchError}</SurfaceContextStatus>
        ) : null}
      </SurfaceContextModule>
      );
    },
    [
      compact,
      toolsOpen,
      openLedger,
      openReferenceTool,
      linkAvailable,
      rulesAvailable,
      statblocksAvailable,
      guest,
      activationError,
      activeDocumentId,
      authoringStatusLabel,
      campaignBadge,
      campaignId,
      documentWorldId,
      createDocument,
      createError,
      creating,
      destinationOptions,
      loadDestinationOptions,
      displayTitle,
      pageDetailsRef,
      documentHeaderHost,
      draftActionsRef,
      extractionTargetRef,
      documentClass,
      documentMutationBusy,
      documents,
      importError,
      importSourceDocument,
      listStatus,
      hasMoreDocuments,
      loadMoreDocuments,
      loadDocuments,
      liveRecord,
      metadataBusy,
      needsRecovery,
      pendingImportDocumentId,
      refreshDocuments,
      renameAdmitted,
      retryCreatedDocument,
      retryImportSource,
      selectDocument,
      saveBusy,
      savedPage,
      session,
      suggestedCreateCampaignId,
      suggestedDestinationValue,
      switchError,
      switching,
      trashWorldId,
    ],
  );

  useSurfaceContextContribution({
    id: "build-document",
    order: 10,
    surfaceIdentity,
    content,
  });

  return <>
    {!guest && <BuildConnectedPageControl selectDocument={selectDocument} refreshDocuments={refreshDocuments} relationshipsHost={relationshipsHost} />}
    {ledger}
    {!guest && directionWorld && directionWorld === documentWorldId && <DirectionEditor
      key={JSON.stringify([directionWorld, creator.status, creator.subject])} world={directionWorld} start={startWizard}
      sample={savedPage?.record?.world_id === directionWorld && savedPage.record.document_id === activeDocumentId
        && savedPage.record.kind === "worldbuilding_source" && savedPage.committed_markdown && savedPage.loaded_revision
          ? {document_id: savedPage.record.document_id, revision: savedPage.loaded_revision,
            title: displayTitle ?? "open page", markdown: savedPage.committed_markdown} : undefined}
      close={() => {
        if (window.location.hash === "#creative-direction") window.history.replaceState(window.history.state,
          "", window.location.pathname + window.location.search);
        setDirectionWorld(null);
      }} />}
  </>;
}
