import type { PdfLocator } from "./retainedPdfRegions";
import {verifyNativeThreatReply,type NativeThreatReply,type PreparedNativeThreat,type PublishedNativeThreat} from './nativeThreatCreation';
import type {NativeSourceCatalog,NativeSourceBody,NativeSourceDocument,NativeSourceSelection,PublishedNativeRecap} from './nativeSourceInspection';
import type {InspectionScope,InspectionPin,InspectionSelection,NativeGraphObjectIndex,NativeGraphCatalog,NativeGraphEntity,NativeGraphSource,NativeGraphPdfRegion} from "./nativeGraphInspection";
import type {
  ArtifactReadResponse,
  CapabilityReadResponse,
  LiveEventsResponse,
  LiveJobsResponse,
  PlanViewProjection,
  ManagedWorldPlanContextV2,
  ProjectionCommand,
  ProjectionWriteResult,
  ProjectionTarget,
  CitationSourceRequest,
  CitationSourceResponse,
  CitationFreshnessRequest,
  CitationFreshnessResponse,
  LiveQueryResponse,
  WorldAgentConversationHistoryResponse,
  WorldAgentNewConversationRequestV1,
  WorldAgentNewConversationResponseV1,
  WorldAgentNewConversationStatusV1,
  WorldCommandResolutionRequestV1,
  WorldCommandResolutionResponseV1,
  PlanDocumentEditProposalRequest,
  PlanDocumentEditProposalResponse,
  WorldPlanActionProjectionPage,
  WorldPlanActionConversationProjectionPage,
  LiveSurfaceResponse,
  GeneratedStatblockDetailResponse,
  GeneratedStatblockListResponse,
  IngestionSourceBundle,
  ResolvedRollResponse,
  SurfaceLayout,
  ListStatblockDraftsResponse,
  ReadStatblockDraftResponse,
  StatblockRetrievalActivationResponse,
  StatblockRetrievalVerifyRequest,
  StatblockRetrievalVerifyResponse,
  StoreStatblockDraftRequest,
  StoreStatblockDraftResponse,
  StatblockWorkbenchCommandRequest,
  StatblockWorkbenchCommandResponse,
  StatblockWorkbenchSampleResponse,
  AuthoredPageSaveRequest,
  PlanEditorSaveRequest,
  TiptapMarkdownWriteCommitRequest,
  TiptapMarkdownWriteCommitResponse,
  TiptapMarkdownWritePrepareRequest,
  TiptapMarkdownWritePrepareResponse,
  ExtractionRunLaunchRequest,
  ExtractionRunLaunchResponse,
  ExtractionRunStatusResponse,
  HistoricalRecapWorldProjectionResponse,
  WorkspaceDocumentRecord,
  WorkspaceDocumentsListResponse,
  WorkspaceDocumentSnapshot,
  NativeWorldSourceAdmissionStatus,
  WorkspaceCommittedRevision,
  WorldOwnedRunbookCommittedRevisionV2,
  PlayActiveRunState,
  WorldPlayActiveRunStateV2,
  PlayRunRecord,
  WorldPlayRunRecordV2,
  WorldPlayRunsListResponseV2,
  PlayRunsListResponse,
  PlayRunReferenceManifest,
  CreatePlayRunRequest,
  ReplacePlayRunProgressRequest,
  RebasePlayRunRequest,
  CreateWorkspaceDocumentRequest,
  UpdateWorkspaceDocumentMetadataRequest,
  WorldPlanOption,
  WorldOwnedPlanRecordV2,
  WorldOwnedPlanMarkdownWriteCommitResponseV2,
  WorldOwnedRunbookRecordV2,
  WorldOwnedRunbooksResponseV2,
  WorldOwnedRunbookSnapshotV2,
  WorldOwnedRunbookMarkdownWriteCommitResponseV2,
  GraphPreviewSurfaceResponse,
  GraphIngestRunsResponse,
  GoldGraphProjectionResponse,
  GraphReviewExistingObjectResolverRequest,
  GraphReviewExistingObjectResolverResponse,
  GraphObjectAuthoringCommitRequest,
  GraphObjectAuthoringCommitResponse,
  GraphObjectAuthoringPrepareRequest,
  GraphObjectAuthoringPrepareResponse,
  GoldReviewCompareResponse,
  GoldReviewEvidenceDiffResponse,
  GoldReviewSessionsResponse,
  VocabularyAblationDogfoodResponse,
  ManualReviewBedDetail,
  ManualReviewBedsResponse,
  RecapArtifactsListResponse,
  RecapGraphPresentationResponse,
  RecapGraphQuery,
  WorldGraphProjection,
  WorldGraphProjectionRequest,
  ManagedWorldGraphProjectionRequest,
  ManagedWorldGraphProjectionResponse,
  WorldGraphObjectProjectionRequest,
  WorldGraphObjectProjectionResult,
  WorldGraphRecapProjection,
  WorldGraphSourceAnchorReadRequest,
  WorldGraphSourceAnchorReadResponse,
  WorldGraphRecapContextReadRequestV2,
  WorldGraphRecapContextReadResponseV2,
  PartyRegistrySurfaceResponse,
  PartyRegistrySessionRosterWriteCommitRequest,
  PartyRegistrySessionRosterWriteCommitResponse,
  PartyRegistrySessionRosterWritePrepareRequest,
  PartyRegistrySessionRosterWritePrepareResponse,
  CreateThreatDraftRequest,
  GenerateThreatDraftCandidateRequestV1,
  GenerateThreatDraftCandidateResponseV1,
  ThreatDraft,
  ReviseCandidateFromEditedDefinitionRequestV1,
  ReviseCandidateFromEditedDefinitionResponseV1,
  ReadStatblockCandidateResponseV1,
  ValidateDefinitionBuddyRequestV1,
  ValidateDefinitionBuddyResponseV1,
  AcceptThreatDraftMechanicsRequestV1,
  AcceptThreatDraftMechanicsResponseV1,
  BuildSourceNavigationResponse,
  ReadAcceptanceOperationResponseV1,
  StatblockIntegrationReadinessV1,
  ThreatQueryHydrationRequestV1,
  ThreatQueryHydrationResponseV1,
} from "./types";
import type { ObserveHistoryStep } from "../agentInteraction/browserReplyTiming";
import {
  apiFetch, authenticatedApiFetch, DEFAULT_PLANNING_MANIFEST_PATH, ensureProjectionRevisionInvalidation,
  AUTHORED_PAGE_SAVE_PATH,
  PLAN_EDITOR_SAVE_PATH,
  getNativeGraphAccessGeneration, historyRequestHeader, LiveApiError, usesLoopbackLiveApi,
} from "./liveTransport";

// Keep one public API while allowing the bundler to defer workspace-only calls.
export {
  apiFetch, authenticatedApiFetch, connectNativeGraphSession, DEFAULT_PLANNING_MANIFEST_PATH,
  ensureNativeGraphSession, getNativeGraphAccessGeneration, historyRequestHeader, invalidateHostedGraphAccess,
  isRecord, isValidWorldPlanGraphContextFailure, LiveApiError, type LiveApiErrorDiagnostic, type LiveApiErrorOptions,
  NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, publicationFetch, revokeNativeGraphSession, setNativeGraphAccessToken,
  usesLoopbackLiveApi, worldTurnStreamError,
} from "./liveTransport";
export * from "./entryApi";

export async function getSurface(): Promise<LiveSurfaceResponse> {
  return apiFetch<LiveSurfaceResponse>("/api/live/surface");
}

export async function getSurfaceSessionViews(): Promise<LiveSurfaceResponse & LiveEventsResponse & LiveJobsResponse & { plan_view: PlanViewProjection }> {
  const surface = await apiFetch<LiveSurfaceResponse & Partial<LiveEventsResponse & LiveJobsResponse & { plan_view: PlanViewProjection }>>(
    "/api/live/surface?include_session_views=true",
  );
  if (surface.events && surface.jobs && surface.plan_view) {
    return { ...surface, events: surface.events, jobs: surface.jobs, plan_view: surface.plan_view };
  }

  const [events, jobs, planView] = await Promise.all([getEvents(), getJobs(), getPlanView()]);
  return { ...surface, ...events, ...jobs, plan_view: planView };
}

export async function getEvents(since?: string): Promise<LiveEventsResponse> {
  const query = since ? `?since=${encodeURIComponent(since)}` : "";
  return apiFetch<LiveEventsResponse>(`/api/live/events${query}`);
}

export async function getJobs(): Promise<LiveJobsResponse> {
  return apiFetch<LiveJobsResponse>("/api/live/jobs");
}

export async function getPlanView(worldId?: string | null, signal?: AbortSignal): Promise<PlanViewProjection> {
  return apiFetch<PlanViewProjection>(
    worldId ? `/api/live/plan-view?world_id=${encodeURIComponent(worldId)}` : "/api/live/plan-view",
    signal ? { signal } : undefined,
  );
}

export async function getManagedWorldPlanContext(worldId: string, signal?: AbortSignal): Promise<ManagedWorldPlanContextV2> {
  const query = new URLSearchParams({ scope_mode: "world", world_id: worldId });
  return apiFetch<ManagedWorldPlanContextV2>(`/api/live/plan-view?${query.toString()}`, { signal });
}

export async function getPartyRegistry(
  campaignId: string,
  session: number,
): Promise<PartyRegistrySurfaceResponse> {
  const params = new URLSearchParams({
    campaign_id: campaignId,
    session: String(session),
  });
  return apiFetch<PartyRegistrySurfaceResponse>(`/api/live/party-registry?${params.toString()}`);
}

export async function preparePartyRegistrySessionRosterWrite(
  body: PartyRegistrySessionRosterWritePrepareRequest,
): Promise<PartyRegistrySessionRosterWritePrepareResponse> {
  return apiFetch<PartyRegistrySessionRosterWritePrepareResponse>(
    "/api/live/party-registry/session-roster/prepare",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
}

export async function commitPartyRegistrySessionRosterWrite(
  body: PartyRegistrySessionRosterWriteCommitRequest,
): Promise<PartyRegistrySessionRosterWriteCommitResponse> {
  return apiFetch<PartyRegistrySessionRosterWriteCommitResponse>(
    "/api/live/party-registry/session-roster/commit",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
}

function recapGraphQueryString(query?: RecapGraphQuery): string {
  if (!query) {
    return "";
  }
  const params = new URLSearchParams();
  if (query.run_dir) params.set("run_dir", query.run_dir);
  if (query.artifact_id) params.set("artifact_id", query.artifact_id);
  if (query.campaign_id) params.set("campaign_id", query.campaign_id);
  if (query.session_id) params.set("session_id", query.session_id);
  const serialized = params.toString();
  return serialized ? `?${serialized}` : "";
}

export async function getRecapArtifacts(campaignId?: string): Promise<RecapArtifactsListResponse> {
  const query = campaignId ? `?campaign_id=${encodeURIComponent(campaignId)}` : "";
  return apiFetch<RecapArtifactsListResponse>(`/api/live/graph-preview/artifacts${query}`);
}

export async function getGraphPreviewLatest(
  runDir?: string,
  query?: Omit<RecapGraphQuery, "run_dir">,
): Promise<GraphPreviewSurfaceResponse> {
  const params = new URLSearchParams();
  if (runDir) params.set("run_dir", runDir);
  if (query?.artifact_id) params.set("artifact_id", query.artifact_id);
  if (query?.campaign_id) params.set("campaign_id", query.campaign_id);
  if (query?.session_id) params.set("session_id", query.session_id);
  const suffix = params.toString() ? `?${params.toString()}` : "";
  return apiFetch<GraphPreviewSurfaceResponse>(`/api/live/graph-preview/latest${suffix}`);
}

export async function getRecapGraphPresentation(
  query?: RecapGraphQuery,
): Promise<RecapGraphPresentationResponse> {
  return apiFetch<RecapGraphPresentationResponse>(
    `/api/live/graph-preview/recap${recapGraphQueryString(query)}`,
  );
}

export interface GraphIngestRunsQuery {
  campaignId?: string;
  sessionId?: string;
  sourceRecapPath?: string;
  sourceRecapSha256?: string;
  status?: string;
  requirePreviewUnionStore?: boolean;
}

export async function getGraphIngestRuns(query: GraphIngestRunsQuery = {}): Promise<GraphIngestRunsResponse> {
  const params = new URLSearchParams();
  if (query.campaignId) params.set("campaign_id", query.campaignId);
  if (query.sessionId) params.set("session_id", query.sessionId);
  if (query.sourceRecapPath) params.set("source_recap_path", query.sourceRecapPath);
  if (query.sourceRecapSha256) params.set("source_recap_sha256", query.sourceRecapSha256);
  if (query.status) params.set("status", query.status);
  if (query.requirePreviewUnionStore != null) {
    params.set("require_preview_union_store", String(query.requirePreviewUnionStore));
  }
  const suffix = params.toString() ? `?${params.toString()}` : "";
  return apiFetch<GraphIngestRunsResponse>(`/api/live/graph-preview/graph-ingest/runs${suffix}`);
}

export interface GoldReviewCompareQuery {
  campaignId: string;
  sessionId: string;
  manifestPath?: string;
}

export async function getGoldReviewSessions(): Promise<GoldReviewSessionsResponse> {
  return apiFetch<GoldReviewSessionsResponse>("/api/live/graph-preview/gold-review/sessions");
}

export async function getGoldReviewCompare(query: GoldReviewCompareQuery): Promise<GoldReviewCompareResponse> {
  const params = new URLSearchParams({
    campaign_id: query.campaignId,
    session_id: query.sessionId,
  });
  if (query.manifestPath) params.set("manifest_path", query.manifestPath);
  return apiFetch<GoldReviewCompareResponse>(
    `/api/live/graph-preview/gold-review/compare?${params.toString()}`,
  );
}

export interface GoldReviewEvidenceQuery extends GoldReviewCompareQuery {
  objectKind: string;
  objectId: string;
}

export async function getGoldReviewEvidence(
  query: GoldReviewEvidenceQuery,
): Promise<GoldReviewEvidenceDiffResponse> {
  const params = new URLSearchParams({
    campaign_id: query.campaignId,
    session_id: query.sessionId,
    object_kind: query.objectKind,
    object_id: query.objectId,
  });
  if (query.manifestPath) params.set("manifest_path", query.manifestPath);
  return apiFetch<GoldReviewEvidenceDiffResponse>(
    `/api/live/graph-preview/gold-review/evidence?${params.toString()}`,
  );
}

export interface GoldReviewVocabularyAblationQuery {
  campaignId: string;
  sessionId: string;
}

export async function getGoldReviewVocabularyAblation(
  query: GoldReviewVocabularyAblationQuery,
): Promise<VocabularyAblationDogfoodResponse> {
  const params = new URLSearchParams({
    campaign_id: query.campaignId,
    session_id: query.sessionId,
  });
  return apiFetch<VocabularyAblationDogfoodResponse>(
    `/api/live/graph-preview/gold-review/vocabulary-ablation?${params.toString()}`,
  );
}

export async function getManualReviewBeds(): Promise<ManualReviewBedsResponse> {
  return apiFetch<ManualReviewBedsResponse>("/api/live/graph-preview/manual-review/beds");
}

export async function getManualReviewBed(bedId: string): Promise<ManualReviewBedDetail> {
  return apiFetch<ManualReviewBedDetail>(
    `/api/live/graph-preview/manual-review/beds/${encodeURIComponent(bedId)}`,
  );
}

export async function postWorldGraphProjection(
  request: WorldGraphProjectionRequest,
  signal?: AbortSignal,
): Promise<WorldGraphProjection> {
  ensureProjectionRevisionInvalidation();
  return apiFetch<WorldGraphProjection>("/api/live/world-graph/projection", {
    signal,
    method: "POST",
    body: JSON.stringify(request),
  });
}

export async function postManagedWorldGraphProjection(
  request: ManagedWorldGraphProjectionRequest,
  signal?: AbortSignal,
): Promise<ManagedWorldGraphProjectionResponse> {
  ensureProjectionRevisionInvalidation();
  // The strict server model defaults both optional fields to null. Encode that
  // identity once so equivalent producers can share a pending read. Preserve
  // unexpected runtime fields for the server's extra=forbid validation.
  const { schema, managedWorldId, revisionPin = null, queryText = null, ...extra } = request;
  return apiFetch<ManagedWorldGraphProjectionResponse>(
    "/api/live/world-graph/managed-projection",
    {
      signal,
      method: "POST",
      body: JSON.stringify({ schema, managedWorldId, revisionPin, queryText, ...extra }),
    },
  );
}

export async function postNativeWorldGraphCompleteObject(
  request: WorldGraphObjectProjectionRequest,
  scope?: InspectionPin,
  signal?: AbortSignal,
): Promise<WorldGraphObjectProjectionResult> {
  return apiFetch<WorldGraphObjectProjectionResult>(
    "/api/live/native-graph-inspection/complete-object",
    {
      signal,
      method: "POST",
      body: JSON.stringify({ request, scope }),
    },
  );
}

export async function postWorldGraphCompleteObject(
  request: WorldGraphObjectProjectionRequest,
): Promise<WorldGraphObjectProjectionResult> {
  return apiFetch<WorldGraphObjectProjectionResult>(
    "/api/live/world-graph/retrieval/complete-object",
    {
      method: "POST",
      body: JSON.stringify(request),
    },
  );
}

export async function postWorldGraphRecapProjection(
  request: WorldGraphProjectionRequest,
): Promise<WorldGraphRecapProjection> {
  ensureProjectionRevisionInvalidation();
  return apiFetch<WorldGraphRecapProjection>("/api/live/world-graph/recap-projection", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export async function resolveGraphReviewExistingObjectCandidates(
  request: GraphReviewExistingObjectResolverRequest,
): Promise<GraphReviewExistingObjectResolverResponse> {
  return apiFetch<GraphReviewExistingObjectResolverResponse>(
    "/api/live/graph-preview/existing-object-resolver/candidates",
    { method: "POST", body: JSON.stringify(request) },
  );
}

export interface GoldGraphProjectionQuery {
  campaignId: string;
  sessionId: string;
}

export async function getGraphObjectAuthoringKinds(worldId?: string): Promise<{objectKinds: string[]}> {
  return apiFetch<{objectKinds: string[]}>("/api/live/graph-authoring/object-kinds" + (worldId ? `?world_id=${encodeURIComponent(worldId)}` : ""));
}

export async function prepareGraphObjectAuthoringWrite(
  request: GraphObjectAuthoringPrepareRequest,
): Promise<GraphObjectAuthoringPrepareResponse> {
  return apiFetch<GraphObjectAuthoringPrepareResponse>(
    "/api/live/graph-authoring/prepare",
    { method: "POST", body: JSON.stringify(request) },
  );
}

export async function commitGraphObjectAuthoringWrite(
  request: GraphObjectAuthoringCommitRequest,
): Promise<GraphObjectAuthoringCommitResponse> {
  return apiFetch<GraphObjectAuthoringCommitResponse>(
    "/api/live/graph-authoring/commit",
    { method: "POST", body: JSON.stringify(request) },
  );
}

export async function getGoldGraphProjection(
  query: GoldGraphProjectionQuery,
  signal?: AbortSignal,
): Promise<GoldGraphProjectionResponse> {
  const params = new URLSearchParams({
    campaign_id: query.campaignId,
    session_id: query.sessionId,
  });
  return apiFetch<GoldGraphProjectionResponse>(
    `/api/live/graph-preview/gold-review/projection?${params.toString()}`,
    { signal },
  );
}

export async function getBuildSourceNavigation(args: {
  sourceArtifactId: string;
  sourceSpanRefId: string;
}): Promise<BuildSourceNavigationResponse> {
  const params = new URLSearchParams({
    source_artifact_id: args.sourceArtifactId,
    source_span_ref_id: args.sourceSpanRefId,
  });
  return apiFetch<BuildSourceNavigationResponse>(
    `/api/live/source-navigation?${params.toString()}`,
  );
}

export function getSourceSessions(campaignId: string, signal?: AbortSignal): Promise<number[]> {
  const query = new URLSearchParams({ campaign_id: campaignId });
  return apiFetch<number[]>(`/api/live/source-bundle/sessions?${query}`, { signal });
}

export async function getSourceBundle(
  scope = "campaign-ingested",
  campaignId?: string,
): Promise<IngestionSourceBundle> {
  const query = new URLSearchParams({ scope });
  if (campaignId) query.set("campaign_id", campaignId);
  return apiFetch<IngestionSourceBundle>(`/api/live/source-bundle?${query.toString()}`);
}

export async function getArtifact(
  target: Pick<ProjectionTarget, "target_type" | "target_id">,
): Promise<ArtifactReadResponse> {
  const query = new URLSearchParams({
    target_type: target.target_type,
    target_id: target.target_id,
  });
  return apiFetch<ArtifactReadResponse>(`/api/live/artifact?${query.toString()}`);
}

export async function getCapabilities(
  target: Pick<ProjectionTarget, "target_type" | "target_id">,
): Promise<CapabilityReadResponse> {
  const query = new URLSearchParams({
    target_type: target.target_type,
    target_id: target.target_id,
  });
  return apiFetch<CapabilityReadResponse>(`/api/live/capabilities?${query.toString()}`);
}

export async function postCommand(command: ProjectionCommand): Promise<ProjectionWriteResult> {
  return apiFetch<ProjectionWriteResult>("/api/live/commands", {
    method: "POST",
    body: JSON.stringify(command),
  });
}

export async function postCitationSource(
  request: CitationSourceRequest,
): Promise<CitationSourceResponse> {
  return apiFetch<CitationSourceResponse>("/api/live/citation-source", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export async function postCitationFreshness(
  request: CitationFreshnessRequest,
): Promise<CitationFreshnessResponse> {
  return apiFetch<CitationFreshnessResponse>("/api/live/citation-freshness", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export async function postWorldGraphSourceAnchorRead(
  request: WorldGraphSourceAnchorReadRequest,
  saved?: { worldId: string; claimId: string } & ({ turnId: string } | { actionId: string }),
): Promise<WorldGraphSourceAnchorReadResponse> {
  if (saved && !usesLoopbackLiveApi()) {
    const query = new URLSearchParams({ claim_id: saved.claimId, anchor_id: request.anchorId });
    const subject = "actionId" in saved ? `plan-proposals/${encodeURIComponent(saved.actionId)}`
      : `conversation/turns/${encodeURIComponent(saved.turnId)}`;
    return apiFetch<WorldGraphSourceAnchorReadResponse>(
      `/api/live/agent/worlds/${encodeURIComponent(saved.worldId)}/${subject}/graph-evidence?${query}`,
    );
  }
  return apiFetch<WorldGraphSourceAnchorReadResponse>(
    "/api/live/world-graph/retrieval/source-anchor/read",
    {
      method: "POST",
      body: JSON.stringify(request),
    },
  );
}

export async function postWorldGraphRecapContextReadV2(
  request: WorldGraphRecapContextReadRequestV2,
  saved?: { worldId: string; turnId: string; claimId: string },
): Promise<WorldGraphRecapContextReadResponseV2> {
  if (saved) {
    const query = new URLSearchParams({ claim_id: saved.claimId, anchor_id: request.contextAnchorId });
    if (request.continuation) query.set("continuation", request.continuation);
    return apiFetch<WorldGraphRecapContextReadResponseV2>(
      `/api/live/agent/worlds/${encodeURIComponent(saved.worldId)}/conversation/turns/${encodeURIComponent(saved.turnId)}/graph-evidence?${query}`,
    );
  }
  throw new LiveApiError("Open related recap context from a saved answer.", 410, {
    code: "recap_context_retired",
  });
}

export function getWorldTurnOutcome(world: string, turn: string, conversation: string | null,
  options?: {statusOnly?: boolean; signal?: AbortSignal}): Promise<unknown> {
  const query = new URLSearchParams({client_turn_id: turn});
  if (conversation) query.set("expected_conversation_id", conversation);
  if (options?.statusOnly) query.set("view", "status");
  return apiFetch(`/api/live/agent/worlds/${encodeURIComponent(world)}/conversations/turn-outcome?${query}`, {
    signal:options?.signal, headers:{"X-Buddy-Loose-Ends":"1"},
  });
}

export async function getWorldAgentTurnContextTrace(worldId: string, turnId: string, signal?: AbortSignal) {
  return apiFetch<import('./buddyContextTraceTypes').WorldAgentTurnContextTraceResponse>(
    `/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/context-trace`,
    signal ? { signal } : undefined,
  );
}

export function getWorldAgentReplayAssertion(worldId: string, turnId: string, traceId: string,
  sequence: number, assertionId: string, signal: AbortSignal) {
  const query = new URLSearchParams({ assertion_id: assertionId });
  return apiFetch<import('./buddyContextTraceTypes').BuddyReplayAssertionResponse>(
    `/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/context-trace/${encodeURIComponent(traceId)}/steps/${sequence}/assertion?${query}`,
    { signal, cache: 'no-store' },
  );
}

export function getWorldAgentReplayIdentities(worldId: string, turnId: string, traceId: string, signal: AbortSignal, offset = 0) {
  return apiFetch<{
    world_id: string; turn_id: string; trace_id: string
    next_offset?: number | null
    identities: { node_id: string; label: string; kind: string }[]
  }>(
    `/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/context-trace/${encodeURIComponent(traceId)}/identities${offset ? `?offset=${offset}` : ""}`,
    { signal, cache: 'no-store' },
  );
}

export function getWorldAgentNativeReplayAssertion(worldId: string, turnId: string, traceId: string,
  sequence: number, assertionId: string, signal: AbortSignal) {
  const query = new URLSearchParams({ assertion_id: assertionId });
  return apiFetch<import('./buddyContextTraceTypes').BuddyReplayNativeAssertionResponse>(
    `/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/context-trace/${encodeURIComponent(traceId)}/native-steps/${sequence}/assertion?${query}`,
    { signal, cache: 'no-store' },
  );
}

export async function getWorldAgentHistoricalSourcePassage(reference: import('./buddyContextTraceTypes').BuddyHistoricalSourceReference, signal?: AbortSignal) {
  const query = new URLSearchParams({ conversation_id: reference.conversation_id, attempt: String(reference.attempt),
    source_read_id: reference.source_read_id, content_sha256: reference.content_sha256 });
  return apiFetch<import('./buddyContextTraceTypes').BuddyHistoricalSourcePassageResponse>(
    `/api/live/agent/worlds/${encodeURIComponent(reference.world_id)}/conversation/turns/${encodeURIComponent(reference.turn_id)}/context-trace/${encodeURIComponent(reference.trace_id)}/source-passages/${encodeURIComponent(reference.source_read_event_id)}?${query}`,
    { signal, cache: 'no-store' },
  );
}

export async function getWorldAgentTurnPrompt(worldId: string, turnId: string, traceId: string, providerAttemptId: string, signal?: AbortSignal) {
  return apiFetch<import('./buddyContextTraceTypes').BuddyPromptEvidence>(
    `/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/context-trace/${encodeURIComponent(traceId)}/prompt/${encodeURIComponent(providerAttemptId)}`,
    { signal, cache: 'no-store' },
  );
}

export async function getWorldAgentTurnPrompts(
  worldId: string,
  turnId: string,
  prompts: { trace_id: string; provider_attempt_id: string }[],
  signal?: AbortSignal,
) {
  return apiFetch<{
    schema: 'dmb_agent_prompt_evidence_batch_v1';
    results: (import('./buddyContextTraceTypes').BuddyPromptEvidence | { unavailable: string })[];
  }>(
    `/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/context-trace/prompts`,
    { method: 'POST', body: JSON.stringify({ prompts }), signal, cache: 'no-store' },
  );
}

export interface WorldAgentConversationHistoryOptions {
  limit?: number;
  beforeSequence?: number;
  includeTurnCorrelation?: boolean;
  signal?: AbortSignal;
  observe?: ObserveHistoryStep;
}

export async function getWorldAgentConversationHistory(
  worldId: string,
  options: WorldAgentConversationHistoryOptions = {},
): Promise<WorldAgentConversationHistoryResponse> {
  const query = new URLSearchParams();
  if (options.limit !== undefined) query.set("limit", String(options.limit));
  if (options.beforeSequence !== undefined) query.set("before_sequence", String(options.beforeSequence));
  if (options.includeTurnCorrelation === true) query.set("include_turn_correlation", "true");
  const suffix = query.size ? `?${query.toString()}` : "";
  const {observe} = options;
  const page = await apiFetch<WorldAgentConversationHistoryResponse>(
    `/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation${suffix}`,
    options.signal ? { signal: options.signal } : undefined,
    undefined, undefined, observe ? {
      receiptHeader: historyRequestHeader,
      startRequest: () => observe("exact-receipt-request"),
      startJson: () => observe("exact-receipt-json"),
    } : undefined,
  );
  const buildTurns = page.turns.filter(t=>t.provenance.surface_id==='build'&&t.provenance.primary_work.kind==='build');
  if(options.includeTurnCorrelation&&page.conversation_id&&buildTurns.length){
    const {readRetryContext}=await import('./conversationRetryApi');
    const contexts=await readRetryContext(worldId,page.conversation_id,buildTurns.map(t=>t.turn_id),options.signal,observe);
    return {...page,turns:page.turns.map(t=>contexts.has(t.turn_id)?{...t,retry_context:contexts.get(t.turn_id)}:t)} as WorldAgentConversationHistoryResponse;
  }
  return page;
}

export async function postWorldCommandResolution(request: WorldCommandResolutionRequestV1): Promise<WorldCommandResolutionResponseV1> {
  const command = request.original_command;
  return apiFetch<WorldCommandResolutionResponseV1>(`/api/live/agent/worlds/${encodeURIComponent(command.world_id)}/conversation/commands/${encodeURIComponent(command.command_id)}/resolve`,
    { method: "POST", body: JSON.stringify(request) });
}

export async function getWorldCommandResolution(request: WorldCommandResolutionRequestV1): Promise<WorldCommandResolutionResponseV1> {
  const command = request.original_command;
  const query = new URLSearchParams({ original_pointer_revision: String(command.expected_pointer_revision),
    original_active_conversation_id: command.expected_active_conversation_id ?? "null",
    current_pointer_revision: String(request.expected_current_pointer_revision),
    current_active_conversation_id: request.expected_current_active_conversation_id ?? "null" });
  return apiFetch<WorldCommandResolutionResponseV1>(`/api/live/agent/worlds/${encodeURIComponent(command.world_id)}/conversation/commands/${encodeURIComponent(command.command_id)}/resolutions/${encodeURIComponent(request.resolution_operation_id)}?${query}`);
}

export async function getWorldAgentNewConversationStatus(
  worldId: string, request: WorldAgentNewConversationRequestV1,
): Promise<WorldAgentNewConversationStatusV1> {
  const query = new URLSearchParams({
    expected_pointer_revision: String(request.expected_pointer_revision),
    expected_active_conversation_id: request.expected_active_conversation_id ?? "null",
  });
  return apiFetch<WorldAgentNewConversationStatusV1>(
    `/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/commands/${encodeURIComponent(request.command_id)}?${query}`,
  );
}

export async function postWorldAgentNewConversation(
  worldId: string,
  request: WorldAgentNewConversationRequestV1,
  signal?: AbortSignal,
): Promise<WorldAgentNewConversationResponseV1> {
  return apiFetch<WorldAgentNewConversationResponseV1>(
    `/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/new`,
    {
      method: "POST",
      ...(signal && {signal}),
      body: JSON.stringify(request),
    },
  );
}

export async function postLiveQuery(
  text: string,
  campaignId: string,
  session: number,
): Promise<LiveQueryResponse> {
  return apiFetch<LiveQueryResponse>("/api/live/query", {
    method: "POST",
    body: JSON.stringify({
      campaign_id: campaignId,
      session,
      mode: "live",
      text,
      manifest_path: DEFAULT_PLANNING_MANIFEST_PATH,
    }),
  });
}

export async function postPlanDocumentEditProposal(
  request: PlanDocumentEditProposalRequest,
): Promise<PlanDocumentEditProposalResponse> {
  return apiFetch<PlanDocumentEditProposalResponse>("/api/live/plan-document-edit/propose", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export async function getWorldPlanDocumentEditActions(
  worldId: string,
  documentId: string,
): Promise<WorldPlanActionProjectionPage> {
  const query = new URLSearchParams({ world_id: worldId, document_id: documentId });
  return apiFetch<WorldPlanActionProjectionPage>(`/api/live/world-plan-edit/actions?${query.toString()}`);
}

export async function getWorldPlanConversationActions(
  worldId: string,
  conversationId: string,
  options: { limit?: number; beforeActionSequence?: number } = {},
): Promise<WorldPlanActionConversationProjectionPage> {
  const query = new URLSearchParams({ world_id: worldId, conversation_id: conversationId });
  if (options.limit !== undefined) query.set("limit", String(options.limit));
  if (options.beforeActionSequence !== undefined) query.set("before_action_sequence", String(options.beforeActionSequence));
  return apiFetch<WorldPlanActionConversationProjectionPage>(`/api/live/world-plan-edit/conversation-actions?${query.toString()}`);
}

export async function putSurfaceLayout(
  layout: SurfaceLayout,
): Promise<{ layout: SurfaceLayout }> {
  return apiFetch<{ layout: SurfaceLayout }>("/api/live/surface/layout", {
    method: "PUT",
    body: JSON.stringify(layout),
  });
}

export async function resolveRoll(command: string): Promise<ResolvedRollResponse> {
  return apiFetch<ResolvedRollResponse>("/api/live/resolve-roll", {
    method: "POST",
    body: JSON.stringify({ command }),
  });
}

export async function completeJob(jobId: string): Promise<{ job: import("./types").LiveJob }> {
  return apiFetch(`/api/live/jobs/${encodeURIComponent(jobId)}/complete`, {
    method: "POST",
  });
}

export async function rebuildPacket(): Promise<{
  job_id: string;
  status: string;
  job: import("./types").LiveJob;
}> {
  return apiFetch("/api/live/rebuild-packet", { method: "POST" });
}

export async function getStatblockWorkbenchSample(): Promise<StatblockWorkbenchSampleResponse> {
  return apiFetch<StatblockWorkbenchSampleResponse>(
    "/api/live/statblocks/workbench/sample",
  );
}

export async function getStatblockIntegrationReadiness(): Promise<StatblockIntegrationReadinessV1> {
  return apiFetch<StatblockIntegrationReadinessV1>("/api/live/statblocks/v1/readiness");
}

export async function createThreatDraft(
  request: CreateThreatDraftRequest,
): Promise<ThreatDraft> {
  return apiFetch<ThreatDraft>("/api/live/threat-drafts", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
}

export async function generateThreatDraftCandidate(
  draftId: string,
  request: GenerateThreatDraftCandidateRequestV1,
): Promise<GenerateThreatDraftCandidateResponseV1> {
  return apiFetch<GenerateThreatDraftCandidateResponseV1>(
    `/api/live/threat-drafts/${encodeURIComponent(draftId)}/candidates:generate`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    },
  );
}

export interface WorldThreatDraftSummary {
  version: number;
  world_id: string;
  draft_id: string;
  name: string;
  saved_revision_id: string | null;
}

export async function listWorldThreatDrafts(worldId: string, signal?: AbortSignal): Promise<WorldThreatDraftSummary[]> {
  const query = new URLSearchParams({ world_id: worldId, view: "picker" });
  const { drafts } = await apiFetch<{ drafts: WorldThreatDraftSummary[] }>(
    `/api/live/threat-drafts?${query}`, { signal },
  );
  return drafts;
}

export async function getThreatDraft(draftId: string): Promise<ThreatDraft> {
  return apiFetch<ThreatDraft>(`/api/live/threat-drafts/${encodeURIComponent(draftId)}`);
}

export async function postThreatQueryHydration(
  request: ThreatQueryHydrationRequestV1,
): Promise<ThreatQueryHydrationResponseV1> {
  return apiFetch<ThreatQueryHydrationResponseV1>("/api/live/threats/query-hydration", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
}

export async function reviseThreatDraftCandidate(
  draftId: string,
  request: ReviseCandidateFromEditedDefinitionRequestV1,
): Promise<ReviseCandidateFromEditedDefinitionResponseV1> {
  return apiFetch<ReviseCandidateFromEditedDefinitionResponseV1>(
    `/api/live/threat-drafts/${encodeURIComponent(draftId)}/candidates:revise`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    },
  );
}

export async function getStatblockCandidate(
  candidateId: string,
): Promise<ReadStatblockCandidateResponseV1> {
  return apiFetch<ReadStatblockCandidateResponseV1>(
    `/api/live/statblock-candidates/${encodeURIComponent(candidateId)}`,
  );
}

export async function validateStatblockDefinition(
  request: ValidateDefinitionBuddyRequestV1,
  worldId?: string,
): Promise<ValidateDefinitionBuddyResponseV1> {
  return apiFetch<ValidateDefinitionBuddyResponseV1>(
    "/api/live/statblock-definitions:validate" + (worldId ? "?world_id=" + encodeURIComponent(worldId) : ""),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    },
  );
}

export async function postStatblockWorkbenchCommand(
  request: StatblockWorkbenchCommandRequest,
): Promise<StatblockWorkbenchCommandResponse> {
  return apiFetch<StatblockWorkbenchCommandResponse>(
    "/api/live/statblocks/workbench/command",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    },
  );
}

export async function storeStatblockWorkbenchDraft(
  request: StoreStatblockDraftRequest,
): Promise<StoreStatblockDraftResponse> {
  return apiFetch<StoreStatblockDraftResponse>(
    "/api/live/statblocks/workbench/drafts",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    },
  );
}

export async function listStatblockWorkbenchDrafts(): Promise<ListStatblockDraftsResponse> {
  return apiFetch<ListStatblockDraftsResponse>(
    "/api/live/statblocks/workbench/drafts",
  );
}

export async function getStatblockWorkbenchDraft(
  artifactId: string,
): Promise<ReadStatblockDraftResponse> {
  return apiFetch<ReadStatblockDraftResponse>(
    `/api/live/statblocks/workbench/drafts/${encodeURIComponent(artifactId)}`,
  );
}

export async function listGeneratedStatblocks(): Promise<GeneratedStatblockListResponse> {
  return apiFetch<GeneratedStatblockListResponse>(
    "/api/live/statblocks/view/generated",
  );
}

export async function getGeneratedStatblock(
  artifactId: string,
): Promise<GeneratedStatblockDetailResponse> {
  return apiFetch<GeneratedStatblockDetailResponse>(
    `/api/live/statblocks/view/generated/${encodeURIComponent(artifactId)}`,
  );
}

export async function acceptThreatDraftMechanics(
  draftId: string,
  request: AcceptThreatDraftMechanicsRequestV1,
): Promise<AcceptThreatDraftMechanicsResponseV1> {
  return apiFetch<AcceptThreatDraftMechanicsResponseV1>(
    `/api/live/threat-drafts/${encodeURIComponent(draftId)}/mechanics:accept`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    },
  );
}

export async function getAcceptanceOperation(
  draftId: string,
  operationId: string,
): Promise<ReadAcceptanceOperationResponseV1> {
  return apiFetch<ReadAcceptanceOperationResponseV1>(
    `/api/live/threat-drafts/${encodeURIComponent(draftId)}/acceptance-operations/${encodeURIComponent(operationId)}`,
  );
}

export async function reconcileAcceptanceOperation(
  draftId: string,
  operationId: string,
): Promise<AcceptThreatDraftMechanicsResponseV1> {
  return apiFetch<AcceptThreatDraftMechanicsResponseV1>(
    `/api/live/threat-drafts/${encodeURIComponent(draftId)}/acceptance-operations/${encodeURIComponent(operationId)}:reconcile`,
    {
      method: "POST",
    },
  );
}

export async function listWorkspaceDocuments(args: {
  world_id?: string;
  campaign_id?: string;
  kind?: "plan" | "runbook" | "worldbuilding_source";
  status?: "active" | "discarded";
} = {}): Promise<WorkspaceDocumentsListResponse> {
  const params = new URLSearchParams();
  if (args.world_id) params.set("world_id", args.world_id);
  if (args.campaign_id) params.set("campaign_id", args.campaign_id);
  if (args.kind) params.set("kind", args.kind);
  if (args.status) params.set("status", args.status);
  const query = params.toString();
  return apiFetch<WorkspaceDocumentsListResponse>(
    `/api/live/workspace-documents${query ? `?${query}` : ""}`,
  );
}

export async function listWorldOwnedPlans(worldId: string) {
  return apiFetch<{ world_id: string; records: WorldPlanOption[] }>(
    `/api/live/workspace-documents/world-plans?world_id=${encodeURIComponent(worldId)}`,
  );
}

export function renameAdventureDraft(documentId: string, worldId: string, title: string, revision: number) {
  return apiFetch<WorldOwnedPlanRecordV2>(`/api/live/workspace-documents/${encodeURIComponent(documentId)}`, {
    method: "PATCH",
    body: JSON.stringify({ world_id: worldId, title, expected_revision: revision }),
  });
}

export async function createWorldOwnedPlan(request: {
  first_save_id?: string;
  schema_version: "dmb_workspace_document_create_v2";
  scope_mode: "world";
  world_id: string;
  title: string;
}): Promise<WorldOwnedPlanRecordV2> {
  return apiFetch<WorldOwnedPlanRecordV2>("/api/live/workspace-documents/world-plans", {
    method: "POST",
    body: JSON.stringify(request),
  });
}

const CANONICAL_API_UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const CANONICAL_API_SHA256 = /^[0-9a-f]{64}$/;

function assertWorldRunbookRecord(
  value: unknown,
  worldId: string,
  expectedDocumentId?: string,
): asserts value is WorldOwnedRunbookRecordV2 {
  if (typeof value !== "object" || value == null) {
    throw new TypeError("World Runbook response is not an object.");
  }
  const record = value as Partial<WorldOwnedRunbookRecordV2> & { campaign_id?: unknown };
  if (
    record.schema_version !== "dmb_world_owned_runbook_record_v2"
    || record.scope_mode !== "world"
    || record.world_id !== worldId
    || record.campaign_id !== null
    || record.kind !== "runbook"
    || typeof record.document_id !== "string"
    || !CANONICAL_API_UUID.test(record.document_id)
    || (expectedDocumentId != null && record.document_id !== expectedDocumentId)
  ) {
    throw new TypeError("World Runbook response does not match the selected World and V2 contract.");
  }
}

function assertWorldPlayRun(
  value: unknown,
  worldId: string,
  expectedRunId?: string,
): asserts value is WorldPlayRunRecordV2 {
  if (typeof value !== "object" || value == null) {
    throw new TypeError("World Play Run response is not an object.");
  }
  const run = value as Partial<WorldPlayRunRecordV2> & { campaign_id?: unknown };
  if (
    (run.lifecycle_status !== undefined && run.lifecycle_status !== "active" && run.lifecycle_status !== "trashed")
    || run.schema_version !== "dmb_world_play_run_record_v2"
    || run.world_id !== worldId
    || Object.prototype.hasOwnProperty.call(run, "campaign_id")
    || typeof run.run_id !== "string"
    || !CANONICAL_API_UUID.test(run.run_id)
    || (expectedRunId != null && run.run_id !== expectedRunId)
    || typeof run.playable_artifact_id !== "string"
    || !CANONICAL_API_UUID.test(run.playable_artifact_id)
    || typeof run.playable_work_revision_id !== "string"
    || !CANONICAL_API_UUID.test(run.playable_work_revision_id)
    || !Number.isInteger(run.playable_revision)
    || (run.playable_revision ?? 0) <= 0
    || !Number.isInteger(run.run_revision)
    || (run.run_revision ?? 0) <= 0
    || typeof run.playable_content_sha256 !== "string"
    || !CANONICAL_API_SHA256.test(run.playable_content_sha256)
    || typeof run.progress !== "object"
    || run.progress == null
  ) {
    throw new TypeError("World Play Run response does not match the selected World and V2 contract.");
  }
}

function assertWorldPlayActiveRunState(
  value: unknown,
  worldId: string,
  expectedRunId?: string,
): asserts value is WorldPlayActiveRunStateV2 {
  if (typeof value !== "object" || value === null) {
    throw new TypeError("World active-Run response is not an object.");
  }
  const state = value as Partial<WorldPlayActiveRunStateV2>;
  if (
    Object.keys(value).sort().join(",") !== "run_id,schema_version,selected_at,world_id"
    || state.schema_version !== "dmb_world_play_active_run_v2"
    || state.world_id !== worldId
    || !(state.run_id === null || (
      typeof state.run_id === "string"
      && CANONICAL_API_UUID.test(state.run_id)
      && (expectedRunId === undefined || state.run_id === expectedRunId)
    ))
    || !(state.selected_at === null || (
      typeof state.selected_at === "string"
      && state.selected_at.trim() !== ""
      && Number.isFinite(Date.parse(state.selected_at))
    ))
    || ((state.run_id === null) !== (state.selected_at === null))
  ) {
    throw new TypeError("World active-Run response does not match the scoped V2 contract.");
  }
}

function worldQuery(worldId: string): string {
  const cleaned = worldId.trim();
  if (!cleaned || cleaned !== worldId) throw new TypeError("World ID must be non-empty and canonical.");
  return `world_id=${encodeURIComponent(cleaned)}`;
}

export async function listWorldOwnedRunbooks(worldId: string): Promise<WorldOwnedRunbooksResponseV2> {
  const response = await apiFetch<WorldOwnedRunbooksResponseV2>(
    `/api/live/workspace-documents/world-runbooks?${worldQuery(worldId)}`,
  );
  if (
    response.schema_version !== "dmb_world_owned_runbooks_list_v2"
    || response.scope_mode !== "world"
    || response.world_id !== worldId
    || !Array.isArray(response.records)
  ) {
    throw new TypeError("World Runbook inventory does not match the selected World and V2 contract.");
  }
  response.records.forEach((record) => assertWorldRunbookRecord(record, worldId));
  return response;
}

export async function createWorldOwnedRunbook(request: {
  world_id: string;
  title: string;
}): Promise<WorldOwnedRunbookRecordV2> {
  worldQuery(request.world_id);
  const record = await apiFetch<WorldOwnedRunbookRecordV2>("/api/live/workspace-documents/world-runbooks", {
    method: "POST",
    body: JSON.stringify({
      schema_version: "dmb_workspace_document_create_v2",
      scope_mode: "world",
      world_id: request.world_id,
      title: request.title,
    }),
  });
  assertWorldRunbookRecord(record, request.world_id);
  return record;
}

export async function getWorldOwnedRunbook(
  documentId: string,
  worldId: string,
): Promise<WorldOwnedRunbookRecordV2> {
  const record = await apiFetch<WorldOwnedRunbookRecordV2>(
    `/api/live/workspace-documents/world-runbooks/${encodeURIComponent(documentId)}?${worldQuery(worldId)}`,
  );
  assertWorldRunbookRecord(record, worldId, documentId);
  return record;
}

export async function getWorldOwnedRunbookSnapshot(
  documentId: string,
  worldId: string,
): Promise<WorldOwnedRunbookSnapshotV2> {
  const snapshot = await apiFetch<WorldOwnedRunbookSnapshotV2>(
    `/api/live/workspace-documents/world-runbooks/${encodeURIComponent(documentId)}/snapshot?${worldQuery(worldId)}`,
  );
  if (
    snapshot.schema_version !== "dmb_workspace_runbook_snapshot_v2"
    || snapshot.record == null
    || snapshot.record.document_id !== documentId
    || snapshot.record.world_id !== worldId
  ) {
    throw new TypeError("World Runbook snapshot does not match the selected World and document.");
  }
  assertWorldRunbookRecord(snapshot.record, worldId, documentId);
  return snapshot;
}

export async function getWorldOwnedRunbookCommittedRevision(
  documentId: string,
  worldId: string,
  revisionN?: number,
  expectedSha256?: string,
): Promise<WorldOwnedRunbookCommittedRevisionV2> {
  worldQuery(worldId);
  if ((revisionN == null) !== (expectedSha256 == null)) {
    throw new TypeError("Exact World revision reads require both revision and expected SHA-256.");
  }
  if (
    revisionN != null
    && (!Number.isInteger(revisionN) || revisionN <= 0 || !CANONICAL_API_SHA256.test(expectedSha256 ?? ""))
  ) {
    throw new TypeError("Exact World revision reads require a positive revision and canonical SHA-256.");
  }
  const suffix = revisionN == null ? "" : `/${encodeURIComponent(String(revisionN))}`;
  const query = new URLSearchParams({ world_id: worldId });
  if (expectedSha256 != null) query.set("expected_sha256", expectedSha256);
  const committed = await apiFetch<WorldOwnedRunbookCommittedRevisionV2>(
    `/api/live/workspace-documents/world-runbooks/${encodeURIComponent(documentId)}/committed-revision${suffix}?${query.toString()}`,
  );
  if (
    committed.schema_version !== "dmb_workspace_committed_revision_v2"
    || committed.scope_mode !== "world"
    || committed.world_id !== worldId
    || committed.campaign_id !== null
    || committed.document_id !== documentId
    || committed.kind !== "runbook"
    || (revisionN != null && committed.revision_n !== revisionN)
    || (expectedSha256 != null && committed.content_sha256 !== expectedSha256)
  ) {
    throw new TypeError("World Runbook revision does not match the selected World, document, and exact pin.");
  }
  return committed;
}

export async function prepareWorldRunbookMarkdownWrite(
  worldId: string,
  request: TiptapMarkdownWritePrepareRequest,
): Promise<TiptapMarkdownWritePrepareResponse> {
  const response = await apiFetch<TiptapMarkdownWritePrepareResponse>(
    `/api/live/workspace-documents/world-runbooks/${encodeURIComponent(request.document_id)}/tiptap/prepare?${worldQuery(worldId)}`,
    {
      method: "POST",
      body: JSON.stringify({
        ...request,
        schema_version: "dmb_tiptap_markdown_write_prepare_v2",
        scope_mode: "world",
        world_id: worldId,
      }),
    },
  );
  if (
    response.schema_version !== "dmb_tiptap_markdown_write_prepare_v2"
    || response.scope_mode !== "world"
    || response.world_id !== worldId
    || response.document_id !== request.document_id
  ) {
    throw new TypeError("World Runbook prepare response does not match the selected World and document.");
  }
  return response;
}

export async function commitWorldRunbookMarkdownWrite(
  worldId: string,
  request: TiptapMarkdownWriteCommitRequest,
): Promise<WorldOwnedRunbookMarkdownWriteCommitResponseV2> {
  const response = await apiFetch<WorldOwnedRunbookMarkdownWriteCommitResponseV2>(
    `/api/live/workspace-documents/world-runbooks/${encodeURIComponent(request.document_id)}/tiptap/commit?${worldQuery(worldId)}`,
    {
      method: "POST",
      body: JSON.stringify({
        ...request,
        schema_version: "dmb_tiptap_markdown_write_commit_v2",
        scope_mode: "world",
        world_id: worldId,
      }),
    },
  );
  if (
    response.schema_version !== "dmb_tiptap_markdown_write_commit_v2"
    || response.scope_mode !== "world"
    || response.world_id !== worldId
    || response.document_id !== request.document_id
  ) {
    throw new TypeError("World Runbook commit response does not match the selected World and document.");
  }
  assertWorldRunbookRecord(response.committed_record, worldId, request.document_id);
  return response;
}

export async function getWorkspaceDocument(documentId: string): Promise<WorkspaceDocumentRecord> {
  return apiFetch<WorkspaceDocumentRecord>(
    `/api/live/workspace-documents/${encodeURIComponent(documentId)}`,
  );
}

/** Saved Page projection; a divergent editor working copy is never a source. */
export function getSavedPagePassage(documentId: string): Promise<
  Pick<WorkspaceDocumentSnapshot, "record" | "committed_markdown" | "committed_content_sha256">
> {
  return apiFetch(`/api/live/workspace-documents/${encodeURIComponent(documentId)}/snapshot?view=passage`);
}

export async function getNativeWorldSourceAdmissionStatus(
  documentId: string,
  expectedRevision?: number,
): Promise<NativeWorldSourceAdmissionStatus> {
  const query = expectedRevision == null
    ? ""
    : `?expected_revision=${encodeURIComponent(String(expectedRevision))}`;
  return apiFetch<NativeWorldSourceAdmissionStatus>(
    `/api/live/workspace-documents/${encodeURIComponent(documentId)}/native-world-source${query}`,
  );
}

export async function admitNativeWorldSource(
  documentId: string,
  expectedRevision: number,
  expectedBodySha256: string,
): Promise<NativeWorldSourceAdmissionStatus> {
  return apiFetch<NativeWorldSourceAdmissionStatus>(
    `/api/live/workspace-documents/${encodeURIComponent(documentId)}/native-world-source`,
    {
      method: "POST",
      body: JSON.stringify({
        expected_revision: expectedRevision,
        expected_body_sha256: expectedBodySha256,
      }),
    },
  );
}

export async function getCommittedWorkspaceRevision(
  documentId: string,
  revisionN?: number,
): Promise<WorkspaceCommittedRevision> {
  const encodedId = encodeURIComponent(documentId);
  const suffix = revisionN == null ? "" : `/${encodeURIComponent(String(revisionN))}`;
  return apiFetch<WorkspaceCommittedRevision>(
    `/api/live/workspace-documents/${encodedId}/committed-revision${suffix}`,
  );
}

export async function createWorkspaceDocument(
  request: CreateWorkspaceDocumentRequest,
): Promise<WorkspaceDocumentRecord> {
  return apiFetch<WorkspaceDocumentRecord>(
    "/api/live/workspace-documents",
    { method: "POST", body: JSON.stringify(request) },
  );
}

export async function updateWorkspaceDocumentMetadata(
  documentId: string,
  request: UpdateWorkspaceDocumentMetadataRequest,
): Promise<WorkspaceDocumentRecord> {
  return apiFetch<WorkspaceDocumentRecord>(
    `/api/live/workspace-documents/${encodeURIComponent(documentId)}`,
    { method: "PATCH", body: JSON.stringify(request) },
  );
}

export async function prepareTiptapMarkdownWrite(
  request: TiptapMarkdownWritePrepareRequest,
): Promise<TiptapMarkdownWritePrepareResponse> {
  return apiFetch<TiptapMarkdownWritePrepareResponse>(
    "/api/live/tiptap/markdown-write/prepare",
    { method: "POST", body: JSON.stringify(request) },
  );
}

export async function commitTiptapMarkdownWrite(
  { canRetryExactPageCommit, verifyPageSave, ...request }: TiptapMarkdownWriteCommitRequest & {
    canRetryExactPageCommit?: () => boolean;
    verifyPageSave?: boolean;
  },
): Promise<TiptapMarkdownWriteCommitResponse> {
  return postPageWrite("/api/live/tiptap/markdown-write/commit", request, verifyPageSave, canRetryExactPageCommit);
}

export async function saveAuthoredPage(
  { canRetryExactPageCommit, ...request }: AuthoredPageSaveRequest & { canRetryExactPageCommit?: () => boolean },
): Promise<TiptapMarkdownWriteCommitResponse> {
  return postPageWrite(AUTHORED_PAGE_SAVE_PATH, request, true, canRetryExactPageCommit);
}

async function postPageWrite(
  path: string,
  request: TiptapMarkdownWriteCommitRequest | AuthoredPageSaveRequest,
  verifyPageSave?: boolean,
  canRetryExactPageCommit?: () => boolean,
): Promise<TiptapMarkdownWriteCommitResponse> {
  const body = JSON.stringify(request);
  const accessGeneration = getNativeGraphAccessGeneration();
  const commit = async () => {
    const result = await apiFetch<TiptapMarkdownWriteCommitResponse>(
      path,
      { method: "POST", body, ...(verifyPageSave ? { headers: { "X-Buddy-Verify-Page-Save": "1" } } : {}) },
    );
    if (verifyPageSave && accessGeneration !== getNativeGraphAccessGeneration()) {
      throw new Error("World access changed during Save.");
    }
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("buddy:document-saved", { detail: request.document_id }));
      const record = result.committed_record;
      if (result.writer_ok && record?.kind === "worldbuilding_source" && record.world_id) {
        window.dispatchEvent(new CustomEvent("buddy:search-source-saved", { detail: record.world_id }));
      }
    }
    return result;
  };
  try {
    return await commit();
  } catch (error) {
    // A replay must keep the submitted content and its exact predecessor.
    // Reuse the original bytes and never prepare a second save.
    if (!(error instanceof TypeError) || accessGeneration !== getNativeGraphAccessGeneration()
      || !canRetryExactPageCommit?.()) throw error;
    return commit();
  }
}

export async function commitWorldOwnedPlanMarkdownWrite(
  request: TiptapMarkdownWriteCommitRequest & {
    schema_version: "dmb_tiptap_markdown_write_commit_v2";
    scope_mode: "world";
    world_id: string;
  },
): Promise<WorldOwnedPlanMarkdownWriteCommitResponseV2> {
  return postPlanWrite("/api/live/tiptap/markdown-write/commit", request);
}

export async function savePlanEditor(request: PlanEditorSaveRequest): Promise<WorldOwnedPlanMarkdownWriteCommitResponseV2> {
  return postPlanWrite(PLAN_EDITOR_SAVE_PATH, request);
}

async function postPlanWrite(
  path: string, request: TiptapMarkdownWriteCommitRequest | PlanEditorSaveRequest,
): Promise<WorldOwnedPlanMarkdownWriteCommitResponseV2> {
  const accessGeneration = getNativeGraphAccessGeneration();
  const result = await apiFetch<WorldOwnedPlanMarkdownWriteCommitResponseV2>(
    path,
    { method: "POST", body: JSON.stringify(request) },
  );
  if (path === PLAN_EDITOR_SAVE_PATH && accessGeneration !== getNativeGraphAccessGeneration()) {
    throw new Error("World access changed during Save.");
  }
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("buddy:document-saved", { detail: request.document_id }));
  }
  return result;
}

export async function launchExtractionRun(
  request: ExtractionRunLaunchRequest,
): Promise<ExtractionRunLaunchResponse> {
  return apiFetch<ExtractionRunLaunchResponse>(
    "/api/live/graph-preview/extraction-runs",
    { method: "POST", body: JSON.stringify(request) },
  );
}

/** Generic exact ExtractionRun reload (recap + worldbuilding). Never substitutes latest. */
/** Exact-run durable recap projected onto the current governed World. */
export async function getHistoricalRecapWorldProjection(
  runId: string,
  managedWorldId?: string,
): Promise<HistoricalRecapWorldProjectionResponse> {
  const selector = managedWorldId
    ? `?managed_world_id=${encodeURIComponent(managedWorldId)}`
    : "";
  return apiFetch<HistoricalRecapWorldProjectionResponse>(
    `/api/live/graph-preview/extraction-runs/${encodeURIComponent(runId)}/recap-projection${selector}`,
  );
}

/** Build-only workspace lineage envelope for an exact extraction run. */
export async function getExtractionRunStatus(runId: string): Promise<ExtractionRunStatusResponse> {
  return apiFetch<ExtractionRunStatusResponse>(
    `/api/live/graph-preview/extraction-runs/${encodeURIComponent(runId)}/build-context`,
  );
}

export async function activateStatblockRetrieval(
  artifactId: string,
): Promise<StatblockRetrievalActivationResponse> {
  return apiFetch<StatblockRetrievalActivationResponse>(
    `/api/live/statblocks/workbench/drafts/${encodeURIComponent(artifactId)}/retrieval/activate`,
    { method: "POST", body: JSON.stringify({}) },
  );
}

export async function verifyStatblockRetrieval(
  artifactId: string,
  request: StatblockRetrievalVerifyRequest = {},
): Promise<StatblockRetrievalVerifyResponse> {
  return apiFetch<StatblockRetrievalVerifyResponse>(
    `/api/live/statblocks/workbench/drafts/${encodeURIComponent(artifactId)}/retrieval/verify`,
    { method: "POST", body: JSON.stringify(request) },
  );
}

export async function getPlayActiveRun(): Promise<PlayActiveRunState> {
  return apiFetch<PlayActiveRunState>("/api/live/play-active-run");
}

export async function putPlayActiveRun(runId: string): Promise<PlayActiveRunState> {
  return apiFetch<PlayActiveRunState>("/api/live/play-active-run", {
    method: "PUT",
    body: JSON.stringify({ run_id: runId }),
  });
}

export async function getWorldPlayActiveRun(worldId: string): Promise<WorldPlayActiveRunStateV2> {
  const state = await apiFetch<WorldPlayActiveRunStateV2>(
    `/api/live/world-play-runs/v2/active?${worldQuery(worldId)}`,
  );
  assertWorldPlayActiveRunState(state, worldId);
  return state;
}

export async function putWorldPlayActiveRun(
  worldId: string,
  runId: string,
): Promise<WorldPlayActiveRunStateV2> {
  const state = await apiFetch<WorldPlayActiveRunStateV2>(
    `/api/live/world-play-runs/v2/active?${worldQuery(worldId)}`,
    { method: "PUT", body: JSON.stringify({ run_id: runId }) },
  );
  assertWorldPlayActiveRunState(state, worldId, runId);
  return state;
}

export async function listPlayRuns(args: {
  campaign_id?: string;
  playable_artifact_id?: string;
} = {}, signal?: AbortSignal): Promise<PlayRunsListResponse> {
  const params = new URLSearchParams();
  if (args.campaign_id) params.set("campaign_id", args.campaign_id);
  if (args.playable_artifact_id) params.set("playable_artifact_id", args.playable_artifact_id);
  const query = params.toString();
  return apiFetch<PlayRunsListResponse>(`/api/live/play-runs${query ? `?${query}` : ""}`, signal ? { signal } : undefined);
}

export async function putPlayRun(
  runId: string,
  request: CreatePlayRunRequest,
): Promise<PlayRunRecord> {
  return apiFetch<PlayRunRecord>(
    `/api/live/play-runs/${encodeURIComponent(runId)}`,
    { method: "PUT", body: JSON.stringify(request) },
  );
}

export async function getPlayRunReferenceManifest(runId: string): Promise<PlayRunReferenceManifest> {
  return apiFetch<PlayRunReferenceManifest>(
    `/api/live/play-runs/${encodeURIComponent(runId)}/reference-manifest`,
  );
}

export async function putPlayRunReferenceManifest(
  runId: string,
): Promise<PlayRunReferenceManifest> {
  return apiFetch<PlayRunReferenceManifest>(
    `/api/live/play-runs/${encodeURIComponent(runId)}/reference-manifest`,
    { method: "PUT" },
  );
}

export async function putPlayRunProgress(
  runId: string,
  request: ReplacePlayRunProgressRequest,
): Promise<PlayRunRecord> {
  return apiFetch<PlayRunRecord>(
    `/api/live/play-runs/${encodeURIComponent(runId)}/progress`,
    { method: "PUT", body: JSON.stringify(request) },
  );
}

type SessionSummary = Pick<WorldPlayRunRecordV2,
  "world_id" | "run_id" | "run_revision" | "playable_artifact_id" | "created_at"
> & { title: string | null };

export type SessionCursor = { createdAt: string; runId: string };

export async function listLibrarySessions(worldId: string, signal: AbortSignal, before?: SessionCursor) {
  const query = new URLSearchParams(worldQuery(worldId));
  query.set("view", "library");
  if (before) {
    query.set("before_created_at", before.createdAt);
    query.set("before_run_id", before.runId);
  }
  const page = await apiFetch<{items: SessionSummary[]; has_more: boolean}>(
    `/api/live/world-play-runs/v2?${query}`, { signal },
  );
  const rows = page?.items;
  if (!Array.isArray(rows) || typeof page.has_more !== "boolean" || (page.has_more && !rows.length) || rows.some(row =>
    row?.run_id === before?.runId ||
    row?.world_id !== worldId || "campaign_id" in row ||
    typeof row.run_id !== "string" || !CANONICAL_API_UUID.test(row.run_id) ||
    typeof row.playable_artifact_id !== "string" || !CANONICAL_API_UUID.test(row.playable_artifact_id) ||
    !Number.isSafeInteger(row.run_revision) || row.run_revision < 1 ||
    typeof row.created_at !== "string" || !Number.isFinite(Date.parse(row.created_at)) ||
    (row.title !== null && typeof row.title !== "string")
  )) throw new TypeError("Session list does not match the selected World.");
  const last = rows.at(-1);
  return { items: rows, next: page.has_more && last ? { createdAt: last.created_at, runId: last.run_id } : undefined };
}

export async function getGuestExamplePlan(worldId: string, signal: AbortSignal) {
  const result = await apiFetch<{world_id: string; document_id: string | null; revision: number | null}>(
    `/api/live/world-play-runs/v2?${worldQuery(worldId)}&view=guest-example`, {signal},
  );
  if (result?.world_id === worldId) {
    if (result.document_id === null && result.revision === null) return null;
    if (typeof result.document_id === "string" && CANONICAL_API_UUID.test(result.document_id)
      && typeof result.revision === "number" && Number.isSafeInteger(result.revision) && result.revision > 0) {
      return {document_id: result.document_id, revision: result.revision};
    }
  }
  throw new TypeError("Example Plan does not match the selected World.");
}

export async function getAdventureResumeId(worldId: string, planId: string): Promise<string | null> {
  const result = await apiFetch<{ world_id: string; playable_artifact_id: string; run_id: string | null }>(
    `/api/live/world-play-runs/v2?${worldQuery(worldId)}&view=resume&playable_artifact_id=${encodeURIComponent(planId)}`,
  );
  if (result.world_id !== worldId || result.playable_artifact_id !== planId
    || (result.run_id !== null && (typeof result.run_id !== "string" || !CANONICAL_API_UUID.test(result.run_id)))) {
    throw new TypeError("Adventure resume response does not match the selected World and Plan.");
  }
  return result.run_id;
}

export async function listWorldPlayRuns(
  worldId: string,
  { artifactId, signal, latestOnly, chooser }: { chooser?: boolean; artifactId?: string | null; signal?: AbortSignal; latestOnly?: boolean } = {},
): Promise<WorldPlayRunsListResponseV2> {
  const filter = artifactId == null ? "" : `&playable_artifact_id=${encodeURIComponent(artifactId)}`;
  const response = await apiFetch<WorldPlayRunsListResponseV2>(
    `/api/live/world-play-runs/v2?${worldQuery(worldId)}${filter}${latestOnly ? "&latest_only=true" : ""}${chooser ? "&view=chooser" : ""}`,
    signal ? { signal } : undefined,
  );
  if (
    response.schema_version !== "dmb_world_play_runs_list_v2"
    || !Array.isArray(response.records)
  ) {
    throw new TypeError("World Play Run inventory does not match the V2 contract.");
  }
  response.records.forEach((run) => assertWorldPlayRun(run, worldId));
  return response;
}

export async function getWorldPlayRun(runId: string, worldId: string): Promise<WorldPlayRunRecordV2> {
  const run = await apiFetch<WorldPlayRunRecordV2>(
    `/api/live/world-play-runs/v2/${encodeURIComponent(runId)}?${worldQuery(worldId)}`,
  );
  assertWorldPlayRun(run, worldId, runId);
  return run;
}

export async function putWorldPlayRun(runId:string,worldId:string,request:import('../combat/runEncountersApi').WorldSessionRequest):Promise<import('../combat/runEncountersApi').SessionApplied>{
 const result=await apiFetch<import('../combat/runEncountersApi').SessionApplied>(`/api/live/world-play-runs/v2/${encodeURIComponent(runId)}?${worldQuery(worldId)}`,{method:'PUT',body:JSON.stringify(request)});
 assertWorldPlayRun(result.run,worldId,runId);return result;
}

export async function putWorldPlayRunProgress(
  runId: string,
  worldId: string,
  request: ReplacePlayRunProgressRequest,
): Promise<WorldPlayRunRecordV2> {
  const run = await apiFetch<WorldPlayRunRecordV2>(
    `/api/live/world-play-runs/v2/${encodeURIComponent(runId)}/progress?${worldQuery(worldId)}`,
    { method: "PUT", body: JSON.stringify(request) },
  );
  assertWorldPlayRun(run, worldId, runId);
  return run;
}

export async function putWorldPlayRunRebase(
  runId: string,
  worldId: string,
  request: RebasePlayRunRequest,
): Promise<WorldPlayRunRecordV2> {
  const run = await apiFetch<WorldPlayRunRecordV2>(
    `/api/live/world-play-runs/v2/${encodeURIComponent(runId)}/rebase?${worldQuery(worldId)}`,
    { method: "PUT", body: JSON.stringify(request) },
  );
  assertWorldPlayRun(run, worldId, runId);
  return run;
}

export interface WorldPlayRunOpening {
  source_kind: "plan" | "runbook";
  run: WorldPlayRunRecordV2;
  manifest: PlayRunReferenceManifest;
}

export async function getWorldPlayRunOpening(runId: string, worldId: string): Promise<WorldPlayRunOpening> {
  const opening = await apiFetch<WorldPlayRunOpening>(
    `/api/live/world-play-runs/v2/${encodeURIComponent(runId)}/opening?${worldQuery(worldId)}`,
  );
  assertWorldPlayRun(opening.run, worldId, runId);
  if (opening.manifest?.run_id !== runId) {
    throw new TypeError("World Play Run manifest does not match the requested Run.");
  }
  if (opening.source_kind !== "plan" && opening.source_kind !== "runbook") {
    throw new TypeError("Unknown World Play Run source kind.");
  }
  return opening;
}

export async function getAgentSourcePassage(worldId: string, turnId: string, citationIndex: number):
  Promise<import("./types").AgentSourcePassageReadResponseV1> {
  if (!Number.isSafeInteger(citationIndex) || citationIndex < 0 || citationIndex > 16383) {
    throw new Error("Invalid source passage index");
  }
  return apiFetch(`/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/source-passages/${citationIndex}`);
}

export async function getAgentSavedSection(target: Pick<import("./types").SavedBuildSectionTargetV1,"world_id"|"turn_id"|"segment_index"|"section_event_id">):
  Promise<import("./types").SavedBuildSectionReadV1> {
  return apiFetch(`/api/live/agent/worlds/${encodeURIComponent(target.world_id)}/conversation/turns/${encodeURIComponent(target.turn_id)}/saved-sections/${target.segment_index}/${encodeURIComponent(target.section_event_id)}`);
}

export function getPlanActionPromptIndex(worldId: string, actionId: string, signal?: AbortSignal) {
  return apiFetch<import('./types').ActionPromptIndex>(
    `/api/live/world-plan-edit/actions/${encodeURIComponent(actionId)}/prompts?${new URLSearchParams({ world_id: worldId })}`,
    { signal, cache: 'no-store' },
  );
}
export function getPlanActionPromptBody(worldId: string, actionId: string, attemptId: string, signal?: AbortSignal) {
  return apiFetch<import('./types').ActionPromptEvidence>(
    `/api/live/world-plan-edit/actions/${encodeURIComponent(actionId)}/prompts/${encodeURIComponent(attemptId)}?${new URLSearchParams({ world_id: worldId })}`,
    { signal, cache: 'no-store' },
  );
}


export function getPlanActionTerminalDiagnostic(worldId: string, actionId: string, signal?: AbortSignal):
  Promise<import("./types").ActionTerminalDiagnosticRead> {
  return apiFetch(`/api/live/world-plan-edit/actions/${encodeURIComponent(actionId)}/terminal-diagnostic?world_id=${encodeURIComponent(worldId)}`, { signal, cache: "no-store" });
}

// Passive exact rules reads share only pending transport, never settled evidence.
export function getRulesCatalog(signal?: AbortSignal, worldId?: string) {
  return apiFetch<import('./rulesLookupTypes').RulesCatalog>(worldId ? '/api/live/rules/catalog?' + new URLSearchParams({ world_id: worldId }) : '/api/live/rules/catalog', { signal, cache: 'no-store' });
}
export function queryRulesEvidence(corpus: string, question: string, signal?: AbortSignal, worldId?: string) {
  const query = new URLSearchParams({ corpus, question, limit: '4', ...(worldId ? { world_id: worldId } : {}) });
  return apiFetch<import('./rulesLookupTypes').RulesLookupPacket>(`/api/live/rules/query?${query}`, { signal, cache: 'no-store' });
}
export function getRulesPassage(corpus: string, citationId: string, signal?: AbortSignal, worldId?: string) {
  const query = new URLSearchParams({ corpus, ...(worldId ? { world_id: worldId } : {}) });
  return apiFetch<import('./rulesLookupTypes').RulesPassage>(`/api/live/rules/passages/${encodeURIComponent(citationId)}?${query}`, { signal, cache: 'no-store' });
}


export function getHistoricalRulesPassage(target: import('./rulesLookupTypes').RulesPassageTarget, signal?: AbortSignal) {
  const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/;
  if (!target.worldId || target.worldId.length > 128
    || ![target.conversationId, target.turnId, target.supportId].every(value => uuid.test(value))
    || !Number.isSafeInteger(target.attempt) || target.attempt < 1 || target.attempt > 2147483647
    || !/^[a-f0-9]{64}$/.test(target.supportSha256)) throw new Error('Invalid historical Rules citation.');
  const query = new URLSearchParams({ conversation_id: target.conversationId, attempt: String(target.attempt), support_sha256: target.supportSha256 });
  return apiFetch<import('./rulesLookupTypes').RulesHistoricalPassage>(
    `/api/live/agent/worlds/${encodeURIComponent(target.worldId)}/conversation/turns/${target.turnId}/rules-passages/${target.supportId}?${query}`,
    { signal, cache: 'no-store' });
}


export async function findWorldMechanicsAssociationRequest(worldId:string,requestId:string):Promise<import("./worldMechanicsTypes").WorldMechanicsAssociation|null> {
  return apiFetch(`/api/live/world-mechanics/associations/requests/${encodeURIComponent(requestId)}?world_id=${encodeURIComponent(worldId)}`);
}
export async function loadPublishedRevisions(worldId: string, signal: AbortSignal) {
  const published = await apiFetch<Record<string, string[]>>(
    `/api/live/world-mechanics/associations?world_id=${encodeURIComponent(worldId)}&view=picker`, { signal },
  );
  if (Array.isArray(published)) throw new Error("Expected published revisions");
  return new Map(Object.entries(published));
}

export async function associateWorldMechanics(worldId: string, request: import("./worldMechanicsTypes").AssociateWorldMechanicsRequest): Promise<import("./worldMechanicsTypes").AssociateWorldMechanicsResponse> {
  return apiFetch(`/api/live/world-mechanics/associations?world_id=${encodeURIComponent(worldId)}`, {
    method: "POST", body: JSON.stringify(request),
  });
}

// Manual saved revisions share authenticated transport; no encounter mutation.
export async function listSavedMechanicsVersions(draftId:string,worldId:string,offset=0):Promise<import('../statblocks/revision/savedMechanicsRevisionTypes').SavedMechanicsVersionList>{
  return apiFetch(`/api/live/threat-drafts/${encodeURIComponent(draftId)}/mechanics-revisions?world_id=${encodeURIComponent(worldId)}&offset=${offset}`);
}
export async function openSavedMechanicsVersion(draftId:string,worldId:string,revisionId:string,sourceReviewId?:string):Promise<import('../statblocks/revision/savedMechanicsRevisionTypes').OpenSavedMechanicsVersion>{
  const path = sourceReviewId
    ? `/api/live/agent/worlds/${encodeURIComponent(worldId)}/build-pdf-sources/statblock-reviews/${encodeURIComponent(sourceReviewId)}/publication/statblock?${new URLSearchParams({draft_id:draftId,revision_id:revisionId})}`
    : `/api/live/threat-drafts/${encodeURIComponent(draftId)}/mechanics-revisions/${encodeURIComponent(revisionId)}?world_id=${encodeURIComponent(worldId)}`;
  const packet=await apiFetch<import('../statblocks/revision/savedMechanicsRevisionTypes').OpenSavedMechanicsVersion>(path);
  if(!packet||packet.world_id!==worldId||packet.draft_id!==draftId||!packet.locator||!packet.resource
    ||packet.locator.provider!=='dungeonmind'||packet.locator.contract!=='dungeonmind.dungeonbuddy-statblocks'||packet.locator.contract_version!=='1.0.0'
    ||packet.locator.revision_id!==revisionId||packet.resource.revision_id!==revisionId
    ||packet.resource.statblock_id!==packet.locator.statblock_id||packet.resource.definition_digest!==packet.locator.definition_digest
    ||packet.resource.contract!==packet.locator.contract||packet.resource.contract_version!==packet.locator.contract_version)
    throw new Error('Saved version identity changed. No other version was substituted.');
  return packet;
}
export async function saveMechanicsRevision(draftId:string,request:import('../statblocks/revision/savedMechanicsRevisionTypes').RevisionSaveIntent):Promise<import('../statblocks/revision/savedMechanicsRevisionTypes').RevisionSaveOutcome>{
  return apiFetch(`/api/live/threat-drafts/${encodeURIComponent(draftId)}/mechanics-revisions`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(request)});
}
export async function recoverMechanicsRevision(draftId:string,worldId:string,operationId:string):Promise<import('../statblocks/revision/savedMechanicsRevisionTypes').RevisionSaveOutcome|null>{
  return apiFetch(`/api/live/threat-drafts/${encodeURIComponent(draftId)}/mechanics-revision-operations/${encodeURIComponent(operationId)}:recover?world_id=${encodeURIComponent(worldId)}`,{method:'POST'});
}
export async function inspectMechanicsRevision(draftId:string,worldId:string,operationId:string):Promise<{operation:import('../statblocks/revision/savedMechanicsRevisionTypes').RevisionSaveOutcome|null}>{
  return apiFetch(`/api/live/threat-drafts/${encodeURIComponent(draftId)}/mechanics-revision-operations/${encodeURIComponent(operationId)}?world_id=${encodeURIComponent(worldId)}`);
}

export async function getAgentNativeSourceSection(worldId:string,turnId:string,citationIndex:number):
  Promise<import("./types").AgentNativeSourceSectionReadResponseV1> {
  if(!Number.isSafeInteger(citationIndex) || citationIndex<0 || citationIndex>16383) throw new Error("Invalid section index");
  return apiFetch(`/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/native-source-sections/${citationIndex}`);
}


export interface BuddyReadinessResponse {
  schema: "dmb_agent_readiness_v1";
  surface: "build" | "plan" | "play";
  world_graph: boolean;
  configured: boolean;
  issues: string[];
}
export function getBuddyReadiness(surface: BuddyReadinessResponse["surface"], worldGraph: boolean, worldId?: string): Promise<BuddyReadinessResponse> {
  const query = new URLSearchParams({surface, world_graph: String(worldGraph)});
  if (worldId && !usesLoopbackLiveApi()) query.set("world_id", worldId);
  return apiFetch(`/api/live/agent/readiness?${query}`);
}

/** Exact turn-bound related authoring context; never a latest-page substitute. */
export function getAgentRelatedPage(worldId:string,turnId:string,readId:string,segmentIndex?:number):Promise<unknown> {
  const query = segmentIndex === undefined ? "" : `?${new URLSearchParams({segment_index: String(segmentIndex)})}`;
  return apiFetch(`/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/related-pages/${encodeURIComponent(readId)}${query}`);
}

export function getAgentConnectedPageOrigin(worldId:string,turnId:string):Promise<import('./types').AgentConnectedPageOriginV1>{
  return apiFetch(`/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/connected-page-origin`);
}

export async function getAgentNativeSourceClause(worldId:string,turnId:string,citationIndex:number):Promise<import('./types').NativeStatementClauseReadV1>{
  if(!Number.isSafeInteger(citationIndex)||citationIndex<0)throw new Error('Invalid source clause index');
  return apiFetch(`/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/native-source-clauses/${citationIndex}`);
}

export async function getAgentNativeBodyExcerpt(worldId:string,turnId:string,citationIndex:number):
  Promise<import('./types').AgentNativeBodyExcerptReadResponseV2> {
  if(!Number.isSafeInteger(citationIndex) || citationIndex<0 || citationIndex>16383) throw new Error('Invalid excerpt index');
  return apiFetch(`/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/native-body-excerpts/${citationIndex}`);
}

export async function getAgentNativeAssertionSource(worldId:string,turnId:string,citationIndex:number):Promise<import('./types').NativeAssertionSourceReadV1>{
  if(!Number.isSafeInteger(citationIndex)||citationIndex<0)throw new Error('Invalid assertion source index');
  return apiFetch(`/api/live/agent/worlds/${encodeURIComponent(worldId)}/conversation/turns/${encodeURIComponent(turnId)}/native-assertion-sources/${citationIndex}`);
}


export type NativeAuthoringIdentity = {
  selectable?: boolean;
  node_id: string;
  label: string;
  kind: string;
  role: string;
  summary: string | null;
};

export async function getNativeAuthoringIdentities(worldId: string): Promise<NativeAuthoringIdentity[]> {
  const result = await apiFetch<{scope: InspectionPin; identities: NativeAuthoringIdentity[]}>(
    '/api/live/native-graph-inspection/authoring-identities',
    {
      method: 'POST',
      body: JSON.stringify({managed_world_id: worldId, scope_mode: 'world', campaign_id: null}),
    },
  );
  if (result.scope.managed_world_id !== worldId || result.scope.scope_mode !== 'world') {
    throw new Error('The object picker did not match this World.');
  }
  return result.identities;
}

export function getNativeGraphObjects(scope: InspectionScope, signal?: AbortSignal): Promise<NativeGraphObjectIndex> {
 return apiFetch('/api/live/native-graph-inspection/catalog', {
  method: 'POST', signal, body: JSON.stringify({...scope, view: 'objects'}),
 });
}

export type NativeNamedClasses = Pick<NativeGraphObjectIndex, "scope" | "identity" | "completeness"> & {
  schema: "dmb_native_named_classes_v1";
  objects: {id: string; names: string[]; classes: string[]}[];
};

export function getNativeNamedClasses(worldId: string, signal?: AbortSignal): Promise<NativeNamedClasses> {
  return apiFetch('/api/live/native-graph-inspection/catalog', {
    method: 'POST', signal,
    body: JSON.stringify({managed_world_id: worldId, scope_mode: 'world', campaign_id: null, view: 'named-classes'}),
  });
}

export function getNativeGraphCatalog(scope:InspectionScope,signal?:AbortSignal):Promise<NativeGraphCatalog> {
 return apiFetch('/api/live/native-graph-inspection/catalog',{method:'POST',signal,body:JSON.stringify(scope)});
}
export function inspectCurrentWorldEntity(worldId: string, nodeId: string, signal: AbortSignal) {
  return apiFetch<NativeGraphEntity & { entity: { identity: { space_id: string; revision_id: string; entity_id: string } } }>(
    '/api/live/native-graph-inspection/read', {
      method: 'POST', signal, body: JSON.stringify({
        resolve: 'current', scope: { managed_world_id: worldId, scope_mode: 'world', campaign_id: null },
        selection: { kind: 'entity', entity_id: nodeId },
      }),
    },
  );
}

export function inspectNativeGraph(scope:InspectionPin,selection:InspectionSelection,signal?:AbortSignal):Promise<NativeGraphEntity|NativeGraphSource|NativeGraphPdfRegion> {
 return apiFetch('/api/live/native-graph-inspection/read',{method:'POST',signal,body:JSON.stringify({scope,selection})});
}

type NativeRecapSelection = Extract<InspectionSelection, { kind: "source" }>;

export function getNativeRelatedRecaps(scope: InspectionPin, assertionId: string, signal?: AbortSignal) {
  return apiFetch<{
    scope: InspectionPin;
    targets: Array<{
      selection: NativeRecapSelection;
      source_artifact_id: string;
      source_revision_id: string;
    }>;
  }>("/api/live/native-graph-inspection/related-recaps", {
    method: "POST", signal, body: JSON.stringify({ scope, assertion_id: assertionId }),
  });
}

export function readNativeRecapPage(
  scope: InspectionPin, selection: NativeRecapSelection, continuation?: string, signal?: AbortSignal,
) {
  return apiFetch<NativeGraphSource & { next_continuation: string | null }>(
    "/api/live/native-graph-inspection/recap-page",
    { method: "POST", signal, body: JSON.stringify({ read: { scope, selection }, continuation }) },
  );
}

export function getNativeSourceCatalog(scope:InspectionScope,signal?:AbortSignal):Promise<NativeSourceCatalog> {
 return apiFetch('/api/live/native-source-inspection/catalog',{method:'POST',cache:'no-store',signal,body:JSON.stringify(scope)});
}
export function readNativeSource(scope:InspectionPin,selection:NativeSourceSelection,signal?:AbortSignal):Promise<NativeSourceBody> {
 return apiFetch('/api/live/native-source-inspection/read',{method:'POST',cache:'no-store',signal,body:JSON.stringify({scope,...selection})});
}

export function readNativeSourceDocument(
  worldId: string, revisionId: string, signal?: AbortSignal,
): Promise<NativeSourceDocument> {
  return apiFetch("/api/live/native-source-inspection/document", {
    method: "POST", cache: "no-store", signal,
    body: JSON.stringify({
      scope: { managed_world_id: worldId, scope_mode: "world", campaign_id: null },
      source_revision_id: revisionId,
    }),
  });
}

export async function prepareNativeThreat(draft:string,world:string,version:number,pdfRegions?:readonly PdfLocator[], mechanics?:import("../statblocks/revision/savedMechanicsRevisionTypes").SavedMechanicsLocator):Promise<NativeThreatReply> {
  const value=await apiFetch<unknown>(`/api/live/threat-drafts/${encodeURIComponent(draft)}/native-creature/prepare`,{method:'POST',body:JSON.stringify({world_id:world,expected_draft_version:version,pdf_regions:pdfRegions,mechanics_locator:mechanics})});
  const reply=await verifyNativeThreatReply(value,world,draft,mechanics);
  if(reply.state==='prepared'&&reply.review.draft_version!==version)throw new Error('The prepared creature uses another draft version.');
  return reply;
}
export async function confirmNativeThreat(packet:PreparedNativeThreat):Promise<PublishedNativeThreat> {
  const r=packet.review;
  const value=await apiFetch<unknown>(`/api/live/threat-drafts/${encodeURIComponent(r.draft_id)}/native-creature/confirm`,{method:'POST',body:JSON.stringify({review:r,prepared:packet.prepared,token:packet.token})});
  const reply=await verifyNativeThreatReply(value,r.world_id,r.draft_id);
  if(reply.state!=='published'||reply.native_world_id!==r.binding.native_world_id||reply.binding_version!==r.binding.binding_version)throw new Error('Creature confirmation belongs to another World binding. Keep the same review for recovery.');
  return reply;
}
export async function getNativeThreat(draft:string,world:string):Promise<PublishedNativeThreat|null> {
  const value=await apiFetch<unknown>(`/api/live/threat-drafts/${encodeURIComponent(draft)}/native-creature?world_id=${encodeURIComponent(world)}`);
  if(value===null)return null;
  const reply=await verifyNativeThreatReply(value,world,draft);
  if(reply.state!=='published')throw new Error('Creature status is not a published result.');
  return reply;
}

export async function readPublishedNativeRecap(
  managedWorldId: string, campaignId: string, sessionId: string, signal?: AbortSignal,
): Promise<PublishedNativeRecap> {
  const packet = await apiFetch<PublishedNativeRecap>("/api/live/native-source-inspection/published-recap", {
    method: "POST", cache: "no-store", signal,
    body: JSON.stringify({ managed_world_id: managedWorldId, campaign_id: campaignId, session_id: sessionId }),
  });
  if (packet?.schema !== "dmb_native_published_recap_v1" ||
      packet.scope?.managed_world_id !== managedWorldId ||
      packet.scope.scope_mode !== "world" || packet.scope.campaign_id !== null ||
      !packet.scope.native_world_id || !packet.scope.revision_id ||
      !Number.isSafeInteger(packet.scope.binding_version) || packet.scope.binding_version < 1 ||
      packet.campaign_id !== campaignId || packet.session_id !== sessionId ||
      !Array.isArray(packet.evidence_ref_ids) || !packet.evidence_ref_ids.every(id => typeof id === "string" && id.length > 0) ||
      packet.source?.status !== "available" || typeof packet.source.body_text !== "string") {
    throw new Error("The published recap did not match the selected World and session.");
  }
  return packet;
}


export function readPublishedRecapObjects(recap: PublishedNativeRecap, entityId?: string, signal?: AbortSignal) {
  return apiFetch<
    { scope: InspectionPin; objects: { id: string; label: string; ambiguous: boolean }[]; partial: boolean }
    | { kind: "entity"; detail: NativeGraphEntity }
    | { kind: "complete"; detail: WorldGraphObjectProjectionResult }
  >("/api/live/native-source-inspection/published-recap/objects", {
    method: "POST", signal, body: JSON.stringify({
      managed_world_id: recap.scope.managed_world_id, campaign_id: recap.campaign_id,
      session_id: recap.session_id, scope: recap.scope, source_artifact_id: recap.source.source_artifact_id,
      source_revision_id: recap.source.source_revision_id, entity_id: entityId,
    }),
  });
}


export async function withdrawBuildSource(worldId: string, source: { kind: "pdf" | "text"; revision_id: string }) {
  const path = `/api/live/agent/worlds/${encodeURIComponent(worldId)}/build-source-withdrawals`;
  const { response } = await authenticatedApiFetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(source),
  });
  if (!response.ok) throw new Error("Could not delete the document. Refresh and try again.");
}

export async function deleteBuildStatblock(worldId: string, draftId: string, version: number) {
  const query = new URLSearchParams({ world_id: worldId, expected_version: String(version) });
  const { response } = await authenticatedApiFetch(
    `/api/live/threat-drafts/${encodeURIComponent(draftId)}/saved-statblock?${query}`, { method: "DELETE" },
  );
  if (!response.ok) throw new Error("Could not remove the statblock. Refresh and try again.");
}

export interface PdfStatblockReviewSummary {
  review_id: string;
  name: string;
  draft_id: string;
}

export async function listPdfStatblockReviews(worldId: string, signal: AbortSignal): Promise<PdfStatblockReviewSummary[]> {
  const result = await apiFetch<{ reviews: PdfStatblockReviewSummary[] }>(
    `/api/live/agent/worlds/${encodeURIComponent(worldId)}/build-pdf-sources/statblock-reviews`, { signal },
  );
  return result.reviews;
}

export async function workspaceDeletion(world: string, folder: "sessions" | "adventures" | "pages", id: string, revision: number,
  request: {signal: AbortSignal} | {confirmation: string}) {
  const preview = "signal" in request;
  const path = "/api/live/world-workspace/" + folder + "/" + encodeURIComponent(id)
    + (preview ? "/deletion" : "/delete") + "?world_id=" + encodeURIComponent(world);
  const result = await apiFetch<Record<string, unknown>>(path, preview
    ? { signal: request.signal }
    : { method: "POST", body: JSON.stringify(request) });
  if (result.world_id !== world || (folder === "sessions"
    ? result.run_id !== id || result.run_revision !== revision
    : result.document_id !== id || result.revision !== revision))
    throw new Error("Selected item changed");
  const pinCount = result.scene_pin_count ?? 0;
  if (!preview && result.deleted === true) return { confirmation: "", scenePinCount: 0 };
  if (preview && typeof result.confirmation === "string" && /^[0-9a-f]{64}$/.test(result.confirmation)
      && typeof pinCount === "number" && Number.isSafeInteger(pinCount) && pinCount >= 0) {
    return { confirmation: result.confirmation, scenePinCount: pinCount };
  }
  throw new Error("Unexpected workspace deletion response");
}
