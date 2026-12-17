import { extractionReadError } from "../api/buildExtractionResponse";
import { useCallback, useEffect, useRef, useState } from "react";

import {
  getExtractionRunStatus,
  launchExtractionRun,
} from "../api/liveApi";
import type {
  ExtractionRunLaunchResponse,
  ExtractionRunRecord,
  ExtractionRunStatusResponse,
  GraphReviewHandoffPayload,
  WorkspaceDocumentRecord,
  WorkspaceDocumentSnapshot,
} from "../api/types";
import {assertRecapQuoteChild, type BuildCorrectionReceipt, quoteDigest, RECAP_QUOTE_DERIVATION} from './buildRecapCorrection';
import type {RecapSemanticDecisionReceipt} from '../api/recapSemanticReviewApi';
import { useMarkdownCanvasSession } from "../markdownCanvas/MarkdownCanvasSession";
import {guestBuildActive} from "../guestWorld/guestBuildSession";
import { DOCUMENT_SAVE_COMMAND_ID } from "../markdownCanvas/markdownCanvasTypes";
import { translateBuildDocumentCommandFailure } from "./buildAdmissionCopy";
import {
  BUILD_EXTRACT_COMMAND_ID,
} from "./buildDocumentCommands";

import {assertRecapLaunchBinding, launchBuildRecap, recoverBuildRecap, recapRecoveryKey, recapHistoryKey, validRecapRequest, validNewRecapRequest,
  type BuildRecapLaunchRequest, type BuildRecapSettings} from "../api/buildRecapApi";

import {assertWorldbuildingLaunchBinding, launchBuildWorldbuilding, readAutomaticMarkdownStatus, recoverBuildWorldbuilding, validWorldbuildingRequest, worldbuildingRecoveryKey, type BuildWorldbuildingLaunchRequest} from "../api/buildWorldbuildingApi";

const RUN_STORAGE_PREFIX = "dmb.buildExtractionRun.";

/** Bounded BLD-08 worldbuilding profile (Build product default). */
export const BUILD_WORLDBUILDING_PROFILE_ID = "worldbuilding_shepherds_flock_v0";
export const BUILD_WORLDBUILDING_PROFILE_VERSION = "0.1";
export const BUILD_GAZETTEER_PROFILE_ID = "worldbuilding_gazetteer_v1";
export const BUILD_GAZETTEER_PROFILE_VERSION = "1.10";

function runIdFromLocation(): string | null {
  const value = new URLSearchParams(window.location.search).get("extractionRunId");
  return value?.trim() || null;
}

function documentIdFromLocation(): string | null {
  const value = new URLSearchParams(window.location.search).get("documentId");
  return value?.trim() || null;
}

/** Mutate URL only while the selected document still owns the page. */
function setRunIdInLocationForDocument(documentId: string, runId: string): void {
  if (documentIdFromLocation() !== documentId) return;
  const url = new URL(window.location.href);
  url.searchParams.set("extractionRunId", runId);
  window.history.replaceState({}, "", `${url.pathname}${url.search}`);
}

function readStoredRunId(documentId: string): string | null {
  try {
    return window.localStorage.getItem(`${RUN_STORAGE_PREFIX}${documentId}`);
  } catch {
    return null;
  }
}

function writeStoredRunId(documentId: string, runId: string): void {
  try {
    window.localStorage.setItem(`${RUN_STORAGE_PREFIX}${documentId}`, runId);
  } catch {
    // ignore quota
  }
}

function diagnosticRun(runId: string, sourceArtifactId = ""): ExtractionRunRecord {
  return {
    schema_version: "dmb_extraction_run_v1",
    version: "1.0",
    run_id: runId,
    source_artifact_id: sourceArtifactId,
    source_domain: "worldbuilding",
    status: "failed",
  };
}

export type ExactRunIdentityValidation =
  | { ok: true; handoff: GraphReviewHandoffPayload }
  | { ok: false; reason: string };

function singleQueryValue(params: URLSearchParams, key: string): string | null {
  const values = params.getAll(key);
  if (values.length !== 1) return null;
  const value = values[0]?.trim() ?? "";
  return value || null;
}

/** Require handoff.href query identities to equal the handoff payload fields. */
export function validateHandoffHref(handoff: GraphReviewHandoffPayload): ExactRunIdentityValidation {
  if (typeof handoff.href !== "string" || !handoff.href.trim()) {
    return { ok: false, reason: "Handoff href is missing." };
  }
  if (/\blatest\b/i.test(handoff.href)) {
    return { ok: false, reason: "Handoff href substitutes latest." };
  }
  let url: URL;
  try {
    url = new URL(handoff.href, "https://dmb.invalid");
  } catch {
    return { ok: false, reason: "Handoff href is malformed." };
  }
  const params = url.searchParams;
  const extractionRunId = singleQueryValue(params, "extractionRunId");
  const sourceArtifactId = singleQueryValue(params, "sourceArtifactId");
  const documentId = singleQueryValue(params, "documentId");
  const revision = singleQueryValue(params, "revision");
  if (
    extractionRunId !== handoff.extraction_run_id
    || sourceArtifactId !== handoff.source_artifact_id
    || documentId !== handoff.document_id
    || revision !== String(handoff.document_revision)
  ) {
    return {
      ok: false,
      reason: "Handoff href query identities do not match the handoff payload fields.",
    };
  }
  return { ok: true, handoff };
}

/** Shared identity matrix for launch and status envelopes. */
export function validateExactRunIdentity(args: {
  selectedDocumentId: string;
  requestedRunId: string;
  response: Pick<
    ExtractionRunStatusResponse,
    | "run"
    | "source_artifact_id"
    | "document_id"
    | "document_revision"
    | "source_content_sha256"
    | "graph_review_handoff"
  >;
  /** When set (launch path), response must equal the snapshot submitted with the request. */
  expectedDocumentRevision?: number;
  expectedContentSha256?: string;
}): ExactRunIdentityValidation {
  const {
    selectedDocumentId,
    requestedRunId,
    response,
    expectedDocumentRevision,
    expectedContentSha256,
  } = args;
  const handoff = response.graph_review_handoff;
  if (!handoff) {
    return { ok: false, reason: "Exact-run response is missing graph_review_handoff." };
  }
  if (response.run.run_id !== requestedRunId) {
    return { ok: false, reason: "Response run ID does not match the requested exact run." };
  }
  if (response.run.source_artifact_id !== response.source_artifact_id) {
    return { ok: false, reason: "Run source artifact does not match response source artifact." };
  }
  if (response.source_artifact_id !== handoff.source_artifact_id) {
    return { ok: false, reason: "Handoff source artifact does not match response source artifact." };
  }
  if (handoff.extraction_run_id !== response.run.run_id) {
    return { ok: false, reason: "Handoff run ID does not match response run." };
  }
  if (response.document_id !== selectedDocumentId || handoff.document_id !== selectedDocumentId) {
    return {
      ok: false,
      reason: "Exact run belongs to a different workspace document than the selected Build source.",
    };
  }
  if (handoff.document_revision !== response.document_revision) {
    return { ok: false, reason: "Handoff revision does not match server-resolved source revision." };
  }
  if (typeof response.source_content_sha256 !== "string" || !response.source_content_sha256.trim()) {
    return { ok: false, reason: "Exact-run response is missing source_content_sha256." };
  }
  if (
    expectedDocumentRevision !== undefined
    && response.document_revision !== expectedDocumentRevision
  ) {
    return {
      ok: false,
      reason: "Launch response revision does not match the requested snapshot revision.",
    };
  }
  if (
    expectedContentSha256 !== undefined
    && response.source_content_sha256 !== expectedContentSha256
  ) {
    return {
      ok: false,
      reason: "Launch response digest does not match the requested snapshot digest.",
    };
  }
  return validateHandoffHref(handoff);
}

export interface UseBuildExtractionArgs {
  documentId: string;
  profile?: "pilot" | "gazetteer";
  recap?: BuildRecapSettings | null;
  worldId?: string | null;
}

export interface BuildExtractionState {
  automaticComplete: boolean;
  routineLaunchAllowed: boolean;
  document: WorkspaceDocumentRecord | null;
  snapshot: WorkspaceDocumentSnapshot | null;
  run: ExtractionRunRecord | null;
  handoff: GraphReviewHandoffPayload | null;
  sourceContentSha256: string | null;
  adoptDerivedRun: (receipt: BuildCorrectionReceipt, expectedDigest: string, isCurrent: () => boolean) => Promise<() => void>;
  adoptSemanticDecision: (receipt: RecapSemanticDecisionReceipt, isCurrent: () => boolean) => Promise<() => void>;
  statusLabel: string;
  error: string | null;
  launching: boolean;
  busyLabel?: string;
  canLaunch: boolean;
  canRefresh: boolean;
  canOpenGraphReview: boolean;
  refresh: () => Promise<void>;
  launch: (profileOverride?: "gazetteer") => Promise<void>;
  savedRecapRequests: {index: number; label: string}[];
  setAsideRecap: () => void;
  restoreRecap: (index: number) => void;
  pendingWorldbuilding: boolean;
  recoverWorldbuilding: (retry?: boolean) => Promise<void>;
  setAsideWorldbuilding: () => void;
  restoreWorldbuilding: (index: number) => void;
  savedWorldbuildingRequests: {index:number;label:string}[];
  pendingRecap: boolean;
  recoverRecap: (retry?: boolean) => Promise<void>;
}

function notifyReceipt(worldId: string | null, documentId: string) {
  if (worldId && import.meta.env.VITE_BUILD_RECEIPTS === "1") {
    window.dispatchEvent(new CustomEvent("dmb:build-processing-changed", {detail: {worldId, documentId}}));
  }
}

export function useBuildExtraction(args: UseBuildExtractionArgs): BuildExtractionState {
  const { documentId, profile = "pilot" } = args;
  const canvas = useMarkdownCanvasSession();
  const worldId=args.worldId??null, recap=args.recap??null;
  const operationScope=JSON.stringify([documentId,worldId]);
  const scopeRef=useRef(operationScope);scopeRef.current=operationScope;
  const worldPendingKey=worldbuildingRecoveryKey(worldId??"",documentId);
  const [worldPendingState,setWorldPendingState]=useState<{key:string;value:unknown}>(()=>{
    try{return {key:worldPendingKey,value:JSON.parse(localStorage.getItem(worldPendingKey)??"null")};}
    catch{return {key:worldPendingKey,value:{unavailable:true}};}
  });
  const worldPending=worldPendingState.key===worldPendingKey?worldPendingState.value:null;
  useEffect(()=>{try{setWorldPendingState({key:worldPendingKey,value:JSON.parse(localStorage.getItem(worldPendingKey)??"null")});}
    catch{setWorldPendingState({key:worldPendingKey,value:{unavailable:true}});}},[worldPendingKey]);
  const worldHistoryKey=worldPendingKey+".history";
  const [worldHistory,setWorldHistory]=useState<{key:string;values:unknown[]}>({key:worldHistoryKey,values:[]});
  useEffect(()=>{try{const values=JSON.parse(localStorage.getItem(worldHistoryKey)??"[]");
    setWorldHistory({key:worldHistoryKey,values:Array.isArray(values)?values:[]});}catch{setWorldHistory({key:worldHistoryKey,values:[]});}},[worldHistoryKey]);
  const savedWorldbuildingRequests=(worldHistory.key===worldHistoryKey?worldHistory.values:[]).map((value,index)=>({index,
    label:validWorldbuildingRequest(value)?`${value.profile_id} · revision ${value.expected_revision}`:"Unavailable saved request"}));
  const pendingKey=recapRecoveryKey(worldId??"",documentId);
  const [pendingState,setPendingState]=useState<{key:string;value:unknown}>(()=>{
    try{return {key:pendingKey,value:JSON.parse(localStorage.getItem(pendingKey)??"null")};}
    catch{return {key:pendingKey,value:{unavailable:true}};}
  });
  const pending=pendingState.key===pendingKey?pendingState.value:null;
  const historyKey=recapHistoryKey(worldId??"",documentId);
  const readHistory=useCallback(():unknown[]=>{
    const stored=JSON.parse(localStorage.getItem(historyKey)??"[]");
    if(!Array.isArray(stored))throw new Error("Saved extraction history is unavailable.");
    return stored;
  },[historyKey]);
  const [historyState,setHistoryState]=useState<{key:string;values:unknown[]}>(()=>{
    try{return {key:historyKey,values:readHistory()};}catch{return {key:historyKey,values:[]};}
  });
  useEffect(()=>{try{setHistoryState({key:historyKey,values:readHistory()});}
    catch{setHistoryState({key:historyKey,values:[]});}},[historyKey,readHistory]);
  const savedRecapRequests=(historyState.key===historyKey?historyState.values:[]).map((value,index)=>({index,
    label:validRecapRequest(value)?`${value.campaign_id} · Session ${value.session}`:"Unavailable saved request"}));
  useEffect(()=>{
    try{setPendingState({key:pendingKey,value:JSON.parse(localStorage.getItem(pendingKey)??"null")});}
    catch{setPendingState({key:pendingKey,value:{unavailable:true}});}
  },[pendingKey]);
  const [manualRun, setRun] = useState<ExtractionRunRecord | null>(null);
  const [manualHandoff, setHandoff] = useState<GraphReviewHandoffPayload | null>(null);
  const [manualSourceContentSha256, setSourceContentSha256] = useState<string | null>(null);
  const document = canvas.documentId === documentId ? canvas.record : null;
  const documentRevision = document?.content_status === "committed" ? document.revision : null;
  const automaticKey = JSON.stringify([worldId, documentId, documentRevision]);
  const [automatic, setAutomatic] = useState<{
    key: string;
    phase: "none" | "pending" | "failed" | "complete" | "held" | "unavailable";
    problem?: string;
    result?: ExtractionRunStatusResponse;
    handoff?: GraphReviewHandoffPayload;
  } | null>(null);
  const currentAutomatic = automatic?.key === automaticKey ? automatic : null;
  const routineLaunchAllowed = !worldId || guestBuildActive() || currentAutomatic?.phase === "none";
  const run = manualRun ?? currentAutomatic?.result?.run ?? null;
  const handoff = manualRun ? manualHandoff : currentAutomatic?.handoff ?? null;
  const sourceContentSha256 = manualRun ? manualSourceContentSha256 : currentAutomatic?.result?.source_content_sha256 ?? null;
  const currentRunRef = useRef(run);
  currentRunRef.current = run;
  const [error, setError] = useState<string | null>(null);
  const [operation, setOperation] = useState<"launch" | "check" | "retry" | null>(null);
  const [checkingRun, setCheckingRun] = useState(false);
  const launching = operation !== null;

  // Separate generations so Refresh cannot cancel an in-flight Extract adoption.
  const launchGenerationRef = useRef(0);
  const refreshGenerationRef = useRef(0);
  // Synchronous mirror of launching so refresh can no-op before any await.
  const launchingRef = useRef(false);

  const committedClean = canvas.documentId === documentId
    ? canvas.getAdmittedDocument("committed_clean")
    : null;
  const snapshot = canvas.documentId === documentId ? canvas.snapshot : null;
  const localCleanMatch = committedClean != null;

  useEffect(() => {
    if (!worldId || !documentId || documentRevision == null || guestBuildActive()) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function poll() {
      try {
        const status = await readAutomaticMarkdownStatus(documentId, worldId!, controller.signal);
        if (controller.signal.aborted) return;
        if (status.state === "none") {
          setAutomatic({key:automaticKey, phase:"none"});
          return;
        }
        if (status.document_revision !== documentRevision) throw new Error();
        if (status.state === "complete" && status.run_id && status.run_document_revision != null) {
          const result = await getExtractionRunStatus(status.run_id);
          if (controller.signal.aborted) return;
          const validation = validateExactRunIdentity({
            selectedDocumentId: documentId, requestedRunId: status.run_id, response: result,
            expectedDocumentRevision: status.run_document_revision,
            expectedContentSha256: status.source_content_sha256,
          });
          if (validation.ok && result.run.status === "reviewable") {
            setAutomatic({key:automaticKey, phase:"complete", result, handoff:validation.handoff});
            return;
          }
        }
        if (status.state === "complete") throw new Error();
        setAutomatic({key:automaticKey, phase:status.state});
        if (status.state === "failed") return;
      } catch (reason) {
        if (controller.signal.aborted) return;
        setAutomatic({key:automaticKey, phase:"unavailable", problem:extractionReadError(reason)});
      }
      if (!controller.signal.aborted) timer = setTimeout(() => void poll(), 5000);
    }
    void poll();
    return () => {controller.abort(); clearTimeout(timer);};
  }, [automaticKey, documentId, documentRevision, worldId]);

  const clearAdoptedRunState = useCallback(() => {
    setRun(null);
    setHandoff(null);
    setSourceContentSha256(null);
    setError(null);
    launchingRef.current = false;
    setOperation(null);
    setCheckingRun(false);
  }, []);

  const refresh = useCallback(async () => {
    // Refresh must not supersede an active launch generation or clear a pending
    // Extract before its exact run ID is known.
    if (launchingRef.current) return;

    const generation = ++refreshGenerationRef.current;
    const selectedDocumentId = documentId;
    setError(null);
    setHandoff(null);

    if (!selectedDocumentId) {
      clearAdoptedRunState();
      return;
    }

    const exactRunId = runIdFromLocation() ?? readStoredRunId(selectedDocumentId);

    try {
      if (generation !== refreshGenerationRef.current) return;
      if (launchingRef.current) return;
      if (documentIdFromLocation() !== selectedDocumentId || scopeRef.current!==operationScope) return;

      if (!exactRunId) {
        setRun(null);
        setHandoff(null);
        return;
      }

      setCheckingRun(true);
      const status: ExtractionRunStatusResponse = await getExtractionRunStatus(exactRunId);
      if (generation !== refreshGenerationRef.current) return;
      if (launchingRef.current) return;
      if (documentIdFromLocation() !== selectedDocumentId || scopeRef.current!==operationScope) return;

      if(status.run.source_domain==="recap" && (status.run.lineage?.world_campaign_ingest_context as Record<string,unknown>|undefined)?.managed_world_id!==worldId){
        throw new Error("This Recap extraction belongs to another selected World.");
      }
      const validation = validateExactRunIdentity({
        selectedDocumentId,
        requestedRunId: exactRunId,
        response: status,
      });
      setRun(status.run);
      if (!validation.ok) {
        setHandoff(null);
        setError(validation.reason);
        return;
      }
      writeStoredRunId(selectedDocumentId, status.run.run_id);
      setHandoff(validation.handoff);
      setSourceContentSha256(status.source_content_sha256);
      setError(null);
    } catch (loadError) {
      if (generation !== refreshGenerationRef.current) return;
      if (launchingRef.current) return;
      if (documentIdFromLocation() !== selectedDocumentId || scopeRef.current!==operationScope) return;
      setHandoff(null);
      setError(extractionReadError(loadError));
      setRun((current) => {
        if (current) return current;
        return exactRunId ? diagnosticRun(exactRunId) : null;
      });
    } finally {
      if (generation === refreshGenerationRef.current) setCheckingRun(false);
    }
  }, [clearAdoptedRunState, documentId, worldId, operationScope]);

  useEffect(() => {
    // Invalidate any in-flight refresh/launch belonging to a prior selection.
    launchGenerationRef.current += 1;
    refreshGenerationRef.current += 1;
    clearAdoptedRunState();
    void refresh();
    return () => {
      launchGenerationRef.current += 1;
      refreshGenerationRef.current += 1;
      launchingRef.current = false;
    };
    // refresh is recreated when documentId changes; keying the effect on documentId is enough.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [documentId,worldId]);

  const launch = useCallback(async (profileOverride?: "gazetteer") => {
    const selectedDocumentId = documentId;
    const launchProfile = profileOverride ?? profile;
    if (!recap && !routineLaunchAllowed && launchProfile === "pilot") return;
    // Reject synchronous re-entry before React re-renders the disabled button.
    if (launchingRef.current || pending !== null || worldPending !== null) return;

    // Invalidate every pre-existing refresh before the first await so a stale
    // refresh cannot adopt R1 after this launch adopts R2.
    refreshGenerationRef.current += 1;
    const generation = ++launchGenerationRef.current;
    launchingRef.current = true;
    setOperation("launch");
    setCheckingRun(false);
    setError(null);
    setHandoff(null);

    try {
      const commandResult = await canvas.runDocumentCommand(
        {
          id: BUILD_EXTRACT_COMMAND_ID,
          conflictsWith: [DOCUMENT_SAVE_COMMAND_ID],
          admission: "committed_clean",
          invalidateOnDocumentChange: true,
        },
        async ({ envelope, signal, documentId: commandDocumentId }) => {
          if (!envelope) {
            throw new Error("Extraction requires a committed-clean document envelope.");
          }
          if (envelope.documentId !== selectedDocumentId || commandDocumentId !== selectedDocumentId) {
            throw new Error("Admitted envelope does not match the selected Build document.");
          }
          // Plugins may not manufacture envelopes; use only the command-host capture.
          let savedRecapRequest: BuildRecapLaunchRequest|null=null;
          let savedWorldRequest: BuildWorldbuildingLaunchRequest|null=null;
          let response: ExtractionRunLaunchResponse;
          if(recap){
            savedRecapRequest={request_id:crypto.randomUUID(),document_id:selectedDocumentId,
              expected_revision:envelope.revision,expected_content_sha256:envelope.contentSha256.replace(/^sha256:/,""),
              managed_world_id:recap.worldId,campaign_id:recap.campaignId,session:recap.session,
              session_evidence:structuredClone(recap.evidence)};
            if(recap.worldId!==worldId||!validNewRecapRequest(savedRecapRequest))throw new Error("Choose a verified World, source campaign and session for this Recap.");
            localStorage.setItem(pendingKey,JSON.stringify(savedRecapRequest));
            setPendingState({key:pendingKey,value:savedRecapRequest});
            const status=await launchBuildRecap(savedRecapRequest)
              .finally(() => notifyReceipt(worldId, documentId));
            assertRecapLaunchBinding(savedRecapRequest,status);
            response={...status,schema_version:"dmb_extraction_run_launch_v1",failure_kind:status.run.status==="failed"?"extraction":null,diagnostics:status.run.diagnostics?.messages??[]};
          }else if(worldId){
            savedWorldRequest={request_id:crypto.randomUUID(),document_id:selectedDocumentId,managed_world_id:worldId,
              expected_revision:envelope.revision,expected_content_sha256:envelope.contentSha256.replace(/^sha256:/,""),
              profile_id:launchProfile === "gazetteer" ? BUILD_GAZETTEER_PROFILE_ID : BUILD_WORLDBUILDING_PROFILE_ID,
              profile_version:launchProfile === "gazetteer" ? BUILD_GAZETTEER_PROFILE_VERSION : BUILD_WORLDBUILDING_PROFILE_VERSION};
            if(!validWorldbuildingRequest(savedWorldRequest))throw new Error("The Worldbuilding request is invalid.");
            localStorage.setItem(worldPendingKey,JSON.stringify(savedWorldRequest));
            setWorldPendingState({key:worldPendingKey,value:savedWorldRequest});
            const status=await launchBuildWorldbuilding(savedWorldRequest)
              .finally(() => notifyReceipt(worldId, documentId));
            assertWorldbuildingLaunchBinding(savedWorldRequest,status);
            response={...status,schema_version:"dmb_extraction_run_launch_v1",failure_kind:status.run.status==="failed"?"extraction":null,diagnostics:status.run.diagnostics?.messages??[]};
          }else response = await launchExtractionRun({
            document_id: selectedDocumentId,
            expected_revision: envelope.revision,
            expected_content_sha256: envelope.contentSha256,
            profile_id: launchProfile === "gazetteer" ? BUILD_GAZETTEER_PROFILE_ID : BUILD_WORLDBUILDING_PROFILE_ID,
            profile_version: launchProfile === "gazetteer" ? BUILD_GAZETTEER_PROFILE_VERSION : BUILD_WORLDBUILDING_PROFILE_VERSION,
          }).catch(reason => { throw new Error(extractionReadError(reason)); });
          if (signal.aborted) {
            throw new Error("Extraction launch aborted.");
          }
          return { response, envelope, savedRecapRequest, savedWorldRequest };
        },
      );

      if (generation !== launchGenerationRef.current) return;
      if (documentIdFromLocation() !== selectedDocumentId || scopeRef.current!==operationScope) return;

      if (!commandResult.ok) {
        if (commandResult.code === "duplicate_command") return;
        setError(translateBuildDocumentCommandFailure(commandResult));
        return;
      }

      const { response, envelope, savedRecapRequest, savedWorldRequest } = commandResult.value;
      const expectedProfile = recap ? "recap_category_v2@2.0" : launchProfile === "gazetteer" ? `${BUILD_GAZETTEER_PROFILE_ID}@${BUILD_GAZETTEER_PROFILE_VERSION}` : `${BUILD_WORLDBUILDING_PROFILE_ID}@${BUILD_WORLDBUILDING_PROFILE_VERSION}`;
      if (response.run.profile_id !== expectedProfile) {
        setHandoff(null);
        setError("Extraction returned a different or missing profile. Review is unavailable; refresh server configuration before trying again.");
        return;
      }
      const validation = validateExactRunIdentity({
        selectedDocumentId,
        requestedRunId: response.run.run_id,
        response,
        expectedDocumentRevision: envelope.revision,
        expectedContentSha256: envelope.contentSha256,
      });
      if (!validation.ok) {
        setRun(response.run);
        setHandoff(null);
        setError(validation.reason);
        return;
      }

      if(savedRecapRequest && ["reviewable","failed","rejected","promoted"].includes(response.run.status)){
        localStorage.removeItem(pendingKey);setPendingState({key:pendingKey,value:null});
      }
      if(savedWorldRequest && ["reviewable","failed","rejected","promoted"].includes(response.run.status)){
        localStorage.removeItem(worldPendingKey);setWorldPendingState({key:worldPendingKey,value:null});
      }
      setRun(response.run);
      setHandoff(validation.handoff);
      setSourceContentSha256(response.source_content_sha256);
      setRunIdInLocationForDocument(selectedDocumentId, response.run.run_id);
      writeStoredRunId(selectedDocumentId, response.run.run_id);
      if (response.failure_kind) {
        setError("Extraction failed. Check the saved run before retrying.");
      }
    } catch (launchError) {
      if (generation !== launchGenerationRef.current) return;
      if (documentIdFromLocation() !== selectedDocumentId || scopeRef.current!==operationScope) return;
      setHandoff(null);
      setError(launchError instanceof Error ? launchError.message : "Extraction launch failed");
    } finally {
      if (generation === launchGenerationRef.current) {
        launchingRef.current = false;
        setOperation(null);
      }
    }
  }, [routineLaunchAllowed, canvas, documentId, profile, recap, worldId, pending, pendingKey, worldPending, worldPendingKey, operationScope]);

  const recoverWorldbuilding = useCallback(async(retry=false)=>{
    if(launchingRef.current)return;
    if(!validWorldbuildingRequest(worldPending)||worldPending.document_id!==documentId||worldPending.managed_world_id!==worldId){
      setError("The saved Worldbuilding request is unavailable or belongs to another document/World.");return;
    }
    launchingRef.current=true;setOperation(retry ? "retry" : "check");setCheckingRun(false);setError(null);
    const generation=++launchGenerationRef.current;refreshGenerationRef.current+=1;
    try{
      const status=await (retry?launchBuildWorldbuilding(worldPending):recoverBuildWorldbuilding(worldPending))
        .finally(() => notifyReceipt(worldId, documentId));
      if(scopeRef.current!==operationScope||generation!==launchGenerationRef.current||documentIdFromLocation()!==documentId)return;
      assertWorldbuildingLaunchBinding(worldPending,status);
      const validation=validateExactRunIdentity({selectedDocumentId:documentId,requestedRunId:status.run.run_id,response:status,
        expectedDocumentRevision:worldPending.expected_revision,expectedContentSha256:worldPending.expected_content_sha256});
      if(!validation.ok)throw new Error(validation.reason);
      setRun(status.run);setHandoff(validation.handoff);setSourceContentSha256(status.source_content_sha256);
      writeStoredRunId(documentId,status.run.run_id);setRunIdInLocationForDocument(documentId,status.run.run_id);
      if(["reviewable","failed","rejected","promoted"].includes(status.run.status)){
        localStorage.removeItem(worldPendingKey);setWorldPendingState({key:worldPendingKey,value:null});
      }
    }catch(reason){if(scopeRef.current===operationScope)setError(reason instanceof Error?reason.message:"Worldbuilding recovery unavailable");}
    finally{if(generation===launchGenerationRef.current){launchingRef.current=false;setOperation(null);}}
  },[documentId,worldId,worldPending,worldPendingKey,operationScope]);

  const setAsideWorldbuilding=useCallback(()=>{
    if(launchingRef.current||worldPending===null)return;
    try{
      const values=JSON.parse(localStorage.getItem(worldHistoryKey)??"[]");
      if(!Array.isArray(values))throw new Error("Saved extraction history is unavailable.");
      const raw=localStorage.getItem(worldPendingKey);
      if(raw===null)throw new Error("The saved request changed. Reload before continuing.");
      let retained:unknown;try{retained=JSON.parse(raw);}catch{retained={unavailable:true,raw};}
      if(!values.some((value:unknown)=>JSON.stringify(value)===JSON.stringify(retained)))values.push(retained);
      localStorage.setItem(worldHistoryKey,JSON.stringify(values));localStorage.removeItem(worldPendingKey);
      setWorldHistory({key:worldHistoryKey,values});setWorldPendingState({key:worldPendingKey,value:null});setError(null);
    }catch(reason){setError(reason instanceof Error?reason.message:"Could not retain the saved request.");}
  },[worldPending,worldPendingKey,worldHistoryKey]);
  const restoreWorldbuilding=useCallback((index:number)=>{
    if(launchingRef.current||worldPending!==null)return;
    try{
      const values=JSON.parse(localStorage.getItem(worldHistoryKey)??"[]");const value=values[index];
      if(!validWorldbuildingRequest(value)||value.document_id!==documentId||value.managed_world_id!==worldId)
        throw new Error("The saved Worldbuilding request belongs to another document or World.");
      localStorage.setItem(worldPendingKey,JSON.stringify(value));setWorldPendingState({key:worldPendingKey,value});setError(null);
    }catch(reason){setError(reason instanceof Error?reason.message:"Could not restore the saved request.");}
  },[worldPending,worldPendingKey,worldHistoryKey,documentId,worldId]);

  const recoverRecap = useCallback(async(retry=false)=>{
    if(launchingRef.current)return;
    if(!validRecapRequest(pending)||pending.document_id!==documentId||pending.managed_world_id!==worldId){
      setError("The saved Recap request is unavailable or belongs to another document/World.");return;
    }
    launchingRef.current=true;setOperation(retry ? "retry" : "check");setCheckingRun(false);setError(null);
    const generation=++launchGenerationRef.current;refreshGenerationRef.current+=1;
    try{
      const status=await (retry?launchBuildRecap(pending):recoverBuildRecap(pending))
        .finally(() => notifyReceipt(worldId, documentId));
      if(scopeRef.current!==operationScope||generation!==launchGenerationRef.current||documentIdFromLocation()!==documentId)return;
      assertRecapLaunchBinding(pending,status);
      const validation=validateExactRunIdentity({selectedDocumentId:documentId,requestedRunId:status.run.run_id,response:status,
        expectedDocumentRevision:pending.expected_revision,expectedContentSha256:pending.expected_content_sha256});
      if(!validation.ok)throw new Error(validation.reason);
      setRun(status.run);setHandoff(validation.handoff);setSourceContentSha256(status.source_content_sha256);
      writeStoredRunId(documentId,status.run.run_id);setRunIdInLocationForDocument(documentId,status.run.run_id);
      if(["reviewable","failed","rejected","promoted"].includes(status.run.status)){
        localStorage.removeItem(pendingKey);setPendingState({key:pendingKey,value:null});
      }
    }catch(reason){if(scopeRef.current===operationScope)setError(reason instanceof Error?reason.message:"Recap recovery unavailable");}
    finally{if(generation===launchGenerationRef.current){launchingRef.current=false;setOperation(null);}}
  },[documentId,worldId,pending,pendingKey,operationScope]);

  // GET404 is not cancellation: an earlier POST may still be validating.
  // Retain its exact body before permitting a separate extraction.
  const setAsideRecap=useCallback(()=>{
    if(launchingRef.current||pending===null)return;
    try{
      const values=readHistory();
      const raw=localStorage.getItem(pendingKey);
      if(raw===null)throw new Error("The saved request changed. Reload before continuing.");
      let retained:unknown;try{retained=JSON.parse(raw);}catch{retained={unavailable:true,raw};}
      if(!values.some(value=>JSON.stringify(value)===JSON.stringify(retained)))values.push(retained);
      localStorage.setItem(historyKey,JSON.stringify(values));
      localStorage.removeItem(pendingKey);
      setHistoryState({key:historyKey,values});setPendingState({key:pendingKey,value:null});setError(null);
    }catch(reason){setError(reason instanceof Error?reason.message:"Could not retain the saved request.");}
  },[pending,pendingKey,historyKey,readHistory]);
  const restoreRecap=useCallback((index:number)=>{
    if(launchingRef.current||pending!==null)return;
    try{
      const value=readHistory()[index];
      if(!validRecapRequest(value)||value.document_id!==documentId||value.managed_world_id!==worldId)
        throw new Error("The saved Recap request is unavailable or belongs to another document/World.");
      localStorage.setItem(pendingKey,JSON.stringify(value));
      setPendingState({key:pendingKey,value});setError(null);
    }catch(reason){setError(reason instanceof Error?reason.message:"Could not restore the saved request.");}
  },[pending,pendingKey,readHistory,documentId,worldId]);

  const adoptDerivedRun = useCallback(async (receipt: BuildCorrectionReceipt, expectedDigest: string, isCurrent: () => boolean) => {
    const parent = run;
    const digest = (value: unknown) => typeof value === "string" && /^(?:sha256:)?[a-f0-9]{64}$/.test(value) ? value.replace(/^sha256:/, "") : null;
    if (!isCurrent() || !parent || !handoff || !sourceContentSha256 || receipt.schema !== (parent.source_domain==='recap'?'dmb_recap_evidence_correction_response_v1':'dmb_exact_run_evidence_correction_response_v1')
      || receipt.parentRunId !== parent.run_id || receipt.status !== "reviewable" || typeof receipt.runId !== "string" || !receipt.runId.trim() || receipt.runId === parent.run_id
      || !digest(expectedDigest) || digest(receipt.correctionDigest) !== digest(expectedDigest)
      || !digest(receipt.parentCandidateSha256) || !digest(receipt.candidateSha256) || !digest(receipt.correctionDigest)
      || digest(receipt.parentCandidateSha256) !== digest(parent.components?.candidate_graph?.sha256)) {
      throw new Error("The correction receipt does not match the selected source run.");
    }
    const status = await getExtractionRunStatus(receipt.runId);
    if (!isCurrent() || documentIdFromLocation() !== documentId || currentRunRef.current?.run_id !== parent.run_id) {
      throw new Error("The selected document or run changed. Reopen the original correction to recover it.");
    }
    const validation = validateExactRunIdentity({ selectedDocumentId: documentId, requestedRunId: receipt.runId,
      response: status, expectedDocumentRevision: handoff.document_revision, expectedContentSha256: sourceContentSha256 });
    if (!validation.ok || status.run.status !== "reviewable" || status.run.source_domain !== parent.source_domain || status.source_artifact_id !== parent.source_artifact_id
      || status.run.profile_id !== parent.profile_id || status.run.lineage?.parent_run_id !== parent.run_id
      || digest(String(status.run.lineage?.parent_candidate_sha256)) !== digest(receipt.parentCandidateSha256)
      || digest(status.run.components?.candidate_graph?.sha256) !== digest(receipt.candidateSha256)
      || digest(String(status.run.lineage?.correction_digest)) !== digest(receipt.correctionDigest)) {
      throw new Error("The corrected child run does not preserve this source and parent lineage.");
    }
    if(parent.source_domain==='recap'){
      if(quoteDigest(sourceContentSha256)!==quoteDigest(parent.components?.source_artifact?.sha256))throw new Error('The Recap source differs from its committed Build document.');
      assertRecapQuoteChild(parent,receipt as import('../api/types').RecapEvidenceCorrectionResponse,status.run);
    }
    return ()=>{
      if(!isCurrent()||documentIdFromLocation()!==documentId||currentRunRef.current?.run_id!==parent.run_id)throw new Error('The selected correction changed before adoption.');
      window.localStorage.setItem(`${RUN_STORAGE_PREFIX}${documentId}`,status.run.run_id);
      setRunIdInLocationForDocument(documentId,status.run.run_id);
      setRun(status.run);setHandoff(validation.handoff);setSourceContentSha256(status.source_content_sha256);setError(null);
    };
  }, [documentId, handoff, run, sourceContentSha256]);

  const adoptSemanticDecision = useCallback(async(receipt: RecapSemanticDecisionReceipt, isCurrent:()=>boolean)=>{
    const parent=run;
    if(!isCurrent()||!parent||!handoff||!sourceContentSha256||parent.run_id!==receipt.runId
      ||parent.source_domain!=='recap'||parent.lineage?.derivation!==RECAP_QUOTE_DERIVATION
      ||quoteDigest(parent.components?.candidate_graph?.sha256)!==receipt.candidateSha256
      ||quoteDigest((parent.lineage?.semantic_disposition as Record<string,unknown>|undefined)?.basis_sha256)!==receipt.basisSha256)throw new Error('The selected Recap changed before decision adoption.');
    const status=await getExtractionRunStatus(receipt.runId);
    if(!isCurrent()||documentIdFromLocation()!==documentId||currentRunRef.current?.run_id!==parent.run_id)throw new Error('The selected document or run changed. Recover the original review decision.');
    const validation=validateExactRunIdentity({selectedDocumentId:documentId,requestedRunId:receipt.runId,response:status,
      expectedDocumentRevision:handoff.document_revision,expectedContentSha256:sourceContentSha256});
    const decision=status.run.lineage?.semantic_disposition as Record<string,unknown>|undefined;
    if(!validation.ok||status.run.source_domain!=='recap'||status.run.status!=='reviewable'
      ||status.run.source_artifact_id!==parent.source_artifact_id||status.run.profile_id!==parent.profile_id
      ||status.run.campaign_id!==parent.campaign_id||status.run.session_id!==parent.session_id
      ||(status.run as ExtractionRunRecord & {revision?:unknown}).revision!==receipt.revision
      ||status.run.lineage?.derivation!==RECAP_QUOTE_DERIVATION
      ||quoteDigest(status.run.components?.candidate_graph?.sha256)!==receipt.candidateSha256
      ||!decision||decision.state!==receipt.state||decision.basis_sha256!==receipt.basisSha256
      ||decision.review_decision_ref!==receipt.reviewDecisionRef||decision.reviewer_id!==receipt.reviewerId||decision.decided_at!==receipt.decidedAt
      ||JSON.stringify(status.run.lineage?.world_campaign_ingest_context)!==JSON.stringify(parent.lineage?.world_campaign_ingest_context)
      ||['source_artifact','source_span_index'].some(key=>status.run.components?.[key]?.uri!==parent.components?.[key]?.uri
        ||quoteDigest(status.run.components?.[key]?.sha256)!==quoteDigest(parent.components?.[key]?.sha256)))throw new Error('The exact Recap decision could not be verified from its current run.');
    return ()=>{
      if(!isCurrent()||documentIdFromLocation()!==documentId||currentRunRef.current?.run_id!==parent.run_id)throw new Error('The selected Recap changed before adopting its decision.');
      setRun(status.run);setHandoff(validation.handoff);setSourceContentSha256(status.source_content_sha256);setError(null);
    };
  },[documentId,handoff,run,sourceContentSha256]);

  const canLaunch = Boolean(
    committedClean && !launching && document?.recap_session == null
    && currentAutomatic?.phase !== "pending" && pending === null && worldPending === null
  );
  const canRefresh = !launching;
  const canOpenGraphReview = Boolean(
    !launching
    && manualRun
    && run
    && handoff
    && run.status === "reviewable"
    && run.review_authority !== "automatic"
    && run.review_authority !== "unavailable"
    && (run.lineage?.build_launch as { automatic_recap?: boolean } | undefined)?.automatic_recap !== true,
  );

  let statusLabel = "No extraction run";
  const busyLabel = operation === "check" ? "Checking…"
    : operation === "retry" ? "Retrying…" : operation === "launch" ? "Extracting…" : undefined;
  const saved = pending ?? worldPending;
  const request = (manualRun?.lineage?.build_launch as {request?: {request_id?: string}} | undefined)?.request;
  const sameRequest = (validRecapRequest(saved) || validWorldbuildingRequest(saved))
    && request?.request_id === saved.request_id;
  const selectedRecap = Boolean(recap || document?.recap_session != null);
  const selectedCampaign = recap?.campaignId ?? document?.recap_campaign_id;
  const selectedSession = recap?.session ?? document?.recap_session;
  const previousRecap = run?.source_domain === "recap" && (!selectedRecap ||
    run.campaign_id !== selectedCampaign || run.session_id !== "session-" + selectedSession);
  if (operation === "check") statusLabel = "Checking saved request… No new extraction started.";
  else if (operation === "retry") statusLabel = "Retrying the original request…";
  else if (operation === "launch") statusLabel = "Launching extraction…";
  else if (checkingRun) statusLabel = "Checking existing run…";
  else if (saved !== null && (!sameRequest || error || !manualHandoff)) {
    const kind = pending !== null ? "Recap" : "Worldbuilding";
    statusLabel = kind + " outcome unknown." + (error ? "" : " Check the saved request before retrying.");
  }
  else if (!manualRun && currentAutomatic?.phase === "unavailable") {
    statusLabel = "Could not check automatic processing. Checking again shortly.";
  }
  else if (!manualRun && !routineLaunchAllowed && !currentAutomatic && documentRevision != null) {
    statusLabel = "Checking automatic processing…";
  }
  else if (!manualRun && currentAutomatic?.phase === "pending") {
    statusLabel = document?.recap_session == null ? "Automatic extraction in progress…" : "Processing recap…";
  } else if (!manualRun && currentAutomatic?.phase === "held") {
    statusLabel = "Some recap details need more evidence";
  } else if (!manualRun && currentAutomatic?.phase === "failed") {
    statusLabel = document?.recap_session == null ? "Automatic extraction failed" : "Automatic recap processing failed";
  } else if (!manualRun && currentAutomatic?.phase === "complete") {
    const automaticRecap = run?.source_domain === "recap";
    statusLabel = previousRecap ? "Previous recap complete. The current selection is separate."
      : automaticRecap ? "Recap processing complete"
      : selectedRecap ? "Worldbuilding complete. Recap processing is separate." : "Automatic extraction complete";
  }
  else if (run && !handoff && error) statusLabel = `Run ${run.run_id} · identity unresolved`;
  else if (run) {
    const kind = run.source_domain === "recap" ? "Recap" : "Worldbuilding";
    const historical = handoff?.document_revision !== documentRevision ||
      (run.source_domain === "recap") !== selectedRecap || previousRecap;
    const subject = historical ? "Previous " + kind + " run" : kind;
    switch (run.status) {
      case "prepared": statusLabel = subject + " prepared. Processing is unconfirmed."; break;
      case "incomplete": statusLabel = subject + " interrupted. Check the saved request."; break;
      case "failed": statusLabel = subject + " extraction failed."; break;
      case "reviewable": statusLabel = subject + " extraction complete." +
        (canOpenGraphReview ? " Ready for review." : ""); break;
      case "draft": case "extracted": case "validated":
        statusLabel = subject + " processing is unconfirmed. Refresh the run."; break;
      case "promoted": case "rejected": case "superseded": statusLabel = subject + " · " + run.status; break;
      default: statusLabel = subject + " status unknown. Refresh the run.";
    }
  }
  else if (!localCleanMatch) statusLabel = "Commit a clean matching source to enable extraction";
  else if (document?.content_status !== "committed") statusLabel = "Commit source to enable extraction";

  return {
    automaticComplete: currentAutomatic?.phase === "complete" && currentAutomatic.result !== undefined,
    routineLaunchAllowed,
    document,
    snapshot,
    run,
    handoff,
    sourceContentSha256,
    adoptDerivedRun, adoptSemanticDecision,
    statusLabel,
    busyLabel,
    error: error ?? (!manualRun && saved === null ? currentAutomatic?.problem ?? null : null),
    launching,
    pendingWorldbuilding:worldPending!==null, recoverWorldbuilding, setAsideWorldbuilding, restoreWorldbuilding, savedWorldbuildingRequests,
    pendingRecap:pending!==null, recoverRecap, savedRecapRequests, setAsideRecap, restoreRecap,
    canLaunch,
    canRefresh,
    canOpenGraphReview,
    refresh,
    launch,
  };
}
