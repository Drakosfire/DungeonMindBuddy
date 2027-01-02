import { deletionPath, deletionRequest } from "./worldDeletionContract";
import { guestBuildActive, guestBuildCsrf, guestBuildEpochCurrent, guestBuildRequestEpoch, markGuestBuildWorldStale } from "../guestWorld/guestBuildSession";
import type {
  WorldPlanGraphContextFailureV1,
} from "./types";
import { WORLD_GRAPH_REVISION_COMMITTED_EVENT } from "../worldGraph/worldGraphRevisionEvents";
import { shareInFlightRead, startReadWave } from "./inFlightReads";

export const AUTHORED_PAGE_SAVE_PATH = "/api/live/tiptap/markdown-write/page-save";
export const PLAN_EDITOR_SAVE_PATH = "/api/live/tiptap/markdown-write/plan-save";

const baseUrl = (import.meta.env.VITE_LIVE_API_BASE_URL as string | undefined) ?? "";
let nativeGraphAccessToken: string | null = null;
let nativeGraphCsrf: string | null = null;
let nativeGraphSessionRequest: Promise<string> | null = null;
let nativeGraphRevocationRequest: Promise<void> | null = null;
let nativeGraphSessionRevoked = false;
let nativeGraphSessionEpoch = 0;
let nativeGraphSessionRecovery: {
  fromEpoch: number;
  connectedEpoch: number | null;
  request: Promise<string>;
} | null = null;
export function getNativeGraphAccessGeneration(): number { return nativeGraphSessionEpoch; }

let hostedGraphSubject: string | null = null;
/** Ends old read acquisitions when the UI learns that account admission changed.
 * This is cancellation/presentation isolation, never server authorization. */
export function invalidateHostedGraphAccess(subject: string | null): void {
  if (hostedGraphSubject === subject) return;
  hostedGraphSubject = subject;
  nativeGraphSessionEpoch += 1;
  startReadWave();
}

export const NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT = "dmb:native-graph-access-token-changed";

function localGraphSessionTarget(): string {
  if (baseUrl) throw new LiveApiError("Local Graph sessions require the same-origin /api proxy.", 0);
  if (!isLoopbackApiDestination("/api/live/agent/local-session")) {
    throw new LiveApiError("Local Graph sessions require a loopback UI origin.", 0);
  }
  return "/api/live/agent/local-session";
}

async function graphSessionFetch(method: "GET" | "POST" | "DELETE", csrf?: string): Promise<Response> {
  return fetch(localGraphSessionTarget(), {
    method, credentials: "same-origin", redirect: "error", cache: "no-store",
    headers: csrf ? { "X-DMB-Graph-CSRF": csrf } : undefined,
  });
}

export async function ensureNativeGraphSession(): Promise<string> {
  if (nativeGraphSessionRevoked) throw new LiveApiError("Local Graph session was revoked. Reconnect explicitly.", 401);
  if (nativeGraphCsrf) return nativeGraphCsrf;
  if (!nativeGraphSessionRequest) {
    const epoch = nativeGraphSessionEpoch;
    const request = (async () => {
      let response = await graphSessionFetch("GET");
      if (response.status === 401) {
        if (epoch !== nativeGraphSessionEpoch || nativeGraphSessionRevoked) {
          throw new LiveApiError("Local Graph session changed. Reconnect explicitly.", 401);
        }
        response = await graphSessionFetch("POST");
      }
      if (!response.ok) throw new LiveApiError("Local Graph session is unavailable.", response.status);
      const body = await response.json() as { status?: unknown; csrf_token?: unknown };
      if (body.status !== "active" || typeof body.csrf_token !== "string" || !body.csrf_token) {
        throw new LiveApiError("Local Graph session response is invalid.", response.status);
      }
      if (epoch !== nativeGraphSessionEpoch || nativeGraphSessionRevoked) {
        throw new LiveApiError("Local Graph session changed. Reconnect explicitly.", 401);
      }
      nativeGraphCsrf = body.csrf_token;
      if (typeof window !== "undefined") window.dispatchEvent(new Event(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT));
      return body.csrf_token;
    })();
    nativeGraphSessionRequest = request;
    void request.then(
      () => { if (nativeGraphSessionRequest === request) nativeGraphSessionRequest = null; },
      () => { if (nativeGraphSessionRequest === request) nativeGraphSessionRequest = null; },
    );
  }
  return nativeGraphSessionRequest;
}

export async function connectNativeGraphSession(): Promise<string> {
  if (nativeGraphRevocationRequest) await nativeGraphRevocationRequest.catch(() => undefined);
  if (nativeGraphSessionRequest) await nativeGraphSessionRequest.catch(() => undefined);
  nativeGraphSessionEpoch += 1;
  startReadWave();
  nativeGraphCsrf = null;
  nativeGraphSessionRevoked = false;
  return ensureNativeGraphSession();
}

export function revokeNativeGraphSession(): Promise<void> {
  if (!nativeGraphRevocationRequest) {
    const cachedCsrf = nativeGraphCsrf;
    nativeGraphSessionEpoch += 1;
    startReadWave();
    nativeGraphSessionRevoked = true;
    nativeGraphCsrf = null;
    const request = (async () => {
      if (nativeGraphSessionRequest) await nativeGraphSessionRequest.catch(() => undefined);
      let csrf = cachedCsrf;
      if (!csrf) {
        const status = await graphSessionFetch("GET");
        if (!status.ok) throw new LiveApiError("Local Graph session could not be revoked.", status.status);
        const body = await status.json() as { csrf_token?: unknown };
        if (typeof body.csrf_token !== "string" || !body.csrf_token) {
          throw new LiveApiError("Local Graph session response is invalid.", status.status);
        }
        csrf = body.csrf_token;
      }
      const response = await graphSessionFetch("DELETE", csrf);
      if (!response.ok) throw new LiveApiError("Local Graph session could not be revoked.", response.status);
      if (typeof window !== "undefined") window.dispatchEvent(new Event(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT));
    })();
    nativeGraphRevocationRequest = request;
    void request.then(
      () => { if (nativeGraphRevocationRequest === request) nativeGraphRevocationRequest = null; },
      () => { if (nativeGraphRevocationRequest === request) nativeGraphRevocationRequest = null; },
    );
  }
  return nativeGraphRevocationRequest;
}

function blockStaleNativeGraphSession(status: number, usedCsrf: string | null, requestEpoch: number): void {
  if (!usedCsrf || requestEpoch !== nativeGraphSessionEpoch || (status !== 401 && status !== 403)) return;
  nativeGraphSessionEpoch += 1;
  startReadWave();
  nativeGraphCsrf = null;
  nativeGraphSessionRevoked = true;
  if (typeof window !== "undefined") window.dispatchEvent(new Event(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT));
}

/** Keep the local operator credential in this module's memory only. */
export function setNativeGraphAccessToken(token: string | null): void {
  const normalized = token?.trim() ?? "";
  const changed = normalized !== (nativeGraphAccessToken ?? "");
  nativeGraphAccessToken = normalized || null;
  if (changed) {
    nativeGraphSessionEpoch += 1;
    startReadWave();
  }
  if (!nativeGraphAccessToken) nativeGraphCsrf = null;
  if (changed && typeof window !== "undefined") {
    window.dispatchEvent(new Event(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT));
  }
}

function requestBodyRecord(body: BodyInit | null | undefined): Record<string, unknown> | null {
  if (typeof body !== "string") return null;
  try {
    const parsed: unknown = JSON.parse(body);
    return typeof parsed === "object" && parsed !== null && !Array.isArray(parsed)
      ? parsed as Record<string, unknown>
      : null;
  } catch {
    return null;
  }
}

function isRecapSelectionContextPath(pathname: string): boolean {
  return /^\/api\/live\/extract-promote\/runs\/[^/]+\/selection-context$/.test(pathname);
}

function isNativeRecapContextBody(body: Record<string, unknown> | null): boolean {
  if (!body) return false;
  const nonblank = (value: unknown) => typeof value === "string" && Boolean(value.trim());
  return [body.managed_world_id, body.campaign_id, body.run_id, body.source_artifact_id].every(nonblank)
    && typeof body.session_id === "string" && /^session-[1-9]\d*$/.test(body.session_id)
    && Number.isSafeInteger(body.expected_run_revision) && Number(body.expected_run_revision) > 0
    && typeof body.source_revision_id === "string"
    && /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(body.source_revision_id)
    && [body.source_sha256, body.candidate_sha256].every(value => typeof value === "string" && /^[a-f0-9]{64}$/.test(value));
}

function isNativeEvidenceExtensionBody(body: Record<string, unknown> | null): boolean {
  if (!body) return false;
  const nonblank = (value: unknown) => typeof value === "string" && Boolean(value.trim());
  return [body.managed_world_id, body.extension_id, body.original_admission_id,
    body.source_artifact_id, body.source_revision_id, body.expected_parent_revision_id].every(nonblank)
    && typeof body.expected_body_sha256 === "string" && /^[a-f0-9]{64}$/.test(body.expected_body_sha256)
    && Number.isSafeInteger(body.expected_source_authority_epoch) && Number(body.expected_source_authority_epoch) > 0
    && typeof body.created_at === "string" && Number.isFinite(Date.parse(body.created_at))
    && /(?:Z|[+-]\d\d:\d\d)$/.test(body.created_at)
    && Array.isArray(body.spans) && body.spans.length > 0
    && body.spans.every(span => isRecord(span) && nonblank(span.client_ref)
      && ["support", "contradiction", "context"].includes(String(span.evidence_role))
      && Number.isSafeInteger(span.start_byte) && Number(span.start_byte) >= 0
      && Number.isSafeInteger(span.end_byte) && Number(span.end_byte) > Number(span.start_byte)
      && typeof span.expected_slice_sha256 === "string" && /^[a-f0-9]{64}$/.test(span.expected_slice_sha256));
}

// Dedicated exact native-manual/profile transport regions; no legacy fallback.
function isNativeManualTransport(path: string, body: Record<string, unknown> | null): boolean {
  if (!body) return false;
  const nonblank = (v: unknown) => typeof v === "string" && !!v.trim();
  const id = (v: unknown) => typeof v === "string" && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(v);
  const pos = (v: unknown) => Number.isSafeInteger(v) && Number(v) > 0;
  const hash = (v: unknown) => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
  const source = (v: unknown) => isRecord(v) && nonblank(v.managedWorldId) && nonblank(v.nativeWorldId)
    && pos(v.bindingVersion) && id(v.documentId) && pos(v.documentRevision) && hash(v.bodySha256)
    && id(v.runId) && pos(v.runRevision) && nonblank(v.appSourceArtifactId) && id(v.appSourceRevisionId) && hash(v.spanIndexSha256);
  if (path === "/api/live/graph-authoring/native-manual/context") return body.schema === "dmb_native_manual_context_v1"
    && nonblank(body.managedWorldId) && id(body.documentId) && pos(body.documentRevision) && hash(body.bodySha256)
    && id(body.runId) && pos(body.runRevision);
  if (path === "/api/live/graph-authoring/native-manual/prepare") return body.schema === "dmb_native_manual_prepare_v1"
    && source(body.source) && id(body.operationId) && typeof body.createdAt === "string" && Number.isFinite(Date.parse(body.createdAt))
    && nonblank(body.expectedParentRevisionId) && Number.isSafeInteger(body.expectedSourceAuthorityEpoch) && Number(body.expectedSourceAuthorityEpoch) >= 0
    && isRecord(body.witness) && isRecord(body.operation) && ["object", "relationship"].includes(String(body.operation.kind));
  if (path === "/api/live/graph-authoring/native-manual/confirm") return body.schema === "dmb_native_manual_confirm_v1"
    && isRecord(body.plan) && body.plan.schema === "dmb_native_manual_plan_v1" && nonblank(body.plan.token)
    && isRecord(body.plan.review) && isRecord(body.plan.review.source) && source(body.plan.review.source) && isRecord(body.plan.publication)
    && body.plan.publication.space_id === body.plan.review.source.nativeWorldId
    && body.plan.publication.publication_id === body.plan.review.operationId;
  if (path === "/api/live/graph-authoring/native-profile-transition/prepare") return body.schema === "dmb_native_profile_transition_prepare_v1"
    && nonblank(body.managedWorldId) && nonblank(body.expectedNativeWorldId) && pos(body.expectedBindingVersion)
    && nonblank(body.expectedParentRevisionId) && nonblank(body.publicationId);
  if (path === "/api/live/graph-authoring/native-profile-transition/confirm") return body.schema === "dmb_native_profile_transition_confirm_v1"
    && isRecord(body.plan) && body.plan.schema === "dmb_native_profile_transition_plan_v1" && nonblank(body.plan.token)
    && nonblank(body.plan.managedWorldId) && nonblank(body.plan.nativeWorldId) && pos(body.plan.bindingVersion)
    && isRecord(body.plan.request) && body.plan.request.space_id === body.plan.nativeWorldId
    && nonblank(body.plan.request.publication_id) && nonblank(body.plan.request.expected_parent_revision_id);
  return false;
}

const mediaAssetPath = /^\/api\/live\/media\/images\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
const mediaVersion = /^"[0-9T:.+Z-]{19,40}\/(staged|ready)"$/;
const mediaImportPath = /^\/api\/live\/media\/images\/worlds\/[a-z][a-z0-9_-]{0,62}\/import(?:-map)?$/;
const graphDepictionsPath = /^\/api\/live\/graph-authoring\/worlds\/[a-z][a-z0-9_-]{0,62}\/graph-depictions$/;

function isGraphDepictionBody(body: ReturnType<typeof requestBodyRecord>) {
  return !!body && Object.keys(body).every(key =>
    ["entity_id", "campaign_id", "expected_revision_id", "asset_id", "previous_asset_id"].includes(key))
    && typeof body.entity_id === "string" && typeof body.expected_revision_id === "string"
    && (typeof body.asset_id === "string" || typeof body.previous_asset_id === "string");
}

const playersPath = /^\/api\/live\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/players(\/source|\/extract)?$/;

const creativeDecisionsPath = /^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/conversations\/creative-decisions(?:\/([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}))?$/;
const directionPath = /^\/api\/live\/worlds\/[a-z][a-z0-9_-]{0,62}\/creative-direction(\/(?:history|draft))?$/;
const looseEndsPath = /^\/api\/live\/worlds\/[a-z][a-z0-9_-]{0,62}\/loose-ends(?:\/([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}))?$/;

const looseEndScenePinsPath = /^\/api\/live\/worlds\/[a-z][a-z0-9_-]{0,62}\/loose-ends\/scene-pins\/(?:prep|run)\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/scene%3A[a-z0-9][a-z0-9._-]{0,127}(?:\/(ideas)(?:\/([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}))?)?$/;

const looseEndOpportunitiesPath = /^\/api\/live\/worlds\/[a-z][a-z0-9_-]{0,62}\/loose-ends\/opportunities$/;

const looseEndHistoryPath = /^\/api\/live\/worlds\/[a-z][a-z0-9_-]{0,62}\/loose-ends\/history\/(catalog|review|latest|scans|scans\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}(?:\/advance)?)$/;

const looseEndRecapReviewPath = /^\/api\/live\/worlds\/[a-z][a-z0-9_-]{0,62}\/loose-ends\/recaps\/(reviews|setting|reviews\/[1-9][0-9]*\/retry|reviews\/[1-9][0-9]*\/versions\/[1-9][0-9]*\/suggestions\/[1-9][0-9]*)$/;

const traceExportPath = /^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/conversation\/turns\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/context-trace\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/export$/;

const searchPublicationPath = /^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/search-publication$/;

function requiresNativeGraphAuthorization(path: string, body: BodyInit | null | undefined): boolean {
  const pathname = path.split("?", 1)[0];
  if (path === AUTHORED_PAGE_SAVE_PATH) return true;
  if (traceExportPath.test(path) || searchPublicationPath.test(pathname)) return true;
  if (directionPath.test(path) || playersPath.test(pathname) || looseEndsPath.test(path) || looseEndScenePinsPath.test(path)
      || looseEndHistoryPath.test(path) || looseEndOpportunitiesPath.test(path)
      || looseEndRecapReviewPath.test(path)) return true;
  if (mediaImportPath.test(path)) return body instanceof Blob;
  if (graphDepictionsPath.test(path)) return isGraphDepictionBody(requestBodyRecord(body));
  if (/^\/api\/live\/graph-authoring\/(?:native-manual|native-profile-transition)\/(?:context|prepare|confirm)$/.test(path)) {
    return isNativeManualTransport(path, requestBodyRecord(body));
  }
  if ([
    "/api/live/native-graph-inspection/complete-object",
    "/api/live/native-graph-inspection/authoring-identities",
    "/api/live/native-source-inspection/published-recap/objects",
    "/api/live/native-source-inspection/published-recap",
    "/api/live/native-graph-explorer/graph",
    "/api/live/native-graph-explorer/create-context",
    "/api/live/native-graph-explorer/find",
    "/api/live/native-graph-explorer/recent-connections",
    "/api/live/native-graph-explorer/paths",
    "/api/live/native-graph-explorer/mentions/search",
    "/api/live/native-graph-explorer/prepare",
    "/api/live/native-graph-explorer/confirm",
    "/api/live/native-graph-explorer/operations/read",
  ].includes(pathname)) return true;
  if (/^\/api\/live\/worlds\/[^/]+\/pdf-adventure-events\/(?:prepare|confirm)$/.test(pathname)) return true;
  if (/^\/api\/live\/threat-drafts\/[^/]+\/saved-statblock$/.test(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/build-source-withdrawals$/.test(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/build-pdf-sources(?:\/(?:open|region:validate|ocr|review|statblock-reviews|statblock:validate))?$/.test(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/build-pdf-sources\/statblock-reviews\/[^/]+(?:\/validate|\/from-regions|\/creature-draft|\/(?:accept|append)\/[^/]+)?$/.test(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/build-pdf-sources\/statblock-reviews\/[^/]+\/publication(?:\/statblock)?$/.test(pathname)) return true;
  if ([
    "/api/live/graph-authoring/document-relationship/request",
    "/api/live/graph-authoring/document-relationship/native-prepare",
    "/api/live/graph-authoring/document-relationship/native-confirm",
  ].includes(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/draft-reply$/.test(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/lore-pages\/(?:review|confirm)$/.test(pathname)) return true;
  if (creativeDecisionsPath.test(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversations\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/work-plans\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}(?:\/continue)?$/i.test(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversations\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/turns\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/undo$/i.test(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversations\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/turns\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/variant-approval$/i.test(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversations\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/drafts\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}(?:\/variant-reviews\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}(?:\/(?:confirm|saved(?:\/portrait)?))?)?$/i.test(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversations\/(?:active\/messages|turn-outcome)$/.test(pathname)) return true;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversations(?:\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/(?:name|turns|messages|resume|archive|trash|restore|delete))?$/i.test(pathname)) return true;
  if (/^\/api\/live\/connected-pages\/(?:prepare|confirm|[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12})$/i.test(pathname)) return true;
  if (/^\/api\/live\/world-plan-edit\/actions\/[^/]+\/terminal-diagnostic$/.test(pathname)) return true;
  if (/^\/api\/live\/world-plan-edit\/actions\/[^/]+\/prompts(?:\/[^/]+)?$/.test(pathname)) return true;
  if (/^\/api\/live\/rules\/worlds\/[^/]+\/ask$/.test(pathname)) return true;
  if (/^\/api\/live\/rules\/(?:catalog|books|query|passages\/[a-f0-9]{64})$/.test(pathname)) return true;
  if (pathname.startsWith("/api/live/media/images/")) return true;
  if (pathname.startsWith("/api/live/world-workspace/")) return true;
  if (pathname.startsWith("/api/live/combat/encounters")) return true;
  if (pathname.startsWith("/api/live/combat/run-encounters/")) return true;
  if (/^\/api\/live\/world-play-runs\/v2\/(?:preparation|[^/]+\/creation(?::cancel)?)$/.test(pathname)) return true;
  if (/^\/api\/live\/world-play-runs\/v2\/[^/]+$/.test(pathname) && requestBodyRecord(body)?.schema_version === "dmb_world_session_create_v1") return true;
  if (/^\/api\/live\/combat\/scene-templates(?:\/|$)/.test(pathname)) return true;
  if (pathname.startsWith("/api/live/world-mechanics/associations")) return true;
  if (/^\/api\/live\/threat-drafts\/[^/]+\/native-creature(?:\/(?:prepare|confirm))?$/.test(pathname)) return true;
  if (/^\/api\/live\/threat-drafts\/[^/]+\/mechanics-(?:revisions(?:\/[^/]+)?|revision-operations\/[^/]+(?::recover)?)$/.test(pathname)) return true;
  if (pathname.startsWith("/api/live/world-session-evidence")) return true;
  if (/^\/api\/live\/world-play-runs\/v2\/[^/]+\/prepared-tables(?:\/receipts|\/commands\/[^/]+)?$/.test(pathname)) return true;
  if (pathname === "/api/live/recap-ingest" || pathname === "/api/live/recap-name-review" || isRecapSelectionContextPath(pathname)) return true;
  if (pathname === "/api/live/extract-promote/native-prepare" || pathname === "/api/live/extract-promote/native-confirm"
      || pathname === "/api/live/extract-promote/native-worldbuilding-context"
      || pathname === "/api/live/extract-promote/native-recap-context"
      || pathname === "/api/live/source-statements/extend-evidence") return true;
  if (/^\/api\/live\/world-play-runs\/v2\/[^/]+\/review(?:\/commands\/[^/]+)?$/.test(pathname)) return true;
  if (/^\/api\/live\/world-play-runs\/v2\/[^/]+\/content(?:\/revisions\/\d+|\/commands\/[^/]+|\/proposals(?:\/[^/]+)?)?$/.test(pathname)) return true;
  if (pathname === "/api/live/graph-preview/document-processing") return true;
  if (/^\/api\/live\/graph-preview\/build-(?:recap|worldbuilding)-launches(?:\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12})?$/i.test(pathname)) return true;
  if (pathname === "/api/live/graph-preview/document-receipts" || pathname === "/api/live/graph-preview/document-findings") return true;
  if (pathname === "/api/live/graph-preview/extraction-runs") return true;
  if (/^\/api\/live\/graph-preview\/extraction-runs\/[^/]+\/usage$/.test(pathname)) return true;
  if (/^\/api\/live\/graph-preview\/extraction-runs\/[^/]+\/recap-inspection$/.test(pathname)) return true;
  if (/^\/api\/live\/graph-preview\/extraction-runs\/[^/]+\/(?:candidate-projection|recap-projection)$/.test(pathname)) return true;
  if (/^\/api\/live\/extract-promote\/worldbuilding\/(?:capabilities|prepare|confirm)$/.test(pathname)) return true;
  if (/^\/api\/live\/extract-promote\/worldbuilding\/first-world\/(?:prepare|confirm)$/.test(pathname)) return true;
  if (/^\/api\/live\/extract-promote\/runs\/[^/]+\/(?:recap-evidence-corrections|semantic-disposition)$/.test(pathname)) return true;
  if (/^\/api\/live\/threat-drafts\/[^/]+\/publication-operations\/[^/]+\/identity-candidates\/prepare$/.test(pathname)) {
    return true;
  }
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversation(?:\/new|\/commands\/[^/]+(?:\/resolve|\/resolutions\/[^/]+)?)?$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/(?:conversation\/turns|plan-proposals)\/[^/]+\/graph-evidence$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/context-trace(?:\/[^/]+\/prompt\/[^/]+)?$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversations\/[^/]+\/turns\/[^/]+\/discussion-retry-input$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/context-trace\/[^/]+\/source-passages\/[^/]+$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/context-trace\/[^/]+\/(?:identities|(?:native-)?steps\/\d+\/assertion)$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/context-trace\/prompts$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/rules-passages\/[a-f0-9-]+$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/source-passages\/\d+$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/(?:native-source-sections|native-source-clauses|native-body-excerpts)\/\d+$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/connected-page-origin$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/related-pages\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/(?:saved-sections|session-records)\/\d+\/[a-f0-9-]+$/i.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/build-proposals(?:\/[^/]+(?:\/(?:prompt|inserted|review))?)?$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/build-image-moves\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/review$/i.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/plan-proposals\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/review$/i.test(pathname)
    || pathname === "/api/live/agent/turn"
    || pathname === "/api/live/native-source-inspection/coverage"
    || pathname === "/api/live/native-source-inspection/document"
    || /^\/api\/live\/native-(?:graph|source)-inspection\/(?:catalog|read)$/.test(pathname)
    || pathname === "/api/live/world-graph/projection"
    || pathname === "/api/live/world-graph/managed-projection"
    || pathname === "/api/live/world-graph/recap-projection"
    || pathname.startsWith("/api/live/world-graph/retrieval/")
    || pathname === "/api/live/threats/query-hydration") return true;

  const payload = requestBodyRecord(body);
  if (/^\/api\/live\/tiptap\/markdown-write\/(prepare|commit|plan-save)$/.test(pathname)
    && typeof payload?.markdown === 'string' && payload.markdown.includes('dmb-media:')) return true;
  return false;
}

function isLoopbackApiDestination(requestUrl: string): boolean {
  let destination: URL;
  try {
    const pageUrl = typeof window === "undefined" ? undefined : window.location.href;
    destination = pageUrl ? new URL(requestUrl, pageUrl) : new URL(requestUrl);
  } catch {
    return false;
  }

  if (destination.protocol !== "http:" && destination.protocol !== "https:") return false;
  const hostname = destination.hostname.replace(/^\[|\]$/g, "").toLowerCase();
  return hostname === "localhost" || hostname === "127.0.0.1" || hostname === "::1";
}

export function usesLoopbackLiveApi(): boolean {
  return isLoopbackApiDestination(`${baseUrl}/api/live`);
}

const HOSTED_EXPLORER_PATHS = new Set([
  "/api/live/native-graph-explorer/graph",
  "/api/live/native-graph-explorer/create-context",
  "/api/live/native-graph-explorer/find",
  "/api/live/native-graph-explorer/recent-connections",
  "/api/live/native-graph-explorer/paths",
  "/api/live/native-graph-explorer/mentions/search",
  "/api/live/native-graph-explorer/prepare",
  "/api/live/native-graph-explorer/confirm",
  "/api/live/native-graph-explorer/operations/read",
]);

const HOSTED_WORLD_LOOKUP_PATH = "/api/live/world-containers/lookup";
export function hostedWorldLookupPath(worldId: string): string {
  return HOSTED_WORLD_LOOKUP_PATH + "?" + new URLSearchParams({ managed_world_id: worldId });
}

export const HOSTED_WORLD_GRAPH_INITIALIZE_PATH = "/api/live/world-containers/initialize-graph";

const HOSTED_PDF_UPLOAD_PATH = /^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/build-pdf-sources\?admission_id=[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;

function isHostedRecapAdmission(body: Record<string, unknown> | null): boolean {
  if (!body || typeof body.managed_world_id !== "string" || !body.managed_world_id.trim()
      || typeof body.campaign_id !== "string" || !body.campaign_id.trim()
      || typeof body.session !== "number" || !Number.isSafeInteger(body.session) || body.session < 1) return false;
  const scope = ["managed_world_id", "campaign_id", "session", "operation"];
  const exact = (record: Record<string, unknown>, keys: string[]) =>
    Object.keys(record).length === keys.length && keys.every(key => Object.hasOwn(record, key));
  if (body.operation === "inspect_status") {
    return exact(body, [...scope, "native_recap_run_id"]) && typeof body.native_recap_run_id === "string";
  }
  if (body.operation !== "build_graph_preview_bundle" || body.include_graph_extraction !== false) return false;
  const source = body.native_recap_source;
  const resume = body.native_recap_resume;
  return (isRecord(source) && exact(body, [...scope, "include_graph_extraction", "native_recap_source"])
      && exact(source, ["source_artifact_id", "source_revision_id", "content_sha256"])
      && Object.values(source).every(value => typeof value === "string"))
    || (isRecord(resume) && exact(body, [...scope, "include_graph_extraction", "native_recap_resume"])
      && exact(resume, ["run_id", "expected_run_revision", "command_sha256"])
      && typeof resume.run_id === "string" && typeof resume.expected_run_revision === "number"
      && (resume.command_sha256 === null || typeof resume.command_sha256 === "string"));
}

function isRecapReviewRequest(path: string, init?: RequestInit): boolean {
  const method = (init?.method ?? "GET").toUpperCase();
  const recapReview = looseEndRecapReviewPath.exec(path);
  if (!recapReview) return false;
  const operation = recapReview[1];
  const exact = (record: Record<string, unknown>, keys: string[]) =>
    Object.keys(record).length === keys.length && keys.every(key => Object.hasOwn(record, key));
  if (operation === "reviews") return method === "GET" && init?.body == null;
  if (method !== "POST") return false;
  const body = requestBodyRecord(init?.body);
  if (operation === "setting") return !!body && exact(body, ["enabled"]) && typeof body.enabled === "boolean";
  if (operation.endsWith("/retry")) return init?.body == null;
  if (!body || typeof body.reason !== "string") return false;
  if (body.action === "dismiss") return exact(body, ["action", "reason"]);
  if (body.action === "link") return exact(body, ["action", "thread_id", "version", "reason"])
    && typeof body.thread_id === "string" && typeof body.version === "number";
  return body.action === "track" && exact(body, ["action", "title", "description", "actors", "scope_label", "reason"])
    && [body.title, body.description, body.actors, body.scope_label].every(value => typeof value === "string");
}

function isLooseEndHistoryRequest(operation: string, init?: RequestInit): boolean {
  const method = (init?.method ?? "GET").toUpperCase();
  if (operation.endsWith("/advance")) return method === "POST" && init?.body == null;
  if (operation === "catalog" || operation === "latest" || operation.startsWith("scans/")) {
    return method === "GET" && init?.body == null;
  }
  const body = requestBodyRecord(init?.body);
  return method === "POST" && (operation === "review" ? Array.isArray(body?.campaigns)
    : typeof body?.review_digest === "string" && typeof body.scan_id === "string");
}

function isHostedGraphRequest(path: string, init?: RequestInit): boolean {
  const method = (init?.method ?? "GET").toUpperCase();
  if (traceExportPath.test(path) || searchPublicationPath.test(path)) return method === "GET" && init?.body == null;
  const [base] = path.split("?", 1);
  if (base === "/api/live/workspace-documents/pages/cited-recap") {
    return method === "GET" && init?.body == null && /^\?world_id=[a-z0-9_-]+&source=srev%3A[a-f0-9]{64}&digest=[a-f0-9]{64}$/.test(path.slice(base.length));
  }
  if (looseEndRecapReviewPath.test(path)) return isRecapReviewRequest(path, init);
  const looseEndHistory = looseEndHistoryPath.exec(path);
  if (looseEndHistory) return isLooseEndHistoryRequest(looseEndHistory[1], init);
  if (looseEndOpportunitiesPath.test(path)) {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.focus === "string"
      && (body.scene === null || isRecord(body.scene));
  }
  const scenePins = looseEndScenePinsPath.exec(path);
  if (scenePins) {
    if (scenePins[2]) return method === "DELETE" && init?.body == null;
    if (scenePins[1]) {
      const body = requestBodyRecord(init?.body);
      return method === "GET" && init?.body == null
        || method === "POST" && typeof body?.cue_id === "string"
          && typeof body.title === "string" && typeof body.cue === "string";
    }
    return method === "GET" && init?.body == null
      || method === "POST" && typeof requestBodyRecord(init?.body)?.pinned === "boolean";
  }
  const direction = directionPath.exec(path);
  if (direction) {
    if (method === "GET") return direction[1] !== "/draft" && init?.body == null;
    const body = requestBodyRecord(init?.body);
    if (direction[1] === "/draft") return method === "POST" && !!body
      && Object.keys(body).every(key => ["question","markdown","answers","history","example"].includes(key))
      && typeof body.question === "string" && typeof body.markdown === "string" && Array.isArray(body.history)
      && !!body.answers && typeof body.answers === "object";
    return method === "POST" && !direction[1] && !!body
      && Object.keys(body).every(key => ["expected_revision","markdown","enabled","restore"].includes(key))
      && Number.isSafeInteger(body.expected_revision) && typeof body.markdown === "string"
      && typeof body.enabled === "boolean" && (body.restore == null || typeof body.restore === "string");
  }
  const looseEnds = looseEndsPath.exec(path);
  if (looseEnds) {
    return method === "GET" && init?.body == null
      || method === "POST" && !looseEnds[1] && typeof requestBodyRecord(init?.body)?.action === "string";
  }
  const players = playersPath.exec(base);
  if (players) {
    if (players[1] === "/extract" && method === "POST" && path === base + "?trace=true") {
      return init?.body instanceof Blob && new Headers(init.headers).get("Content-Type") === "application/pdf";
    }
    if (method === "POST" && path === base) {
      return players[1] === "/extract" ? init?.body instanceof Blob
        : !players[1] && (init?.body instanceof Blob
          ? init.body.type === "application/vnd.dungeonmind.player-sheet" && init.body.size > 0
            && new Headers(init.headers).get("Content-Type") === init.body.type
          : typeof init?.body === "string" && !!requestBodyRecord(init.body));
    }
    if (method !== "GET" || init?.body != null || players[1] === "/extract") return false;
    if (path === base) return !players[1];
    const params = new URLSearchParams(path.slice(base.length + 1));
    if (!players[1] && path === base + "?view=sheets") return true;
    const pc = params.get("pc_id");
    const rev = params.get("revision");
    if (!pc || pc.length > 256 || /\s/.test(pc)) return false;
    const exact = new URLSearchParams({pc_id:pc});
    if (!players[1] && params.get("view") === "sheets") exact.set("view","sheets");
    if (players[1]) {
      if (!rev || !/^[1-9][0-9]*$/.test(rev)) return false;
      exact.set("revision", rev);
    }
    return path === base + "?" + exact.toString();
  }
  if (path === "/api/live/recap-ingest") {
    return method === "POST" && isHostedRecapAdmission(requestBodyRecord(init?.body));
  }
  if (path.startsWith("/api/live/graph-authoring/native-manual") || path.startsWith("/api/live/graph-authoring/native-profile-transition")) {
    return method === "POST" && isNativeManualTransport(path, requestBodyRecord(init?.body));
  }
  if (path === AUTHORED_PAGE_SAVE_PATH) {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.document_id === "string" && Boolean(body.document_id)
      && typeof body.world_id === "string" && Boolean(body.world_id) && typeof body.markdown === "string"
      && Number.isSafeInteger(body.expected_revision)
      && (body.expected_working_copy_revision === null || Number.isSafeInteger(body.expected_working_copy_revision));
  }
  if (path === PLAN_EDITOR_SAVE_PATH) {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.document_id === "string" && Boolean(body.document_id)
      && typeof body.world_id === "string" && Boolean(body.world_id)
      && typeof body.title === "string" && Boolean(body.title.trim())
      && typeof body.markdown === "string" && Number.isSafeInteger(body.expected_revision);
  }
  if (path === "/api/live/tiptap/markdown-write/prepare" || path === "/api/live/tiptap/markdown-write/commit") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.document_id === "string" && Boolean(body.document_id)
      && typeof body.markdown === "string" && body.markdown.includes("dmb-media:");
  }
  if (isRecapSelectionContextPath(path)) {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.expected_world_id === "string" && Boolean(body.expected_world_id);
  }
  const recapCorrection = /^\/api\/live\/extract-promote\/runs\/[^/?#%]+\/recap-evidence-corrections\?managed_world_id=([a-z][a-z0-9_-]{0,62})$/.exec(path);
  if (recapCorrection) return method === "POST" && requestBodyRecord(init?.body) !== null;
  if (mediaImportPath.test(path)) return method === "POST" && init?.body instanceof Blob;
  if (graphDepictionsPath.test(path)) return method === "POST" && isGraphDepictionBody(requestBodyRecord(init?.body));
  const imageLibrary = "/api/live/media/images/library?";
  if (path.startsWith(imageLibrary)) {
    const query = new URLSearchParams(path.slice(imageLibrary.length));
    const keys = [...query.keys()];
    return method === "GET" && init?.body == null && !!query.get("world_id")
      && keys.every(key => ["world_id", "before_time", "before_id"].includes(key))
      && keys.every(key => query.getAll(key).length === 1)
      && query.has("before_time") === query.has("before_id");
  }
  if (mediaAssetPath.test(path)) {
    return init?.body == null && (method === "GET" || (method === "DELETE"
      && mediaVersion.test(new Headers(init?.headers).get("If-Match") ?? "")));
  }
  if (/^\/api\/live\/extract-promote\/runs\/[^/?#%]+\/semantic-disposition\?managed_world_id=[a-z][a-z0-9_-]{0,62}$/.test(path)) {
    return method === "POST" && requestBodyRecord(init?.body) !== null;
  }
  if (path === "/api/live/extract-promote/native-prepare" || path === "/api/live/extract-promote/native-confirm") {
    const body = requestBodyRecord(init?.body);
    const review = path.endsWith("/native-confirm") && isRecord(body?.envelope) ? body.envelope.review : body;
    return method === "POST" && isRecord(review) && typeof review.managed_world_id === "string"
      && Boolean(review.managed_world_id) && typeof review.run_id === "string" && Boolean(review.run_id);
  }
  if (path === "/api/live/extract-promote/worldbuilding/first-world/prepare") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && (body?.schema === "dmb_first_world_graph_prepare_request_v1"
      || body?.schema === "dmb_native_first_world_prepare_request_v1")
      && typeof body.runId === "string" && Boolean(body.runId.trim())
      && Array.isArray(body.decisions) && body.decisions.length > 0;
  }
  if (path === "/api/live/extract-promote/worldbuilding/first-world/confirm") {
    const body = requestBodyRecord(init?.body);
    if (method !== "POST" || !isRecord(body?.plan)) return false;
    if (body.schema === "dmb_native_first_world_confirm_request_v1") {
      return body.plan.schema === "dmb_native_first_world_plan_v1"
        && typeof body.plan.token === "string" && Boolean(body.plan.token.trim());
    }
    return body.schema === "dmb_first_world_graph_confirm_request_v1"
      && typeof body.plan.runId === "string" && Boolean(body.plan.runId.trim());
  }
  if (path === "/api/live/extract-promote/worldbuilding/prepare"
    || path === "/api/live/extract-promote/worldbuilding/confirm") {
    const body = requestBodyRecord(init?.body);
    const plan = path.endsWith("/confirm") ? body?.plan : body;
    return method === "POST" && isRecord(plan) && typeof plan.runId === "string" && Boolean(plan.runId);
  }
  if (path === "/api/live/extract-promote/native-recap-context") {
    return method === "POST" && isNativeRecapContextBody(requestBodyRecord(init?.body));
  }
  if (path === "/api/live/source-statements/extend-evidence") {
    return method === "POST" && isNativeEvidenceExtensionBody(requestBodyRecord(init?.body));
  }
  if (path === "/api/live/extract-promote/native-worldbuilding-context") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.managed_world_id === "string" && Boolean(body.managed_world_id)
      && typeof body.run_id === "string" && typeof body.source_artifact_id === "string"
      && typeof body.source_sha256 === "string";
  }
  const playableCollection = /^\/api\/live\/workspace-documents\/world-plans(?:\?|$)/.exec(path);
  if (playableCollection) {
    const prefix = playableCollection[0];
    if (prefix.endsWith("?")) {
      const worldId = new URLSearchParams(path.slice(prefix.length)).get("world_id");
      return method === "GET" && init?.body == null && !!worldId
        && path === prefix + new URLSearchParams({ world_id: worldId });
    }
    const body = requestBodyRecord(init?.body);
    return method === "POST" && body?.schema_version === "dmb_workspace_document_create_v2"
      && body.scope_mode === "world" && typeof body.world_id === "string"
      && Boolean(body.world_id) && typeof body.title === "string";
  }
  if (/^\/api\/live\/graph-preview\/extraction-runs\/(?:[a-z0-9:_-]|%3A)+(?:\/build-context)?$/i.test(path)
    || /^\/api\/live\/extract-promote\/runs\/(?:[a-z0-9:_-]|%3A)+\/(?:review-package|frozen-source-spans)$/i.test(path)) {
    return method === "GET" && init?.body == null;
  }
  if (/^\/api\/live\/extract-promote\/runs\/[a-z0-9_-]+\/evidence-corrections$/i.test(path)) {
    return method === "POST" && requestBodyRecord(init?.body) !== null;
  }
  if (path === "/api/live/threats/query-hydration") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && body?.scopeMode === "world" && body.campaignId === null
      && typeof body.worldId === "string" && Boolean(body.worldId)
      && typeof body.revisionPin === "string" && Boolean(body.revisionPin);
  }
  if (path === "/api/live/recap-name-review") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && body?.operation === "generate_recap_memory"
      && typeof body.managed_world_id === "string" && Boolean(body.managed_world_id.trim())
      && typeof body.raw_text === "string" && Boolean(body.raw_text.trim());
  }
  const resolution = /^\/api\/live\/agent\/worlds\/([a-z0-9][a-z0-9_-]{0,62})\/conversation\/commands\/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\/(resolve|resolutions\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})(?:\?([^#]+))?$/.exec(path);
  if (resolution) {
    if (resolution[3] === "resolve") {
      const command = requestBodyRecord(init?.body)?.original_command;
      return method === "POST" && !resolution[4] && isRecord(command)
        && command.world_id === resolution[1] && command.command_id === resolution[2];
    }
    if (method !== "GET" || init?.body != null || !resolution[4]) return false;
    const selectors = new URLSearchParams(resolution[4]);
    const expected = ["original_pointer_revision", "original_active_conversation_id",
      "current_pointer_revision", "current_active_conversation_id"];
    return selectors.size === expected.length && expected.every(key => selectors.getAll(key).length === 1 && !!selectors.get(key));
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?#]+\/build-proposals\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\/review$/.test(path)) {
    return (method === "GET" && init?.body == null)
      || (method === "POST" && isRecord(requestBodyRecord(init?.body)));
  }
  if (/^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/build-image-moves\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/review$/i.test(path)) {
    if (method === "GET") return init?.body == null;
    const command = requestBodyRecord(init?.body);
    if (method !== "POST" || typeof command?.claim_id !== "string"
      || !/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(command.claim_id)) return false;
    return command.operation === "confirm" && Object.keys(command).length === 2
      || command.operation === "claim" && Object.keys(command).length === 5
        && typeof command.expected_revision === "number" && Number.isSafeInteger(command.expected_revision)
        && command.expected_revision > 0 && typeof command.editor_json === "string"
        && typeof command.after_editor_json === "string";
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?#]+\/plan-proposals\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/review$/i.test(path)) {
    if (method === "GET") return init?.body == null;
    const command = requestBodyRecord(init?.body);
    return method === "POST" && typeof command?.command_id === "string"
      && typeof command.operation === "string";
  }
  const workPlan = /^\/api\/live\/agent\/worlds\/[^/?#%]+\/conversations\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/work-plans\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}(\/continue)?$/i.exec(path);
  if (workPlan) {
    if (workPlan[1]) return method === "POST" && requestBodyRecord(init?.body) !== null;
    if (method === "GET") return init?.body == null;
    return method === "PUT" && requestBodyRecord(init?.body) !== null;
  }
  const terminalDiagnostic = /^\/api\/live\/world-plan-edit\/actions\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/terminal-diagnostic\?([^#]+)$/i.exec(path);
  if (terminalDiagnostic) {
    const query = new URLSearchParams(terminalDiagnostic[1]);
    return method === "GET" && init?.body == null && query.size === 1 && Boolean(query.get("world_id"));
  }
  const savedEvidence = /^\/api\/live\/agent\/worlds\/[^/?#%]+\/(conversation\/turns|plan-proposals)\/[0-9a-f-]+\/graph-evidence\?([^#]+)$/.exec(path);
  if (savedEvidence) {
    const query = new URLSearchParams(savedEvidence[2]);
    const anchor = query.get("anchor_id");
    return method === "GET" && init?.body == null && Boolean(query.get("claim_id")) && Boolean(anchor)
      && (query.size === 2 || (query.size === 3 && savedEvidence[1] === "conversation/turns"
        && Boolean(anchor?.startsWith("dm-context-anchor:v2:")) && Boolean(query.get("continuation"))));
  }
  if (path === "/api/live/connected-pages/prepare" || path === "/api/live/connected-pages/confirm") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.world_id === "string" && Boolean(body.world_id)
      && typeof body.operation_id === "string" && Boolean(body.operation_id);
  }
  const associateMechanics = /^\/api\/live\/world-mechanics\/associations\?([^#]+)$/.exec(path);
  if (method === "POST" && associateMechanics) {
    const query = new URLSearchParams(associateMechanics[1]);
    const target = requestBodyRecord(init?.body)?.target;
    const world = query.get("world_id");
    return query.size === 1 && Boolean(world) && isRecord(target) && target.managed_world_id === world;
  }
  const mechanicsRead = /^\/api\/live\/world-mechanics\/associations\/(?:creatures|requests\/[0-9a-f-]+)\?([^#]+)$/.exec(path);
  if (mechanicsRead) {
    const query = new URLSearchParams(mechanicsRead[1]);
    return method === "GET" && init?.body == null && query.size === 1 && Boolean(query.get("world_id"));
  }
  const pdfPublish = /^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/build-pdf-sources\/statblock-reviews\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\/(?:(?:creature-draft|validate|publication)\?expected_revision=([1-9][0-9]*)|accept\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})$/.exec(path);
  if (method === "POST" && pdfPublish) {
    const expectedRevision = pdfPublish[1];
    if (expectedRevision) return init?.body == null && Number.isSafeInteger(Number(expectedRevision));
    const body = requestBodyRecord(init?.body);
    return typeof body?.operation_id === "string" && Boolean(body.operation_id)
      && typeof body.expected_revision === "number" && Number.isSafeInteger(body.expected_revision) && body.expected_revision > 0
      && typeof body.expected_draft_version === "number" && Number.isSafeInteger(body.expected_draft_version) && body.expected_draft_version > 0
      && isRecord(body.validation_receipt) && typeof body.validation_definition_digest === "string";
  }
  const pdfReview = /^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/build-pdf-sources\/statblock-reviews(?:\/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})(\/publication(?:\/statblock)?)?)?([?][^#]+)?$/.exec(path);
  if (pdfReview) {
    const [, reviewId, publication, search] = pdfReview;
    if (method === "PUT" && reviewId && !publication && search === undefined) {
      const body = requestBodyRecord(init?.body);
      return typeof body?.expected_revision === "number" && Number.isSafeInteger(body.expected_revision)
        && body.expected_revision >= 0 && isRecord(body.definition) && Array.isArray(body.regions);
    }
    if (method !== "GET" || init?.body != null) return false;
    if (publication !== "/publication/statblock") return search === undefined;
    const query = new URLSearchParams(search);
    const draftId = query.get("draft_id");
    const revisionId = query.get("revision_id");
    return !!draftId && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(draftId)
      && !!revisionId && path === path.split("?", 1)[0] + "?" + new URLSearchParams({ draft_id: draftId, revision_id: revisionId });
  }
  const promptEvidence = /^\/api\/live\/agent\/worlds\/[^/?]+\/conversation\/turns\/[a-f0-9-]+\/context-trace\/(?:([a-f0-9-]+)\/prompt\/([a-f0-9-]+)|(prompts))$/.exec(path);
  if (promptEvidence) {
    if (!promptEvidence[3]) return method === "GET" && init?.body == null;
    const body = requestBodyRecord(init?.body);
    return method === "POST" && body !== null && Object.keys(body).length === 1
      && Array.isArray(body.prompts) && body.prompts.length >= 1 && body.prompts.length <= 8;
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?]+\/conversations\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/name$/i.test(path)) {
    if (method === "GET") return init?.body == null;
    const body = requestBodyRecord(init?.body);
    return method === "PUT" && body !== null && Object.keys(body).length === 2
      && typeof body.title === "string"
      && typeof body.expected_revision === "number"
      && Number.isSafeInteger(body.expected_revision) && body.expected_revision >= 0;
  }
  if (HOSTED_PDF_UPLOAD_PATH.test(path)) {
    return method === "POST" && init?.body instanceof Blob && init.body.size > 0
      && new Headers(init.headers).get("Content-Type") === "application/pdf";
  }
  const retainedPdf = /^(\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/build-pdf-sources)(?:\/(open|region:validate)|\?([^#]+))?$/.exec(path);
  if (retainedPdf) {
    const [, root, operation, search] = retainedPdf;
    if (operation) return method === "POST" && requestBodyRecord(init?.body) !== null;
    if (method !== "GET" || init?.body != null) return false;
    if (search === undefined) return true;
    const after = new URLSearchParams(search).get("after");
    return after !== null && path === root + "?" + new URLSearchParams({ after });
  }
  if (/^\/api\/live\/media\/images\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/regenerate$/i.test(path)) {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && (body?.mode === "new" || body?.mode === "image_to_image")
      && typeof body.expected_content_sha256 === "string" && /^[0-9a-f]{64}$/.test(body.expected_content_sha256)
      && typeof body.instructions === "string" && Boolean(body.instructions.trim());
  }
  if (path === "/api/live/graph-authoring/document-relationship/request") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.world_id === "string" && Boolean(body.world_id);
  }
  if (path === "/api/live/graph-authoring/document-relationship/native-prepare"
    || path === "/api/live/graph-authoring/document-relationship/native-confirm") {
    const review = requestBodyRecord(init?.body)?.review;
    return method === "POST" && isRecord(review) && typeof review.world_id === "string"
      && Boolean(review.world_id);
  }
  if (path === "/api/live/graph-authoring/prepare" || path === "/api/live/graph-authoring/commit") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.worldId === "string" && Boolean(body.worldId)
      && body.campaignId === body.worldId && typeof body.sourceRunId === "string" && Boolean(body.sourceRunId);
  }
  const objectKindsPath = "/api/live/graph-authoring/object-kinds";
  if (path.startsWith(objectKindsPath + "?")) {
    const worldId = new URLSearchParams(path.slice(objectKindsPath.length + 1)).get("world_id");
    return method === "GET" && init?.body == null && worldId !== null && worldId !== ""
      && path === objectKindsPath + "?world_id=" + encodeURIComponent(worldId);
  }
  const imageCatalog = "/api/live/media/images/catalog?";
  if (path.startsWith(imageCatalog)) {
    const query = new URLSearchParams(path.slice(imageCatalog.length));
    return method === "GET" && init?.body == null && !!query.get("world_id")
      && [...query.keys()].every(key => ["world_id", "cursor", "limit"].includes(key))
      && [...query.keys()].every(key => query.getAll(key).length === 1);
  }
  const runbookInventory = "/api/live/workspace-documents/world-runbooks?";
  if (path.startsWith(runbookInventory)) {
    const worldId = new URLSearchParams(path.slice(runbookInventory.length)).get("world_id");
    return method === "GET" && init?.body == null && !!worldId
      && path === runbookInventory + new URLSearchParams({ world_id: worldId });
  }
  if (/^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/build-proposals\/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\/inserted\?expected_revision=[1-9][0-9]*$/.test(path)) {
    return method === "POST" && init?.body == null;
  }
  const runEncounter = /^\/api\/live\/combat\/run-encounters\/[0-9a-f-]+\/scenes\/[^/?#]+?(\/preview|\/cancel|\/inspect|\/encounters\/[0-9a-f-]+(?:\/effect-history|\/mechanics-adoptions(?::cancel|\/[0-9a-f-]+)?)?)?\?([^#]+)$/.exec(path);
  if (runEncounter) {
    const suffix = runEncounter[1] ?? "";
    const query = new URLSearchParams(runEncounter[2]);
    const history = method === "GET" && suffix.endsWith("/mechanics-adoptions");
    const allowed = history ? ["world_id", "before_operation_id", "limit"] : ["world_id"];
    if (!query.get("world_id") || query.size !== new Set(query.keys()).size
      || [...query.keys()].some(key => !allowed.includes(key))) return false;
    if (!suffix || suffix === "/cancel" || suffix === "/inspect" || suffix === "/preview") {
      const schema = requestBodyRecord(init?.body)?.schema_version;
      return (method === "GET" && (!suffix || suffix === "/preview") && init?.body == null)
        || (method === "POST" && suffix !== "/preview"
          && (schema === "dmb_scene_encounter_materialize_v1" || schema === "dmb_scene_encounter_materialize_v2"));
    }
    const encounter = /^\/encounters\/[0-9a-f-]+$/.test(suffix);
    return (method === "GET" && !suffix.endsWith(":cancel") && init?.body == null)
      || ((encounter && method === "PUT" || method === "POST" && /\/mechanics-adoptions(?::cancel)?$/.test(suffix))
        && isRecord(requestBodyRecord(init?.body)));
  }
  if (/^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/build-proposals\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?:\/prompt)?$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  if (path === "/api/live/world-graph/managed-projection") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && body?.schema === "dmb_managed_world_graph_projection_request_v1"
      && typeof body.managedWorldId === "string" && Boolean(body.managedWorldId);
  }
  const capabilityPath = "/api/live/extract-promote/worldbuilding/capabilities?";
  if (path.startsWith(capabilityPath)) {
    const worldId = new URLSearchParams(path.slice(capabilityPath.length)).get("world_id");
    return method === "GET" && init?.body == null && !!worldId
      && path === capabilityPath + new URLSearchParams({ world_id: worldId });
  }
  const connectedPage = /^\/api\/live\/connected-pages\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\?([^#]+)$/.exec(path);
  const runbookRead = /^\/api\/live\/workspace-documents\/world-runbooks\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?:\/snapshot|\/committed-revision(?:\/([1-9][0-9]*))?)?\?/.exec(path);
  if (runbookRead) {
    const query = new URLSearchParams(path.slice(runbookRead[0].length));
    const worldId = query.get("world_id");
    if (method !== "GET" || init?.body != null || !worldId) return false;
    const expected = new URLSearchParams({ world_id: worldId });
    if (runbookRead[1]) {
      const digest = query.get("expected_sha256");
      if (!digest || !/^[a-f0-9]{64}$/.test(digest)) return false;
      expected.set("expected_sha256", digest);
    }
    return path === runbookRead[0] + expected;
  }

  if (path === "/api/live/workspace-documents/world-runbooks" && method === "POST") {
    const body = requestBodyRecord(init?.body);
    return body?.schema_version === "dmb_workspace_document_create_v2" && body.scope_mode === "world"
      && typeof body.world_id === "string" && Boolean(body.world_id) && typeof body.title === "string";
  }
  const runbookWrite = /^\/api\/live\/workspace-documents\/world-runbooks\/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\/tiptap\/(prepare|commit)\?/.exec(path);
  if (runbookWrite) {
    const worldId = new URLSearchParams(path.slice(runbookWrite[0].length)).get("world_id");
    const body = requestBodyRecord(init?.body);
    return method === "POST" && !!worldId && path === runbookWrite[0] + new URLSearchParams({ world_id: worldId })
      && body?.document_id === runbookWrite[1] && body.world_id === worldId && body.scope_mode === "world"
      && body.schema_version === `dmb_tiptap_markdown_write_${runbookWrite[2]}_v2`;
  }
  const planInventoryPage = "/api/live/workspace-documents/world-plans/page?";
  if (path.startsWith(planInventoryPage)) {
    const query = new URLSearchParams(path.slice(planInventoryPage.length));
    const worldId = query.get("world_id");
    const beforeUpdatedAt = query.get("before_updated_at");
    const beforeDocumentId = query.get("before_document_id");
    if (method !== "GET" || init?.body != null || !worldId || Boolean(beforeUpdatedAt) !== Boolean(beforeDocumentId)) return false;
    const expected = new URLSearchParams({ world_id: worldId });
    if (beforeUpdatedAt && beforeDocumentId) {
      expected.set("before_updated_at", beforeUpdatedAt);
      expected.set("before_document_id", beforeDocumentId);
    }
    const titleQuery = query.get("title_query");
    if (titleQuery !== null) {
      if (!titleQuery.trim() || titleQuery.length > 120) return false;
      expected.set("title_query", titleQuery);
    }
    const limit = query.get("limit");
    if (limit) expected.set("limit", limit);
    return path === planInventoryPage + expected;
  }
  const activePlayRun = /^\/api\/live\/world-play-runs\/v2\/active\?([^#]+)$/.exec(path);
  if (activePlayRun && method === "PUT") {
    const query = new URLSearchParams(activePlayRun[1]);
    const runId = requestBodyRecord(init?.body)?.run_id;
    return query.size === 1 && Boolean(query.get("world_id"))
      && typeof runId === "string" && /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(runId);
  }
  const playRebase = /^\/api\/live\/world-play-runs\/v2\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/rebase\?world_id=[a-z0-9][a-z0-9_-]{0,62}$/.test(path);
  if (playRebase) {
    const body = requestBodyRecord(init?.body);
    return method === "PUT" && typeof body?.expected_run_revision === "number"
      && Number.isSafeInteger(body.expected_run_revision) && body.expected_run_revision > 0
      && typeof body.target_playable_revision === "number"
      && Number.isSafeInteger(body.target_playable_revision) && body.target_playable_revision > 0
      && typeof body.target_playable_content_sha256 === "string"
      && /^[0-9a-f]{64}$/.test(body.target_playable_content_sha256);
  }
  const sceneTemplate = /^\/api\/live\/combat\/scene-templates(\/cancel|\/operations\/[0-9a-f-]+|\/[0-9a-f-]+\/scenes\/[^/?#]+(?:\/versions\/[1-9][0-9]*)?)?\?([^#]+)$/.exec(path);
  if (sceneTemplate) {
    const query = new URLSearchParams(sceneTemplate[2]);
    if (query.size !== 1 || !query.get("world_id")) return false;
    if (!sceneTemplate[1] || sceneTemplate[1] === "/cancel") {
      return method === "POST" && requestBodyRecord(init?.body)?.schema_version === "dmb_scene_template_create_v1";
    }
    return method === "GET" && init?.body == null;
  }
  const playProgress = /^\/api\/live\/world-play-runs\/v2\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/progress\?([^#]+)$/.exec(path);
  if (playProgress) {
    const query = new URLSearchParams(playProgress[1]);
    const body = requestBodyRecord(init?.body);
    return method === "PUT" && query.size === 1 && Boolean(query.get("world_id"))
      && typeof body?.expected_run_revision === "number" && Number.isSafeInteger(body.expected_run_revision)
      && body.expected_run_revision > 0 && isRecord(body.progress);
  }
  if (/^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/conversations\/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\/turns\/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\/discussion-retry-input\?revision=[1-9][0-9]*$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  if (connectedPage) {
    const query = new URLSearchParams(connectedPage[1]);
    return method === "GET" && init?.body == null && query.size === 1 && Boolean(query.get("world_id"));
  }
  if (/^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/build-pdf-sources\/statblock-reviews\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\/from-regions$/.test(path)) {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && Array.isArray(body?.regions) && body.regions.length > 0
      && typeof body.instruction === "string";
  }
  if (/^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/build-pdf-sources\/statblock-reviews\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\/append\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(path)) {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.operation_id === "string" && Boolean(body.operation_id)
      && typeof body.expected_revision === "number" && Number.isSafeInteger(body.expected_revision)
      && body.expected_revision > 0 && isRecord(body.base);
  }
  if (/^\/api\/live\/media\/images\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/save$/i.test(path)) {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && body !== null && Object.keys(body).length === 0;
  }
  const imageAssociation = /^\/api\/live\/media\/images\/preparations\/[0-9a-f-]+\/asset\?([^#]+)$/.exec(path);
  if (imageAssociation) {
    const query = new URLSearchParams(imageAssociation[1]);
    return method === "POST" && query.size === 1 && Boolean(query.get("world_id"))
      && isRecord(requestBodyRecord(init?.body));
  }
  const imageGeneration = /^\/api\/live\/media\/images\/generate\?([^#]+)$/.exec(path);
  if (imageGeneration) {
    const query = new URLSearchParams(imageGeneration[1]);
    return method === "POST" && query.size === 1 && Boolean(query.get("world_id"))
      && isRecord(requestBodyRecord(init?.body));
  }
  const imageCapabilities = "/api/live/media/images/capabilities?";
  if (path.startsWith(imageCapabilities)) {
    const world = new URLSearchParams(path.slice(imageCapabilities.length)).get("world_id");
    return method === "GET" && init?.body == null && !!world
      && path === imageCapabilities + new URLSearchParams({ world_id: world });
  }
  if (/^\/api\/live\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/pdf-adventure-events\/(?:prepare|confirm)$/.test(path)) {
    return method === "POST" && requestBodyRecord(init?.body) !== null;
  }
  if (/^\/api\/live\/workspace-documents\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\/recap-campaigns$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  const nativeSource = /^\/api\/live\/workspace-documents\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\/native-world-source/.exec(path);
  if (nativeSource) {
    const selectors = path.slice(nativeSource[0].length);
    if (method === "GET" && init?.body == null) {
      return selectors === "" || /^\?expected_revision=[1-9][0-9]*$/.test(selectors);
    }
    const body = requestBodyRecord(init?.body);
    return method === "POST" && selectors === "" && typeof body?.expected_revision === "number"
      && Number.isSafeInteger(body.expected_revision) && body.expected_revision > 0
      && typeof body.expected_body_sha256 === "string" && /^[0-9a-f]{64}$/.test(body.expected_body_sha256);
  }
  if (/^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/build-source-withdrawals$/.test(path)) {
    const source = requestBodyRecord(init?.body);
    return method === "POST" && (source?.kind === "pdf" || source?.kind === "text")
      && typeof source.revision_id === "string" && Boolean(source.revision_id);
  }
  const imagePreparation = /^\/api\/live\/media\/images\/preparations\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\?([^#]+)$/.exec(path);
  if (imagePreparation) {
    const query = new URLSearchParams(imagePreparation[1]);
    return method === "GET" && init?.body == null && query.size === 1 && Boolean(query.get("world_id"));
  }
  const imageHistory = "/api/live/media/images/preparations/list?";
  if (path.startsWith(imageHistory)) {
    const selectors = new URLSearchParams(path.slice(imageHistory.length));
    const worldId = selectors.get("world_id");
    const conversationId = selectors.get("conversation_id");
    return method === "GET" && init?.body == null && !!worldId
      && /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(conversationId ?? "")
      && path === imageHistory + "world_id=" + encodeURIComponent(worldId)
        + "&conversation_id=" + conversationId;
  }
  if (method === "GET" && /^\/api\/live\/world-play-runs\/v2\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/content\/(?:revisions\/[1-9][0-9]*|commands\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})\?world_id=[a-z0-9][a-z0-9_-]{0,62}$/.test(path)) {
    return init?.body == null;
  }
  const removal = /^\/api\/live\/world-workspace\/(?:sessions|adventures|pages)\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/(deletion|delete)\?world_id=[a-z0-9][a-z0-9_-]{0,62}$/.exec(path);
  if (removal) {
    if (removal[1] === "deletion") return method === "GET" && init?.body == null;
    const body = requestBodyRecord(init?.body);
    return method === "POST" && !!body && Object.keys(body).length === 1
      && typeof body.confirmation === "string" && /^[0-9a-f]{64}$/.test(body.confirmation);
  }
  const workspaceLifecycle = /^\/api\/live\/world-workspace\/(?:documents|sessions)\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/(?:trash|restore)\?([^#]+)$/i.exec(path);
  if (workspaceLifecycle) {
    const query = new URLSearchParams(workspaceLifecycle[1]);
    return method === "POST" && query.size === 1 && Boolean(query.get("world_id"))
      && requestBodyRecord(init?.body) !== null;
  }
  const trashInventory = "/api/live/world-workspace/trash?";
  if (path.startsWith(trashInventory)) {
    const worldId = new URLSearchParams(path.slice(trashInventory.length)).get("world_id");
    return method === "GET" && init?.body == null && !!worldId
      && path === trashInventory + "world_id=" + encodeURIComponent(worldId);
  }
  if (/^\/api\/live\/rules\/worlds\/[A-Za-z0-9_-]+\/ask$/.test(path)) {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && !!body && typeof body.question === "string"
      && typeof body.book === "string" && typeof body.edition === "string" && Array.isArray(body.history);
  }
  const rules = /^\/api\/live\/rules\/(catalog|books|query|passages\/[a-f0-9]{64})\?([^#]+)$/.exec(path);
  if (rules) {
    const query = new URLSearchParams(rules[2]);
    const keys = ["catalog","books"].includes(rules[1]) ? ["world_id"]
      : rules[1] === "query" ? ["world_id", "corpus", "question", "limit"] : ["world_id", "corpus"];
    return method === "GET" && init?.body == null && query.size === keys.length
      && keys.every(key => query.getAll(key).length === 1 && !!query.get(key));
  }
  if (path.startsWith("/api/live/agent/readiness?")) {
    const query = new URLSearchParams(path.slice(path.indexOf("?") + 1));
    const surface = query.get("surface");
    const worldGraph = query.get("world_graph");
    const worldId = query.get("world_id");
    return method === "GET" && init?.body == null && Boolean(worldId)
      && ["build", "plan", "play"].includes(surface ?? "")
      && ["true", "false"].includes(worldGraph ?? "") && query.size === 3;
  }
  if (path === "/api/live/agent/turn") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && isRecord(body?.owner_scope)
      && body.owner_scope.kind === "world" && typeof body.owner_scope.world_id === "string"
      && Boolean(body.owner_scope.world_id.trim())
      && typeof body.client_thread_id === "string" && typeof body.turn_id === "string";
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?#]+\/conversation\/turns\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/connected-page-origin$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  if (/^\/api\/live\/media\/images\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\/(metadata(?:\?visual_trace=true)?|original)$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?]+\/conversation\/turns\/[0-9a-f-]+\/(?:native-source-sections|source-passages|native-body-excerpts|native-assertion-sources|native-source-clauses)\/\d+$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  if (/^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/conversation\/draft-reply$/.test(path)) {
    return method === "POST" && typeof init?.body === "string" && !!requestBodyRecord(init.body);
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?]+\/conversation\/lore-pages\/(?:review|confirm)$/.test(path)) {
    return method === "POST" && !!requestBodyRecord(init?.body);
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?]+\/conversation\/turns\/[0-9a-f-]+\/context-trace$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?]+\/build-proposals\?conversation_id=[0-9a-f-]+$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?#]+\/build-proposals\?document_id=[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversations\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/turns\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/undo$/i.test(path)) return method === "POST" && init?.body == null;
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversations\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/turns\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/variant-approval$/i.test(path)) return method === "GET" && init?.body == null;
  const variantReview = /^\/api\/live\/agent\/worlds\/[^/]+\/conversations\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/drafts\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/variant-reviews\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}(?:\/(confirm|saved\/portrait|saved(?:\?portrait_operation_id=[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12})?))?$/i.exec(path);
  if (variantReview) {
    if (variantReview[1] === "saved/portrait") {
      return method === "POST" && !!requestBodyRecord(init?.body);
    }
    if (variantReview[1]) {
      return init?.body == null && method === (variantReview[1] === "confirm" ? "POST" : "GET");
    }
    return (method === "GET" && init?.body == null)
      || (method === "PUT" && !!requestBodyRecord(init?.body));
  }
  if (/^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/conversations\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/drafts\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(base)) {
    if (path !== base) {
      const query = path.slice(base.length);
      const number = Number(new URLSearchParams(query).get("draft_number"));
      if (!Number.isSafeInteger(number) || number < 1 || number > 128 || query !== `?draft_number=${number}`) return false;
    }
    return (method === "GET" && init?.body == null)
      || (method === "PUT" && !!requestBodyRecord(init?.body));
  }
  if (/^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/conversations\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/turns\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/retry-attempts(?:\?limit=(?:[1-9]|[1-4][0-9]|50)(?:&before_sequence=[1-9][0-9]*)?)?$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?#]+\/conversation\/turns\/[0-9a-f-]+\/(?:context-trace\/[0-9a-f-]+\/source-passages|rules-passages)\/[0-9a-f-]+\?[^#]+$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?#]+\/conversation\/turns\/[0-9a-f-]+\/context-trace\/[0-9a-f-]+\/(?:identities(?:\?offset=(?:0|[1-9][0-9]{0,7}))?|(?:native-)?steps\/\d+\/assertion\?assertion_id=[^&#]+)$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  const relatedPage = /^\/api\/live\/agent\/worlds\/[^/?#]+\/conversation\/turns\/[0-9a-f-]+\/related-pages\/[0-9a-f-]+(?:\?segment_index=(0|[1-9][0-9]{0,4}))?$/.exec(path);
  if (relatedPage) {
    return method === "GET" && init?.body == null
      && (relatedPage[1] === undefined || Number(relatedPage[1]) <= 16383);
  }
  if (/^\/api\/live\/agent\/worlds\/[^/?#]+\/conversation\/turns\/[0-9a-f-]+\/(?:saved-sections\/\d+\/[0-9a-f-]+|session-records\/\d+\/[0-9a-f-]+(?:\?include_context=true(?:&include_related=true)?)?)$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  const choices = creativeDecisionsPath.exec(path);
  if (choices) {
    if (!choices[1]) return method === "GET" && init?.body == null;
    const body = requestBodyRecord(init?.body);
    if (method !== "POST" || !body || typeof body.expected !== "string"
        || !/^[a-f0-9]{64}$/.test(body.expected)) return false;
    if (body.operation === "undo" || body.operation === "forget") return Object.keys(body).length === 2;
    if (body.operation !== "correct" && body.operation !== "supersede") return false;
    const value = body.replacement;
    if (Object.keys(body).length !== 3 || !isRecord(value)) return false;
    const text = (v: unknown) => typeof v === "string" && v.trim().length > 0;
    const list = (v: unknown) => Array.isArray(v) && v.every(text);
    return (Object.keys(value).length === 2 && text(value.scene) && text(value.avoid))
      || (Object.keys(value).length === 3 && text(value.adopted) && list(value.rejected) && list(value.unresolved));
  }
  const conversationLifecycle = /^\/api\/live\/agent\/worlds\/([a-z0-9][a-z0-9_-]{0,62})\/conversations\/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\/(?:resume|archive|trash|restore|delete)$/.exec(path);
  if (conversationLifecycle) {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && body?.world_id === conversationLifecycle[1]
      && body.conversation_id === conversationLifecycle[2];
  }
  if (/^\/api\/live\/agent\/worlds\/[a-z0-9][a-z0-9_-]{0,62}\/conversations\/turn-outcome\?client_turn_id=[a-zA-Z0-9_-]{1,128}(?:&expected_conversation_id=[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})?(?:&view=status)?$/.test(path)) {
    return method === "GET" && init?.body == null;
  }
  const conversation = /^\/api\/live\/agent\/worlds\/[^/?]+\/(conversation(?:\/new|\/commands\/[0-9a-f-]+)?|conversations(?:\/active\/messages|\/[0-9a-f-]+\/(?:messages|turns|retry-context))?)(?:\?([^#]*))?$/.exec(path);
  if (conversation) {
    if (conversation[1] === "conversation/new") {
      return method === "POST" && conversation[2] === undefined && !!requestBodyRecord(init?.body);
    }
    return method === "GET" && init?.body == null;
  }
  const mechanicsPreview = /^\/api\/live\/combat\/encounters\/(?:saved-mechanics|accepted-mechanics|world-mechanics|conversation-variant)\/preview\?/.exec(path);
  if (mechanicsPreview) {
    const worldId = new URLSearchParams(path.slice(mechanicsPreview[0].length)).get("world_id");
    return method === "POST" && !!worldId && !!requestBodyRecord(init?.body)
      && path === mechanicsPreview[0] + new URLSearchParams({ world_id: worldId });
  }
  const creaturePublication = /^\/api\/live\/threat-drafts\/[0-9a-f-]+\/native-creature(?:\/(prepare|confirm))?(?:\?([^#]+))?$/.exec(path);
  if (creaturePublication) {
    const [, action, selectors] = creaturePublication;
    if (!action) {
      const query = new URLSearchParams(selectors);
      return method === "GET" && init?.body == null && query.size === 1 && Boolean(query.get("world_id"));
    }
    const body = requestBodyRecord(init?.body);
    const review = action === "confirm" ? body?.review : body;
    return method === "POST" && !selectors && isRecord(review)
      && typeof review.world_id === "string" && Boolean(review.world_id);
  }
  const archivedStatblock = /^\/api\/live\/threat-drafts\/[0-9a-f-]+\/saved-statblock\?([^#]+)$/.exec(path);
  if (archivedStatblock) {
    const query = new URLSearchParams(archivedStatblock[1]);
    return method === "DELETE" && init?.body == null && query.size === 2 && Boolean(query.get("world_id"))
      && /^[1-9][0-9]*$/.test(query.get("expected_version") ?? "");
  }
  if (/^\/api\/live\/threat-drafts\/[0-9a-f-]+\/mechanics-revisions$/.test(path)) {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.world_id === "string" && Boolean(body.world_id);
  }
  const mechanicsOperation = /^\/api\/live\/threat-drafts\/[0-9a-f-]+\/mechanics-revision-operations\/[0-9a-f-]+(:recover)?\?([^#]+)$/.exec(path);
  if (mechanicsOperation) {
    const query = new URLSearchParams(mechanicsOperation[2]);
    return method === (mechanicsOperation[1] ? "POST" : "GET") && init?.body == null
      && query.size === 1 && Boolean(query.get("world_id"));
  }
  const savedRevisionList = /^\/api\/live\/threat-drafts\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/mechanics-revisions\?/.exec(path);
  if (savedRevisionList) {
    const query = new URLSearchParams(path.slice(savedRevisionList[0].length));
    const worldId = query.get("world_id");
    const offset = query.get("offset");
    return method === "GET" && init?.body == null && !!worldId && offset !== null && /^\d+$/.test(offset)
      && path === savedRevisionList[0] + new URLSearchParams({ world_id: worldId, offset });
  }
  const combatAdoption = /^\/api\/live\/combat\/encounters\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/mechanics-adoptions(:cancel|\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})?\?/.exec(path);
  if (combatAdoption) {
    const query = new URLSearchParams(path.slice(combatAdoption[0].length));
    const worldId = query.get("world_id");
    if (!worldId) return false;
    const exact = new URLSearchParams({ world_id: worldId });
    const suffix = combatAdoption[1];
    if (method === "GET" && suffix !== ":cancel" && init?.body == null) {
      const before = query.get("before_operation_id");
      if (!suffix && before) exact.set("before_operation_id", before);
      return path === combatAdoption[0] + exact;
    }
    return method === "POST" && (!suffix || suffix === ":cancel") && !!requestBodyRecord(init?.body)
      && path === combatAdoption[0] + exact;
  }
  const corpusSheet = /^\/api\/live\/combat\/encounters\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\/participants\/[^/?#]+\/corpus-sheet\?world_id=[a-z][a-z0-9_-]{0,62}$/.test(path);
  if (corpusSheet) return method === "GET" && init?.body == null;
  const cast = /^\/api\/live\/combat\/encounters\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/(?:cast|placement|inventory)\?world_id=[a-z][a-z0-9_-]{0,62}$/.test(path);
  if (cast) return method === "POST" && !!requestBodyRecord(init?.body);
  const combatEncounter = /^\/api\/live\/combat\/encounters(\/placements|\/picker|\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}(?:\/effect-history)?)?\?/.exec(path);
  if (combatEncounter) {
    const worldId = new URLSearchParams(path.slice(combatEncounter[0].length)).get("world_id");
    if (!worldId || path !== combatEncounter[0] + new URLSearchParams({ world_id: worldId })) return false;
    if (method === "GET") return init?.body == null;
    if (combatEncounter[1] === "/placements" || combatEncounter[1] === "/picker" || combatEncounter[1]?.endsWith("/effect-history")) return false;
    return method === (combatEncounter[1] ? "PUT" : "POST") && !!requestBodyRecord(init?.body);
  }
  const recapUsage = /^\/api\/live\/graph-preview\/extraction-runs\/[^/?#]+\/usage\?([^#]+)$/.exec(path);
  if (recapUsage) {
    const query = new URLSearchParams(recapUsage[1]);
    const worldId = query.get("managed_world_id");
    const revision = query.get("expected_run_revision");
    return method === "GET" && init?.body == null && !!worldId && !!revision && /^[1-9][0-9]*$/.test(revision)
      && recapUsage[1] === new URLSearchParams({ managed_world_id: worldId, expected_run_revision: revision }).toString();
  }
  if (path === "/api/live/graph-preview/document-processing") {
    const body = requestBodyRecord(init?.body);
    const uuid = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/;
    const digest = /^[a-f0-9]{64}$/;
    return method === "POST" && typeof body?.document_id === "string" && uuid.test(body.document_id)
      && typeof body.request_id === "string" && uuid.test(body.request_id)
      && typeof body.managed_world_id === "string" && /^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(body.managed_world_id)
      && typeof body.expected_revision === "number" && Number.isSafeInteger(body.expected_revision) && body.expected_revision > 0
      && typeof body.binding === "string" && digest.test(body.binding)
      && typeof body.expected_content_sha256 === "string" && digest.test(body.expected_content_sha256)
      && (body.kind === "worldbuilding" || body.kind === "recap");
  }
  if (path === "/api/live/graph-preview/extraction-runs") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && typeof body?.document_id === "string"
      && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(body.document_id)
      && typeof body.expected_revision === "number" && Number.isSafeInteger(body.expected_revision)
      && body.expected_revision > 0 && typeof body.expected_content_sha256 === "string"
      && /^(?:sha256:)?[a-f0-9]{64}$/.test(body.expected_content_sha256);
  }
  if ((path === "/api/live/graph-preview/build-recap-launches" || path === "/api/live/graph-preview/build-worldbuilding-launches")) {
    const body = requestBodyRecord(init?.body);
    const uuid = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/;
    return method === "POST" && typeof body?.document_id === "string" && uuid.test(body.document_id)
      && typeof body.request_id === "string" && uuid.test(body.request_id)
      && typeof body.managed_world_id === "string" && /^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(body.managed_world_id);
  }
  const findings = "/api/live/graph-preview/document-findings?";
  if (path.startsWith(findings)) {
    const query = new URLSearchParams(path.slice(findings.length));
    const world = query.get("managed_world_id");
    const documentId = query.get("document_id");
    const operation = query.get("operation_id");
    const revision = query.get("revision");
    const run = query.get("run_id");
    const key = query.get("finding_key");
    const uuid = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/;
    if (method !== "GET" || init?.body != null || !world || !/^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(world)
        || !documentId || !uuid.test(documentId) || !operation || !uuid.test(operation) || !run || !uuid.test(run)
        || !revision || !/^[1-9][0-9]*$/.test(revision) || (key !== null && !/^[a-f0-9]{64}$/.test(key))) return false;
    return path === findings + new URLSearchParams({managed_world_id: world, document_id: documentId,
      operation_id: operation, revision, run_id: run, ...(key ? {finding_key: key} : {})});
  }
  const recapRecovery = /^\/api\/live\/graph-preview\/(?:build-(?:recap|worldbuilding)-launches\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}|automatic-markdown-reader|document-receipts)\?([^#]+)$/.exec(path);
  if (recapRecovery) {
    const query = new URLSearchParams(recapRecovery[1]);
    const documentId = query.get("document_id");
    const worldId = query.get("managed_world_id");
    return method === "GET" && init?.body == null && !!documentId && !!worldId
      && /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(documentId)
      && recapRecovery[1] === new URLSearchParams({ document_id: documentId, managed_world_id: worldId }).toString();
  }
  const savedRecap = /^\/api\/live\/graph-preview\/extraction-runs(?:\/[^/?]+\/(recap-inspection|candidate-projection|recap-projection))?\?/.exec(path);
  if (savedRecap && method === "GET" && init?.body == null) {
    const query = new URLSearchParams(path.slice(savedRecap[0].length));
    const worldId = query.get("managed_world_id");
    if (worldId) {
      const exactQuery = new URLSearchParams({ managed_world_id: worldId });
      if (savedRecap[1] === "recap-inspection") {
        const revision = query.get("expected_run_revision");
        const source = query.get("source_revision_id");
        if (!revision || !source) return false;
        exactQuery.set("expected_run_revision", revision);
        exactQuery.set("source_revision_id", source);
      } else if (!savedRecap[1]) {
        const campaign = query.get("campaign_id");
        if (campaign) exactQuery.set("campaign_id", campaign);
      }
      return path === savedRecap[0] + exactQuery;
    }
  }
  const exactStatblock = /^\/api\/live\/threat-drafts\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/mechanics-revisions\/rev_[a-z0-9]+\?/.exec(path);
  if (exactStatblock) {
    const worldId = new URLSearchParams(path.slice(exactStatblock[0].length)).get("world_id");
    return method === "GET" && init?.body == null && !!worldId
      && path === exactStatblock[0] + "world_id=" + encodeURIComponent(worldId);
  }
  const mechanicsInventory = "/api/live/world-mechanics/associations?";
  if (path.startsWith(mechanicsInventory)) {
    const query = new URLSearchParams(path.slice(mechanicsInventory.length));
    const worldId = query.get("world_id");
    const nodeId = query.get("node_id");
    const inventory = mechanicsInventory + "world_id=" + encodeURIComponent(worldId ?? "");
    return method === "GET" && init?.body == null && !!worldId
      && (path === inventory || path === inventory + "&view=picker"
        || (!!nodeId?.trim() && !nodeId.includes("\0")
          && path === mechanicsInventory + new URLSearchParams({ world_id: worldId, node_id: nodeId })));
  }
  const creation = /^\/api\/live\/world-play-runs\/v2\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(\/creation(?::cancel)?)?\?/.exec(path);
  if (creation) {
    const query = new URLSearchParams(path.slice(creation[0].length));
    const worldId = query.get("world_id");
    const suffix = creation[1];
    if (!worldId || path !== creation[0] + new URLSearchParams({ world_id: worldId })) return false;
    if (suffix === "/creation") return method === "GET" && init?.body == null;
    return method === (suffix ? "POST" : "PUT")
      && requestBodyRecord(init?.body)?.schema_version === "dmb_world_session_create_v1";
  }
  const tableReceipts = /^\/api\/live\/world-play-runs\/v2\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/prepared-tables\/receipts\?([^#]+)$/.exec(path);
  if (tableReceipts) {
    const query = new URLSearchParams(tableReceipts[1]);
    const keys = Array.from(query.keys());
    return method === "GET" && init?.body == null && !!query.get("world_id")
      && keys.length === new Set(keys).size
      && keys.every(key => ["world_id", "before", "limit"].includes(key));
  }
  const preparedTables = /^\/api\/live\/world-play-runs\/v2\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/prepared-tables(\/commands\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})?\?/.exec(path);
  if (preparedTables) {
    const worldId = new URLSearchParams(path.slice(preparedTables[0].length)).get("world_id");
    if (!worldId || path !== preparedTables[0] + new URLSearchParams({ world_id: worldId })) return false;
    return preparedTables[1]
      ? method === "PUT" && !!requestBodyRecord(init?.body)
      : method === "GET" && init?.body == null;
  }
  const review = /^\/api\/live\/world-play-runs\/v2\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/review\?([^#]+)$/i.exec(path);
  if (review) {
    const query = new URLSearchParams(review[1]);
    return method === "GET" && init?.body == null && query.size === 1 && Boolean(query.get("world_id"));
  }
  const sessionEvidence = /^\/api\/live\/world-session-evidence(?:\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/revisions\/\d+)?\?([^#]+)$/i.exec(path);
  if (sessionEvidence) {
    const query = new URLSearchParams(sessionEvidence[1]);
    return method === "GET" && init?.body == null && query.size === 1 && Boolean(query.get("world_id"));
  }
  const playProposal = /^\/api\/live\/world-play-runs\/v2\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/content\/proposals(\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})?\?([^#]+)$/i.exec(path);
  if (playProposal) {
    const query = new URLSearchParams(playProposal[2]);
    if (query.size !== 1 || !query.get("world_id")) return false;
    if (method === "GET") return init?.body == null;
    return method === "POST" && Boolean(playProposal[1]) && requestBodyRecord(init?.body) !== null;
  }
  const playReviewCommand = /^\/api\/live\/world-play-runs\/v2\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/review\/commands\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\?([^#]+)$/i.exec(path);
  if (method === "PUT" && playReviewCommand) {
    const query = new URLSearchParams(playReviewCommand[1]);
    const action = requestBodyRecord(init?.body)?.action;
    return query.size === 1 && Boolean(query.get("world_id"))
      && (action === "end" || action === "save" || action === "reopen");
  }
  const editionCommand = /^\/api\/live\/world-play-runs\/v2\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/content\/commands\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\?([^#]+)$/i.exec(path);
  if (method === "PUT" && editionCommand) {
    const query = new URLSearchParams(editionCommand[1]);
    return query.size === 1 && Boolean(query.get("world_id"))
      && requestBodyRecord(init?.body)?.schema_version === "dmb_world_play_run_content_commit_v1";
  }
  const runContent = /^\/api\/live\/world-play-runs\/v2\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/content\?/.exec(path);
  if (runContent) {
    const worldId = new URLSearchParams(path.slice(runContent[0].length)).get("world_id");
    return method === "GET" && init?.body == null && !!worldId
      && path === runContent[0] + new URLSearchParams({ world_id: worldId });
  }
  const preparationPath = "/api/live/world-play-runs/v2/preparation";
  if (path.startsWith(preparationPath + "?")) {
    const selectors = new URLSearchParams(path.slice(preparationPath.length + 1));
    const worldId = selectors.get("world_id");
    const entryScene = selectors.get("entry_scene_id");
    if (method !== "POST" || !worldId || !requestBodyRecord(init?.body)) return false;
    const expected = new URLSearchParams({ world_id: worldId });
    if (entryScene) expected.set("entry_scene_id", entryScene);
    return path === `${preparationPath}?${expected}`;
  }
  if (path === deletionPath) return method === "POST" && deletionRequest(requestBodyRecord(init?.body));
  if (path === "/api/live/world-containers/inventory") {
    const body = requestBodyRecord(init?.body);
    const ids = body?.world_ids;
    return method === "POST" && !!body && Object.keys(body).length === 1
      && Array.isArray(ids) && ids.length > 0 && ids.length <= 64 && new Set(ids).size === ids.length
      && ids.every(id => typeof id === "string" && id && id.trim() === id && !id.includes("\0"));
  }
  if (path === "/api/live/world-containers") {
    if (method === "GET") return init?.body == null;
    const body = requestBodyRecord(init?.body);
    return method === "POST" && !!body && Object.keys(body).sort().join(",") === "name,request_key"
      && typeof body.name === "string" && typeof body.request_key === "string";
  }
  if (path.startsWith(HOSTED_WORLD_LOOKUP_PATH + "?")) {
    const query = new URLSearchParams(path.slice(HOSTED_WORLD_LOOKUP_PATH.length + 1));
    const worldId = query.get("managed_world_id");
    return method === "GET" && init?.body == null && worldId !== null && worldId !== ""
      && path === hostedWorldLookupPath(worldId);
  }
  if (path.startsWith(HOSTED_WORLD_GRAPH_INITIALIZE_PATH + "?")) {
    const query = new URLSearchParams(path.slice(HOSTED_WORLD_GRAPH_INITIALIZE_PATH.length + 1));
    const worldId = query.get("managed_world_id");
    return method === "POST" && init?.body == null && !!worldId
      && path === HOSTED_WORLD_GRAPH_INITIALIZE_PATH + "?" + new URLSearchParams({ managed_world_id: worldId });
  }
  if (method !== "POST") return false;
  if (path === "/api/live/native-graph-inspection/authoring-identities" ||
      path === "/api/live/native-graph-inspection/catalog" ||
      path === "/api/live/native-source-inspection/coverage" ||
      path === "/api/live/native-source-inspection/catalog" ||
      path === "/api/live/native-source-inspection/read" ||
      path === "/api/live/native-source-inspection/document") {
    const body = requestBodyRecord(init?.body);
    const document = path.endsWith("/document");
    if (document && (typeof body?.source_revision_id !== "string" || !body.source_revision_id.trim())) return false;
    const scope = document || path.endsWith("/read") ? body?.scope : body;
    return isRecord(scope) && scope.scope_mode === "world" && scope.campaign_id === null
      && typeof scope.managed_world_id === "string" && Boolean(scope.managed_world_id);
  }
  if (path === "/api/live/native-graph-inspection/complete-object") {
    const body = requestBodyRecord(init?.body);
    const scope = body?.scope;
    const request = body?.request;
    return isRecord(scope) && isRecord(request)
      && scope.scope_mode === "world" && scope.campaign_id === null
      && typeof scope.managed_world_id === "string" && Boolean(scope.managed_world_id)
      && typeof scope.revision_id === "string" && Boolean(scope.revision_id)
      && request.worldId === scope.managed_world_id && request.revisionPin === scope.revision_id
      && request.scopeMode === "world" && request.admissibility === "gm";
  }
  if (path === "/api/live/native-source-inspection/published-recap/objects") {
    const body = requestBodyRecord(init?.body);
    const scope = body?.scope;
    return method === "POST" && isRecord(scope) && scope.managed_world_id === body?.managed_world_id
      && scope.scope_mode === "world" && scope.campaign_id === null;
  }
  if (path === "/api/live/native-source-inspection/published-recap") {
    const body = requestBodyRecord(init?.body);
    return method === "POST" && body !== undefined && body !== null
      && Object.keys(body).length === 3
      && ["managed_world_id", "campaign_id", "session_id"].every(key =>
        typeof body[key] === "string" && Boolean(body[key].trim()));
  }
  if (path === "/api/live/native-graph-inspection/related-recaps" || path === "/api/live/native-graph-inspection/recap-page") {
    const body = requestBodyRecord(init?.body);
    const read = path.endsWith("/recap-page") ? body?.read : body;
    const scope = isRecord(read) ? read.scope : null;
    return method === "POST" && isRecord(scope) && scope.scope_mode === "world" && scope.campaign_id === null
      && typeof scope.managed_world_id === "string" && Boolean(scope.managed_world_id);
  }
  if (HOSTED_EXPLORER_PATHS.has(path)) return true;
  if (path !== "/api/live/native-graph-inspection/read") return false;
  const body = requestBodyRecord(init?.body);
  const selection = body?.selection;
  const scope = body?.scope;
  return typeof scope === "object" && scope !== null
    && (scope as Record<string, unknown>).scope_mode === "world"
    && (scope as Record<string, unknown>).campaign_id === null
    && typeof selection === "object" && selection !== null
    && ["entity", "chronology", "source"].some(kind => kind === (selection as Record<string, unknown>).kind);
}

function apiRequestTarget(
  path: string,
  init?: RequestInit,
): { url: string; localGraphRequest: boolean; hostedGraphRequest: boolean } {
  const url = `${baseUrl}${path}`;
  const localGraphRequest = requiresNativeGraphAuthorization(path, init?.body);
  const pageUrl = typeof window === "undefined" ? undefined : window.location.href;
  let normalizedPath = path;
  try { normalizedPath = decodeURIComponent(new URL(path, pageUrl).pathname); } catch { /* Not an admitted hosted URL. */ }
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversations\/creative-decisions(?:\/|$)/i.test(normalizedPath)
      && !creativeDecisionsPath.test(path)) {
    throw new LiveApiError("GM choices require an exact same-origin HTTPS route or loopback.", 0);
  }
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/context-trace\/[^/]+\/export(?:\/|$)/i.test(normalizedPath)
      && (!traceExportPath.test(path) || (init?.method ?? "GET").toUpperCase() !== "GET" || init?.body != null)) {
    throw new LiveApiError("Trace export requires an exact GET route.", 0);
  }
  const recapReviewFamily = /^\/api\/live\/worlds\/[^/]+\/loose-ends\/recaps(?:\/|$)/.test(normalizedPath);
  if (recapReviewFamily && !isRecapReviewRequest(path, init)) {
    throw new LiveApiError("Recap review requires an exact same-origin route and request.", 0);
  }
  if (/^\/api\/live\/worlds\/[^/]+\/loose-ends\/history(?:\/|$)/.test(normalizedPath)) {
    const history = looseEndHistoryPath.exec(path);
    if (!history || !isLooseEndHistoryRequest(history[1], init)) {
      throw new LiveApiError("Recap scans require an exact same-origin route and request.", 0);
    }
  }
  const manualNativeFamily = normalizedPath.startsWith("/api/live/graph-authoring/native-manual")
    || normalizedPath.startsWith("/api/live/graph-authoring/native-profile-transition");
  if (manualNativeFamily && ((init?.method ?? "GET").toUpperCase() !== "POST"
    || !isNativeManualTransport(path, requestBodyRecord(init?.body)))) {
    throw new LiveApiError("Native manual requests require an exact relative path and matching original packet.", 0);
  }
  const graphSurface = normalizedPath === AUTHORED_PAGE_SAVE_PATH || normalizedPath === PLAN_EDITOR_SAVE_PATH
    || manualNativeFamily || /^\/api\/live\/(?:native-graph-explorer|native-graph-inspection|world-containers)/.test(normalizedPath)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/draft-reply/.test(normalizedPath)
    || normalizedPath.startsWith("/api/live/extract-promote/native-recap-context")
    || normalizedPath.startsWith("/api/live/source-statements/extend-evidence")
    || normalizedPath === "/api/live/workspace-documents/world-runbooks"
    || /^\/api\/live\/workspace-documents\/world-runbooks\/[^/]+(?:\/snapshot|\/committed-revision(?:\/[^/]+)?)?$/.test(normalizedPath)
    || /^\/api\/live\/workspace-documents\/world-runbooks\/[^/]+\/tiptap\/(?:prepare|commit)$/.test(normalizedPath)
    || normalizedPath === "/api/live/workspace-documents/world-plans/page"
    || normalizedPath === "/api/live/workspace-documents/pages/cited-recap"
    || normalizedPath === "/api/live/workspace-documents/world-plans"
    || [normalizedPath, path.split("?", 1)[0]].some(candidate =>
      /^\/api\/live\/graph-preview\/extraction-runs\/[^/]+(?:\/build-context)?$/.test(candidate)
      || /^\/api\/live\/extract-promote\/runs\/[^/]+\/(?:review-package|frozen-source-spans)$/.test(candidate))
    || /^\/api\/live\/extract-promote\/runs\/[^/]+\/evidence-corrections$/.test(normalizedPath)
    || /^\/api\/live\/workspace-documents\/[^/]+\/(?:native-world-source|recap-campaigns)$/.test(normalizedPath)
    || /^\/api\/live\/world-play-runs\/v2\/[^/]+\/(?:progress|rebase)$/.test(normalizedPath)
    || (normalizedPath === "/api/live/world-play-runs/v2/active" && init?.method?.toUpperCase() === "PUT");
  const manualKnowledge = /^\/api\/live\/graph-authoring\/(?:prepare|commit)$/.test(normalizedPath);
  if (isLoopbackApiDestination(url)) return { url, localGraphRequest, hostedGraphRequest: false };
  if (localGraphRequest || graphSurface || manualKnowledge) {
    // Exact relative paths only: explicit API bases, URL credentials, queries,
    // encoded/lookalike routes and insecure origins never enter hosted transport.
    let secureSameOrigin = false;
    try {
      const page = new URL(pageUrl!);
      const destination = new URL(url, page);
      secureSameOrigin = !baseUrl && page.protocol === "https:"
        && destination.origin === page.origin && !destination.username && !destination.password;
    } catch { /* Fail closed. */ }
    if (secureSameOrigin && isHostedGraphRequest(path, init)) {
      return { url, localGraphRequest: false, hostedGraphRequest: true };
    }
    throw new LiveApiError(
      "Local operator Agent/Graph requests require loopback; hosted graph requests require an exact same-origin HTTPS route.",
      0,
    );
  }
  return { url, localGraphRequest, hostedGraphRequest: false };
}

export async function fetchHostedWorldEntry(worldId: string, signal: AbortSignal): Promise<Response | null> {
  const path = hostedWorldLookupPath(worldId);
  const target = apiRequestTarget(path, { method: "GET" });
  if (!target.hostedGraphRequest) return null;
  return fetch(target.url, {
    method: "GET", signal, credentials: "same-origin", redirect: "error",
    cache: "no-store", mode: "same-origin",
    headers: { Accept: "application/json", "X-Buddy-World-Entry": "1" },
  });
}

function hostedGraphHeaders(path: string, headers: Record<string, string>): Record<string, string> {
  const exact = (name: string, value: string) => {
    const matches = Object.entries(headers).filter(([key]) => key.toLowerCase() === name);
    return matches.length === 1 && matches[0]?.[1] === value;
  };
  const change = (path === "/api/live/native-graph-explorer/confirm"
    || path === "/api/live/native-graph-explorer/operations/read")
    && exact("x-buddy-graph-response", "change-v1");
  const current = path === "/api/live/native-graph-explorer/graph"
    && exact("x-buddy-graph-current", "1") && exact("x-buddy-graph-display", "1");
  const receiptOutcome = path.startsWith("/api/live/graph-preview/document-receipts?")
    && exact("x-build-receipt", "outcome");
  // Do not allow local bearer/session credentials or caller identity headers into
  // this cookie-authenticated request. Ownership comes only from the server.
  return Object.fromEntries(Object.entries(headers).filter(([key, value]) =>
    ["accept", "content-type"].includes(key.toLowerCase())
      || (key.toLowerCase() === "if-match" && mediaAssetPath.test(path) && mediaVersion.test(value))
      || (key.toLowerCase() === "x-build-receipt" && receiptOutcome)
      || (key.toLowerCase() === "x-buddy-graph-response" && change)
      || (key.toLowerCase() === "x-buddy-graph-current" && current)
      || (key.toLowerCase() === "x-buddy-graph-display" && exact("x-buddy-graph-display", value)
        && ((path === "/api/live/native-graph-explorer/graph" && value === "1")
          || (change && /^[a-f0-9]{64}$/.test(value))))
      || (key.toLowerCase() === "x-buddy-graph-projection" && /^(?:1|[a-f0-9]{64})$/.test(value)
        && path === "/api/live/native-graph-explorer/graph")
      || (key.toLowerCase() === "x-buddy-graph-revalidation" && exact("x-buddy-graph-revalidation", value)
        && /^[a-f0-9]{64}$/.test(value) && path === "/api/live/native-graph-explorer/graph")
      || (key.toLowerCase() === "x-buddy-graph-timing" && value === "1"
        && ["/api/live/native-graph-explorer/graph", "/api/live/native-graph-explorer/prepare",
          "/api/live/native-graph-explorer/confirm"].includes(path))
      || (key.toLowerCase() === "x-pdf-created-at" && HOSTED_PDF_UPLOAD_PATH.test(path))
      // Advertise the reply channel only. A draft still requires an authorized request for this Send.
      || (path === "/api/live/agent/turn" && key.toLowerCase() === "x-buddy-draft-stream"
        && exact("x-buddy-draft-stream", "1") && !guestBuildActive()
        && exact("prefer", "return=saved-turn") && exact("accept", "text/event-stream"))
      || (path === "/api/live/agent/turn" && key.toLowerCase() === "x-buddy-saved-discussion"
        && exact("x-buddy-saved-discussion", "compact-v1") && exact("prefer", "return=saved-turn")
        && !guestBuildActive())
      || (key.toLowerCase() === "prefer" && value === "return=saved-turn" && path === "/api/live/agent/turn")
      || (["x-buddy-activity-stream", "x-buddy-reply-stream", "x-buddy-retrieval-stream"].includes(key.toLowerCase()) && path === "/api/live/agent/turn")));
}

function headerRecord(headers: HeadersInit | undefined): Record<string, string> {
  if (!headers) return {};
  if (headers instanceof Headers) return Object.fromEntries(headers.entries());
  if (Array.isArray(headers)) {
    // Object.fromEntries would keep only the last identical tuple key.
    // Discard ambiguous representation requests before normalizing the headers.
    const seen = new Set<string>();
    const repeated = new Set<string>();
    for (const [key] of headers) {
      const name = key.toLowerCase();
      if (!["x-buddy-graph-response", "x-buddy-graph-display", "x-buddy-graph-revalidation",
        "x-buddy-graph-current", "x-buddy-saved-discussion", "x-build-receipt"].includes(name)) continue;
      if (seen.has(name)) repeated.add(name);
      seen.add(name);
    }
    return Object.fromEntries(headers.filter(([key]) => !repeated.has(key.toLowerCase())));
  }
  return { ...headers };
}

function nativeGraphHeaders(
  path: string,
  body: BodyInit | null | undefined,
  headers: Record<string, string>,
): Record<string, string> {
  if (!requiresNativeGraphAuthorization(path, body)) return headers;
  for (const key of Object.keys(headers)) {
    if (key.toLowerCase() === "authorization") delete headers[key];
  }
  if (nativeGraphAccessToken) {
    headers.Authorization = `Bearer ${nativeGraphAccessToken}`;
  }
  return headers;
}
/** Repo-relative path passed to POST /api/live/query for context_lookup grounding. */
export const DEFAULT_PLANNING_MANIFEST_PATH =
  (import.meta.env.VITE_LIVE_PLANNING_MANIFEST_PATH as string | undefined)?.trim() ||
  "evals/c2_live_prep/benchmarks/c2s23_planning_corpus_manifest.json";

async function parseJsonBody<T>(response: Response): Promise<T> {
  const text = await response.text();
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new Error(`Buddy returned an unreadable response (HTTP ${response.status}).`);
  }
}

export interface LiveApiErrorDiagnostic {
  code: string;
  message: string;
  severity?: string;
}

export interface LiveApiErrorOptions {
  code?: string | null;
  diagnostics?: LiveApiErrorDiagnostic[] | null;
  planContextFailure?: WorldPlanGraphContextFailureV1 | null;
}

export class LiveApiError extends Error {
  public readonly code?: string | null;
  public readonly diagnostics?: LiveApiErrorDiagnostic[] | null;
  public readonly planContextFailure?: WorldPlanGraphContextFailureV1 | null;

  constructor(
    message: string,
    public readonly status: number,
    options?: LiveApiErrorOptions,
  ) {
    super(message);
    this.name = "LiveApiError";
    this.code = options?.code ?? null;
    this.diagnostics = options?.diagnostics ?? null;
    this.planContextFailure = options?.planContextFailure ?? null;
  }
}

function parseWorldGraphErrorFields(body: {
  schema?: unknown;
  code?: unknown;
  message?: unknown;
  diagnostics?: unknown;
}): Pick<LiveApiErrorOptions, "code" | "diagnostics"> {
  const isWorldGraphError =
    body.schema === "dmb_world_graph_projection_error_v1"
    || (typeof body.code === "string" && typeof body.message === "string");

  if (!isWorldGraphError) {
    return { code: null, diagnostics: null };
  }

  const code = typeof body.code === "string" ? body.code : null;
  const diagnostics = Array.isArray(body.diagnostics)
    ? body.diagnostics
        .filter(
          (entry): entry is LiveApiErrorDiagnostic =>
            typeof entry === "object"
            && entry != null
            && typeof (entry as LiveApiErrorDiagnostic).code === "string"
            && typeof (entry as LiveApiErrorDiagnostic).message === "string",
        )
        .map((entry) => ({
          code: entry.code,
          message: entry.message,
          severity: typeof entry.severity === "string" ? entry.severity : undefined,
        }))
    : null;

  return { code, diagnostics };
}

const PLAN_GRAPH_PREDISPATCH_FAILURE_HTTP_STATUS: Readonly<Record<string, number>> = Object.freeze({
  plan_revision_changed: 409,
  plan_missing: 404,
  managed_world_unresolved: 404,
  native_binding_invalid: 409,
  graph_revision_unavailable: 409,
  graph_read_failed: 503,
  graph_evidence_invalid: 502,
  provider_envelope_over_budget: 413,
  receipt_freeze_failed: 503,
});

export function isValidWorldPlanGraphContextFailure(
  value: unknown,
  responseCode: unknown,
  responseStatus: number,
): value is WorldPlanGraphContextFailureV1 {
  if (!isRecord(value)) return false;
  const expectedKeys = [
    "schema", "status", "failure_code", "provider_dispatched", "automatic_downgrade",
  ].sort();
  const actualKeys = Object.keys(value).sort();
  if (actualKeys.length !== expectedKeys.length
    || actualKeys.some((key, index) => key !== expectedKeys[index])
    || value.schema !== "dmb_plan_world_graph_context_failure_v1"
    || value.status !== "pre_dispatch_failed"
    || typeof value.failure_code !== "string" || !value.failure_code.trim()
    || value.provider_dispatched !== false
    || value.automatic_downgrade !== false) return false;

  const expectedStatus = PLAN_GRAPH_PREDISPATCH_FAILURE_HTTP_STATUS[value.failure_code];
  return typeof expectedStatus === "number"
    && responseCode === value.failure_code
    && responseStatus === expectedStatus;
}

function parsePlanWorldGraphContextFailure(
  body: unknown,
  responseStatus: number,
): WorldPlanGraphContextFailureV1 | null {
  if (!isRecord(body)) return null;
  const detail = isRecord(body.detail) ? body.detail : body;
  const failure = detail.plan_context_failure;
  return isValidWorldPlanGraphContextFailure(failure, detail.code, responseStatus)
    ? failure
    : null;
}


export function worldTurnStreamError(reason: import("./buildConstructionStream").ConstructionStreamError): LiveApiError {
  const detail=reason.detail as {message?:unknown;code?:unknown}|null;
  return new LiveApiError(typeof detail==='string'?detail:typeof detail?.message==='string'?detail.message:reason.message,
    reason.status,{
      ...parseWorldGraphErrorFields(detail ?? {}),
      code: typeof detail?.code === 'string' ? detail.code : null,
      planContextFailure: parsePlanWorldGraphContextFailure({detail}, reason.status),
    });
}

function canRetryLocalSessionRequest(path: string, init?: RequestInit): boolean {
  const method = (init?.method ?? "GET").toUpperCase();
  if (method === "GET" || method === "HEAD") return true;
  if (method !== "POST" || typeof init?.body !== "string") return false;
  const pathname = path.split("?", 1)[0];
  const body = requestBodyRecord(init.body);
  if (pathname === "/api/live/native-graph-explorer/graph"
    || pathname === "/api/live/native-graph-explorer/create-context") {
    return typeof body?.managed_world_id === "string" && Boolean(body.managed_world_id.trim());
  }
  if (pathname === "/api/live/native-graph-explorer/operations/read") {
    return typeof body?.managed_world_id === "string" && Boolean(body.managed_world_id.trim())
      && typeof body.operation_id === "string" && Boolean(body.operation_id.trim());
  }
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/new$/.test(pathname)) {
    return typeof body?.command_id === "string" && Boolean(body.command_id)
      && Number.isSafeInteger(body.expected_pointer_revision)
      && (body.expected_active_conversation_id === null || typeof body.expected_active_conversation_id === "string");
  }
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/build-proposals$/.test(pathname)) {
    return typeof body?.idempotency_key === "string" && Boolean(body.idempotency_key)
      && typeof body.conversation_id === "string" && Number.isSafeInteger(body.expected_pointer_revision);
  }
  if (/^\/api\/live\/agent\/worlds\/[^/]+\/build-pdf-sources\/statblock-reviews\/[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\/from-regions$/i.test(pathname)) {
    return Array.isArray(body?.regions) && body.regions.length > 0
      && typeof body.instruction === "string";
  }
  if (pathname === "/api/live/agent/turn") {
    return typeof body?.client_thread_id === "string" && Boolean(body.client_thread_id)
      && typeof body.turn_id === "string" && Boolean(body.turn_id);
  }
  if (path === "/api/live/graph-authoring/native-manual/context") {
    return isNativeManualTransport(path, body);
  }
  if (path === "/api/live/extract-promote/native-recap-context") {
    return isNativeRecapContextBody(body);
  }
  return isRecapSelectionContextPath(pathname)
    || pathname === "/api/live/recap-name-review"
    || pathname === "/api/live/native-source-inspection/coverage"
    || pathname === "/api/live/native-source-inspection/document"
    || /^\/api\/live\/native-(?:graph|source)-inspection\/(?:catalog|read)$/.test(pathname)
    || pathname === "/api/live/world-graph/projection"
    || pathname === "/api/live/world-graph/managed-projection"
    || pathname === "/api/live/world-graph/recap-projection"
    || ["search", "object", "complete-object", "neighborhood", "evidence", "source-anchor/read"]
      .some((read) => pathname === `/api/live/world-graph/retrieval/${read}`)
    || pathname === "/api/live/threats/query-hydration"
    || /^\/api\/live\/threat-drafts\/[^/]+\/publication-operations\/[^/]+\/identity-candidates\/prepare$/.test(pathname);
}

async function trustedLocalSessionRejection(response: Response): Promise<boolean> {
  if (response.status !== 401 && response.status !== 403) return false;
  try {
    const body: unknown = await response.clone().json();
    if (!isRecord(body) || !isRecord(body.detail)) return false;
    return (response.status === 401 && body.detail.code === "graph_auth_required")
      || (response.status === 403 && body.detail.code === "graph_auth_csrf_rejected");
  } catch {
    return false;
  }
}

/** @internal Shared transport for API wrappers and transport-boundary verification. */
async function authenticatedApiFetchOnce(path: string, init?: RequestInit, onDispatch?: () => void): Promise<{
  response: Response; csrf: string | null; requestEpoch: number;
}> {
  const target = apiRequestTarget(path, init);
  // Keep immutable request bytes/CAS/correlation for the sole permitted retry.
  const frozenInit = { ...init, headers: headerRecord(init?.headers) };
  const dispatch = async (expectedEpoch?: number) => {
    const method = (frozenInit.method ?? "GET").toUpperCase();
    const guestEpoch = !baseUrl ? guestBuildRequestEpoch(path, method) : null;
    const csrf = target.localGraphRequest && !nativeGraphAccessToken && guestEpoch === null
      ? await ensureNativeGraphSession() : null;
    if (expectedEpoch !== undefined && (nativeGraphSessionEpoch !== expectedEpoch
      || nativeGraphSessionRevoked || nativeGraphAccessToken)) {
      throw new LiveApiError("Local session changed during recovery. Retry deliberately.", 401,
        { code: "local_graph_session_changed" });
    }
    const requestEpoch = nativeGraphSessionEpoch;
    const usedBearer = Boolean(nativeGraphAccessToken);
    const guestCsrf = guestEpoch !== null ? guestBuildCsrf(path, method) : null;
    const dispatchInit: RequestInit = {
      ...frozenInit,
      ...(target.localGraphRequest || target.hostedGraphRequest
        ? { redirect: "error" as const, credentials: "same-origin" as const } : {}),
      ...(target.hostedGraphRequest ? { cache: "no-store" as const, mode: "same-origin" as const } : {}),
      headers: {
        ...(target.hostedGraphRequest ? hostedGraphHeaders(path, {
          ...(HOSTED_PDF_UPLOAD_PATH.test(path) ? {} : { "Content-Type": "application/json" }),
          ...frozenInit.headers,
        }) : nativeGraphHeaders(path, frozenInit.body, {
          "Content-Type": "application/json", ...frozenInit.headers,
          ...(csrf && (frozenInit.method ?? "GET").toUpperCase() !== "GET" ? { "X-DMB-Graph-CSRF": csrf } : {}),
        })),
        ...(guestCsrf ? { "X-DMB-Index-Graph-CSRF": guestCsrf } : {}),
      },
    };
    onDispatch?.();
    const response = await fetch(target.url, dispatchInit);
    if (guestEpoch !== null && !guestBuildEpochCurrent(guestEpoch)) {
      throw new LiveApiError("The guest session changed during this request.", 401, { code: "guest_session_changed" });
    }
    if (guestEpoch !== null && (response.status === 401 || response.status === 403)) {
      const payload: unknown = await response.clone().json().catch(() => null);
      if (isRecord(payload) && isRecord(payload.detail)
          && ["csrf_rejected", "session_expired", "session_unknown", "session_required"].includes(String(payload.detail.code))) {
        markGuestBuildWorldStale(guestEpoch);
        if (guestCsrf) {
          throw new LiveApiError("Your guest session changed. Copy any unsaved text, then reload Build to open the current session.",
            response.status, { code: "guest_session_changed" });
        }
      }
    }
    if (guestEpoch !== null) {
      const assertGuestCurrent = () => {
        if (!guestBuildEpochCurrent(guestEpoch) || frozenInit.signal?.aborted) {
          throw new LiveApiError("The guest session changed during this request.", 401, { code: "guest_session_changed" });
        }
      };
      return { response: admittedReadResponse(response, assertGuestCurrent), csrf: null, requestEpoch, usedBearer: false };
    }
    if (target.hostedGraphRequest) {
      const assertCurrent = () => {
        if (requestEpoch !== nativeGraphSessionEpoch || frozenInit.signal?.aborted) {
          throw new LiveApiError("The signed-in account changed during this request. Check the saved operation before retrying.",
            401, { code: "hosted_graph_session_changed" });
        }
      };
      assertCurrent();
      return { response: admittedReadResponse(response, assertCurrent), csrf: null, requestEpoch, usedBearer: false };
    }
    return { response, csrf, requestEpoch, usedBearer };
  };
  const first = await dispatch();
  if (!target.localGraphRequest || baseUrl || !first.csrf || first.usedBearer
    || nativeGraphAccessToken || nativeGraphSessionRevoked || frozenInit.signal?.aborted
    || !await trustedLocalSessionRejection(first.response)) return first;

  let recovery = nativeGraphSessionRecovery;
  if (!recovery || recovery.fromEpoch !== first.requestEpoch
    || (recovery.connectedEpoch === null
      ? first.requestEpoch !== nativeGraphSessionEpoch
      : recovery.connectedEpoch !== nativeGraphSessionEpoch)) {
    if (first.requestEpoch !== nativeGraphSessionEpoch) return first;
    recovery = { fromEpoch: first.requestEpoch, connectedEpoch: null, request: Promise.resolve("") };
    const owned = recovery;
    owned.request = (async () => {
      if (nativeGraphSessionRequest) await nativeGraphSessionRequest.catch(() => undefined);
      if (nativeGraphSessionRevoked || nativeGraphAccessToken || nativeGraphSessionEpoch !== owned.fromEpoch) {
        throw new LiveApiError("Local session changed during recovery.", 401, { code: "local_graph_session_changed" });
      }
      nativeGraphSessionEpoch += 1;
      startReadWave();
      nativeGraphCsrf = null;
      owned.connectedEpoch = nativeGraphSessionEpoch;
      // Reuse the existing GET → bootstrap POST. Never clear explicit revocation.
      return ensureNativeGraphSession();
    })();
    nativeGraphSessionRecovery = owned;
  }
  try {
    await recovery.request;
  } catch (reason) {
    throw new LiveApiError("Local session recovery failed. Reconnect in Settings.",
      reason instanceof LiveApiError ? reason.status : 0, { code: "local_graph_session_recovery_failed" });
  }
  if (!canRetryLocalSessionRequest(path, frozenInit) || nativeGraphSessionRevoked || nativeGraphAccessToken
    || recovery.connectedEpoch !== nativeGraphSessionEpoch || frozenInit.signal?.aborted) return first;
  return dispatch(recovery.connectedEpoch ?? undefined);
}

/** Exact allowlist of passive reads; commands/provider dispatch never share transport. */
function isShareableRead(path: string, init?: RequestInit): boolean {
  const method = (init?.method ?? "GET").toUpperCase();
  const pathname = path.split("?", 1)[0];
  if (method === "GET" && init?.body == null) return /^\/api\/live\/agent\/worlds\/[^/]+\/conversations\/(?:active|[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12})\/messages$/i.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation$/.test(pathname)
    || pathname === "/api/live/play-runs"
    || pathname === "/api/live/play-active-run"
    || pathname === "/api/live/world-play-runs/v2"
    || pathname === "/api/live/world-play-runs/v2/active"
    || pathname === "/api/live/world-plan-edit/actions"
    || pathname === "/api/live/world-plan-edit/conversation-actions"
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/context-trace$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/context-trace\/[^/]+\/prompt\/[^/]+$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/context-trace\/[^/]+\/source-passages\/[^/]+$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/context-trace\/[^/]+\/(?:identities|(?:native-)?steps\/\d+\/assertion)$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/context-trace\/prompts$/.test(pathname)
    || /^\/api\/live\/agent\/worlds\/[^/]+\/conversation\/turns\/[^/]+\/rules-passages\/[a-f0-9-]+$/.test(pathname)
    || /^\/api\/live\/world-session-evidence(?:\/[^/]+\/revisions\/\d+)?$/.test(pathname)
    || pathname === "/api/live/graph-preview/extraction-runs"
    || /^\/api\/live\/graph-preview\/extraction-runs\/[^/]+\/recap-inspection$/.test(pathname)
    || /^\/api\/live\/graph-preview\/extraction-runs\/[^/]+\/candidate-projection$/.test(pathname)
    || /^\/api\/live\/media\/images\/[^/]+\/metadata$/.test(pathname)
    || /^\/api\/live\/rules\/(?:catalog|books|query|passages\/[a-f0-9]{64})$/.test(pathname);
  if (method !== "POST" || typeof init?.body !== "string") return false;
  const payload = requestBodyRecord(init.body);
  if (pathname === "/api/live/native-graph-explorer/graph"
    || pathname === "/api/live/native-graph-explorer/create-context") {
    return typeof payload?.managed_world_id === "string" && Boolean(payload.managed_world_id.trim());
  }
  if (pathname === "/api/live/native-graph-explorer/operations/read") {
    return typeof payload?.managed_world_id === "string" && Boolean(payload.managed_world_id.trim())
      && typeof payload.operation_id === "string" && Boolean(payload.operation_id.trim());
  }
  return isRecapSelectionContextPath(pathname) || [
      "/api/live/world-graph/projection",
      "/api/live/world-graph/managed-projection",
      "/api/live/world-graph/recap-projection",
      "/api/live/world-graph/retrieval/complete-object",
      "/api/live/world-graph/retrieval/source-anchor/read",
      "/api/live/world-graph/retrieval/recap-context/v2/read",
      "/api/live/graph-preview/existing-object-resolver/candidates",
    ].includes(pathname);
}

/** These allowlisted endpoints return JSON; keep admission valid through body consumption. */
function admittedReadResponse(response: Response, assertCurrent: () => void): Response {
  return new Proxy(response, {
    get(target, property) {
      if (property === "clone") return () => admittedReadResponse(target.clone(), assertCurrent);
      const value = Reflect.get(target, property, target);
      if (typeof value !== "function") return value;
      if (["json", "text", "arrayBuffer", "blob", "formData", "bytes"].includes(String(property))) {
        return async (...args: unknown[]) => {
          assertCurrent();
          const body: unknown = await Reflect.apply(value, target, args);
          assertCurrent();
          return body;
        };
      }
      return value.bind(target);
    },
  });
}

// These POSTs only inspect a saved participant. Sharing the cast URL with
// mutations makes path-only matching unsafe. Unknown shapes stay writes.
function combatSheetInspection(path:string,body:RequestInit["body"]){
  if(typeof body!=="string"||!/^\/api\/live\/combat\/encounters\/[^/?]+\/(inventory|cast)\?world_id=[^&]+$/.test(path))return false;
  try{
    const data=JSON.parse(body);
    if(path.includes("/cast?")&&data?.roster===true&&Object.keys(data).length===1)return true;
    if(!Number.isSafeInteger(data?.revision))return false;
    if(path.includes("/inventory?")){
      const run=data.run;
      if(run!==undefined&&(!run||Object.keys(run).length!==2||
          typeof run.run_id!=="string"||typeof run.scene_id!=="string"))return false;
      return Object.keys(data).length===(run===undefined?4:5)&&Number.isSafeInteger(data.expected_revision)
        &&typeof data.pc_id==="string"&&typeof data.operation_id==="string";
    }
    return Object.keys(data).length===3&&typeof data.actor==="string"
      &&(data.directions===true||data.allowances===true||typeof data.offers==="string");
  }catch{return false;}
}

const nativeGraphQueries = new Set([
  "/api/live/native-source-inspection/coverage",
  "/api/live/native-source-inspection/catalog",
  "/api/live/native-source-inspection/read",
  "/api/live/native-source-inspection/document",
  "/api/live/native-source-inspection/published-recap",
  "/api/live/native-source-inspection/published-recap/objects",
  "/api/live/native-graph-explorer/find",
  "/api/live/native-graph-explorer/recent-connections",
  "/api/live/native-graph-explorer/paths",
  "/api/live/native-graph-explorer/mentions/search",
  "/api/live/native-graph-inspection/catalog",
  "/api/live/native-graph-inspection/read",
  "/api/live/native-graph-inspection/complete-object",
  "/api/live/native-graph-inspection/authoring-identities",
  "/api/live/native-graph-inspection/related-recaps",
  "/api/live/native-graph-inspection/recap-page",
]);

/** @internal Shared transport with access-scoped pending-read acquisition. */
export async function authenticatedApiFetch(path: string, init?: RequestInit, onDispatch?: () => void): Promise<{
  response: Response; csrf: string | null; requestEpoch: number;
}> {
  // Validate the destination before touching a shared acquisition.
  const target = apiRequestTarget(path, init);
  const localCatalogRead = isLoopbackApiDestination(target.url) && path === "/api/live/world-containers"
    && (init?.method ?? "GET").toUpperCase() === "GET" && init?.body == null;
  const hostedCatalogRead = target.hostedGraphRequest && hostedGraphSubject !== null
    && path === "/api/live/world-containers" && (init?.method ?? "GET").toUpperCase() === "GET";
  const method = (init?.method ?? "GET").toUpperCase();
  const inspectionRead = method === "POST" && nativeGraphQueries.has(path);
  // Library discovery is passive. Keep peer Home and drawer reads in one wave.
  const pendingRead = method === "POST" && path === deletionPath && init?.body === JSON.stringify({action:"pending"});
  const shareInspection = inspectionRead && typeof init?.body === "string" && !onDispatch
    && (target.hostedGraphRequest ? hostedGraphSubject !== null : target.localGraphRequest)
    && guestBuildRequestEpoch(path, method) === null;
  if (!localCatalogRead && !hostedCatalogRead && !shareInspection && !isShareableRead(path, init)) {
    // Even an unshared inspection is passive. Keep other readers in the same wave.
    if (["GET", "HEAD"].includes(method) || inspectionRead || pendingRead
      || (method === "POST" && combatSheetInspection(path,init?.body))) {
      return authenticatedApiFetchOnce(path, init, onDispatch);
    }
    startReadWave();
    try {
      return await authenticatedApiFetchOnce(path, init, onDispatch);
    } finally {
      // Reads begun during a write may observe its predecessor, even when they
      // resolve after it. Post-write refreshes need their own acquisition wave.
      // Also invalidate on an uncertain transport failure; never infer no write.
      startReadWave();
    }
  }
  const { signal, ...callerOptions } = init ?? {};
  const options = { ...callerOptions, headers: headerRecord(callerOptions.headers) };
  const headers = Array.from(new Headers(options.headers).entries()).sort(([a], [b]) => a.localeCompare(b));
  const acquisitionEpoch = nativeGraphSessionEpoch;
  const requestOptions = Object.entries({ ...options, method: (options.method ?? "GET").toUpperCase(), headers })
    .sort(([a], [b]) => a.localeCompare(b));
  // A deliberate catalog recheck must not rejoin a stalled pre-reconnect
  // read, even if another page still owns it. Keep the same admission checks.
  const key = (localCatalogRead || hostedCatalogRead) && init?.cache === "reload"
    ? Symbol("World catalog recheck")
    : JSON.stringify([baseUrl, acquisitionEpoch, path, requestOptions]);
  const result = await shareInFlightRead(key, ownedSignal => {
    if (acquisitionEpoch !== nativeGraphSessionEpoch || !localCatalogRead && !target.hostedGraphRequest && nativeGraphSessionRevoked) {
      throw new LiveApiError("Local session changed before this read. Retry deliberately.", 401,
        { code: "local_graph_session_changed" });
    }
    return authenticatedApiFetchOnce(path, { ...options, signal: ownedSignal });
  }, signal, value => ({ ...value, response: value.response.clone() }));
  const assertCurrent = () => {
    if (signal?.aborted) throw signal.reason ?? new DOMException("Read cancelled", "AbortError");
    if (result.requestEpoch !== nativeGraphSessionEpoch || !localCatalogRead && !target.hostedGraphRequest && nativeGraphSessionRevoked) {
      throw new LiveApiError("Local session changed during this read. Retry deliberately.", 401,
        { code: "local_graph_session_changed" });
    }
  };
  assertCurrent();
  const { response } = result;
  return { ...result, response: response.ok ? admittedReadResponse(response, assertCurrent) : response };
}

export const historyRequestHeader = "x-buddy-history-request";

interface ReadObservation {
  receiptHeader: string;
  startRequest: () => ((serverRequestId?: string) => void) | undefined;
  startJson: () => (() => void) | undefined;
}

export async function apiFetch<T>(path: string, init?: RequestInit, decode?: (response:Response, assertCurrent:()=>void)=>Promise<T>,
  onDispatch?: () => void, observation?: ReadObservation): Promise<T> {
  const finishRequest = observation?.startRequest();
  let result: Awaited<ReturnType<typeof authenticatedApiFetch>>;
  try { result = await authenticatedApiFetch(path, init, onDispatch); }
  catch (error) { finishRequest?.(); throw error; }
  const { response, csrf, requestEpoch } = result;
  if (observation && finishRequest) finishRequest(response.headers.get(observation.receiptHeader) ?? undefined);
  if (!response.ok) {
    blockStaleNativeGraphSession(response.status, csrf, requestEpoch);
    let detail = response.statusText;
    let errorOptions: LiveApiErrorOptions | undefined;
    try {
      const body = await parseJsonBody<{
        detail?: unknown;
        message?: unknown;
        schema?: unknown;
        code?: unknown;
        diagnostics?: unknown;
      }>(response);
      if (typeof body.message === "string") {
        detail = body.message;
        errorOptions = {
          ...parseWorldGraphErrorFields(body),
          planContextFailure: parsePlanWorldGraphContextFailure(body, response.status),
        };
      } else if (typeof body.detail === "string") {
        detail = body.detail;
        errorOptions = {
          ...parseWorldGraphErrorFields(body),
          planContextFailure: parsePlanWorldGraphContextFailure(body, response.status),
        };
      } else if (body.detail != null && typeof body.detail === "object") {
        const detailObj = body.detail as {
          code?: unknown;
          message?: unknown;
          schema?: unknown;
          diagnostics?: unknown;
        };
        if (typeof detailObj.message === "string") {
          detail = detailObj.message;
        } else if (response.status === 401 && detailObj.code === "authentication_required") {
          detail = "Please sign in again to continue.";
        } else {
          detail = JSON.stringify(body.detail);
        }
        errorOptions = {
          ...parseWorldGraphErrorFields({
            ...body,
            ...detailObj,
          }),
          planContextFailure: parsePlanWorldGraphContextFailure(body, response.status),
        };
        if (!errorOptions.code && typeof detailObj.code === "string") {
          errorOptions = { ...errorOptions, code: detailObj.code, diagnostics: null };
        }
      } else if (body.detail != null) {
        detail = JSON.stringify(body.detail);
        errorOptions = {
          ...parseWorldGraphErrorFields(body),
          planContextFailure: parsePlanWorldGraphContextFailure(body, response.status),
        };
      }
    } catch (parseError) {
      if (parseError instanceof Error) {
        detail = parseError.message;
      }
    }
    throw new LiveApiError(detail, response.status, errorOptions);
  }
  if(decode){
    try{return await decode(response,()=>{
      if(requestEpoch!==nativeGraphSessionEpoch||nativeGraphSessionRevoked)
        throw new LiveApiError("Local session changed during this reply. Check the saved request.",401,{code:"local_graph_session_changed"});
    });}finally{startReadWave();}
  }
  const finishJson = observation?.startJson();
  if (!finishJson) return parseJsonBody<T>(response);
  try { return await parseJsonBody<T>(response); }
  finally { finishJson(); }
}

/** Lifecycle statuses that may carry a typed publication envelope, including integrity (500). */
const PUBLICATION_TYPED_STATUSES = new Set([200, 201, 404, 409, 500, 503]);

export function isRecord(body: unknown): body is Record<string, unknown> {
  return typeof body === "object" && body !== null && !Array.isArray(body);
}

export async function publicationFetch<T extends { schema: string; result_label: string }>(
  path: string,
  init: RequestInit | undefined,
  validate: (body: unknown, status: number) => T | null,
): Promise<T> {
  const { response, csrf, requestEpoch } = await authenticatedApiFetch(path, init);
  blockStaleNativeGraphSession(response.status, csrf, requestEpoch);

  let body: unknown;
  try {
    body = await parseJsonBody<unknown>(response);
  } catch (parseError) {
    const message = parseError instanceof Error ? parseError.message : String(parseError);
    throw new LiveApiError(message, response.status);
  }

  if (PUBLICATION_TYPED_STATUSES.has(response.status)) {
    const validated = validate(body, response.status);
    if (validated) {
      return validated;
    }
    throw new LiveApiError(
      "Publication response failed schema, result_label, status, or record validation",
      response.status,
    );
  }

  let detail = response.statusText;
  if (isRecord(body)) {
    if (typeof body.message === "string") {
      detail = body.message;
    } else if (typeof body.detail === "string") {
      detail = body.detail;
    }
  }

  throw new LiveApiError(detail, response.status);
}

let projectionInvalidationTarget: Window | null = null;

/** Retire pre-commit sharing, without retaining projection values or refetching owners. */
export function ensureProjectionRevisionInvalidation(): void {
  const target = typeof window === "undefined" ? null : window;
  if (projectionInvalidationTarget === target) return;
  projectionInvalidationTarget?.removeEventListener(WORLD_GRAPH_REVISION_COMMITTED_EVENT, startReadWave, true);
  projectionInvalidationTarget = target;
  target?.addEventListener(WORLD_GRAPH_REVISION_COMMITTED_EVENT, startReadWave, true);
}

// Invalidate before current bubble-phase consumers synchronously refresh.
ensureProjectionRevisionInvalidation();

if (import.meta.hot) import.meta.hot.dispose(() => {
  projectionInvalidationTarget?.removeEventListener(WORLD_GRAPH_REVISION_COMMITTED_EVENT, startReadWave, true);
  projectionInvalidationTarget = null;
});
