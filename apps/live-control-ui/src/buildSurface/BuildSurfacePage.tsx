import {RecapPassage} from "./RecapPassage";
import { createPortal } from "react-dom";
import { useWorkspacePrimaryNavigation } from "../chrome/WorkspacePrimaryNavigation";
import { WorkspaceDocumentButton } from "../chrome/DocumentButton";
import { compactBuild } from "./buildAuthoring";
import { guestBuildActive } from "../guestWorld/guestBuildSession";
import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import { BuildNativeDocument } from "./BuildNativeDocument";
import { pdfShortcuts } from "../api/retainedPdfRegions";
import { BuildGraphObjectContext, parseBuildGraphPointerFromLocation } from "./BuildGraphObjectContext";
import { SavedStatblockFullView } from "../statblocks/StatblockPage";
import { readSavedStatblockTarget } from "../statblocks/savedStatblockLocation";
import { useEffect, useMemo, useState, type DragEvent } from "react";

import { AppChrome } from "../chrome/AppChrome";
import { useSelectedWorld } from "../selectedWorld/SelectedWorldContext";
import { homeDestination, rememberHomeContinuation } from "../home/homeContinuation";
import { MarkdownCanvasSessionProvider } from "../markdownCanvas/MarkdownCanvasSession";
import { BUILD_MARKDOWN_CANVAS } from "./buildMarkdownCanvasAdapter";
import { BUILD_SAVE_CONFLICTS_WITH } from "./buildDocumentCommands";
import { BuildPdfPreview, BuildPdfStatblockReview } from "./deferredPdf";
import { BuildIngestToolbar } from "./BuildIngestToolbar";
import { BuildProcessingReceipt } from "./BuildProcessingReceipt";
import { BuildSurfaceContext } from "./BuildSurfaceContext";
import { BuildEmptyLanding, BuildSurfaceShell } from "./BuildSurfaceShell";
import { BuildReferenceCapability } from "./reference/BuildReferenceCapability";
import { useBuildWorkspaceDocumentController } from "./useBuildWorkspaceDocumentController";
import { buildDraftKey, buildDraftScope, buildPageStorage, buildUnsavedStarterPrefix } from "./buildStudioActions";
import { BUILD_LOCAL_DRAFT_PARAM } from "./buildDocumentNavigation";
import "./buildSurface.css";

export function BuildSurfacePage() {
  const auth = useHostedAuthStatus();
  const hosted = auth.status === "authenticated" || guestBuildActive();
  const selectedWorld = useSelectedWorld();
  const worldId = selectedWorld.kind === "managed" ? selectedWorld.worldId : null;
  const [droppedPdf, setDroppedPdf] = useState<{ file: File; worldId: string; version: number }>();
  const controller = useBuildWorkspaceDocumentController();
  const documentHost = useWorkspacePrimaryNavigation()?.documentHost;
  const standalonePicker = documentHost && worldId && createPortal(
    <WorkspaceDocumentButton key={JSON.stringify([auth.subject, worldId, window.location.search])}
      worldId={worldId} disabled={controller.switching || controller.creating} />, documentHost);
  const pageScope = buildDraftScope(auth.status, auth.subject, controller.activeRecord?.world_id ?? null);
  const pageStorage = useMemo(() => hosted ? buildPageStorage(pageScope) : undefined, [hosted, pageScope]);
  const [extractionTarget, setExtractionTarget] = useState<HTMLDivElement | null>(null);
  const [pageDetails, setPageDetails] = useState<HTMLDivElement | null>(null);
  const [documentHeader, setDocumentHeader] = useState<HTMLDivElement | null>(null);
  const [draftActionsHost, setDraftActionsHost] = useState<HTMLDivElement | null>(null);
  const [reviewTarget, setReviewTarget] = useState<HTMLDivElement | null>(null);

  useEffect(() => {
    if (auth.status !== "authenticated" || !auth.subject || selectedWorld.kind !== "managed"
      || controller.activeRecord?.world_id !== selectedWorld.worldId) return;
    const { pathname, search } = window.location;
    if (new URLSearchParams(search).get("documentId") !== controller.activeRecord.document_id) return;
    // The controller has already verified this snapshot and committed its URL.
    // Update Continue without re-admitting the same page through the router.
    const href = homeDestination(pathname + search, selectedWorld.worldId);
    if (href) rememberHomeContinuation(auth.subject, selectedWorld.name, href);
  }, [auth.status, auth.subject, controller.activeRecord, selectedWorld]);

  const [entrySearch, setEntrySearch] = useState(() => window.location.search);
  useEffect(() => {
    const syncHistory = () => {
      setDroppedPdf(undefined);
      setEntrySearch(window.location.search);
    };
    window.addEventListener("popstate", syncHistory);
    return () => window.removeEventListener("popstate", syncHistory);
  }, []);
  const params = new URLSearchParams(entrySearch);
  const localDraftId = params.get(BUILD_LOCAL_DRAFT_PARAM);
  const draftKey = buildDraftKey(auth.status, auth.subject, worldId, localDraftId);
  const unassignedKey = worldId && localDraftId && !guestBuildActive()
    ? buildUnsavedStarterPrefix + buildDraftKey(auth.status, auth.subject, null, localDraftId) : null;
  const nativeDocumentId = params.get("world") === worldId ? params.get("nativeDocument") : null;
  const pdfId = params.get("world") === worldId ? params.get("pdf") : null;
  const localPdf = useMemo(() => !hosted && worldId && pdfId
    ? pdfShortcuts(worldId, pdfId).get(pdfId)
    : undefined, [hosted, worldId, pdfId]);
  const graphPointer = useMemo(() => parseBuildGraphPointerFromLocation(entrySearch), [entrySearch]);
  const nativeObject = graphPointer?.nativePin;
  const statblock = readSavedStatblockTarget("/build" + entrySearch);
  const reviewWorldId = params.get("world");
  const [primaryActions, setPrimaryActions] = useState<HTMLDivElement | null>(null);
  const [reviewToolbar, setReviewToolbar] = useState<HTMLDivElement | null>(null);
  const pdfReviewId = (!hosted || reviewWorldId === worldId)
    && new URLSearchParams(window.location.search).get("world") === reviewWorldId
    ? params.get("pdfReview")
    : null;

  function handlePdfDrop(event: DragEvent<HTMLDivElement>): boolean {
    if (pdfReviewId || statblock || event.defaultPrevented) return false;
    const files = Array.from(event.dataTransfer.files);
    const file = files.length === 1 ? files[0] : undefined;
    if (!file || !(file.type === "application/pdf" || (!file.type && /\.pdf$/i.test(file.name)))) return false;
    event.preventDefault();
    if (worldId) {
      setDroppedPdf(previous => ({ file, worldId, version: (previous?.version ?? 0) + 1 }));
    } else {
      window.dispatchEvent(new CustomEvent("dmb:build-pdf-drop", { detail: file }));
    }
    return true;
  }

  return (
    <AppChrome primaryActionsRef={setPrimaryActions} contextToolbarRef={pdfReviewId ? setReviewToolbar : undefined} activeRoute="build" workspaceLayout="bounded">
      <div style={{display: "contents"}} onDragOver={event => {
        if (!pdfReviewId && !statblock && event.dataTransfer.types.includes("Files")) event.preventDefault();
      }} onDropCapture={event => {
        if (event.target instanceof Element && event.target.closest(".build-starter-body") && handlePdfDrop(event)) {
          event.stopPropagation();
        }
      }} onDrop={handlePdfDrop}>
      {worldId && params.has("cited") ? <RecapPassage key={entrySearch} world={worldId} search={entrySearch} /> : pdfReviewId && reviewWorldId ? (
        <>{standalonePicker}<BuildPdfStatblockReview key={`${reviewWorldId}:${pdfReviewId}`} worldId={reviewWorldId} reviewId={pdfReviewId} toolbarHost={reviewToolbar} /></>
      ) : statblock && statblock.worldId === worldId ? (
        <>
          <BuildSurfaceContext {...controller} />
          <SavedStatblockFullView target={statblock} toolbarHost={hosted ? null : primaryActions} />
        </>
      ) : graphPointer && nativeObject && nativeObject.managed_world_id === worldId ? (
        <>{standalonePicker}<BuildGraphObjectContext key={entrySearch} pointer={graphPointer} /></>
      ) : nativeDocumentId && worldId ? (
        <>
          <BuildSurfaceContext {...controller} />
          <BuildNativeDocument key={`${worldId}:${nativeDocumentId}`} worldId={worldId} revisionId={nativeDocumentId} />
        </>
      ) : params.has("pdf") && worldId ? (
        <>
          <BuildSurfaceContext {...controller} />
          <section className="build-pdf-workspace" aria-label="PDF workspace">
            {pdfId ? <BuildPdfPreview key={entrySearch} worldId={worldId} initialRetained={localPdf ?? pdfId} persistShortcuts={!hosted} />
              : <p role="status">This retained PDF could not be found.</p>}
          </section>
        </>
      ) : droppedPdf && droppedPdf.worldId === worldId ? (
        <section className="build-pdf-workspace" aria-label="PDF workspace">
          {standalonePicker}
          <BuildPdfPreview key={droppedPdf.version} worldId={droppedPdf.worldId} initialFile={droppedPdf.file} persistShortcuts={!hosted}
            toolbarControls={<button type="button" onClick={() => setDroppedPdf(undefined)}>Close PDF</button>} />
        </section>
      ) : controller.activeDocumentId ? (
        <MarkdownCanvasSessionProvider
          key={JSON.stringify([pageScope, controller.activeDocumentId])}
          storage={pageStorage}
          documentId={controller.activeDocumentId}
          initialSnapshot={controller.initialEditorSnapshot ?? undefined}
          surface={BUILD_MARKDOWN_CANVAS.surface}
          kind={BUILD_MARKDOWN_CANVAS.kind}
          saveConflictsWith={BUILD_SAVE_CONFLICTS_WITH}
        >
          <BuildSurfaceContext {...controller} extractionTargetRef={setExtractionTarget} documentHeaderHost={documentHeader} pageDetailsRef={setPageDetails} />
          <BuildReferenceCapability documentId={controller.activeDocumentId} detailsHost={pageDetails}>
            {!guestBuildActive() && <BuildIngestToolbar documentId={controller.activeDocumentId} documents={controller.documents}
              loadPageInventory={controller.loadDocuments} target={extractionTarget} reviewTarget={reviewTarget} />}
            {!compactBuild() && import.meta.env.VITE_BUILD_RECEIPTS === "1" && !guestBuildActive() && worldId && documentHeader && (
              <BuildProcessingReceipt worldId={worldId} documentId={controller.activeDocumentId} target={documentHeader} />
            )}
            <BuildSurfaceShell saveInToolbar onReviewTarget={setReviewTarget} onDocumentHeader={compactBuild() ? undefined : setDocumentHeader} />
          </BuildReferenceCapability>
        </MarkdownCanvasSessionProvider>
      ) : (
        <>
          <BuildSurfaceContext {...controller} draftActionsRef={setDraftActionsHost} />
          {controller.archivedCopy && !guestBuildActive() && (
            <section aria-label="Archived page recovery">
              <p>This page was archived. Copy your browser draft into a new page to keep editing.</p>
              <textarea aria-label="Unsaved browser draft" readOnly rows={8} style={{width:"100%"}}
                value={controller.archivedCopy} onFocus={event => event.currentTarget.select()} />
            </section>
          )}
          {selectedWorld.kind !== "loading" && selectedWorld.kind !== "error" && <BuildEmptyLanding key={draftKey} draftScope={draftKey} worldId={worldId} authenticated={auth.status === "authenticated" && !!auth.subject && !guestBuildActive()} unassignedKey={unassignedKey} focusTitle={Boolean(localDraftId)} actionsHost={draftActionsHost}
            loadStatus={controller.loadStatus} saveError={controller.createError ?? controller.activationError} saving={controller.creating || controller.switching} />}
        </>
      )}
      </div>
    </AppChrome>
  );
}
