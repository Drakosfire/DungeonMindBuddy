import { compactBuild } from "./buildAuthoring";
import type {WorkspaceDocumentRecord} from "../api/types";
import {CompactProcessing, LegacyReceipt} from "./CompactProcessing";
import {BuildProcessing} from "./BuildProcessing";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useMarkdownCanvasSession } from "../markdownCanvas/MarkdownCanvasSession";
import { useBuildExtraction } from "./useBuildExtraction";
import {useSelectedWorld} from "../selectedWorld/SelectedWorldContext";
import type {SessionEvidenceRef} from "../playSurface/review/sessionEvidenceApi";
import {BuildRecapConfiguration, RegisteredRecap, validSession} from "./BuildRecapConfiguration";
import { useBuildNativeWorldSourceEvidence } from "./useBuildNativeWorldSourceEvidence";

import { deferredComponent } from "../ui/deferredComponent";

const BuildRunReview = deferredComponent(() => import("./BuildRunReview").then(module => ({default:module.BuildRunReview})), "review");

interface BuildIngestToolbarProps {
  documents?: WorkspaceDocumentRecord[] | null;
  loadPageInventory?: () => void;
  documentId: string;
  target?: HTMLElement | null;
  reviewTarget?: HTMLElement | null;
}

export function BuildIngestToolbar(props: BuildIngestToolbarProps) {
  const selected = useSelectedWorld();
  const worldId = selected.kind === "managed" ? selected.worldId : null;
  const canvas = useMarkdownCanvasSession();
  const [openProcessingFor, setOpenProcessingFor] = useState<string | null>(null);
  if (canvas.snapshot?.record?.require_processing_intent || canvas.record?.require_processing_intent) {
    if (!worldId || canvas.record?.world_id !== worldId || canvas.record.document_id !== props.documentId) return null;
    if (compactBuild() && canvas.snapshot) {
      const controls = <CompactProcessing key={JSON.stringify([worldId,props.documentId])}
        worldId={worldId} documentId={props.documentId} documents={props.documents} loadPageInventory={props.loadPageInventory}
        revision={canvas.snapshot.loaded_revision} digest={canvas.snapshot.content_sha256} />;
      return props.target === undefined ? controls : props.target && createPortal(controls,props.target);
    }
    const key = JSON.stringify([props.documentId, worldId]);
    const content = <BuildProcessing key={key} worldId={worldId} documentId={props.documentId}
      inlineSettingsVisible={props.target === undefined || openProcessingFor === key} />;
    return props.target === undefined ? content : props.target ? createPortal(
      <div className="build-extraction-entry"><details key={key} className="build-extraction-menu"
        onToggle={event => setOpenProcessingFor(event.currentTarget.open ? key : null)}>
        <summary>Processing</summary>{content}
      </details></div>, props.target) : null;
  }
  return <ScopedToolbar key={JSON.stringify([props.documentId, worldId])} {...props} worldId={worldId} />;
}

function ScopedToolbar({ documentId, target, reviewTarget, worldId }: BuildIngestToolbarProps & { worldId: string | null }) {
  const menuRef=useRef<HTMLDetailsElement>(null);
  const reviewPanelId=useId();
  const reviewOpener=useRef<HTMLButtonElement>(null);
  const reviewPanel=useRef<HTMLDivElement>(null);
  const canvas = useMarkdownCanvasSession();
  const [draftMode, setDraftMode] = useState<"worldbuilding" | "recap">("worldbuilding");
  const page = canvas.documentId === documentId ? canvas.record : null;
  const savedRecapSession = page?.recap_session;
  const mode = savedRecapSession != null ? "recap" : draftMode;
  const [external, setExternal] = useState(false);
  const externalMode = external && savedRecapSession == null;
  const [registered, setRegistered] = useState<{ campaignId: string; session: number } | null>(null);
  const [campaignId,setCampaignId]=useState("");
  const [session,setSession]=useState("");
  const [savingRecapSession, setSavingRecapSession] = useState(false);
  const [evidence,setEvidence]=useState<SessionEvidenceRef[]>([]);
  const [reviewOpen, setReviewOpen] = useState(false);
  const [reviewMounted, setReviewMounted] = useState(false);
  const [reviewBusy, setReviewBusy] = useState(false);
  const focusReview = useCallback(() => {
    reviewPanel.current?.focus({preventScroll:true});
    reviewTarget?.scrollIntoView?.({block:"start"});
  }, [reviewTarget]);
  useEffect(() => {
    if (reviewOpen) focusReview();
  }, [reviewOpen, focusReview]);
  const [selection, setSelection] = useState<{ documentId: string; profile: "pilot" | "gazetteer" }>({ documentId, profile: "pilot" });
  if (selection.documentId !== documentId) setSelection({ documentId, profile: "pilot" });
  const profile = selection.documentId === documentId ? selection.profile : "pilot";
  const [menuOpen, setMenuOpen] = useState(false);
  const [hasOpened, setHasOpened] = useState(false);
  const {
    automaticComplete, routineLaunchAllowed, document, snapshot, sourceContentSha256, adoptDerivedRun, adoptSemanticDecision,
    statusLabel, busyLabel,
    error,
    canLaunch,
    canRefresh,
    canOpenGraphReview,
    launching,
    handoff,
    run,
    launch,
    refresh, pendingWorldbuilding, recoverWorldbuilding, setAsideWorldbuilding, restoreWorldbuilding, savedWorldbuildingRequests, pendingRecap, recoverRecap, savedRecapRequests, setAsideRecap, restoreRecap,
  } = useBuildExtraction({
    documentId, profile, worldId,
    recap: mode === "recap" ? {
      worldId: worldId ?? "",
      campaignId: externalMode ? campaignId : registered?.campaignId ?? page?.recap_campaign_id ?? "",
      session: externalMode ? Number(session) : registered?.session ?? savedRecapSession ?? 0,
      evidence: externalMode ? evidence : [],
    } : null,
  });

  const sourceVisible = !compactBuild() && (target === undefined || (target !== null && menuOpen));
  const sourceRevision = document?.status === "active" && document.content_status === "committed"
    ? document.revision : null;
  const nativeSource = useBuildNativeWorldSourceEvidence(documentId, sourceRevision, sourceVisible, automaticComplete);
  const settingsBusy = launching || reviewBusy || pendingRecap || savingRecapSession;
  const worldMatches = worldId && document?.world_id === worldId;

  const reviewAction = canOpenGraphReview && handoff ? (
    <button ref={reviewOpener} type="button" className="surface-context-action"
      aria-expanded={reviewOpen} aria-controls={reviewMounted ? reviewPanelId : undefined}
      data-testid="build-open-graph-review" disabled={!reviewTarget || reviewBusy}
      onClick={()=>{
        if(menuRef.current)menuRef.current.open=false;
        if (reviewOpen) {
          focusReview();
          return;
        }
        setReviewMounted(true);
        setReviewOpen(true);
      }} aria-label="Review extracted knowledge" title="Review extracted knowledge">
        <span>Review<span className="build-review-detail"> extracted knowledge</span></span>
      </button>
  ) : null;

  const automaticText = !routineLaunchAllowed && mode === "worldbuilding";
  const content = (
    <section className="build-ingest-toolbar" data-testid="build-ingest-toolbar" aria-label="Build source processing">
      <div role="group" aria-label="Document type" className="build-source-mode-toggle">
        <button type="button" className="build-source-mode-toggle__button" aria-pressed={mode === "worldbuilding"}
          disabled={settingsBusy || savedRecapSession != null}
          onClick={() => { setDraftMode("worldbuilding"); setExternal(false); }}>Worldbuilding</button>
        <button type="button" className="build-source-mode-toggle__button" aria-pressed={mode === "recap"}
          disabled={settingsBusy} onClick={() => setDraftMode("recap")}>Recap</button>
      </div>
      {mode === "recap" ? <>
        {worldMatches && document?.status === "active" && worldId ? <>
          {externalMode ? <BuildRecapConfiguration documentId={documentId} worldId={worldId}
            campaignId={campaignId} session={session} evidence={evidence}
            onCampaign={setCampaignId} onSession={setSession} onEvidence={setEvidence} disabled={settingsBusy}/>
          : (sourceVisible || hasOpened) && <RegisteredRecap page={document} worldId={worldId} disabled={settingsBusy}
              key={JSON.stringify([document.recap_campaign_id, savedRecapSession])} onSaving={setSavingRecapSession} onSelection={setRegistered}/>}
          {savedRecapSession == null && <button type="button" disabled={settingsBusy} aria-pressed={externalMode}
            onClick={() => setExternal(!externalMode)}>
            {externalMode ? "Use a registered campaign" : "Use an external group"}
          </button>}
        </> : <p>Select this page’s World to configure a recap.</p>}
      </> : !automaticText && <label>
        Extraction approach
        <select aria-label="Extraction approach" value={profile} disabled={launching}
          onChange={(event) => setSelection({ documentId, profile: event.target.value === "gazetteer" ? "gazetteer" : "pilot" })}>
          <option value="pilot">Focused lore</option>
          <option value="gazetteer">Gazetteer — places, people and setting details</option>
        </select>
      </label>}
      {pendingWorldbuilding&&<div role="status"><p>A saved Worldbuilding extraction needs recovery. Checking its status does not start another extraction.</p>
        <button disabled={launching||reviewBusy} onClick={()=>void recoverWorldbuilding()}>Check saved Worldbuilding extraction</button>
        <button disabled={launching||reviewBusy} onClick={()=>void recoverWorldbuilding(true)}>Retry saved Worldbuilding request</button>
        <p>Setting this request aside does not cancel it; it stays saved in this browser.</p>
        <button disabled={launching||reviewBusy} onClick={setAsideWorldbuilding}>Set aside saved Worldbuilding request</button></div>}
      {savedWorldbuildingRequests.length>0&&<details><summary>Saved Worldbuilding requests</summary>
        {savedWorldbuildingRequests.map(item=><button key={item.index} disabled={launching||reviewBusy||pendingWorldbuilding}
          onClick={()=>restoreWorldbuilding(item.index)}>Recover {item.label}</button>)}
      </details>}
      {pendingRecap&&<div role="status"><p>A saved Recap request needs recovery. Checking its status does not start another extraction.</p>
        <button disabled={launching||reviewBusy} onClick={()=>void recoverRecap()}>Check saved extraction</button>
        <button disabled={launching||reviewBusy} onClick={()=>void recoverRecap(true)}>Retry saved extraction request</button>
        <p>To correct settings or start separately, set this request aside. This does not cancel it; its original request stays saved in this browser.</p>
        <button disabled={launching||reviewBusy} onClick={setAsideRecap}>Set aside saved request</button></div>}
      {savedRecapRequests.length>0&&<details><summary>Saved extraction requests</summary>
        {savedRecapRequests.map(item=><button key={item.index} disabled={launching||reviewBusy||pendingRecap}
          onClick={()=>restoreRecap(item.index)}>Recover {item.label}</button>)}
      </details>}
      {sourceVisible && sourceRevision !== null && <>
      <div className="build-ingest-toolbar-row">
        <p data-testid="build-native-source-status" aria-live="polite">
          {nativeSource.loading
            ? "Checking whether the source is ready for World reviews…"
            : nativeSource.status?.state === "admitted"
              ? "Source saved and ready to use as evidence in World reviews."
              : nativeSource.status?.state === "pending"
                ? nativeSource.status.code === "native_admission_pending"
                  ? "Source saved. It isn’t ready to use as evidence in World reviews yet."
                  : "Source saved. Buddy couldn’t check whether it’s ready for World reviews."
                : "Couldn’t check whether the source is ready for World reviews."}
        </p>
        <div className="build-ingest-toolbar-actions">
          {nativeSource.status?.state === "pending" ? (
            <button
              type="button"
              data-testid="build-native-source-retry"
              onClick={() => void nativeSource.retry()}
              disabled={nativeSource.retrying || nativeSource.loading}
            >
              {nativeSource.retrying ? "Preparing source…" : "Retry source preparation"}
            </button>
          ) : null}
          <button
            type="button"
            data-testid="build-native-source-refresh"
            onClick={() => void nativeSource.reload()}
            disabled={nativeSource.loading || nativeSource.retrying}
          >
            Check source status
          </button>
        </div>
      </div>
      {nativeSource.status?.state === "admitted" ? (
        <p data-testid="build-native-source-evidence">
          World <code>{nativeSource.status.world_id}</code> · exact source revision {nativeSource.status.loaded_revision} · whole-document evidence
        </p>
      ) : null}
      {nativeSource.error ? (
        <p role="alert" data-testid="build-native-source-error">{nativeSource.error}</p>
      ) : null}
      </>}
      <div className="build-ingest-toolbar-row">
        <p role="status" data-testid="build-extraction-status">{statusLabel}</p>
        <div className="build-ingest-toolbar-actions">
          {automaticText && <button type="button" disabled={!canLaunch || reviewBusy}
            onClick={() => void launch("gazetteer")}>
            <span aria-hidden="true">↗ </span>Run gazetteer extraction
          </button>}
          {!automaticText && savedRecapSession == null && (mode === "worldbuilding" || externalMode) && <button
            type="button"
            data-testid="build-extract-button"
            onClick={() => {
              void launch();
            }}
            disabled={!canLaunch || reviewBusy || (mode === "recap" && (!worldMatches || !/^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(campaignId) || !validSession(session)))}
          >
            {busyLabel ?? "Extract"}
          </button>}
          <button
            type="button"
            data-testid="build-extraction-refresh"
            onClick={() => {
              void refresh();
            }}
            disabled={!canRefresh || reviewBusy}
          >
            Refresh run
          </button>
          {target === undefined && reviewAction}
          {!reviewAction && routineLaunchAllowed && savedRecapSession == null &&
            <span data-testid="build-open-graph-review-disabled">Review extracted knowledge</span>}
        </div>
      </div>
      {run ? (
        <p data-testid="build-extraction-run-id">
          Exact run: <code>{run.run_id}</code>
        </p>
      ) : null}
      {error ? (
        <p role="alert" data-testid="build-extraction-error">{error}</p>
      ) : null}
    </section>
  );

  // Portal only presentation; hooks keep the owning document session/context.
  // Keeping content mounted while collapsed also preserves the selected profile.
  // Legacy imports keep their existing automatic policy. Recovery uses the
  // original lookup only. Never submit a second request from this disclosure.
  const legacy = compactBuild() && worldId && page?.world_id === worldId && canvas.snapshot &&
    <LegacyReceipt worldId={worldId} documentId={documentId} revision={canvas.snapshot.loaded_revision}
      digest={canvas.snapshot.content_sha256} dirty={canvas.dirty}
      pending={!!pendingRecap || !!pendingWorldbuilding || !!savedRecapRequests.length || !!savedWorldbuildingRequests.length}>
      {pendingRecap && <button disabled={launching || reviewBusy} onClick={()=>void recoverRecap()}>Look up saved recap</button>}
      {pendingWorldbuilding && <button disabled={launching || reviewBusy} onClick={()=>void recoverWorldbuilding()}>Look up saved Worldbuilding request</button>}
      {savedRecapRequests.map((item,i)=><button key={"r"+item.index} disabled={launching||reviewBusy||pendingRecap}
        onClick={()=>restoreRecap(item.index)}>Inspect earlier recap {i+1}</button>)}
      {savedWorldbuildingRequests.map((item,i)=><button key={"w"+item.index} disabled={launching||reviewBusy||pendingWorldbuilding}
        onClick={()=>restoreWorldbuilding(item.index)}>Inspect earlier Worldbuilding request {i+1}</button>)}
      {error && <p role="alert">Buddy couldn’t verify this request. No new processing was started.</p>}
      {reviewAction}
    </LegacyReceipt>;
  const toolbar = compactBuild() ? (target === undefined ? legacy : target && createPortal(legacy,target))
    : target === undefined ? content : target ? createPortal(
    <div className="build-extraction-entry">
      <details ref={menuRef} className="build-extraction-menu" onToggle={event => { setMenuOpen(event.currentTarget.open); if (event.currentTarget.open) setHasOpened(true); }}><summary>Extraction</summary>{content}</details>
      {reviewAction}
    </div>, target,
  ) : null;
  return <>{toolbar}{reviewMounted && reviewTarget && canOpenGraphReview && document && snapshot && handoff && run && sourceContentSha256
    ? createPortal(<div id={reviewPanelId} ref={reviewPanel} role="group" aria-label="Extraction review" tabIndex={-1} hidden={!reviewOpen}>
      <BuildRunReview document={document} currentRevision={snapshot.loaded_revision} run={run} handoff={handoff}
        sourceContentSha256={sourceContentSha256} onClose={()=>{setReviewOpen(false);reviewOpener.current?.focus();}} onDerivedRun={adoptDerivedRun} onSemanticDecision={adoptSemanticDecision} onBusyChange={setReviewBusy} />
    </div>, reviewTarget) : null}</>;
}
