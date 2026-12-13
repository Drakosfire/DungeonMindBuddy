import {isConversationLifecycle} from "../../api/types";
import {deliveryNotice} from "../../agentInteraction/deliveryNotice";
import {conversationAccount} from "../../agentInteraction/workingTarget";
import {asksWorldOnly, prepareDraftTurn, requestedChange, usesLocalSavedEdit} from "../../agentInteraction/workingTarget";
import {deliverWorldQuestion, worldDiscussionWork} from "../../agentInteraction/worldQuestionDelivery";
import {useConversationRecovery} from "../../agentInteraction/useConversationRecovery";
import { conversationAvailability } from "../../agentInteraction/conversationAvailability";
import { PlanCitationTargetContext, type PlanCitationTarget } from "./SourceCitationEvidence";
import { isEvidenceSubmit, isSceneRulingSubmit, sceneRulingRequest, sceneSourcePassageRequest } from "../../rulesLookup/sceneRulingRequest";
import { useConversationRequestOwner } from '../../agentInteraction/useConversationRequestOwner';
import { removeConversationRequest, saveConversationRequest } from '../../agentInteraction/conversationRequestStorage';
import { BrowserReplyTiming, type HistoryPublicationTiming, type ObserveHistoryStep, type ReplyRecoveryCandidate, type ReplySendCheckpoint } from "../../agentInteraction/browserReplyTiming";
import { markRecoveryStartup } from "../../agentInteraction/recoveryStartupTiming";
import { AppearanceControl } from "../../ui/AppearanceControl";
import { appearanceAccentRequest, type AppearanceAccent } from "../../ui/appearanceSettings";
import { dungeonMindLoginHref, useHostedAuthStatus } from "../../auth/HostedAuthGate";
import { guestBuildActive } from "../../guestWorld/guestBuildSession";
import { ConversationDraftEditor, ConversationVariantApproval } from "../../agentInteraction/ConversationDraftEditor";
import { downloadBlob } from "../../shared/downloadBlob";
import { SavedStatblockPdfEvidence } from './SavedStatblockPdfEvidence';
import { savedStatblockHref } from '../../statblocks/savedStatblockLocation';
import {SavedCitationAnswer} from './SavedCitationAnswer';
import {isBuildSourceBasis} from '../../shared/sourcePassageProtocol';
import { isConversationGraphWriteReceipt, readActiveConversationMessages, type ActiveConversationMessages } from '../../api/conversationLibraryApi';
import { BrowserReplyDiagnostics, ConversationReplyDetails, TraceEvidence, TraceDiagnostics } from './ConversationReplyDetails';
import {isWorldPlanGraphExecution,isBuildPendingReceipt,isBuildPendingContext,isNativeSourceAuthority,isNativeProviderInput,isSurfaceNativeReceipt,isSurfaceNativeContext,isSurfaceNativeCompletion,isBuildAuthoringCompletion,isBuildImageCompletion,graphReferenceReply,imageMoveReply,generatedImageReply} from '../../shared/surfaceNativeProtocol';
import { BuildGraphReferenceReview } from '../../buildSurface/BuildGraphReferenceReview';
import { BuildGeneratedImageReview } from '../../buildSurface/BuildGeneratedImageReview';
import { BuildImageMoveReview } from '../../buildSurface/BuildImageMoveReview';
import { isBuildImageMoveCapture } from '../../api/buildImageMoveReviewApi';
import {isNativePlanQuery} from '../../shared/nativeStatementAnswerProtocol';
import {isNativeStatementContext,nativeStatementDigestsBound,nativeAnswerText} from "../../shared/nativeStatementAnswerProtocol";
import {NativeStatementAnswer} from "./NativeStatementAnswer";
import {useGuidedTour,type TourDispatchScope} from '../../guidedTour/GuidedTour';
import {PlanPageProposal} from '../agentEdit/PlanPageProposal';
import {isPlanOpeningCapture,isPlanAuthoredProposal,matchesComposedPlanProposal,planProposalDigestsBound} from '../../api/planAuthoringReviewApi';
import {SurfaceGraphReferenceInput} from '../../surface/SurfaceGraphReferenceInput';
import {isAuthoredReferences,authoredReferences,readComposerReferences,writeComposerReferences,composerReferenceKey,recoverComposerReferences,readComposerReferenceRecoveries,type ComposerReferenceDraft} from '../../agentInteraction/authoredGraphReferences';
import type {AuthoredReference} from '../../api/types';
import {decodeRetryContext,readDiscussionRetryInput,type TurnRetryContext} from '../../api/conversationRetryApi';
import {ConversationRetryAttempts} from '../../agentInteraction/ConversationRetryAttempts';
import {canonicalPendingKey, legacyPendingKey, pendingTurnEntries, retirePendingTurn, storageKeys, withPendingTurnSlot} from '../../agentInteraction/pendingTurnSlot';
import {StagedWorkPlan} from '../../surface/workPlans/StagedWorkPlan';
import {captureWorkPlan} from '../../surface/workPlans/workPlanCapture';
import {ConversationRelationshipReview} from './ConversationRelationshipReview';
import {SourceCitedAnswer} from "./SourceCitedAnswer";
import {ConversationConnectedPageReview} from "./ConversationConnectedPageReview";
import {ConversationLorePageConfirmation} from "./ConversationLorePageConfirmation";
import {ConversationLibrary} from '../../agentInteraction/ConversationLibrary';
import {resumeConversation,changeConversationLifecycle,type ConversationLifecycleOperation,type ResumeConversationCommand} from '../../api/conversationLibraryApi';
import {runBulkConversationLifecycle,type BulkConversationPlan} from '../../agentInteraction/conversationBulkLifecycle';
import {ConversationExport} from '../../agentInteraction/ConversationExport';
import {queueSurfaceConversationRequest,useSurfaceConversationRequests,claimSurfaceConversationRequest,acceptSurfaceConversationRequest,failSurfaceConversationRequest,retrySurfaceConversationRequest,cancelSurfaceConversationRequest,cancelSurfaceConversationTarget,ownsSurfaceConversationRequest,type SurfaceConversationRequest} from '../../agentInteraction/surfaceConversationRequests';
import { groupConversationAttempts, isUnansweredFailure } from "../../agentInteraction/conversationAttemptGroups";
import {isSurfaceEvidenceCompletion,surfaceEvidenceReceiptBound} from "../../shared/surfaceEvidenceProtocol";
import {SurfaceEvidenceAnswer} from "./SurfaceEvidenceAnswer";
import { SurfaceImagePromptAction } from "../../shared/SurfaceImagePromptAction";
import { isSharedPlayReceipt,sharedPlayGraphResponseMatches,isWorldPlayContextProjection, isWorldPlayGraphReceipt, isPlayContextProvenanceBound, playReceiptDigestsBound, isPlaySourceContext, isPlaySourceProvenanceBound, playSourceContextDigestBound } from '../../rulesLookup/playContextProtocol';
import { isSurfaceGraphInput } from '../../rulesLookup/surfaceGraphInput';
import { RulesAnswerEvidence } from '../../rulesLookup/RulesAnswerEvidence';
import { isRulesAnswerContext, rulesAnswerDigestsBound } from '../../rulesLookup/rulesAnswerProtocol';
import type { RulesAnswerContext, RulesUnclaimedContext } from '../../api/rulesLookupTypes';
import { usePlaySceneEdits } from "../../playSurface/agentEdit/PlaySceneEditReview";
import { ActionPromptInspector } from "./ActionPromptInspector";
import { ActionTerminalDiagnostic } from "./ActionTerminalDiagnostic";
import { PlayAnswerEvidence } from "./PlayAnswerEvidence";
import { BuildSavedSectionEvidence, isSavedSectionTargets } from "./BuildSavedSectionEvidence";
import { BuildSourcePassageEvidence, isBuildSourceCompletion, isSurfaceSourceCompletion } from "./BuildSourcePassageEvidence";
import { useBuildCompose } from "./BuildComposeProposal";
import { positionLatestAssistantReply } from "./conversationReplyPosition";
import { createReplyProsePaintBuffer } from "./replyProsePaintBuffer";
import { LoadedWorldGraphExplorer } from "../../graphLens/LoadedWorldGraphExplorer";
import { Fragment, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { createPortal } from "react-dom";
import { BuddyReadiness } from "../../agentInteraction/BuddyReadiness";
import { ConversationRecovery } from "../../agentInteraction/ConversationRecovery";
import { ConversationDock } from "../../ui/ConversationDock";
import type { PlanConversationPresentationHosts } from "./PlanConversationDockAdapter";
import { PlanEditReview } from "./PlanEditReview";
import { ConversationWorkbook } from "./ConversationWorkbook";
import { BuddyActivity } from "./BuddyActivity";
import { BuddyInlineRetrieval } from "./BuddyInlineRetrieval";
import type { RetrievalFrame } from "../../api/buildConstructionStream";
import { BuddyContextTraceLoader } from "./BuddyContextTraceLoader";
import { BuddyTurnInspection } from "./BuddyTurnInspection";

import { getWorldCommandResolution, postWorldCommandResolution, getWorldAgentNewConversationStatus, getWorldAgentConversationHistory, getWorldOwnedPlanCommittedRevision, getWorldPlanDocumentEditActions, getWorldPlanConversationActions, postWorldAgentNewConversation, postWorldPlanAgentTurn, postWorldPlayAgentTurn, postWorldBuildAgentTurn, postWorldPlanDocumentEditProposal, postWorldGraphSourceAnchorRead, postWorldGraphRecapContextReadV2, connectNativeGraphSession, revokeNativeGraphSession, isValidWorldPlanGraphContextFailure, LiveApiError } from "../../api/liveApi";
import type {
  AgentInteractionThread,
  AgentInteractionTurn,
  WorldPlanDocumentEditProposalRequest,
  WorldPlanAgentContentBasisV1,
  WorldPlanAgentTurnRequestV1,
  WorldPlayAgentTurnRequestV1,
  WorldBuildAgentTurnRequestV1,
  WorldPlanAgentTurnResolvedSummary,
  WorldPlanActionProjection,
  WorldAgentConversationHistoryResponse,
  WorldAgentConversationHistoryResponseV3,
  WorldAgentConversationHistoryResponseV4,
  WorldAgentConversationHistoryTurn,
  WorldAgentConversationHistoryTurnV1,
  WorldAgentNewConversationRequestV1,
  WorldCommandResolutionRequestV1,
  WorldCommandResolutionRecordV1,
  WorldPlanAgentPlanContextV2,
  PlanSourceContextReceiptV1, PlanNativeContextReceiptV1,
  WorldPlayGraphContextReceiptV1,
  WorldPlayGraphCompletionV1,
  WorldBuildKnowledgeContext,
  WorldBuildGraphReceiptV1,
  WorldBuildGraphCompletionV1,
  WorldBuildGraphAnswerStatus,
  WorldBuildSourceAnswerStatus,
  WorldPlanSourceOpenTargetV2,
  WorldGraphSourceAnchorReadResponse,
  WorldGraphRecapContextReadResponseV2,
  WorldPlanGraphAnswerContextStatusV1,
  WorldPlanGraphAnswerSegmentV1,
  WorldPlanGraphCitationMapV1,
  WorldPlanGraphCitationMapV2,
  WorldPlanGraphCompletionV1,
  WorldPlanGraphCompletionV2,
  WorldPlanGraphContextReceiptV1,
  WorldPlanGraphExecutionProjectionV1,
  WorldPlanSelectedPlayableTargetV1,
} from "../../api/types";
import { deferredComponent } from "../../ui/deferredComponent";

import { useAskPluginSlotOptional, useRegisterAskPluginPresence } from "../../agentInteraction/AskPluginSlot";
import { usePublishAgentSurfaceContext } from "../../agentInteraction/usePublishAgentSurfaceContext";
import { useAgentInteraction } from "../../agentInteraction/useAgentInteraction";
import { useWorldAgentConversationState } from "../../agentInteraction/WorldAgentConversation";
import { useSelectedWorld } from "../../selectedWorld/SelectedWorldContext";
import {
  admitWorldPlanEditProposal,
  type AdmittedWorldPlanEditProposal,
  type CapturedWorldPlanEditTarget,
  type ExpectedWorldPlanEditAgentBinding,
  type WorldPlanEditBridge,
  type WorldPlanEditContextualPreview,
  PlanEditGuardError,
  editablePlanSections,
  worldPlanSectionUnavailableReason,
} from "../agentEdit/planAgentEditProposal";
import type { PlanSectionTarget } from "../agentEdit/planSectionTarget";
import { WorldPlanAgentAnswer, type InlineAnswerCitation } from "./WorldPlanAgentAnswer";
import { BuddySourceProvenance, sourceCitationTitle } from "./BuddySourceProvenance";
import {
  AGENT_TURN_HISTORY_CAP,
  createAgentInteractionThread,
  listAgentThreads,
  readAgentThreadSnapshot,
  threadStorageKey,
  threadTitleFromQuestion,
} from "./agentInteractionHistory";
import "./WorldPlanAgentConversation.css";
import "../../agentInteraction/WorldConversationPresentation.css";

const LiveRetrieval = deferredComponent(() => import("./BuddyLiveRetrieval"), "live retrieval trail");

const AgentTraceInspector = deferredComponent(() => import("../../agentInteraction/trace/AgentTraceInspector").then(module => ({ default: module.AgentTraceInspector })), "execution details");

export interface WorldPlanAgentConversationProps {
  localPlanDraftKey?: string;
  readWorkingTarget?: import("../../agentInteraction/workingTarget").ReadWorkingTarget;
  /** The persistent App host stays mounted while Plan and Play routes change. */
  visible?: boolean;
  buildMode?: { localDraftKey?: string; savedSource: import("../../agentInteraction/WorldAgentConversation").SavedWorldBuildConversationContext | null; composeBridge?: import("../../buildSurface/buildComposeBridge").BuildComposeBridge | null } | null;
  playMode?: { admittedRun: import("../../agentInteraction/WorldAgentConversation").AdmittedWorldPlayConversationContext | null; sceneEditBridge?: import("../../playSurface/agentEdit/playSceneEditBridge").PlaySceneEditBridge | null } | null;
  presentationHosts?: PlanConversationPresentationHosts;
  sceneCitationTarget?: PlanCitationTarget;
  worldId: string;
  worldName: string;
  documentId: string | null;
  surfaceInstanceId: string;
  revision: number | null;
  editBridge: WorldPlanEditBridge | null;
  draftGeneration: number;
  selectionGeneration: number;
  savedDirty: boolean;
  pageReady: boolean;
  saveInFlight: boolean;
  sectionScopeKey?: string;
  playableTarget?: Omit<WorldPlanSelectedPlayableTargetV1, "schema"> | null;
  playableTargetBasis?: { revision: number; contentSha256: string } | null;
  playableTargetStale?: boolean;
  onClearPlayableTarget?: () => void;
  playableEditTarget?: { kind: "scene" | "beat" | "choice" | "option"; id: string; generation: number } | null;
  playableEditTargetGeneration?: number;
  playableEditTargetStale?: boolean;
  playableEditTargetDirty?: boolean;
  editorSelectionActive?: boolean;
  playableTargetLabel?: string;
  playableEditTargetLabel?: string;
  onClearPlayableEditTarget?: () => void;
  onSavePlan?: () => void;
  savePlanEnabled?: boolean;
  imagePromptHost?: { unavailableReason: string | null; open: (prompt: string) => boolean };
}

interface ValidatedWorldPlanResponse {
  answer: string;
  trace: Record<string, unknown>;
  summary: WorldPlanAgentTurnResolvedSummary;
  conversationId: string | null;
  replayed: boolean;
  planReceiptBasis: WorldPlanGraphContextReceiptV1["plan_basis"] | null;
}

interface WorldPlanEditReview {
  captured: CapturedWorldPlanEditTarget;
  admitted: AdmittedWorldPlanEditProposal;
  expectedAgentBinding: ExpectedWorldPlanEditAgentBinding;
  threadId: string;
  turnId: string;
  fenceKey: string;
}

interface FrozenPlanEditReview {
  scopeKey: string;
  worldId: string;
  documentId: string;
  threadId: string;
  conversationId: string | null;
  targetLabel: string;
  preview: WorldPlanEditContextualPreview;
}

type WorldPlanEditReviewBefore =
  | { kind: "captured-text"; markdown: string; target?: { kind: string; id: string } }
  | { kind: "caret" };

interface SavedProposalClaim {
  claimId: string;
  text: string;
  sourceOpened: boolean;
  targets: WorldPlanSourceOpenTargetV2[];
}

interface SavedProposalGrounding {
  action: WorldPlanActionProjection;
  claims: SavedProposalClaim[];
}

interface PlanSectionScan {
  captured: CapturedWorldPlanEditTarget;
  worldId: string;
  documentId: string;
}

interface PlanSectionOption extends PlanSectionTarget {
  unavailableReason: string | null;
}

interface PlanSectionTargetStatus {
  kind: "status" | "error";
  message: string;
}

type ValidationResult =
  | { ok: true; value: ValidatedWorldPlanResponse }
  | { ok: false; message: string };

const RESPONSE_MISMATCH = "DungeonBuddy's response did not match this saved Plan. Try again.";
const POINTER_STATUSES = ["absent", "accepted", "recovered", "rejected", "reused"] as const;


function worldPlanEditReviewBefore(captured: CapturedWorldPlanEditTarget): WorldPlanEditReviewBefore | null {
  const { request } = captured;
  if (request.target_kind === "insert_at_caret") return { kind: "caret" };
  if (request.target_kind !== "replace_playable_body") {
    return typeof request.selected_text === "string"
      ? { kind: "captured-text", markdown: request.selected_text }
      : null;
  }

  const target = captured.playableBodyTarget;
  const requestTarget = request.playable_target;
  if (!target || !requestTarget
    || !target.target || target.target.kind !== requestTarget.kind || target.target.id !== requestTarget.id
    || typeof target.targetBodyMarkdown !== "string"
    || !/^[0-9a-f]{64}$/.test(target.targetBodySha256)
    || request.target_body_markdown !== target.targetBodyMarkdown
    || request.target_body_sha256 !== target.targetBodySha256
    || request.body_serialization_version !== target.bodySerializationVersion
    || target.bodySerializationVersion !== "plan-playable-body-markdown-v1"
    || target.rangeSemanticsVersion !== "plan-playable-ranges-v1"
    || !Number.isSafeInteger(target.from) || !Number.isSafeInteger(target.to)
    || target.from !== captured.from || target.to !== captured.to
    || !Number.isSafeInteger(captured.playableTargetGeneration)) {
    return null;
  }

  return {
    kind: "captured-text",
    markdown: target.targetBodyMarkdown,
    target: target.target,
  };
}

const WORLD_PLAN_LOCAL_PROPOSAL_HISTORY = "world_plan_proposals_v1" as const;
const WORLD_PLAN_LOCAL_PROPOSAL_ORDER_SCHEMA = "dmb_world_plan_local_proposal_order_v1" as const;
const WORLD_PLAN_LOCAL_PROPOSAL_ORDER_PREFIX = "dmb:world-plan-local-proposal-order:v1:";
const PENDING_ASK_STORAGE_PREFIX = "dmb:world-plan-pending-ask:v1:";
const PENDING_ASK_CLEARED_EVENT = "dmb:world-plan-pending-ask-cleared:v1";
const PENDING_ASK_ACCEPTED_EVENT = "dmb:world-plan-ask-accepted:v1";
const PENDING_NEW_CONVERSATION_STORAGE_PREFIX = "dmb:world-agent-new-conversation:v1:";
const PENDING_PLAY_TURN_STORAGE_PREFIX = "dmb:world-play-pending-turn:v1:";

interface StoredPendingPlayTurn {
  storageKey: string;
  serialized: string;
  request: WorldPlayAgentTurnRequestV1 | WorldBuildAgentTurnRequestV1;
  replySend?: unknown;
  originConversationId?: string;
}

function pendingPlayTurnStorageKey(worldId: string): string {
  return `${PENDING_PLAY_TURN_STORAGE_PREFIX}${encodeURIComponent(worldId)}`;
}

function isSavedPlayGraphRequest(value: unknown, worldId: string): boolean {
  if (hasExactKeys(value, ["mode"]) && value.mode === "none") return true;
  return hasExactKeys(value, ["mode", "world_id", "campaign_id", "revision_pin", "focus"])
    && value.mode === "world" && value.world_id === worldId
    && value.campaign_id === null && value.revision_pin === null
    && hasExactKeys(value.focus, ["kind", "session_id", "campaign_id"])
    && value.focus.kind === "none" && value.focus.session_id === null
    && value.focus.campaign_id === null;
}

// This only chooses the chat transport. The server independently parses the
// entire current message and admits the write under the durable owner turn.
function isDirectGraphCommand(message: string): boolean {
  return /^(?:please )?create (?:a )?(?:person|location) .+ and connect (?:it to|from) /i.test(message);
}

function matchesPlayGraphResponse(value: unknown, request: WorldPlayAgentTurnRequestV1 | WorldBuildAgentTurnRequestV1): boolean {
  if (!isRecord(value)) return false;
  if (request.graph_request.mode === "none") return hasExactKeys(value,["status","world_id","campaign_id","scope_mode","revision_id","focus","selection_node_id","selection_found","head_revision_id","is_head"])
    && value.status === "not_requested" && Object.entries(value).every(([key,item]) => key === "status" || item === null);
  return ["ready", "empty", "replayed"].includes(String(value.status))
    && typeof value.world_id === "string" && Boolean(value.world_id.trim())
    && (value.campaign_id === null || value.campaign_id === "")
    && value.scope_mode === "world"
    && typeof value.revision_id === "string" && Boolean(value.revision_id.trim())
    && isRecord(value.focus) && value.focus.kind === "none"
    && value.selection_node_id === null && value.selection_found === null;
}

function isSavedPlayContentBasis(value: unknown): boolean {
  return hasExactKeys(value, ["edition_revision", "edition_revision_id", "content_sha256"])
    && typeof value.edition_revision === "number" && Number.isSafeInteger(value.edition_revision) && value.edition_revision >= 0
    && (value.edition_revision === 0 ? value.edition_revision_id === null : commandUuid(value.edition_revision_id))
    && typeof value.content_sha256 === "string" && /^[0-9a-f]{64}$/.test(value.content_sha256);
}

function isStoredBuildDraftContext(value:unknown,request:Record<string,unknown>):boolean {
  if(!hasExactKeys(value,['snapshot','conversation_id','expected_pointer_revision'])||!commandUuid(value.conversation_id)
    ||!Number.isSafeInteger(value.expected_pointer_revision)||(value.expected_pointer_revision as number)<0)return false;
  const snapshot=value.snapshot;
  if(!hasExactKeys(snapshot,['schema','world_id','document_id','registry_revision','content_sha256','visibility',
    'draft_markdown','draft_sha256','editor_sha256','draft_generation'])||snapshot.schema!=='dmb_build_draft_snapshot_v1'
    ||!isRecord(request.owner_scope)||!isRecord(request.primary_work)||!isRecord(request.graph_request)
    ||request.graph_request.mode!=='world'||snapshot.world_id!==request.owner_scope.world_id
    ||snapshot.document_id!==request.primary_work.object_id||snapshot.registry_revision!==request.primary_work.expected_revision
    ||snapshot.content_sha256!==request.primary_work.expected_content_sha256
    ||!['internal','player_safe'].includes(String(snapshot.visibility))||typeof snapshot.draft_markdown!=='string'
    ||![snapshot.content_sha256,snapshot.draft_sha256,snapshot.editor_sha256].every(v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v))
    ||!Number.isSafeInteger(snapshot.draft_generation)||(snapshot.draft_generation as number)<0)return false;
  const capability=request.build_write_capability;
  return capability===undefined||(isRecord(capability)&&isRecord(capability.basis)
    &&capability.conversation_id===value.conversation_id&&capability.expected_pointer_revision===value.expected_pointer_revision
    &&capability.draft_markdown===snapshot.draft_markdown&&capability.basis.draft_sha256===snapshot.draft_sha256
    &&capability.basis.editor_sha256===snapshot.editor_sha256&&capability.basis.draft_generation===snapshot.draft_generation);
}

function parsePendingPlayTurn(worldId: string, serialized: string|null, storageKey = pendingPlayTurnStorageKey(worldId)): StoredPendingPlayTurn | null {
  if (serialized === null) return null;
  const value: unknown = JSON.parse(serialized);
  if (!hasExactKeys(value, ["schema", "request", ...(isRecord(value) && "replySend" in value ? ["replySend"] : []),
    ...(isRecord(value) && "originConversationId" in value ? ["originConversationId"] : [])])
    || ("originConversationId" in value && !commandUuid(value.originConversationId))
    || value.schema !== "dmb_world_play_pending_turn_v1"
    || !hasExactKeys(value.request, ["schema", "client_thread_id", "turn_id", "surface", "owner_scope",
      "primary_work", "client_work_state", "graph_request", "graph_selection", "message",
      ...(isRecord(value.request) && isRecord(value.request.surface) && value.request.surface.surface_id === "play" ? ["play_target"] : []),
      ...(isRecord(value.request) && "build_write_capability" in value.request ? ["build_write_capability"] : []),
      ...(isRecord(value.request) && "build_draft_context" in value.request ? ["build_draft_context"] : []),
      ...(isRecord(value.request) && "build_image_move_capture" in value.request ? ["build_image_move_capture"] : []),
      ...(isRecord(value.request) && "reviewed_step" in value.request ? ["reviewed_step"] : []),
      ...(isRecord(value.request) && "retry_of" in value.request ? ["retry_of"] : []),
      ...(isRecord(value.request) && "build_authored_references" in value.request ? ["build_authored_references"] : []),
      ...(isRecord(value.request) && "authored_references" in value.request ? ["authored_references"] : [])])
    || value.request.schema !== "dmb_agent_turn_request_v1"
    || !commandUuid(value.request.client_thread_id) || !commandUuid(value.request.turn_id)
    || !hasExactKeys(value.request.surface, ["surface_id", "instance_id"])
    || !["play", "build"].includes(String(value.request.surface.surface_id)) || typeof value.request.surface.instance_id !== "string"
    || !value.request.surface.instance_id.trim()
    || !hasExactKeys(value.request.owner_scope, ["kind", "world_id"])
    || value.request.owner_scope.kind !== "world" || value.request.owner_scope.world_id !== worldId
    || !hasExactKeys(value.request.primary_work, value.request.surface.surface_id === "build"
      ? ["kind", "object_id", "expected_revision", "expected_content_sha256"] : ["kind", "object_id", "expected_revision", "play_content_basis"])
    || value.request.primary_work.kind !== (value.request.surface.surface_id === "build" ? "build" : "run") || typeof value.request.primary_work.object_id !== "string"
    || !value.request.primary_work.object_id.trim() || !isPositiveRevision(value.request.primary_work.expected_revision)
    || !["saved_clean", ...(value.request.surface.surface_id === "build" ? ["saved_dirty"] : [])].includes(String(value.request.client_work_state))
    || (value.request.surface.surface_id === "build" && (!isRecord(value.request.primary_work)
      || typeof value.request.primary_work.expected_content_sha256 !== "string"
      || !/^[0-9a-f]{64}$/.test(value.request.primary_work.expected_content_sha256)))
    || (value.request.surface.surface_id === "play" && (!isSavedPlayContentBasis(value.request.primary_work.play_content_basis) || !isRecord(value.request.graph_request) || !["none", "world"].includes(String(value.request.graph_request.mode))))
    || (value.request.surface.surface_id === "play" && isRecord(value.request.graph_request) && (!hasExactKeys(value.request.play_target, ["beat_id", "scene_id", "marker_grammar_version",
      ...(isRecord(value.request.play_target) && "inspected_scene_id" in value.request.play_target ? ["inspected_scene_id"] : [])])
      || typeof value.request.play_target.beat_id !== "string" || !/^beat:[a-z0-9][a-z0-9._-]{0,127}$/.test(value.request.play_target.beat_id)
      || !(value.request.play_target.scene_id === null || typeof value.request.play_target.scene_id === "string" && /^scene:[a-z0-9][a-z0-9._-]{0,127}$/.test(value.request.play_target.scene_id))
      || ("inspected_scene_id" in value.request.play_target && (typeof value.request.play_target.inspected_scene_id !== "string"
        || !/^scene:[a-z0-9][a-z0-9._-]{0,127}$/.test(value.request.play_target.inspected_scene_id)
        || value.request.play_target.inspected_scene_id === value.request.play_target.scene_id))
      || value.request.play_target.marker_grammar_version !== "v2"))
    || !isSavedPlayGraphRequest(value.request.graph_request, worldId)
    || ("build_draft_context" in value.request && (value.request.surface.surface_id!=="build"
      || !isStoredBuildDraftContext(value.request.build_draft_context,value.request)))
    || ("build_image_move_capture" in value.request && (value.request.surface.surface_id !== 'build'
      || value.request.client_work_state !== 'saved_clean' || !isRecord(value.request.graph_request) || value.request.graph_request.mode !== 'world'
      || 'reviewed_step' in value.request || 'retry_of' in value.request
      || typeof value.request.primary_work.expected_content_sha256 !== 'string'
      || !isBuildImageMoveCapture(value.request.build_image_move_capture, worldId, value.request.primary_work.object_id,
        value.request.primary_work.expected_revision, value.request.primary_work.expected_content_sha256)))
    || ("retry_of" in value.request && (value.request.surface.surface_id!=='build'
      || !hasExactKeys(value.request.retry_of,['turn_id','revision',...(isRecord(value.request.retry_of)&&'retained_snapshot_sha256' in value.request.retry_of?['retained_snapshot_sha256']:[]),...(isRecord(value.request.retry_of)&&'question_only' in value.request.retry_of?['question_only']:[]),...(isRecord(value.request.retry_of)&&'answer_in_conversation' in value.request.retry_of?['answer_in_conversation']:[])])
      || ('retained_snapshot_sha256' in value.request.retry_of && (typeof value.request.retry_of.retained_snapshot_sha256!=='string'||!/^[a-f0-9]{64}$/.test(value.request.retry_of.retained_snapshot_sha256)||'build_write_capability' in value.request))
      || ('question_only' in value.request.retry_of && (value.request.retry_of.question_only !== true
        || 'retained_snapshot_sha256' in value.request.retry_of || 'build_write_capability' in value.request
        || 'build_image_move_capture' in value.request || 'build_authored_references' in value.request))
      || ('answer_in_conversation' in value.request.retry_of && (value.request.retry_of.answer_in_conversation !== true
        || !('question_only' in value.request.retry_of) || value.request.retry_of.question_only !== true))
      || !commandUuid(value.request.retry_of.turn_id)||!isPositiveRevision(value.request.retry_of.revision)
      || !isRecord(value.request.build_draft_context)||'reviewed_step' in value.request
      || !isRecord(value.request.graph_request)||value.request.graph_request.mode!=='world'))
    || ("reviewed_step" in value.request && (value.request.surface.surface_id!=="build"
      || !hasExactKeys(value.request.reviewed_step,["conversation_id","source_turn_id","command_id"])
      || !commandUuid(value.request.reviewed_step.conversation_id)||!commandUuid(value.request.reviewed_step.source_turn_id)||!commandUuid(value.request.reviewed_step.command_id)
      || !isRecord(value.request.build_draft_context)||value.request.reviewed_step.conversation_id!==value.request.build_draft_context.conversation_id))
    || ("build_authored_references" in value.request && (value.request.surface.surface_id!=='build'
      || !isRecord(value.request.graph_request)||value.request.graph_request.mode!=='world'
      || !isAuthoredReferences(value.request.build_authored_references,worldId)))
    || ("authored_references" in value.request && (value.request.surface.surface_id!=='play'
      || !isRecord(value.request.graph_request)||value.request.graph_request.mode!=='world'
      || !isAuthoredReferences(value.request.authored_references,worldId)
      || value.request.authored_references.schema!=='dmb_authored_references_v2'
      || !value.request.authored_references.references.length))
    || value.request.graph_selection !== null || typeof value.request.message !== "string"
    || !value.request.message.trim()) {
    throw new Error("The saved Play request is malformed. It was retained and cannot be retried automatically.");
  }
  return { storageKey, serialized, request: value.request as unknown as WorldPlayAgentTurnRequestV1 | WorldBuildAgentTurnRequestV1,
    replySend: value.replySend, originConversationId: typeof value.originConversationId === "string"
      ? value.originConversationId : undefined };
}

/** Read every current record before choosing one; never silently hide a conflict. */
function readPendingPlayTurn(worldId: string, keys?: readonly string[]): StoredPendingPlayTurn | null {
  const storage = window.localStorage;
  const entries = pendingTurnEntries(storage, worldId, keys);
  const items = entries.map(({key, bytes}) => {
    const stored = parsePendingPlayTurn(worldId, bytes, key);
    if (!stored || (key !== legacyPendingKey(worldId) && key !== canonicalPendingKey(worldId, stored.request.turn_id)))
      throw new Error('A saved request has an invalid storage identity. Its bytes were kept.');
    return stored;
  });
  // Even an already-handled legacy record can conflict with a new same-ID request.
  const legacyBytes = storage.getItem(legacyPendingKey(worldId));
  const legacy = legacyBytes === null ? null : parsePendingPlayTurn(worldId, legacyBytes);
  assertSavedTurnIdentities(worldId, legacy ? [...items, legacy] : items, keys);
  return items[0] ?? null;
}

// Retained copies use the existing exact pending envelope, without another wire format.
function keptTurnKey(stored: StoredPendingPlayTurn): string {
  return `${pendingPlayTurnStorageKey(stored.request.owner_scope.world_id)}:retained:${stored.request.turn_id}`;
}
function observedTurnSettlementKey(stored: StoredPendingPlayTurn): string {
  return `${keptTurnKey(stored)}:observed-terminal`;
}

function observedTurnSettled(stored: StoredPendingPlayTurn): boolean {
  try { return sessionStorage.getItem(observedTurnSettlementKey(stored)) === "1"; }
  catch { return false; }
}

function readRetainedRequests(world: string, includeRejected: boolean, keys: Iterable<string> = storageKeys(localStorage)) {
  const rejectedPrefix = REJECTED_REFERENCE_REQUEST_PREFIX + encodeURIComponent(world) + ":";
  const rejected: RetainedRejectedRequest[] = [];
  let rejectedIssues = 0;
  const prefix = `${pendingPlayTurnStorageKey(world)}:retained:`;
  const items: StoredPendingPlayTurn[] = [];
  let issues = 0;
  for (const key of keys) {
    if (includeRejected && key.startsWith(rejectedPrefix)) {
      try {
        const bytes = localStorage.getItem(key);
        if (bytes !== null) rejected.push(checkedRejectedReference(world, key, bytes));
      } catch { rejectedIssues++; }
      continue;
    }
    if (!key?.startsWith(prefix)) continue;
    try {
      const stored = parsePendingPlayTurn(world, localStorage.getItem(key));
      if (!stored || keptTurnKey(stored) !== key) throw new Error('Retained request identity differs.');
      items.push({...stored, storageKey: key});
    } catch { issues++; }
  }
  rejected.sort((a, b) => a.storageKey.localeCompare(b.storageKey));
  return { kept: { items, issues }, rejected, rejectedIssues };
}

const REJECTED_REFERENCE_REQUEST_PREFIX='dmb:rejected-authored-build:v1:';
const REJECTED_REFERENCE_CODES=['world_owner_unverified','build_source_unavailable','build_editor_context_changed','reviewed_step_unavailable','build_retry_unavailable'];
interface RetainedRejectedRequest {storageKey:string;reasonCode:string;stored:StoredPendingPlayTurn}
function rejectedReferenceKey(request:WorldBuildAgentTurnRequestV1){return `${REJECTED_REFERENCE_REQUEST_PREFIX}${encodeURIComponent(request.owner_scope.world_id)}:${encodeURIComponent(request.primary_work.object_id)}:${request.turn_id}`;}
function checkedRejectedReference(world:string,key:string,bytes:string):RetainedRejectedRequest{
 const value:unknown=JSON.parse(bytes);
 if(!hasExactKeys(value,['schema','world_id','document_id','turn_id','reason_code','original_bytes'])||value.schema!=='dmb_rejected_authored_build_request_v1'||value.world_id!==world||typeof value.original_bytes!=='string'||typeof value.reason_code!=='string'||!REJECTED_REFERENCE_CODES.includes(value.reason_code))throw new Error('A retained rejected request needs inspection. Its bytes were preserved.');
 const stored=parsePendingPlayTurn(world,value.original_bytes),r=stored?.request as WorldBuildAgentTurnRequestV1|undefined;
 if(!stored||r?.surface.surface_id!=='build'||(!r.build_authored_references&&value.reason_code!=='build_source_unavailable')||r.reviewed_step||r.primary_work.object_id!==value.document_id||r.turn_id!==value.turn_id||key!==rejectedReferenceKey(r))throw new Error('The retained rejection belongs to another request. Both copies were preserved.');
 return {storageKey:key,reasonCode:value.reason_code,stored};
}
function assertSavedTurnIdentity(stored: StoredPendingPlayTurn): void {
  const world = stored.request.owner_scope.world_id;
  const legacyBytes = localStorage.getItem(legacyPendingKey(world));
  const legacy = legacyBytes === null ? null : parsePendingPlayTurn(world, legacyBytes);
  if (legacy?.request.turn_id === stored.request.turn_id && legacy.serialized !== stored.serialized)
    throw new Error('Different saved requests use the same identity. Both copies were kept.');
  assertSavedTurnIdentities(world, [stored]);
}

function assertSavedTurnIdentities(
  world: string, items: StoredPendingPlayTurn[], keys: Iterable<string> = storageKeys(localStorage),
): void {
  if (!items.length) return;
  const byId = new Map<string, string>();
  for (const stored of items) {
    const id = stored.request.turn_id;
    const previous = byId.get(id);
    if (previous !== undefined && previous !== stored.serialized)
      throw new Error('Different saved requests use the same identity. Both copies were kept.');
    if (previous !== undefined) continue;
    byId.set(id, stored.serialized);
    const canonical = localStorage.getItem(canonicalPendingKey(world, id));
    if (canonical !== null && canonical !== stored.serialized)
      throw new Error('Different saved requests use the same identity. Both copies were kept.');
    const kept = localStorage.getItem(keptTurnKey(stored));
    if (kept !== null && kept !== stored.serialized)
      throw new Error('A retained request uses the same identity with different bytes. Both copies were kept.');
  }
  // Rejections can live under any page. Only inspect those matching a validated turn UUID.
  const prefix = REJECTED_REFERENCE_REQUEST_PREFIX + encodeURIComponent(world) + ':';
  for (const key of keys) {
    if (!key.startsWith(prefix)) continue;
    const expected = byId.get(key.slice(key.lastIndexOf(':') + 1));
    if (expected === undefined) continue;
    const bytes = localStorage.getItem(key);
    if (bytes === null || checkedRejectedReference(world, key, bytes).stored.serialized !== expected)
      throw new Error('A retained rejection differs from this request. Both copies were kept.');
  }
}

interface WorldPlanLocalProposalPosition {
  turnId: string;
  conversationId: string | null;
  afterSequence: number;
  ordinal: number;
}

interface WorldPlanLocalProposalOrderEnvelope {
  schema: typeof WORLD_PLAN_LOCAL_PROPOSAL_ORDER_SCHEMA;
  positions: WorldPlanLocalProposalPosition[];
}

type WorldConversationDisplayEvent =
  | { kind: "world"; turn: WorldAgentConversationHistoryTurn }
  | { kind: "proposal"; turn: AgentInteractionTurn; position: WorldPlanLocalProposalPosition };

interface WorldPlanPendingAskOrigin {
  worldId: string;
  documentId: string;
  objectRevision: number;
  workRevisionId: string;
  revisionN: number;
  contentSha256: string;
  pointerRevision: number;
  conversationId: string | null;
}

interface WorldPlanPendingAskEnvelope {
  schema: "dmb_world_plan_pending_ask_v1";
  request: WorldPlanAgentTurnRequestV1;
  origin: WorldPlanPendingAskOrigin;
  createdAt: string;
  replySend?: ReplySendCheckpoint;
}

type PendingAskClearedOrigin = Pick<
  WorldPlanPendingAskOrigin,
  "worldId" | "documentId" | "objectRevision" | "workRevisionId" | "revisionN" | "contentSha256"
>;

interface PendingAskClearedEventDetail {
  version: 1;
  key: string;
  origin: PendingAskClearedOrigin;
}

interface StoredPendingAsk {
  storageKey: string;
  serialized: string;
  envelope: WorldPlanPendingAskEnvelope | null;
  error: string | null;
}

interface ConfirmedTerminalFailureAsk {
  storageKey: string;
  serialized: string;
  historyTurnId: string;
  clientTurnId: string;
}

interface WorldPlanPendingNewConversation {
  schema: "dmb_world_pending_new_conversation_v1";
  worldId: string;
  documentId: string | null;
  request: WorldAgentNewConversationRequestV1;
}

interface SavedCommandResolution {
  schema: "dmb_world_saved_command_resolution_v1";
  worldId: string;
  documentId: string | null;
  originalKey: string;
  originalBytes: string;
  request: WorldCommandResolutionRequestV1;
}

function commandResolutionKey(envelope: WorldPlanPendingNewConversation): string {
  return `dmb:world-command-resolution:v1:${encodeURIComponent(envelope.worldId)}:${encodeURIComponent(envelope.documentId ?? "")}:${encodeURIComponent(envelope.request.command_id)}`;
}

interface StoredPendingNewConversation {
  storageKey: string;
  envelope: WorldPlanPendingNewConversation | null;
  error: string | null;
}

function pendingAskPrefix(worldId: string, documentId: string): string {
  return `${PENDING_ASK_STORAGE_PREFIX}${encodeURIComponent(worldId)}:${encodeURIComponent(documentId)}:`;
}

function pendingAskStorageKey(
  worldId: string,
  documentId: string,
  origin: WorldPlanPendingAskOrigin,
  turnId: string,
): string {
  const basis = [
    origin.objectRevision,
    origin.workRevisionId,
    origin.revisionN,
    origin.contentSha256,
    turnId,
  ].join("|");
  return `${pendingAskPrefix(worldId, documentId)}${encodeURIComponent(basis)}`;
}

function pendingNewConversationPrefix(worldId: string): string {
  return `${PENDING_NEW_CONVERSATION_STORAGE_PREFIX}${encodeURIComponent(worldId)}:`;
}

function pendingNewConversationStorageKey(worldId: string, commandId: string): string {
  return `${pendingNewConversationPrefix(worldId)}${encodeURIComponent(commandId)}`;
}

function readPrefixedStorage(prefix: string, keys: Iterable<string> = storageKeys(window.localStorage)): Array<{ storageKey: string; raw: string }> {
  const storage = window.localStorage;
  const matches: Array<{ storageKey: string; raw: string }> = [];
  for (const storageKey of keys) {
    if (!storageKey.startsWith(prefix)) continue;
    const raw = storage.getItem(storageKey);
    if (raw !== null) matches.push({ storageKey, raw });
  }
  return matches;
}

function parsePendingAsk(
  storageKey: string,
  raw: string,
  worldId: string,
  documentId: string,
): StoredPendingAsk {
  try {
    const value: unknown = JSON.parse(raw);
    if (!isRecord(value) || value.schema !== "dmb_world_plan_pending_ask_v1"
      || !isRecord(value.request) || !isRecord(value.origin)) {
      throw new Error("This saved Ask envelope is malformed and cannot be replayed safely.");
    }
    const request = value.request;
    const origin = value.origin;
    const primary = request.primary_work;
    if (request.schema !== "dmb_agent_turn_request_v1"
      || typeof request.client_thread_id !== "string"
      || typeof request.turn_id !== "string"
      || !isRecord(request.surface) || request.surface.surface_id !== "plan"
      || !isRecord(request.owner_scope) || request.owner_scope.kind !== "world"
      || request.owner_scope.world_id !== worldId
      || !isRecord(primary) || primary.kind !== "plan"
      || typeof primary.object_id !== "string" || primary.object_id !== documentId
      || !isRecord(request.graph_request) || request.graph_request.mode !== "none"
      || request.graph_selection !== null || typeof request.message !== "string"
      || (Object.prototype.hasOwnProperty.call(request, "playable_target")
        && !isPlanPlayableTarget(request.playable_target))
      || (Object.prototype.hasOwnProperty.call(request, "plan_context_policy")
        && !isWorldPlanContextPolicy(request.plan_context_policy))
      || (Object.hasOwn(request,'plan_requested_operation')&&(!['discuss','write_current_page'].includes(String(request.plan_requested_operation))
        ||!isRecord(request.plan_context_policy)||request.plan_context_policy.schema!=='dmb_plan_context_policy_v2'))
      || (Object.hasOwn(request,'authored_references')&&(!isAuthoredReferences(request.authored_references,worldId)
        ||request.authored_references.schema!=='dmb_authored_references_v2'||request.authored_references.references.length===0
        ||!isRecord(request.plan_context_policy)||request.plan_context_policy.schema!=='dmb_plan_context_policy_v2'))
      || (Object.hasOwn(request,'plan_authoring_capture')&&(!isPlanOpeningCapture(request.plan_authoring_capture)
        ||request.plan_authoring_capture.world_id!==worldId||request.plan_authoring_capture.document_id!==documentId
        ||request.plan_authoring_capture.base_revision!==primary.expected_revision
        ||request.plan_authoring_capture.base_content_sha256!==primary.expected_content_sha256
        ||request.plan_authoring_capture.conversation_id!==origin.conversationId
        ||request.plan_authoring_capture.expected_pointer_revision!==origin.pointerRevision))
      || origin.worldId !== worldId || origin.documentId !== documentId
      || !Number.isSafeInteger(origin.objectRevision)
      || typeof origin.workRevisionId !== "string"
      || !Number.isSafeInteger(origin.revisionN)
      || typeof origin.contentSha256 !== "string"
      || !Number.isSafeInteger(origin.pointerRevision)
      || !(origin.conversationId === null || typeof origin.conversationId === "string")
      || primary.expected_revision !== origin.objectRevision
      || primary.expected_revision_n !== origin.revisionN
      || primary.expected_content_sha256 !== origin.contentSha256
      || storageKey !== pendingAskStorageKey(worldId, documentId, origin as unknown as WorldPlanPendingAskOrigin, request.turn_id)) {
      throw new Error("This saved Ask envelope does not match its World, Plan, basis, or storage key.");
    }
    return {
      storageKey,
      serialized: raw,
      envelope: value as unknown as WorldPlanPendingAskEnvelope,
      error: null,
    };
  } catch (reason) {
    return {
      storageKey,
      serialized: raw,
      envelope: null,
      error: reason instanceof Error ? reason.message : "This saved Ask envelope is malformed.",
    };
  }
}

function isPendingAskClearedEventDetail(value: unknown): value is PendingAskClearedEventDetail {
  if (!isRecord(value) || Object.keys(value).sort().join(",") !== "key,origin,version"
    || value.version !== 1 || typeof value.key !== "string" || !isRecord(value.origin)) {
    return false;
  }
  const origin = value.origin;
  return Object.keys(origin).sort().join(",")
      === "contentSha256,documentId,objectRevision,revisionN,workRevisionId,worldId"
    && typeof origin.worldId === "string"
    && typeof origin.documentId === "string"
    && Number.isSafeInteger(origin.objectRevision)
    && typeof origin.workRevisionId === "string"
    && Number.isSafeInteger(origin.revisionN)
    && typeof origin.contentSha256 === "string"
    && value.key.startsWith(pendingAskPrefix(origin.worldId, origin.documentId));
}

type PendingAskClearResult =
  | { kind: "cleared" }
  | { kind: "changed" }
  | { kind: "unavailable"; message: string };

async function clearPendingAskIfUnchanged(stored: StoredPendingAsk, isCurrent: () => boolean = () => true): Promise<PendingAskClearResult> {
  const envelope = stored.envelope;
  if (!envelope) return { kind: "changed" };

  try {
    const remove = () => isCurrent() && removeConversationRequest(window.localStorage, stored.storageKey, stored.serialized);
    // Preserve Plan's existing no-lock behavior when the browser lacks Web Locks.
    const cleared = navigator.locks ? await withPendingTurnSlot(envelope.origin.worldId, remove) : remove();
    if (!cleared) return { kind: "changed" };
  } catch (reason) {
    return {
      kind: "unavailable",
      message: reason instanceof Error
        ? reason.message
        : "The Ask completed, but browser storage could not clear its local recovery envelope.",
    };
  }

  return { kind: "cleared" };
}

function dispatchPendingAskSettlement(stored: StoredPendingAsk, result: PendingAskClearResult): void {
  const envelope = stored.envelope;
  if (!envelope) return;
  const origin = envelope.origin;
  const eventName = result.kind === "cleared" ? PENDING_ASK_CLEARED_EVENT : PENDING_ASK_ACCEPTED_EVENT;
  window.dispatchEvent(new CustomEvent<PendingAskClearedEventDetail>(eventName, {
    detail: {
      version: 1,
      key: stored.storageKey,
      origin: {
        worldId: origin.worldId,
        documentId: origin.documentId,
        objectRevision: origin.objectRevision,
        workRevisionId: origin.workRevisionId,
        revisionN: origin.revisionN,
        contentSha256: origin.contentSha256,
      },
    },
  }));
}

function readPendingAsks(worldId: string, documentId: string): StoredPendingAsk[] {
  return readPrefixedStorage(pendingAskPrefix(worldId, documentId))
    .map(({ storageKey, raw }) => parsePendingAsk(storageKey, raw, worldId, documentId));
}

function parsePendingNewConversation(
  storageKey: string,
  raw: string,
  worldId: string,
): StoredPendingNewConversation {
  try {
    const value: unknown = JSON.parse(raw);
    if (!isRecord(value) || value.schema !== "dmb_world_pending_new_conversation_v1"
      || value.worldId !== worldId || !(value.documentId === null || typeof value.documentId === "string")
      || !isRecord(value.request) || value.request.schema !== "dmb_agent_new_conversation_v1"
      || typeof value.request.command_id !== "string"
      || !Number.isSafeInteger(value.request.expected_pointer_revision)
      || !(value.request.expected_active_conversation_id === null
        || typeof value.request.expected_active_conversation_id === "string")
      || storageKey !== pendingNewConversationStorageKey(worldId, value.request.command_id)) {
      throw new Error("This saved New Conversation command is malformed and cannot be replayed safely.");
    }
    return {
      storageKey,
      envelope: value as unknown as WorldPlanPendingNewConversation,
      error: null,
    };
  } catch (reason) {
    return {
      storageKey,
      envelope: null,
      error: reason instanceof Error ? reason.message : "This saved New Conversation command is malformed.",
    };
  }
}

function readPendingNewConversations(worldId: string, keys?: readonly string[]): StoredPendingNewConversation[] {
  return readPrefixedStorage(pendingNewConversationPrefix(worldId), keys)
    .map(({ storageKey, raw }) => parsePendingNewConversation(storageKey, raw, worldId));
}

type HistoryPointer = Pick<WorldAgentConversationHistoryResponse,
  "world_id" | "pointer_revision" | "active_conversation_id" | "conversation_id">;

function sameHistoryPointer(
  left: HistoryPointer | null,
  right: HistoryPointer,
): boolean {
  return Boolean(left
    && left.world_id === right.world_id
    && left.pointer_revision === right.pointer_revision
    && left.active_conversation_id === right.active_conversation_id
    && left.conversation_id === right.conversation_id);
}

function mergeHistoryTurns(
  older: WorldAgentConversationHistoryTurn[],
  latest: WorldAgentConversationHistoryTurn[],
): WorldAgentConversationHistoryTurn[] {
  const byId = new Map<string, WorldAgentConversationHistoryTurn>();
  for (const turn of older) byId.set(turn.turn_id, turn);
  for (const turn of latest) byId.set(turn.turn_id, turn);
  return [...byId.values()].sort((left, right) => left.sequence - right.sequence);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** Keep each displayed fact and source bound to one durable action and citation. */
function savedProposalGrounding(
  action: WorldPlanActionProjection,
  worldId: string,
  conversationId: string | null,
  pointerRevision: number | null,
): SavedProposalGrounding | null {
  const consultation = action.consultation;
  const result: unknown = consultation?.result;
  if (action.status !== "completed" || !consultation || !isRecord(result)
    || result.kind !== "proposal" || !conversationId || pointerRevision === null
    || action.basis.world_id !== worldId
    || consultation.receipt.origin_conversation_id !== conversationId
    || consultation.receipt.origin_pointer_revision !== pointerRevision) return null;
  const segments = result.answer_segments;
  const citationMap = result.citation_map;
  if (!Array.isArray(segments) || segments.length > 128
    || !segments.every((segment) => isRecord(segment)
      && (segment.kind === "graph_claim" || segment.kind === "connective"))) return null;
  const rawClaims = segments.filter((segment): segment is Record<string, unknown> =>
    isRecord(segment) && segment.kind === "graph_claim");
  if (citationMap === null && rawClaims.length === 0) return { action, claims: [] };
  if (!isRecord(citationMap) || citationMap.schema !== "dmb_graph_citation_map_v2"
    || !Array.isArray(citationMap.entries) || citationMap.entries.length !== rawClaims.length) return null;
  const citations = new Map<string, Record<string, unknown>>();
  for (const entry of citationMap.entries) {
    if (!isRecord(entry) || typeof entry.claim_id !== "string" || citations.has(entry.claim_id)
      || !Array.isArray(entry.evidence_ref_ids)
      || !entry.evidence_ref_ids.every((id) => typeof id === "string" && Boolean(id))
      || typeof entry.source_opened !== "boolean" || !Array.isArray(entry.source_read_ids)
      || !entry.source_read_ids.every((id) => typeof id === "string" && Boolean(id))
      || entry.source_opened !== (entry.source_read_ids.length > 0)) return null;
    citations.set(entry.claim_id, entry);
  }
  const targets = action.source_open_targets ?? [];
  if (!Array.isArray(targets) || targets.length > 64) return null;
  const claims: SavedProposalClaim[] = [];
  const seen = new Set<string>();
  for (const claim of rawClaims) {
    const claimId = claim.claim_id;
    if (typeof claimId !== "string" || !claimId || seen.has(claimId)
      || typeof claim.text !== "string" || !claim.text.trim()
      || !Array.isArray(claim.evidence_ref_ids)
      || !claim.evidence_ref_ids.every((id) => typeof id === "string" && Boolean(id))) return null;
    const citation = citations.get(claimId);
    if (!citation || citation.target_kind !== claim.target_kind || citation.target_id !== claim.target_id
      || citation.graph_revision !== claim.graph_revision
      || JSON.stringify(citation.evidence_ref_ids) !== JSON.stringify(claim.evidence_ref_ids)) return null;
    seen.add(claimId);
    claims.push({ claimId, text: claim.text, sourceOpened: citation.source_opened as boolean, targets: [] });
  }
  for (const target of targets) {
    if (!isRecord(target) || target.kind !== "evidence_anchor"
      || target.schema !== "dmb_agent_evidence_anchor_open_target_v1"
      || typeof target.claim_id !== "string" || typeof target.evidence_ref_id !== "string"
      || typeof target.anchor_id !== "string" || !target.anchor_id
      || typeof target.source_artifact_id !== "string" || !target.source_artifact_id
      || typeof target.source_revision_id !== "string" || !target.source_revision_id
      || !(target.source_name === null || (typeof target.source_name === "string" && target.source_name.trim()))
      || typeof target.native_world_id !== "string" || !target.native_world_id
      || target.managed_world_id !== worldId) return null;
    const citation = citations.get(target.claim_id);
    const claim = claims.find((item) => item.claimId === target.claim_id);
    if (!citation || !claim || target.graph_revision !== citation.graph_revision
      || !(citation.evidence_ref_ids as string[]).includes(target.evidence_ref_id)
      || (target.source_read_id !== null
        && !(citation.source_read_ids as string[]).includes(String(target.source_read_id)))) return null;
    claim.targets.push(target as WorldPlanSourceOpenTargetV2);
  }
  return { action, claims };
}

function isPlanPlayableTarget(value: unknown): value is WorldPlanSelectedPlayableTargetV1 {
  if (!isRecord(value)
    || Object.keys(value).length !== 3
    || value.schema !== "dmb_plan_playable_target_v1"
    || !["scene", "beat", "choice", "option"].includes(String(value.kind))
    || typeof value.id !== "string"
    || !/^(scene|beat|choice|option):[a-z0-9][a-z0-9._-]{0,127}$/.test(value.id)) return false;
  return value.id.startsWith(`${value.kind}:`);
}

function localProposalOrderStorageKey(namespace: string, threadId: string): string {
  return `${WORLD_PLAN_LOCAL_PROPOSAL_ORDER_PREFIX}${encodeURIComponent(namespace)}:${encodeURIComponent(threadId)}`;
}

function readLocalProposalOrder(storageKey: string): WorldPlanLocalProposalOrderEnvelope {
  const empty: WorldPlanLocalProposalOrderEnvelope = {
    schema: WORLD_PLAN_LOCAL_PROPOSAL_ORDER_SCHEMA,
    positions: [],
  };
  try {
    const raw = window.localStorage.getItem(storageKey);
    if (!raw) return empty;
    const parsed: unknown = JSON.parse(raw);
    if (!isRecord(parsed) || parsed.schema !== WORLD_PLAN_LOCAL_PROPOSAL_ORDER_SCHEMA || !Array.isArray(parsed.positions)) {
      return empty;
    }
    const positions = parsed.positions.filter((value): value is WorldPlanLocalProposalPosition =>
      isRecord(value)
      && typeof value.turnId === "string" && value.turnId.length > 0
      && (value.conversationId === null || (typeof value.conversationId === "string" && value.conversationId.length > 0))
      && Number.isSafeInteger(value.afterSequence) && (value.afterSequence as number) >= 0
      && Number.isSafeInteger(value.ordinal) && (value.ordinal as number) >= 0,
    );
    return { schema: WORLD_PLAN_LOCAL_PROPOSAL_ORDER_SCHEMA, positions };
  } catch {
    return empty;
  }
}

function appendLocalProposalPosition(
  storageKey: string,
  turnId: string,
  conversationId: string,
  afterSequence: number,
): boolean {
  try {
    const current = readLocalProposalOrder(storageKey);
    if (current.positions.some((position) => position.turnId === turnId)) return true;
    const ordinal = current.positions.reduce((largest, position) => Math.max(largest, position.ordinal), -1) + 1;
    const positions = [...current.positions, { turnId, conversationId, afterSequence, ordinal }]
      .slice(-AGENT_TURN_HISTORY_CAP);
    window.localStorage.setItem(storageKey, JSON.stringify({
      schema: WORLD_PLAN_LOCAL_PROPOSAL_ORDER_SCHEMA,
      positions,
    } satisfies WorldPlanLocalProposalOrderEnvelope));
    return true;
  } catch {
    return false;
  }
}

function buildWorldConversationDisplayEvents(
  history: WorldAgentConversationHistoryResponse | null,
  proposalTurns: AgentInteractionTurn[],
  positions: WorldPlanLocalProposalPosition[],
): { events: WorldConversationDisplayEvent[]; localActivity: AgentInteractionTurn[] } {
  const positionByTurnId = new Map(positions.map((position) => [position.turnId, position]));
  const proposals = [...proposalTurns]
    .filter((turn) => turn.planEdit)
    .reverse();
  const conversationId = history?.conversation_id ?? null;
  const inline: Array<{ turn: AgentInteractionTurn; position: WorldPlanLocalProposalPosition }> = [];
  const localActivity: AgentInteractionTurn[] = [];
  for (const turn of proposals) {
    const position = positionByTurnId.get(turn.turnId);
    if (position && conversationId && position.conversationId === conversationId) {
      inline.push({ turn, position });
    } else {
      localActivity.push(turn);
    }
  }
  inline.sort((left, right) => left.position.ordinal - right.position.ordinal);

  const events: WorldConversationDisplayEvent[] = [];
  const inserted = new Set<string>();
  const chronologicalTurns = [...(history?.turns ?? [])]
    .sort((left, right) => left.sequence - right.sequence);
  for (const turn of chronologicalTurns) {
    for (const proposal of inline) {
      if (!inserted.has(proposal.turn.turnId) && proposal.position.afterSequence < turn.sequence) {
        events.push({ kind: "proposal", turn: proposal.turn, position: proposal.position });
        inserted.add(proposal.turn.turnId);
      }
    }
    events.push({ kind: "world", turn });
  }
  for (const proposal of inline) {
    if (inserted.has(proposal.turn.turnId)) continue;
    events.push({ kind: "proposal", turn: proposal.turn, position: proposal.position });
  }
  return { events, localActivity };
}

function hasExactKeys(value: unknown, keys: readonly string[]): value is Record<string, unknown> {
  if (!isRecord(value)) return false;
  const actual = Object.keys(value);
  return actual.length === keys.length && keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
}

function isNullableString(value: unknown): value is string | null {
  return value === null || typeof value === "string";
}

function isPositiveRevision(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 1;
}

function localOperatorCredentialFailure(reason: unknown, nextStep: string): string | null {
  if (!(reason instanceof LiveApiError) || (reason.status !== 401 && reason.status !== 403)) return null;
  return `The local Agent and Graph session is missing or was rejected (HTTP ${reason.status}). Reconnect in Settings, then ${nextStep}.`;
}

function graphContextPreDispatchFailure(reason: unknown): string | null {
  if (!(reason instanceof LiveApiError)) return null;
  const failure: unknown = reason.planContextFailure;
  if (!isValidWorldPlanGraphContextFailure(failure, reason.code, reason.status)) return null;
  return `The server confirmed provider dispatch did not begin (${failure.failure_code}). ${reason.message} This Ask did not start and no answer was saved. Resolve the issue, then submit a new Ask if you want another attempt.`;
}

function readCommittedPlanBasis(
  value: unknown,
  worldId: string,
  documentId: string,
  expectedObjectRevision: number,
): WorldPlanAgentContentBasisV1 | null {
  if (!isRecord(value)
    || value.schema_version !== "dmb_workspace_committed_revision_v2"
    || value.scope_mode !== "world"
    || value.world_id !== worldId
    || value.campaign_id !== null
    || value.document_id !== documentId
    || value.kind !== "plan"
    || value.status !== "active"
    || value.object_revision !== expectedObjectRevision
    || !isPositiveRevision(value.object_revision)
    || !isPositiveRevision(value.revision_n)
    || typeof value.work_revision_id !== "string"
    || !value.work_revision_id.trim()
    || typeof value.markdown !== "string"
    || typeof value.content_sha256 !== "string"
    || !/^[0-9a-f]{64}$/.test(value.content_sha256)
    || typeof value.has_divergent_working_copy !== "boolean") return null;

  return {
    world_id: value.world_id,
    document_id: value.document_id,
    object_revision: value.object_revision,
    work_revision_id: value.work_revision_id,
    revision_n: value.revision_n,
    content_sha256: value.content_sha256,
    committed_status: "committed",
    has_divergent_working_copy: value.has_divergent_working_copy,
  };
}

function matchesCommittedPlanBasis(
  value: unknown,
  request: WorldPlanAgentTurnRequestV1,
): value is WorldPlanAgentContentBasisV1 {
  return hasExactKeys(value, [
    "world_id",
    "document_id",
    "object_revision",
    "work_revision_id",
    "revision_n",
    "content_sha256",
    "committed_status",
    "has_divergent_working_copy",
  ])
    && value.world_id === request.owner_scope.world_id
    && value.document_id === request.primary_work.object_id
    && value.object_revision === request.primary_work.expected_revision
    && value.revision_n === request.primary_work.expected_revision_n
    && value.content_sha256 === request.primary_work.expected_content_sha256
    && value.committed_status === "committed"
    && typeof value.work_revision_id === "string"
    && Boolean(value.work_revision_id.trim())
    && typeof value.has_divergent_working_copy === "boolean";
}

function isDurableReceiptReplayTrace(value: unknown, turnId: string): boolean {
  if (!isRecord(value)) return false;
  return value.schema === "dmb_agent_turn_trace_v1"
    && value.turn_id === turnId
    && value.runtime === "durable_receipt"
    && value.backend === "application_state"
    && value.mode === "replay"
    && value.status === "ok"
    && Array.isArray(value.model_calls)
    && value.model_calls.length === 0
    && value.conversation_context === "durable_replay"
    && Array.isArray(value.warnings)
    && value.warnings.includes("durable_turn_replay_no_provider_dispatch");
}

function planThreadNamespace(worldId: string, documentId: string): string {
  return `world-plan-agent:world:${encodeURIComponent(worldId)}:document:${encodeURIComponent(documentId)}`;
}

function isWorldPlanContextPolicy(value: unknown): value is NonNullable<WorldPlanAgentTurnRequestV1['plan_context_policy']> {
  return (hasExactKeys(value,["schema","policy"]) && value.schema==='dmb_plan_context_policy_v1' && value.policy==='auto_plan_world')
    || (hasExactKeys(value,["schema","policy","graph_source"]) && value.schema==='dmb_plan_context_policy_v2'
      && value.policy==='auto_plan_world' && value.graph_source==='reviewed_native_graph');
}

function isDigest(value: unknown): value is string {
  return typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
}

function isNonEmptyStringList(value: unknown): value is string[] {
  return Array.isArray(value)
    && value.length > 0
    && value.every((item) => typeof item === "string" && Boolean(item.trim()));
}

function isWorldPlanGraphReceipt(
  value: unknown,
  request?: WorldPlanAgentTurnRequestV1,
): value is WorldPlanGraphContextReceiptV1 {
  if (!hasExactKeys(value, [
    "schema",
    "receipt_serializer_version",
    "context_receipt_sha256",
    "plan_context_policy",
    "plan_basis",
    "playable_target",
    "graph_authority",
    "graph_packet",
    "assembled_input",
    "evidence_mode",
    "source_opened",
  ])
    || value.schema !== "dmb_agent_plan_world_graph_context_receipt_v1"
    || value.receipt_serializer_version !== "canonical-json-utf8-v1"
    || !isDigest(value.context_receipt_sha256)
    || !isWorldPlanContextPolicy(value.plan_context_policy)
    || value.evidence_mode !== "metadata_only"
    || value.source_opened !== false) return false;

  const basis = value.plan_basis;
  if (!hasExactKeys(basis, [
    "world_id", "document_id", "object_revision", "work_revision_id", "revision_n", "content_sha256",
  ])
    || typeof basis.world_id !== "string" || !basis.world_id.trim()
    || typeof basis.document_id !== "string" || !basis.document_id.trim()
    || !isPositiveRevision(basis.object_revision)
    || typeof basis.work_revision_id !== "string" || !basis.work_revision_id.trim()
    || !isPositiveRevision(basis.revision_n)
    || !isDigest(basis.content_sha256)) return false;

  const target = value.playable_target;
  if (target !== null && (!hasExactKeys(target, ["schema", "kind", "id", "marker_grammar_version"])
    || target.schema !== "dmb_plan_playable_target_receipt_v1"
    || !["scene", "beat", "choice", "option"].includes(String(target.kind))
    || typeof target.id !== "string" || !target.id.startsWith(`${String(target.kind)}:`)
    || !["v1", "v2"].includes(String(target.marker_grammar_version)))) return false;

  if (!isSurfaceGraphInput({ graph_authority: value.graph_authority, graph_packet: value.graph_packet,
    assembled_input: value.assembled_input }, basis.world_id, 'dmb_plan_world_graph_packet_v1',
    ['plan', 'history', 'graph', 'instructions', 'tools', 'message'])) return false;

  if (!request) return true;
  const requestedTarget = request.playable_target ?? null;
  return value.plan_context_policy.schema === request.plan_context_policy?.schema
    && value.plan_context_policy.policy === request.plan_context_policy?.policy
    && basis.world_id === request.owner_scope.world_id
    && basis.document_id === request.primary_work.object_id
    && basis.object_revision === request.primary_work.expected_revision
    && basis.revision_n === request.primary_work.expected_revision_n
    && basis.content_sha256 === request.primary_work.expected_content_sha256
    && (requestedTarget === null
      ? target === null
      : target !== null && target.kind === requestedTarget.kind && target.id === requestedTarget.id);
}

function isPlanEvidenceWork(value:unknown,request?:WorldPlanAgentTurnRequestV1):value is Record<string,unknown>&Pick<PlanSourceContextReceiptV1,'plan_basis'|'plan_context_policy'|'playable_target'> {
  if(!isRecord(value)||!isWorldPlanContextPolicy(value.plan_context_policy))return false;
  const b=value.plan_basis,t=value.playable_target;
  const text=(v:unknown):v is string=>typeof v==='string' && !!v.trim();
  if(!hasExactKeys(b,['world_id','document_id','object_revision','work_revision_id','revision_n','content_sha256'])
    || ![b.world_id,b.document_id,b.work_revision_id].every(text) || !isPositiveRevision(b.object_revision)
    || !isPositiveRevision(b.revision_n) || !isDigest(b.content_sha256)) return false;
  if(t!==null && (!hasExactKeys(t,['schema','kind','id','marker_grammar_version'])
    || t.schema!=='dmb_plan_playable_target_receipt_v1' || !['scene','beat','choice','option'].includes(String(t.kind))
    || !text(t.id) || !t.id.startsWith(`${String(t.kind)}:`) || !['v1','v2'].includes(String(t.marker_grammar_version)))) return false;
  if(!request) return true;
  return value.plan_context_policy.schema===request.plan_context_policy?.schema
    && value.plan_context_policy.policy===request.plan_context_policy?.policy
    && b.world_id===request.owner_scope.world_id && b.document_id===request.primary_work.object_id
    && b.object_revision===request.primary_work.expected_revision && b.revision_n===request.primary_work.expected_revision_n
    && b.content_sha256===request.primary_work.expected_content_sha256
    && (request.playable_target ? t!==null && t.kind===request.playable_target.kind && t.id===request.playable_target.id : t===null);
}

/** Validate source ownership without manufacturing an absent Graph authority. */
function isPlanSourceReceipt(value:unknown,request?:WorldPlanAgentTurnRequestV1):value is PlanSourceContextReceiptV1|PlanNativeContextReceiptV1 {
  const native=isRecord(value)&&value.schema==='dmb_plan_native_context_receipt_v1';
  if(!hasExactKeys(value,['schema','receipt_serializer_version','context_receipt_sha256','plan_context_policy',
    'plan_basis','playable_target','source_authority','graph_capability','assembled_input',...(native?['native_query']:[])])
    || (!native&&value.schema!=='dmb_plan_source_context_receipt_v1') || value.receipt_serializer_version!=='canonical-json-utf8-v1'
    || !isDigest(value.context_receipt_sha256) || !isWorldPlanContextPolicy(value.plan_context_policy)) return false;
  if(!isPlanEvidenceWork(value,request))return false;
  const b=value.plan_basis,t=value.playable_target,a=value.source_authority,input=value.assembled_input;
  if(!isNativeSourceAuthority(a,String(b.world_id))) return false;
  if(native && (value.graph_capability!==null || !isNativePlanQuery(value.native_query,String(b.world_id))))return false;
  const nq=value.native_query;
  if(native && request && isNativePlanQuery(nq,String(b.world_id)) && (nq.schema==='dmb_native_plan_query_v1'||nq.schema==='dmb_native_plan_query_v2') && nq.question!==request.message)return false;
  if(native && isNativePlanQuery(nq,String(b.world_id)) && (nq.schema==='dmb_native_plan_query_v1'||nq.schema==='dmb_native_plan_query_v2')
    && 'schema_version' in a && a.schema_version==='dmb_native_corpus_authority_v1' && ['native_world_id','binding_version','revision_id','domain_ref','profile_ref','acquisition_epoch'].some(key=>canonicalJson(a[key as keyof typeof a])!==canonicalJson(nq.authority[key as keyof typeof nq.authority])))return false;
  if(value.graph_capability!==null) {
    if(!isWorldPlanGraphReceipt(value.graph_capability,request)
      || canonicalJson(value.graph_capability.plan_basis)!==canonicalJson(b)
      || canonicalJson(value.graph_capability.playable_target)!==canonicalJson(t)
      || canonicalJson(value.graph_capability.plan_context_policy)!==canonicalJson(value.plan_context_policy)) return false;
    if('schema_version' in a && a.schema_version==='dmb_native_corpus_authority_v1'
      && (a.native_world_id!==value.graph_capability.graph_authority.native_world_id
        || a.binding_version!==value.graph_capability.graph_authority.binding_version)) return false;
  }
  if(!isNativeProviderInput(input,'plan_source_jev_initial_v1')) return false;
  return true;
}

function isWorldPlanGraphCompletion(
  value: unknown,
  receipt: WorldPlanGraphContextReceiptV1 | WorldBuildGraphReceiptV1,
): value is WorldPlanGraphCompletionV1 | WorldPlanGraphCompletionV2 | WorldBuildGraphCompletionV1 | import("../../api/types").SurfaceSourceCompletionV1 | import("../../api/types").SurfaceEvidenceCompletion {
  if (isRecord(value) && (value.schema === "dmb_surface_evidence_completion_v1" || value.schema === "dmb_surface_evidence_completion_v2" || (value.schema === "dmb_surface_evidence_completion_v3" || value.schema === "dmb_surface_evidence_completion_v4")))
    return receipt.schema === "dmb_agent_plan_world_graph_context_receipt_v1" && isSurfaceEvidenceCompletion(value, receipt.context_receipt_sha256, "plan") && surfaceEvidenceReceiptBound(value,receipt);
  if (isRecord(value) && value.schema === "dmb_surface_source_completion_v1")
    return receipt.schema === "dmb_agent_plan_world_graph_context_receipt_v1" && isSurfaceSourceCompletion(value, receipt.context_receipt_sha256, "plan");

  const build = receipt.schema === "dmb_build_graph_context_receipt_v1";
  const version = build || (isRecord(value) && value.schema === "dmb_plan_world_graph_completion_v2") ? 2 : 1;
  if (!hasExactKeys(value, [
    "schema", "context_receipt_sha256", "answer_basis", "answer_context_status", "answer_segments", "citation_map",
  ])
    || value.schema !== (build ? "dmb_build_graph_completion_v1" : `dmb_plan_world_graph_completion_v${version}`)
    || value.context_receipt_sha256 !== receipt.context_receipt_sha256
    || !(build ? ["saved_source", "saved_source_plus_world_graph"] : ["committed_plan", "committed_plan_plus_world_graph", "committed_plan_plus_session_evidence", "committed_plan_plus_world_graph_plus_session_evidence"]).includes(String(value.answer_basis))
    || !["graph_grounded", "graph_grounded_partial", ...(build ? ["source_only_insufficient_evidence", "source_only_graph_unused"] : ["plan_only_insufficient_evidence", "plan_only_graph_unused"])]
      .includes(String(value.answer_context_status))
    || !Array.isArray(value.answer_segments)
    || value.answer_segments.length < 1 || value.answer_segments.length > 128) return false;

  const graphClaims: Extract<WorldPlanGraphAnswerSegmentV1, { kind: "graph_claim" }>[] = [];
  let hasSessionEvidence = false;
  for (const segment of value.answer_segments) {
    if (!isRecord(segment) || typeof segment.kind !== "string") return false;
    if (segment.kind === "graph_claim") {
      if (!hasExactKeys(segment, ["kind", "claim_id", "text", "target_kind", "target_id", "graph_revision", "evidence_ref_ids"])
        || typeof segment.claim_id !== "string" || !segment.claim_id.trim()
        || typeof segment.text !== "string" || !segment.text.trim()
        || !["assertion", "relationship"].includes(String(segment.target_kind))
        || typeof segment.target_id !== "string" || !segment.target_id.trim()
        || segment.graph_revision !== receipt.graph_authority.graph_revision
        || !isNonEmptyStringList(segment.evidence_ref_ids) || segment.evidence_ref_ids.length > 64) return false;
      graphClaims.push(segment as unknown as Extract<WorldPlanGraphAnswerSegmentV1, { kind: "graph_claim" }>);
    } else if (segment.kind === "session_evidence_claim" && !build) {
      if (!hasExactKeys(segment, ["kind", "text", "run_id", "review_revision", "evidence_sha256"])
        || typeof segment.text !== "string" || !segment.text.trim() || segment.text.length > 4000
        || typeof segment.run_id !== "string" || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(segment.run_id)
        || typeof segment.review_revision !== "number" || !Number.isSafeInteger(segment.review_revision) || segment.review_revision < 1
        || typeof segment.evidence_sha256 !== "string" || !/^[0-9a-f]{64}$/.test(segment.evidence_sha256)
        || !segment.text.includes("/play?" + new URLSearchParams({world: receipt.plan_basis.world_id, run: segment.run_id, evidence_revision: String(segment.review_revision)}).toString())) return false;
      hasSessionEvidence = true;
    } else if (segment.kind === "saved_source_claim" && build) {
      if (!hasExactKeys(segment, ["kind", "text", "content_sha256"])
        || typeof segment.text !== "string" || !segment.text.trim()
        || segment.content_sha256 !== receipt.source_basis.content_sha256) return false;
    } else if (segment.kind === "plan_claim" && !build) {
      if (!hasExactKeys(segment, ["kind", "text", "plan_content_sha256"])
        || typeof segment.text !== "string" || !segment.text.trim()
        || segment.plan_content_sha256 !== receipt.plan_basis.content_sha256) return false;
    } else if (segment.kind === "proposal" && !build) {
      if (!hasExactKeys(segment, ["kind", "text", "label"])
        || typeof segment.text !== "string" || !segment.text.trim() || !["invented_idea", "image_prompt"].includes(String(segment.label))) return false;
    } else if (segment.kind === "connective") {
      if (!hasExactKeys(segment, ["kind", "text"]) || typeof segment.text !== "string" || !segment.text.trim()) return false;
    } else return false;
  }
  if (new Set(graphClaims.map((claim) => claim.claim_id)).size !== graphClaims.length) return false;

  const sourceBasis = build ? "saved_source" : "committed_plan";
  const graphBasis = build ? "saved_source_plus_world_graph" : "committed_plan_plus_world_graph";
  const expectedBasis = (graphClaims.length > 0 ? graphBasis : sourceBasis) + (hasSessionEvidence ? "_plus_session_evidence" : "");
  if (value.answer_basis !== expectedBasis) return false;

  const citationMap = value.citation_map;
  if (citationMap === null) {
    if (graphClaims.length > 0) return false;
  } else {
    if (!hasExactKeys(citationMap, ["schema", "context_receipt_sha256", "entries"])
      || citationMap.schema !== `dmb_graph_citation_map_v${version}`
      || citationMap.context_receipt_sha256 !== receipt.context_receipt_sha256
      || !Array.isArray(citationMap.entries)
      || citationMap.entries.length > 128
      || citationMap.entries.length !== graphClaims.length) return false;
    const entriesByClaimId = new Map<string, (WorldPlanGraphCitationMapV1 | WorldPlanGraphCitationMapV2)["entries"][number]>();
    for (const entry of citationMap.entries) {
      const readIds = isRecord(entry) ? entry.source_read_ids : undefined;
      if (!hasExactKeys(entry, ["claim_id", "target_kind", "target_id", "graph_revision", "evidence_ref_ids", "source_opened", ...(version === 2 ? ["source_read_ids"] : [])])
        || typeof entry.claim_id !== "string" || !entry.claim_id.trim()
        || !["assertion", "relationship"].includes(String(entry.target_kind))
        || typeof entry.target_id !== "string" || !entry.target_id.trim()
        || entry.graph_revision !== receipt.graph_authority.graph_revision
        || !isNonEmptyStringList(entry.evidence_ref_ids) || entry.evidence_ref_ids.length > 64
        || (version === 1 && entry.source_opened !== false)
        || (version === 2 && (
          typeof entry.source_opened !== "boolean"
          || !Array.isArray(readIds)
          || readIds.length > 16_384
          || readIds.some((id: unknown) => typeof id !== "string" || !id.trim() || id !== id.trim())
          || readIds.some((id: string, index: number) => index > 0 && id <= readIds[index - 1])
          || entry.source_opened !== (readIds.length > 0)
        ))
        || entriesByClaimId.has(entry.claim_id)) return false;
      entriesByClaimId.set(entry.claim_id, entry as unknown as (WorldPlanGraphCitationMapV1 | WorldPlanGraphCitationMapV2)["entries"][number]);
    }
    for (const claim of graphClaims) {
      const entry = entriesByClaimId.get(claim.claim_id);
      if (!entry
        || entry.target_kind !== claim.target_kind
        || entry.target_id !== claim.target_id
        || entry.graph_revision !== claim.graph_revision
        || entry.evidence_ref_ids.length !== claim.evidence_ref_ids.length
        || entry.evidence_ref_ids.some((ref, index) => ref !== claim.evidence_ref_ids[index])) return false;
    }
  }

  const status = value.answer_context_status as WorldPlanGraphAnswerContextStatusV1 | WorldBuildGraphAnswerStatus;
  if (status === (build ? "source_only_insufficient_evidence" : "plan_only_insufficient_evidence")) {
    // Build's controller may select source-only final evidence after sufficient
    // initial discovery. The initial packet is not the final writer exposure.
    return (build || (receipt.graph_packet.evidence_sufficiency_status === "insufficient"
      && receipt.assembled_input.packet_disposition === "omitted_insufficient"))
      && graphClaims.length === 0 && citationMap === null
      && value.answer_basis === expectedBasis;
  }
  if (status === (build ? "source_only_graph_unused" : "plan_only_graph_unused")) {
    return graphClaims.length === 0 && citationMap === null && value.answer_basis === expectedBasis;
  }
  return graphClaims.length > 0 && citationMap !== null && value.answer_basis === expectedBasis;
}

function isWorldPlanSourceOpenTargets(
  value: unknown,
  receipt: WorldPlanGraphContextReceiptV1 | WorldBuildGraphReceiptV1,
  completion: WorldPlanGraphCompletionV1 | WorldPlanGraphCompletionV2 | WorldBuildGraphCompletionV1 | import("../../api/types").SurfaceSourceCompletionV1 | import("../../api/types").SurfaceEvidenceCompletion | null,
): value is WorldPlanSourceOpenTargetV2[] {
  if (!Array.isArray(value) || value.length > 64) return false;
  const citations = completion && "citation_map" in completion ? completion.citation_map?.entries ?? [] : [];
  const byClaim = new Map(citations.map((citation) => [citation.claim_id, citation]));
  const seen = new Set<string>();
  const perClaim = new Map<string, number>();
  for (const target of value) {
    if (!isRecord(target)) return false;
    const evidence = target.kind === "evidence_anchor";
    if (!evidence && target.kind !== "related_recap_context") return false;
    const common = ["schema", "kind", "claim_id", "source_artifact_id", "source_revision_id", "source_name", "managed_world_id",
      "native_world_id", "binding_version", "scope_mode", "campaign_id", "focus", "admissibility", "graph_revision"];
    const variant = evidence
      ? ["anchor_id", "evidence_ref_id", "source_read_id", "read_outcome"]
      : ["context_anchor_id", "provenance_evidence_ref_id", "source_campaign_id", "source_uri", "content_sha256", "expected_session_id",
        "canonical_heading", "legacy_session_heading", "legacy_recap_marker", "selector_schema", "selector_policy"];
    if (!hasExactKeys(target, [...common, ...variant])
      || target.schema !== (evidence ? "dmb_agent_evidence_anchor_open_target_v1" : "dmb_agent_related_recap_context_open_target_v2")
      || typeof target.claim_id !== "string" || !target.claim_id
      || typeof target.source_artifact_id !== "string" || !target.source_artifact_id
      || typeof target.source_revision_id !== "string" || !target.source_revision_id
      || !(target.source_name === null || (typeof target.source_name === "string" && target.source_name.trim()))
      || target.managed_world_id !== (receipt.schema === "dmb_build_graph_context_receipt_v1" ? receipt.source_basis.world_id : receipt.plan_basis.world_id)
      || target.managed_world_id !== receipt.graph_authority.managed_world_id
      || target.native_world_id !== receipt.graph_authority.native_world_id
      || target.binding_version !== receipt.graph_authority.binding_version
      || target.scope_mode !== "world" || target.campaign_id !== null
      || !hasExactKeys(target.focus, ["kind", "session_id", "campaign_id"])
      || target.focus.kind !== "none" || target.focus.session_id !== null || target.focus.campaign_id !== null
      || target.admissibility !== "gm" || target.graph_revision !== receipt.graph_authority.graph_revision) return false;
    const citation = byClaim.get(target.claim_id);
    const evidenceId = evidence ? target.evidence_ref_id : target.provenance_evidence_ref_id;
    if (!citation || !citation.evidence_ref_ids.includes(String(evidenceId))
      || citation.graph_revision !== target.graph_revision) return false;
    if (evidence) {
      if (typeof target.anchor_id !== "string" || !target.anchor_id
        || typeof evidenceId !== "string" || !evidenceId
        || !(target.source_read_id === null || (typeof target.source_read_id === "string" && target.source_read_id))
        || !(target.read_outcome === null || ["enough", "partial", "truncated"].includes(String(target.read_outcome)))
        || (target.source_read_id === null) !== (target.read_outcome === null)
        || (target.source_read_id !== null && !("source_read_ids" in citation && citation.source_read_ids.includes(target.source_read_id)))) return false;
    } else if (typeof target.context_anchor_id !== "string" || !target.context_anchor_id.startsWith("dm-context-anchor:v2:")
      || !(target.source_campaign_id === null || (typeof target.source_campaign_id === "string" && target.source_campaign_id.trim()))
      || typeof target.source_uri !== "string" || !target.source_uri.startsWith("repo://")
      || typeof target.content_sha256 !== "string" || !/^[0-9a-f]{64}$/.test(target.content_sha256)
      || typeof target.expected_session_id !== "string" || !/^session-[1-9][0-9]*$/.test(target.expected_session_id)
      || target.canonical_heading !== `# Session ${target.expected_session_id.slice(8)} Recap`
      || target.legacy_session_heading !== `## Session ${target.expected_session_id.slice(8)}:`
      || target.legacy_recap_marker !== "**Recap**:"
      || target.selector_schema !== "dm_recap_context_section_selector_v2"
      || target.selector_policy !== "markdown-session-recap-v2") return false;
    const identity = `${target.kind}\u001f${target.claim_id}\u001f${evidence ? target.anchor_id : target.context_anchor_id}`;
    if (seen.has(identity)) return false;
    const count = (perClaim.get(target.claim_id) ?? 0) + 1;
    if (count > 64) return false;
    perClaim.set(target.claim_id, count);
    seen.add(identity);
  }
  return true;
}

function isWorldPlanRelatedRecapStatuses(
  value: unknown,
  completion: WorldPlanGraphCompletionV1 | WorldPlanGraphCompletionV2 | WorldBuildGraphCompletionV1 | import("../../api/types").SurfaceSourceCompletionV1 | import("../../api/types").SurfaceEvidenceCompletion | null,
): boolean {
  if (!Array.isArray(value) || value.length > 128) return false;
  const claims = new Set((completion?.citation_map?.entries ?? []).map((entry) => entry.claim_id));
  const seen = new Set<string>();
  for (const row of value) {
    if (!hasExactKeys(row, ["schema", "claim_id", "status", "choice_count"])
      || row.schema !== "dmb_agent_related_recap_context_status_v2"
      || typeof row.claim_id !== "string" || !claims.has(row.claim_id) || seen.has(row.claim_id)
      || !Number.isSafeInteger(row.choice_count) || (row.choice_count as number) < 0 || (row.choice_count as number) > 512
      || !(row.status === "available" ? row.choice_count === 1
        : row.status === "multiple_choices" ? (row.choice_count as number) > 1
          : row.status === "partial" ? (row.choice_count as number) > 0
            : row.status === "metadata_unavailable" ? (row.choice_count as number) >= 0
              : ["no_context", "overflow"].includes(String(row.status)) && row.choice_count === 0)) return false;
    seen.add(row.claim_id);
  }
  return true;
}

function isWorldPlanEvidenceAnchorStatuses(
  value: unknown,
  completion: WorldPlanGraphCompletionV1 | WorldPlanGraphCompletionV2 | WorldBuildGraphCompletionV1 | import("../../api/types").SurfaceSourceCompletionV1 | import("../../api/types").SurfaceEvidenceCompletion | null,
): boolean {
  if (!Array.isArray(value) || value.length > 128) return false;
  const claims = new Set((completion?.citation_map?.entries ?? []).map((entry) => entry.claim_id));
  const seen = new Set<string>();
  for (const row of value) {
    if (!hasExactKeys(row, ["schema", "claim_id", "status", "target_count"])
      || row.schema !== "dmb_agent_evidence_anchor_status_v1"
      || typeof row.claim_id !== "string" || !claims.has(row.claim_id) || seen.has(row.claim_id)
      || !Number.isSafeInteger(row.target_count) || (row.target_count as number) < 0 || (row.target_count as number) > 64
      || !(["available", "partial"].includes(String(row.status))
        ? (row.target_count as number) > 0
        : ["no_anchor", "overflow"].includes(String(row.status)) && row.target_count === 0)) return false;
    seen.add(row.claim_id);
  }
  return true;
}

function isSharedPlanWork(work:unknown,request?:WorldPlanAgentTurnRequestV1):work is Extract<import('../../api/types').SurfaceNativeWorkContextV1,{surface_id:'plan'}> {
  return hasExactKeys(work,['surface_id','plan_basis','plan_context_policy','playable_target'])&&work.surface_id==='plan'
    &&isPlanEvidenceWork(work,request)&&work.plan_context_policy.schema==='dmb_plan_context_policy_v2';
}
function isSharedPlanReceipt(value:unknown,request?:WorldPlanAgentTurnRequestV1):value is import('../../api/types').PlanSurfaceNativeContextResponseV1['receipt'] {
  return isSurfaceNativeReceipt(value,(work):work is Extract<import('../../api/types').SurfaceNativeWorkContextV1,{surface_id:'plan'}>=>isSharedPlanWork(work,request))
    &&(!request||value.native_query.schema==='dmb_native_plan_query_unavailable_v1'||value.native_query.question===request.message);
}
function planEvidenceWork(receipt:PlanSourceContextReceiptV1|PlanNativeContextReceiptV1|WorldPlanGraphContextReceiptV1|import('../../api/types').PlanSurfaceNativeContextResponseV1['receipt']) {
  return receipt.schema==='dmb_surface_native_context_receipt_v1'?receipt.work_context:receipt;
}
function isHistoryPlanReceiptKind(value:unknown):value is Parameters<typeof planEvidenceWork>[0] {
  return isRecord(value)&&['dmb_agent_plan_world_graph_context_receipt_v1','dmb_plan_source_context_receipt_v1','dmb_plan_native_context_receipt_v1','dmb_surface_native_context_receipt_v1'].includes(String(value.schema))
    &&(value.schema!=='dmb_surface_native_context_receipt_v1'||isSharedPlanReceipt(value));
}

function isWorldPlanContextProjection(
  value: unknown,
  request?: WorldPlanAgentTurnRequestV1,
  historyTurn = false,
): value is WorldPlanAgentPlanContextV2 {
  if(isRecord(value)&&value.schema==='dmb_agent_surface_native_context_response_v1') {
    return isSurfaceNativeContext(value,
      (work):work is Extract<import('../../api/types').SurfaceNativeWorkContextV1,{surface_id:'plan'}>=>isSharedPlanWork(work,request),
      isWorldPlanGraphExecution,historyTurn)
      &&(!request||value.receipt.native_query.schema==='dmb_native_plan_query_unavailable_v1'||value.receipt.native_query.question===request.message);
  }
  if(isRecord(value) && (value.schema==='dmb_agent_plan_source_context_response_v1' || value.schema==='dmb_agent_plan_native_context_response_v1')) {
    const optional=['source_open_targets','evidence_anchor_statuses','related_recap_context_statuses','delivery_replay']
      .filter(key=>Object.hasOwn(value,key));
    if(!hasExactKeys(value,['schema','receipt','completion','execution',...optional]) || !isPlanSourceReceipt(value.receipt,request)
      || (value.completion!==null && (!isRecord(value.completion) || !(['dmb_surface_evidence_completion_v6','dmb_surface_evidence_completion_v7'].includes(String(value.completion.schema))&&value.schema==='dmb_agent_plan_native_context_response_v1'||value.completion.schema==='dmb_surface_evidence_completion_v5'&&value.schema==='dmb_agent_plan_source_context_response_v1')
        || !isSurfaceEvidenceCompletion(value.completion,value.receipt.context_receipt_sha256,'plan')
        || !surfaceEvidenceReceiptBound(value.completion,value.receipt)))
      || (value.execution!==null && !isWorldPlanGraphExecution(value.execution))
      || ['source_open_targets','evidence_anchor_statuses','related_recap_context_statuses'].some(key=>Object.hasOwn(value,key)
        && (!Array.isArray(value[key]) || value[key].length!==0))
      || (Object.hasOwn(value,'delivery_replay') && typeof value.delivery_replay!=='boolean')) return false;
    return historyTurn || Object.hasOwn(value,'delivery_replay') && value.completion!==null;
  }
  const required = ["schema", "receipt", "completion", "execution"];
  if (isRecord(value) && Object.prototype.hasOwnProperty.call(value, "source_open_targets")) required.push("source_open_targets");
  if (isRecord(value) && Object.prototype.hasOwnProperty.call(value, "evidence_anchor_statuses")) required.push("evidence_anchor_statuses");
  if (isRecord(value) && Object.prototype.hasOwnProperty.call(value, "related_recap_context_statuses")) required.push("related_recap_context_statuses");
  const allowed = historyTurn && isRecord(value) && !Object.prototype.hasOwnProperty.call(value, "delivery_replay")
    ? required
    : [...required, "delivery_replay"];
  if (!hasExactKeys(value, allowed)
    || value.schema !== "dmb_agent_plan_world_graph_context_response_v2"
    || !isWorldPlanGraphReceipt(value.receipt, request)
    || (value.completion !== null && !isWorldPlanGraphCompletion(value.completion, value.receipt))
    || (Object.prototype.hasOwnProperty.call(value, "source_open_targets")
      && !isWorldPlanSourceOpenTargets(value.source_open_targets, value.receipt, value.completion))
    || (Object.prototype.hasOwnProperty.call(value, "evidence_anchor_statuses")
      && !isWorldPlanEvidenceAnchorStatuses(value.evidence_anchor_statuses, value.completion))
    || (Object.prototype.hasOwnProperty.call(value, "related_recap_context_statuses")
      && !isWorldPlanRelatedRecapStatuses(value.related_recap_context_statuses, value.completion))
    || (value.execution !== null && !isWorldPlanGraphExecution(value.execution))
    || (Object.prototype.hasOwnProperty.call(value, "delivery_replay") && typeof value.delivery_replay !== "boolean")) return false;
  if (!historyTurn && (!Object.prototype.hasOwnProperty.call(value, "delivery_replay")
    || value.completion === null)) return false;
  return true;
}

function isRulesUnclaimedContext(value: unknown, worldId: string,
  request?: WorldPlanAgentTurnRequestV1 | WorldPlayAgentTurnRequestV1 | WorldBuildAgentTurnRequestV1,
  provenance?: unknown,question?:unknown): value is RulesUnclaimedContext {
  if (!hasExactKeys(value, ['schema', 'receipt', 'execution', 'delivery_replay',...(isRecord(value)&&Object.hasOwn(value,'completion')?['completion']:[])])
    || value.schema !== 'dmb_agent_rules_unclaimed_context_v1' || typeof value.delivery_replay !== 'boolean'
    || !isWorldPlanGraphExecution(value.execution) || value.execution.claimability !== 'completed'
    || value.execution.authorization_state !== 'response_received' || !isRecord(value.receipt)) return false;
  const receipt = value.receipt;
  if(receipt.schema==='dmb_surface_native_context_receipt_v1'||receipt.schema==='dmb_build_pending_context_receipt_v1') {
    if (!request && isRecord(provenance) && provenance.surface_resolution === "resolved"
        && (provenance.surface_id === "build" || provenance.surface_id === "plan")
        && isRecord(provenance.primary_work) && provenance.primary_work.resolution === "absent"
        && isSurfaceNativeReceipt(receipt, worldDiscussionWork(worldId, provenance.surface_id))) {
      const query = receipt.native_query;
      return value.completion == null && query !== null && (query.schema === "dmb_native_plan_query_unavailable_v1"
        || "question" in query && query.question === question);
    }
    if(isSharedBuildReceipt(receipt,worldId)) {
      if(value.completion!==undefined&&value.completion!==null&&(!isSurfaceNativeCompletion(value.completion,receipt)
        ||value.completion.answer_segments.length!==0||value.completion.collaboration===null||value.completion.answer_context_status!=='discussion'))return false;
      if(request&&(request.primary_work.kind!=='build'||!buildReceiptMatchesRequest(receipt,request as WorldBuildAgentTurnRequestV1)))return false;
      return provenance===undefined||isRecord(provenance)&&isHistoryBuildReceiptBound(receipt,provenance,worldId,question);
    }
    if(value.completion!==undefined&&value.completion!==null)return false;
    if(isSharedPlayReceipt(receipt,request?.primary_work.kind==='run'?request as WorldPlayAgentTurnRequestV1:undefined))
      return (!request||request.primary_work.kind==='run')&&receipt.work_context.play_basis.world_id===worldId
        &&(provenance===undefined||isPlayContextProvenanceBound(receipt,provenance,worldId));
    if(!isSharedPlanReceipt(receipt,request?.primary_work.kind==='plan'?request as WorldPlanAgentTurnRequestV1:undefined)
      ||request&&request.primary_work.kind!=='plan'||receipt.work_context.plan_basis.world_id!==worldId)return false;
    return provenance===undefined||isHistoryPlanReceiptBound(receipt,provenance,worldId,question);
  }
  if(value.completion!==undefined&&value.completion!==null)return false;
  if (receipt.schema === 'dmb_play_world_graph_context_receipt_v1') {
    if (request && request.primary_work.kind !== 'run') return false;
    return isWorldPlayGraphReceipt(receipt, request as WorldPlayAgentTurnRequestV1 | undefined)
      && receipt.play_basis.world_id === worldId
      && (provenance === undefined || isPlayContextProvenanceBound(receipt, provenance, worldId));
  }
  if (receipt.schema === 'dmb_agent_plan_world_graph_context_receipt_v1' || (receipt.schema==='dmb_plan_source_context_receipt_v1' || receipt.schema==='dmb_plan_native_context_receipt_v1')) {
    if (request && request.primary_work.kind !== 'plan') return false;
    return (isWorldPlanGraphReceipt(receipt, request as WorldPlanAgentTurnRequestV1 | undefined) || isPlanSourceReceipt(receipt, request as WorldPlanAgentTurnRequestV1 | undefined))
      && receipt.plan_basis.world_id === worldId
      && (provenance === undefined || isHistoryPlanReceiptBound(receipt, provenance, worldId));
  }
  if (request && request.primary_work.kind !== 'build') return false;
  return isBuildGraphReceipt(receipt, worldId)
    && (request === undefined || receipt.source_basis.document_id === request.primary_work.object_id
      && receipt.source_basis.registry_revision === request.primary_work.expected_revision
      && receipt.source_basis.content_sha256 === (request as WorldBuildAgentTurnRequestV1).primary_work.expected_content_sha256)
    && (provenance === undefined || isRecord(provenance) && isHistoryBuildReceiptBound(receipt, provenance, worldId));
}

function rulesContextForTurn(turn: WorldAgentConversationHistoryTurn): RulesAnswerContext | undefined {
  return 'schema' in turn && (turn.schema === 'dmb_agent_conversation_history_mixed_turn_v1' || turn.schema === 'dmb_agent_conversation_history_play_rules_turn_v1') ? turn.rules_context : undefined;
}
function graphContextForTurn(turn: WorldAgentConversationHistoryTurn) {
  const rules=rulesContextForTurn(turn);
  if(rules)return rules.base_context??(rules.unclaimed_context?.completion?rules.unclaimed_context:undefined);
  return turn.knowledge_context ?? ("play_context" in turn ? turn.play_context : "plan_context" in turn ? turn.plan_context : undefined);
}

function hasObjectOnlyBuildReply(turn: WorldAgentConversationHistoryTurn): boolean {
  const completion=graphContextForTurn(turn)?.completion;
  return turn.provenance.surface_id==='build'&&turn.lifecycle_status==='completed'&&turn.assistant_text===''
    &&completion!==undefined&&completion!==null&&'collaboration' in completion
    &&completion.answer_segments.length===0&&completion.collaboration!==null;

}



function isSharedBuildWork(work:unknown,worldId:string):work is Extract<import('../../api/types').SurfaceNativeWorkContextV1,{surface_id:'build'}> {
  return hasExactKeys(work,['surface_id','source_basis'])&&work.surface_id==='build'&&isBuildSourceBasis(work.source_basis,worldId);
}
function buildSourceBasis(receipt:WorldBuildGraphReceiptV1|import('../../api/types').BuildSurfaceNativeContextResponseV1['receipt']|import('../../api/types').BuildPendingContextReceiptV1) {
  return receipt.schema==='dmb_surface_native_context_receipt_v1'||receipt.schema==='dmb_build_pending_context_receipt_v1'?receipt.work_context.source_basis:receipt.source_basis;
}
function observedBuildConversation(receipt:unknown):unknown {
  if(!isRecord(receipt))return undefined;
  if(receipt.schema==='dmb_build_pending_context_receipt_v1')return receipt.conversation_observation;
  if(receipt.schema==='dmb_surface_native_context_receipt_v1'&&isRecord(receipt.native_query)
    &&receipt.native_query.schema==='dmb_native_build_request_query_v1')return receipt.native_query.conversation_observation;
  return undefined;
}
function buildReceiptMatchesRequest(receipt:WorldBuildGraphReceiptV1|import('../../api/types').BuildSurfaceNativeContextResponseV1['receipt']|import('../../api/types').BuildPendingContextReceiptV1,request:WorldBuildAgentTurnRequestV1):boolean {
  const source=buildSourceBasis(receipt);
  const observed=observedBuildConversation(receipt);
  return source.world_id===request.owner_scope.world_id&&source.document_id===request.primary_work.object_id
    &&source.registry_revision===request.primary_work.expected_revision&&source.content_sha256===request.primary_work.expected_content_sha256
    &&(observed===undefined||!request.build_draft_context
      ||isRecord(observed)&&observed.conversation_id===request.build_draft_context.conversation_id
        &&observed.pointer_revision===request.build_draft_context.expected_pointer_revision)
    &&(receipt.schema!=='dmb_surface_native_context_receipt_v1'||receipt.native_query.schema==='dmb_native_plan_query_unavailable_v1'||receipt.native_query.question===request.message);
}
function buildReceiptMatchesGraph(receipt:WorldBuildGraphReceiptV1|import('../../api/types').BuildSurfaceNativeContextResponseV1['receipt']|import('../../api/types').BuildPendingContextReceiptV1,graph:{status:unknown;world_id:unknown;revision_id:unknown}):boolean {
  if(observedBuildConversation(receipt)!==undefined)return isRecord(graph)&&graph.status==='not_requested'
    &&Object.entries(graph).every(([key,value])=>key==='status'||value===null);
  if(receipt.schema==='dmb_surface_native_context_receipt_v1')return 'authority' in receipt.native_query
    &&receipt.native_query.authority?.native_world_id===graph.world_id&&receipt.native_query.authority?.revision_id===graph.revision_id;
  if(receipt.schema==='dmb_build_pending_context_receipt_v1')return false;
  return receipt.graph_authority.native_world_id===graph.world_id&&receipt.graph_authority.graph_revision===graph.revision_id;
}
function isSharedBuildReceipt(value:unknown,worldId:string):value is import('../../api/types').BuildSurfaceNativeContextResponseV1['receipt']|import('../../api/types').BuildPendingContextReceiptV1 {
  if(isBuildPendingReceipt(value,(work):work is Extract<import('../../api/types').SurfaceNativeWorkContextV1,{surface_id:'build'}>=>isSharedBuildWork(work,worldId)))return true;
  return isSurfaceNativeReceipt(value,(work):work is Extract<import('../../api/types').SurfaceNativeWorkContextV1,{surface_id:'build'}>=>isSharedBuildWork(work,worldId));
}

function isBuildGraphReceipt(value: unknown, worldId: string): value is WorldBuildGraphReceiptV1 {
  if (!hasExactKeys(value, ['schema', 'receipt_serializer_version', 'context_receipt_sha256', 'source_basis', 'graph_authority', 'graph_packet', 'assembled_input', 'evidence_mode', 'source_opened'])
    || value.schema !== 'dmb_build_graph_context_receipt_v1' || value.receipt_serializer_version !== 'canonical-json-utf8-v1'
    || !isDigest(value.context_receipt_sha256) || !isRecord(value.source_basis) || !isRecord(value.graph_authority)
    || value.evidence_mode !== 'metadata_only' || value.source_opened !== false) return false;
  const source = value.source_basis;
  const authority = value.graph_authority;
  if (!hasExactKeys(source, ["world_id", "document_id", "registry_revision", "content_sha256", "visibility"])
    || source.world_id !== worldId || typeof source.document_id !== "string" || !source.document_id
    || !isPositiveRevision(source.registry_revision) || typeof source.content_sha256 !== "string"
    || !/^[0-9a-f]{64}$/.test(source.content_sha256) || !["internal", "player_safe"].includes(String(source.visibility))
    || authority.managed_world_id !== worldId || typeof authority.native_world_id !== "string" || !authority.native_world_id
    || !isPositiveRevision(authority.binding_version) || authority.scope_mode !== "world" || authority.campaign_id !== null
    || typeof authority.graph_revision !== "string" || !authority.graph_revision
    || authority.admissibility_version !== "gm-v1") return false;
  return isSurfaceGraphInput({ graph_authority: value.graph_authority, graph_packet: value.graph_packet,
    assembled_input: value.assembled_input }, worldId, 'dmb_plan_world_graph_packet_v1',
    ['plan', 'history', 'graph', 'instructions', 'tools', 'message']);
}

function isBuildKnowledgeContext(value: unknown, worldId: string, historyTurn=false): value is WorldBuildKnowledgeContext {
  if(isRecord(value)&&value.schema==='dmb_agent_build_pending_context_response_v1')
    return isBuildPendingContext(value,(work):work is Extract<import('../../api/types').SurfaceNativeWorkContextV1,{surface_id:'build'}>=>isSharedBuildWork(work,worldId),isWorldPlanGraphExecution,historyTurn);
  if(isRecord(value)&&value.schema==='dmb_agent_surface_native_context_response_v1')
    return isSurfaceNativeContext(value,(work):work is Extract<import('../../api/types').SurfaceNativeWorkContextV1,{surface_id:'build'}>=>isSharedBuildWork(work,worldId),isWorldPlanGraphExecution,historyTurn);
  const required = ["saved_source_name", "schema", "receipt", "completion", "execution", "delivery_replay", "source_open_targets", "evidence_anchor_statuses", "related_recap_context_statuses"];
  if (isRecord(value) && Object.prototype.hasOwnProperty.call(value, "saved_source_sections")) required.push("saved_source_sections");
  if (!hasExactKeys(value, required)
    || !(value.saved_source_name === null || (typeof value.saved_source_name === "string" && !!value.saved_source_name.trim()))
    || value.schema !== "dmb_build_graph_context_response_v1" || !isRecord(value.receipt)
    || value.receipt.schema !== "dmb_build_graph_context_receipt_v1"
    || !isRecord(value.receipt.source_basis) || !isRecord(value.receipt.graph_authority)
    || !isRecord(value.receipt.graph_packet) || !isRecord(value.receipt.assembled_input)
    || typeof value.receipt.context_receipt_sha256 !== "string" || !/^[0-9a-f]{64}$/.test(value.receipt.context_receipt_sha256)
    || typeof value.delivery_replay !== "boolean") return false;
  const source = value.receipt.source_basis;
  const authority = value.receipt.graph_authority;
  if (!hasExactKeys(source, ["world_id", "document_id", "registry_revision", "content_sha256", "visibility"])
    || source.world_id !== worldId || typeof source.document_id !== "string" || !source.document_id
    || !isPositiveRevision(source.registry_revision) || typeof source.content_sha256 !== "string"
    || !/^[0-9a-f]{64}$/.test(source.content_sha256) || !["internal", "player_safe"].includes(String(source.visibility))
    || authority.managed_world_id !== worldId || typeof authority.native_world_id !== "string" || !authority.native_world_id
    || !isPositiveRevision(authority.binding_version) || authority.scope_mode !== "world" || authority.campaign_id !== null
    || typeof authority.graph_revision !== "string" || !authority.graph_revision
    || authority.admissibility_version !== "gm-v1") return false;
  const receipt = value.receipt as unknown as WorldBuildGraphReceiptV1;
  if (Object.prototype.hasOwnProperty.call(value, "saved_source_sections")
    && !isSavedSectionTargets(value.saved_source_sections, receipt.source_basis, value.completion)) return false;
  if (isRecord(value.completion) && value.completion.schema === "dmb_build_image_preparation_completion_v1") {
    return isBuildImageCompletion(value.completion, receipt.context_receipt_sha256)
      && (value.execution === null || isWorldPlanGraphExecution(value.execution))
      && [value.source_open_targets, value.evidence_anchor_statuses, value.related_recap_context_statuses]
        .every(items => Array.isArray(items) && items.length === 0);
  }
  if (isRecord(value.completion) && value.completion.schema === "dmb_build_authoring_completion_v1") {
    return isBuildAuthoringCompletion(value.completion, receipt.context_receipt_sha256)
      && (value.execution === null || isWorldPlanGraphExecution(value.execution))
      && [value.source_open_targets, value.evidence_anchor_statuses, value.related_recap_context_statuses]
        .every(items => Array.isArray(items) && items.length === 0);
  }
  if (isRecord(value.completion) && ["dmb_build_intentional_response_completion_v3","dmb_build_intentional_response_completion_v2","dmb_build_intentional_response_completion_v1", "dmb_build_relationship_review_completion_v3","dmb_build_relationship_review_completion_v2", "dmb_build_relationship_review_completion_v1", "dmb_build_graph_completion_v2", "dmb_build_graph_completion_v3", "dmb_build_draft_context_completion_v1", "dmb_build_related_page_completion_v1", "dmb_build_collaboration_completion_v1", "dmb_build_connected_page_review_completion_v1"].includes(String(value.completion.schema))) {
    return isBuildSourceCompletion(value.completion, receipt.context_receipt_sha256, source.content_sha256, source.world_id)
      && (value.execution === null || isWorldPlanGraphExecution(value.execution))
      && [value.source_open_targets, value.evidence_anchor_statuses, value.related_recap_context_statuses]
        .every(items => Array.isArray(items) && items.length === 0);
  }
  if ((value.completion !== null && !isWorldPlanGraphCompletion(value.completion, receipt))
    || (value.execution !== null && !isWorldPlanGraphExecution(value.execution))) return false;
  const completion = value.completion as WorldBuildGraphCompletionV1 | null;
  return isWorldPlanSourceOpenTargets(value.source_open_targets, receipt, completion)
    && isWorldPlanEvidenceAnchorStatuses(value.evidence_anchor_statuses, completion)
    && isWorldPlanRelatedRecapStatuses(value.related_recap_context_statuses, completion);
}

function isHistoryBuildReceiptBound(receipt: WorldBuildGraphReceiptV1|import('../../api/types').BuildSurfaceNativeContextResponseV1['receipt']|import('../../api/types').BuildPendingContextReceiptV1, provenance: Record<string, unknown>, worldId: string,question?:unknown): boolean {
  if (!isRecord(provenance.primary_work) || !Array.isArray(provenance.supporting_work)) return false;
  const source = buildSourceBasis(receipt);
  if(!isBuildSourceBasis(source,worldId))return false;
  const ref = provenance.primary_work;
  const primaryBound=provenance.world_id===worldId&&provenance.surface_id==='build'&&provenance.surface_resolution==='resolved'
    &&ref.resolution==='resolved'&&ref.kind==='build'&&ref.object_id===source.document_id
    &&ref.revision===String(source.registry_revision)&&ref.content_sha256===source.content_sha256
    &&ref.object_revision===null&&ref.work_revision_id===null&&ref.revision_n===null;
  if(receipt.schema==='dmb_build_pending_context_receipt_v1')return primaryBound&&isSharedBuildReceipt(receipt,worldId);
  if(receipt.schema==='dmb_surface_native_context_receipt_v1')return primaryBound&&isSharedBuildReceipt(receipt,worldId)
    &&(question===undefined||receipt.native_query.schema==='dmb_native_plan_query_unavailable_v1'||receipt.native_query.question===question);
  const authority = receipt.graph_authority;
  const bindings: [string, string, string][] = [
    ["dmb_build_source_visibility_v1", source.visibility, "1"],
    ["dmb_build_graph_binding_v1", authority.native_world_id, String(authority.binding_version)],
    ["world_graph_revision", authority.native_world_id, authority.graph_revision],
  ];
  return primaryBound
    && bindings.every(([kind, objectId, revision]) => {
      const matches = (provenance.supporting_work as unknown[]).filter(item => isRecord(item) && item.kind === kind);
      return matches.length === 1 && isRecord(matches[0]) && matches[0].resolution === "resolved"
        && matches[0].object_id === objectId && matches[0].revision === revision;
    });
}

function isHistoryReference(value: unknown): boolean {
  return hasExactKeys(value, [
    "resolution", "kind", "object_id", "revision", "content_sha256", "object_revision", "work_revision_id", "revision_n",
  ])
    && ["resolved", "absent", "unresolved", "unavailable"].includes(String(value.resolution))
    && isNullableString(value.kind)
    && isNullableString(value.object_id)
    && isNullableString(value.revision)
    && isNullableString(value.content_sha256)
    && (value.object_revision === null || isPositiveRevision(value.object_revision))
    && isNullableString(value.work_revision_id)
    && (value.revision_n === null || isPositiveRevision(value.revision_n));
}

function isLoreSaveReviewReference(value: unknown): value is import("../../api/types").LoreSaveReviewReference {
  return isRecord(value) && hasExactKeys(value, ['schema', 'conversation_id', 'turn_id', 'review_sha256', 'title'])
    && value.schema === 'dmb_lore_save_review_reference_v1'
    && commandUuid(value.conversation_id) && commandUuid(value.turn_id)
    && typeof value.review_sha256 === 'string' && /^[0-9a-f]{64}$/.test(value.review_sha256)
    && typeof value.title === 'string' && value.title.length > 0;
}

function isWorldDiscussionHistory(context: unknown, owner: unknown, world: string, question: unknown):
  context is import("../../api/types").AgentSurfaceNativeContextResponseV1 {
  if (!isRecord(owner) || owner.world_id !== world || owner.surface_resolution !== "resolved"
      || (owner.surface_id !== "build" && owner.surface_id !== "plan")
      || !isRecord(owner.primary_work) || owner.primary_work.resolution !== "absent"
      || !isSurfaceNativeContext(context, worldDiscussionWork(world, owner.surface_id), isWorldPlanGraphExecution, true)) return false;
  const query = context.receipt.native_query;
  return query !== null && (query.schema === "dmb_native_plan_query_unavailable_v1"
    || "question" in query && query.question === question);
}

function isHistoryTurn(
  value: unknown,
  schema: "dmb_agent_conversation_history_v1" | "dmb_agent_conversation_history_v2" | "dmb_agent_conversation_history_v3" | "dmb_agent_conversation_history_v4",
  worldId: string,
): boolean {
  if (!isRecord(value)) return false;
  if (Object.hasOwn(value, 'graph_write_receipt')) {
    const {graph_write_receipt: receipt, ...envelope} = value;
    return value.lifecycle_status === 'completed' && isConversationGraphWriteReceipt(receipt)
      && isHistoryTurn(envelope, schema, worldId);
  }
  if (Object.hasOwn(value, 'lore_save_review')) {
    const {lore_save_review: reference, ...envelope} = value;
    return isLoreSaveReviewReference(reference) && reference.turn_id !== value.turn_id
      && value.lifecycle_status === 'completed' && isRecord(value.provenance)
      && value.provenance.surface_id === 'build' && isHistoryTurn(envelope, schema, worldId);
  }
  if(Object.hasOwn(value,'native_statement_context')){
    if(schema!=='dmb_agent_conversation_history_v4'||value.schema!=='dmb_native_statement_history_turn_v1'
      ||!isNativeStatementContext(value.native_statement_context,worldId))return false;
    const {schema:_schema,native_statement_context:context,...envelope}=value;
    return isHistoryTurn(envelope,'dmb_agent_conversation_history_v3',worldId)
      &&isRecord(value.provenance)&&value.provenance.surface_id==='plan'
      &&context.receipt.user_text===value.user_text
      &&(value.lifecycle_status==='completed'?(context.completion!==null&&nativeAnswerText(context)===value.assistant_text)
        :context.completion===null&&value.assistant_text===null);
  }
  if(Object.hasOwn(value,'plan_proposal')){
    const {plan_proposal:proposal,...envelope}=value;
    if(!isPlanAuthoredProposal(proposal)||!isRecord(value.provenance)||!isRecord(value.provenance.primary_work))return false;
    const owner=value.provenance,primary=owner.primary_work as Record<string,unknown>;
    return value.lifecycle_status==='completed'&&value.turn_id===proposal.origin.turn_id
      &&owner.world_id===worldId&&owner.surface_id==='plan'&&primary.kind==='plan'
      &&primary.object_id===proposal.capture.document_id&&primary.object_revision===proposal.capture.base_revision
      &&(!Object.hasOwn(value,'idempotency_key')||value.idempotency_key===proposal.origin.idempotency_key)
      &&isHistoryTurn(envelope,schema,worldId);
  }
  if(Object.hasOwn(value,'plan_requested_operation')){
    const {plan_requested_operation:operation,...envelope}=value;
    return ['discuss','write_current_page'].includes(String(operation))&&isRecord(value.provenance)
      &&value.provenance.surface_id==='plan'&&isHistoryTurn(envelope,schema,worldId);
  }
  if (Object.hasOwn(value, 'variant_draft_reviewed')) {
    const { variant_draft_reviewed: reviewed, ...envelope } = value;
    return reviewed === true && value.conversation_draft_available === true
      && isHistoryTurn(envelope, schema, worldId);
  }
  if (Object.hasOwn(value, 'variant_approval_requested')) {
    const { variant_approval_requested: approval, ...envelope } = value;
    return approval === true && value.lifecycle_status === 'completed'
      && isRecord(value.provenance) && value.provenance.surface_id === 'build'
      && isHistoryTurn(envelope, schema, worldId);
  }
  if (Object.hasOwn(value, 'conversation_draft_available')) {
    const { conversation_draft_available: draft, ...envelope } = value;
    return draft === true && value.lifecycle_status === 'completed'
      && isRecord(value.provenance) && value.provenance.surface_id === 'build'
      && isHistoryTurn(envelope, schema, worldId);
  }
  if(Object.hasOwn(value,'authored_references')){
    const {authored_references:references,...envelope}=value;
    return isAuthoredReferences(references,worldId)&&isRecord(value.provenance)
      &&(['plan','build'].includes(String(value.provenance.surface_id))
        || value.provenance.surface_id==='play' && references.schema==='dmb_authored_references_v2'
          && references.references.length>0)
      &&isHistoryTurn(envelope,schema,worldId);
  }
  if(Object.hasOwn(value,'retry_context')){
    const {retry_context:retry,...envelope}=value;
    if(!isRecord(retry)||typeof retry.conversation_id!=='string'||typeof value.turn_id!=='string')return false;
    try{decodeRetryContext(retry,worldId,retry.conversation_id,value.turn_id);}catch{return false;}
    return isRecord(value.provenance)&&value.provenance.surface_id==='build'
      &&isRecord(value.provenance.primary_work)&&value.provenance.primary_work.kind==='build'
      &&isHistoryTurn(envelope,schema,worldId);
  }
  if (schema === 'dmb_agent_conversation_history_v4') {
    if (value.schema === 'dmb_agent_conversation_history_play_source_turn_v1') {
      if (!hasExactKeys(value,['schema','turn_id','sequence','lifecycle_status','user_text','assistant_text','provenance','idempotency_key','play_source_context'])
        || !isPlaySourceProvenanceBound(value.play_source_context,value.provenance,worldId)) return false;
      const { schema: _schema, play_source_context: _source, ...envelope } = value;
      return isHistoryTurn(envelope,'dmb_agent_conversation_history_v3',worldId);
    }
    if ((value.schema === 'dmb_agent_conversation_history_mixed_turn_v1' || value.schema === 'dmb_agent_conversation_history_play_rules_turn_v1')) {
      const playRules = value.schema === 'dmb_agent_conversation_history_play_rules_turn_v1';
      if (!hasExactKeys(value, ['schema','turn_id','sequence','lifecycle_status','user_text','assistant_text','provenance','idempotency_key','rules_context',...(playRules ? ['play_source_context'] : [])])
        || value.lifecycle_status !== 'completed') return false;
      // Reuse only envelope field/provenance validation, never reinterpret mixed answer authority.
      const { schema: _schema, rules_context: _rules, play_source_context: _source, ...envelope } = value;
      if (playRules && (!isPlaySourceProvenanceBound(_source,value.provenance,worldId)
        || !isRecord(_rules) || !isRecord(_rules.accepted_binding) || _rules.accepted_binding.base_disposition !== 'absent')) return false;
      if (!isHistoryTurn(envelope, 'dmb_agent_conversation_history_v3', worldId)) return false;
      return isRulesAnswerContext(value.rules_context, value.assistant_text, worldId, base =>
        isWorldDiscussionHistory(base, value.provenance, worldId, value.user_text) || isRecord(base) && ((base.schema === 'dmb_build_graph_context_response_v1'||base.schema==='dmb_agent_build_pending_context_response_v1'||base.schema==='dmb_agent_surface_native_context_response_v1'&&isRecord(base.receipt)&&isSharedBuildReceipt(base.receipt,worldId))
          ? isBuildKnowledgeContext(base, worldId, true) && isHistoryBuildReceiptBound(base.receipt, value.provenance as Record<string, unknown>, worldId,value.user_text)
          : base.schema === 'dmb_agent_play_world_graph_context_response_v1'
            ? isWorldPlayContextProjection(base, isWorldPlanGraphExecution, undefined, true) && isPlayContextProvenanceBound(base.receipt, value.provenance, worldId)
            : isWorldPlanContextProjection(base, undefined, true) && isHistoryPlanReceiptBound(base.receipt, value.provenance, worldId,value.user_text)),
        { turnId: value.turn_id as string },
        c => isRulesUnclaimedContext(c, worldId, undefined, value.provenance,value.user_text));
    }
    if (Object.hasOwn(value, 'schema')) return false;
    return isHistoryTurn(value, Object.hasOwn(value, 'idempotency_key') ? 'dmb_agent_conversation_history_v3'
      : Object.hasOwn(value, 'plan_context') || Object.hasOwn(value, 'play_context') || Object.hasOwn(value, 'knowledge_context') ? 'dmb_agent_conversation_history_v2' : 'dmb_agent_conversation_history_v1', worldId);
  }
  const hasPlanContext = Object.prototype.hasOwnProperty.call(value, "plan_context");
  const hasBuildContext = Object.prototype.hasOwnProperty.call(value, "knowledge_context");
  const hasPlayContext = Object.prototype.hasOwnProperty.call(value, "play_context");
  if ([hasPlanContext, hasBuildContext, hasPlayContext].filter(Boolean).length > 1) return false;
  const keys = ["turn_id", "sequence", "lifecycle_status", "user_text", "assistant_text", "provenance"];
  if (schema === "dmb_agent_conversation_history_v2" && hasPlanContext) keys.push("plan_context");
  if (schema === "dmb_agent_conversation_history_v3") {
    keys.push("idempotency_key");
    if (hasPlanContext) keys.push("plan_context");
  }
  if (hasBuildContext && schema !== "dmb_agent_conversation_history_v1") keys.push("knowledge_context");
  if (hasPlayContext && schema !== "dmb_agent_conversation_history_v1") keys.push("play_context");
  if (!hasExactKeys(value, keys)
    || typeof value.turn_id !== "string" || !value.turn_id.trim()
    || !isPositiveRevision(value.sequence)
    || !isConversationLifecycle(value.lifecycle_status)
    || typeof value.user_text !== "string"
    || !isNullableString(value.assistant_text)
    || (schema === "dmb_agent_conversation_history_v3"
      && (typeof value.idempotency_key !== "string"
        || !/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value.idempotency_key)))) return false;
  const provenance = value.provenance;
  if (!isRecord(provenance) || !hasExactKeys(provenance, [
    "world_id", "surface_resolution", "surface_id", "surface_instance_id", "primary_work", "supporting_work", "selected_object",
    ...(provenance.direct_graph_write === true ? ["direct_graph_write"] : []),
    ...(typeof provenance.graph_write_root_turn_id === "string" ? ["graph_write_root_turn_id"] : []),
  ])
    || provenance.world_id !== worldId
    || !["resolved", "absent", "unresolved", "unavailable"].includes(String(provenance.surface_resolution))
    || !isNullableString(provenance.surface_id)
    || !isNullableString(provenance.surface_instance_id)
    || !isHistoryReference(provenance.primary_work)
    || !Array.isArray(provenance.supporting_work)
    || !provenance.supporting_work.every(isHistoryReference)
    || !isHistoryReference(provenance.selected_object)) return false;
  if (hasPlayContext) {
    if (schema === "dmb_agent_conversation_history_v1" || !isWorldPlayContextProjection(value.play_context, isWorldPlanGraphExecution, undefined, true)
      || !isPlayContextProvenanceBound(value.play_context.receipt, provenance, worldId)) return false;
    const completion = value.play_context.completion;
    return value.lifecycle_status === "completed"
      ? completion !== null && value.assistant_text === completion.answer_segments.map(segment => segment.text).join("\n")
      : completion === null;
  }
  if (hasBuildContext) {
    if (schema === "dmb_agent_conversation_history_v1" || !isBuildKnowledgeContext(value.knowledge_context, worldId, true)
      || !isHistoryBuildReceiptBound(value.knowledge_context.receipt, provenance, worldId,value.user_text)) return false;
    const completion = value.knowledge_context.completion;
    return value.lifecycle_status === "completed"
      ? completion !== null && (completion.schema === 'dmb_build_graph_reference_completion_v1'
        ? value.assistant_text === graphReferenceReply(completion) && (completion.action_id === null || completion.action_id === value.turn_id)
        : completion.schema === 'dmb_build_image_move_completion_v1'
          ? value.assistant_text === imageMoveReply(completion) && (completion.action_id === null || completion.action_id === value.turn_id)
          : completion.schema === 'dmb_build_generated_image_completion_v1'
            ? value.assistant_text === generatedImageReply(completion)
            : value.assistant_text === completion.answer_segments.map(segment => segment.text).join("\n"))
      : completion === null;
  }
  if (!hasPlanContext) return true;
  if (schema === "dmb_agent_conversation_history_v1") return false;
  if (isWorldDiscussionHistory(value.plan_context, provenance, worldId, value.user_text)) {
    const completion = value.plan_context.completion;
    return value.lifecycle_status === "completed"
      ? completion?.schema === "dmb_surface_native_completion_v1"
        && value.assistant_text === completion.answer_segments.map(segment => segment.text).join("\n")
      : completion === null;
  }
  if (!isWorldPlanContextProjection(value.plan_context, undefined, true)
    || !isHistoryPlanReceiptBound(value.plan_context.receipt, provenance, worldId,value.user_text)) return false;
  const hasCompletion = value.plan_context.completion !== null;
  return value.lifecycle_status === "completed" ? hasCompletion && (value.plan_context.schema!=='dmb_agent_surface_native_context_response_v1' || value.assistant_text===value.plan_context.completion!.answer_segments.map(s=>s.text).join("\n")) : !hasCompletion;
}

function isHistoryPlanReceiptBound(value: unknown, provenance: unknown, worldId: string, question?: unknown): boolean {
  if(isRecord(value)&&value.schema==='dmb_surface_native_context_receipt_v1') {
    if(!isSharedPlanReceipt(value) || question!==undefined
      &&value.native_query.schema!=='dmb_native_plan_query_unavailable_v1'
      &&value.native_query.question!==question)return false;
    return isRecord(provenance)&&provenance.surface_id==='plan'&&provenance.surface_resolution==='resolved'
      &&isHistoryPlanReceiptBound(value.work_context,provenance,worldId);
  }
  if (!isRecord(value) || !isRecord(value.plan_basis)
    || !isRecord(provenance) || !isRecord(provenance.primary_work)) return false;
  const basis = value.plan_basis;
  const primary = provenance.primary_work;
  const target = value.playable_target;
  const targetReferences = Array.isArray(provenance.supporting_work)
    ? provenance.supporting_work.filter((reference): reference is Record<string, unknown> =>
      isRecord(reference) && reference.kind === "dmb_plan_playable_target_v1")
    : [];
  const targetIsBound = target === null
    ? targetReferences.length === 0
    : isRecord(target)
      && hasExactKeys(target, ["schema", "kind", "id", "marker_grammar_version"])
      && target.schema === "dmb_plan_playable_target_receipt_v1"
      && ["scene", "beat", "choice", "option"].includes(String(target.kind))
      && typeof target.id === "string"
      && /^(scene|beat|choice|option):[a-z0-9][a-z0-9._-]{0,127}$/.test(target.id)
      && target.id.startsWith(`${String(target.kind)}:`)
      && ["v1", "v2"].includes(String(target.marker_grammar_version))
      && targetReferences.length === 1
      && targetReferences[0]!.resolution === "resolved"
      && targetReferences[0]!.object_id === target.id
      && targetReferences[0]!.revision === target.marker_grammar_version
      && targetReferences[0]!.content_sha256 === null
      && targetReferences[0]!.object_revision === null
      && targetReferences[0]!.work_revision_id === null
      && targetReferences[0]!.revision_n === null;
  return targetIsBound
    && provenance.world_id === worldId
    && basis.world_id === worldId
    && primary.resolution === "resolved"
    && primary.kind === "plan"
    && primary.object_id === basis.document_id
    && primary.revision === String(basis.object_revision)
    && primary.object_revision === basis.object_revision
    && primary.work_revision_id === basis.work_revision_id
    && primary.revision_n === basis.revision_n
    && primary.content_sha256 === basis.content_sha256;
}

/** Presentation metadata is kept separate from the verified history used by actions. */
function messagePresentation(page: ActiveConversationMessages): WorldAgentConversationHistoryResponseV3 {
  return {
    schema: 'dmb_agent_conversation_history_v3', world_id: page.world_id, conversation_state: page.conversation_state,
    conversation_id: page.conversation_id, active_conversation_id: page.active_conversation_id, pointer_revision: page.pointer_revision,
    next_before_sequence: page.next_before_sequence, turns: page.messages.map(message => {
      const { status, revision, citation_preview, authored_references, reply_object, author_interaction, retry_lineage: _retryLineage, saved_statblocks: _savedStatblocks, ...row } = message;
      // Saved statblock links remain on the source message for display. They are not execution history fields.
      return { ...row, ...(authored_references ? {authored_references} : {}), lifecycle_status: status as import('../../api/types').AgentConversationTurnLifecycleV1 };
    })
};
}
function sameSavedMessage(a: WorldAgentConversationHistoryTurn, b: WorldAgentConversationHistoryTurn) {
  return a.turn_id === b.turn_id && a.sequence === b.sequence && a.lifecycle_status === b.lifecycle_status && a.user_text === b.user_text
    && a.assistant_text === b.assistant_text && 'idempotency_key' in a && 'idempotency_key' in b && a.idempotency_key === b.idempotency_key
    && a.conversation_draft_available === b.conversation_draft_available
    && canonicalJson(a.provenance) === canonicalJson(b.provenance);
}

function isWorldConversationHistory(value: unknown): value is WorldAgentConversationHistoryResponse {
  if (!isRecord(value)) return false;
  const schema = value.schema;
  if (schema !== "dmb_agent_conversation_history_v1"
    && schema !== "dmb_agent_conversation_history_v2"
    && schema !== "dmb_agent_conversation_history_v3"
    && schema !== "dmb_agent_conversation_history_v4") return false;
  if (!hasExactKeys(value, [
    "schema", "world_id", "conversation_state", "conversation_id", "active_conversation_id", "pointer_revision", "turns", "next_before_sequence",
  ])
    || typeof value.world_id !== "string" || !value.world_id.trim()
    || !["active", "absent"].includes(String(value.conversation_state))
    || !isNullableString(value.conversation_id)
    || !isNullableString(value.active_conversation_id)
    || !Number.isSafeInteger(value.pointer_revision) || (value.pointer_revision as number) < 0
    || !Array.isArray(value.turns)) return false;
  const turns = value.turns;
  if (typeof value.world_id !== "string"
    || !turns.every((turn) => isHistoryTurn(turn, schema, value.world_id as string))) return false;
  const seenIds = new Set<string>();
  let previousSequence = 0;
  let sequenceDirection: "ascending" | "descending" | null = null;
  for (const turn of turns) {
    if (!isRecord(turn) || typeof turn.turn_id !== "string" || !isPositiveRevision(turn.sequence)
      || turn.sequence === previousSequence || seenIds.has(turn.turn_id)) return false;
    const rules=isRecord(turn.rules_context)?turn.rules_context:null;
    const context=turn.knowledge_context??rules?.base_context??rules?.unclaimed_context;
    const observed=isRecord(context)?observedBuildConversation(context.receipt):undefined;
    if(observed!==undefined&&(!isRecord(observed)||observed.conversation_id!==value.conversation_id))return false;
    if (previousSequence !== 0) {
      const currentDirection = turn.sequence > previousSequence ? "ascending" : "descending";
      if (sequenceDirection !== null && currentDirection !== sequenceDirection) return false;
      sequenceDirection = currentDirection;
    }
    if ((turn.schema === 'dmb_agent_conversation_history_mixed_turn_v1' || turn.schema === 'dmb_agent_conversation_history_play_rules_turn_v1')
      && (!isRecord(turn.rules_context) || !isRecord(turn.rules_context.accepted_binding)
        || turn.rules_context.accepted_binding.conversation_id !== value.conversation_id)) return false;
    if(isRecord(turn.retry_context)&&turn.retry_context.conversation_id!==value.conversation_id)return false;
    if(isPlanAuthoredProposal(turn.plan_proposal)&&turn.plan_proposal.origin.conversation_id!==value.conversation_id)return false;
    previousSequence = turn.sequence;
    seenIds.add(turn.turn_id);
  }
  return (value.next_before_sequence === null || isPositiveRevision(value.next_before_sequence))
    && (value.conversation_state === "absent"
      ? value.conversation_id === null && value.active_conversation_id === null && turns.length === 0
      : typeof value.conversation_id === "string" && value.active_conversation_id === value.conversation_id);
}

function canonicalJson(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(",")}]`;
  if (isRecord(value)) {
    return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${canonicalJson(value[key])}`).join(",")}}`;
  }
  const encoded = JSON.stringify(value);
  if (encoded === undefined) throw new Error("Unsupported value in canonical JSON payload.");
  return encoded;
}

export async function commandCanonicalDigest(value: unknown): Promise<string> {
  const bytes = canonicalJson(value).replace(/[\u007f-\uffff]/g,
    (character) => `\\u${character.charCodeAt(0).toString(16).padStart(4, "0")}`);
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(bytes));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function textSha256(value: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export async function newConversationRequestFingerprint(worldId: string, request: WorldAgentNewConversationRequestV1): Promise<string> {
  return commandCanonicalDigest({ world_id: worldId, expected_pointer_revision: request.expected_pointer_revision,
    expected_active_conversation_id: request.expected_active_conversation_id });
}

function commandUuid(value: unknown): value is string {
  return typeof value === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
}

export async function verifiedCommandResolution(value: unknown, request: WorldCommandResolutionRequestV1): Promise<WorldCommandResolutionRecordV1 | null> {
  if (!hasExactKeys(value, ["schema", "status", "record"]) || value.schema !== "dmb_agent_new_conversation_resolution_response_v1"
    || value.status !== "terminal") return null;
  const record = value.record;
  if (!hasExactKeys(record, ["schema", "request", "original_command_kind", "original_request_fingerprint", "resolution_request_fingerprint",
    "observed_pointer", "outcome", "actor", "recorded_at", "record_serializer_version", "confirmed_receipt", "occupied_receipt", "retirement_operation_id", "record_sha256"])
    || record.schema !== "dmb_agent_new_conversation_resolution_record_v1" || record.original_command_kind !== "new"
    || canonicalJson(record.request) !== canonicalJson(request) || record.record_serializer_version !== "canonical-json-ascii-v1"
    || typeof record.actor !== "string" || !record.actor.trim() || typeof record.recorded_at !== "string"
    || !Number.isFinite(Date.parse(record.recorded_at)) || !/(Z|[+-]\d{2}:\d{2})$/.test(record.recorded_at)
    || !isDigest(record.record_sha256)) return null;
  const command = request.original_command;
  const { resolution_operation_id: _id, ...operation } = request;
  const { record_sha256: digest, ...payload } = record;
  const originalDigest = await newConversationRequestFingerprint(command.world_id, {
    schema: "dmb_agent_new_conversation_v1", command_id: command.command_id,
    expected_pointer_revision: command.expected_pointer_revision, expected_active_conversation_id: command.expected_active_conversation_id });
  if (record.original_request_fingerprint !== originalDigest || record.resolution_request_fingerprint !== await commandCanonicalDigest(operation)
    || digest !== await commandCanonicalDigest(payload)) return null;
  const pointer = record.observed_pointer;
  if (!hasExactKeys(pointer, ["world_id", "active_conversation_id", "revision"]) || pointer.world_id !== command.world_id
    || !(pointer.active_conversation_id === null || commandUuid(pointer.active_conversation_id))
    || typeof pointer.revision !== "number" || !Number.isSafeInteger(pointer.revision) || pointer.revision < 0) return null;
  if (record.outcome === "retired") {
    if (record.confirmed_receipt !== null || record.occupied_receipt !== null || record.retirement_operation_id !== request.resolution_operation_id
      || pointer.revision !== request.expected_current_pointer_revision || pointer.active_conversation_id !== request.expected_current_active_conversation_id) return null;
  } else if (record.outcome === "submitted_binding_blocked") {
    const proof = record.occupied_receipt;
    if (record.confirmed_receipt !== null || record.retirement_operation_id !== null
      || !hasExactKeys(proof, ["world_id", "command_id", "command_kind", "request_fingerprint", "receipt_sha256"])
      || proof.world_id !== command.world_id || proof.command_id !== command.command_id
      || !["new", "archive", "reopen", "trash", "restore"].includes(String(proof.command_kind))
      || !isDigest(proof.request_fingerprint) || !isDigest(proof.receipt_sha256)
      || (proof.command_kind === "new" && proof.request_fingerprint === originalDigest)) return null;
  } else if (record.outcome === "confirmed") {
    const receipt = record.confirmed_receipt;
    if (record.occupied_receipt !== null || record.retirement_operation_id !== null
      || !hasExactKeys(receipt, ["world_id", "command_id", "command_kind", "conversation_id", "active_conversation_id", "pointer_revision", "recorded_at"])
      || receipt.world_id !== command.world_id || receipt.command_id !== command.command_id || receipt.command_kind !== "new"
      || !commandUuid(receipt.conversation_id) || receipt.active_conversation_id !== receipt.conversation_id
      || receipt.conversation_id === command.expected_active_conversation_id
      || typeof receipt.pointer_revision !== "number" || !Number.isSafeInteger(receipt.pointer_revision)
      || receipt.pointer_revision <= command.expected_pointer_revision
      || typeof receipt.recorded_at !== "string" || !Number.isFinite(Date.parse(receipt.recorded_at))) return null;
  } else return null;
  return record as unknown as WorldCommandResolutionRecordV1;
}

export async function confirmedNewConversationStatus(value: unknown, worldId: string,
  request: WorldAgentNewConversationRequestV1): Promise<boolean> {
  if (!hasExactKeys(value, ["schema", "world_id", "command_id", "command_kind", "expected_pointer_revision",
    "expected_active_conversation_id", "request_fingerprint", "status", "receipt"])
    || value.schema !== "dmb_agent_new_conversation_status_v1" || value.world_id !== worldId
    || value.command_id !== request.command_id || value.command_kind !== "new"
    || value.expected_pointer_revision !== request.expected_pointer_revision
    || value.expected_active_conversation_id !== request.expected_active_conversation_id
    || value.request_fingerprint !== await newConversationRequestFingerprint(worldId, request)
    || value.status !== "confirmed") return false;
  const receipt = value.receipt;
  return hasExactKeys(receipt, ["schema", "conversation_id", "active_conversation_id", "pointer_revision", "recorded_at"])
    && receipt.schema === "dmb_agent_new_conversation_receipt_v1"
    && typeof receipt.conversation_id === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(receipt.conversation_id)
    && receipt.conversation_id !== request.expected_active_conversation_id
    && receipt.active_conversation_id === receipt.conversation_id
    && Number.isSafeInteger(receipt.pointer_revision) && typeof receipt.pointer_revision === "number"
    && receipt.pointer_revision > request.expected_pointer_revision
    && typeof receipt.recorded_at === "string" && Number.isFinite(Date.parse(receipt.recorded_at));
}

async function isReceiptDigestBound(receipt: PlanSourceContextReceiptV1 | PlanNativeContextReceiptV1 | WorldPlanGraphContextReceiptV1 | WorldBuildGraphReceiptV1 | WorldPlayGraphContextReceiptV1 | import('../../api/types').SurfaceNativeContextReceiptV1 | import('../../api/types').BuildPendingContextReceiptV1): Promise<boolean> {
  try {
    if (receipt.schema === "dmb_play_world_graph_context_receipt_v1"||receipt.schema==='dmb_surface_native_context_receipt_v1'&&receipt.work_context.surface_id==='play') return await playReceiptDigestsBound(receipt);
    if((receipt.schema==='dmb_plan_source_context_receipt_v1' || receipt.schema==='dmb_plan_native_context_receipt_v1') && receipt.graph_capability!==null
      && !await isReceiptDigestBound(receipt.graph_capability)) return false;
    const { context_receipt_sha256: expected, ...payload } = receipt;
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(canonicalJson(payload)));
    const actual = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
    return actual === expected;
  } catch {
    return false;
  }
}

async function isHistoryReceiptDigestBound(turn: unknown): Promise<boolean> {
  if (!isRecord(turn)) return true;
  const rules=isRecord(turn.rules_context)?turn.rules_context:null;
  const sharedContext=turn.knowledge_context??turn.plan_context??turn.play_context??rules?.base_context??rules?.unclaimed_context;
  if(isRecord(sharedContext)&&isRecord(sharedContext.receipt)&&(sharedContext.receipt.schema==='dmb_surface_native_context_receipt_v1'||sharedContext.receipt.schema==='dmb_build_pending_context_receipt_v1')) {
    const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonicalJson(turn.provenance)));
    if(Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('')!==sharedContext.receipt.provenance_sha256)return false;
  }

  if(Object.hasOwn(turn,'native_statement_context')){
    return isRecord(turn.provenance)&&typeof turn.provenance.world_id==='string'
      &&isNativeStatementContext(turn.native_statement_context,turn.provenance.world_id)
      &&await nativeStatementDigestsBound(turn.native_statement_context,turn.provenance);
  }
  if(Object.hasOwn(turn,'plan_proposal')){
    if(!isPlanAuthoredProposal(turn.plan_proposal)||!await planProposalDigestsBound(turn.plan_proposal))return false;
    const rules=isRecord(turn.rules_context)?turn.rules_context:null;
    const context=turn.plan_context??rules?.base_context??rules?.unclaimed_context;
    if(!isRecord(context)||!isRecord(context.receipt)
      ||context.receipt.context_receipt_sha256!==turn.plan_proposal.origin.context_receipt_sha256
      ||canonicalJson(context.receipt.schema==='dmb_surface_native_context_receipt_v1'&&isRecord(context.receipt.work_context)?context.receipt.work_context.plan_basis:context.receipt.plan_basis)!==canonicalJson(turn.plan_proposal.origin.basis))return false;
  }
  if ('play_source_context' in turn && !await playSourceContextDigestBound(turn.play_source_context)) return false;
  if (turn.schema === 'dmb_agent_conversation_history_play_source_turn_v1') return true;
  if ((turn.schema === 'dmb_agent_conversation_history_mixed_turn_v1' || turn.schema === 'dmb_agent_conversation_history_play_rules_turn_v1')) {
    const context = turn.rules_context as RulesAnswerContext;
    if (typeof turn.assistant_text !== 'string' || !await rulesAnswerDigestsBound(context, turn.assistant_text)) return false;
    const receipt = context.base_context?.receipt ?? context.unclaimed_context?.receipt;
    return receipt === undefined || await isReceiptDigestBound(receipt);
  }
  if (Object.prototype.hasOwnProperty.call(turn, "knowledge_context")) {
    const context = turn.knowledge_context;
    return isRecord(turn.provenance)&&typeof turn.provenance.world_id==='string'
      &&isBuildKnowledgeContext(context,turn.provenance.world_id,true)&&isReceiptDigestBound(context.receipt);
  }
  if (Object.prototype.hasOwnProperty.call(turn, "play_context")) {
    return isWorldPlayContextProjection(turn.play_context, isWorldPlanGraphExecution, undefined, true)
      && isReceiptDigestBound(turn.play_context.receipt);
  }
  if (!isRecord(turn.plan_context)) return true;
  const context = turn.plan_context;
  if (isRecord(turn.provenance) && typeof turn.provenance.world_id === "string"
      && isWorldDiscussionHistory(context, turn.provenance, turn.provenance.world_id, turn.user_text))
    return isReceiptDigestBound(context.receipt);
  return isWorldPlanContextProjection(context, undefined, true)
    && isReceiptDigestBound(context.receipt);
}

async function areHistoryReceiptDigestsBound(page: WorldAgentConversationHistoryResponse): Promise<boolean> {
  const checked = await Promise.all(page.turns.map(isHistoryReceiptDigestBound));
  return checked.every(Boolean);
}

function historyPageMatchesPendingAskConversation(
  page: WorldAgentConversationHistoryResponse,
  origin: WorldPlanPendingAskOrigin,
): boolean {
  if (page.conversation_state !== "active"
    || !page.conversation_id
    || page.active_conversation_id !== page.conversation_id) return false;

  if (origin.conversationId !== null) {
    return page.conversation_id === origin.conversationId
      && page.pointer_revision === origin.pointerRevision;
  }

  // The first accepted turn opens the World conversation and advances its
  // pointer exactly once. Any later pointer change makes the page ambiguous.
  return origin.pointerRevision < Number.MAX_SAFE_INTEGER
    && page.pointer_revision === origin.pointerRevision + 1;
}

const URL_NAMESPACE_UUID = "6ba7b811-9dad-11d1-80b4-00c04fd430c8";

function uuidBytes(value: string): Uint8Array {
  return Uint8Array.from(value.replaceAll("-", "").match(/.{2}/g) ?? [], (pair) => Number.parseInt(pair, 16));
}

async function pendingPlanAskIdempotencyKey(stored: StoredPendingAsk): Promise<string | null> {
  const envelope = stored.envelope;
  if (!envelope) return null;
  const worldId = envelope.origin.worldId;
  const turnId = envelope.request.turn_id;
  if (!worldId || !turnId) return null;
  return worldTurnIdempotencyKey(worldId, turnId);
}

async function worldTurnIdempotencyKey(worldId: string, turnId: string): Promise<string | null> {
  try {
    const namespace = uuidBytes(URL_NAMESPACE_UUID);
    if (namespace.length !== 16) return null;
    const name = new TextEncoder().encode(`dmb-agent-turn:${worldId}:${turnId}`);
    const input = new Uint8Array(namespace.length + name.length);
    input.set(namespace);
    input.set(name, namespace.length);
    const digest = new Uint8Array(await crypto.subtle.digest("SHA-1", input));
    digest[6] = (digest[6]! & 0x0f) | 0x50;
    digest[8] = (digest[8]! & 0x3f) | 0x80;
    const hex = Array.from(digest.slice(0, 16), (byte) => byte.toString(16).padStart(2, "0")).join("");
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
  } catch {
    return null;
  }
}

async function confirmedReadOnlyTurn(
  page: WorldAgentConversationHistoryResponse, stored: StoredPendingPlayTurn,
  correlations?: ReadonlyMap<string, string>,
) {
  const request = stored.request;
  if (page.world_id !== request.owner_scope.world_id || (stored.originConversationId && stored.originConversationId !== page.conversation_id)
    || page.conversation_state !== "active"
    || page.active_conversation_id !== page.conversation_id) return null;
  const key = correlations?.get(request.turn_id)
    ?? await worldTurnIdempotencyKey(request.owner_scope.world_id, request.turn_id);
  const matching = page.turns.filter(turn => {
    const basis = turn.provenance.primary_work;
    return (turn.turn_id === request.turn_id || (key && "idempotency_key" in turn && turn.idempotency_key === key))
      && ["completed", "failed", "interrupted"].includes(turn.lifecycle_status)
      && turn.user_text === request.message && turn.provenance.world_id === request.owner_scope.world_id
      && turn.provenance.surface_id === request.surface.surface_id && basis.kind === request.primary_work.kind
      && basis.object_id === request.primary_work.object_id && basis.revision === String(request.primary_work.expected_revision)
      && (request.primary_work.kind !== "build" || basis.content_sha256 === request.primary_work.expected_content_sha256)
      && (request.primary_work.kind !== "run" || (request.graph_request.mode === "none"
        ? "play_source_context" in turn && isPlaySourceContext(turn.play_source_context,request as WorldPlayAgentTurnRequestV1)
          && isPlaySourceProvenanceBound(turn.play_source_context,turn.provenance,request.owner_scope.world_id)
        : (() => {
        const context = graphContextForTurn(turn);
        const unclaimed = rulesContextForTurn(turn)?.unclaimed_context;
        const receipt = unclaimed?.receipt ?? context?.receipt;
        return (isWorldPlayGraphReceipt(receipt, request as WorldPlayAgentTurnRequestV1)||isSharedPlayReceipt(receipt,request as WorldPlayAgentTurnRequestV1))
          && isPlayContextProvenanceBound(receipt, turn.provenance, request.owner_scope.world_id);
      })()));
  });
  return matching.length === 1 ? matching[0] : null;
}

function completedHistoryTurnMatchesPendingAsk(
  page: WorldAgentConversationHistoryResponse,
  turn: WorldAgentConversationHistoryTurn,
  stored: StoredPendingAsk,
  idempotencyKey: string,
  acknowledgedConversationId?: string,
): boolean {
  const envelope = stored.envelope;
  if (!envelope) return false;
  const { request, origin } = envelope;
  const objectOnly = hasObjectOnlyBuildReply(turn);
  if ((page.schema !== "dmb_agent_conversation_history_v3" && page.schema !== "dmb_agent_conversation_history_v4")
    || !("idempotency_key" in turn)
    || turn.idempotency_key !== idempotencyKey
    || page.world_id !== origin.worldId
    || !(acknowledgedConversationId === undefined ? historyPageMatchesPendingAskConversation(page, origin)
      : page.conversation_id === acknowledgedConversationId && page.active_conversation_id === acknowledgedConversationId)
    || turn.lifecycle_status !== "completed"
    || turn.user_text !== request.message
    || typeof turn.assistant_text !== "string"
    || (!turn.assistant_text.trim() && !objectOnly)
    || turn.provenance.world_id !== origin.worldId
    || turn.provenance.surface_resolution !== "resolved"
    || turn.provenance.surface_id !== request.surface.surface_id
    || typeof request.surface.instance_id !== "string"
    || turn.provenance.surface_instance_id !== request.surface.instance_id) return false;

  if (!request.plan_context_policy) return isGraphOffPlanHistoryBound(turn,request,origin);
  const unclaimed = rulesContextForTurn(turn)?.unclaimed_context;
  if (unclaimed) {
    if (!isRulesUnclaimedContext(unclaimed, origin.worldId, request, turn.provenance,turn.user_text)
      || !(isWorldPlanGraphReceipt(unclaimed.receipt, request) || isPlanSourceReceipt(unclaimed.receipt, request) || isSharedPlanReceipt(unclaimed.receipt,request))) return false;
    const basis = planEvidenceWork(unclaimed.receipt).plan_basis;
    return basis.world_id === origin.worldId && basis.document_id === origin.documentId
      && basis.object_revision === origin.objectRevision && basis.work_revision_id === origin.workRevisionId
      && basis.revision_n === origin.revisionN && basis.content_sha256 === origin.contentSha256;
  }
  const context = graphContextForTurn(turn);
  if (!context || !['dmb_agent_surface_native_context_response_v1','dmb_agent_plan_world_graph_context_response_v2','dmb_agent_plan_source_context_response_v1','dmb_agent_plan_native_context_response_v1'].includes(context.schema)
    || !isWorldPlanContextProjection(context, request, true)
    || context.completion === null
    || (context.execution !== null && context.execution.claimability !== "completed")
    || !isHistoryPlanReceiptBound(context.receipt, turn.provenance, origin.worldId,turn.user_text)) return false;

  const basis = planEvidenceWork(context.receipt).plan_basis;
  if (basis.world_id !== origin.worldId
    || basis.document_id !== origin.documentId
    || basis.object_revision !== origin.objectRevision
    || basis.work_revision_id !== origin.workRevisionId
    || basis.revision_n !== origin.revisionN
    || basis.content_sha256 !== origin.contentSha256) return false;

  const completedText = context.completion.answer_segments.map((segment) => segment.text).join("\n");
  return rulesContextForTurn(turn) !== undefined || turn.assistant_text === completedText;
}

function isGraphOffPlanHistoryBound(turn: WorldAgentConversationHistoryTurn, request: WorldPlanAgentTurnRequestV1,
  origin: WorldPlanPendingAskOrigin): boolean {
  const provenance = turn.provenance, basis = provenance.primary_work;
  const context = rulesContextForTurn(turn);
  const targets = provenance.supporting_work.filter(ref => ref.kind === 'dmb_plan_playable_target_v1');
  return request.graph_request.mode === 'none' && graphContextForTurn(turn) === undefined
    && (!context || context.accepted_binding.base_disposition === 'absent')
    && provenance.selected_object.resolution === 'absent'
    && !provenance.supporting_work.some(ref => ref.kind === 'world_graph_revision' || ref.kind === 'dmb_play_graph_binding_v1')
    && basis.resolution === 'resolved' && basis.kind === 'plan' && basis.object_id === origin.documentId
    && basis.object_revision === origin.objectRevision && basis.work_revision_id === origin.workRevisionId
    && basis.revision_n === origin.revisionN && basis.content_sha256 === origin.contentSha256
    && (request.playable_target ? targets.length === 1 && targets[0].resolution === 'resolved'
      && targets[0].object_id === request.playable_target.id && ['v1','v2'].includes(String(targets[0].revision)) : targets.length === 0);
}

async function confirmedAskHistoryMatches(
  page: WorldAgentConversationHistoryResponse,
  stored: StoredPendingAsk,
  conversationId: string,
  answer: string,
): Promise<boolean> {
  const envelope = stored.envelope;
  if (!envelope || page.world_id !== envelope.origin.worldId
    || page.conversation_state !== "active" || page.conversation_id !== conversationId
    || page.active_conversation_id !== conversationId) return false;
  const idempotencyKey = await pendingPlanAskIdempotencyKey(stored);
  return Boolean(idempotencyKey && page.turns.filter(turn =>
    completedHistoryTurnMatchesPendingAsk(page,turn,stored,idempotencyKey,
      envelope.request.plan_context_policy ? undefined : conversationId)
    && turn.assistant_text === answer).length === 1);

}

function failedHistoryTurnMatchesPendingAsk(
  page: WorldAgentConversationHistoryResponse,
  turn: WorldAgentConversationHistoryTurn,
  stored: StoredPendingAsk,
  idempotencyKey: string,
): boolean {
  const envelope = stored.envelope;
  if (!envelope) return false;
  const { request, origin } = envelope;
  if ((page.schema !== "dmb_agent_conversation_history_v3" && page.schema !== "dmb_agent_conversation_history_v4")
    || !("idempotency_key" in turn)
    || turn.idempotency_key !== idempotencyKey
    || page.world_id !== origin.worldId
    || !historyPageMatchesPendingAskConversation(page, origin)
    || !["failed", "interrupted"].includes(turn.lifecycle_status)
    || turn.user_text !== request.message
    || turn.provenance.world_id !== origin.worldId
    || turn.provenance.surface_resolution !== "resolved"
    || turn.provenance.surface_id !== request.surface.surface_id
    || typeof request.surface.instance_id !== "string"
    || turn.provenance.surface_instance_id !== request.surface.instance_id) return false;

  if (!request.plan_context_policy) return isGraphOffPlanHistoryBound(turn,request,origin);
  const context = "plan_context" in turn ? turn.plan_context : undefined;
  if (!context
    || !isWorldPlanContextProjection(context, request, true)
    || context.completion !== null
    || context.execution === null
    || context.execution.claimability === "completed"
    || !isHistoryPlanReceiptBound(context.receipt, turn.provenance, origin.worldId,turn.user_text)) return false;

  const basis = planEvidenceWork(context.receipt).plan_basis;
  return basis.world_id === origin.worldId
    && basis.document_id === origin.documentId
    && basis.object_revision === origin.objectRevision
    && basis.work_revision_id === origin.workRevisionId
    && basis.revision_n === origin.revisionN
    && basis.content_sha256 === origin.contentSha256;
}

async function classifyTerminalFailedPendingAsks(
  page: WorldAgentConversationHistoryResponse,
  worldId: string,
  documentId: string,
  isCurrent: () => boolean,
): Promise<ConfirmedTerminalFailureAsk[]> {
  if ((page.schema !== "dmb_agent_conversation_history_v3" && page.schema !== "dmb_agent_conversation_history_v4")) return [];
  const pending = readPendingAsks(worldId, documentId)
    .filter((stored) => stored.envelope !== null);
  const correlated = await Promise.all(pending.map(async (stored) => ({
    stored,
    key: await pendingPlanAskIdempotencyKey(stored),
  })));
  if (!isCurrent()) return [];

  const candidates = correlated.flatMap(({ stored, key }) => {
    if (!key) return [];
    const matchingRows = page.turns.filter((turn) => "idempotency_key" in turn && turn.idempotency_key === key);
    if (matchingRows.length !== 1) return [];
    const turn = matchingRows[0]!;
    return failedHistoryTurnMatchesPendingAsk(page, turn, stored, key)
      ? [{ stored, key, historyTurnId: turn.turn_id }]
      : [];
  });
  const matchesByKey = new Map<string, number>();
  for (const candidate of candidates) matchesByKey.set(candidate.key, (matchesByKey.get(candidate.key) ?? 0) + 1);
  return candidates
    .filter((candidate) => matchesByKey.get(candidate.key) === 1)
    .map(({ stored, historyTurnId }) => ({
      storageKey: stored.storageKey,
      serialized: stored.serialized,
      historyTurnId,
      clientTurnId: stored.envelope!.request.turn_id,
    }));
}

function reconcileCompletedPendingAsks(
  page: WorldAgentConversationHistoryResponse,
  worldId: string,
  documentId: string,
  isCurrent: () => boolean,
  capturedPending?: StoredPendingAsk[],
): Promise<{ refreshPendingList: boolean; storageError: string | null; confirmedTurnIds: string[] }> {
  if ((page.schema !== "dmb_agent_conversation_history_v3" && page.schema !== "dmb_agent_conversation_history_v4")) {
    return Promise.resolve({ refreshPendingList: false, storageError: null, confirmedTurnIds: [] });
  }
  const pending = (capturedPending ?? readPendingAsks(worldId, documentId))
    .filter((stored) => stored.envelope !== null);
  return Promise.all(pending.map(async (stored) => ({
    stored,
    key: await pendingPlanAskIdempotencyKey(stored),
  }))).then(async (correlated) => {
    if (!isCurrent()) return { refreshPendingList: false, storageError: null, confirmedTurnIds: [] };
    const candidates = correlated.flatMap(({ stored, key }) => {
      if (!key) return [];
      const matchingRows = page.turns.filter((turn) => "idempotency_key" in turn && turn.idempotency_key === key);
      if (matchingRows.length !== 1) return [];
      const turn = matchingRows[0]!;
      return completedHistoryTurnMatchesPendingAsk(page, turn, stored, key)
        ? [{ stored, key }]
        : [];
    });
    const matchesByKey = new Map<string, number>();
    for (const candidate of candidates) matchesByKey.set(candidate.key, (matchesByKey.get(candidate.key) ?? 0) + 1);

  const confirmedTurnIds: string[] = [];
  let refreshPendingList = false;
  let storageError: string | null = null;
    for (const candidate of candidates) {
      if (!isCurrent()) break;
      if (matchesByKey.get(candidate.key) !== 1) continue;
      const result = await clearPendingAskIfUnchanged(candidate.stored, isCurrent);
      if (result.kind === "cleared") {
        confirmedTurnIds.push(candidate.stored.envelope!.request.turn_id);
        dispatchPendingAskSettlement(candidate.stored, result);
      } else {
        // A replacement envelope or storage failure stays visible and intact.
        refreshPendingList = true;
        if (result.kind === "unavailable") storageError = result.message;
      }
    }
    return { refreshPendingList, storageError, confirmedTurnIds };
  });
}

async function validateWorldPlanResponse(
  value: unknown,
  request: WorldPlanAgentTurnRequestV1,
): Promise<ValidationResult> {
  const hasPolicy = request.plan_context_policy !== undefined;
  const baseKeys = [
    "schema",
    "client_thread_id",
    "turn_id",
    "surface",
    "owner_scope",
    "primary_work",
    "client_work_state_reported",
    "graph",
    "conversation",
    "answer",
  ];
  const mixed = isRecord(value) && value.schema === 'dmb_agent_rules_turn_response_v1';
  const hasProposal=isRecord(value)&&Object.hasOwn(value,'plan_proposal');
  const topKeys = [...(mixed ? [...baseKeys, 'rules_context'] : hasPolicy ? [...baseKeys, "plan_context"] : baseKeys),...(hasProposal?['plan_proposal']:[])];
  if (!hasExactKeys(value, topKeys)
    || value.schema !== (mixed ? 'dmb_agent_rules_turn_response_v1' : hasPolicy ? "dmb_agent_turn_response_v2" : "dmb_agent_turn_response_v1")
    || value.client_thread_id !== request.client_thread_id
    || value.turn_id !== request.turn_id) {
    return { ok: false, message: RESPONSE_MISMATCH };
  }

  if (mixed && (!isRecord(value.answer) || !isRecord(value.conversation)
    || typeof value.conversation.conversation_id !== 'string'
    || !isRulesAnswerContext(value.rules_context, value.answer.text, request.owner_scope.world_id,
      base => isWorldPlanContextProjection(base, request),
      typeof value.conversation.conversation_id === 'string' ? { conversationId: value.conversation.conversation_id } : undefined,
      c => isRulesUnclaimedContext(c, request.owner_scope.world_id, request))
    || !await rulesAnswerDigestsBound(value.rules_context, value.answer.text as string))) return { ok: false, message: RESPONSE_MISMATCH };
  const mixedContext = mixed ? value.rules_context as RulesAnswerContext : undefined;
  const candidateContext = mixed ? mixedContext?.base_context : value.plan_context;
  const planContext = hasPolicy
    ? isWorldPlanContextProjection(candidateContext, request) ? candidateContext : null
    : null;
  const unclaimed = mixedContext?.unclaimed_context;
  if (hasPolicy && !planContext && !unclaimed) return { ok: false, message: RESPONSE_MISMATCH };
  const responseReceipt = planContext?.receipt ?? unclaimed?.receipt;
  if (responseReceipt && !await isReceiptDigestBound(responseReceipt)) {
    return { ok: false, message: RESPONSE_MISMATCH };
  }

  if(hasProposal){
    const proposal=value.plan_proposal,capture=request.plan_authoring_capture;
    if (!isPlanAuthoredProposal(proposal) || !capture) return {ok:false,message:RESPONSE_MISMATCH};
    const originalCapture = canonicalJson(capture);
    const returnedCapture = canonicalJson(proposal.capture);
    const offeredPlacement = request.plan_placement_catalog?.entries.some(entry =>
      entry.kind !== "captured_target" && entry.position !== null && entry.root_boundary !== null
      && entry.target_capture_sha256 === proposal.origin.capture_sha256
      && returnedCapture === canonicalJson({
        ...capture,
        schema: "dmb_plan_authoring_boundary_capture_v1",
        target_kind: "insert_at_boundary",
        root_boundary: entry.root_boundary,
        from: entry.position,
        to: entry.position,
      }),
    );
    const composedPlacement = capture.schema === 'dmb_plan_authoring_composed_snapshot_v1'
      && proposal.capture.schema === 'dmb_plan_authoring_slot_boundary_capture_v1'
      && matchesComposedPlanProposal(capture, proposal.capture);
    if((returnedCapture !== originalCapture && !offeredPlacement && !composedPlacement)
      ||proposal.capture.world_id!==request.owner_scope.world_id||proposal.capture.document_id!==request.primary_work.object_id
      ||proposal.capture.base_revision!==request.primary_work.expected_revision
      ||proposal.origin.basis.revision_n!==request.primary_work.expected_revision_n
      ||proposal.origin.context_receipt_sha256!==responseReceipt?.context_receipt_sha256
      ||!isHistoryPlanReceiptKind(responseReceipt)
      ||canonicalJson(proposal.origin.basis)!==canonicalJson(planEvidenceWork(responseReceipt).plan_basis)
      ||proposal.origin.idempotency_key!==await worldTurnIdempotencyKey(request.owner_scope.world_id,request.turn_id)
      ||!await planProposalDigestsBound(proposal))return {ok:false,message:RESPONSE_MISMATCH};
  }
  const surface = value.surface;
  if (!hasExactKeys(surface, ["surface_id", "instance_id", "status"])
    || surface.surface_id !== "plan"
    || surface.instance_id !== request.surface.instance_id
    || surface.status !== "resolved") {
    return { ok: false, message: RESPONSE_MISMATCH };
  }

  const owner = value.owner_scope;
  if (!hasExactKeys(owner, ["status", "kind", "owner_id", "name"])
    || owner.status !== "resolved"
    || owner.kind !== "world"
    || owner.owner_id !== request.owner_scope.world_id
    || !isNullableString(owner.name)) {
    return { ok: false, message: "The selected World could not be verified for this Plan response." };
  }

  const replayTrace = (isRecord(value.answer)
    && isDurableReceiptReplayTrace(value.answer.trace, request.turn_id))
    || planContext?.delivery_replay === true || unclaimed?.delivery_replay === true;
  const work = value.primary_work;
  if (!hasExactKeys(work, ["status", "kind", "object_id", "revision_used", "expected_revision", "content_basis"])
    || work.kind !== "plan"
    || work.object_id !== request.primary_work.object_id
    || work.expected_revision !== request.primary_work.expected_revision
    || work.status !== "resolved"
    || work.revision_used !== request.primary_work.expected_revision
    || !isPositiveRevision(work.revision_used)
    || !(matchesCommittedPlanBasis(work.content_basis, request)
      || (work.content_basis === null && replayTrace))) {
    return { ok: false, message: "The saved Plan identity or committed revision could not be verified. Reopen the Plan and try again." };
  }
  const replayed = work.content_basis === null && replayTrace;
  const responseContentBasis = matchesCommittedPlanBasis(work.content_basis, request)
    ? work.content_basis
    : null;

  if (value.client_work_state_reported !== request.client_work_state) {
    return { ok: false, message: RESPONSE_MISMATCH };
  }

  const graph = value.graph;
  if (!hasExactKeys(graph, [
    "status",
    "world_id",
    "campaign_id",
    "scope_mode",
    "revision_id",
    "focus",
    "selection_node_id",
    "selection_found",
    "head_revision_id",
    "is_head",
  ])
    || graph.status !== "not_requested"
    || graph.world_id !== null
    || graph.campaign_id !== null
    || graph.scope_mode !== null
    || graph.revision_id !== null
    || graph.focus !== null
    || graph.selection_node_id !== null
    || graph.selection_found !== null
    || graph.head_revision_id !== null
    || graph.is_head !== null) {
    return { ok: false, message: RESPONSE_MISMATCH };
  }

  const conversation = value.conversation;
  const conversationKeys = isRecord(conversation) && Object.prototype.hasOwnProperty.call(conversation, "conversation_id")
    ? ["client_thread_id", "turn_id", "pointer_status", "pointer_id", "conversation_id"]
    : ["client_thread_id", "turn_id", "pointer_status", "pointer_id"];
  if (!hasExactKeys(conversation, conversationKeys)
    || conversation.client_thread_id !== request.client_thread_id
    || conversation.turn_id !== request.turn_id
    || !POINTER_STATUSES.includes(conversation.pointer_status as (typeof POINTER_STATUSES)[number])
    || !isNullableString(conversation.pointer_id)
    || (Object.prototype.hasOwnProperty.call(conversation, "conversation_id")
      && !isNullableString(conversation.conversation_id))) {
    return { ok: false, message: RESPONSE_MISMATCH };
  }
  if (replayed && (conversation.pointer_status !== "reused"
    || conversation.pointer_id !== null
    || typeof conversation.conversation_id !== "string"
    || !conversation.conversation_id.trim())) {
    return { ok: false, message: RESPONSE_MISMATCH };
  }

  if(hasProposal&&isPlanAuthoredProposal(value.plan_proposal)&&conversation.conversation_id!==value.plan_proposal.origin.conversation_id)
    return {ok:false,message:RESPONSE_MISMATCH};
  const answer = value.answer;
  const expectedGraphGrounded = mixedContext ? mixedContext.accepted_binding.graph_used : planContext?.completion
    ? ["graph_grounded", "graph_grounded_partial"].includes(planContext.completion.answer_context_status)
    : false;
  const answerKeys = ["status", "text", "code", "message", "graph_grounded", "trace"];
  if (isRecord(answer) && Array.isArray(answer.saved_statblocks) && answer.saved_statblocks.length === 0) {
    answerKeys.push("saved_statblocks");
  }
  if (!hasExactKeys(answer, answerKeys)
    || !["ok", "error"].includes(String(answer.status))
    || !isNullableString(answer.text)
    || !isNullableString(answer.code)
    || !isNullableString(answer.message)
    || answer.graph_grounded !== expectedGraphGrounded
    || !isRecord(answer.trace)) {
    return { ok: false, message: RESPONSE_MISMATCH };
  }
  if(!mixed&&planContext?.schema==='dmb_agent_surface_native_context_response_v1'&&answer.text!==planContext.completion?.answer_segments.map(s=>s.text).join('\n'))return {ok:false,message:RESPONSE_MISMATCH};
  if (answer.status !== "ok" || typeof answer.text !== "string" || !answer.text.trim()
    || answer.code !== null || answer.message !== null) {
    return { ok: false, message: "DungeonBuddy could not complete this turn. Try again." };
  }

  const summary: WorldPlanAgentTurnResolvedSummary = {
    surfaceId: "plan",
    instanceId: request.surface.instance_id,
    ownerStatus: "resolved",
    ownerId: request.owner_scope.world_id,
    workKind: "plan",
    workObjectId: request.primary_work.object_id,
    workStatus: work.status as WorldPlanAgentTurnResolvedSummary["workStatus"],
    expectedRevision: request.primary_work.expected_revision,
    revisionUsed: work.revision_used,
    ...(responseContentBasis ? {
      contentBasis: {
        worldId: responseContentBasis.world_id,
        documentId: responseContentBasis.document_id,
        objectRevision: responseContentBasis.object_revision,
        workRevisionId: responseContentBasis.work_revision_id,
        revisionN: responseContentBasis.revision_n,
        contentSha256: responseContentBasis.content_sha256,
        committedStatus: "committed" as const,
        hasDivergentWorkingCopy: responseContentBasis.has_divergent_working_copy,
      },
    } : {}),
    clientWorkState: request.client_work_state,
    graphStatus: "not_requested",
    pointerStatus: conversation.pointer_status as WorldPlanAgentTurnResolvedSummary["pointerStatus"],
  };
  return { ok: true, value: { answer: answer.text, trace: answer.trace, summary, conversationId: typeof conversation.conversation_id === "string" ? conversation.conversation_id : null, replayed,
    planReceiptBasis: isHistoryPlanReceiptKind(responseReceipt) ? planEvidenceWork(responseReceipt).plan_basis : null } };
}

function isScopedPlanThread(
  thread: AgentInteractionThread | null,
  namespace: string,
  documentId: string,
): thread is AgentInteractionThread {
  return Boolean(thread
    && thread.campaignId === namespace
    && thread.surfaceId === "plan"
    && thread.session === null
    && thread.documentId === documentId);
}

export function WorldPlanAgentConversation({
  visible = true,
  localPlanDraftKey,
  readWorkingTarget,
  playMode = null,
  buildMode = null,
  presentationHosts,
  sceneCitationTarget,
  worldId,
  worldName,
  documentId,
  surfaceInstanceId,
  revision,
  editBridge,
  draftGeneration,
  selectionGeneration,
  savedDirty,
  pageReady,
  saveInFlight,
  sectionScopeKey,
  playableTarget = null,
  playableTargetBasis = null,
  playableTargetStale = false,
  onClearPlayableTarget = () => undefined,
  playableEditTarget = null,
  playableEditTargetGeneration = 0,
  playableEditTargetStale = false,
  playableEditTargetDirty = false,
  editorSelectionActive = false,
  playableTargetLabel,
  playableEditTargetLabel,
  onClearPlayableEditTarget = () => undefined,
  onSavePlan,
  savePlanEnabled = false,
  imagePromptHost,
}: WorldPlanAgentConversationProps) {
  const auth = useHostedAuthStatus();
  const localOperator = auth.status === "local_operator";
  const account = conversationAccount(auth.status, auth.subject);
  const guidance=useGuidedTour();
  const selectedWorld = useSelectedWorld();
  const agent = useAgentInteraction();
  const sharedConversation = useWorldAgentConversationState();
  const [localHistory, setLocalHistory] = useState<WorldAgentConversationHistoryResponse | null>(null);
  const history = sharedConversation?.worldId === worldId ? sharedConversation.history : localHistory;
  // Keep validated turns paired by index with the source rows used by display and retry.
  type MessageSnapshot = { source: ActiveConversationMessages; history: WorldAgentConversationHistoryResponseV3 };
  const [messagesSnapshot, setMessagesSnapshot] = useState<MessageSnapshot | null>(null);
  const messagesRef = useRef<MessageSnapshot | null>(null);
  function publishMessages(next: MessageSnapshot | null) {
    messagesRef.current = next;
    setMessagesSnapshot(next);
  }
  const historyReadBusy = useRef<number | null>(null);
  const messagePage = messagesSnapshot?.source ?? null;
  const messageHistory = messagesSnapshot?.history ?? null;
  const { displayHistory, savedMessages, fullTurns } = useMemo(() => {
    const savedMessages = new Map<WorldAgentConversationHistoryTurn, ActiveConversationMessages["messages"][number]>();
    const fullTurns = new Map<string, WorldAgentConversationHistoryTurn>();
    for (const turn of history?.turns ?? []) fullTurns.set(turn.turn_id, turn);
    if (!messagePage || !messageHistory || !history || !sameHistoryPointer(messageHistory, history)) {
      return { displayHistory: history, savedMessages, fullTurns };
    }

    // A light row supersedes a stale receipt. Bind display metadata only to
    // the exact turn object selected for this conversation and revision.
    const turns = new Map(fullTurns);
    messageHistory.turns.forEach((row, index) => {
      const full = fullTurns.get(row.turn_id);
      const selected = full && sameSavedMessage(full, row) ? full : row;
      turns.set(row.turn_id, selected);
      if (selected.provenance.world_id === messagePage.world_id) {
        savedMessages.set(selected, messagePage.messages[index]!);
      }
    });
    const ordered = [...turns.values()].sort((a, b) => a.sequence - b.sequence);
    const displayHistory = { ...messageHistory, turns: ordered as WorldAgentConversationHistoryResponseV3["turns"] };
    return { displayHistory, savedMessages, fullTurns };
  }, [history, messageHistory, messagePage]);

  const setHistory = sharedConversation?.worldId === worldId ? sharedConversation.setHistory : setLocalHistory;
  const askSlot = useAskPluginSlotOptional();
  const verifiedWorldId = selectedWorld.kind === "managed" ? selectedWorld.worldId : null;
  const isBuild = buildMode !== null;
  const launcherFocus = askSlot?.launcherFocus;
  const takeLauncherFocus = useCallback(() => {
    if (launcherFocus?.current !== (isBuild ? "build" : "play")) return false;
    launcherFocus.current = null;
    return true;
  }, [isBuild, launcherFocus]);
  const surfaceRequests = useSurfaceConversationRequests();
  const surfacePreparationRef = useRef(false);
  const [surfacePreparing,setSurfacePreparing] = useState(false);
  const [libraryOpen,setLibraryOpen]=useState(false);
  const [conversationSwitching,setConversationSwitching]=useState(false);
  const conversationSwitchRef=useRef(false);

  const surfaceVisibleRef = useRef(visible);surfaceVisibleRef.current=visible;
  const surfaceObjectId=buildMode?.savedSource?.documentId;
  useEffect(()=>{
    if(!isBuild||!verifiedWorldId||!surfaceObjectId)return;
    return()=>cancelSurfaceConversationTarget(verifiedWorldId,'build',surfaceObjectId);
  },[isBuild,verifiedWorldId,surfaceObjectId]);
  const isReadOnly = playMode !== null || isBuild;
  // The chrome mounts this host after opening the pane. Follow the viewport once its portal exists.
  const portalHost = isReadOnly && !presentationHosts ? askSlot?.hostElement : null;
  const currentReadOnlyContext = isBuild ? buildMode?.savedSource : playMode?.admittedRun;
  const worldOnly = !guestBuildActive() && (isBuild ? !buildMode?.savedSource : !isReadOnly && !documentId && pageReady);
  const planReady = Boolean(!isReadOnly && pageReady
    && verifiedWorldId === worldId
    && documentId
    && surfaceInstanceId
    && isPositiveRevision(revision));
  const namespace = planReady && documentId ? planThreadNamespace(worldId, documentId) : null;
  const surfaceContext = useMemo(() => visible && !isReadOnly && namespace && documentId ? ({
    surfaceId: "plan" as const,
    label: "World Plan conversation",
    campaignId: namespace,
    documentId,
    sessionNumber: null,
    ambientSummary: "Plan requests use the captured working draft and exact saved revision; World evidence remains distinct.",
    sourceEnvelope: null,
  }) : null, [documentId, namespace, visible, isReadOnly]);
  usePublishAgentSurfaceContext(surfaceContext);
  useRegisterAskPluginPresence(visible && (planReady || ((worldOnly || isReadOnly) && verifiedWorldId === worldId)));

  const scopeMatches = Boolean(namespace
    && documentId
    && agent.scope?.campaignId === namespace
    && agent.scope.surfaceId === "plan"
    && agent.scope.sessionNumber === null
    && agent.scope.documentId === documentId);
  const activeThread = isScopedPlanThread(agent.activeThread, namespace ?? "", documentId ?? "")
    ? agent.activeThread
    : null;
  const scopeKey = `${worldId}\u001f${documentId ?? ""}`;
  const requestFenceKey = JSON.stringify({
    worldId: verifiedWorldId,
    documentId,
    surfaceInstanceId,
    revision,
    planReady,
    saveInFlight,
  });
  const askPresentationFenceKey = JSON.stringify({
    requestFenceKey,
    playableTarget: playableTarget ? {
      kind: playableTarget.kind,
      id: playableTarget.id,
    } : null,
    playableTargetBasis: playableTargetBasis ? {
      revision: playableTargetBasis.revision,
      contentSha256: playableTargetBasis.contentSha256,
    } : null,
    playableTargetStale,
    selectionGeneration,
    draftGeneration,
    savedDirty,
  });
  const questionTargetStale = playableTargetStale || Boolean(playableTarget
    && (!playableTargetBasis || playableTargetBasis.revision !== revision));
  const effectiveEditTarget = editorSelectionActive ? null
    : playableEditTarget ?? (playableTarget?.kind === "scene" ? playableTarget : null);
  const effectiveEditTargetStale = !editorSelectionActive && (playableEditTarget
    ? playableEditTargetStale : playableTarget?.kind === "scene" && playableTargetStale);
  const displayedEditKind = editorSelectionActive ? "replace_selection"
    : effectiveEditTarget ? "replace_playable_body" : "insert_at_caret";
  const displayedEditScope = editorSelectionActive ? "Replace selected editor text"
    : effectiveEditTarget ? `Replace ${effectiveEditTarget.kind} body: ${(playableEditTarget ? playableEditTargetLabel : playableTargetLabel) || effectiveEditTarget.id} (${effectiveEditTarget.id})`
      : "Insert at editor cursor — no scene or text target selected";
  const lastPlanScopeForReviewRef = useRef(agent.scope);
  if (!isReadOnly && scopeMatches) lastPlanScopeForReviewRef.current = agent.scope;
  const reviewScope = !isReadOnly && scopeMatches ? agent.scope : lastPlanScopeForReviewRef.current;
  // Route chrome can replace the portal host while the captured Plan and edit target remain unchanged.
  // Apply still checks the live mounted Plan and provider binding before touching the draft.
  const currentPlanProposalFenceKey = JSON.stringify({
    requestFenceKey,
    conversationId: history?.conversation_id ?? null,
    pointerRevision: history?.pointer_revision ?? null,
    draftGeneration,
    selectionGeneration,
    savedDirty,
    playableEditTarget,
    playableEditTargetGeneration,
    playableEditTargetStale,
    editorSelectionActive,
    effectiveEditTarget,
    effectiveEditTargetStale,
    sceneBasis: !editorSelectionActive && !playableEditTarget && playableTarget?.kind === "scene" ? playableTargetBasis : null,
    agentScope: reviewScope ? {
      campaignId: reviewScope.campaignId,
      surfaceId: reviewScope.surfaceId ?? null,
      sessionNumber: reviewScope.sessionNumber,
      documentId: reviewScope.documentId ?? null,
    } : null,
  });
  const lastPlanProposalFenceRef = useRef(currentPlanProposalFenceKey);
  if (!isReadOnly && scopeMatches) lastPlanProposalFenceRef.current = currentPlanProposalFenceKey;
  const proposalFenceKey = isReadOnly || !scopeMatches ? lastPlanProposalFenceRef.current : currentPlanProposalFenceKey;
  const [localComposerDrafts, setLocalComposerDrafts] = useState<Record<string, string>>({});
  const composerDrafts = sharedConversation?.worldId === worldId ? sharedConversation.composerDrafts : localComposerDrafts;
  const setComposerDrafts = sharedConversation?.worldId === worldId ? sharedConversation.setComposerDrafts : setLocalComposerDrafts;
  const admittedComposerRunId = playMode?.admittedRun?.runId;
  const runDraftKey = `play:${admittedComposerRunId ?? "unadmitted"}`;
  const parentPlanId = playMode?.admittedRun?.worldId === worldId ? playMode.admittedRun.parentPlanId : undefined;
  const retainedRunScope = parentPlanId ? JSON.stringify([worldId, parentPlanId, admittedComposerRunId]) : null;
  const [selectedRetainedRunScope, setSelectedRetainedRunScope] = useState<string | null>(null);
  const usingRetainedRunDraft = retainedRunScope !== null && selectedRetainedRunScope === retainedRunScope;
  const retainedRunReferences = useMemo(() => {
    if (!parentPlanId || !admittedComposerRunId) return false;
    try {
      return readComposerReferences(sessionStorage, worldId, admittedComposerRunId, "play").references.length > 0
        || readComposerReferenceRecoveries(sessionStorage, worldId, admittedComposerRunId, "play").length > 0;
    } catch {
      // Keep unreadable bytes reachable through the existing recovery controls.
      return true;
    }
    // Recheck retained references after the user returns to the Adventure draft.
  }, [admittedComposerRunId, parentPlanId, usingRetainedRunDraft, worldId]);
  const sharedPlanDraftId = parentPlanId && !usingRetainedRunDraft ? parentPlanId : null;
  const composerDraftKey = isBuild
    ? `build:${buildMode?.savedSource?.documentId ?? buildMode?.localDraftKey ?? "unavailable"}`
    : isReadOnly && !sharedPlanDraftId ? runDraftKey : `plan:${sharedPlanDraftId ?? documentId ?? localPlanDraftKey ?? "unsaved"}`;
  const composerMessage = composerDrafts[composerDraftKey] ?? "";
  const [interruptedDraft, setInterruptedDraft] = useState<{key: string; text: string} | null>(null);
  const [appearanceProposal, setAppearanceProposal] = useState<AppearanceAccent | null>(null);
  const setComposerMessage = (action: string | ((current: string) => string)) => {
    if (interruptedDraft?.key === composerDraftKey) setInterruptedDraft(null);
    setComposerDrafts((drafts) => {
      const current = drafts[composerDraftKey] ?? "";
      const next = typeof action === "function" ? action(current) : action;
      return next === current ? drafts : { ...drafts, [composerDraftKey]: next };
    });
  };
  const composerEditGenerationRef = useRef(0);
  const lastVisiblePlanDocumentRef = useRef<string | null>(null);
  useLayoutEffect(() => {
    if (!sharedConversation || !visible || isReadOnly) return;
    const priorDocument = lastVisiblePlanDocumentRef.current;
    if (priorDocument && priorDocument !== documentId) {
      composerEditGenerationRef.current += 1;
      setContinuationOfActionId(null);
    }
    lastVisiblePlanDocumentRef.current = documentId;
  }, [sharedConversation?.worldId, visible, isReadOnly, documentId]);
  function restoreSubmittedDraft(snapshot: string, generation: number) {
    setComposerMessage((current) => current === "" && composerEditGenerationRef.current === generation ? snapshot : current);
  }
  const [retryPresentationOrigin, setRetryPresentationOrigin] = useState<{scopeKey:string;turnId:string}|null>(null);
  const [submittedMessage, setSubmittedMessage] = useState<{
    id: string; scopeKey: string; conversationId: string | null; pointerRevision: number | null;
    message: string; kind: "discuss" | "propose";
    authoredReferences?: import("../../api/types").AuthoredReferencesV2;
    idempotencyKey?: string | null;
  } | null>(null);
  const confirmedResetRef = useRef<{ commandId: string; worldId: string; conversationId: string; pointerRevision: number } | null>(null);
  const [retiredProposalTurns, setRetiredProposalTurns] = useState<{
    scopeKey: string; turns: AgentInteractionTurn[]; positions: WorldPlanLocalProposalPosition[];
  } | null>(null);
  const [composerIntent, setComposerIntent] = useState<"discuss" | "propose">("discuss");
  const [continuationOfActionId, setContinuationOfActionId] = useState<string | null>(null);
  const [composerIntentCorrection, setComposerIntentCorrection] = useState<{
    message: string;
    intent: "discuss" | "propose";
  } | null>(null);
  const [newReplyAvailable, setNewReplyAvailable] = useState(false);
  const followsLatestRef = useRef(true);
  const hasObservedConversationHistoryRef = useRef(false);
  const observedConversationIdRef = useRef<string | null>(null);
  const observedAssistantReplyKeyRef = useRef<string | null>(null);
  const olderPageScrollAnchorRef = useRef<{
    viewport: HTMLElement;
    scrollTop: number;
    scrollHeight: number;
  } | null>(null);
  const playMessagesHostRef = useRef<HTMLDivElement | null>(null);
  const previousVerifiedWorldIdRef = useRef(verifiedWorldId);
  const [useWorldGraphForAsk, setUseWorldGraphForAsk] = useState(true);
  const buildPlacementFenceKey = JSON.stringify([scopeKey, buildMode?.savedSource, history?.conversation_id,
    history?.active_conversation_id, history?.conversation_state, history?.pointer_revision, useWorldGraphForAsk]);
  const buildPlacementLifecycle = useRef({key: buildPlacementFenceKey, bridge: buildMode?.composeBridge, epoch: 0});
  if (buildPlacementLifecycle.current.key !== buildPlacementFenceKey
    || buildPlacementLifecycle.current.bridge !== buildMode?.composeBridge) {
    buildPlacementLifecycle.current = {key: buildPlacementFenceKey, bridge: buildMode?.composeBridge,
      epoch: buildPlacementLifecycle.current.epoch + 1};
  }
  const buildPlacementEpoch = buildPlacementLifecycle.current.epoch;
  const [buildPlacementFailure, setBuildPlacementFailure] = useState<{
    fenceKey: string; epoch: number; message: string; generation: number; reason: string;
    bridge: NonNullable<NonNullable<WorldPlanAgentConversationProps["buildMode"]>["composeBridge"]>;
  } | null>(null);
  const visibleBuildPlacementFailure = isBuild && buildPlacementFailure
    && buildPlacementFailure.fenceKey === buildPlacementFenceKey
    && buildPlacementFailure.epoch === buildPlacementEpoch
    && buildPlacementFailure.bridge === buildMode?.composeBridge
    && buildPlacementFailure.message === composerMessage.trim()
    && buildPlacementFailure.generation === composerEditGenerationRef.current ? buildPlacementFailure : null;
  useLayoutEffect(() => {
    if (previousVerifiedWorldIdRef.current === verifiedWorldId) return;
    previousVerifiedWorldIdRef.current = verifiedWorldId;
    setUseWorldGraphForAsk(true);
  }, [verifiedWorldId]);
  const [graphCredentialStatus, setGraphCredentialStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const referenceSurface = isBuild ? "build" : isReadOnly && !sharedPlanDraftId ? "play" : "plan";
  const referenceWorld = (isBuild || !isReadOnly || playMode?.admittedRun?.worldId === verifiedWorldId) ? verifiedWorldId : null;
  const referencePage = isBuild ? buildMode?.savedSource?.documentId : isReadOnly ? sharedPlanDraftId ?? admittedComposerRunId : documentId;
  const referenceScopeKey=referenceWorld&&referencePage?composerReferenceKey(referenceWorld,referencePage,referenceSurface):null;
  const [composerReferenceState,setComposerReferenceState]=useState<{key:string|null;draft:ComposerReferenceDraft|null;error:string|null}>({key:null,draft:null,error:null});
  const composerReferences=composerReferenceState.key===referenceScopeKey?composerReferenceState.draft?.references??[]:[];
  const composerReferencesReady=!referenceScopeKey||composerReferenceState.key===referenceScopeKey&&!!composerReferenceState.draft&&!composerReferenceState.error;
  const [unreadableReferenceCopy,setUnreadableReferenceCopy]=useState<{key:string;raw:string}|null>(null);
  const [referenceRecoveryCopies,setReferenceRecoveryCopies]=useState<{key:string;copies:{key:string;raw:string}[]} |null>(null);
  const [referenceRecoveryBusy,setReferenceRecoveryBusy]=useState(false);
  const referenceRecoveryScope=useRef(referenceScopeKey);referenceRecoveryScope.current=referenceScopeKey;
  const composerDraftsRef=useRef(composerDrafts);composerDraftsRef.current=composerDrafts;
  useLayoutEffect(()=>{
    setUnreadableReferenceCopy(null);setReferenceRecoveryCopies(null);
    if(!referenceWorld||!referencePage){setComposerReferenceState({key:null,draft:null,error:null});return;}
    try{setReferenceRecoveryCopies({key:referenceScopeKey!,copies:readComposerReferenceRecoveries(sessionStorage,referenceWorld,referencePage,referenceSurface)});}catch(reason){setError(String(reason));}
    try{setComposerReferenceState({key:referenceScopeKey,draft:readComposerReferences(sessionStorage,referenceWorld,referencePage,referenceSurface),error:null});}
    catch(reason){setComposerReferenceState({key:referenceScopeKey,draft:null,error:String(reason)});try{const raw=sessionStorage.getItem(referenceScopeKey!);if(raw!==null)setUnreadableReferenceCopy({key:referenceScopeKey!,raw});}catch{/* Unavailable storage grants no recovery write. */}}
  },[referenceWorld,referencePage,referenceScopeKey,referenceSurface]);
  async function recoverUnreadableReferences(){
    const original=unreadableReferenceCopy,world=referenceWorld,page=referencePage;
    if(!original||!world||!page||original.key!==referenceScopeKey||referenceRecoveryBusy)return;
    setReferenceRecoveryBusy(true);
    try{
      const draft=await recoverComposerReferences(sessionStorage,world,page,original.raw,referenceSurface);
      if(referenceRecoveryScope.current!==original.key)return;
      setComposerReferenceState({key:original.key,draft,error:null});setUnreadableReferenceCopy(null);
      setReferenceRecoveryCopies({key:original.key,copies:readComposerReferenceRecoveries(sessionStorage,world,page,referenceSurface)});
    }catch(reason){if(referenceRecoveryScope.current===original.key)setError(String(reason));}
    finally{setReferenceRecoveryBusy(false);}
  }
  function changeComposerReferences(references:AuthoredReference[]){
    if(!referenceWorld||!referencePage||composerReferenceState.key!==referenceScopeKey||!composerReferenceState.draft)throw new Error('Reopen the current page composer before choosing references.');
    try{
      const draft=writeComposerReferences(sessionStorage,referenceWorld,referencePage,composerReferenceState.draft.serialized,references,null,referenceSurface);
      composerEditGenerationRef.current+=1;setComposerReferenceState({key:referenceScopeKey,draft,error:null});
    }catch(reason){
      throw reason;
    }
  }

  function retireComposerReferenceSubmission(){
    if(!composerReferenceState.draft?.submittedTurnId)return;
    try{changeComposerReferences(composerReferences);}catch(reason){setError(String(reason));}
  }
  const uncertainPlanNoticeRef = useRef<{ turnId: string; message: string } | null>(null);
  const uncertainPlayNoticeRef = useRef<{ turnId: string; message: string } | null>(null);
  const [editError, setEditError] = useState<string | null>(null);
  const localRequestOwner = useConversationRequestOwner();
  const requestOwner = sharedConversation?.requestOwner ?? localRequestOwner;
  const requestOwnerId = useRef(Symbol('conversation-host'));
  const {requestRef, sending} = requestOwner;
  const [replyProse, setReplyProse] = useState<{
    scopeKey: string; conversationId: string | null; turnId: string; text: string; sequence: number; surface: "plan" | "build" | "play"; runFence?: string;
  } | null>(null);
  const [collapsedRetrievalTurn, setCollapsedRetrievalTurn] = useState<string | null>(null);
  const [pendingRetrieval, setPendingRetrieval] = useState<{
    scopeKey: string; conversationId: string | null; turnId: string; frames: RetrievalFrame[];
    surface: "build" | "plan" | "play";
    interrupted?: boolean;
    idempotencyKey: string | null;
  } | null>(null);
  const replyFollowOrigin = useRef<{
    turnId: string; viewport: HTMLElement; scrollTop: number; moved: boolean; following: boolean; revealed: boolean;
    surface: "plan" | "build" | "play";
  } | null>(null);
  const streamedPlanTurn = useRef<string | null>(null);
  const buildReplyAwaitingHistory = useRef<string | null>(null);
  const replyProseObserver = useRef<{token: symbol; scopeKey: string; conversationId: string | null; runFence?: string; presentationFence?: string} | null>(null);
  const previewSeenInViewport = useRef<{
    turnId: string; node: HTMLDivElement; viewport: HTMLElement; top: number; scrollTop: number; scrollRange: number; following: boolean;
  } | null>(null);
  const replyTiming = useRef<BrowserReplyTiming | null>(null);
  useEffect(() => {
    const retainTiming = () => replyTiming.current?.retainBeforePageHide();
    window.addEventListener("pagehide", retainTiming);
    return () => window.removeEventListener("pagehide", retainTiming);
  }, []);
  useLayoutEffect(() => markRecoveryStartup("First conversation controller committed"), []);
  useLayoutEffect(() => {
    if (visible && agent.paneState.isOpen && replyTiming.current?.scopeKey === scopeKey) {
      replyTiming.current.observeRecoveryPaneOpen();
    }
  }, [visible, agent.paneState.isOpen, scopeKey]);
  const historyPublications = useRef<WeakMap<object, HistoryPublicationTiming> | null>(null);
  const observedProseConversationId = history?.conversation_id;
  const currentPlayRunFence = JSON.stringify(playMode?.admittedRun);
  useLayoutEffect(() => {
    const observer = replyProseObserver.current;
    if (observer && (!visible || observer.scopeKey !== scopeKey
      || (observer.presentationFence !== undefined && observer.presentationFence !== askPresentationFenceKey)
      || (observedProseConversationId !== undefined && observedProseConversationId !== observer.conversationId)
      || (observer.runFence !== undefined && observer.runFence !== currentPlayRunFence))) {
      replyProseObserver.current = null;
      setReplyProse(null);
    }
  }, [scopeKey, observedProseConversationId, currentPlayRunFence, askPresentationFenceKey, visible]);
  const retrievalSurface = isBuild ? "build" : playMode ? "play" : "plan";
  useLayoutEffect(() => {
    const timing = replyTiming.current;
    if (timing && (timing.scopeKey !== scopeKey || timing.surface !== retrievalSurface
      || (timing.conversationId !== null && observedProseConversationId !== undefined
        && observedProseConversationId !== timing.conversationId))) replyTiming.current = null;
  }, [scopeKey, retrievalSurface, observedProseConversationId]);

  function resumeReplyTiming(surface: typeof retrievalSurface, world: string, candidates: readonly ReplyRecoveryCandidate[],
    pendingReadStartedAt: number) {
    if (replyTiming.current || surface !== retrievalSurface) return;
    const timing = BrowserReplyTiming.resume(surface, scopeKey, candidates, pendingReadStartedAt);
    if (!timing) return;
    timing.correlation = worldTurnIdempotencyKey(world, timing.turnId).then(key => {
      timing.idempotencyKey = key;
      return key;
    });
    replyTiming.current = timing;
    if (visible && agent.paneState.isOpen) timing.observeRecoveryPaneOpen();
  }

  function observeSavedReply(node: HTMLElement | null, turn: WorldAgentConversationHistoryTurn, snapshot?: object | null) {
    const timing = replyTiming.current;
    const conversationId = history?.conversation_id ?? null;
    if (!node || !visible || !timing) return;
    const completed = turn.lifecycle_status === "completed";
    if (!completed && turn.lifecycle_status !== "failed" && turn.lifecycle_status !== "interrupted") return;
    const phase = completed ? "saved-reply-render" : "failure-render";
    if (!timing.needs(phase)) return;

    const matched = timing.matchesSaved(turn, conversationId);
    // A fast history refresh can render the new row before the reused digest
    // resolves. Sample its frame now and publish only after the exact key joins.
    const awaitingKey = timing.idempotencyKey === null && "idempotency_key" in turn
      && turn.provenance.surface_id === timing.surface
      && (timing.recovered ? Boolean(conversationId && (timing.conversationId === null || conversationId === timing.conversationId))
        : conversationId === timing.conversationId && submittedMessage?.id === timing.turnId && turn.user_text === submittedMessage.message)
      ? timing.correlation : null;
    if (!matched && !awaitingKey) return;
    const publication = snapshot ? historyPublications.current?.get(snapshot) : undefined;
    const committedAt = publication ? performance.now() : null;
    const restoreReadingPosition = () => {
      const origin = replyFollowOrigin.current;
      const preview = previewSeenInViewport.current;
      if (!completed || timing.surface === "build" || !preview?.following || preview.turnId !== timing.turnId
        || origin?.turnId !== timing.turnId || !preview.viewport.contains(node)) return;
      const viewport = preview.viewport;
      const clamped = Math.min(preview.scrollTop, Math.max(0, viewport.scrollHeight - viewport.clientHeight));
      if (Math.abs(viewport.scrollTop - clamped) > 1 && Math.abs(viewport.scrollTop - preview.scrollTop) > 1) return;
      viewport.scrollTop += node.getBoundingClientRect().top - viewport.getBoundingClientRect().top - preview.top;
      origin.scrollTop = viewport.scrollTop;
    };
    let attached = true;
    const observesCommit = () => attached && node.isConnected && replyTiming.current === timing && surfaceVisibleRef.current;
    requestAnimationFrame(() => {
      if (!observesCommit()) return;
      const renderedAt = performance.now();
      const record = () => {
        if (!observesCommit() || !timing.matchesSaved(turn, conversationId)) return;
        if (completed) {
          restoreReadingPosition();
          if (committedAt !== null) timing.recordSavedPublication(publication, committedAt);
          timing.mark("first-reply-render", renderedAt, turn.turn_id);
          if (timing.surface === "build" && timing.failure) {
            const failure = timing.failure;
            setError(current => current === failure ? null : current);
          }
        }
        timing.mark(phase, renderedAt, turn.turn_id);
      };
      if (matched) record();
      else void awaitingKey?.then(record);
    });
    // React can keep the element connected while committing a different snapshot.
    return () => { attached = false; };
  }

  function observeReplyTransport(timing: BrowserReplyTiming | null) {
    if (!timing) return undefined;
    const ownsTiming = () => latestRef.current.mounted && replyTiming.current === timing;
    return {
      onDispatch: () => { if (ownsTiming()) timing.mark("request-dispatch"); },
      onTerminal: () => { if (ownsTiming()) timing.mark("terminal-received"); },
    };
  }

  function observeReplyFailure(node: HTMLElement | null, message: string) {
    const timing = replyTiming.current;
    if (!node || !visible || timing?.failure !== message || !timing.needs("failure-render")) return;
    requestAnimationFrame(() => {
      if (node.isConnected && replyTiming.current === timing && surfaceVisibleRef.current) timing.mark("failure-render");
    });
  }

  useLayoutEffect(() => {
    setPendingRetrieval(current => current && (current.scopeKey !== scopeKey
      || current.surface !== retrievalSurface
      || (observedProseConversationId !== undefined && current.conversationId !== observedProseConversationId))
      ? null : current);
  }, [scopeKey, retrievalSurface, observedProseConversationId]);
  const [composing, setComposing] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const connectionOptionsRef = useRef<HTMLDetailsElement | null>(null);
  const [traceVisible, setTraceVisible] = useState(false);
  const [buildRetryAvailability, setBuildRetryAvailability] = useState<Record<string, "unavailable" | "retry-only">>({});
  const [openedTraceTurns, setOpenedTraceTurns] = useState<Record<string, boolean>>({});
  const [historyLoading, setHistoryLoading] = useState(false);
  const [olderLoading, setOlderLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [sourcePassage, setSourcePassage] = useState<{
    turnId: string; claimId: string; targetId: string;
    status: "loading" | "open" | "unavailable"; content: string | null; message: string | null; partial: boolean;
    page?: WorldGraphRecapContextReadResponseV2; pages?: number; loadingMore?: boolean;
    lines?: { start: number; end: number }; sourceName?: string | null;
  } | null>(null);
  const sourceReadEpochRef = useRef(0);
  const [historyRefreshNonce, setHistoryRefreshNonce] = useState(0);
  const refreshWorldHistory = useCallback(() => setHistoryRefreshNonce(nonce => nonce + 1), []);
  const authoringWorkspace = !guestBuildActive() && (isBuild || !isReadOnly);
  const questionScope = useMemo(() => history && history.world_id === verifiedWorldId
    && history.active_conversation_id === history.conversation_id ? {
      conversation:history.conversation_id, revision:history.pointer_revision,
      hasInstance:(turn:string) => {
        const page = messagesRef.current?.source;
        return page?.world_id === verifiedWorldId && page.conversation_id === history.conversation_id
          && page.messages.some(row => row.provenance.surface_instance_id === turn);
      },
    } : null, [history?.conversation_id,history?.active_conversation_id,history?.pointer_revision,history?.world_id,verifiedWorldId]);
  const [proposalOrderRevision, setProposalOrderRevision] = useState(0);
  const [pendingAsks, setPendingAsks] = useState<StoredPendingAsk[]>([]);
  useEffect(() => {
    if (!submittedMessage || submittedMessage.kind !== "discuss"
      || submittedMessage.idempotencyKey !== undefined) return;
    const stored = pendingAsks.find((item) => item.envelope?.request.turn_id === submittedMessage.id);
    if (!stored) return;
    let active = true;
    void pendingPlanAskIdempotencyKey(stored).then((key) => {
      if (active) setSubmittedMessage((current) => current?.id === submittedMessage.id
        ? { ...current, idempotencyKey: key } : current);
    });
    return () => { active = false; };
  }, [pendingAsks, submittedMessage]);
  const [confirmedTerminalFailureAsks, setConfirmedTerminalFailureAsks] = useState<ConfirmedTerminalFailureAsk[]>([]);
  const [pendingAskLoadError, setPendingAskLoadError] = useState<string | null>(null);
  const [pendingCommands, setPendingCommands] = useState<StoredPendingNewConversation[]>([]);
  const [rejectedRequests,setRejectedRequests]=useState<{world:string;items:RetainedRejectedRequest[]}|null>(null);
  const [rejectedRequestError,setRejectedRequestError]=useState<string|null>(null);
  const [pendingPlayTurn, setPendingPlayTurn] = useState<StoredPendingPlayTurn | null>(null);
  const [observedReadOnlyRecoveries, setObservedReadOnlyRecoveries] = useState<{
    stored: StoredPendingPlayTurn;
    conversationId: string;
  }[]>([]);
  const worldReadOnlyRecoveries = useMemo(() => observedReadOnlyRecoveries.filter(recovery =>
    recovery.stored.request.owner_scope.world_id === verifiedWorldId),
  [observedReadOnlyRecoveries, verifiedWorldId]);
  const checkingReadOnly = useMemo(() => worldReadOnlyRecoveries.filter(recovery =>
    recovery.conversationId === history?.conversation_id), [worldReadOnlyRecoveries, history?.conversation_id]);
  const readOnlyCheckKey = checkingReadOnly.length
    ? JSON.stringify([verifiedWorldId, history?.conversation_id, checkingReadOnly.map(item => item.stored.request.turn_id)])
    : null;
  const [keptTurns, setKeptTurns] = useState<{world: string; items: StoredPendingPlayTurn[]; issues: number} | null>(null);
  function refreshKeptTurns(world: string, includeRejected = false, keys?: readonly string[]) {
    try {
      const { kept, rejected, rejectedIssues } = readRetainedRequests(world, includeRejected, keys);
      setKeptTurns({ world, ...kept });
      if (includeRejected) {
        setRejectedRequests({ world, items: rejected });
        setRejectedRequestError(rejectedIssues
          ? `${rejectedIssues} retained rejection ${rejectedIssues === 1 ? "copy needs" : "copies need"} inspection. Their bytes were preserved.`
          : null);
      }
      return kept.items;
    } catch (reason) {
      if (includeRejected) {
        setRejectedRequests(null);
        setRejectedRequestError(String(reason));
        setPendingPlayLoadError(reason instanceof Error ? reason.message : "Saved Play request recovery is unavailable.");
      }
      setError("Retained requests could not be read. Their recovery copies were kept.");
      return null;
    }
  }
  const [pendingPlayLoadError, setPendingPlayLoadError] = useState<string | null>(null);
  const [pendingPlayLoadedWorldId, setPendingPlayLoadedWorldId] = useState<string | null>(null);
  const [pendingCommandLoadError, setPendingCommandLoadError] = useState<string | null>(null);
  const [newConversationSending, setNewConversationSending] = useState(false);
  const [newConversationError, setNewConversationError] = useState<string | null>(null);
  const [referenceTriggerHost, setReferenceTriggerHost] = useState<HTMLSpanElement | null>(null);
  const [conversationNotice, setConversationNotice] = useState<string | null>(null);
  const confirmedAskNoticeRef = useRef<{
    stored: StoredPendingAsk;
    conversationId: string;
    answer: string;
    notice: string;
  } | null>(null);
  const [editReview, setEditReview] = useState<WorldPlanEditReview | null>(null);
  const [reviewSnapshots, setReviewSnapshots] = useState<Record<string, FrozenPlanEditReview>>({});
  const [applyingTurnId, setApplyingTurnId] = useState<string | null>(null);
  const applyingReviewRef = useRef<WorldPlanEditReview | null>(null);
  const [sectionTargets, setSectionTargets] = useState<PlanSectionOption[]>([]);
  const [selectedSectionTargetId, setSelectedSectionTargetId] = useState("");
  const [sectionTargetStatus, setSectionTargetStatus] = useState<PlanSectionTargetStatus | null>(null);
  const selectedSectionTargetLabel = sectionTargets
    .find((target) => target.id === selectedSectionTargetId)
    ?.label.replace(/^#{1,6}\s+/, "") ?? null;
  const [actionHistory, setActionHistory] = useState<WorldPlanActionProjection[]>([]);
  const [actionHistoryError, setActionHistoryError] = useState<string | null>(null);
  const [conversationActions, setConversationActions] = useState<WorldPlanActionProjection[]>([]);
  const [conversationActionsError, setConversationActionsError] = useState<string | null>(null);
  const newConversationRef = useRef<symbol | null>(null);
  const commandStatusRef = useRef<symbol | null>(null);
  const [commandStatusChecking, setCommandStatusChecking] = useState(false);
  const resolutionGenerationRef = useRef(0);
  const [blockedResolution, setBlockedResolution] = useState<{
    resolutionKey: string; resolutionBytes: string; originalKey: string; originalBytes: string;
    envelope: WorldPlanPendingNewConversation; record: WorldCommandResolutionRecordV1; generation: number;
  } | null>(null);
  const historySnapshotRef = useRef<WorldAgentConversationHistoryResponse | null>(null);
  useLayoutEffect(() => {
    sourceReadEpochRef.current += 1;
    setSourcePassage(null);
  }, [scopeKey, verifiedWorldId, history?.conversation_id]);
  const historyGenerationRef = useRef(0);
  const olderHistoryReadRef = useRef<AbortController | null>(null);
  const historyReadScopeRef = useRef<string | null>(null);
  const legacyHistoryRef = useRef<{ scopeKey: string; thread: AgentInteractionThread; rawBytes: string | null } | null>(null);
  const proposalRequestRef = useRef<{ token: symbol; threadId: string; fenceKey: string; providerThreadId: string | null } | null>(null);
  const proposalIntentRef = useRef<{ fingerprint: string; idempotencyKey: string } | null>(null);
  const editReviewRef = useRef<WorldPlanEditReview | null>(null);
  const sectionScanRef = useRef<PlanSectionScan | null>(null);
  const sectionOperationRef = useRef<symbol | null>(null);
  const latestRef = useRef({
    buildSurface: isBuild,
    playRunFence: currentPlayRunFence,
    fenceKey: requestFenceKey,
    presentationFenceKey: askPresentationFenceKey,
    buildPlacementFenceKey,
    buildPlacementEpoch,
    buildPlacementBridge: buildMode?.composeBridge,
    buildDocumentId: buildMode?.savedSource?.documentId,
    proposalFenceKey,
    threadId: activeThread?.threadId ?? null,
    providerThreadId: agent.activeThread?.threadId ?? null,
    savePlanEnabled,
    saveInFlight,
    savedDirty,
    scopeMatches,
    verifiedWorldId,
    documentId,
    revision,
    scope: agent.scope ? {
      campaignId: agent.scope.campaignId,
      surfaceId: agent.scope.surfaceId ?? null,
      sessionNumber: agent.scope.sessionNumber,
      documentId: agent.scope.documentId ?? null,
    } : null,
    askVisible: Boolean(askSlot?.hostElement && agent.paneState.isOpen),
    mounted: false,
  });
  const lastPlanProposalThreadRef = useRef<AgentInteractionThread | null>(null);
  if (!isReadOnly && scopeMatches) lastPlanProposalThreadRef.current = activeThread?.worldPlanProposalHistory === WORLD_PLAN_LOCAL_PROPOSAL_HISTORY
    ? activeThread : null;
  const proposalThreadForDisplay = lastPlanProposalThreadRef.current;
  const proposalThreadId = proposalThreadForDisplay?.threadId;
  const legacySearchId = activeThread?.worldPlanProposalHistory === WORLD_PLAN_LOCAL_PROPOSAL_HISTORY
    ? activeThread.threadId : null;
  const { storedLegacyHistory, archivedProposalTurns, archivedProposalPositions } = useMemo(() => {
    const archivedProposalTurns: AgentInteractionTurn[] = [];
    const archivedProposalPositions: WorldPlanLocalProposalPosition[] = [];
    let storedLegacyHistory: typeof legacyHistoryRef.current = null;
    if (namespace && documentId) {
      for (const { threadId } of listAgentThreads(namespace, "plan", documentId)) {
        const archived = threadId !== proposalThreadId;
        const checkLegacy = legacySearchId && threadId !== legacySearchId && !storedLegacyHistory;
        if (!archived && !checkLegacy) continue;
        const snapshot = readAgentThreadSnapshot(namespace, threadId);
        if (archived) {
          try {
            const order = readLocalProposalOrder(localProposalOrderStorageKey(namespace, threadId));
            for (const position of order.positions) archivedProposalPositions.push(position);
          } catch {
            // A malformed index ID may fail URI encoding. Keep other archives readable.
          }
        }
        if (!snapshot || snapshot.thread.threadId !== threadId
          || !isScopedPlanThread(snapshot.thread, namespace, documentId)) continue;
        if (snapshot.thread.worldPlanProposalHistory === WORLD_PLAN_LOCAL_PROPOSAL_HISTORY) {
          if (archived) archivedProposalTurns.push(...snapshot.thread.turns.filter(turn => turn.planEdit));
        } else if (checkLegacy) {
          storedLegacyHistory = { scopeKey, ...snapshot };
        }
      }
    }
    return { storedLegacyHistory, archivedProposalTurns, archivedProposalPositions };
  }, [namespace, documentId, scopeKey, proposalThreadId, legacySearchId, proposalOrderRevision]);
  if (storedLegacyHistory
    && (!legacyHistoryRef.current || legacyHistoryRef.current.scopeKey !== scopeKey)) {
    legacyHistoryRef.current = storedLegacyHistory;
  }
  const preservedLegacyHistory = legacyHistoryRef.current?.scopeKey === scopeKey
    ? legacyHistoryRef.current
    : storedLegacyHistory;
  const legacyThreadForDisplay = activeThread?.worldPlanProposalHistory === WORLD_PLAN_LOCAL_PROPOSAL_HISTORY
    ? preservedLegacyHistory?.thread ?? null
    : activeThread;
  const proposalOrderKeyForDisplay = namespace && proposalThreadForDisplay
    ? localProposalOrderStorageKey(namespace, proposalThreadForDisplay.threadId)
    : null;
  const proposalOrderForDisplay = useMemo(
    () => proposalOrderKeyForDisplay ? readLocalProposalOrder(proposalOrderKeyForDisplay) : null,
    [proposalOrderKeyForDisplay, proposalOrderRevision],
  );
  const [playEditMode, setPlayEditMode] = useState(false);
  const playCompose = usePlaySceneEdits({ worldId, runId: playMode?.admittedRun?.runId ?? null,
    bridge: playMode?.sceneEditBridge ?? null });
  const buildCompose = useBuildCompose({ worldId, history,
    bridge: buildMode?.composeBridge ?? null, enabled: visible && isBuild, readHistory: visible && (!guestBuildActive() || import.meta.env.VITE_HOSTED_GUEST_BUILD_PROPOSALS === "1"),
    onReviewOnPage:()=>agent.setPaneOpen(false),
    onConstructionVisible:()=>{
      if(!(composerDraftsRef.current[composerDraftKey]??'').trim())agent.setPaneOpen(false);
    },
    pageDocumentId: buildMode?.savedSource?.documentId ?? null, sourceKey: JSON.stringify([buildMode?.savedSource?.worldId, buildMode?.savedSource?.documentId, buildMode?.savedSource?.revision, buildMode?.savedSource?.contentSha256]),
    onHistory: next => { historySnapshotRef.current = next; setHistory(next); } });

  const conversationDisplay = useMemo(
    () => buildWorldConversationDisplayEvents(
      displayHistory,
      proposalThreadForDisplay?.turns ?? [],
      proposalOrderForDisplay?.positions ?? [],
    ),
    [displayHistory, proposalOrderForDisplay, proposalThreadForDisplay?.turns],
  );
  const otherLocalProposals = [...new Map([...conversationDisplay.localActivity, ...archivedProposalTurns,
    ...(retiredProposalTurns?.scopeKey === scopeKey ? retiredProposalTurns.turns : [])]
    .map((turn) => [turn.turnId, turn])).values()];
  const latestAssistantReply = [...conversationDisplay.events].reverse().find(candidate =>
    candidate.kind === "world" && candidate.turn.lifecycle_status === "completed"
    && (Boolean(candidate.turn.assistant_text?.trim()) || hasObjectOnlyBuildReply(candidate.turn)));
  const latestBuildObject = buildCompose.items.at(-1);
  const latestAssistantReplyKey = latestBuildObject && (latestAssistantReply?.kind !== "world"
    || latestBuildObject.afterSequence >= latestAssistantReply.turn.sequence)
    ? `build:${latestBuildObject.key}`
    : latestAssistantReply?.kind === "world"
      ? `${latestAssistantReply.turn.turn_id}:${latestAssistantReply.turn.assistant_text}` : null;
  useLayoutEffect(() => {
    if ((!presentationHosts && !isReadOnly) || !agent.paneState.isOpen) return;
    const viewport = presentationHosts?.messages?.parentElement ?? playMessagesHostRef.current?.parentElement;
    if (!viewport) return;
    const nearBottom = () => viewport.scrollHeight - viewport.scrollTop - viewport.clientHeight <= 48;
    const updateFollowState = () => {
      followsLatestRef.current = nearBottom();
      const origin = replyFollowOrigin.current;
      if (origin?.viewport === viewport) {
        // A shorter retrieval step can clamp the viewport on any surface.
        const expected = Math.min(origin.scrollTop, Math.max(0, viewport.scrollHeight - viewport.clientHeight));
        if (Math.abs(expected - viewport.scrollTop) > 1) origin.moved = true;
        else origin.scrollTop = viewport.scrollTop;
      }
      const preview = previewSeenInViewport.current;
      if (preview?.viewport === viewport) {
        const scrollRange = Math.max(0, viewport.scrollHeight - viewport.clientHeight);
        const clamped = Math.min(preview.scrollTop, scrollRange);
        const moved = Math.abs(viewport.scrollTop - clamped) > 1;
        if (viewport.contains(preview.node) && preview.node.matches("[data-build-reply-preview], [data-plan-reply-preview], [data-play-reply-preview]")) {
          // Track intentional scrolling. A shrinking pending area can clamp scrollTop without reader input.
          if (moved || (scrollRange === preview.scrollRange && followsLatestRef.current)) {
            const bounds = viewport.getBoundingClientRect();
            const reply = preview.node.getBoundingClientRect();
            preview.following = followsLatestRef.current
              || (preview.following && reply.bottom > bounds.top && reply.top < bounds.bottom);
            preview.top = reply.top - bounds.top;
            preview.scrollTop = viewport.scrollTop;
            preview.scrollRange = scrollRange;
          }
        } else if (!preview.node.isConnected && viewport.scrollTop < clamped - 1) {
          preview.following = false;
        }
      }
      if (followsLatestRef.current) setNewReplyAvailable(false);
    };
    updateFollowState();
    viewport.addEventListener("scroll", updateFollowState, { passive: true });
    return () => viewport.removeEventListener("scroll", updateFollowState);
  }, [agent.paneState.isOpen, presentationHosts, portalHost, isReadOnly]);
  useLayoutEffect(() => {
    const anchor = olderPageScrollAnchorRef.current;
    if (!anchor) return;
    olderPageScrollAnchorRef.current = null;
    const addedHeight = Math.max(0, anchor.viewport.scrollHeight - anchor.scrollHeight);
    anchor.viewport.scrollTop = anchor.scrollTop + addedHeight;
  }, [history]);
  useLayoutEffect(() => {
    if (!isReadOnly || presentationHosts || !agent.paneState.isOpen) return;
    const viewport = playMessagesHostRef.current?.parentElement;
    if (viewport) viewport.scrollTop = viewport.scrollHeight;
  }, [isReadOnly, agent.paneState.isOpen]);
  useLayoutEffect(() => {
    if ((!presentationHosts && !isReadOnly) || !agent.paneState.isOpen || !history || historyLoading) return;
    const viewport = presentationHosts?.messages?.parentElement ?? playMessagesHostRef.current?.parentElement;
    if (!viewport) return;
    if (!hasObservedConversationHistoryRef.current || observedConversationIdRef.current !== history.conversation_id) {
      hasObservedConversationHistoryRef.current = true;
      observedConversationIdRef.current = history.conversation_id;
      observedAssistantReplyKeyRef.current = latestAssistantReplyKey;
      setNewReplyAvailable(false);
      positionLatestAssistantReply(viewport);
      return;
    }
    if (!latestAssistantReplyKey || latestAssistantReplyKey === observedAssistantReplyKeyRef.current) return;
    const conversationId = history.conversation_id;
    const replyKey = latestAssistantReplyKey;
    const preview = previewSeenInViewport.current;
    const savedPreviewTurn = preview && submittedMessage?.id === preview.turnId
      && latestAssistantReply?.kind === "world" && !replyKey.startsWith("build:")
      && (preview.node.closest("article")?.getAttribute("data-turn-id") === latestAssistantReply.turn.turn_id
        || replyTiming.current?.matchesSaved(latestAssistantReply.turn, conversationId))
      ? latestAssistantReply.turn : null;
    const scrollToLatest = () => {
      if (observedConversationIdRef.current !== conversationId || !agent.paneState.isOpen) return;
      observedAssistantReplyKeyRef.current = replyKey;
      const origin = replyFollowOrigin.current;
      const stayedBack = origin?.turnId === submittedMessage?.id && origin?.viewport === viewport
        && !origin.following && !origin.moved;
      if ((followsLatestRef.current && !stayedBack) || (savedPreviewTurn && preview?.following)) {
        if (!savedPreviewTurn) positionLatestAssistantReply(viewport);
        else if (preview && viewport === preview.viewport && savedPreviewTurn.provenance.surface_id === "build") {
          const saved = Array.from(viewport.querySelectorAll<HTMLElement>(".world-plan-agent-conversation__message--assistant"))
            .find(node => node.closest("article")?.getAttribute("data-turn-id") === savedPreviewTurn.turn_id);
          if (saved) {
            viewport.scrollTop += saved.getBoundingClientRect().top - viewport.getBoundingClientRect().top - preview.top;
          }
        }
        setNewReplyAvailable(false);
      } else {
        setNewReplyAvailable(true);
      }
    };
    if (savedPreviewTurn || typeof window.requestAnimationFrame !== "function") {
      scrollToLatest();
      return;
    }
    const frame = window.requestAnimationFrame(scrollToLatest);
    return () => window.cancelAnimationFrame(frame);
  }, [agent.paneState.isOpen, history, historyLoading, latestAssistantReplyKey, presentationHosts, portalHost, isReadOnly]);

  useLayoutEffect(() => {
    const origin = replyFollowOrigin.current;
    if (!origin || origin.revealed || origin.moved || origin.turnId !== submittedMessage?.id
      || submittedMessage.scopeKey !== scopeKey || !agent.paneState.isOpen
      || origin.viewport !== (presentationHosts?.messages?.parentElement ?? playMessagesHostRef.current?.parentElement)) return;
    origin.revealed = true;
    const viewport = origin.viewport;
    viewport.scrollTop = Math.max(0, viewport.scrollHeight - viewport.clientHeight);
    origin.scrollTop = viewport.scrollTop;
    followsLatestRef.current = true;
    setNewReplyAvailable(false);
  }, [submittedMessage, scopeKey, agent.paneState.isOpen, presentationHosts, portalHost, sending]);

  // The submitted row is already in view when discovery starts. Follow the
  // lazy trail as it grows, yielding to manual scroll and then to reply prose.
  const trailTurn = pendingRetrieval?.turnId;
  const followLiveTrail = useCallback((node: HTMLDivElement | null) => {
    const origin = replyFollowOrigin.current;
    if (!node || !origin || origin.turnId !== trailTurn || !origin.viewport.contains(node)) return;
    const viewport = origin.viewport;
    const reveal = () => {
      if (replyFollowOrigin.current !== origin || origin.moved || !origin.following
        || !viewport.contains(node)) return;
      const limit = Math.max(0, viewport.scrollHeight - viewport.clientHeight);
      if (Math.abs(viewport.scrollTop - Math.min(origin.scrollTop, limit)) > 1) return;
      origin.scrollTop = viewport.scrollTop;
      const bounds = viewport.getBoundingClientRect();
      const trail = node.getBoundingClientRect();
      const delta = Math.min(trail.bottom - bounds.bottom, trail.top - bounds.top);
      if (delta <= 1) return;
      viewport.scrollTop += delta;
      origin.scrollTop = viewport.scrollTop;
    };
    reveal();
    if (typeof ResizeObserver !== "function") return;
    const observer = new ResizeObserver(reveal);
    observer.observe(node);
    return () => observer.disconnect();
  }, [trailTurn]);

  function jumpToLatestReply() {
    const viewport = presentationHosts?.messages?.parentElement ?? playMessagesHostRef.current?.parentElement;
    if (!viewport) return;
    followsLatestRef.current = true;
    positionLatestAssistantReply(viewport);
    setNewReplyAvailable(false);
  }

  latestRef.current.buildSurface = isBuild;
  latestRef.current.fenceKey = requestFenceKey;
  latestRef.current.presentationFenceKey = askPresentationFenceKey;
  latestRef.current.playRunFence = currentPlayRunFence;
  latestRef.current.buildPlacementFenceKey = buildPlacementFenceKey;
  latestRef.current.buildPlacementEpoch = buildPlacementEpoch;
  latestRef.current.buildPlacementBridge = buildMode?.composeBridge;
  latestRef.current.proposalFenceKey = proposalFenceKey;
  latestRef.current.threadId = activeThread?.threadId ?? null;
  latestRef.current.providerThreadId = agent.activeThread?.threadId ?? null;
  latestRef.current.savePlanEnabled = savePlanEnabled;
  latestRef.current.saveInFlight = saveInFlight;
  latestRef.current.savedDirty = savedDirty;
  latestRef.current.scopeMatches = scopeMatches;
  latestRef.current.verifiedWorldId = verifiedWorldId;
  latestRef.current.documentId = documentId;
  latestRef.current.buildDocumentId = buildMode?.savedSource?.documentId;
  latestRef.current.revision = revision;
  latestRef.current.scope = agent.scope ? {
    campaignId: agent.scope.campaignId,
    surfaceId: agent.scope.surfaceId ?? null,
    sessionNumber: agent.scope.sessionNumber,
    documentId: agent.scope.documentId ?? null,
  } : null;
  latestRef.current.askVisible = Boolean(askSlot?.hostElement && agent.paneState.isOpen);

  useLayoutEffect(() => {
    latestRef.current.mounted = true;
    return () => {
      latestRef.current.mounted = false;
      requestOwner.abandon(requestOwnerId.current);
      newConversationRef.current = null;
      commandStatusRef.current = null;
      historyGenerationRef.current += 1;
      sourceReadEpochRef.current += 1;
      proposalRequestRef.current = null;
      editReviewRef.current = null;
      sectionScanRef.current = null;
      sectionOperationRef.current = null;
    };
  }, []);

  useLayoutEffect(() => {
    sectionScanRef.current = null;
    sectionOperationRef.current = null;
    setSectionTargets(previous => previous.length ? [] : previous);
    setSelectedSectionTargetId("");
    setSectionTargetStatus(null);
  }, [worldId, documentId, surfaceInstanceId, revision, draftGeneration, sectionScopeKey]);

  useEffect(() => {
    let active = true;
    setActionHistory([]);
    setActionHistoryError(null);
    // The legacy action projections are only available in local operator mode.
    if (!localOperator || !scopeMatches || !verifiedWorldId || !documentId) return () => { active = false; };
    void getWorldPlanDocumentEditActions(verifiedWorldId, documentId)
      .then((page) => {
        if (active && page.schema_version === "dmb_world_plan_action_projection_v1"
          && page.basis.world_id === verifiedWorldId && page.basis.document_id === documentId
          && page.basis.object_revision === revision) {
          setActionHistory(page.actions);
        }
      })
      .catch((reason: unknown) => {
        if (active) setActionHistoryError(reason instanceof Error ? reason.message : "Could not load Plan edit action status.");
      });
    return () => { active = false; };
  }, [localOperator, scopeMatches, verifiedWorldId, documentId, revision]);

  useEffect(() => {
    let active = true;
    setConversationActions([]);
    setConversationActionsError(null);
    const viewedId = history?.conversation_id;
    if (!localOperator || isReadOnly || !scopeMatches || !verifiedWorldId || !viewedId) return () => { active = false; };
    void getWorldPlanConversationActions(verifiedWorldId, viewedId)
      .then((page) => {
        if (active && page.schema_version === "dmb_world_plan_action_conversation_projection_v1"
          && page.world_id === verifiedWorldId && page.conversation_id === viewedId) {
          setConversationActions(page.actions);
        }
      })
      .catch((reason: unknown) => {
        if (active) setConversationActionsError(reason instanceof Error ? reason.message : "Could not load World edit dialogue.");
      });
    return () => { active = false; };
  }, [localOperator, isReadOnly, scopeMatches, verifiedWorldId, history?.conversation_id, history?.pointer_revision]);

  useLayoutEffect(() => {
    proposalRequestRef.current = null;
    if (applyingReviewRef.current?.fenceKey !== proposalFenceKey) {
      applyingReviewRef.current = null;
      setApplyingTurnId(null);
    }
    editReviewRef.current = null;
    setComposing(false);
    setEditReview(null);
    setEditError(null);
  }, [proposalFenceKey]);

  useEffect(() => {
    if (!scopeMatches || !verifiedWorldId || !documentId) {
      setPendingAsks([]);
      setPendingAskLoadError(null);
      return;
    }
    try {
      const pendingReadStartedAt = performance.now();
      const pending = readPendingAsks(verifiedWorldId, documentId);
      resumeReplyTiming("plan", verifiedWorldId, pending.flatMap(item => {
        const envelope = item.envelope;
        return envelope?.replySend && !isPendingAskFailureConfirmed(item)
          ? [{turnId: envelope.request.turn_id, checkpoint: envelope.replySend, conversationId: envelope.origin.conversationId}]
          : [];
      }), pendingReadStartedAt);
      setPendingAsks(pending);
      setPendingAskLoadError(null);
    } catch (reason) {
      setPendingAskLoadError(reason instanceof Error
        ? reason.message
        : "Browser storage is unavailable for pending Ask recovery.");
    }
  }, [scopeKey, scopeMatches, verifiedWorldId, documentId]);

  useEffect(() => {
    if (!verifiedWorldId) {
      setPendingCommands([]);
      setPendingCommandLoadError(null);
      return;
    }
    let active=true;
    void (async()=>{
    let retainedRead=false;
    let keys: string[] | undefined;
    try {
      const pendingReadStartedAt = performance.now();
      // Only share key names during synchronous recovery. Always read the actual bytes.
      try {
        keys = Array.from(storageKeys(localStorage));
      } finally {
        // If enumeration failed, let command recovery report its own storage result.
        refreshPendingCommandList(keys);
      }
      let stored = readPendingPlayTurn(verifiedWorldId, keys);
      setPendingPlayTurn(stored);
      if(stored&&stored.request.surface.surface_id==='build'){
        // Exact request recovery never depends on listing unrelated local receipts.
        const key=rejectedReferenceKey(stored.request as WorldBuildAgentTurnRequestV1),bytes=localStorage.getItem(key);
        if(bytes!==null){
          const own=checkedRejectedReference(verifiedWorldId,key,bytes);
          if(own.stored.serialized!==stored.serialized)throw new Error('The retained rejection differs from the pending request. Both copies were preserved.');
          keys = undefined; // Lock acquisition can yield to another tab.
          if(!await clearSavedPlayTurn(stored))throw new Error('The rejected request is retained. Check its pending-copy cleanup before sending.');
          if(!active)return;
          stored=readPendingPlayTurn(verifiedWorldId);
        }
      }
      setPendingPlayTurn(stored);
      setPendingPlayLoadError(null);
      setPendingPlayLoadedWorldId(verifiedWorldId);
      if (stored?.replySend) resumeReplyTiming(stored.request.surface.surface_id, verifiedWorldId, [{
        turnId: stored.request.turn_id, checkpoint: stored.replySend,
        conversationId: stored.originConversationId ?? ("build_draft_context" in stored.request
          ? stored.request.build_draft_context?.conversation_id ?? null : null),
      }], pendingReadStartedAt);
      const retained = refreshKeptTurns(verifiedWorldId, true, keys);
      retainedRead = true;
      if (!retained) return;
      const recoveries = [stored, ...retained].flatMap(item =>
        item?.originConversationId && !observedTurnSettled(item) ? [{stored: item, conversationId: item.originConversationId}] : []);
      if (recoveries.length) {
        setObservedReadOnlyRecoveries(current => {
          const byTurn = new Map(current.map(item => [item.stored.request.turn_id, item]));
          for (const recovery of recoveries) {
            const id = recovery.stored.request.turn_id;
            if (!byTurn.has(id)) byTurn.set(id, recovery);
          }
          return [...byTurn.values()];
        });
      }
      if (stored) sharedConversation?.setPendingTurn((current) => current ?? { surface: stored.request.surface.surface_id, turnId: stored.request.turn_id });
    } catch (reason) {
      if(active){
        setPendingPlayLoadError(reason instanceof Error ? reason.message : "Saved Play request recovery is unavailable.");
        setPendingPlayLoadedWorldId(verifiedWorldId);
      }
    } finally {
      if (active && !retainedRead) refreshKeptTurns(verifiedWorldId, true, keys);
    }
    })();
    return ()=>{active=false;};
  }, [verifiedWorldId, sharedConversation?.setPendingTurn]);

  const [stoppedAsk, setStoppedAsk] = useState<string | null>(null);
  const unresolvedPlanAskKey = pendingAsks.filter((item) => item.envelope
    && item.envelope.request.turn_id !== stoppedAsk
    && !isPendingAskFailureConfirmed(item)).map(item => item.envelope!.request.turn_id).join("\u001f");
  const historyRequested = Boolean(isBuild && buildMode?.savedSource) || agent.paneState.isOpen || sending || newConversationSending
    || Boolean(sharedConversation?.pendingTurn) || Boolean(pendingPlayTurn)
    || pendingAsks.some(item => item.envelope && !isPendingAskFailureConfirmed(item))
    || pendingCommands.some(item => item.envelope) || Boolean(confirmedAskNoticeRef.current);

  useEffect(() => {
    let active = true;
    const generation = ++historyGenerationRef.current;
    const confirmedAskNotice = confirmedAskNoticeRef.current;
    const settleRefreshFailure = () => {
      if (!active || generation !== historyGenerationRef.current || !confirmedAskNotice
        || confirmedAskNoticeRef.current !== confirmedAskNotice) return;
      const notice = confirmedAskNotice.notice.replace(/Refreshing World history[^.]*\.|refreshing World history\./,
        "World history refresh failed. Refresh history to check this confirmed Ask.");
      confirmedAskNoticeRef.current = { ...confirmedAskNotice, notice };
      setConversationNotice((current) => current === confirmedAskNotice.notice ? notice : current);
    };
    const sameHistoryScope = historyReadScopeRef.current === scopeKey;
    historyReadScopeRef.current = scopeKey;
    if (!sameHistoryScope) {
      historySnapshotRef.current = null;
      setHistory(null);
      publishMessages(null);
      setHistoryError(null);
    }
    setOlderLoading(false);
    const reconcilingPendingPlay = sharedConversation?.pendingTurn?.surface === "play" || sharedConversation?.pendingTurn?.surface === "build";
    if (((!worldOnly && !isReadOnly && (!scopeMatches || !documentId)) && !reconcilingPendingPlay)
      || verifiedWorldId !== worldId || (!visible && !reconcilingPendingPlay) || !historyRequested) {
      setHistoryLoading(false);
      return () => { active = false; };
    }

    const controller = new AbortController();
    const observedTiming = replyTiming.current?.scopeKey === scopeKey ? replyTiming.current : null;
    const observedRefresh = observedTiming?.startHistoryRefresh();
    // Only reuse successful correlations within this verified World and refresh.
    const correlations = new Map<string, string>();
    const pendingKey = async (clientTurnId: string) => {
      const existing = correlations.get(clientTurnId);
      if (existing) return existing;
      const key = await (observedTiming?.recovered && observedTiming.turnId === clientTurnId
        && observedTiming.correlation ? observedTiming.correlation : worldTurnIdempotencyKey(verifiedWorldId, clientTurnId));
      if (key) correlations.set(clientTurnId, key);
      return key;
    };
    const observe = observedRefresh?.start;
    let refreshFailed = false;
    function observePublication(snapshot: object, source: HistoryPublicationTiming["source"]) {
      if (observedRefresh) (historyPublications.current ??= new WeakMap()).set(snapshot, observedRefresh.publication(source));
    }
    let pendingAtRead: StoredPendingAsk[] = [];
    const cachedPointer = historySnapshotRef.current;
    let backgroundRecovery = sameHistoryScope && cachedPointer?.world_id === verifiedWorldId
      && !pendingPlayTurn && !sharedConversation?.pendingTurn
      && (worldReadOnlyRecoveries.some(item => item.conversationId === cachedPointer.conversation_id)
        || messagesRef.current?.history.turns.some(row => ["checking", "accepted", "running"].includes(row.lifecycle_status)) === true);
    setHistoryLoading(!backgroundRecovery);
    historyReadBusy.current = generation;
    void readActiveConversationMessages(verifiedWorldId, undefined, controller.signal, observe)
      .then(async light => {
        const finishProjection = observe?.("message-projection");
        let metadata: WorldAgentConversationHistoryResponseV3;
        try {
          metadata = messagePresentation(light);
          if (!isWorldConversationHistory(metadata) || metadata.world_id !== verifiedWorldId) throw new Error('The World conversation response did not match the selected World or contained invalid saved-message metadata.');
        } finally { finishProjection?.(); }
        if (!active || generation !== historyGenerationRef.current) return null;
        if (backgroundRecovery && cachedPointer && !sameHistoryPointer(cachedPointer, metadata)) {
          backgroundRecovery = false;
          setHistoryLoading(true);
        }
        const reset = confirmedResetRef.current;
        if (reset?.worldId === verifiedWorldId && (metadata.pointer_revision < reset.pointerRevision
          || metadata.pointer_revision === reset.pointerRevision && metadata.conversation_id !== reset.conversationId)) throw new Error('The refreshed transcript has not reached the confirmed new conversation. Refresh history again.');
        const current = historySnapshotRef.current;
        const previous = messagesRef.current;
        const retained: WorldAgentConversationHistoryTurn[] = [];
        // Only index messages when a verified turn could survive the refresh.
        // Preserve full-turn order even if the message page is reversed.
        if (current?.turns.length && previous && sameHistoryPointer(current, metadata)
          && sameHistoryPointer(previous.history, metadata)) {
          const revisions = new Map(previous.source.messages.map(row => [row.turn_id, row.revision]));
          const positions = new Map(light.messages.map((row, index) => [row.turn_id, index]));
          for (const turn of current.turns) {
            const index = positions.get(turn.turn_id);
            if (index !== undefined && revisions.get(turn.turn_id) === light.messages[index]!.revision
              && sameSavedMessage(turn, metadata.turns[index]!)) retained.push(turn);
          }
        }
        observePublication(light, "active-messages");
        publishMessages({ source: light, history: metadata });
        let page: WorldAgentConversationHistoryResponseV4 = {
          ...metadata,
          schema: 'dmb_agent_conversation_history_v4',
          turns: retained,
        };
        historySnapshotRef.current = page; setHistory(page);
        pendingAtRead = documentId && !isReadOnly ? readPendingAsks(verifiedWorldId, documentId) : [];
        const keys = new Set<string>();
        const finishCorrelation = observe?.("pending-correlation");
        if (pendingPlayTurn) { const key = await pendingKey(pendingPlayTurn.request.turn_id); if (key) keys.add(key); }
        for (const {stored} of worldReadOnlyRecoveries) {
          const key = await pendingKey(stored.request.turn_id);
          if (key) keys.add(key);
        }
        if (sharedConversation?.pendingTurn) { const key = await pendingKey(sharedConversation.pendingTurn.turnId); if (key) keys.add(key); }
        if (submittedMessage?.scopeKey === scopeKey) { const key = submittedMessage.idempotencyKey ?? await pendingKey(submittedMessage.id); if (key) keys.add(key); }
        if (documentId && !isReadOnly) for (const stored of pendingAtRead) {
          if (stored.envelope) { const key = await pendingKey(stored.envelope.request.turn_id); if (key) keys.add(key); }
        }
        finishCorrelation?.();
        for (const row of metadata.turns) {
          // The light row owns live activity. Only terminal receipts can settle recovery.
          if (!["completed", "failed", "interrupted"].includes(row.lifecycle_status)) continue;
          const exactPendingTurn = row.turn_id === pendingPlayTurn?.request.turn_id
            || worldReadOnlyRecoveries.some(item => row.turn_id === item.stored.request.turn_id);
          if ((!exactPendingTurn && !keys.has(row.idempotency_key))
            || page.turns.some(turn => sameSavedMessage(turn, row))) continue;
          const full = await readExactMessageTurn(metadata, row, controller.signal, observe);
          if (!active || generation !== historyGenerationRef.current) return null;
          page = { ...page, turns: mergeHistoryTurns(page.turns, [full]) };
        }
        return page;
      })
      .then(async (page) => {
        if (!page || !active || generation !== historyGenerationRef.current) return;
        const finishVerification = observe?.("history-verification");
        const validState = isWorldConversationHistory(page)
          && page.world_id === verifiedWorldId
          && await areHistoryReceiptDigestsBound(page);
        finishVerification?.();
        if (!validState) {
          refreshFailed = true;
          setHistoryError("The World conversation response did not match the selected World or contained an invalid Graph-context receipt. Refresh history before continuing.");
          settleRefreshFailure();
          return;
        }
        if (!active || generation !== historyGenerationRef.current) return;
        sharedConversation?.setPendingTurn((current) => current && current.surface !== "plan"
          && current.turnId !== pendingPlayTurn?.request.turn_id && page.turns.some((turn) =>
          turn.turn_id === current.turnId && ["completed", "failed", "interrupted"].includes(turn.lifecycle_status)) ? null : current);
        setHistoryError(null);
        const finishReconciliation = observe?.("history-reconciliation");
        const readOnlyConfirmed = pendingPlayTurn && await confirmedReadOnlyTurn(page, pendingPlayTurn, correlations);
        if (!active || generation !== historyGenerationRef.current) return;
        if (pendingPlayTurn && readOnlyConfirmed) {
          const clarifyQuery = needsContextualQueryClarification(readOnlyConfirmed);
          const cleared = await clearSavedPlayTurn(pendingPlayTurn, true,
            readOnlyConfirmed.lifecycle_status !== 'completed' && !clarifyQuery, clarifyQuery);
          if(!active||generation!==historyGenerationRef.current||latestRef.current.verifiedWorldId!==verifiedWorldId)return;
          if(cleared){
            if (buildReplyAwaitingHistory.current === pendingPlayTurn.request.turn_id) buildReplyAwaitingHistory.current = null;
            sharedConversation?.setPendingTurn(current => current?.turnId === pendingPlayTurn.request.turn_id ? null : current);
            if (pendingPlayTurn.request.primary_work.kind === "build") buildCompose.refresh();
          }

        }
        const settled = new Set<(typeof worldReadOnlyRecoveries)[number]>();
        const retainedFailures: StoredPendingPlayTurn[] = [];
        for (const item of worldReadOnlyRecoveries) {
          const terminal = await confirmedReadOnlyTurn(page, item.stored, correlations);
          if (!active || generation !== historyGenerationRef.current) return;
          if (!terminal) continue;
          if (terminal.lifecycle_status === "completed" || needsContextualQueryClarification(terminal)) {
            // A parked copy is independent of the current pending slot.
            // A peer replacement cannot block the composer or inherit settlement.
            const key = keptTurnKey(item.stored);
            let retired = false;
            try {
              retired = await withPendingTurnSlot(verifiedWorldId, () => active && generation === historyGenerationRef.current
                && (localStorage.getItem(key) === null || removeConversationRequest(localStorage,key,item.stored.serialized)));
            } catch { /* The verified reply remains readable even if local cleanup must wait. */ }
            if (!active || generation !== historyGenerationRef.current) return;
            refreshKeptTurns(verifiedWorldId);
            if (retired && item.stored.request.primary_work.kind === "build" && !readOnlyConfirmed) buildCompose.refresh();
          } else retainedFailures.push(item.stored);
          // Receipt verification settles observation independently of local cleanup.
          settled.add(item);
        }
        if (!active || generation !== historyGenerationRef.current) return;
        if (settled.size) {
          for (const stored of retainedFailures) {
            try { if (localStorage.getItem(keptTurnKey(stored)) === stored.serialized)
              sessionStorage.setItem(observedTurnSettlementKey(stored), "1"); }
            catch { /* A missing browser checkpoint cannot undo saved history. */ }
          }
          setObservedReadOnlyRecoveries(current => current.filter(item => !settled.has(item)));
        }
        const uncertainNotice = uncertainPlayNoticeRef.current;
        if (uncertainNotice && readOnlyConfirmed && pendingPlayTurn?.request.turn_id === uncertainNotice.turnId) {
          uncertainPlayNoticeRef.current = null;
          setError((current) => current === uncertainNotice.message ? null : current);
        }
        try {
          if (isReadOnly || !documentId || !scopeMatches) {
            finishReconciliation?.();
            observePublication(page, "verified-history");
            historySnapshotRef.current = page;
            setHistory(page);
            setHistoryLoading(false);
            return;
          }
          const reconciliation = await reconcileCompletedPendingAsks(
            page,
            verifiedWorldId,
            documentId,
            () => active && generation === historyGenerationRef.current,
            pendingAtRead,
          );
          if (!active || generation !== historyGenerationRef.current) return;
          if (reconciliation.refreshPendingList) refreshPendingAskList();
          if (reconciliation.storageError) setPendingAskLoadError(reconciliation.storageError);
          const terminalFailures = await classifyTerminalFailedPendingAsks(
            page,
            verifiedWorldId,
            documentId,
            () => active && generation === historyGenerationRef.current,
          );
          if (!active || generation !== historyGenerationRef.current) return;
          setConfirmedTerminalFailureAsks(terminalFailures);
          // Durable turn IDs differ from client request IDs. Only the exact
          // bound terminal envelope may release its client-side pending lock.
          const settledClientIds = new Set([
            ...reconciliation.confirmedTurnIds,
            ...terminalFailures.filter((failure) =>
              window.localStorage.getItem(failure.storageKey) === failure.serialized)
              .map((failure) => failure.clientTurnId),
          ]);
          sharedConversation?.setPendingTurn((current) => current?.surface === "plan"
            && settledClientIds.has(current.turnId) ? null : current);
          const uncertain = uncertainPlanNoticeRef.current;
          if (uncertain) {
            const failureConfirmed = readPendingAsks(verifiedWorldId, documentId).some((item) =>
              item.envelope?.request.turn_id === uncertain.turnId
              && terminalFailures.some((failure) => failure.storageKey === item.storageKey
                && failure.serialized === item.serialized));
            if (failureConfirmed || reconciliation.confirmedTurnIds.includes(uncertain.turnId)) {
              uncertainPlanNoticeRef.current = null;
              setSubmittedMessage((current) => current?.id === uncertain.turnId
                && current.id !== streamedPlanTurn.current ? null : current);
              setError((current) => current === uncertain.message ? null : current);
            }
          }
        } catch (reason) {
          refreshFailed = true;
          setPendingAskLoadError(reason instanceof Error
            ? reason.message
            : "Browser storage is unavailable for pending Ask recovery.");
        }
        finishReconciliation?.();
        const matchingNotice = confirmedAskNotice && confirmedAskNoticeRef.current === confirmedAskNotice
          && await confirmedAskHistoryMatches(page, confirmedAskNotice.stored,
            confirmedAskNotice.conversationId, confirmedAskNotice.answer);
        if (!active || generation !== historyGenerationRef.current) return;
        const reset = confirmedResetRef.current;
        if (reset?.worldId === verifiedWorldId && (page.pointer_revision < reset.pointerRevision
          || (page.pointer_revision === reset.pointerRevision && page.conversation_id !== reset.conversationId))) {
          refreshFailed = true;
          setHistoryError("The refreshed transcript has not reached the confirmed new conversation. Refresh history again.");
          return;
        }
        const inspected = historySnapshotRef.current;
        const settledPage = inspected && sameHistoryPointer(inspected, page)
          ? { ...page, turns: mergeHistoryTurns(inspected.turns, page.turns) }
          : page;
        observePublication(settledPage, "verified-history");
        historySnapshotRef.current = settledPage;
        setHistory(settledPage);
        if (matchingNotice && confirmedAskNotice
          && confirmedAskNoticeRef.current === confirmedAskNotice) {
          const settledNotice = confirmedAskNotice.notice.replace(/Refreshing World history[^.]*\.|refreshing World history\.|World history refresh failed\. Refresh history to check this confirmed Ask\./,
            "World history refreshed.");
          confirmedAskNoticeRef.current = null;
          setSubmittedMessage((current) => current?.kind === "discuss"
            && current.id === confirmedAskNotice.stored.envelope?.request.turn_id
            && current.id !== streamedPlanTurn.current ? null : current);
          setConversationNotice((current) => current === confirmedAskNotice.notice ? settledNotice : current);
        }
      })
      .catch((reason: unknown) => {
        refreshFailed = true;
        if (active && generation === historyGenerationRef.current) {
          const transient = reason instanceof TypeError || (reason instanceof LiveApiError && reason.status >= 500);
          if (!backgroundRecovery || !transient) {
            setHistoryError(localOperatorCredentialFailure(reason, "refresh World history")
              ?? (reason instanceof Error ? reason.message : "Could not load the World conversation."));
          }
          settleRefreshFailure();
        }
      })
      .finally(() => {
        observedRefresh?.finish(controller.signal.aborted ? "aborted" : refreshFailed ? "failed" : "completed");
        if (historyReadBusy.current === generation) historyReadBusy.current = null;
        if (active && generation === historyGenerationRef.current) setHistoryLoading(false);
      });
    return () => { if (historyReadBusy.current === generation) historyReadBusy.current = null; active = false;
      observedRefresh?.finish("aborted"); controller.abort(); olderHistoryReadRef.current?.abort(); };
  }, [historyRequested, worldOnly, scopeKey, scopeMatches, verifiedWorldId, documentId, historyRefreshNonce, sharedConversation?.historyRefreshNonce,
    sharedConversation?.pendingTurn?.surface, pendingPlayTurn?.serialized, isReadOnly, visible, worldReadOnlyRecoveries]);

  const checkingHistory = messagePage?.world_id === verifiedWorldId
    && messagePage?.messages.find(row => ["checking", "accepted", "running"].includes(row.status));
  const savedTurnId = sharedConversation?.pendingTurn?.turnId;
  const pendingAsk = scopeMatches && documentId ? unresolvedPlanAskKey : null;
  const historyObservation = visible && verifiedWorldId && verifiedWorldId === worldId && !sending
    && (checkingHistory || savedTurnId || readOnlyCheckKey || pendingAsk)
    ? JSON.stringify([verifiedWorldId, checkingHistory && checkingHistory.turn_id, checkingHistory && checkingHistory.revision,
        savedTurnId, readOnlyCheckKey, pendingAsk]) : null;
  const savedRequests = useMemo(() => {
    const copies = keptTurns?.world === verifiedWorldId ? keptTurns.items : [];
    return [
      ...copies.map(item => ({...item, storageKey:keptTurnKey(item), conversationId:item.originConversationId})),
      ...(pendingPlayTurn ? [{...pendingPlayTurn, conversationId:pendingPlayTurn.originConversationId}] : []),
      ...pendingAsks.flatMap(item => item.envelope ? [{storageKey:item.storageKey, serialized:item.serialized,
        request:item.envelope.request, conversationId:item.envelope.origin.conversationId}] : []),
    ];
  }, [keptTurns, verifiedWorldId, pendingPlayTurn, pendingAsks]);
  const recovery = useConversationRecovery(account, authoringWorkspace ? verifiedWorldId : null,
    refreshWorldHistory, messagePage, worldTurnIdempotencyKey, questionScope,
    {key: historyObservation, busy: historyReadBusy,
      world:visible && !sending && !conversationSwitching && !newConversationSending ? verifiedWorldId : null,
      requests:savedRequests, savedWork: !!(readOnlyCheckKey || pendingAsk || savedTurnId)});
  useEffect(() => {
    const stopped = recovery.unconfirmed;
    if (!stopped || stopped.world !== verifiedWorldId) return;
    setObservedReadOnlyRecoveries(current => current.filter(item =>
      item.stored.request.turn_id !== stopped.id || item.stored.request.owner_scope.world_id !== stopped.world));
    setStoppedAsk(stopped.id);
    sharedConversation?.setPendingTurn(current => current?.turnId === stopped.id ? null : current);
    setSubmittedMessage(current => current?.id === stopped.id ? null : current);
    const notice = uncertainPlanNoticeRef.current;
    if (notice?.turnId === stopped.id) {
      uncertainPlanNoticeRef.current = null;
      setError(current => current === notice.message ? null : current);
    }
  }, [recovery.unconfirmed, verifiedWorldId, sharedConversation?.setPendingTurn]);
  const interruptedQuestion = typeof recovery.pending === "object" && recovery.pending?.status === "failed"
    ? recovery.pending.request : null;
  useEffect(() => {
    if (!interruptedQuestion || !visible || interruptedQuestion.owner_scope.world_id !== verifiedWorldId
        || !questionScope || composerEditGenerationRef.current !== 0) return;
    const original = interruptedQuestion.conversation_baseline;
    if (original.expected_active_conversation_id ? original.expected_active_conversation_id !== questionScope.conversation
        : questionScope.conversation ? !questionScope.hasInstance(interruptedQuestion.turn_id)
        : original.expected_pointer_revision !== questionScope.revision) return;
    restoreSubmittedDraft(interruptedQuestion.message,0);
  }, [interruptedQuestion]);

  useLayoutEffect(() => {
    const pending = proposalRequestRef.current;
    if (!isReadOnly && scopeMatches && pending && latestRef.current.providerThreadId !== pending.providerThreadId) {
      proposalRequestRef.current = null;
      setComposing(false);
    }
    const review = editReviewRef.current;
    if (!isReadOnly && scopeMatches && review && activeThread && activeThread.threadId !== review.threadId) {
      editReviewRef.current = null;
      setEditReview(null);
    }
  }, [activeThread?.threadId, agent.activeThread?.threadId, isReadOnly, scopeMatches]);

  useLayoutEffect(() => {
    requestOwner.abandon(requestOwnerId.current);
    newConversationRef.current = null;
    commandStatusRef.current = null;
    setCommandStatusChecking(false);
    setBlockedResolution(null);
    setConfirmedTerminalFailureAsks([]);
    uncertainPlanNoticeRef.current = null;
    resolutionGenerationRef.current += 1;
    historyGenerationRef.current += 1;
    historySnapshotRef.current = null;
    setOlderLoading(false);
    if (legacyHistoryRef.current?.scopeKey !== scopeKey) legacyHistoryRef.current = null;
    setNewConversationSending(false);
    setTraceVisible(false);
    if (!sharedConversation) setComposerMessage("");
    setComposerIntent("discuss");
    setError(null);
    setConversationNotice(null);
    confirmedAskNoticeRef.current = null;
  }, [sharedConversation?.worldId ?? scopeKey]);

  function refreshPendingAskList() {
    if (!verifiedWorldId || !documentId) return;
    try {
      setPendingAsks(readPendingAsks(verifiedWorldId, documentId));
      setPendingAskLoadError(null);
    } catch (reason) {
      setPendingAskLoadError(reason instanceof Error
        ? reason.message
        : "Browser storage is unavailable for pending Ask recovery.");
    }
  }

  useLayoutEffect(() => {
    if (!scopeMatches || !verifiedWorldId || !documentId) return;
    const onPendingAskSettled = (event: Event) => {
      const detail = (event as CustomEvent<unknown>).detail;
      if (!isPendingAskClearedEventDetail(detail)
        || detail.origin.worldId !== verifiedWorldId
        || detail.origin.documentId !== documentId
        || !detail.key.startsWith(pendingAskPrefix(verifiedWorldId, documentId))) {
        return;
      }
      refreshPendingAskList();
      setHistoryRefreshNonce((current) => current + 1);
    };
    window.addEventListener(PENDING_ASK_CLEARED_EVENT, onPendingAskSettled);
    window.addEventListener(PENDING_ASK_ACCEPTED_EVENT, onPendingAskSettled);
    return () => {
      window.removeEventListener(PENDING_ASK_CLEARED_EVENT, onPendingAskSettled);
      window.removeEventListener(PENDING_ASK_ACCEPTED_EVENT, onPendingAskSettled);
    };
  }, [scopeMatches, verifiedWorldId, documentId]);

  function refreshPendingCommandList(keys?: readonly string[]) {
    if (!verifiedWorldId) return;
    try {
      setPendingCommands(readPendingNewConversations(verifiedWorldId, keys));
      setPendingCommandLoadError(null);
    } catch (reason) {
      setPendingCommandLoadError(reason instanceof Error
        ? reason.message
        : "Browser storage is unavailable for New Conversation recovery.");
    }
  }

  async function checkNewConversationCommand(stored: StoredPendingNewConversation) {
    const envelope = stored.envelope;
    if (!envelope || verifiedWorldId !== envelope.worldId
      || commandStatusRef.current !== null || newConversationRef.current !== null) return;
    const token = Symbol("command-status");
    commandStatusRef.current = token;
    setCommandStatusChecking(true);
    const stillCurrent = () => latestRef.current.mounted
      && latestRef.current.verifiedWorldId === envelope.worldId
      && commandStatusRef.current === token;
    try {
      const raw = window.localStorage.getItem(stored.storageKey);
      if (raw === null || JSON.stringify(parsePendingNewConversation(stored.storageKey, raw, envelope.worldId).envelope) !== JSON.stringify(envelope)) {
        throw new Error("The saved command changed. Its recovery record was retained.");
      }
      if (window.localStorage.getItem(commandResolutionKey(envelope)) !== null) {
        setNewConversationError("A resolution identity is already saved. Check its original resolution record; no request was resent.");
        return;
      }
      const response = await getWorldAgentNewConversationStatus(envelope.worldId, envelope.request);
      const confirmed = await confirmedNewConversationStatus(response, envelope.worldId, envelope.request);
      if (!stillCurrent()) return;
      if (!confirmed) {
        setNewConversationError("This exact command has no verified confirmation. Its recovery record remains saved; no command was resent.");
        return;
      }
      if (window.localStorage.getItem(stored.storageKey) !== raw) {
        setNewConversationError("The saved command changed while status was checked. Its recovery record was retained.");
        refreshPendingCommandList();
        return;
      }
      window.localStorage.removeItem(stored.storageKey);
      refreshPendingCommandList();
      setNewConversationError(null);
      setConversationNotice("The original New Conversation command is confirmed. Refreshing server history.");
      setHistoryRefreshNonce((current) => current + 1);
    } catch (reason) {
      if (stillCurrent()) setNewConversationError(reason instanceof Error ? reason.message : "Status is unavailable; the saved command was retained.");
    } finally {
      if (commandStatusRef.current === token) {
        commandStatusRef.current = null;
        setCommandStatusChecking(false);
      }
    }
  }

  function settleCommandResolution(value: NonNullable<typeof blockedResolution>) {
    if (!latestRef.current.mounted || resolutionGenerationRef.current !== value.generation
      || latestRef.current.verifiedWorldId !== value.envelope.worldId) return;
    try {
      if (window.localStorage.getItem(value.originalKey) !== value.originalBytes
        || window.localStorage.getItem(value.resolutionKey) !== value.resolutionBytes) {
        throw new Error("Recovery bytes changed. Both records were retained.");
      }
      // Clear one captured envelope atomically; retain the operation identity for exact readback.
      // Two independent localStorage removals cannot provide atomic recovery on quota/access failure.
      window.localStorage.removeItem(value.originalKey);
      refreshPendingCommandList();
      setBlockedResolution(null);
      setNewConversationError(null);
      setConversationNotice(value.record.outcome === "submitted_binding_blocked"
        ? "The submitted request was blocked by an occupied command ID. Its successful occupant and all history remain intact."
        : "The saved request is resolved. Refreshing history; starting a new conversation remains a separate action.");
      setHistoryRefreshNonce((current) => current + 1);
    } catch (reason) {
      setNewConversationError(reason instanceof Error ? reason.message : "Storage settlement failed; recovery records remain saved.");
      refreshPendingCommandList();
    }
  }

  async function resolveSavedCommand(stored: StoredPendingNewConversation, mode: "resolve" | "lookup") {
    const envelope = stored.envelope;
    if (!envelope || verifiedWorldId !== envelope.worldId
      || commandStatusRef.current !== null || newConversationRef.current !== null) return;
    const token = Symbol("command-resolution");
    const generation = ++resolutionGenerationRef.current;
    setBlockedResolution(null);
    commandStatusRef.current = token;
    setCommandStatusChecking(true);
    const current = () => latestRef.current.mounted && commandStatusRef.current === token
      && latestRef.current.verifiedWorldId === envelope.worldId;
    try {
      const originalBytes = window.localStorage.getItem(stored.storageKey);
      if (originalBytes === null || JSON.stringify(parsePendingNewConversation(stored.storageKey, originalBytes, envelope.worldId).envelope) !== JSON.stringify(envelope)) {
        throw new Error("The original recovery record changed; nothing was dispatched.");
      }
      const resolutionKey = commandResolutionKey(envelope);
      let resolutionBytes = window.localStorage.getItem(resolutionKey);
      if (resolutionBytes === null) {
        if (mode === "lookup") throw new Error("No resolution identity is saved. Resolve this request explicitly before checking its record.");
        const pointer = historySnapshotRef.current;
        if (!pointer || historyLoading || pointer.world_id !== envelope.worldId) throw new Error("Refresh canonical history before resolving the request.");
        const request: WorldCommandResolutionRequestV1 = {
          schema: "dmb_agent_new_conversation_resolution_request_v1", resolution_operation_id: crypto.randomUUID(),
          original_command: { world_id: envelope.worldId, command_id: envelope.request.command_id,
            expected_pointer_revision: envelope.request.expected_pointer_revision, expected_active_conversation_id: envelope.request.expected_active_conversation_id },
          expected_current_pointer_revision: pointer.pointer_revision, expected_current_active_conversation_id: pointer.active_conversation_id,
        };
        const saved: SavedCommandResolution = { schema: "dmb_world_saved_command_resolution_v1", worldId: envelope.worldId,
          documentId: envelope.documentId, originalKey: stored.storageKey, originalBytes, request };
        resolutionBytes = JSON.stringify(saved);
        window.localStorage.setItem(resolutionKey, resolutionBytes);
        if (window.localStorage.getItem(resolutionKey) !== resolutionBytes) throw new Error("Resolution identity could not be saved; nothing was dispatched.");
      }
      const saved = JSON.parse(resolutionBytes) as SavedCommandResolution;
      if (!hasExactKeys(saved, ["schema", "worldId", "documentId", "originalKey", "originalBytes", "request"])
        || saved.schema !== "dmb_world_saved_command_resolution_v1" || saved.worldId !== envelope.worldId || saved.documentId !== envelope.documentId
        || saved.originalKey !== stored.storageKey || saved.originalBytes !== originalBytes
        || !hasExactKeys(saved.request, ["schema", "resolution_operation_id", "original_command", "expected_current_pointer_revision", "expected_current_active_conversation_id"])
        || saved.request.schema !== "dmb_agent_new_conversation_resolution_request_v1" || !commandUuid(saved.request.resolution_operation_id)
        || canonicalJson(saved.request.original_command) !== canonicalJson({ world_id: envelope.worldId, command_id: envelope.request.command_id,
          expected_pointer_revision: envelope.request.expected_pointer_revision, expected_active_conversation_id: envelope.request.expected_active_conversation_id })
        || !Number.isSafeInteger(saved.request.expected_current_pointer_revision) || saved.request.expected_current_pointer_revision < 0
        || !(saved.request.expected_current_active_conversation_id === null || typeof saved.request.expected_current_active_conversation_id === "string")) {
        throw new Error("The saved resolution identity is invalid or differs from this envelope. It was retained.");
      }
      const response = mode === "lookup" ? await getWorldCommandResolution(saved.request) : await postWorldCommandResolution(saved.request);
      const record = await verifiedCommandResolution(response, saved.request);
      if (!current()) return;
      if (!record) throw new Error("No exact terminal resolution was verified. Recovery records remain saved; no fresh command was sent.");
      const value = { resolutionKey, resolutionBytes, originalKey: stored.storageKey, originalBytes, envelope, record, generation };
      if (record.outcome === "submitted_binding_blocked") {
        setBlockedResolution(value);
        setNewConversationError(null);
      } else settleCommandResolution(value);
    } catch (reason) {
      if (current()) setNewConversationError(reason instanceof Error ? reason.message : "Resolution unavailable. Its saved operation identity remains intact.");
    } finally {
      if (commandStatusRef.current === token) { commandStatusRef.current = null; setCommandStatusChecking(false); }
    }
  }

  async function sendNewConversationCommand(stored: StoredPendingNewConversation, callerVerifiesHistory = false) {
    const envelope = stored.envelope;
    if (!envelope || verifiedWorldId !== envelope.worldId
      || newConversationRef.current !== null) return;
    const token = Symbol("world-agent-new-conversation");
    newConversationRef.current = token;
    setNewConversationSending(true);
    setNewConversationError(null);
    setConversationNotice(null);
    const stillCurrent = () => latestRef.current.mounted
      && latestRef.current.verifiedWorldId === envelope.worldId
      && newConversationRef.current === token;
    try {
      const response = await postWorldAgentNewConversation(envelope.worldId, envelope.request);
      if (!stillCurrent()) return;
      if (response.schema !== "dmb_agent_new_conversation_response_v1"
        || response.world_id !== envelope.worldId
        || typeof response.conversation_id !== "string"
        || !response.conversation_id
        || !Number.isSafeInteger(response.pointer_revision)
        || !(response.active_conversation_id === null || typeof response.active_conversation_id === "string")) {
        throw new Error("The New Conversation response did not match its saved command.");
      }
      if (response.active_conversation_id !== response.conversation_id
        || response.conversation_id === envelope.request.expected_active_conversation_id
        || response.pointer_revision <= envelope.request.expected_pointer_revision) {
        throw new Error("The New Conversation response did not confirm an active fresh conversation.");
      }
      const freshReset = confirmedResetRef.current?.commandId !== envelope.request.command_id
        && historySnapshotRef.current?.conversation_id !== response.conversation_id;
      confirmedResetRef.current = { commandId: envelope.request.command_id, worldId: envelope.worldId, conversationId: response.conversation_id,
        pointerRevision: response.pointer_revision };
      if (freshReset) {
        historyGenerationRef.current += 1;
        historySnapshotRef.current = null;
        setHistory(null);
        setSubmittedMessage(null);
        setContinuationOfActionId(null);
        setConversationActions([]);
        editReviewRef.current = null;
        setEditReview(null);
        if (namespace && documentId && activeThread?.worldPlanProposalHistory === WORLD_PLAN_LOCAL_PROPOSAL_HISTORY) {
          setRetiredProposalTurns((current) => ({ scopeKey,
            turns: [...activeThread.turns.filter((turn) => turn.planEdit), ...(current?.scopeKey === scopeKey ? current.turns : [])],
            positions: [...(proposalOrderForDisplay?.positions ?? []), ...(current?.scopeKey === scopeKey ? current.positions : [])] }));
          agent.updateThread({ ...createAgentInteractionThread(namespace, null, "plan", "hermes", "New conversation", documentId),
            worldPlanProposalHistory: WORLD_PLAN_LOCAL_PROPOSAL_HISTORY });
        }
      }
      try {
        window.localStorage.removeItem(stored.storageKey);
        refreshPendingCommandList();
      } catch (reason) {
        setPendingCommandLoadError(reason instanceof Error
          ? reason.message
          : "The command succeeded, but its local recovery envelope could not be cleared. Retrying remains safe.");
      }
      setConversationNotice(null);
      if (!callerVerifiesHistory) setHistoryRefreshNonce((current) => current + 1);
      return response;
    } catch (reason) {
      if (!stillCurrent()) return;
      if (reason instanceof LiveApiError && reason.status === 409) {
        try {
          window.localStorage.removeItem(stored.storageKey);
          refreshPendingCommandList();
        } catch {
          setPendingCommandLoadError("The pointer changed. The old command was rejected; clear its saved recovery item before starting a deliberate new command.");
        }
        setNewConversationError("The World conversation pointer changed. Current server history is being refreshed; review it, then deliberately start a new conversation if you still want one.");
        setHistoryRefreshNonce((current) => current + 1);
      } else {
        setNewConversationError(localOperatorCredentialFailure(reason, "retry the saved command; its ID and pointer snapshot are preserved")
          ?? (reason instanceof Error
            ? `The command outcome is uncertain. Retry the saved command to use the same command ID and pointer snapshot. ${reason.message}`
            : "The command outcome is uncertain. Retry the saved command to use the same command ID and pointer snapshot."));
      }
    } finally {
      if (newConversationRef.current === token) {
        newConversationRef.current = null;
      commandStatusRef.current = null;
        setNewConversationSending(false);
      }
    }
  }

  async function startNewConversation() {
    const pointer = historySnapshotRef.current;
    if (!verifiedWorldId || !pointer || newConversationRef.current !== null
      || historyLoading || sending || composing || newConversationSending || requestRef.current !== null
      || pendingPlayLoadError || pendingCommands.some((item) => item.envelope !== null)) return;
    const world = verifiedWorldId, preparation = Symbol("new-conversation-preparation");
    newConversationRef.current = preparation;
    setNewConversationSending(true);
    try {
      // Preserve each unresolved request before releasing its active slot. The
      // old request is never retried or cancelled by starting a conversation.
      if (pendingPlayTurn || pendingTurnEntries(window.localStorage, world).length) await withPendingTurnSlot(world, () => {
        if (!latestRef.current.mounted || latestRef.current.verifiedWorldId !== world)
          throw new Error("The World changed. Saved requests were kept.");
        if (requestRef.current !== null || surfacePreparationRef.current)
          throw new Error("A request is running. Try again when it finishes.");
        const entries = pendingTurnEntries(window.localStorage, world);
        for (const entry of entries) {
          const stored = parsePendingPlayTurn(world, entry.bytes, entry.key);
          if (!stored) throw new Error("The saved request could not be read.");
          const kept = keptTurnKey(stored), existing = localStorage.getItem(kept);
          if (existing !== null && existing !== stored.serialized) throw new Error("Saved requests have conflicting copies; both were kept.");
          if (existing === null) localStorage.setItem(kept, stored.serialized);
          if (localStorage.getItem(kept) !== stored.serialized) throw new Error("The saved request could not be kept.");
          if (!clearSavedPlayTurnUnlocked(stored)) throw new Error("The saved request could not be kept.");
        }
        if (pendingPlayTurn && pendingPlayTurn.storageKey === keptTurnKey(pendingPlayTurn)) {
          if (localStorage.getItem(pendingPlayTurn.storageKey) !== pendingPlayTurn.serialized)
            throw new Error("The retained request changed. It was kept for inspection.");
          setPendingPlayTurn(null);
          sharedConversation?.setPendingTurn(current => current?.turnId === pendingPlayTurn.request.turn_id ? null : current);
        }
      });
      if (latestRef.current.mounted && latestRef.current.verifiedWorldId === world) refreshKeptTurns(world);
      if (!latestRef.current.mounted || latestRef.current.verifiedWorldId !== world
        || !historySnapshotRef.current || !sameHistoryPointer(historySnapshotRef.current, pointer)) throw new Error("The conversation changed. Refresh and try again.");
    } catch (reason) {
      if (latestRef.current.mounted && latestRef.current.verifiedWorldId === world)
        setNewConversationError(reason instanceof Error ? reason.message : "Saved requests could not be kept.");
      if (newConversationRef.current === preparation) newConversationRef.current = null;
      setNewConversationSending(false);
      return;
    }
    if (newConversationRef.current === preparation) newConversationRef.current = null;
    setNewConversationSending(false);
    const request: WorldAgentNewConversationRequestV1 = {
      schema: "dmb_agent_new_conversation_v1",
      command_id: crypto.randomUUID(),
      expected_pointer_revision: pointer.pointer_revision,
      expected_active_conversation_id: pointer.active_conversation_id,
    };
    const envelope: WorldPlanPendingNewConversation = {
      schema: "dmb_world_pending_new_conversation_v1",
      worldId: verifiedWorldId,
      documentId,
      request,
    };
    const storageKey = pendingNewConversationStorageKey(verifiedWorldId, request.command_id);
    const serialized = JSON.stringify(envelope);
    try {
      window.localStorage.setItem(storageKey, serialized);
      if (window.localStorage.getItem(storageKey) !== serialized) {
        throw new Error("Browser storage did not preserve the exact command envelope.");
      }
      refreshPendingCommandList();
      setError(null);
      setNewConversationError(null);
      void sendNewConversationCommand({ storageKey, envelope, error: null });
    } catch (reason) {
      setNewConversationError(reason instanceof Error
        ? `The command was not sent because its recovery envelope could not be saved. ${reason.message}`
        : "The command was not sent because browser storage is unavailable.");
    }
  }

  function openConnectionSettings() {
    setSettingsOpen(true);
    const options = presentationHosts?.header?.closest("details") ?? connectionOptionsRef.current;
    if (options instanceof HTMLDetailsElement) options.open = true;
  }

  function connectGraphSession() {
    void connectNativeGraphSession().then(() => setGraphCredentialStatus("Local Agent and Graph session active."))
      .catch(() => setGraphCredentialStatus("Local Agent and Graph session unavailable."));
  }

  function clearGraphSession() {
    void revokeNativeGraphSession().then(() => setGraphCredentialStatus("Local Agent and Graph session revoked."))
      .catch(() => setGraphCredentialStatus("Local Agent and Graph session could not be revoked."));
  }

  function toggleTraceVisibility() {
    if (!scopeMatches || sending || composing || requestRef.current || proposalRequestRef.current) return;
    setTraceVisible((current) => !current);
  }

  function captureReplyFollowOrigin(turnId: string, surface: "plan" | "build" | "play") {
    const viewport = presentationHosts?.messages?.parentElement ?? playMessagesHostRef.current?.parentElement;
    if (!viewport) {
      replyFollowOrigin.current = null;
      return;
    }
    replyFollowOrigin.current = {turnId, viewport, scrollTop: viewport.scrollTop,
      moved: false, following: true, revealed: false, surface};
  }

  function appendReplyProse(surface: "plan" | "build" | "play", originScopeKey: string, conversationId: string | null,
    turnId: string, event: {text: string; sequence: number}, runFence?: string) {
    setReplyProse(current => ({
      scopeKey: originScopeKey, conversationId, turnId, surface, runFence,
      text: (current?.turnId === turnId ? current.text : "") + event.text,
      sequence: event.sequence,
    }));
  }

  async function sendPendingAsk(stored: StoredPendingAsk, initialDispatch = false, composerSnapshotAtSubmit?: string, composerGenerationAtSubmit?: number, ownedToken?: symbol) {
    const envelope = stored.envelope;
    if (!envelope || !scopeMatches || verifiedWorldId !== envelope.origin.worldId
      || documentId !== envelope.origin.documentId || (ownedToken ? !requestOwner.owns(ownedToken) : !!requestRef.current)) return;
    if (!initialDispatch) {
      setConversationNotice("This Ask is not reposted from browser recovery. Refresh World history to check whether it completed before taking another action.");
      setHistoryRefreshNonce((current) => current + 1);
      return;
    }
    const timing = replyTiming.current?.turnId === envelope.request.turn_id ? replyTiming.current : null;
    const originScopeKey = `${envelope.origin.worldId}\u001f${envelope.origin.documentId}`;
    const token = ownedToken ?? requestOwner.begin(requestOwnerId.current, originScopeKey, requestFenceKey, "world-plan-agent-turn");
    if (!token) return;
    const submittedPresentationFenceKey = askPresentationFenceKey;
    setError(null);
    setConversationNotice(null);
    // A changed selection only changes how this successful turn is presented; it must not abandon a server-accepted turn.
    const isCurrent = () => latestRef.current.mounted
      && latestRef.current.scopeMatches
      && latestRef.current.verifiedWorldId === envelope.origin.worldId
      && latestRef.current.documentId === envelope.origin.documentId
      && requestOwner.owns(token);

    let retrievalInterrupted = false;
    let keepPreviewUntilHistory = false;
    const observeProse = Boolean(timing && presentationHosts);
    const originConversationId = historySnapshotRef.current?.conversation_id ?? null;
    if (observeProse) {
      replyProseObserver.current = {token, scopeKey: originScopeKey, conversationId: originConversationId,
        presentationFence: submittedPresentationFenceKey};
    }
    const canPresentProse = () => isCurrent() && surfaceVisibleRef.current && replyProseObserver.current?.token === token
      && latestRef.current.presentationFenceKey === submittedPresentationFenceKey
      && (historySnapshotRef.current?.conversation_id ?? null) === originConversationId;
    const prosePaint = observeProse ? createReplyProsePaintBuffer(delta => {
      if (canPresentProse()) appendReplyProse("plan", originScopeKey, originConversationId, envelope.request.turn_id, delta);
    }) : null;
    try {
      let idempotencyKey: string | null = null;
      if (timing) timing.conversationId = originConversationId;
      const correlation = pendingPlanAskIdempotencyKey(stored);
      if (timing) timing.correlation = correlation;
      void correlation.then(key => {
        idempotencyKey = key;
        if (timing) timing.idempotencyKey = key;
      });
      const response: unknown = await postWorldPlanAgentTurn(envelope.request, frames => {
        if (!isCurrent() || !surfaceVisibleRef.current
          || (historySnapshotRef.current?.conversation_id ?? null) !== originConversationId) return;
        setPendingRetrieval(current => ({
          scopeKey: originScopeKey, conversationId: originConversationId, turnId: envelope.request.turn_id, surface: "plan", idempotencyKey,
          frames: [...(current?.turnId === envelope.request.turn_id && !current.interrupted ? current.frames : []), ...frames],
        }));
      }, observeReplyTransport(timing), prosePaint ? event => {
        if (!canPresentProse()) return;
        if (event.kind === "context_ready") {
          timing?.mark("context-ready");
          return;
        }
        if (event.text.trim()) streamedPlanTurn.current = envelope.request.turn_id;
        prosePaint.append(event);
      } : undefined);
      // The captured request is authoritative even when this SPA component has unmounted.
      const validation = await validateWorldPlanResponse(response, envelope.request);
      if (!validation.ok) throw new Error(validation.message);
      const origin = envelope.origin;
      const requestBasisMatchesOrigin = origin.worldId === envelope.request.owner_scope.world_id
        && origin.documentId === envelope.request.primary_work.object_id
        && origin.objectRevision === envelope.request.primary_work.expected_revision
        && origin.revisionN === envelope.request.primary_work.expected_revision_n
        && origin.contentSha256 === envelope.request.primary_work.expected_content_sha256
        && typeof origin.workRevisionId === "string"
        && Boolean(origin.workRevisionId.trim());
      const responseBasisMatchesOrigin = validation.value.replayed
        ? requestBasisMatchesOrigin
        : requestBasisMatchesOrigin
          && validation.value.summary.contentBasis?.worldId === origin.worldId
          && validation.value.summary.contentBasis?.documentId === origin.documentId
          && validation.value.summary.contentBasis?.objectRevision === origin.objectRevision
          && validation.value.summary.contentBasis?.workRevisionId === origin.workRevisionId
          && validation.value.summary.contentBasis?.revisionN === origin.revisionN
          && validation.value.summary.contentBasis?.contentSha256 === origin.contentSha256;
      const receiptBasis = validation.value.planReceiptBasis;
      const receiptMatchesOrigin = !envelope.request.plan_context_policy || receiptBasis !== null
        && receiptBasis.world_id === origin.worldId && receiptBasis.document_id === origin.documentId
        && receiptBasis.object_revision === origin.objectRevision && receiptBasis.work_revision_id === origin.workRevisionId
        && receiptBasis.revision_n === origin.revisionN && receiptBasis.content_sha256 === origin.contentSha256;
      if (!validation.value.conversationId || !responseBasisMatchesOrigin || !receiptMatchesOrigin) {
        throw new Error("The durable Ask result did not identify its original World conversation and committed basis. The saved request remains available for exact recovery.");
      }

      if (timing && isCurrent() && replyTiming.current === timing
        && (!originConversationId || originConversationId === validation.value.conversationId)) {
        timing.conversationId = validation.value.conversationId;
        timing.mark("reply-validated");
      }

      keepPreviewUntilHistory = streamedPlanTurn.current === envelope.request.turn_id;
      // A validated durable reply settles its exact stored bytes even after navigation.
      const clearResult = await clearPendingAskIfUnchanged(stored);
      dispatchPendingAskSettlement(stored, clearResult);
      sharedConversation?.setPendingTurn((current) => current?.turnId === envelope.request.turn_id ? null : current);
      if (clearResult.kind === "unavailable" && isCurrent()) setPendingAskLoadError(clearResult.message);
      sharedConversation?.setHistoryRefreshNonce((current) => current + 1);
      if (!isCurrent()) return;

      const currentlyActiveConversationId = historySnapshotRef.current?.active_conversation_id ?? null;
      const belongsToPreviousConversation = Boolean(
        (envelope.origin.conversationId && envelope.origin.conversationId !== validation.value.conversationId)
        || (currentlyActiveConversationId && currentlyActiveConversationId !== validation.value.conversationId),
      );
      const submittedContextChanged = latestRef.current.presentationFenceKey !== submittedPresentationFenceKey;
      if (submittedContextChanged) {
        const target = envelope.request.playable_target;
        let originalContext = "saved Plan context";
        if (target) {
          const targetLabel = target.id.startsWith(`${target.kind}:`)
            ? target.id
            : `${target.kind} ${target.id}`;
          originalContext = `selected card ${targetLabel}`;
        }
        const notice = `The server confirmed this Ask for its original ${originalContext} at committed Plan object revision ${envelope.origin.objectRevision}. Refreshing World history with that submitted provenance.`;
        confirmedAskNoticeRef.current = { stored, conversationId: validation.value.conversationId, answer: validation.value.answer, notice };
        setConversationNotice(notice);
      } else {
        const notice = belongsToPreviousConversation
          ? `The server confirmed this Ask under conversation ${validation.value.conversationId}. It was not inserted into the currently active conversation; refreshing World history.`
          : "The server confirmed this Ask. Refreshing World history.";
        confirmedAskNoticeRef.current = { stored, conversationId: validation.value.conversationId, answer: validation.value.answer, notice };
        setConversationNotice(notice);
      }
    } catch (reason) {
      if (isCurrent() && composerSnapshotAtSubmit !== undefined && composerGenerationAtSubmit !== undefined
        && latestRef.current.presentationFenceKey === submittedPresentationFenceKey
        && historySnapshotRef.current?.pointer_revision === envelope.origin.pointerRevision
        && historySnapshotRef.current?.active_conversation_id === envelope.origin.conversationId) {
        restoreSubmittedDraft(composerSnapshotAtSubmit, composerGenerationAtSubmit);
      }
      const definitivePreDispatchFailure = graphContextPreDispatchFailure(reason);
      if (definitivePreDispatchFailure) {
        const clearResult = await clearPendingAskIfUnchanged(stored, isCurrent);
        if (clearResult.kind === "cleared") dispatchPendingAskSettlement(stored, clearResult);
        if (isCurrent()) {
          if (clearResult.kind === "unavailable") setPendingAskLoadError(clearResult.message);
          else if (clearResult.kind === "changed") refreshPendingAskList();
          if (timing) timing.failure = definitivePreDispatchFailure;
          setError(definitivePreDispatchFailure);
        }
      } else if (isCurrent()) {
        retrievalInterrupted = true;
        const graphNotice = localOperatorCredentialFailure(reason, "restore authorization so Buddy can check this turn without resending it")
          ?? `The outcome of this Ask is uncertain. Buddy is checking saved history automatically; this message will not be resent. ${reason instanceof Error ? reason.message : ""}`;
        if (timing) timing.failure = graphNotice;
        uncertainPlanNoticeRef.current = { turnId: envelope.request.turn_id, message: graphNotice };
        setError(graphNotice);
      }
    } finally {
      prosePaint?.close(keepPreviewUntilHistory);
      if (replyProseObserver.current?.token === token) replyProseObserver.current = null;
      if (observeProse && !keepPreviewUntilHistory) {
        setReplyProse(current => current?.turnId !== envelope.request.turn_id ? current
          : previewSeenInViewport.current?.turnId === current.turnId ? {...current, text: ""} : null);
      }
      setPendingRetrieval(current => current?.turnId === envelope.request.turn_id
        ? retrievalInterrupted ? {...current, interrupted: true} : null : current);
      if (requestOwner.finish(token)) {
        try {
          if (window.localStorage.getItem(stored.storageKey) === stored.serialized)
            sharedConversation?.setPendingTurn(current => current?.turnId === envelope.request.turn_id ? null : current);
        } catch {
          // Keep the guard when the exact saved request cannot be verified.
        }
      }
    }
  }

  async function submit(event: Pick<FormEvent<HTMLFormElement>, "preventDefault">, intent = composerIntent, questionOverride?: string, retryReferences?: import("../../api/types").AuthoredReferencesV2 | null, planOperation?: WorldPlanAgentTurnRequestV1["plan_requested_operation"], evidenceRequest?: (question: string) => string) {
    const sendStartedAt = performance.now();
    event.preventDefault();
    if (questionOverride === undefined) setRetryPresentationOrigin(null);
    const composerSnapshotAtSubmit = questionOverride ?? composerMessage;
    const question = composerSnapshotAtSubmit.trim();
    const message = evidenceRequest && question ? evidenceRequest(question) : question;
    let pointerSnapshot = historySnapshotRef.current;
    const targetAtSubmit = playableTarget;
    const targetBasisAtSubmit = playableTargetBasis;
    const isRetry = questionOverride !== undefined;
    if(!isRetry&&!composerReferencesReady){setError('The local reference selection needs recovery; no request was sent.');return;}
    const planReferenceInput=isRetry ? retryReferences ?? undefined : composerReferences.length?authoredReferences(composerReferences):undefined;
    if (guestBuildActive() && import.meta.env.VITE_HOSTED_GUEST_BUDDY === "1"
        && (targetAtSubmit || planOperation === "write_current_page")) {
      setError('Guest Buddy currently supports questions without a selected card or Plan edit. Remove the unsupported selection to ask.');
      return;
    }
    if(planOperation&&!useWorldGraphForAsk){setError('Enable World context to send this native Plan operation. Your message has not been sent.');return;}
    if(planReferenceInput&&!useWorldGraphForAsk){setError('Enable World context to include this request’s references. No request was sent.');return;}
    const planReferenceDraft=isRetry ? null : composerReferenceState.draft;
    if (intent !== "discuss" || !planReady || !scopeMatches || !namespace || !documentId || !surfaceInstanceId
      || !isPositiveRevision(revision) || saveInFlight || !message || sending || requestRef.current || newConversationRef.current
      || sharedConversation?.pendingTurn
      || historyLoading || historyError || !pointerSnapshot || questionTargetStale) return;

    const startingFenceKey = requestFenceKey;
    const submittedClientThreadId = crypto.randomUUID();
    const submittedTurnId = crypto.randomUUID();
    const timing = isRetry ? null : new BrowserReplyTiming("plan", scopeKey, submittedTurnId, sendStartedAt);
    const preparationToken = requestOwner.begin(requestOwnerId.current, scopeKey, startingFenceKey, "world-plan-agent-turn-preparation");
    if (!preparationToken) return;
    replyTiming.current = timing;
    const tourDispatch=guidance?.captureScope()??null;
    const composerGenerationAtSubmit = composerEditGenerationRef.current;
    const submittedPresentationFenceKey = askPresentationFenceKey;
    if (timing) captureReplyFollowOrigin(submittedTurnId, "plan");
    setSubmittedMessage({ id: submittedTurnId, scopeKey, conversationId: pointerSnapshot.conversation_id,
      pointerRevision: pointerSnapshot.pointer_revision, message, kind: "discuss", authoredReferences: planReferenceInput });
    if (!isRetry && !sharedConversation && composerEditGenerationRef.current === composerGenerationAtSubmit) setComposerMessage((current) => current === composerSnapshotAtSubmit ? "" : current);
    setError(null);
    setConversationNotice(null);
    if (!isRetry && interruptedDraft?.key === composerDraftKey) setInterruptedDraft(null);
    let recoveryStored = false;
    const stillPreparing = () => {
      const currentPointer = historySnapshotRef.current;
      return latestRef.current.mounted
        && latestRef.current.scopeMatches
        && latestRef.current.verifiedWorldId === worldId
        && latestRef.current.documentId === documentId
        && latestRef.current.fenceKey === startingFenceKey
        && currentPointer !== null
        && sameHistoryPointer(pointerSnapshot, currentPointer)
        && requestOwner.owns(preparationToken);
    };

    try {
      const guestDiscussion = guestBuildActive() && import.meta.env.VITE_HOSTED_GUEST_BUDDY === "1";
      const workingContextReady = useWorldGraphForAsk && !guestDiscussion
        && (editBridge?.freezeComposedAuthoring || editBridge?.sealAuthoring)
        ? timing?.startSendWork("working-context") : undefined;
      const frozenComposed = useWorldGraphForAsk && !guestDiscussion ? await editBridge?.freezeComposedAuthoring?.() : null;
      const frozenTarget=useWorldGraphForAsk&&!guestDiscussion&&editBridge?.sealAuthoring&&!frozenComposed?await editBridge.capture():null;
      workingContextReady?.();
      if (!stillPreparing()) return;
      if(planOperation==='write_current_page'&&frozenTarget)assertDisplayedPlanTarget(frozenTarget);
      const readRevision = () => getWorldOwnedPlanCommittedRevision(
        documentId, undefined, timing ? step => timing.startSendWork(step) : undefined,
      );
      let committedRevision: unknown;
      if(useWorldGraphForAsk&&editBridge?.sealAuthoring&&!pointerSnapshot.conversation_id){
        const conversationReady = timing?.startSendWork("conversation-start");
        if(pendingCommands.some(item=>item.envelope!==null))throw new Error('Resolve the retained New Conversation command before sending this request.');
        const request:WorldAgentNewConversationRequestV1={schema:'dmb_agent_new_conversation_v1',command_id:crypto.randomUUID(),
          expected_pointer_revision:pointerSnapshot.pointer_revision,expected_active_conversation_id:pointerSnapshot.active_conversation_id};
        const envelope:WorldPlanPendingNewConversation={schema:'dmb_world_pending_new_conversation_v1',worldId,documentId,request};
        const storageKey=pendingNewConversationStorageKey(worldId,request.command_id),serialized=JSON.stringify(envelope);
        localStorage.setItem(storageKey,serialized);
        if(localStorage.getItem(storageKey)!==serialized)throw new Error('The conversation command could not be retained. Nothing was sent.');
        refreshPendingCommandList();
        const created=await sendNewConversationCommand({storageKey,envelope,error:null}, true);
        if(!created)throw new Error('The conversation could not be confirmed. Your message is retained; inspect its saved command before continuing.');
        // Start both reads together. Handle rejection even if history invalidates this Send.
        const revisionRead = readRevision().then(value => ({value}), error => ({error}));
        // A verified empty conversation needs no separate display read. Recover the
        // active transcript on failed verification, or if another tab already posted.
        let refreshTranscript = true;
        try {
          const fresh = await getWorldAgentConversationHistory(worldId, {includeTurnCorrelation: true});
          if(!isWorldConversationHistory(fresh)||fresh.world_id!==worldId||!await areHistoryReceiptDigestsBound(fresh)
            ||fresh.conversation_id!==created.conversation_id||fresh.active_conversation_id!==created.conversation_id
            ||fresh.pointer_revision!==created.pointer_revision)throw new Error('The prepared World conversation changed. Refresh history before sending.');
          if(!latestRef.current.mounted||latestRef.current.documentId!==documentId||latestRef.current.fenceKey!==startingFenceKey
            ||!requestOwner.owns(preparationToken)) return;
          const existing=historySnapshotRef.current;
          if(existing&&existing.conversation_id!==null&&!sameHistoryPointer(existing,fresh))throw new Error('Another conversation became active while preparing this request.');
          pointerSnapshot=fresh;historySnapshotRef.current=fresh;setHistory(fresh);setHistoryLoading(false);
          setSubmittedMessage({id:submittedTurnId,scopeKey,conversationId:fresh.conversation_id,pointerRevision:fresh.pointer_revision,message,kind:'discuss',authoredReferences:planReferenceInput});
          refreshTranscript = fresh.turns.length > 0 || fresh.next_before_sequence != null;
        } finally {
          if (refreshTranscript && latestRef.current.mounted && latestRef.current.verifiedWorldId === worldId) {
            setHistoryRefreshNonce(current => current + 1);
          }
        }
        conversationReady?.();
        const revisionResult = await revisionRead;
        if (!stillPreparing()) return;
        if ("error" in revisionResult) throw revisionResult.error;
        committedRevision = revisionResult.value;
      } else {
        committedRevision = await readRevision();
      }
      if (!stillPreparing()) return;
      const finishVerification = timing?.startSendWork("committed-revision-verification");
      let contentBasis: ReturnType<typeof readCommittedPlanBasis>;
      try {
        contentBasis = readCommittedPlanBasis(committedRevision, worldId, documentId, revision);
        if (!contentBasis) {
          throw new Error("The committed Plan changed or could not be verified. Refresh the Plan before asking.");
        }
        if (targetAtSubmit && targetBasisAtSubmit
          && (contentBasis.object_revision !== targetBasisAtSubmit.revision
            || contentBasis.content_sha256 !== targetBasisAtSubmit.contentSha256)) {
          throw new Error("The selected card belongs to a different committed Plan revision. Select it again before asking.");
        }
      } finally {
        finishVerification?.();
      }
      let authoringCapture:import('../../api/planAuthoringReviewApi').PlanOpeningCapture|undefined;
      let placementCatalog:import('../../api/planAuthoringReviewApi').PlanPlacementCatalog|undefined;
      if(frozenComposed || (frozenTarget && editBridge?.sealAuthoring)){
        const authoringReady = timing?.startSendWork("authoring-capture");
        const key=await worldTurnIdempotencyKey(worldId,submittedTurnId);
        if(!key||!pointerSnapshot.conversation_id)
          throw new Error('This Plan cannot capture a recoverable page target. Open the saved Plan editor before sending.');
        const identity = {idempotencyKey:key,conversationId:pointerSnapshot.conversation_id,
          pointerRevision:pointerSnapshot.pointer_revision};
        if (frozenComposed) {
          authoringCapture = frozenComposed(identity);
        } else if (frozenTarget && editBridge?.sealAuthoring) {
          const capture = await editBridge.sealAuthoring(frozenTarget, identity);
          if (!stillPreparing()) return;
          if(capture.schema!=='dmb_plan_authoring_capture_v1'||!editBridge.capturePlacementCatalog)
            throw new Error('This Plan cannot capture its page locations. Your request was not sent.');
          authoringCapture=capture;
          placementCatalog=await editBridge.capturePlacementCatalog(frozenTarget,capture);
        }
        if (!stillPreparing()) return;
        if(authoringCapture?.base_revision!==revision||authoringCapture.base_content_sha256!==contentBasis.content_sha256)
          throw new Error('The captured draft no longer belongs to this committed Plan. Your request was not sent.');
        authoringReady?.();
      }
      const request: WorldPlanAgentTurnRequestV1 = {
        ...(planOperation?{plan_requested_operation:planOperation}:{}),
        ...(planReferenceInput?{authored_references:planReferenceInput}:{}),
        schema: "dmb_agent_turn_request_v1",
        client_thread_id: submittedClientThreadId,
        turn_id: submittedTurnId,
        surface: { surface_id: "plan", instance_id: surfaceInstanceId },
        owner_scope: { kind: "world", world_id: worldId },
        primary_work: {
          kind: "plan",
          object_id: documentId,
          expected_revision: revision,
          expected_revision_n: contentBasis.revision_n,
          expected_content_sha256: contentBasis.content_sha256,
        },
        client_work_state: savedDirty ? "saved_dirty" : "saved_clean",
        graph_request: { mode: "none" },
        graph_selection: null,
        ...(useWorldGraphForAsk ? {
          plan_context_policy: {
            schema: 'dmb_plan_context_policy_v2' as const,
            policy: 'auto_plan_world' as const,
            graph_source: 'reviewed_native_graph' as const,
          },
        } : {}),
        ...(targetAtSubmit ? {
          playable_target: { schema: "dmb_plan_playable_target_v1" as const, ...targetAtSubmit },
        } : {}),
        ...(authoringCapture?{plan_authoring_capture:authoringCapture}:{}),
        ...(placementCatalog?{plan_placement_catalog:placementCatalog}:{}),
        message,
      };
      const origin: WorldPlanPendingAskOrigin = {
        worldId,
        documentId,
        objectRevision: revision,
        workRevisionId: contentBasis.work_revision_id,
        revisionN: contentBasis.revision_n,
        contentSha256: contentBasis.content_sha256,
        pointerRevision: pointerSnapshot.pointer_revision,
        conversationId: pointerSnapshot.active_conversation_id,
      };
      const envelope: WorldPlanPendingAskEnvelope = {
        schema: "dmb_world_plan_pending_ask_v1",
        request,
        origin,
        createdAt: new Date().toISOString(),
        replySend: timing?.sendCheckpoint(),
      };
      const recoverySaved = timing?.startSendWork("recovery-envelope");
      const storageKey = pendingAskStorageKey(worldId, documentId, origin, request.turn_id);
      const serialized = JSON.stringify(envelope);
      try {
        const save = () => {
          if (!stillPreparing()) throw new Error("The conversation changed. Nothing was sent.");
          saveConversationRequest(window.localStorage, storageKey, serialized);
          recoveryStored = true;
        };
        // Preserve Plan's existing no-lock path when Web Locks are unavailable.
        if (navigator.locks) await withPendingTurnSlot(worldId, save);
        else save();
      } catch (reason) {
        throw new Error(`The Ask was not sent because its recovery envelope could not be saved. ${reason instanceof Error ? reason.message : "Browser storage is unavailable."}`);
      }
      recoverySaved?.();
      refreshPendingAskList();
      if(planReferenceInput&&planReferenceDraft&&referenceWorld&&referencePage
        &&sessionStorage.getItem(referenceScopeKey!)===planReferenceDraft.serialized){
        const draft=writeComposerReferences(sessionStorage,referenceWorld,referencePage,planReferenceDraft.serialized,[],request.turn_id,'plan');
        setComposerReferenceState({key:referenceScopeKey,draft,error:null});
      }
      sharedConversation?.setPendingTurn({ surface: "plan", turnId: request.turn_id });
      if (!isRetry && sharedConversation && composerEditGenerationRef.current === composerGenerationAtSubmit) setComposerMessage((current) => current === composerSnapshotAtSubmit ? "" : current);
      if(tourDispatch){
        const correlationKey=await worldTurnIdempotencyKey(worldId,request.turn_id);
        if(!stillPreparing())return;
        if(correlationKey)guidance?.recordConversationDispatch(correlationKey,tourDispatch);
      }
      await sendPendingAsk({ storageKey, serialized, envelope, error: null }, true, isRetry ? undefined : composerSnapshotAtSubmit, isRetry ? undefined : composerGenerationAtSubmit, preparationToken);
    } catch (reason) {
      if (requestOwner.owns(preparationToken) && (recoveryStored || isRetry || latestRef.current.fenceKey === startingFenceKey)) {
        if (!isRetry && latestRef.current.presentationFenceKey === submittedPresentationFenceKey) restoreSubmittedDraft(composerSnapshotAtSubmit, composerGenerationAtSubmit);
        const notice = reason instanceof Error ? reason.message : "The Ask could not be prepared.";
        if (timing) timing.failure = notice;
        setError(notice);
      }
    } finally {
      // After storage the request can still be recovered, even if dispatch fails.
      if (!recoveryStored && !isRetry && latestRef.current.mounted) {
        setSubmittedMessage(current => current?.id === submittedTurnId ? null : current);
        if (requestOwner.owns(preparationToken) && !stillPreparing()
          && composerDraftsRef.current[composerDraftKey] === composerSnapshotAtSubmit) {
          setInterruptedDraft({key: composerDraftKey, text: composerSnapshotAtSubmit});
        }
      }
      requestOwner.finish(preparationToken);
    }
  }

  function clearSavedPlayTurnUnlocked(stored: StoredPendingPlayTurn, confirmedTerminal = false, retainTerminalFailure = false, retireClarificationCopy = false): boolean {
    try {
      const current = window.localStorage.getItem(stored.storageKey);
      const terminal = confirmedTerminal || sharedConversation?.history?.turns.some((turn) => turn.turn_id === stored.request.turn_id
        && ["completed", "failed", "interrupted"].includes(turn.lifecycle_status));
      if (current !== stored.serialized && !(current === null && terminal)) {
        throw new Error("The saved request changed. Its recovery record was retained.");
      }
      if (retainTerminalFailure) {
        // A failed or interrupted turn has no successful outcome that makes the
        // original request disposable. Retain exact bytes before retiring it.
        const kept = keptTurnKey(stored), existing = window.localStorage.getItem(kept);
        if (existing !== null && existing !== stored.serialized)
          throw new Error('A different retained request already uses this identity. Both copies were kept.');
        if (existing === null) {
          if (current !== stored.serialized) throw new Error('The failed request changed. Its recovery needs inspection.');
          window.localStorage.setItem(kept, stored.serialized);
        }
        if (window.localStorage.getItem(kept) !== stored.serialized)
          throw new Error('The failed request could not be retained. Its pending copy was kept.');
        refreshKeptTurns(stored.request.owner_scope.world_id);
      }
      if (stored.storageKey === keptTurnKey(stored)) {
        if (current !== stored.serialized && !(current === null && confirmedTerminal && retireClarificationCopy))
          throw new Error("The retained request changed. Its recovery copy needs inspection.");
      } else {
        const world = stored.request.owner_scope.world_id;
        if (stored.storageKey !== legacyPendingKey(world) && stored.storageKey !== canonicalPendingKey(world, stored.request.turn_id))
          throw new Error("Unknown request recovery location.");
        if (current === stored.serialized) {
          // Older tabs can resend unchanged legacy bytes. Unless the owner has
          // confirmed a terminal turn, retain an inspectable copy before hiding it.
          if (stored.storageKey === legacyPendingKey(world) && !confirmedTerminal) {
            const kept = keptTurnKey(stored), existing = window.localStorage.getItem(kept);
            if (existing !== null && existing !== stored.serialized) throw new Error("A different retained request already uses this identity.");
            if (existing === null) window.localStorage.setItem(kept, stored.serialized);
            if (window.localStorage.getItem(kept) !== stored.serialized) throw new Error("The legacy request could not be retained.");
          }
          retirePendingTurn(window.localStorage, world, stored.storageKey, stored.serialized);
        }
      }
      // Failure to inspect a later request must not undo a successful retirement
      // or prevent a caller from restoring the rejected request's composer.
      try {
        const next = readPendingPlayTurn(stored.request.owner_scope.world_id);
        setPendingPlayTurn(next);
        sharedConversation?.setPendingTurn(current => {
          if (current && current.turnId !== stored.request.turn_id) return current;
          return next ? {surface: next.request.surface.surface_id, turnId: next.request.turn_id} : null;
        });
        setPendingPlayLoadError(null);
      } catch (reason) {
        setPendingPlayTurn(null);
        setPendingPlayLoadError(reason instanceof Error ? reason.message : "Saved requests need inspection.");
      }
      return true;
    } catch (reason) {
      setPendingPlayLoadError(reason instanceof Error ? reason.message : "Could not clear the saved Play request.");
      return false;
    }
  }


  function needsContextualQueryClarification(turn: WorldAgentConversationHistoryTurn) {
    return turn.retry_context?.author_interaction === 'clarify_query'
      || messagesRef.current?.source.messages.some(message =>
        message.turn_id === turn.turn_id && message.author_interaction === 'clarify_query');
  }

  async function clearSavedPlayTurn(stored: StoredPendingPlayTurn, confirmedTerminal = false, retainTerminalFailure = false, retireClarificationCopy = false): Promise<boolean> {
    try {
      return await withPendingTurnSlot(stored.request.owner_scope.world_id, () => {
        if(!latestRef.current.mounted||latestRef.current.verifiedWorldId!==stored.request.owner_scope.world_id)
          throw new Error('The World changed. The saved request was retained.');
        const cleared = clearSavedPlayTurnUnlocked(stored, confirmedTerminal, retainTerminalFailure, retireClarificationCopy);
        if (cleared && retireClarificationCopy) {
          // A disconnect can park the local envelope before its saved clarification arrives.
          const key = keptTurnKey(stored);
          if (localStorage.getItem(key) === stored.serialized) {
            localStorage.removeItem(key);
            refreshKeptTurns(stored.request.owner_scope.world_id);
          }
        }
        return cleared;
      });
    } catch(reason) {
      if(latestRef.current.mounted&&latestRef.current.verifiedWorldId===stored.request.owner_scope.world_id)
        setPendingPlayLoadError(reason instanceof Error?reason.message:'Could not clear the saved request.');
      return false;
    }
  }

  async function preservePendingTurn(stored: StoredPendingPlayTurn) {
    if (verifiedWorldId !== stored.request.owner_scope.world_id || sending || requestRef.current !== null
      || buildCompose.busy || playCompose.busy) return;
    try {
      const cleared=await withPendingTurnSlot(stored.request.owner_scope.world_id,()=>{
        if(!latestRef.current.mounted||latestRef.current.verifiedWorldId!==stored.request.owner_scope.world_id)throw new Error('The World changed. The saved request was retained.');
        if (requestRef.current !== null || newConversationRef.current !== null || surfacePreparationRef.current) return false;
        const key = keptTurnKey(stored), existing = localStorage.getItem(key);
        if (localStorage.getItem(stored.storageKey) !== stored.serialized) throw new Error('The pending request changed. Its recovery copy was kept.');
        if (existing !== null && existing !== stored.serialized) throw new Error('A different retained request already uses this identity. Both copies were kept.');
        localStorage.setItem(key, stored.serialized);
        if (localStorage.getItem(key) !== stored.serialized) throw new Error('The recovery copy could not be verified. The pending request was kept.');
        return clearSavedPlayTurnUnlocked(stored);
      });
      if(!cleared||!latestRef.current.mounted||latestRef.current.verifiedWorldId!==stored.request.owner_scope.world_id)return;
      sharedConversation?.setPendingTurn(current => current?.turnId === stored.request.turn_id ? null : current);
      const previewWasRead = previewSeenInViewport.current?.turnId === stored.request.turn_id;
      const hasInterruptedTrace = pendingRetrieval?.turnId === stored.request.turn_id && pendingRetrieval.interrupted
        && pendingRetrieval.frames.some(frame => frame.stage === "native_retrieval" || frame.stage === "source");
      if (!previewWasRead && !hasInterruptedTrace) setSubmittedMessage(current => current?.id === stored.request.turn_id ? null : current);
      const notice = uncertainPlayNoticeRef.current;
      if (notice?.turnId === stored.request.turn_id) {
        uncertainPlayNoticeRef.current = null;
        const retainedNotice = "Buddy couldn’t confirm the reply. A copy of your request is kept on this device.";
        const timing = replyTiming.current;
        if (timing?.turnId === notice.turnId && timing.failure === notice.message) timing.failure = retainedNotice;
        setError(current => current === notice.message ? retainedNotice : current);
      }
    } catch (reason) { if(latestRef.current.mounted&&latestRef.current.verifiedWorldId===stored.request.owner_scope.world_id)setError(reason instanceof Error ? reason.message : 'The pending request could not be kept for later.'); }
    finally { if(latestRef.current.mounted&&latestRef.current.verifiedWorldId===stored.request.owner_scope.world_id)refreshKeptTurns(stored.request.owner_scope.world_id); }
  }

  useEffect(() => {
    if (!pendingPlayTurn || pendingPlayTurn.storageKey === keptTurnKey(pendingPlayTurn)
      || pendingPlayTurn.request.turn_id === buildReplyAwaitingHistory.current
      || pendingPlayLoadedWorldId !== verifiedWorldId || sending || composing || buildCompose.busy
      || playCompose.busy || requestRef.current !== null || newConversationSending) return;
    void preservePendingTurn(pendingPlayTurn);
  }, [pendingPlayTurn, pendingPlayLoadedWorldId, verifiedWorldId, sending, composing,
    buildCompose.busy, playCompose.busy, newConversationSending]);

  function restoreKeptTurn(stored: StoredPendingPlayTurn) {
    if (verifiedWorldId !== stored.request.owner_scope.world_id || sending || requestRef.current !== null
      || sharedConversation?.pendingTurn || pendingPlayTurn || pendingPlayLoadError || buildCompose.busy || playCompose.busy) return;
    try {
      if (localStorage.getItem(keptTurnKey(stored)) !== stored.serialized) throw new Error('The retained request changed. No request was restored.');
      if (readPendingPlayTurn(stored.request.owner_scope.world_id) !== null) throw new Error('Another pending request needs recovery. It was not replaced.');
      // Review the verified retained envelope directly. Writing it into the
      // shared pending slot could race a different tab's newly saved request.
      setPendingPlayTurn(stored);
      sharedConversation?.setPendingTurn({surface: stored.request.surface.surface_id, turnId: stored.request.turn_id});
      setConversationNotice('Request restored for review. Choose Retry to send the exact request.');
    } catch (reason) {
      // Another tab may have acquired the slot. Show its actual recovery rather
      // than leaving an apparently available composer over a newer request.
      try {
        const current = readPendingPlayTurn(stored.request.owner_scope.world_id);
        setPendingPlayTurn(current);
        if (current) sharedConversation?.setPendingTurn(value => value ?? {surface: current.request.surface.surface_id, turnId: current.request.turn_id});
      } catch { setPendingPlayLoadError('The pending recovery copy needs inspection. Its bytes were kept.'); }
      setError(reason instanceof Error ? reason.message : 'The retained request could not be restored.');
    }
  }

  function editKeptTurnCopy(stored: StoredPendingPlayTurn) {
    const request = stored.request;
    const sameSurface = request.surface.surface_id === 'build'
      ? isBuild && buildMode?.savedSource?.documentId === request.primary_work.object_id
      : isReadOnly && playMode?.admittedRun?.runId === request.primary_work.object_id;
    if (!sameSurface || verifiedWorldId !== request.owner_scope.world_id || composerMessage
      || sending || requestRef.current !== null || buildCompose.busy || playCompose.busy
      || sharedConversation?.pendingTurn || pendingPlayTurn || pendingPlayLoadError) return;
    try {
      if (localStorage.getItem(keptTurnKey(stored)) !== stored.serialized)
        throw new Error('The kept request changed. No copy was made.');
      const refs = request.surface.surface_id === 'play'
        ? (request as WorldPlayAgentTurnRequestV1).authored_references
        : (request as WorldBuildAgentTurnRequestV1).build_authored_references;
      if (!referenceWorld || !referencePage || composerReferenceState.key !== referenceScopeKey
        || !composerReferenceState.draft || composerReferenceState.draft.references.length)
        throw new Error('Clear or keep the current references before copying this request.');
      if (refs) {
        const draft = writeComposerReferences(sessionStorage, referenceWorld, referencePage,
          composerReferenceState.draft.serialized, refs.references, null, referenceSurface);
        setComposerReferenceState({key: referenceScopeKey, draft, error: null});
      }
      composerEditGenerationRef.current += 1;
      setContinuationOfActionId(null);
      setComposerIntentCorrection(null);
      setComposerMessage(request.message);
      setConversationNotice('Editable copy created. The earlier request may have run; sending again can repeat it.');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The kept request could not be copied.');
    }
  }

  async function dispatchSavedPlayTurn(stored: StoredPendingPlayTurn, tourDispatch:TourDispatchScope|null=null, sendStartedAt?: number, ownedToken?: symbol) {
    const request = stored.request;
    if (verifiedWorldId !== request.owner_scope.world_id || newConversationRef.current || buildCompose.busy
      || (ownedToken ? !requestOwner.owns(ownedToken) : !!requestRef.current || sending)) return;
    const token = ownedToken ?? requestOwner.begin(requestOwnerId.current, request.owner_scope.world_id, JSON.stringify(request.primary_work), "world-readonly-turn");
    if (!token) return;
    try {
    try {
      if (stored.storageKey === keptTurnKey(stored)) {
        const retained=stored;
        stored=await withPendingTurnSlot(request.owner_scope.world_id,()=>{
          if(!latestRef.current.mounted||!surfaceVisibleRef.current||latestRef.current.verifiedWorldId!==request.owner_scope.world_id || newConversationRef.current !== null)
            throw new Error('The conversation changed. Nothing was retried.');
          if(localStorage.getItem(retained.storageKey)!==retained.serialized)throw new Error('The saved request changed. Nothing was retried.');
          const current=readPendingPlayTurn(request.owner_scope.world_id);
          if(current){
            setPendingPlayTurn(current);
            sharedConversation?.setPendingTurn({surface:current.request.surface.surface_id,turnId:current.request.turn_id});
            throw new Error('Another pending request needs recovery. It was not replaced or retried.');
          }
          const storageKey=canonicalPendingKey(request.owner_scope.world_id, request.turn_id);
          assertSavedTurnIdentity({storageKey, serialized: retained.serialized, request});
          saveConversationRequest(localStorage,storageKey,retained.serialized);
          return {storageKey,serialized:retained.serialized,request};
        });
        if(!latestRef.current.mounted||!surfaceVisibleRef.current||latestRef.current.verifiedWorldId!==request.owner_scope.world_id || newConversationRef.current !== null)return;
        setPendingPlayTurn(stored);
      } else if(localStorage.getItem(stored.storageKey)!==stored.serialized)throw new Error('The saved request changed. Nothing was retried.');
    } catch (reason) {
      if(latestRef.current.mounted&&latestRef.current.verifiedWorldId===request.owner_scope.world_id)
        setError(reason instanceof Error ? reason.message : 'The saved request could not be verified. Nothing was retried.');
      return;
    }
    if(request.surface.surface_id==='build'){
      try{
        const key=rejectedReferenceKey(request as WorldBuildAgentTurnRequestV1),bytes=localStorage.getItem(key);
        if(bytes!==null){const retained=checkedRejectedReference(request.owner_scope.world_id,key,bytes);
          if(retained.stored.serialized!==stored.serialized)throw new Error('The retained rejection differs from this pending request. Both copies were preserved.');
          if(await clearSavedPlayTurn(stored))sharedConversation?.setPendingTurn(current=>current?.turnId===request.turn_id?null:current);
          setError('This rejected request is retained in Conversation options. It was not resent.');return;
        }
      }catch(reason){setError(String(reason));return;}
    }
    if (!requestOwner.owns(token) || !latestRef.current.mounted || !surfaceVisibleRef.current
      || latestRef.current.verifiedWorldId !== request.owner_scope.world_id) return;
    const constructionEpoch=latestRef.current.buildPlacementEpoch;
    const originConversationId = historySnapshotRef.current?.conversation_id ?? null;
    const timing = replyTiming.current?.turnId === request.turn_id ? replyTiming.current : null;
    if (timing) timing.conversationId = originConversationId;
    const transportObserver = observeReplyTransport(timing);
    let receivedBuildProse = false;
    let keepBuildPreviewUntilHistory = false;
    const replySurface = request.primary_work.kind === "build" ? "build" : "play";
    const runFence = replySurface === "play" ? latestRef.current.playRunFence : undefined;
    const observeProse = sendStartedAt !== undefined;
    let receivedPlayProse = false;
    let keepPlayPreview = false;
    if (observeProse) {
      replyProseObserver.current = {token, scopeKey, conversationId: originConversationId, runFence};
    }
    const ownsRetrievalObservation = () => requestOwner.owns(token) && latestRef.current.mounted
      && latestRef.current.verifiedWorldId === request.owner_scope.world_id && surfaceVisibleRef.current
      && (historySnapshotRef.current?.conversation_id ?? null) === originConversationId;
    const canPresentProse = () => ownsRetrievalObservation() && replyProseObserver.current?.token === token
      && (replySurface !== "play" || (timing && replyTiming.current === timing
        && latestRef.current.playRunFence === runFence));
    const prosePaint = observeProse ? createReplyProsePaintBuffer(delta => {
      if (canPresentProse()) appendReplyProse(replySurface, scopeKey, originConversationId, request.turn_id, delta, runFence);
    }) : null;
    let constructionRetired=false;
    let retrievalInterrupted = false;
    let replyDelivered = false;
    sharedConversation?.setPendingTurn({ surface: request.surface.surface_id, turnId: request.turn_id });
    setError(null);
    try {
      setSubmittedMessage({ id: request.turn_id, scopeKey,
        conversationId: historySnapshotRef.current?.conversation_id ?? null,
        pointerRevision: historySnapshotRef.current?.pointer_revision ?? null,
        message: request.message, kind: "discuss" });
      const correlation=worldTurnIdempotencyKey(request.owner_scope.world_id,request.turn_id);
      if (timing) timing.correlation = correlation;
      if(tourDispatch){
        const key=await correlation;
        if(!requestOwner.owns(token)||!latestRef.current.mounted||latestRef.current.verifiedWorldId!==request.owner_scope.world_id)return;
        if(key)guidance?.recordConversationDispatch(key,tourDispatch);
      }
      let idempotencyKey: string | null = null;
      void correlation.then(key => {
        idempotencyKey = key;
        if (timing) timing.idempotencyKey = key;
        setSubmittedMessage(current => current?.id === request.turn_id ? {...current, idempotencyKey: key} : current);
      });
      const observeRetrieval = (frames: RetrievalFrame[]) => {
        if (!ownsRetrievalObservation()) return;
        setPendingRetrieval(current => ({
          scopeKey, conversationId: originConversationId, turnId: request.turn_id, idempotencyKey,
          surface: request.primary_work.kind === "build" ? "build" : "play",
          frames: [...(current?.turnId === request.turn_id && !current.interrupted ? current.frames : []), ...frames],
        }));
      };
      const observeReply = (event: import("../../api/buildConstructionStream").BuildReplyEvent) => {
        if (!canPresentProse()) return;
        if (event.kind === "context_ready") {
          timing?.mark("context-ready");
          return;
        }
        if (event.text.trim()) {
          if (replySurface === "build") receivedBuildProse = true;
          else receivedPlayProse = true;
        }
        prosePaint?.append(event);
      };
      const response = await (request.primary_work.kind === "build"
        ? postWorldBuildAgentTurn(request as WorldBuildAgentTurnRequestV1, progress=>{
            if(latestRef.current.buildPlacementEpoch!==constructionEpoch)constructionRetired=true;
            if(!constructionRetired&&requestOwner.owns(token)&&latestRef.current.mounted)buildCompose.observeConstruction(progress);
          }, observeProse ? observeReply : undefined, observeProse ? observeRetrieval : undefined, transportObserver)
        : observeProse
          ? postWorldPlayAgentTurn(request as WorldPlayAgentTurnRequestV1, observeRetrieval, transportObserver, observeReply)
          : postWorldPlayAgentTurn(request as WorldPlayAgentTurnRequestV1));
      replyDelivered = true;

      if (!requestOwner.owns(token) || !latestRef.current.mounted) return;
      const mixed = response.schema === 'dmb_agent_rules_turn_response_v1' || response.schema === 'dmb_agent_play_rules_turn_response_v1';
      const nativePlay = request.primary_work.kind === 'run' && request.graph_request.mode === 'world';
      const sourcePlay = request.primary_work.kind === 'run' && request.graph_request.mode === 'none';
      const expectedSchema = mixed ? sourcePlay ? 'dmb_agent_play_rules_turn_response_v1' : 'dmb_agent_rules_turn_response_v1'
        : nativePlay ? 'dmb_agent_play_graph_turn_response_v1' : sourcePlay ? 'dmb_agent_play_source_turn_response_v1' : 'dmb_agent_turn_response_v1';
      const loreReference = 'lore_save_review' in response ? response.lore_save_review : undefined;
      const localLore = request.primary_work.kind === 'build' && isLoreSaveReviewReference(loreReference)
        && loreReference.conversation_id === response.conversation.conversation_id
        && response.graph.status === 'not_requested' && response.answer.status === 'ok'
        && !response.answer.graph_grounded;
      const pendingBuildContext=request.primary_work.kind==='build'
        ? mixed?response.rules_context.base_context??response.rules_context.unclaimed_context
          :'knowledge_context' in response?response.knowledge_context:undefined : undefined;
      const pendingReceipt=isRecord(pendingBuildContext)?pendingBuildContext.receipt:undefined;
      const observed=observedBuildConversation(pendingReceipt);
      const pendingBuild=isRecord(observed)&&isSharedBuildReceipt(pendingReceipt,request.owner_scope.world_id)
        &&observed.conversation_id===response.conversation.conversation_id
        &&matchesPlayGraphResponse(response.graph,{...request,graph_request:{mode:'none'}} as WorldBuildAgentTurnRequestV1);
      const directGraphReply = request.primary_work.kind === "build" && !guestBuildActive()
        && isDirectGraphCommand(request.message)
        && matchesPlayGraphResponse(response.graph, { ...request, graph_request: { mode: "none" } });
      const contextKeys = [...(localLore ? ['lore_save_review'] : mixed ? ['rules_context'] : nativePlay ? ['play_context'] : request.graph_request.mode === 'world' && !directGraphReply ? ['knowledge_context'] : []),
        ...(sourcePlay ? ['play_source_context'] : [])];
      if (!hasExactKeys(response, ['schema', 'client_thread_id', 'turn_id', 'surface', 'owner_scope', 'primary_work',
        'client_work_state_reported', 'graph', 'conversation', 'answer', ...contextKeys]) || response.schema !== expectedSchema) {
        throw new Error('The reply did not match the current surface response contract. Its recovery record was retained.');
      }
      if (mixed && (typeof response.conversation.conversation_id !== 'string'
        || !isRulesAnswerContext(response.rules_context, response.answer.text, request.owner_scope.world_id,
        base => request.primary_work.kind === 'build' ? isBuildKnowledgeContext(base, request.owner_scope.world_id)
          : isWorldPlayContextProjection(base, isWorldPlanGraphExecution, request as WorldPlayAgentTurnRequestV1),
        typeof response.conversation.conversation_id === 'string' ? { conversationId: response.conversation.conversation_id } : undefined,
        c => isRulesUnclaimedContext(c, request.owner_scope.world_id, request))
        || !await rulesAnswerDigestsBound(response.rules_context, response.answer.text ?? '')
        || response.answer.graph_grounded !== response.rules_context.accepted_binding.graph_used
        || response.answer.status !== 'ok' || response.answer.code !== null || response.answer.message !== null)) {
        throw new Error('The Rules reply did not match its accepted answer and sources.');
      }
      if (!["dmb_agent_turn_response_v1", "dmb_agent_turn_response_v2", "dmb_agent_play_graph_turn_response_v1", 'dmb_agent_rules_turn_response_v1', 'dmb_agent_play_source_turn_response_v1', 'dmb_agent_play_rules_turn_response_v1'].includes(response.schema)
        || response.client_thread_id !== request.client_thread_id || response.turn_id !== request.turn_id
        || response.surface.status !== "resolved" || response.surface.surface_id !== request.surface.surface_id || response.surface.instance_id !== request.surface.instance_id
        || response.conversation.client_thread_id !== request.client_thread_id || response.conversation.turn_id !== request.turn_id
        || response.owner_scope.status !== "resolved"
        || response.owner_scope.kind !== "world" || response.owner_scope.owner_id !== request.owner_scope.world_id
        || response.primary_work.status !== "resolved"
        || response.primary_work.kind !== request.primary_work.kind || response.primary_work.object_id !== request.primary_work.object_id
        || response.primary_work.expected_revision !== request.primary_work.expected_revision
        || response.primary_work.revision_used !== request.primary_work.expected_revision
        || response.client_work_state_reported !== request.client_work_state
        || !(nativePlay || localLore || pendingBuild || directGraphReply || matchesPlayGraphResponse(response.graph, request))) {
        throw new Error("The reply did not match the saved request. Check World history before continuing.");
      }
      if (request.primary_work.kind === "build" && request.graph_request.mode === "world" && !localLore && !directGraphReply) {
        const context = mixed ? response.rules_context.base_context : "knowledge_context" in response ? response.knowledge_context : undefined;
        const unclaimed = mixed ? response.rules_context.unclaimed_context : null;
        if(unclaimed) {
          if(!isRulesUnclaimedContext(unclaimed,request.owner_scope.world_id,request)
            ||!(isSharedBuildReceipt(unclaimed.receipt,request.owner_scope.world_id)||isBuildGraphReceipt(unclaimed.receipt,request.owner_scope.world_id))
            ||!await isReceiptDigestBound(unclaimed.receipt)||!buildReceiptMatchesRequest(unclaimed.receipt,request as WorldBuildAgentTurnRequestV1)
            ||!buildReceiptMatchesGraph(unclaimed.receipt,response.graph))throw new Error('The unclaimed reply did not match the saved Build source.');
        } else if(!isBuildKnowledgeContext(context,request.owner_scope.world_id)||!context.completion
          ||!await isReceiptDigestBound(context.receipt)||!buildReceiptMatchesRequest(context.receipt,request as WorldBuildAgentTurnRequestV1)
          ||!buildReceiptMatchesGraph(context.receipt,response.graph)
          ||!mixed&&(response.answer.text!==(context.completion.schema === 'dmb_build_graph_reference_completion_v1'
            ? graphReferenceReply(context.completion) : context.completion.schema === 'dmb_build_image_move_completion_v1'
              ? imageMoveReply(context.completion) : context.completion.schema === 'dmb_build_generated_image_completion_v1'
                ? generatedImageReply(context.completion) : context.completion.answer_segments.map(s=>s.text).join('\n'))
            ||response.answer.graph_grounded!==(context.completion.answer_context_status==='graph_grounded'||context.completion.answer_context_status==='graph_grounded_partial')
            ||response.answer.status!=='ok'||response.answer.code!==null||response.answer.message!==null)) {
          throw new Error('The reply did not match the saved Build source and World Graph. Check World history before continuing.');
        }
      }

      if (sourcePlay && (!('play_source_context' in response)
        || !isPlaySourceContext(response.play_source_context,request as WorldPlayAgentTurnRequestV1)
        || !await playSourceContextDigestBound(response.play_source_context)
        || response.answer.graph_grounded || (mixed && response.rules_context.accepted_binding.base_disposition !== 'absent'))) {
        throw new Error('The reply did not match the saved Run edition and scene. Its recovery record was retained.');
      }
      if (request.primary_work.kind === "run" && request.graph_request.mode === "world") {
        const candidate = mixed ? response.rules_context.base_context : "play_context" in response ? response.play_context : undefined;
        const context = isWorldPlayContextProjection(candidate, isWorldPlanGraphExecution, request as WorldPlayAgentTurnRequestV1) ? candidate : null;
        const unclaimed = mixed ? response.rules_context.unclaimed_context : null;
        const receipt = unclaimed?.receipt ?? context?.receipt;
        const settledGraph = context?.schema === 'dmb_agent_surface_native_context_response_v1'
          ? context.settled_world_graph : undefined;
        if (!(unclaimed ? isRulesUnclaimedContext(unclaimed, request.owner_scope.world_id, request)
            : context !== null)
          || !receipt || !await isReceiptDigestBound(receipt)
          || !(receipt.schema==='dmb_surface_native_context_receipt_v1'?sharedPlayGraphResponseMatches(receipt,response.graph,settledGraph)
            :matchesPlayGraphResponse(response.graph, request)&&'graph_authority' in receipt&&receipt.graph_authority.native_world_id===response.graph.world_id
              &&receipt.graph_authority.graph_revision===response.graph.revision_id)
          || (!mixed && response.answer.text !== context!.completion!.answer_segments.map(s => s.text).join("\n"))
          || response.answer.status !== 'ok' || response.answer.code !== null || response.answer.message !== null
          || response.answer.graph_grounded !== (context?.completion?.schema==='dmb_surface_native_completion_v1'
            ?['graph_grounded','graph_grounded_partial'].includes(context.completion.answer_context_status)
            :context?.completion?.answer_basis.includes('world_graph') ?? false)) {
          throw new Error("The reply did not match the saved Run edition, scene and World Graph. Its recovery record was retained.");
        }
      }
      const responseConversationId = response.conversation.conversation_id;
      if (timing && requestOwner.owns(token) && latestRef.current.mounted
        && replyTiming.current === timing && response.answer.status === "ok" && responseConversationId
        && (!originConversationId || responseConversationId === originConversationId)) {
        timing.conversationId = responseConversationId;
        timing.mark("reply-validated");
      }
      if(request.primary_work.kind==='build'){
        const completedContext=mixed?response.rules_context.base_context:'knowledge_context' in response?response.knowledge_context:undefined;
        const collaboration=isBuildKnowledgeContext(completedContext,request.owner_scope.world_id)&&completedContext.completion&&'collaboration' in completedContext.completion?completedContext.completion.collaboration:null;
        if(collaboration?.kind==='plan'){
          buildCompose.completePlanConstruction(request.turn_id);
          try{
            const fresh=await getWorldAgentConversationHistory(request.owner_scope.world_id,{includeTurnCorrelation:true});
            if(!isWorldConversationHistory(fresh)||!await areHistoryReceiptDigestsBound(fresh))throw new Error('The completed history could not be verified.');
            const key=await worldTurnIdempotencyKey(request.owner_scope.world_id,request.turn_id);
            const matches=fresh.turns.filter(turn=>'idempotency_key' in turn&&turn.idempotency_key===key);
            if(!key||matches.length!==1||!fresh.conversation_id||fresh.active_conversation_id!==fresh.conversation_id)throw new Error('The completed plan needs its original active conversation.');
            const retained=graphContextForTurn(matches[0])?.completion;
            await captureWorkPlan(request as WorldBuildAgentTurnRequestV1,matches[0],fresh.conversation_id,fresh.pointer_revision,key,response.answer.text??'',collaboration,
              retained&&'collaboration' in retained?retained.collaboration:null);
          }catch(reason){
            // Generation completed. Preserve history and require explicit placement; never resend it to acquire an anchor.
            if(requestOwner.owns(token)&&latestRef.current.mounted)setError(`Plan ready; choose its page position. ${reason instanceof Error?reason.message:String(reason)}`);
          }
        }
      }
      if (!requestOwner.owns(token) || !latestRef.current.mounted) return;
      keepPlayPreview = receivedPlayProse && response.answer.status === "ok";
      keepBuildPreviewUntilHistory = receivedBuildProse && response.answer.status === "ok";
      if (keepBuildPreviewUntilHistory) buildReplyAwaitingHistory.current = request.turn_id;
      // The history reconciler releases the saved request after publishing the matching answer.
      if (!keepBuildPreviewUntilHistory && await clearSavedPlayTurn(stored,true)) {
        sharedConversation?.setPendingTurn((current) => current?.turnId === request.turn_id ? null : current);
      }
      sharedConversation?.setHistoryRefreshNonce((current) => current + 1);
    } catch (reason) {
      if (!requestOwner.owns(token) || !latestRef.current.mounted) return;
      const terminalMatches = sharedConversation?.history && await confirmedReadOnlyTurn(sharedConversation.history, stored);
      if (!requestOwner.owns(token) || !latestRef.current.mounted) return;
      const buildTargetUnavailable = request.surface.surface_id === "build"
        && reason instanceof LiveApiError
        && (reason.code === "build_compose_target_unavailable" || reason.code === "build_contextual_placement_unresolved");
      const contextualQueryUnclear = request.surface.surface_id === "build"
        && reason instanceof LiveApiError && reason.code === "build_contextual_query_uncertain";
      if (terminalMatches && sharedConversation) {
        if (buildTargetUnavailable || contextualQueryUnclear) setError(reason.message);
        const clarifyQuery = contextualQueryUnclear || needsContextualQueryClarification(terminalMatches);
        const cleared = await clearSavedPlayTurn(stored, true,
          terminalMatches.lifecycle_status !== 'completed' && !clarifyQuery, clarifyQuery);
        if(!requestOwner.owns(token)||!latestRef.current.mounted)return;
        if(cleared)sharedConversation.setPendingTurn((current) => current?.turnId === request.turn_id ? null : current);

        return;
      }
      if (reason instanceof LiveApiError && (reason.code === "build_choice_unavailable" || contextualQueryUnclear)) {
        const cleared = await clearSavedPlayTurn(stored, true);
        if (!requestOwner.owns(token) || !latestRef.current.mounted) return;
        if (cleared) sharedConversation?.setPendingTurn(current => current?.turnId === request.turn_id ? null : current);
        setError(reason.message);
        sharedConversation?.setHistoryRefreshNonce(current => current + 1);
        return;
      }
      const attemptRejectedBeforeDispatch = reason instanceof LiveApiError
        && reason.code !== "local_graph_session_changed"
        && (["play_context_unavailable", "world_owner_unverified", "build_source_unavailable", "build_editor_context_changed", "reviewed_step_unavailable", "build_retry_unavailable"].includes(reason.code ?? "")
          || request.surface.surface_id==='play'&&reason.code==='authored_source_unavailable'
          || reason.status === 401 || reason.status === 403);
      // A rejection of this dispatch does not settle any other attempt with
      // the same saved identity. Another tab may already have sent it.
      const graphFailure = reason instanceof LiveApiError
        && ["graph_unavailable", "native_binding_invalid", "graph_revision_unavailable", "graph_read_failed"].includes(reason.code ?? "");
      const notice = attemptRejectedBeforeDispatch
        ? `${localOperatorCredentialFailure(reason, 'check the saved request') ?? (reason instanceof Error ? reason.message : 'This attempt was rejected.')} The saved request may have been sent earlier; check World history or keep it for later.`
        : buildTargetUnavailable ? reason.message : graphFailure
          ? `The World Graph could not be resolved for this message. ${reason.message} Check World history or explicitly retry the exact saved request; Graph context will remain required.`
        : `${reason instanceof Error ? reason.message : "The message outcome is unknown."} Check World history or explicitly retry the saved request with its original IDs.`;
      retrievalInterrupted = !replyDelivered;
      const checking = originConversationId !== null && retrievalInterrupted && !buildTargetUnavailable;
      if (checking) {
        const recovery = {stored, conversationId: originConversationId};
        setObservedReadOnlyRecoveries(current => [
          ...current.filter(item => item.stored.request.turn_id !== request.turn_id), recovery,
        ]);
      }
      if (timing && !checking) timing.failure = notice;
      uncertainPlayNoticeRef.current = checking || buildTargetUnavailable
        ? null : { turnId: request.turn_id, message: notice };
      setError(checking ? null : notice);
      sharedConversation?.setHistoryRefreshNonce((current) => current + 1);
    } finally {
      prosePaint?.close(keepBuildPreviewUntilHistory || keepPlayPreview);
      if (replyProseObserver.current?.token === token) replyProseObserver.current = null;
      if (observeProse && !keepBuildPreviewUntilHistory && !keepPlayPreview) {
        setReplyProse(current => current?.turnId !== request.turn_id ? current
          : previewSeenInViewport.current?.turnId === current.turnId ? {...current, text: ""} : null);
      }
      setPendingRetrieval(current => current?.turnId === request.turn_id
        ? retrievalInterrupted ? {...current, interrupted: true} : null : current);
      if (requestOwner.finish(token)) {
        if (request.primary_work.kind === "build") {
          buildCompose.finishConstruction((request as WorldBuildAgentTurnRequestV1).build_write_capability?.idempotency_key);
          buildCompose.refresh();
        }
      }
    }
    } finally {
      requestOwner.finish(token);
    }
  }

  async function retryBuildTurn(turn:WorldAgentConversationHistoryTurn) {
    const retry=turn.retry_context;
    if(!retry)return;
    const tourDispatch=guidance?.captureScope()??null;
    if(!isBuild||!visible||!verifiedWorldId||!retry.eligible||composerBusy||requestRef.current||surfacePreparationRef.current
      ||pendingPlayTurn||pendingPlayLoadError||sharedConversation?.pendingTurn) return;
    const world=verifiedWorldId, conversation=historySnapshotRef.current?.conversation_id;
    if(!conversation||conversation!==retry.conversation_id||retry.world_id!==world)throw new Error('The original conversation is no longer active.');
    const originalHistory=historySnapshotRef.current, placementFence=buildPlacementFenceKey, placementEpoch=buildPlacementEpoch;
    const continueWithFreshPlacement=async()=>{
      if(latestRef.current.buildDocumentId!==turn.provenance.primary_work.object_id||!buildMode?.composeBridge)
        throw new Error('Open the page this request was made from, then retry. Its authoring target needs fresh page context. Nothing was sent.');
      const references=turn.authored_references??(retry.schema==='dmb_turn_retry_context_row_v2'?retry.authored_references:undefined);
      await submitPlay(undefined,false,turn.user_text,undefined,{context:retry,references});
    };
    if(retry.author_interaction==='select_passage'||retry.reference_image_id){
      await continueWithFreshPlacement();
      return;
    }
    let authoringRequired=false;
    const token=requestOwner.begin(requestOwnerId.current, scopeKey,world,'retained-discussion-retry');
    if(!token)return;
    let stored:StoredPendingPlayTurn|undefined;
    try {
      const original=await readDiscussionRetryInput(world,conversation,retry.turn_id,retry.revision);
      if(!latestRef.current.mounted||!surfaceVisibleRef.current||!latestRef.current.buildSurface||latestRef.current.verifiedWorldId!==world
        ||historySnapshotRef.current?.conversation_id!==conversation||historySnapshotRef.current?.active_conversation_id!==conversation
        ||historySnapshotRef.current?.pointer_revision!==original.pointer_revision)throw new Error('The conversation changed while preparing this retry. Nothing was sent.');
      const snapshot=original.snapshot;
      const request:WorldBuildAgentTurnRequestV1={
        schema:'dmb_agent_turn_request_v1',client_thread_id:crypto.randomUUID(),turn_id:crypto.randomUUID(),
        surface:{surface_id:'build',instance_id:original.surface_instance_id},owner_scope:{kind:'world',world_id:world},
        primary_work:{kind:'build',object_id:snapshot.document_id,expected_revision:snapshot.registry_revision,expected_content_sha256:snapshot.content_sha256},
        client_work_state:original.client_work_state,message:original.message,
        graph_request:{mode:'world',world_id:world,campaign_id:null,revision_pin:null,focus:{kind:'none',session_id:null,campaign_id:null}},graph_selection:null,
        build_draft_context:{snapshot,conversation_id:conversation,expected_pointer_revision:original.pointer_revision},
        retry_of:{turn_id:retry.turn_id,revision:retry.revision,retained_snapshot_sha256:original.snapshot_sha256},
        ...(original.authored_references?{build_authored_references:original.authored_references}:{}),
      };
      const storageKey=canonicalPendingKey(world, request.turn_id),serialized=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request});
      await withPendingTurnSlot(world,()=>{
        if(!requestOwner.owns(token)||!latestRef.current.mounted||!surfaceVisibleRef.current||!latestRef.current.buildSurface
          ||latestRef.current.verifiedWorldId!==world||latestRef.current.buildPlacementFenceKey!==placementFence
          ||latestRef.current.buildPlacementEpoch!==placementEpoch||!originalHistory||!historySnapshotRef.current
          ||!sameHistoryPointer(originalHistory,historySnapshotRef.current))throw new Error('The page or conversation changed. Nothing was sent.');
        if(readPendingPlayTurn(world)!==null)throw new Error('An earlier request still needs recovery.');
        assertSavedTurnIdentity({storageKey, serialized, request});
        saveConversationRequest(window.localStorage,storageKey,serialized);
      });
      if(!requestOwner.owns(token)||!latestRef.current.mounted||!surfaceVisibleRef.current
        ||latestRef.current.verifiedWorldId!==world||!originalHistory||!historySnapshotRef.current
        ||!sameHistoryPointer(originalHistory,historySnapshotRef.current))return;
      stored={storageKey,serialized,request};
      setPendingPlayTurn(stored);
      await dispatchSavedPlayTurn(stored,tourDispatch,undefined,token);
    } catch(reason) {
      if(reason instanceof LiveApiError&&reason.code==='build_authoring_retry_required')authoringRequired=true;
      else throw reason;
    } finally {
      requestOwner.finish(token);
    }
    // The ordinary persisted sender owns dispatch, outcome recovery and idempotency.
    // Retained discussion needs no current editor capture or write grant.
    if(authoringRequired){
      const current=historySnapshotRef.current;
      if(!latestRef.current.mounted||!surfaceVisibleRef.current||!latestRef.current.buildSurface
        ||latestRef.current.verifiedWorldId!==world||latestRef.current.buildPlacementFenceKey!==placementFence
        ||latestRef.current.buildPlacementEpoch!==placementEpoch||!originalHistory||!current||!sameHistoryPointer(originalHistory,current))
        throw new Error('The page or conversation changed while checking this retry. Nothing was sent.');
      await continueWithFreshPlacement();
    }
  }

  async function submitPlay(event?: Pick<FormEvent<HTMLFormElement>, "preventDefault"> & Partial<Pick<FormEvent<HTMLFormElement>, "nativeEvent">>, discussionOnly = false, questionOverride?: string, explicitRequest?: SurfaceConversationRequest,
    freshBuildRetry?:{context:TurnRetryContext;references:WorldBuildAgentTurnRequestV1['build_authored_references']}, retryQuestion?: TurnRetryContext,
    clarificationChoice?: WorldBuildAgentTurnRequestV1["clarification_choice"]) {
    event?.preventDefault();
    const sendStartedAt = event ? performance.now() : undefined;
    const tourDispatch=guidance?.captureScope()??null;
    if(newConversationRef.current || surfacePreparationRef.current&&!explicitRequest)return;
    if (questionOverride === undefined) setRetryPresentationOrigin(null);
    const admittedRun = playMode?.admittedRun;
    const source = buildMode?.savedSource;
    const question = clarificationChoice ? questionOverride ?? "" : (questionOverride ?? composerMessage).trim();
    const ruling = !isBuild && isSceneRulingSubmit(event);
    if (ruling && (playEditMode || guestBuildActive())) return;
    const message = ruling && question ? sceneRulingRequest(question) : question;
    const directGraphCommand = isBuild && !guestBuildActive() && isDirectGraphCommand(message);
    const composerGenerationAtSubmit = composerEditGenerationRef.current;
    if (!isBuild && playMode && playEditMode && questionOverride === undefined) {
      if(composerReferences.length){setError('Selected sources are available for Play questions. Switch to Ask before sending them. Nothing was sent.');return;}
      if (!visible || !admittedRun || admittedRun.worldId !== verifiedWorldId || !message
        || sending || playCompose.busy || requestRef.current || sharedConversation?.pendingTurn || pendingPlayTurn) return;
      const token = requestOwner.begin(requestOwnerId.current, scopeKey, requestFenceKey, "play-scene-edit");
      if (!token) return;
      try {
        if (await playCompose.submit(message) && requestOwner.owns(token)
          && latestRef.current.mounted && latestRef.current.verifiedWorldId === admittedRun.worldId
          && latestRef.current.playRunFence === JSON.stringify(admittedRun)
          && composerEditGenerationRef.current === composerGenerationAtSubmit)
          setComposerMessage(current => current === message ? "" : current);
      } finally {
        requestOwner.finish(token);
      }
      return;
    }
    if (isBuild) {
      const guestBuild = guestBuildActive() && import.meta.env.VITE_HOSTED_GUEST_BUILD_BUDDY === '1';
      const guestBuildDiscussion = guestBuild && import.meta.env.VITE_HOSTED_GUEST_BUILD_PROPOSALS !== '1';
      if (guestBuild && !useWorldGraphForAsk) {
        setError('Enable World context before asking Buddy about this page.');
        return;
      }
      if (guestBuild && (source?.dirty || (!retryQuestion && composerReferences.length) || explicitRequest || freshBuildRetry)) {
        setError('Save the page and remove selected references before asking Buddy.');
        return;
      }
      if (!visible || !source || source.worldId !== verifiedWorldId || !historySnapshotRef.current
        || historyLoading || historyError || !message || sending
        || requestRef.current || sharedConversation?.pendingTurn
        || pendingPlayTurn || pendingPlayLoadError) return;
      if (retryQuestion && (!useWorldGraphForAsk || !buildMode?.composeBridge))
        throw new Error('Open an editable Build page with World context to retry this question.');
      if(freshBuildRetry&&(!useWorldGraphForAsk||!questionOverride||!freshBuildRetry.context.eligible
        ||freshBuildRetry.context.world_id!==source.worldId||freshBuildRetry.context.conversation_id!==historySnapshotRef.current.conversation_id
        ||historySnapshotRef.current.active_conversation_id!==freshBuildRetry.context.conversation_id))
        throw new Error('The original authoring request is no longer active or World context is unavailable. Nothing was sent.');
      if (discussionOnly && !visibleBuildPlacementFailure) return;
      if(explicitRequest?.reviewedStep&&!useWorldGraphForAsk)throw new Error('Enable World context, then resume this step from its saved plan. Nothing was sent.');
      if(!clarificationChoice&&!retryQuestion&&!explicitRequest&&!freshBuildRetry&&!composerReferencesReady){setError('The local reference selection needs recovery; no request was sent.');return;}
      const referenceInput=retryQuestion||clarificationChoice?undefined:freshBuildRetry?freshBuildRetry.references:explicitRequest?explicitRequest.authoredReferences
        :composerReferences.length?authoredReferences(composerReferences):undefined;
      if(referenceInput&&!useWorldGraphForAsk){setError('Enable World context to read the selected references. Nothing was sent.');return;}
      const referenceDraftAtSubmit=composerReferenceState.draft;
      const request: WorldBuildAgentTurnRequestV1 = {
        ...(referenceInput?{build_authored_references:referenceInput}:{}),
        ...(clarificationChoice ? {clarification_choice: clarificationChoice} : {}),
        ...(explicitRequest?.reviewedStep?{reviewed_step:explicitRequest.reviewedStep}:{}),
        ...(retryQuestion ? {retry_of:{turn_id:retryQuestion.turn_id,revision:retryQuestion.revision,question_only:true,answer_in_conversation:true}} : {}),
        ...(freshBuildRetry?{retry_of:{turn_id:freshBuildRetry.context.turn_id,revision:freshBuildRetry.context.revision}}:{}),
        schema: "dmb_agent_turn_request_v1", client_thread_id: explicitRequest?.clientThreadId ?? crypto.randomUUID(), turn_id: explicitRequest?.turnId ?? crypto.randomUUID(),
        surface: { surface_id: "build", instance_id: source.surfaceInstanceId },
        owner_scope: { kind: "world", world_id: source.worldId },
        primary_work: { kind: "build", object_id: source.documentId, expected_revision: source.revision, expected_content_sha256: source.contentSha256 },
        client_work_state: source.dirty ? "saved_dirty" : "saved_clean",
        graph_request: useWorldGraphForAsk && (!directGraphCommand || retryQuestion || freshBuildRetry) ? { mode: "world", world_id: source.worldId, campaign_id: null, revision_pin: null,
          focus: { kind: "none", session_id: null, campaign_id: null } } : { mode: "none" }, graph_selection: null, message,
      };
      const token = requestOwner.begin(requestOwnerId.current, scopeKey, requestFenceKey, "build-turn-preparation");
      if (!token) return;
      try {
      const timing = sendStartedAt === undefined ? null : new BrowserReplyTiming("build", scopeKey, request.turn_id, sendStartedAt);
      if (timing) captureReplyFollowOrigin(request.turn_id, "build");
      let buildStorageGuard=()=>latestRef.current.mounted&&surfaceVisibleRef.current
        &&latestRef.current.verifiedWorldId===source.worldId&&latestRef.current.buildDocumentId===source.documentId;
      if (useWorldGraphForAsk && buildMode?.composeBridge && (!directGraphCommand || retryQuestion || freshBuildRetry)) {
        const placementFence = buildPlacementFenceKey;
        const epoch = buildPlacementEpoch;
        const bridge = buildMode.composeBridge;
        const generation = composerEditGenerationRef.current;
        let expectedPlacementFence=placementFence;
        let initializedConversation=false;
        try {
          const workingContextReady = timing?.startSendWork("working-context");
          const prepared=await buildCompose.prepareHarnessTurn(request.turn_id,directGraphCommand||!!retryQuestion||guestBuildDiscussion||discussionOnly||explicitRequest?.reviewedKind==='discuss',
            freshBuildRetry?.context.author_interaction==='select_passage',!!freshBuildRetry?.context.reference_image_id,
            freshBuildRetry?.context.reference_image_id, !retryQuestion && !explicitRequest && !freshBuildRetry,
            !clarificationChoice && !retryQuestion && !guestBuild && !explicitRequest && !freshBuildRetry && !discussionOnly && !source.dirty);
          if(prepared.placementError){
            if(latestRef.current.mounted&&latestRef.current.buildPlacementFenceKey===placementFence
              &&latestRef.current.buildPlacementEpoch===epoch&&latestRef.current.buildPlacementBridge===bridge
              &&(questionOverride!==undefined||composerEditGenerationRef.current===generation)){
              if(questionOverride!==undefined)throw new Error(prepared.placementError);
              setBuildPlacementFailure({fenceKey:placementFence,epoch,message,generation,bridge,reason:prepared.placementError});
            }
            return;
          }
          if(!prepared.draftContext||!prepared.history)throw new Error('The current working draft could not be prepared.');
          initializedConversation=!!prepared.initializedConversation;
          request.build_draft_context=prepared.draftContext;
          if(prepared.capability)request.build_write_capability=prepared.capability;
          if(prepared.imageMoveCapture)request.build_image_move_capture=prepared.imageMoveCapture;
          expectedPlacementFence=JSON.stringify([scopeKey,source,prepared.history.conversation_id,
            prepared.history.active_conversation_id,prepared.history.conversation_state,prepared.history.pointer_revision,useWorldGraphForAsk]);
          workingContextReady?.();
        } catch (reason) {
          if(latestRef.current.mounted&&latestRef.current.buildPlacementBridge===bridge){
            if(questionOverride!==undefined)throw reason instanceof Error?reason:new Error('The page could not be prepared.');
            setError(reason instanceof Error?reason.message:'The page could not be prepared.');
          }
          return;
        }
        buildStorageGuard=()=>latestRef.current.mounted&&surfaceVisibleRef.current
          &&latestRef.current.verifiedWorldId===source.worldId&&latestRef.current.buildDocumentId===source.documentId
          &&[placementFence,expectedPlacementFence].includes(latestRef.current.buildPlacementFenceKey)
          &&(latestRef.current.buildPlacementEpoch===epoch
            ||initializedConversation&&latestRef.current.buildPlacementEpoch===epoch+1&&latestRef.current.buildPlacementFenceKey===expectedPlacementFence)
          &&latestRef.current.buildPlacementBridge===bridge
          &&historySnapshotRef.current?.conversation_id===request.build_draft_context?.conversation_id
          &&historySnapshotRef.current?.pointer_revision===request.build_draft_context?.expected_pointer_revision
          &&(questionOverride!==undefined||composerEditGenerationRef.current===generation);
        if (!latestRef.current.mounted
          || ![placementFence,expectedPlacementFence].includes(latestRef.current.buildPlacementFenceKey)
          || (latestRef.current.buildPlacementEpoch!==epoch
            && !(initializedConversation&&latestRef.current.buildPlacementEpoch===epoch+1&&latestRef.current.buildPlacementFenceKey===expectedPlacementFence))
          || latestRef.current.buildPlacementBridge !== bridge
          || historySnapshotRef.current?.conversation_id!==request.build_draft_context?.conversation_id
          || historySnapshotRef.current?.pointer_revision!==request.build_draft_context?.expected_pointer_revision
          || (questionOverride === undefined && composerEditGenerationRef.current !== generation)) {
          // Keep the fence closed, but make an explicit retry's same-page retirement visible.
          if(questionOverride!==undefined&&latestRef.current.mounted&&surfaceVisibleRef.current
            &&latestRef.current.verifiedWorldId===source.worldId&&latestRef.current.buildDocumentId===source.documentId)
            throw new Error('The page or conversation changed while preparing this retry. Nothing was sent. Retry again to use the current page.');
          return;
        }
      }
      if(explicitRequest&&!ownsSurfaceConversationRequest(explicitRequest))return;
      setBuildPlacementFailure(null);
      replyTiming.current = timing;
      const recoverySaved = timing?.startSendWork("recovery-envelope");
      const storageKey = canonicalPendingKey(source.worldId, request.turn_id);
      const originConversationId = historySnapshotRef.current?.conversation_id ?? undefined;
      const serialized = JSON.stringify({ schema: "dmb_world_play_pending_turn_v1", request,
        replySend: timing?.sendCheckpoint(), originConversationId });
      try {
        await withPendingTurnSlot(source.worldId,()=>{
          if(!requestOwner.owns(token) || !buildStorageGuard() || newConversationRef.current)throw new Error('The page or conversation changed. Nothing was sent.');
          if(pendingTurnEntries(window.localStorage,source.worldId).length)throw new Error("An earlier request still needs recovery.");
          assertSavedTurnIdentity({storageKey,serialized,request});
          saveConversationRequest(window.localStorage,storageKey,serialized);

        });
      } catch (reason) {
        if(latestRef.current.mounted&&latestRef.current.verifiedWorldId===source.worldId&&latestRef.current.buildDocumentId===source.documentId){
          try {
            if(window.localStorage.getItem(storageKey)===serialized){
              setPendingPlayTurn({storageKey,serialized,request});
              sharedConversation?.setPendingTurn({surface:'build',turnId:request.turn_id});
            }
          } catch {setPendingPlayLoadError('The saved request needs inspection. Its bytes were retained.');}
          const notice = String(reason);
          if (timing) timing.failure = notice;
          setError(notice);
        }
        return;
      }
      recoverySaved?.();
      if(!requestOwner.owns(token) || !buildStorageGuard() || newConversationRef.current)return;

      if(explicitRequest)acceptSurfaceConversationRequest(explicitRequest.id);
      const stored = { storageKey, serialized, request, originConversationId };
      setPendingPlayTurn(stored);
      if(!explicitRequest&&questionOverride===undefined&&composerEditGenerationRef.current===composerGenerationAtSubmit){
        if(referenceWorld&&referencePage&&referenceDraftAtSubmit&&referenceInput){
          try{const draft=writeComposerReferences(sessionStorage,referenceWorld,referencePage,referenceDraftAtSubmit.serialized,[],request.turn_id);setComposerReferenceState({key:referenceScopeKey,draft,error:null});}
          catch(reason){setError(String(reason));}
        }
        setComposerMessage(current => current.trim() === message ? "" : current);
      }
      await dispatchSavedPlayTurn(stored,tourDispatch,sendStartedAt,token);
      } finally {
        requestOwner.finish(token);
      }
      return;
    }

    if (guestBuildActive() && import.meta.env.VITE_HOSTED_GUEST_PLAY_BUDDY === '1'
      && (!useWorldGraphForAsk || composerReferences.length)) {
      setError(!useWorldGraphForAsk
        ? 'Enable World context before asking Buddy about this session.'
        : 'Remove selected references before asking Buddy about this session.');
      return;
    }
    if (!visible || !isReadOnly || !admittedRun || admittedRun.worldId !== verifiedWorldId
      || !historySnapshotRef.current || historyLoading || historyError || !message
      || sending || requestRef.current || sharedConversation?.pendingTurn || pendingPlayTurn || pendingPlayLoadError) return;
    if (!admittedRun.beatId || !admittedRun.contentBasis) {
      setError("Select a saved Run edition and scene before asking Buddy.");
      return;
    }
    if(!composerReferencesReady){setError('The local reference selection needs recovery; no request was sent.');return;}
    const referenceInput=composerReferences.length?authoredReferences(composerReferences):undefined;
    if(referenceInput&&!useWorldGraphForAsk){
      setError('Enable World context to include references in this Play request. Nothing was sent.');return;
    }
    const referenceDraftAtSubmit=composerReferenceState.draft;
    const request: WorldPlayAgentTurnRequestV1 = {
      ...(referenceInput?{authored_references:referenceInput}:{}),
      schema: "dmb_agent_turn_request_v1",
      client_thread_id: crypto.randomUUID(),
      turn_id: crypto.randomUUID(),
      surface: { surface_id: "play", instance_id: admittedRun.surfaceInstanceId },
      owner_scope: { kind: "world", world_id: admittedRun.worldId },
      primary_work: { kind: "run", object_id: admittedRun.runId, expected_revision: admittedRun.runRevision,
        play_content_basis: admittedRun.contentBasis },
      play_target: { beat_id: admittedRun.beatId, scene_id: admittedRun.sceneId, marker_grammar_version: "v2",
        ...(admittedRun.inspectedSceneId ? { inspected_scene_id: admittedRun.inspectedSceneId } : {}) },
      client_work_state: "saved_clean",
      graph_request: useWorldGraphForAsk ? { mode: "world", world_id: admittedRun.worldId, campaign_id: null,
        revision_pin: null, focus: { kind: "none", session_id: null, campaign_id: null } } : {mode:"none"},
      graph_selection: null,
      message,
    };
    const token = requestOwner.begin(requestOwnerId.current, scopeKey, requestFenceKey, "play-turn-preparation");
    if (!token) return;
    try {
    const playRunFence = JSON.stringify(admittedRun);
    const timing = sendStartedAt === undefined ? null : new BrowserReplyTiming("play", scopeKey, request.turn_id, sendStartedAt);
    if (timing) captureReplyFollowOrigin(request.turn_id, "play");
    replyTiming.current = timing;
    const recoverySaved = timing?.startSendWork("recovery-envelope");
    const storageKey = canonicalPendingKey(admittedRun.worldId, request.turn_id);
    const originConversationId = historySnapshotRef.current?.conversation_id ?? undefined;
    const serialized = JSON.stringify({ schema: "dmb_world_play_pending_turn_v1", request,
      replySend: timing?.sendCheckpoint(), originConversationId });
    try {
      await withPendingTurnSlot(admittedRun.worldId,()=>{
        if(!requestOwner.owns(token) || newConversationRef.current || !latestRef.current.mounted||!surfaceVisibleRef.current||latestRef.current.buildSurface
          ||latestRef.current.verifiedWorldId!==admittedRun.worldId||latestRef.current.playRunFence!==playRunFence)throw new Error('The session changed. Nothing was sent.');
        if (readPendingPlayTurn(admittedRun.worldId) !== null) throw new Error("An earlier Play request still needs recovery.");
        assertSavedTurnIdentity({storageKey, serialized, request});
        saveConversationRequest(window.localStorage, storageKey, serialized);
      });
    } catch (reason) {
      if(latestRef.current.mounted&&latestRef.current.verifiedWorldId===admittedRun.worldId&&latestRef.current.playRunFence===playRunFence) {
        const notice = `The Play turn was not sent because its exact recovery request could not be saved. ${reason instanceof Error ? reason.message : "Browser storage is unavailable."}`;
        if (timing) timing.failure = notice;
        setError(notice);
      }
      return;
    }
    recoverySaved?.();
    if(!requestOwner.owns(token) || newConversationRef.current || !latestRef.current.mounted||!surfaceVisibleRef.current||latestRef.current.buildSurface
      ||latestRef.current.verifiedWorldId!==admittedRun.worldId||latestRef.current.playRunFence!==playRunFence)return;
    const stored = { storageKey, serialized, request, originConversationId };
    setPendingPlayTurn(stored);
    if(composerEditGenerationRef.current===composerGenerationAtSubmit){
      if(referenceWorld&&referencePage&&referenceDraftAtSubmit&&referenceInput){
        try{const draft=writeComposerReferences(sessionStorage,referenceWorld,referencePage,referenceDraftAtSubmit.serialized,[],request.turn_id,referenceSurface);setComposerReferenceState({key:referenceScopeKey,draft,error:null});}
        catch(reason){setError(String(reason));}
      }
      setComposerMessage((current) => current.trim() === question ? "" : current);
    }
    await dispatchSavedPlayTurn(stored,tourDispatch,sendStartedAt,token);
    } finally {
      requestOwner.finish(token);
    }
  }

  function submitWorkspace(event: FormEvent<HTMLFormElement>) {
    const findSourcePassage = isEvidenceSubmit(event, "source-passage");
    if (!isReadOnly && !worldOnly && (findSourcePassage || isSceneRulingSubmit(event))) {
      event.preventDefault();
      if (evidenceDisabled || guestBuildActive() || (findSourcePassage && !useWorldGraphForAsk)) return;
      setError(null);
      setEditError(null);
      void submit(event, "discuss", undefined, undefined, useWorldGraphForAsk ? "discuss" : undefined, findSourcePassage ? sceneSourcePassageRequest : sceneRulingRequest);
      return;
    }
    if (worldOnly || savedWorldQuestion) return submitWorldQuestion(event);
    if (unboundComposer && readWorkingTarget
        && usesLocalSavedEdit(readWorkingTarget, composerMessage, isBuild ? "build" : "plan")) {
      const basis = isBuild ? buildMode?.savedSource
        : planReady && documentId && revision ? {documentId, revision} : null;
      if (basis) return submitWorldQuestion(event, basis);
    }
    return isReadOnly ? submitReadOnlyComposer(event) : submitComposer(event);
  }

  async function submitWorldQuestion(event: FormEvent<HTMLFormElement>, basis?: {documentId:string;revision:number}) {
    event.preventDefault();
    const pointer = historySnapshotRef.current;
    const message = composerMessage.trim();
    if ((!worldOnly && !savedWorldQuestion && !basis) || sendDisabled || !visible || !account || !pointer || pointer.world_id !== verifiedWorldId
        || verifiedWorldId !== worldId || pointer.conversation_id !== pointer.active_conversation_id) return;
    const surface = isBuild ? "build" : "plan";
    const turn = crypto.randomUUID();
    const token = requestOwner.begin(requestOwnerId.current, scopeKey, requestFenceKey, "world-question");
    if (!token) return;
    const timing = new BrowserReplyTiming(surface, scopeKey, turn, performance.now());
    const conversation = pointer.conversation_id;
    timing.conversationId = conversation;
    replyTiming.current = timing;
    captureReplyFollowOrigin(turn, surface);
    const current = () => requestOwner.owns(token) && latestRef.current.mounted
      && latestRef.current.verifiedWorldId === worldId;
    const presenting = () => current() && surfaceVisibleRef.current && replyTiming.current === timing
      && historySnapshotRef.current?.conversation_id === conversation;
    const paint = createReplyProsePaintBuffer(delta => {
      if (presenting()) appendReplyProse(surface, scopeKey, conversation, turn, delta);
    });
    setError(null);
    setSubmittedMessage({id:turn,scopeKey,conversationId:conversation,pointerRevision:pointer.pointer_revision,
      message,kind:"discuss"});
    const originalGeneration = composerEditGenerationRef.current;
    const observer = observeReplyTransport(timing);
    let delivered = false;
    let dispatched = false;
    try {
      setConversationNotice(null);
      const draft = prepareDraftTurn(readWorkingTarget, message, account, worldId, surface, basis);
      if (!draft.apply && (basis || requestedChange(message) === "replace_selection")) {
        setError("Select a single passage or check the open page before trying again.");
        return;
      }
      const workingText = draft.content;
      timing.correlation = worldTurnIdempotencyKey(worldId, turn);
      timing.idempotencyKey = await timing.correlation;
      if (!current()) return;
      setSubmittedMessage(row => row?.id === turn ? {...row,idempotencyKey:timing.idempotencyKey} : row);
      recovery.clearInterruption();
      const result = await deliverWorldQuestion(account, {
        hasInstance:questionScope?.hasInstance,
        ...(workingText && {working_text: workingText}),
        schema:"dmb_agent_turn_request_v1", client_thread_id:turn, turn_id:turn,
        conversation_baseline:{expected_active_conversation_id:conversation,expected_pointer_revision:pointer.pointer_revision},
        // A discussion is bound to this turn. Local editor keys can exceed the transport limit.
        surface:{surface_id:surface,instance_id:turn},
        owner_scope:{kind:"world",world_id:worldId},primary_work:null,client_work_state:worldOnly ? "new_unsaved" : "none",
        graph_request:{mode:"world",world_id:worldId,campaign_id:null,revision_pin:null,
          focus:{kind:"none",session_id:null,campaign_id:null}},graph_selection:null,message,
      }, frames => {
        if (presenting()) setPendingRetrieval(row => ({scopeKey,conversationId:conversation,turnId:turn,surface,
          idempotencyKey:timing.idempotencyKey,frames:[...(row?.turnId === turn ? row.frames : []),...frames]}));
      }, event => {
        if (!presenting()) return;
        if (event.kind === "context_ready") timing.mark("context-ready");
        else paint.append(event);
      }, {...observer, onDispatch: () => {
        dispatched = true;
        observer?.onDispatch();
        if (current() && originalGeneration === composerEditGenerationRef.current)
          setComposerMessage(previous => previous === composerMessage ? "" : previous);
      }});
      delivered = true;
      if (!current()) return;
      timing.conversationId = result.conversationId;
      timing.mark("reply-validated");
      if (draft.apply && presenting()) {
        let applied = false;
        try {
          if ("proposal" in result && result.proposal) applied = draft.apply(result.proposal);
        } catch { /* Retain the delivered answer even if the editor rejects the insertion. */ }
        setConversationNotice(applied ? "Updated your draft. Undo in the editor."
          : "Your page was left unchanged. The reply is in chat.");
      }
      refreshWorldHistory();
    } catch {
      if (!current()) return;
      const outcome = await recovery.check();
      if (!current() || outcome?.status === "completed") return;
      // A peer can verify and retire the exact request before this tab loses
      // its stream. Missing local storage does not mean the POST failed.
      if (dispatched && outcome === null) {
        refreshWorldHistory();
        return;
      }
      if ((outcome === null || (outcome?.status === "failed" && outcome.request.turn_id === turn))
          && originalGeneration === composerEditGenerationRef.current)
        setComposerMessage(previous => previous || composerMessage);
      if (outcome === null) setError("Buddy couldn’t send your question. Your message was kept.");
    } finally {
      paint.close(delivered);
      setPendingRetrieval(row => row?.turnId === turn ? null : row);
      setSubmittedMessage(row => row?.id === turn ? null : row);
      requestOwner.finish(token);
    }
  }

  function submitReadOnlyComposer(event: FormEvent<HTMLFormElement>) {
    if (sendDisabled) { event.preventDefault(); return; }
    const accent = isBuild && composerReferencesReady && composerReferences.length === 0
      ? appearanceAccentRequest(composerMessage)
      : null;
    if (accent === null) {
      void submitPlay(event);
      return;
    }
    event.preventDefault();
    if (!visible || composerBusy) return;
    setAppearanceProposal(accent);
    setComposerMessage("");
  }

  function submitComposer(event: FormEvent<HTMLFormElement>) {
    if (sendDisabled) { event.preventDefault(); return; }
    const intent = detectedComposerIntent;
    setComposerIntent(intent);
    setError(null);
    setEditError(null);
    if (intent === "propose" && continuationOfActionId) void composeEdit(event, intent);
    else {
      const explicit = composerIntentCorrection?.message===composerMessage ? composerIntentCorrection.intent : null;
      const operation = explicit==='propose' ? 'write_current_page' : explicit==='discuss'&&useWorldGraphForAsk ? 'discuss' : undefined;
      void submit(event, "discuss", undefined, undefined, operation);
    }
  }

  async function readExactMessageTurn(snapshot: WorldAgentConversationHistoryResponse, row: WorldAgentConversationHistoryTurn,
    signal?: AbortSignal, observe?: ObserveHistoryStep) {
    const finishRead = observe?.("exact-receipt-read");
    let page: WorldAgentConversationHistoryResponse;
    try {
      page = await getWorldAgentConversationHistory(snapshot.world_id, {
        limit: 1, beforeSequence: row.sequence + 1, includeTurnCorrelation: true, signal,
        ...(observe ? {observe} : {}),
      });
    } finally { finishRead?.(); }
    const finishVerification = observe?.("exact-receipt-verification");
    try {
      if (!isWorldConversationHistory(page) || !await areHistoryReceiptDigestsBound(page))
        throw new Error('Reply details contained an invalid Graph-context receipt. The saved message and page suggestion were kept.');
      if (!sameHistoryPointer(snapshot, page) || page.turns.length !== 1 || !sameSavedMessage(page.turns[0], row))
        throw new Error('Reply details no longer match this saved message. Refresh the conversation before opening them again.');
      return page.turns[0];
    } finally { finishVerification?.(); }
  }
  const buildRetryKey = (turn: WorldAgentConversationHistoryTurn, revision: number | undefined,
    conversationId = history?.conversation_id) =>
    JSON.stringify([scopeKey, conversationId, turn.turn_id, turn.lifecycle_status, revision]);

  async function retrySavedMessage(row: WorldAgentConversationHistoryTurn, originalRequest?: "resume" | "selection") {
    const messages = messagesRef.current?.source;
    const snapshot = messagesRef.current?.history;
    const generation = historyGenerationRef.current, fence = askPresentationFenceKey;
    const placementEpoch = buildPlacementEpoch, placementFence = buildPlacementFenceKey;
    const index = snapshot?.turns.findIndex(item => sameSavedMessage(item, row));
    if ((!isBuild && isReadOnly) || !snapshot || index === undefined || index < 0)
      throw new Error('This saved question is no longer selected. Nothing was sent.');
    const full = await readExactMessageTurn(snapshot, row);
    const current = historySnapshotRef.current;
    if (!latestRef.current.mounted || !surfaceVisibleRef.current || generation !== historyGenerationRef.current
      || latestRef.current.buildSurface !== isBuild || (!isBuild && latestRef.current.presentationFenceKey !== fence)
      || (isBuild && latestRef.current.buildPlacementEpoch !== placementEpoch)
      || !current || !sameHistoryPointer(current, snapshot))
      throw new Error('The page or conversation changed while checking this question. Nothing was sent.');
    if (isBuild) {
      const savedRetry = full.retry_context;
      if (full.assistant_text || !['failed','interrupted'].includes(full.lifecycle_status)
        || full.provenance.surface_id !== 'build'
        || !savedRetry || (!savedRetry.eligible && (originalRequest || savedRetry.reason !== 'send_again'))) {
        const availability = originalRequest && !full.assistant_text && savedRetry?.reason === "send_again"
          ? "retry-only" : "unavailable";
        const availabilityKey = buildRetryKey(row, messages?.messages[index]?.revision, snapshot.conversation_id);
        setBuildRetryAvailability(previous => ({
          ...previous, [availabilityKey]: availability,
        }));
        return;
      }
      if (!originalRequest) {
        if (current.active_conversation_id !== snapshot.conversation_id)
          throw new Error('The conversation changed while checking this question. Nothing was sent.');
        let authoringRequired = false;
        if (savedRetry.eligible) {
          if (requestRef.current || surfacePreparationRef.current || pendingPlayTurn || sharedConversation?.pendingTurn)
            throw new Error('Another request is already being prepared. Nothing was sent.');
          const token = requestOwner.begin(requestOwnerId.current, scopeKey, snapshot.world_id, 'build-retry-probe');
          if (!token) throw new Error('Another request is already being prepared. Nothing was sent.');
          let probeOwned = false;
          try {
            await readDiscussionRetryInput(snapshot.world_id, snapshot.conversation_id!, savedRetry.turn_id, savedRetry.revision);
          } catch (reason) {
            if (reason instanceof LiveApiError && reason.status === 409 && reason.code === 'build_authoring_retry_required') authoringRequired = true;
            else throw reason;
          } finally {
            probeOwned = requestOwner.owns(token);
            if (probeOwned) requestOwner.finish(token);
          }
          const afterProbe = historySnapshotRef.current;
          if (!probeOwned || !latestRef.current.mounted || !surfaceVisibleRef.current || !latestRef.current.buildSurface
            || latestRef.current.verifiedWorldId !== snapshot.world_id || generation !== historyGenerationRef.current
            || latestRef.current.buildPlacementEpoch !== placementEpoch
            || latestRef.current.buildPlacementFenceKey !== placementFence || !afterProbe
            || !sameHistoryPointer(afterProbe, snapshot) || afterProbe.active_conversation_id !== snapshot.conversation_id)
            throw new Error('The page or conversation changed while checking this retry. Nothing was sent.');
        }
        if (authoringRequired) {
          const references = full.authored_references ?? (savedRetry.schema === 'dmb_turn_retry_context_row_v2' ? savedRetry.authored_references : null);
          if (row.authored_references && canonicalJson(row.authored_references) !== canonicalJson(references))
            throw new Error('The saved question references could not be verified. Refresh the conversation. Nothing was sent.');
          setRetryPresentationOrigin({scopeKey,turnId:full.turn_id});
          await retryBuildTurn(full);
          return;
        }
        setRetryPresentationOrigin({scopeKey,turnId:full.turn_id});
        await submitPlay(undefined, false, full.user_text, undefined, undefined, savedRetry);
        return;
      }
      if (originalRequest === "selection" && savedRetry.author_interaction !== 'select_passage')
        throw new Error('The saved request changed. Refresh the conversation before continuing.');
      const originalReferences = full.authored_references ?? (savedRetry.schema === 'dmb_turn_retry_context_row_v2' ? savedRetry.authored_references : null);
      if (row.authored_references && canonicalJson(row.authored_references) !== canonicalJson(originalReferences))
        throw new Error('The saved question references could not be verified. Refresh the conversation. Nothing was sent.');
      setRetryPresentationOrigin({scopeKey,turnId:full.turn_id});
      await retryBuildTurn(full);
      return;
    }
    if (full.assistant_text || !['failed','interrupted'].includes(full.lifecycle_status)
      || full.provenance.surface_id !== 'plan' || full.provenance.primary_work.object_id !== documentId)
      throw new Error('This saved question is no longer retryable from this Plan. Nothing was sent.');
    if (graphContextForTurn(full)?.receipt.assembled_input.assembler_version === 'reviewed_author_admission_v1')
      throw new Error('Use “Try step again” in the saved reviewed plan to retain this step’s action. Nothing was sent.');
    const references = full.authored_references ?? (full.retry_context?.schema === 'dmb_turn_retry_context_row_v2' ? full.retry_context.authored_references : null);
    if (canonicalJson(references ?? null) !== canonicalJson(row.authored_references ?? null)
      || references && references.schema !== 'dmb_authored_references_v2')
      throw new Error('The saved question references could not be verified. Refresh the conversation. Nothing was sent.');
    setRetryPresentationOrigin({scopeKey,turnId:full.turn_id});
    await submit({preventDefault:()=>undefined}, 'discuss', full.user_text,
      references?.schema === 'dmb_authored_references_v2' ? references : null, full.plan_requested_operation);
  }

  async function inspectSavedMessage(row: WorldAgentConversationHistoryTurn, signal: AbortSignal) {
    const snapshot = messagesRef.current?.history, generation = historyGenerationRef.current;
    if (!snapshot || !snapshot.turns.some(item => sameSavedMessage(item, row))) throw new Error('This message is no longer selected.');
    const full = await readExactMessageTurn(snapshot, row, signal);
    const current = historySnapshotRef.current;
    if (signal.aborted || generation !== historyGenerationRef.current || !current || !sameHistoryPointer(current, snapshot)) return;
    const next: WorldAgentConversationHistoryResponseV4 = { ...current, schema: 'dmb_agent_conversation_history_v4', turns: mergeHistoryTurns(current.turns.filter(item => item.turn_id !== row.turn_id), [full]) };
    historySnapshotRef.current = next; setHistory(next);
  }

  async function openLoreSaveReview(followup: WorldAgentConversationHistoryTurn) {
    const reference = followup.lore_save_review;
    const snapshot = historySnapshotRef.current;
    if (!reference || !snapshot || snapshot.active_conversation_id !== reference.conversation_id) return;
    const generation = historyGenerationRef.current;
    try {
      let original = snapshot.turns.find(row => row.turn_id === reference.turn_id);
      if (!original) {
        const row = messagesRef.current?.history.turns.find(item => item.turn_id === reference.turn_id);
        if (!row) throw new Error('The original lore review is outside the loaded conversation history.');
        await inspectSavedMessage(row, new AbortController().signal);
        original = historySnapshotRef.current?.turns.find(item => item.turn_id === reference.turn_id);
      }
      const review = original ? graphContextForTurn(original)?.completion : null;
      if (!original || original.sequence >= followup.sequence
        || original.provenance.primary_work.object_id !== followup.provenance.primary_work.object_id
        || !review || review.schema !== 'dmb_surface_native_completion_v1'
        || review.collaboration?.kind !== 'lore_page'
        || review.collaboration.destination.title !== reference.title
        || await textSha256(canonicalJson(review)) !== reference.review_sha256)
        throw new Error('The original lore review could not be verified.');
      const current = historySnapshotRef.current;
      if (!latestRef.current.mounted || generation !== historyGenerationRef.current
        || !current || !sameHistoryPointer(current, snapshot)) return;
      requestAnimationFrame(() => {
        const card = document.querySelector<HTMLElement>(`[data-turn-id="${CSS.escape(reference.turn_id)}"]`);
        card?.scrollIntoView?.({block: 'nearest'});
        card?.focus();
      });
    } catch (reason) {
      if (latestRef.current.mounted && generation === historyGenerationRef.current)
        setError(reason instanceof Error ? reason.message : 'The original lore review could not be opened.');
    }
  }

  async function loadOlderTurns() {
    const current = historySnapshotRef.current;
    if (!current || !current.next_before_sequence || olderLoading || historyLoading
      || (olderHistoryReadRef.current && !olderHistoryReadRef.current.signal.aborted)) return;
    const controller = new AbortController();
    olderHistoryReadRef.current = controller;
    const cursor = current.next_before_sequence;
    const generation = historyGenerationRef.current;
    setOlderLoading(true);
    setHistoryError(null);
    try {
      const light = await readActiveConversationMessages(current.world_id, cursor, controller.signal);
      const page = messagePresentation(light);
      const latest = historySnapshotRef.current;
      if (controller.signal.aborted || generation !== historyGenerationRef.current) return;
      const validPage = isWorldConversationHistory(page)
        && page.world_id === current.world_id
        && await areHistoryReceiptDigestsBound(page);
      if (controller.signal.aborted || generation !== historyGenerationRef.current) return;
      if (!validPage || !latest || !sameHistoryPointer(current, latest)
        || !sameHistoryPointer(latest, page)
        || page.world_id !== current.world_id) {
        setHistoryError("The World conversation pointer changed or the older page contained an invalid Graph-context receipt. The stale page was discarded.");
        setHistoryRefreshNonce((nonce) => nonce + 1);
        return;
      }
      const merged: WorldAgentConversationHistoryResponse = {
        ...latest,
        next_before_sequence: page.next_before_sequence,
      };
      const previous = messagesRef.current;
      if (!previous || !sameHistoryPointer(previous.history, page)) throw new Error('Message history changed during pagination.');
      const rows = new Map<string, { message: ActiveConversationMessages["messages"][number]; turn: typeof page.turns[number] }>();
      for (const { source, history } of [{ source: light, history: page }, previous]) {
        source.messages.forEach((message, index) => rows.set(message.turn_id, { message, turn: history.turns[index]! }));
      }
      const ordered = [...rows.values()].sort((a, b) => a.message.sequence - b.message.sequence);
      publishMessages({
        source: { ...light, messages: ordered.map(row => row.message) },
        history: { ...page, turns: ordered.map(row => row.turn) },
      });
      historySnapshotRef.current = merged;
      const viewport = presentationHosts?.messages?.parentElement ?? playMessagesHostRef.current?.parentElement;
      if (viewport) {
        olderPageScrollAnchorRef.current = {
          viewport,
          scrollTop: viewport.scrollTop,
          scrollHeight: viewport.scrollHeight,
        };
      }
      setHistory(merged);
    } catch (reason) {
      if (!controller.signal.aborted && generation === historyGenerationRef.current) {
        setHistoryError(localOperatorCredentialFailure(reason, "refresh World history")
          ?? (reason instanceof Error ? reason.message : "Could not load older World turns."));
      }
    } finally {
      if (olderHistoryReadRef.current === controller) olderHistoryReadRef.current = null;
      if (!controller.signal.aborted && generation === historyGenerationRef.current) setOlderLoading(false);
    }
  }


  function exportLegacyLocalHistory() {
    const thread = legacyThreadForDisplay;
    if (!thread) return;
    const preserved = legacyHistoryRef.current?.scopeKey === scopeKey
      && legacyHistoryRef.current.thread.threadId === thread.threadId
      ? legacyHistoryRef.current.rawBytes
      : null;
    let storedBytes = preserved;
    if (storedBytes === null) {
      try {
        storedBytes = window.localStorage.getItem(threadStorageKey(thread.campaignId, thread.threadId));
      } catch {
        storedBytes = null;
      }
    }
    const exportFile = new Blob([storedBytes ?? JSON.stringify(thread, null, 2)], {
      type: "application/json",
    });
    downloadBlob(exportFile, `world-plan-local-history-${encodeURIComponent(worldId)}-${encodeURIComponent(documentId ?? "plan")}.json`);
  }

  function historyTurnProvenanceLabel(turn: WorldAgentConversationHistoryTurnV1): string {
    const surface = turn.provenance.surface_id ?? "unknown surface";
    const work = turn.provenance.primary_work;
    if (work.object_id) {
      const revision = work.revision_n === null ? "" : ` · revision ${work.revision_n}`;
      return `Historical surface: ${surface} · ${work.kind ?? "work"} ${work.object_id}${revision}`;
    }
    return `Historical surface: ${surface} · no primary work identity`;
  }

  function graphContextStatusLabel(status: WorldPlanGraphAnswerContextStatusV1 | WorldBuildGraphAnswerStatus | WorldBuildSourceAnswerStatus | WorldPlayGraphCompletionV1["answer_context_status"] | import("../../api/types").SurfaceEvidenceCompletion["answer_context_status"] | "proposal_ready" | "image_preparation_ready" | "discussion"): string {
    switch (status) {
      case "discussion": return "Discussion; no factual source claims.";
      case "authored_grounded": return "Literal excerpts from frozen authored material.";
      case "authored_grounded_partial": return "Literal authored excerpts; coverage was incomplete.";
      case "insufficient_evidence": return "The supplied evidence did not establish the requested details.";
      case "creative_proposal": return "Hypothetical creative suggestion.";
      case "image_preparation_ready": return "Image prompt awaiting review; nothing generated or inserted.";
      case "proposal_ready": return "Authored page suggestion; review and placement are managed on the page.";
      case "source_grounded": return "Supported by opened source passages.";
      case "source_grounded_partial": return "Supported by opened source passages; coverage was incomplete.";
      case "source_insufficient_evidence": return "The opened sources did not support an answer.";
      case "graph_grounded":
        return "Grounded in World Graph evidence.";
      case "graph_grounded_partial":
        return "Partially grounded in World Graph evidence; coverage was incomplete.";
      case "play_only_insufficient_evidence": return "This answer uses the saved Run context; no sufficient World Graph evidence was available.";
      case "play_only_graph_unused": return "This answer uses the saved Run context; no World Graph claims were used.";
      case "source_only_insufficient_evidence": return "This answer uses the saved source; no sufficient World Graph evidence was available.";
      case "source_only_graph_unused": return "This answer uses the saved source; available Graph facts were not used.";
      case "plan_only_insufficient_evidence":
        return "No sufficient World Graph evidence was available; this answer uses the saved Plan context only.";
      case "plan_only_graph_unused":
        return "Graph context was available; no Graph claims were cited or used in the structured answer.";
    }
  }

  function replySourceLabel(status: WorldPlanGraphAnswerContextStatusV1 | WorldBuildGraphAnswerStatus | WorldBuildSourceAnswerStatus | WorldPlayGraphCompletionV1["answer_context_status"] | import("../../api/types").SurfaceEvidenceCompletion["answer_context_status"] | "proposal_ready" | "image_preparation_ready" | "discussion", surface: string | null): string | null {
    const work = surface === "build" ? "Source" : surface === "play" ? "Run" : "Plan";
    switch (status) {
      case "discussion": return null;
      case "authored_grounded": return "Quoted material";
      case "authored_grounded_partial": return null;
      case "insufficient_evidence": return "Needs more context";
      case "creative_proposal": return "Proposed idea";
      case "image_preparation_ready": return "Image direction";
      case "proposal_ready": return "Page proposal";
      case "source_grounded": return "Sources";
      case "source_grounded_partial": return "Sources · partial";
      case "source_insufficient_evidence": return "Needs more context";
      case "graph_grounded": return `World + ${work}`;
      case "graph_grounded_partial": return `World + ${work} · partial`;
      case "play_only_insufficient_evidence":
      case "play_only_graph_unused":
      case "source_only_insufficient_evidence":
      case "source_only_graph_unused":
      case "plan_only_insufficient_evidence":
      case "plan_only_graph_unused": return `${work} only`;
      default: return null;
    }
  }

  function graphExecutionGuidance(
    execution: WorldPlanGraphExecutionProjectionV1 | null,
    hasCompletion: boolean,
    terminalFailureConfirmed = false,
    terminalFailureRecorded = false,
  ): string {
    if (terminalFailureConfirmed) {
      return `Exact V3 World history records this turn as failed. ${confirmedFailureExecutionGuidance(execution)}`;
    }
    if (terminalFailureRecorded) {
      return `World history records this turn as failed. ${confirmedFailureExecutionGuidance(execution)}`;
    }
    const guidance = (() => {
      if (!execution) return "No execution recovery status was recorded. Refresh World history before taking another action.";
      if (execution.claimability === "completed") {
        return hasCompletion
          ? "The server recorded this Ask as complete. Its structured outcome is shown above; this turn will not be automatically resent."
          : "Execution history is inconsistent: claimability is completed, but no completion was recorded. Refresh World history before taking another action.";
      }
      if (["authorized", "sdk_entered", "response_received", "outcome_unknown"].includes(execution.authorization_state)) {
        const detail = execution.authorization_state === "authorized"
          ? "The server authorized this attempt."
          : execution.authorization_state === "sdk_entered"
            ? "The provider call was entered."
            : execution.authorization_state === "response_received"
              ? "The provider returned a response."
              : "The attempt outcome is unknown.";
        return `${detail} Refresh World history before taking another action; this turn will not be automatically resent.`;
      }
      if (execution.claimability === "safe_to_reclaim_without_dispatch"
        && ["none", "known_not_sent"].includes(execution.authorization_state)) {
        return "The server confirms provider dispatch did not begin. Submit a new Ask if you want another attempt; recovery will not repost this turn.";
      }
      if (execution.claimability === "explicit_new_attempt_required") {
        return "A new attempt requires a new Ask. This saved turn will not be automatically reposted.";
      }
      if (execution.authorization_state === "known_not_sent") {
        return "The server confirms the provider was not sent this request. Follow the execution state above and use a new Ask if another attempt is needed.";
      }
      return "The attempt may have been sent or its outcome is unknown. Refresh World history; this turn will not be automatically resent.";
    })();
    return guidance;
  }

  function confirmedFailureExecutionGuidance(execution: WorldPlanGraphExecutionProjectionV1 | null): string {
    const noDispatchPair = execution?.claimability === "safe_to_reclaim_without_dispatch"
      && ["none", "known_not_sent"].includes(execution.authorization_state);
    const explicitAttemptPair = execution?.claimability === "explicit_new_attempt_required"
      && execution.authorization_state === "known_not_sent";
    const blockedAttemptPair = execution?.claimability === "blocked_unknown_or_sent"
      && ["authorized", "sdk_entered", "response_received", "outcome_unknown"].includes(execution.authorization_state);

    if (!execution) return "The execution disposition was not recorded. The saved turn is not automatically reposted; this view offers no retry.";
    if (!noDispatchPair && !explicitAttemptPair && !blockedAttemptPair) {
      const claimabilityLabel: Record<WorldPlanGraphExecutionProjectionV1["claimability"], string> = {
        safe_to_reclaim_without_dispatch: "safe to reclaim without dispatch",
        explicit_new_attempt_required: "explicit new attempt required",
        blocked_unknown_or_sent: "blocked because it may have been sent",
        completed: "completed",
      };
      const authorizationLabel: Record<WorldPlanGraphExecutionProjectionV1["authorization_state"], string> = {
        none: "no authorization event",
        authorized: "authorization granted",
        sdk_entered: "provider call entered",
        response_received: "provider response received",
        known_not_sent: "request known not sent",
        outcome_unknown: "execution outcome unknown",
      };
      return `Execution projection conflicts: claimability is ${claimabilityLabel[execution.claimability]} while authorization state is ${authorizationLabel[execution.authorization_state]}. The saved turn is not automatically reposted; this view offers no retry.`;
    }

    const disposition = noDispatchPair
      ? "Execution disposition: provider dispatch did not begin."
      : explicitAttemptPair
        ? "Execution disposition requires a separate new Ask for any new attempt."
        : execution.authorization_state === "response_received"
          ? "The provider returned a response; no final Graph-context completion was recorded."
          : execution.authorization_state === "sdk_entered"
            ? "The provider call was entered; its final outcome was not recorded."
            : execution.authorization_state === "authorized"
              ? "The server authorized this attempt; later provider execution is not established."
              : "The provider execution outcome remains unknown.";
    return `${disposition} The saved turn is not automatically reposted; this view offers no retry.`;
  }

  function isPendingAskFailureConfirmed(item: StoredPendingAsk, historyTurnId?: string): boolean {
    return Boolean(item.envelope)
      && confirmedTerminalFailureAsks.some((classification) =>
        classification.storageKey === item.storageKey
        && classification.serialized === item.serialized
        && (historyTurnId === undefined || classification.historyTurnId === historyTurnId));
  }

  function isHistoryTurnFailureConfirmed(historyTurnId: string): boolean {
    return pendingAsks.some((item) => isPendingAskFailureConfirmed(item, historyTurnId));
  }

  function isWorldHistoryTurnFailed(historyTurnId: string): boolean {
    const page = historySnapshotRef.current;
    if (!page || page.world_id !== verifiedWorldId) return false;
    const matchingTurns = page.turns.filter((turn) => turn.turn_id === historyTurnId);
    return matchingTurns.length === 1 && matchingTurns[0]!.lifecycle_status === "failed";
  }

  function sourceReadMatchesAuthority(
    target: WorldPlanSourceOpenTargetV2,
    snapshot: WorldGraphSourceAnchorReadResponse["snapshot"],
  ): boolean {
    return snapshot !== null
      && snapshot.worldId === target.native_world_id
      && snapshot.campaignId === ""
      && snapshot.scopeMode === "world"
      && snapshot.revisionId === target.graph_revision
      && snapshot.admissibility === "gm"
      && snapshot.focus.kind === "none"
      && snapshot.focus.sessionId === null
      && (snapshot.focus.campaignId ?? null) === null;
  }

  async function openSourcePassage(turn: WorldAgentConversationHistoryTurn, target: WorldPlanSourceOpenTargetV2, more = false) {
    const page = historySnapshotRef.current;
    if (!page || page.world_id !== target.managed_world_id || page.world_id !== verifiedWorldId
      || page.conversation_state !== "active" || !page.conversation_id
      || !page.turns.some((item) => item.turn_id === turn.turn_id)) return;
    const conversationId = page.conversation_id;
    const targetId = target.kind === "evidence_anchor" ? target.anchor_id : target.context_anchor_id;
    const identity = { turnId: turn.turn_id, claimId: target.claim_id, targetId };
    const previous = more ? sourcePassage : null;
    if (more && (target.kind !== "related_recap_context" || !previous?.page?.nextContinuation
      || previous.turnId !== identity.turnId || previous.claimId !== identity.claimId || previous.targetId !== targetId
      || previous.loadingMore)) return;
    const epoch = ++sourceReadEpochRef.current;
    setSourcePassage(previous ? { ...previous, loadingMore: true } : { ...identity, status: "loading", content: null, message: null, partial: false });
    const stillCurrent = () => sourceReadEpochRef.current === epoch
      && historySnapshotRef.current?.world_id === target.managed_world_id
      && historySnapshotRef.current?.conversation_id === conversationId
      && historySnapshotRef.current?.turns.some((item) => {
        const context = graphContextForTurn(item);
        return item.turn_id === turn.turn_id && isRecord(context)
          && "source_open_targets" in context && Array.isArray(context.source_open_targets)
          && context.source_open_targets.some((current: unknown) => JSON.stringify(current) === JSON.stringify(target));
      });
    const focus = { kind: "none" as const, sessionId: null, campaignId: null };
    try {
      let content: string | null = null;
      let partial = false;
      let lines: { start: number; end: number } | undefined;
      let sourceName: string | null = null;
      let recapPage: WorldGraphRecapContextReadResponseV2 | undefined;
      if (target.kind === "evidence_anchor") {
        const result = await postWorldGraphSourceAnchorRead({
          schema: "dmb_world_graph_source_anchor_read_request_v1",
          worldId: target.native_world_id, campaignId: "", scopeMode: "world", focus,
          admissibility: "gm", revisionPin: target.graph_revision, anchorId: target.anchor_id,
        }, { worldId: target.managed_world_id, turnId: turn.turn_id, claimId: target.claim_id });
        if (result.schema === "dmb_world_graph_source_anchor_read_v1"
          && ["enough", "partial", "truncated"].includes(result.outcome)
          && sourceReadMatchesAuthority(target, result.snapshot)
          && result.anchorId === target.anchor_id
          && result.evidenceRefId === target.evidence_ref_id
          && result.sourceArtifactId === target.source_artifact_id
          && typeof result.content === "string" && result.content) {
          content = result.content;
          sourceName = typeof result.sourceName === "string" && result.sourceName.trim() ? result.sourceName : null;
          partial = result.truncated || result.outcome === "partial" || result.outcome === "truncated";
        }
      } else {
        const result: WorldGraphRecapContextReadResponseV2 = await postWorldGraphRecapContextReadV2({
          schema: "dmb_recap_context_read_request_v2",
          worldId: target.native_world_id, campaignId: "", scopeMode: "world", focus,
          admissibility: "gm", revisionPin: target.graph_revision, contextAnchorId: target.context_anchor_id,
          maxChars: 12000, continuation: previous?.page?.nextContinuation ?? null,
        }, { worldId: target.managed_world_id, turnId: turn.turn_id, claimId: target.claim_id });
        const descriptor = result.context;
        if (result.schema === "dmb_recap_context_read_v2"
          && ["enough", "truncated"].includes(result.outcome)
          && sourceReadMatchesAuthority(target, result.snapshot)
          && result.contextAnchorId === target.context_anchor_id
          && hasExactKeys(descriptor, ["contextAnchorId", "worldId", "campaignId", "graphRevisionId", "sourceArtifactId", "sourceRevisionId", "sourceUri", "contentSha256", "expectedSessionId", "canonicalHeading", "legacySessionHeading", "legacyRecapMarker", "selectorSchema", "selectorPolicy"])
          && descriptor?.contextAnchorId === target.context_anchor_id
          && descriptor.worldId === target.native_world_id
          && descriptor.campaignId === target.source_campaign_id
          && descriptor.graphRevisionId === target.graph_revision
          && descriptor.sourceArtifactId === target.source_artifact_id
          && descriptor.sourceRevisionId === target.source_revision_id
          && descriptor.sourceUri === target.source_uri
          && descriptor.contentSha256 === target.content_sha256
          && descriptor.expectedSessionId === target.expected_session_id
          && descriptor.canonicalHeading === target.canonical_heading
          && descriptor.legacySessionHeading === target.legacy_session_heading
          && descriptor.legacyRecapMarker === target.legacy_recap_marker
          && descriptor.selectorSchema === target.selector_schema
          && descriptor.selectorPolicy === target.selector_policy
          && result.mediaType === "text/markdown"
          && Number.isInteger(result.headingLine) && result.headingLine! >= 1
          && result.sessionHeadingLine === result.headingLine
          && Number.isInteger(result.lineStart) && Number.isInteger(result.lineEnd) && result.lineEnd! >= result.lineStart!
          && ((result.selectedForm === "canonical_h1" && result.recapMarkerLine === null && result.lineStart === result.headingLine! + 1)
            || (result.selectedForm === "legacy_h2" && Number.isInteger(result.recapMarkerLine) && result.recapMarkerLine! > result.headingLine! && result.lineStart === result.recapMarkerLine! + 1))
          && typeof result.sectionSha256 === "string" && /^[0-9a-f]{64}$/.test(result.sectionSha256)
          && result.truncated === (result.outcome === "truncated")
          && (result.truncated ? typeof result.nextContinuation === "string" && result.nextContinuation.startsWith("recap-page:v2:") && result.nextContinuation.length <= 256 : result.nextContinuation === null)
          && Number.isInteger(result.offsetChars) && result.offsetChars >= 0
          && (previous?.page ? result.offsetChars === previous.page.offsetChars + [...previous.page.content!].length
            && ["selectedForm", "sessionHeadingLine", "recapMarkerLine", "headingLine", "lineStart", "lineEnd", "sectionSha256"].every((key) => result[key as keyof typeof result] === previous.page![key as keyof typeof result])
            : result.offsetChars === 0)
          && typeof result.content === "string" && result.content && [...result.content].length <= 12000) {
          content = result.content;
          if (Number.isInteger(result.lineStart) && Number.isInteger(result.lineEnd) && result.lineStart! >= 1 && result.lineEnd! >= result.lineStart!) {
            lines = { start: result.lineStart!, end: result.lineEnd! };
          }
          partial = result.truncated;
          recapPage = result;
        }
      }
      if (!stillCurrent()) return;
      setSourcePassage(content
        ? { ...identity, status: "open", content: (previous?.content ?? "") + content, message: null, partial, lines, sourceName, page: recapPage, pages: (previous?.pages ?? 0) + 1, loadingMore: false }
        : { ...identity, status: "unavailable", content: null, message: "This pinned source passage is unavailable or did not match the saved citation.", partial: false });
    } catch {
      if (stillCurrent()) setSourcePassage({ ...identity, status: "unavailable", content: null, message: "The source reader could not open this pinned passage.", partial: false });
    }
  }

  async function openActionEvidence(action: WorldPlanActionProjection, target: WorldPlanSourceOpenTargetV2) {
    const actionKind = action.consultation?.result?.kind;
    const proposalGrounding = actionKind === "proposal"
      ? savedProposalGrounding(action, worldId, history?.conversation_id ?? null, history?.pointer_revision ?? null)
      : null;
    if (target.kind !== "evidence_anchor"
      || (actionKind !== "clarification" && !proposalGrounding)
      || !action.source_open_targets?.some((item) => JSON.stringify(item) === JSON.stringify(target))
      || !conversationActions.some((item) => item.action_id === action.action_id)
      || action.consultation?.receipt.origin_conversation_id !== history?.conversation_id
      || action.consultation?.receipt.origin_pointer_revision !== history?.pointer_revision
      || target.managed_world_id !== verifiedWorldId || !scopeMatches) return;
    const epoch = ++sourceReadEpochRef.current;
    const identity = { turnId: action.action_id, claimId: target.claim_id, targetId: target.anchor_id };
    setSourcePassage({ ...identity, status: "loading", content: null, message: null, partial: false });
    try {
      const result = await postWorldGraphSourceAnchorRead({
        schema: "dmb_world_graph_source_anchor_read_request_v1",
        worldId: target.native_world_id, campaignId: "", scopeMode: "world",
        focus: { kind: "none", sessionId: null, campaignId: null },
        admissibility: "gm", revisionPin: target.graph_revision, anchorId: target.anchor_id,
      }, { worldId: target.managed_world_id, actionId: action.action_id, claimId: target.claim_id });
      if (sourceReadEpochRef.current !== epoch || latestRef.current.verifiedWorldId !== target.managed_world_id
        || historySnapshotRef.current?.conversation_id !== action.consultation?.receipt.origin_conversation_id
        || historySnapshotRef.current?.pointer_revision !== action.consultation?.receipt.origin_pointer_revision
        || latestRef.current.documentId !== documentId || !latestRef.current.scopeMatches) return;
      const admitted = result.schema === "dmb_world_graph_source_anchor_read_v1"
        && ["enough", "partial", "truncated"].includes(result.outcome)
        && sourceReadMatchesAuthority(target, result.snapshot)
        && result.anchorId === target.anchor_id
        && result.evidenceRefId === target.evidence_ref_id
        && result.sourceArtifactId === target.source_artifact_id
        && typeof result.content === "string" && Boolean(result.content);
      setSourcePassage(admitted
        ? { ...identity, status: "open", content: result.content, message: null, partial: result.truncated || result.outcome !== "enough" }
        : { ...identity, status: "unavailable", content: null, message: "This pinned source did not match the saved citation.", partial: false });
    } catch {
      if (sourceReadEpochRef.current === epoch) setSourcePassage({
        ...identity, status: "unavailable", content: null,
        message: "The pinned source passage is unavailable.", partial: false,
      });
    }
  }

  const renderProposalGrounding = (grounding: SavedProposalGrounding | null) => (
    <section className="world-plan-agent-conversation__source-actions" aria-label="Supporting World facts">
      <h5>Supporting World facts</h5>
      {grounding ? <ActionPromptInspector worldId={grounding.action.basis.world_id} actionId={grounding.action.action_id} /> : null}
      {!grounding ? (
        <p className="world-plan-agent-conversation__context">Supporting World facts are not yet available for this proposal.</p>
      ) : grounding.claims.length === 0 ? (
        <p className="world-plan-agent-conversation__context">No supporting World facts are attached to this proposal.</p>
      ) : <ol>{grounding.claims.map((claim) => <li key={claim.claimId}>
        <p>{claim.text}</p>
        <p className="world-plan-agent-conversation__context">{claim.sourceOpened
          ? "Buddy read a source passage for this fact."
          : "Buddy used a Graph fact; it did not read the source passage."}</p>
        {claim.targets.length === 0 ? (
          <p className="world-plan-agent-conversation__context">No source passage can be opened for this fact.</p>
        ) : claim.targets.map((target, index) => target.kind === "evidence_anchor" ? (
          <div key={`${target.anchor_id}:${target.evidence_ref_id}`}>
            <button type="button" onClick={() => { void openActionEvidence(grounding.action, target); }}>
              {claim.targets.length > 1 ? `Open evidence ${index + 1}` : "Open evidence"}
            </button>
            {sourcePassage?.turnId === grounding.action.action_id
              && sourcePassage.claimId === claim.claimId && sourcePassage.targetId === target.anchor_id ? (
              <div>
                <button type="button" onClick={() => { sourceReadEpochRef.current += 1; setSourcePassage(null); }}>Close passage</button>
                {sourcePassage.status === "loading" ? <p role="status">Opening pinned source…</p> : null}
                {sourcePassage.status === "unavailable" ? <p role="alert">{sourcePassage.message}</p> : null}
                {sourcePassage.status === "open" ? <pre>{sourcePassage.content}</pre> : null}
                {sourcePassage.partial ? <p role="note">Partial passage. More source text may be available.</p> : null}
              </div>
            ) : null}
          </div>
        ) : null)}
      </li>)}</ol>}
    </section>
  );

  async function beginClarificationReply(action: WorldPlanActionProjection) {
    setContinuationOfActionId(null);
    proposalIntentRef.current = null;
    const receipt = action.consultation?.receipt;
    const anchor = action.selection_anchor;
    if (!editBridge || !anchor || !receipt || !documentId || !history
      || !scopeMatches || !planReady || saveInFlight
      || action.basis.world_id !== worldId
      || action.basis.document_id !== documentId
      || action.basis.object_revision !== revision
      || receipt.origin_conversation_id !== history.conversation_id
      || receipt.origin_pointer_revision !== history.pointer_revision
      || history.active_conversation_id !== history.conversation_id) {
      setEditError("The saved selection is no longer available here. Start a fresh edit.");
      return;
    }
    try {
      const captured = await editBridge.restoreSelection(anchor, receipt.draft_sha256, receipt.selected_text_sha256, {
        worldId: action.basis.world_id, documentId: action.basis.document_id,
        baseRevision: action.basis.object_revision, baseContentSha256: action.basis.content_sha256,
      }, () => historySnapshotRef.current?.conversation_id === receipt.origin_conversation_id
        && historySnapshotRef.current?.pointer_revision === receipt.origin_pointer_revision
        && historySnapshotRef.current?.active_conversation_id === receipt.origin_conversation_id);
      if (captured.request.world_id !== worldId || captured.request.document_id !== documentId
        || captured.request.base_revision !== revision
        || captured.request.base_content_sha256 !== action.basis.content_sha256
        || captured.request.target_kind !== "replace_selection"
        || JSON.stringify(captured.request.selection_anchor) !== JSON.stringify(anchor)
        || historySnapshotRef.current?.conversation_id !== receipt.origin_conversation_id
        || historySnapshotRef.current?.pointer_revision !== receipt.origin_pointer_revision) {
        throw new PlanEditGuardError("The saved Plan basis or World conversation changed. Start a fresh edit.");
      }
      setContinuationOfActionId(action.action_id);
      setComposerMessage("");
      setComposerIntent("propose");
      setEditError(null);
    } catch (reason) {
      setEditError(reason instanceof Error ? reason.message : "The saved selection could not be restored. Start a fresh edit.");
    }
  }

  const renderConsultedAction = (action: WorldPlanActionProjection) => {
    const result = action.consultation?.result;
    if (!result && ["failed", "indeterminate", "pending"].includes(action.status)
      && action.consultation?.receipt.origin_conversation_id === history?.conversation_id) {
      return <article key={action.action_id} data-plan-action-id={action.action_id}
        className="world-plan-agent-conversation__proposal-event">
        <p><strong>You</strong> {action.instruction}</p>
        <p>{action.status === "failed" ? "This Plan edit failed." : "This Plan edit has no confirmed completion."} No applicable proposal was saved.</p>
        <ActionTerminalDiagnostic worldId={action.basis.world_id} actionId={action.action_id} />
        <ActionPromptInspector worldId={action.basis.world_id} actionId={action.action_id} />
      </article>;
    }
    if (!result || !["clarification", "context_unavailable", "proposal"].includes(result.kind)
      || action.consultation?.receipt.origin_conversation_id !== history?.conversation_id
      || action.consultation?.receipt.origin_pointer_revision !== history?.pointer_revision) return null;
    const grounding = result.kind === "proposal"
      ? savedProposalGrounding(action, worldId, history?.conversation_id ?? null, history?.pointer_revision ?? null)
      : null;
    if (result.kind === "proposal" && (!grounding || currentReview?.admitted.response.action_id === action.action_id)) return null;
    const currentBasisAction = actionHistory.some((candidate) => candidate.action_id === action.action_id);
    const targets = action.source_open_targets?.filter((target) => target.kind === "evidence_anchor") ?? [];
    return <article key={action.action_id} className="world-plan-agent-conversation__proposal-event"
      data-plan-action-id={action.action_id}>
      {!currentBasisAction ? <p className="world-plan-agent-conversation__context">Earlier saved Plan edit · read only</p> : null}
      <div className="world-plan-agent-conversation__message world-plan-agent-conversation__message--user">
        <span className="world-plan-agent-conversation__speaker">You</span><p>{action.instruction}</p>
      </div>
      <div className="world-plan-agent-conversation__message world-plan-agent-conversation__message--assistant">
        <span className="world-plan-agent-conversation__speaker">Buddy</span>
        <WorldPlanAgentAnswer answer={result.message} />
        {result.kind === "proposal" ? renderProposalGrounding(grounding) : <ActionPromptInspector worldId={action.basis.world_id} actionId={action.action_id} />}
        {result.kind === "context_unavailable" ? <p role="note">World context is unavailable. No edit can be applied from this answer.</p> : null}
        {result.kind !== "proposal" ? targets.map((target) => <div key={`${target.claim_id}:${target.anchor_id}`}>
          <button type="button" onClick={() => { void openActionEvidence(action, target); }}>Open evidence</button>
          {sourcePassage?.turnId === action.action_id && sourcePassage.targetId === target.anchor_id ? (
            <div>
              <button type="button" onClick={() => { sourceReadEpochRef.current += 1; setSourcePassage(null); }}>Close passage</button>
              {sourcePassage.status === "loading" ? <p role="status">Opening pinned source…</p> : null}
              {sourcePassage.status === "unavailable" ? <p role="alert">{sourcePassage.message}</p> : null}
              {sourcePassage.status === "open" ? <pre>{sourcePassage.content}</pre> : null}
            </div>
          ) : null}
        </div>) : null}
        {result.kind === "clarification" && !action.selection_anchor
          ? <p role="note">This older clarification has no saved selection. Start a fresh edit to continue.</p>
          : null}
        {result.kind === "clarification" && action.selection_anchor ? <button type="button"
          disabled={composing || !editBridge || !scopeMatches || !currentBasisAction
            || action.consultation?.receipt.origin_pointer_revision !== history?.pointer_revision
            || history?.active_conversation_id !== history?.conversation_id
            || conversationActions.some((candidate) => candidate.consultation?.receipt.continuation?.continuation_of_action_id === action.action_id)}
          onClick={() => { void beginClarificationReply(action); }}>Reply about this edit</button> : null}
      </div>
    </article>;
  };

  function inlineSourceCitations(turn: WorldAgentConversationHistoryTurn): InlineAnswerCitation[] {
    const context = graphContextForTurn(turn);
    if (!context?.completion || !("source_open_targets" in context) || rulesContextForTurn(turn)) return [];
    const entries = context.completion.citation_map?.entries ?? [];
    let number = 0;
    return context.completion.answer_segments.flatMap((segment, segmentIndex) => {
      if (segment.kind !== "graph_claim") return [];
      const citation = entries.find(entry => entry.claim_id === segment.claim_id);
      const targets = context.source_open_targets?.filter(item => item.claim_id === segment.claim_id
        && item.kind === "evidence_anchor" && citation?.evidence_ref_ids.includes(item.evidence_ref_id)) ?? [];
      return targets.map(target => ({ segmentIndex, label: String(++number), title: sourceCitationTitle(target), onOpen: () => {
        setOpenedTraceTurns(current => ({...current, [`${verifiedWorldId}\u001f${turn.turn_id}`]: true}));
        const sources = document.getElementById(`buddy-evidence-${turn.turn_id}`);
        sources?.querySelector<HTMLButtonElement>('[role="tab"]')?.click();
        requestAnimationFrame(() => { if (sources?.isConnected) sources.scrollIntoView?.({block: 'nearest'}); });
        void openSourcePassage(turn, target);
      } }));
    });
  }

  function renderSourceActions(turn: WorldAgentConversationHistoryTurn) {
    const planContext = graphContextForTurn(turn);
    const savedEvidence = planContext?.schema === "dmb_build_graph_context_response_v1" && planContext.completion
      && verifiedWorldId && planContext.saved_source_sections?.length
      ? <BuildSavedSectionEvidence targets={planContext.saved_source_sections} basis={planContext.receipt.source_basis}
          sourceName={planContext.saved_source_name}
          segments={planContext.completion.answer_segments} worldId={verifiedWorldId} turnId={turn.turn_id} /> : null;
    if (planContext?.completion?.schema === 'dmb_surface_native_completion_v1') return null;
    if ((planContext?.completion?.schema === "dmb_build_intentional_response_completion_v1" || (planContext?.completion?.schema==="dmb_build_intentional_response_completion_v2"||planContext?.completion?.schema==="dmb_build_intentional_response_completion_v3")) || (planContext?.completion?.schema === "dmb_build_relationship_review_completion_v1" || (planContext?.completion?.schema==="dmb_build_relationship_review_completion_v2"||planContext?.completion?.schema==="dmb_build_relationship_review_completion_v3")) || planContext?.completion?.schema === "dmb_build_connected_page_review_completion_v1" || planContext?.completion?.schema === "dmb_build_collaboration_completion_v1" || planContext?.completion?.schema === "dmb_build_related_page_completion_v1" || planContext?.completion?.schema === "dmb_build_draft_context_completion_v1" || planContext?.completion?.schema === "dmb_build_graph_completion_v2" || planContext?.completion?.schema === "dmb_build_graph_completion_v3" || planContext?.completion?.schema === "dmb_surface_source_completion_v1" || planContext?.completion?.schema === "dmb_surface_evidence_completion_v1" || planContext?.completion?.schema === "dmb_surface_evidence_completion_v2" || (planContext?.completion?.schema === "dmb_surface_evidence_completion_v3" || (planContext?.completion?.schema === "dmb_surface_evidence_completion_v4" || (planContext?.completion?.schema === "dmb_surface_evidence_completion_v5" || (planContext?.completion?.schema === "dmb_surface_evidence_completion_v6"||planContext?.completion?.schema === "dmb_surface_evidence_completion_v7"))))) {
      return <section className="world-plan-agent-conversation__evidence-trail">
        <h4>Source information</h4>
        {verifiedWorldId
          ? <>{savedEvidence}<BuildSourcePassageEvidence completion={planContext.completion} worldId={verifiedWorldId} turnId={turn.turn_id} /></>
          : <p>Select the original World to open these source passages.</p>}
      </section>;
    }
    const playEvidence = turn.provenance.surface_id === "play" && verifiedWorldId
      ? <PlayAnswerEvidence provenance={turn.provenance} worldId={verifiedWorldId} turnId={turn.turn_id} /> : null;
    const targets = planContext && "source_open_targets" in planContext ? planContext.source_open_targets ?? [] : [];
    const claims = planContext?.completion?.answer_segments?.filter((segment) => segment.kind === "graph_claim") ?? [];
    const citations = planContext?.completion && "citation_map" in planContext.completion ? planContext.completion.citation_map?.entries ?? [] : [];
    const citationByClaim = new Map(citations.map((citation) => [citation.claim_id, citation]));
    const evidenceStatuses = planContext && "evidence_anchor_statuses" in planContext ? planContext.evidence_anchor_statuses ?? [] : [];
    const recapStatuses = planContext && "related_recap_context_statuses" in planContext ? planContext.related_recap_context_statuses ?? [] : [];
    const hasEvidence = targets.length > 0 || evidenceStatuses.length > 0 || recapStatuses.length > 0 || claims.length > 0;

    const evidenceCount = targets.filter((target) => target.kind === "evidence_anchor").length;
    const recapCount = targets.length - evidenceCount;
    const referenceCount = citations.reduce((count, citation) => count + citation.evidence_ref_ids.length, 0);
    const summary = !hasEvidence ? "Sources and prepared request" : [
      `${claims.length} ${claims.length === 1 ? "claim" : "claims"}`,
      `${referenceCount} cited Graph ${referenceCount === 1 ? "reference" : "references"}`,
      `${evidenceCount} Graph source ${evidenceCount === 1 ? "passage" : "passages"}`,
      ...(recapCount ? [`${recapCount} related recap ${recapCount === 1 ? "passage" : "passages"}`] : []),
    ].join(" · ");

    const renderTarget = (target: WorldPlanSourceOpenTargetV2) => {
      const targetId = target.kind === "evidence_anchor" ? target.anchor_id : target.context_anchor_id;
      const evidenceChoices = target.kind === "evidence_anchor"
        ? targets.filter((candidate) => candidate.kind === "evidence_anchor" && candidate.claim_id === target.claim_id)
        : [];
      const evidenceNumber = target.kind === "evidence_anchor"
        ? evidenceChoices.findIndex((candidate) => candidate.kind === "evidence_anchor" && candidate.anchor_id === target.anchor_id) + 1
        : 0;
      const heading = target.kind === "related_recap_context"
        ? target.canonical_heading.replace(/^#{1,6}\s*/, "") || `Session ${target.expected_session_id} recap`
        : "";
      const label = target.kind === "evidence_anchor"
        ? evidenceChoices.length > 1 ? `Evidence passage ${evidenceNumber}` : "Evidence passage"
        : heading;
      const relatedChoices = target.kind === "related_recap_context"
        ? targets.filter((candidate) => candidate.kind === "related_recap_context" && candidate.claim_id === target.claim_id).length
        : 0;
      const ariaLabel = target.kind === "evidence_anchor"
        ? evidenceChoices.length > 1 ? `Open evidence passage ${evidenceNumber}` : "Open evidence"
        : relatedChoices > 1
          ? `Open related recap context · ${heading}`
          : "Open related recap context";
      return <button key={`${target.kind}-${target.claim_id}-${targetId}`} type="button"
        className="world-plan-agent-conversation__source-choice"
        aria-label={ariaLabel} title={target.kind === "related_recap_context" ? target.source_uri : undefined}
        onClick={() => { void openSourcePassage(turn, target); }}>
        <span className="world-plan-agent-conversation__source-choice-kind">
          {target.kind === "evidence_anchor" ? "Graph evidence" : `Session ${target.expected_session_id} recap`}
        </span>
        <strong>{sourcePassage?.turnId === turn.turn_id && sourcePassage.targetId === targetId && sourcePassage.sourceName || target.source_name || label}</strong>
        <span>Read source passage <span aria-hidden="true">→</span></span>
      </button>;
    };

    return <section id={`buddy-evidence-${turn.turn_id}`} className="world-plan-agent-conversation__evidence-trail">
      <h4>Source information</h4><p>{summary}</p>
      <div className="world-plan-agent-conversation__evidence-trail-content">
        {savedEvidence}
        {playEvidence}
        {!hasEvidence && !savedEvidence && !playEvidence ? <p>No Graph citations were saved with this answer.</p> : null}
        {hasEvidence ? <div className="world-plan-agent-conversation__evidence-intro">
          Claims cited in this answer and the source passages you can inspect. The loaded World graph is a separate view.
        </div> : null}
        {claims.map((claim, index) => {
          const citation = citationByClaim.get(claim.claim_id);
          const claimTargets = targets.filter((target) => target.claim_id === claim.claim_id);
          const evidenceStatus = evidenceStatuses.find((row) => row.claim_id === claim.claim_id);
          const recapStatus = recapStatuses.find((row) => row.claim_id === claim.claim_id);
          const activeTarget = claimTargets.find((target) => sourcePassage?.turnId === turn.turn_id
            && sourcePassage.claimId === target.claim_id
            && sourcePassage.targetId === (target.kind === "evidence_anchor" ? target.anchor_id : target.context_anchor_id));
          const overflowTargets = claimTargets.slice(3);
          return <div key={`${turn.turn_id}-evidence-claim-${claim.claim_id}`} className="world-plan-agent-conversation__evidence-claim">
            <header className="world-plan-agent-conversation__evidence-claim-header">
              <span>{claims.length > 1 ? `Claim ${index + 1}` : "Evidence for this answer"}</span>
              {citation ? <span>{citation.target_kind === "relationship" ? "Graph relationship" : "Graph fact"}</span> : null}
            </header>
            {claims.length > 1 ? <blockquote>{claim.text}</blockquote> : null}
            {citation?.source_opened ? <p className="world-plan-agent-conversation__evidence-note">Buddy opened a source passage for this claim.</p> : null}
            {citation && claimTargets.length === 0 && evidenceStatus?.status !== "no_anchor" ? (
              <p className="world-plan-agent-conversation__evidence-note">{citation.evidence_ref_ids.length} Graph {citation.evidence_ref_ids.length === 1 ? "reference was" : "references were"} cited; no readable passage link was saved with this answer.</p>
            ) : null}
            {claimTargets.length > 0 ? <div className="world-plan-agent-conversation__source-choices">
              {claimTargets.slice(0, 3).map(renderTarget)}
              {overflowTargets.length ? <details className="world-plan-agent-conversation__source-more">
                <summary>Show {overflowTargets.length} more passage{overflowTargets.length === 1 ? "" : "s"}</summary>
                <div>{overflowTargets.map(renderTarget)}</div>
              </details> : null}
            </div> : null}
            {evidenceStatus?.status === "no_anchor" ? <p className="world-plan-agent-conversation__evidence-note">No readable Graph source passage is available for this claim.</p> : null}
            {evidenceStatus && ["partial", "overflow"].includes(evidenceStatus.status)
              ? <p className="world-plan-agent-conversation__evidence-note">Some Graph passages could not be shown. Available passages are listed above.</p> : null}
            {recapStatus?.status === "no_context" ? <p className="world-plan-agent-conversation__evidence-note">No related recap passage matched this claim.</p> : null}
            {recapStatus?.status === "metadata_unavailable" ? <p className="world-plan-agent-conversation__evidence-note">Related recap details could not be checked for this claim.</p> : null}
            {recapStatus && ["partial", "overflow"].includes(recapStatus.status)
              ? <p className="world-plan-agent-conversation__evidence-note">Some related recap passages could not be shown. Available passages are listed above.</p> : null}
            {activeTarget && sourcePassage ? <section className="world-plan-agent-conversation__source-reader">
              <header className="world-plan-agent-conversation__source-reader-header">
                <div><span className="world-plan-agent-conversation__source-reader-eyebrow">{activeTarget.kind === "evidence_anchor" ? "Graph evidence" : `Session ${activeTarget.expected_session_id} recap`}</span>
                  <BuddySourceProvenance target={activeTarget} name={activeTarget.source_name || (sourcePassage.status === "loading" ? "Opening source…" : sourcePassage.sourceName)}
                    lines={sourcePassage.lines ?? (sourcePassage.page ? { start: sourcePassage.page.lineStart!, end: sourcePassage.page.lineEnd! } : undefined)} /></div>
                <button type="button" onClick={() => { sourceReadEpochRef.current += 1; setSourcePassage(null); }} aria-label="Close passage" title="Close passage">×</button>
              </header>
              {sourcePassage.status === "loading" ? <p role="status">Opening pinned source…</p> : null}
              {sourcePassage.status === "unavailable" ? <p role="alert">{sourcePassage.message}</p> : null}
              {sourcePassage.status === "open" ? <div className="world-plan-agent-conversation__source-passage"
                role="region" aria-label={activeTarget.kind === "evidence_anchor" ? "Evidence passage" : "Related recap context passage"}>
                {sourcePassage.partial ? <p role="note">Partial passage. More source text may be available.</p> : null}
                {sourcePassage.content}
                {activeTarget.kind === "related_recap_context" && sourcePassage.page?.nextContinuation
                  ? <button type="button" disabled={sourcePassage.loadingMore} onClick={() => { void openSourcePassage(turn, activeTarget, true); }}>
                    {sourcePassage.loadingMore ? "Loading more…" : "Load more context"}
                  </button> : null}
              </div> : null}
            </section> : null}
          </div>;
        })}
      </div>
    </section>;
  }

  function renderGraphContextHistory(turn: WorldAgentConversationHistoryTurn) {
    const context = graphContextForTurn(turn);
    if (!context) return null;
    const { completion, execution } = context;
    const terminalFailureConfirmed = isHistoryTurnFailureConfirmed(turn.turn_id);
    const terminalFailureRecorded = isWorldHistoryTurnFailed(turn.turn_id);
    if (completion?.schema === 'dmb_build_graph_reference_completion_v1' || completion?.schema === 'dmb_build_image_move_completion_v1'
      || completion?.schema === 'dmb_build_generated_image_completion_v1') return null;
    const claims = completion?.answer_segments.filter((segment) => segment.kind === "graph_claim") ?? [];
    if (completion?.schema === 'dmb_surface_native_completion_v1' && turn.lifecycle_status === 'completed') return null;
    const citations = completion && "citation_map" in completion ? completion.citation_map?.entries ?? [] : [];
    const citationByClaim = new Map(citations.map((entry) => [entry.claim_id, entry]));
    return (
      <section className="world-plan-agent-conversation__graph-context" aria-label="World Graph evidence and recovery">
        <p><strong>Graph context:</strong> {completion
          ? graphContextStatusLabel(completion.answer_context_status)
          : terminalFailureRecorded
            ? "This World history turn failed; no final Graph-context completion was recorded."
            : "No final Graph-context completion has been recorded for this turn yet."}</p>
        {claims.map((claim, index) => {
          const citation = citationByClaim.get(claim.claim_id);
          if (!citation) return null;
          const count = citation.evidence_ref_ids.length;
          return (
            <div key={`${turn.turn_id}-graph-claim-${index}`} className="world-plan-agent-conversation__graph-citation">
              <p>
                <q>{claim.text}</q>
                <span> · World Graph {citation.target_kind} · Graph revision <code>{citation.graph_revision}</code> · {citation.source_opened ? "source passage read." : "source text not opened."}</span>
              </p>
              <details>
                <summary>{count} evidence reference{count === 1 ? "" : "s"}</summary>
                <ul>
                  {citation.evidence_ref_ids.map((referenceId) => <li key={referenceId}><code>{referenceId}</code></li>)}
                </ul>
              </details>
            </div>
          );
        })}
        <p className="world-plan-agent-conversation__context">
          {turn.lifecycle_status === "unconfirmed" ? confirmedFailureExecutionGuidance(execution)
            : turn.lifecycle_status === "checking" ? deliveryNotice(turn.lifecycle_status)
            : graphExecutionGuidance(execution, completion !== null, terminalFailureConfirmed, terminalFailureRecorded)}
        </p>
      </section>
    );
  }

  function historyTurnPlayableTargetLabel(turn: WorldAgentConversationHistoryTurnV1): string | null {
    const references = Array.isArray(turn.provenance.supporting_work)
      ? turn.provenance.supporting_work.filter((reference) => reference.kind === "dmb_plan_playable_target_v1")
      : [];
    if (references.length === 0) return null;
    if (references.length !== 1) return "Target receipt unavailable: duplicate Playable target references.";
    const reference = references[0];
    const primary = turn.provenance.primary_work;
    const id = reference.object_id;
    const targetKind = typeof id === "string" ? id.split(":", 1)[0] : "";
    const validIdentity = typeof id === "string"
      && ["scene", "beat", "choice", "option"].includes(targetKind)
      && id.startsWith(`${targetKind}:`)
      && /^(scene|beat|choice|option):[a-z0-9][a-z0-9._-]{0,127}$/.test(id)
      && reference.resolution === "resolved"
      && reference.revision !== null
      && ["v1", "v2"].includes(reference.revision)
      && reference.content_sha256 === null
      && reference.object_revision === null
      && reference.work_revision_id === null
      && reference.revision_n === null;
    const validBasis = primary.resolution === "resolved"
      && primary.kind === "plan"
      && typeof primary.object_id === "string"
      && Number.isSafeInteger(primary.object_revision)
      && typeof primary.work_revision_id === "string"
      && Number.isSafeInteger(primary.revision_n)
      && typeof primary.content_sha256 === "string"
      && /^[0-9a-f]{64}$/.test(primary.content_sha256);
    if (!validIdentity || !validBasis) {
      return "Target receipt unavailable: the stored target or exact committed Plan basis is malformed.";
    }
    return `Playable target: ${targetKind} ${id} · marker grammar ${reference.revision} · committed Plan ${primary.object_id}, object revision ${primary.object_revision}, WorkRevision ${primary.work_revision_id}, revision ${primary.revision_n}, SHA-256 ${primary.content_sha256}`;
  }

  function getLiveEditAgentBinding() {
    return {
      mounted: latestRef.current.mounted && latestRef.current.askVisible,
      verifiedWorldId: latestRef.current.verifiedWorldId,
      activeThreadId: latestRef.current.providerThreadId,
      scope: latestRef.current.scope,
    };
  }

  function isProposalRequestCurrent(
    token: symbol,
    fenceKey: string,
    providerThreadId: string | null,
  ) {
    return latestRef.current.mounted
      && latestRef.current.askVisible
      && latestRef.current.scopeMatches
      && latestRef.current.proposalFenceKey === fenceKey
      && latestRef.current.providerThreadId === providerThreadId
      && proposalRequestRef.current?.token === token;
  }

  async function refreshPlanSections() {
    if (!editBridge || !documentId || !scopeMatches || composing || sending || saveInFlight || editReviewRef.current) return;
    const token = Symbol("world-plan-section-scan");
    const fenceKey = proposalFenceKey;
    sectionOperationRef.current = token;
    sectionScanRef.current = null;
    setSectionTargets([]);
    setSelectedSectionTargetId("");
    setSectionTargetStatus({ kind: "status", message: "Reading safe headings from the mounted Plan…" });
    try {
      const captured = await editBridge.capture();
      if (!latestRef.current.mounted || sectionOperationRef.current !== token) return;
      if (latestRef.current.proposalFenceKey !== fenceKey) {
        setSectionTargetStatus({ kind: "error", message: "The Plan or editor selection changed while reading headings. Refresh the section list." });
        return;
      }
      const sections = editablePlanSections(captured.editor);
      const targets = sections.targets.map((target) => ({
        ...target,
        unavailableReason: worldPlanSectionUnavailableReason(captured.editor, target),
      }));
      const availableCount = targets.filter((target) => !target.unavailableReason).length;
      const unavailableCount = targets.length - availableCount;
      sectionScanRef.current = { captured, worldId, documentId };
      setSectionTargets(targets);
      setSectionTargetStatus({
        kind: "status",
        message: sections.scoped
          ? targets.length
            ? `${availableCount} of ${targets.length} heading sections inside this scene are available.`
            : "No heading sections inside this scene. Select text in the scene to edit a passage."
          : targets.length
          ? `${availableCount} of ${targets.length} heading sections are available for proposals.${unavailableCount ? ` ${unavailableCount} section${unavailableCount === 1 ? " is" : "s are"} unavailable because their Markdown round-trip is not safe; unavailable sections are labeled in the list.` : ""} Text before the first heading stays outside the list; select it directly in the editor.`
          : "This safe Plan draft has no nonempty root-level headings. Select text or place a caret directly in the editor.",
      });
    } catch (reason) {
      if (!latestRef.current.mounted || sectionOperationRef.current !== token) return;
      setSectionTargetStatus({
        kind: "error",
        message: reason instanceof Error ? reason.message : "Could not read headings from this mounted Plan.",
      });
    } finally {
      if (sectionOperationRef.current === token) sectionOperationRef.current = null;
    }
  }

  async function refreshActionHistory() {
    if (!localOperator || !verifiedWorldId || !documentId || !scopeMatches) return;
    setActionHistoryError(null);
    try {
      const page = await getWorldPlanDocumentEditActions(verifiedWorldId, documentId);
      if (page.schema_version === "dmb_world_plan_action_projection_v1"
        && page.basis.world_id === verifiedWorldId && page.basis.document_id === documentId
        && page.basis.object_revision === revision
        && latestRef.current.verifiedWorldId === verifiedWorldId
        && latestRef.current.documentId === documentId
        && latestRef.current.revision === revision) {
        setActionHistory(page.actions);
      }
    } catch (reason) {
      if (latestRef.current.scopeMatches
        && latestRef.current.verifiedWorldId === verifiedWorldId
        && latestRef.current.documentId === documentId
        && latestRef.current.revision === revision) {
        setActionHistoryError(reason instanceof Error ? reason.message : "Could not load Plan edit action status.");
      }
    }
  }

  async function refreshConversationActions(conversationId: string, pointerRevision: number) {
    if (!localOperator || !verifiedWorldId || !scopeMatches) return;
    try {
      const page = await getWorldPlanConversationActions(verifiedWorldId, conversationId);
      if (page.schema_version === "dmb_world_plan_action_conversation_projection_v1"
        && page.world_id === verifiedWorldId && page.conversation_id === conversationId
        && historySnapshotRef.current?.conversation_id === conversationId
        && historySnapshotRef.current?.pointer_revision === pointerRevision) {
        setConversationActions(page.actions);
      }
    } catch (reason) {
      if (historySnapshotRef.current?.conversation_id === conversationId
        && historySnapshotRef.current?.pointer_revision === pointerRevision) {
        setConversationActionsError(reason instanceof Error ? reason.message : "Could not refresh World edit dialogue.");
      }
    }
  }

  async function selectPlanSection(sectionId: string) {
    setSelectedSectionTargetId(sectionId);
    if (!sectionId) {
      setSectionTargetStatus(null);
      return;
    }
    const scan = sectionScanRef.current;
    if (!editBridge || !scan) {
      setSelectedSectionTargetId("");
      setSectionTargetStatus({ kind: "error", message: "Refresh the section list before selecting a Plan heading." });
      return;
    }
    const sectionOption = sectionTargets.find((candidate) => candidate.id === sectionId);
    if (!sectionOption) {
      setSelectedSectionTargetId("");
      setSectionTargetStatus({ kind: "error", message: "That Plan heading is no longer available. Refresh the section list." });
      return;
    }
    if (sectionOption.unavailableReason) {
      setSelectedSectionTargetId("");
      setSectionTargetStatus({ kind: "error", message: sectionOption.unavailableReason });
      return;
    }
    const token = Symbol("world-plan-section-selection");
    const fenceKey = proposalFenceKey;
    sectionOperationRef.current = token;
    setSectionTargetStatus({ kind: "status", message: "Selecting this Plan section…" });
    try {
      const current = await editBridge.capture();
      if (!latestRef.current.mounted || sectionOperationRef.current !== token) return;
      if (latestRef.current.proposalFenceKey !== fenceKey) {
        throw new Error("The Plan or editor selection changed while choosing a section. Refresh the section list.");
      }
      if (current.editor.isDestroyed
        || current.editor !== scan.captured.editor
        || current.editorJson !== scan.captured.editorJson
        || current.draftGeneration !== scan.captured.draftGeneration
        || current.request.world_id !== scan.worldId
        || current.request.document_id !== scan.documentId
        || current.request.base_revision !== scan.captured.request.base_revision
        || current.request.draft_sha256 !== scan.captured.request.draft_sha256) {
        throw new Error("The mounted Plan draft changed. Refresh the section list before selecting a heading.");
      }
      const target = editablePlanSections(current.editor).targets.find((candidate) => candidate.id === sectionId);
      if (!target) throw new Error("That Plan heading is no longer available. Refresh the section list.");
      const unavailableReason = worldPlanSectionUnavailableReason(current.editor, target);
      if (unavailableReason) throw new Error(unavailableReason);
      if (!current.editor.commands.setTextSelection({ from: target.from, to: target.to })) {
        throw new Error("The Plan editor could not select that heading section.");
      }
      setSectionTargetStatus({
        kind: "status",
        message: `${target.label} selected. Compose a proposal to review a replacement; Save remains separate.`,
      });
    } catch (reason) {
      if (!latestRef.current.mounted || sectionOperationRef.current !== token) return;
      setSelectedSectionTargetId("");
      setSectionTargetStatus({
        kind: "error",
        message: reason instanceof Error ? reason.message : "Could not select that Plan section.",
      });
    } finally {
      if (sectionOperationRef.current === token) sectionOperationRef.current = null;
    }
  }

  async function verifySceneCommittedBasis(captured: CapturedWorldPlanEditTarget) {
    const request = captured.request;
    const committed = await getWorldOwnedPlanCommittedRevision(request.document_id);
    const basis = readCommittedPlanBasis(committed, request.world_id, request.document_id, request.base_revision);
    if (!basis || basis.content_sha256 !== request.base_content_sha256) {
      throw new Error("The committed Plan changed. Refresh the Plan and select the scene again before editing.");
    }
  }

  function assertDisplayedPlanTarget(
    captured: Awaited<ReturnType<WorldPlanEditBridge["capture"]>>,
  ): asserts captured is Awaited<ReturnType<WorldPlanEditBridge["capture"]>> & {
    request: {target_kind: WorldPlanDocumentEditProposalRequest["target_kind"]};
  } {
    if (captured.request.target_kind !== displayedEditKind
      || (displayedEditKind !== "replace_playable_body" && captured.request.playable_target != null)
      || captured.request.world_id !== worldId || captured.request.document_id !== documentId
      || captured.request.base_revision !== revision
      || captured.draftGeneration !== draftGeneration || captured.selectionGeneration !== selectionGeneration
      || (effectiveEditTarget && (captured.request.playable_target?.kind !== effectiveEditTarget.kind
        || captured.request.playable_target?.id !== effectiveEditTarget.id))
      || (playableEditTarget && captured.playableTargetGeneration !== playableEditTargetGeneration)
      || (!playableEditTarget && effectiveEditTarget && playableTargetBasis
        && captured.request.base_content_sha256 !== playableTargetBasis.contentSha256)) {
      throw new Error("The captured edit target no longer matches the displayed change target. Select the target again before proposing.");
    }
    if (worldPlanEditReviewBefore(captured) === null) {
      throw new Error("The captured Plan target has no valid Before snapshot. Reselect it and compose the proposal again.");
    }
  }

  async function composeEdit(event: FormEvent<HTMLFormElement>, intent = composerIntent) {
    event.preventDefault();
    if(composerReferences.length){setEditError('Selected references are available in Automatic Plan messages. Remove the references to continue this edit request, or use Automatic.');return;}
    const composerSnapshotAtSubmit = composerMessage;
    const instruction = composerSnapshotAtSubmit.trim();
    if (intent !== "propose" || !planReady || !scopeMatches || !namespace || !documentId || !editBridge
      || !isPositiveRevision(revision) || saveInFlight || !instruction
      || composing || sending || requestRef.current || proposalRequestRef.current) return;
    if (effectiveEditTarget && effectiveEditTargetStale) {
      setEditError("The selected card is stale or no longer unique in this draft. Select it again before composing.");
      return;
    }
    const submittedEditId = crypto.randomUUID();
    const composerGenerationAtSubmit = composerEditGenerationRef.current;
    setSubmittedMessage({ id: submittedEditId, scopeKey, conversationId: historySnapshotRef.current?.conversation_id ?? null,
      pointerRevision: historySnapshotRef.current?.pointer_revision ?? null, message: instruction, kind: "propose" });
    setComposerMessage((current) => current === composerSnapshotAtSubmit ? "" : current);

    const dispatchHistory = historySnapshotRef.current;
    const canAnchorProposal = !historyLoading && !historyError
      && dispatchHistory?.world_id === worldId
      && typeof dispatchHistory.conversation_id === "string"
      && dispatchHistory.conversation_id.length > 0
      && dispatchHistory.active_conversation_id === dispatchHistory.conversation_id
      && sameHistoryPointer(history, dispatchHistory);
    const proposalAnchor = canAnchorProposal && dispatchHistory
      ? {
        conversationId: dispatchHistory.conversation_id!,
        afterSequence: dispatchHistory.turns.reduce((max, turn) => Math.max(max, turn.sequence), 0),
      }
      : null;

    const providerThreadId = agent.activeThread?.threadId ?? null;
    if (activeThread?.worldPlanProposalHistory !== WORLD_PLAN_LOCAL_PROPOSAL_HISTORY) {
      let rawBytes: string | null = null;
      if (activeThread) {
        try {
          rawBytes = window.localStorage.getItem(threadStorageKey(activeThread.campaignId, activeThread.threadId));
        } catch {
          rawBytes = null;
        }
        legacyHistoryRef.current = { scopeKey, thread: activeThread, rawBytes };
      }
    }
    const currentThread = activeThread?.worldPlanProposalHistory === WORLD_PLAN_LOCAL_PROPOSAL_HISTORY
      ? activeThread
      : {
        ...createAgentInteractionThread(
          namespace,
          null,
          "plan",
          "hermes",
          threadTitleFromQuestion(instruction),
          documentId,
        ),
        worldPlanProposalHistory: WORLD_PLAN_LOCAL_PROPOSAL_HISTORY,
      };
    const token = Symbol("world-plan-edit-proposal");
    const fenceKey = proposalFenceKey;
    proposalRequestRef.current = { token, threadId: currentThread.threadId, fenceKey, providerThreadId };
    setComposing(true);
    setEditError(null);
    setEditReview(null);
    editReviewRef.current = null;

    const isCurrent = () => isProposalRequestCurrent(token, fenceKey, providerThreadId);
    try {
      const captured = await editBridge.capture();
      if (!isCurrent()) return;
      assertDisplayedPlanTarget(captured);
      if (continuationOfActionId && captured.request.target_kind !== "replace_selection") {
        throw new Error("Reply to this clarification with the original Plan selection active.");
      }
      if (continuationOfActionId) {
        const predecessor = conversationActions.find((action) => action.action_id === continuationOfActionId);
        if (!predecessor?.selection_anchor
          || JSON.stringify(captured.request.selection_anchor) !== JSON.stringify(predecessor.selection_anchor)
          || predecessor.basis.world_id !== captured.request.world_id
          || predecessor.basis.document_id !== captured.request.document_id
          || predecessor.basis.object_revision !== captured.request.base_revision
          || predecessor.basis.content_sha256 !== captured.request.base_content_sha256
          || predecessor.consultation?.receipt.draft_sha256 !== captured.request.draft_sha256
          || predecessor.consultation?.receipt.selected_text_sha256 !== await textSha256(captured.request.selected_text)
          || predecessor.consultation?.receipt.origin_conversation_id !== dispatchHistory?.conversation_id
          || predecessor.consultation?.receipt.origin_pointer_revision !== dispatchHistory?.pointer_revision) {
          throw new Error("The saved selection or World conversation changed. Start a fresh edit.");
        }
      }
      if (captured.playableTargetSource === "scene") {
        await verifySceneCommittedBasis(captured);
        if (!isCurrent()) return;
      }
      const conversationHistory: WorldPlanDocumentEditProposalRequest["conversation_history"] = [];
      const { selection_anchor: capturedAnchor, ...capturedRequest } = captured.request;
      const requestWithoutKey = {
        ...capturedRequest,
        target_kind: captured.request.target_kind,
        ...(capturedAnchor && proposalAnchor ? { selection_anchor: capturedAnchor } : {}),
        instruction,
        conversation_history: conversationHistory,
        ...(continuationOfActionId ? { continuation_of_action_id: continuationOfActionId } : {}),
        ...(captured.request.target_kind === "replace_selection" && proposalAnchor && dispatchHistory
          ? { expected_active_conversation_id: proposalAnchor.conversationId,
              expected_pointer_revision: dispatchHistory.pointer_revision }
          : {}),
      };
      const fingerprint = JSON.stringify(requestWithoutKey);
      const idempotencyKey = proposalIntentRef.current?.fingerprint === fingerprint
        ? proposalIntentRef.current.idempotencyKey
        : crypto.randomUUID();
      proposalIntentRef.current = { fingerprint, idempotencyKey };
      const request: WorldPlanDocumentEditProposalRequest = {
        ...requestWithoutKey,
        idempotency_key: idempotencyKey,
      };
      const response = await postWorldPlanDocumentEditProposal(request);
      if (!isCurrent()) return;
      if (response.idempotency_key !== request.idempotency_key
        || typeof response.action_id !== "string" || !response.action_id.trim()) {
        throw new Error("DungeonBuddy's Plan action response did not match this edit request. No proposal was opened.");
      }
      if (response.schema_version === "dmb_world_plan_edit_clarification_v1") {
        if (captured.request.target_kind !== "replace_selection"
          || response.world_id !== request.world_id
          || response.document_id !== request.document_id
          || response.base_revision !== request.base_revision
          || response.base_content_sha256 !== request.base_content_sha256
          || response.draft_sha256 !== request.draft_sha256
          || response.selected_text_sha256 !== await textSha256(request.selected_text)
          || !["clarification", "context_unavailable"].includes(response.kind)) {
          throw new Error("The saved Plan clarification did not match this captured selection.");
        }
        if (!isCurrent()) return;
        proposalRequestRef.current = null;
        setComposing(false);
        setSubmittedMessage((current) => current?.id === submittedEditId ? null : current);
        setComposerIntent("propose");
        setContinuationOfActionId(null);
        proposalIntentRef.current = null;
        await refreshActionHistory();
        if (proposalAnchor && dispatchHistory) {
          await refreshConversationActions(proposalAnchor.conversationId, dispatchHistory.pointer_revision);
        }
        return;
      }
      const admitted = await admitWorldPlanEditProposal(captured, response, request.idempotency_key);
      if (!isCurrent()) return;

      const now = new Date().toISOString();
      const turnId = crypto.randomUUID();
      const turn: AgentInteractionTurn = {
        turnId,
        askedAt: now,
        completedAt: now,
        question: instruction,
        answer: response.summary,
        backend: "plan_edit",
        status: "ok",
        planEdit: {
          proposalSummary: response.summary,
          replacementMarkdown: admitted.canonicalMarkdown,
          applied: false,
          targetKind: captured.request.target_kind,
        },
      };
      if (proposalAnchor) {
        const orderStorageKey = localProposalOrderStorageKey(namespace, currentThread.threadId);
        if (appendLocalProposalPosition(
          orderStorageKey,
          turnId,
          proposalAnchor.conversationId,
          proposalAnchor.afterSequence,
        )) {
          setProposalOrderRevision((current) => current + 1);
        }
      }
      proposalRequestRef.current = null;
      setComposing(false);
      setSubmittedMessage((current) => current?.id === submittedEditId ? null : current);
      agent.updateThread({
        ...currentThread,
        campaignId: namespace,
        session: null,
        documentId,
        surfaceId: "plan",
        hermesSession: null,
        title: currentThread.turns.length ? currentThread.title : threadTitleFromQuestion(instruction),
        updatedAt: now,
        turns: [turn, ...currentThread.turns].slice(0, AGENT_TURN_HISTORY_CAP),
      });
      // A newly created local proposal thread must remain the selected Plan thread
      // after Play temporarily rehydrates a different Agent Interaction scope.
      agent.switchThread?.(currentThread.threadId);
      const expectedAgentBinding: ExpectedWorldPlanEditAgentBinding = {
        worldId,
        documentId,
        threadId: currentThread.threadId,
        namespace,
      };
      const nextReview: WorldPlanEditReview = {
        captured,
        admitted,
        expectedAgentBinding,
        threadId: currentThread.threadId,
        turnId,
        fenceKey: latestRef.current.proposalFenceKey,
      };
      if (editBridge.preview) {
        const preview = editBridge.preview(captured, admitted);
        setReviewSnapshots((current) => ({ ...current, [turnId]: {
          scopeKey, worldId: captured.request.world_id, documentId: captured.request.document_id,
          threadId: currentThread.threadId, conversationId: proposalAnchor?.conversationId ?? null,
          targetLabel: captured.playableTargetLabel || captured.playableBodyTarget?.target.id
            || captured.sectionTarget?.heading || (captured.request.target_kind === "insert_at_caret" ? "at the captured caret" : "selected text"),
          preview,
        } }));
      }
      editReviewRef.current = nextReview;
      setEditReview(nextReview);
      setComposerIntent("discuss");
      setContinuationOfActionId(null);
      proposalIntentRef.current = null;
      if (localOperator) void getWorldPlanDocumentEditActions(worldId, documentId)
        .then((page) => {
          if (page.schema_version === "dmb_world_plan_action_projection_v1"
            && page.basis.world_id === worldId
            && page.basis.document_id === documentId
            && page.basis.object_revision === revision
            && latestRef.current.scopeMatches
            && latestRef.current.verifiedWorldId === worldId
            && latestRef.current.documentId === documentId
            && latestRef.current.revision === revision) {
            setActionHistory(page.actions);
          }
        })
        .catch(() => undefined);
      if (proposalAnchor && dispatchHistory) {
        void refreshConversationActions(proposalAnchor.conversationId, dispatchHistory.pointer_revision);
      }
    } catch (reason) {
      if (isCurrent()) {
        restoreSubmittedDraft(composerSnapshotAtSubmit, composerGenerationAtSubmit);
        setEditError(reason instanceof Error ? reason.message : "The Plan edit proposal failed. Try again.");
        void refreshActionHistory();
        if (proposalAnchor && dispatchHistory) {
          void refreshConversationActions(proposalAnchor.conversationId, dispatchHistory.pointer_revision);
        }
      }
    } finally {
      if (isCurrent()) {
        proposalRequestRef.current = null;
        setComposing(false);
      }
    }
  }

  function discardEditReview() {
    editReviewRef.current = null;
    setEditReview(null);
    setEditError(null);
  }

  async function applyEditReview(review: WorldPlanEditReview) {
    if (applyingReviewRef.current) return;
    if (worldPlanEditReviewBefore(review.captured) === null) {
      discardEditReview();
      setEditError("The captured Plan target no longer has a valid Before snapshot. Reselect it and compose the proposal again.");
      return;
    }
    if (!editBridge || editReviewRef.current !== review
      || latestRef.current.proposalFenceKey !== review.fenceKey
      || !latestRef.current.scopeMatches
      || latestRef.current.threadId !== review.threadId) {
      discardEditReview();
      setEditError("World Plan or Agent thread changed. Compose the proposal again.");
      return;
    }
    applyingReviewRef.current = review;
    setApplyingTurnId(review.turnId);
    try {
      if (review.captured.playableTargetSource === "scene") {
        await verifySceneCommittedBasis(review.captured);
        if (editReviewRef.current !== review || latestRef.current.proposalFenceKey !== review.fenceKey
          || !latestRef.current.scopeMatches || latestRef.current.threadId !== review.threadId) {
          throw new Error("World Plan or selected scene changed. Compose the proposal again.");
        }
      }
      await editBridge.apply(
        review.captured,
        review.admitted,
        review.expectedAgentBinding,
        getLiveEditAgentBinding,
      );
      const currentThread = agent.activeThread;
      if (!currentThread || currentThread.threadId !== review.threadId) {
        throw new Error("The Agent thread changed before the proposal could be recorded.");
      }
      const now = new Date().toISOString();
      agent.updateThread({
        ...currentThread,
        updatedAt: now,
        turns: currentThread.turns.map((turn) => turn.turnId === review.turnId && turn.planEdit
          ? { ...turn, planEdit: { ...turn.planEdit, applied: true } }
          : turn),
      });
      discardEditReview();
    } catch (reason) {
      if (editReviewRef.current !== review || !latestRef.current.mounted
        || latestRef.current.threadId !== review.threadId || !latestRef.current.scopeMatches) return;
      setComposerIntent("propose");
      if (reason instanceof PlanEditGuardError || (reason instanceof Error && reason.message.includes("committed Plan changed"))) discardEditReview();
      setEditError(reason instanceof Error ? reason.message : "The proposal could not be applied to this mounted Plan.");
    } finally {
      if (applyingReviewRef.current === review) {
        applyingReviewRef.current = null;
        setApplyingTurnId(null);
      }
    }
  }

  const presentAvailability = (message: string) => presentationHosts?.composer
    ? createPortal(<p className="world-plan-agent-draft-note" role="status">{message}</p>, presentationHosts.composer)
    : null;
  const requestedSurfaceTurn = surfaceRequests.find(item=>isBuild&&item.surfaceId==='build'
    &&item.worldId===verifiedWorldId&&item.objectId===buildMode?.savedSource?.documentId);
  useEffect(()=>{
    const source=buildMode?.savedSource;
    if(!visible||!isBuild||!source||!requestedSurfaceTurn||requestedSurfaceTurn.status!=='pending'
      ||historyLoading||!historySnapshotRef.current||pendingPlayLoadedWorldId!==verifiedWorldId)return;
    if(sending||composing||buildCompose.busy||requestRef.current||sharedConversation?.pendingTurn||pendingPlayTurn||pendingPlayLoadError||historyError){
      const occupied=claimSurfaceConversationRequest(requestedSurfaceTurn.id);
      if(occupied){failSurfaceConversationRequest(occupied.id);setError('Finish or recover the current reply, then try build out.');}
      return;
    }
    if(!useWorldGraphForAsk){setUseWorldGraphForAsk(true);return;}
    const request=claimSurfaceConversationRequest(requestedSurfaceTurn.id);
    if(!request)return;
    surfacePreparationRef.current=true;setSurfacePreparing(true);
    void (async()=>{
      try{
        await request.prepare?.({bridge:buildMode?.composeBridge,source});
        if(!ownsSurfaceConversationRequest(request)||!request.isCurrent()||!surfaceVisibleRef.current||!latestRef.current.mounted||latestRef.current.verifiedWorldId!==request.worldId
          ||latestRef.current.buildPlacementBridge!==buildMode?.composeBridge)return;
        await submitPlay(undefined,false,request.message,request);
      }catch(reason){if(latestRef.current.mounted&&request.isCurrent())setError(reason instanceof Error?reason.message:'Build out could not start.');}
      finally{surfacePreparationRef.current=false;if(latestRef.current.mounted)setSurfacePreparing(false);if(ownsSurfaceConversationRequest(request))failSurfaceConversationRequest(request.id);}
    })();
  },[requestedSurfaceTurn,visible,isBuild,buildMode?.savedSource,buildMode?.composeBridge,sending,composing,
    buildCompose.busy,sharedConversation?.pendingTurn,pendingPlayTurn,pendingPlayLoadError,historyLoading,historyError,
    pendingPlayLoadedWorldId,verifiedWorldId,useWorldGraphForAsk]);

  const activityBusy = sending || composing || buildCompose.busy || playCompose.busy;
  const pendingActivityId = activityBusy ? sharedConversation?.pendingTurn?.turnId
    ?? pendingPlayTurn?.request.turn_id
    ?? (submittedMessage?.scopeKey === scopeKey ? submittedMessage.id : null) : null;
  // Client request UUIDs are not APP turn UUIDs. History admits the durable
  // identity through the persisted idempotency key, never through row recency.
  // Activity observes admitted identity, not acceptance of the complete answer receipt.
  // Receipt refresh may retire verified rows while the same durable request is running.
  const activityHistory = messageHistory && messageHistory.world_id === verifiedWorldId
    && sameHistoryPointer(messageHistory, history ?? messageHistory) ? messageHistory : history;
  const pendingActivityMatches = pendingActivityId && activityHistory?.world_id === verifiedWorldId
    ? activityHistory.turns.filter(turn => {
      return submittedMessage?.scopeKey === scopeKey && submittedMessage.id === pendingActivityId
        && (submittedMessage.conversationId === null
          ? activityHistory.active_conversation_id === activityHistory.conversation_id
          : submittedMessage.conversationId === activityHistory.conversation_id)
        && (turn.turn_id === pendingActivityId || Boolean(submittedMessage.idempotencyKey)
          && "idempotency_key" in turn && turn.idempotency_key === submittedMessage.idempotencyKey)
        && turn.user_text === submittedMessage.message
        && turn.provenance.world_id === verifiedWorldId
        && turn.provenance.surface_id === (isBuild ? "build" : isReadOnly ? "play" : "plan")
        && turn.provenance.primary_work.object_id === (isBuild ? buildMode?.savedSource?.documentId
          : isReadOnly ? playMode?.admittedRun?.runId : documentId);
    }) : [];
  const activityTurn = activityBusy
    ? pendingActivityMatches.length === 1 ? pendingActivityMatches[0] : undefined
    : [...(displayHistory?.turns ?? [])].sort((a, b) => b.sequence - a.sequence)[0];
  const activityTurnId = activityTurn?.turn_id;
  const activityLifecycle = activityTurn?.lifecycle_status ?? 'running';


  if (!visible) return null;
  // Keep recovery and launcher hooks active without constructing a hidden transcript.
  if (isReadOnly && !presentationHosts && !agent.paneState.isOpen) return null;
  if (!isReadOnly && !pageReady) return presentAvailability("Loading Plan conversation context…");
  if (!isReadOnly && !worldOnly && (!planReady || !askSlot?.hostElement || !scopeMatches))
    return presentAvailability("Verifying saved Plan conversation context…");

  const currentReviewBefore = editReview ? worldPlanEditReviewBefore(editReview.captured) : null;
  const currentReview = editReview
    && currentReviewBefore !== null
    && editReview.fenceKey === proposalFenceKey
    && editReview.threadId === activeThread?.threadId
    ? editReview
    : null;
  const reviewGrounding = (() => {
    if (!currentReview || !history || history.active_conversation_id !== history.conversation_id) return null;
    const response = currentReview.admitted.response;
    const consultation = response.consultation;
    if (!consultation || consultation.result.kind !== "proposal"
      || consultation.origin_conversation_id !== history.conversation_id
      || consultation.origin_pointer_revision !== history.pointer_revision) return null;
    const action = conversationActions.find((candidate) => candidate.action_id === response.action_id);
    if (!action || action.basis.world_id !== response.world_id
      || action.basis.document_id !== response.document_id
      || action.basis.object_revision !== response.base_revision
      || action.basis.content_sha256 !== response.base_content_sha256
      || action.consultation?.receipt.draft_sha256 !== response.draft_sha256
      || action.consultation?.receipt.selected_text_sha256 !== response.selected_text_sha256
      || action.consultation?.result?.result_id !== consultation.result.result_id) return null;
    return savedProposalGrounding(action, worldId, history.conversation_id, history.pointer_revision);
  })();
  const hostedNewConversationAuthError = !localOperator
    && Boolean(newConversationError?.includes("local Agent and Graph session is missing or was rejected"));
  const authorizationBlocked = hostedNewConversationAuthError || [historyError, error, editError].some((message) =>
    message?.includes("local Agent and Graph session is missing or was rejected"));
  const hasUncertainPlayNotice = Boolean(uncertainPlayNoticeRef.current
    && error === uncertainPlayNoticeRef.current.message);
  const hasUncertainPlanNotice = Boolean(uncertainPlanNoticeRef.current
    && error === uncertainPlanNoticeRef.current.message);
  const pendingSavedAsk = pendingAsks.some((item) => item.envelope !== null);
  const savedAskRecords = pendingAsks.filter((item): item is StoredPendingAsk & { envelope: WorldPlanPendingAskEnvelope } =>
    item.envelope !== null);
  const pendingAskRecords = savedAskRecords;
  const confirmedFailureCount = pendingAskRecords.filter((item) => isPendingAskFailureConfirmed(item)).length;
  const unconfirmedAskCount = pendingAskRecords.length - confirmedFailureCount;
  const detectedComposerIntent = continuationOfActionId ? "propose" : composerIntentCorrection?.message === composerMessage
    ? composerIntentCorrection.intent
    : "discuss";
  const pendingPlayRecoveryHydrating = Boolean(verifiedWorldId && pendingPlayLoadedWorldId !== verifiedWorldId);
  const graphRetry = recovery.pending && typeof recovery.pending !== "string"
    && recovery.pending.status === "graph" ? recovery.pending : null;
  const canRetryGraph = graphRetry && history?.conversation_id === graphRetry.conversationId
    && history.active_conversation_id === graphRetry.conversationId && !historyLoading && !historyError
    && !conversationSwitching && !newConversationSending;
  const unboundComposer = authoringWorkspace && useWorldGraphForAsk && composerReferencesReady
    && !composerReferences.length && !composerIntentCorrection && !continuationOfActionId
    && !playableTarget && !playableEditTarget;
  const savedWorldQuestion = !worldOnly && !currentReview && !questionTargetStale && unboundComposer && asksWorldOnly(composerMessage);
  const availabilityFor = (worldRequest: boolean) => conversationAvailability({
    world: worldId, verifiedWorld: verifiedWorldId,
    surface: worldRequest ? {kind: "world", authorized: !!account} : isReadOnly ? {
      kind: isBuild ? "build" : "play", workWorld: currentReadOnlyContext?.worldId,
    } : {
      kind: "plan", scopeMatches, saving: saveInFlight, reviewing: currentReview !== null,
      action: continuationOfActionId ? "continue" : detectedComposerIntent === "propose" ? "write" : "question",
      staleQuestion: questionTargetStale,
      editTargetReady: Boolean(editBridge && !effectiveEditTargetStale),
    },
    switching: conversationSwitching || newConversationSending,
    running: activityBusy || surfacePreparing,
    recoveringQuestion: authoringWorkspace && recovery.blocking,
    recovering: Boolean(sharedConversation?.pendingTurn || pendingPlayTurn || pendingPlayLoadError || pendingPlayRecoveryHydrating),
    history: historyError ? "failed" : historyLoading || !history ? "loading" : "ready",
  });
  const workspaceAvailability = availabilityFor(worldOnly);
  const availability = savedWorldQuestion ? availabilityFor(true) : workspaceAvailability;
  const { intentBusy } = availability;
  const composerBusy = availability.blocked !== null;
  const sendDisabled = !availability.sendReady || !composerMessage.trim();
  const evidenceDisabled = !workspaceAvailability.questionReady || !composerMessage.trim();
  function handleComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey || event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
    if (composerBusy || requestRef.current !== null || proposalRequestRef.current !== null) return;

    event.preventDefault();
    if (sendDisabled) return;
    event.currentTarget.form?.requestSubmit();
  }
  const localProposalPositionsByTurnId = new Map(
    [...archivedProposalPositions, ...(retiredProposalTurns?.scopeKey === scopeKey ? retiredProposalTurns.positions : []),
      ...(proposalOrderForDisplay?.positions ?? [])].map((position) => [position.turnId, position]),
  );
  const renderFrozenReview = (turn: AgentInteractionTurn) => {
    const snapshot = reviewSnapshots[turn.turnId];
    if (!snapshot || snapshot.scopeKey !== scopeKey) return null;
    if (isReadOnly) return <details className="world-plan-agent-conversation__review" aria-label="Read-only Plan proposal preview">
      <summary>Plan proposal preview · return to Plan to review or apply</summary>
      <div className="world-plan-agent-conversation__preview">
        <section><h5>Before</h5><WorldPlanAgentAnswer answer={snapshot.preview.before.markdown} /></section>
        <section><h5>After</h5><WorldPlanAgentAnswer answer={snapshot.preview.after.markdown} /></section>
      </div>
    </details>;
    const executable = !isReadOnly && currentReview?.turnId === turn.turnId ? currentReview : null;
    const status = turn.planEdit?.applied ? "applied"
      : executable ? applyingTurnId === turn.turnId ? "applying" : "review" : "stale";
    const canOfferSave = status === "applied" && savedDirty && snapshot.threadId === activeThread?.threadId
      && (!snapshot.conversationId || snapshot.conversationId === history?.conversation_id) && onSavePlan;
    return <PlanEditReview targetLabel={snapshot.targetLabel} before={snapshot.preview.before} after={snapshot.preview.after}
        status={status} onApply={() => { if (executable) void applyEditReview(executable); }}
        onDiscard={() => { if (executable && editReviewRef.current === executable) discardEditReview(); }}
        supportingFacts={executable ? renderProposalGrounding(reviewGrounding) : undefined}
        saveAction={canOfferSave ? { disabled: !savedDirty || !savePlanEnabled || saveInFlight, onSave: () => {
          if (latestRef.current.mounted && latestRef.current.verifiedWorldId === snapshot.worldId
            && latestRef.current.documentId === snapshot.documentId && latestRef.current.threadId === snapshot.threadId
            && (!snapshot.conversationId || historySnapshotRef.current?.conversation_id === snapshot.conversationId)
            && latestRef.current.scopeMatches && latestRef.current.savedDirty && latestRef.current.savePlanEnabled
            && !latestRef.current.saveInFlight) onSavePlan?.();
        } } : undefined}
      />;
  };
  const renderProposalEvent = (
    turn: AgentInteractionTurn,
    position: WorldPlanLocalProposalPosition | null,
    detached: boolean,
  ) => (
    <article
      key={turn.turnId}
      className="world-plan-agent-conversation__proposal-event"
      data-proposal-turn-id={turn.turnId}
      data-asked-at={turn.askedAt}
      data-after-sequence={position?.afterSequence}
      data-world-conversation-id={position?.conversationId ?? undefined}
    >
      <p className="world-plan-agent-conversation__context">
        Local proposal · {turn.planEdit?.applied
          ? "Applied to your draft"
          : currentReview?.turnId === turn.turnId ? "Ready for review" : "Not applied"}
      </p>
      {detached ? (
        <p className="world-plan-agent-conversation__context">
          {position && history?.conversation_id !== position.conversationId
            ? "This proposal belongs to a different World conversation and stays in local activity."
            : "This proposal has no verified position in the active World conversation and stays in local activity."}
        </p>
      ) : null}
      <div className="world-plan-agent-conversation__message world-plan-agent-conversation__message--user">
        <span className="world-plan-agent-conversation__speaker">You</span>
        <p>{turn.question}</p>
      </div>
      <div className="world-plan-agent-conversation__message world-plan-agent-conversation__message--assistant">
        <span className="world-plan-agent-conversation__speaker">Buddy</span>
        <WorldPlanAgentAnswer answer={turn.planEdit
          ? `${turn.planEdit.applied ? "Applied to your draft" : "Proposal only; not applied"}. ${turn.planEdit.targetKind === "insert_at_caret"
            ? "Scope: insertion at the captured caret; no scene target was selected."
            : turn.planEdit.targetKind === "replace_selection" ? "Scope: replacement of the captured editor selection."
              : "Scope: replacement of the captured card body."}`
          : turn.answer} />
        {turn.planEdit ? <details><summary>Model proposal explanation</summary>
          <WorldPlanAgentAnswer answer={turn.planEdit.proposalSummary} />
        </details> : null}
      </div>
      {turn.planEdit?.applied ? (
        <p className="world-plan-agent-conversation__context">Apply changes your draft. Save keeps the changes.</p>
      ) : null}
      {turn.planEdit && !turn.planEdit.applied && reviewSnapshots[turn.turnId]?.scopeKey !== scopeKey
        && currentReview?.turnId !== turn.turnId ? (
        <>
          <p role="status">Review expired after reload. This proposal was not applied; request a new proposal to review it.</p>
          <details>
            <summary>Stored proposed replacement</summary>
            <WorldPlanAgentAnswer answer={turn.planEdit.replacementMarkdown} />
          </details>
        </>
      ) : null}
      {isReadOnly && turn.planEdit && !turn.planEdit.applied ? (
        <p role="note">Return to Plan to review or apply this proposal.</p>
      ) : null}
      {reviewSnapshots[turn.turnId]?.scopeKey === scopeKey ? renderFrozenReview(turn) : !isReadOnly && currentReview?.turnId === turn.turnId ? (
        <section className="world-plan-agent-conversation__review" aria-label="Review proposed Plan edit">
          <h4>Review this proposal</h4>
          {currentReview.admitted.response.assumptions.length ? (
            <ul>{currentReview.admitted.response.assumptions.map((assumption, index) => <li key={`${index}:${assumption}`}>{assumption}</li>)}</ul>
          ) : null}
          <div className="world-plan-agent-conversation__preview">
            <div>
              <h5>Before</h5>
              {currentReviewBefore?.kind === "captured-text" && currentReviewBefore.target ? (
                <p className="world-plan-agent-conversation__context">
                  Card target · {currentReview.captured.playableTargetLabel ? `${currentReview.captured.playableTargetLabel} · ` : ""}{currentReviewBefore.target.kind} {currentReviewBefore.target.id}
                </p>
              ) : null}
              <pre>{currentReviewBefore?.kind === "caret"
                ? "Nothing selected · text will be inserted at the captured caret."
                : currentReviewBefore?.kind === "captured-text" && currentReviewBefore.markdown === "" && currentReviewBefore.target
                  ? "Empty card body"
                  : currentReviewBefore?.kind === "captured-text" ? currentReviewBefore.markdown : ""}</pre>
            </div>
            <div>
              <h5>After</h5>
              <pre>{currentReview.admitted.canonicalMarkdown}</pre>
            </div>
          </div>
          {renderProposalGrounding(reviewGrounding)}
          <p className="world-plan-agent-conversation__context">Apply changes your draft. Save keeps the changes.</p>
          <div className="world-plan-agent-conversation__review-actions">
            <button type="button" onClick={discardEditReview}>Discard proposal</button>
            <button type="button" onClick={() => { void applyEditReview(currentReview); }}>Apply changes</button>
          </div>
        </section>
      ) : null}
    </article>
  );
  const unmatchedSubmittedMessage = submittedMessage?.scopeKey === scopeKey
    && (submittedMessage.conversationId === null
      ? submittedMessage.pointerRevision === (history?.pointer_revision ?? null)
      : submittedMessage.conversationId === history?.conversation_id)
    && !displayHistory?.turns.some(turn => turn.turn_id === submittedMessage.id
      || (submittedMessage.idempotencyKey && "idempotency_key" in turn
        && turn.idempotency_key === submittedMessage.idempotencyKey
        && turn.user_text === submittedMessage.message));
  const lastDisplayEvent = conversationDisplay.events.at(-1);
  const pendingRetryTurnId = unmatchedSubmittedMessage && lastDisplayEvent?.kind === "world"
    && retryPresentationOrigin?.scopeKey === scopeKey
    && retryPresentationOrigin.turnId === lastDisplayEvent.turn.turn_id
    && !buildCompose.items.some(item => item.afterSequence >= lastDisplayEvent.turn.sequence)
    && isUnansweredFailure(lastDisplayEvent.turn)
    && lastDisplayEvent.turn.user_text === submittedMessage?.message
    && lastDisplayEvent.turn.provenance.surface_id === (isBuild ? "build" : isReadOnly ? "play" : "plan")
    && lastDisplayEvent.turn.provenance.primary_work.object_id === (isBuild ? buildMode?.savedSource?.documentId : isReadOnly ? playMode?.admittedRun?.runId : documentId)
    ? lastDisplayEvent.turn.turn_id : null;
  const activeReviewDocumentId=isBuild?buildMode?.savedSource?.documentId:documentId;
  const retainedRetrieval = pendingRetrieval
    && checkingReadOnly.some(item => item.stored.request.turn_id === pendingRetrieval.turnId);
  const pendingRetrievalRequest = pendingRetrieval && (sharedConversation?.pendingTurn?.turnId === pendingRetrieval.turnId
    || pendingPlayTurn?.request.turn_id === pendingRetrieval.turnId
    || pendingAsks.some(item => item.envelope?.request.turn_id === pendingRetrieval.turnId));
  const awaitingSavedRetrieval = pendingRetrieval?.interrupted && !authorizationBlocked
    && (retainedRetrieval || (pendingRetrievalRequest && displayHistory?.turns.some(turn =>
      turn.provenance.surface_id === pendingRetrieval.surface
      && (turn.turn_id === pendingRetrieval.turnId
        || (pendingRetrieval.idempotencyKey && "idempotency_key" in turn
          && turn.idempotency_key === pendingRetrieval.idempotencyKey))
      && (turn.lifecycle_status === "accepted" || turn.lifecycle_status === "running"))));
  const liveRetrieval = visible && pendingRetrieval
    && (awaitingSavedRetrieval || (sending && !pendingRetrieval.interrupted))
    && pendingRetrieval.scopeKey === scopeKey
    && pendingRetrieval.surface === retrievalSurface
    && pendingRetrieval.conversationId === (history?.conversation_id ?? null)
    && pendingRetrieval.frames.some(frame => frame.stage === "native_retrieval" || frame.stage === "source")
    ? pendingRetrieval : null;
  const renderLiveRetrieval = () => {
    if (!liveRetrieval) return null;
    const open = collapsedRetrievalTurn !== liveRetrieval.turnId;
    const panelId = `buddy-live-retrieval-${liveRetrieval.turnId}`;
    return <div className="buddy-inline-retrieval" key={liveRetrieval.turnId}
      ref={open && !awaitingSavedRetrieval && !visibleReplyProse ? followLiveTrail : undefined}>
      <button type="button" className="buddy-inline-retrieval__toggle" aria-controls={panelId} aria-expanded={open}
        aria-label={open ? "Collapse retrieval trail" : "Trace · Retrieval trail"}
        onClick={() => setCollapsedRetrievalTurn(open ? liveRetrieval.turnId : null)}>
        <span aria-hidden="true">{open ? "▾" : "▸"}</span> Retrieval trail
      </button>
      <div id={panelId} hidden={!open}>
        {awaitingSavedRetrieval && <p role="status">Connection interrupted. Showing retrieval events received so far.</p>}
        {open && <LiveRetrieval frames={liveRetrieval.frames} />}
      </div>
    </div>;
  };
  const renderTurnRetrieval = (turn: WorldAgentConversationHistoryTurn) => {
    if (!liveRetrieval || turn.provenance.surface_id !== liveRetrieval.surface
      || (turn.lifecycle_status !== "accepted" && turn.lifecycle_status !== "running")) return null;
    if (turn.turn_id !== liveRetrieval.turnId
      && !(liveRetrieval.idempotencyKey && "idempotency_key" in turn
        && turn.idempotency_key === liveRetrieval.idempotencyKey)) return null;
    return renderLiveRetrieval();
  };
  const renderReplyDetails = (turn: WorldAgentConversationHistoryTurn, loaded: boolean, content?: React.ReactNode, previewReady = false, savedReview = false, citations?: React.ReactNode) => {
    const key = `${verifiedWorldId}\u001f${turn.turn_id}`;
    const open = Boolean(openedTraceTurns[key]);
    return <><ConversationReplyDetails key={`details:${scopeKey}:${turn.turn_id}`} id={`buddy-details-${turn.turn_id}`}
      open={open} onOpenChange={next => setOpenedTraceTurns(current => current[key] === next ? current : {...current, [key]: next})}
      initialTab={deliveryNotice(turn.lifecycle_status) || turn.lifecycle_status === 'failed' || turn.lifecycle_status === 'interrupted' ? 'timeline' : 'evidence'}
      loaded={loaded} load={signal => inspectSavedMessage(turn, signal)} reviewLabel={savedReview ? 'Review new page' : undefined}
      showSources={Boolean(!previewReady && turn.assistant_text && turn.lifecycle_status === 'completed' && !buildCompose.items.some(item => item.originTurnId === turn.turn_id))}>
      {!guestBuildActive() && verifiedWorldId && history?.conversation_id && <BuddyContextTraceLoader enabled={open} replyDetails omitEvidence
        worldId={verifiedWorldId} turnId={turn.turn_id} conversationId={history.conversation_id}/>}
      <TraceDiagnostics>
        <BrowserReplyDiagnostics open={open} timing={replyTiming.current} turn={turn} conversationId={history?.conversation_id ?? null}/>
        {open && buildCompose.items.find(item => item.originTurnId === turn.turn_id)?.details}
        {content}
        <details>
          <summary>Saved turn information</summary>
          <p className="world-plan-agent-conversation__context">Turn {turn.sequence} · {turn.lifecycle_status} · {historyTurnProvenanceLabel(turn)}</p>
          {renderGraphContextHistory(turn)}
        </details>
      </TraceDiagnostics>
      {open && !guestBuildActive() && verifiedWorldId && history?.conversation_id
        ? <BuddyInlineRetrieval evidence worldId={verifiedWorldId} turnId={turn.turn_id} conversationId={history.conversation_id} citations={citations} />
        : <TraceEvidence>{citations}</TraceEvidence>}
    </ConversationReplyDetails></>;
  };
  const boundReplyProse = replyProse?.surface === retrievalSurface && visible && replyProse?.turnId === submittedMessage?.id && replyProse?.scopeKey === scopeKey
    && replyProse.conversationId === (history?.conversation_id ?? null)
    && (replyProse.surface !== "play" || replyProse.runFence === latestRef.current.playRunFence) ? replyProse : null;
  const visibleReplyProse = boundReplyProse?.text.trim() ? boundReplyProse : null;
  const matchesSubmittedProseTurn = (turn: WorldAgentConversationHistoryTurn) =>
    (isBuild || boundReplyProse !== null) && submittedMessage?.scopeKey === scopeKey && turn.provenance.surface_id === retrievalSurface
    && turn.user_text === submittedMessage.message
    && (turn.turn_id === submittedMessage.id || (submittedMessage.idempotencyKey
      && "idempotency_key" in turn && turn.idempotency_key === submittedMessage.idempotencyKey));
  const previewAttributes = visibleReplyProse ? {
    "data-build-reply-preview": visibleReplyProse.surface === "build" || undefined,
    "data-plan-reply-preview": visibleReplyProse.surface === "plan" || undefined,
    "data-build-reply-sequence": visibleReplyProse.surface === "build" ? visibleReplyProse.sequence : undefined,
    "data-plan-reply-sequence": visibleReplyProse.surface === "plan" ? visibleReplyProse.sequence : undefined,
    "data-play-reply-preview": visibleReplyProse.surface === "play" || undefined,
    "data-play-reply-sequence": visibleReplyProse.surface === "play" ? visibleReplyProse.sequence : undefined,
  } : undefined;
  // Leave enough scroll range to keep the reading position when the pending area shrinks.
  const replyReadingSpace = Boolean(visibleReplyProse && (presentationHosts || playMode));
  const observeReplyPreview = (node: HTMLDivElement | null) => {
    const timing = replyTiming.current;
    if (!node || !visibleReplyProse || timing?.turnId !== visibleReplyProse.turnId) return;
    const viewport = presentationHosts?.messages?.parentElement ?? playMessagesHostRef.current?.parentElement;
    if (!viewport) return;
    const positionPreview = () => {
      if (!node.isConnected || !node.matches("[data-build-reply-preview], [data-plan-reply-preview], [data-play-reply-preview]")
        || replyTiming.current !== timing || !surfaceVisibleRef.current) return;
      const prose = node.querySelector("p");
      if (!prose) return;
      const bounds = viewport.getBoundingClientRect();
      const origin = replyFollowOrigin.current;
      const following = origin?.turnId === visibleReplyProse.turnId && !origin.moved
        && origin.viewport === viewport && origin.scrollTop === viewport.scrollTop
        ? origin.following : followsLatestRef.current;
      const followingDiscussion = visibleReplyProse.surface !== "build" && origin?.turnId === visibleReplyProse.turnId
        && origin.viewport === viewport && origin.following && !origin.moved;
      // The pending row above the prose can grow as retrieval details arrive.
      if (followingDiscussion || (timing.needs("first-reply-render") && following)) {
        viewport.scrollTop += node.getBoundingClientRect().top - bounds.top;
        if (followingDiscussion) origin.scrollTop = viewport.scrollTop;
      }
      const shown = prose.getBoundingClientRect();
      if (shown.height > 0 && shown.bottom > bounds.top && shown.top < bounds.bottom) {
        const previous = previewSeenInViewport.current;
        if (previous?.turnId !== visibleReplyProse.turnId || previous.viewport !== viewport) {
          previewSeenInViewport.current = {turnId: visibleReplyProse.turnId, node, viewport,
            top: node.getBoundingClientRect().top - bounds.top, scrollTop: viewport.scrollTop,
            scrollRange: Math.max(0, viewport.scrollHeight - viewport.clientHeight), following};
        } else {
          previous.node = node;
          if (followingDiscussion) {
            previous.scrollTop = viewport.scrollTop;
            previous.scrollRange = Math.max(0, viewport.scrollHeight - viewport.clientHeight);
          }
        }
        timing.mark("first-reply-render");
      }
    };
    let frame = requestAnimationFrame(positionPreview);
    if (visibleReplyProse.surface === "build" || typeof ResizeObserver !== "function") return;
    const article = node.closest("article");
    if (!article) return;
    const resize = new ResizeObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(positionPreview);
    });
    resize.observe(article);
    resize.observe(viewport);
    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
    };
  };
  const streamedReplyText = visibleReplyProse && <p aria-live="off"
    className="world-plan-agent-conversation__streamed-text">{visibleReplyProse.text}</p>;

  const renderConversationEvent = (event: WorldConversationDisplayEvent,
    previousAttempts: WorldConversationDisplayEvent[] = [], historicalAttempt = false): React.ReactNode => {
    if (event.kind === "proposal") return renderProposalEvent(event.turn, event.position, false);
    const turn = event.turn;
    const savedMessage = savedMessages.get(turn);
    const evidenceScope = visible && account && !guestBuildActive() && !historicalAttempt
      && history?.conversation_id && history.conversation_id === history.active_conversation_id
      ? JSON.stringify([account, history.conversation_id]) : undefined;
    const warmFirst = !!evidenceScope && lastDisplayEvent?.kind === "world"
      && lastDisplayEvent.turn.turn_id === turn.turn_id && !sending;
    const completion = graphContextForTurn(turn)?.completion;
    const descriptor = savedMessage?.reply_object;
    const collaboration = completion && 'collaboration' in completion ? completion.collaboration : undefined;
    const questions = collaboration?.kind === 'questions' ? collaboration
      : descriptor?.kind === 'questions' && descriptor.source.document_id === turn.provenance.primary_work.object_id
        ? descriptor : null;
    const contextualChoiceRequests = completion?.schema === 'dmb_surface_native_completion_v1'
      ? completion.contextual_choice_requests ?? (descriptor?.kind === 'questions' ? descriptor.continuations : undefined)
      : descriptor?.kind === 'questions' ? descriptor.continuations : undefined;
    const choiceWorkbook = questions?.questions.length === 1 && questions.questions[0].options?.length
      && verifiedWorldId && history?.conversation_id ? (
        <ConversationWorkbook
          key={`choices:${verifiedWorldId}:${history.conversation_id}:${turn.turn_id}`}
          source={turn.assistant_text ?? ''} worldId={verifiedWorldId} conversationId={history.conversation_id}
          turnId={turn.turn_id} collaboration={{kind:'questions',questions:questions.questions}}
          disabled={composerBusy}
          choiceDisabled={!isBuild || historicalAttempt || !visible
            || buildMode?.savedSource?.worldId !== verifiedWorldId
            || turn.provenance.world_id !== verifiedWorldId
            || turn.provenance.surface_id !== 'build'
            || history.active_conversation_id !== history.conversation_id
            || buildMode?.savedSource?.documentId !== turn.provenance.primary_work.object_id
            || displayHistory?.turns.some(later => later.sequence > turn.sequence)}
          choiceRequests={contextualChoiceRequests}
          choiceUnavailable={!useWorldGraphForAsk || !buildMode?.composeBridge
            ? "Open an editable Build page with World context to continue with a choice."
            : undefined}
          onChoose={index => {
            const option = questions.questions[0].options?.[index];
            if (!option || !useWorldGraphForAsk || !buildMode?.composeBridge) {
              setError("Open an editable Build page with World context to continue this request.");
              return;
            }
            const message = `Continue my original Build request using my answers below.\n\nOriginal request:\n${turn.user_text}\n\nMy answer to your clarifying question:\n\nQuestion: ${questions.questions[0].text}\nMy answer: ${option}`;
            const continuation = contextualChoiceRequests?.[index];
            const request = continuation ? `${message}\n\nContinue with:\n${continuation}` : message;
            void submitPlay(undefined, false, request, undefined, undefined, undefined, {
              turn_id: turn.turn_id, pointer_revision: history.pointer_revision, option_index: index,
            }).catch(reason => setError(reason instanceof Error ? reason.message : String(reason)));
          }}
          onAdd={text => {
            const pointer = historySnapshotRef.current;
            const messages = messagesRef.current?.source;
            if (!latestRef.current.mounted || !surfaceVisibleRef.current || !latestRef.current.buildSurface
              || latestRef.current.verifiedWorldId !== verifiedWorldId
              || latestRef.current.buildDocumentId !== turn.provenance.primary_work.object_id
              || pointer?.world_id !== verifiedWorldId
              || pointer.conversation_id !== history.conversation_id
              || pointer.active_conversation_id !== history.conversation_id
              || pointer?.pointer_revision !== history.pointer_revision
              || pointer.turns.some(later => later.sequence > turn.sequence)
              || (messages && sameHistoryPointer(messages, pointer)
                && messages.messages.some(later => later.sequence > turn.sequence))) return false;
            retireComposerReferenceSubmission();
            composerEditGenerationRef.current += 1;
            const message = `Continue my original Build request using my answers below.\n\nOriginal request:\n${turn.user_text}\n\n${text}`;
            setComposerMessage(current => current.trim() ? `${current}\n\n${message}` : message);
            return true;
          }} />
      ) : null;
    const referenceDigest = completion?.schema === 'dmb_build_graph_reference_completion_v1'
      ? completion.action_id === turn.turn_id ? completion.placement_sha256 : null
      : !completion && descriptor?.kind === 'build_graph_reference'
        && descriptor.source.document_id === turn.provenance.primary_work.object_id ? descriptor.placement_sha256 : null;
    const graphReview = referenceDigest
      && visible && isBuild && !historicalAttempt
      && verifiedWorldId && turn.provenance.world_id === verifiedWorldId
      && history?.conversation_id && history.active_conversation_id === history.conversation_id
      && buildMode?.savedSource?.worldId === verifiedWorldId
      && buildMode.savedSource.documentId === turn.provenance.primary_work.object_id && buildMode.composeBridge
      ? <BuildGraphReferenceReview key={`${history.conversation_id}:${turn.turn_id}`} world={verifiedWorldId}
          action={turn.turn_id} bridge={buildMode.composeBridge} conversationId={history.conversation_id}
          documentId={buildMode.savedSource.documentId} placementSha256={referenceDigest}/> : null;
    const imageMoveDigest = completion?.schema === 'dmb_build_image_move_completion_v1'
      ? completion.action_id === turn.turn_id ? completion.placement_sha256 : null
      : !completion && descriptor?.kind === 'build_image_move'
        && descriptor.source.document_id === turn.provenance.primary_work.object_id ? descriptor.placement_sha256 : null;
    const imageReview = imageMoveDigest && visible && isBuild && !historicalAttempt
      && verifiedWorldId && turn.provenance.world_id === verifiedWorldId
      && history?.conversation_id && history.active_conversation_id === history.conversation_id
      && buildMode?.savedSource?.worldId === verifiedWorldId
      && buildMode.savedSource.documentId === turn.provenance.primary_work.object_id && buildMode.composeBridge
      ? <BuildImageMoveReview key={`${history.conversation_id}:${turn.turn_id}`} world={verifiedWorldId}
          action={turn.turn_id} bridge={buildMode.composeBridge} conversation={history.conversation_id}
          documentId={buildMode.savedSource.documentId} savedRevision={buildMode.savedSource.revision}
          placementSha256={imageMoveDigest}/> : null;
    const generated = completion?.schema === 'dmb_build_generated_image_completion_v1' ? completion.placement : null;
    const generatedReview = generated && visible && isBuild && !historicalAttempt
      && verifiedWorldId && turn.provenance.world_id === verifiedWorldId
      && history?.conversation_id === generated.conversation_id
      && history.active_conversation_id === generated.conversation_id && history.pointer_revision === generated.pointer_revision
      && buildMode?.savedSource?.worldId === verifiedWorldId
      && buildMode.savedSource.documentId === generated.basis.document_id
      && buildMode.savedSource.revision === generated.basis.registry_revision && buildMode.composeBridge
      ? <BuildGeneratedImageReview key={`${history.conversation_id}:${turn.turn_id}`}
          bridge={buildMode.composeBridge} placement={generated} turnId={turn.turn_id} isCurrent={() => {
            const pointer = historySnapshotRef.current;
            return pointer?.world_id === generated.basis.world_id
              && pointer.conversation_id === generated.conversation_id
              && pointer.active_conversation_id === generated.conversation_id
              && pointer.pointer_revision === generated.pointer_revision;
          }}/> : null;
    const review = graphReview || imageReview || generatedReview;
    const pageSuggestion = review ? {element: review}
      : buildCompose.items.find(item => item.originTurnId === turn.turn_id);
    const savedStatblockLinks=savedMessage?.saved_statblocks?.map(reference=><div key={reference.draft_id+':'+reference.revision_id}>
      <a href={savedStatblockHref({worldId:reference.world_id,draftId:reference.draft_id,revisionId:reference.revision_id})}>Open {reference.name} statblock</a>
      {reference.pdf_sources && <SavedStatblockPdfEvidence sources={reference.pdf_sources}/>}
    </div>);
    const turnReferences=turn.authored_references??(turn.retry_context?.schema==='dmb_turn_retry_context_row_v2'?turn.retry_context.authored_references:null)??savedMessage?.authored_references;
    const selectPassage = isBuild && (turn.retry_context?.author_interaction ?? savedMessage?.author_interaction)==='select_passage';
    const clarifyContextualQuery = (turn.retry_context?.author_interaction ?? savedMessage?.author_interaction)==='clarify_query';
    const contextualQueryPrompt = <p>Which source should Buddy check, and what should it verify? No sources were searched.</p>;
    const onOriginalPage = buildMode?.savedSource?.documentId===turn.provenance.primary_work.object_id && !!buildMode?.composeBridge;
    const passagePrompt = (onContinue:()=>Promise<void>) => <div className="world-plan-agent-conversation__turn-status">
      <p>{onOriginalPage ? 'Select the passage on this page that you want Buddy to revise.' : 'Open the original page to select the passage you want Buddy to revise.'}</p>
      {onOriginalPage && <ConversationRecovery question={turn.user_text} blocked={composerBusy}
        label="Continue with selection" onRetry={onContinue}/>}
    </div>;
    const draftEditor = verifiedWorldId && history?.conversation_id && !historicalAttempt &&
      (turn.conversation_draft_available || savedMessage?.conversation_draft_available) && (
        <ConversationDraftEditor
          key={`draft:${verifiedWorldId}:${history.conversation_id}:${turn.turn_id}`}
          scope={{ worldId: verifiedWorldId, conversationId: history.conversation_id, turnId: turn.turn_id }}
          placement={onOriginalPage && buildMode?.savedSource && buildMode.composeBridge
            ? { documentId: buildMode.savedSource.documentId, bridge: buildMode.composeBridge }
            : undefined}
        />
      );
    const variantApproval = isBuild && !historicalAttempt && turn.variant_approval_requested &&
      verifiedWorldId && history?.conversation_id && (
        <ConversationVariantApproval key={turn.turn_id}
          scope={{ worldId: verifiedWorldId, conversationId: history.conversation_id, turnId: turn.turn_id }}
          placement={onOriginalPage && buildMode?.savedSource && buildMode.composeBridge
            ? { documentId: buildMode.savedSource.documentId, bridge: buildMode.composeBridge }
            : undefined} />
      );
    const reviewedDraftReply = draftEditor && (savedMessage ? savedMessage.variant_draft_reviewed : turn.variant_draft_reviewed)
      ? <p>Open the statblock draft to review the mechanics.</p> : null;
    const showReplyPreview = !historicalAttempt && matchesSubmittedProseTurn(turn) && visibleReplyProse
      && (turn.lifecycle_status === "accepted" || turn.lifecycle_status === "running");
    const retryAvailability = isBuild && !historicalAttempt && turn.provenance.surface_id === "build"
      && (turn.lifecycle_status === "failed" || turn.lifecycle_status === "interrupted")
      ? buildRetryAvailability[buildRetryKey(turn, savedMessage?.revision)] : undefined;
    const retryUnavailableNotice = <p role="status">Retry is unavailable for this reply. Open Trace for details.</p>;
    const graphWrite = turn.graph_write_receipt ?? savedMessage?.graph_write_receipt;
    const graphWriteReply = graphWrite ? <>
      <p>{turn.assistant_text}</p>
      <p className="world-plan-agent-conversation__source-actions">
        <a href={"/graph?" + new URLSearchParams({world: turn.provenance.world_id, node: graphWrite.node_id})}>Open saved node</a>
        <a href={"/graph?" + new URLSearchParams({world: turn.provenance.world_id, edge: graphWrite.assertion_id})}>Open saved relationship</a>
      </p>
    </> : null;
    const notice = deliveryNotice(turn.lifecycle_status);
    const hasLightweightReply = Boolean(notice || pageSuggestion || turn.assistant_text || ['completed','failed','interrupted'].includes(turn.lifecycle_status));
    if (!history || fullTurns.get(turn.turn_id) !== turn || !("idempotency_key" in turn)) return <BuddyTurnInspection key={historicalAttempt ? turn.turn_id : undefined} worldId={verifiedWorldId ?? ''} conversationId={history?.conversation_id ?? ''} turnId={turn.turn_id} lifecycle={turn.lifecycle_status}>
      <article className={`world-plan-agent-conversation__turn world-plan-agent-conversation__turn--${turn.assistant_text ? 'complete' : turn.lifecycle_status}`} data-turn-id={turn.turn_id} data-sequence={turn.sequence} tabIndex={-1}>
        <div className="world-plan-agent-conversation__message world-plan-agent-conversation__message--user"><span className="world-plan-agent-conversation__speaker">You</span><p>{turn.user_text}</p>{turnReferences&&<SurfaceGraphReferenceInput worldId={verifiedWorldId??''} label="Message references" readOnly value={turnReferences.references} onChange={()=>{}}/>}</div>
        {renderTurnRetrieval(turn)}
        {(hasLightweightReply || showReplyPreview) && <div className="world-plan-agent-conversation__message world-plan-agent-conversation__message--assistant"
          {...(showReplyPreview ? previewAttributes : undefined)}
          data-build-reply-reading-space={showReplyPreview && replyReadingSpace || undefined}
          ref={node => {
            if (showReplyPreview) return observeReplyPreview(node);
            if (turn.lifecycle_status !== "completed" || turn.assistant_text?.trim() || pageSuggestion || reviewedDraftReply) {
              return observeSavedReply(node, turn, messagePage);
            }
          }}>
          <div className="world-plan-agent-conversation__reply-heading"><span className="world-plan-agent-conversation__speaker">Buddy</span></div>
          {graphWriteReply ?? (clarifyContextualQuery ? contextualQueryPrompt : choiceWorkbook && contextualChoiceRequests ? null : showReplyPreview ? streamedReplyText : reviewedDraftReply ?? (pageSuggestion ? pageSuggestion.element : turn.assistant_text ? savedMessage?.citation_preview?.status === 'ready' ? <SavedCitationAnswer evidenceScope={evidenceScope} warmFirst={warmFirst} key={`${scopeKey}:${turn.turn_id}`} preview={savedMessage.citation_preview} answer={turn.assistant_text} worldId={turn.provenance.world_id} turnId={turn.turn_id}/> : <WorldPlanAgentAnswer conversationReply answer={turn.assistant_text}/> : notice ? <p role="status">{notice}</p> : selectPassage || choiceWorkbook ? null : <p>{turn.lifecycle_status === 'completed' ? 'Open Details to inspect this reply.'
            : turn.lifecycle_status === 'accepted' || turn.lifecycle_status === 'running' ? 'Reply in progress.' : 'This reply did not finish.'}</p>))}
          {savedStatblockLinks}
          {draftEditor}
          {variantApproval}
          {choiceWorkbook}
          {!historicalAttempt && !clarifyContextualQuery && (isBuild || !isReadOnly) && !turn.assistant_text
            && ['failed','interrupted'].includes(turn.lifecycle_status)
            && (isBuild ? turn.provenance.surface_id === 'build'
              : turn.provenance.surface_id === 'plan' && turn.provenance.primary_work.object_id === documentId)
            && history?.active_conversation_id === history?.conversation_id
            && (retryAvailability === "unavailable" ? retryUnavailableNotice : <>
              <ConversationRecovery question={turn.user_text} blocked={composerBusy} label={isBuild ? "Retry" : undefined} onRetry={() => retrySavedMessage(turn)}/>
              {isBuild && retryAvailability !== "retry-only" && <details><summary>Original request options</summary>{selectPassage ? passagePrompt(() => retrySavedMessage(turn, "selection"))
                : <ConversationRecovery question={turn.user_text} blocked={composerBusy}
                    label="Resume original request" onRetry={() => retrySavedMessage(turn, "resume")}/>}</details>}
            </>)}
        </div>}
        <div className="world-plan-agent-conversation__turn-debug">{renderReplyDetails(turn, false, previousAttempts.length ? <details>
          <summary>Previous attempts · {previousAttempts.length}</summary>
          {openedTraceTurns[`${verifiedWorldId}\u001f${turn.turn_id}`] && previousAttempts.map(attempt => renderConversationEvent(attempt, [], true))}
        </details> : undefined, savedMessage?.citation_preview?.status === 'ready',
            savedMessage?.reply_object?.kind==='page_object'&&savedMessage.reply_object.object_kind==='connected_page'
              &&!isReadOnly&&scopeMatches&&history?.active_conversation_id===history?.conversation_id
              &&savedMessage.reply_object.source.surface_id===(isBuild?'build':'plan')
              &&savedMessage.reply_object.source.document_id===activeReviewDocumentId)}</div>
      </article></BuddyTurnInspection>;
    const replyText = turn.assistant_text ?? '';
    const completed=graphContextForTurn(turn)?.completion;
    const sourcedCompletion = completed?.schema === 'dmb_build_graph_reference_completion_v1'
      || completed?.schema === 'dmb_build_image_move_completion_v1'
      || completed?.schema === 'dmb_build_generated_image_completion_v1'
      || completed?.schema === 'dmb_plan_graph_need_clarification_v1' ? null : completed;
    const loreTitle = collaboration?.kind === 'lore_page' ? collaboration.destination.title : null;
    const loreDraftSuperseded = loreTitle !== null && history?.turns.some((later) => {
      if (later.sequence <= turn.sequence) return false;
      const next = graphContextForTurn(later)?.completion;
      return next?.schema === 'dmb_surface_native_completion_v1'
        && next.collaboration?.kind === 'lore_page'
        && next.collaboration.destination.title === loreTitle;
    });
    const context=graphContextForTurn(turn);
    const buildSource=(context?.receipt.schema==='dmb_surface_native_context_receipt_v1'||context?.receipt.schema==='dmb_build_pending_context_receipt_v1')&&context.receipt.work_context.surface_id==='build'
      ?context.receipt.work_context.source_basis:context?.schema==='dmb_build_graph_context_response_v1'?context.receipt.source_basis:null;
    const pageWorkPlan=turn.provenance.surface_id==='build'&&collaboration?.kind==='plan';
    // The immutable receipt records generation; proposal controls own current review state.
    const pageProposalAcknowledgment = Boolean(turn.plan_proposal) || graphContextForTurn(turn)?.completion?.schema === "dmb_build_authoring_completion_v1"
      && !rulesContextForTurn(turn);
    const citedContext=graphContextForTurn(turn);
    const buildCitedContext=citedContext?.schema==="dmb_build_graph_context_response_v1" ? citedContext : null;
    const citedCompletion=buildCitedContext?.completion && "source_citations" in buildCitedContext.completion
      ? buildCitedContext.completion : citedContext?.completion?.schema==="dmb_surface_source_completion_v1" ? citedContext.completion : null;
    const citedAnswer=!pageProposalAcknowledgment&&!rulesContextForTurn(turn)&&verifiedWorldId&&turn.assistant_text&&citedCompletion
      ? <SourceCitedAnswer evidenceScope={evidenceScope} warmFirst={warmFirst} answer={turn.assistant_text} completion={citedCompletion} worldId={verifiedWorldId} turnId={turn.turn_id}
          saved={buildCitedContext ? {targets:buildCitedContext.saved_source_sections??[],basis:buildCitedContext.receipt.source_basis,sourceName:buildCitedContext.saved_source_name??null} : undefined}/> : null;
    const hasSurfaceEvidence = !pageProposalAcknowledgment&&(graphContextForTurn(turn)?.completion?.schema === 'dmb_surface_native_completion_v1' || graphContextForTurn(turn)?.completion?.schema === "dmb_surface_evidence_completion_v1" || graphContextForTurn(turn)?.completion?.schema === "dmb_surface_evidence_completion_v2" || (graphContextForTurn(turn)?.completion?.schema === "dmb_surface_evidence_completion_v3" || (graphContextForTurn(turn)?.completion?.schema === "dmb_surface_evidence_completion_v4" || (graphContextForTurn(turn)?.completion?.schema === "dmb_surface_evidence_completion_v5" || (graphContextForTurn(turn)?.completion?.schema === "dmb_surface_evidence_completion_v6"||graphContextForTurn(turn)?.completion?.schema === "dmb_surface_evidence_completion_v7")))));
    const renderSurfaceEvidence = (citationsOnly = false) => <SurfaceEvidenceAnswer evidenceScope={evidenceScope} warmFirst={warmFirst && !citationsOnly} citationsOnly={citationsOnly} hasClarification={!!choiceWorkbook} completion={graphContextForTurn(turn)!.completion as import("../../api/types").SurfaceEvidenceCompletion|import("../../api/types").SurfaceNativeCompletionV1} buildSourceBasis={buildSource??undefined} nativeScope={(() => {
                  const receipt = graphContextForTurn(turn)?.receipt;
                  if (!receipt || !("native_query" in receipt) || !("authority" in receipt.native_query) || !receipt.native_query.authority) return undefined;
                  const {managed_world_id, native_world_id, binding_version, revision_id, scope_mode, campaign_id} = receipt.native_query.authority;
                  return {managed_world_id, native_world_id, binding_version, revision_id, scope_mode, campaign_id};
                })()}
                worldId={verifiedWorldId} turnId={turn.turn_id} composition={rulesContextForTurn(turn) ? {text:replyText,ranges:rulesContextForTurn(turn)!.accepted_binding.segment_map} : undefined}/>;
    const failed = turn.lifecycle_status !== "interrupted" && (isHistoryTurnFailureConfirmed(turn.turn_id)
      || isWorldHistoryTurnFailed(turn.turn_id) || turn.lifecycle_status === "failed");
    const interrupted = turn.lifecycle_status === "interrupted";
    const deliveryDiagnostic = (uncertainPlanNoticeRef.current?.turnId === turn.turn_id
      || (submittedMessage?.idempotencyKey && "idempotency_key" in turn
        && turn.idempotency_key === submittedMessage.idempotencyKey
        && turn.user_text === submittedMessage.message
        && uncertainPlanNoticeRef.current?.turnId === submittedMessage.id))
      ? uncertainPlanNoticeRef.current.message
      : null;
    const targetReceipt = historyTurnPlayableTargetLabel(turn);
    return (
      <BuddyTurnInspection key={historicalAttempt ? turn.turn_id : undefined} worldId={verifiedWorldId ?? ""}
        conversationId={history?.conversation_id ?? ""} turnId={turn.turn_id}
        lifecycle={turn.lifecycle_status}>
      <article
        className={`world-plan-agent-conversation__turn world-plan-agent-conversation__turn--${turn.assistant_text || hasObjectOnlyBuildReply(turn) ? "complete" : failed ? "failed" : interrupted || notice ? "interrupted" : "pending"}`}
        data-sequence={turn.sequence}
        data-turn-id={turn.turn_id}
        tabIndex={-1}
      >
        <div className="world-plan-agent-conversation__message world-plan-agent-conversation__message--user">
          <span className="world-plan-agent-conversation__speaker">You</span>
          <p>{turn.user_text}</p>
          {turnReferences&&<SurfaceGraphReferenceInput worldId={verifiedWorldId??''} label="Message references" readOnly value={turnReferences.references} onChange={()=>{}}/>}
        </div>
        {pendingRetryTurnId === turn.turn_id && !historicalAttempt && liveRetrieval?.turnId === submittedMessage?.id
          ? renderLiveRetrieval() : renderTurnRetrieval(turn)}
        {turn.assistant_text || hasObjectOnlyBuildReply(turn) || showReplyPreview ? (
          <div className="world-plan-agent-conversation__message world-plan-agent-conversation__message--assistant"
            {...(!turn.assistant_text && !hasObjectOnlyBuildReply(turn) ? previewAttributes : undefined)}
            data-build-reply-reading-space={showReplyPreview && replyReadingSpace || undefined}
            ref={node => turn.assistant_text || hasObjectOnlyBuildReply(turn)
              ? observeSavedReply(node, turn, history) : observeReplyPreview(node)}>
            <div className="world-plan-agent-conversation__reply-heading">
              <span className="world-plan-agent-conversation__speaker">Buddy</span>

              {loreTitle !== null && <header>
                <h3>{loreTitle}</h3>
                {loreDraftSuperseded
                  ? <p>Superseded by a later draft</p>
                  : !completed?.answer_segments?.length && <p>Blank draft</p>}
              </header>}
            </div>
            {!turn.assistant_text && !hasObjectOnlyBuildReply(turn) ? streamedReplyText : <>
            {graphWriteReply ?? (
            choiceWorkbook && contextualChoiceRequests ? null : reviewedDraftReply ? reviewedDraftReply : pageSuggestion ? pageSuggestion.element : turn.native_statement_context ? <NativeStatementAnswer context={turn.native_statement_context}
              worldId={turn.provenance.world_id} turnId={turn.turn_id}/> : hasSurfaceEvidence
              ? renderSurfaceEvidence()
              : citedAnswer ?? <WorldPlanAgentAnswer
              conversationReply
              answer={pageProposalAcknowledgment ? "Open the suggestion’s original page to review it." : replyText}
              inlineCitations={inlineSourceCitations(turn)}
              allowedInternalLinks={completed?.answer_segments?.flatMap(segment => segment.kind === "session_evidence_claim" ? ["/play?" + new URLSearchParams({world: turn.provenance.world_id,run: segment.run_id,evidence_revision:String(segment.review_revision)}).toString()] : [])}
              displaySegments={pageProposalAcknowledgment || rulesContextForTurn(turn) ? undefined : completed?.answer_segments?.map(segment => segment.text)}
            />)}
            {savedStatblockLinks}
            {!isReadOnly && turn.provenance.surface_id === "plan" && completed?.answer_segments
              ?.filter(segment => segment.kind === "proposal" && segment.label === "image_prompt")
              .map((segment, index) => <SurfaceImagePromptAction key={`${turn.turn_id}:image:${index}`} prompt={segment.text}
                unavailableReason={!scopeMatches || !pageReady || saveInFlight || turn.provenance.world_id !== worldId
                  || turn.provenance.primary_work.object_id !== documentId
                  || turn.provenance.primary_work.object_revision !== revision
                  ? "Open the original saved Plan revision to use this image prompt."
                  : imagePromptHost?.unavailableReason ?? (imagePromptHost ? null : "Open this Plan with Image Studio available to use the prompt.")}
                onOpen={imagePromptHost ? (prompt) => { if (imagePromptHost.open(prompt)) agent.setPaneOpen(false); } : undefined}
              />)}
            {rulesContextForTurn(turn) && <RulesAnswerEvidence active={visible && agent.paneState.isOpen} context={rulesContextForTurn(turn)!} answer={turn.assistant_text ?? ''} />}
            {verifiedWorldId&&buildSource&&collaboration?.kind==='relationship'&&<ConversationRelationshipReview
              worldId={verifiedWorldId} documentId={buildSource.document_id}
              source={{documentId:buildSource.document_id,revision:buildSource.registry_revision,contentSha256:buildSource.content_sha256}}
              proposal={collaboration}
              disabled={composerBusy||!isBuild||!visible||history?.active_conversation_id!==history?.conversation_id||buildMode?.savedSource?.documentId!==turn.provenance.primary_work.object_id}/>}
            {verifiedWorldId&&collaboration?.kind==='connected_page'&&(buildSource||!isBuild&&documentId&&turn.provenance.surface_id==='plan')&&<ConversationConnectedPageReview
              worldId={verifiedWorldId} documentId={isBuild?buildSource!.document_id:documentId!} turnId={turn.turn_id} proposal={collaboration} originalRequest={turn.user_text}
              disabled={composerBusy||!scopeMatches||!pageReady||!visible||isReadOnly||history?.active_conversation_id!==history?.conversation_id
                ||(isBuild?buildSource?.document_id:documentId)!==turn.provenance.primary_work.object_id}/>}
            {turn.plan_proposal&&editBridge&&namespace&&history?.conversation_id&&visible&&!isReadOnly
              &&turn.plan_proposal.capture.world_id===worldId&&turn.plan_proposal.capture.document_id===documentId?<PlanPageProposal
              key={`plan-page:${turn.plan_proposal.origin.action_id}`} proposal={turn.plan_proposal} bridge={editBridge}
              identity={{idempotencyKey:turn.plan_proposal.origin.idempotency_key,conversationId:history.conversation_id,pointerRevision:history.pointer_revision}}
              expectedBinding={{worldId,documentId:turn.plan_proposal.capture.document_id,threadId:history.conversation_id,namespace}}
              getBinding={()=>{const pointer=historySnapshotRef.current;return {
                mounted:latestRef.current.mounted&&latestRef.current.scopeMatches
                  &&pointer?.conversation_id===history.conversation_id&&pointer?.active_conversation_id===history.conversation_id
                  &&pointer?.pointer_revision===history.pointer_revision,
                verifiedWorldId:latestRef.current.verifiedWorldId,activeThreadId:pointer?.active_conversation_id??null,
                scope:latestRef.current.scope};}}
              disabled={!scopeMatches||history.active_conversation_id!==history.conversation_id}
              onVisible={()=>agent.setPaneOpen(false)}/>:null}
            {verifiedWorldId&&history?.conversation_id&&pageWorkPlan&&collaboration?.kind==='plan'?<StagedWorkPlan
              key={`page-plan:${verifiedWorldId}:${history.conversation_id}:${turn.turn_id}`}
              worldId={verifiedWorldId} documentId={turn.provenance.primary_work.object_id!} conversationId={history.conversation_id}
              turnId={turn.turn_id} source={replyText} steps={collaboration.steps} objective={'objective' in collaboration&&typeof collaboration.objective==='string'?collaboration.objective:''}
              bridge={isBuild&&buildMode?.savedSource?.documentId===turn.provenance.primary_work.object_id?buildMode.composeBridge??null:null}
              pointerRevision={history.pointer_revision}
              disabled={composerBusy||!isBuild||history.active_conversation_id!==history.conversation_id||buildMode?.savedSource?.documentId!==turn.provenance.primary_work.object_id}
              onVisible={()=>agent.setPaneOpen(false)}/>:null}
            {turn.lore_save_review && isBuild && !isReadOnly
              && turn.lore_save_review.conversation_id === history?.active_conversation_id
              && <button type="button" onClick={() => void openLoreSaveReview(turn)}>Go to review for {turn.lore_save_review.title}</button>}
            {loreTitle !== null && completed?.schema === 'dmb_surface_native_completion_v1'
              && verifiedWorldId && history?.conversation_id && !loreDraftSuperseded && isBuild
              && visible && !isReadOnly && history.active_conversation_id === history.conversation_id
              && <ConversationLorePageConfirmation
                key={turn.turn_id}
                worldId={verifiedWorldId} conversationId={history.conversation_id}
                turnId={turn.turn_id} completion={completed} disabled={composerBusy}
                digest={() => textSha256(canonicalJson(completed))}
              />}
            {draftEditor}
            {variantApproval}
            {choiceWorkbook}
            {verifiedWorldId && history?.conversation_id && !pageWorkPlan && !choiceWorkbook && <ConversationWorkbook
              key={`workbook:${verifiedWorldId}:${history.conversation_id}:${turn.turn_id}`}
              collaboration={collaboration?.kind === 'lore_page' ? undefined : collaboration}
              source={replyText} worldId={verifiedWorldId} conversationId={history.conversation_id}
              turnId={turn.turn_id} disabled={composerBusy}
              durable={turn.provenance.surface_id==='build'?{disabled:!isBuild||!visible||history.active_conversation_id!==history.conversation_id||buildMode?.savedSource?.documentId!==turn.provenance.primary_work.object_id,
                onContinue:(plan,dispatch,reference)=>{
                  const step=plan.steps.find(item=>item.step_id===dispatch.step_id);
                  if(!step)throw new Error('The continuation has no matching reviewed step.');
                  const expectedFence=buildPlacementFenceKey;
                  const expectedEpoch=buildPlacementEpoch;
                  queueSurfaceConversationRequest({id:`reviewed-plan:${dispatch.client_turn_id}`,worldId:plan.world_id,surfaceId:'build',objectId:plan.document_id,
                    message:dispatch.message,clientThreadId:dispatch.client_thread_id,turnId:dispatch.client_turn_id,
                    ...(reference?{reviewedStep:reference,reviewedKind:step.kind}:{}),...(dispatch.authored_references?{authoredReferences:dispatch.authored_references}:{}),
                    isCurrent:()=>latestRef.current.mounted&&latestRef.current.buildPlacementFenceKey===expectedFence&&latestRef.current.buildPlacementEpoch===expectedEpoch&&latestRef.current.verifiedWorldId===plan.world_id
                      &&latestRef.current.buildDocumentId===plan.document_id&&surfaceVisibleRef.current&&historySnapshotRef.current?.conversation_id===plan.conversation_id
                      &&historySnapshotRef.current?.active_conversation_id===plan.conversation_id});
                }}:undefined}
              onAdd={text=>{
                retireComposerReferenceSubmission();
                composerEditGenerationRef.current+=1;
                const answerOnOriginalPage = isBuild && !historicalAttempt
                  && buildMode?.savedSource?.documentId === turn.provenance.primary_work.object_id
                  && history.active_conversation_id === history.conversation_id
                  && turn.provenance.surface_id === 'build' && collaboration?.kind === 'questions';
                const message = answerOnOriginalPage
                  ? `Continue my original Build request using my answers below.\n\nOriginal request:\n${turn.user_text}\n\n${text}`
                  : text;
                setComposerMessage(current=>current.trim()?`${current}\n\n${message}`:message);
              }} />}
            </>}
          </div>
        ) : notice ? (
          <div className="world-plan-agent-conversation__turn-status" role="status">{notice}</div>
        ) : failed || interrupted ? (
          <div className="world-plan-agent-conversation__turn-status" ref={node => observeSavedReply(node, turn)}>
          {clarifyContextualQuery ? contextualQueryPrompt
            : !historicalAttempt && isBuild && turn.provenance.surface_id==='build'
            ? retryAvailability === "unavailable" || (!turn.retry_context?.eligible && turn.retry_context?.reason !== "send_again")
              ? retryUnavailableNotice : <>
                <ConversationRecovery question={turn.user_text} blocked={composerBusy} label={isBuild ? "Retry" : undefined} onRetry={() => retrySavedMessage(turn)}/>
                {turn.retry_context?.eligible && retryAvailability !== "retry-only" && <details><summary>Original request options</summary>{selectPassage
                  ? passagePrompt(async () => {setRetryPresentationOrigin({scopeKey,turnId:turn.turn_id});await retryBuildTurn(turn);})
                  : <ConversationRecovery question={turn.user_text} blocked={composerBusy}
                      label="Resume original request"
                      onRetry={async () => {setRetryPresentationOrigin({scopeKey,turnId:turn.turn_id});await retryBuildTurn(turn);}}/>}</details>}
              </>
            : !historicalAttempt && !isBuild && turn.provenance.surface_id === (isReadOnly ? "play" : "plan")
            && turn.provenance.primary_work.object_id === (isReadOnly ? playMode?.admittedRun?.runId : documentId)
            ? graphContextForTurn(turn)?.receipt.assembled_input.assembler_version==='reviewed_author_admission_v1'
              ? <p>Use “Try step again” in the saved reviewed plan to retain this step’s action.</p>
              : <ConversationRecovery question={turn.user_text} blocked={composerBusy}
                onRetry={async(question)=>{
                  setRetryPresentationOrigin({scopeKey,turnId:turn.turn_id});
                  if(isReadOnly)await submitPlay(undefined,false,question);
                  else await submit({preventDefault:()=>undefined},"discuss",question,turnReferences?.schema==='dmb_authored_references_v2'?turnReferences:null,turn.plan_requested_operation);
                }} /> : null}
          </div>
        ) : null}
        <div className="world-plan-agent-conversation__turn-debug">
          {renderReplyDetails(turn, true, <>
            <div className="world-plan-agent-conversation__reply-heading">
              {turn.lifecycle_status === "completed" && sourcedCompletion
                && replySourceLabel(sourcedCompletion.answer_context_status, turn.provenance.surface_id) ? (
                <span className="world-plan-agent-conversation__answer-basis" aria-label="Answer sources"
                  title={graphContextStatusLabel(sourcedCompletion.answer_context_status)}>
                  {sourcedCompletion.answer_basis === "mixed_evidence" && sourcedCompletion.answer_context_status.startsWith("graph_grounded")
                    ? `World evidence${sourcedCompletion.answer_context_status.endsWith("_partial") ? " · partial" : ""}`
                    : sourcedCompletion.answer_basis.endsWith("_plus_session_evidence") ? "Session evidence" : replySourceLabel(sourcedCompletion.answer_context_status, turn.provenance.surface_id)}
                </span>
              ) : null}
              {rulesContextForTurn(turn) && <span className="world-plan-agent-conversation__answer-basis" aria-label="Rules answer sources">
                {rulesContextForTurn(turn)!.accepted_binding.support_table.length ? 'Rules evidence' : 'Rules lookup: no evidence'}
              </span>}
            </div>
            {!historicalAttempt&&turn.retry_context&&<ConversationRetryAttempts context={turn.retry_context}/>}
            {failed || interrupted ? (
              <p role="status">
                {pendingRetryTurnId === turn.turn_id && !historicalAttempt
                  ? sending ? "Retrying your question…" : "Checking the retried request…"
                  : failed
                  ? turn.provenance.surface_id === "play" ? "Buddy couldn’t finish this reply. No Run change was applied." : turn.provenance.surface_id === "build" ? "Buddy couldn’t finish this reply. Your saved source was not changed." : "Buddy couldn’t finish this reply. Your Plan was not changed."
                  : turn.provenance.surface_id === "play" ? "This reply stopped before it finished. No Run change was applied." : turn.provenance.surface_id === "build" ? "This reply stopped before it finished. Your saved source was not changed." : "This reply stopped before it finished. Your Plan was not changed."}
              </p>
            ) : null}
            {openedTraceTurns[`${verifiedWorldId}\u001f${turn.turn_id}`] && previousAttempts.length && !turn.retry_context ? <details>
              <summary>Previous attempts · {previousAttempts.length}</summary>
              {previousAttempts.map(attempt => renderConversationEvent(attempt, [], true))}
            </details> : null}
            {pendingRetryTurnId === turn.turn_id && !historicalAttempt && (uncertainPlayNoticeRef.current || uncertainPlanNoticeRef.current)
              ? <p>{uncertainPlayNoticeRef.current?.message ?? uncertainPlanNoticeRef.current?.message}</p> : null}
            {deliveryDiagnostic ? <p className="world-plan-agent-conversation__context">Delivery · {deliveryDiagnostic}</p> : null}
            {targetReceipt ? (
              <p role={targetReceipt.startsWith("Target receipt unavailable") ? "alert" : "note"}>{targetReceipt}</p>
            ) : null}
          </>, false, false, <>
            {hasSurfaceEvidence && turn.lifecycle_status === "completed" && renderSurfaceEvidence(true)}
            {renderSourceActions(turn)}
          </>)}
        </div>
      </article>
      </BuddyTurnInspection>
    );
  };
  const displayedConversation = [
    ...groupConversationAttempts(conversationDisplay.events,
      event => event.kind === "world" ? event.turn : null,
      new Set(buildCompose.items.map(item=>item.afterSequence)), event => {
        if (event.kind !== 'world' || !messagePage) return null;
        const row = savedMessages.get(event.turn);
        if (!row?.retry_lineage) return null;
        return {...row.retry_lineage, world_id: messagePage.world_id, conversation_id: messagePage.conversation_id!};
      })
      .map(({item:event,previous,historical}, index) => ({
        key: event.kind === "world" ? `world:${!historical && matchesSubmittedProseTurn(event.turn) ? submittedMessage!.id : event.turn.turn_id}` : `proposal:${event.turn.turnId}`,
        order: event.kind === "world" ? event.turn.sequence : event.position.afterSequence + .25,
        ordinal: index, element: historical
          ? <details><summary>Earlier attempt of a request with a later response</summary>{renderConversationEvent(event,previous,true)}</details>
          : renderConversationEvent(event, previous),
      })),
    ...buildCompose.items.filter(item => !item.originTurnId || !displayHistory?.turns.some(turn => turn.turn_id === item.originTurnId))
      .map((item, index) => ({ order: item.afterSequence + .5, ordinal: index, key: `compose:${item.key}`, element: item.element })),
  ].sort((left, right) => left.order - right.order || left.ordinal - right.ordinal);
  const awaitingVerifiedBuildAnswer = pendingPlayTurn
    && pendingPlayTurn.request.turn_id === buildReplyAwaitingHistory.current;
  const recoveryRecordCount = savedAskRecords.length + pendingCommands.filter((item) => item.envelope !== null || item.error).length
    + pendingAsks.filter((item) => item.error).length;
  const pendingNewConversation = pendingCommands.some((item) => item.envelope !== null);
  const libraryWriteDisabledReason = conversationSwitching ? "A conversation action is in progress." : newConversationSending
    ? "A new conversation is already starting."
    : surfacePreparing || sending || composing || Boolean(pendingPlayLoadError)
        || Boolean(sharedConversation?.pendingTurn && sharedConversation.pendingTurn.turnId !== pendingPlayTurn?.request.turn_id)
      ? "Wait for the current message to finish."
      : historyLoading ? "Conversation history is still loading."
        : !history ? historyError ? "Conversation history is unavailable. Refresh it and try again."
          : "Conversation history is not ready yet." : null;
  const newConversationDisabledReason = libraryWriteDisabledReason ?? (pendingNewConversation
    ? "A previous new-conversation request is awaiting confirmation. Check its status before starting another."
    : null);

  async function mutateLibrary<T>(worldId: string, mutate: () => Promise<T>, operation: "reopen" | ConversationLifecycleOperation) {
    const blocker = operation === "delete" || operation === "reopen" ? libraryWriteDisabledReason : newConversationDisabledReason;
    if(conversationSwitchRef.current||blocker||worldId!==verifiedWorldId)throw new Error(blocker??'Refresh conversation history and try again.');
    conversationSwitchRef.current=true;setConversationSwitching(true);
    try{
      const result=await mutate();
      if(latestRef.current.mounted&&latestRef.current.verifiedWorldId===worldId){
        historyGenerationRef.current++;historySnapshotRef.current=null;setHistory(null);
        setContinuationOfActionId(null);setConversationActions([]);setSourcePassage(null);
        setHistoryRefreshNonce(v=>v+1);
        if(operation==="reopen")setLibraryOpen(false);
        setConversationNotice(null);
      }
      return result;
    }catch(reason){if(latestRef.current.mounted&&latestRef.current.verifiedWorldId===worldId){setHistoryRefreshNonce(v=>v+1);setConversationNotice('Checking which conversation is current. Your unsent message was kept.');}throw reason;}
    finally{conversationSwitchRef.current=false;if(latestRef.current.mounted)setConversationSwitching(false);}
  }

  async function continueConversation(command:ResumeConversationCommand,operation:'reopen'|ConversationLifecycleOperation='reopen'){
    await mutateLibrary(command.world_id,
      ()=>operation==='reopen'?resumeConversation(command):changeConversationLifecycle(command,operation),
      operation);
  }

  function changeManyConversations(plan:BulkConversationPlan,isCurrent:()=>boolean){
    return mutateLibrary(plan.worldId,()=>runBulkConversationLifecycle(plan,isCurrent),plan.operation);
  }
  const activityInComposer = activityBusy || activityLifecycle !== 'completed'
    || Boolean(presentationHosts && !presentationHosts.header);
  const replyActivity = activityTurnId && verifiedWorldId && activityHistory?.conversation_id
    && !openedTraceTurns[`${verifiedWorldId}\u001f${activityTurnId}`] ? <BuddyTurnInspection
    key={`activity:${verifiedWorldId}:${activityHistory.conversation_id}:${activityTurnId}`}
    worldId={verifiedWorldId} conversationId={activityHistory.conversation_id} turnId={activityTurnId}
    lifecycle={activityLifecycle}>
    <BuddyActivity worldId={verifiedWorldId} conversationId={activityHistory.conversation_id} turnId={activityTurnId} lifecycle={activityLifecycle}
      onInspect={() => {
        setOpenedTraceTurns(current => ({...current, [`${verifiedWorldId}\u001f${activityTurnId}`]: true}));
        requestAnimationFrame(() => document.getElementById(`buddy-details-${activityTurnId}`)?.scrollIntoView?.({block: 'nearest'}));
      }} />
  </BuddyTurnInspection> : activityBusy ? <div className="world-plan-agent-conversation__working" role="status">Getting things ready…</div> : null;
  const newConversationButton = (
    <><button type="button" className="conversation-dock__icon-button"
      aria-label="Conversation history" title="Conversation history" data-focus-label="Conversation history"
      onClick={()=>setLibraryOpen(true)}>
      <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor"
        strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        <path d="M3 12a9 9 0 1 1 2.6 6.4M3 12V6m0 6h6m3-4v4l3 2" />
      </svg>
    </button><span ref={setReferenceTriggerHost}/><button
      className={presentationHosts || isReadOnly ? "conversation-dock__icon-button" : undefined}
      type="button"
      onClick={startNewConversation}
      disabled={newConversationDisabledReason !== null}
      aria-label="New conversation"
      title={newConversationDisabledReason ?? "New conversation"}
      aria-describedby={newConversationDisabledReason ? "world-plan-new-conversation-disabled-reason" : undefined}
    >
      {newConversationSending ? "…" : (presentationHosts || isReadOnly) ? <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 5v14M5 12h14" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg> : "New conversation"}
    </button>
  </>);
  const headerActions = (
    <div className="world-plan-agent-conversation__actions">
            {localOperator && <button type="button" aria-expanded={settingsOpen} aria-controls="world-plan-agent-settings" onClick={() => setSettingsOpen((open) => !open)}>
              {settingsOpen ? "Close settings" : "Settings"}
            </button>}
            {!isReadOnly && (!presentationHosts || presentationHosts.newConversation === undefined) ? newConversationButton : null}
            {newConversationDisabledReason ? (
              <p id="world-plan-new-conversation-disabled-reason" className="world-plan-agent-conversation__management-reason" role="note">
                Unavailable right now: {newConversationDisabledReason}
              </p>
            ) : null}
          </div>
  );
  const buildContextDetails = <><LoadedWorldGraphExplorer />{buildMode?.savedSource ? <p>Buddy uses the saved source “{buildMode.savedSource.title}”. Unsaved edits stay in the editor. Source material is separate from admitted World Graph facts.</p> : null}
    <button type="button" aria-pressed={useWorldGraphForAsk} disabled={!buildMode?.savedSource} onClick={() => setUseWorldGraphForAsk(value => !value)}>
      Use {worldName} facts · {useWorldGraphForAsk ? "On" : "Off"}</button></>;
  const playContextDetails = <><p>Buddy uses the verified current World Run. Each submitted turn keeps its original moment.</p>
    <button type="button" aria-pressed={useWorldGraphForAsk} disabled={!playMode?.admittedRun}
      onClick={() => setUseWorldGraphForAsk(value => !value)}>{`Use ${worldName} facts · ${useWorldGraphForAsk ? "On" : "Off"}`}</button></>;
  const targetWarnings = effectiveEditTargetStale && !playableEditTarget ? (
    <p className="world-plan-agent-conversation__target-warning" role="alert">
      Select the scene again before asking or proposing changes.
    </p>
  ) : (
    <>
      {playableTargetStale && (
        <p className="world-plan-agent-conversation__target-warning" role="alert">
          The Ask target is stale. Select it again before asking.
        </p>
      )}
      {effectiveEditTargetStale && (
        <p className="world-plan-agent-conversation__target-warning" role="alert">
          The edit target is stale. Select it again before composing a proposal.
        </p>
      )}
    </>
  );
  const working = worldOnly ? readWorkingTarget?.() : null;
  const hasDraft = working && working.worldId === verifiedWorldId && working.account === account
    && working.surface === (isBuild ? "build" : "plan") && working.state === "populated";
  const contextDetails = worldOnly ? <><LoadedWorldGraphExplorer />
    <p>Buddy can use {worldName} lore and conversation history. {hasDraft ? "Mention this draft or the selected text to include an excerpt in your question." : "No page text is included."}</p></> : isBuild ? buildContextDetails : isReadOnly ? playContextDetails : (
    <div className="world-plan-agent-conversation__header-context" role="group" aria-label="What Buddy uses and where changes go">
          <section className="world-plan-agent-conversation__context-section" aria-label="Question sources">
            <LoadedWorldGraphExplorer />
            <h3>Answers use</h3>
            <p className="world-plan-agent-conversation__context-summary">
              The saved Plan{playableTarget ? "" : " in full"}.
            </p>
            <button
              className="world-plan-agent-conversation__world-context-toggle"
              type="button"
              aria-pressed={useWorldGraphForAsk}
              disabled={!scopeMatches || !verifiedWorldId}
              onClick={() => setUseWorldGraphForAsk((enabled) => !enabled)}
              title={`Choose whether Buddy can use established facts from ${worldName} in a new question.`}
            >
              {`Use ${worldName} facts · ${useWorldGraphForAsk ? "On" : "Off"}`}
            </button>
            <p className="world-plan-agent-conversation__context-summary">Allows World retrieval. Each reply shows which sources it used.</p>
            {playableTarget ? (
              <div role="group" aria-label="Question focus" className="world-plan-agent-conversation__context-target">
                <span>Focus: {playableTargetLabel || playableTarget.id.replace(/^[^:]+:/, "")}</span>
                <button type="button" aria-label="Clear Ask target" onClick={onClearPlayableTarget}>Clear focus</button>
              </div>
            ) : null}
          </section>
          <section className="world-plan-agent-conversation__context-section" aria-label="Plan changes">
            <h3>Plan changes</h3>
            <p className="world-plan-agent-conversation__context-summary">
              Buddy will propose changes to {effectiveEditTarget ? "the selected card" : editorSelectionActive ? "the selected text" : "the cursor in the Plan"} and show a preview before you apply them.
            </p>
            {effectiveEditTarget ? (
              <div role="group" aria-label="Selected change target" className="world-plan-agent-conversation__context-target">
                <span>Target: {(playableEditTarget ? playableEditTargetLabel : playableTargetLabel) || effectiveEditTarget.id.replace(/^[^:]+:/, "")}</span>
                {playableEditTarget ? <button type="button" aria-label="Clear edit target" onClick={onClearPlayableEditTarget}>Clear target</button> : null}
              </div>
            ) : null}
          </section>
          {!presentationHosts?.messages && !presentationHosts?.composer && targetWarnings}
        </div>
  );
  const connectionSettings = (
      <section id="world-plan-agent-settings" className="world-plan-agent-conversation__settings" aria-label="Local operator Agent and Graph authorization">
        <h3>Local connection</h3>
        <button type="button" onClick={() => setSettingsOpen(false)}>Close connection settings</button>
        <button type="button" onClick={connectGraphSession}>Connect local session</button>
        <button type="button" onClick={clearGraphSession}>Revoke local session</button>
        <p role="note">This connects this browser to your local Buddy server. Once connected, it stays connected across reloads.</p>
        {graphCredentialStatus ? <p role="status">{graphCredentialStatus}</p> : null}
      </section>
  );
  const managementDetails = (<>
      {!activityInComposer && replyActivity}
      {verifiedWorldId&&<><button type="button" onClick={()=>setLibraryOpen(true)}>Conversations…</button>
        {history?.world_id===verifiedWorldId&&history.conversation_id&&<ConversationExport key={`${verifiedWorldId}:${history.conversation_id}`} worldId={verifiedWorldId} conversationId={history.conversation_id}/>}
        {libraryOpen&&<ConversationLibrary key={verifiedWorldId} worldId={verifiedWorldId} onClose={()=>setLibraryOpen(false)} pointer={history?{revision:history.pointer_revision,activeId:history.active_conversation_id}:undefined} onContinue={continueConversation} onLifecycle={(command,operation)=>continueConversation(command,operation)} onBulkLifecycle={changeManyConversations} onRefreshHistory={refreshWorldHistory} continueDisabledReason={libraryWriteDisabledReason} lifecycleDisabledReason={newConversationDisabledReason}/>}</>}

      {playMode ? <div role="group" aria-label="Play message action">
          <button type="button" aria-pressed={!playEditMode} onClick={() => setPlayEditMode(false)}>Discuss</button>
          <button type="button" aria-pressed={playEditMode} onClick={() => setPlayEditMode(true)} disabled={!playMode.sceneEditBridge}>Propose scene edit</button>
          {playEditMode ? <p>Review a change to the current scene in this session copy. The Plan stays intact.</p> : null}
        </div> : null}
      <BuddyReadiness worldId={verifiedWorldId ?? undefined} active={visible && agent.paneState.isOpen && Boolean(verifiedWorldId)} surface={isBuild ? "build" : isReadOnly ? "play" : "plan"}
        worldGraph={worldOnly || useWorldGraphForAsk} blockedReason={availability.blockedReason} />
      {localOperator && settingsOpen ? connectionSettings : null}
      {isReadOnly ? <details><summary>Advanced</summary>
        {playMode?.admittedRun ? <p>Run {playMode.admittedRun.runId} · revision {playMode.admittedRun.runRevision}</p> : null}
        <button type="button" onClick={refreshWorldHistory} disabled={historyLoading}>Refresh World history</button>
      </details> : null}
      <section className="world-plan-agent-conversation__tools" aria-label="Agent tools and access">
        <h3>Tools and access</h3>
        <p>Configured for this page. Each reply’s Prompt shows the tools actually exposed to the model.</p>
        <dl>
          <dt>Read saved page</dt><dd>{isBuild ? buildMode?.savedSource ? "Connected" : "Save or choose a page first" : isReadOnly ? currentReadOnlyContext ? "Connected" : "Open a Run first" : scopeMatches ? "Connected" : "Open a saved Plan first"}</dd>
          <dt>World Graph and sources</dt><dd>{worldOnly || useWorldGraphForAsk ? "Enabled" : "Off"}</dd>
          <dt>Propose page changes</dt><dd>{isBuild ? buildMode?.composeBridge ? "Editor connected; insertion is checked when sending. Preview and approval required." : "No editable page connected" : isReadOnly ? playMode?.sceneEditBridge ? "Current scene connected; preview and approval required. Changes save to the session copy." : "Open a saved session scene first" : editBridge ? "Preview and approval required" : "No editable Plan connected"}</dd>
          <dt>Generate images</dt><dd>{isBuild ? buildMode?.composeBridge ? "Prepare an image prompt from this page and conversation, then review it in Image Studio. Generate, Save and Insert are explicit." : "Open an editable saved page first." : "Not exposed on this surface."}</dd>
        </dl>
        <p>Enter to send · Shift+Enter for a new line.</p>
      </section>
      {referenceRecoveryCopies?.key===referenceScopeKey&&referenceRecoveryCopies.copies.length>0&&<details aria-label="Retained reference drafts"><summary>Retained reference drafts · {referenceRecoveryCopies.copies.length}</summary>{referenceRecoveryCopies.copies.map(copy=><details key={copy.key}><summary>Original reference draft</summary><pre>{copy.raw}</pre></details>)}</details>}
      {rejectedRequestError&&<p role="alert">{rejectedRequestError}</p>}
      {rejectedRequests?.world === verifiedWorldId && rejectedRequests.items.length > 0 && (
        <details aria-label="Retained rejected requests">
          <summary>Rejected messages · {rejectedRequests.items.length}</summary>
          {rejectedRequests.items.map(item => {
            const request = item.stored.request as WorldBuildAgentTurnRequestV1;
            const references = request.build_authored_references;
            return <article key={item.storageKey}>
              <p>{request.message}</p>
              {item.reasonCode === 'build_source_unavailable' && isBuild && (
                <button type="button" disabled={composerBusy || !buildMode?.savedSource
                  || buildMode.savedSource.documentId !== request.primary_work.object_id
                  || Boolean(composerMessage && composerMessage !== request.message)}
                  onClick={() => {
                    composerEditGenerationRef.current += 1;
                    setContinuationOfActionId(null);
                    setComposerIntentCorrection(null);
                    retireComposerReferenceSubmission();
                    setComposerMessage(request.message);
                    setError(null);
                    setConversationNotice('Message restored. Review it and send against the current saved page.');
                  }}>
                  Restore message to composer
                </button>
              )}
              {references && <SurfaceGraphReferenceInput worldId={request.owner_scope.world_id}
                label="Rejected request Graph context" readOnly value={references.references} onChange={() => {}} />}
              <details><summary>Original request</summary><pre>{item.stored.serialized}</pre></details>
            </article>;
          })}
        </details>
      )}
      {keptTurns?.world === verifiedWorldId && (keptTurns.items.length > 0 || keptTurns.issues > 0) ? <details aria-label="Requests kept for later">
        <summary>Kept for later · {keptTurns.items.length}</summary>
        <p>These exact requests remain available for review. Keeping a copy does not cancel or retry it.</p>
        {keptTurns.issues > 0 ? <p role="alert">{keptTurns.issues} retained request {keptTurns.issues === 1 ? 'copy needs' : 'copies need'} inspection. The original bytes were kept.</p> : null}
        {keptTurns.items.map(stored => {
          const request = stored.request;
          const refs = request.surface.surface_id === 'play'
            ? (request as WorldPlayAgentTurnRequestV1).authored_references
            : (request as WorldBuildAgentTurnRequestV1).build_authored_references;
          return <article key={request.turn_id} aria-label={`Kept ${request.surface.surface_id} request`}>
            <p>{request.message}</p>
            {refs ? <SurfaceGraphReferenceInput worldId={request.owner_scope.world_id} label="Kept request references" readOnly value={refs.references} onChange={() => {}}/> : null}
            <details><summary>Original request</summary><pre>{stored.serialized}</pre></details>
            <button type="button" onClick={() => restoreKeptTurn(stored)} disabled={sending || requestRef.current !== null || Boolean(sharedConversation?.pendingTurn || pendingPlayTurn || pendingPlayLoadError) || buildCompose.busy || playCompose.busy}>Restore request</button>
            <button type="button" onClick={() => editKeptTurnCopy(stored)} disabled={composerBusy || Boolean(composerMessage)
              || Boolean(sharedConversation?.pendingTurn || pendingPlayTurn || pendingPlayLoadError)
              || (request.surface.surface_id === 'build'
                ? !isBuild || buildMode?.savedSource?.documentId !== request.primary_work.object_id
                : !isReadOnly || playMode?.admittedRun?.runId !== request.primary_work.object_id)
              || !composerReferenceState.draft || composerReferenceState.key !== referenceScopeKey
              || Boolean(composerReferenceState.draft.references.length)}>Edit a copy</button>
          </article>;
        })}
      </details> : null}
      {pendingPlayTurn && !sending && requestRef.current === null ? <section className="world-plan-agent-conversation__recovery-notice" aria-label={awaitingVerifiedBuildAnswer ? "Saved reply status" : "Saved turn recovery"}>
        {awaitingVerifiedBuildAnswer ? <p role="status">Checking the saved reply…</p>
          : <p>This request needs recovery. You can check its saved status or retry the exact request.</p>}
        <details><summary>Saved request details</summary>
          <p>{pendingPlayTurn.request.message}</p>
          {uncertainPlayNoticeRef.current?.turnId === pendingPlayTurn.request.turn_id
            ? <p>{uncertainPlayNoticeRef.current.message}</p> : null}
          {pendingPlayTurn.request.surface.surface_id==='build'&&(pendingPlayTurn.request as WorldBuildAgentTurnRequestV1).build_authored_references&&<SurfaceGraphReferenceInput worldId={pendingPlayTurn.request.owner_scope.world_id} label="Saved request Graph context" readOnly value={(pendingPlayTurn.request as WorldBuildAgentTurnRequestV1).build_authored_references!.references} onChange={()=>{}}/>}
          {pendingPlayTurn.request.surface.surface_id==='play'&&(pendingPlayTurn.request as WorldPlayAgentTurnRequestV1).authored_references&&<SurfaceGraphReferenceInput worldId={pendingPlayTurn.request.owner_scope.world_id} label="Saved request references" readOnly value={(pendingPlayTurn.request as WorldPlayAgentTurnRequestV1).authored_references!.references} onChange={()=>{}}/>}
          <p>Request: {pendingPlayTurn.request.turn_id} · Source: {pendingPlayTurn.request.primary_work.object_id} · Revision: {pendingPlayTurn.request.primary_work.expected_revision}</p>
          {pendingPlayTurn.request.primary_work.kind === "build" ? <p>Source digest: {pendingPlayTurn.request.primary_work.expected_content_sha256}</p> : null}
        </details>
        <button type="button" onClick={refreshWorldHistory} disabled={historyLoading}>Refresh World history</button>
        {!awaitingVerifiedBuildAnswer && <button type="button" onClick={() => { void dispatchSavedPlayTurn(pendingPlayTurn); }} disabled={sending || buildCompose.busy || requestRef.current !== null}>
          Retry exact saved turn
        </button>}
      </section> : null}

      {otherLocalProposals.length ? (
        <details className="world-plan-agent-conversation__local-activity" aria-label="Other local Plan proposals">
          <summary>Other local proposals · {otherLocalProposals.length}</summary>
          <p className="world-plan-agent-conversation__context">
            These browser-saved proposals could not be matched to this World conversation. They are kept separate and are not current Plan actions.
          </p>
          {otherLocalProposals.map((turn) => renderProposalEvent(
            turn,
            localProposalPositionsByTurnId.get(turn.turnId) ?? null,
            true,
          ))}
        </details>
      ) : null}
      {recoveryRecordCount ? (
      <>
      {unconfirmedAskCount > 0 ? (
        <div className="world-plan-agent-conversation__recovery-notice" role="status">
          <span>{unconfirmedAskCount} saved Ask outcome{unconfirmedAskCount === 1 ? " needs" : "s need"} a history check. Nothing will be resent.</span>
          <button type="button" onClick={refreshWorldHistory} disabled={historyLoading || !scopeMatches}>Refresh World history</button>
        </div>
      ) : null}
      <details className="world-plan-agent-conversation__recovery-details">
        <summary>{unconfirmedAskCount > 0
          ? `Needs attention · ${unconfirmedAskCount} outcome${unconfirmedAskCount === 1 ? "" : "s"} unconfirmed`
          : `Saved request recovery · ${recoveryRecordCount}`}</summary>
      {pendingCommandLoadError ? <p role="alert">{pendingCommandLoadError}</p> : null}
      {pendingCommands.some((item) => item.error) ? (
        <section aria-label="Unreadable New Conversation recovery">
          <h3>Saved New Conversation command needs attention</h3>
          {pendingCommands.filter((item) => item.error).map((item) => (
            <p key={item.storageKey} role="alert">{item.error}</p>
          ))}
        </section>
      ) : null}
      {pendingCommands.some((item) => item.envelope) ? (
        <section aria-label="Pending New Conversation recovery">
          <h3>Pending New Conversation</h3>
          <p>Resolve verifies an existing result or retires an unexecuted request so it cannot run later. It does not start a new conversation.</p>
          <p>A prior command has an uncertain outcome. Check its saved receipt without resending. An explicit retry keeps its original command ID and pointer snapshot.</p>
          {pendingCommands.filter((item): item is StoredPendingNewConversation & { envelope: WorldPlanPendingNewConversation } => item.envelope !== null)
            .map((item) => (
              <div key={item.storageKey}>
                <p>Command {item.envelope.request.command_id} · original pointer revision {item.envelope.request.expected_pointer_revision}</p>
                <button type="button" disabled={commandStatusChecking || newConversationSending || sending || composing}
                  onClick={() => { void checkNewConversationCommand(item); }}>
                  {commandStatusChecking ? "Checking status…" : "Check saved New Conversation status"}
                </button>
                <button type="button" disabled={commandStatusChecking || newConversationSending || sending || composing}
                  onClick={() => { void resolveSavedCommand(item, "resolve"); }}>Resolve saved New Conversation request</button>
                <button type="button" disabled={commandStatusChecking || newConversationSending || sending || composing}
                  onClick={() => { void resolveSavedCommand(item, "lookup"); }}>Check saved resolution record</button>
                <button type="button" disabled={commandStatusChecking || newConversationSending || sending || composing}
                  onClick={() => { void sendNewConversationCommand(item); }}>Retry saved New Conversation command</button>
              </div>
            ))}
        </section>
      ) : null}
      {blockedResolution ? <section aria-label="Blocked request acknowledgement">
        <p>This submitted request cannot execute: its command ID is occupied by a different immutable binding. Acknowledging clears only the matching saved request; its operation identity, the successful command and all history remain intact.</p>
        <button type="button" disabled={commandStatusChecking} onClick={() => settleCommandResolution(blockedResolution)}>Acknowledge blocked submitted request</button>
      </section> : null}
      {pendingAskLoadError ? <p role="alert">{pendingAskLoadError}</p> : null}
      {pendingAsks.some((item) => item.error) ? (
        <section aria-label="Unreadable Ask recovery">
          <h3>Saved Ask needs attention</h3>
          {pendingAsks.filter((item) => item.error).map((item) => (
            <p key={item.storageKey} role="alert">{item.error} The original bytes remain in browser storage.</p>
          ))}
        </section>
      ) : null}
      {pendingAsks.some((item) => item.envelope) ? (
        <section
          className="world-plan-agent-conversation__recovery"
          aria-label={confirmedFailureCount > 0 ? "Saved Ask recovery records" : "Pending Ask recovery"}
        >
          <h3>{confirmedFailureCount > 0
            ? `Ask recovery · ${unconfirmedAskCount} outcome${unconfirmedAskCount === 1 ? "" : "s"} unconfirmed · ${confirmedFailureCount} recorded failure${confirmedFailureCount === 1 ? "" : "s"} · ${savedAskRecords.length} saved`
            : `Pending recovery · ${savedAskRecords.length}`}</h3>
      {pendingAsks.some((item) => item.envelope !== null) ? (
            <p>{confirmedFailureCount > 0
              ? `${unconfirmedAskCount} Ask outcome${unconfirmedAskCount === 1 ? " remains" : "s remain"} unconfirmed in saved World history; ${confirmedFailureCount} failed turn${confirmedFailureCount === 1 ? " is" : "s are"} already recorded. All ${pendingAskRecords.length} Ask records remain saved. Refresh never reposts them.`
              : "Saved Asks stay in browser storage. Saved World history may confirm completion or record a failure; Refresh never reposts them."}</p>
          ) : null}
          {pendingAsks.filter((item): item is StoredPendingAsk & { envelope: WorldPlanPendingAskEnvelope } => item.envelope !== null)
            .map((item) => {
              const graphAsk = Boolean(item.envelope.request.plan_context_policy);
              const terminalFailureConfirmed = isPendingAskFailureConfirmed(item);
              return (
                <details key={item.storageKey}>
                  <summary>
                    {graphAsk ? "Graph Ask" : "Ask"} · {item.envelope.request.turn_id}
                    {terminalFailureConfirmed ? " · failure confirmed" : ""}
                  </summary>
                  <p>{item.envelope.request.message}</p>
                  {item.envelope.request.authored_references&&<SurfaceGraphReferenceInput worldId={item.envelope.origin.worldId} label="Saved request references" readOnly value={item.envelope.request.authored_references.references} onChange={()=>{}}/>}
                  <p>Turn ID · <code>{item.envelope.request.turn_id}</code></p>
                  <p>Status · {terminalFailureConfirmed
                    ? "terminal failure confirmed in saved World history"
                    : "outcome not confirmed in saved World history"}</p>
                  <p>Plan object revision {item.envelope.origin.objectRevision} · content revision {item.envelope.origin.revisionN} · conversation {item.envelope.origin.conversationId ?? "not yet active"}</p>
                  <p role="status">{terminalFailureConfirmed
                    ? "Saved World history records this turn as failed. The saved recovery record is preserved; Refresh will not repost it."
                    : "Saved World history has not confirmed this Ask. Refresh checks its original conversation and Plan basis without reposting it."}</p>
                </details>
              );
            })}
        </section>
      ) : null}
      </details>
      </>
      ) : pendingCommandLoadError || pendingAskLoadError ? (
        <details className="world-plan-agent-conversation__recovery-details">
          <summary>Saved request recovery · needs attention</summary>
          {pendingCommandLoadError ? <p role="alert">{pendingCommandLoadError}</p> : null}
          {pendingAskLoadError ? <p role="alert">{pendingAskLoadError}</p> : null}
        </details>
      ) : null}
      <details className="world-plan-agent-conversation__advanced">
        <summary>Advanced details</summary>
        <div className="world-plan-agent-conversation__advanced-content">
          {playableTarget ? (
            <section aria-label="Ask target details">
              <h3>Ask source</h3>
              <p>Ask uses the committed Plan. Unsaved editor changes are excluded; the selected card identifies the Ask target.</p>
              {playableTargetBasis ? (
                <p>Card basis · object revision {playableTargetBasis.revision} · SHA-256 <code>{playableTargetBasis.contentSha256}</code></p>
              ) : <p>The selected card basis is still being verified.</p>}
            </section>
          ) : null}
          {playableEditTarget ? (
            <section aria-label="Edit target details">
              <h3>Edit source</h3>
              <p>
                This proposal uses the {playableEditTargetDirty ? "unsaved Plan draft" : "current Plan draft"}.
                Apply changes only the mounted draft; Save keeps the changes.
              </p>
            </section>
          ) : null}
          <button
            type="button"
            aria-pressed={traceVisible}
            disabled={sending || composing || requestRef.current !== null || proposalRequestRef.current !== null}
            onClick={toggleTraceVisibility}
          >
            {traceVisible ? "Hide trace details" : "Show trace details"}
          </button>
          {localOperator ? <section aria-label="Plan edit action status">
            <h3>Plan edit activity</h3>
            <button type="button" onClick={() => { void refreshActionHistory(); }} disabled={!scopeMatches || composing}>
              Refresh action status
            </button>
            {actionHistoryError ? <p role="alert">{actionHistoryError}</p> : null}
            {actionHistory.length ? (
              <ol>
                {actionHistory.map((action) => (
                  <li key={action.action_id}>
                    <strong>{action.status}</strong> · {action.instruction}
                    <ActionPromptInspector worldId={action.basis.world_id} actionId={action.action_id} />
                    {action.status !== "completed" && <ActionTerminalDiagnostic worldId={action.basis.world_id} actionId={action.action_id} />}
                    {action.playable_target_receipt ? (
                      <p className="world-plan-agent-conversation__context">
                        Target · {action.playable_target_receipt.kind} {action.playable_target_receipt.id}
                        · {action.playable_target_receipt.marker_grammar_version}
                        · {action.playable_target_receipt.body_scope}
                        · body SHA-256 <code>{action.playable_target_receipt.target_body_sha256}</code>
                      </p>
                    ) : null}
                    {action.status === "completed" && action.assistant_summary
                      ? <p>{action.assistant_summary}</p>
                      : action.status === "pending"
                        ? <p>This action is still running; it will not be dispatched again.</p>
                        : action.status === "indeterminate"
                          ? <p>The outcome is unknown. Start a new edit action if you still want to try again.</p>
                          : action.status === "failed"
                            ? <p>This action failed. Start a new edit action to try again.</p>
                            : null}
                    {action.status !== "pending" ? (
                      <button
                        type="button"
                        disabled={composing || currentReview !== null}
                        onClick={() => {
                          proposalIntentRef.current = null;
                          retireComposerReferenceSubmission();
                          setComposerMessage(action.instruction);
                          setComposerIntent("propose");
                          setEditError(null);
                        }}
                      >
                        Continue with a new edit
                      </button>
                    ) : null}
                  </li>
                ))}
              </ol>
            ) : <p>No recent Plan edit actions.</p>}
          </section> : null}
          {legacyThreadForDisplay?.turns.length ? (
            <section aria-label="Local-only legacy Plan history">
              <h3>Older local-only Plan history</h3>
              <p>This browser copy is not server-confirmed and is never used as conversation or proposal context.</p>
              <button type="button" onClick={exportLegacyLocalHistory}>Export local history JSON</button>
              <ol>
                {[...legacyThreadForDisplay.turns].reverse().map((turn) => (
                  <li key={turn.turnId}>
                    <p><strong>You:</strong> {turn.question}</p>
                    <div><strong>Local response{turn.planEdit ? " · Plan proposal" : ""}:</strong><WorldPlanAgentAnswer answer={turn.answer} /></div>
                    {turn.planEdit ? (
                      <p className="world-plan-agent-conversation__context">
                        Plan proposal · {turn.planEdit.applied ? "Applied to the local draft" : "Not applied"}
                      </p>
                    ) : null}
                    {turn.agentTurnResolved?.surfaceId === "plan" ? (
                      <p className="world-plan-agent-conversation__context">
                        Legacy local summary · committed revision {turn.agentTurnResolved.revisionUsed}; not part of server history.
                      </p>
                    ) : null}
                    {turn.trace && traceVisible ? <AgentTraceInspector trace={turn.trace} /> : null}
                  </li>
                ))}
              </ol>
            </section>
          ) : null}
          {proposalThreadForDisplay?.turns.some((turn) => turn.trace) ? (
            <section aria-label="Proposal trace details">
              <h3>Proposal traces</h3>
              {[...proposalThreadForDisplay.turns].reverse().filter((turn) => turn.trace && traceVisible).map((turn) => (
                <div key={turn.turnId}>
                  <p>{turn.question}</p>
                  <AgentTraceInspector trace={turn.trace!} />
                </div>
              ))}
            </section>
          ) : null}
        </div>
      </details>
    </>);
  const citationTarget = !isReadOnly && scopeMatches && !authorizationBlocked && !guestBuildActive()
    ? sceneCitationTarget ?? null : null;
  const messages = (
    <PlanCitationTargetContext.Provider value={citationTarget}>
    <div className="world-plan-agent-conversation__body">
      {newConversationError && !hostedNewConversationAuthError ? <p role="alert">{newConversationError}</p> : null}
      {pendingPlayLoadError ? <p role="alert">{pendingPlayLoadError}</p> : null}
      {presentationHosts && !presentationHosts.composer && targetWarnings}
      {authorizationBlocked ? (
        <section className="world-plan-agent-conversation__auth-notice" role="alert">
          <p>{!localOperator ? "World authorization was rejected. Check your DungeonMind sign-in and World access, then refresh history." : pendingSavedAsk
            ? "Local authorization was rejected. Reconnect in Settings, then refresh World history before taking another action."
            : "Local authorization was rejected. Reconnect in Settings, then refresh history or retry the saved request."}</p>
          {localOperator ? <button type="button" onClick={openConnectionSettings}>Open Settings</button>
            : <a href={dungeonMindLoginHref(window.location.href)}>Sign in to DungeonMind</a>}
        </section>
      ) : null}
      {!worldOnly && !savedWorldQuestion && saveInFlight ? (
        <p className="world-plan-agent-conversation__saving" role="status">Conversation paused while the Plan is saving.</p>
      ) : null}
      <section className="world-plan-agent-conversation__turns" aria-label="World conversation transcript" aria-live="polite" aria-busy={historyLoading || !history}>
        {historyLoading && !history ? <p className="world-plan-agent-conversation__loading" role="status">Loading conversation…</p> : null}
        {historyError ? (
          <div role="group" aria-label="World history unavailable">
            {authorizationBlocked
              ? null
              : <p>{historyError}</p>}
            <button type="button" onClick={refreshWorldHistory} disabled={historyLoading}>Refresh World history</button>
          </div>
        ) : null}
        {history?.next_before_sequence !== null && history?.next_before_sequence !== undefined ? (
          <button type="button" className="world-plan-agent-conversation__older-page" onClick={() => { void loadOlderTurns(); }} disabled={olderLoading || historyLoading}>
            {olderLoading ? "Loading earlier messages…" : "Load earlier messages"}
          </button>
        ) : null}
        {[
          ...displayedConversation.map(item => <Fragment key={item.key}>{item.element}</Fragment>),
          ...((isBuild || boundReplyProse) && unmatchedSubmittedMessage && submittedMessage && !pendingRetryTurnId ? [
            <Fragment key={`world:${submittedMessage.id}`}>
              <BuddyTurnInspection worldId={verifiedWorldId ?? ""} conversationId={history?.conversation_id ?? ""}
                turnId={submittedMessage.id} lifecycle="accepted">
                <article className="world-plan-agent-conversation__turn" aria-label="Submitted message">
                  <div className="world-plan-agent-conversation__message world-plan-agent-conversation__message--user">
                    <span className="world-plan-agent-conversation__speaker">You</span>
                    <p>{submittedMessage.message}</p>
                    {submittedMessage.authoredReferences && <SurfaceGraphReferenceInput worldId={verifiedWorldId ?? ""}
                      label="Message references" readOnly value={submittedMessage.authoredReferences.references} onChange={() => {}} />}
                  </div>
                  {liveRetrieval?.turnId === submittedMessage.id && renderLiveRetrieval()}
                  {visibleReplyProse && <div className="world-plan-agent-conversation__message world-plan-agent-conversation__message--assistant"
                    {...previewAttributes} data-build-reply-reading-space={replyReadingSpace || undefined} ref={observeReplyPreview}>
                    <div className="world-plan-agent-conversation__reply-heading">
                      <span className="world-plan-agent-conversation__speaker">Buddy</span>
                    </div>
                    {streamedReplyText}
                  </div>}
                  {uncertainPlanNoticeRef.current?.turnId === submittedMessage.id && <p role="status">
                    Buddy is checking saved history for this reply.
                  </p>}
                  {uncertainPlayNoticeRef.current?.turnId === submittedMessage.id && <p role="alert"
                    ref={node => { if (error) observeReplyFailure(node, error); }}>
                    Buddy couldn’t confirm this reply. Open Conversation options to check its status or retry.
                  </p>}
                </article>
              </BuddyTurnInspection>
            </Fragment>,
          ] : []),
        ]}
        {playMode ? playCompose.review : null}
        {buildCompose.error ? <p role="alert">{buildCompose.error}</p> : null}
        {localOperator && !isReadOnly ? conversationActions.map(renderConsultedAction) : null}
        {localOperator && !isReadOnly && conversationActionsError ? <p role="alert">{conversationActionsError}</p> : null}
        {!isBuild && !boundReplyProse && unmatchedSubmittedMessage && submittedMessage && !pendingRetryTurnId ? (
          <article aria-label="Submitted message">
            <p><strong>You:</strong> {submittedMessage.message}</p>
            {liveRetrieval?.turnId === submittedMessage.id && renderLiveRetrieval()}
            {submittedMessage.authoredReferences&&<SurfaceGraphReferenceInput worldId={verifiedWorldId??''} label="Message references" readOnly value={submittedMessage.authoredReferences.references} onChange={()=>{}}/>}
            {uncertainPlayNoticeRef.current?.turnId === submittedMessage.id ? <div className="world-plan-agent-conversation__reply-failure" role="alert"
              ref={node => { if (error) observeReplyFailure(node, error); }}>
              <p>Buddy couldn’t confirm this reply. Open Conversation options to check its status or retry.</p>
              <details className="world-plan-agent-conversation__technical-details"><summary>Details</summary><p>{uncertainPlayNoticeRef.current.message}</p></details>
            </div> : null}
            {uncertainPlanNoticeRef.current?.turnId === submittedMessage.id ? (
              <div className="world-plan-agent-conversation__turn-debug">
                <details className="world-plan-agent-conversation__turn-details">
                  <summary>Details</summary>
                  <p className="world-plan-agent-conversation__context">
                    Delivery · {uncertainPlanNoticeRef.current.message}
                  </p>
                </details>
              </div>
            ) : null}
          </article>
        ) : null}
        {conversationNotice && conversationNotice !== "The server confirmed this Ask. World history refreshed."
          ? <p role="status">{conversationNotice}</p> : null}
        {(presentationHosts || isReadOnly) && newReplyAvailable ? (
          <button type="button" className="world-plan-agent-conversation__new-reply" onClick={jumpToLatestReply}>
            Jump to latest reply
          </button>
        ) : null}
      </section>
      {!presentationHosts && !isReadOnly ? managementDetails : null}
    </div>
    </PlanCitationTargetContext.Provider>
  );
  const showRuling = !isBuild && !playEditMode;
  const composer = (
    <section className="world-plan-agent-conversation__composer" aria-label="Conversation composer">
      {presentationHosts?.composer && targetWarnings}
      {citationTarget && <p className="world-plan-agent-conversation__context">
        Ask a question with Find source passages. Open a citation in the answer to add it to {citationTarget.label}.
      </p>}
      {requestedSurfaceTurn?.status==='failed'&&<div role="status">
        <button type="button" onClick={()=>retrySurfaceConversationRequest(requestedSurfaceTurn.id)}>↻ Try build out</button>
        <button type="button" onClick={()=>cancelSurfaceConversationRequest(requestedSurfaceTurn.id)}>Dismiss</button>
      </div>}
      {!isReadOnly && interruptedDraft?.key === composerDraftKey && interruptedDraft.text === composerMessage &&
        <p role="status">Message not sent. Review this draft before sending again.</p>}
      {sharedConversation?.worldId === worldId && sharedConversation.composerDraftWarning
        ? <p role="status">{sharedConversation.composerDraftWarning}</p> : null}
      {retainedRunScope && (usingRetainedRunDraft || composerDrafts[runDraftKey] || retainedRunReferences)
        ? <button type="button" disabled={composerBusy} onClick={event => {
          event.currentTarget.closest("section")?.querySelector("textarea")?.focus({ preventScroll: true });
          composerEditGenerationRef.current += 1;
          setSelectedRetainedRunScope(usingRetainedRunDraft ? null : retainedRunScope);
        }}>
          {usingRetainedRunDraft ? "Return to Adventure draft" : "Open saved Run draft"}
        </button> : null}

      {!activityBusy && readOnlyCheckKey
        ? recovery.historyPaused
          ? <div className="world-plan-agent-conversation__recovery-notice">
            <p role="status">{navigator.onLine === false
              ? "You're offline. Buddy will check saved history when you reconnect."
              : checkingReadOnly.length === 1 ? "Buddy hasn't found a saved reply yet."
                : "Buddy hasn't found all earlier replies yet."}</p>
          </div>
          : <p role="status">{checkingReadOnly.length === 1 ? "Buddy is checking saved history for this reply."
            : "Buddy is checking saved history for earlier replies."}</p>
        : null}
      {activityInComposer && replyActivity}

      {visibleBuildPlacementFailure ? <section aria-label="Page proposal unavailable">
        <p role="alert">Buddy could not prepare a page proposal. {visibleBuildPlacementFailure.reason} Your message has not been sent.</p>
        <p>You can correct the page or insertion point and send again. Discussion includes your current draft. It won’t place writing on the page.</p>
        <button type="button" disabled={composerBusy || !composerMessage.trim() || !composerReferencesReady
            || (!isBuild&&composerReferences.length>0&&!useWorldGraphForAsk)}
          onClick={() => { void submitPlay(undefined, true); }}>Send as discussion</button>
      </section> : null}
      {isBuild && appearanceProposal !== null && <section aria-label="Appearance proposal">
        <p>Buddy proposes changing the app accent to {appearanceProposal === "sky" ? "Sky blue" : "the theme default"}.</p>
        <AppearanceControl proposedAccent={appearanceProposal} onApplied={() => setAppearanceProposal(null)} />
        <button type="button" onClick={() => setAppearanceProposal(null)}>Dismiss</button>
      </section>}
      {authoringWorkspace && recovery.pending && recovery.pending !== "checking" && <div className="world-plan-agent-conversation__recovery-notice">
        <span role="status">{recovery.pending === "error" ? (recovery.paused
          ? "Your question is on this device. Buddy couldn’t verify the reply." : "Reconnecting to your conversation…")
          : recovery.pending.status === "unreadable" ? "Buddy couldn’t read the saved question on this device."
          : graphRetry ? canRetryGraph ? `Unverified Graph change: ${graphRetry.request.message}`
            : "Return to the original conversation to retry its Graph change."
          : recovery.pending.status === "pending" || recovery.pending.status === "unseen"
            ? recovery.paused ? "Your reply is still unconfirmed." : "Recovering your reply…"
          : `Interrupted in this conversation. Buddy didn’t resend “${recovery.pending.request.message}”`}</span>
        {canRetryGraph && <button type="button" onClick={() => {
          if (historySnapshotRef.current?.active_conversation_id === graphRetry.conversationId) void recovery.retryGraph();
        }}>Retry Graph change</button>}
        {recovery.pending !== "error" && (recovery.pending.status === "failed" || recovery.pending.status === "unreadable")
          && <button type="button" onClick={() => void recovery.dismiss()}>{recovery.pending.status === "unreadable" ? "Keep a copy and reset" : "Dismiss question"}</button>}
      </div>}
      <form onSubmit={submitWorkspace}>


        {!worldOnly && !isReadOnly ? <p className="world-plan-agent-conversation__context" aria-label="Actual Plan change target">{displayedEditScope}</p> : null}
        {!isReadOnly && detectedComposerIntent === "propose" && !effectiveEditTarget && !editorSelectionActive ? (
          <details className="world-plan-agent-conversation__target-disclosure">
            <summary>
              {selectedSectionTargetLabel
                ? `Change target · ${selectedSectionTargetLabel}`
                : "Change target · selected text or cursor"}
              <span className="world-plan-agent-conversation__target-action">Choose section</span>
            </summary>
            <div className="world-plan-agent-conversation__target" role="group" aria-label="Choose where the proposed edit applies">
              <select
                id="world-plan-agent-plan-section"
                aria-label="Plan section (optional)"
                aria-describedby="world-plan-agent-target-help"
                value={selectedSectionTargetId}
                disabled={intentBusy || sectionTargets.length === 0 || Boolean(playableEditTarget)}
                onChange={(event) => { void selectPlanSection(event.currentTarget.value); }}
              >
                <option value="">Use the editor selection or caret</option>
                {sectionTargets.map((target) => (
                  <option key={target.id} value={target.id} disabled={Boolean(target.unavailableReason)} title={target.unavailableReason ?? undefined}>
                    {target.unavailableReason ? `${target.label} — unavailable` : target.label}
                  </option>
                ))}
              </select>
              <button type="button" aria-label="Refresh sections" onClick={() => { void refreshPlanSections(); }} disabled={intentBusy}>
                Refresh
              </button>
              <span id="world-plan-agent-target-help" className="sr-only">
                A selection in the editor takes precedence. With no selected text, the proposal inserts at the cursor.
              </span>
              {sectionTargetStatus?.kind === "status" ? <p role="status">{sectionTargetStatus.message}</p> : null}
            </div>
          </details>
        ) : null}
        {!isReadOnly && sectionTargetStatus?.kind === "error" && detectedComposerIntent === "propose" ? (
          <p className="world-plan-agent-conversation__target-error" role="alert">{sectionTargetStatus.message}</p>
        ) : null}
        <label className="sr-only" htmlFor="world-plan-agent-message">Message DungeonBuddy</label>
        <textarea
          id="world-plan-agent-message"
          data-guided-control={visible && agent.paneState.isOpen ? "memory" : undefined}
          rows={1}
          value={composerMessage}
          onChange={(event) => {
            composerEditGenerationRef.current += 1;
            setComposerMessage(event.currentTarget.value);
            setComposerIntentCorrection(null);
            setError(null);
            setEditError(null);
            retireComposerReferenceSubmission();
          }}
          onKeyDown={handleComposerKeyDown}
          disabled={availability.context !== null}
          placeholder={worldOnly ? "Ask about your World or start this page…" : isReadOnly ? (isBuild ? "Ask about your World, or ask me to add something to this page…" : playEditMode ? "Tell Buddy what to change in this scene…" : "Ask about this Run…") : "Ask Buddy, or tell it what to change…"}
          aria-describedby="world-plan-agent-composer-hint"
        />
        {referenceWorld&&referencePage&&<>
          <SurfaceGraphReferenceInput triggerHost={referenceTriggerHost} worldId={referenceWorld} label={isBuild?"Message Graph context":isReadOnly?"Play request references":"Plan request references"} value={composerReferences} disabled={availability.context !== null ||!composerReferencesReady||isReadOnly&&!isBuild&&playEditMode} onChange={changeComposerReferences}/>
          {composerReferenceState.error&&<p role="alert">{composerReferenceState.error}</p>}
          {!isBuild&&composerReferences.length>0&&!useWorldGraphForAsk&&<p role="note">Enable World context to include these references, or remove them before sending.</p>}
          {!isBuild&&composerReferences.length>0&&composerIntentCorrection&&<button type="button" onClick={()=>setComposerIntentCorrection(null)}>Use Automatic</button>}
          {unreadableReferenceCopy?.key===referenceScopeKey&&<button type="button" disabled={referenceRecoveryBusy} onClick={()=>void recoverUnreadableReferences()}>Retain unreadable copy and reset references</button>}
        </>}
        <div className="world-plan-agent-conversation__composer-footer">
          {!worldOnly && (isBuild||!isReadOnly) && !useWorldGraphForAsk ? <p role="note">Discussion only. Page proposals are available with World facts enabled.</p> : null}
          <p id="world-plan-agent-composer-hint" className="sr-only">
            {!worldOnly && !isReadOnly && detectedComposerIntent === "propose"
              ? `Plan change${effectiveEditTarget ? ` · ${(playableEditTarget ? playableEditTargetLabel : playableTargetLabel) || effectiveEditTarget.id}` : editorSelectionActive ? " · selected text" : ""} · Buddy will show a preview before anything is applied.`
              : "Enter to send · Shift+Enter for a new line."}
          </p>
          {!worldOnly && !isReadOnly && composerMessage.trim() ? (
            <details className="world-plan-agent-conversation__route-correction">
              <summary>{detectedComposerIntent === "propose" ? "Plan change · Change" : "Automatic · Change"}</summary>
              <div role="group" aria-label="Choose how Buddy handles this message">
                <button type="button" onClick={() => {setContinuationOfActionId(null);setComposerIntentCorrection({ message: composerMessage, intent: "discuss" });}}>
                  Answer as a question
                </button>
                <button type="button" onClick={() => {setContinuationOfActionId(null);setComposerIntentCorrection({ message: composerMessage, intent: "propose" });}}>
                  Request a Plan change
                </button>
              </div>
            </details>
          ) : null}
          <button
            type="submit"
            aria-label={!isReadOnly && detectedComposerIntent === "propose" ? "Propose edit" : "Send message"}
            disabled={sendDisabled}
          >
            {sending || composing || buildCompose.busy || playCompose.busy ? "Working…" : saveInFlight && !savedWorldQuestion ? "Saving…" : "Send"}
          </button>
          {!worldOnly && !guestBuildActive() && (showRuling || !isReadOnly) && (
            <div className="world-plan-agent-conversation__evidence-actions" role="group" aria-label="Evidence requests">
              {showRuling && (
                <button type="submit" value="scene-ruling"
                  title="Ask Buddy for a cited ruling on this card"
                  disabled={evidenceDisabled}>
                  Ask for a ruling
                </button>
              )}
              {!isReadOnly && (
                <button type="submit" value="source-passage"
                  title={useWorldGraphForAsk ? "Find citable passages from the published adventure" : "Enable World context to find passages"}
                  disabled={evidenceDisabled || !useWorldGraphForAsk}>
                  Find source passages
                </button>
              )}
            </div>
          )}
        </div>
        {error && !authorizationBlocked && !hasUncertainPlanNotice && !hasUncertainPlayNotice
          ? <p role="alert" ref={node => observeReplyFailure(node, error)}>{error}</p> : null}
        {editError && !authorizationBlocked ? <p role="alert">{editError}</p> : null}
        {!isReadOnly && detectedComposerIntent === "propose" && !editBridge ? (
          <p className="world-plan-agent-conversation__context" role="note">Plan changes are unavailable on this surface.</p>
        ) : null}
      </form>
    </section>
  );
  if (isReadOnly && !presentationHosts) {
    if (!askSlot || !portalHost) return null;
    const admittedRun = playMode?.admittedRun;
    return createPortal(
      <section className="world-plan-agent-conversation world-agent-conversation" aria-label="World conversation" data-testid="world-agent-conversation-host">
        <ConversationDock className="plan-conversation-dock world-agent-conversation__dock" reader={null} readerLabel={isBuild ? "Build workspace" : "Play workspace"}
          conversationLabel="World conversation" title="Conversation" showTitle={false}
          contextLabel={isBuild ? `${worldName} · ${buildMode?.savedSource?.title ?? "Build"}` : `${worldName} · Play${admittedRun?.beatTitle ? ` · ${admittedRun.beatTitle}` : ""}${admittedRun?.sceneTitle ? ` · ${admittedRun.sceneTitle}` : ""}`}
          initialHeight={360} minHeight={240} minimumReaderHeight={0} collapseMode="launcher" fullscreenEnabled takeInitialFocus={takeLauncherFocus}
          expanded={agent.paneState.isOpen} onExpandedChange={agent.setPaneOpen}
          headerActions={newConversationButton} menuRef={connectionOptionsRef} menuActions={<><div ref={askSlot.setMenuHost}/>{headerActions}{managementDetails}</>}
          contextDetails={isBuild ? buildContextDetails : playContextDetails}
          messages={<div ref={playMessagesHostRef} className="plan-conversation-dock__messages">{messages}</div>}
          composer={<div className="plan-conversation-dock__composer">{composer}
            {!currentReadOnlyContext && !isBuild ? <p role="status">Choose a verified World Run to ask about Play.</p> : null}

</div>} />
      </section>, portalHost,
    );
  }
  if (presentationHosts) {
    return <>
      {buildCompose.pageElement}
      {presentationHosts.header && createPortal(<>{headerActions}{managementDetails}</>, presentationHosts.header)}
      {presentationHosts.newConversation && createPortal(newConversationButton, presentationHosts.newConversation)}
      {presentationHosts.context && createPortal(contextDetails, presentationHosts.context)}
      {presentationHosts.messages && createPortal(messages, presentationHosts.messages)}
      {presentationHosts.composer && createPortal(composer, presentationHosts.composer)}
    </>;
  }
  if (!askSlot?.hostElement) return null;
  return createPortal(
    <section className="world-plan-agent-conversation" aria-label="Saved World Plan conversation">
      <header className="world-plan-agent-conversation__header">
        <div className="world-plan-agent-conversation__header-main">
          <div className="world-plan-agent-conversation__header-title">
            <h2>Plan conversation</h2>
            <p>{worldName}</p>
          </div>
          {headerActions}
        </div>
        {contextDetails}
      </header>
      {messages}
      {composer}
    </section>,
    askSlot.hostElement,
  );
}
