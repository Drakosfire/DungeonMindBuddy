import type {
  GeneratedStatblockCandidateV1,
  StatblockDefinitionV1_Input,
  StatblockRevisionResourceV1,
  ValidationReceiptV1,
} from "../contracts/dungeonbuddy-statblocks-v1/client";
import type { PagePresentation } from "../tiptap/pageComposer/presentation";

export type SurfaceSlot = "main" | "sidebar" | "bottom" | "overlay";

export interface SurfaceModuleDefinition {
  module_id: string;
  title: string;
  default_slot: SurfaceSlot;
  required: boolean;
  enabled_by_default: boolean;
  description: string;
  config_schema: unknown;
}

export interface SurfaceModuleInstance {
  module_id: string;
  slot: SurfaceSlot;
  order: number;
  enabled: boolean;
  collapsed: boolean;
  size: string | null;
  config: Record<string, unknown>;
}

export interface SurfaceLayout {
  schema_version: string;
  layout_version: number;
  updated_at: string;
  campaign_id: string;
  session: number;
  modules: SurfaceModuleInstance[];
}

export interface LiveNowState {
  day_label: string;
  party_position: string;
  route_intent: string;
  active_weather: string | null;
  next_suggested_beat: string;
}

export interface LiveState {
  schema_version: string;
  campaign_id: string;
  session: number;
  derived: boolean;
  authoritative: boolean;
  derived_from: string[];
  generated_at: string;
  now: LiveNowState;
  open_loop_count: number;
  pending_roll_tables: string[];
  enabled_surface_modules: string[];
  queued_job_count: number;
  recent_event_count: number;
}

export interface LiveSurfaceResponse {
  catalog: SurfaceModuleDefinition[];
  layout: SurfaceLayout;
  state: LiveState;
}

export interface LiveEventsResponse {
  events: LiveEvent[];
}

export interface LiveJobsResponse {
  jobs: LiveJob[];
}

export type ProjectionTargetType =
  | "event"
  | "roll_table"
  | "npc"
  | "location"
  | "runbook_section"
  | "job"
  | "open_loop"
  | "source_packet";

export type ProjectionSourceStatus =
  | "derived"
  | "authoritative"
  | "live_only"
  | "stale"
  | "missing"
  | "unknown";

export type TimelineStatus = "projected" | "active" | "played" | "skipped" | "blocked" | "unknown";

export interface PlanViewRef {
  target_type: ProjectionTargetType;
  target_id: string;
  label: string;
  source_status: ProjectionSourceStatus;
  role?: string | null;
}

export interface PlanViewStateLinks {
  event_ids: string[];
  job_ids: string[];
  open_loop_ids: string[];
}

export interface PlanViewTimelineRow {
  id: string;
  label: string;
  status: TimelineStatus;
  time_hint?: string | null;
  summary: string;
  table_ready_prompt?: string | null;
  refs: PlanViewRef[];
  state_links: PlanViewStateLinks;
}

export interface PlanViewProjection {
  schema_version: string;
  campaign_id: string;
  world_id?: string;
  session: number;
  authoritative: false;
  generated_at: string;
  derived_from: string[];
  timeline: PlanViewTimelineRow[];
}

export interface ManagedWorldPlanContextV2 {
  schema_version: "dmb_managed_world_plan_context_v2";
  scope_mode: "world";
  world_id: string;
  campaign_id: null;
  session: null;
  authoritative: false;
  generated_at: string;
  derived_from: string[];
  timeline: [];
}

export type ArtifactKind = "event" | "roll_table";

export type ArtifactContentType = "application/json" | "text/markdown";

export interface ProjectionTarget {
  target_type: ProjectionTargetType;
  target_id: string;
  label: string;
  source_status: ProjectionSourceStatus;
  metadata?: Record<string, unknown>;
}

export interface ArtifactReadProvenance {
  source_path: string | null;
  source_role: string | null;
  generated_by: string;
  notes: string | null;
}

export interface ArtifactReadPayload {
  content_type: ArtifactContentType;
  data: Record<string, unknown> | null;
  text: string | null;
}

export interface ArtifactReadResponse {
  schema_version: string;
  target: ProjectionTarget;
  artifact_kind: ArtifactKind;
  title: string;
  read_only: true;
  file_state_token: string | null;
  payload: ArtifactReadPayload;
  provenance: ArtifactReadProvenance;
  metadata: Record<string, unknown>;
}

export type ProjectionCommandType =
  | "append_observation"
  | "queue_canon_patch"
  | "patch_artifact"
  | "create_open_loop"
  | "update_open_loop"
  | "pin_scene_state"
  | "update_job_status"
  | "record_ruling"
  | "request_retrieval_refresh"
  | "update_layout";

export type ProjectionWriteLane =
  | "observed_play"
  | "canon_patch"
  | "prep_note"
  | "live_state_pin"
  | "job_queue"
  | "retrieval_curation"
  | "layout_config"
  | "rules_ruling";

export type ProjectionRiskLevel = "low" | "medium" | "high";

export interface ProjectionCapability {
  command_type: ProjectionCommandType;
  label: string;
  lane: ProjectionWriteLane;
  enabled: boolean;
  required_fields: string[];
  risk_level: ProjectionRiskLevel;
  disabled_reason: string | null;
  metadata: Record<string, unknown>;
}

export interface CapabilityReadResponse {
  schema_version: string;
  target: ProjectionTarget;
  capabilities: ProjectionCapability[];
  metadata: Record<string, unknown>;
}

export type ProjectionRequesterType = "human_ui" | "agent" | "system";

export interface ProjectionCommandRequester {
  requester_type: ProjectionRequesterType;
  requester_id: string | null;
}

export interface ProjectionEvidenceRef {
  target: ProjectionTarget;
  note: string | null;
}

export interface ProjectionCommand {
  command_type: ProjectionCommandType;
  target: ProjectionTarget;
  lane: ProjectionWriteLane;
  payload: Record<string, unknown>;
  evidence: ProjectionEvidenceRef[];
  requested_by: ProjectionCommandRequester;
  idempotency_key: string | null;
}

export interface ProjectionInvalidation {
  projection_key: string;
  target: ProjectionTarget | null;
  reason: string;
}

export type ProjectionWriteStatus = "accepted" | "rejected" | "conflict" | "noop";

export interface ProjectionConflict {
  conflict_type: string;
  message: string;
  target: ProjectionTarget | null;
  recoverable: boolean;
}

export interface ProjectionWriteResult {
  write_id: string;
  status: ProjectionWriteStatus;
  events_appended: string[];
  jobs_queued: string[];
  artifacts_changed: ProjectionTarget[];
  invalidations: ProjectionInvalidation[];
  conflicts: ProjectionConflict[];
  diagnostics: string[];
  metadata: Record<string, unknown>;
}

export interface PatchArtifactMetadata {
  patch?: {
    dry_run?: boolean;
    source_path?: string;
    file_state_token_before?: string;
    file_state_token_after?: string;
    old_text_length?: number;
    new_text_length?: number;
    replacement_count?: number;
    unified_diff?: string;
  };
}

export interface CommandRefreshResult {
  status: "refreshed" | "refresh_failed";
  artifact?: ArtifactReadResponse | null;
  error?: string | null;
}

export interface TurnClassification {
  latency_mode: string;
  event_type: string;
  intent?: string;
  confidence?: string;
  table_id?: string | null;
  roll?: number | null;
  skill_check?: Record<string, unknown> | null;
}

export interface LegacyPathCitation {
  kind?: "legacy_path";
  evidence_id: string;
  path: string;
  line_start: number | null;
  line_end: number | null;
  source_role: string;
  authority: string;
}

export interface WorldGraphAnchorCitation {
  schema: "dmb_world_graph_anchor_citation_v1";
  kind: "world_graph_anchor";
  anchor_id: string;
  world_id: string;
  campaign_id: string;
  focus: { kind: "none" | "session"; session_id: string | null };
  admissibility: string;
  revision_id: string;
}

export interface GraphReferenceCitation {
  schema: "dmb_graph_reference_v1";
  kind: "graph_reference";
  revision_id: string;
  object_kind: "assertion" | "node" | "relationship" | "claim" | string;
  object_id: string;
  label?: string | null;
  claim_id?: string | null;
  world_id?: string;
  campaign_id?: string;
  focus?: { kind: "none" | "session"; session_id: string | null };
  admissibility?: string;
}

export interface SourceCitationCitation {
  schema: "dmb_source_citation_v1";
  kind: "source_citation";
  revision_id: string;
  anchor_id: string;
  source_artifact_id?: string | null;
  content_sha256?: string | null;
  line_start?: number | null;
  line_end?: number | null;
  truncated?: boolean;
  source_read_id?: string | null;
  world_id?: string;
  campaign_id?: string;
  focus?: { kind: "none" | "session"; session_id: string | null };
  admissibility?: string;
}

export type LiveQueryCitation =
  | LegacyPathCitation
  | WorldGraphAnchorCitation
  | GraphReferenceCitation
  | SourceCitationCitation;

export type HermesGraphGroundingState =
  | "grounded"
  | "partial"
  | "abstained"
  | "error"
  /** No graph tool was called this turn; answer came from the visible conversation. */
  | "conversation_context";

export interface HermesGraphGrounding {
  schema: "dmb_hermes_graph_grounding_v1";
  state: HermesGraphGroundingState;
  world_id: string;
  campaign_id: string;
  /** Older campaign-scoped envelopes omit this field. */
  scope_mode?: "campaign" | "world";
  focus: { kind: "none" | "session"; session_id: string | null };
  admissibility: string;
  revision_id: string | null;
  successful_tool_count: number;
  source_anchor_count: number;
  diagnostic_codes: string[];
  warnings: string[];
  /** Additive retrieval-session acceptance from structured graph answers. */
  acceptance_state?: string | null;
  accepted_claim_ids?: string[];
  rejected_claim_ids?: string[];
  reason_codes?: string[];
  graph_reference_count?: number | null;
}

export interface HermesGraphToolTraceEvent {
  tool_name: string;
  state: "start" | "completion" | "error" | string;
  duration_ms: number | null;
  world_id: string | null;
  campaign_id: string | null;
  focus: { kind: string | null; session_id: string | null } | null;
  admissibility: string | null;
  revision_pin: string | null;
  bounded_ids: Record<string, unknown>;
  retrieval_schema: string | null;
  outcome: string | null;
  matched_node_ids: string[];
  relationship_ids: string[];
  source_anchor_ids: string[];
  diagnostic_codes: string[];
}

export interface LiveContextEvidenceRef {
  evidence_id?: string;
  path: string;
  source_role: string;
  authority: string;
  unit_id?: string | null;
  line_start?: number | null;
  line_end?: number | null;
  text_excerpt?: string | null;
  routes?: string[];
  forbidden_uses?: string[];
}

export interface LiveContextRejectedRef {
  rejection_id?: string;
  reason_code: string;
  evidence: LiveContextEvidenceRef;
}

export interface LiveContextPacket {
  schema: string;
  question_id: string;
  intent_class: string;
  admitted_evidence: LiveContextEvidenceRef[];
  rejected_evidence: LiveContextRejectedRef[];
  claims?: Array<Record<string, unknown>>;
  planning_implications?: string[];
  capability_status?: Record<string, unknown>;
  query_signals?: {
    asks_for_last_or_final?: boolean;
    asks_for_play_event?: boolean;
    session_numbers?: number[];
  };
}

export type LiveQueryBackend = "live" | "hermes";

export type HermesConversationHistoryRole = "user" | "assistant";

export interface HermesConversationHistoryMessage {
  role: HermesConversationHistoryRole;
  content: string;
}

export type AgentInteractionTraceUsageStatus = "reported" | "partial" | "unavailable" | string;
export type AgentInteractionTraceCostStatus =
  | "estimated"
  | "partial"
  | "reported"
  | "no_provider_fee"
  | "unavailable"
  | string;

export interface AgentInteractionTraceUsage {
  available: boolean;
  status?: AgentInteractionTraceUsageStatus;
  input_tokens: number | null;
  cached_input_tokens?: number | null;
  cache_write_input_tokens?: number | null;
  uncached_input_tokens?: number | null;
  output_tokens: number | null;
  reasoning_tokens?: number | null;
  total_tokens: number | null;
  model_call_count?: number;
  usage_reported_call_count?: number;
  observed_model_call_count?: number;
}

export interface AgentInteractionTraceCost {
  status: AgentInteractionTraceCostStatus;
  usd: number | null;
  currency?: string | null;
  priced_call_count?: number;
  unpriced_call_count?: number;
  rates_per_1m_usd?: Record<string, number>;
  pricing_table_matched?: boolean;
}

export interface AgentInteractionModelCallTrace {
  call_id: string;
  runtime_api_request_id?: string | null;
  runtime_turn_id?: string | null;
  sequence: number;
  status: string;
  provider?: string | null;
  requested_model?: string | null;
  response_model?: string | null;
  api_mode?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  duration_ms?: number | null;
  request_summary?: Record<string, number>;
  usage: AgentInteractionTraceUsage;
  cost?: AgentInteractionTraceCost;
  finish_reason?: string | null;
  retry_count?: number;
  retryable?: boolean;
  status_code?: number | null;
  error_type?: string | null;
}

export interface AgentInteractionTraceSpan {
  span_id: string;
  parent_span_id?: string | null;
  kind: string;
  name: string;
  status: string;
  started_at?: string | null;
  completed_at?: string | null;
  duration_ms?: number | null;
  attributes?: Record<string, string | number | boolean | null>;
}

export interface AgentInteractionTraceStep {
  name: string;
  summary: string;
}

export interface AgentInteractionTraceArtifactRef {
  kind: string;
  path: string;
  label?: string | null;
}

export interface HermesConversationTraceContext {
  history_present: boolean;
  message_count: number;
  pair_count: number;
  payload_shape: "role_content_only" | string;
  graph_metadata_in_history: boolean;
  hermes_session_pointer_in_request: boolean;
  hermes_session_pointer_status?: "absent" | "accepted" | "rejected" | "recovered" | string;
  worker_pid_changed?: boolean;
  fresh_graph_revision_used?: boolean;
}

export interface AgentInteractionContextSummary {
  admitted_count?: number;
  rejected_count?: number;
  admitted_excerpt_char_count?: number;
  admitted_excerpt_token_estimate?: number;
  rejected_excerpt_char_count?: number;
  rejected_excerpt_token_estimate?: number;
  total_excerpt_char_count?: number;
  total_excerpt_token_estimate?: number;
  context_payload_kind?: string | null;
  manifest_path?: string | null;
  answerable_now?: boolean | null;
  intent_class?: string | null;
  suggested_route_count?: number;
  verdict?: string | null;
}

export interface AgentInteractionAdmittedContextItem {
  path?: string;
  source_role?: string;
  authority?: string;
  line_start?: number | null;
  line_end?: number | null;
  text_excerpt: string;
}

export type RetrievalFreshnessDecisionKind = "fresh_retrieval" | "thread_context" | "blended" | "insufficient_grounding";

export interface RetrievalFreshnessDecision {
  schema: "dmb_retrieval_freshness_decision_v1";
  decision: RetrievalFreshnessDecisionKind;
  used_fresh_retrieval: boolean;
  used_thread_context: boolean;
  admitted_evidence_count: number;
  rejected_evidence_count: number;
  prior_turn_count: number;
  reason: string;
  warnings: string[];
}

export interface AgentInteractionTrace {
  schema?: "dmb_agent_turn_trace_v1" | string;
  trace_id: string;
  agent_thread_id?: string | null;
  turn_id?: string | null;
  runtime: string;
  backend: string;
  mode: string;
  provider?: string | null;
  model?: string | null;
  started_at: string;
  completed_at: string;
  elapsed_ms: number;
  status: string;
  toolset?: string | null;
  command_summary?: string | null;
  prompt_preview?: string | null;
  prompt_char_count?: number | null;
  prompt_token_estimate?: number | null;
  usage: AgentInteractionTraceUsage;
  cost?: AgentInteractionTraceCost;
  model_calls?: AgentInteractionModelCallTrace[];
  spans?: AgentInteractionTraceSpan[];
  steps: AgentInteractionTraceStep[];
  context_summary: AgentInteractionContextSummary;
  artifact_refs: AgentInteractionTraceArtifactRef[];
  /** Additive PR354 graph-tool events; presentation owned by PR355. */
  tool_events?: HermesGraphToolTraceEvent[];
  hermes_session_id?: string | null;
  process_isolation?: string | null;
  /** Explicit Hermes answer scope when declare_conversation_context completed. */
  answer_scope?: "graph" | "conversation_context" | null;
  tool_event_count?: number | null;
  evidence_event_count?: number | null;
  final_response_present?: boolean | null;
  validator_path?: string | null;
  /** Server-derived request telemetry; prose and graph metadata are never echoed. */
  conversation_context?: HermesConversationTraceContext | null;
  warnings: string[];
}

export interface HermesSessionHandle {
  sessionId: string;
  title?: string | null;
  runtime: "cli" | "api" | "in_process" | "unknown" | string;
  createdAt?: string | null;
  updatedAt?: string | null;
}

export type CitationFreshnessStatus = "current" | "changed" | "unknown" | "unavailable";

export interface AgentEvidenceSnapshot {
  schema: "dmb_agent_evidence_snapshot_v1";
  evidence_id: string;
  path: string;
  line_start?: number | null;
  line_end?: number | null;
  source_role?: string | null;
  authority?: string | null;
  fingerprint: string;
  fingerprint_algorithm: "sha256:locator-v1" | "sha256:source-lines-v1" | "locator-v1";
  captured_at: string;
}

export interface CitationFreshnessCheckResult {
  status: CitationFreshnessStatus;
  checked_at: string;
  diagnostics: string[];
  warnings: string[];
}

export interface AgentInteractionTurn {
  turnId: string;
  askedAt: string;
  completedAt?: string | null;
  question: string;
  answer: string;
  backend: LiveQueryBackend | "plan_edit";
  status: "ok" | "error" | "partial" | string;
  contextSummary?: AgentInteractionContextSummary;
  agentTurnResolved?: IndexAgentTurnResolvedSummary | WorldPlanAgentTurnResolvedSummary | null;
  citations?: LiveQueryCitation[];
  trace?: AgentInteractionTrace | null;
  warnings?: string[];
  retrievalFreshness?: RetrievalFreshnessDecision | null;
  evidenceSnapshots?: AgentEvidenceSnapshot[];
  corpusFreshness?: CitationFreshnessCheckResult | null;
  worldGraphContext?: AgentWorldGraphQueryContext | null;
  worldGraphContextSummary?: PersistedWorldGraphContextSummary | null;
  grounding?: HermesGraphGrounding | null;
  s1Support?: {
    lagDisclosure?: string | null;
    admittedRecapExcerpt?: string | null;
  } | null;
  planEdit?: {
    proposalSummary: string;
    replacementMarkdown: string;
    applied: boolean;
    targetKind: "replace_selection" | "insert_at_caret" | "replace_playable_body" | "insert_at_boundary";
  } | null;
}

/** Accepted generic turn route, narrowed to Index's honest no-work/no-graph contract. */
export interface IndexAgentTurnRequestV1 {
  schema: "dmb_agent_turn_request_v1";
  client_thread_id: string;
  turn_id: string;
  surface: { surface_id: "index"; instance_id: string };
  owner_scope: { kind: "world"; world_id: string } | null;
  primary_work: null;
  client_work_state: "none";
  graph_request: { mode: "none" };
  graph_selection: null;
  message: string;
}

export interface IndexAgentTurnResponseV1 {
  schema: "dmb_agent_turn_response_v1";
  client_thread_id: string;
  turn_id: string;
  surface: { surface_id: string; instance_id: string; status: "resolved" | "rejected" | "unavailable" };
  owner_scope: { status: "absent" | "resolved" | "rejected" | "unavailable"; kind: "world" | "campaign" | null; owner_id: string | null; name: string | null };
  primary_work: { status: "absent" | "resolved" | "changed_since_expected" | "foreign" | "removed" | "unavailable"; kind: string | null; object_id: string | null; revision_used: string | number | null; expected_revision: number | null };
  client_work_state_reported: "none" | "saved_clean" | "saved_dirty" | "new_unsaved";
  graph: { status: "not_requested" | "ready" | "empty" | "unavailable" | "rejected"; world_id: string | null; campaign_id: string | null; scope_mode: "world" | "campaign" | null; revision_id: string | null; selection_node_id: string | null; selection_found: boolean | null; head_revision_id: string | null; is_head: boolean | null };
  conversation: { client_thread_id: string; turn_id: string; pointer_status: "absent" | "accepted" | "recovered" | "rejected" | "reused"; pointer_id: string | null };
  answer: { status: "ok" | "error"; text: string | null; code: string | null; message: string | null; graph_grounded: boolean; trace: Record<string, unknown> };
}

/** Bounded, source-free facts kept with one browser-local Index transcript turn. */
export interface IndexAgentTurnResolvedSummary {
  surfaceId: "index";
  instanceId: string;
  ownerStatus: "absent" | "resolved";
  ownerId: string | null;
  ownerName: string | null;
  workStatus: "absent";
  graphStatus: "not_requested";
  pointerStatus: "absent" | "accepted" | "recovered" | "rejected" | "reused";
}

/** Exact source-free basis selected by the atomic current World Plan read. */
export interface WorldPlanAgentContentBasisV1 {
  world_id: string;
  document_id: string;
  object_revision: number;
  work_revision_id: string;
  revision_n: number;
  content_sha256: string;
  committed_status: "committed";
  has_divergent_working_copy: boolean;
}

/** Camel-case bounded receipt stored with one browser-local World Plan turn. */
export interface WorldPlanAgentContentBasisSummary {
  worldId: string;
  documentId: string;
  objectRevision: number;
  workRevisionId: string;
  revisionN: number;
  contentSha256: string;
  committedStatus: "committed";
  hasDivergentWorkingCopy: boolean;
}

/** Bounded source-free facts kept with one browser-local World Plan turn. */
export interface WorldPlanAgentTurnResolvedSummary {
  surfaceId: "plan";
  instanceId: string;
  ownerStatus: "resolved";
  ownerId: string;
  ownerName?: string | null;
  workKind: "plan";
  workObjectId: string;
  workStatus: "resolved" | "changed_since_expected";
  expectedRevision: number;
  revisionUsed: number;
  contentBasis?: WorldPlanAgentContentBasisSummary;
  clientWorkState: "saved_clean" | "saved_dirty";
  graphStatus: "not_requested";
  pointerStatus: "absent" | "accepted" | "recovered" | "rejected" | "reused";
}

export interface WorldPlanSelectedPlayableTargetV1 {
  schema: "dmb_plan_playable_target_v1";
  kind: "scene" | "beat" | "choice" | "option";
  id: string;
}

export interface WorldPlanContextPolicyV1 {
  schema: "dmb_plan_context_policy_v1";
  policy: "auto_plan_world";
}

export interface WorldPlanContextPolicyV2 {
  schema:'dmb_plan_context_policy_v2';policy:'auto_plan_world';graph_source:'reviewed_native_graph';
}

export interface WorldPlanGraphContextFailureV1 {
  schema: "dmb_plan_world_graph_context_failure_v1";
  status: "pre_dispatch_failed";
  failure_code: string;
  provider_dispatched: false;
  automatic_downgrade: false;
}

/** Accepted generic turn route, bound to one saved Plan in a verified World. */
export interface WorldQuestionRequest {
  working_text?: {requested_change?: "title" | "opening" | "replace_selection" | "append" | "section" | "branch"; title: string; text: string; selection: string; truncated: boolean};
  schema: "dmb_agent_turn_request_v1";
  client_thread_id: string;
  turn_id: string;
  conversation_baseline: {expected_active_conversation_id: string | null; expected_pointer_revision: number};
  surface: {surface_id: "build" | "plan"; instance_id: string};
  owner_scope: {kind: "world"; world_id: string};
  primary_work: null;
  client_work_state: "none" | "new_unsaved";
  graph_request: Extract<WorldPlayAgentTurnRequestV1["graph_request"], {mode: "world"}>;
  graph_selection: null;
  message: string;
}

export interface WorldPlanAgentTurnRequestV1 {
  plan_requested_operation?: "discuss" | "write_current_page";
  authored_references?: AuthoredReferencesV2;
  plan_authoring_capture?: import("./planAuthoringReviewApi").PlanOpeningCapture | null;
  plan_placement_catalog?: import("./planAuthoringReviewApi").PlanPlacementCatalog | null;
  schema: "dmb_agent_turn_request_v1";
  client_thread_id: string;
  turn_id: string;
  surface: { surface_id: "plan"; instance_id: string };
  owner_scope: { kind: "world"; world_id: string };
  primary_work: {
    kind: "plan";
    object_id: string;
    expected_revision: number;
    expected_revision_n: number;
    expected_content_sha256: string;
  };
  plan_context_policy?: WorldPlanContextPolicyV1|WorldPlanContextPolicyV2;
  playable_target?: WorldPlanSelectedPlayableTargetV1 | null;
  client_work_state: "saved_clean" | "saved_dirty";
  graph_request: { mode: "none" };
  graph_selection: null;
  message: string;
}

/** Exact saved session content admitted by the Play reader. */
export interface WorldPlayContentBasis {
  edition_revision: number;
  edition_revision_id: string | null;
  content_sha256: string;
}

export interface WorldPlayTarget {
  beat_id: string;
  scene_id: string | null;
  inspected_scene_id?: string;
  marker_grammar_version: "v2";
}

/** Play submits an admitted World Run. The server resolves its Graph binding and revision. */
export interface WorldPlayAgentTurnRequestV1 {
  authored_references?: AuthoredReferencesV2;
  schema: "dmb_agent_turn_request_v1";
  client_thread_id: string;
  turn_id: string;
  surface: { surface_id: "play"; instance_id: string };
  owner_scope: { kind: "world"; world_id: string };
  primary_work: { kind: "run"; object_id: string; expected_revision: number; play_content_basis: WorldPlayContentBasis };
  play_target: WorldPlayTarget;
  client_work_state: "saved_clean";
  graph_request: { mode: "none" } | {
    mode: "world";
    world_id: string;
    campaign_id: null;
    revision_pin: null;
    focus: { kind: "none"; session_id: null; campaign_id: null };
  };
  graph_selection: null;
  message: string;
}

export type ReviewedStepReference = {conversation_id:string;source_turn_id:string;command_id:string};

export type BuildQuestionReply = {option_index: number} | {answers: (string | null)[]};

/** Build retains a verified saved basis and separately captured authored working context. */
export interface WorldBuildAgentTurnRequestV1 {
  clarification_choice?: {turn_id: string; pointer_revision: number} & BuildQuestionReply;
  build_authored_references?: AuthoredReferenceInput;
  build_image_move_capture?: import("./buildImageMoveReviewApi").BuildImageMoveCapture;
  retry_of?: {turn_id:string;revision:number;retained_snapshot_sha256?:string;question_only?:true;answer_in_conversation?:true};
  reviewed_step?: ReviewedStepReference;
  build_draft_context?: {snapshot:WorldBuildDraftSnapshotV1;conversation_id:string;expected_pointer_revision:number};
  build_write_capability?: Omit<import("./buildDocumentProposalApi").BuildProposalRequest, "instruction" | "origin"> & {
    boundary_editor_json?: string;
  };
  schema: "dmb_agent_turn_request_v1";
  client_thread_id: string;
  turn_id: string;
  surface: { surface_id: "build"; instance_id: string };
  owner_scope: { kind: "world"; world_id: string };
  primary_work: { kind: "build"; object_id: string; expected_revision: number; expected_content_sha256: string };
  client_work_state: "saved_clean" | "saved_dirty";
  graph_request: { mode: "none" } | WorldPlayAgentTurnRequestV1["graph_request"];
  graph_selection: null;
  message: string;
}

/** Wire shape returned by the accepted generic turn route; runtime-validated by its caller. */
export interface LoreSaveReviewReference {
  schema: "dmb_lore_save_review_reference_v1";
  conversation_id: string;
  turn_id: string;
  review_sha256: string;
  title: string;
}

export interface WorldPlanAgentTurnResponseV1 {
  lore_save_review?: LoreSaveReviewReference;
  plan_proposal?: import("./planAuthoringReviewApi").PlanAuthoredProposal | null;
  knowledge_context?: WorldBuildKnowledgeContext;
  schema: "dmb_agent_turn_response_v1";
  client_thread_id: string;
  turn_id: string;
  surface: {
    surface_id: string;
    instance_id: string;
    status: "resolved" | "rejected" | "unavailable";
  };
  owner_scope: {
    status: "absent" | "resolved" | "rejected" | "unavailable";
    kind: "world" | "campaign" | null;
    owner_id: string | null;
    name: string | null;
  };
  primary_work: {
    status: "absent" | "resolved" | "changed_since_expected" | "foreign" | "removed" | "unavailable";
    kind: string | null;
    object_id: string | null;
    revision_used: string | number | null;
    expected_revision: number | null;
    content_basis: WorldPlanAgentContentBasisV1 | null;
  };
  client_work_state_reported: "none" | "saved_clean" | "saved_dirty" | "new_unsaved";
  graph: {
    status: "not_requested" | "ready" | "empty" | "unavailable" | "rejected" | "replayed";
    world_id: string | null;
    campaign_id: string | null;
    scope_mode: "world" | "campaign" | null;
    revision_id: string | null;
    focus: Record<string, unknown> | null;
    selection_node_id: string | null;
    selection_found: boolean | null;
    head_revision_id: string | null;
    is_head: boolean | null;
  };
  conversation: {
    client_thread_id: string;
    turn_id: string;
    pointer_status: "absent" | "accepted" | "recovered" | "rejected" | "reused";
    pointer_id: string | null;
    conversation_id?: string | null;
  };
  answer: {
    status: "ok" | "error";
    text: string | null;
    code: string | null;
    message: string | null;
    graph_grounded: boolean;
    trace: Record<string, unknown>;
  };
}

export type WorldPlanGraphAnswerContextStatusV1 =
  | "graph_grounded"
  | "graph_grounded_partial"
  | "plan_only_insufficient_evidence"
  | "plan_only_graph_unused";

export interface WorldPlanGraphExecutionProjectionV1 {
  schema: "dmb_agent_plan_world_graph_execution_projection_v1";
  claimability:
    | "safe_to_reclaim_without_dispatch"
    | "explicit_new_attempt_required"
    | "blocked_unknown_or_sent"
    | "completed";
  authorization_state:
    | "none"
    | "authorized"
    | "sdk_entered"
    | "response_received"
    | "known_not_sent"
    | "outcome_unknown";
  automatic_redispatch: false;
}

export interface WorldPlanGraphContextReceiptV1 {
  schema: "dmb_agent_plan_world_graph_context_receipt_v1";
  receipt_serializer_version: "canonical-json-utf8-v1";
  context_receipt_sha256: string;
  plan_context_policy: WorldPlanContextPolicyV1|WorldPlanContextPolicyV2;
  plan_basis: {
    world_id: string;
    document_id: string;
    object_revision: number;
    work_revision_id: string;
    revision_n: number;
    content_sha256: string;
  };
  playable_target: {
    schema: "dmb_plan_playable_target_receipt_v1";
    kind: "scene" | "beat" | "choice" | "option";
    id: string;
    marker_grammar_version: "v1" | "v2";
  } | null;
  graph_authority: {
    managed_world_id: string;
    native_world_id: string;
    binding_version: number;
    scope_mode: "world";
    campaign_id: null;
    admissibility_version: string;
    graph_revision: string;
  };
  graph_packet: {
    schema: "dmb_plan_world_graph_packet_v1";
    packet_serializer_version: "canonical-json-utf8-v1";
    selection_policy_version: string;
    evidence_sufficiency_policy_version: string;
    retrieval_packet_sha256: string;
    candidate_assertion_ids: string[];
    candidate_relationship_ids: string[];
    candidate_evidence_ref_ids: string[];
    retrieval_status: "complete" | "empty";
    evidence_sufficiency_status: "sufficient" | "insufficient";
    result_limit: number;
    coverage_status: "complete" | "incomplete";
    truncated: boolean;
    omission_reasons: string[];
  };
  assembled_input: {
    packet_disposition: "included" | "omitted_insufficient";
    packet_disposition_reason: "insufficient_evidence" | null;
    assembler_version: string;
    budget_policy_version: string;
    provider_model_name: string;
    provider_model_version: string;
    tokenizer_name: string;
    tokenizer_version: string;
    provider_envelope_input_tokens: number;
    output_token_reserve: number;
    context_window_limit: number | null;
    dispatched_packet_sha256: string | null;
    dispatched_assertion_ids: string[];
    dispatched_relationship_ids: string[];
    dispatched_evidence_ref_ids: string[];
    source_token_accounting: Array<{
      source_kind: "plan" | "history" | "graph" | "instructions" | "tools" | "message";
      source_id: string;
      input_tokens: number;
    }>;
    included_history: Array<{ turn_id: string; answer_sha256: string }>;
    assembled_input_sha256: string;
  };
  evidence_mode: "metadata_only";
  source_opened: false;
}

/** Native Play source commitments; never reinterpreted as a Plan receipt. */
export interface WorldPlayRunContextReceiptV2 extends WorldPlayContentBasis, WorldPlayTarget {
  schema: "dmb_play_run_turn_context_receipt_v2";
  world_id: string; run_id: string; run_revision: number;
  runbook_object_id: string; runbook_object_revision: number;
  runbook_work_revision_id: string; runbook_revision_n: number; runbook_content_sha256: string;
  scene_note: string | null; scene_note_sha256: string | null;
}
export interface WorldPlaySourceLocator {
  world_id: string; run_id: string; run_revision: number;
  edition: WorldPlayContentBasis; beat_id: string; scene_id: string | null;
}
export interface WorldPlaySourceManifestEntry {
  source_id: string; source_kind: "current_moment" | "scene_note";
  locator: WorldPlaySourceLocator; payload_sha256: string; payload_utf8_bytes: number;
  text_sha256: string; text_utf8_bytes: number; text_codepoints: number;
}
export interface PlayAuthoredSourceContextV1 {
  schema:'dmb_play_authored_source_context_v1';
  authority:Extract<PlanSourceContextReceiptV1['source_authority'],{schema_version:'dmb_native_corpus_authority_v1'}>;
  references:AuthoredReferencesV2;
}
export interface WorldPlayGraphContextReceiptV1 {
  authored_source_context?:PlayAuthoredSourceContextV1;
  schema: "dmb_play_world_graph_context_receipt_v1";
  receipt_serializer_version: "canonical-json-utf8-v1"; context_receipt_sha256: string;
  play_graph_policy: { schema: "dmb_play_graph_policy_v1"; policy: "native_play_world_v1" };
  play_basis: WorldPlayRunContextReceiptV2;
  play_sources: { schema: "dmb_play_source_manifest_v1"; entries: WorldPlaySourceManifestEntry[]; manifest_sha256: string };
  play_source_frame_sha256: string; retrieval_session_id: string;
  graph_authority: WorldPlanGraphContextReceiptV1["graph_authority"];
  graph_packet: Omit<WorldPlanGraphContextReceiptV1["graph_packet"], "schema"> & { schema: "dmb_play_world_graph_packet_v1" };
  assembled_input: Omit<WorldPlanGraphContextReceiptV1["assembled_input"], "source_token_accounting"> & {
    source_token_accounting: { source_kind: "play" | "history" | "graph" | "instructions" | "tools" | "message" | "rules"; source_id: string; input_tokens: number }[];
  };
  evidence_mode: "metadata_only"; source_opened: false;
}

export interface WorldPlayGraphCompletionV1 {
  schema: "dmb_play_world_graph_completion_v1"; context_receipt_sha256: string;
  answer_basis: "play_sources" | "world_graph" | "play_sources_plus_world_graph" | "nonfactual_context";
  answer_context_status: "graph_grounded" | "graph_grounded_partial" | "play_only_insufficient_evidence" | "play_only_graph_unused";
  answer_segments: (Extract<WorldPlanGraphAnswerSegmentV1, { kind: "graph_claim" | "connective" }> | {
    kind: "play_context_claim"; text: string; source_ids: string[];
  })[];
  citation_map: WorldPlanGraphCitationMapV2 | null;
}
export type PlaySurfaceNativeContextResponseV1=AgentSurfaceNativeContextResponseV1 & {
  receipt:SurfaceNativeContextReceiptV1 & {work_context:Extract<SurfaceNativeWorkContextV1,{surface_id:'play'}>};
  completion:SurfaceNativeCompletionV1|null;
};
export type WorldPlayAgentContextV1=LegacyWorldPlayAgentContextV1|PlaySurfaceNativeContextResponseV1;
export interface LegacyWorldPlayAgentContextV1 {
  schema: "dmb_agent_play_world_graph_context_response_v1";
  receipt: WorldPlayGraphContextReceiptV1; completion: WorldPlayGraphCompletionV1 | SurfaceSourceCompletionV1 | SurfaceEvidenceCompletion | null;
  execution: WorldPlanGraphExecutionProjectionV1 | null; delivery_replay: boolean;
}

export type WorldPlanGraphAnswerSegmentV1 =
  | {
    kind: "graph_claim";
    claim_id: string;
    text: string;
    target_kind: "assertion" | "relationship";
    target_id: string;
    graph_revision: string;
    evidence_ref_ids: string[];
  }
  | { kind: "session_evidence_claim"; text:string;run_id:string;review_revision:number;evidence_sha256:string }
  | { kind: "plan_claim"; text: string; plan_content_sha256: string }
  | { kind: "proposal"; text: string; label: "invented_idea" | "image_prompt" }
  | { kind: "connective"; text: string };

export interface WorldPlanGraphCitationV1 {
  claim_id: string;
  target_kind: "assertion" | "relationship";
  target_id: string;
  graph_revision: string;
  evidence_ref_ids: string[];
  source_opened: false;
}

export interface WorldPlanGraphCitationMapV1 {
  schema: "dmb_graph_citation_map_v1";
  context_receipt_sha256: string;
  entries: WorldPlanGraphCitationV1[];
}

export interface WorldPlanGraphCitationV2 extends Omit<WorldPlanGraphCitationV1, "source_opened"> {
  source_opened: boolean;
  source_read_ids: string[];
}

export interface WorldPlanGraphCitationMapV2 {
  schema: "dmb_graph_citation_map_v2";
  context_receipt_sha256: string;
  entries: WorldPlanGraphCitationV2[];
}

export interface WorldPlanGraphCompletionV1 {
  schema: "dmb_plan_world_graph_completion_v1";
  context_receipt_sha256: string;
  answer_basis: "committed_plan" | "committed_plan_plus_world_graph" | "committed_plan_plus_session_evidence" | "committed_plan_plus_world_graph_plus_session_evidence";
  answer_context_status: WorldPlanGraphAnswerContextStatusV1;
  answer_segments: WorldPlanGraphAnswerSegmentV1[];
  citation_map: WorldPlanGraphCitationMapV1 | null;
}

export interface WorldPlanGraphCompletionV2 extends Omit<WorldPlanGraphCompletionV1, "schema" | "citation_map"> {
  schema: "dmb_plan_world_graph_completion_v2";
  citation_map: WorldPlanGraphCitationMapV2 | null;
}

/** Exact policy-only response envelope defined by SERVER's accepted wire contract. */
export interface LegacyWorldPlanAgentPlanContextV2 {
  schema: "dmb_agent_plan_world_graph_context_response_v2";
  receipt: WorldPlanGraphContextReceiptV1;
  completion: WorldPlanGraphCompletionV1 | WorldPlanGraphCompletionV2 | SurfaceSourceCompletionV1 | SurfaceEvidenceCompletion | null;
  execution: WorldPlanGraphExecutionProjectionV1 | null;
  delivery_replay: boolean;
  source_open_targets?: WorldPlanSourceOpenTargetV2[];
  evidence_anchor_statuses?: WorldPlanEvidenceAnchorStatusV1[];
  related_recap_context_statuses?: WorldPlanRelatedRecapContextStatusV2[];
}

/** Native body ownership and optional Graph capability remain distinct. */
export interface PlanSourceContextReceiptV1 {
  schema:'dmb_plan_source_context_receipt_v1';receipt_serializer_version:'canonical-json-utf8-v1';
  context_receipt_sha256:string;plan_context_policy:WorldPlanContextPolicyV1|WorldPlanContextPolicyV2;
  plan_basis:WorldPlanGraphContextReceiptV1['plan_basis'];playable_target:WorldPlanGraphContextReceiptV1['playable_target'];
  source_authority:{schema:'dmb_native_corpus_unavailable_v1';managed_world_id:string;
    failure_code:'native_source_identity_unavailable'|'native_source_head_unavailable'|'native_source_authority_unavailable'} | {
    schema_version:'dmb_native_corpus_authority_v1';managed_world_id:string;native_world_id:string;binding_version:number;
    provisioning_id:string|null;revision_id:string;domain_ref:{authority_id:string;revision:string;descriptor_sha256:string};
    profile_ref:{authority_id:string;revision:string;descriptor_sha256:string};acquisition_epoch:number;
    scope:'gm_world_cross_campaign_source_inspection';role:'gm'};
  graph_capability:WorldPlanGraphContextReceiptV1|null;
  assembled_input:{assembler_version:'plan_source_jev_initial_v1';provider_model_name:string;provider_model_version:string;
    tokenizer_name:string;tokenizer_version:string;provider_envelope_input_tokens:number;output_token_reserve:number;
    context_window_limit:number|null;included_history:WorldPlanGraphContextReceiptV1['assembled_input']['included_history'];assembled_input_sha256:string};
}
export interface NativePlanQueryAuthorityV1 {
  schema:'dmb_native_plan_query_authority_v1';managed_world_id:string;native_world_id:string;binding_version:number;
  revision_id:string;domain_ref:{authority_id:string;revision:string;descriptor_sha256:string};
  profile_ref:{authority_id:string;revision:string;descriptor_sha256:string};acquisition_epoch:number;
  role:'gm';scope_mode:'world'|'campaign';campaign_id:string|null;session_id:string|null;
}
export interface NativePlanQueryV1 {
  schema:'dmb_native_plan_query_v1';authority:NativePlanQueryAuthorityV1;question:string;search_result_sha256:string;
  discovered_entity_ids:string[];matches:{statement_id:string;discovered_entity_ids:string[];discovery_assertion_ids:string[];
    campaign_id:string;logical_source:{namespace:string;object_id:string};episode:string;label:string}[];
  status:'complete'|'partial';gap_codes:string[];universal_absence_claimed:false;
}
export interface NativePlanQueryV2 extends Omit<NativePlanQueryV1,'schema'> {
  schema:'dmb_native_plan_query_v2';assertion_matches:{assertion_id:string;subject_entity_id:string;discovered_entity_ids:string[];assertion_sha256:string;label:string}[];
}
export interface NativeAuthoredTargetV1 {
  node_id:string;selection_revision_id:string;matches:NativePlanQueryV1['matches'];
  assertion_matches:NativePlanQueryV2['assertion_matches'];status:'complete'|'partial'|'unavailable';gap_codes:string[];
}
export interface NativeGraphQueryV3 extends Omit<NativePlanQueryV2,'schema'> {
  schema:'dmb_native_graph_query_v3';authored_targets:NativeAuthoredTargetV1[];
}
export interface NativeGraphQueryV4 extends Omit<NativeGraphQueryV3,'schema'> {
  schema:'dmb_native_graph_query_v4';object_matches:{entity_id:string;label:string}[];
  discovery_hops?: {
    relationship_id: string;
    from_node_id: string;
    to_node_id: string;
    predicate?: string;
    predicate_direction?: 'incoming' | 'outgoing';
  }[];
}
export interface PlanNativeContextReceiptV1 extends Omit<PlanSourceContextReceiptV1,'schema'|'graph_capability'> {
  schema:'dmb_plan_native_context_receipt_v1';graph_capability:null;
  native_query:NativePlanQueryV2|NativePlanQueryV1|{schema:'dmb_native_plan_query_unavailable_v1';managed_world_id:string;
    reason:'native_graph_binding_unavailable'|'native_graph_head_unavailable'};
}
export interface AgentPlanNativeContextResponseV1 extends Omit<AgentPlanSourceContextResponseV1,'schema'|'receipt'|'completion'> {
  schema:'dmb_agent_plan_native_context_response_v1';receipt:PlanNativeContextReceiptV1;completion:SurfaceEvidenceCompletionV7|SurfaceEvidenceCompletionV6|null;
}
export interface AgentPlanSourceContextResponseV1 extends Omit<LegacyWorldPlanAgentPlanContextV2,'schema'|'receipt'|'completion'> {
  schema:'dmb_agent_plan_source_context_response_v1';receipt:PlanSourceContextReceiptV1;completion:SurfaceEvidenceCompletionV5|null;
}
/** Shared native wire records; Core and APP retain admission/acceptance authority. */
export type SurfaceNativeWorkContextV1 =
  | {surface_id:"world"; origin_surface_id:"build" | "plan"; world_id:string}
  | {surface_id:'build';source_basis:WorldBuildGraphReceiptV1['source_basis']}
  | {surface_id:'plan';plan_basis:WorldPlanGraphContextReceiptV1['plan_basis'];plan_context_policy:WorldPlanContextPolicyV2;playable_target:WorldPlanGraphContextReceiptV1['playable_target']}
  | {surface_id:'play';play_basis:WorldPlayRunContextReceiptV2;play_sources:WorldPlayGraphContextReceiptV1['play_sources'];play_source_frame_sha256:string};
/** Request admission is not a provider-envelope/token-count witness. */
export interface NativePlanRequestAdmissionV1 {
  assembler_version:'native_plan_request_admission_v1';
  manifest_sha256:string;submitted_intent_sha256:string;dialogue_sha256:string;
  tokenizer_name:string;tokenizer_version:string;
  context_window_limit:number|null;output_token_reserve:number;
}
export interface NativeBuildQueryPendingV1 {
  schema:'dmb_native_build_query_pending_v1';
  authority:NativePlanQueryV2['authority'];
  question:string;
}
export interface NativePlanSourcePendingV1 {
  schema:'dmb_native_plan_source_pending_v1';managed_world_id:string;
}
export interface NativePlayWorldPendingV1 {
  schema:'dmb_native_play_world_pending_v1';managed_world_id:string;question:string;
}
export interface NativePlanGraphQueryPendingV1 {
  schema:'dmb_native_plan_graph_query_pending_v1';
  authority?:NativePlanQueryV2['authority'];
  question:string;
}
interface NativeGraphCitationMembership {
  context_receipt_sha256:string;
  producing_provider_attempt_id:string;
  statements:[string,string][];
  assertions:[string,string][];
}
export interface DeferredBuildCitationMembership extends NativeGraphCitationMembership {
  settled_revision_id?:string;
}
export interface SettledWorldGraphProjection extends NativeGraphCitationMembership {
  managed_world_id:string;
  native_world_id:string;
  settled_revision_id:string;
}
export interface BuildSourceObservationV1 {
  schema:'dmb_build_source_observation_v1';managed_world_id:string;
  binding:{managed_world_id:string;native_world_id:string;binding_version:number;provisioning_id:string|null}|null;
  requested_revision_id:string|null;observed_head_revision_id:string|null;deferred_head?:true;
}
export interface BuildConversationObservationV1 {
  conversation_id:string;pointer_revision:number;
}
export interface NativeBuildRequestQueryV1 {
  schema:'dmb_native_build_request_query_v1';question:string;conversation_observation:BuildConversationObservationV1;
}
export interface SurfaceNativeContextReceiptV1 {
  schema:'dmb_surface_native_context_receipt_v1';receipt_serializer_version:'canonical-json-utf8-v1';
  context_receipt_sha256:string;provenance_sha256:string;work_context:SurfaceNativeWorkContextV1;
  source_authority:PlanSourceContextReceiptV1['source_authority']|BuildSourceObservationV1|NativePlanSourcePendingV1|NativePlayWorldPendingV1;
  native_query:NativeBuildRequestQueryV1|NativeBuildQueryPendingV1|NativePlanGraphQueryPendingV1|NativePlayWorldPendingV1|NativeGraphQueryV4|NativeGraphQueryV3|NativePlanQueryV2|Extract<PlanNativeContextReceiptV1['native_query'],{schema:'dmb_native_plan_query_unavailable_v1'}>;
  assembled_input:(Omit<PlanSourceContextReceiptV1['assembled_input'],'assembler_version'> & {assembler_version:'surface_native_initial_v1'|'native_build_semantic_initial_v2'|'native_build_pending_initial_v3'})
    | {assembler_version:'reviewed_author_admission_v1';submitted_intent_sha256:string;assembled_input_sha256:string}
    | NativePlanRequestAdmissionV1;
}
export interface BuildPendingContextReceiptV1 {
  schema:'dmb_build_pending_context_receipt_v1';receipt_serializer_version:'canonical-json-utf8-v1';
  context_receipt_sha256:string;provenance_sha256:string;
  work_context:Extract<SurfaceNativeWorkContextV1,{surface_id:'build'}>;
  source_observation:BuildSourceObservationV1;
  conversation_observation:BuildConversationObservationV1;
  assembled_input:Omit<PlanSourceContextReceiptV1['assembled_input'],'assembler_version'> & {
    assembler_version:'native_build_pending_initial_v3'};
}
export interface AgentBuildPendingContextResponseV1 {
  schema:'dmb_agent_build_pending_context_response_v1';receipt:BuildPendingContextReceiptV1;
  completion:SurfaceNativeCompletionV1|WorldBuildAuthoringCompletionV1|WorldBuildImagePreparationCompletionV1|WorldBuildImageMoveCompletionV1|WorldBuildGeneratedImageCompletionV1|null;execution:WorldPlanGraphExecutionProjectionV1|null;delivery_replay:boolean;
  deferred_build_citations?:DeferredBuildCitationMembership;
}
export interface ConversationLorePageDraft {
  kind: 'lore_page';
  destination: {instruction: string; title: string};
  open_questions?: string[];
}
export interface SurfaceNativeCompletionV1 {
  contextual_choice_requests?: string[];
  schema:'dmb_surface_native_completion_v1';surface_id:'build'|'plan'|'play';context_receipt_sha256:string;
  producing_provider_attempt_id:string;answer_basis:'mixed_evidence';
  answer_context_status:SurfaceEvidenceCompletionV1['answer_context_status']|'discussion';
  answer_segments:(Exclude<SurfaceEvidenceCompletionV7['answer_segments'][number],{kind:'graph_claim'|'authored_quote'}>
    | Extract<WorldBuildRelatedPageCompletionV1['answer_segments'][number],{kind:'draft_reference_claim'|'related_page_claim'|'saved_source_claim'}>
    | {kind:'discussion';text:string}
    | {kind:'revision_offer';text:string;author_quote:string;basis_quote:string}
    | {kind:'statblock_pdf_claim';text:string;scope:import('./nativeGraphInspection').InspectionPin;assertion_id:string;evidence_ref_id:string})[];
  collaboration:ConversationCollaborationV3|ConversationConnectedPageProposal|ConversationRelationshipProposal|ConversationLorePageDraft|null;
  saved_source_citations:{segment_index:number;text_sha256:string;section_event_ids:string[]}[];
  native_body_citations:NativeBodyExcerptCitationV1[];native_clause_citations:NativeStatementClauseCitationV1[];
  native_assertion_citations:NativeAssertionCitation[];
}
export interface NativePlanGraphClarificationCompletionV1 {
  schema:'dmb_plan_graph_need_clarification_v1';surface_id:'plan';context_receipt_sha256:string;
  observation_event_id:string;answer_context_status:'discussion';
  answer_segments:[{kind:'clarification';text:'What context would you like me to use for this request?'}];
}
export interface AgentSurfaceNativeContextResponseV1 {
  schema:'dmb_agent_surface_native_context_response_v1';receipt:SurfaceNativeContextReceiptV1;
  completion:SurfaceNativeCompletionV1|NativePlanGraphClarificationCompletionV1|WorldBuildAuthoringCompletionV1|WorldBuildImagePreparationCompletionV1|WorldBuildGraphReferenceCompletionV1|WorldBuildImageMoveCompletionV1|WorldBuildGeneratedImageCompletionV1|null;execution:WorldPlanGraphExecutionProjectionV1|null;delivery_replay:boolean;
  deferred_build_citations?:DeferredBuildCitationMembership;
  settled_world_graph?:SettledWorldGraphProjection;
}
export type PlanSurfaceNativeContextResponseV1 = AgentSurfaceNativeContextResponseV1 & {
  completion:SurfaceNativeCompletionV1|NativePlanGraphClarificationCompletionV1|null;
  receipt:SurfaceNativeContextReceiptV1 & {work_context:Extract<SurfaceNativeWorkContextV1,{surface_id:'plan'}>};
};
export type BuildSurfaceNativeContextResponseV1 = AgentSurfaceNativeContextResponseV1 & {
  receipt:SurfaceNativeContextReceiptV1 & {work_context:Extract<SurfaceNativeWorkContextV1,{surface_id:'build'}>};
};
export type WorldBuildKnowledgeContext = WorldBuildKnowledgeContextV1 | BuildSurfaceNativeContextResponseV1 | AgentBuildPendingContextResponseV1;
export type WorldPlanAgentPlanContextV2 = LegacyWorldPlanAgentPlanContextV2 | AgentPlanSourceContextResponseV1 | AgentPlanNativeContextResponseV1 | PlanSurfaceNativeContextResponseV1;

export interface WorldBuildGraphReceiptV1 extends Omit<WorldPlanGraphContextReceiptV1, "schema" | "plan_context_policy" | "plan_basis" | "playable_target"> {
  schema: "dmb_build_graph_context_receipt_v1";
  source_basis: { world_id: string; document_id: string; registry_revision: number; content_sha256: string; visibility: "internal" | "player_safe" };
}
export type WorldBuildGraphAnswerStatus = "graph_grounded" | "graph_grounded_partial" | "source_only_insufficient_evidence" | "source_only_graph_unused";
export interface WorldBuildGraphCompletionV1 extends Omit<WorldPlanGraphCompletionV2, "schema" | "answer_basis" | "answer_context_status" | "answer_segments"> {
  schema: "dmb_build_graph_completion_v1";
  answer_basis: "saved_source" | "saved_source_plus_world_graph";
  answer_context_status: WorldBuildGraphAnswerStatus;
  answer_segments: (Extract<WorldPlanGraphAnswerSegmentV1, {kind: "graph_claim" | "connective"}> | {kind: "saved_source_claim"; text: string; content_sha256: string})[];
}
export interface WorldBuildSourcePassageCitationV1 {
  segment_index: number;
  text_sha256: string;
  provider_attempt_id: string;
  envelope_sha256: string;
  read_event_id: string;
  receipt: {
    source_read_id: string; anchor_id: string; evidence_ref_id: string;
    source_artifact_id: string; source_revision_id: string;
    outcome: "enough"; content_sha256: string;
    line_start: number | null; line_end: number | null;
    returned_chars: number; truncated: false; evidence_sufficiency_status: "sufficient";
  };
}
export type WorldBuildSourceAnswerStatus = "source_grounded" | "source_grounded_partial" | "source_insufficient_evidence";
export interface WorldBuildGraphCompletionV2 {
  schema: "dmb_build_graph_completion_v2";
  context_receipt_sha256: string;
  answer_basis: "opened_source_passages" | "saved_source_and_opened_passages";
  answer_context_status: WorldBuildSourceAnswerStatus;
  answer_segments: ({kind: "source_passage_claim"; text: string} | {kind: "connective"; text: string}
    | {kind: "saved_source_claim"; text: string; content_sha256: string})[];
  citation_map: null;
  source_citations: WorldBuildSourcePassageCitationV1[];
}
export interface WorldBuildNamedGraphCompletionV3 extends Omit<WorldBuildGraphCompletionV2,'schema'|'source_citations'> {
  schema: "dmb_build_graph_completion_v3";
  source_citations: (WorldBuildSourcePassageCitationV1 & {source_name:string})[];
}
export interface WorldBuildDraftContextCompletionV1 extends Omit<WorldBuildNamedGraphCompletionV3,
  'schema' | 'answer_basis' | 'answer_context_status' | 'answer_segments'> {
  schema: 'dmb_build_draft_context_completion_v1';
  answer_basis: 'working_draft_context';
  answer_context_status: 'authored_grounded' | 'authored_grounded_partial' | 'source_grounded'
    | 'source_grounded_partial' | 'creative_proposal' | 'insufficient_evidence';
  answer_segments: (WorldBuildGraphCompletionV2['answer_segments'][number]
    | {kind:'draft_reference_claim'; text:string; draft_record_id:string})[];
}
export interface WorldBuildRelatedPageCompletionV1 extends Omit<WorldBuildDraftContextCompletionV1,'schema'|'answer_segments'> {
  schema:'dmb_build_related_page_completion_v1';
  answer_segments:(WorldBuildDraftContextCompletionV1['answer_segments'][number]
    | {kind:'related_page_claim'; text:string; read_id:string; page:{world_id:string;document_id:string;registry_revision:number;title:string;visibility:'internal'|'player_safe';content_sha256:string};
        passages?: {start_byte:number;end_byte:number;content_sha256:string}[]})[];
}
export type ConversationQuestions = {kind:'questions';questions:{text:string;options?:string[]|null}[]};
export type ConversationCollaborationV1 = {kind:"plan";steps:{text:string;kind:"discuss"|"prepare_insertion"}[]} | ConversationQuestions;
export type ConversationCollaborationV2 = {kind:'plan';objective:string;steps:{text:string;kind:'discuss'|'prepare_insertion'}[]} | ConversationQuestions;
export type ConversationCollaborationV3 = {kind:'plan';objective:string;steps:{text:string;kind:'discuss'|'prepare_insertion';selected:boolean}[]} | ConversationQuestions;
export type ConversationCollaboration = ConversationCollaborationV1 | ConversationCollaborationV2 | ConversationCollaborationV3;
export interface WorldBuildCollaborationCompletionV1 extends Omit<WorldBuildRelatedPageCompletionV1,"schema"> {
  schema:"dmb_build_collaboration_completion_v1";
  collaboration:ConversationCollaborationV1|null;
}
export interface ConversationConnectedPageProposal {kind:'connected_page';title:string;read_id:string;quote:string;person_label:string|null;relationships:('owns'|'operates')[];instructions:string}
export interface WorldBuildConnectedPageReviewCompletionV1 extends Omit<WorldBuildCollaborationCompletionV1,'schema'|'collaboration'> {
  schema:'dmb_build_connected_page_review_completion_v1';
  collaboration:ConversationCollaborationV1|ConversationConnectedPageProposal|null;
}
export interface ConversationRelationshipProposal {kind:'relationship';read_id:string;quote:string;source:{label:string;kind:string};target:{label:string;kind:string};predicate:string;label:string;context:string}
export interface WorldBuildRelationshipReviewCompletionV1 extends Omit<WorldBuildConnectedPageReviewCompletionV1,'schema'|'collaboration'> {
 schema:'dmb_build_relationship_review_completion_v1';
 collaboration:ConversationCollaborationV1|ConversationConnectedPageProposal|ConversationRelationshipProposal|null;
}
export interface WorldBuildIntentionalResponseCompletionV1 extends Omit<WorldBuildRelationshipReviewCompletionV1,'schema'|'answer_basis'|'answer_context_status'> {
 schema:'dmb_build_intentional_response_completion_v1';
 answer_basis:'working_draft_context'|'saved_source'|'saved_source_and_opened_passages'|'opened_source_passages'|'conversation';
 answer_context_status:WorldBuildRelationshipReviewCompletionV1['answer_context_status']|'discussion';
}
export interface WorldBuildIntentionalResponseCompletionV2 extends Omit<WorldBuildIntentionalResponseCompletionV1,'schema'|'collaboration'> {
 schema:'dmb_build_intentional_response_completion_v2';
 collaboration:ConversationCollaborationV2|ConversationConnectedPageProposal|ConversationRelationshipProposal|null;
}
export interface WorldBuildRelationshipReviewCompletionV2 extends Omit<WorldBuildRelationshipReviewCompletionV1,'schema'|'collaboration'> {
 schema:'dmb_build_relationship_review_completion_v2';
 collaboration:ConversationCollaborationV2|ConversationConnectedPageProposal|ConversationRelationshipProposal|null;
}
export interface WorldBuildIntentionalResponseCompletionV3 extends Omit<WorldBuildIntentionalResponseCompletionV2,'schema'|'collaboration'> {
 schema:'dmb_build_intentional_response_completion_v3';
 collaboration:ConversationCollaborationV3|ConversationConnectedPageProposal|ConversationRelationshipProposal|null;
}
export interface WorldBuildRelationshipReviewCompletionV3 extends Omit<WorldBuildRelationshipReviewCompletionV2,'schema'|'collaboration'> {
 schema:'dmb_build_relationship_review_completion_v3';
 collaboration:ConversationCollaborationV3|ConversationConnectedPageProposal|ConversationRelationshipProposal|null;
}
export type WorldBuildSourceCompletion = WorldBuildIntentionalResponseCompletionV3 | WorldBuildRelationshipReviewCompletionV3 | WorldBuildIntentionalResponseCompletionV2 | WorldBuildRelationshipReviewCompletionV2 | WorldBuildIntentionalResponseCompletionV1 | WorldBuildRelationshipReviewCompletionV1 | WorldBuildConnectedPageReviewCompletionV1 | WorldBuildCollaborationCompletionV1 | WorldBuildRelatedPageCompletionV1 | WorldBuildGraphCompletionV2 | WorldBuildNamedGraphCompletionV3 | WorldBuildDraftContextCompletionV1;

export interface SurfaceSourceCompletionV1 {
  schema: "dmb_surface_source_completion_v1";
  surface_id: "plan" | "play";
  context_receipt_sha256: string;
  answer_basis: "opened_source_passages";
  answer_context_status: "source_grounded" | "source_grounded_partial";
  answer_segments: ({kind:"source_passage_claim";text:string} | {kind:"connective";text:string}
    | {kind:"proposal";text:string;label:"invented_idea"|"image_prompt"})[];
  citation_map: null;
  source_citations: (WorldBuildSourcePassageCitationV1 & {source_name:string})[];
}
export interface SurfaceEvidenceCompletionV1 {
  schema: "dmb_surface_evidence_completion_v1";
  surface_id: "plan" | "play";
  context_receipt_sha256: string;
  answer_basis: "mixed_evidence";
  answer_context_status: "graph_grounded" | "graph_grounded_partial" | "source_grounded" | "source_grounded_partial"
    | "authored_grounded" | "authored_grounded_partial" | "insufficient_evidence" | "creative_proposal";
  answer_segments: (Extract<WorldPlanGraphAnswerSegmentV1, {kind:"graph_claim"|"proposal"}> | {kind:"source_passage_claim";text:string}
    | {kind:"authored_quote";text:string;source_handle:string;source_kind:"plan"|"session"|"play";source_name:string;
        object_id:string;revision:string;body_sha256:string;owner_sha256:string}
    | {kind:"limitation";code:"missing_requested_details"|"partial_retrieval"|"unresolved_conflict";text:string;question_phrase:string|null})[];
  citation_map: WorldPlanGraphCitationMapV2 | null;
  source_citations: (WorldBuildSourcePassageCitationV1 & {source_name:string})[];
}
export interface SurfaceEvidenceCompletionV2 extends Omit<SurfaceEvidenceCompletionV1,"schema"|"answer_segments"> {
  schema:"dmb_surface_evidence_completion_v2";
  answer_segments:(Exclude<SurfaceEvidenceCompletionV1['answer_segments'][number],{kind:"authored_quote"}>
    | (Omit<Extract<SurfaceEvidenceCompletionV1['answer_segments'][number],{kind:"authored_quote"}>,"kind">
      & {kind:"authored_excerpt";block_handle:string;partition_version:"markdown_source_blocks_v1";
         byte_start:number;byte_end:number;block_sha256:string;entry_identity:string|null}))[];
}
export interface NativeSourceSectionCitationV1 {
  segment_index:number;text_sha256:string;provider_attempt_id:string;envelope_sha256:string;
  read_event_id:string;catalog_event_id:string;source_artifact_id:string;native_source_revision_id:string;
  app_source_revision_id:string;content_sha256:string;excerpt_sha256:string;section_id:string;
  selector_policy:"markdown_sections_v1";source_name:string;section_title:string;line_start:number;line_end:number;
}
export interface SurfaceEvidenceCompletionV3 extends Omit<SurfaceEvidenceCompletionV2,"schema"> {
  schema:"dmb_surface_evidence_completion_v3";
  native_source_citations:NativeSourceSectionCitationV1[];
}
export type SessionSummarySupport = Extract<SurfaceEvidenceCompletionV2['answer_segments'][number],{kind:"authored_excerpt"}> & {
  source_kind:"session";source_ordinal:number;entry_kind:"scene_note"|"closing_reflections";
  element_id:string|null;checkpoint_content_sha256:string;
};
export interface SessionSummarySegment {kind:"session_summary";text:string;supports:SessionSummarySupport[]}
export interface SurfaceEvidenceCompletionV4 extends Omit<SurfaceEvidenceCompletionV3,"schema"|"surface_id"|"answer_segments"> {
  schema:"dmb_surface_evidence_completion_v4";surface_id:"plan"|"play";
  answer_segments:(SurfaceEvidenceCompletionV3['answer_segments'][number]|SessionSummarySegment)[];
}
export interface AgentNativeSourceSectionReadResponseV1 {
  schema:"dmb_agent_native_source_section_read_v1";world_id:string;turn_id:string;citation_index:number;
  citation:NativeSourceSectionCitationV1;content:string;
}
export interface NativeBodyExcerptCitationV1 extends Omit<NativeSourceSectionCitationV1,'catalog_event_id'|'app_source_revision_id'|'selector_policy'> {
  catalog_sha256:string;selector_policy:'markdown_sections_v1'|'markdown_sections_v4'|'markdown_sections_v5'|'native_full_document_v1'|'native_published_recap_passage_v1';
  prior_reference?: {turn_id: string; completion_sha256: string; citation_index: number};
}
export interface SurfaceEvidenceCompletionV5 extends Omit<SurfaceEvidenceCompletionV4,'schema'|'surface_id'> {
  schema:'dmb_surface_evidence_completion_v5';surface_id:'plan'|'play';native_body_citations:NativeBodyExcerptCitationV1[];
}
export interface SurfaceEvidenceCompletionV6 extends Omit<SurfaceEvidenceCompletionV5,'schema'|'surface_id'> {
  surface_id:'plan';
  schema:'dmb_surface_evidence_completion_v6';native_clause_citations:NativeStatementClauseCitationV1[];
}
export interface NativeAssertionCitationV1 {
  segment_index:number;assertion_id:string;read_event_id:string;provider_attempt_id:string;envelope_sha256:string;context_receipt_sha256:string;
  managed_world_id:string;native_world_id:string;read_revision_id:string;assertion_sha256:string;evidence_ref_id:string;
  source_artifact_id:string;source_revision_id:string;body_sha256:string;start_byte:number;end_byte:number;span_sha256:string;
}
export type NativeAssertionPdfCitationV1 = Omit<NativeAssertionCitationV1,'body_sha256'|'start_byte'|'end_byte'|'span_sha256'> & {
  region:import('./retainedPdfRegions').PdfLocator;
};
export type NativeAssertionCitation = NativeAssertionCitationV1 | NativeAssertionPdfCitationV1;
export interface NativeAssertionClaimV1 {
  kind:'native_assertion_claim';text:string;assertion_ids:string[];qualifications:Record<string,unknown>[];
}
export interface SurfaceEvidenceCompletionV7 extends Omit<SurfaceEvidenceCompletionV6,'schema'|'answer_segments'> {
  schema:'dmb_surface_evidence_completion_v7';answer_segments:(SurfaceEvidenceCompletionV6['answer_segments'][number]|NativeAssertionClaimV1)[];
  native_assertion_citations:NativeAssertionCitation[];
}
export type NativeAssertionSourceReadV1 = {
  schema:'dmb_native_assertion_source_read_v1';world_id:string;turn_id:string;citation_index:number;citation:NativeAssertionCitationV1;content:string;
} | {
  schema:'dmb_native_assertion_pdf_source_read_v1';world_id:string;turn_id:string;citation_index:number;
  citation:NativeAssertionPdfCitationV1;png_base64:string;
};
export interface AgentNativeBodyExcerptReadResponseV2 {
  schema:'dmb_agent_native_body_excerpt_read_v2';world_id:string;turn_id:string;citation_index:number;
  citation:NativeBodyExcerptCitationV1;content:string;display_label:string|null;
}
export type SurfaceEvidenceCompletion = SurfaceEvidenceCompletionV1 | SurfaceEvidenceCompletionV2 | SurfaceEvidenceCompletionV3 | SurfaceEvidenceCompletionV4 | SurfaceEvidenceCompletionV5 | SurfaceEvidenceCompletionV6 | SurfaceEvidenceCompletionV7;
export interface AgentSourcePassageReadResponseV1 {
  schema: "dmb_agent_source_passage_read_v1";
  target: {schema: "dmb_agent_source_passage_open_target_v1"; kind: "source_passage";
    world_id: string; turn_id: string; citation_index: number};
  citation: WorldBuildSourcePassageCitationV1 | (WorldBuildSourcePassageCitationV1 & {source_name:string});
  content: string;
}

export interface WorldBuildGraphReferenceCompletionV1 {
  schema: "dmb_build_graph_reference_completion_v1";
  context_receipt_sha256: string;
  disposition: "ready" | "discussion" | "new_object" | "different_page" | "ambiguous_identity" | "wrong_kind"
    | "missing_identity" | "ambiguous_boundary" | "missing_boundary" | "unresolved";
  action_id: string | null;
  placement_sha256: string | null;
  answer_segments?: never;
  answer_context_status?: never;
}

export interface WorldBuildImageMoveCompletionV1 {
  schema: "dmb_build_image_move_completion_v1";
  context_receipt_sha256: string;
  disposition: "ready" | "discussion" | "ambiguous" | "missing" | "different_row" | "unsupported"
    | "unresolved" | "occupied" | "unavailable" | "changes_reading_order";
  action_id: string | null;
  placement_sha256: string | null;
  answer_segments?: never;
  answer_context_status?: never;
}

export interface WorldBuildGeneratedImageCompletionV1 {
  schema: "dmb_build_generated_image_completion_v1";
  context_receipt_sha256: string;
  disposition: "ready" | "missing_asset" | "ambiguous_asset" | "missing_target";
  placement: import("../buildSurface/buildComposeBridge").BuildGeneratedImagePlacement | null;
  answer_segments?: never;
  answer_context_status?: never;
}

export interface WorldBuildAuthoringCompletionV1 {
  schema: "dmb_build_authoring_completion_v1";
  context_receipt_sha256: string;
  answer_basis: "prepared_page_proposal";
  answer_context_status: "proposal_ready";
  answer_segments: {kind: "connective"; text: string}[];
  citation_map: null;
  action_id: string;
  reservation_sha256: string;
  proposal_result_sha256: string;
  provider_attempt_id: string;
  envelope_sha256: string;
}

export interface WorldBuildImagePreparationCompletionV1 {
  schema: "dmb_build_image_preparation_completion_v1";
  context_receipt_sha256: string;
  answer_basis: "prepared_image_direction";
  answer_context_status: "image_preparation_ready";
  answer_segments: {kind: "connective"; text: string}[];
  citation_map: null;
  action_id: string;
  reservation_sha256: string;
  preparation_result_sha256: string;
  provider_attempt_id: string;
  envelope_sha256: string;
}

export interface SavedBuildSectionTargetV1 {
  schema: "dmb_saved_build_section_target_v1";
  kind: "saved_build_section";
  world_id: string; turn_id: string; segment_index: number;
  section_event_id: string; section_read_id: string;
  source_basis: WorldBuildGraphReceiptV1["source_basis"];
  source_class: "saved_authored_source_not_played_truth";
  line_start: number; line_end: number; excerpt_sha256: string; text_sha256: string;
}
export interface SavedBuildSectionReadV1 {
  schema: "dmb_saved_build_section_read_v1";
  target: SavedBuildSectionTargetV1;
  content: string;
}

export interface WorldBuildKnowledgeContextV1 extends Omit<LegacyWorldPlanAgentPlanContextV2, "schema" | "receipt" | "completion"> {
  schema: "dmb_build_graph_context_response_v1";
  saved_source_name: string | null;
  saved_source_sections?: SavedBuildSectionTargetV1[];
  receipt: WorldBuildGraphReceiptV1;
  completion: WorldBuildGraphCompletionV1 | WorldBuildSourceCompletion | WorldBuildAuthoringCompletionV1 | WorldBuildImagePreparationCompletionV1 | null;
}

export interface WorldPlanEvidenceAnchorStatusV1 {
  schema: "dmb_agent_evidence_anchor_status_v1";
  claim_id: string;
  status: "available" | "no_anchor" | "partial" | "overflow";
  target_count: number;
}

export interface WorldPlanRelatedRecapContextStatusV2 {
  schema: "dmb_agent_related_recap_context_status_v2";
  claim_id: string;
  status: "available" | "multiple_choices" | "no_context" | "metadata_unavailable" | "partial" | "overflow";
  choice_count: number;
}

export interface WorldPlanSourceOpenAuthorityV1 {
  claim_id: string;
  source_artifact_id: string;
  source_name: string | null;
  source_revision_id: string;
  managed_world_id: string;
  native_world_id: string;
  binding_version: number;
  scope_mode: "world";
  campaign_id: null;
  focus: { kind: "none"; session_id: null; campaign_id: null };
  admissibility: "gm";
  graph_revision: string;
}

export type WorldPlanSourceOpenTargetV2 = WorldPlanSourceOpenAuthorityV1 & (
  | {
    schema: "dmb_agent_evidence_anchor_open_target_v1";
    kind: "evidence_anchor";
    anchor_id: string;
    evidence_ref_id: string;
    source_read_id: string | null;
    read_outcome: "enough" | "partial" | "truncated" | null;
  }
  | {
    schema: "dmb_agent_related_recap_context_open_target_v2";
    kind: "related_recap_context";
    context_anchor_id: string;
    provenance_evidence_ref_id: string;
    source_campaign_id: string | null;
    source_uri: string;
    content_sha256: string;
    expected_session_id: string;
    canonical_heading: string;
    legacy_session_heading: string;
    legacy_recap_marker: "**Recap**:";
    selector_schema: "dm_recap_context_section_selector_v2";
    selector_policy: "markdown-session-recap-v2";
  }
);

export interface WorldPlanAgentTurnResponseV2 extends Omit<WorldPlanAgentTurnResponseV1, "schema"> {
  schema: "dmb_agent_turn_response_v2";
  plan_context: WorldPlanAgentPlanContextV2;
}

export interface WorldRulesAgentTurnResponseV1 extends Omit<WorldPlanAgentTurnResponseV1, 'schema' | 'knowledge_context'> {
  schema: 'dmb_agent_rules_turn_response_v1';
  rules_context: import('./rulesLookupTypes').RulesAnswerContext;
}
export interface WorldPlayGraphTurnResponseV1 extends Omit<WorldPlanAgentTurnResponseV1, "schema" | "knowledge_context"> {
  schema: "dmb_agent_play_graph_turn_response_v1"; play_context: WorldPlayAgentContextV1;
}
export type WorldPlaySourceBasisV1 = Omit<WorldPlayGraphContextReceiptV1['play_basis'], 'schema' | 'scene_note'> & {
  schema: 'dmb_agent_play_source_basis_v1';
};
export interface WorldPlaySourceContextV1 {
  schema: 'dmb_agent_play_source_context_v1';
  basis: WorldPlaySourceBasisV1; basis_sha256: string; delivery_replay: boolean;
}
export interface WorldPlaySourceTurnResponseV1 extends Omit<WorldPlanAgentTurnResponseV1, 'schema' | 'knowledge_context'> {
  schema: 'dmb_agent_play_source_turn_response_v1'; play_source_context: WorldPlaySourceContextV1;
}
export interface WorldPlayRulesTurnResponseV1 extends Omit<WorldRulesAgentTurnResponseV1, 'schema'> {
  schema: 'dmb_agent_play_rules_turn_response_v1'; play_source_context: WorldPlaySourceContextV1;
}
export type WorldPlanAgentTurnResponse =
  | WorldPlanAgentTurnResponseV1
  | WorldPlanAgentTurnResponseV2
  | WorldRulesAgentTurnResponseV1
  | WorldPlaySourceTurnResponseV1
  | WorldPlayRulesTurnResponseV1
  | WorldPlayGraphTurnResponseV1;

export interface AgentConversationHistoryReferenceV1 {
  resolution: "resolved" | "absent" | "unresolved" | "unavailable";
  kind: string | null;
  object_id: string | null;
  revision: string | null;
  content_sha256: string | null;
  object_revision: number | null;
  work_revision_id: string | null;
  revision_n: number | null;
}

export interface AgentConversationTurnProvenanceV1 {
  direct_graph_write?: true;
  world_id: string;
  surface_resolution: "resolved" | "absent" | "unresolved" | "unavailable";
  surface_id: string | null;
  surface_instance_id: string | null;
  primary_work: AgentConversationHistoryReferenceV1;
  supporting_work: AgentConversationHistoryReferenceV1[];
  selected_object: AgentConversationHistoryReferenceV1;
}

export const conversationLifecycles = [
  "accepted", "running", "completed", "failed", "interrupted", "checking", "unconfirmed",
] as const;
export type AgentConversationTurnLifecycleV1 = typeof conversationLifecycles[number];
export function isConversationLifecycle(value: unknown): value is AgentConversationTurnLifecycleV1 {
  return conversationLifecycles.some(state => state === value);
}

export interface ConversationGraphWriteReceipt {
  node_id: string;
  assertion_id: string;
}

export interface SavedPassageLink {
  turn_id: string;
  document_id: string;
  title: string;
}

export interface WorldAgentConversationHistoryTurnV1 {
  saved_passage?: SavedPassageLink;
  graph_write_receipt?: ConversationGraphWriteReceipt;
  lore_save_review?: LoreSaveReviewReference;
  conversation_draft_available?: true;
  variant_draft_reviewed?: true;
  variant_approval_requested?: true;
  plan_requested_operation?: "discuss" | "write_current_page";
  authored_references?: AuthoredReferenceInput;
  native_statement_context?: NativeStatementAnswerContextV1;
  plan_proposal?: import("./planAuthoringReviewApi").PlanAuthoredProposal | null;
  retry_context?: import("./conversationRetryApi").TurnRetryContext | null;
  knowledge_context?: WorldBuildKnowledgeContext;
  turn_id: string;
  sequence: number;
  lifecycle_status: AgentConversationTurnLifecycleV1;
  user_text: string;
  assistant_text: string | null;
  provenance: AgentConversationTurnProvenanceV1;
}

export interface WorldAgentConversationHistoryResponseV1 {
  schema: "dmb_agent_conversation_history_v1";
  world_id: string;
  conversation_state: "active" | "absent";
  conversation_id: string | null;
  active_conversation_id: string | null;
  pointer_revision: number;
  turns: WorldAgentConversationHistoryTurnV1[];
  next_before_sequence: number | null;
}

export interface WorldAgentConversationHistoryTurnV2 extends WorldAgentConversationHistoryTurnV1 {
  /** Absent on legacy turns; present on a policy-bearing turn with a frozen receipt. */
  plan_context?: Omit<WorldPlanAgentPlanContextV2, "delivery_replay"> & {
    delivery_replay?: boolean;
  };
}

export interface WorldAgentConversationHistoryPlayTurnV2 extends WorldAgentConversationHistoryTurnV1 {
  play_context: WorldPlayAgentContextV1;
}
export interface WorldAgentConversationHistoryPlayTurnV3 extends WorldAgentConversationHistoryTurnV3 {
  play_context: WorldPlayAgentContextV1;
}

export interface WorldAgentConversationHistoryResponseV2 extends Omit<WorldAgentConversationHistoryResponseV1, "schema" | "turns"> {
  schema: "dmb_agent_conversation_history_v2";
  turns: (WorldAgentConversationHistoryTurnV2 | WorldAgentConversationHistoryPlayTurnV2)[];
}

/** Opt-in history projection carrying the persisted server idempotency key. */
export interface WorldAgentConversationHistoryTurnV3 extends WorldAgentConversationHistoryTurnV1 {
  idempotency_key: string;
}

export interface WorldAgentConversationHistoryPlanTurnV3 extends WorldAgentConversationHistoryTurnV3 {
  plan_context: Omit<WorldPlanAgentPlanContextV2, "delivery_replay"> & {
    delivery_replay?: boolean;
  };
}

export interface WorldAgentConversationHistoryResponseV3 extends Omit<WorldAgentConversationHistoryResponseV1, "schema" | "turns"> {
  schema: "dmb_agent_conversation_history_v3";
  turns: (WorldAgentConversationHistoryPlanTurnV3 | WorldAgentConversationHistoryPlayTurnV3 | WorldAgentConversationHistoryTurnV3)[];
}

export interface WorldAgentConversationHistoryMixedTurnV1 extends WorldAgentConversationHistoryTurnV3 {
  schema: 'dmb_agent_conversation_history_mixed_turn_v1';
  lifecycle_status: 'completed'; assistant_text: string;
  rules_context: import('./rulesLookupTypes').RulesAnswerContext;
}
export interface WorldAgentConversationHistoryPlaySourceTurnV1 extends WorldAgentConversationHistoryTurnV3 {
  schema: 'dmb_agent_conversation_history_play_source_turn_v1'; play_source_context: WorldPlaySourceContextV1;
}
export interface WorldAgentConversationHistoryPlayRulesTurnV1 extends Omit<WorldAgentConversationHistoryMixedTurnV1, 'schema'> {
  schema: 'dmb_agent_conversation_history_play_rules_turn_v1'; play_source_context: WorldPlaySourceContextV1;
}
export interface WorldAgentConversationHistoryResponseV4 extends Omit<WorldAgentConversationHistoryResponseV1, 'schema' | 'turns'> {
  schema: 'dmb_agent_conversation_history_v4';
  turns: (WorldAgentConversationHistoryPlaySourceTurnV1 | WorldAgentConversationHistoryPlayRulesTurnV1 | WorldAgentConversationHistoryMixedTurnV1 | WorldAgentConversationHistoryPlayTurnV2 | WorldAgentConversationHistoryPlayTurnV3 | WorldAgentConversationHistoryPlanTurnV3 | WorldAgentConversationHistoryTurnV3 | WorldAgentConversationHistoryTurnV2 | WorldAgentConversationHistoryTurnV1)[];
}

export type WorldAgentConversationHistoryTurn =
  | WorldAgentConversationHistoryTurnV1
  | WorldAgentConversationHistoryTurnV2
  | WorldAgentConversationHistoryTurnV3
  | WorldAgentConversationHistoryPlanTurnV3
  | WorldAgentConversationHistoryMixedTurnV1
  | WorldAgentConversationHistoryPlaySourceTurnV1
  | WorldAgentConversationHistoryPlayRulesTurnV1
  | WorldAgentConversationHistoryPlayTurnV2
  | WorldAgentConversationHistoryPlayTurnV3;

export type WorldAgentConversationHistoryResponse =
  | WorldAgentConversationHistoryResponseV1
  | WorldAgentConversationHistoryResponseV2
  | WorldAgentConversationHistoryResponseV3
  | WorldAgentConversationHistoryResponseV4;

export interface WorldAgentNewConversationRequestV1 {
  schema: "dmb_agent_new_conversation_v1";
  command_id: string;
  expected_pointer_revision: number;
  expected_active_conversation_id: string | null;
}

export interface WorldAgentNewConversationResponseV1 {
  schema: "dmb_agent_new_conversation_response_v1";
  world_id: string;
  conversation_id: string;
  active_conversation_id: string | null;
  pointer_revision: number;
}

export interface PlanDocumentEditProposalRequest {
  document_id: string;
  world_id: string;
  session: number;
  base_revision: number;
  base_content_sha256: string;
  draft_markdown: string;
  draft_sha256: string;
  target_kind: "replace_selection" | "insert_at_caret";
  selected_text: string;
  instruction: string;
  conversation_history: { role: "user" | "assistant"; content: string }[];
}

export interface PlanDocumentEditProposalResponse {
  schema_version: "dmb_plan_document_edit_proposal_v1";
  document_id: string;
  world_id: string;
  session: number;
  base_revision: number;
  base_content_sha256: string;
  draft_sha256: string;
  target_kind: "replace_selection" | "insert_at_caret";
  selected_text_sha256: string;
  replacement_markdown: string;
  summary: string;
  assumptions: string[];
  model: string;
  model_observed: boolean;
  model_latency_ms: number;
  wall_latency_ms: number;
  usage: Record<string, number> | null;
}

export interface WorldPlanDocumentEditProposalRequest {
  idempotency_key: string;
  continuation_of_action_id?: string | null;
  expected_active_conversation_id?: string | null;
  expected_pointer_revision?: number | null;
  document_id: string;
  world_id: string;
  base_revision: number;
  base_content_sha256: string;
  draft_markdown: string;
  draft_sha256: string;
  target_kind: "replace_selection" | "insert_at_caret" | "replace_playable_body";
  selected_text: string;
  selection_anchor?: WorldPlanSelectionAnchorV1;
  playable_target?: { kind: "scene" | "beat" | "choice" | "option"; id: string };
  body_serialization_version?: "plan-playable-body-markdown-v1";
  target_body_markdown?: string;
  target_body_sha256?: string;
  instruction: string;
  conversation_history: { role: "user" | "assistant"; content: string }[];
}

export interface WorldPlanSelectionAnchorV1 {
  schema_version: "dmb_plan_selection_anchor_v1";
  editor_format: "world-plan-tiptap-json-v1";
  editor_json_sha256: string;
  anchor: number;
  head: number;
  from: number;
  to: number;
  section: { id: string; apply_from: number; apply_to: number } | null;
}

export interface WorldPlanDocumentEditProposalResponse {
  schema_version: "dmb_world_plan_document_edit_proposal_v1" | "dmb_world_plan_document_edit_proposal_v2";
  action_id: string;
  idempotency_key: string;
  document_id: string;
  world_id: string;
  base_revision: number;
  base_content_sha256: string;
  draft_sha256: string;
  target_kind: "replace_selection" | "insert_at_caret" | "replace_playable_body";
  selected_text_sha256: string | null;
  playable_target?: { kind: "scene" | "beat" | "choice" | "option"; id: string };
  marker_grammar_version?: "v1" | "v2";
  body_scope?: "heading_body" | "beat_direct_body" | "option_item_content";
  range_semantics_version?: "plan-playable-ranges-v1";
  body_serialization_version?: "plan-playable-body-markdown-v1";
  target_body_sha256?: string;
  replacement_markdown: string;
  summary: string;
  assumptions: string[];
  model: string;
  model_observed: boolean;
  model_latency_ms: number;
  wall_latency_ms: number;
  usage: Record<string, number> | null;
  consultation?: WorldPlanEditConsultationProjection;
}

export interface WorldPlanEditConsultationProjection {
  origin_conversation_id: string;
  origin_pointer_revision: number;
  result: {
    kind: "clarification" | "proposal" | "context_unavailable";
    result_id: string;
    message: string;
    [key: string]: unknown;
  };
  source_open_targets: WorldPlanSourceOpenTargetV2[];
  graph_revision: string | null;
}

export interface WorldPlanEditClarificationResponse {
  schema_version: "dmb_world_plan_edit_clarification_v1";
  action_id: string;
  idempotency_key: string;
  document_id: string;
  world_id: string;
  base_revision: number;
  base_content_sha256: string;
  draft_sha256: string;
  selected_text_sha256: string;
  kind: "clarification" | "context_unavailable";
  message: string;
  consultation: WorldPlanEditConsultationProjection;
}

export interface WorldPlanActionBasis {
  world_id: string;
  document_id: string;
  object_revision: number;
  work_revision_id: string;
  revision_n: number;
  content_sha256: string;
}

export interface WorldPlanPlayableTargetReceiptV1 {
  schema_version: "dmb_plan_playable_target_receipt_v1";
  kind: "scene" | "beat" | "choice" | "option";
  id: string;
  marker_grammar_version: "v1" | "v2";
  body_scope: "heading_body" | "beat_direct_body" | "option_item_content";
  range_semantics_version: "plan-playable-ranges-v1";
  body_serialization_version: "plan-playable-body-markdown-v1";
  target_body_sha256: string;
}

export interface WorldPlanActionProjection {
  action_id: string;
  action_type: "compose" | "revise";
  status: "pending" | "completed" | "failed" | "indeterminate";
  basis: WorldPlanActionBasis;
  instruction: string;
  selection_anchor?: WorldPlanSelectionAnchorV1 | null;
  assistant_summary: string | null;
  consultation?: {
    receipt: {
      origin_conversation_id?: string;
      origin_pointer_revision?: number;
      surface_instance_id?: string;
      draft_sha256: string;
      selected_text_sha256: string;
      continuation?: { continuation_of_action_id: string } | null;
    };
    result: {
      kind: "clarification" | "proposal" | "context_unavailable";
      result_id: string;
      message: string;
    } | null;
  } | null;
  source_open_targets?: WorldPlanSourceOpenTargetV2[];
  action_sequence: number;
  accepted_at: string;
  completed_at: string | null;
  playable_target_receipt: WorldPlanPlayableTargetReceiptV1 | null;
}

export interface WorldPlanActionProjectionPage {
  schema_version: "dmb_world_plan_action_projection_v1";
  basis: WorldPlanActionBasis;
  actions: WorldPlanActionProjection[];
}

export interface WorldPlanActionConversationProjectionPage {
  schema_version: "dmb_world_plan_action_conversation_projection_v1";
  world_id: string;
  conversation_id: string;
  actions: WorldPlanActionProjection[];
  next_before_action_sequence: number | null;
}

export interface AgentInteractionThread {
  threadId: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  campaignId: string;
  session?: number | null;
  documentId?: string | null;
  surfaceId: "plan" | "play" | "build" | string;
  activeBackend: LiveQueryBackend;
  hermesSession?: HermesSessionHandle | null;
  /** Identifies isolated local Plan proposal history; never server conversation context. */
  worldPlanProposalHistory?: "world_plan_proposals_v1";
  turns: AgentInteractionTurn[];
  uiState?: {
    traceVisible: boolean;
    scrollAnchorTurnId?: string | null;
    newThreadSuggestionDismissed?: boolean;
  };
}

export interface AgentInteractionThreadSummary {
  threadId: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  turnCount: number;
  activeBackend: LiveQueryBackend;
  hermesSessionId?: string | null;
}

export interface AgentInteractionThreadIndex {
  schema: "agent_interaction_thread_index_v2";
  campaignId: string;
  surfaceId: string;
  documentId?: string | null;
  activeThreadId: string | null;
  threads: AgentInteractionThreadSummary[];
}

export interface AgentWorldGraphQueryContextRequest {
  schema: "dmb_agent_world_graph_query_context_request_v1";
  world_id: string;
  campaign_id: string;
  focus: {
    kind: "none" | "session";
    session_id: string | null;
    campaign_id?: string | null;
  };
  admissibility: "gm";
  revision_pin: string | null;
  scope_mode?: "campaign" | "world";
  /** Selected-object Agent path only. Omit for generic/open-ended search. */
  selected_node_id?: string | null;
}

export type AgentWorldGraphQueryContextStatus = "ready" | "empty" | "unavailable";

export interface AgentWorldGraphQueryContext {
  schema: "dmb_agent_world_graph_query_context_v1";
  status: AgentWorldGraphQueryContextStatus;
  world_id: string;
  campaign_id: string;
  revision_id: string | null;
  head_revision_id: string | null;
  is_head: boolean | null;
  focus: {
    kind: "none" | "session";
    session_id: string | null;
    campaign_id?: string | null;
  };
  admissibility: "gm";
  query_text: string;
  matched_node_ids: string[];
  scope_mode?: "campaign" | "world";
  nodes: Array<{
    node_id: string;
    kind: string;
    role: string;
    summary: string | null;
    anchored_to_focus_session: boolean;
    label: string;
    campaign_scope?: string | null;
  }>;
  relationships: Array<{
    edge_id: string;
    source_node_id: string;
    target_node_id: string;
    predicate: string;
    label: string;
    direction: string | null;
    session_ids: string[];
  }>;
  attributes: Array<{
    assertion_id: string;
    subject_node_id: string;
    predicate: string | null;
    label: string | null;
    text_value: string | null;
  }>;
  projection_truncated: boolean;
  diagnostics: Array<{ code: string; message: string; severity: string }>;
  warning_codes: string[];
  trust_boundary: {
    graph_role: string;
    citation_authority: string;
    graph_citations_permitted: boolean;
  };
}

export interface PersistedWorldGraphContextSummary {
  schema: "dmb_agent_world_graph_context_summary_v1";
  status: AgentWorldGraphQueryContextStatus;
  worldId: string;
  campaignId: string;
  revisionId: string | null;
  isHead: boolean | null;
  focus: { kind: "none" | "session"; sessionId: string | null };
  admissibility: "gm";
  scopeMode?: "campaign" | "world";
  matchedNodeIds: string[];
  projectionTruncated: boolean;
  warningCodes: string[];
  retrievalSessionId?: string | null;
  acceptanceState?: string | null;
  acceptedClaimIds?: string[];
  graphReferenceCount?: number | null;
  sourceCitationCount?: number | null;
  reasonCodes?: string[];
  graphReferencePreview?: Array<{
    objectId: string;
    label?: string | null;
    claimId?: string | null;
  }>;
  sourceCitationPreview?: Array<{
    anchorId: string;
    sourceArtifactId?: string | null;
  }>;
}

export interface AgentSurfacePointerRequestV1 {
  kind: string;
  value: string;
}

/** Identity-only SurfaceContext wire (A6). No label/ambientSummary/title. */
export interface AgentSurfaceContextRequestV1 {
  schema: "dmb_agent_surface_context_request_v1";
  surface_id: string;
  campaign_id: string | null;
  document_id: string | null;
  session_number: number | null;
  pointers: AgentSurfacePointerRequestV1[];
}

export interface LiveQueryOptions {
  agentThreadId?: string | null;
  hermesSessionId?: string | null;
  hermesSessionPointer?: string | null;
  traceRequested?: boolean | null;
  worldGraphContext?: AgentWorldGraphQueryContextRequest | null;
  conversationHistory?: unknown;
  /** Hermes-only; omit on live backend. Identity-only Plan/Surface snapshot. */
  surfaceContext?: AgentSurfaceContextRequestV1 | null;
}

export interface AgentInteractionTurnMeta {
  id: string;
  question: string;
  answer: string;
  backend: LiveQueryBackend | "plan_edit";
  model: string | null;
  status: string;
  askedAt: string;
  traceId: string | null;
  admittedCount: number | null;
  rejectedCount: number | null;
  runtime: string | null;
  elapsedMs: number | null;
  provider: string | null;
  stepCount: number | null;
}

export interface CitationSourceRequest {
  path: string;
  line_start?: number | null;
  line_end?: number | null;
  text_excerpt?: string | null;
}

export interface CitationFreshnessRequest {
  path: string;
  line_start?: number | null;
  line_end?: number | null;
  expected_fingerprint?: string | null;
  fingerprint_algorithm?: "sha256:source-lines-v1" | "sha256:locator-v1" | "locator-v1" | null;
}

export interface CitationFreshnessResponse {
  schema: "dmb_citation_freshness_v1";
  path: string;
  status: CitationFreshnessStatus;
  current_fingerprint?: string | null;
  expected_fingerprint?: string | null;
  fingerprint_algorithm: "sha256:source-lines-v1" | "sha256:locator-v1";
  checked_at: string;
  diagnostics: string[];
  warnings: string[];
}

export interface CitationSourceResponse {
  schema_version: "dmb_citation_source_v1";
  path: string;
  content_type: "text/markdown" | "text/plain";
  content: string;
  truncated: boolean;
  highlight: {
    line_start: number | null;
    line_end: number | null;
    text_excerpt: string | null;
    match_source: "line_range" | "excerpt_search" | "none";
  };
  diagnostics: string[];
}

export interface LiveQueryResponse {
  schema?: string;
  query_id?: string;
  session?: number;
  mode?: string;
  status?: string;
  answer: string;
  classification: TurnClassification;
  events_written: string[];
  jobs_queued: string[];
  next_suggestions: string[];
  diagnostics: unknown;
  provenance: Record<string, unknown>;
  citations?: LiveQueryCitation[];
  context_packet?: LiveContextPacket | null;
  warnings?: string[];
  mutations?: unknown[];
  agent_trace?: AgentInteractionTrace | null;
  agent_thread_id?: string | null;
  turn_id?: string | null;
  hermes_session?: HermesSessionHandle | null;
  retrieval_freshness?: RetrievalFreshnessDecision | null;
  evidence_snapshots?: AgentEvidenceSnapshot[];
  world_graph_context?: AgentWorldGraphQueryContext | null;
  grounding?: HermesGraphGrounding | null;
  retrieval_session_id?: string | null;
  graph_references?: GraphReferenceCitation[];
  source_citations?: SourceCitationCitation[];
  /** S1 support channel: lag disclosure + admitted-recap excerpt (not Hermes chat). */
  s1_support?: {
    lag_disclosure?: string | null;
    admitted_recap_excerpt?: string | null;
  } | null;
  latest_recap_change?: Record<string, unknown> | null;
}

export interface LiveEvent {
  schema_version: string;
  id: string;
  created_at: string;
  campaign_id: string;
  session: number;
  event_type: string;
  latency_mode: string | null;
  event_origin: string;
  summary: string;
  input_text?: string;
  derived_fields?: Record<string, unknown>;
  provenance?: Record<string, unknown>;
}

export interface LiveJob {
  schema_version: string;
  id: string;
  created_at: string;
  campaign_id: string;
  session: number;
  job_type: string;
  status: string;
  source_event_id?: string;
  payload?: Record<string, unknown>;
}

export interface ResolvedRollResponse {
  table_id: string;
  roll: number;
  title: string;
  row_text: string;
  row_locator: string;
  source_path: string;
  provenance: Record<string, unknown>;
}

export interface RecapIngestRequest {
  name_review?: {review_id: string; decisions: Array<{id: string; replacement: string | null}>};
  session_evidence?: Array<{run_id:string;review_revision:number;sha256:string}>;
  operation: "generate_recap_memory";
  campaign_id: string;
  managed_world_id?: string;
  session: number;
  raw_text?: string;
  force_graph_run?: boolean;
  graph_model_id?: string | null;
  include_graph_extraction?: boolean;
}

export interface RecapGraphExtractedNode {
  node_id: string;
  kind: string;
  label: string;
}

export interface RecapGraphPreviewReport {
  status: string;
  extraction_run_id?: string | null;
  run_dir?: string | null;
  manifest_path?: string | null;
  candidate_graph_path?: string | null;
  preview_union_store_path?: string | null;
  preview_union_store_valid?: boolean | null;
  node_count?: number;
  edge_count?: number;
  evidence_ref_count?: number;
  /** Compact roster from the preview union store (kind + label). */
  extracted_nodes?: RecapGraphExtractedNode[];
  extraction_mode?: string | null;
  model_id?: string | null;
  candidate_node_count?: number;
  candidate_edge_count?: number;
  candidate_beat_count?: number;
  estimated_cost_usd?: number | null;
  graph_steps?: Array<Record<string, unknown>>;
  current_graph_step?: Record<string, unknown> | null;
  pass_telemetry_path?: string | null;
  pass_outputs_path?: string | null;
  consolidation_diagnostics_path?: string | null;
  next_actions?: string[];
  can_open_union_graph?: boolean;
  blocked_reason?: string | null;
}

export interface RecapIngestStatus {
  schema: "dmb_raw_recap_ingest_status_v1";
  campaign_id: string;
  session: number;
  status: string;
  states: string[];
  paths: Record<string, string | null>;
  authority: Record<string, string>;
  warnings: string[];
  errors: string[];
  next_actions: string[];
  ingest_report: Record<string, unknown>;
  entity_spelling_audit: Array<Record<string, unknown>>;
}

export interface StatblockWorkbenchAction {
  action_id: string;
  label: string;
  enabled: boolean;
  disabled_reason: string | null;
}

export interface StatblockBreadcrumb {
  label: string;
  source?: string | null;
  target?: string | null;
  metadata?: Record<string, unknown>;
}

export interface StatblockCombatDefaults {
  name?: string | null;
  armor_class?: number | string | null;
  hit_points?: number | string | null;
  initiative_bonus?: number | null;
  passive_perception?: number | string | null;
  speed_summary?: string | null;
  speed?: string | null;
  senses_summary?: string | null;
  primary_actions?: string[];
  suggested_tactics?: string[];
  legendary_actions?: number | null;
}

export interface StatblockReviewWarning {
  code?: string | null;
  message: string;
  severity?: string;
  path?: string | null;
}

export interface StatblockDraftArtifactView {
  artifact_id: string;
  draft_id: string;
  title: string;
  markdown: string;
  structured_statblock: Record<string, unknown>;
  combat_defaults: StatblockCombatDefaults;
  warnings: StatblockReviewWarning[];
  provenance: Record<string, unknown>;
  review_status: string;
  lifecycle_state: string;
  storage_status: string;
  corpus_status: string;
  source_refs: Array<Record<string, unknown>>;
  breadcrumbs: StatblockBreadcrumb[];
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface StoredStatblockDraftRecord {
  schema_version: "dmb_statblock_draft_record_v1";
  artifact_id: string;
  title: string;
  campaign_id: string;
  session: number;
  stored_at: string;
  updated_at: string;
  storage_path: string;
  corpus_relpath?: string | null;
  corpus_display_path?: string | null;
  corpus_written_at?: string | null;
  corpus_preview_token?: string | null;
  retrieval_status?: string | null;
  retrieval_manifest_path?: string | null;
  retrieval_activated_at?: string | null;
  retrieval_verified_at?: string | null;
  retrieval_query?: string | null;
  retrieval_evidence_path?: string | null;
  retrieval_evidence_score?: number | null;
  artifact: StatblockDraftArtifactView;
}

export interface StoredStatblockDraftSummary {
  artifact_id: string;
  title: string;
  draft_id: string;
  review_status: string;
  lifecycle_state: string;
  storage_status: string;
  corpus_status: string;
  stored_at: string;
  updated_at: string;
  storage_path: string;
  corpus_relpath?: string | null;
  corpus_display_path?: string | null;
  corpus_written_at?: string | null;
  corpus_preview_token?: string | null;
  retrieval_status?: string | null;
  retrieval_manifest_path?: string | null;
  retrieval_activated_at?: string | null;
  retrieval_verified_at?: string | null;
  retrieval_query?: string | null;
  retrieval_evidence_path?: string | null;
  retrieval_evidence_score?: number | null;
}

export interface StoreStatblockDraftRequest {
  artifact: StatblockDraftArtifactView;
  source: "workbench";
}

export interface StoreStatblockDraftResponse {
  schema_version: "dmb_statblock_draft_store_v1";
  record: StoredStatblockDraftRecord;
  diagnostics: string[];
}

export interface ListStatblockDraftsResponse {
  schema_version: "dmb_statblock_draft_list_v1";
  drafts: StoredStatblockDraftSummary[];
}

export interface ReadStatblockDraftResponse {
  schema_version: "dmb_statblock_draft_read_v1";
  record: StoredStatblockDraftRecord;
}

export interface GeneratedStatblockListItem {
  artifact_id: string;
  draft_id: string;
  title: string;
  campaign_id: string;
  session: number;
  review_status: string;
  lifecycle_state: string;
  storage_status: string;
  corpus_status: string;
  retrieval_status?: string | null;
  corpus_relpath: string;
  corpus_display_path: string;
  corpus_written_at?: string | null;
  retrieval_verified_at?: string | null;
  armor_class?: number | string | null;
  hit_points?: number | string | null;
  challenge_rating?: string | null;
  creature_type?: string | null;
  primary_actions: string[];
  warning_count: number;
}

export interface GeneratedStatblockListResponse {
  schema_version: "dmb_generated_statblock_list_v1";
  statblocks: GeneratedStatblockListItem[];
  diagnostics: string[];
}

export interface GeneratedStatblockDetailResponse {
  schema_version: "dmb_generated_statblock_detail_v1";
  artifact_id: string;
  draft_id: string;
  title: string;
  stored_record: StoredStatblockDraftRecord;
  corpus_relpath: string;
  corpus_display_path: string;
  corpus_markdown: string;
  corpus_markdown_bytes: number;
  corpus_file_fingerprint?: string | null;
  combat_defaults: StatblockCombatDefaults;
  warnings: StatblockReviewWarning[];
  provenance: Record<string, unknown>;
  breadcrumbs: StatblockBreadcrumb[];
  source_refs: Array<Record<string, unknown>>;
  retrieval: Record<string, unknown>;
  available_actions: StatblockWorkbenchAction[];
  diagnostics: string[];
}

export type CombatTeam = "pc" | "ally" | "enemy" | "neutral";

export interface CombatEntity {
  id: string;
  name: string;
  team: CombatTeam;
  order: number;
  init?: number | null;
  ac?: number | string | null;
  hp?: number | string | null;
  max_hp?: number | string | null;
  temp_hp?: number | null;
  defeated: boolean;
  notes: string;
  conditions: string[];
  tags: string[];
  statblock_path?: string | null;
  statblock_artifact_id?: string | null;
  statblock_title?: string | null;
  corpus_fingerprint?: string | null;
  source: "corpus" | "generated_pending" | "manual" | "imported";
  provenance: Array<Record<string, unknown>>;
}

export interface CombatEncounterState {
  schema: "dmb_combat_encounter_state_v1";
  campaign_id: string;
  session: number;
  encounter_id: string;
  title: string;
  round: number;
  active_turn_entity_id?: string | null;
  round_start_entity_id?: string | null;
  queue_model: "circular_barrel_v1";
  entities: CombatEntity[];
  groups: Array<Record<string, unknown>>;
  provenance: Array<Record<string, unknown>>;
  updated_at: string;
}

export interface StatblockPromotionWarning {
  code: string;
  message: string;
  severity: "info" | "warning" | "error";
}

export interface StatblockCorpusPromotionPreviewRequest {
  include_writer_allowlist_check?: boolean;
}

export interface StatblockCorpusPromotionPreviewValidation {
  ok: boolean;
  proposed_path_safe: boolean;
  writer_allowed_now?: boolean | null;
  writer_reason?: string | null;
}

export interface StatblockCorpusPromotionPreviewResponse {
  schema_version: "dmb_statblock_corpus_promotion_preview_v1";
  preview_id: string;
  artifact_id: string;
  draft_id: string;
  title: string;
  campaign_id: string;
  session: number;
  source_record_path: string;
  corpus_root_display: string;
  proposed_corpus_relpath: string;
  proposed_corpus_display_path: string;
  frontmatter: Record<string, unknown>;
  frontmatter_text: string;
  markdown_body: string;
  full_markdown: string;
  breadcrumbs: StatblockBreadcrumb[];
  source_refs: Array<Record<string, unknown>>;
  combat_defaults: StatblockCombatDefaults;
  warnings: StatblockPromotionWarning[];
  validation: StatblockCorpusPromotionPreviewValidation;
  preview_token: string;
  diagnostics: string[];
  available_actions: StatblockWorkbenchAction[];
}

export interface StatblockCorpusWritePrepareRequest {
  preview_token?: string | null;
}

export interface StatblockCorpusWritePrepareResponse {
  schema_version: "dmb_statblock_corpus_write_prepare_v1";
  artifact_id: string;
  draft_id: string;
  title: string;
  preview_token: string;
  proposed_corpus_relpath: string;
  proposed_corpus_display_path: string;
  writer_ok: boolean;
  writer_phase?: string | null;
  writer_confirm_token?: string | null;
  writer_diff?: string | null;
  new_size_bytes?: number | null;
  warnings: StatblockPromotionWarning[];
  diagnostics: string[];
  available_actions: StatblockWorkbenchAction[];
}

export interface StatblockCorpusWriteCommitRequest {
  preview_token: string;
  writer_confirm_token: string;
}

export interface StatblockCorpusWriteCommitResponse {
  schema_version: "dmb_statblock_corpus_write_commit_v1";
  artifact_id: string;
  draft_id: string;
  title: string;
  preview_token: string;
  proposed_corpus_relpath: string;
  proposed_corpus_display_path: string;
  writer_ok: boolean;
  writer_phase?: string | null;
  bytes_written?: number | null;
  new_corpus_fingerprint?: string | null;
  stored_record: StoredStatblockDraftRecord;
  diagnostics: string[];
  available_actions: StatblockWorkbenchAction[];
}

export type WorkspaceDocumentKind = "plan" | "runbook" | "worldbuilding_source";
export type WorkspaceDocumentStatus = "active" | "discarded";
export type WorkspaceDocumentContentStatus = "draft" | "committed";
export type WorldbuildingAuthorityState = "draft" | "reviewed" | "canonical";
export type WorldbuildingVisibilityState = "internal" | "player_safe";

interface WorkspaceDocumentRecordFields {
  recap_campaign_id?: string | null;
  recap_session?: number | null;
  schema_version: "dmb_workspace_document_record_v1";
  document_id: string;
  title: string;
  world_id?: string | null;
  target_session: number | null;
  target_relpath: string | null;
  status: WorkspaceDocumentStatus;
  content_status: WorkspaceDocumentContentStatus;
  revision: number;
  created_at: string;
  updated_at: string;
  source_domain?: "worldbuilding" | null;
  document_class?: string | null;
  authority_state?: WorldbuildingAuthorityState | null;
  visibility_state?: WorldbuildingVisibilityState | null;
  connected_page_operation_id?: string | null;
}

export type WorkspaceDocumentRecord = WorkspaceDocumentRecordFields & (
  | { kind: "plan" | "runbook"; campaign_id: string }
  | { kind: "plan"; world_id: string; campaign_id: null }
  | { kind: "worldbuilding_source"; world_id: string; campaign_id: string | null }
);

export interface WorkspaceDocumentsListResponse {
  schema_version: "dmb_workspace_document_registry_v1";
  records: WorkspaceDocumentRecord[];
}

export interface WorldOwnedPlanRecordV2 {
  schema_version: "dmb_world_owned_plan_record_v2";
  scope_mode: "world";
  document_id: string;
  title: string;
  campaign_id: null;
  world_id: string;
  target_session: null;
  kind: "plan";
  target_relpath: string | null;
  status: WorkspaceDocumentStatus;
  content_status: WorkspaceDocumentContentStatus;
  revision: number;
  created_at: string;
  updated_at: string;
}

export interface WorldOwnedPlansResponseV2 {
  schema_version: "dmb_workspace_document_registry_v2";
  scope_mode: "world";
  world_id: string;
  records: WorldOwnedPlanRecordV2[];
}

export interface WorldOwnedPlanSnapshotV2 {
  schema_version: "dmb_workspace_document_snapshot_v2";
  record: WorldOwnedPlanRecordV2;
  markdown: string;
  content_sha256: string;
  file_fingerprint: string;
  file_exists: boolean;
  loaded_revision: number;
  page_presentation?: PagePresentation;
  page_presentation_sha256?: string;
}

export interface WorldContainerRecord {
  schema_version: "dmb_world_container_record_v1";
  world_id: string;
  name: string;
  source_root_relpath: string;
  created_at: string;
  native_graph_binding?: {
    status: "unbound" | "active" | "inactive" | "provisioning";
    binding_version: number;
  };
}

export interface WorldContainersListResponse {
  schema_version: "dmb_world_container_registry_v1";
  records: WorldContainerRecord[];
  creation_available?: boolean;
}

export interface CreateWorldContainerRequest {
  name: string;
  request_key?: string;
}

export interface CreateWorkspaceDocumentRequest {
  first_save_id?: string;
  title: string;
  campaign_id: string;
  world_id?: string | null;
  kind: WorkspaceDocumentKind;
  target_session?: number | null;
  target_relpath?: string | null;
  source_domain?: "worldbuilding" | null;
  document_class?: string | null;
  authority_state?: WorldbuildingAuthorityState | null;
  visibility_state?: WorldbuildingVisibilityState | null;
}

export interface UpdateWorkspaceDocumentMetadataRequest {
  recap_campaign_id?: string;
  register_recap_campaign?: true;
  recap_session?: number;
  title?: string | null;
  target_session?: number | null;
  target_relpath?: string | null;
  expected_revision?: number | null;
  document_class?: string | null;
  authority_state?: WorldbuildingAuthorityState | null;
  visibility_state?: WorldbuildingVisibilityState | null;
}

export interface WorkspaceDocumentRevisionRequest {
  expected_revision?: number | null;
}

export interface WorkspaceDocumentSnapshot {
  layout_writer_profile?: "dmb_page_layout_writer_v1";
  schema_version: "dmb_workspace_document_snapshot_v1";
  record: WorkspaceDocumentRecord;
  /** Saved Page body; null means no committed Page revision. Editor body remains separate. */
  committed_markdown?: string | null;
  committed_content_sha256?: string | null;
  markdown: string;
  content_sha256: string;
  file_fingerprint: string;
  file_exists: boolean;
  loaded_revision: number;
}

export interface WorldOwnedRunbookRecordV2 {
  schema_version: "dmb_world_owned_runbook_record_v2";
  scope_mode: "world";
  document_id: string;
  title: string;
  campaign_id: null;
  world_id: string;
  target_session: null;
  kind: "runbook";
  target_relpath: string | null;
  status: WorkspaceDocumentStatus;
  content_status: WorkspaceDocumentContentStatus;
  revision: number;
  created_at: string;
  updated_at: string;
}

export interface WorldOwnedRunbooksResponseV2 {
  schema_version: "dmb_world_owned_runbooks_list_v2";
  scope_mode: "world";
  world_id: string;
  records: WorldOwnedRunbookRecordV2[];
}

export interface WorldOwnedRunbookSnapshotV2 {
  schema_version: "dmb_workspace_runbook_snapshot_v2";
  record: WorldOwnedRunbookRecordV2;
  markdown: string;
  content_sha256: string;
  file_fingerprint: string;
  file_exists: boolean;
  loaded_revision: number;
}

export interface NativeWorldSourceAdmissionStatus {
  schema_version: "dmb_native_world_source_admission_status_v1";
  state: "pending" | "admitted";
  code: string | null;
  message: string | null;
  world_id: string;
  document_id: string;
  loaded_revision: number;
  body_sha256: string;
  admission_id: string;
  space_id: string;
  published_revision_id: string | null;
  source_artifact_id: string | null;
  source_revision_id: string | null;
  evidence_ref_id: string | null;
  span_start_byte: number | null;
  span_end_byte: number | null;
}

export interface WorkspaceCommittedRevision {
  schema_version: "dmb_workspace_committed_revision_v1";
  document_id: string;
  kind: "plan" | "runbook";
  campaign_id: string;
  title: string;
  status: WorkspaceDocumentStatus;
  object_revision: number;
  work_revision_id: string;
  revision_n: number;
  markdown: string;
  content_sha256: string;
  has_divergent_working_copy: boolean;
  target_relpath: string | null;
}

export interface WorldOwnedCommittedRevisionV2 extends Omit<WorkspaceCommittedRevision, "schema_version" | "kind" | "campaign_id"> {
  schema_version: "dmb_workspace_committed_revision_v2";
  scope_mode: "world";
  world_id: string;
  kind: "plan";
  campaign_id: null;
}

export interface WorldOwnedRunbookCommittedRevisionV2 extends Omit<WorldOwnedCommittedRevisionV2, "kind"> {
  kind: "runbook";
}

export type WorkspaceCommittedRevisionAny =
  | WorkspaceCommittedRevision
  | WorldOwnedCommittedRevisionV2
  | WorldOwnedRunbookCommittedRevisionV2;

export type PlayRunRecordSchema = "dmb_play_run_record_v1";
export type PlayRunsListSchema = "dmb_play_runs_list_v1";
export type PlayRunReferenceManifestV1Schema = "dmb_play_run_reference_manifest_v1";
export type PlayRunReferenceManifestV2Schema = "dmb_play_run_reference_manifest_v2";
export type PlayRunReferenceManifestSchema =
  | PlayRunReferenceManifestV1Schema
  | PlayRunReferenceManifestV2Schema;
export type PlayActiveRunSchema = "dmb_play_active_run_v1";
export type PlayableReferenceKind = "scene" | "beat" | "choice" | "option";

export interface PlaySessionFork {
  fork_id: string;
  from_scene_id: string;
  rejoin_scene_id: string | null;
  title: string;
  cue: string;
  visited: boolean;
}

export interface PlayRunProgress {
  current_scene_id: string | null;
  current_beat_id: string | null;
  resolved_beat_ids: string[];
  selections: Record<string, string>;
  notes_by_element_id: Record<string, string>;
  group_scene_ids?: Record<string, string>;
  active_group?: string;
  party_positions?: Record<string, { group: string | null; location: string | null }>;
  group_locations?: Record<string, string>;
  session_forks?: PlaySessionFork[];
  active_fork_id?: string;
}

export interface PlayRunRecord {
  schema_version: PlayRunRecordSchema;
  run_id: string;
  campaign_id: string;
  playable_artifact_id: string;
  playable_revision: number;
  playable_content_sha256: string;
  run_revision: number;
  created_at: string;
  updated_at: string;
  progress: PlayRunProgress;
  rebased_from_run_revision?: number;
}

export interface WorldPlayRunRecordV2 {
  schema_version: "dmb_world_play_run_record_v2";
  run_id: string;
  world_id: string;
  playable_artifact_id: string;
  playable_revision: number;
  playable_work_revision_id: string;
  playable_content_sha256: string;
  run_revision: number;
  created_at: string;
  updated_at: string;
  progress: PlayRunProgress;
  rebased_from_run_revision?: number;
  lifecycle_status?: "active" | "trashed";
}

export type AnyPlayRunRecord = PlayRunRecord | WorldPlayRunRecordV2;

export interface WorldPlayRunsListResponseV2 {
  schema_version: "dmb_world_play_runs_list_v2";
  records: WorldPlayRunRecordV2[];
  source_titles?: Record<string, string>;
}

export interface PlayRunsListResponse {
  schema_version: PlayRunsListSchema;
  records: PlayRunRecord[];
}

export interface PlayActiveRunState {
  schema_version: PlayActiveRunSchema;
  run_id: string | null;
  selected_at: string | null;
}

export interface WorldPlayActiveRunStateV2 {
  schema_version: "dmb_world_play_active_run_v2";
  world_id: string;
  run_id: string | null;
  selected_at: string | null;
}

export interface SetPlayActiveRunRequest {
  run_id: string;
}

export interface ReplacePlayRunProgressRequest {
  expected_run_revision: number;
  progress: PlayRunProgress;
}

export interface CreatePlayRunRequest {
  playable_artifact_id: string;
  expected_playable_revision: number;
  expected_playable_content_sha256: string;
}

export interface RebasePlayRunRequest {
  expected_run_revision: number;
  target_playable_revision: number;
  target_playable_content_sha256: string;
}

export interface PlayRunReferenceElement {
  kind: PlayableReferenceKind;
  element_id: string;
  scene_id?: string | null;
  choice_id?: string | null;
}

export interface PlayRunReferenceManifestV1 {
  schema_version: PlayRunReferenceManifestV1Schema;
  run_id: string;
  playable_artifact_id: string;
  playable_revision: number;
  playable_content_sha256: string;
  elements: PlayRunReferenceElement[];
  sealed_at: string;
}

export type PlayRunManifestV2BeatKind = "spine" | "optional" | "interrupt";
export type PlayRunManifestV2EdgeEffect = "activate" | "suppress";
export type PlayRunManifestV2EdgeTargetKind = "beat" | "scene";

export interface PlayRunManifestV2Beat {
  beat_id: string;
  beat_kind?: PlayRunManifestV2BeatKind | null;
}

export interface PlayRunManifestV2Scene {
  scene_id: string;
  beat_id: string;
}

export interface PlayRunManifestV2Choice {
  choice_id: string;
  beat_id: string;
  scene_id?: string | null;
}

export interface PlayRunManifestV2Option {
  option_id: string;
  choice_id: string;
}

export interface PlayRunManifestV2Edge {
  option_id: string;
  effect: PlayRunManifestV2EdgeEffect;
  target_kind: PlayRunManifestV2EdgeTargetKind;
  target_id: string;
}

export interface PlayRunReferenceManifestV2 {
  schema_version: PlayRunReferenceManifestV2Schema;
  run_id: string;
  playable_artifact_id: string;
  playable_revision: number;
  playable_content_sha256: string;
  sealed_at: string;
  beats: PlayRunManifestV2Beat[];
  scenes: PlayRunManifestV2Scene[];
  choices: PlayRunManifestV2Choice[];
  options: PlayRunManifestV2Option[];
  edges: PlayRunManifestV2Edge[];
}

/**
 * Run-bound reference manifest wire contract. `schema_version` discriminates:
 * v1 is the Scene-first flat element list; v2 is the Beat-first
 * Beat/Scene/Choice/Option membership plus sealed transition edges. Consumers
 * must narrow on `schema_version` before touching version-specific payloads.
 */
export type PlayRunReferenceManifest =
  | PlayRunReferenceManifestV1
  | PlayRunReferenceManifestV2;

export interface TiptapMarkdownWritePrepareRequest {
  layout_writer_profile?: "dmb_page_layout_writer_v1";
  title?: string;
  document_id: string;
  markdown: string;
  expected_revision?: number | null;
  read_only_prepare?: boolean;
  write_mode?: "authoring" | "source_import" | null;
  schema_version?: "dmb_tiptap_markdown_write_prepare_v2";
  scope_mode?: "world";
  world_id?: string;
}

export interface TiptapMarkdownWritePrepareResponse {
  schema_version: "dmb_tiptap_markdown_write_prepare_v1" | "dmb_tiptap_markdown_write_prepare_v2";
  scope_mode?: "world" | null;
  world_id?: string | null;
  document_id: string;
  title: string;
  target_relpath: string;
  target_display_path: string;
  registry_revision: number;
  file_exists: boolean;
  writer_ok: boolean;
  writer_phase?: string | null;
  writer_confirm_token?: string | null;
  writer_diff?: string | null;
  existing_size_bytes?: number | null;
  new_size_bytes?: number | null;
  warnings: string[];
  diagnostics: string[];
}

export interface TiptapMarkdownWriteCommitRequest {
  layout_writer_profile?: "dmb_page_layout_writer_v1";
  title?: string;
  document_id: string;
  markdown: string;
  writer_confirm_token: string;
  expected_revision?: number | null;
  write_mode?: "authoring" | "source_import" | null;
  schema_version?: "dmb_tiptap_markdown_write_commit_v2";
  scope_mode?: "world";
  world_id?: string;
}

export interface TiptapMarkdownWriteCommitResponse {
  layout_writer_profile?: "dmb_page_layout_writer_v1";
  schema_version: "dmb_tiptap_markdown_write_commit_v1" | "dmb_tiptap_markdown_write_commit_v2";
  scope_mode?: "world" | null;
  world_id?: string | null;
  document_id: string;
  title: string;
  target_relpath: string;
  target_display_path: string;
  registry_revision: number;
  committed_revision: number;
  committed_record: WorkspaceDocumentRecord;
  normalized_content_sha256: string;
  writer_ok: boolean;
  writer_phase?: string | null;
  bytes_written?: number | null;
  file_fingerprint?: string | null;
  backup_relpath?: string | null;
  diagnostics: string[];
}

export interface WorldOwnedPlanMarkdownWriteCommitResponseV2 extends Omit<TiptapMarkdownWriteCommitResponse, "schema_version" | "committed_record"> {
  schema_version: "dmb_tiptap_markdown_write_commit_v2";
  scope_mode: "world";
  world_id: string;
  committed_record: WorldOwnedPlanRecordV2;
}

export interface WorldOwnedRunbookMarkdownWriteCommitResponseV2 extends Omit<TiptapMarkdownWriteCommitResponse, "schema_version" | "committed_record"> {
  schema_version: "dmb_tiptap_markdown_write_commit_v2";
  scope_mode: "world";
  world_id: string;
  committed_record: WorldOwnedRunbookRecordV2;
}

export type ExtractionRunLifecycleStatus =
  | "draft"
  | "prepared"
  | "extracted"
  | "validated"
  | "reviewable"
  | "promoted"
  | "rejected"
  | "incomplete"
  | "failed"
  | "superseded";

export interface ExtractionRunComponentRef {
  kind: string;
  uri: string;
  sha256?: string | null;
  exists?: boolean;
}

export interface ExtractionRunRecord {
  review_authority?: "manual" | "automatic" | "unavailable";
  revision?: number;
  schema_version: "dmb_extraction_run_v1";
  version: string;
  run_id: string;
  source_artifact_id: string;
  source_domain: string;
  status: ExtractionRunLifecycleStatus;
  campaign_id?: string | null;
  session_id?: string | null;
  profile_id?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
  components?: Record<string, ExtractionRunComponentRef>;
  diagnostics?: {
    messages?: string[];
    incomplete_components?: string[];
    errors?: string[];
  };
  lineage?: Record<string, unknown>;
  superseded_by_run_id?: string | null;
  supersedes_run_id?: string | null;
}

export type HistoricalRecapWorldProjectionResponse = Omit<
  WorldGraphRecapProjection,
  "schema"
> & {
  schema: "dmb_historical_recap_world_projection_v1";
  runId: string;
  runStatus: string;
  sourceDomain: string;
  sourceArtifactId: string;
  sourceRevisionId: string;
  campaignId: string;
  sessionId: string;
  worldId: string;
  managedWorldId?: string | null;
  bindingVersion?: number | null;
  sourceSha256: string;
  sourceStatus: "available" | "unavailable";
  graphStatus: "available" | "unavailable";
};

export interface GraphReviewHandoffPayload {
  href: string;
  extraction_run_id: string;
  source_artifact_id: string;
  document_id: string;
  document_revision: number;
}

export interface ExtractionRunLaunchRequest {
  document_id: string;
  expected_revision: number;
  expected_content_sha256: string;
  profile_id?: string;
  profile_version?: string;
}

export interface ExtractionRunLaunchResponse {
  schema_version: "dmb_extraction_run_launch_v1";
  run: ExtractionRunRecord;
  source_artifact_id: string;
  document_id: string;
  document_revision: number;
  source_content_sha256: string;
  failure_kind?: string | null;
  diagnostics: string[];
  graph_review_handoff: GraphReviewHandoffPayload;
}

export interface ExtractionRunStatusResponse {
  schema_version: "dmb_extraction_run_status_v1";
  run: ExtractionRunRecord;
  source_artifact_id: string;
  document_id: string;
  document_revision: number;
  source_content_sha256: string;
  graph_review_handoff: GraphReviewHandoffPayload;
}

export interface StatblockRetrievalActivationResponse {
  schema_version: "dmb_statblock_retrieval_activation_v1";
  artifact_id: string;
  draft_id: string;
  title: string;
  corpus_relpath: string;
  corpus_display_path: string;
  manifest_overlay_path: string;
  manifest_entry: Record<string, unknown>;
  stored_record: StoredStatblockDraftRecord;
  diagnostics: string[];
  available_actions: StatblockWorkbenchAction[];
}

export interface StatblockRetrievalVerifyRequest {
  query?: string | null;
}

export interface StatblockRetrievalVerifyResponse {
  schema_version: "dmb_statblock_retrieval_verify_v1";
  artifact_id: string;
  draft_id: string;
  title: string;
  query: string;
  status: "verified" | "retrieved_not_admitted" | "not_found";
  corpus_relpath: string;
  manifest_overlay_path: string;
  admitted_evidence: Array<Record<string, unknown>>;
  rejected_evidence: Array<Record<string, unknown>>;
  retrieval_trace: Record<string, unknown>;
  stored_record?: StoredStatblockDraftRecord | null;
  diagnostics: string[];
  available_actions: StatblockWorkbenchAction[];
}

export interface StatblockWorkbenchSampleResponse {
  schema_version: "dmb_statblock_workbench_sample_v1";
  mode: "sample_mock";
  artifact: StatblockDraftArtifactView;
  command_status: string;
  diagnostics: string[];
  available_actions: StatblockWorkbenchAction[];
}

export type StatblockWorkbenchCommandType =
  | "statblock.draft.generate"
  | "statblock.draft.render";

export interface StatblockWorkbenchCommandRequest {
  command_type: StatblockWorkbenchCommandType;
  payload?: Record<string, unknown>;
  requested_by?: "human" | "agent" | "planning_task" | "combat_task";
  breadcrumbs?: StatblockBreadcrumb[];
  as_artifact?: boolean;
}

export interface StatblockWorkbenchCommandResponse {
  schema_version: "dmb_statblock_workbench_command_v1";
  mode: "mock_command";
  artifact: StatblockDraftArtifactView | null;
  command_status: string;
  diagnostics: string[];
  available_actions: StatblockWorkbenchAction[];
  error?: Record<string, unknown> | null;
}

export interface OpaqueLocator {
  locatorId: string;
  scheme: "corpus_path" | "artifact_path" | "impact_proof" | "unknown";
  value: string;
  anchor?: string | null;
}

export interface SourceArtifact {
  artifactId: string;
  kind: string;
  layer: string;
  label: string;
  campaignId?: string | null;
  sessionId?: string | null;
  sessionNumber?: number | null;
  canonState: string;
  lifecycleState: string;
  evidenceRole: string;
  authorityState: string;
  visibilityState: string;
  primaryLocator: OpaqueLocator;
  relatedLocators: OpaqueLocator[];
  displaySummary?: string | null;
  metadata: Record<string, string | number | boolean | null>;
  producedBy?: string | null;
  producedAt?: string | null;
}

export interface SourceAnchor {
  anchorId: string;
  artifactId: string;
  label: string;
  anchorKind: string;
  locator: OpaqueLocator;
  canonState: string;
  lifecycleState: string;
  evidenceRole: string;
  authorityState: string;
  visibilityState: string;
  metadata: Record<string, string | number | boolean | null>;
}

export interface SourceUnit {
  unitId: string;
  artifactId: string;
  anchorId: string;
  unitKind: string;
  label: string;
  displaySummary?: string | null;
  fields: Record<string, string | number | boolean | null>;
  sourceAnchor: SourceAnchor;
  canonState: string;
  lifecycleState: string;
  evidenceRole: string;
  authorityState: string;
  visibilityState: string;
  provenance: Array<Record<string, unknown>>;
  diagnostics: Record<string, unknown>;
}

export interface IngestionSourceBundle {
  schema_version: "dmb_ingestion_source_bundle_v1";
  bundle_id: string;
  scope: string;
  generated_at?: string | null;
  corpus_root: string;
  artifacts: SourceArtifact[];
  anchors: SourceAnchor[];
  units: SourceUnit[];
  coverage: Record<string, unknown>;
  diagnostics: string[];
}

export type GraphReviewLaneRole = "gold" | "live" | "variant" | "reference";

export type GraphReviewLaneSourceKind =
  | "gold_fixture"
  | "graph_ingest_run"
  | "manual_review_variant"
  | "projection_payload";

export type GraphReviewLaneStatus =
  | "available"
  | "missing_projection"
  | "failed"
  | "stale"
  | "unknown";

export type GraphReviewVocabularyMode =
  | "none"
  | "node"
  | "edge"
  | "node_and_edge"
  | "dynamic"
  | "unknown";

export type GraphReviewLaneCounts = {
  nodes: number;
  edges: number;
  beats?: number;
  evidenceRefs?: number;
};

export type GraphReviewLaneMetadata = {
  runId?: string;
  generatedAt?: string;
  modelId?: string;
  extractionProfile?: string;
  extractionMode?: string;
  vocabularyMode?: GraphReviewVocabularyMode;
  runnerOptions?: Record<string, unknown>;
  diagnostics?: Record<string, unknown>;
};

export type GraphReviewLane = {
  laneId: string;
  role: GraphReviewLaneRole;
  sourceKind: GraphReviewLaneSourceKind;
  label: string;
  campaignId: string;
  sessionId: string;

  manifestPath?: string;
  artifactPath?: string;
  goldPath?: string;
  previewUnionPath?: string;

  status: GraphReviewLaneStatus;

  counts: GraphReviewLaneCounts;
  metadata: GraphReviewLaneMetadata;
};

export interface GraphPreviewAnchorQuoteMatch {
  quote: string;
  char_start: number;
  char_end: number;
  match_text: string;
}

export interface GraphPreviewEvidenceRef {
  source_ref_id?: string | null;
  source_artifact_id?: string | null;
  source_span_ref_id?: string | null;
  source_anchor_id?: string | null;
  label?: string | null;
  evidence_role?: string | null;
  can_open_source: boolean;
  can_highlight_span: boolean;
  anchor_quotes: string[];
  anchor_quote_matches: GraphPreviewAnchorQuoteMatch[];
  paragraph_text?: string | null;
  line_start?: number | null;
  line_end?: number | null;
  recap_source_path?: string | null;
}

export type GraphPreviewCandidateSection =
  | "nodes"
  | "edges"
  | "beats"
  | "ignored_items"
  | "deferred_items";

export interface GraphPreviewCandidateRow {
  section: GraphPreviewCandidateSection;
  object_id: string;
  label: string;
  kind: string;
  description?: string | null;
  importance?: string | null;
  evidence_count: number;
  evidence_refs: GraphPreviewEvidenceRef[];
}

export interface GraphPreviewHealth {
  canonical_ir_valid: boolean;
  reconcile_error?: string | null;
  node_count: number;
  edge_count: number;
  beat_count: number;
  ignored_count: number;
  deferred_count: number;
  evidence_ref_count: number;
  resolvable_evidence_ref_count: number;
  model_id?: string | null;
  scenario_estimated_cost_usd?: number | null;
  node_recall?: number | null;
}

export interface GraphPreviewSurfaceResponse {
  schema_version: "dmb_graph_preview_surface_v1";
  version: string;
  run_dir: string;
  run_bundle_dir?: string | null;
  recap_source_path?: string | null;
  health: GraphPreviewHealth;
  candidates: GraphPreviewCandidateRow[];
}

export interface RecapGraphRunRef {
  run_uri: string;
  model_id?: string | null;
  run_index?: number | null;
  canonical_ir_valid?: boolean | null;
  scenario_estimated_cost_usd?: number | null;
  node_recall?: number | null;
}

export interface RecapArtifactRecord {
  schema_version: "dmb_recap_artifact_record_v1";
  artifact_id: string;
  campaign_id: string;
  session_id: string;
  source_artifact_id?: string | null;
  source_recap_path: string;
  breadcrumb_seed_path?: string | null;
  session_memory_records_path?: string | null;
  run_bundle_uri: string;
  run_manifest_uri: string;
  source_span_index_uri: string;
  provenance_index_uri?: string | null;
  graph_run_refs: RecapGraphRunRef[];
  default_graph_run_uri?: string | null;
  default_projection_mode: string;
  source_sha256?: string | null;
  registered_at: string;
  updated_at: string;
  registry_source: "scan" | "explicit";
}

export interface RecapArtifactsListResponse {
  schema_version: "dmb_recap_artifacts_registry_v1";
  version: string;
  records: RecapArtifactRecord[];
}

export interface RecapGraphQuery {
  run_dir?: string;
  artifact_id?: string;
  campaign_id?: string;
  session_id?: string;
}

export interface RecapGraphChip {
  label: string;
  tone: "new" | "recurring" | "evidence" | "warning" | "neutral";
  source_session?: number | null;
}

export interface RecapGraphNode {
  object_id: string;
  label: string;
  kind: string;
  role: string;
  description?: string | null;
  evidence_count: number;
  chips: RecapGraphChip[];
}

export interface RecapGraphLink {
  href: string;
  object_id: string;
  label: string;
  source_span_ref_id: string;
  char_start: number;
  char_end: number;
  evidence_ref_ids: string[];
}

export interface RecapGraphPresentationResponse {
  schema_version: "dmb_recap_graph_presentation_v1";
  version: string;
  run_dir: string;
  recap_source_path?: string | null;
  markdown: string;
  nodes: Record<string, RecapGraphNode>;
  links: RecapGraphLink[];
}

export interface GraphIngestRunSummary {
  manifest_path: string;
  run_dir: string;
  campaign_id: string;
  session_id: string;
  status: string;
  updated_at?: string | null;
  created_at?: string | null;
  preview_union_store_path?: string | null;
  preview_union_store_valid?: boolean | null;
  node_count: number;
  edge_count: number;
  evidence_ref_count: number;
  next_actions: string[];
  run_id?: string | null;
  run_label: string;
  generated_at?: string | null;
  model_id?: string | null;
  model_provider?: string | null;
  extraction_profile?: string | null;
  extraction_mode?: string | null;
  vocabulary_mode: GraphReviewVocabularyMode;
  runner_options_summary: Record<string, string | number | boolean | null>;
  diagnostics_summary: Record<string, string | number | boolean | null>;
  preview_union_available: boolean;
  /** Server-owned product gate for Review & merge (PR011A2). */
  promotable?: boolean;
  promotable_reason?: string | null;
}

export interface GraphIngestRunsResponse {
  schema_version: "dmb_graph_ingest_run_registry_v1";
  version: string;
  runs: GraphIngestRunSummary[];
}

export interface GoldReviewSessionSummary {
  session_id: string;
  session_number: number;
  campaign_id: string;
  gold_fixture_id: string;
  gold_manifest_path: string;
  gold_graph_path: string;
  gold_counts: Record<string, number>;
  available_runs: GraphIngestRunSummary[];
}

export interface GoldReviewSessionsResponse {
  schema_version: "dmb_graph_gold_review_sessions_v1";
  version: string;
  sessions: GoldReviewSessionSummary[];
}

export interface GoldReviewMissEntry {
  id: string;
  label: string;
}

export interface GoldReviewCompareResponse {
  schema_version: "dmb_graph_gold_review_compare_v1";
  version: string;
  session_id: string;
  campaign_id: string;
  gold_fixture_id: string;
  gold_manifest_path: string;
  gold_graph_path: string;
  live_run: GraphIngestRunSummary | null;
  comparison: {
    scores: Record<string, number>;
    coverage: Record<string, unknown>;
    soft_misses: Array<{ issue: string; detail: string; label?: string }>;
    dedup?: Record<string, number>;
  };
  object_index: {
    gold: Record<string, GoldReviewObjectIndexEntry>;
    live: Record<string, GoldReviewObjectIndexEntry>;
  };
  match_pairs: Record<string, Array<{ gold_id: string; live_id: string; score: number }>>;
}

export interface GoldReviewObjectIndexEntry {
  object_kind: string;
  object_id: string;
  label: string;
  payload: Record<string, unknown>;
}

export interface GoldReviewEvidenceResolvedRef {
  source_anchor_id?: string | null;
  source_span_ref_id?: string | null;
  label?: string | null;
  preview_snippet?: string | null;
  paragraph_text?: string | null;
  line_start?: number | null;
  line_end?: number | null;
}

export interface GoldReviewEvidenceSide {
  object_id: string;
  object_kind: string;
  label?: string | null;
  summary?: string | null;
  payload: Record<string, unknown>;
  evidence: GoldReviewEvidenceResolvedRef[];
}

export interface GoldReviewEvidenceDiffResponse {
  schema_version: "dmb_graph_gold_review_evidence_v1";
  version: string;
  session_id: string;
  campaign_id: string;
  object_kind: string;
  object_id: string;
  matched: boolean;
  match_score?: number | null;
  gold: GoldReviewEvidenceSide;
  live?: GoldReviewEvidenceSide | null;
}

export interface VocabularyAblationVariantSetup {
  variant_name: string;
  enable_node_packet: boolean;
  enable_edge_packet: boolean;
  node_count: number;
  edge_count: number;
  total_cost_usd?: number | null;
  score?: number | null;
  known_name_pickup_rate?: number | null;
  recognition_rate?: number | null;
  present_recognized?: string[];
  present_missed?: string[];
  contamination_count?: number | null;
  contamination_rate?: number | null;
  absent_contaminated?: string[];
  combat_encounter_match_count?: number | null;
  predicate_hint_match_count?: number | null;
  unsafe_cross_class_blocked_count?: number | null;
  node_kinds?: Record<string, number>;
  edge_predicates?: Record<string, number>;
}

export interface VocabularyAblationPartition {
  present_set: string[];
  absent_set: string[];
}

export interface VocabularyAblationDogfoodResponse {
  schema_version: "dmb_vocabulary_ablation_dogfood_v1";
  version: string;
  generated_at: string;
  scope: string;
  session_id: string;
  campaign_id: string;
  model_id: string;
  report_path: string;
  packet_id: string;
  source_span_count: number;
  source_files: string[];
  recommendation: string;
  comparison: Record<string, unknown>;
  variant_setup: VocabularyAblationVariantSetup[];
  partition?: VocabularyAblationPartition;
}

export interface ManualReviewBedSummary {
  bed_id: string;
  campaign_id?: string | null;
  session_id?: string | null;
  source_label?: string | null;
  variant_names: string[];
}

export interface ManualReviewBedsResponse {
  schema_version: "dmb_graph_manual_review_beds_v1";
  version: string;
  generated_at?: string | null;
  model_id?: string | null;
  beds: ManualReviewBedSummary[];
}

export interface ManualReviewNode {
  node_id: string;
  label: string;
  node_type: string;
  pass_name?: string | null;
  description?: string | null;
  confidence?: string | null;
  importance?: string | null;
  corpus_ref?: string | Record<string, unknown> | null;
  evidence_span_ids: string[];
  anchor_quotes: string[];
}

export interface ManualReviewEdge {
  edge_id: string;
  from_node_id: string;
  to_node_id: string;
  from_label?: string | null;
  to_label?: string | null;
  relationship_type: string;
  predicate_family?: string | null;
  confidence?: string | null;
  evidence_span_ids: string[];
  anchor_quotes: string[];
}

export interface ManualReviewVariantDetail {
  variant_name: string;
  node_count: number;
  edge_count: number;
  cost_usd?: number | null;
  nodes: ManualReviewNode[];
  edges: ManualReviewEdge[];
  node_kinds: Record<string, number>;
  edge_predicates: Record<string, number>;
  gold_comparison: Record<string, unknown>;
  party_context: Record<string, unknown>;
}

export interface ManualReviewBedDetail {
  schema_version: "dmb_graph_manual_review_bed_v1";
  version: string;
  bed_id: string;
  campaign_id?: string | null;
  session_id?: string | null;
  source_label?: string | null;
  generated_at?: string | null;
  model_id?: string | null;
  node_prompt_contexts: Record<string, string>;
  edge_prompt_context: string;
  variant_names: string[];
  variants: Record<string, ManualReviewVariantDetail>;
}

export interface GraphFocusOverlay {
  focus_session_id?: string | null;
  focused_evidence_ref_ids: string[];
  focused_edge_ids: string[];
  focused_node_ids: string[];
}

export interface RecapProjectionSourceSpan {
  span_id: string;
  kind: string;
  ordinal?: number | null;
  text_excerpt?: string | null;
  line_start?: number | null;
  line_end?: number | null;
}

export interface GraphProjectionEvidenceBadge {
  evidence_ref_id: string;
  source_artifact_id: string;
  source_domain: string;
  evidence_role: string;
  is_focus_session_evidence: boolean;
  can_open_source: boolean;
  can_highlight_span: boolean;
  label?: string | null;
  session_id?: string | null;
  source_span_ref_id?: string | null;
}

export type GraphProjectionRelationshipDirection =
  | "outgoing"
  | "incoming"
  | "related";

export interface GraphProjectionAdjacencyCandidate {
  edge_id: string;
  node_id: string;
  label: string;
  kind: string;
  predicate: string;
  direction: GraphProjectionRelationshipDirection;
  anchored_to_focus_session: boolean;
  source_domains: string[];
  evidence_ref_ids: string[];
  edge_label?: string | null;
  session_ids?: string[];
  /** Effective campaign tenancy for this edge (null = world-universal). */
  campaign_scope?: string | null;
  /** Brief summary of the related node (not the selected node). */
  related_summary?: string | null;
  /**
   * Recap/source excerpt supporting this relationship. Resolves to the full
   * source paragraph when `source_excerpt_is_full_paragraph` is true;
   * otherwise it's a pre-abridged evidence label (fallback when no paragraph
   * text index is available for this run).
   */
  source_excerpt?: string | null;
  source_excerpt_is_full_paragraph?: boolean;
  /** Character-offset ranges within `source_excerpt` to visually highlight. */
  source_excerpt_highlight_spans?: GraphProjectionTextHighlightSpan[];
}

export interface GraphProjectionTextHighlightSpan {
  start: number;
  end: number;
}

export interface GraphProjectionSuggestedExpansion extends GraphProjectionAdjacencyCandidate {
  rank: number;
  rank_reason: string;
}

export interface GraphProjectionNodeView {
  node_id: string;
  label: string;
  kind: string;
  role: string;
  aliases: string[];
  source_domains: string[];
  evidence_badges: GraphProjectionEvidenceBadge[];
  adjacency: GraphProjectionAdjacencyCandidate[];
  suggested_expansions?: GraphProjectionSuggestedExpansion[];
  anchored_to_focus_session: boolean;
  summary?: string | null;
  /** Cross-campaign provenance when projection scopeMode is world. */
  campaign_scope?: string | null;
  campaign_scope_unknown?: boolean;
  /** Authored overlay metadata (A6+) */
  source?: string | null;
  authored?: boolean;
  assertion_id?: string | null;
  visibility?: string | null;
  graph_scope?: string[] | null;
  source_anchor_text?: string | null;
  /** Durable union identity merge provenance (A10m+) */
  merged_away_ids?: string[];
  merge_assertion_ids?: string[];
  identity_redirect_ids?: string[];
  identity_merge_record_ids?: string[];
}

export interface GraphAuthoringOverlayDiagnostic {
  code: string;
  message: string;
  assertion_id?: string | null;
  severity?: "info" | "warning" | "error";
}

export interface AuthoredOverlayProjectionSummary {
  loaded: boolean;
  overlay_path?: string | null;
  assertion_count: number;
  projected_node_count: number;
  projected_link_existing_count: number;
  projected_relationship_count: number;
  diagnostics: GraphAuthoringOverlayDiagnostic[];
}

export interface UnionSupergraphProjectionResponse {
  campaign_id: string;
  session_id: string;
  graph_id?: string | null;
  markdown?: string | null;
  focus: GraphFocusOverlay;
  node_views: Record<string, GraphProjectionNodeView>;
  source_spans?: RecapProjectionSourceSpan[];
  mentions: Array<{
    mention_id: string;
    node_id: string;
    label: string;
    start_offset?: number | null;
    end_offset?: number | null;
    evidence_ref_ids: string[];
  }>;
  authored_overlay?: AuthoredOverlayProjectionSummary;
}

export interface WorldGraphProjectionFocus {
  kind: "none" | "session";
  sessionId: string | null;
  campaignId?: string | null;
}

export interface WorldGraphProjectionRequest {
  schema: "dmb_world_graph_projection_request_v1";
  worldId: string;
  campaignId: string;
  focus: WorldGraphProjectionFocus;
  admissibility: "gm" | "player";
  revisionPin?: string | null;
  scopeMode?: "campaign" | "world";
  /** Optional query-scoped projection filter (matches server WorldGraphProjectionRequest.query_text). */
  queryText?: string | null;
}

export interface ManagedWorldGraphProjectionRequest {
  schema: "dmb_managed_world_graph_projection_request_v1";
  managedWorldId: string;
  revisionPin?: string | null;
  queryText?: string | null;
}

export interface WorldGraphProjectionSnapshot {
  worldId: string;
  campaignId: string;
  revisionId: string;
  headRevisionId: string;
  isHead: boolean;
  focus: WorldGraphProjectionFocus;
  admissibility: "gm" | "player";
  scopeMode?: "campaign" | "world";
}

export interface WorldGraphProjectionEvidenceBadge {
  evidenceRefId: string;
  sourceArtifactId: string;
  sourceDomain: string;
  evidenceRole: string;
  isFocusSessionEvidence: boolean;
  canOpenSource: boolean;
  canHighlightSpan: boolean;
  label?: string | null;
  sessionId?: string | null;
  sourceSpanRefId?: string | null;
}

export type WorldGraphRelationshipDirection = "outgoing" | "incoming" | "related";

/** Compile-time proof helper shared by closed direction contracts in this module. */
type _ExpectTrue<T extends true> = T;
type _WorldGraphDirectionRejectsOutbound = _ExpectTrue<
  "outbound" extends WorldGraphRelationshipDirection ? false : true
>;
type _WorldGraphDirectionRejectsInbound = _ExpectTrue<
  "inbound" extends WorldGraphRelationshipDirection ? false : true
>;
type _WorldGraphDirectionAcceptsClosed = _ExpectTrue<
  "outgoing" | "incoming" | "related" extends WorldGraphRelationshipDirection ? true : false
>;
/** Compile-time proof: closed Union-compatible direction rejects legacy aliases. */
type _GraphProjectionDirectionRejectsOutbound = _ExpectTrue<
  "outbound" extends GraphProjectionRelationshipDirection ? false : true
>;
type _GraphProjectionDirectionRejectsInbound = _ExpectTrue<
  "inbound" extends GraphProjectionRelationshipDirection ? false : true
>;
type _GraphProjectionDirectionAcceptsClosed = _ExpectTrue<
  "outgoing" | "incoming" | "related" extends GraphProjectionRelationshipDirection
    ? true
    : false
>;
export type GraphProjectionDirectionContractProof = [
  _GraphProjectionDirectionRejectsOutbound,
  _GraphProjectionDirectionRejectsInbound,
  _GraphProjectionDirectionAcceptsClosed,
];
export type WorldGraphDirectionContractProof = [
  _WorldGraphDirectionRejectsOutbound,
  _WorldGraphDirectionRejectsInbound,
  _WorldGraphDirectionAcceptsClosed,
];

export interface WorldGraphProjectionAdjacencyCandidate {
  edgeId: string;
  nodeId: string;
  label: string;
  kind: string;
  predicate: string;
  direction: WorldGraphRelationshipDirection;
  anchoredToFocusSession: boolean;
  sourceDomains: string[];
  evidenceRefIds: string[];
  edgeLabel?: string | null;
  sessionIds: string[];
  /** Effective campaign tenancy for this edge (null = world-universal). */
  campaignScope?: string | null;
  relatedSummary?: string | null;
  sourceExcerpt?: string | null;
  sourceExcerptIsFullParagraph?: boolean;
  sourceExcerptHighlightSpans?: GraphProjectionTextHighlightSpan[];
}

export interface WorldGraphProjectionSuggestedExpansion extends WorldGraphProjectionAdjacencyCandidate {
  rank: number;
  rankReason: string;
}

export interface WorldGraphProjectionNodeView {
  nodeId: string;
  label: string;
  kind: string;
  role: string;
  aliases: string[];
  sourceDomains: string[];
  campaignScope?: string | null;
  campaignScopeUnknown?: boolean;
  summary?: string | null;
  anchoredToFocusSession: boolean;
  evidenceBadges: WorldGraphProjectionEvidenceBadge[];
  adjacency: WorldGraphProjectionAdjacencyCandidate[];
  suggestedExpansions: WorldGraphProjectionSuggestedExpansion[];
  evidenceRefIds: string[];
  sourceArtifactIds: string[];
}

export interface WorldGraphProjectionSummary {
  nodeCount: number;
  relationshipCount: number;
  attributeCount: number;
  evidenceCount: number;
  sourceArtifactCount: number;
  projectionTruncated: boolean;
}

export interface WorldGraphProjection {
  schema: "dmb_world_graph_projection_v1";
  snapshot: WorldGraphProjectionSnapshot;
  summary: WorldGraphProjectionSummary;
  nodes: WorldGraphProjectionNodeView[];
  relationships: unknown[];
  attributes: unknown[];
  evidence: unknown[];
  sourceArtifacts: unknown[];
  diagnostics: Array<{ code: string; message: string; severity: "error" | "warning" | "info" }>;
}

export interface ManagedWorldGraphProjectionResponse {
  schema: "dmb_managed_world_graph_projection_v1";
  managedWorldId: string;
  nativeWorldId: string;
  bindingVersion: number;
  projection: WorldGraphProjection;
}

export interface WorldGraphObjectProjectionRequest {
  schema: "dmb_world_graph_object_projection_request_v1";
  worldId: string;
  campaignId: string;
  scopeMode?: "campaign" | "world";
  nodeId: string;
  focus?: WorldGraphProjectionFocus;
  admissibility?: "gm" | "player";
  revisionPin?: string | null;
  originSurface?: "ingest" | "plan" | "build" | "play" | "agent";
}

export interface WorldGraphObjectProjectionCompleteness {
  status: "complete" | "partial";
  reason?: string | null;
  truncatedFields: string[];
}

/** Reviewed source context is distinct from authored Graph properties and node summaries. */
export interface WorldGraphObjectReviewedSourceObservation {
  assertionId: string;
  subjectNodeId: string;
  observationKind: "session_observation";
  text: string;
  entityKind: string;
  reviewId: string;
  contributionId: string;
  publicationRevisionId: string;
  sourceArtifactId: string;
  sourceRevisionId: string;
  evidenceRefIds: string[];
  campaignScope: string | null;
  visibility: string;
  epistemicKind: string;
  temporalScope: Record<string, unknown> | null;
}

export interface WorldGraphObjectProjectionResult {
  schema: "dmb_world_graph_object_projection_v1";
  found: boolean;
  completeness: WorldGraphObjectProjectionCompleteness;
  snapshot: WorldGraphProjectionSnapshot | null;
  requestedNodeId: string;
  resolvedNodeId: string | null;
  node: WorldGraphProjectionNodeView | null;
  relatedNodes: WorldGraphProjectionNodeView[];
  relationships?: unknown[];
  assertions?: unknown[];
  reviewedSourceObservations?: WorldGraphObjectReviewedSourceObservation[];
  coverageGapCodes?: string[];
  coverageMissingIds?: string[];
  sourceBindings?: unknown[];
  semanticFingerprint: string | null;
  telemetry?: {
    totalMs?: number | null;
    relationshipCount?: number;
    assertionCount?: number;
    completeness?: "complete" | "partial";
    truncatedFields?: string[];
  };
}

export interface WorldGraphRecapFocusOverlay {
  focusSessionId: string | null;
  focusedEvidenceRefIds: string[];
  focusedEdgeIds: string[];
  focusedNodeIds: string[];
}

export interface WorldGraphRecapMention {
  mentionId: string;
  nodeId: string;
  label: string;
  startOffset: number | null;
  endOffset: number | null;
  evidenceRefIds: string[];
}

export interface WorldGraphRecapSourceSpan {
  spanId: string;
  sourceArtifactId: string | null;
  textExcerpt: string | null;
}

export interface WorldGraphProjectionTrustBoundary {
  canTrust: string[];
  cannotTrust: string[];
}

export interface WorldGraphRecapProjection {
  schema: "dmb_world_graph_recap_projection_v1";
  campaignId: string;
  sessionId: string;
  graphId: string;
  snapshot: WorldGraphProjectionSnapshot;
  markdown: string;
  focus: WorldGraphRecapFocusOverlay;
  nodeViews: Record<string, WorldGraphProjectionNodeView>;
  mentions: WorldGraphRecapMention[];
  sourceSpans: WorldGraphRecapSourceSpan[];
  diagnostics: Array<{ code: string; message: string; severity?: string | null }>;
  trustBoundary: WorldGraphProjectionTrustBoundary;
}

export interface WorldGraphProjectionErrorResponse {
  schema: "dmb_world_graph_projection_error_v1";
  code: string;
  message: string;
  statusCode: number;
}

export interface WorldGraphSourceAnchorReadRequest {
  schema: "dmb_world_graph_source_anchor_read_request_v1";
  worldId: string;
  campaignId: string;
  scopeMode?: "campaign" | "world";
  focus: WorldGraphProjectionFocus;
  admissibility: "gm" | "player" | string;
  revisionPin: string | null;
  anchorId: string;
  maxChars?: number;
}

export interface WorldGraphSourceAnchorReadSnapshot {
  worldId: string;
  campaignId: string;
  scopeMode?: "campaign" | "world";
  revisionId: string;
  headRevisionId: string;
  isHead: boolean;
  focus: WorldGraphProjectionFocus;
  admissibility: string;
}

export interface WorldGraphSourceAnchorReadResponse {
  schema: "dmb_world_graph_source_anchor_read_v1";
  outcome: "enough" | "partial" | "empty" | "denied" | "truncated" | "unavailable" | string;
  snapshot: WorldGraphSourceAnchorReadSnapshot | null;
  anchorId: string;
  evidenceRefId: string | null;
  sourceArtifactId: string | null;
  sourceName: string | null;
  sourceDomain: string | null;
  locatorKind: "heading" | "json_pointer" | "unsupported" | string | null;
  mediaType: string | null;
  content: string | null;
  contentSha256: string | null;
  lineStart: number | null;
  lineEnd: number | null;
  truncated: boolean;
  diagnostics: Array<{ code: string; message: string; severity: string }>;
}

export interface WorldGraphRecapContextReadRequestV2 {
  schema: "dmb_recap_context_read_request_v2";
  worldId: string;
  campaignId: string;
  scopeMode: "world";
  focus: WorldGraphProjectionFocus;
  admissibility: "gm";
  revisionPin: string;
  contextAnchorId: string;
  maxChars?: number;
  continuation?: string | null;
}

export interface WorldGraphRecapContextDescriptor {
  contextAnchorId: string;
  worldId: string;
  campaignId: string | null;
  graphRevisionId: string;
  sourceArtifactId: string;
  sourceRevisionId: string;
  sourceUri: string;
  contentSha256: string;
  expectedSessionId: string;
  canonicalHeading: string;
  legacySessionHeading: string;
  legacyRecapMarker: "**Recap**:";
  selectorSchema: "dm_recap_context_section_selector_v2";
  selectorPolicy: "markdown-session-recap-v2";
}

export interface WorldGraphRecapContextReadResponseV2 {
  schema: "dmb_recap_context_read_v2";
  outcome: "enough" | "truncated" | "empty" | "unavailable";
  snapshot: WorldGraphSourceAnchorReadSnapshot;
  contextAnchorId: string;
  context: WorldGraphRecapContextDescriptor | null;
  mediaType: string | null;
  content: string | null;
  selectedForm: "canonical_h1" | "legacy_h2" | null;
  sessionHeadingLine: number | null;
  recapMarkerLine: number | null;
  headingLine: number | null;
  lineStart: number | null;
  lineEnd: number | null;
  sectionSha256: string | null;
  offsetChars: number;
  truncated: boolean;
  nextContinuation: string | null;
  diagnostics: Array<{ code: string; message: string; severity: string }>;
}

export interface GoldGraphProjectionResponse extends UnionSupergraphProjectionResponse {
  source_kind: "gold_fixture";
  fixture_version?: string | null;
  gold_fixture_id: string;
  gold_fixture_relpath: string;
}

export interface GraphReviewResolverSelectedNode {
  node_id: string;
  label: string;
  kind?: string | null;
  role?: string | null;
  aliases: string[];
  summary?: string | null;
  source_domains: string[];
  adjacent_labels: string[];
  evidence_ref_ids: string[];
}

export interface GraphReviewExistingObjectResolverRequest {
  schema: "dmb_graph_review_existing_object_resolver_request_v1";
  campaign_id: string;
  session_id: string;
  lane_role: "gold" | "live";
  selected_node: GraphReviewResolverSelectedNode;
  projection_graph_id?: string | null;
  live_run_manifest_path?: string | null;
  query?: string | null;
  node_views?: Record<string, GraphProjectionNodeView> | null;
  scopes?: GraphObjectCandidateScope[] | null;
  include_authored_overlay?: boolean;
  include_current_projection?: boolean;
  include_worldbuilding?: boolean;
  include_party_pc?: boolean;
  include_gm_private?: boolean;
  include_campaign_memory?: boolean;
  max_results_per_scope?: number;
}

export type GraphObjectCandidateScope =
  | "current_recap_projection"
  | "authored_overlay"
  | "campaign_memory"
  | "worldbuilding"
  | "party_pc"
  | "gm_private";

export interface GraphObjectCandidateDiagnostic {
  code: string;
  message: string;
  scope?: GraphObjectCandidateScope | null;
  severity?: "info" | "warning" | "error";
}

export interface GraphReviewExistingObjectCandidate {
  candidate_id: string;
  label: string;
  kind?: string | null;
  role?: string | null;
  confidence: "high" | "medium" | "low";
  score: number;
  reason: string;
  source: "gold_fixture" | "live_projection" | "union_supergraph" | "manual_review_variant" | "unknown";
  suggested_action: "link_existing_later" | "create_new_later" | "manual_review_needed";
  existing_object_ref?: Record<string, string> | null;
  matched_features: string[];
  graph_scope?: GraphObjectCandidateScope | null;
  source_label?: string | null;
  source_path?: string | null;
  source_graph_id?: string | null;
  visibility?: string | null;
  aliases?: string[];
  authored?: boolean;
}

export interface GraphReviewExistingObjectResolverResponse {
  schema: "dmb_graph_review_existing_object_resolver_response_v1";
  campaign_id: string;
  session_id: string;
  selected_node_id: string;
  selected_label: string;
  candidates: GraphReviewExistingObjectCandidate[];
  warnings: string[];
  scopes_searched?: GraphObjectCandidateScope[];
  diagnostics?: GraphObjectCandidateDiagnostic[];
}

export interface PartyRegistryMemberRow {
  slug: string;
  kind: string;
  display_name: string;
  hub_rel_path: string;
  hub_resolved: boolean;
  player?: string | null;
  corpus_ref: Record<string, unknown>;
}

export interface PartyRegistrySurfaceResponse {
  schema_version: "dmb_party_registry_surface_v1";
  campaign_id: string;
  session: number;
  session_id: string;
  registry_schema?: string | null;
  registry_relpath?: string | null;
  party_names: string[];
  pc_slugs: string[];
  companion_slugs: string[];
  notable_npc_slugs: string[];
  members: PartyRegistryMemberRow[];
  warnings: string[];
  registry_summary: Record<string, unknown>;
  session_graph_context: Record<string, unknown>;
  available_session_keys: string[];
  has_session_roster: boolean;
  known_pc_slugs: string[];
  known_companion_slugs: string[];
}

export interface PartyRegistrySessionRosterWritePrepareRequest {
  campaign_id: string;
  session: number;
  pc_slugs: string[];
  companion_slugs: string[];
  copy_from_session?: number | null;
}

export interface PartyRegistrySessionRosterWritePrepareResponse {
  schema_version: "dmb_party_registry_session_roster_write_prepare_v1";
  campaign_id: string;
  session: number;
  registry_relpath: string;
  file_exists: boolean;
  writer_ok: boolean;
  writer_phase?: string | null;
  writer_confirm_token?: string | null;
  writer_diff?: string | null;
  existing_size_bytes?: number | null;
  new_size_bytes?: number | null;
  pc_slugs: string[];
  companion_slugs: string[];
  warnings: string[];
  diagnostics: string[];
}

export interface PartyRegistrySessionRosterWriteCommitRequest extends PartyRegistrySessionRosterWritePrepareRequest {
  writer_confirm_token: string;
}

export interface PartyRegistrySessionRosterWriteCommitResponse {
  schema_version: "dmb_party_registry_session_roster_write_commit_v1";
  campaign_id: string;
  session: number;
  registry_relpath: string;
  writer_ok: boolean;
  writer_phase?: string | null;
  bytes_written?: number | null;
  file_fingerprint?: string | null;
  backup_relpath?: string | null;
  diagnostics: string[];
}

export interface GraphAuthoringDiagnostic {
  code: string;
  message: string;
  local_proposal_id?: string | null;
  severity: "error" | "warning" | "info";
}

export interface GraphObjectAuthoringProposalPayload {
  localProposalId: string;
  proposalKind: "object" | "link_existing" | "relationship" | "merge_objects";
  status: "staged_local";
  selection?: Record<string, unknown> | null;
  objectRef?: Record<string, unknown> | null;
  selectedText?: string | null;
  normalizedSelectedText?: string | null;
  existingObjectRef?: Record<string, unknown> | null;
  operation?: string | null;
  aliasText?: string | null;
  sourceObjectRef?: Record<string, unknown> | null;
  targetObjectRef?: Record<string, unknown> | null;
  relationshipType?: string | null;
  relationshipLabel?: string | null;
  direction?: "directed" | "undirected" | null;
  summary?: string | null;
  survivorObjectRef?: Record<string, unknown> | null;
  mergedObjectRefs?: Record<string, unknown>[] | null;
  mergeReason?: string | null;
  matchedFeatures?: string[];
  aliasPolicy?: "preserve_all_aliases" | "manual" | null;
  relationshipPolicy?:
    | "preserve_all_relationships"
    | "manual_review_required"
    | null;
  evidencePolicy?: "preserve_all_evidence" | null;
  visibility: {
    visibility: string;
    revealState?: string;
    visibilityNote?: string | null;
  };
  graphScopes: string[];
  provenancePreview: {
    origin: "human_authored";
    authoringSurface: "memory_ingest_graph_authoring";
    sourceGraphId?: string | null;
    sourceArtifactPath?: string | null;
    operatorNote?: string | null;
  };
}

export interface GraphObjectAuthoringPrepareRequest {
  documentSource?: {documentId:string;revision:number;contentSha256:string};
  campaignId: string;
  campaignRel?: string | null;
  sessionId?: string | null;
  worldId?: string | null;
  sourceRunId?: string | null;
  recapArtifactId?: string | null;
  sourceGraphId?: string | null;
  sourceProjectionId?: string | null;
  proposals: GraphObjectAuthoringProposalPayload[];
  operatorNote?: string | null;
}

export interface AuthoredGraphAssertionPreview {
  assertion_id: string;
  assertion_kind: "object" | "link_existing" | "relationship";
  operation: string;
  local_proposal_id: string;
  summary: string;
}

export interface GraphAuthoringOverlaySummary {
  existing_assertion_count: number;
  proposed_assertion_count: number;
  total_assertion_count: number;
  object_count: number;
  link_existing_count: number;
  relationship_count: number;
  merge_objects_count: number;
}

export interface GraphObjectAuthoringPrepareResponse {
  prepared: boolean;
  campaign_id: string;
  overlay_path: string | null;
  event_log_path: string | null;
  current_overlay_token: string | null;
  proposed_assertions_digest: string;
  confirm_token: string;
  assertion_count: number;
  event_count: number;
  assertions_preview: AuthoredGraphAssertionPreview[];
  overlay_summary: GraphAuthoringOverlaySummary;
  diagnostics: GraphAuthoringDiagnostic[];
  no_mutation_guarantees: string[];
  world_id?: string | null;
  expected_parent_revision_id?: string | null;
  source_artifact_id?: string | null;
  source_revision_id?: string | null;
  authority_operation_id?: string | null;
  contribution_digest?: string | null;
  expressibility?: "EXPRESSIBLE" | "INEXPRESSIBLE";
  expires_at?: string | null;
  actor?: string | null;
}

export interface GraphObjectAuthoringCommitRequest {
  documentSource?: {documentId:string;revision:number;contentSha256:string};
  campaignId: string;
  campaignRel?: string | null;
  sessionId?: string | null;
  worldId?: string | null;
  sourceRunId?: string | null;
  recapArtifactId?: string | null;
  sourceGraphId?: string | null;
  sourceProjectionId?: string | null;
  proposals: GraphObjectAuthoringProposalPayload[];
  confirmToken: string;
  currentOverlayToken?: string | null;
  operatorNote?: string | null;
  previewUnionStorePath?: string | null;
  mergeIntoUnion?: boolean | null;
}

export type UnionStoreMaterializationReason =
  | "no_preview_union_store_selected"
  | "no_actionable_merge_assertions"
  | "materialized"
  | "materialization_failed"
  | "event_log_failed";

export interface GraphObjectAuthoringUnionStoreMaterializationSummary {
  attempted: boolean;
  applied: boolean;
  reason: UnionStoreMaterializationReason;
  union_store_path?: string | null;
  backup_path?: string | null;
  applied_assertion_ids: string[];
  redirects_added: number;
  edges_rewired: number;
  survivor_nodes_updated: number;
  diagnostics: GraphAuthoringDiagnostic[];
}

export interface GraphObjectAuthoringCommitResponse {
  committed: boolean;
  campaign_id: string;
  overlay_path?: string | null;
  event_log_path?: string | null;
  backup_path?: string | null;
  assertion_count: number;
  event_count: number;
  new_overlay_token?: string | null;
  diagnostics: GraphAuthoringDiagnostic[];
  no_mutation_guarantees: string[];
  union_store_materialization?: GraphObjectAuthoringUnionStoreMaterializationSummary | null;
  created_node_ids?: Record<string, string>;
  committed_proposal_ids?: string[];
  world_id?: string | null;
  parent_revision_id?: string | null;
  published_revision_id?: string | null;
  operation_id?: string | null;
  result?: string | null;
  idempotency_status?: string | null;
  audit_status?: "recorded" | "degraded" | "skipped" | null;
}

// --- Extract → World Graph promote (PR011A2) ---

export type ExtractPromotionReviewItemKind = "object" | "relationship" | "attribute" | "alias";
export type ExtractPromotionReviewItemAction = "create" | "connect_existing" | "update";

export interface ExtractPromotionReviewItem {
  assertionId: string;
  kind: ExtractPromotionReviewItemKind;
  label: string;
  action: ExtractPromotionReviewItemAction;
  identityOutcome: string;
  summary: string;
  evidenceSummary?: string | null;
  warnings: string[];
  selectable: boolean;
  selectedByDefault: boolean;
  /** Newly created endpoint assertions that must stay selected with this item. */
  dependsOnAssertionIds?: string[];
  /** Contribution slice that produced this row (multi-contribution prepare). */
  contributionSliceId?: string;
  /** Slice-qualified selector posted to confirm; keys selection state. */
  sliceQualifiedId: string;
  /** Slice-qualified endpoint dependencies for relationship cascade. */
  dependsOnSliceQualifiedIds?: string[];
  /** Dual-contribution badge: registry standing vs recap extraction. */
  provenance?: "standing_context" | "source_extraction" | null;
}

export interface ExtractPromoteReviewSummary {
  newObjectCount: number;
  connectExistingCount: number;
  relationshipCount: number;
  unresolvedMentionCount: number;
  rejectedAssertionCount: number;
  standingAcceptedProposalsCount?: number | null;
}

export interface ExactRunReviewEvidence {
  sourceArtifactId: string;
  sourceSpanRefId: string;
  paragraphText: string;
  anchorQuotes: string[];
  invalidAnchorQuotes?: string[];
  startLine?: number | null;
  endLine?: number | null;
}

export interface ExactRunReviewAssertion {
  nodeType?: string | null;
  contributionKind?: string | null;
  relationshipType?: string | null;
  fromCandidateNodeId?: string | null;
  toCandidateNodeId?: string | null;
  assertionId: string;
  kind: "object" | "relationship";
  label: string;
  summary: string;
  evidence: ExactRunReviewEvidence[];
}

export type FirstWorldGraphState =
  | "uninitialized"
  | "initialized"
  | "unreadable"
  | "unmanaged";

export interface ExactRunReviewPackage {
  schema: "dmb_extract_promote_exact_run_review_v1";
  runId: string;
  derivedFromRunId?: string | null;
  sourceDomain: string;
  sourceArtifactId: string;
  sourceRevisionId: string;
  campaignId?: string | null;
  sessionId?: string | null;
  sourceProse: string;
  assertions: ExactRunReviewAssertion[];
  inspectionStatus?: "ready" | "blocked" | "invalid_evidence";
  reviewAuthority?: "manual" | "automatic" | "unavailable" | null;
  invalidEvidenceCount?: number;
  diagnostics: string[];
  /** False for worldbuilding_draft inspect-only runs (BLD-07 narrowed). */
  promotable?: boolean;
  promotableReason?: string | null;
  /** Target world for first-world publish (exact SourceArtifact lineage). */
  worldId?: string | null;
  worldState?: FirstWorldGraphState | null;
  firstWorldPublishEligible?: boolean;
  firstWorldPublishReason?: string | null;
}

export interface ExactRunEvidenceQuoteCorrection {
  assertionId: string;
  evidenceIndex: number;
  sourceSpanRefId: string;
  quoteIndex: number;
  originalQuote: string;
  replacementQuote: string;
}

export interface WorldbuildingEvidenceRefCorrection {
  assertionId: string;
  evidenceIndex: number;
  expectedRefSha256: string;
  parts: {sourceSpanRefId: string; quoteAssignments: {originalQuoteIndex: number; replacementQuote: string}[]}[];
}
export interface WorldbuildingFrozenSpanCatalog {
  schema: "dmb_worldbuilding_frozen_span_catalog_v1";
  parentRunId: string; parentRevision: number; parentStatus: "reviewable";
  worldId: string; sourceArtifactId: string; sourceSha256: string;
  spanIndexSha256: string; parentCandidateSha256: string;
  spans: {sourceSpanRefId: string; startLine: number; endLine: number; paragraphText: string}[];
  evidenceRefs: {assertionId: string; evidenceIndex: number; refSha256: string}[];
}
export interface WorldbuildingEvidenceCorrectionRequest {
  schema: "dmb_worldbuilding_evidence_correction_request_v2";
  parentRunId: string; expectedParentRevision: number; expectedParentStatus: "reviewable";
  worldId: string; sourceArtifactId: string; sourceSha256: string;
  spanIndexSha256: string; parentCandidateSha256: string;
  corrections: WorldbuildingEvidenceRefCorrection[];
}

export interface ExactRunEvidenceCorrectionResponse {
  schema: "dmb_exact_run_evidence_correction_response_v1";
  runId: string;
  parentRunId: string;
  parentCandidateSha256: string;
  candidateSha256: string;
  correctionDigest: string;
  status: "reviewable";
}

export interface RecapEvidenceCorrectionResponse extends Omit<ExactRunEvidenceCorrectionResponse, "schema"> {
  schema: "dmb_recap_evidence_correction_response_v1";
  semanticState: "held" | "accepted" | "rejected";
  semanticBasisSha256: string;
}

export type FirstWorldDecision = "create_new" | "reject" | "accept";

export interface FirstWorldDisposition {
  assertionId: string;
  decision: FirstWorldDecision;
}

export interface FirstWorldGraphPlanSummary {
  createNewNodeCount: number;
  acceptedEdgeCount: number;
  rejectedCandidateCount: number;
  acceptedAssertionCount: number;
}

export interface FirstWorldGraphPlan {
  schema: "dmb_first_world_graph_plan_v3";
  sourceEvidenceSha256: string;
  planId: string;
  planDigest: string;
  decisionDigest: string;
  worldId: string;
  nativeTarget: {nativeWorldId: string; provisioningId: string; bindingVersion: number};
  runId: string;
  sourceArtifactId: string;
  sourceRevisionId: string;
  workspaceDocumentId: string;
  workspaceDocumentRevision: string;
  campaignScope?: string | null;
  sessionScope?: null;
  extractionProfile: "worldbuilding_shepherds_flock_v0@0.1";
  acceptedAssertionIds: string[];
  rejectedAssertionIds: string[];
  contributionId: string;
  contributionPayloadSha256: string;
  reviewedEffect: Record<string, unknown>;
  summary: FirstWorldGraphPlanSummary;
  confirmable: boolean;
  diagnostics: string[];
}

export interface ExtractPromotePrepareRequest {
  schema: "dmb_extract_promote_prepare_request_v2";
  runId: string;
  managedWorldId: string;
  nodeIds?: string[] | null;
}

export interface ExtractPromotePrepareResponse {
  schema: "dmb_extract_promote_prepare_v1";
  proposalId: string;
  proposalDigest: string;
  parentRevisionId: string;
  worldId: string;
  acceptedProposalsCount: number;
  unresolvedMentionsCount: number;
  rejectedAssertionsCount: number;
  reviewPackage: Record<string, unknown>;
  reviewItems: ExtractPromotionReviewItem[];
  reviewSummary: ExtractPromoteReviewSummary;
  runId?: string | null;
  campaignId?: string | null;
  sessionId?: string | null;
}

export interface ExtractPromoteConfirmRequest {
  schema: "dmb_extract_promote_confirm_request_v2";
  reviewPackage: Record<string, unknown>;
  assertionIds: string[];
}

export interface ExtractPromoteConfirmReceipt {
  schema: "dmb_extract_promote_confirm_v2";
  outcome: "committed" | "already_applied" | "published_audit_degraded";
  worldId: string;
  proposalId: string;
  proposalDigest: string;
  parentRevisionId: string;
  committedRevisionId: string;
  headAdvanced: boolean;
  selectedAssertionIds: string[];
  acceptedAssertionIds: string[];
  affectedObjectIds: string[];
  appliedAssertionCount: number;
  auditStatus: "ok" | "degraded";
  warnings: string[];
}

export interface ExtractPromoteErrorBody {
  schema?: "dmb_extract_promote_error_v1";
  code?: string;
  message?: string;
  statusCode?: number;
  diagnostics?: Array<{ code: string; message: string; severity?: string }>;
  failureResult?: Record<string, unknown> | null;
}

export interface EditedWorkingCopyLineageV1 {
  draft_id: string;
  source_draft_version: number;
  editor_state_revision: string;
  source_definition_digest: string;
}

export interface CandidateOriginLineageV1 {
  source_candidate_id: string;
  source_candidate_request_id: string;
  draft_id: string;
  source_generated_from_draft_version: number;
  source_definition_digest: string;
}

export interface AcceptedRevisionLineageV1 {
  provider: "dungeonmind";
  statblock_id: string;
  revision_id: string;
  contract: string;
  contract_version: string;
  definition_digest: string;
}

export type CandidateLineageV1 =
  | {
      schema: "dmb_candidate_lineage_v1";
      revise_request_id: string;
      source_origin_kind: "edited_working_copy";
      instruction_options_digest: string;
      created_at: string;
      edited_working_copy: EditedWorkingCopyLineageV1;
      candidate?: never;
      accepted_revision?: never;
    }
  | {
      schema: "dmb_candidate_lineage_v1";
      revise_request_id: string;
      source_origin_kind: "candidate";
      instruction_options_digest: string;
      created_at: string;
      candidate: CandidateOriginLineageV1;
      edited_working_copy?: never;
      accepted_revision?: never;
    }
  | {
      schema: "dmb_candidate_lineage_v1";
      revise_request_id: string;
      source_origin_kind: "accepted_revision";
      instruction_options_digest: string;
      created_at: string;
      accepted_revision: AcceptedRevisionLineageV1;
      edited_working_copy?: never;
      candidate?: never;
    };

export interface ThreatDraftCandidateRefV1 {
  candidate_id: string;
  generated_from_draft_version: number;
  request_id: string;
  created_at: string;
  expires_at?: string | null;
  status: "active" | "superseded" | "rejected" | "expired" | "accepted_source";
  lineage?: CandidateLineageV1 | null;
}

export interface AcceptedMechanicsRefV1 {
  provider: "dungeonmind";
  statblock_id: string;
  revision_id: string;
  contract: string;
  contract_version: string;
  definition_digest: string;
  accepted_from_candidate_id?: string | null;
  /** Required by server AcceptedMechanicsRefV1 (draft version at acceptance). */
  accepted_from_draft_version: number;
  accepted_at: string;
}

/** Mirrors `CreateThreatDraftRequest` / nested models in live_control_server threat_draft. */
export interface ThreatDraftRulesetRefV1 {
  system: string;
  edition: string;
  house_ruleset_id?: string | null;
}

export interface ThreatDraftGenerationIntentV1 {
  ruleset: ThreatDraftRulesetRefV1 | null;
  target_cr?: string | null;
  complexity?: string | null;
  must_include: string[];
  must_avoid: string[];
}

export interface ThreatDraftEncounterContextV1 {
  party_level?: number | null;
  party_size?: number | null;
  terrain_notes: string[];
}

export interface ThreatDraftGraphContextSnapshotV1 {
  /** Null/omitted for freestanding drafts; generation does not require a graph head. */
  graph_revision_id: string | null;
  selected_node_ids: string[];
  admitted_source_anchor_ids: string[];
}

/** Bootstrap lifecycle states from `WorldGraphBootstrapStatusResponse`. */
export interface ThreatDraftFocusV1 {
  session?: number | null;
  prep_label?: string | null;
}

export interface CreateThreatDraftRequestV1 {
  world_id: string;
  campaign_id: string;
  focus?: ThreatDraftFocusV1 | null;
  name: string;
  slug_hint?: string | null;
  description: string;
  threat_kind: string;
  intended_roles: string[];
  tags: string[];
  generation_intent: ThreatDraftGenerationIntentV1;
  encounter_context: ThreatDraftEncounterContextV1;
  graph_context_snapshot: ThreatDraftGraphContextSnapshotV1;
  created_by: string;
}

/** Full ThreatDraft read shape for Workbench revise/history (SBW06c). */
export interface ThreatDraftV1 {
  schema: "dmb_threat_draft_v1";
  draft_id: string;
  version: number;
  world_id: string;
  campaign_id: string;
  focus?: ThreatDraftFocusV1 | null;
  name: string;
  slug_hint?: string | null;
  description: string;
  threat_kind: string;
  intended_roles: string[];
  tags: string[];
  generation_intent: ThreatDraftGenerationIntentV1;
  encounter_context: ThreatDraftEncounterContextV1;
  graph_context_snapshot: ThreatDraftGraphContextSnapshotV1;
  candidate_refs: ThreatDraftCandidateRefV1[];
  accepted_mechanics_ref?: AcceptedMechanicsRefV1 | null;
  workflow_state: "drafting" | "candidate_ready" | "mechanics_saved";
  created_by: string;
  created_at: string;
  updated_at: string;
}

/** Explicit managed-World branch; legacy campaign records are never upgraded. */
export interface ThreatDraftV2 extends Omit<ThreatDraftV1, "schema" | "campaign_id"> {
  schema: "dmb_threat_draft_v2";
  scope_mode: "world";
  campaign_id: null;
}

export type ThreatDraft = ThreatDraftV1 | ThreatDraftV2;

export interface CreateWorldThreatDraftRequest extends Omit<CreateThreatDraftRequestV1, "campaign_id"> {
  scope_mode: "world";
  campaign_id: null;
}

export type CreateThreatDraftRequest = CreateThreatDraftRequestV1 | CreateWorldThreatDraftRequest;

export type ReviseOperationStatus =
  | "claimed"
  | "dispatched_unknown"
  | "candidate_received"
  | "cache_stored_ref_pending"
  | "reconciled"
  | "terminal_failure";

export type ReviseResultLabel =
  | "revise_claimed"
  | "dispatched_unknown"
  | "candidate_received"
  | "cache_stored_ref_pending"
  | "reconciled"
  | "revise_busy"
  | "revise_history_full"
  | "revise_input_conflict"
  | "revise_integrity_conflict"
  | "revise_blocked"
  | "revise_draft_unavailable"
  | "terminal_failure";

export interface ReviseCandidateFromEditedDefinitionRequestV1 {
  request_id: string;
  expected_draft_version: number;
  editor_state_revision: string;
  source_definition: StatblockDefinitionV1_Input;
  revision_instructions: string[];
  preserve_element_keys: boolean;
  ruleset: ThreatDraftRulesetRefV1;
  actor?: string | null;
  intent?: {
    target_cr?: string | null;
    roles?: string[];
    complexity?: string | null;
    must_include?: string[];
    must_avoid?: string[];
  } | null;
  context?: ThreatDraftEncounterContextV1 | null;
  source?: { name_hint: string; description: string; description_digest?: string | null } | null;
}

export interface ReviseCandidateFromEditedDefinitionResponseV1 {
  schema: "dmb_revise_candidate_from_edited_definition_response_v1";
  result: ReviseResultLabel;
  request_id: string;
  operation_status?: ReviseOperationStatus | null;
  candidate_id?: string | null;
  request_digest: string;
  source_definition_digest: string;
  instruction_options_digest: string;
  message?: string | null;
  failure_category?: string | null;
  http_status?: number | null;
}

export interface GenerateThreatDraftCandidateRequestV1 {
  expected_draft_version: number;
  client_request_id?: string | null;
}

export interface TerminalGenerationDispositionV1 {
  status: "terminal_failure" | "terminal_expired";
  draft_id: string;
  source_draft_version: number;
  request_id: string;
  request_digest: string;
  scope_mode: "world" | "campaign";
  world_id: string;
  campaign_id: string | null;
}

export interface GenerateThreatDraftCandidateResponseV1 {
  schema: "dmb_generate_threat_draft_candidate_response_v1";
  draft_id: string;
  generated_from_draft_version: number;
  request_id: string;
  outcome: "success" | "failure";
  candidate_ref?: ThreatDraftCandidateRefV1 | null;
  candidate?: GeneratedStatblockCandidateV1 | null;
  failure_category?: string | null;
  failure_message?: string | null;
  terminal_disposition?: TerminalGenerationDispositionV1 | null;
  cache_status?:
    | "stored"
    | "missing"
    | "partial_cache"
    | "partial_ref"
    | "partial_reconciliation"
    | "partial_both"
    | "reconciled"
    | null;
  persistence_failures?: Array<{
    component: "cache" | "candidate_ref" | "reconciliation";
    category: string;
    message: string;
  }>;
}

export interface ReadStatblockCandidateResponseV1 {
  schema: "dmb_statblock_candidate_read_v1";
  candidate_id: string;
  status: "active" | "expired" | "unavailable" | "missing";
  candidate?: GeneratedStatblockCandidateV1 | null;
  failure_category?: string | null;
  failure_message?: string | null;
  source_draft_id?: string | null;
  source_draft_version?: number | null;
  source_draft_name?: string | null;
}

/** Buddy envelope for SBW05a `/statblock-definitions:validate` (browser → Buddy). */
export interface ValidateDefinitionBuddyRequestV1 {
  definition: StatblockDefinitionV1_Input;
}

export interface ValidateDefinitionBuddyResponseV1 {
  schema: "dmb_statblock_definition_validation_v1";
  outcome: "success" | "failure";
  definition_digest?: string | null;
  validation_receipt?: ValidationReceiptV1 | null;
  failure_category?: string | null;
  failure_message?: string | null;
}

/** SBW07b/c: accept validated mechanics onto a ThreatDraft (Server create + draft attach). */
export type AcceptanceAuthorityState =
  | "dispatched_unknown"
  | "server_committed"
  | "reconciled"
  | "terminal_failure";

export type AcceptanceDraftRefState = "missing" | "attached" | "failed" | "conflicted";

export type AcceptanceResultLabel =
  | "acceptance_blocked"
  | "acceptance_busy"
  | "acceptance_history_full"
  | "acceptance_input_conflict"
  | "acceptance_draft_unavailable"
  | "dispatched_unknown"
  | "server_committed_reference_pending"
  | "mechanics_saved"
  | "accepted_ref_conflict"
  | "terminal_failure";

export interface MechanicsLocatorV1 {
  provider: "dungeonmind";
  statblock_id: string;
  revision_id: string;
  contract: string;
  contract_version: string;
  definition_digest: string;
}

export interface AcceptThreatDraftMechanicsRequestV1 {
  operation_id: string;
  expected_draft_version: number;
  definition: StatblockDefinitionV1_Input;
  validation_receipt: ValidationReceiptV1;
  validation_definition_digest: string;
  source_candidate_id?: string | null;
  change_summary: string;
  actor?: string | null;
  accepted_through?: Record<string, unknown> | null;
}

export interface AcceptThreatDraftMechanicsResponseV1 {
  schema: "dmb_accept_threat_draft_mechanics_response_v1";
  draft_id: string;
  operation_id: string;
  result_label: AcceptanceResultLabel;
  authority_state?: AcceptanceAuthorityState | null;
  draft_ref?: AcceptanceDraftRefState | null;
  workflow_state?: "drafting" | "candidate_ready" | "mechanics_saved" | null;
  locator?: MechanicsLocatorV1 | null;
  terminal_code?: string | null;
  failure_category?: string | null;
  http_status?: number | null;
  message?: string | null;
}

export interface AcceptanceOperationV1 {
  schema: "dmb_statblock_acceptance_operation_v1";
  operation_id: string;
  idempotency_key: string;
  create_request_digest: string;
  request_body: Record<string, unknown>;
  source_draft_id: string;
  source_draft_version: number;
  source_candidate_id?: string | null;
  validation_receipt_digest: string;
  authority_state: AcceptanceAuthorityState;
  locator?: MechanicsLocatorV1 | null;
  materialization: { draft_ref: AcceptanceDraftRefState };
  terminal_code?: string | null;
  failure_category?: string | null;
  http_status?: number | null;
  terminal_details?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface ReadAcceptanceOperationResponseV1 {
  schema: "dmb_read_acceptance_operation_response_v1";
  draft_id: string;
  operation?: AcceptanceOperationV1 | null;
  result_label?: AcceptanceResultLabel | null;
}

export interface StatblockIntegrationReadinessV1 {
  schema: "dmb_statblock_integration_readiness_v1";
  configured: boolean;
  available: boolean;
  downstream_status: string;
  contract?: string | null;
  contract_version?: string | null;
  capabilities: string[];
  diagnostics: string[];
}

/** SBW10a exact Threat query/hydration (frontend transport). */
export type ThreatQueryHydrationResultLabel =
  | "threat_query_hydration_ok"
  | "threat_query_hydration_partial"
  | "threat_query_hydration_empty"
  | "threat_query_hydration_unavailable"
  | "threat_query_hydration_not_found"
  | "threat_query_hydration_integrity_failure";

export type ThreatBindingHydrationStatus =
  | "available"
  | "unavailable"
  | "exact_revision_missing"
  | "integrity_failure"
  | "not_requested";

export type ThreatMechanicsDisposition =
  | "no_binding"
  | "hydrated"
  | "partial"
  | "unavailable"
  | "integrity_failure"
  | "not_requested";

export interface ThreatQueryHydrationRequestV1 {
  schema: "dmb_threat_query_hydration_request_v1";
  worldId: string;
  campaignId: string | null;
  scopeMode: "campaign" | "world";
  revisionPin: string;
  expectedNativeWorldId?: string;
  expectedBindingVersion?: number;
  queryText: string;
  focusNodeIds?: string[];
  relationshipPredicates?: string[];
  maxHits?: number;
  includeMechanics?: boolean;
}

export interface ThreatStatblockBindingV1 {
  schema: "dmb_threat_statblock_binding_v1";
  bindingId: string;
  provider: "dungeonmind";
  statblockId: string;
  revisionId: string;
  contract: "dungeonmind.dungeonbuddy-statblocks";
  contractVersion: "1.0.0";
  definitionDigest: string;
  role: "primary" | "alternate" | "phase" | "encounter_variant" | "template";
  phaseKey: string | null;
  variantLabel: string | null;
}

export interface WorldObjectStatblockBindingV1 {
  schema: "dmb_world_object_statblock_binding_v1";
  bindingId: string;
  worldObjectKind: "threat" | "npc";
  provider: "dungeonmind";
  statblockId: string;
  revisionId: string;
  contract: "dungeonmind.dungeonbuddy-statblocks";
  contractVersion: "1.0.0";
  definitionDigest: string;
  role: "primary" | "alternate" | "phase" | "encounter_variant" | "template";
  phaseKey: string | null;
  variantLabel: string | null;
}

export interface WorldGraphProjectionRelationshipView {
  edgeId: string;
  sourceNodeId: string;
  targetNodeId: string;
  predicate: string;
  label: string;
  direction: WorldGraphRelationshipDirection;
  sessionIds: string[];
  sourceDomains: string[];
  visibility?: string | null;
  campaignScope?: string | null;
  epistemicKind?: string | null;
  evidenceRefIds: string[];
  sourceArtifactIds: string[];
  activeContributionIds: string[];
  threatStatblockBinding?: Record<string, unknown> | null;
  statblockBinding?: Record<string, unknown> | null;
}

export interface ThreatBindingHydrationV1 {
  relationshipEdgeId: string;
  bindingId: string | null;
  bindingRole: string | null;
  threatNodeId: string;
  resourceNodeId: string | null;
  provider: "dungeonmind";
  statblockId: string | null;
  revisionId: string | null;
  definitionDigest: string | null;
  hydrationStatus: ThreatBindingHydrationStatus;
  binding: ThreatStatblockBindingV1 | null;
  revision: StatblockRevisionResourceV1 | null;
  message: string | null;
}

export interface ThreatQueryHydrationHitV1 {
  threat: WorldGraphProjectionNodeView;
  matchReasons: string[];
  relationships: WorldGraphProjectionRelationshipView[];
  bindings: ThreatBindingHydrationV1[];
  mechanicsDisposition: ThreatMechanicsDisposition;
}

export interface ThreatQueryHydrationResponseV1 {
  schema: "dmb_threat_query_hydration_response_v1";
  worldId: string;
  campaignId: string | null;
  scopeMode: "campaign" | "world";
  revisionId: string;
  queryText: string;
  resultLabel: ThreatQueryHydrationResultLabel;
  hits: ThreatQueryHydrationHitV1[];
  diagnostics: string[];
  message: string | null;
}

export interface ThreatQueryHydrationErrorV1 {
  schema: "dmb_threat_query_hydration_error_v1";
  resultLabel: ThreatQueryHydrationResultLabel;
  message?: string | null;
}

/** SBW09a–c2b: Threat publication operation / identity / proposal / commit envelopes. */

export type ThreatPublicationStaleReason =
  | "draft_version_changed"
  | "source_digest_changed"
  | "accepted_mechanics_changed"
  | "world_or_campaign_changed"
  | "graph_parent_changed";

export type ThreatPublicationOperationState =
  | "ready"
  | "stale"
  | "cancelled"
  | "superseded";

export type ThreatPublicationResultLabel =
  | "publication_ready"
  | "publication_stale"
  | "publication_cancelled"
  | "publication_superseded"
  | "publication_busy"
  | "publication_input_conflict"
  | "publication_parent_mismatch"
  | "publication_source_mismatch"
  | "publication_history_full"
  | "publication_not_found"
  | "publication_draft_unavailable"
  | "publication_graph_unavailable"
  | "publication_storage_unavailable"
  | "publication_integrity_failure"
  | "publication_invalid_state";

export interface ThreatPublicationSourceSnapshotV1 {
  schema: "dmb_threat_publication_source_v1";
  draft_id: string;
  draft_version: number;
  world_id: string;
  campaign_id: string;
  focus?: ThreatDraftFocusV1 | null;
  name: string;
  slug_hint?: string | null;
  description: string;
  threat_kind: string;
  intended_roles: string[];
  tags: string[];
  generation_intent: ThreatDraftGenerationIntentV1;
  encounter_context: ThreatDraftEncounterContextV1;
  graph_context_snapshot: ThreatDraftGraphContextSnapshotV1;
  accepted_mechanics_ref: AcceptedMechanicsRefV1;
}

export interface BeginThreatPublicationOperationRequestV1 {
  schema: "dmb_begin_threat_publication_operation_request_v1";
  operation_id: string;
  expected_draft_version: number;
  expected_parent_revision_id: string;
  actor: string;
  operator_note?: string | null;
}

export interface CancelThreatPublicationOperationRequestV1 {
  schema: "dmb_cancel_threat_publication_operation_request_v1";
  actor: string;
  note?: string | null;
}

export interface RetryThreatPublicationOperationRequestV1 {
  schema: "dmb_retry_threat_publication_operation_request_v1";
  new_operation_id: string;
  expected_parent_revision_id: string;
  actor: string;
  operator_note?: string | null;
}

export interface ThreatPublicationOperationV1 {
  schema: "dmb_threat_publication_operation_v1";
  operation_id: string;
  request_digest: string;
  source_snapshot: ThreatPublicationSourceSnapshotV1;
  source_digest: string;
  expected_parent_revision_id: string;
  state: ThreatPublicationOperationState;
  stale_reasons: ThreatPublicationStaleReason[];
  supersedes_operation_id?: string | null;
  superseded_by_operation_id?: string | null;
  cancelled_by?: string | null;
  cancellation_note?: string | null;
  operator_note?: string | null;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface ThreatPublicationOperationResponseV1 {
  schema: "dmb_threat_publication_operation_response_v1";
  draft_id: string;
  result_label: ThreatPublicationResultLabel;
  operation?: ThreatPublicationOperationV1 | null;
  message?: string | null;
}

export type ThreatIdentityDecision = "create_new" | "connect_existing" | "refuse";

export type ThreatIdentityResolutionState = "active" | "superseded";

export type ThreatPublicationIdentityResultLabel =
  | "publication_identity_candidates_ready"
  | "publication_identity_created_new"
  | "publication_identity_connected_existing"
  | "publication_identity_refused"
  | "publication_identity_superseded"
  | "publication_identity_operation_not_ready"
  | "publication_identity_candidate_overflow"
  | "publication_identity_candidate_set_changed"
  | "publication_identity_review_required"
  | "publication_identity_target_not_found"
  | "publication_identity_target_invalid"
  | "publication_identity_new_id_collision"
  | "publication_identity_busy"
  | "publication_identity_input_conflict"
  | "publication_identity_history_full"
  | "publication_identity_not_found"
  | "publication_identity_graph_unavailable"
  | "publication_identity_storage_unavailable"
  | "publication_identity_integrity_failure";

export interface PrepareThreatIdentityCandidatesRequestV1 {
  schema: "dmb_prepare_threat_identity_candidates_request_v1";
  query_text?: string | null;
}

export interface ThreatIdentityCandidateV1 {
  node_id: string;
  label: string;
  kind: string;
  role: string;
  aliases: string[];
  campaign_scope?: string | null;
  summary?: string | null;
  source_domains: string[];
  binding_ids: string[];
  has_exact_accepted_binding: boolean;
  match_score: number;
  match_reasons: string[];
  exact_name_collision: boolean;
}

export interface ThreatIdentityCandidateSetV1 {
  schema: "dmb_threat_identity_candidate_set_v1";
  draft_id: string;
  operation_id: string;
  source_digest: string;
  expected_parent_revision_id: string;
  matching_profile: "dmb_threat_identity_match_v1";
  candidate_query: string;
  eligible_threat_count: number;
  exact_collision_count: number;
  truncated: boolean;
  candidates: ThreatIdentityCandidateV1[];
  candidate_set_digest: string;
}

export interface CreateThreatIdentityResolutionRequestV1 {
  schema: "dmb_create_threat_identity_resolution_request_v1";
  resolution_id: string;
  matching_profile: "dmb_threat_identity_match_v1";
  candidate_query: string;
  candidate_set_digest: string;
  decision: ThreatIdentityDecision;
  target_node_id?: string | null;
  rejected_candidate_node_ids: string[];
  actor: string;
  reason: string;
  supersedes_resolution_id?: string | null;
}

export interface ThreatPublicationIdentityResolutionV1 {
  schema: "dmb_threat_publication_identity_resolution_v1";
  resolution_id: string;
  draft_id: string;
  operation_id: string;
  source_digest: string;
  expected_parent_revision_id: string;
  matching_profile: "dmb_threat_identity_match_v1";
  candidate_query: string;
  candidate_set: ThreatIdentityCandidateSetV1;
  candidate_set_digest: string;
  request_digest: string;
  decision: ThreatIdentityDecision;
  selected_target?: ThreatIdentityCandidateV1 | null;
  created_node_id?: string | null;
  rejected_candidate_node_ids: string[];
  actor: string;
  reason: string;
  state: ThreatIdentityResolutionState;
  supersedes_resolution_id?: string | null;
  superseded_by_resolution_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ThreatPublicationIdentityResponseV1 {
  schema: "dmb_threat_publication_identity_response_v1";
  draft_id: string;
  operation_id: string;
  result_label: ThreatPublicationIdentityResultLabel;
  candidate_set?: ThreatIdentityCandidateSetV1 | null;
  resolution?: ThreatPublicationIdentityResolutionV1 | null;
  predecessor_state?: ThreatPublicationOperationState | null;
  /** Null means no current freshness observation was made. */
  predecessor_usable: boolean | null;
  message?: string | null;
}

export type ThreatPublicationProposalDecision = "create_new" | "connect_existing";

export type ThreatPublicationProposalState = "active" | "superseded";

export type ThreatPublicationProposalResultLabel =
  | "publication_proposal_ready"
  | "publication_proposal_superseded"
  | "publication_proposal_identity_refused"
  | "publication_proposal_operation_not_ready"
  | "publication_proposal_resolution_not_active"
  | "publication_proposal_predecessor_mismatch"
  | "publication_proposal_parent_mismatch"
  | "publication_proposal_typed_collision"
  | "publication_proposal_busy"
  | "publication_proposal_input_conflict"
  | "publication_proposal_history_full"
  | "publication_proposal_not_found"
  | "publication_proposal_graph_unavailable"
  | "publication_proposal_storage_unavailable"
  | "publication_proposal_integrity_failure";

export interface PrepareThreatPublicationProposalRequestV1 {
  schema: "dmb_prepare_threat_publication_proposal_request_v1";
  proposal_id: string;
  actor: string;
  operator_note?: string | null;
  supersedes_proposal_id?: string | null;
}

export interface ThreatPublicationEffectSummaryV1 {
  decision: ThreatPublicationProposalDecision;
  threat_node_id: string;
  external_resource_node_id: string;
  binding_edge_id: string;
  accepted_assertion_count: number;
  authored_field_assertion_count: number;
}

export interface ThreatPublicationProposalV1 {
  schema: "dmb_threat_publication_proposal_v1";
  proposal_id: string;
  request_digest: string;
  draft_id: string;
  operation_id: string;
  resolution_id: string;
  source_digest: string;
  resolution_request_digest: string;
  candidate_set_digest: string;
  expected_parent_revision_id: string;
  decision: ThreatPublicationProposalDecision;
  threat_node_id: string;
  sealed_proposal_id: string;
  sealed_proposal_digest: string;
  sealed_proposal_version: number;
  sealed_proposal: Record<string, unknown>;
  expected_contribution_id: string;
  accepted_assertion_ids: string[];
  effect_summary: ThreatPublicationEffectSummaryV1;
  state: ThreatPublicationProposalState;
  supersedes_proposal_id?: string | null;
  superseded_by_proposal_id?: string | null;
  created_by: string;
  operator_note?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ThreatPublicationProposalResponseV1 {
  schema: "dmb_threat_publication_proposal_response_v1";
  draft_id: string;
  operation_id: string;
  resolution_id: string | null;
  result_label: ThreatPublicationProposalResultLabel;
  proposal?: ThreatPublicationProposalV1 | null;
  message?: string | null;
}

export type ThreatPublicationCommitDecision = "create_new" | "connect_existing";

export type ThreatPublicationCommitState =
  | "committing"
  | "uncommitted"
  | "ambiguous"
  | "committed_unverified"
  | "committed_verified";

export type ThreatPublicationVerificationStatus =
  | "not_started"
  | "passed"
  | "degraded"
  | "failed";

export type ThreatPublicationMergeAttemptCount = 1 | 2;

export type ThreatPublicationCommitResultLabel =
  | "publication_commit_verified"
  | "publication_commit_committed_unverified"
  | "publication_commit_recovery_pending"
  | "publication_commit_uncommitted"
  | "publication_commit_outcome_ambiguous"
  | "publication_commit_proposal_not_active"
  | "publication_commit_proposal_incompatible"
  | "publication_commit_operation_not_ready"
  | "publication_commit_resolution_not_active"
  | "publication_commit_predecessor_mismatch"
  | "publication_commit_parent_mismatch"
  | "publication_commit_busy"
  | "publication_commit_input_conflict"
  | "publication_commit_not_found"
  | "publication_commit_graph_unavailable"
  | "publication_commit_storage_unavailable"
  | "publication_commit_integrity_failure";

export interface ConfirmThreatPublicationRequestV1 {
  schema: "dmb_confirm_threat_publication_request_v1";
  commit_id: string;
  sealed_proposal_digest: string;
  expected_parent_revision_id: string;
  actor: string;
  operator_note?: string | null;
}

export interface ThreatPublicationCommitV1 {
  schema: "dmb_threat_publication_commit_v1";
  commit_id: string;
  request_digest: string;
  draft_id: string;
  operation_id: string;
  proposal_id: string;
  proposal_request_digest: string;
  sealed_proposal_digest: string;
  sealed_proposal_version: number;
  resolution_id: string;
  source_digest: string;
  resolution_request_digest: string;
  candidate_set_digest: string;
  world_id: string;
  campaign_id: string;
  expected_parent_revision_id: string;
  expected_contribution_id: string;
  expected_contribution_source_payload_sha256: string;
  accepted_assertion_ids: string[];
  decision: ThreatPublicationCommitDecision;
  threat_node_id: string;
  selected_target?: ThreatIdentityCandidateV1 | null;
  external_resource_node_id: string;
  binding_id: string;
  binding_edge_id: string;
  state: ThreatPublicationCommitState;
  merge_attempt_count: ThreatPublicationMergeAttemptCount;
  committed_revision_id?: string | null;
  recovered_via_operation_lookup: boolean;
  verification_status: ThreatPublicationVerificationStatus;
  verification_codes: string[];
  warnings: string[];
  created_by: string;
  operator_note?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ThreatPublicationCommitResponseV1 {
  schema: "dmb_threat_publication_commit_response_v1";
  draft_id: string;
  operation_id: string;
  proposal_id: string | null;
  commit_id: string;
  result_label: ThreatPublicationCommitResultLabel;
  /** Null means admission could not be determined from the durable ledger. */
  commit_admitted: boolean | null;
  commit?: ThreatPublicationCommitV1 | null;
  retry_allowed: boolean;
  message?: string | null;
}

/** Read-only Build source-navigation resolver (`dmb_build_source_navigation_v1`). */
export interface BuildSourceNavigationResponse {
  schema: "dmb_build_source_navigation_v1";
  status: "exact" | "stale";
  sourceArtifactId: string;
  sourceSpanRefId: string;
  documentId: string;
  worldId: string;
  campaignId: string;
  artifactDocumentRevision: number;
  currentDocumentRevision: number;
  artifactContentSha256: string;
  currentContentSha256: string;
  startLine: number;
  endLine: number;
  canHighlight: boolean;
  message: string;
  diagnostics: string[];
}


export interface WorldAgentNewConversationStatusV1 {
  schema: "dmb_agent_new_conversation_status_v1";
  world_id: string;
  command_id: string;
  command_kind: "new";
  expected_pointer_revision: number;
  expected_active_conversation_id: string | null;
  request_fingerprint: string;
  status: "confirmed" | "absent";
  receipt: null | {
    schema: "dmb_agent_new_conversation_receipt_v1";
    conversation_id: string;
    active_conversation_id: string;
    pointer_revision: number;
    recorded_at: string;
  };
}


export interface WorldCommandResolutionRequestV1 {
  schema: "dmb_agent_new_conversation_resolution_request_v1";
  resolution_operation_id: string;
  original_command: { world_id: string; command_id: string; expected_pointer_revision: number; expected_active_conversation_id: string | null };
  expected_current_pointer_revision: number;
  expected_current_active_conversation_id: string | null;
}

export interface WorldCommandResolutionRecordV1 {
  schema: "dmb_agent_new_conversation_resolution_record_v1";
  request: WorldCommandResolutionRequestV1;
  original_command_kind: "new";
  original_request_fingerprint: string;
  resolution_request_fingerprint: string;
  observed_pointer: { world_id: string; active_conversation_id: string | null; revision: number };
  outcome: "confirmed" | "retired" | "submitted_binding_blocked";
  actor: string;
  recorded_at: string;
  record_serializer_version: "canonical-json-ascii-v1";
  confirmed_receipt: null | { world_id: string; command_id: string; command_kind: "new";
    conversation_id: string; active_conversation_id: string; pointer_revision: number; recorded_at: string };
  occupied_receipt: null | { world_id: string; command_id: string; command_kind: "new" | "archive" | "reopen" | "trash" | "restore";
    request_fingerprint: string; receipt_sha256: string };
  retirement_operation_id: string | null;
  record_sha256: string;
}

export interface WorldCommandResolutionResponseV1 {
  schema: "dmb_agent_new_conversation_resolution_response_v1";
  status: "terminal" | "absent";
  record: WorldCommandResolutionRecordV1 | null;
}

export interface ActionPromptReference {
  owner_kind: 'plan_action'; world_id: string; action_id: string;
  authorization_event_id: string; provider_attempt_id: string;
  provider: string; model: string; api_mode: string; serializer_version: string;
  payload_sha256: string; payload_utf8_bytes: number;
}
export interface ActionPromptIndex {
  schema: 'dmb_plan_action_prompt_index_v1'; world_id: string; action_id: string;
  references: ActionPromptReference[];
}
export interface ActionPromptEvidence {
  schema: 'dmb_plan_action_prompt_evidence_v1'; world_id: string; action_id: string;
  reference: ActionPromptReference; payload_json: string;
}


export interface ActionTerminalDiagnosticRead {
  schema: "dmb_plan_action_terminal_diagnostic_read_v1";
  world_id: string;
  action_id: string;
  status: "pending" | "failed" | "completed" | "indeterminate";
  availability: "captured" | "unavailable";
  diagnostic: null | {
    schema_version: "dmb_plan_action_terminal_diagnostic_v1";
    world_id: string;
    action_id: string;
    attribution: "provider_attempt" | "action_only";
    availability: "captured" | "unavailable";
    unavailable_reason: "invalid_reported_by_host" | "invalid_observed_at_parent" | "missing_or_not_retained" | "contradictory_binding" | null;
    runtime_status: "ok" | "error" | "unavailable";
    error_origin: "runtime_result" | "parent_adapter";
    error_category: "provider_lifecycle_unavailable" | "request_budget_veto" | "hermes_turn_error" | "prompt_capture_unavailable" | "other" | "unavailable";
    provider_attempt_id: string | null;
    authorization_event_id: string | null;
    callback_sequence: number | null;
    parent_acknowledged: boolean | null;
    matching_transition_event_id: string | null;
    latest_durable_outcome_event_id: string | null;
    latest_durable_outcome: "sdk_entered" | "response_received" | "outcome_unknown" | "known_not_sent" | null;
    failure: null | {
      phase: "provider_lifecycle";
      reason: "lifecycle_ack_denied" | "provider_transport_ambiguous" | "provider_exception_ambiguous" | "provider_response_incomplete";
      transition: "sdk_entered" | "response_received" | "outcome_unknown";
      acknowledged: boolean;
      transportExceptionClass: "RemoteProtocolError" | "ReadTimeout" | "ConnectError" | "ConnectionError" | null;
      responseStatus: "incomplete" | "failed" | "other" | null;
      incompleteReason: "max_output_tokens" | "length" | "content_filter" | "unspecified" | "other" | null;
    };
  };
}


/** Exact authored working copy; carries no insertion or World evidence authority. */
export interface WorldBuildDraftSnapshotV1 {
  schema: 'dmb_build_draft_snapshot_v1';
  world_id: string;
  document_id: string;
  registry_revision: number;
  content_sha256: string;
  visibility: 'internal' | 'player_safe';
  draft_markdown: string;
  draft_sha256: string;
  editor_sha256: string;
  draft_generation: number;
}


/** Author input identity, distinct from retrieved evidence and Graph mutations. */
export interface AuthoredGraphReferenceV1 {
  schema: 'dmb_authored_graph_reference_v1';
  managed_world_id: string;
  native_world_id: string;
  binding_version: number;
  graph_revision: string;
  node_id: string;
  label: string;
}
export interface AuthoredGraphReferencesV1 {
  schema: 'dmb_authored_graph_references_v1';
  references: AuthoredGraphReferenceV1[];
}

export interface AuthoredSourceReferenceV1 {
 schema:'dmb_authored_source_reference_v1';managed_world_id:string;native_world_id:string;
 binding_version:number;knowledge_revision:string;source_artifact_id:string;source_revision_id:string;
 evidence_ref_id:string;content_sha256:string;selection_kind:'section'|'full_document';section_id:string|null;label:string;
}
export type AuthoredReference=AuthoredGraphReferenceV1|AuthoredSourceReferenceV1;
export interface AuthoredReferencesV2 {schema:'dmb_authored_references_v2';references:AuthoredReference[]}
export type AuthoredReferenceInput=AuthoredGraphReferencesV1|AuthoredReferencesV2;

export interface AgentConnectedPageOriginV1 {
  schema:'dmb_agent_connected_page_origin_v1';
  world_id:string;
  turn_id:string;
  read_id:string;
  origin:import('./connectedPageApi').SavedExcerptOrigin;
}

/** Native source attribution, deliberately outside classic Graph context types. */
export interface NativeStatementSelectionV1 {
  schema: 'dmb_native_statement_selection_v1'; managedWorldId:string; campaignId:string;
  revisionId:string; subjectId:string; domainRef:Record<string,string>; profileRef:Record<string,string>;
}
export interface NativeStatementSupportV1 {
  statement_id:string; payload:Record<string,unknown>; semantic_digest:string; assertion_ids:string[];
  publication_receipt:Record<string,unknown>; result_mappings:Record<string,unknown>[];
  ancestry:Record<string,unknown>[]; source_artifact_id:string; source_revision_id:string;
  source_body_sha256:string; clause_start_byte:number; clause_end_byte:number;
  clause_sha256:string; clause_text:string;
}
export interface NativeStatementReceiptV1 {
  schema:'dmb_native_statement_context_receipt_v1'; selection:NativeStatementSelectionV1;
  frame:{schema:'dmb_native_statement_frame_v1';authority:'native_vnext';managed_world_id:string;
    native_world_id:string;binding_version:number;campaign_id:string;role:'gm'|'player';revision_id:string;
    domain_ref:Record<string,string>;profile_ref:Record<string,string>;subject_id:string;
    status:'complete'|'partial'|'no_visible_statements';gap_codes:string[];
    supports:NativeStatementSupportV1[];universal_absence_claimed:false};
  user_text:string;provenance_sha256:string;context_receipt_sha256:string;
}
export interface NativeStatementClauseCitationV1 {
  segment_index:number;statement_id:string;provider_attempt_id:string;envelope_sha256:string;
  context_receipt_sha256:string;managed_world_id:string;native_world_id:string;campaign_id:string;
  read_revision_id:string;publication_revision_id:string;source_artifact_id:string;source_revision_id:string;
  body_sha256:string;start_byte:number;end_byte:number;clause_sha256:string;semantic_digest:string;
}
export interface NativeStatementCompletionV1 {
  schema:'dmb_native_statement_completion_v1';surface_id:'plan';context_receipt_sha256:string;
  answer_context_status:'source_attributed'|'source_attributed_partial'|'insufficient_evidence';
  answer_segments:{kind:'source_report'|'proposal'|'limitation';text:string;statement_ids:string[]}[];
  native_clause_citations:NativeStatementClauseCitationV1[];
}
export interface NativeStatementAnswerContextV1 {
  schema:'dmb_native_statement_answer_context_v1';receipt:NativeStatementReceiptV1;
  completion:NativeStatementCompletionV1|null;delivery_replay:boolean;
}
export interface NativeStatementClauseReadV1 {
  schema:'dmb_native_statement_clause_read_v1';world_id:string;turn_id:string;citation_index:number;
  citation:NativeStatementClauseCitationV1;content:string;
}
