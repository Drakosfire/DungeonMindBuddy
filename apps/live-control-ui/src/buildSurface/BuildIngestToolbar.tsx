import { useCallback, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useMarkdownCanvasSession } from "../markdownCanvas/MarkdownCanvasSession";
import { useBuildExtraction } from "./useBuildExtraction";
import {useSelectedWorld} from "../selectedWorld/SelectedWorldContext";
import type {SessionEvidenceRef} from "../playSurface/review/sessionEvidenceApi";
import {BuildRecapConfiguration} from "./BuildRecapConfiguration";
import { useBuildNativeWorldSourceEvidence } from "./useBuildNativeWorldSourceEvidence";

import { deferredComponent } from "../ui/deferredComponent";

const BuildRunReview = deferredComponent(() => import("./BuildRunReview").then(module => ({default:module.BuildRunReview})), "review");

interface BuildIngestToolbarProps {
  documentId: string;
  target?: HTMLElement | null;
  reviewTarget?: HTMLElement | null;
}

export function BuildIngestToolbar({ documentId, target, reviewTarget }: BuildIngestToolbarProps) {
  const menuRef=useRef<HTMLDetailsElement>(null);
  const reviewPanelId=useId();
  const reviewOpener=useRef<HTMLButtonElement>(null);
  const reviewPanel=useRef<HTMLDivElement>(null);
  const canvas = useMarkdownCanvasSession();
  const selectedWorld=useSelectedWorld();
  const worldId=selectedWorld.kind==="managed"?selectedWorld.worldId:null;
  const [mode,setMode]=useState<"worldbuilding"|"recap">("worldbuilding");
  const [campaignId,setCampaignId]=useState("");
  const [session,setSession]=useState("");
  const [savingRecapSession, setSavingRecapSession] = useState(false);
  const [recapSessionError, setRecapSessionError] = useState<string | null>(null);
  const [evidence,setEvidence]=useState<SessionEvidenceRef[]>([]);
  useEffect(()=>{setMode("worldbuilding");setCampaignId("");setSession("");setEvidence([]);setRecapSessionError(null);},[documentId,worldId]);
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
  } = useBuildExtraction({ documentId, profile, worldId, recap:mode==="recap"?{worldId:worldId??"",campaignId,session:Number(session),evidence}:null });

  const sourceVisible = target === undefined || (target !== null && menuOpen);
  const sourceRevision = document?.status === "active" && document.content_status === "committed"
    ? document.revision : null;
  const nativeSource = useBuildNativeWorldSourceEvidence(documentId, sourceRevision, sourceVisible, automaticComplete);
  const savedRecapSession = document?.recap_session;
  const savedRecapCampaign = document?.recap_campaign_id;
  const documentCampaign = document?.campaign_id;
  const documentWorld = document?.world_id;
  useEffect(() => {
    if (savedRecapSession != null && savedRecapCampaign) {
      setMode("recap");
      setCampaignId(savedRecapCampaign);
      setSession(String(savedRecapSession));
    }
  }, [documentId, savedRecapCampaign, savedRecapSession]);

  const canSaveRecapSession = document?.status === "active"
    && /^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(campaignId)
    && (!documentCampaign || documentCampaign === documentWorld || campaignId === documentCampaign)
    && Number.isInteger(Number(session)) && Number(session) >= 1 && Number(session) <= 2147483647
    && (Number(session) !== savedRecapSession || campaignId !== savedRecapCampaign) && !pendingRecap;

  async function saveRecapSession(registerCampaign = false) {
    if (!document || !canSaveRecapSession) return;
    setSavingRecapSession(true);
    setRecapSessionError(null);
    try {
      const result = await canvas.updateDocumentMetadata({
        recap_campaign_id: campaignId,
        recap_session: Number(session),
        ...(registerCampaign ? { register_recap_campaign: true } : {}),
      });
      if (!result.ok) setRecapSessionError(result.reason);
    } catch (error) {
      setRecapSessionError(error instanceof Error ? error.message : "Could not save the recap session.");
    } finally {
      setSavingRecapSession(false);
    }
  }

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
      <label>Run mode<select aria-label="Run mode" value={mode} disabled={launching||reviewBusy}
        onChange={e => {
          const next = e.target.value === "recap" ? "recap" : "worldbuilding";
          setMode(next);
          if (next === "recap" && !campaignId && documentCampaign !== documentWorld) {
            setCampaignId(documentCampaign ?? "");
          }
        }}>
        <option value="worldbuilding" disabled={savedRecapSession != null}>Worldbuilding</option><option value="recap">Recap</option></select></label>
      <p>Configuration changes apply to the next extraction. The current run keeps its original source and mode.</p>
      {mode==="recap"?<BuildRecapConfiguration documentId={documentId} worldId={worldId} campaignId={campaignId} session={session} evidence={evidence}
        onCampaign={(value)=>{setRecapSessionError(null);setCampaignId(value);}} onSession={setSession} onEvidence={setEvidence} disabled={launching||reviewBusy||pendingRecap||savingRecapSession}/>:!automaticText && <label>
        Extraction approach
        <select aria-label="Extraction approach" value={profile} disabled={launching}
          onChange={(event) => setSelection({ documentId, profile: event.target.value === "gazetteer" ? "gazetteer" : "pilot" })}>
          <option value="pilot">Focused lore</option>
          <option value="gazetteer">Gazetteer — places, people and setting details</option>
        </select>
      </label>}
      {mode === "recap" && (
        <div>
          <button type="button" disabled={!canSaveRecapSession || savingRecapSession || launching || reviewBusy}
            onClick={() => void saveRecapSession()}>
            {savingRecapSession ? "Saving session…" : "Save recap session"}
          </button>
          {recapSessionError === "Campaign is absent from this World." && (
            <button type="button" disabled={!canSaveRecapSession || campaignId.length > 128 || savingRecapSession || launching || reviewBusy}
              onClick={() => void saveRecapSession(true)}>Create campaign and save recap session</button>
          )}
          {savedRecapSession != null && <p role="status">Saved for session {savedRecapSession}.</p>}
          {recapSessionError && <p role="alert">{recapSessionError}</p>}
        </div>
      )}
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
          {!automaticText && savedRecapSession == null && <button
            type="button"
            data-testid="build-extract-button"
            onClick={() => {
              void launch();
            }}
            disabled={!canLaunch || reviewBusy || (mode==="recap"&&(!worldId||!campaignId.trim()||!Number.isInteger(Number(session))||Number(session)<1))}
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
  const toolbar = target === undefined ? content : target ? createPortal(
    <div className="build-extraction-entry">
      <details ref={menuRef} className="build-extraction-menu" onToggle={event => setMenuOpen(event.currentTarget.open)}><summary>Extraction</summary>{content}</details>
      {reviewAction}
    </div>, target,
  ) : null;
  return <>{toolbar}{reviewMounted && reviewTarget && canOpenGraphReview && document && snapshot && handoff && run && sourceContentSha256
    ? createPortal(<div id={reviewPanelId} ref={reviewPanel} role="group" aria-label="Extraction review" tabIndex={-1} hidden={!reviewOpen}>
      <BuildRunReview document={document} currentRevision={snapshot.loaded_revision} run={run} handoff={handoff}
        sourceContentSha256={sourceContentSha256} onClose={()=>{setReviewOpen(false);reviewOpener.current?.focus();}} onDerivedRun={adoptDerivedRun} onSemanticDecision={adoptSemanticDecision} onBusyChange={setReviewBusy} />
    </div>, reviewTarget) : null}</>;
}
