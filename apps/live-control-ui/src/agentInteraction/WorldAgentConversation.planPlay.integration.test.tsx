import {asksWorldOnly, prepareDraftTurn, discussionExcerpt, useWorkingTarget, usesLocalSavedEdit} from "./workingTarget";
import {canonicalPendingKey, canonicalPendingPrefix, legacyPendingKey, pendingTurnEntries, pendingTurnSlotLock} from './pendingTurnSlot';
import {warmIdleConversation, changeConversationLifecycle, readActiveConversationMessages, readConversationMessages, readConversationTurns, resumeConversation} from '../api/conversationLibraryApi';
import pendingBuildWire from '../test/pending-build-page-api.json';
import * as hostedAuth from "../auth/HostedAuthGate";
import * as guestSession from '../guestWorld/guestBuildSession';
import nativePlanOpeningWire from '../test/surface-native-plan-opening-http.json';
import nativePlanSourceWire from '../test/surface-native-http.json';
import sharedPlayWire from '../test/surface-native-play-http.json';
import nativeBuildWire from '../test/surface-native-build-http.json';
import {WorldGuidedTour} from '../guidedTour/WorldGuidedTour';
import {useGuidedTour} from '../guidedTour/GuidedTour';
import {createWalkthrough,reduceTour,type TargetPin} from '../guidedTour/protocol';
import {readWalkthrough,writeWalkthrough,pointerKey} from '../guidedTour/storage';
import type {ReactNode} from 'react';
import {Editor} from '@tiptap/core';
import {DEFAULT_MARKDOWN_EDITOR_EXTENSIONS} from '../tiptap/MarkdownEditorCore';
import {createBuildComposeBridge,type BuildComposeEditorState} from '../buildSurface/buildComposeBridge';
import type {BuildObjectConstructionProgress} from '../api/buildConstructionStream';
import {authoredReferences,readComposerReferences,writeComposerReferences,composerReferenceKey,recoverComposerReferences} from './authoredGraphReferences';
import {getWorkPlan,continueWorkPlan} from '../api/conversationWorkPlanApi';
vi.mock('../api/conversationWorkPlanApi',async original=>({...await original<typeof import('../api/conversationWorkPlanApi')>(),getWorkPlan:vi.fn(async()=>null),saveWorkPlan:vi.fn(),continueWorkPlan:vi.fn()}));
vi.mock('../api/conversationLibraryApi',async original=>({
 isConversationGraphWriteReceipt:(await original<typeof import('../api/conversationLibraryApi')>()).isConversationGraphWriteReceipt,
 ownerResultKeys:(await original<typeof import('../api/conversationLibraryApi')>()).ownerResultKeys,
 warmIdleConversation:vi.fn(), changeConversationLifecycle:vi.fn(), resumeConversation:vi.fn(),
 readActiveConversationMessages:vi.fn(async(world:string)=>{
   const page=await getWorldAgentConversationHistory(world);
   return {schema:'dmb_active_conversation_messages_v5',world_id:page.world_id,conversation_state:page.conversation_state,conversation_id:page.conversation_id,active_conversation_id:page.active_conversation_id,pointer_revision:page.pointer_revision,next_before_sequence:page.next_before_sequence,
     messages:page.turns.map(row=>({...(row.graph_write_receipt ? {graph_write_receipt:row.graph_write_receipt} : {}),turn_id:row.turn_id,sequence:row.sequence,status:row.lifecycle_status,user_text:row.user_text,assistant_text:row.assistant_text,citation_preview:null,reply_object:null,authored_references:row.authored_references??null,author_interaction:row.retry_context?.author_interaction,...(row.retry_context && (row.retry_context.predecessor_id || row.retry_context.successor_id) ? {retry_lineage:{root_id:row.retry_context.root_id,predecessor_id:row.retry_context.predecessor_id,successor_id:row.retry_context.successor_id,ordinal:row.retry_context.ordinal}} : {}),revision:'revision' in row?row.revision:1,idempotency_key:'idempotency_key' in row?row.idempotency_key:`11111111-1111-4111-8111-${String(row.sequence).padStart(12,'0')}`,provenance:row.provenance}))};
 }),
 listConversations:vi.fn(async(world:string,status:string)=>({schema:'dmb_conversation_library_v1',world_id:world,status,items:[{conversation_id:'33333333-3333-4333-8333-333333333333',world_id:world,title:'Archived named work',status:'archived',name_revision:1,turn_count:1,created_at:'2026-10-24T00:00:00Z',updated_at:'2026-10-24T00:00:00Z'}],next_before:null})),
 readConversationName:vi.fn(async(world:string,id:string)=>({conversation_id:id,world_id:world,title:'Archived named work',status:'archived',name_revision:1,turn_count:1,created_at:'2026-10-24T00:00:00Z',updated_at:'2026-10-24T00:00:00Z'})),
 readConversationTurns:vi.fn(async(world:string,id:string)=>({schema:'dmb_conversation_library_turns_v1',world_id:world,conversation_id:id,turns:[{turn_id:'44444444-4444-4444-8444-444444444444',sequence:1,status:'completed',user_text:'Archived library question',assistant_text:'Archived library answer'}],next_before_sequence:null})),
 readConversationMessages:vi.fn(async(world:string,id:string)=>({schema:'dmb_conversation_messages_v1',world_id:world,conversation_id:id,messages:[{turn_id:'44444444-4444-4444-8444-444444444444',sequence:1,status:'completed',user_text:'Archived library question',assistant_text:'Archived library answer'}],next_before_sequence:null})),renameConversation:vi.fn(),
}));
import {queueSurfaceConversationRequest,cancelSurfaceConversationRequest,claimSurfaceConversationRequest} from "./surfaceConversationRequests";
import { COMPOSER_DRAFT_WRITE_WARNING } from "./conversationComposerDrafts";
import { hasActiveBuildPageProposal, listBuildProposals } from "../api/buildDocumentProposalApi";
vi.mock("../api/buildDocumentProposalApi", async (original) => ({
  ...await original<typeof import("../api/buildDocumentProposalApi")>(),
  hasActiveBuildPageProposal: vi.fn(async () => false), listBuildProposals: vi.fn(async () => []),
}));
import type { BuildComposeBridge, CapturedBuildInsertion } from "../buildSurface/buildComposeBridge";
import { nativePlayContextFixture, nativePlayProvenanceFixture, nativePlayRequestFixture, nativePlaySourceFixture } from '../test/nativePlayContextFixture';
import { rulesAnswerFixture, rulesUnclaimedFixture, fixtureHash } from '../test/rulesAnswerFixture';
import { rulesCanonical } from '../rulesLookup/rulesEvidence';
import { listPlaySceneEdits, proposePlaySceneEdit, type PlaySceneEditRecord } from "../api/playSceneEditApi";
import { getWorldPlayRunContent, getWorldPlayRunContentCommand, putWorldPlayRunContentCommand } from "../api/playRunContentApi";
import { PlaySessionContentEditor } from "../playSurface/content/PlaySessionContentEditor";
import type { PlayRunContent } from "../playSurface/playRunContentTypes";
import { contentSha256 } from "../playSurface/playRunEffectiveContent";
vi.mock("../api/playSceneEditApi", () => ({ listPlaySceneEdits: vi.fn(async () => []), proposePlaySceneEdit: vi.fn() }));
vi.mock("../api/playRunContentApi", () => ({ getWorldPlayRunContent: vi.fn(), getWorldPlayRunContentCommand: vi.fn(), putWorldPlayRunContentCommand: vi.fn() }));
import { SESSION_COPY_AGENT_UNAVAILABLE } from "../playSurface/playRunEffectiveContent";
import { useMemo, useState } from "react";
import { webcrypto } from "node:crypto";
import userEvent from "@testing-library/user-event";
import { act, fireEvent, render, renderHook, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, onTestFinished, vi } from "vitest";
import { continueWorldTurn, postWorldQuestion, postWorldPlanAgentTurn, postWorldPlayAgentTurn, postWorldBuildAgentTurn } from "../api/worldTurnApi";
import { worldTurnStreamError } from "../api/liveTransport";
import { ConstructionStreamError } from "../api/buildConstructionStream";
import { getWorldTurnOutcome, getBuddyReadiness, getNativeGraphObjects, createWorkspaceDocument, getAgentSavedSection, getAgentNativeAssertionSource, getAgentRelatedPage, getWorldAgentTurnContextTrace, getWorkspaceDocumentSnapshot, getCommittedPageSnapshot, getWorldAgentConversationHistory, getHistoricalRulesPassage, getWorldOwnedPlanCommittedRevision, getWorldPlanDocumentEditActions, listWorkspaceDocuments, listWorkspacePageInventory, listWorldContainers, LiveApiError, postWorldAgentNewConversation, postWorldGraphSourceAnchorRead } from "../api/liveApi";
import type { AgentInteractionTurn, WorkspaceDocumentRecord, WorkspaceDocumentSnapshot, WorldAgentConversationHistoryResponseV1, WorldPlanAgentTurnRequestV1, WorldPlayAgentTurnRequestV1, WorldBuildAgentTurnRequestV1, WorldPlanAgentPlanContextV2, WorldPlanGraphAnswerContextStatusV1, WorldPlanGraphExecutionProjectionV1, WorldAgentConversationHistoryResponse, WorldBuildKnowledgeContextV1 } from "../api/types";
import { DocumentConversationDock, type PlanConversationPresentationHosts } from "../planSurface/components/PlanConversationDockAdapter";
import type { SavedWorldBuildConversationContext } from "./WorldAgentConversation";
import { AgentInteractionChrome } from "./AgentInteractionChrome";
import { AgentInteractionProvider } from "./AgentInteractionProvider";
import { useAgentInteraction } from "./useAgentInteraction";
import { AskPluginSlotProvider } from "./AskPluginSlot";
import { usePublishAgentSurfaceContext } from "./usePublishAgentSurfaceContext";
import { WorldAgentConversation, WorldAgentConversationProvider, WorldPlanConversationRegistration, usePublishWorldPlayConversation, usePublishWorldBuildConversation, useWorldAgentConversationState } from "./WorldAgentConversation";
import { BuildSurfacePage } from "../buildSurface/BuildSurfacePage";
import { SurfaceContextProvider } from "../surfaceInteraction/contextHost";
import { PeekRegionProvider } from "../surfaceInteraction/peekHost";
import { LegacyProjectionHostAdapter } from "../planSurface/projection/LegacyProjectionHostAdapter";
import type { CapturedWorldPlanEditTarget, WorldPlanEditBridge } from "../planSurface/agentEdit/planAgentEditProposal";

import {readDiscussionRetryInput} from '../api/conversationRetryApi';
vi.mock('../api/conversationRetryApi',async(original)=>({...await original<typeof import('../api/conversationRetryApi')>(),readDiscussionRetryInput:vi.fn()}));

const selectedWorld = vi.hoisted(() => ({ id: "world-one" }));
vi.mock("../selectedWorld/SelectedWorldContext", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../selectedWorld/SelectedWorldContext")>()),
  useSelectedWorld: () => ({ kind: "managed", worldId: selectedWorld.id, name: "Test World", documentId: "plan-one" }),
}));
vi.mock("../api/liveApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api/liveApi")>()),
  getBuddyReadiness: vi.fn(async (surface: string, world_graph: boolean) => ({schema: "dmb_agent_readiness_v1", surface, world_graph, configured: true, issues: []})),
  getNativeGraphObjects: vi.fn(),
  createWorkspaceDocument: vi.fn(),
  getWorkspaceDocumentSnapshot: vi.fn(),
  getCommittedPageSnapshot: vi.fn(),
  listWorkspaceDocuments: vi.fn(),
  listWorkspacePageInventory: vi.fn(),
  listWorldContainers: vi.fn(),
  getWorldAgentConversationHistory: vi.fn(),
  getHistoricalRulesPassage: vi.fn(),
  getAgentRelatedPage: vi.fn(),
  getAgentNativeAssertionSource: vi.fn(),
  getAgentSavedSection: vi.fn(),
  getWorldAgentTurnContextTrace: vi.fn(async (worldId: string, turnId: string) => ({
    schema: "dmb_agent_turn_context_trace_response_v1", world_id: worldId, turn_id: turnId, attempts: [],
  })),
  getWorldOwnedPlanCommittedRevision: vi.fn(),
  getWorldPlanDocumentEditActions: vi.fn(),
  postWorldAgentNewConversation: vi.fn(),
  getWorldTurnOutcome: vi.fn(),
  postWorldGraphSourceAnchorRead: vi.fn(),
}));
vi.mock("../api/worldTurnApi", () => ({
  postWorldPlanAgentTurn: vi.fn(),
  postWorldPlayAgentTurn: vi.fn(),
  postWorldBuildAgentTurn: vi.fn(),
  postWorldQuestion: vi.fn(),
  continueWorldTurn: vi.fn(),
}));

const WORLD = "world-one";
const RUN = "run-one";
const SHA = "a".repeat(64);
const WORK_REVISION = "00000000-0000-4000-8000-000000000011";
const BUILD_SOURCE_ID = "build-source-one";
const authoredRef=(node:string)=>({schema:'dmb_authored_graph_reference_v1' as const,managed_world_id:WORLD,native_world_id:'native',binding_version:1,graph_revision:'selected-revision',node_id:node,label:node});

function buildSourceSnapshot(): WorkspaceDocumentSnapshot {
  const record: WorkspaceDocumentRecord = {
    schema_version: "dmb_workspace_document_record_v1",
    document_id: BUILD_SOURCE_ID,
    title: "City of Mirathorn",
    campaign_id: WORLD,
    world_id: WORLD,
    target_session: null,
    kind: "worldbuilding_source",
    target_relpath: `out/workspace/worldbuilding/${BUILD_SOURCE_ID}.md`,
    status: "active",
    content_status: "committed",
    revision: 2,
    created_at: "2026-10-01T00:00:00Z",
    updated_at: "2026-10-02T00:00:00Z",
    source_domain: "worldbuilding",
    document_class: "lore",
    authority_state: "draft",
    visibility_state: "internal",
  };
  return {
    schema_version: "dmb_workspace_document_snapshot_v1",
    record,
    markdown: "# City of Mirathorn\n\nA city of old walls and new plans.\n",
    content_sha256: SHA,
    committed_markdown: "# City of Mirathorn\n\nA city of old walls and new plans.\n",
    committed_content_sha256: SHA,
    file_fingerprint: "postgres",
    file_exists: false,
    loaded_revision: 2,
  };
}

function history(turns: WorldAgentConversationHistoryResponseV1["turns"] = []): WorldAgentConversationHistoryResponseV1 {
  turns=turns.map(row=>{
    if(row.provenance.surface_id!=='build'||!['failed','interrupted'].includes(row.lifecycle_status)||row.assistant_text||row.retry_context)return row;
    const id=`22222222-2222-4222-8222-${String(row.sequence).padStart(12,'0')}`;
    return {...row,turn_id:id,provenance:{...row.provenance,primary_work:{...row.provenance.primary_work,kind:'build'}},
      retry_context:{world_id:WORLD,conversation_id:'11111111-1111-4111-8111-111111111111',turn_id:id,revision:4,root_id:id,
        predecessor_id:null,successor_id:null,ordinal:0,eligible:true,reason:'ready'}};
  });
  return { schema: "dmb_agent_conversation_history_v1", world_id: WORLD,
    conversation_state: "active", conversation_id: "11111111-1111-4111-8111-111111111111", active_conversation_id: "11111111-1111-4111-8111-111111111111",
    pointer_revision: 1, turns, next_before_sequence: null };
}
function setupExactBuildRetry(terminal: WorldAgentConversationHistoryResponseV1['turns'][number], mode: 'retained' | 'authoring') {
  const saved = history([terminal]);
  vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...saved,schema:'dmb_agent_conversation_history_v3',
    turns:saved.turns.map(row=>({...row,idempotency_key:'11111111-1111-4111-8111-000000000001'}))});
  if (mode === 'authoring') {
    vi.mocked(readDiscussionRetryInput).mockRejectedValue(new LiveApiError('A fresh authoring target is required.',409,{code:'build_authoring_retry_required'}));
  } else {
    vi.mocked(readDiscussionRetryInput).mockResolvedValue({schema:'dmb_build_retained_discussion_retry_input_v1',world_id:WORLD,
      conversation_id:saved.conversation_id!,turn_id:saved.turns[0].turn_id,revision:4,pointer_revision:1,surface_instance_id:'build-instance',
      message:terminal.user_text,client_work_state:'saved_dirty',snapshot:draftSnapshot(),snapshot_sha256:SHA,authored_references:null});
  }
}
function turn(surface: "plan" | "play", sequence: number, answer: string) {
  return {
    turn_id: `turn-${sequence}`, sequence, lifecycle_status: "completed" as const,
    user_text: `${surface} question`, assistant_text: answer,
    provenance: {
      world_id: WORLD, surface_resolution: "resolved" as const, surface_id: surface,
      surface_instance_id: `${surface}-instance`,
      primary_work: { resolution: "resolved" as const, kind: surface === "plan" ? "plan" : "run",
        object_id: surface === "plan" ? "plan-one" : RUN, revision: "3", content_sha256: null,
        object_revision: 3, work_revision_id: null, revision_n: null },
      supporting_work: [], selected_object: { resolution: "absent" as const, kind: null, object_id: null,
        revision: null, content_sha256: null, object_revision: null, work_revision_id: null, revision_n: null },
    },
  };
}
function PlanPublisher({ documentId, editBridge = null, dirty = false }: { dirty?: boolean; documentId: string | null; editBridge?: WorldPlanEditBridge | null }) {
  const registration = (presentationHosts: PlanConversationPresentationHosts) => <WorldPlanConversationRegistration presentationHosts={presentationHosts} worldId={WORLD} worldName="Test World" documentId={documentId}
    sceneCitationTarget={{identity: "scene", label: "Opening", attach: () => true}}
    surfaceInstanceId={documentId ? "plan-instance" : "local-plan:" + "a".repeat(154)} revision={7} editBridge={editBridge} draftGeneration={0} selectionGeneration={0}
    savedDirty={dirty} pageReady saveInFlight={false} />;
  return <DocumentConversationDock surface="plan" contextLabel="Plan" reader={<div>Saved Plan</div>}>
    {registration}
  </DocumentConversationDock>;
}
function PlayPublisher({ admitted, sessionCopy = false, editContent, runRevision = 3, parentPlanId }: { admitted: boolean; sessionCopy?: boolean; editContent?: PlayRunContent; runRevision?: number; parentPlanId?: string }) {
  const context = useMemo(() => ({ surfaceId: "play" as const, label: "Play", campaignId: null,
    documentId: null, sessionNumber: null, ambientSummary: "World Run", sourceEnvelope: null }), []);
  const run = useMemo(() => admitted && !sessionCopy ? ({ worldId: WORLD, runId: editContent?.run_id ?? RUN,
    runRevision, parentPlanId, surfaceInstanceId: "play-instance",
    contentBasis: { edition_revision: 0, edition_revision_id: null, content_sha256: editContent?.content_sha256 ?? SHA },
    beatId: "beat:crossing", sceneId: "scene:west-gate", beatTitle: "The Crossing", sceneTitle: "West Gate" }) : null, [admitted, sessionCopy, editContent, runRevision, parentPlanId]);
  usePublishAgentSurfaceContext(context);
  usePublishWorldPlayConversation(run, sessionCopy ? SESSION_COPY_AGENT_UNAVAILABLE : null);
  return null;
}
function BuildPublisher({ admitted, bridge, sourceRevision = 2, sourceId='source-one', clean = false }: { admitted: boolean; bridge?: BuildComposeBridge | null; sourceRevision?: number;sourceId?:string; clean?: boolean }) {
  const surface = useMemo(() => ({ surfaceId: "build" as const, label: "Build", campaignId: null,
    documentId: sourceId, sessionNumber: null, ambientSummary: "Saved source", sourceEnvelope: null }), [sourceId]);
  const source = useMemo(() => admitted ? ({ worldId: WORLD, documentId: sourceId, revision: sourceRevision,
    contentSha256: SHA, surfaceInstanceId: "build-instance", title: "City of Mirathorn", dirty: !clean }) : null, [admitted, sourceRevision,sourceId,clean]);
  usePublishAgentSurfaceContext(surface);
  return <DocumentConversationDock surface="build" contextLabel="City of Mirathorn" reader={<div>Build source projection</div>}>
    {hosts => <BuildHarnessBinding source={source} hosts={hosts} bridge={bridge} />}
  </DocumentConversationDock>;
}
function BuildHarnessBinding({source, hosts, bridge}: {source: SavedWorldBuildConversationContext | null; hosts: PlanConversationPresentationHosts; bridge?: BuildComposeBridge | null}) {
  usePublishWorldBuildConversation(source, hosts, bridge);
  return null;
}
function ProposalFixture() {
  const agent = useAgentInteraction();
  return <button type="button" onClick={() => {
    const thread = agent.ensureThread("Plan proposal");
    const proposal: AgentInteractionTurn = {
      turnId: "proposal-one", askedAt: "2026-10-10T07:00:00Z", completedAt: "2026-10-10T07:00:01Z",
      question: "Rewrite the crossing scene", answer: "Proposed a shorter crossing scene.",
      backend: "plan_edit", status: "ok", planEdit: {
        proposalSummary: "The crossing gets a clearer opening.", replacementMarkdown: "# Crossing\nA new opening.",
        applied: false, targetKind: "replace_playable_body",
      },
    };
    const key = `dmb:world-plan-local-proposal-order:v1:${encodeURIComponent(thread.campaignId)}:${encodeURIComponent(thread.threadId)}`;
    window.localStorage.setItem(key, JSON.stringify({ schema: "dmb_world_plan_local_proposal_order_v1",
      positions: [{ turnId: proposal.turnId, conversationId: "11111111-1111-4111-8111-111111111111", afterSequence: 1, ordinal: 1 }] }));
    agent.updateThread({ ...thread, worldPlanProposalHistory: "world_plan_proposals_v1", turns: [proposal] });
  }}>Seed Plan proposal</button>;
}
const pendingSurfaceTurn = "88888888-8888-4888-8888-888888888888";
function NewerPendingFixture({surface}: {surface: "plan" | "play" | "build"}) {
  const state = useWorldAgentConversationState();
  return <><button type="button" onClick={() => state?.setPendingTurn({ surface: "plan", turnId: "newer-client-request" })}>Seed newer pending request</button>
    <button type="button" onClick={() => state?.setPendingTurn({surface, turnId: pendingSurfaceTurn})}>Seed current surface request</button>
    <button type="button" data-verified-count={state?.history?.turns.length} data-verified-turn={state?.history?.turns.at(-1)?.turn_id} onClick={() => state?.setHistoryRefreshNonce(value => value + 1)}>Refresh shared history fixture</button>
    <button type="button" onClick={() => {
      const conversationId = "22222222-2222-4222-8222-222222222222";
      state?.setHistory(current => current ? {...current, turns: [], conversation_id: conversationId,
        active_conversation_id: conversationId, pointer_revision: current.pointer_revision + 1} : current);
    }}>Switch same World conversation fixture</button>
    <button type="button" onClick={() => state?.setHistory(current => current
      ? {...history(), pointer_revision: current.pointer_revision + 1} : current)}>Restore original conversation fixture</button></>;
}
function SceneEditorFixture({ content, allowed, onUnsubmitted }: { content: PlayRunContent; allowed: boolean; onUnsubmitted: (v: boolean) => void }) {
  const [accepted, setAccepted] = useState(content);
  return <SurfaceContextProvider><PlaySessionContentEditor content={accepted} currentSceneId="scene:gate" runRevision={3}
    canPropose={allowed} originLabel="From Plan" onAcceptedContent={setAccepted} onUnsubmittedChange={onUnsubmitted} /></SurfaceContextProvider>;
}
function OpenGuidance({repeatCorrelation}:{repeatCorrelation?:string}){const tour=useGuidedTour();return <><button onClick={()=>tour?.open()}>Open guidance</button>{repeatCorrelation?<button onClick={()=>tour?.recordConversationDispatch(repeatCorrelation,tour.captureScope())}>Repeat request registration</button>:null}</>;}
function TourBoundary({enabled,world,children,repeatCorrelation}:{enabled:boolean;world:string;children:ReactNode;repeatCorrelation?:string}){return enabled?<WorldGuidedTour worldId={world}><OpenGuidance repeatCorrelation={repeatCorrelation}/>{children}</WorldGuidedTour>:children;}
function Harness({ planDirty=false,blank=false,guided=false,repeatCorrelation,initial = "plan", admitted = true, editBridge = null, editContent, buildBridge, buildSourceRevision,buildSourceId, buildClean = false, parentPlanId }: {
  planDirty?:boolean;blank?:boolean;guided?:boolean;repeatCorrelation?:string;initial?: "plan" | "play" | "build"; admitted?: boolean; editBridge?: WorldPlanEditBridge | null; editContent?: PlayRunContent; buildBridge?: BuildComposeBridge | null; buildSourceRevision?: number;buildSourceId?:string;buildClean?:boolean;
  parentPlanId?: string;
}) {
  const [surface, setSurface] = useState(initial);
  const [sessionCopy, setSessionCopy] = useState(false);
  const [runRevision, setRunRevision] = useState(3);
  const [world, setWorld] = useState(WORLD);
  const [documentId, setDocumentId] = useState("plan-one");
  return <AgentInteractionProvider><AskPluginSlotProvider>
    <WorldAgentConversationProvider key={world} worldId={world}><TourBoundary enabled={guided} world={world} repeatCorrelation={repeatCorrelation}>
      <button type="button" onClick={() => setSurface(surface === "plan" ? "play" : "plan")}>Switch surface</button>
      <button type="button" onClick={() => setSurface("build")}>Switch to Build</button>
      <button type="button" onClick={() => setDocumentId(value => value === "plan-one" ? "plan-two" : "plan-one")}>Switch Plan document</button>
      <button type="button" onClick={() => { selectedWorld.id = "world-two"; setWorld("world-two"); }}>Switch World</button>
      <button type="button" onClick={() => setRunRevision(value => value === 3 ? 4 : 3)}>Switch Run revision</button>
      <button type="button" onClick={() => setSessionCopy(value => !value)}>Use session copy</button>
      <ProposalFixture /><NewerPendingFixture surface={surface} />
      {surface === "plan" ? <PlanPublisher dirty={planDirty} documentId={blank ? null : documentId} editBridge={editBridge} /> : surface === "build" ? <BuildPublisher admitted={admitted && world === WORLD} bridge={buildBridge} sourceRevision={buildSourceRevision} sourceId={buildSourceId} clean={buildClean} /> : <PlayPublisher admitted={admitted && world === WORLD} sessionCopy={sessionCopy} editContent={editContent} runRevision={runRevision} parentPlanId={parentPlanId} />}
      {editContent ? <SceneEditorFixture content={editContent} allowed={!sessionCopy} onUnsubmitted={setSessionCopy} /> : null}
      <AgentInteractionChrome />
      <WorldAgentConversation surface={surface} worldId={world} worldName="Test World" />
    </TourBoundary></WorldAgentConversationProvider>
  </AskPluginSlotProvider></AgentInteractionProvider>;
}

function RealBuildPageHarness() {
  return <AgentInteractionProvider><AskPluginSlotProvider>
    <WorldAgentConversationProvider worldId={WORLD}>
      <SurfaceContextProvider><PeekRegionProvider>
        <BuildSurfacePage />
        <LegacyProjectionHostAdapter />
      </PeekRegionProvider></SurfaceContextProvider>
      <AgentInteractionChrome />
      <WorldAgentConversation surface="build" worldId={WORLD} worldName="Test World" />
    </WorldAgentConversationProvider>
  </AskPluginSlotProvider></AgentInteractionProvider>;
}

function playResponse(request: WorldPlayAgentTurnRequestV1) {
  const context = nativePlayContextFixture(request);
  return {
    schema: "dmb_agent_play_graph_turn_response_v1" as const, play_context: context, client_thread_id: request.client_thread_id, turn_id: request.turn_id,
    surface: { surface_id: "play", instance_id: "play-instance", status: "resolved" as const },
    owner_scope: { status: "resolved" as const, kind: "world" as const, owner_id: WORLD, name: "Test World" },
    primary_work: { status: "resolved" as const, kind: "run", object_id: RUN, revision_used: 3,
      expected_revision: 3, content_basis: null },
    client_work_state_reported: "saved_clean" as const,
    graph: request.graph_request.mode === "none"
      ? { status: "not_requested" as const, world_id: null, campaign_id: null, scope_mode: null,
        revision_id: null, focus: null, selection_node_id: null, selection_found: null, head_revision_id: null, is_head: null }
      : { status: "ready" as const, world_id: "native-world-one", campaign_id: "", scope_mode: "world" as const,
        revision_id: context.receipt.graph_authority.graph_revision, focus: { kind: "none" }, selection_node_id: null,
        selection_found: null, head_revision_id: context.receipt.graph_authority.graph_revision, is_head: true },
    conversation: { client_thread_id: request.client_thread_id, turn_id: request.turn_id,
      pointer_status: "accepted" as const, pointer_id: "pointer", conversation_id: "11111111-1111-4111-8111-111111111111" },
    answer: { status: "ok" as const, text: "Original Play answer", code: null, message: null,
      graph_grounded: false, trace: {} },
  };
}

function planResponse(request: WorldPlanAgentTurnRequestV1) {
  return {
    schema: "dmb_agent_turn_response_v1" as const, client_thread_id: request.client_thread_id, turn_id: request.turn_id,
    surface: { surface_id: "plan", instance_id: request.surface.instance_id, status: "resolved" as const },
    owner_scope: { status: "resolved" as const, kind: "world" as const, owner_id: WORLD, name: "Test World" },
    primary_work: { status: "resolved" as const, kind: "plan", object_id: "plan-one", revision_used: 7,
      expected_revision: 7, content_basis: { world_id: WORLD, document_id: "plan-one", object_revision: 7,
        work_revision_id: WORK_REVISION, revision_n: 2, content_sha256: SHA,
        committed_status: "committed" as const, has_divergent_working_copy: false } },
    client_work_state_reported: "saved_clean" as const,
    graph: { status: "not_requested" as const, world_id: null, campaign_id: null, scope_mode: null,
      revision_id: null, focus: null, selection_node_id: null, selection_found: null, head_revision_id: null, is_head: null },
    conversation: { client_thread_id: request.client_thread_id, turn_id: request.turn_id,
      pointer_status: "accepted" as const, pointer_id: "pointer", conversation_id: "11111111-1111-4111-8111-111111111111" },
    answer: { status: "ok" as const, text: "Late Plan answer", code: null, message: null,
      graph_grounded: false, trace: {} },
  };
}

function canonicalJson(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(",")}]`;
  if (value !== null && typeof value === "object") {
    const record = value as Record<string, unknown>;
    return `{${Object.keys(record).sort().map((key) => `${JSON.stringify(key)}:${canonicalJson(record[key])}`).join(",")}}`;
  }
  const encoded = JSON.stringify(value);
  if (encoded === undefined) throw new Error("Unsupported value in canonical JSON payload.");
  return encoded;
}

async function sha256Hex(value: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function expectedHistoryCorrelationKey(frozenWorldId: string, clientTurnId: string): Promise<string> {
  const namespace = Uint8Array.from("6ba7b8119dad11d180b400c04fd430c8".match(/.{2}/g)!, (pair) => Number.parseInt(pair, 16));
  const name = new TextEncoder().encode(`dmb-agent-turn:${frozenWorldId}:${clientTurnId}`);
  const input = new Uint8Array(namespace.length + name.length);
  input.set(namespace);
  input.set(name, namespace.length);
  const hash = new Uint8Array(await crypto.subtle.digest("SHA-1", input));
  hash[6] = (hash[6]! & 0x0f) | 0x50;
  hash[8] = (hash[8]! & 0x3f) | 0x80;
  const hex = Array.from(hash.slice(0, 16), (byte) => byte.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

async function planGraphContext(
  status: WorldPlanGraphAnswerContextStatusV1,
  options: {
    request?: WorldPlanAgentTurnRequestV1;
    execution?: WorldPlanGraphExecutionProjectionV1 | null;
    completion?: boolean;
  } = {},
): Promise<WorldPlanAgentPlanContextV2> {
  const graphClaimed = status === "graph_grounded" || status === "graph_grounded_partial";
  const sufficient = status !== "plan_only_insufficient_evidence";
  const graphRevision = "graph-revision-test";
  const assertionIds = sufficient ? ["assertion-internal-test"] : [];
  const evidenceIds = sufficient ? ["evidence-internal-test"] : [];
  const receiptPayload = {
    schema: "dmb_agent_plan_world_graph_context_receipt_v1" as const,
    receipt_serializer_version: "canonical-json-utf8-v1" as const,
    context_receipt_sha256: "0".repeat(64),
    plan_context_policy: options.request?.plan_context_policy ?? { schema: "dmb_plan_context_policy_v1" as const, policy: "auto_plan_world" as const },
    plan_basis: {
      world_id: WORLD,
      document_id: "plan-one",
      object_revision: options.request?.primary_work.expected_revision ?? 7,
      work_revision_id: WORK_REVISION,
      revision_n: options.request?.primary_work.expected_revision_n ?? 1,
      content_sha256: options.request?.primary_work.expected_content_sha256 ?? SHA,
    },
    playable_target: options.request?.playable_target ? {
      schema: "dmb_plan_playable_target_receipt_v1" as const,
      kind: options.request.playable_target.kind,
      id: options.request.playable_target.id,
      marker_grammar_version: "v1" as const,
    } : null,
    graph_authority: {
      managed_world_id: WORLD,
      native_world_id: "native-world-internal-test",
      binding_version: 3,
      scope_mode: "world" as const,
      campaign_id: null,
      admissibility_version: "admissibility-test-v1",
      graph_revision: graphRevision,
    },
    graph_packet: {
      schema: "dmb_plan_world_graph_packet_v1" as const,
      packet_serializer_version: "canonical-json-utf8-v1" as const,
      selection_policy_version: "selection-test-v1",
      evidence_sufficiency_policy_version: "evidence-test-v1",
      retrieval_packet_sha256: "b".repeat(64),
      candidate_assertion_ids: assertionIds,
      candidate_relationship_ids: [],
      candidate_evidence_ref_ids: evidenceIds,
      retrieval_status: sufficient ? "complete" as const : "empty" as const,
      evidence_sufficiency_status: sufficient ? "sufficient" as const : "insufficient" as const,
      result_limit: 10,
      coverage_status: status === "graph_grounded_partial" ? "incomplete" as const : "complete" as const,
      truncated: status === "graph_grounded_partial",
      omission_reasons: sufficient ? [] : ["no_claim_ready_evidence"],
    },
    assembled_input: {
      assembler_version: "assembler-test-v1",
      budget_policy_version: "budget-test-v1",
      provider_model_name: "test-model",
      provider_model_version: "test-model-v1",
      tokenizer_name: "test-tokenizer",
      tokenizer_version: "test-tokenizer-v1",
      provider_envelope_input_tokens: 400,
      output_token_reserve: 100,
      context_window_limit: 1000,
      packet_disposition: sufficient ? "included" as const : "omitted_insufficient" as const,
      packet_disposition_reason: sufficient ? null : "insufficient_evidence" as const,
      dispatched_packet_sha256: sufficient ? "c".repeat(64) : null,
      dispatched_assertion_ids: assertionIds,
      dispatched_relationship_ids: [],
      dispatched_evidence_ref_ids: evidenceIds,
      source_token_accounting: [{ source_kind: "plan" as const, source_id: "plan-one", input_tokens: 200 }],
      included_history: [],
      assembled_input_sha256: "d".repeat(64),
    },
    evidence_mode: "metadata_only" as const,
    source_opened: false as const,
  };
  const { context_receipt_sha256: _ignored, ...receiptForHash } = receiptPayload;
  const receiptDigest = await sha256Hex(canonicalJson(receiptForHash));
  const receipt = { ...receiptPayload, context_receipt_sha256: receiptDigest };
  const segments = graphClaimed
    ? [{
      kind: "graph_claim" as const,
      claim_id: "claim-internal-test",
      text: "The western gate is watched.",
      target_kind: "assertion" as const,
      target_id: assertionIds[0]!,
      graph_revision: graphRevision,
      evidence_ref_ids: evidenceIds,
    }]
    : [{ kind: "connective" as const, text: "The saved Plan has one opening scene." }];
  const citationEntries = graphClaimed ? [{
    claim_id: "claim-internal-test",
    target_kind: "assertion" as const,
    target_id: assertionIds[0]!,
    graph_revision: graphRevision,
    evidence_ref_ids: evidenceIds,
    source_opened: false as const,
  }] : [];
  return {
    schema: "dmb_agent_plan_world_graph_context_response_v2",
    receipt,
    completion: options.completion === false ? null : {
      schema: "dmb_plan_world_graph_completion_v1",
      context_receipt_sha256: receiptDigest,
      answer_basis: graphClaimed ? "committed_plan_plus_world_graph" : "committed_plan",
      answer_context_status: status,
      answer_segments: segments,
      citation_map: graphClaimed ? {
        schema: "dmb_graph_citation_map_v1",
        context_receipt_sha256: receiptDigest,
        entries: citationEntries,
      } : null,
    },
    execution: options.execution === undefined ? {
      schema: "dmb_agent_plan_world_graph_execution_projection_v1",
      claimability: "completed",
      authorization_state: "response_received",
      automatic_redispatch: false,
    } : options.execution,
    delivery_replay: false,
  };
}


async function buildGraphContext(): Promise<WorldBuildKnowledgeContextV1> {
  const plan = await planGraphContext("graph_grounded");
  const { plan_basis: _plan, plan_context_policy: _policy, playable_target: _target, ...common } = plan.receipt;
  const receipt = { ...common, schema: "dmb_build_graph_context_receipt_v1" as const,
    graph_authority: {...common.graph_authority, admissibility_version: "gm-v1"},
    source_basis: { world_id: WORLD, document_id: "source-one", registry_revision: 2,
      content_sha256: SHA, visibility: "internal" as const } };
  const { context_receipt_sha256: _digest, ...hashable } = receipt;
  receipt.context_receipt_sha256 = await sha256Hex(canonicalJson(hashable));
  const claim = plan.completion!.answer_segments[0]!;
  if (claim.kind !== "graph_claim") throw new Error("Expected Graph fixture");
  return { schema: "dmb_build_graph_context_response_v1", saved_source_name: null, receipt, delivery_replay: false,
    execution: plan.execution, completion: { schema: "dmb_build_graph_completion_v1",
      context_receipt_sha256: receipt.context_receipt_sha256, answer_basis: "saved_source_plus_world_graph",
      answer_context_status: "graph_grounded", answer_segments: [claim], citation_map: {
        schema: "dmb_graph_citation_map_v2", context_receipt_sha256: receipt.context_receipt_sha256,
        entries: plan.completion!.citation_map!.entries.map(entry => ({ ...entry, source_read_ids: [] })),
      } },
    source_open_targets: [{ schema: "dmb_agent_evidence_anchor_open_target_v1", kind: "evidence_anchor",
      claim_id: claim.claim_id, source_artifact_id: "artifact-one", source_revision_id: "source-rev-one", source_name: null,
      managed_world_id: WORLD, native_world_id: receipt.graph_authority.native_world_id,
      binding_version: receipt.graph_authority.binding_version, scope_mode: "world", campaign_id: null,
      focus: {kind: "none", session_id: null, campaign_id: null}, admissibility: "gm",
      graph_revision: receipt.graph_authority.graph_revision, anchor_id: "anchor-one",
      evidence_ref_id: "evidence-internal-test", source_read_id: null, read_outcome: null }],
    evidence_anchor_statuses: [{schema: "dmb_agent_evidence_anchor_status_v1", claim_id: claim.claim_id,
      status: "available", target_count: 1}], related_recap_context_statuses: [],
  };
}


function insertionCapture(): CapturedBuildInsertion {
  return {editor:{} as CapturedBuildInsertion['editor'], editorJson:'{}', draftMarkdown:'# Unsaved page',
    basis:{world_id:WORLD,document_id:'source-one',registry_revision:2,content_sha256:SHA,
      visibility:'internal',draft_sha256:SHA,editor_sha256:SHA,caret:1,draft_generation:0,selection_generation:0}};
}
function draftSnapshot(){
 const captured=insertionCapture(),b=captured.basis;
 return {schema:'dmb_build_draft_snapshot_v1' as const,world_id:b.world_id,document_id:b.document_id,
  registry_revision:b.registry_revision,content_sha256:b.content_sha256,visibility:b.visibility,
  draft_markdown:captured.draftMarkdown,draft_sha256:b.draft_sha256,editor_sha256:b.editor_sha256!,draft_generation:b.draft_generation};
}
function retryBridge():BuildComposeBridge {
 return {captureContext:vi.fn(async()=>draftSnapshot()),capture:vi.fn(async()=>insertionCapture()),insert:vi.fn()};
}
function openConversationOptions() {
  const summary=screen.getByTitle("Conversation options");
  const menu=summary.closest("details")!;
  if (!menu.open) fireEvent.click(summary);
  return menu;
}

async function disablePlanWorldFacts() {
  openConversationOptions();
  fireEvent.click(screen.getByRole("button", { name: "Show context" }));
  fireEvent.click(await screen.findByRole("button", { name: "Use Test World facts · On" }));
}

describe("one App-level World conversation host across Plan and Play", () => {
  it('prepares a guest Build question without a write capability', async () => {
    vi.stubEnv('VITE_HOSTED_GUEST_BUILD_BUDDY', '1');
    const guest = vi.spyOn(guestSession, 'guestBuildActive').mockReturnValue(true);
    const bridge = retryBridge();
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(() => new Promise(() => {}));
    try {
      render(<Harness initial="build" buildBridge={bridge} buildClean/>);
      fireEvent.click(await screen.findByRole('button', {name:'Open', exact:true}));
      const input = await screen.findByLabelText('Message DungeonBuddy');
      await waitFor(() => expect(input).toBeEnabled());
      fireEvent.change(input, {target:{value:'What is on this page?'}});
      fireEvent.click(screen.getByRole('button', {name:'Send message', exact:true}));
      await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
      const sent = vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0];
      expect(sent.build_draft_context).toBeDefined();
      expect(sent.build_write_capability).toBeUndefined();
      expect(bridge.capture).not.toHaveBeenCalled();
    } finally { guest.mockRestore(); vi.unstubAllEnvs(); }
  });
  it('opens guest reply Evidence without requesting an owner trace', async () => {
    const guest = vi.spyOn(guestSession, 'guestBuildActive').mockReturnValue(true);
    try {
      vi.mocked(getWorldAgentTurnContextTrace).mockClear();
      const row = turn('plan', 1, 'Saved guest reply');
      vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([{
        ...row, provenance: {...row.provenance, surface_id: 'build'},
      }]));
      render(<Harness initial="build" buildBridge={retryBridge()} />);
      fireEvent.click(await screen.findByRole('button', {name: 'Open', exact: true}));
      fireEvent.click(await screen.findByText('Trace', {selector: 'summary'}));
      expect(await screen.findByRole('tabpanel', {name: 'Evidence'})).toBeVisible();
      expect(screen.queryByRole('region', {name: 'Retrieval evidence'})).toBeNull();
      expect(getWorldAgentTurnContextTrace).not.toHaveBeenCalled();
    } finally { guest.mockRestore(); }
  });

  it('keeps a guest Build question on an unsaved page without sending it', async () => {
    vi.stubEnv('VITE_HOSTED_GUEST_BUILD_BUDDY', '1');
    const guest = vi.spyOn(guestSession, 'guestBuildActive').mockReturnValue(true);
    try {
      render(<Harness initial="build" buildBridge={retryBridge()}/>);
      fireEvent.click(await screen.findByRole('button', {name:'Open', exact:true}));
      const input = await screen.findByLabelText('Message DungeonBuddy');
      await waitFor(() => expect(input).toBeEnabled());
      fireEvent.change(input, {target:{value:'What is on this page?'}});
      fireEvent.click(screen.getByRole('button', {name:'Send message', exact:true}));
      expect(await screen.findByText('Save the page and remove selected references before asking Buddy.')).toBeVisible();
      expect(input).toHaveValue('What is on this page?');
      expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    } finally { guest.mockRestore(); vi.unstubAllEnvs(); }
  });
  it('sends a guest Play question with the saved Run and World context', async () => {
    vi.stubEnv('VITE_HOSTED_GUEST_PLAY_BUDDY', '1');
    const guest = vi.spyOn(guestSession, 'guestBuildActive').mockReturnValue(true);
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(() => new Promise(() => {}));
    try {
      render(<Harness initial="play"/>);
      fireEvent.click(await screen.findByRole('button', {name:'Open', exact:true}));
      const input = await screen.findByLabelText('Message DungeonBuddy');
      await waitFor(() => expect(input).toBeEnabled());
      fireEvent.change(input, {target:{value:'What is happening in this scene?'}});
      fireEvent.click(screen.getByRole('button', {name:'Send message', exact:true}));
      await waitFor(() => expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
      const request = vi.mocked(postWorldPlayAgentTurn).mock.calls[0]![0];
      expect(request.primary_work.kind).toBe('run');
      expect(request.graph_request.mode).toBe('world');
      expect(request.play_target).toBeDefined();
    } finally { guest.mockRestore(); vi.unstubAllEnvs(); }
  });
  it('captures the normal Build insertion target for an enabled guest proposal', async () => {
    vi.stubEnv('VITE_HOSTED_GUEST_BUILD_BUDDY', '1');
    vi.stubEnv('VITE_HOSTED_GUEST_BUILD_PROPOSALS', '1');
    const guest = vi.spyOn(guestSession, 'guestBuildActive').mockReturnValue(true);
    const bridge = retryBridge();
    vi.mocked(bridge.capture).mockResolvedValue({...insertionCapture(), contextualProse:true});
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(() => new Promise(() => {}));
    try {
      render(<Harness initial="build" buildBridge={bridge} buildClean/>);
      fireEvent.click(await screen.findByRole('button', {name:'Open', exact:true}));
      const input = await screen.findByLabelText('Message DungeonBuddy');
      await waitFor(() => expect(input).toBeEnabled());
      fireEvent.change(input, {target:{value:'Add a clue to this page.'}});
      fireEvent.click(screen.getByRole('button', {name:'Send message', exact:true}));
      await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
      const sent = vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0];
      expect(sent.build_write_capability).toBeDefined();
      expect(sent.build_image_move_capture).toBeUndefined();
      expect(bridge.capture).toHaveBeenCalledTimes(1);
    } finally { guest.mockRestore(); vi.unstubAllEnvs(); }
  });
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getNativeGraphObjects).mockRejectedValue(new Error("Catalog unavailable in fixture"));
    Object.defineProperty(globalThis, "crypto", { configurable: true, value: webcrypto });
    selectedWorld.id = WORLD;
    window.localStorage.clear();
    window.sessionStorage.clear();
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([turn("plan", 1, "Original Plan answer")]));
    vi.mocked(listWorkspaceDocuments).mockResolvedValue({ schema_version: "dmb_workspace_document_registry_v1", records: [] });
    vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [] });
    vi.mocked(getWorldOwnedPlanCommittedRevision).mockResolvedValue({
      schema_version: "dmb_workspace_committed_revision_v2", scope_mode: "world", world_id: WORLD,
      campaign_id: null, document_id: "plan-one", kind: "plan", status: "active", object_revision: 7,
      revision_n: 2, work_revision_id: WORK_REVISION, markdown: "# Plan", content_sha256: SHA,
      has_divergent_working_copy: false,
    } as Awaited<ReturnType<typeof getWorldOwnedPlanCommittedRevision>>);
    vi.mocked(getWorldPlanDocumentEditActions).mockResolvedValue({ schema_version: "dmb_world_plan_action_projection_v1",
      basis: { world_id: WORLD, document_id: "plan-one", object_revision: 7 }, actions: [] } as Awaited<ReturnType<typeof getWorldPlanDocumentEditActions>>);
  });


  it.each(["retained", "edited", "run-copy", "lock"])("identifies an interrupted Prep draft only when returning from Build (%s)", async mode => {
    // Retained Run requests validate the observed reply as a durable turn UUID.
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([{
      ...turn("plan", 1, "Original Plan answer"), turn_id: "22222222-2222-4222-8222-222222222222",
    }]));
    const revision = vi.mocked(getWorldOwnedPlanCommittedRevision);
    const readRevision = revision.getMockImplementation()!;
    render(<Harness parentPlanId="plan-one" />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open', exact: true}));
    const input = await screen.findByLabelText('Message DungeonBuddy');
    const question = 'What is at the bridge?';
    fireEvent.change(input, {target: {value: question}});
    const send = screen.getByRole('button', {name: 'Send message'});
    await waitFor(() => expect(send).toBeEnabled());
    expect(revision).not.toHaveBeenCalled();
    let release!: () => void;
    const gate = new Promise<void>(resolve => {release = resolve;});
    if (mode === 'lock') {
      const slot = `dmb:world-pending-turn:${encodeURIComponent(WORLD)}`;
      const locks = vi.spyOn(navigator.locks, 'request');
      try {
        void navigator.locks.request(slot, () => gate);
        fireEvent.click(send);
        await waitFor(() => expect(locks.mock.calls.filter(([name]) => name === slot)).toHaveLength(2));
      } finally {
        locks.mockRestore();
      }
    } else {
      revision.mockImplementationOnce(async (...args) => { await gate; return readRevision(...args); });
      fireEvent.click(send);
      await waitFor(() => expect(revision).toHaveBeenCalledTimes(1));
    }
    if (mode === 'edited') fireEvent.change(input, {target: {value: 'Newer draft'}});
    fireEvent.click(screen.getByRole('button', {name: 'Switch to Build'}));
    await act(async () => release());
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
    expect(Object.keys(localStorage).filter(key => key.startsWith("dmb:world-plan-pending-ask:v1:"))).toEqual([]);
    const notice = 'Message not sent. Review this draft before sending again.';
    expect(screen.queryByText(notice)).toBeNull();
    expect(screen.queryByText(/recovery envelope could not be saved/)).toBeNull();
    fireEvent.click(screen.getByRole('button', {name: 'Switch surface'}));
    const restored = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(restored).toHaveValue(mode === 'edited' ? 'Newer draft' : question));
    expect(screen.queryByRole('article', {name: 'Submitted message'})).toBeNull();
    if (mode === 'edited') {
      expect(screen.queryByText(notice)).toBeNull();
      return;
    }
    expect(await screen.findByText(notice)).toHaveAttribute('role', 'status');
    if (mode === 'run-copy') {
      const play = vi.mocked(postWorldPlayAgentTurn);
      play.mockRejectedValueOnce(new LiveApiError('Source context changed', 409, {code: 'authored_source_unavailable'}));
      fireEvent.click(screen.getByRole('button', {name: 'Switch surface'}));
      const runSend = await screen.findByRole('button', {name: 'Send message'});
      await waitFor(() => expect(runSend).toBeEnabled());
      fireEvent.click(runSend);
      await waitFor(() => expect(play).toHaveBeenCalledTimes(1));
      openConversationOptions();
      const kept = await screen.findByLabelText('Requests kept for later');
      fireEvent.click(within(kept).getByText(/Kept for later/));
      fireEvent.click(await within(kept).findByRole('button', {name: 'Edit a copy'}));
      await waitFor(() => expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue(question));
      fireEvent.click(screen.getByRole('button', {name: 'Switch surface'}));
      await screen.findByText('Saved Plan');
      expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue(question);
    } else {
      fireEvent.change(restored, {target: {value: 'A new question'}});
    }
    expect(screen.queryByText(notice)).toBeNull();
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
  });

  it.each(['no retrieval', 'reply completes', 'source-backed writing', 'surface changes', 'stream interrupted'] as const)('keeps pending retrieval scoped when %s', async mode => {
    let current: Awaited<ReturnType<typeof getWorldAgentConversationHistory>> = history();
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    let resolve!: (response: Awaited<ReturnType<typeof postWorldBuildAgentTurn>>) => void;
    let finish!: (reason: unknown) => void;
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(() => new Promise((accept, reject) => { resolve = accept; finish = reject; }));
    render(<Harness initial="build" buildBridge={retryBridge()} />);
    fireEvent.click(await screen.findByRole('button', { name: 'Open', exact: true }));
    fireEvent.change(await screen.findByLabelText('Message DungeonBuddy'), { target: { value: 'Find Mossglade.' } });
    vi.mocked(readActiveConversationMessages).mockClear();
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const [request, , reply, observe] = vi.mocked(postWorldBuildAgentTurn).mock.calls[0];
    if (mode === 'reply completes') {
      expect(readActiveConversationMessages).not.toHaveBeenCalled();
      await act(async () => reply!({kind: 'activity_available'}));
      await waitFor(() => expect(readActiveConversationMessages).toHaveBeenCalledTimes(1));
    }
    expect(observe).toBeTypeOf('function');
    const region = () => screen.queryByRole('region', { name: 'Live retrieval trail' });
    act(() => observe!([{ sequence: 1, stage: 'intent', options: ['anchored', 'source_lookup'], selected: 'source_lookup' }]));
    expect(region()).toBeNull();
    const retrieval = { sequence: 2, stage: 'native_retrieval' } as const;
    if (mode === 'surface changes') {
      fireEvent.click(screen.getByRole('button', { name: 'Switch surface' }));
      act(() => observe!([retrieval]));
      expect(region()).toBeNull();
    }
    if (mode === 'reply completes' || mode === 'source-backed writing') {
      act(() => observe!([mode === 'source-backed writing'
        ? { sequence: 2, stage: 'source', operation: 'search', label: null }
        : retrieval]));
      const inline = await screen.findByRole('region', { name: 'Live retrieval trail' });
      expect(inline.closest('article')).toHaveTextContent('Find Mossglade.');
      fireEvent.click(screen.getByRole('button', { name: 'Collapse retrieval trail' }));
      expect(region()).toBeNull();
      fireEvent.click(screen.getByRole('button', { name: 'Trace · Retrieval trail' }));
      await screen.findByRole('region', { name: 'Live retrieval trail' });
      act(() => {
        reply!({ kind: 'context_ready' });
        reply!({ kind: 'text', sequence: 1, text: 'Mossglade found.' });
      });
      expect(screen.getByText('Mossglade found.')).toBeInTheDocument();
      const text = 'Saved Mossglade reply.';
      const saved = turn("plan", 1, text);
      current = history([{ ...saved, turn_id: request.turn_id, user_text: request.message,
        provenance: { ...saved.provenance, surface_id: "build", surface_instance_id: request.surface.instance_id,
          primary_work: { ...saved.provenance.primary_work, kind: "build", object_id: "source-one" } } }]);
      const response = planResponse(request as unknown as WorldPlanAgentTurnRequestV1);
      await act(async () => resolve({
        ...response, surface: { ...response.surface, surface_id: "build" },
        primary_work: { ...response.primary_work, kind: "build", object_id: "source-one" },
        answer: { ...response.answer, text },
      }));
      const completed = await screen.findByText(text);
      expect(completed).toBeInTheDocument();
      expect(screen.queryByText('Retrieval trail', {exact: true})).toBeNull();
      const article = completed.closest('article')!;
      fireEvent.click(within(article).getByText('Trace', {exact: true}));
      expect(await within(article).findByRole('region', {name: 'Retrieval evidence'})).toBeInTheDocument();
    } else if (mode === 'stream interrupted') {
      const durable = '44444444-4444-4444-8444-444444444444';
      const key = await expectedHistoryCorrelationKey(WORLD, request.turn_id);
      await act(async () => reply!({kind: 'activity_available', claim: {
        surface: 'build', document_id: request.primary_work.object_id, conversation_id: current.conversation_id!,
        idempotency_key: key, turn_id: durable,
      }}));
      await waitFor(() => expect(getWorldAgentTurnContextTrace).toHaveBeenCalledWith(WORLD,durable,expect.any(AbortSignal)));
      expect(readActiveConversationMessages).not.toHaveBeenCalled();
      act(() => observe!([retrieval]));
      await screen.findByRole('region', { name: 'Live retrieval trail' });
      const saved = turn("plan", 1, 'Recovered Mossglade reply.');
      const correlated = { ...saved, turn_id: durable, idempotency_key: key, user_text: request.message,
        provenance: { ...saved.provenance, surface_id: "build" as const, surface_instance_id: request.surface.instance_id,
          primary_work: { ...saved.provenance.primary_work, kind: "build" as const, object_id: "source-one" } } };
      current = {...history(), schema: "dmb_agent_conversation_history_v3", turns: [{...correlated, lifecycle_status: "running", assistant_text: ""}]};
      await act(async () => finish(new TypeError('Network connection lost')));
      await waitFor(() => expect(readActiveConversationMessages).toHaveBeenCalled());
      await screen.findByText('Connection interrupted. Showing retrieval events received so far.');
      await screen.findByRole('region', { name: 'Live retrieval trail' });
      fireEvent.click(screen.getByRole('button', {name:'Collapse retrieval trail'}));
      fireEvent.click(screen.getByRole('button', {name:'Trace · Retrieval trail'}));
      expect(await screen.findByRole('region', {name:'Live retrieval trail'})).toBeVisible();
      const online = vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
      try {
        fireEvent(window, new Event('offline'));
        expect(await screen.findByText("You're offline. Buddy will check saved history when you reconnect.")).toBeVisible();
        expect(screen.getByText('Connection interrupted. Showing retrieval events received so far.')).toBeVisible();
        expect(screen.queryByText('Buddy is checking saved history for this reply.')).not.toBeInTheDocument();
      } finally {
        online.mockRestore();
      }
      fireEvent(window, new Event('online'));
      current = {...history(), schema: "dmb_agent_conversation_history_v3", turns: [correlated]};
      await screen.findByText('Recovered Mossglade reply.', {}, {timeout: 6000});
    } else await act(async () => finish(new LiveApiError('Source changed', 422, { code: 'build_editor_context_changed' })));
    await waitFor(() => expect(region()).toBeNull());
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

  it.each(['plan', 'play'] as const)('shows the same pending crawler during an ordinary %s send', async surface => {
    let current = history();
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    const post = surface === 'plan' ? vi.mocked(postWorldPlanAgentTurn) : vi.mocked(postWorldPlayAgentTurn);
    let finish!: (response: Awaited<ReturnType<typeof postWorldPlanAgentTurn>>) => void;
    post.mockImplementation(() => new Promise(resolve => { finish = resolve; }));
    render(<Harness initial={surface} />);
    fireEvent.click(await screen.findByRole('button', { name: 'Open', exact: true }));
    const composer = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: 'Find the recorded event.' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    const [request, observe] = post.mock.calls[0];
    const trail = () => screen.queryByRole('region', { name: 'Live retrieval trail' });
    const options = surface === 'plan' ? ['require_graph', 'no_graph'] : ['read_source', 'clarify_request'];
    act(() => observe!([{ sequence: 1, stage: 'intent', options, selected: options[0] }]));
    expect(trail()).toBeNull();
    act(() => observe!([{ sequence: 2, stage: 'native_retrieval' }]));
    await screen.findByRole('region', { name: 'Live retrieval trail' });
    expect(screen.getByText(surface === 'plan' ? 'Look up World Graph facts' : 'Consult Rules or saved sources')).toHaveTextContent('Selected');
    const response = surface === 'plan'
      ? { ...planResponse(request as WorldPlanAgentTurnRequestV1), schema: "dmb_agent_turn_response_v2" as const,
          plan_context: await planGraphContext("plan_only_graph_unused", { request: request as WorldPlanAgentTurnRequestV1 }) }
      : playResponse(request as WorldPlayAgentTurnRequestV1);
    current = history([{ ...turn(surface, 1, response.answer.text), turn_id: request.turn_id, user_text: request.message }]);
    await act(async () => finish(response));
    expect(await screen.findByText(response.answer.text)).toBeInTheDocument();
    expect(trail()).toBeNull();
    expect(post).toHaveBeenCalledTimes(1);
  });

  it.each(['build', 'play'] as const)('preserves a new %s request across reload alongside an old tab request', async surface => {
    const post = surface === 'build' ? vi.mocked(postWorldBuildAgentTurn) : vi.mocked(postWorldPlayAgentTurn);
    post.mockRejectedValue(new Error('Transport interrupted'));
    const view = render(<Harness initial={surface} buildBridge={surface === 'build' ? retryBridge() : undefined}/>);
    fireEvent.click(await screen.findByRole('button', {name: 'Open', exact: true}));
    const input = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target: {value: 'Preserve this exact request'}});
    fireEvent.click(screen.getByRole('button', {name: 'Send message', exact: true}));
    await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
    const request = post.mock.calls[0]![0];
    const key = canonicalPendingKey(WORLD, request.turn_id);
    const retained=`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
    await waitFor(()=>expect(localStorage.getItem(retained)).not.toBeNull());
    const bytes = localStorage.getItem(retained);
    expect(JSON.parse(bytes!).request).toEqual(request);
    const legacyRequest = {...nativePlayRequestFixture(), client_thread_id: '11111111-1111-4111-8111-111111111111', turn_id: '99999999-9999-4999-8999-999999999999', message: 'Old tab request'};
    const legacyBytes = JSON.stringify({schema: 'dmb_world_play_pending_turn_v1', request: legacyRequest});
    localStorage.setItem(legacyPendingKey(WORLD), legacyBytes);
    view.unmount();
    render(<Harness initial={surface} buildBridge={surface === 'build' ? retryBridge() : undefined}/>);
    fireEvent.click(await screen.findByRole('button', {name: 'Open', exact: true}));
    await waitFor(()=>expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${legacyRequest.turn_id}`)).toBe(legacyBytes));
    expect(localStorage.getItem(retained)).toBe(bytes);
    expect(localStorage.getItem(key)).toBeNull();
    expect(localStorage.getItem(legacyPendingKey(WORLD))).toBe(legacyBytes);
    expect(post).toHaveBeenCalledTimes(1);
  });

  it.each(['build','play'] as const)('preserves an old tab write during a new %s reservation', async surface => {
    const legacyRequest={...nativePlayRequestFixture(),client_thread_id:'11111111-1111-4111-8111-111111111111',
      turn_id:'99999999-9999-4999-8999-999999999999',message:'Concurrent legacy request'};
    const legacyBytes=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request:legacyRequest});
    const post=surface==='build'?vi.mocked(postWorldBuildAgentTurn):vi.mocked(postWorldPlayAgentTurn);
    post.mockRejectedValue(new Error('Synthetic connection loss'));
    const set=Storage.prototype.setItem;
    const spy=vi.spyOn(Storage.prototype,'setItem').mockImplementation(function(key,value) {
      if(key.startsWith('dmb:world-agent-pending:v2:')) set.call(this,legacyPendingKey(WORLD),legacyBytes);
      return set.call(this,key,value);
    });
    try {
      render(<Harness initial={surface} buildBridge={surface==='build'?retryBridge():undefined}/>);
      fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
      const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
      fireEvent.change(input,{target:{value:'New tab request'}});fireEvent.click(screen.getByRole('button',{name:'Send message',exact:true}));
      await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
      const request=post.mock.calls[0]![0],key=canonicalPendingKey(WORLD,request.turn_id);
      const kept=`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
      await waitFor(()=>expect(localStorage.getItem(kept)).not.toBeNull());
      expect(JSON.parse(localStorage.getItem(kept)!).request).toEqual(request);
      expect(localStorage.getItem(key)).toBeNull();expect(localStorage.getItem(legacyPendingKey(WORLD))).toBe(legacyBytes);
      expect(post).toHaveBeenCalledTimes(1);
    } finally {spy.mockRestore();}
  });

  it('retains an unresolved legacy request even if an old tab writes the same bytes again', async () => {
    const request = {...nativePlayRequestFixture(), client_thread_id: '11111111-1111-4111-8111-111111111111',
      turn_id: '22222222-2222-4222-8222-222222222222', message: 'Legacy uncertain request'};
    const key = legacyPendingKey(WORLD), bytes = JSON.stringify({schema: 'dmb_world_play_pending_turn_v1', request});
    localStorage.setItem(key, bytes);
    const view = render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole('button', {name: 'Open', exact: true}));
    const retainedKey = `${key}:retained:${request.turn_id}`;
    await waitFor(() => expect(localStorage.getItem(retainedKey)).toBe(bytes));
    expect(localStorage.getItem(key)).toBe(bytes);
    localStorage.setItem(key, bytes);
    view.unmount();
    render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole('button', {name: 'Open', exact: true}));
    openConversationOptions();
    expect(await screen.findByLabelText('Requests kept for later')).toHaveTextContent('Legacy uncertain request');
    expect(localStorage.getItem(key)).toBe(bytes);
    expect(localStorage.getItem(retainedKey)).toBe(bytes);
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it('preserves conflicting same-ID retained bytes and refuses an exact retry', async () => {
    let reject!:(reason:Error)=>void;
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(()=>new Promise((_resolve,fail)=>{reject=fail;}));
    const view = render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole('button', {name: 'Open', exact: true}));
    const input = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target: {value: 'Original request'}});
    fireEvent.click(screen.getByRole('button', {name: 'Send message', exact: true}));
    await waitFor(()=>expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    const request = vi.mocked(postWorldPlayAgentTurn).mock.calls[0]![0];
    const key = canonicalPendingKey(WORLD, request.turn_id), bytes = localStorage.getItem(key)!;
    const retainedKey = `${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
    const conflicting = JSON.stringify({schema: 'dmb_world_play_pending_turn_v1', request: {...request, message: 'Different request'}});
    localStorage.setItem(retainedKey, conflicting);
    await act(async()=>reject(new Error('Transport interrupted')));
    view.unmount();
    render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole('button', {name: 'Open', exact: true}));
    expect(await screen.findByText(/retained request uses the same identity with different bytes/i)).toBeInTheDocument();
    expect(localStorage.getItem(key)).toBe(bytes);
    expect(localStorage.getItem(retainedKey)).toBe(conflicting);
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button', {name: 'Send message', exact: true})).toBeDisabled();
  });

  it('reads and keeps a canonical request without sending or changing the legacy record', async () => {
    const request = {...nativePlayRequestFixture(), client_thread_id:'11111111-1111-4111-8111-111111111111',
      turn_id:'22222222-2222-4222-8222-222222222222', message:'Canonical saved request'};
    const key = canonicalPendingKey(WORLD, request.turn_id);
    const bytes = JSON.stringify({schema:'dmb_world_play_pending_turn_v1', request});
    const legacyRequest = {...request, turn_id:'99999999-9999-4999-8999-999999999999', message:'Legacy saved request'};
    const legacyBytes = JSON.stringify({schema:'dmb_world_play_pending_turn_v1', request:legacyRequest});
    localStorage.setItem(key,bytes); localStorage.setItem(legacyPendingKey(WORLD),legacyBytes);
    const view=render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await waitFor(()=>expect(localStorage.getItem(key)).toBeNull());
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(bytes);
    expect(localStorage.getItem(legacyPendingKey(WORLD))).toBe(legacyBytes);
    await waitFor(()=>expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${legacyRequest.turn_id}`)).toBe(legacyBytes));
    view.unmount(); render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    openConversationOptions();
    expect(await screen.findByLabelText('Requests kept for later')).toHaveTextContent('Legacy saved request');
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it.each(['build','play'] as const)('preserves the exact canonical %s envelope after reload without automatic dispatch', async surface => {
    const ids={client_thread_id:'11111111-1111-4111-8111-111111111111',turn_id:'22222222-2222-4222-8222-222222222222'};
    const request = surface === 'play' ? {...nativePlayRequestFixture(),...ids,message:'Saved canonical Play'} : {
      schema:'dmb_agent_turn_request_v1' as const,...ids,surface:{surface_id:'build' as const,instance_id:'build-instance'},
      owner_scope:{kind:'world' as const,world_id:WORLD},primary_work:{kind:'build' as const,object_id:'source-one',expected_revision:2,expected_content_sha256:SHA},
      client_work_state:'saved_dirty' as const,graph_request:{mode:'world' as const,world_id:WORLD,campaign_id:null,revision_pin:null,focus:{kind:'none' as const,session_id:null,campaign_id:null}},graph_selection:null,message:'Saved canonical Build'};
    const key=canonicalPendingKey(WORLD,ids.turn_id),bytes=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request});
    localStorage.setItem(key,bytes);
    const post=surface==='build'?vi.mocked(postWorldBuildAgentTurn):vi.mocked(postWorldPlayAgentTurn);
    post.mockRejectedValue(new Error('Synthetic connection loss'));
    const view=render(<Harness initial={surface} buildBridge={surface==='build'?retryBridge():undefined}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    openConversationOptions();
    const retained=await screen.findByLabelText('Requests kept for later');
    fireEvent.click(within(retained).getByText(/Kept for later/));
    expect(screen.queryByRole('button',{name:/Restore request|Retry exact saved turn/})).toBeNull();
    await waitFor(()=>expect(localStorage.getItem(key)).toBeNull());
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${ids.turn_id}`)).toBe(bytes);
    view.unmount();render(<Harness initial={surface} buildBridge={surface==='build'?retryBridge():undefined}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    openConversationOptions();
    expect(await screen.findByLabelText('Requests kept for later')).toHaveTextContent(request.message);
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${ids.turn_id}`)).toBe(bytes);
    expect(post).not.toHaveBeenCalled();
  });

  it('retains both canonical and older Play requests without dispatch', async () => {
    const request={...nativePlayRequestFixture(),client_thread_id:'11111111-1111-4111-8111-111111111111',
      turn_id:'22222222-2222-4222-8222-222222222222',message:'Saved Play request'};
    const key=canonicalPendingKey(WORLD,request.turn_id),bytes=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request});
    const other={...request,turn_id:'99999999-9999-4999-8999-999999999999',message:'Other pending request'};
    const legacy=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request:other});
    localStorage.setItem(key,bytes);localStorage.setItem(legacyPendingKey(WORLD),legacy);
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(async posted=>playResponse(posted));
    render(<Harness initial="play"/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    openConversationOptions();
    const retained=await screen.findByLabelText('Requests kept for later');fireEvent.click(within(retained).getByText(/Kept for later/));
    await waitFor(()=>expect(within(retained).getAllByLabelText('Kept play request')).toHaveLength(2));
    expect(screen.queryByRole('button',{name:/Restore request|Retry exact saved turn/})).toBeNull();
    expect(retained).toHaveTextContent(request.message);
    expect(retained).toHaveTextContent('Other pending request');
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it('refuses conflicting same-ID canonical and legacy bytes without replacing either', async () => {
    const request = {...nativePlayRequestFixture(), client_thread_id:'11111111-1111-4111-8111-111111111111',
      turn_id:'22222222-2222-4222-8222-222222222222'};
    const key=canonicalPendingKey(WORLD,request.turn_id),bytes=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request});
    const other=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request:{...request,message:'Different legacy bytes'}});
    localStorage.setItem(key,bytes);localStorage.setItem(legacyPendingKey(WORLD),other);
    render(<Harness initial="play"/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    expect(await screen.findByText(/Different saved requests use the same identity/)).toBeInTheDocument();
    expect(localStorage.getItem(key)).toBe(bytes);expect(localStorage.getItem(legacyPendingKey(WORLD))).toBe(other);
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it('keeps unresolved legacy bytes when a reader retires their recovery notice', async () => {
    const request={...nativePlayRequestFixture(),client_thread_id:'11111111-1111-4111-8111-111111111111',
      turn_id:'22222222-2222-4222-8222-222222222222',message:'Legacy uncertain request'};
    const key=legacyPendingKey(WORLD),bytes=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request});
    localStorage.setItem(key,bytes);render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await waitFor(()=>expect(pendingTurnEntries(localStorage,WORLD)).toEqual([]));
    expect(localStorage.getItem(key)).toBe(bytes);
    expect(localStorage.getItem(`${key}:retained:${request.turn_id}`)).toBe(bytes);
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it('preserves another tab’s pending request when a Play send waits for the World lock',async()=>{
    const key=`dmb:world-play-pending-turn:v1:${encodeURIComponent(WORLD)}`;
    let release!:()=>void;
    void navigator.locks.request(`dmb:world-pending-turn:${encodeURIComponent(WORLD)}`,()=>new Promise<void>(resolve=>{release=resolve;}));
    await waitFor(()=>expect(release).toBeDefined());
    const other={...nativePlayRequestFixture(),client_thread_id:'11111111-1111-4111-8111-111111111111',turn_id:'22222222-2222-4222-8222-222222222222'};
    const otherBytes=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request:other});
    render(<Harness initial="play"/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'My next request'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await act(async()=>{await new Promise(resolve=>setTimeout(resolve,25));});
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    expect(screen.getByRole('button',{name:'Send message'})).toBeDisabled();
    expect(input).toHaveValue('My next request');
    localStorage.setItem(key,otherBytes);await act(async()=>{release();});
    expect(await screen.findByText(/An earlier Play request still needs recovery/)).toBeInTheDocument();
    expect(localStorage.getItem(key)).toBe(otherBytes);expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it.each(['play','build','plan'] as const)('releases %s conversation when another tab holds the save lock', async initial => {
    let release!:()=>void;
    void navigator.locks.request(`dmb:world-pending-turn:${encodeURIComponent(WORLD)}`,()=>new Promise<void>(resolve=>{release=resolve;}));
    await waitFor(()=>expect(release).toBeDefined());
    render(<Harness initial={initial}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Keep my question'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    expect(await screen.findByText(/Saving the request took too long/, {}, {timeout:4000})).toBeInTheDocument();
    expect(screen.queryByRole('article',{name:'Submitted message'})).toBeNull();
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
    expect(input).toHaveValue('Keep my question');
    expect(screen.getByRole('button',{name:'New conversation'})).toBeEnabled();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    await act(async()=>release());
    expect(pendingTurnEntries(localStorage,WORLD)).toEqual([]);
    expect(Object.keys(localStorage).filter(key => key.startsWith("dmb:world-plan-pending-ask:v1:"))).toEqual([]);
  }, 6000);

  it('does not save or send a Build request when the page changes while waiting for the World lock',async()=>{
    let release!:()=>void;
    void navigator.locks.request(`dmb:world-pending-turn:${encodeURIComponent(WORLD)}`,()=>new Promise<void>(resolve=>{release=resolve;}));
    await waitFor(()=>expect(release).toBeDefined());
    const bridge=retryBridge(),view=render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Write a timeline'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(bridge.capture).toHaveBeenCalled());
    view.rerender(<Harness initial="build" buildBridge={bridge} buildSourceRevision={3}/>);
    await act(async()=>{release();});
    expect(await screen.findByText(/The page or conversation changed. Nothing was sent/)).toBeInTheDocument();
    expect(Object.keys(localStorage).filter(key=>key.startsWith(canonicalPendingPrefix(WORLD)))).toEqual([]);
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it('keeps an unsent Play message when browser locking is unavailable',async()=>{
    Object.defineProperty(navigator,'locks',{configurable:true,value:undefined});
    render(<Harness initial="play"/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'An unsent question'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    expect(await screen.findByText(/Browser locking is required/)).toBeInTheDocument();
    expect(input).toHaveValue('An unsent question');expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    expect(Object.keys(localStorage).filter(key=>key.startsWith(canonicalPendingPrefix(WORLD)))).toEqual([]);
  });

  it.each([
    ['failed','canonical'], ['interrupted','canonical'], ['failed','legacy'],
    ['interrupted','quota'], ['failed','changed'], ['failed','eligible'],
  ] as const)('retains an exact %s Build request before terminal cleanup (%s)', async (status, mode) => {
    const clientTurn='00000000-0000-4000-8000-000000000022',failedId='22222222-2222-4222-8222-000000000001',cid=history().conversation_id!;
    const request:WorldBuildAgentTurnRequestV1={schema:'dmb_agent_turn_request_v1',client_thread_id:'00000000-0000-4000-8000-000000000021',turn_id:clientTurn,
      surface:{surface_id:'build',instance_id:'build-instance'},owner_scope:{kind:'world',world_id:WORLD},
      primary_work:{kind:'build',object_id:'source-one',expected_revision:2,expected_content_sha256:SHA},client_work_state:'saved_dirty',
      graph_request:{mode:'world',world_id:WORLD,campaign_id:null,revision_pin:null,focus:{kind:'none',session_id:null,campaign_id:null}},graph_selection:null,message:'Original failed request',
      conversation_baseline:{expected_active_conversation_id:cid,expected_pointer_revision:1,observed_reply_id:null},
      build_draft_context:{snapshot:draftSnapshot(),conversation_id:cid,expected_pointer_revision:1}};
    const key=mode==='legacy'?legacyPendingKey(WORLD):canonicalPendingKey(WORLD,clientTurn);
    const kept=`${legacyPendingKey(WORLD)}:retained:${clientTurn}`;
    const bytes=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request});localStorage.setItem(key,bytes);
    const base=turn('plan',1,''),correlation=await expectedHistoryCorrelationKey(WORLD,clientTurn);
    const terminal={...base,turn_id:failedId,idempotency_key:correlation,lifecycle_status:status,user_text:request.message,assistant_text:null,
      provenance:{...base.provenance,surface_id:'build',surface_instance_id:'build-instance',primary_work:{...base.provenance.primary_work,kind:'build',object_id:'source-one',revision:'2',object_revision:2,content_sha256:SHA}},
      retry_context:{world_id:WORLD,conversation_id:cid,turn_id:failedId,revision:4,root_id:failedId,predecessor_id:null,successor_id:null,ordinal:0,eligible:mode==='eligible',reason:mode==='eligible'?'ready' as const:'send_again' as const}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history([terminal]),schema:'dmb_agent_conversation_history_v3'} as WorldAgentConversationHistoryResponse);
    const originalSet=Storage.prototype.setItem;
    const changed=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request:{...request,message:'Different request bytes'}});
    const spy=mode==='quota'||mode==='changed'?vi.spyOn(Storage.prototype,'setItem').mockImplementation(function(k,v){
      if(k===kept){if(mode==='quota')throw new DOMException('Retention denied','QuotaExceededError');originalSet.call(this,k,v);originalSet.call(this,key,changed);return;}
      return originalSet.call(this,k,v);
    }):null;
    try{
      render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
      if(mode==='quota'){
        await waitFor(()=>expect(spy!.mock.calls.some(([k])=>k===kept)).toBe(true));
        expect(localStorage.getItem(key)).toBe(bytes);expect(localStorage.getItem(kept)).toBeNull();
      }else if(mode==='changed'){
        await waitFor(()=>expect(localStorage.getItem(key)).toBe(changed));
        expect(localStorage.getItem(kept)).toBe(bytes);
      }else{
        await waitFor(()=>expect(localStorage.getItem(kept)).toBe(bytes));
        if(mode==='legacy')expect(localStorage.getItem(key)).toBe(bytes);
        else await waitFor(()=>expect(localStorage.getItem(key)).toBeNull());
      }
      expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    }finally{spy?.mockRestore();}
  });

  it("reopens Play World discussion in Prep without claiming a Run", async () => {
    const answer = "The players could follow the bells.";
    const row = turn("play", 1, answer);
    const provenance = {...row.provenance, primary_work:row.provenance.selected_object};
    const pending = {schema:"dmb_native_play_world_pending_v1",managed_world_id:WORLD,question:row.user_text};
    const seed = nativePlanOpeningWire.context;
    const body = {schema:"dmb_surface_native_context_receipt_v1",receipt_serializer_version:"canonical-json-utf8-v1",
      provenance_sha256:await sha256Hex(canonicalJson(provenance)),
      work_context:{surface_id:"world",origin_surface_id:"play",world_id:WORLD},
      native_query:pending,source_authority:pending,assembled_input:seed.receipt.assembled_input};
    const context_receipt_sha256 = await sha256Hex(canonicalJson(body));
    const plan_context = {...seed,delivery_replay:true,receipt:{...body,context_receipt_sha256},
      completion:{...seed.completion!,surface_id:"play",context_receipt_sha256,answer_context_status:"discussion",
        answer_segments:[{kind:"discussion",text:answer}]}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),schema:"dmb_agent_conversation_history_v3",
      turns:[{...row,turn_id:"44444444-4444-4444-8444-444444444444",provenance,plan_context,
        idempotency_key:await expectedHistoryCorrelationKey(WORLD,"play-question")}]} as WorldAgentConversationHistoryResponse);
    render(<Harness initial="plan" />);
    fireEvent.click(await screen.findByRole("button", {name:"Open",exact:true}));
    expect(await screen.findByText(answer)).toBeVisible();
  });

  it("loads Build history despite an invalid local request without overwriting it", async () => {
    const key = canonicalPendingKey(WORLD, pendingSurfaceTurn);
    localStorage.setItem(key, "{");
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    expect(await screen.findByText("Original Plan answer")).toBeVisible();
    expect(readActiveConversationMessages).toHaveBeenCalledTimes(1);
    expect(localStorage.getItem(key)).toBe("{");
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it('unblocks after a visible completed Build reply', async ({ onTestFinished }) => {
    const id='00000000-0000-4000-8000-000000000022', cid=history().conversation_id!;
    const request:WorldBuildAgentTurnRequestV1={schema:'dmb_agent_turn_request_v1',client_thread_id:'00000000-0000-4000-8000-000000000021',turn_id:id,
      surface:{surface_id:'build',instance_id:'build-instance'},owner_scope:{kind:'world',world_id:WORLD},
      primary_work:{kind:'build',object_id:'source-one',expected_revision:2,expected_content_sha256:SHA},client_work_state:'saved_dirty',
      graph_request:{mode:'world',world_id:WORLD,campaign_id:null,revision_pin:null,focus:{kind:'none',session_id:null,campaign_id:null}},graph_selection:null,message:'A completed request',
      build_draft_context:{snapshot:draftSnapshot(),conversation_id:cid,expected_pointer_revision:1}};
    const key=canonicalPendingKey(WORLD,id),bytes=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request});
    localStorage.setItem(key,bytes);
    const base=turn('plan',1,'Completed answer');
    const terminal={...base,turn_id:"77777777-7777-4777-8777-777777777777",idempotency_key:await expectedHistoryCorrelationKey(WORLD,id),lifecycle_status:'completed' as const,user_text:request.message,
      provenance:{...base.provenance,surface_id:'build',primary_work:{...base.provenance.primary_work,kind:'build',object_id:'source-one',revision:'2',object_revision:2,content_sha256:SHA}}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history([terminal]),schema:'dmb_agent_conversation_history_v3'} as WorldAgentConversationHistoryResponse);
    const digest = vi.spyOn(crypto.subtle, "digest");
    onTestFinished(() => { digest.mockRestore(); });
    render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await screen.findByText('Completed answer');
    await waitFor(()=>expect(localStorage.getItem(key)).toBeNull());
    await waitFor(()=>expect(screen.getByRole('button',{name:'New conversation'})).toBeEnabled());
    expect(screen.queryByText(/Check the previous request before sending/)).not.toBeInTheDocument();
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    // One read with recovery context and one refresh after settlement.
    expect(readActiveConversationMessages).toHaveBeenCalledTimes(2);
    expect(digest.mock.calls.filter(([algorithm]) => algorithm === "SHA-1")).toHaveLength(1);
  });

  it.each(["plan", "play", "build", "running"] as const)("idle composer selection on %s", async mode => {
    const row = turn("plan", 1, "Original Plan answer");
    const page = history(mode === "running"
      ? [row, {...turn("plan", 2, ""), lifecycle_status: "running", assistant_text: null}]
      : [row]);
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(page);
    render(<Harness initial={mode === "running" ? "plan" : mode} />);
    fireEvent.click(await screen.findByRole("button", {name:"Open", exact:true}));
    await screen.findByText("Original Plan answer");
    vi.mocked(warmIdleConversation).mockClear();
    fireEvent.focus(screen.getByRole("textbox", {name:"Message DungeonBuddy"}));
    if (mode !== "running") {
      expect(warmIdleConversation).toHaveBeenCalledWith(expect.objectContaining({
        world_id: WORLD, active_conversation_id: page.conversation_id, pointer_revision: page.pointer_revision,
      }), expect.anything(), mode === "build" ? "build" : "adventure");
    } else {
      expect(warmIdleConversation).not.toHaveBeenCalled();
    }
    vi.mocked(warmIdleConversation).mockClear();
    const input = screen.getByRole("textbox", {name:"Message DungeonBuddy"});
    fireEvent.change(input, {target: {value: "W"}});
    fireEvent.change(input, {target: {value: "What"}});
    expect(warmIdleConversation).toHaveBeenCalledTimes(mode === "plan" || mode === "build" ? 1 : 0);
    expect(input).toHaveValue("What");
  });

  it("hands keyboard focus between the Play launcher and its mounted dock", async () => {
    const user = userEvent.setup();
    render(<Harness initial="play" />);
    const launcher = await screen.findByRole("button", {name:"Open", exact:true});
    launcher.focus();
    await user.keyboard("{Enter}");
    const composer = await screen.findByRole("textbox", {name:"Message DungeonBuddy"});
    expect(composer).toHaveFocus();
    screen.getByRole("button", {name:"Close conversation", exact:true}).focus();
    await user.keyboard("{Enter}");
    expect(await screen.findByRole("button", {name:"Open", exact:true})).toHaveFocus();
  });

  it("keeps Play scrollback when prose arrives after the dock remounts", async () => {
    vi.mocked(postWorldPlayAgentTurn).mockReturnValue(new Promise(() => {}));
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([turn("play", 1, "Earlier Play answer")]));
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", {name:"Open", exact:true}));
    await screen.findByText("Earlier Play answer");
    const input = screen.getByRole("textbox", {name:"Message DungeonBuddy"});
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target:{value:"What happened at the gate?"}});
    fireEvent.click(screen.getByRole("button", {name:"Send message"}));
    await waitFor(() => expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    const [, , transport, reply] = vi.mocked(postWorldPlayAgentTurn).mock.calls[0]!;
    transport?.onDispatch?.();

    fireEvent.click(screen.getByRole("button", {name:"Close conversation", exact:true}));
    fireEvent.click(await screen.findByRole("button", {name:"Open", exact:true}));
    const viewport = await screen.findByRole("log", {name:"Conversation messages"});
    Object.defineProperties(viewport, {
      scrollHeight: {value: 900},
      clientHeight: {value: 200},
    });
    viewport.scrollTop = 75;
    fireEvent.scroll(viewport);
    const geometry = vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      return new DOMRect(0, this === viewport ? 0 : 230, 300, this === viewport ? 200 : 40);
    });
    try {
      await act(async () => {
        reply!({kind:"context_ready"});
        reply!({kind:"text", sequence:1, text:"The gate opens."});
      });
      await screen.findByText("The gate opens.");
      await act(async () => {
        await new Promise<void>(done => requestAnimationFrame(() => requestAnimationFrame(() => done())));
      });
      expect(viewport.scrollTop).toBe(75);
      expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    } finally {
      geometry.mockRestore();
    }
  });

  it("preserves navigation focus when Play mounts an already-open dock", async () => {
    const user = userEvent.setup();
    render(<Harness initial="plan" />);
    await user.click(await screen.findByRole("button", {name:"Open", exact:true}));
    const navigation = screen.getByRole("button", {name:"Switch surface"});
    navigation.focus();
    await user.keyboard("{Enter}");
    await screen.findByRole("button", {name:"Close conversation", exact:true});
    expect(navigation).toHaveFocus();
  });


  it.each([['choice',true,true],['typed',true,true],['prose',true,false],['plus',false,true],['plus',true,true]] as const)('isolates five-turn Build history from %s (copies %s, command %s)', async (action,copies,command)=>{
    vi.mocked(postWorldBuildAgentTurn).mockRejectedValueOnce(new Error('Connection lost'));
    const mount=render(<Harness initial="build" buildBridge={retryBridge()}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Do it'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0];
    const key=legacyPendingKey(WORLD)+':retained:'+request.turn_id;
    await waitFor(()=>expect(localStorage.getItem(key)).not.toBeNull());
    mount.unmount();
    const base=turn('plan',3,'');
    const row={...base,idempotency_key:await expectedHistoryCorrelationKey(WORLD,request.turn_id),user_text:request.message,lifecycle_status:'unconfirmed' as const,assistant_text:null,
      provenance:{...base.provenance,surface_id:'build' as const,surface_instance_id:request.surface.instance_id,
      primary_work:{...base.provenance.primary_work,kind:'build' as const,object_id:'source-one',revision:String(request.primary_work.expected_revision)}}};
    const fifth={...turn('plan',5,'Tower clarification'),turn_id:'22222222-2222-4222-8222-000000000005',provenance:row.provenance};
    const fourth={idempotency_key:"",...turn('plan',4,'Later answer'),provenance:row.provenance};
    const other=JSON.parse(localStorage.getItem(key)!);
    other.request.turn_id='44444444-4444-4444-8444-444444444444';other.request.message=fourth.user_text;
    fourth.idempotency_key=await expectedHistoryCorrelationKey(WORLD,other.request.turn_id);
    localStorage.setItem(legacyPendingKey(WORLD)+':retained:'+other.request.turn_id,JSON.stringify(other));
    if (!copies) { localStorage.removeItem(key); localStorage.removeItem(legacyPendingKey(WORLD)+':retained:'+other.request.turn_id); }
    const commandId="55555555-5555-4555-8555-555555555555";
    const cmdkey='dmb:world-agent-new-conversation:v1:'+encodeURIComponent(WORLD)+':'+commandId;
    if (command) localStorage.setItem(cmdkey,JSON.stringify({schema:'dmb_world_pending_new_conversation_v1',worldId:WORLD,documentId:null,request:{schema:'dmb_agent_new_conversation_v1',command_id:commandId,expected_pointer_revision:1018,expected_active_conversation_id:history().conversation_id}}));
    const read=vi.mocked(readActiveConversationMessages).getMockImplementation()!;
    vi.mocked(readActiveConversationMessages).mockImplementation(async(...args)=>{
      const page=await read(...args);
      return {...page,messages:(action==='typed'?[...page.messages].reverse():page.messages).map(m=>m.sequence!==5?m:{...m,reply_object:{kind:'questions' as const,questions:[{text:'Keep the towers?', options:['Keep them','Remove them']}],source:{world_id:WORLD,conversation_id:page.conversation_id!,turn_id:fifth.turn_id,document_id:'source-one',surface_id:'build' as const}}})}
    });
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async(_w,o)=>{if(o?.limit===1){return new Promise<never>(()=>{})};return {...history([turn('plan',1,'Intro'),turn('plan',2,'Offer'),row,fourth,fifth]),pointer_revision:1021}});
    render(<Harness initial="build" buildBridge={retryBridge()}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await screen.findByLabelText('Your answer');
    await waitFor(()=>expect(screen.getByLabelText('Your answer')).toBeEnabled());
    expect(screen.queryByText(/Buddy is checking saved history/)).toBeNull();
    if (copies) expect(localStorage.getItem(key)).not.toBeNull();
    expect(vi.mocked(getWorldAgentConversationHistory).mock.calls.some(([,opts])=>opts?.limit===1)).toBe(false);
    const plus=screen.getByRole('button',{name:'New conversation'});
    expect(plus).toBeEnabled();
    if (action==='plus') {
      fireEvent.click(plus);
      await waitFor(()=>expect(postWorldAgentNewConversation).toHaveBeenCalledOnce());
      expect(postWorldBuildAgentTurn).toHaveBeenCalledOnce();
      return;
    }
    vi.mocked(postWorldBuildAgentTurn).mockImplementationOnce(()=>new Promise(()=>{}));
    if(action==='choice') fireEvent.click(screen.getByRole('button',{name:'Keep them'}));
    else fireEvent.change(screen.getByLabelText(action==='typed'?'Your answer':'Message DungeonBuddy'),{target:{value:'New answer'}});
    if (action!=='choice') fireEvent.click(screen.getByRole('button',{name:action==='prose'?'Send message':'Send answer'}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(2));
    const next=vi.mocked(postWorldBuildAgentTurn).mock.calls[1]![0];
    expect(next.turn_id).not.toBe(request.turn_id);
    if(action==='prose') expect(next.clarification_choice).toBeUndefined();
    else expect(next.clarification_choice).toMatchObject({turn_id:fifth.turn_id,pointer_revision:1021,...(action==='choice'?{option_index:0}:{answers:['New answer']})});
  });
  it('starts a new conversation while preserving an unresolved saved request', async () => {
    vi.mocked(postWorldPlayAgentTurn).mockRejectedValue(new Error('Connection lost'));
    vi.mocked(postWorldAgentNewConversation).mockImplementation(async (worldId, command) => {
      vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),conversation_id:'22222222-2222-4222-8222-222222222222',active_conversation_id:'22222222-2222-4222-8222-222222222222',pointer_revision:2});
      return {schema:'dmb_agent_new_conversation_response_v1',world_id:worldId,conversation_id:'22222222-2222-4222-8222-222222222222',active_conversation_id:'22222222-2222-4222-8222-222222222222',pointer_revision:command.expected_pointer_revision+1};
    });
    render(<Harness initial="play"/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'My unresolved question'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldPlayAgentTurn).mock.calls[0]![0],key=canonicalPendingKey(WORLD,request.turn_id);
    const retainedKey=`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
    await waitFor(()=>expect(localStorage.getItem(retainedKey)).not.toBeNull());
    const bytes=localStorage.getItem(retainedKey);
    expect(JSON.parse(bytes!).request).toEqual(request);
    expect(screen.queryByRole('button',{name:'Keep for later'})).not.toBeInTheDocument();
    expect(screen.queryByRole('button',{name:'Check saved request'})).not.toBeInTheDocument();
    const newConversation=screen.getByRole('button',{name:'New conversation'});
    await waitFor(()=>expect(newConversation).toBeEnabled());fireEvent.click(newConversation);
    await waitFor(()=>expect(postWorldAgentNewConversation).toHaveBeenCalledTimes(1));
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(bytes);
    expect(localStorage.getItem(key)).toBeNull();expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    await waitFor(()=>expect(screen.queryByText(/Check the previous request before sending/)).not.toBeInTheDocument());
  });

  it("resumes interrupted Play history automatically on focus and reconnect", async () => {
    let disconnect!: (reason: Error) => void;
    vi.mocked(postWorldPlayAgentTurn).mockReturnValue(new Promise((_, fail) => { disconnect = fail; }));
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", {name:"Open", exact:true}));
    const input = screen.getByRole("textbox", {name:"Message DungeonBuddy"});
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target:{value:"What happened at the gate?"}});
    fireEvent.click(screen.getByRole("button", {name:"Send message"}));
    await waitFor(() => expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    await act(async () => { disconnect(new Error("Connection lost")); });
    expect(await screen.findByText("Buddy is checking saved history for this reply.")).toHaveAttribute("role", "status");
    vi.useFakeTimers({shouldClearNativeTimers: true});
    try {
      fireEvent(window, new Event("focus"));
      await act(async () => { await vi.advanceTimersByTimeAsync(230_000); });
      expect(screen.getByText("Buddy hasn't found a saved reply yet.")).toHaveAttribute("role", "status");
      expect(screen.queryByText("Buddy is checking saved history for this reply.")).not.toBeInTheDocument();
      const readCount = vi.mocked(getWorldAgentConversationHistory).mock.calls.length;
      expect(screen.queryByRole("button",{name:"Check saved history again"})).toBeNull();
      await act(async()=>{input.focus();fireEvent(window,new Event("focus"));});
      expect(screen.getByText("Buddy is checking saved history for this reply.")).toBeVisible();
      expect(vi.mocked(getWorldAgentConversationHistory).mock.calls.length).toBeGreaterThan(readCount);
      expect(input).toHaveFocus();

      const online = vi.spyOn(navigator, "onLine", "get").mockReturnValue(false);
      try {
        fireEvent(window, new Event("offline"));
        expect(screen.getByText("You're offline. Buddy will check saved history when you reconnect.")).toHaveAttribute("role", "status");
        expect(screen.queryByRole("button", {name:"Check saved history again"})).not.toBeInTheDocument();
        online.mockReturnValue(true);
        await act(async()=>{fireEvent(window, new Event("online"));});
        expect(screen.getByText("Buddy is checking saved history for this reply.")).toBeVisible();
      } finally {
        online.mockRestore();
      }
      expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    } finally {
      vi.useRealTimers();
    }
  });

  it.each(['build','play'] as const)('allows a new %s message after an interrupted request without recovery controls', async surface => {
    const send=surface==='build'?vi.mocked(postWorldBuildAgentTurn):vi.mocked(postWorldPlayAgentTurn);
    send.mockRejectedValue(new Error('Connection lost'));
    render(<Harness initial={surface} buildBridge={surface==='build'?retryBridge():undefined}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'First question'}});
    await waitFor(()=>expect(screen.getByRole('button',{name:'Send message'})).toBeEnabled());
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(send).toHaveBeenCalledTimes(1));
    const first=send.mock.calls[0]![0],retained=`${legacyPendingKey(WORLD)}:retained:${first.turn_id}`;
    await waitFor(()=>expect(localStorage.getItem(retained)).not.toBeNull());
    expect(await screen.findByText('Buddy is checking saved history for this reply.')).toHaveAttribute('role', 'status');
    let historyReadStarted = false;
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(() => {
      historyReadStarted = true;
      return new Promise(() => {});
    });
    fireEvent(window, new Event('focus'));
    await waitFor(() => expect(historyReadStarted).toBe(true),{timeout:4500});
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history());
    fireEvent.change(input,{target:{value:'A different question'}});
    await waitFor(()=>expect(screen.getByRole('button',{name:'Send message'})).toBeEnabled());
    expect(screen.queryByText(/Check the previous request before sending/)).not.toBeInTheDocument();
    expect(screen.queryByRole('button',{name:'Check saved request'})).not.toBeInTheDocument();
    expect(screen.queryByRole('button',{name:'Keep for later'})).not.toBeInTheDocument();
    let rejectSecond!: (reason: Error) => void;
    send.mockReturnValueOnce(new Promise((_, reject) => { rejectSecond = reject; }));
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(send).toHaveBeenCalledTimes(2));
    expect(screen.queryByText('Buddy is checking saved history for this reply.')).not.toBeInTheDocument();
    expect(screen.getByRole('button',{name:'Send message'})).toBeDisabled();
    await act(async () => rejectSecond(new Error('Second connection lost')));
    expect(await screen.findByText('Buddy is checking saved history for earlier replies.')).toHaveAttribute('role', 'status');
    expect(send.mock.calls[1]![0].message).toBe('A different question');
    expect(send.mock.calls[1]![0].turn_id).not.toBe(first.turn_id);
    expect(JSON.parse(localStorage.getItem(retained)!).request).toEqual(first);
    const second=send.mock.calls[1]![0];
    await waitFor(()=>expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${second.turn_id}`)).not.toBeNull());
  });

  it.each([403, 503])("handles a %s recovery read without resending the interrupted Play request", async status => {
    vi.mocked(postWorldPlayAgentTurn).mockRejectedValueOnce(new TypeError("Connection lost"));
    render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole("button", {name:"Open", exact:true}));
    const input = screen.getByLabelText("Message DungeonBuddy");
    const send = screen.getByRole("button", {name:"Send message"});
    fireEvent.change(input, {target:{value:"Interrupted question"}});
    await waitFor(()=>expect(send).toBeEnabled());
    fireEvent.click(send);
    await screen.findByText("Buddy is checking saved history for this reply.");
    let readFailed = false;
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => {
      readFailed = true;
      throw new LiveApiError("Recovery read failed", status);
    });
    fireEvent(window, new Event("focus"));
    await waitFor(()=>expect(readFailed).toBe(true),{timeout:4500});
    fireEvent.change(input, {target:{value:"Different question"}});
    if (status === 403) {
      await waitFor(()=>expect(send).toBeDisabled());
    } else {
      expect(send).toBeEnabled();
      expect(screen.queryByText("Recovery read failed")).not.toBeInTheDocument();
    }
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
  });

  it.each([true, false])("binds a direct Graph result from unrelated Prep (valid receipt %s)", async valid => {
    vi.mocked(postWorldPlanAgentTurn).mockImplementation(async request => {
      const base = planResponse(request);
      return { ...base, graph_write_root_turn_id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
        graph_write_receipt: {node_id: "person", assertion_id: valid ? "edge" : ""},
        primary_work: {...base.primary_work, content_basis: null},
        conversation: {...base.conversation, pointer_id: null, pointer_status: "reused" as const} };
    });
    render(<Harness/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Elira Vale leads the Northern Watch. Save that relationship.'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    const submitted = vi.mocked(postWorldPlanAgentTurn).mock.calls[0][0];
    expect(submitted.plan_context_policy).toBeDefined();
    expect(submitted.conversation_baseline).toEqual({
      expected_active_conversation_id: history().active_conversation_id,
      expected_pointer_revision: history().pointer_revision,
      observed_reply_id: "turn-1",
    });
    await waitFor(()=>expect(input).toBeEnabled());
    await waitFor(()=>expect(Object.keys(localStorage).filter(k=>k.startsWith('dmb:world-plan-pending-ask:v1:'))).toHaveLength(valid ? 0 : 1));
  });

  it('settles a completed Plan request without browser locks', async () => {
    Object.defineProperty(navigator,'locks',{configurable:true,value:undefined});
    vi.mocked(postWorldPlanAgentTurn).mockImplementation(async request=>({...planResponse(request),schema:'dmb_agent_turn_response_v2' as const,plan_context:await planGraphContext('plan_only_graph_unused',{request})}));
    render(<Harness/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'A successful Plan request'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    await waitFor(()=>expect(Object.keys(localStorage).filter(k=>k.startsWith('dmb:world-plan-pending-ask:v1:'))).toEqual([]));
    expect(screen.queryByText(/outcome.*unconfirmed/i)).not.toBeInTheDocument();
  });

  it('lets Plan send without browser locks and retains an uncertain request', async () => {
    Object.defineProperty(navigator,'locks',{configurable:true,value:undefined});
    vi.mocked(postWorldPlanAgentTurn).mockRejectedValue(new Error('Connection lost'));
    render(<Harness/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Plan request without locks'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    const key=Object.keys(localStorage).find(k=>k.startsWith('dmb:world-plan-pending-ask:v1:'))!;
    expect(localStorage.getItem(key)).not.toBeNull();
    await waitFor(()=>expect(screen.getByRole('button',{name:'New conversation'})).toBeEnabled());
  });

  it.each(['', 'My newer question', 'Ask about the tower'])('does not repopulate dispatched Prep text after disconnect and reload (next draft: %s)', async next => {
    let disconnect!: (error:Error)=>void;
    vi.mocked(postWorldPlanAgentTurn).mockImplementationOnce((_req,_retrieval,observer)=> {
      observer?.onDispatch?.();
      return new Promise((_,reject)=>{disconnect=reject;});
    });
    const view=render(<Harness/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Ask about the tower'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    expect(input).toHaveValue('');
    if (next) fireEvent.change(input,{target:{value:next}});
    await act(async()=>disconnect(new Error('Reply stream disconnected')));
    await waitFor(()=>expect(screen.getByRole('button',{name:'New conversation'})).toBeEnabled());
    expect(input).toHaveValue(next);
    const key=Object.keys(localStorage).find(k=>k.startsWith('dmb:world-plan-pending-ask:v1:'))!;
    const bytes=localStorage.getItem(key);
    expect(bytes).toContain('Ask about the tower');
    view.unmount();
    render(<Harness/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await waitFor(()=>expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue(next));
    expect(localStorage.getItem(key)).toBe(bytes);
    expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1);
  });

  it('allows a new Plan question after an uncertain request while keeping its original bytes', async () => {
    vi.mocked(postWorldPlanAgentTurn).mockRejectedValue(new Error('Connection lost'));
    render(<Harness/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'First Plan question'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    const key=Object.keys(localStorage).find(k=>k.startsWith('dmb:world-plan-pending-ask:v1:'))!,bytes=localStorage.getItem(key);
    expect(bytes).not.toBeNull();
    fireEvent.change(input,{target:{value:'Second Plan question'}});
    await waitFor(()=>expect(screen.getByRole('button',{name:'Send message'})).toBeEnabled());
    expect(screen.queryByText(/Check the previous request before sending/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(2));
    expect(localStorage.getItem(key)).toBe(bytes);
    await waitFor(()=>expect(screen.getByRole('button',{name:'New conversation'})).toBeEnabled());
  });

  it('preserves an interrupted request when New conversation is clicked while automatic saving waits', async ({ onTestFinished }) => {
    let rejectFirst!:(reason:Error)=>void;
    vi.mocked(postWorldPlayAgentTurn).mockImplementationOnce(()=>new Promise((_resolve,reject)=>{rejectFirst=reject;}));
    vi.mocked(postWorldAgentNewConversation).mockImplementation(async (worldId, command)=>({schema:'dmb_agent_new_conversation_response_v1',world_id:worldId,
      conversation_id:'22222222-2222-4222-8222-222222222222',active_conversation_id:'22222222-2222-4222-8222-222222222222',pointer_revision:command.expected_pointer_revision+1}));
    render(<Harness initial="play"/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Uncertain question'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldPlayAgentTurn).mock.calls[0]![0],key=canonicalPendingKey(WORLD,request.turn_id),bytes=localStorage.getItem(key);
    const slot = `dmb:world-pending-turn:${encodeURIComponent(WORLD)}`;
    let release!: () => void;
    void navigator.locks.request(slot, () => new Promise<void>(resolve => { release = resolve; }));
    await waitFor(() => expect(release).toBeDefined());
    const locks = vi.spyOn(navigator.locks, "request");
    onTestFinished(() => { locks.mockRestore(); release(); });
    await act(async () => rejectFirst(new Error("Connection lost")));
    await waitFor(() => expect(locks.mock.calls.some(([name]) => name === slot)).toBe(true));
    const button = screen.getByRole("button", { name: "New conversation" });
    await waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    await waitFor(()=>expect(screen.getByRole('button',{name:'New conversation'})).toHaveAttribute('title','A new conversation is already starting.'));
    openConversationOptions();
    expect(screen.queryByRole('button',{name:/Restore request|Retry exact saved turn/})).toBeNull();
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    await act(async()=>release());
    await waitFor(()=>expect(postWorldAgentNewConversation).toHaveBeenCalledTimes(1));
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(bytes);
    expect(localStorage.getItem(key)).toBeNull();expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    expect(await screen.findByLabelText('Requests kept for later')).toBeInTheDocument();
  });

  it('does not apply old World history after terminal cleanup waits on a lock',async()=>{
    const clientTurn='00000000-0000-4000-8000-000000000022',failedId='22222222-2222-4222-8222-000000000001',cid=history().conversation_id!;
    const request:WorldBuildAgentTurnRequestV1={schema:'dmb_agent_turn_request_v1',client_thread_id:'00000000-0000-4000-8000-000000000021',turn_id:clientTurn,
      surface:{surface_id:'build',instance_id:'build-instance'},owner_scope:{kind:'world',world_id:WORLD},
      primary_work:{kind:'build',object_id:'source-one',expected_revision:2,expected_content_sha256:SHA},client_work_state:'saved_dirty',
      graph_request:{mode:'world',world_id:WORLD,campaign_id:null,revision_pin:null,focus:{kind:'none',session_id:null,campaign_id:null}},graph_selection:null,message:'Old World request',
      conversation_baseline:{expected_active_conversation_id:cid,expected_pointer_revision:1,observed_reply_id:null},
      build_draft_context:{snapshot:draftSnapshot(),conversation_id:cid,expected_pointer_revision:1}};
    const key=`dmb:world-play-pending-turn:v1:${WORLD}`,raw=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request});localStorage.setItem(key,raw);
    const base=turn('plan',1,''),correlation=await expectedHistoryCorrelationKey(WORLD,clientTurn);
    const terminal={...base,turn_id:failedId,idempotency_key:correlation,lifecycle_status:'interrupted' as const,user_text:request.message,
      provenance:{...base.provenance,surface_id:'build',surface_instance_id:'build-instance',primary_work:{...base.provenance.primary_work,kind:'build',object_id:'source-one',revision:'2',object_revision:2,content_sha256:SHA}},
      retry_context:{world_id:WORLD,conversation_id:cid,turn_id:failedId,revision:4,root_id:failedId,predecessor_id:null,successor_id:null,ordinal:0,eligible:true,reason:'ready' as const}};
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async world=>world===WORLD
      ? {...history([terminal]),schema:'dmb_agent_conversation_history_v3'}
      : {...history(),schema:'dmb_agent_conversation_history_v3',world_id:world});
    let release!:()=>void;const lockSpy=vi.spyOn(navigator.locks,'request');
    void navigator.locks.request(`dmb:world-pending-turn:${encodeURIComponent(WORLD)}`,()=>new Promise<void>(resolve=>{release=resolve;}));
    await waitFor(()=>expect(release).toBeDefined());
    render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await waitFor(()=>expect(lockSpy.mock.calls.length).toBeGreaterThanOrEqual(2));
    fireEvent.click(screen.getByRole('button',{name:'Switch World'}));await act(async()=>{release();});
    expect(localStorage.getItem(key)).toBe(raw);
    expect(screen.queryByText('The World changed. The saved request was retained.')).not.toBeInTheDocument();
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it('preserves both envelopes when cleanup waits behind another tab replacing the pending slot',async()=>{
    let reject!:(reason:Error)=>void;
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(()=>new Promise((_resolve,fail)=>{reject=fail;}));
    render(<Harness initial="play"/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Original question'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    const key=canonicalPendingKey(WORLD,vi.mocked(postWorldPlayAgentTurn).mock.calls[0]![0].turn_id),original=localStorage.getItem(key)!;
    const originalRequest=JSON.parse(original).request,retainedKey=`${legacyPendingKey(WORLD)}:retained:${originalRequest.turn_id}`;
    const replacement=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request:{...originalRequest,turn_id:'99999999-9999-4999-8999-999999999999',message:'Other tab question'}});
    let release!:()=>void;
    void navigator.locks.request(`dmb:world-pending-turn:${encodeURIComponent(WORLD)}`,()=>new Promise<void>(resolve=>{release=resolve;}));
    await waitFor(()=>expect(release).toBeDefined());
    await act(async()=>reject(new Error('Transport interrupted')));
    localStorage.setItem(retainedKey,original);localStorage.setItem(key,replacement);
    await act(async()=>{release();});
    expect(await screen.findByText('The pending request changed. Its recovery copy was kept.')).toBeInTheDocument();
    expect(localStorage.getItem(retainedKey)).toBe(original);expect(localStorage.getItem(key)).toBe(replacement);
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
  });

  it.each(['build', 'play'] as const)('keeps an unresolved %s request with exact references without dispatch', async surface => {
    vi.stubGlobal("navigation", {currentEntry:{key:"same-entry"}});
    onTestFinished(() => vi.unstubAllGlobals());
    const refs = authoredReferences([surface === 'build' ? authoredRef('original-box') : {
      schema:'dmb_authored_source_reference_v1',managed_world_id:WORLD,native_world_id:'native',binding_version:1,
      knowledge_revision:'selected-revision',source_artifact_id:'source-20',source_revision_id:'saved-20',
      evidence_ref_id:'opening-20',content_sha256:SHA,selection_kind:'section',section_id:'b'.repeat(64),label:'Session 20 ending',
    }]);
    writeComposerReferences(sessionStorage, WORLD, surface === 'play' ? RUN : 'source-one', null, refs.references, null, surface);
    const post = surface === 'play' ? vi.mocked(postWorldPlayAgentTurn) : vi.mocked(postWorldBuildAgentTurn);
    post.mockRejectedValue(new Error('Transport interrupted'));
    let view = render(<Harness initial={surface} buildBridge={surface === 'build' ? retryBridge() : undefined}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    let input = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Original question with selected material.'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
    const request = post.mock.calls[0]![0], pendingKey = canonicalPendingKey(WORLD, request.turn_id);
    const keptKey = `${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
    await waitFor(()=>expect(localStorage.getItem(keptKey)).not.toBeNull());
    const raw = localStorage.getItem(keptKey)!;
    expect(JSON.parse(raw).replySend).toEqual(["same-entry", performance.timeOrigin, expect.any(Number)]);
    expect(request).not.toHaveProperty("replySend");
    fireEvent.change(input,{target:{value:'Keep my newer independent thought.'}});
    await waitFor(() => expect(pendingTurnEntries(localStorage,WORLD)).toEqual([]));
    expect(localStorage.getItem(pendingKey)).toBeNull();
    expect(localStorage.getItem(keptKey)).toBe(raw);
    expect(input).toHaveValue('Keep my newer independent thought.');
    await waitFor(() => expect(screen.getByRole('button',{name:'Send message'})).toBeEnabled());
    expect(post).toHaveBeenCalledTimes(1);
    view.unmount();
    view = render(<Harness initial={surface} buildBridge={surface === 'build' ? retryBridge() : undefined}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    input = await screen.findByLabelText('Message DungeonBuddy');
    openConversationOptions();
    const kept = await screen.findByLabelText('Requests kept for later');
    fireEvent.click(within(kept).getByText('Kept for later · 1'));
    expect(kept).toHaveTextContent('Original question with selected material.');
    expect(within(kept).getByLabelText('Kept request references')).toHaveTextContent(surface === 'play' ? 'Session 20 ending' : 'original-box');
    expect(screen.queryByRole('button',{name:/Restore request|Retry exact saved turn/})).toBeNull();
    expect(localStorage.getItem(pendingKey)).toBeNull();
    expect(localStorage.getItem(keptKey)).toBe(raw);
    expect(input).toHaveValue('Keep my newer independent thought.');
    expect(post).toHaveBeenCalledTimes(1);
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
    await waitFor(() => expect(screen.getByRole('button',{name:'Send message'})).toBeEnabled());
  });

  it.each(['quota', 'collision', 'newer-pending', 'cleanup', 'cleanup-noop'] as const)('retains pending recovery when keep-for-later encounters %s', async mode => {
    let reject!:(reason:Error)=>void;
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(()=>new Promise((_resolve,fail)=>{reject=fail;}));
    render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Keep this exact failed request.'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    const request = vi.mocked(postWorldPlayAgentTurn).mock.calls[0]![0], pendingKey = canonicalPendingKey(WORLD, request.turn_id);
    const raw = localStorage.getItem(pendingKey)!, keptKey = `${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
    const newer = JSON.stringify({...JSON.parse(raw),request:{...request,turn_id:'99999999-9999-4999-8999-999999999999',message:'A newer pending request.'}});
    if (mode === 'collision') localStorage.setItem(keptKey, 'a different retained copy');
    if (mode === 'newer-pending') localStorage.setItem(pendingKey, newer);
    const set = Storage.prototype.setItem, remove = Storage.prototype.removeItem;
    const spy = mode === 'quota' ? vi.spyOn(Storage.prototype,'setItem').mockImplementation(function(key,value) {
      if (key === keptKey) throw new DOMException('Storage full','QuotaExceededError');
      return set.call(this,key,value);
    }) : mode === 'cleanup' || mode === 'cleanup-noop' ? vi.spyOn(Storage.prototype,'removeItem').mockImplementation(function(key) {
      if (key === pendingKey) { if (mode === 'cleanup-noop') return; throw new Error('Cleanup interrupted'); }
      return remove.call(this,key);
    }) : null;
    try {
      await act(async()=>reject(new Error('Transport interrupted')));
      await screen.findByText(/Storage full|could not be kept for later|different retained request|pending request changed|Cleanup interrupted|pending recovery copy could not be cleared/i);
      expect(localStorage.getItem(pendingKey)).toBe(mode === 'newer-pending' ? newer : raw);
      expect(screen.getByRole('button',{name:'Send message'})).toBeDisabled();
      expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
      if (mode.startsWith('cleanup')) expect(localStorage.getItem(keptKey)).toBe(raw);
      if (mode === 'collision') expect(localStorage.getItem(keptKey)).toBe('a different retained copy');
    } finally { spy?.mockRestore(); }
  });

  it("checks the last pending identity without rescanning storage per request", async () => {
    const pending = [2, 3, 4].map(digit => {
      const request = {
        ...nativePlayRequestFixture(),
        client_thread_id: "11111111-1111-4111-8111-111111111111",
        turn_id: `22222222-2222-4222-8222-22222222222${digit}`,
      };
      const key = canonicalPendingKey(WORLD, request.turn_id);
      const bytes = JSON.stringify({ schema: "dmb_world_play_pending_turn_v1", request });
      localStorage.setItem(key, bytes);
      return { key, bytes, id: request.turn_id };
    });
    const rejected = `dmb:rejected-authored-build:v1:${WORLD}:other-page:${pending[2]!.id}`;
    localStorage.setItem(rejected, "{}");
    const keys = vi.spyOn(Storage.prototype, "key");
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    expect(await screen.findByText(/A retained rejected request needs inspection/)).toBeVisible();
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    for (const { key, bytes } of pending) expect(localStorage.getItem(key)).toBe(bytes);
    expect(localStorage.getItem(rejected)).toBe("{}");
    // Pending identities, retained copies and new conversation commands share a pass.
    expect(keys.mock.results.filter(result => result.value === rejected)).toHaveLength(1);
  });

  it("loads kept and rejected requests together without conflating damaged records", async () => {
    const request = { ...nativePlayRequestFixture(), client_thread_id: "11111111-1111-4111-8111-111111111111", turn_id: "22222222-2222-4222-8222-222222222222" };
    const kept = `dmb:world-play-pending-turn:v1:${WORLD}:retained:${request.turn_id}`;
    const rejected = `dmb:rejected-authored-build:v1:${WORLD}:other-page:99999999-9999-4999-8999-999999999999`;
    localStorage.setItem(kept, JSON.stringify({ schema: "dmb_world_play_pending_turn_v1", request }));
    localStorage.setItem(rejected, "unreadable");
    const command = `dmb:world-agent-new-conversation:v1:${encodeURIComponent(WORLD)}:broken`;
    localStorage.setItem(command, "unreadable command");
    const keys = vi.spyOn(Storage.prototype, "key");
    render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    openConversationOptions();
    expect(await screen.findByLabelText("Requests kept for later")).toHaveTextContent("Kept for later · 1");
    expect(screen.getByText(/1 retained rejection copy needs inspection/)).toBeVisible();
    expect(localStorage.getItem(rejected)).toBe("unreadable");
    expect(screen.getByLabelText("Unreadable New Conversation recovery")).toHaveTextContent("needs attention");
    expect(localStorage.getItem(command)).toBe("unreadable command");
    // A damaged receipt must not hide a damaged command or trigger a second scan.
    expect(keys.mock.results.filter(result => result.value === kept)).toHaveLength(1);
  });

  it('does not replace another pending envelope when inspecting a kept request', async () => {
    const request = {...nativePlayRequestFixture(),client_thread_id:'11111111-1111-4111-8111-111111111111',turn_id:'22222222-2222-4222-8222-222222222222'};
    const pendingKey = `dmb:world-play-pending-turn:v1:${WORLD}`;
    const raw = JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request});
    localStorage.setItem(`${pendingKey}:retained:${request.turn_id}`,raw);
    render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    openConversationOptions();
    const kept = await screen.findByLabelText('Requests kept for later');
    fireEvent.click(within(kept).getByText('Kept for later · 1'));
    const newer = JSON.stringify({...JSON.parse(raw),request:{...request,turn_id:'99999999-9999-4999-8999-999999999999'}});
    localStorage.setItem(pendingKey,newer);
    fireEvent.click(within(kept).getByText('Original request'));
    expect(localStorage.getItem(pendingKey)).toBe(newer);
    expect(localStorage.getItem(`${pendingKey}:retained:${request.turn_id}`)).toBe(raw);
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it.each(['transport','rejected','rejected_newer'] as const)('retains Play source references after %s failure and reload',async failure=>{
    const refs=authoredReferences([{schema:'dmb_authored_source_reference_v1',managed_world_id:WORLD,native_world_id:'native',binding_version:1,knowledge_revision:'selected-revision',source_artifact_id:'source-20',source_revision_id:'saved-20',evidence_ref_id:'opening-20',content_sha256:'a'.repeat(64),selection_kind:'section',section_id:'b'.repeat(64),label:'Session 20 ending'}]);
    writeComposerReferences(sessionStorage,WORLD,RUN,null,refs.references,null,'play');
    const view=render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open'}));
    const input=await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(()=>expect(input).toBeEnabled());
    expect(screen.getByRole('region',{name:'Play request references'})).toHaveTextContent('Session 20 ending');
    let reject!: (reason:Error)=>void;
    if(failure==='rejected_newer')vi.mocked(postWorldPlayAgentTurn).mockImplementation(()=>new Promise((_,fail)=>{reject=fail;}));
    else vi.mocked(postWorldPlayAgentTurn).mockRejectedValue(failure==='transport'?new Error('Reference transport interrupted'):new LiveApiError('Selected reference unavailable',409,{code:'authored_source_unavailable'}));
    fireEvent.change(input,{target:{value:'What happens in this selected recap?'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    if(failure==='rejected_newer'){
      await waitFor(()=>expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
      const pending=localStorage.getItem(canonicalPendingKey(WORLD, vi.mocked(postWorldPlayAgentTurn).mock.calls[0]![0].turn_id));
      fireEvent.change(input,{target:{value:'A newer independent draft'}});
      const newer=readComposerReferences(sessionStorage,WORLD,RUN,'play');
      await act(async()=>reject(new LiveApiError('Selected reference unavailable',409,{code:'authored_source_unavailable'})));
      await waitFor(()=>expect(Object.keys(localStorage).some(key=>key.startsWith(legacyPendingKey(WORLD)+':retained:'))).toBe(true));
      expect(input).toHaveValue('A newer independent draft');
      expect(readComposerReferences(sessionStorage,WORLD,RUN,'play')).toEqual(newer);
      expect(localStorage.getItem(legacyPendingKey(WORLD)+':retained:'+vi.mocked(postWorldPlayAgentTurn).mock.calls[0][0].turn_id)).toBe(pending);
      expect(JSON.parse(pending!).request.authored_references).toEqual(refs);
      return;
    }
    await waitFor(()=>expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    const frozen=vi.mocked(postWorldPlayAgentTurn).mock.calls[0][0];
    expect(frozen.authored_references).toEqual(refs);
    expect(readComposerReferences(sessionStorage,WORLD,RUN,'play').submittedTurnId).toBe(frozen.turn_id);
    expect(readComposerReferences(sessionStorage,WORLD,'plan-one','plan').references).toEqual([]);
    const key=legacyPendingKey(WORLD)+':retained:'+frozen.turn_id;
    await waitFor(()=>expect(JSON.parse(localStorage.getItem(key) ?? '{}').request).toEqual(frozen));
    view.unmount();
    render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open'}));
    await waitFor(()=>expect(screen.getByLabelText('Message DungeonBuddy')).toBeEnabled());
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    openConversationOptions();
    const kept=await screen.findByLabelText('Requests kept for later');
    fireEvent.click(within(kept).getByText(/Kept for later/));
    expect(within(kept).getByLabelText('Kept request references')).toHaveTextContent('Session 20 ending');
    expect(JSON.parse(localStorage.getItem(key)!).request).toEqual(frozen);
  });

  it('freezes Plan references into the saved pending request before dispatch',async()=>{
    const references=authoredReferences([authoredRef('plan-selected')]);
    writeComposerReferences(sessionStorage,WORLD,'plan-one',null,references.references,null,'plan');
    vi.mocked(postWorldPlanAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    render(<Harness initial="plan"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open'}));
    const input=await screen.findByLabelText('Message DungeonBuddy');
    fireEvent.change(input,{target:{value:'Use the selected context'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message',exact:true}));
    await waitFor(()=>expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldPlanAgentTurn).mock.calls[0]![0];
    expect(request.authored_references).toEqual(references);
    const pending=Object.values(localStorage).map(value=>{try{return JSON.parse(value);}catch{return null;}})
      .find(value=>value?.request?.turn_id===request.turn_id);
    expect(pending.request.authored_references).toEqual(references);
    expect(readComposerReferences(sessionStorage,WORLD,'plan-one','plan')?.references).toEqual([]);
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it.each([false,true])('retries Plan using original references and preserves newer input: %s',async(hasReferences)=>{
    const original=authoredReferences([authoredRef('original-selection')]);
    const prior=turn('plan',1,'');
    const terminal={...prior,lifecycle_status:'interrupted' as const,
      idempotency_key:'11111111-1111-4111-8111-000000000001',
      ...(hasReferences?{authored_references:original}:{})};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history([terminal]),schema:'dmb_agent_conversation_history_v3'});
    const newer=writeComposerReferences(sessionStorage,WORLD,'plan-one',null,[authoredRef('newer-selection')],null,'plan');
    vi.mocked(postWorldPlanAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    render(<Harness initial="plan"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open'}));
    const input=await screen.findByLabelText('Message DungeonBuddy');
    fireEvent.change(input,{target:{value:'Keep this newer question'}});
    const retry=await screen.findByRole('button',{name:'Retry question'});
    await waitFor(()=>expect(retry).toBeEnabled());fireEvent.click(retry);
    await waitFor(()=>expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldPlanAgentTurn).mock.calls[0]![0];
    expect(request.authored_references).toEqual(hasReferences?original:undefined);
    expect(request.message).toBe(prior.user_text);
    expect(input).toHaveValue('Keep this newer question');
    expect(sessionStorage.getItem(composerReferenceKey(WORLD,'plan-one','plan'))).toBe(newer.serialized);
  });

  it("checks a saved Build page once without reading its conversation when no proposal is available", async () => {
    render(<Harness initial="build" buildBridge={retryBridge()} />);
    await waitFor(() => expect(hasActiveBuildPageProposal)
      .toHaveBeenCalledExactlyOnceWith(WORLD, "source-one", expect.any(AbortSignal)));
    expect(listBuildProposals).not.toHaveBeenCalled();
    expect(readActiveConversationMessages).not.toHaveBeenCalled();
    expect(screen.getByRole('button',{name:'Open',exact:true})).toHaveAttribute('aria-expanded','false');
  });

  it('loads an ordinary native Build proposal on the page with the dock closed without generating again',async()=>{
    const raw=nativeBuildWire.proposal_wire;
    const wire=JSON.parse(JSON.stringify(raw).replaceAll(raw.history.world_id,WORLD));
    const row=wire.history.turns[0],context=row.knowledge_context,basis=context.receipt.work_context.source_basis;
    basis.content_sha256=SHA;row.provenance.primary_work.content_sha256=SHA;row.provenance.surface_instance_id='build-instance';
    context.receipt.provenance_sha256=await sha256Hex(canonicalJson(row.provenance));
    const {context_receipt_sha256:_,...payload}=context.receipt;
    context.receipt.context_receipt_sha256=await sha256Hex(canonicalJson(payload));
    context.completion.context_receipt_sha256=context.receipt.context_receipt_sha256;
    wire.record.reservation.basis.content_sha256=SHA;
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(wire.history);
    vi.mocked(hasActiveBuildPageProposal).mockResolvedValueOnce(true);
    vi.mocked(listBuildProposals).mockResolvedValue([wire.record]);
    const bridge={captureContext:vi.fn(),capture:vi.fn(),restore:vi.fn(),insert:vi.fn(),insertProposal:vi.fn(),
      prepareProposal:vi.fn(),applyPrepared:vi.fn(),inspectProposal:vi.fn(),saveProposal:vi.fn()} as BuildComposeBridge;
    render(<Harness initial='build' buildBridge={bridge} buildSourceId={basis.document_id} buildSourceRevision={basis.registry_revision}/>);
    expect(await screen.findByText("The saved suggestion is retained.")).toBeVisible();
    expect(hasActiveBuildPageProposal).toHaveBeenCalledExactlyOnceWith(WORLD, basis.document_id, expect.any(AbortSignal));
    expect(listBuildProposals).toHaveBeenCalledExactlyOnceWith(WORLD, wire.history.conversation_id, expect.any(AbortSignal));
    expect(screen.getByRole('button',{name:'Open',exact:true})).toHaveAttribute('aria-expanded','false');
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await screen.findByText(row.user_text);
    await screen.findByRole('button',{name:'Review suggestion on page'});
    expect(screen.queryByRole('group',{name:'World history unavailable'})).not.toBeInTheDocument();
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();expect(bridge.restore).not.toHaveBeenCalled();
    expect(getAgentNativeAssertionSource).not.toHaveBeenCalled();
    vi.mocked(listBuildProposals).mockResolvedValue([]);
  });

  it.each(['valid','invalid'] as const)('keeps an ordinary native Build suggestion inline through a delayed %s detail read',async mode=>{
    const raw=nativeBuildWire.proposal_wire;
    const wire=JSON.parse(JSON.stringify(raw).replaceAll(raw.history.world_id,WORLD));
    const row=wire.history.turns[0],context=row.knowledge_context,basis=context.receipt.work_context.source_basis;
    basis.content_sha256=SHA;row.provenance.primary_work.content_sha256=SHA;row.provenance.surface_instance_id='build-instance';
    context.receipt.provenance_sha256=await sha256Hex(canonicalJson(row.provenance));
    const {context_receipt_sha256:_,...payload}=context.receipt;
    context.receipt.context_receipt_sha256=await sha256Hex(canonicalJson(payload));
    context.completion.context_receipt_sha256=context.receipt.context_receipt_sha256;
    wire.record.reservation.basis.content_sha256=SHA;
    let finish!:(value:WorldAgentConversationHistoryResponse)=>void;
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async(_world,options)=>options?.limit===1
      ?new Promise(resolve=>{finish=resolve;}):wire.history);
    vi.mocked(listBuildProposals).mockResolvedValue([wire.record]);
    const bridge={captureContext:vi.fn(),capture:vi.fn(),restore:vi.fn(),insert:vi.fn(),insertProposal:vi.fn(),
      prepareProposal:vi.fn(),applyPrepared:vi.fn(),inspectProposal:vi.fn(),saveProposal:vi.fn()} as BuildComposeBridge;
    const mount=()=>render(<Harness initial='build' buildBridge={bridge} buildSourceId={basis.document_id} buildSourceRevision={basis.registry_revision}/>);
    let view=mount();fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const preview=await screen.findByRole('region',{name:'Page suggestion'}),text=preview.textContent;
    const review=within(preview).getByRole('button',{name:'Review suggestion on page'});
    const article=review.closest('article[data-turn-id]')!;
    expect(article).toHaveAttribute('data-turn-id',row.turn_id);
    expect(within(article as HTMLElement).queryByText(row.assistant_text)).not.toBeInTheDocument();
    fireEvent.click(within(article as HTMLElement).getByText('Trace',{selector:'summary'}));
    await screen.findByText('Loading reply details…');expect(review).toBeEnabled();expect(preview.textContent).toBe(text);
    const response=structuredClone(wire.history);
    if(mode==='invalid')response.turns[0].knowledge_context.receipt.context_receipt_sha256='0'.repeat(64);
    await act(async()=>finish(response));
    if(mode==='invalid')expect(await screen.findByText('Reply details contained an invalid Graph-context receipt. The saved message and page suggestion were kept.')).toHaveAttribute('role','alert');
    else await waitFor(()=>expect(screen.queryByText('Loading reply details…')).not.toBeInTheDocument());
    expect(screen.getByRole('region',{name:'Page suggestion'})).toBe(preview);
    expect(within(preview).getByRole('button',{name:'Review suggestion on page'})).toBe(review);
    expect(screen.queryByText('Sources and actions')).not.toBeInTheDocument();expect(screen.queryByText('Debug',{exact:true})).not.toBeInTheDocument();
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();expect(bridge.insertProposal).not.toHaveBeenCalled();
    view.unmount();view=mount();fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    expect(await screen.findByRole('region',{name:'Page suggestion'})).toHaveTextContent(text!);
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();view.unmount();vi.mocked(listBuildProposals).mockResolvedValue([]);
  });

  function rejectedBuildRecovery() {
    let release!: () => void;
    const gate = new Promise<void>(resolve => { release = resolve; });
    onTestFinished(release);
    return {
      holdAfterDispatch() {
        void navigator.locks.request(pendingTurnSlotLock(WORLD), () => gate);
      },
      async verify() {
        const request = vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0];
        const key = canonicalPendingKey(WORLD, request.turn_id);
        const bytes = localStorage.getItem(key);
        expect(JSON.parse(bytes!).request).toEqual(request);
        await screen.findByText(/Buddy couldn’t confirm this reply/);
        release();
        const kept = await screen.findByLabelText('Requests kept for later');
        expect(kept).toHaveTextContent(request.message);
        expect(localStorage.getItem(legacyPendingKey(WORLD) + ':retained:' + request.turn_id)).toBe(bytes);
        expect(localStorage.getItem(key)).toBeNull();
        expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
      },
    };
  }

  it.each(['plain','mixed','unclaimed','chat','graph','source','answer','draft','draft_pointer'] as const)(
    'accepts only bound pending Build sends and preserves rejected recovery: %s',async mode=>{
      const recovery = ['chat','graph','source','answer','draft_pointer'].includes(mode) ? rejectedBuildRecovery() : null;
      const chat='11111111-1111-4111-8111-111111111111';
      let current:WorldAgentConversationHistoryResponse={...history([]),schema:'dmb_agent_conversation_history_v3',turns:[]};
      vi.mocked(getWorldAgentConversationHistory).mockImplementation(async()=>current);
      vi.mocked(postWorldBuildAgentTurn).mockImplementation(async request=>{
        recovery?.holdAfterDispatch();
        const c=structuredClone(pendingBuildWire) as any;
        c.receipt.work_context.source_basis={world_id:WORLD,document_id:mode==='source'?'foreign':request.primary_work.object_id,
          registry_revision:request.primary_work.expected_revision,content_sha256:request.primary_work.expected_content_sha256,visibility:'internal'};
        c.receipt.conversation_observation={conversation_id:mode==='chat'?'33333333-3333-4333-8333-333333333333':chat,pointer_revision:1};
        if(mode==='draft_pointer'){
          expect(request.build_draft_context).toBeDefined();
          c.receipt.conversation_observation.pointer_revision=request.build_draft_context!.expected_pointer_revision+1;
        }
        c.receipt.source_observation.managed_world_id=WORLD;
        const row={...turn('build',1,c.completion.answer_segments.map((s:any)=>s.text).join('\n')),turn_id:request.turn_id,
          user_text:request.message,idempotency_key:await expectedHistoryCorrelationKey(WORLD,request.turn_id)} as any;
        row.provenance={...row.provenance,surface_instance_id:request.surface.instance_id,
          primary_work:{resolution:'resolved',kind:'build',object_id:request.primary_work.object_id,
            revision:String(request.primary_work.expected_revision),content_sha256:request.primary_work.expected_content_sha256,
            object_revision:null,work_revision_id:null,revision_n:null}};
        c.receipt.provenance_sha256=await sha256Hex(canonicalJson(row.provenance));
        const {context_receipt_sha256:_,...payload}=c.receipt;
        c.receipt.context_receipt_sha256=await sha256Hex(canonicalJson(payload));
        c.completion.context_receipt_sha256=c.receipt.context_receipt_sha256;
        const seed=structuredClone(nativeBuildWire.response) as any;
        const graph=Object.fromEntries(Object.keys(seed.graph).map(k=>[k,k==='status'?'not_requested':null]));
        const response={...seed,client_thread_id:request.client_thread_id,turn_id:request.turn_id,
          surface:{surface_id:'build',instance_id:request.surface.instance_id,status:'resolved'},
          owner_scope:{status:'resolved',kind:'world',owner_id:WORLD,name:'Test World'},
          primary_work:{status:'resolved',kind:'build',object_id:request.primary_work.object_id,
            revision_used:request.primary_work.expected_revision,expected_revision:request.primary_work.expected_revision,content_basis:null},
          client_work_state_reported:request.client_work_state,graph,
          conversation:{...seed.conversation,client_thread_id:request.client_thread_id,turn_id:request.turn_id,conversation_id:chat},
          answer:{...seed.answer,text:row.assistant_text,graph_grounded:false,status:'ok',code:null,message:null},knowledge_context:c};
        if(mode==='graph')response.graph.revision_id='invented';
        if(mode==='answer')response.answer.text='Unrelated reply';
        if(mode==='mixed'||mode==='unclaimed'){
          const f=mode==='mixed'?rulesAnswerFixture(c):rulesUnclaimedFixture(c);
          f.context.accepted_binding.turn_id=request.turn_id;
          f.context.accepted_binding_sha256=fixtureHash(canonicalJson(f.context.accepted_binding));
          row.schema='dmb_agent_conversation_history_mixed_turn_v1';row.rules_context=f.context;row.assistant_text=f.answer;
          current={...current,turns:[row]};
          const {knowledge_context:_context,...envelope}=response;
          return {...envelope,schema:'dmb_agent_rules_turn_response_v1',rules_context:f.context,
            answer:{...response.answer,text:f.answer}};
        }
        if(mode==='plain'||mode==='draft')current={...current,turns:[{...row,knowledge_context:c}]};
        return response;
      });
      const view=render(<Harness initial='build' buildBridge={(mode==='draft'||mode==='draft_pointer')?retryBridge():undefined}/>);
      fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
      const input=await screen.findByLabelText('Message DungeonBuddy');
      await waitFor(()=>expect(input).toBeEnabled());
      fireEvent.change(input,{target:{value:'Create a new page titled "Maelthor" from the context we just discussed. Do not search again.'}});
      fireEvent.click(screen.getByRole('button',{name:'Send message'}));
      await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
      const key=canonicalPendingKey(WORLD,vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0].turn_id);
      if(recovery){
        await recovery.verify();
      }else{
        await waitFor(()=>expect(pendingTurnEntries(localStorage,WORLD)).toEqual([]));
        expect(localStorage.getItem(key)).toBeNull();
        expect(screen.queryByText(/reply did not match/)).not.toBeInTheDocument();
        if(mode==='unclaimed')expect(await screen.findByText('Occupied 🦉 space is constrained.')).toBeInTheDocument();
        else await waitFor(()=>expect(screen.getByText(/Authored note context: Maelthor stands/)).toBeInTheDocument());
      }
      expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
      expect(getAgentNativeAssertionSource).not.toHaveBeenCalled();
      view.unmount();
    });

  it.each(['history','fresh','replay','producer','revision','provenance','source','world','extra','interrupted','mixed-approved','mixed-unclaimed','mixed-object','fresh-mixed-object','mixed-question','mixed-unclaimed-question','mixed-object-prose','fresh-answer','fresh-question','fresh-source','fresh-graph'] as const)('consumes ordinary shared native Build HTTP and history: %s',async mode=>{
    const wire=JSON.parse(JSON.stringify(nativeBuildWire).replaceAll(nativeBuildWire.history.world_id,WORLD)) as unknown as {
      request:WorldBuildAgentTurnRequestV1;
      response:import('../api/types').WorldReadOnlyAgentTurnResponseV1;
      history:import('../api/types').WorldAgentConversationHistoryResponseV3;
      source:Awaited<ReturnType<typeof getAgentNativeAssertionSource>>;
      saved_source:Awaited<ReturnType<typeof getAgentSavedSection>>;
    };
    const row=wire.history.turns[0]!,context=row.knowledge_context as import('../api/types').BuildSurfaceNativeContextResponseV1;
    const basis=context.receipt.work_context.source_basis;
    basis.content_sha256=SHA;row.provenance.primary_work.content_sha256=SHA;row.provenance.surface_instance_id='build-instance';
    context.completion!.answer_segments.forEach(s=>{if(s.kind==='saved_source_claim')s.content_sha256=SHA;});
    wire.saved_source.target.source_basis.content_sha256=SHA;
    const answer=row.assistant_text!,question=row.user_text;
    const seal=async()=>{
      context.receipt.provenance_sha256=await sha256Hex(canonicalJson(row.provenance));
      const {context_receipt_sha256:_,...payload}=context.receipt;
      context.receipt.context_receipt_sha256=await sha256Hex(canonicalJson(payload));
      if(context.completion){context.completion.context_receipt_sha256=context.receipt.context_receipt_sha256;
        context.completion.native_assertion_citations.forEach(c=>c.context_receipt_sha256=context.receipt.context_receipt_sha256);}
    };
    await seal();
    const citation=context.completion!.native_assertion_citations[0]!;
    if(mode==='producer')citation.provider_attempt_id='00000000-0000-4000-8000-000000000001';
    if(mode==='revision')citation.read_revision_id='rev:foreign';
    if(mode==='provenance')context.receipt.provenance_sha256='0'.repeat(64);
    if(mode==='source'){basis.document_id='foreign';await seal();}
    if(mode==='world')basis.world_id='foreign';
    if(mode==='extra')Object.assign(context,{source_open_targets:[]});
    if(mode==='replay')context.delivery_replay=true;
    if(mode==='interrupted'){
      row.lifecycle_status='interrupted';row.assistant_text=null;context.completion=null;
      context.execution={schema:'dmb_agent_plan_world_graph_execution_projection_v1',claimability:'blocked_unknown_or_sent',authorization_state:'outcome_unknown',automatic_redispatch:false};
    }
    const fresh=mode.startsWith('fresh'),invalidFresh=mode.startsWith('fresh-')&&mode!=='fresh-mixed-object';
    let current:WorldAgentConversationHistoryResponse=fresh?{...wire.history,turns:[]}:wire.history;
    const mixedObject=mode==='mixed-object'||mode==='fresh-mixed-object';
    let mixedPage:WorldAgentConversationHistoryResponse|null=null;
    let mixedContext:import('../api/rulesLookupTypes').RulesAnswerContext|null=null;
    if(mode.startsWith('mixed-')||mixedObject){
      const approved=mode==='mixed-approved'||mode==='mixed-question',f=rulesAnswerFixture(approved?context:null);
      f.context.accepted_binding.world_id=WORLD;f.context.accepted_binding.turn_id=row.turn_id;
      f.context.accepted_binding.conversation_id=wire.history.conversation_id!;f.context.accepted_binding.graph_used=approved;
      if(!approved){
        f.context.accepted_binding.base_disposition='unclaimed';
        let completion:import('../api/types').SurfaceNativeCompletionV1|null=null;
        if(mode.startsWith('mixed-object')||mixedObject)completion={...context.completion!,answer_segments:mode==='mixed-object-prose'?[{kind:'discussion',text:'Unclaimed prose must not be displayed.'}]:[],
          answer_context_status:'discussion',collaboration:{kind:'questions',questions:[{text:'Which possibility should we develop?'}]},native_assertion_citations:[],native_clause_citations:[],native_body_citations:[],saved_source_citations:[]};
        f.context.unclaimed_context={schema:'dmb_agent_rules_unclaimed_context_v1',receipt:context.receipt,completion,execution:context.execution!,delivery_replay:false};
      }
      if(mode==='mixed-question'||mode==='mixed-unclaimed-question')row.user_text='A question this captured answer does not address.';
      f.context.accepted_binding_sha256=fixtureHash(canonicalJson(f.context.accepted_binding));
      const {knowledge_context:_,...envelope}=row;
      mixedContext=f.context;
      mixedPage={...wire.history,schema:'dmb_agent_conversation_history_v4',turns:[{...envelope,schema:'dmb_agent_conversation_history_mixed_turn_v1',idempotency_key:row.turn_id,lifecycle_status:'completed',assistant_text:f.answer,rules_context:f.context}]};
      if(!fresh)current=mixedPage;
    }
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async()=>current);
    vi.mocked(getAgentNativeAssertionSource).mockResolvedValue({...wire.source,citation});
    vi.mocked(getAgentSavedSection).mockResolvedValue(wire.saved_source);
    const recovery = invalidFresh ? rejectedBuildRecovery() : null;
    if(fresh)vi.mocked(postWorldBuildAgentTurn).mockImplementation(async request=>{
      recovery?.holdAfterDispatch();
      const q=context.receipt.native_query;
      if(q.schema!=='dmb_native_plan_query_unavailable_v1')q.question=mode==='fresh-question'?'A different question.':request.message;
      if(mode==='fresh-source')basis.document_id='foreign';
      await seal();
      const response={...wire.response,client_thread_id:request.client_thread_id,turn_id:request.turn_id,
        surface:{...wire.response.surface,instance_id:request.surface.instance_id},
        client_work_state_reported:request.client_work_state,
        primary_work:{...wire.response.primary_work,expected_revision:request.primary_work.expected_revision,revision_used:request.primary_work.expected_revision},
        conversation:{...wire.response.conversation,client_thread_id:request.client_thread_id,turn_id:request.turn_id},knowledge_context:context};
      if(mode==='fresh-answer')response.answer={...response.answer,text:'An unrelated answer.'};
      if(mode==='fresh-graph')response.graph={...response.graph,revision_id:'rev:foreign'};
      const key=await expectedHistoryCorrelationKey(WORLD,request.turn_id);
      if(mixedObject&&mixedContext&&mixedPage){
        current={...mixedPage,turns:mixedPage.turns.map(t=>({...t,idempotency_key:key}))} as WorldAgentConversationHistoryResponse;
        const {knowledge_context:_,...envelope}=response;
        return {...envelope,schema:'dmb_agent_rules_turn_response_v1' as const,rules_context:mixedContext,
          answer:{...response.answer,text:'Occupied 🦉 space is constrained.',graph_grounded:false}};
      }
      if(!invalidFresh)current={...wire.history,schema:'dmb_agent_conversation_history_v3',turns:[{...row,idempotency_key:key}]};
      return response;
    });
    render(<Harness initial='build' buildSourceId={nativeBuildWire.request.primary_work.object_id}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    if(fresh){
      fireEvent.change(await screen.findByLabelText('Message DungeonBuddy'),{target:{value:question}});
      fireEvent.click(screen.getByRole('button',{name:'Send message'}));
      await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    }
    if(recovery){
      await recovery.verify();
      expect(getAgentNativeAssertionSource).not.toHaveBeenCalled();return;
    }
    if (!fresh) {
      await screen.findByText(mode === 'mixed-question' || mode === 'mixed-unclaimed-question'
        ? 'A question this captured answer does not address.' : question);
      fireEvent.click(screen.getByText('Trace', {selector: 'summary'}));
    }
    if(['producer','revision','provenance','source','world','extra','mixed-question','mixed-unclaimed-question','mixed-object-prose'].includes(mode)){
      await screen.findByText('Reply details contained an invalid Graph-context receipt. The saved message and page suggestion were kept.');
      expect(getAgentNativeAssertionSource).not.toHaveBeenCalled();return;
    }
    if (!fresh) await waitFor(() => expect(screen.queryByText('Loading reply details…')).not.toBeInTheDocument());
    await screen.findByText(question);
    if(mode==='interrupted'){
      expect(screen.queryByText(answer)).toBeNull();expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();expect(getAgentNativeAssertionSource).not.toHaveBeenCalled();return;
    }
    if(mode==='mixed-unclaimed'||mixedObject){
      await screen.findByText('Occupied 🦉 space is constrained.');expect(screen.queryByText(answer)).toBeNull();
      if(mixedObject)await screen.findByText('Which possibility should we develop?');
      expect(getAgentNativeAssertionSource).not.toHaveBeenCalled();return;
    }
    await screen.findByText(context.completion!.answer_segments[0]!.text);
    fireEvent.click(screen.getAllByRole('button',{name:'Read Graph assertion source'})[0]!);
    await screen.findByRole('region',{name:'Opened source section'});
    expect(getAgentNativeAssertionSource).toHaveBeenCalledWith(WORLD,row.turn_id,0);
    fireEvent.click(screen.getAllByRole('button',{name:'Read saved page source'})[0]!);
    await screen.findByText(wire.saved_source.content.trim().replace(/^#+\s*/,''));
    expect(getAgentSavedSection).toHaveBeenCalledWith({world_id:WORLD,turn_id:row.turn_id,segment_index:1,section_event_id:wire.saved_source.target.section_event_id});
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(fresh?1:0);
  });

  it.each(['plan', 'play', 'build'] as const)('teaches memory at the actual %s composer without sending or crediting a turn', async initial => {
    const rect = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockReturnValue(new DOMRect(100, 100, 200, 40));
    const rects = vi.spyOn(HTMLElement.prototype, 'getClientRects').mockReturnValue([new DOMRect(100, 100, 200, 40)] as unknown as DOMRectList);
    const priorScroll = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'scrollIntoView');
    Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', {configurable: true, value: vi.fn()});
    const record = reduceTour(createWalkthrough(WORLD, 'conks', 'memory-anchor', '2026-01-01T00:00:00Z'), {kind: 'move', index: 14});
    writeWalkthrough(localStorage, record, null);
    const memoryTargets = () => document.querySelectorAll('[data-guided-control~="memory"]');
    const mounted = render(<Harness initial={initial} guided/>);
    try {
      const launcher = await screen.findByRole('button', {name: 'Open', exact: true});
      expect(memoryTargets()).toHaveLength(1);
      expect(memoryTargets()[0]).toBe(launcher);
      fireEvent.click(launcher);
      const composer = await screen.findByLabelText('Message DungeonBuddy');
      await waitFor(() => expect(composer).toBeEnabled());
      expect(memoryTargets()).toHaveLength(1);
      expect(memoryTargets()[0]).toBe(composer);
      fireEvent.change(composer, {target: {value: 'Unsent continuity question'}});
      fireEvent.click(screen.getByRole('button', {name: 'Open guidance'}));
      await screen.findByRole('heading', {name: 'Ask about the session'});
      fireEvent.click(screen.getByRole('button', {name: 'Show control'}));
      await screen.findByRole('dialog', {name: /Ask about the session/});
      expect(composer).toHaveAttribute('data-guided-highlight', 'true');
      expect(composer).toHaveFocus();
      fireEvent.click(screen.getByRole('button', {name: initial === 'plan' ? 'Close chat' : 'Close conversation'}));
      await waitFor(() => expect(memoryTargets()).toHaveLength(1));
      expect(memoryTargets()[0]).toBe(screen.getByRole('button', {name: 'Open', exact: true}));
      await screen.findByRole('complementary', {name: 'Guided journey'});
      fireEvent.click(screen.getByRole('button', {name: 'Open', exact: true}));
      const reopened = await screen.findByLabelText('Message DungeonBuddy');
      expect(reopened).toHaveValue('Unsent continuity question');
      expect(memoryTargets()).toHaveLength(1);
      expect(memoryTargets()[0]).toBe(reopened);
      fireEvent.click(screen.getByRole('button', {name: 'Show control'}));
      await screen.findByRole('dialog', {name: /Ask about the session/});
      expect(reopened).toHaveFocus();
      expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
      expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
      expect(readWalkthrough(localStorage, WORLD)?.record.steps.memory.state).toBe('pending');
      expect(readWalkthrough(localStorage, WORLD)?.record.steps.memory.evidence).toHaveLength(0);
    } finally {
      mounted.unmount(); rect.mockRestore(); rects.mockRestore();
      if (priorScroll) Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', priorScroll);
      else delete (HTMLElement.prototype as Partial<HTMLElement>).scrollIntoView;
    }
  });

  it.each(['fresh','restart','retry-after-restart','restart-preparation','plan-preparation','wrong-key','wrong-review','missing-correlation'] as const)('correlates actual Plan memory dispatch with independent server identity: %s',async mode=>{
    Object.defineProperty(navigator,'locks',{configurable:true,value:{request:vi.fn(async(_key:string,optionsOrCallback:unknown,callback?:()=>unknown)=>typeof optionsOrCallback==='function'?optionsOrCallback():callback!())}});
    const runId='22222222-2222-4222-8222-222222222222',physicalId='33333333-3333-4333-8333-333333333333';
    const plan:TargetPin={kind:'plan',worldId:WORLD,objectId:'plan-one',revision:2,revisionId:WORK_REVISION,digest:SHA};
    const run:TargetPin={kind:'run',worldId:WORLD,objectId:runId,revision:7,digest:SHA};
    function seed(id:string){let w=createWalkthrough(WORLD,'conks',id,'2026-01-01T00:00:00Z');w=reduceTour(w,{kind:'bind',pin:plan});w=reduceTour(w,{kind:'bind',pin:run,parent:plan});w=reduceTour(w,{kind:'observe',observation:{step:'reflection',target:run,parent:plan,origin:'existing',observedAt:'2026-01-01T00:00:00Z',receiptId:'review',proof:{kind:'session-review',reviewRevision:4,checkpointRunRevision:7,contentRevision:0,contentRevisionId:null,contentDigest:'f'.repeat(64),commandId:null}}});return reduceTour(w,{kind:'move',index:13});}
    writeWalkthrough(localStorage,seed('walk-A'),null);
    let current:WorldAgentConversationHistoryResponse=history();
    let release!:()=>void;const pending=new Promise<void>(resolve=>{release=resolve;});
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async()=>current);
    let releasePreparation!:()=>void;const preparation=new Promise<void>(resolve=>{releasePreparation=resolve;});
    if(mode==='restart-preparation'||mode==='plan-preparation')vi.mocked(getWorldOwnedPlanCommittedRevision).mockImplementation(async()=>{await preparation;return {schema_version:'dmb_workspace_committed_revision_v2',scope_mode:'world',world_id:WORLD,campaign_id:null,document_id:'plan-one',kind:'plan',status:'active',object_revision:7,revision_n:2,work_revision_id:WORK_REVISION,markdown:'# Plan',content_sha256:SHA,has_divergent_working_copy:false};});
    vi.mocked(postWorldPlanAgentTurn).mockImplementation(async request=>{
      expect(request.turn_id).not.toBe(physicalId);await pending;
      const context=await planGraphContext('plan_only_graph_unused',{request});const text='Saved rehearsal: communication was chosen; the child’s future remains unresolved.';
      const supportText='Rehearsal only; communication was chosen and the child outcome remains open.',body=await sha256Hex(supportText);
      context.completion={schema:'dmb_surface_evidence_completion_v4',surface_id:'plan',context_receipt_sha256:context.receipt.context_receipt_sha256,answer_basis:'mixed_evidence',answer_context_status:'authored_grounded',citation_map:null,source_citations:[],native_source_citations:[],answer_segments:[{kind:'session_summary',text,supports:[0,1].map(i=>({kind:'authored_excerpt' as const,text:supportText,source_kind:'session' as const,source_name:'Synthetic rehearsal notes',object_id:runId,revision:mode==='wrong-review'?'3':'4',body_sha256:body,owner_sha256:'c'.repeat(64),source_handle:'q'+'a'.repeat(64),block_handle:'b'+String(i+3).repeat(64),partition_version:'markdown_source_blocks_v1' as const,byte_start:0,byte_end:new TextEncoder().encode(supportText).length,block_sha256:body,entry_identity:String(i+1).repeat(64),source_ordinal:i,entry_kind:i?'closing_reflections' as const:'scene_note' as const,element_id:i?null:'scene:gate',checkpoint_content_sha256:'f'.repeat(64)}))}]};
      const basis=context.receipt.plan_basis,prior=turn('plan',1,text);
      const row={...prior,turn_id:physicalId,user_text:request.message,...(mode==='missing-correlation'?{}:{idempotency_key:mode==='wrong-key'?'44444444-4444-5444-8444-444444444444':await expectedHistoryCorrelationKey(WORLD,request.turn_id)}),plan_context:context,provenance:{...prior.provenance,primary_work:{...prior.provenance.primary_work,revision:String(basis.object_revision),object_revision:basis.object_revision,revision_n:basis.revision_n,work_revision_id:basis.work_revision_id,content_sha256:basis.content_sha256}}};
      current={...history(),schema:mode==='missing-correlation'?'dmb_agent_conversation_history_v2':'dmb_agent_conversation_history_v3',turns:[row]} as WorldAgentConversationHistoryResponse;
      const response=planResponse(request);return {...response,schema:'dmb_agent_turn_response_v2' as const,plan_context:context,answer:{...response.answer,text}};
    });
    const mounted=render(<Harness initial='plan' guided/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const composer=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(composer).toBeEnabled());fireEvent.change(composer,{target:{value:'Recall the saved notes and reflections.'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    if(mode==='restart-preparation'||mode==='plan-preparation'){
      await waitFor(()=>expect(getWorldOwnedPlanCommittedRevision).toHaveBeenCalled());
      if(mode==='plan-preparation'){fireEvent.click(screen.getByRole('button',{name:'Switch Plan document'}));await act(async()=>releasePreparation());expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();expect(readWalkthrough(localStorage,WORLD)?.record.steps.memory.evidence).toHaveLength(0);return;}
      await act(async()=>{writeWalkthrough(localStorage,seed('walk-B'),readWalkthrough(localStorage,WORLD)!);window.dispatchEvent(new StorageEvent('storage',{key:pointerKey(WORLD)}));});
      await act(async()=>releasePreparation());
    }
    await waitFor(()=>expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    if(mode==='restart'||mode==='retry-after-restart'){await act(async()=>{const prior=readWalkthrough(localStorage,WORLD)!;writeWalkthrough(localStorage,seed('walk-B'),prior);window.dispatchEvent(new StorageEvent('storage',{key:pointerKey(WORLD)}));});}
    if(mode==='retry-after-restart'){
      const request=vi.mocked(postWorldPlanAgentTurn).mock.calls[0]![0],correlation=await expectedHistoryCorrelationKey(WORLD,request.turn_id);
      mounted.rerender(<Harness initial='plan' guided repeatCorrelation={correlation}/>);fireEvent.click(screen.getByRole('button',{name:'Repeat request registration'}));
    }
    await act(async()=>release());await screen.findByText('Saved rehearsal: communication was chosen; the child’s future remains unresolved.');
    if(mode==='fresh')await waitFor(()=>expect(readWalkthrough(localStorage,WORLD)?.record.steps.memory.state).toBe('completed'));
    else if(mode==='wrong-review')expect(readWalkthrough(localStorage,WORLD)?.record.steps.memory.evidence).toHaveLength(0);
    else {
      if(mode==='wrong-key'||mode==='missing-correlation'){
        expect(readWalkthrough(localStorage,WORLD)?.record.steps.memory.state).toBe('pending');
        expect(readWalkthrough(localStorage,WORLD)?.record.steps.memory.evidence).toHaveLength(0);
        fireEvent.click(screen.getByText('Trace',{selector:'summary'}));
      }
      if(mode==='missing-correlation'){
        await screen.findByText('Reply details no longer match this saved message. Refresh the conversation before opening them again.');
        expect(readWalkthrough(localStorage,WORLD)?.record.steps.memory.state).toBe('pending');
        expect(readWalkthrough(localStorage,WORLD)?.record.steps.memory.evidence).toHaveLength(0);
      }else await waitFor(()=>expect(readWalkthrough(localStorage,WORLD)?.record.steps.memory.state).toBe('existing'));
    }
    const evidence=readWalkthrough(localStorage,WORLD)?.record.steps.memory.evidence??[];
    if(evidence.length)expect(evidence[0]?.proof).toMatchObject({kind:'session-memory',turnId:physicalId});
    expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1);
  });

  it('opens named archives from the agent menu without changing the current composer',async()=>{
    Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value(this:HTMLDialogElement){this.setAttribute('open','');}});
    render(<Harness initial="build"/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Keep current work'}});openConversationOptions();
    expect(screen.getByRole('button',{name:'Export conversation',exact:true})).toBeInTheDocument();
    expect(screen.getByRole('button',{name:'Export with diagnostics'})).toBeInTheDocument();
    screen.getByRole('button',{name:'Conversations…'}).focus();
    fireEvent.click(screen.getByRole('button',{name:'Conversations…'}));await screen.findByText('Archived library question');
    expect(readConversationMessages).toHaveBeenCalledWith(WORLD, '33333333-3333-4333-8333-333333333333', undefined, expect.any(AbortSignal));
    expect(readConversationTurns).not.toHaveBeenCalled();
    expect(input).toHaveValue('Keep current work');expect(postWorldAgentNewConversation).not.toHaveBeenCalled();expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button',{name:'Close conversations'}));expect(input).toHaveValue('Keep current work');
    expect(screen.getByRole('button',{name:'Conversation history'})).toHaveFocus();
  });
  it('retires an authoring gesture on document departure while history is still loading',async()=>{
    let finish!:(value:ReturnType<typeof history>)=>void;
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(()=>new Promise(resolve=>{finish=resolve;}));
    const view=render(<Harness initial="build"/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await waitFor(()=>expect(getWorldAgentConversationHistory).toHaveBeenCalled());
    const prepare=vi.fn(async()=>{});
    act(()=>queueSurfaceConversationRequest({id:'connected-departure',worldId:WORLD,surfaceId:'build',objectId:'source-one',message:'Build out',clientThreadId:'thread',turnId:'turn',isCurrent:()=>true,prepare}));
    view.rerender(<Harness initial="build" buildSourceId="source-two"/>);
    view.rerender(<Harness initial="build" buildSourceId="source-one"/>);
    await act(async()=>{finish(history());});
    expect(claimSurfaceConversationRequest('connected-departure')).toBeNull();expect(prepare).not.toHaveBeenCalled();expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });
  it('hands one explicit authoring gesture to durable Build submission without replacing composer text',async()=>{
    const bridge:BuildComposeBridge={captureContext:vi.fn(async()=>draftSnapshot()),capture:vi.fn(async()=>insertionCapture()),insert:vi.fn()};
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Keep my own next question'}});
    const prepare=vi.fn(async()=>{});
    act(()=>queueSurfaceConversationRequest({id:'connected-integration',worldId:WORLD,surfaceId:'build',objectId:'source-one',
      message:'Build out the selected starter sections.',clientThreadId:'11111111-1111-4111-8111-111111111111',
      turnId:'22222222-2222-4222-8222-222222222222',isCurrent:()=>true,prepare}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
    expect(request.turn_id).toBe('22222222-2222-4222-8222-222222222222');
    expect(request.message).toBe('Build out the selected starter sections.');
    expect(request.build_write_capability).toBeDefined();expect(prepare).toHaveBeenCalledTimes(1);
    expect(input).toHaveValue('Keep my own next question');
    const stored=JSON.parse(localStorage.getItem(canonicalPendingKey(WORLD,request.turn_id))!);
    expect(stored.request).toEqual(request);cancelSurfaceConversationRequest('connected-integration');
  });
  it('offers an explicit retry when an authoring gesture cannot prepare, without a request loop',async()=>{
    const bridge:BuildComposeBridge={captureContext:vi.fn(async()=>draftSnapshot()),capture:vi.fn(async()=>insertionCapture()),insert:vi.fn()};
    render(<Harness initial="build" buildBridge={bridge}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await waitFor(()=>expect(screen.getByLabelText('Message DungeonBuddy')).toBeEnabled());
    const prepare=vi.fn(async()=>{throw new Error('The created page changed.');});
    act(()=>queueSurfaceConversationRequest({id:'connected-failure',worldId:WORLD,surfaceId:'build',objectId:'source-one',message:'Build out',
      clientThreadId:'thread',turnId:'turn',isCurrent:()=>true,prepare}));
    await screen.findByRole('button',{name:'↻ Try build out'});expect(prepare).toHaveBeenCalledTimes(1);expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button',{name:'Dismiss'}));cancelSurfaceConversationRequest('connected-failure');
  });

  it("sends the explicit combined Graph command without a page proposal", async () => {
    const capture = vi.fn(async () => { throw new Error("No caret"); });
    const bridge: BuildComposeBridge = { captureContext: vi.fn(async () => draftSnapshot()), capture, insert: vi.fn() };
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(() => new Promise(() => {}));
    render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    const message = "Create a location named Lantern Vault and connect it to Mirathorn as located in.";
    fireEvent.change(input, { target: { value: message } });
    fireEvent.click(screen.getByRole("button", { name: "Send message", exact: true }));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0]).toMatchObject({
      message, graph_request: { mode: "none" },
    });
    expect(capture).not.toHaveBeenCalled();
    expect(screen.queryByRole("region", { name: "Page proposal unavailable" })).not.toBeInTheDocument();
  });

  it.each(['What does this page say?', 'Do it.'])('sends %s once when the editor has no prose placement',async message=>{
    const {NoProsePlacement}=await import('../buildSurface/buildComposeBridge');
    const bridge:BuildComposeBridge={captureContext:vi.fn(async()=>draftSnapshot()),
      capture:vi.fn(async()=>{throw new NoProsePlacement();}),insert:vi.fn()};
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:message}});
    fireEvent.click(screen.getByRole('button',{name:'Send message',exact:true}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0];
    expect(request.message).toBe(message);
    expect(request.build_draft_context?.snapshot).toEqual(draftSnapshot());
    expect(request).not.toHaveProperty('build_write_capability');
    expect(screen.queryByRole('region',{name:'Page proposal unavailable'})).not.toBeInTheDocument();
    expect(bridge.insert).not.toHaveBeenCalled();
  });

  it.each(['rejected','undefined'] as const)('preserves a Build placement request before dispatch when capture is %s',async mode=>{
    const capture=vi.fn(async()=>{throw new Error('Place the caret where the new text should go.');});
    const bridge:BuildComposeBridge={captureContext:vi.fn(async()=>draftSnapshot()),capture,insert:vi.fn()};
    if(mode==='undefined')vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),conversation_state:"absent",conversation_id:null,active_conversation_id:null,pointer_revision:0});
    render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(()=>expect(input).toBeEnabled());
    const message='Draft a section about Culture — keep the author’s wording.';
    fireEvent.change(input,{target:{value:message}});
    fireEvent.click(screen.getByRole('button',{name:'Send message',exact:true}));
    const placementFailure=await screen.findByRole('region',{name:'Page proposal unavailable'});
    expect(placementFailure).toHaveTextContent('Discussion includes your current draft. It won’t place writing on the page.');
    expect(placementFailure).not.toHaveTextContent('unsaved edits will not be included');
    expect(input).toHaveValue(message);
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    expect(Object.keys(localStorage).filter(k=>k.startsWith('dmb:world-play-pending-turn:'))).toEqual([]);
    expect(bridge.insert).not.toHaveBeenCalled();
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    if(mode==='undefined'){
      const active=history();
      vi.mocked(postWorldAgentNewConversation).mockResolvedValue({schema:'dmb_agent_new_conversation_response_v1',world_id:WORLD,
        conversation_id:active.conversation_id!,active_conversation_id:active.conversation_id!,pointer_revision:active.pointer_revision});
      vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(active);
    }
    fireEvent.click(screen.getByRole('button',{name:'Send as discussion',exact:true}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0];
    expect(request.message).toBe(message);
    expect(request.build_draft_context?.snapshot).toEqual(draftSnapshot());
    expect(request.build_draft_context?.snapshot.draft_markdown).toBe('# Unsaved page');
    expect(request).not.toHaveProperty('build_write_capability');
    expect(bridge.insert).not.toHaveBeenCalled();
  });

  it.each([['message','reject'],['source','reject'],['bridge','reject'],['message','resolve'],['source','resolve'],['bridge','resolve'],['source_aba','reject'],['source_aba','resolve']] as const)('does not dispatch retired placement after %s changes (%s)',async(change,outcome)=>{
    let reject!:(reason:Error)=>void;
    let resolve!:(value:CapturedBuildInsertion)=>void;
    const bridge:BuildComposeBridge={captureContext:vi.fn(async()=>draftSnapshot()),capture:vi.fn(()=>new Promise((ok,fail)=>{reject=fail;resolve=ok;})),insert:vi.fn()};
    const view=render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Draft Culture'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message',exact:true}));
    await waitFor(()=>expect(bridge.capture).toHaveBeenCalledTimes(1));
    if(change==='message')fireEvent.change(input,{target:{value:'Keep this newer question'}});
    else if(change==='source'||change==='source_aba'){
      view.rerender(<Harness initial="build" buildBridge={bridge} buildSourceRevision={3}/>);
      if(change==='source_aba')view.rerender(<Harness initial="build" buildBridge={bridge} buildSourceRevision={2}/>);
    }
    else view.rerender(<Harness initial="build" buildBridge={{captureContext:vi.fn(async()=>draftSnapshot()),capture:vi.fn(async()=>insertionCapture()),insert:vi.fn()}}/>);
    await act(async()=>{if(outcome==='reject')reject(new Error('Old insertion point unavailable'));else resolve(insertionCapture());});
    expect(screen.queryByRole('region',{name:'Page proposal unavailable'})).not.toBeInTheDocument();
    expect(screen.queryByRole('button',{name:'Send as discussion'})).not.toBeInTheDocument();
    expect(input).toHaveValue(change==='message'?'Keep this newer question':'Draft Culture');
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it('retires visible placement failure across a source round trip',async()=>{
    const bridge:BuildComposeBridge={captureContext:vi.fn(async()=>draftSnapshot()),capture:vi.fn(async()=>{throw new Error('Old placement failure');}),insert:vi.fn()};
    const view=render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Draft Culture'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message',exact:true}));
    await screen.findByRole('region',{name:'Page proposal unavailable'});
    view.rerender(<Harness initial="build" buildBridge={bridge} buildSourceRevision={3}/>);
    view.rerender(<Harness initial="build" buildBridge={bridge} buildSourceRevision={2}/>);
    expect(screen.queryByRole('button',{name:'Send as discussion'})).not.toBeInTheDocument();
    expect(input).toHaveValue('Draft Culture');
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it('prepares a fresh Build capability after the author corrects placement',async()=>{
    const selected = insertionCapture();
    selected.basis.selection = {end: 8, text: 'Unsaved'};
    const capture=vi.fn().mockRejectedValueOnce(new Error('Select a passage')).mockResolvedValueOnce(selected);
    const bridge:BuildComposeBridge={captureContext:vi.fn(async()=>draftSnapshot()),capture,insert:vi.fn()};
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Draft Culture'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message',exact:true}));
    await screen.findByRole('region',{name:'Page proposal unavailable'});
    fireEvent.click(screen.getByRole('button',{name:'Send message',exact:true}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const capability = vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0].build_write_capability;
    expect(capability?.draft_markdown).toBe('# Unsaved page');
    expect(capability?.basis.selection).toEqual(selected.basis.selection);
    expect(capability?.boundary_editor_json).toBeUndefined();
    expect(bridge.capture).toHaveBeenCalledTimes(2);
    expect(bridge.insert).not.toHaveBeenCalled();
  });
  it.each(["plan", "play", "build"] as const)("demand-loads %s conversation history", async initial => {
    render(<Harness initial={initial} />);
    const open = await screen.findByRole("button", { name: "Open", exact: true });
    await act(async () => {});
    expect(readActiveConversationMessages).not.toHaveBeenCalled();
    fireEvent.click(open);
    await waitFor(() => expect(readActiveConversationMessages).toHaveBeenCalledTimes(1));
    await screen.findByText("Original Plan answer");
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Keep my draft" } });
    fireEvent.click(screen.getByRole("button", { name: "Close conversation", exact: true }));
    await act(async () => {});
    expect(readActiveConversationMessages).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Open", exact: true }));
    await waitFor(() => expect(readActiveConversationMessages).toHaveBeenCalledTimes(initial === "build" ? 1 : 2));
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Keep my draft");
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it.each([
    ["plan", pendingSurfaceTurn], ["play", pendingSurfaceTurn], ["build", pendingSurfaceTurn],
    ["build", "77777777-7777-4777-8777-777777777777"],
  ] as const)("continues %s pending-turn reconciliation with Buddy closed, durable ID %s", async (initial, durableId) => {
    render(<Harness initial={initial} />);
    // A same-tab pending turn originates from an already activated controller.
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    await screen.findByText("Original Plan answer");
    fireEvent.click(screen.getByRole("button", { name: "Close conversation" }));
    expect(readActiveConversationMessages).toHaveBeenCalledTimes(1);
    const reply = turn(initial === "plan" ? "plan" : "play", 2, "Background answer");
    const terminal = {
      ...reply, turn_id: durableId,
      idempotency_key: await expectedHistoryCorrelationKey(WORLD, pendingSurfaceTurn),
      provenance: initial === "build" ? {...reply.provenance, surface_id: "build" as const,
        surface_instance_id: "build-instance", primary_work: {...reply.provenance.primary_work,
          kind: "build" as const, object_id: "source-one"}} : reply.provenance,
    };
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),
      schema: "dmb_agent_conversation_history_v3", turns: [terminal]});
    fireEvent.click(screen.getByRole("button", { name: "Seed current surface request" }));
    const shared = screen.getByRole("button", { name: "Refresh shared history fixture" });
    await waitFor(() => expect(shared).toHaveAttribute("data-verified-turn", durableId));
    expect(readActiveConversationMessages).toHaveBeenCalledTimes(initial === "build" && durableId === pendingSurfaceTurn ? 3 : 2);
    expect(screen.getByRole("button", { name:"Open", exact:true })).toBeInTheDocument();
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it.each(["play", "build"] as const)("cancels a closed-pane history subscription and ignores its late result after reopening %s", async initial => {
    const releases:Array<(value:ReturnType<typeof history>)=>void>=[];
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(() => new Promise(resolve=>{releases.push(resolve);}));
    render(<Harness initial={initial} admitted={initial === "play"} />);
    fireEvent.click(await screen.findByRole("button", {name:"Open",exact:true}));
    await waitFor(()=>expect(releases).toHaveLength(1));
    const signal=vi.mocked(readActiveConversationMessages).mock.calls[0][2];
    expect(signal?.aborted).toBe(false);
    fireEvent.click(screen.getByRole("button",{name:"Close conversation",exact:true}));
    expect(signal?.aborted).toBe(true);
    fireEvent.click(screen.getByRole("button",{name:"Open",exact:true}));
    await waitFor(()=>expect(releases).toHaveLength(2));
    await act(async()=>{releases[1](history([turn("play",2,"Fresh current answer")]));});
    await screen.findByText("Fresh current answer");
    await act(async()=>{releases[0](history([turn("play",1,"Stale closed-pane answer")]));});
    expect(screen.queryByText("Stale closed-pane answer")).not.toBeInTheDocument();
    expect(screen.getByText("Fresh current answer")).toBeInTheDocument();
  });

  it.each([false, true])("validates session evidence history and its pinned World citation (foreign=%s)", async foreign => {
    const context = await planGraphContext("plan_only_graph_unused");
    const url = `/play?world=${foreign ? "other-world" : WORLD}&run=11111111-1111-4111-8111-111111111111&evidence_revision=54`;
    const text = `Players want more combat. [Closing reflections](${url})`;
    context.completion = {...context.completion!, answer_basis: "committed_plan_plus_session_evidence", answer_segments: [{kind:"session_evidence_claim",text,run_id:"11111111-1111-4111-8111-111111111111",review_revision:54,evidence_sha256:"a".repeat(64)}],citation_map:null};
    const prior = turn("plan",1,text);
    const basis = context.receipt.plan_basis;
    const row = {...prior,provenance:{...prior.provenance,primary_work:{...prior.provenance.primary_work,revision:String(basis.object_revision),object_revision:basis.object_revision,revision_n:basis.revision_n,work_revision_id:basis.work_revision_id,content_sha256:basis.content_sha256}}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history([{...row,plan_context:context}]),schema:"dmb_agent_conversation_history_v3",turns:[{...row,plan_context:context,idempotency_key:'11111111-1111-4111-8111-000000000001'}]} as WorldAgentConversationHistoryResponse);
    render(<Harness initial="plan" />);
    fireEvent.click(await screen.findByRole("button", {name:"Open"}));
    fireEvent.click(await screen.findByText('Trace', {selector:'summary'}));
    if (foreign) {
      await screen.findByText("Reply details contained an invalid Graph-context receipt. The saved message and page suggestion were kept.");
      expect(screen.queryByRole("link", {name:"Closing reflections"})).not.toBeInTheDocument();
    } else {
      expect(await screen.findByRole("link", {name:"Closing reflections"})).toHaveAttribute("href", url);
    }
  });

  it.each(["disconnect", "World switch", "conversation switch"])("clears a visible Build reply preview after %s", async (ending) => {
    let reject!: (reason: Error) => void;
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise((_resolve, fail) => { reject = fail; }));
    const {container} = render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", {name: "Open"}));
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target: {value: "Describe Mirathorn"}});
    fireEvent.click(screen.getByRole("button", {name: "Send message"}));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const observe = vi.mocked(postWorldBuildAgentTurn).mock.calls[0][2]!;
    expect(observe).toBeTypeOf("function");
    input.focus();
    await act(async () => {
      observe({kind: "context_ready"});
      observe({kind: "text", sequence: 1, text: "A lantern"});
    });
    const preview = container.ownerDocument.querySelector("[data-build-reply-preview]");
    expect(preview).toHaveTextContent("A lantern");
    expect(preview?.querySelector("p")).toHaveAttribute("aria-live", "off");
    const nextPaint = () => new Promise<void>(resolve => requestAnimationFrame(() => resolve()));
    await act(async () => {
      observe({kind: "text", sequence: 2, text: " lights the path"});
      await nextPaint();
    });
    expect(preview).toHaveTextContent("A lantern lights the path");
    expect(input).toHaveFocus();

    observe({kind: "text", sequence: 3, text: " Queued text"});
    if (ending === "World switch") fireEvent.click(screen.getByRole("button", {name: "Switch World"}));
    else if (ending === "conversation switch") {
      fireEvent.click(screen.getByRole("button", {name: "Switch same World conversation fixture"}));
      expect(container.ownerDocument.querySelector("[data-build-reply-preview]")).toBeNull();
      fireEvent.click(screen.getByRole("button", {name: "Restore original conversation fixture"}));
      expect(container.ownerDocument.querySelector("[data-build-reply-preview]")).toBeNull();
    } else await act(async () => reject(new Error("Lost connection")));
    await waitFor(() => expect(container.ownerDocument.querySelector("[data-build-reply-preview]")).toBeNull());
    await act(async () => {
      observe({kind: "text", sequence: 4, text: " Late text"});
      await nextPaint();
    });
    expect(container.ownerDocument.querySelector("[data-build-reply-preview]")).toBeNull();
    expect(screen.queryByText(/Queued text|Late text/)).not.toBeInTheDocument();
    if (ending === "disconnect") {
      expect(await screen.findByText("Buddy is checking saved history for this reply.")).toHaveAttribute("role", "status");
      expect(performance.getEntriesByName("buddy-reply:build:failure-render")).toHaveLength(0);

      // Losing transport is uncertain until history confirms this request failed.
      const request = vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
      const base = turn("plan", 2, "");
      const terminal = {
        ...base, lifecycle_status: "failed" as const, user_text: request.message, assistant_text: null,
        idempotency_key: await expectedHistoryCorrelationKey(WORLD, request.turn_id),
        provenance: {...base.provenance, surface_id: "build" as const, surface_instance_id: request.surface.instance_id,
          primary_work: {...base.provenance.primary_work, kind: "build" as const,
            object_id: request.primary_work.object_id, revision: String(request.primary_work.expected_revision),
            object_revision: request.primary_work.expected_revision, content_sha256: request.primary_work.expected_content_sha256}},
      };
      vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({
        ...history([terminal]), schema: "dmb_agent_conversation_history_v3",
      } as WorldAgentConversationHistoryResponse);
      fireEvent.click(screen.getByRole("button", {name: "Refresh shared history fixture"}));
      await waitFor(() => expect(performance.getEntriesByName("buddy-reply:build:failure-render")).toHaveLength(1));
      expect(performance.getEntriesByName("buddy-reply:build:saved-reply-render")).toHaveLength(0);
      expect(screen.queryByText("Buddy is checking saved history for this reply.")).toBeNull();
    }
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

  it.each([false,true])("reveals live discovery unless the reader scrolled away (%s)", async away => {
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise(() => {}));
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", {name: "Open"}));
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    const viewport = screen.getByLabelText("Conversation messages");
    fireEvent.change(input, {target: {value: "Describe Mirathorn"}});
    fireEvent.click(screen.getByRole("button", {name: "Send message"}));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    let height = 140;
    Object.defineProperty(viewport, "scrollHeight", {get: () => 260 + height});
    Object.defineProperty(viewport, "clientHeight", {value: 200});
    if (away) {
      viewport.scrollTop = 30;
      fireEvent.scroll(viewport);
    }
    const original = globalThis.ResizeObserver;
    let resize: ResizeObserverCallback | undefined;
    globalThis.ResizeObserver = class {
      constructor(private callback: ResizeObserverCallback) {}
      observe(node: Element) { if (node.matches(".buddy-inline-retrieval")) resize = this.callback; }
      unobserve() {}
      disconnect() {}
    };
    const geometry = vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      return this.matches(".buddy-inline-retrieval")
        ? new DOMRect(0, 260 - viewport.scrollTop, 300, height)
        : new DOMRect(0, 0, 300, 200);
    });
    try {
      const observe = vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![3]!;
      act(() => observe([{sequence: 1, stage: "native_retrieval"}]));
      await screen.findByRole("region", {name: "Live retrieval trail"});
      expect(viewport.scrollTop).toBe(away ? 30 : 200);
      expect(resize).toBeDefined();
      height = 40;
      if (!away) viewport.scrollTop = 100;
      fireEvent.scroll(viewport);
      resize!([], {} as ResizeObserver);
      height = 300;
      resize!([], {} as ResizeObserver);
      expect(viewport.scrollTop).toBe(away ? 30 : 260);
    } finally {
      globalThis.ResizeObserver = original;
      geometry.mockRestore();
    }
  });

  it.each(["still", "away", "away during preparation", "away and back", "above the latest before Send"])("preserves Build follow intent when the reader stays %s", async scroll => {
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise(() => {}));
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", {name: "Open"}));
    const viewport = screen.getByLabelText("Conversation messages");
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    const aboveBeforeSend = scroll === "above the latest before Send";
    const awayDuringPreparation = scroll === "away during preparation";
    if (aboveBeforeSend || awayDuringPreparation) {
      Object.defineProperty(viewport, "scrollHeight", {value: 600});
      Object.defineProperty(viewport, "clientHeight", {value: 200});
    }
    fireEvent.change(input, {target: {value: "Describe Mirathorn"}});
    fireEvent.click(screen.getByRole("button", {name: "Send message"}));
    if (awayDuringPreparation) {
      expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
      viewport.scrollTop = 30;
      fireEvent.scroll(viewport);
    }
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    if (aboveBeforeSend) expect(viewport.scrollTop).toBe(400);
    if (awayDuringPreparation) expect(viewport.scrollTop).toBe(30);
    Object.defineProperty(viewport, "scrollHeight", {value: 600});
    Object.defineProperty(viewport, "clientHeight", {value: 200});
    if (!aboveBeforeSend && !awayDuringPreparation) {
      if (scroll !== "still") viewport.scrollTop = 30;
      fireEvent.scroll(viewport);
    }
    if (scroll === "away and back") {
      viewport.scrollTop = 0;
      fireEvent.scroll(viewport);
    }
    const geometry = vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      return this.matches("[data-build-reply-preview], .world-plan-agent-conversation__streamed-text")
        ? new DOMRect(0, 260 - viewport.scrollTop, 300, 30)
        : new DOMRect(0, 0, 300, 200);
    });
    try {
      const observe = vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![2]!;
      await act(async () => {
        observe({kind: "context_ready"});
        observe({kind: "text", sequence: 1, text: "A lantern lights the path."});
        await new Promise<void>(done => requestAnimationFrame(() => done()));
      });
      if (scroll === "still" || aboveBeforeSend) await waitFor(() => expect(viewport.scrollTop).toBe(260));
      else expect(viewport.scrollTop).toBe(scroll === "away" || awayDuringPreparation ? 30 : 0);
    } finally {
      geometry.mockRestore();
    }
  });

  it.each(["terminal", "history", "disconnect", "disconnect with scrollback"])("settles a visible Build reply after %s", async arrival => {
    const historyFirst = arrival === "history";
    let resolve!: (response: Awaited<ReturnType<typeof postWorldBuildAgentTurn>>) => void;
    let reject!: (reason: Error) => void;
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise((done, fail) => { resolve = done; reject = fail; }));
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", {name: "Open"}));
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target: {value: "Describe Mirathorn"}});
    fireEvent.click(screen.getByRole("button", {name: "Send message"}));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const [request, , observe, , transport] = vi.mocked(postWorldBuildAgentTurn).mock.calls[0]!;
    transport?.onDispatch?.();
    await act(async () => {
      observe!({kind: "context_ready"});
      observe!({kind: "text", sequence: 1, text: "A lantern"});
    });
    const preview = screen.getByText("A lantern").closest(".world-plan-agent-conversation__message--assistant");
    expect(preview).toHaveAttribute("data-build-reply-reading-space");
    const geometry = vi.spyOn(HTMLElement.prototype, "getBoundingClientRect")
      .mockReturnValue(new DOMRect(0, 0, 300, 40));
    await waitFor(() => expect(performance.getEntriesByName("buddy-reply:build:first-reply-render")).toHaveLength(1));
    await act(async () => {
      observe!({kind: "text", sequence: 2, text: " lights the path"});
    });
    await waitFor(() => expect(performance.getEntriesByName("buddy-reply:build:first-reply-render")).toHaveLength(1));

    expect((await screen.findByText("A lantern lights the path")).closest(".world-plan-agent-conversation__message--assistant")).toBe(preview);
    const viewport = screen.getByLabelText("Conversation messages");
    if (arrival === "disconnect with scrollback") {
      Object.defineProperty(viewport, "scrollHeight", {value: 900});
      Object.defineProperty(viewport, "clientHeight", {value: 200});
      viewport.scrollTop = 700;
      fireEvent.scroll(viewport);
    }
    geometry.mockRestore();

    const context = structuredClone(pendingBuildWire);
    const chat = history().conversation_id!;
    context.receipt.work_context.source_basis = {world_id:WORLD, document_id:request.primary_work.object_id,
      registry_revision:request.primary_work.expected_revision, content_sha256:request.primary_work.expected_content_sha256,
      visibility:"internal"};
    context.receipt.conversation_observation = {conversation_id:chat, pointer_revision:1};
    context.receipt.source_observation.managed_world_id = WORLD;
    const summary = turn("plan", 1, "Saved Build answer");
    const saved = {...summary, provenance:{...summary.provenance, surface_id:"build", surface_instance_id:request.surface.instance_id,
      primary_work:{...summary.provenance.primary_work, kind:"build", object_id:request.primary_work.object_id,
        revision:String(request.primary_work.expected_revision), content_sha256:request.primary_work.expected_content_sha256,
        object_revision:null}}};
    context.receipt.provenance_sha256 = await sha256Hex(canonicalJson(saved.provenance));
    const {context_receipt_sha256: _previous, ...payload} = context.receipt;
    context.receipt.context_receipt_sha256 = await sha256Hex(canonicalJson(payload));
    context.completion.context_receipt_sha256 = context.receipt.context_receipt_sha256;
    const wire = nativeBuildWire.response;
    const graph = Object.fromEntries(Object.keys(wire.graph).map(key => [key, key === "status" ? "not_requested" : null]));
    const mark = (phase: string) => performance.getEntriesByName(`buddy-reply:build:${phase}`, "mark")[0] as PerformanceMark;
    const idempotency_key = await expectedHistoryCorrelationKey(WORLD, request.turn_id);
    let savedAnswer = "Saved Build answer";
    const savedHistory = (): WorldAgentConversationHistoryResponse => ({...history(), schema:"dmb_agent_conversation_history_v3",
      turns:[{...saved, assistant_text:savedAnswer, turn_id:"44444444-4444-4444-8444-444444444444", user_text:request.message, idempotency_key}]});
    if (arrival.startsWith("disconnect")) {
      await act(async () => reject(new Error("Lost connection")));
      await waitFor(() => expect(screen.queryByText("A lantern lights the path")).not.toBeInTheDocument());
      await screen.findByText("Buddy is checking saved history for this reply.");
      if (arrival === "disconnect with scrollback") {
        viewport.scrollTop = 75;
        fireEvent.scroll(viewport);
      }
      vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(savedHistory());
      await waitFor(() => {
        expect(screen.getByText(savedAnswer).closest(".world-plan-agent-conversation__message--assistant"))
          .not.toHaveAttribute("data-build-reply-reading-space");
        expect(screen.queryByText("Buddy is checking saved history for this reply.")).not.toBeInTheDocument();
      }, {timeout: 7000});
      if (arrival === "disconnect with scrollback") {
        await screen.findByRole("button", {name: /jump to latest/i});
        expect(viewport.scrollTop).toBe(75);
      }
      expect(screen.getAllByText(savedAnswer)).toHaveLength(1);
      expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
      return;
    }
    let releaseFullReceipt: (() => void) | undefined;
    if (historyFirst) {
      const fullReceipt = new Promise<WorldAgentConversationHistoryResponse>(resolve => {
        releaseFullReceipt = () => resolve(savedHistory());
      });
      vi.mocked(getWorldAgentConversationHistory).mockImplementation(async (_world, options) =>
        options?.limit === 1 ? fullReceipt : savedHistory());
      const frames: FrameRequestCallback[] = [];
      const frameSpy = vi.spyOn(window, "requestAnimationFrame").mockImplementation(callback => frames.push(callback));
      const refresh = () => fireEvent.click(screen.getByRole("button", {name:"Refresh shared history fixture"}));
      try {
        refresh();
        const first = (await screen.findByText(savedAnswer)).closest(".world-plan-agent-conversation__message--assistant");
        const obsolete = frames.splice(0);
        expect(obsolete.length).toBeGreaterThan(0);
        savedAnswer = "Saved Build answer after refresh";
        refresh();
        const current = (await screen.findByText(savedAnswer)).closest(".world-plan-agent-conversation__message--assistant");
        expect(current).toBe(first);
        await act(async () => { for (const callback of obsolete) callback(performance.now()); });
        expect(mark("saved-reply-render")).toBeUndefined();
        await act(async () => { for (const callback of frames.splice(0)) callback(performance.now()); });
        expect(mark("saved-reply-render")).toBeDefined();
        expect(mark("terminal-received")).toBeUndefined();
      } finally {
        frameSpy.mockRestore();
      }
    }
    await act(async () => {
      transport?.onTerminal?.();
      resolve({
        ...wire, turn_id:request.turn_id, client_thread_id:request.client_thread_id,
        surface:{...wire.surface, instance_id:request.surface.instance_id},
        owner_scope:{...wire.owner_scope, owner_id:request.owner_scope.world_id},
        primary_work:{...wire.primary_work, object_id:request.primary_work.object_id,
          expected_revision:request.primary_work.expected_revision, revision_used:request.primary_work.expected_revision},
        client_work_state_reported:request.client_work_state,
        graph,
        conversation:{...wire.conversation, turn_id:request.turn_id, client_thread_id:request.client_thread_id, conversation_id:chat},
        answer:{...wire.answer, text:context.completion.answer_segments.map(segment => segment.text).join("\n"),
          graph_grounded:false, status:"ok", code:null, message:null},
        knowledge_context:context,
      } as Awaited<ReturnType<typeof postWorldBuildAgentTurn>>);
    });
    await waitFor(() => expect(mark("terminal-received")).toBeDefined());
    expect(mark("request-dispatch").startTime).toBeGreaterThanOrEqual(mark("send").startTime);
    expect(mark("first-reply-render").startTime).toBeGreaterThanOrEqual(mark("context-ready").startTime);
    expect(mark("terminal-received").startTime).toBeGreaterThan(mark("first-reply-render").startTime);
    expect(mark("terminal-received").detail).toEqual({ turnId: request.turn_id });
    expect(mark("reply-validated").startTime).toBeGreaterThanOrEqual(mark("terminal-received").startTime);
    let settledGeometry: ReturnType<typeof vi.spyOn> | undefined;
    if (historyFirst) {
      expect(mark("saved-reply-render").startTime).toBeLessThan(mark("terminal-received").startTime);
      await act(async () => releaseFullReceipt?.());
    } else {
      expect(mark("saved-reply-render")).toBeUndefined();
      expect(screen.getByText("A lantern lights the path").closest(".world-plan-agent-conversation__message--assistant")).toBe(preview);
      expect(screen.getByRole("button", {name: "Send message"})).toBeDisabled();
      expect(screen.queryByText("Retry exact saved turn")).not.toBeInTheDocument();
      expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
      // The dock moves as pending status settles. The reply follows the viewport, not the old screen coordinate.
      settledGeometry = vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
        if (this === viewport) return new DOMRect(0, 100, 300, 200);
        if (this.matches(".world-plan-agent-conversation__message--assistant")) return new DOMRect(0, 160 - viewport.scrollTop, 300, 200);
        return new DOMRect(0, 0, 300, 200);
      });
      vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(savedHistory());
      fireEvent.click(screen.getByRole("button", {name:"Refresh shared history fixture"}));
    }
    await waitFor(() => expect(screen.getByText(savedAnswer).closest(".world-plan-agent-conversation__message--assistant")).toBe(preview));
    expect(preview).not.toHaveAttribute("data-build-reply-reading-space");
    expect(screen.queryByText("A lantern lights the path")).not.toBeInTheDocument();
    try {
      await waitFor(() => expect(mark("saved-reply-render")).toBeDefined());
      if (settledGeometry) expect(viewport.scrollTop).toBe(60);
    } finally {
      settledGeometry?.mockRestore();
    }
    if (!historyFirst) expect(mark("saved-reply-render").startTime).toBeGreaterThan(mark("terminal-received").startTime);
    const article = screen.getByText(savedAnswer).closest("article")!;
    fireEvent.click(within(article).getByText("Trace", {selector:"summary"}));
    fireEvent.click(within(article).getByRole("tab", {name:"Diagnostics"}));
    const work = await within(article).findByRole("table", {name:"Browser Send preparation"});
    expect(work).toHaveTextContent("Save recovery request");
    expect(work).not.toHaveTextContent("Unobserved");
    const delivery = await within(article).findByRole("region", {name:"Browser saved reply delivery"});
    expect(delivery).toHaveTextContent(/(Active message page|Verified history) from refresh/);
    if (historyFirst) expect(delivery).toHaveTextContent("Active message page from refresh");
    expect(delivery).toHaveTextContent("Transcript message projection and validation");
  });

  it.each((["plan", "play"] as const).flatMap(surface =>
    (surface === "play" ? ["history", "terminal", "disconnect", "switch", "return", "run"]
      : ["history", "terminal", "disconnect", "switch", "return"]).map(ending => [surface, ending] as const),
  ))("keeps streamed %s prose scoped through %s", async (surface, ending) => {
    let resolve!: (response: Awaited<ReturnType<typeof postWorldPlanAgentTurn>>) => void;
    let reject!: (error: Error) => void;
    let current = history() as WorldAgentConversationHistoryResponse;
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    const postTurn = surface === "plan" ? vi.mocked(postWorldPlanAgentTurn) : vi.mocked(postWorldPlayAgentTurn);
    postTurn.mockReturnValue(new Promise((done, fail) => { resolve = done; reject = fail; }));
    render(<Harness initial={surface} />);
    fireEvent.click(await screen.findByRole("button", {name:"Open"}));
    if (surface === "plan") await disablePlanWorldFacts();
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target:{value:"Check the saved timing answer"}});
    fireEvent.click(screen.getByRole("button", {name:"Send message"}));
    await waitFor(() => expect(postTurn).toHaveBeenCalledTimes(1));
    const [request,,transport,reply] = postTurn.mock.calls[0]!;
    const phrase = "A lantern lights the path.";
    const viewport = input.closest(".conversation-dock")!.querySelector<HTMLElement>(".conversation-dock__messages")!;
    let assistantOffset = 180;
    const geometry = ending === "terminal" ? vi.spyOn(HTMLElement.prototype, "getBoundingClientRect")
      .mockImplementation(function (this: HTMLElement) {
        if (this === viewport) return new DOMRect(0, 0, 300, 200);
        if (this.closest(".world-plan-agent-conversation__message--assistant")) {
          return new DOMRect(0, assistantOffset - viewport.scrollTop, 300, 120);
        }
        return new DOMRect();
      }) : null;
    const originalResizeObserver = globalThis.ResizeObserver;
    let resizePreview: ResizeObserverCallback | undefined;
    if (geometry) {
      const height = vi.spyOn(viewport, "clientHeight", "get").mockReturnValue(200);
      const scrollHeight = vi.spyOn(viewport, "scrollHeight", "get").mockImplementation(() => assistantOffset + 200);
      globalThis.ResizeObserver = class {
        constructor(callback: ResizeObserverCallback) {
          this.callback = callback;
        }
        private callback: ResizeObserverCallback;
        observe(target: Element) {
          if (target.matches("article")) resizePreview = this.callback;
        }
        unobserve() {}
        disconnect() {}
      };
      onTestFinished(() => {
        geometry.mockRestore();
        height.mockRestore();
        scrollHeight.mockRestore();
        globalThis.ResizeObserver = originalResizeObserver;
      });
    }
    await act(async () => {
      transport?.onDispatch?.();
      reply?.({kind:"context_ready"});
      reply?.({kind:"text",sequence:1,text:"A lantern"});
    });
    const preview = (await screen.findByText("A lantern")).closest(`[data-${surface}-reply-preview]`);
    expect(preview).not.toBeNull();
    if (geometry) {
      await waitFor(() => expect(viewport.scrollTop).toBe(180));
      fireEvent.scroll(viewport);
      assistantOffset = 310;
      expect(resizePreview).toBeDefined();
      resizePreview?.([], {} as ResizeObserver);
      await waitFor(() => expect(viewport.scrollTop).toBe(310));
    }
    await act(async () => reply?.({kind:"text",sequence:2,text:" lights the path."}));
    expect((await screen.findByText(phrase)).closest(`[data-${surface}-reply-preview]`)).toBe(preview);

    const saved = request.surface.surface_id === "plan"
      ? planResponse(request as WorldPlanAgentTurnRequestV1)
      : playResponse(request as WorldPlayAgentTurnRequestV1);
    const finalText = saved.answer.text!;
    const publish = async () => {
      current = {...history(),schema:"dmb_agent_conversation_history_v3",turns:[{
        ...turn(surface,1,finalText),turn_id:"44444444-4444-4444-8444-444444444444",
        idempotency_key:await expectedHistoryCorrelationKey(WORLD,request.turn_id),user_text:request.message,
      }]};
      fireEvent.click(screen.getByRole("button", {name:"Refresh shared history fixture"}));
    };
    if (ending === "disconnect") {
      await act(async () => reject(new Error("Connection interrupted")));
      await waitFor(() => expect(screen.queryByText(phrase)).not.toBeInTheDocument());
      await publish();
    } else if (ending === "switch" || ending === "return" || ending === "run") {
      let paintQueuedDelta: FrameRequestCallback | undefined;
      if (ending === "return") {
        const holdPaint = vi.spyOn(window, "requestAnimationFrame").mockImplementation(callback => {
          paintQueuedDelta = callback;
          return 10001;
        });
        try {
          await act(async () => reply?.({kind:"text",sequence:3,text:" Queued before switching."}));
          expect(paintQueuedDelta).toBeDefined();
          expect(screen.queryByText(/Queued before switching/)).not.toBeInTheDocument();
        } finally {
          holdPaint.mockRestore();
        }
      }
      const switchControl = screen.getByRole("button", {name:ending === "run" ? "Switch Run revision" : "Switch surface"});
      fireEvent.click(switchControl);
      await act(async () => paintQueuedDelta?.(performance.now()));
      await act(async () => reply?.({kind:"text",sequence:3,text:" Late text."}));
      expect(screen.queryByText(/Late text|A lantern/)).not.toBeInTheDocument();
      if (ending !== "switch") {
        fireEvent.click(switchControl);
        await act(async () => reply?.({kind:"text",sequence:4,text:" Returned text."}));
        expect(screen.queryByText(/Returned text|Queued before switching|A lantern/)).not.toBeInTheDocument();
      }
      await act(async () => { transport?.onTerminal?.(); resolve(saved); });
      await publish();
      await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
      expect(screen.getAllByText(finalText)).toHaveLength(1);
      expect(postTurn).toHaveBeenCalledTimes(1);
      return;
    } else {
      if (ending === "history") {
        await publish();
        await screen.findByText(finalText);
      }
      if (ending === "terminal") {
        const holdPaint = vi.spyOn(window, "requestAnimationFrame").mockReturnValue(10002);
        try {
          await act(async () => reply?.({kind:"text",sequence:3,text:" The final queued sentence."}));
          expect(screen.queryByText(/final queued sentence/)).not.toBeInTheDocument();
        } finally {
          holdPaint.mockRestore();
        }
      }
      await act(async () => { transport?.onTerminal?.(); resolve(saved); });
      if (ending === "terminal") {
        expect((await screen.findByText(phrase + " The final queued sentence.")).closest(`[data-${surface}-reply-preview]`)).toBe(preview);
        assistantOffset = 140;
        await publish();
      }
    }
    await waitFor(() => {
      const settled = screen.getByText(finalText).closest(".world-plan-agent-conversation__message--assistant");
      expect(settled).not.toBeNull();
      expect(settled).not.toHaveAttribute("data-build-reply-reading-space");
      if (ending !== "disconnect") expect(settled).toBe(preview);
    });
    if (geometry) await waitFor(() => expect(viewport.scrollTop).toBe(140));
    expect(screen.getAllByText(finalText)).toHaveLength(1);
    expect(postTurn).toHaveBeenCalledTimes(1);
  });

  it.each([true, false])("shows a validated Plan answer before delayed history only with correlation (%s)", async hasKey => {
    let saved: WorldAgentConversationHistoryResponse | undefined;
    let release!: () => void;
    const pending = new Promise<void>(resolve => { release = resolve; });
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => {
      if (!saved) return history();
      await pending;
      return saved;
    });
    vi.mocked(postWorldPlanAgentTurn).mockImplementation(async (request, _progress, transport) => {
      transport?.onDispatch?.();
      const idempotency_key = hasKey ? await expectedHistoryCorrelationKey(WORLD, request.turn_id) : "11111111-1111-4111-8111-000000000001";
      saved = {...history(), schema:"dmb_agent_conversation_history_v3", turns:[{
        ...turn("plan", 1, "Late Plan answer"), turn_id:"44444444-4444-4444-8444-444444444444",
        idempotency_key, user_text:request.message,
      }]};
      transport?.onTerminal?.();
      return planResponse(request);
    });
    render(<Harness initial="plan" />);
    fireEvent.click(await screen.findByRole("button", {name:"Open"}));
    await disablePlanWorldFacts();
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target:{value:"Show the saved answer"}});
    const digest = crypto.subtle.digest.bind(crypto.subtle);
    const spy = hasKey ? null : vi.spyOn(crypto.subtle, "digest").mockImplementation((algorithm, bytes) =>
      algorithm === "SHA-1" ? Promise.reject(new Error("digest unavailable")) : digest(algorithm, bytes));
    fireEvent.click(screen.getByRole("button", {name:"Send message"}));
    try {
      await waitFor(() => expect(performance.getEntriesByName("buddy-reply:plan:reply-validated")).toHaveLength(1));
      if (hasKey) expect((await screen.findByText("Late Plan answer")).closest("[data-plan-reply-preview]")).toBeTruthy();
      else expect(screen.queryByText("Late Plan answer")).toBeNull();
    } finally {
      spy?.mockRestore();
    }
    expect(performance.getEntriesByName("buddy-reply:plan:saved-reply-render")).toHaveLength(0);
    await act(async () => { release(); await new Promise<void>(resolve => requestAnimationFrame(() => resolve())); });
    await screen.findByText("Late Plan answer");
    if (hasKey) await waitFor(() => expect(performance.getEntriesByName("buddy-reply:plan:saved-reply-render")).toHaveLength(1));
    expect(screen.getAllByText("Late Plan answer")).toHaveLength(1);
    expect(document.querySelector("[data-plan-reply-preview]")).toBeNull();
  });

  it.each([
    ["plan", false, true], ["plan", true, true], ["play", false, true],
    ["plan", false, false], ["play", false, false],
  ] as const)("records terminal-only %s timing (defer key: %s, valid reply: %s)", async (surface, deferKey, validReply) => {
    let current: WorldAgentConversationHistoryResponse = history();
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    async function saveReply(request: WorldPlanAgentTurnRequestV1 | WorldPlayAgentTurnRequestV1, dispatch?: () => void) {
      dispatch!();
      const summary = turn(surface, 1, "Correlated saved timing answer");
      const idempotency_key = await expectedHistoryCorrelationKey(WORLD, request.turn_id);
      current = {...history(), schema:"dmb_agent_conversation_history_v3", turns:[{
        ...summary, turn_id:"44444444-4444-4444-8444-444444444444",
        idempotency_key, user_text:request.message,
      }]};
    }
    if (surface === "plan") {
      vi.mocked(postWorldPlanAgentTurn).mockImplementation(async (request, _progress, transport) => {
        await saveReply(request, transport?.onDispatch);
        const reply = planResponse(request);
        transport?.onTerminal?.();
        return validReply ? reply : {...reply, graph: {...reply.graph, status:"ready"}};
      });
    } else {
      vi.mocked(postWorldPlayAgentTurn).mockImplementation(async (request, _progress, transport) => {
        await saveReply(request, transport?.onDispatch);
        const reply = playResponse(request);
        transport?.onTerminal?.();
        return validReply ? reply : {...reply, play_context:{...reply.play_context, receipt:{...reply.play_context.receipt,
          context_receipt_sha256:"0".repeat(64)}}};
      });
    }
    render(<Harness initial={surface} />);
    fireEvent.click(await screen.findByRole("button", {name:"Open"}));
    if (surface === "plan") await disablePlanWorldFacts();
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target:{value:"Check the saved timing answer"}});
    let releaseKey: (() => void) | undefined;
    const originalDigest = crypto.subtle.digest.bind(crypto.subtle);
    const digestSpy = deferKey ? vi.spyOn(crypto.subtle, "digest").mockImplementation((algorithm, bytes) => {
      if (algorithm !== "SHA-1" || releaseKey) return originalDigest(algorithm, bytes);
      const value = originalDigest(algorithm, bytes);
      return new Promise(resolve => { releaseKey = () => resolve(value); });
    }) : undefined;
    fireEvent.click(screen.getByRole("button", {name:"Send message"}));
    if (!validReply && surface === "plan") {
      await waitFor(() => expect(performance.getEntriesByName("buddy-reply:plan:terminal-received")).toHaveLength(1));
      fireEvent.click(screen.getByRole("button", {name:"Refresh shared history fixture"}));
    }
    await screen.findByText("Correlated saved timing answer");
    const mark = (phase: string) => performance.getEntriesByName(`buddy-reply:${surface}:${phase}`, "mark")[0] as PerformanceMark;
    let releasedAt: number | undefined;
    if (deferKey) {
      await act(async () => new Promise<void>(resolve => requestAnimationFrame(() => resolve())));
      expect(mark("saved-reply-render")).toBeUndefined();
      expect(releaseKey).toBeDefined();
      releasedAt = performance.now();
      await act(async () => releaseKey!());
      digestSpy?.mockRestore();
    }
    await waitFor(() => expect(mark("saved-reply-render")).toBeDefined());
    if (releasedAt !== undefined) expect(mark("saved-reply-render").startTime).toBeLessThanOrEqual(releasedAt);
    expect(mark("terminal-received").startTime).toBeGreaterThanOrEqual(mark("request-dispatch").startTime);
    expect(mark("saved-reply-render").startTime).toBeGreaterThanOrEqual(mark("terminal-received").startTime);
    if (validReply) expect(mark("reply-validated").startTime).toBeGreaterThanOrEqual(mark("terminal-received").startTime);
    else expect(mark("reply-validated")).toBeUndefined();
    expect(mark("first-reply-render").detail).toEqual({
      turnId: mark("send").detail.turnId, savedTurnId: "44444444-4444-4444-8444-444444444444",
    });
    const timingRegion = {name:"Browser reply timing"};
    expect(screen.queryByRole("region", timingRegion)).not.toBeInTheDocument();
    const article = screen.getByText("Correlated saved timing answer").closest("article")!;
    fireEvent.click(within(article).getByText("Trace", {selector:"summary"}));
    fireEvent.click(within(article).getByRole("tab", {name:"Diagnostics"}));
    const diagnostics = await within(article).findByRole("region", timingRegion);
    expect(diagnostics).toHaveTextContent("Saved reply rendered");
    expect(diagnostics).toHaveTextContent(`${(mark("saved-reply-render").startTime - mark("send").startTime).toFixed(1)} ms`);
    expect(within(diagnostics).getByRole("table", {name:"Browser history refreshes"}))
      .toHaveTextContent("Transcript message projection and validation");
    if (!validReply) {
      expect(diagnostics).toHaveTextContent("Reply validatedUnobserved");
      if (surface === "play") {
        expect(screen.queryByText("Buddy is checking saved history for this reply.")).not.toBeInTheDocument();
        expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
      }
    }
    const work = within(diagnostics).getByRole("table", {name:"Browser Send preparation"});
    const recovery = within(work).getByRole("row", {name:/Save recovery request/});
    const recoveryEnd = parseFloat(within(recovery).getAllByRole("cell")[1].textContent!);
    const dispatchMs = mark("request-dispatch").startTime - mark("send").startTime;
    expect(recoveryEnd).toBeLessThanOrEqual(Number(dispatchMs.toFixed(1)));
    if (surface === "plan") {
      const revision = within(work).getByRole("row", {name:/Verify committed Plan revision and target/});
      const revisionEnd = parseFloat(within(revision).getAllByRole("cell")[1].textContent!);
      expect(revisionEnd).toBeLessThanOrEqual(parseFloat(within(recovery).getAllByRole("cell")[0].textContent!));
      if (validReply) {
        if (deferKey) fireEvent.click(screen.getByRole("button", {name:"Switch Plan document"}));
        const post = vi.mocked(postWorldPlanAgentTurn);
        if (!deferKey) post.mockRejectedValueOnce(worldTurnStreamError(new ConstructionStreamError(409, {
          code: "plan_revision_changed", plan_context_failure: {
            schema: "dmb_plan_world_graph_context_failure_v1", status: "pre_dispatch_failed",
            failure_code: "plan_revision_changed", provider_dispatched: false, automatic_downgrade: false,
          },
        })));
        fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {target:{value:"Follow-up"}});
        const send = screen.getByRole("button", {name:"Send message"});
        await waitFor(() => expect(send).toBeEnabled());
        await act(async () => { fireEvent.click(send); });
        if (deferKey) {
          await waitFor(() => expect(getWorldOwnedPlanCommittedRevision).toHaveBeenCalledTimes(2));
          expect(await screen.findByText(/committed Plan changed or could not be verified/)).toBeInTheDocument();
          expect(post).toHaveBeenCalledTimes(1);
          return;
        }
        await waitFor(() => expect(post).toHaveBeenCalledTimes(2));
        expect(post.mock.calls[1]![0].primary_work).toEqual(post.mock.calls[0]![0].primary_work);
        expect(getWorldOwnedPlanCommittedRevision).toHaveBeenCalledTimes(1);
        await screen.findByText(/The saved Plan changed. Refresh the Plan/);
        expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Follow-up");
        expect(screen.queryByRole("article", {name:"Submitted message"})).not.toBeInTheDocument();
        expect(Object.keys(localStorage).filter(k => k.startsWith("dmb:world-plan-pending-ask:v1:"))).toEqual([]);
      }
    } else {
      expect(work).not.toHaveTextContent("committed Plan revision");
    }
  });

  it.each([
    {surface:"plan", acquired:false}, {surface:"play", acquired:false},
    {surface:"plan", acquired:false, mixed:true},
    {surface:"plan", acquired:true}, {surface:"play", acquired:true},
    {surface:"play", acquired:true, disconnect:true},
    {surface:"play", acquired:true, reload:true},
  ] as const)("validates and reopens the ordinary $surface deferred source reply (%j)", async options => {
    const {surface, acquired} = options;
    const disconnect = "disconnect" in options;
    const reload = "reload" in options;
    let publishRecovered: (() => void) | undefined;
    let current: WorldAgentConversationHistoryResponse = history();
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    const mixed = "mixed" in options;
    const observation = "The crossing is narrow.";
    const suggestion = "The house could block one exit.";
    const savedAnswer = mixed ? observation + "\n" + suggestion : acquired ? "Saved reply with settled Graph evidence." : "Saved reply without fresh acquisition.";
    const planSeed = nativePlanOpeningWire.context;
    const nativeWorld = "native-world";
    const graphRevision = "rev:settled";
    async function pendingReply(request: WorldPlanAgentTurnRequestV1 | WorldPlayAgentTurnRequestV1) {
      const summary = turn(surface, current.turns.length + 1, savedAnswer);
      const deferredPlay = {schema:"dmb_native_play_world_pending_v1", managed_world_id:WORLD, question:request.message};
      let provenance, work, query, source, input;
      if (request.primary_work.kind === "plan") {
        const plan = request as WorldPlanAgentTurnRequestV1;
        expect(plan.plan_context_policy?.schema).toBe("dmb_plan_context_policy_v2");
        const basis = {world_id:WORLD, document_id:"plan-one", object_revision:7,
          work_revision_id:WORK_REVISION, revision_n:2, content_sha256:SHA};
        work = {surface_id:"plan",plan_basis:basis,plan_context_policy:plan.plan_context_policy,playable_target:null};
        provenance = {...summary.provenance,primary_work:{...summary.provenance.primary_work,
          revision:"7",object_revision:7,work_revision_id:WORK_REVISION,revision_n:2,content_sha256:SHA}};
        source = {schema:"dmb_native_plan_source_pending_v1",managed_world_id:WORLD};
        query = {schema:"dmb_native_plan_graph_query_pending_v1",question:request.message};
        input = mixed ? {...planSeed.receipt.assembled_input, dialogue_sha256:"a".repeat(64)}
          : planSeed.receipt.assembled_input;
      } else {
        const native = nativePlayContextFixture(request as WorldPlayAgentTurnRequestV1);
        const {play_basis,play_sources,play_source_frame_sha256} = native.receipt;
        work = {surface_id:"play",play_basis,play_sources,play_source_frame_sha256};
        const bound = nativePlayProvenanceFixture(native);
        provenance = {...bound,supporting_work:bound.supporting_work.filter(ref =>
          ref.kind !== "dmb_play_graph_binding_v1" && ref.kind !== "world_graph_revision")};
        source = query = deferredPlay;
        input = sharedPlayWire.response.play_context.receipt.assembled_input;
      }
      const receiptBody = {schema:"dmb_surface_native_context_receipt_v1",receipt_serializer_version:"canonical-json-utf8-v1",
        provenance_sha256:await sha256Hex(canonicalJson(provenance)),
        work_context:work,source_authority:source,native_query:query,assembled_input:input};
      const context_receipt_sha256 = await sha256Hex(canonicalJson(receiptBody));
      const seedCitation = nativePlanSourceWire.context.completion.native_assertion_citations[0]!;
      const citation = {...seedCitation, context_receipt_sha256, managed_world_id:WORLD,
        native_world_id:nativeWorld, read_revision_id:graphRevision};
      const settled = {context_receipt_sha256, producing_provider_attempt_id:citation.provider_attempt_id,
        managed_world_id:WORLD, native_world_id:nativeWorld, settled_revision_id:graphRevision,
        statements:[], assertions:[[citation.assertion_id,citation.assertion_sha256]]};
      const context = {...planSeed,delivery_replay:false,receipt:{...receiptBody,context_receipt_sha256},
        ...(acquired ? {settled_world_graph:settled} : {}),
        completion:{...planSeed.completion!,surface_id:surface,context_receipt_sha256,
          producing_provider_attempt_id:citation.provider_attempt_id,
          answer_context_status:acquired ? "graph_grounded" : "creative_proposal",
          answer_segments:acquired ? [{...nativePlanSourceWire.context.completion.answer_segments[0]!,text:savedAnswer}]
            : mixed ? [{kind:"discussion",text:observation},{kind:"proposal",label:"invented_idea",text:suggestion}]
            : [{kind:"proposal",label:"invented_idea",text:savedAnswer}],saved_source_citations:[],
          native_body_citations:[],native_clause_citations:[],native_assertion_citations:acquired ? [citation] : []}};
      const field = surface === "plan" ? "plan_context" : "play_context";
      const idempotency_key = await expectedHistoryCorrelationKey(WORLD, request.turn_id);
      const completedHistory: WorldAgentConversationHistoryResponse = {...history(),schema:"dmb_agent_conversation_history_v3",turns:[...current.turns,{
        ...summary,turn_id:current.turns.length ? "55555555-5555-4555-8555-555555555555" : "44444444-4444-4444-8444-444444444444",user_text:request.message,idempotency_key,provenance,
        [field]:{...context,delivery_replay:true},
      }]};
      if (disconnect || reload) publishRecovered = () => { current = completedHistory; };
      else current = completedHistory;
      return context;
    }
    if (surface === "plan") vi.mocked(postWorldPlanAgentTurn).mockImplementation(async (request, _, observer) => {
      observer?.onDispatch?.();
      const context = await pendingReply(request);
      observer?.onTerminal?.();
      const base = planResponse(request);
      return {...base,schema:"dmb_agent_turn_response_v2",plan_context:context,answer:{...base.answer,text:savedAnswer,graph_grounded:acquired}} as Awaited<ReturnType<typeof postWorldPlanAgentTurn>>;
    });
    else vi.mocked(postWorldPlayAgentTurn).mockImplementation(async (request, _, observer, reply) => {
      observer?.onDispatch?.();
      const context = await pendingReply(request);
      if (disconnect || reload) {
        reply?.({kind:"context_ready"});
        reply?.({kind:"text",sequence:1,text:"Part of a Play reply."});
        if (reload) return new Promise<Awaited<ReturnType<typeof postWorldPlayAgentTurn>>>(() => {});
        throw new Error("Reply observer disconnected");
      }
      observer?.onTerminal?.();
      const base = playResponse(request);
      const graph = {...base.graph,status:"replayed",world_id:acquired ? nativeWorld : null,revision_id:acquired ? graphRevision : null,campaign_id:null,
        head_revision_id:null,is_head:null,focus:{kind:"none",session_id:null,campaign_id:null}};
      return {...base,play_context:context,answer:{...base.answer,text:savedAnswer,graph_grounded:acquired},graph} as Awaited<ReturnType<typeof postWorldPlayAgentTurn>>;
    });

    let mounted = render(<Harness initial={surface} />);
    fireEvent.click(await screen.findByRole("button", {name:"Open"}));
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target:{value:acquired ? "Look up this claim in my World." : "Use only these words, with no sources."}});
    fireEvent.click(screen.getByRole("button", {name:"Send message"}));
    if (reload) {
      await screen.findByText("Part of a Play reply.");
      mounted.unmount();
      const reopened = render(<Harness initial="play" />);
      fireEvent.click(await screen.findByRole("button", {name:"Open"}));
      const request = vi.mocked(postWorldPlayAgentTurn).mock.calls[0]![0];
      await waitFor(() => expect(localStorage.getItem(canonicalPendingKey(WORLD, request.turn_id))).toBeNull());
      const retained = `${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
      expect(localStorage.getItem(retained)).not.toBeNull();
      reopened.unmount();
      mounted = render(<Harness initial="play" />);
      fireEvent.click(await screen.findByRole("button", {name:"Open"}));
    }
    if (disconnect || reload) {
      const checking = await screen.findByText("Buddy is checking saved history for this reply.");
      expect(checking).toHaveAttribute("role", "status");
      expect(screen.queryByText("This reply did not finish.")).not.toBeInTheDocument();
      publishRecovered?.();
      await waitFor(() => {
        expect(screen.getAllByText(savedAnswer)).toHaveLength(1);
        expect(screen.queryByText("Buddy is checking saved history for this reply.")).not.toBeInTheDocument();
      }, {timeout: 7000});
      expect(screen.queryByText("Part of a Play reply.")).not.toBeInTheDocument();
      expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    } else {
      await waitFor(() => expect(performance.getEntriesByName(`buddy-reply:${surface}:reply-validated`)).toHaveLength(1));
    }
    const article = await waitFor(() => {
      const saved = document.querySelector('article[data-turn-id="44444444-4444-4444-8444-444444444444"]');
      expect(saved).toHaveTextContent(savedAnswer.replace("\n"," "));
      return saved!;
    });
    fireEvent.click(within(article).getByText("Trace", {selector:"summary"}));
    fireEvent.click(within(article).getByRole("tab", {name:"Diagnostics"}));
    await waitFor(() => expect(getWorldAgentConversationHistory).toHaveBeenCalledWith(WORLD,
      expect.objectContaining({limit:1,beforeSequence:2,includeTurnCorrelation:true})));
    await waitFor(() => expect(screen.queryByText("Loading reply details…")).not.toBeInTheDocument());
    expect(within(article).queryByText(/invalid Graph-context receipt/)).not.toBeInTheDocument();
    if (mixed) {
      mounted.unmount();
      mounted = render(<Harness initial="plan" />);
      fireEvent.click(await screen.findByRole("button", {name:"Open"}));
      const next = await screen.findByLabelText("Message DungeonBuddy");
      const savedOnce = (id: string) => {
        const articles = document.querySelectorAll(`article[data-turn-id="${id}"]`);
        expect(articles).toHaveLength(1);
        expect(articles[0]).toHaveTextContent(observation);
        expect(articles[0]).toHaveTextContent(suggestion);
        return articles[0];
      };
      const original = "44444444-4444-4444-8444-444444444444";
      await waitFor(() => savedOnce(original));
      fireEvent.change(next, {target:{value:"What if they turn back?"}});
      const send = screen.getByRole("button", {name:"Send message"});
      await waitFor(() => expect(send).toBeEnabled());
      fireEvent.click(send);
      await waitFor(() => {
        savedOnce(original);
        expect(savedOnce("55555555-5555-4555-8555-555555555555")).toHaveTextContent("What if they turn back?");
      });
      expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(2);
    }
    if (reload) {
      mounted.unmount();
      current = history([turn("play", 2, "Newer saved answer on the active page.")]);
      render(<Harness initial="play" />);
      fireEvent.click(await screen.findByRole("button", {name:"Open"}));
      await screen.findByText("Newer saved answer on the active page.");
      expect(screen.queryByText("Buddy is checking saved history for this reply.")).not.toBeInTheDocument();
      expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    }
  });

  it("shows recovery only after an active Build request becomes uncertain, including after remount", async () => {
    let reject!: (reason: Error) => void;
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise((_resolve, rejectRequest) => { reject = rejectRequest; }));
    const mounted = render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Describe Mirathorn" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    expect(screen.getByRole("button", { name: "Send message" })).toHaveTextContent("Working…");
    expect(screen.queryByRole("region", { name: "Saved turn recovery" })).not.toBeInTheDocument();
    expect(screen.queryByText("This request needs recovery. You can check its saved status or retry the exact request.")).not.toBeInTheDocument();
    await act(async () => { reject(new Error("Connection lost after submit")); });
    openConversationOptions();
    await screen.findByLabelText("Requests kept for later");
    expect(screen.queryByRole("button", { name: "Retry exact saved turn" })).not.toBeInTheDocument();
    mounted.unmount();
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    openConversationOptions();
    await screen.findByLabelText("Requests kept for later");
    expect(screen.queryByRole("button", { name: "Retry exact saved turn" })).not.toBeInTheDocument();
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

  it("retains the exact Build envelope when the session changes after dispatch", async () => {
    let reject!: (reason: Error) => void;
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise((_resolve, fail) => { reject = fail; }));
    const mounted = render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, { target: { value: "Construct the households table" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const turnId = vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0].turn_id;
    const key = canonicalPendingKey(WORLD, turnId);
    const retained = `${legacyPendingKey(WORLD)}:retained:${turnId}`;
    const envelope = localStorage.getItem(key);
    expect(envelope).not.toBeNull();
    fireEvent.change(input, { target: { value: "My next thought" } });
    await act(async () => { reject(new LiveApiError("Local session changed during this reply. Check the saved request.", 401, { code: "local_graph_session_changed" })); });
    await waitFor(() => expect(localStorage.getItem(retained)).toBe(envelope));
    expect(input).toHaveValue("My next thought");
    openConversationOptions();
    await screen.findByLabelText("Requests kept for later");
    mounted.unmount();
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    openConversationOptions();
    await screen.findByLabelText("Requests kept for later");
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("My next thought");
    expect(localStorage.getItem(retained)).toBe(envelope);
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

  it('retains an unknown-outcome original-context retry across reload without automatic resend',async()=>{
    const request:WorldBuildAgentTurnRequestV1={schema:'dmb_agent_turn_request_v1',client_thread_id:'00000000-0000-4000-8000-000000000021',turn_id:'00000000-0000-4000-8000-000000000022',
      surface:{surface_id:'build',instance_id:'original-surface'},owner_scope:{kind:'world',world_id:WORLD},
      primary_work:{kind:'build',object_id:'source-other',expected_revision:2,expected_content_sha256:SHA},client_work_state:'saved_dirty',
      graph_request:{mode:'world',world_id:WORLD,campaign_id:null,revision_pin:null,focus:{kind:'none',session_id:null,campaign_id:null}},graph_selection:null,message:'Original question',
      build_draft_context:{snapshot:{...draftSnapshot(),document_id:'source-other'},conversation_id:'11111111-1111-4111-8111-111111111111',expected_pointer_revision:1},
      retry_of:{turn_id:'22222222-2222-4222-8222-000000000001',revision:4,retained_snapshot_sha256:SHA}};
    const key='dmb:world-play-pending-turn:v1:'+WORLD,serialized=JSON.stringify({schema:'dmb_world_play_pending_turn_v1',request});
    localStorage.setItem(key,serialized);
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    const bridge=retryBridge();render(<Harness initial='build' buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open'}));
    openConversationOptions();
    expect(screen.queryByRole('button',{name:/Restore request|Retry exact saved turn/})).toBeNull();
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    await waitFor(()=>expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(serialized));
    expect(bridge.captureContext).not.toHaveBeenCalled();expect(readDiscussionRetryInput).not.toHaveBeenCalled();
  });

  it.each(['ordinary', 'previous selection', 'send again'])('retries a Build question without a writing destination (%s)', async scenario => {
    const prior = turn('plan', 1, '');
    const [terminal] = history([{...prior, lifecycle_status: 'interrupted',
      provenance: {...prior.provenance, surface_id: 'build',
        primary_work: {...prior.provenance.primary_work, kind: 'build', object_id: 'source-other'}}}]).turns;
    if (terminal.retry_context) {
      if (scenario === 'previous selection') terminal.retry_context.author_interaction = 'select_passage';
      if (scenario === 'send again') {
        terminal.retry_context.eligible = false;
        terminal.retry_context.reason = 'send_again';
      }
    }
    setupExactBuildRetry(terminal, 'retained');
    const bridge = retryBridge();
    vi.mocked(bridge.capture).mockRejectedValue(new Error('No writing destination'));
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(() => new Promise(() => {}));
    render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button', {name: 'Open', exact: true}));
    const input = await screen.findByLabelText('Message DungeonBuddy');
    fireEvent.change(input, {target: {value: 'Keep this draft'}});
    const retry = await screen.findByRole('button', {name: 'Retry'});
    await waitFor(() => expect(retry).toBeEnabled());
    fireEvent.click(retry);
    fireEvent.click(retry);
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request = vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
    expect(request.message).toBe(prior.user_text);
    expect(request.turn_id).not.toBe(prior.turn_id);
    expect(request.primary_work.object_id).toBe('source-one');
    expect(request.retry_of).toEqual({turn_id:terminal.turn_id,revision:terminal.retry_context?.revision,question_only:true,answer_in_conversation:true});
    expect(request.build_write_capability).toBeUndefined();
    expect(request.build_authored_references).toBeUndefined();
    expect(bridge.capture).not.toHaveBeenCalled();
    expect(readDiscussionRetryInput).toHaveBeenCalledTimes(scenario === 'send again' ? 0 : 1);
    expect(input).toHaveValue('Keep this draft');
  });

  it('retries a failed Build authoring request through the typed probe and a fresh page capture', async () => {
    const prior = turn('plan', 1, '');
    const frozen = authoredReferences([authoredRef('failed-box')]);
    const [terminal] = history([{...prior, authored_references:frozen, lifecycle_status: 'interrupted',
      provenance: {...prior.provenance, surface_id: 'build',
        primary_work: {...prior.provenance.primary_work, kind: 'build', object_id: 'source-one'}}}]).turns;
    setupExactBuildRetry(terminal, 'authoring');
    const bridge = retryBridge();
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(() => new Promise(() => {}));
    render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button', {name:'Open', exact:true}));
    const input = await screen.findByLabelText('Message DungeonBuddy');
    fireEvent.change(input, {target:{value:'Keep my newer note'}});
    const button = await screen.findByRole('button', {name:'Retry'});
    fireEvent.click(button); fireEvent.click(button);
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request = vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
    expect(request.message).toBe(prior.user_text);
    expect(request.retry_of).toEqual({turn_id:terminal.turn_id, revision:terminal.retry_context?.revision});
    expect(request.build_write_capability).toBeDefined();
    expect(request.build_authored_references).toEqual(frozen);
    expect(bridge.capture).toHaveBeenCalledTimes(1);
    expect(bridge.captureContext).toHaveBeenCalledTimes(1);
    expect(readDiscussionRetryInput).toHaveBeenCalledTimes(2);
    expect(input).toHaveValue('Keep my newer note');
  });

  it("retries a direct Graph command without an editor caret", async () => {
    const prior = turn("plan", 1, "");
    const message = "Create a location named Lantern Vault and connect it to Mirathorn as located in.";
    const [terminal] = history([{ ...prior, user_text: message, lifecycle_status: "interrupted",
      provenance: { ...prior.provenance, surface_id: "build",
        primary_work: { ...prior.provenance.primary_work, kind: "build", object_id: "source-one" } } }]).turns;
    setupExactBuildRetry(terminal, "authoring");
    const bridge = retryBridge();
    vi.mocked(bridge.capture).mockRejectedValue(new Error("No caret"));
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(() => new Promise(() => {}));
    render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    fireEvent.click(await screen.findByRole("button", { name: "Retry" }));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0]).toMatchObject({
      message, retry_of: { turn_id: terminal.turn_id, revision: terminal.retry_context?.revision },
    });
    expect(bridge.capture).not.toHaveBeenCalled();
  });

  it.each(['transport', 'wrong-status'] as const)('does not dispatch a Build retry when the host probe fails: %s', async failure => {
    const prior = turn('plan', 1, '');
    const [terminal] = history([{...prior, lifecycle_status:'interrupted',
      provenance:{...prior.provenance, surface_id:'build',
        primary_work:{...prior.provenance.primary_work,kind:'build',object_id:'source-one'}}}]).turns;
    setupExactBuildRetry(terminal, 'retained');
    vi.mocked(readDiscussionRetryInput).mockRejectedValue(failure === 'transport' ? new Error('Retry probe unavailable')
      : new LiveApiError('Retry probe unavailable',500,{code:'build_authoring_retry_required'}));
    const bridge = retryBridge();
    render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button', {name:'Open', exact:true}));
    fireEvent.click(await screen.findByRole('button', {name:'Retry'}));
    expect(await screen.findByText('Retry probe unavailable')).toHaveAttribute('role','alert');
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    expect(bridge.capture).not.toHaveBeenCalled();
  });

  it.each(['world','surface','page'] as const)('does not dispatch when %s changes during the primary retry probe', async change => {
    const prior = turn('plan', 1, '');
    const [terminal] = history([{...prior, lifecycle_status:'interrupted',
      provenance:{...prior.provenance, surface_id:'build',
        primary_work:{...prior.provenance.primary_work,kind:'build',object_id:'source-one'}}}]).turns;
    setupExactBuildRetry(terminal, 'authoring');
    let rejectProbe!:(reason:Error)=>void;
    vi.mocked(readDiscussionRetryInput).mockImplementation(() => new Promise((_, reject) => {rejectProbe = reject;}));
    const bridge = retryBridge();
    const view = render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button', {name:'Open', exact:true}));
    fireEvent.click(await screen.findByRole('button', {name:'Retry'}));
    await waitFor(() => expect(readDiscussionRetryInput).toHaveBeenCalledTimes(1));
    if (change === 'page') view.rerender(<Harness initial="build" buildBridge={bridge} buildSourceRevision={3}/>);
    else fireEvent.click(screen.getByRole('button', {name:change === 'world' ? 'Switch World' : 'Switch surface'}));
    await act(async () => rejectProbe(new LiveApiError('Authoring needs its target',409,{code:'build_authoring_retry_required'})));
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    expect(bridge.capture).not.toHaveBeenCalled();
  });

  async function openOriginalRequestOptions() {
    const options = await screen.findByText('Original request options', {selector: 'summary'});
    if (!options.closest('details')?.open) fireEvent.click(options);
  }

  it('retries with retained foreign-page context without capturing the current editor or clearing typing',async()=>{
    const prior=turn('plan',1,'');
    const terminal={...prior,lifecycle_status:'interrupted' as const,provenance:{...prior.provenance,surface_id:'build' as const,primary_work:{...prior.provenance.primary_work,object_id:'source-other'}}};
    const saved=history([terminal]);
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...saved,schema:'dmb_agent_conversation_history_v3',turns:saved.turns.map(row=>({...row,idempotency_key:'11111111-1111-4111-8111-000000000001'}))});
    const snapshot={...draftSnapshot(),document_id:'source-other'};
    vi.mocked(readDiscussionRetryInput).mockResolvedValue({schema:'dmb_build_retained_discussion_retry_input_v1',world_id:WORLD,conversation_id:saved.conversation_id!,turn_id:saved.turns[0].turn_id,revision:4,pointer_revision:1,surface_instance_id:'original-surface',message:prior.user_text,client_work_state:'saved_clean',snapshot,snapshot_sha256:SHA,authored_references:null});
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    const bridge=retryBridge();
    render(<Harness initial='build' buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open'}));
    await openOriginalRequestOptions();
    const retry=await screen.findByRole('button',{name:'Resume original request'});
    await waitFor(()=>expect(retry).toBeEnabled());
    const input=screen.getByLabelText('Message DungeonBuddy');
    fireEvent.change(input,{target:{value:'Keep the newer Edge draft'}});
    fireEvent.click(retry);fireEvent.click(retry);
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
    expect(request.primary_work.object_id).toBe('source-other');expect(request.client_work_state).toBe('saved_clean');
    expect(request.build_draft_context?.snapshot).toEqual(snapshot);
    expect(request.retry_of).toEqual({turn_id:saved.turns[0].turn_id,revision:4,retained_snapshot_sha256:SHA});
    expect(request.build_write_capability).toBeUndefined();
    expect(bridge.captureContext).not.toHaveBeenCalled();expect(bridge.capture).not.toHaveBeenCalled();
    expect(input).toHaveValue('Keep the newer Edge draft');
    expect(JSON.parse(localStorage.getItem(canonicalPendingKey(WORLD,request.turn_id))! ).request).toEqual(request);
  });

  it.each((["plan", "play", "build"] as const).flatMap(surface => [false,true].map(otherDraft=>({surface,otherDraft}))))("retries terminal $surface in one click and preserves another draft: $otherDraft", async ({surface,otherDraft}) => {
    const prior = turn(surface === "build" ? "plan" : surface, 1, "");
    const terminal = {...prior, lifecycle_status: "interrupted" as const,
      provenance: {...prior.provenance, surface_id: surface,
        primary_work: {...prior.provenance.primary_work,
          object_id: surface === "build" ? "source-one" : prior.provenance.primary_work.object_id}}};
    const saved = history([terminal]);
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({
      ...saved, schema: 'dmb_agent_conversation_history_v3',
      turns: saved.turns.map(row => ({...row, idempotency_key: '11111111-1111-4111-8111-000000000001'})),
    });
    if (surface === 'build') {
      vi.mocked(readDiscussionRetryInput).mockResolvedValue({
        schema:'dmb_build_retained_discussion_retry_input_v1', world_id:WORLD, conversation_id:saved.conversation_id!,
        turn_id:saved.turns[0].turn_id, revision:4, pointer_revision:1, surface_instance_id:'build-instance',
        message:prior.user_text, client_work_state:'saved_dirty', snapshot:draftSnapshot(), snapshot_sha256:SHA, authored_references:null,
      });
    }
    vi.mocked(postWorldPlanAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    render(<Harness initial={surface} buildBridge={surface==='build'?retryBridge():undefined} />);
    fireEvent.click(await screen.findByRole("button", {name:"Open"}));
    const trace = await screen.findByText('Trace', {selector:'summary'});
    const debug = trace.closest('details')!;
    expect(debug).not.toHaveAttribute('open');
    fireEvent.click(trace);
    fireEvent.click(await screen.findByRole('tab', {name: 'Diagnostics'}));
    const failureText = await screen.findByText(surface === 'build'
      ? 'This reply stopped before it finished. Your saved source was not changed.'
      : surface === 'play' ? 'This reply stopped before it finished. No Run change was applied.'
      : 'This reply stopped before it finished. Your Plan was not changed.');
    const retry = await screen.findByRole("button", {name:surface === "build" ? "Retry" : "Retry question"});
    await waitFor(() => expect(retry).toBeEnabled());
    expect(retry.closest('.world-plan-agent-conversation__turn-status')).not.toContainElement(failureText);
    const hydratedDebug = failureText.closest('details')!;
    expect(hydratedDebug).toHaveAttribute('open');
    fireEvent.click(within(hydratedDebug).getByText('Trace', {exact:true}));
    const input=screen.getByLabelText("Message DungeonBuddy");
    if(otherDraft)fireEvent.change(input,{target:{value:"Keep my unsent draft"}});
    fireEvent.click(retry);fireEvent.click(retry);
    const post=surface==='build'?postWorldBuildAgentTurn:surface==='play'?postWorldPlayAgentTurn:postWorldPlanAgentTurn;
    await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
    const request=vi.mocked(post).mock.calls[0][0];
    expect(request.message).toBe(prior.user_text);expect(request.turn_id).not.toBe(prior.turn_id);
    if(surface==='build')expect((request as WorldBuildAgentTurnRequestV1).retry_of).toEqual({turn_id:'22222222-2222-4222-8222-000000000001',revision:4,question_only:true,answer_in_conversation:true});
    expect(input).toHaveValue(otherDraft?"Keep my unsent draft":"");
    const visibleQuestions = [...document.querySelectorAll('.world-plan-agent-conversation__message--user p')].filter(node => node.textContent === prior.user_text);
    expect(visibleQuestions).toHaveLength(1);
    expect(screen.queryByLabelText("Submitted message")).not.toBeInTheDocument();
    expect(screen.getByText("Retrying your question…")).toBeInTheDocument();
    fireEvent.change(input,{target:{value:"Keep my newer typing"}});
    expect(input).toHaveValue("Keep my newer typing");expect(retry).toBeDisabled();
    expect(screen.queryByLabelText("Turn surface")).not.toBeInTheDocument();
  });

  it.each(["plan","play","build"] as const)("keeps consecutive failed %s requests in one visible turn across remount",async surface=>{
    const base=turn(surface==='build'?'plan':surface,1,'');
    const rows=[1,2,3].map(sequence=>({...base,turn_id:`failed-${sequence}`,sequence,
      lifecycle_status:'interrupted' as const,provenance:{...base.provenance,surface_id:surface,
        primary_work:{...base.provenance.primary_work,object_id:surface==='build'?'source-one':base.provenance.primary_work.object_id}}}));
    const page=history(rows);
    if(surface==='build')page.turns=page.turns.map((row,index)=>({...row,retry_context:{...row.retry_context!,root_id:page.turns[0].turn_id,ordinal:index,
      predecessor_id:index?page.turns[index-1].turn_id:null,successor_id:index<2?page.turns[index+1].turn_id:null,
      eligible:index===2,reason:index===2?'ready':'retried'}}));
    if (surface !== 'build') {
      const correlated = page.turns.map(row=>({...row,idempotency_key:`11111111-1111-4111-8111-${String(row.sequence).padStart(12,'0')}`}));
      vi.mocked(getWorldAgentConversationHistory).mockImplementation(async (_world, options) => ({
        ...page, schema:'dmb_agent_conversation_history_v3',
        turns:options?.beforeSequence === undefined ? correlated : correlated.filter(row=>row.sequence===options.beforeSequence!-1),
      }));
      const view=render(<Harness initial={surface}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
      fireEvent.click(await screen.findByText('Trace',{selector:'summary'}));
      await waitFor(()=>expect(screen.getByText('Previous attempts · 2')).toBeInTheDocument());
      await waitFor(()=>expect(screen.getAllByRole('button',{name:'Retry question'})).toHaveLength(1));
      await waitFor(()=>expect([...document.querySelectorAll('.world-plan-agent-conversation__message--user p')].filter(node=>!node.closest('details:not([open])'))).toHaveLength(1));
      view.unmount();render(<Harness initial={surface}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
      fireEvent.click(await screen.findByText('Trace',{selector:'summary'}));
      await waitFor(()=>expect(screen.getByText('Previous attempts · 2')).toBeInTheDocument());
      await waitFor(()=>expect(screen.getAllByRole('button',{name:'Retry question'})).toHaveLength(1));
      await waitFor(()=>expect([...document.querySelectorAll('.world-plan-agent-conversation__message--user p')].filter(node=>!node.closest('details:not([open])'))).toHaveLength(1));
      return;
    }
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(page);
    const view=render(<Harness initial={surface}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await screen.findByRole('button',{name:'Retry'});
    expect(screen.getAllByText(base.user_text,{exact:true})).toHaveLength(1);
    expect(screen.queryByText(/Earlier conversation/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByText('Trace',{exact:true}));
    await waitFor(()=>expect(screen.getByText('Previous attempts · 2')).toBeInTheDocument());
    await waitFor(()=>expect(screen.getAllByRole('button',{name:'Retry'})).toHaveLength(1));
    view.unmount();render(<Harness initial={surface}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await screen.findByRole('button',{name:'Retry'});
    expect(screen.getAllByText(base.user_text,{exact:true})).toHaveLength(1);
  });

  it.each(['Retry','Continue with selection'])('keeps Build selection guidance optional after delayed terminal history via %s', async (choice) => {
    const initial = history();
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(initial);
    let reject!: (reason: Error) => void;
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise((_, fail) => { reject = fail; }));
    const bridge = retryBridge();
    const view = render(<Harness initial="build" buildBridge={bridge} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open', exact: true}));
    const input = await screen.findByLabelText('Message DungeonBuddy');
    fireEvent.change(input, {target: {value: 'Revise the existing map description.'}});
    fireEvent.click(screen.getByRole('button', {name: 'Send message'}));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request = vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
    const pendingKey = canonicalPendingKey(WORLD,request.turn_id);
    expect(localStorage.getItem(pendingKey)).not.toBeNull();

    let finishHistory!: (page: WorldAgentConversationHistoryResponse) => void;
    const delayedHistory = new Promise<WorldAgentConversationHistoryResponse>(resolve => { finishHistory = resolve; });
    vi.mocked(getWorldAgentConversationHistory).mockReturnValue(delayedHistory);
    const guidance = 'Buddy couldn’t identify the passage. Retry or describe which passage to revise.';
    await act(async () => reject(new LiveApiError(guidance, 409, {code: 'build_compose_target_unavailable'})));
    expect(await screen.findByText(guidance)).toBeVisible();

    const base = turn('plan', 1, '');
    const terminal = {
      ...base,
      turn_id: request.turn_id,
      idempotency_key: await expectedHistoryCorrelationKey(WORLD, request.turn_id),
      lifecycle_status: 'interrupted' as const,
      user_text: request.message,
      provenance: {
        ...base.provenance,
        surface_id: 'build',
        surface_instance_id: request.surface.instance_id,
        primary_work: {
          ...base.provenance.primary_work,
          kind: 'build' as const,
          object_id: request.primary_work.object_id,
          revision: String(request.primary_work.expected_revision),
          content_sha256: request.primary_work.expected_content_sha256,
        },
      },
      retry_context: {
        world_id: WORLD, conversation_id: initial.conversation_id!, turn_id: request.turn_id,
        revision: 4, root_id: request.turn_id, predecessor_id: null, successor_id: null,
        ordinal: 0, eligible: true, reason: 'ready' as const,
        author_interaction: 'select_passage' as const,
      },
    };
    const settled = {...initial, schema: "dmb_agent_conversation_history_v3" as const, turns: [terminal]};
    await act(async () => finishHistory(settled));
    await waitFor(() => expect(localStorage.getItem(pendingKey)).toBeNull());
    expect(screen.getByText(guidance)).toBeVisible();
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);

    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(settled);
    view.unmount();
    render(<Harness initial="build" buildBridge={bridge} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open', exact: true}));
    await openOriginalRequestOptions();
    const resume = await screen.findByRole('button', {name: 'Continue with selection'});
    expect(screen.getByText('To choose the passage yourself, select it on this page.')).toBeVisible();
    fireEvent.change(screen.getByLabelText('Message DungeonBuddy'), {target: {value: 'A newer composer draft'}});
    fireEvent.click(resume);
    expect(await screen.findByText('Select the passage on the page before continuing. Nothing was sent.')).toBeVisible();
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);

    const selected = insertionCapture();
    if (choice === 'Retry') {
      selected.contextualProse = true;
      vi.mocked(readDiscussionRetryInput).mockRejectedValue(new LiveApiError('Authoring needs its target',409,{code:'build_authoring_retry_required'}));
      const highlighted = insertionCapture();
      highlighted.basis.selection = {end: 13, text: 'Unsaved page'};
      vi.mocked(bridge.capture).mockResolvedValue(highlighted);
      fireEvent.click(screen.getByRole('button', {name: 'Retry', exact: true}));
      expect(await screen.findByText(/Clear the highlight to retry/)).toBeVisible();
      expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
    } else selected.basis.selection = {end: 13, text: 'Unsaved page'};
    selected.pageBodyOffer = {end: 17};
    selected.pageEndOffer = {end: 17};
    vi.mocked(bridge.capture).mockResolvedValue(selected);
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise(()=>{}));
    fireEvent.click(screen.getByRole('button',{name:choice,exact:true}));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(2));
    const resumed = vi.mocked(postWorldBuildAgentTurn).mock.calls[1][0];
    expect(resumed.message).toBe(request.message);
    expect(resumed.retry_of).toEqual({turn_id: request.turn_id, revision: 4});
    expect(resumed.build_write_capability?.boundary_editor_json).toBe(choice === 'Retry' ? selected.editorJson : undefined);
    expect(resumed.build_write_capability?.basis.selection).toEqual(selected.basis.selection);
    expect(resumed.build_write_capability?.page_body_offer).toBeUndefined();
    expect(resumed.build_write_capability?.page_end_offer).toBeUndefined();
    expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('A newer composer draft');
  });

  it('clears a refused Build retry without overwriting newer writing or dispatching again',async()=>{
    const base=turn('plan',1,''),terminal={...base,lifecycle_status:'interrupted' as const,
      provenance:{...base.provenance,surface_id:'build',primary_work:{...base.provenance.primary_work,object_id:'source-one'}}};
    setupExactBuildRetry(terminal, 'retained');
    let reject!:(reason:Error)=>void;vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise((_resolve,failed)=>{reject=failed;}));
    render(<Harness initial='build' buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await openOriginalRequestOptions();
    fireEvent.click(await screen.findByRole('button',{name:'Resume original request'}));await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Newer retry thought'}});
    await act(async()=>reject(new LiveApiError('This attempt already has a successor',409,{code:'build_retry_unavailable'})));
    const key=canonicalPendingKey(WORLD,vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0].turn_id);
    await waitFor(()=>expect(localStorage.getItem(key)).toBeNull());
    expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Newer retry thought');
    await waitFor(()=>expect(localStorage.getItem(key)).toBeNull());
    await waitFor(()=>expect(screen.getByRole('button',{name:'Send message'})).toBeEnabled());
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

  it('retains an exact pending Build retry across remount without losing newer composer text',async()=>{
    const base=turn('plan',1,''),terminal={...base,lifecycle_status:'interrupted' as const,
      provenance:{...base.provenance,surface_id:'build',primary_work:{...base.provenance.primary_work,object_id:'source-one'}}};
    setupExactBuildRetry(terminal, 'retained');
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    const view=render(<Harness initial='build' buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await openOriginalRequestOptions();
    fireEvent.click(await screen.findByRole('button',{name:'Resume original request'}));await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Newer retained retry note'}});
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0],key=canonicalPendingKey(WORLD,request.turn_id),bytes=window.localStorage.getItem(key);
    expect(JSON.parse(bytes!).request.retry_of).toEqual(request.retry_of);
    view.unmount();render(<Harness initial='build' buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    expect(screen.queryByText(/saved Play request is malformed/i)).not.toBeInTheDocument();
    expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Newer retained retry note');
    expect(window.localStorage.getItem(key)).toBe(bytes);expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

  it('keeps a successful explicit Build retry grouped after remount with no ancestor Retry',async()=>{
    const first=turn('plan',1,''),last=turn('plan',2,'Retry result');
    const cid='11111111-1111-4111-8111-111111111111',root='22222222-2222-4222-8222-000000000001',leaf='22222222-2222-4222-8222-000000000002';
    const rows=[first,last].map((row,i)=>({...row,turn_id:i?leaf:root,lifecycle_status:i?'completed' as const:'interrupted' as const,
      provenance:{...row.provenance,surface_id:'build',primary_work:{...row.provenance.primary_work,kind:'build',object_id:'source-one'}},
      retry_context:{world_id:WORLD,conversation_id:cid,turn_id:i?leaf:root,revision:4,root_id:root,ordinal:i,
        predecessor_id:i?root:null,successor_id:i?null:leaf,eligible:false,reason:i?'not_terminal' as const:'retried' as const}}));
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history(rows));
    const view=render(<Harness initial='build'/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await screen.findByText('Retry result');expect(screen.getAllByText(first.user_text,{exact:true})).toHaveLength(1);
    expect(screen.queryByRole('button',{name:'Retry'})).not.toBeInTheDocument();const priorAttempts=screen.getByText('Previous attempts · 1');
    expect(priorAttempts).not.toBeVisible();
    const debug=priorAttempts.closest('details.world-plan-agent-conversation__turn-details');
    expect(debug).not.toBeNull();expect(debug).not.toHaveAttribute('open');
    fireEvent.click(within(debug as HTMLElement).getByText('Trace',{exact:true}));
    expect(priorAttempts).toBeVisible();
    view.unmount();render(<Harness initial='build'/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await screen.findByText('Retry result');expect(screen.getAllByText(first.user_text,{exact:true})).toHaveLength(1);
    expect(screen.queryByRole('button',{name:'Retry'})).not.toBeInTheDocument();
  });

  it.each([false,true])("shows an exact Build retry placement failure while preserving its draft: %s",async otherDraft=>{
    const prior=turn('plan',1,'');const terminal={...prior,lifecycle_status:'interrupted' as const,
      provenance:{...prior.provenance,surface_id:'build',primary_work:{...prior.provenance.primary_work,object_id:'source-one'}}};
    setupExactBuildRetry(terminal, 'authoring');
    const bridge:BuildComposeBridge={captureContext:vi.fn(async()=>draftSnapshot()),capture:vi.fn(async()=>{throw new Error('Choose a page caret for this retry');}),insert:vi.fn()};
    render(<Harness initial="build" buildBridge={bridge}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await openOriginalRequestOptions();
    const retry=await screen.findByRole('button',{name:'Resume original request'});await waitFor(()=>expect(retry).toBeEnabled());
    const input=screen.getByLabelText('Message DungeonBuddy');if(otherDraft)fireEvent.change(input,{target:{value:'My other thought'}});
    fireEvent.click(retry);expect(await screen.findByText('Choose a page caret for this retry')).toHaveAttribute('role','alert');
    expect(input).toHaveValue(otherDraft?'My other thought':'');expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();expect(retry).toBeEnabled();
  });
  it('continues Build retry capture independently of newer conversation typing',async()=>{
    const prior=turn('plan',1,'');const terminal={...prior,lifecycle_status:'interrupted' as const,
      provenance:{...prior.provenance,surface_id:'build',primary_work:{...prior.provenance.primary_work,object_id:'source-one'}}};
    setupExactBuildRetry(terminal, 'authoring');
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    let finish!:(value:ReturnType<typeof insertionCapture>)=>void;
    const bridge:BuildComposeBridge={captureContext:vi.fn(async()=>draftSnapshot()),capture:vi.fn(()=>new Promise(resolve=>{finish=resolve;})),insert:vi.fn()};
    render(<Harness initial="build" buildBridge={bridge}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await openOriginalRequestOptions();
    const retry=await screen.findByRole('button',{name:'Resume original request'});await waitFor(()=>expect(retry).toBeEnabled());fireEvent.click(retry);
    await waitFor(()=>expect(bridge.capture).toHaveBeenCalledTimes(1));
    const input=screen.getByLabelText('Message DungeonBuddy');fireEvent.change(input,{target:{value:prior.user_text}});
    await act(async()=>finish(insertionCapture()));await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    expect(input).toHaveValue(prior.user_text);
  });

  it('reports a same-page revision change during retry preparation instead of silently returning',async()=>{
    const prior=turn('plan',1,'');const terminal={...prior,lifecycle_status:'interrupted' as const,
      provenance:{...prior.provenance,surface_id:'build',primary_work:{...prior.provenance.primary_work,object_id:'source-one'}}};
    setupExactBuildRetry(terminal, 'authoring');
    let finish!:(value:ReturnType<typeof insertionCapture>)=>void;
    const bridge:BuildComposeBridge={captureContext:vi.fn(async()=>draftSnapshot()),capture:vi.fn(()=>new Promise(resolve=>{finish=resolve;})),insert:vi.fn()};
    const view=render(<Harness initial="build" buildBridge={bridge}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await openOriginalRequestOptions();
    const retry=await screen.findByRole('button',{name:'Resume original request'});await waitFor(()=>expect(retry).toBeEnabled());
    fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Keep my next thought'}});
    fireEvent.click(retry);await waitFor(()=>expect(bridge.capture).toHaveBeenCalledTimes(1));
    view.rerender(<Harness initial="build" buildBridge={bridge} buildSourceRevision={3}/>);
    await act(async()=>finish(insertionCapture()));
    expect(await screen.findByText('The page or conversation changed while preparing this retry. Nothing was sent. Retry again to use the current page.')).toHaveAttribute('role','alert');
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Keep my next thought');
    vi.mocked(bridge.captureContext).mockResolvedValue({...draftSnapshot(),registry_revision:3});
    vi.mocked(bridge.capture).mockResolvedValue({...insertionCapture(),basis:{...insertionCapture().basis,registry_revision:3}});
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise(()=>{}));
    await openOriginalRequestOptions();
    fireEvent.click(await screen.findByRole('button',{name:'Resume original request'}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0].primary_work.expected_revision).toBe(3);
    expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Keep my next thought');
  });

  it.each(['page','world'] as const)('retires retry preparation after foreign %s navigation without posting or showing an old error',async change=>{
    const prior=turn('plan',1,'');const terminal={...prior,lifecycle_status:'interrupted' as const,
      provenance:{...prior.provenance,surface_id:'build',primary_work:{...prior.provenance.primary_work,object_id:'source-one'}}};
    setupExactBuildRetry(terminal, 'authoring');
    let finish!:(value:ReturnType<typeof insertionCapture>)=>void;
    const bridge:BuildComposeBridge={captureContext:vi.fn(async()=>draftSnapshot()),capture:vi.fn(()=>new Promise(resolve=>{finish=resolve;})),insert:vi.fn()};
    const view=render(<Harness initial="build" buildBridge={bridge}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await openOriginalRequestOptions();
    const retry=await screen.findByRole('button',{name:'Resume original request'});await waitFor(()=>expect(retry).toBeEnabled());fireEvent.click(retry);
    await waitFor(()=>expect(bridge.capture).toHaveBeenCalledTimes(1));
    if(change==='page')view.rerender(<Harness initial="build" buildBridge={bridge} buildSourceId="foreign-page"/>);
    else fireEvent.click(screen.getByRole('button',{name:'Switch World'}));
    await act(async()=>finish(insertionCapture()));
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();expect(screen.queryByText('The page or conversation changed while preparing this retry. Nothing was sent. Retry again to use the current page.')).not.toBeInTheDocument();
  });

  it.each(["failed", "interrupted"] as const)("labels a historical Build %s with its saved source while viewing Plan", async lifecycle => {
    const historical = { ...turn("plan", 1, ""), lifecycle_status: lifecycle,
      provenance: { ...turn("plan", 1, "").provenance, surface_id: "build", surface_instance_id: "build-instance",
        primary_work: { resolution: "resolved" as const, kind: "build", object_id: "source-one", revision: "2",
          content_sha256: SHA, object_revision: null, work_revision_id: null, revision_n: null } } };
    const saved = history([historical]);
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...saved, schema:'dmb_agent_conversation_history_v3',
      turns:saved.turns.map(row=>({...row,idempotency_key:'11111111-1111-4111-8111-000000000001'}))});
    render(<Harness initial="plan" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    fireEvent.click(await screen.findByText('Trace',{selector:'summary'}));
    await screen.findByText(lifecycle === "failed"
      ? "Buddy couldn’t finish this reply. Your saved source was not changed."
      : "This reply stopped before it finished. Your saved source was not changed.");
    expect(screen.queryByLabelText("Turn surface")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name: "Retry question"})).not.toBeInTheDocument();
    expect(screen.queryByText(/Your Plan was not changed/)).not.toBeInTheDocument();
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it.each([false, true])("opens a pinned Build Graph passage and rejects foreign source context: %s", async foreign => {
    vi.mocked(getNativeGraphObjects).mockRejectedValue(new Error("Catalog outside this test"));
    const context = await buildGraphContext();
    const base = turn("plan", 1, "The western gate is watched.");
    const source = context.receipt.source_basis;
    const authority = context.receipt.graph_authority;
    const ref = (kind: string, object_id: string, revision: string) => ({ resolution: "resolved" as const,
      kind, object_id, revision, content_sha256: null, object_revision: null, work_revision_id: null, revision_n: null });
    const historical = { ...base, turn_id: "22222222-2222-4222-8222-222222222222",
      idempotency_key: "11111111-1111-4111-8111-000000000001", knowledge_context: context,
      provenance: { ...base.provenance, surface_id: "build", surface_instance_id: "build-instance",
        primary_work: { ...ref("build", "source-one", "2"), content_sha256: SHA }, supporting_work: [
          ref("dmb_build_source_visibility_v1", source.visibility, "1"),
          ref("dmb_build_graph_binding_v1", authority.native_world_id, String(authority.binding_version)),
          ref("world_graph_revision", authority.native_world_id, authority.graph_revision),
        ] } };
    if (foreign) context.receipt.source_basis.document_id = "another-source";
    const { knowledge_context: _details, ...summary } = historical;
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async (_world, options) => ({
      ...history(), schema: "dmb_agent_conversation_history_v3",
      turns: [options?.limit === 1 ? historical : summary],
    }));
    vi.mocked(postWorldGraphSourceAnchorRead).mockResolvedValue({
      schema: "dmb_world_graph_source_anchor_read_v1", outcome: "enough", anchorId: "anchor-one",
      evidenceRefId: "evidence-internal-test", sourceArtifactId: "artifact-one", sourceRevisionId: "source-rev-one",
      content: "The saved source describes the guards at the western gate.", truncated: false,
      snapshot: { worldId: authority.native_world_id, campaignId: "", revisionId: authority.graph_revision,
        scopeMode: "world", admissibility: "gm", focus: {kind: "none", sessionId: null, campaignId: null} },
    } as Awaited<ReturnType<typeof postWorldGraphSourceAnchorRead>>);
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", {name: "Open"}));
    const details = await screen.findByText("Trace", { selector: "summary" });
    fireEvent.click(details);
    if (foreign) {
      await screen.findByText(/invalid Graph-context receipt/);
      expect(screen.queryByRole("button", {name: "Open evidence"})).not.toBeInTheDocument();
    } else {
      await screen.findAllByText("The western gate is watched.");
      fireEvent.click(await screen.findByText(/1 claim · 1 cited Graph reference/));
      fireEvent.click(await screen.findByRole("button", {name: "Open evidence"}));
      await screen.findByText("The saved source describes the guards at the western gate.");
      expect(postWorldGraphSourceAnchorRead).toHaveBeenCalledWith(expect.objectContaining({
        worldId: authority.native_world_id, revisionPin: authority.graph_revision, anchorId: "anchor-one",
      }), expect.objectContaining({ worldId: WORLD, turnId: historical.turn_id }));
    }
  });

  it("times preparation during Build editor capture before dispatch", async () => {
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history());
    const bridge = retryBridge();
    vi.mocked(bridge.captureContext).mockReturnValue(new Promise<never>(() => {}));
    render(<Harness initial="build" buildBridge={bridge} />);
    fireEvent.click(await screen.findByRole("button", {name: "Open", exact: true}));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {target: {value: "Read this page."}});
    fireEvent.click(screen.getByRole("button", {name: "Send message"}));
    await screen.findByText("Getting things ready…");
    expect(bridge.captureContext).toHaveBeenCalled();
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    expect(performance.getEntriesByName("buddy-reply:build:preparation-shown")).toHaveLength(1);
    expect(performance.getEntriesByName("buddy-reply:build:preparation-ended")).toHaveLength(0);
  });

  it("waits for admission instead of polling the client request UUID", async()=>{
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history());
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise(()=>{}));
    render(<Harness initial="build"/>);
    fireEvent.click(await screen.findByRole("button",{name:"Open"}));
    await waitFor(()=>expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"),{target:{value:"Ask me questions before writing."}});
    fireEvent.click(screen.getByRole("button",{name:"Send message"}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
    expect(getWorldAgentTurnContextTrace).not.toHaveBeenCalledWith(WORLD,request.turn_id,expect.any(AbortSignal));
    expect(screen.getByText("Getting things ready…")).toBeInTheDocument();
    expect(performance.getEntriesByName("buddy-reply:build:preparation-shown")).toHaveLength(1);
    expect(performance.getEntriesByName("buddy-reply:build:preparation-ended")).toHaveLength(0);
  });

  it.each(['stream','matching','foreign-message','foreign-source','ambiguous','same-id-foreign-message','same-id-foreign-source'])('binds live Build activity only to admitted correlation: %s',async variant=>{
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history());
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise(()=>{}));
    render(<Harness initial="build"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await waitFor(()=>expect(screen.getByLabelText('Message DungeonBuddy')).toBeEnabled());
    fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Read the named saved page.'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
    const base=turn('plan',1,''),durable='44444444-4444-4444-8444-444444444444';
    const row={...base,turn_id:variant.startsWith('same-id-')?request.turn_id:durable,lifecycle_status:'running' as const,assistant_text:null,
      user_text:variant.endsWith('foreign-message')?'Another question':request.message,
      idempotency_key:await expectedHistoryCorrelationKey(WORLD,request.turn_id),
      provenance:{...base.provenance,surface_id:'build',surface_instance_id:'build-instance',
        primary_work:{...base.provenance.primary_work,kind:'build',object_id:variant.endsWith('foreign-source')?'another-source':request.primary_work.object_id}}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),schema:'dmb_agent_conversation_history_v3',
      turns:variant==='ambiguous'?[row,{...row,turn_id:'55555555-5555-4555-8555-555555555555',sequence:2}]:[row]});
    if (variant === 'stream') {
      vi.mocked(readActiveConversationMessages).mockClear();
      const reply = vi.mocked(postWorldBuildAgentTurn).mock.calls[0][2]!;
      await act(async () => reply({kind: 'activity_available', claim: {
        surface: 'build', document_id: request.primary_work.object_id, conversation_id: history().conversation_id!,
        idempotency_key: row.idempotency_key, turn_id: durable,
      }}));
      await act(async () => reply({kind: 'context_ready'}));
      await waitFor(() => expect(getWorldAgentTurnContextTrace).toHaveBeenCalledWith(WORLD,durable,expect.any(AbortSignal)));
      expect(readActiveConversationMessages).not.toHaveBeenCalled();
      expect(screen.queryByText('Getting things ready…')).toBeNull();
      fireEvent.click(screen.getByRole('button',{name:'Switch surface'}));
      await screen.findByText('Saved Plan');
      expect(screen.queryByText('Getting the notes together…')).toBeNull();
      return;
    }
    act(() => vi.mocked(postWorldBuildAgentTurn).mock.calls[0][2]!({kind: "context_ready"}));
    await waitFor(()=>expect(document.querySelector('article[data-sequence="1"]')).toBeInTheDocument(),{timeout:4500});
    if(variant==='matching')await waitFor(()=>expect(getWorldAgentTurnContextTrace).toHaveBeenCalledWith(WORLD,durable,expect.any(AbortSignal)));
    else expect(getWorldAgentTurnContextTrace).not.toHaveBeenCalledWith(WORLD,row.turn_id,expect.any(AbortSignal));
    expect(getWorldAgentTurnContextTrace).not.toHaveBeenCalledWith(WORLD,request.turn_id,expect.any(AbortSignal));
    expect(performance.getEntriesByName("buddy-reply:build:preparation-ended")).toHaveLength(variant === "matching" ? 1 : 0);
    expect(getWorldAgentConversationHistory).not.toHaveBeenCalledWith(WORLD, expect.objectContaining({limit:1}));
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

  it.each(['discuss','prepare_insertion'] as const)('continues %s with its exact capture capability and newer composer text',async(kind)=>{
    const base=turn('plan',1,'1. Discuss the shop owner.\n2. Prepare the shop description.');
    const row={...base,provenance:{...base.provenance,surface_id:'build',surface_instance_id:'build-instance',primary_work:{...base.provenance.primary_work,kind:'build',object_id:'source-one'}}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),schema:'dmb_agent_conversation_history_v3',turns:[{...row,idempotency_key:'11111111-1111-4111-8111-000000000001'}]});
    const stepId='11111111-1111-4111-8111-111111111111',clientId='22222222-2222-4222-8222-222222222222';
    const p={schema:'dmb_reviewed_work_plan_v3' as const,objective:'Discuss the chosen owner.',root_references:[],world_id:WORLD,conversation_id:history().conversation_id!,source_turn_id:row.turn_id,source_answer_sha256:SHA,document_id:'source-one',revision:1,
      steps:[{step_id:stepId,text:'Discuss the shop owner.',selected:true,kind,references:[]}],dispatches:[],execution:[]};
    const frozen=authoredReferences([authoredRef('reviewed-box')]);
    writeComposerReferences(sessionStorage,WORLD,'source-one',null,[authoredRef('newer-box')]);
    const dispatch={...(kind==='discuss'?{schema:'dmb_work_plan_dispatch_v3' as const,scope:{schema:'dmb_reviewed_discussion_scope_v1' as const,task:{step_id:stepId,kind:'discuss' as const,text:'Discuss the shop owner.'},objective_context:p.objective,sibling_context:[]}}:{schema:'dmb_work_plan_dispatch_v2' as const}),authored_references:frozen,command_id:stepId,step_id:stepId,client_thread_id:stepId,client_turn_id:clientId,message:'Continue exactly this reviewed discussion step.'};
    vi.mocked(getWorkPlan).mockResolvedValue(p);
    vi.mocked(continueWorkPlan).mockResolvedValue({plan:{...p,revision:2,dispatches:[dispatch],execution:[{command_id:stepId,step_id:stepId,status:'awaiting_dispatch',turn_id:null,attempt:null,result:null}]},dispatch,reference:{conversation_id:p.conversation_id,source_turn_id:p.source_turn_id,command_id:dispatch.command_id}});
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise(()=>{}));
    const bridge={captureContext:vi.fn(async()=>draftSnapshot()),capture:vi.fn(async()=>{if(kind==='discuss')throw new Error('A plan NodeSelection cannot be an insertion target');return insertionCapture();}),insert:vi.fn()};
    render(<Harness initial='build' buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    fireEvent.change(await screen.findByLabelText('Message DungeonBuddy'),{target:{value:'My newer unsent author note'}});
    fireEvent.click(await screen.findByText('Trace',{selector:'summary'}));
    fireEvent.click(await screen.findByRole('button',{name:'Review plan'}));
    await screen.findByLabelText('Saved step 1');
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button',{name:'Continue step'}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0]).toMatchObject({turn_id:clientId,client_thread_id:stepId,message:dispatch.message,reviewed_step:{conversation_id:p.conversation_id,source_turn_id:p.source_turn_id,command_id:dispatch.command_id}});
    expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0].build_draft_context?.conversation_id).toBe(p.conversation_id);
    expect(bridge.captureContext).toHaveBeenCalledTimes(1);
    if(kind==='discuss'){expect(bridge.capture).not.toHaveBeenCalled();expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0].build_write_capability).toBeUndefined();}
    else{expect(bridge.capture).toHaveBeenCalledTimes(1);expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0].build_write_capability).toBeDefined();}
    expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0]).not.toHaveProperty('reviewedKind');
    expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('My newer unsent author note');
    expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0].build_authored_references).toEqual(frozen);
    expect(readComposerReferences(sessionStorage,WORLD,'source-one').references[0].node_id).toBe('newer-box');
  });

  it('keeps failed author-bound steps on their saved-plan retry owner',async()=>{
    const context=await buildGraphContext();
    context.receipt.assembled_input.assembler_version='reviewed_author_admission_v1';
    const {context_receipt_sha256:_oldHash,...receiptBody}=context.receipt;
    context.receipt.context_receipt_sha256=await sha256Hex(canonicalJson(receiptBody));
    const base=turn('plan',1,'Continue my reviewed insertion.');
    const authority=context.receipt.graph_authority;
    const support=(kind:string,object_id:string,revision:string)=>({...base.provenance.primary_work,kind,object_id,revision,content_sha256:null,object_revision:null});
    const row={...base,assistant_text:null,lifecycle_status:'failed' as const,
      knowledge_context:{...context,completion:null,source_open_targets:[],evidence_anchor_statuses:[],related_recap_context_statuses:[],execution:null},provenance:{...base.provenance,surface_id:'build',surface_instance_id:'build-instance',supporting_work:[support('dmb_build_source_visibility_v1','internal','1'),support('dmb_build_graph_binding_v1',authority.native_world_id,String(authority.binding_version)),support('world_graph_revision',authority.native_world_id,authority.graph_revision)],
        primary_work:{...base.provenance.primary_work,kind:'build',object_id:'source-one',revision:'2',content_sha256:SHA,object_revision:null}}};
    const id='22222222-2222-4222-8222-000000000001', cid=history().conversation_id!;
    const reviewed={...row,turn_id:id,idempotency_key:'11111111-1111-4111-8111-000000000001',
      retry_context:{world_id:WORLD,conversation_id:cid,turn_id:id,revision:4,root_id:id,
        predecessor_id:null,successor_id:null,ordinal:0,eligible:false,reason:'reviewed_step' as const}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),schema:'dmb_agent_conversation_history_v3',turns:[reviewed]});
    render(<Harness initial='build'/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    fireEvent.click(await screen.findByRole('button',{name:'Retry'}));
    expect(await screen.findByText(/Retry is unavailable for this reply/)).toBeVisible();
    expect(screen.queryByRole("button", {name:"Retry", exact:true})).not.toBeInTheDocument();
    expect(screen.queryByText("Original request options")).not.toBeInTheDocument();
    expect(vi.mocked(getWorldAgentConversationHistory).mock.calls.some(([, options]) =>
      options?.limit === 1 && options.beforeSequence === reviewed.sequence + 1 && options.includeTurnCorrelation)).toBe(true);
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    expect(readDiscussionRetryInput).not.toHaveBeenCalled();
  });

  it('retires a reserved plan continuation across a source round trip',async()=>{
    const base=turn('plan',1,'1. Discuss the shop owner.\n2. Prepare the shop description.');
    const row={...base,provenance:{...base.provenance,surface_id:'build',surface_instance_id:'build-instance',primary_work:{...base.provenance.primary_work,kind:'build',object_id:'source-one'}}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),schema:'dmb_agent_conversation_history_v3',turns:[{...row,idempotency_key:'11111111-1111-4111-8111-000000000001'}]});
    const stepId='11111111-1111-4111-8111-111111111111',clientId='22222222-2222-4222-8222-222222222222';
    const p={schema:'dmb_reviewed_work_plan_v2' as const,objective:'Discuss the shop owner.',world_id:WORLD,conversation_id:history().conversation_id!,source_turn_id:row.turn_id,source_answer_sha256:SHA,document_id:'source-one',revision:1,
      steps:[{step_id:stepId,text:'Discuss the shop owner.',selected:true,kind:'discuss' as const}],dispatches:[],execution:[]};
    const dispatch={command_id:stepId,step_id:stepId,client_thread_id:stepId,client_turn_id:clientId,message:'Continue exactly this reviewed discussion step.'};
    vi.mocked(getWorkPlan).mockResolvedValue(p);
    let resolve!:(value:Awaited<ReturnType<typeof continueWorkPlan>>)=>void;vi.mocked(continueWorkPlan).mockReturnValue(new Promise(r=>{resolve=r}));
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise(()=>{}));
    const view=render(<Harness initial='build'/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    fireEvent.change(await screen.findByLabelText('Message DungeonBuddy'),{target:{value:'My newer unsent author note'}});
    fireEvent.click(await screen.findByText('Trace',{selector:'summary'}));
    fireEvent.click(await screen.findByRole('button',{name:'Review plan'}));
    await screen.findByLabelText('Saved step 1');
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button',{name:'Continue step'}));
    await waitFor(()=>expect(continueWorkPlan).toHaveBeenCalledTimes(1));
    view.rerender(<Harness initial='build' buildSourceId='other-source'/>);
    await act(async()=>{});
    view.rerender(<Harness initial='build' buildSourceId='source-one'/>);
    await act(async()=>{resolve({plan:{...p,revision:2,dispatches:[dispatch],execution:[{command_id:stepId,step_id:stepId,status:'awaiting_dispatch',turn_id:null,attempt:null,result:null}]},dispatch,reference:{conversation_id:p.conversation_id,source_turn_id:p.source_turn_id,command_id:dispatch.command_id}});});
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it('negative retrieval Build inline question answer and send witness', async()=>{
    const base=turn('plan',1,'');
    const question={...base,turn_id:'22222222-2222-4222-8222-000000000001',
      user_text:'Ask which shop I want to develop.',
      provenance:{...base.provenance,surface_id:'build' as const,surface_instance_id:'build-instance',
        primary_work:{...base.provenance.primary_work,kind:'build',object_id:'source-one',revision:'2',content_sha256:SHA}}};
    const read = vi.mocked(readActiveConversationMessages).getMockImplementation()!;
    vi.mocked(readActiveConversationMessages).mockImplementation(async (...args)=>{
      const page=await read(...args);
      return {...page,messages:page.messages.map(m=>m.turn_id!==question.turn_id?m:{...m,
        reply_object:{kind:'questions' as const,questions:[{text:'Which shop should we develop?'}],
          source:{world_id:WORLD,conversation_id:page.conversation_id!,turn_id:m.turn_id,
            document_id:'source-one',surface_id:'build' as const}}})};
    });
    onTestFinished(()=>vi.mocked(readActiveConversationMessages).mockImplementation(read));
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([question]));
    const bridge=retryBridge();
    const open=async()=>{
      const view=render(<Harness initial="build" buildBridge={bridge}/>);
      fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
      expect(await screen.findByLabelText('Question 1')).toHaveValue('Which shop should we develop?');
      return view;
    };
    const first=await open();
    fireEvent.change(screen.getByLabelText('Answer 1'),{target:{value:'The harbour shop.'}});
    first.unmount();
    const second=await open();
    expect(screen.getByLabelText('Answer 1')).toHaveValue('The harbour shop.');
    const reply='The harbour shop is ready for review.';
    vi.mocked(postWorldBuildAgentTurn).mockImplementationOnce(async request=>{
      const saved={...question,sequence:2,turn_id:request.turn_id,user_text:request.message,assistant_text:reply,
        idempotency_key:await expectedHistoryCorrelationKey(WORLD,request.turn_id)};
      vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([question,saved]));
      throw new TypeError('Lost HTTP response after completion');
    });
    fireEvent.click(screen.getByRole('button',{name:'Send answer'}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0]).toMatchObject({
      surface:{surface_id:'build'},message:'The harbour shop.',
      clarification_choice:{turn_id:question.turn_id,pointer_revision:1,answers:['The harbour shop.']},
    });
    await screen.findByText(reply);
    second.unmount();
    await open();
    expect(await screen.findByText('The harbour shop.',{selector:'article[data-turn-id] p'})).toBeVisible();
    expect(screen.getByText(reply)).toBeVisible();
    expect(screen.getByLabelText('Answer 1')).toBeDisabled();
    expect(screen.queryByText(/Retry this saved request/)).toBeNull();
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
    expect(bridge.insert).not.toHaveBeenCalled();
  });

  it.each(['empty', 'intro', 'superseded', 'other page'])('restores saved Build questions without opening details (%s)', async state => {
    const base = turn('plan', 1, state === 'intro' ? 'Before writing.' : '');
    const row = {...base, turn_id:"22222222-2222-4222-8222-000000000001", provenance: {...base.provenance, surface_id: 'build' as const,
      primary_work: {...base.provenance.primary_work, kind: 'build', object_id: state === 'other page' ? 'source-two' : 'source-one'}}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history(
      state === 'superseded' ? [row, turn('plan', 2, 'Later answer')] : [row]));
    const read = vi.mocked(readActiveConversationMessages).getMockImplementation()!;
    vi.mocked(readActiveConversationMessages).mockImplementationOnce(async (...args) => {
      const page = await read(...args);
      return {...page, messages: page.messages.map(message => message.turn_id !== row.turn_id ? message : {
        ...message, reply_object: {kind: 'questions' as const, questions: [{text:'What tone?'}, {text:'Which conflict?'}],
          source: {world_id: WORLD, conversation_id: page.conversation_id!, turn_id: row.turn_id,
            document_id: row.provenance.primary_work.object_id, surface_id:'build' as const}},
      })};
    });
    render(<Harness initial="build" buildBridge={retryBridge()} />);
    fireEvent.click(await screen.findByRole('button', {name:'Open', exact:true}));
    expect(await screen.findByLabelText('Question 1')).toHaveValue('What tone?');
    expect(screen.getByLabelText('Question 2')).toHaveValue('Which conflict?');
    expect(screen.queryByText(/find an answer in the sources|Open Details to inspect/)).toBeNull();
    if (state === 'intro') expect(screen.getByText('Before writing.')).toBeVisible();
    for (const field of ['Answer 1', 'Answer 2']) {
      if (state === 'superseded' || state === 'other page') expect(screen.getByLabelText(field)).toBeDisabled();
      else expect(screen.getByLabelText(field)).toBeEnabled();
    }
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    if (state === 'empty' || state === 'intro') {
      const composer = screen.getByLabelText('Message DungeonBuddy');
      fireEvent.change(composer,{target:{value:'Unrelated work'}});
      expect(screen.getByLabelText('Question 1')).toHaveAttribute('readonly');
      if (state === 'intro') fireEvent.change(screen.getByLabelText('Answer 1'),{target:{value:'Comic\n2. Warm'}});
      fireEvent.change(screen.getByLabelText('Answer 2'),{target:{value:'The lantern'}});
      const send = screen.getByRole('button',{name:'Send answers'});
      vi.mocked(postWorldBuildAgentTurn).mockImplementationOnce(()=>new Promise(()=>{}));
      fireEvent.click(send);
      fireEvent.click(send);
      await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
      expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0]).toMatchObject({
        message:state === 'intro' ? '1. Comic\n   2. Warm\n2. The lantern' : '2. The lantern',
        clarification_choice:{turn_id:row.turn_id,pointer_revision:1,answers:[state === 'intro' ? 'Comic\n2. Warm' : null,'The lantern']},
      });
      expect(composer).toHaveValue('Unrelated work');
    }
  });

  it.each(['active', 'superseded', 'rejected', 'contextual', 'command', 'lost', 'malformed'] as const)('grounds a saved clarification choice in its original Build turn (%s)', async state => {
    const superseded = state === 'superseded';
    const rejected = state === 'rejected';
    const rejection = new LiveApiError('This question is no longer the latest reply.', 409, {code:'build_choice_unavailable'});
    const continuations = state === 'command'
      ? ['Create a person named Witness and connect it to Tower as located in.', 'Check the draft.']
      : state === 'contextual' ? ['Verify the name in the played recap and prepare a proposed rename for review.', 'Check the draft.'] : undefined;
    const context = await buildGraphContext();
    const authority = context.receipt.graph_authority;
    const reference = (kind: string, object_id: string, revision: string) => ({
      resolution: 'resolved' as const, kind, object_id, revision, content_sha256: null,
      object_revision: null, work_revision_id: null, revision_n: null,
    });
    const base = turn('plan', 1, 'I can check either record.');
    const row = {
      ...base, turn_id: "22222222-2222-4222-8222-000000000001",
      user_text: 'Check what the Exchange called itself.',
      provenance: {...base.provenance, surface_id:'build', surface_instance_id:'build-instance',
        primary_work: {...reference('build','source-one','2'),content_sha256:SHA},
        supporting_work: [reference('dmb_build_source_visibility_v1','internal','1'),
          reference('dmb_build_graph_binding_v1',authority.native_world_id,String(authority.binding_version)),
          reference('world_graph_revision',authority.native_world_id,authority.graph_revision)]},
      knowledge_context: {...context, execution:null, delivery_replay:true,
        source_open_targets:[], evidence_anchor_statuses:[], related_recap_context_statuses:[],
        completion: {schema:'dmb_build_intentional_response_completion_v1' as const,
          context_receipt_sha256:context.receipt.context_receipt_sha256, answer_basis:'conversation' as const,
          answer_context_status:'discussion' as const,
          answer_segments:[{kind:'connective' as const,text:base.assistant_text}], citation_map:null, source_citations:[],
          collaboration:{kind:'questions' as const,questions:[{
            text:'Which record should I use?',options:['The played recap ','The draft'],
          }]}}},
    };
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({
      ...history(), schema:'dmb_agent_conversation_history_v3',
      turns:[row,...(superseded ? [turn('plan',2,'The thread has moved on.')] : [])]
        .map((item,index)=>({...item,idempotency_key:`11111111-1111-4111-8111-00000000000${index+1}`})),
    });
    const readMessages = vi.mocked(readActiveConversationMessages).getMockImplementation()!;
    vi.mocked(readActiveConversationMessages).mockImplementationOnce(async (...args) => {
      const page = await readMessages(...args);
      return {...page,messages:page.messages.map(message => message.turn_id !== row.turn_id ? message : {
        ...message, reply_object:{...row.knowledge_context.completion.collaboration, ...(continuations ? {continuations} : {}),
          source:{world_id:WORLD,conversation_id:page.conversation_id!,turn_id:row.turn_id,
            document_id:'source-one',surface_id:'build' as const}},
      })};
    });
    const bridge = retryBridge();
    const captured = insertionCapture();
    vi.mocked(bridge.capture).mockResolvedValue({
      ...captured, basis: {...captured.basis, selection: {end: 4, text: "site"}},
    });
    const pending = state === 'lost' || state === 'malformed';
    if (pending) vi.mocked(postWorldBuildAgentTurn).mockImplementationOnce(()=>new Promise(()=>{}));
    const view = render(<Harness initial="build" buildBridge={bridge} />);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const option = await screen.findByRole('button',{name:'The played recap'});
    const composer = screen.getByLabelText('Message DungeonBuddy');
    if (continuations) {
      expect(screen.getByText(continuations[0], {exact:true})).toBeVisible();
      expect(option).toHaveAccessibleDescription(continuations[0]);
      expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    }
    if (superseded) {
      expect(option).toBeDisabled();
      expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    } else {
      if (rejected) vi.mocked(postWorldBuildAgentTurn).mockRejectedValueOnce(rejection);
      expect(option).toBeEnabled();
      fireEvent.click(option);
      fireEvent.click(option);
      await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
      expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0]).toMatchObject({
        build_write_capability: expect.objectContaining({basis: expect.any(Object)}),
        clarification_choice: {turn_id: row.turn_id, pointer_revision: 1, option_index: 0},
        graph_request: {mode:'world'},
        message: continuations?.[0] ?? 'The played recap ',
      });
      if (pending) {
        const request = vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
        const key = canonicalPendingKey(WORLD, request.turn_id);
        const saved = JSON.parse(localStorage.getItem(key)!);
        expect(saved.request.clarification_choice).toEqual(request.clarification_choice);
        if (state === 'malformed') saved.request.clarification_choice.option_index = 5;
        const bytes = JSON.stringify(saved);
        view.unmount();
        localStorage.setItem(key, bytes);
        render(<Harness initial="build" buildBridge={bridge} />);
        fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
        if (state === 'malformed') await screen.findByText(/saved Play request is malformed/i);
        else expect(screen.queryByText(/saved Play request is malformed/i)).toBeNull();
        const storedKey = state === 'malformed' ? key : `${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
        await waitFor(()=>expect(localStorage.getItem(storedKey)).toBe(bytes));
        expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
        return;
      }
      if (rejected) {
        await screen.findByText(rejection.message);
        const request = vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
        expect(localStorage.getItem(canonicalPendingKey(WORLD, request.turn_id))).toBeNull();
        fireEvent.change(composer, {target: {value: 'A new independent question'}});
        expect(screen.getByRole('button', {name:'Send message'})).toBeEnabled();
      }
    }
    if (!rejected) expect(composer).toHaveValue('');
    expect(bridge.insert).not.toHaveBeenCalled();
  });

  it.each([true, false])('recovers a rejected ordinary contextual query (response received %s)', async confirmed => {
    const prompt = 'Which source should Buddy check, and what should it verify? No sources were searched.';
    const original = vi.mocked(readActiveConversationMessages).getMockImplementation()!;
    const bridge = retryBridge();
    vi.mocked(postWorldBuildAgentTurn).mockImplementationOnce(async request => {
      const rejectedTurn = turn('plan', 1, '');
      const interrupted = history([{
        ...rejectedTurn, turn_id: request.turn_id, lifecycle_status: 'interrupted',
        user_text: request.message, assistant_text: null,
        provenance:{...rejectedTurn.provenance, surface_id:'build',
          primary_work:{...rejectedTurn.provenance.primary_work, kind:'build', object_id:'source-one',
            revision:String(request.primary_work.expected_revision),content_sha256:request.primary_work.expected_content_sha256}},
      }]);
      const saved = interrupted.turns[0];
      vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({
        ...interrupted, schema:'dmb_agent_conversation_history_v3', turns:[{
          ...saved, turn_id:request.turn_id, idempotency_key:'11111111-1111-4111-8111-000000000001',
          retry_context:{...saved.retry_context!, turn_id:request.turn_id, root_id:request.turn_id,
            author_interaction:'clarify_query'},
        }],
      });
      vi.mocked(readActiveConversationMessages).mockImplementation(async (...args) => {
        const page = await original(...args);
        return {...page, messages:page.messages.map(row => row.turn_id === request.turn_id
          ? {...row, author_interaction:'clarify_query' as const} : row)};
      });
      if (confirmed) throw new LiveApiError(prompt, 409, {code:'build_contextual_query_uncertain'});
      throw new TypeError('The terminal response was lost');
    });
    onTestFinished(() => vi.mocked(readActiveConversationMessages).mockImplementation(original));
    const view = render(<Harness initial="build" buildBridge={bridge} />);
    fireEvent.click(await screen.findByRole('button', {name:'Open', exact:true}));
    const composer = await screen.findByRole('textbox', {name:'Message DungeonBuddy'});
    fireEvent.change(composer, {target:{value:'Check again'}});
    fireEvent.click(screen.getByRole('button', {name:'Send message'}));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const sent = vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
    expect(sent.clarification_choice).toBeUndefined();
    await waitFor(() => expect(screen.getAllByText(prompt).length).toBeGreaterThan(0));
    await waitFor(() => expect(localStorage.getItem(canonicalPendingKey(WORLD,sent.turn_id))).toBeNull());
    view.unmount();
    render(<Harness initial="build" buildBridge={bridge} />);
    fireEvent.click(await screen.findByRole('button', {name:'Open', exact:true}));
    await waitFor(() => expect(screen.getByText(prompt)).toBeVisible());
    expect(screen.queryByRole('button', {name:'Retry', exact:true})).toBeNull();
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${sent.turn_id}`)).toBeNull();
    fireEvent.change(screen.getByRole('textbox', {name:'Message DungeonBuddy'}), {target:{value:'Check Session 6 only.'}});
    expect(screen.getByRole('button', {name:'Send message'})).toBeEnabled();
  });

  it('opens a named related saved-page citation inline without technical details through the mounted Build conversation',async()=>{
    const context=await buildGraphContext(),base=turn('plan',1,'The saved Households table names Copper House.');
    const readId='11111111-1111-4111-8111-111111111111',body='A saved households table.';
    const page={world_id:WORLD,document_id:readId,registry_revision:9,title:'Households',visibility:'internal' as const,content_sha256:await sha256Hex(body)};
    const completion={schema:'dmb_build_related_page_completion_v1' as const,context_receipt_sha256:context.receipt.context_receipt_sha256,
      answer_basis:'working_draft_context' as const,answer_context_status:'authored_grounded' as const,citation_map:null,source_citations:[],
      answer_segments:[{kind:'related_page_claim' as const,text:base.assistant_text!,read_id:readId,page}]};
    const knowledge={...context,completion,source_open_targets:[],evidence_anchor_statuses:[],related_recap_context_statuses:[]};
    const a=context.receipt.graph_authority;
    const ref=(kind:string,object_id:string,revision:string)=>({resolution:'resolved' as const,kind,object_id,revision,content_sha256:null,object_revision:null,work_revision_id:null,revision_n:null});
    const row={...base,knowledge_context:knowledge,provenance:{...base.provenance,surface_id:'build',surface_instance_id:'build-instance',
      primary_work:{...ref('build','source-one','2'),content_sha256:SHA},supporting_work:[ref('dmb_build_source_visibility_v1','internal','1'),ref('dmb_build_graph_binding_v1',a.native_world_id,String(a.binding_version)),ref('world_graph_revision',a.native_world_id,a.graph_revision)]}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),schema:'dmb_agent_conversation_history_v3',turns:[{...row,idempotency_key:'11111111-1111-4111-8111-000000000001'}]});
    vi.mocked(getAgentRelatedPage).mockResolvedValue({schema:'dmb_agent_related_page_read_v1',world_id:WORLD,turn_id:row.turn_id,read_id:readId,page,markdown:body});
    render(<Harness initial='build'/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await screen.findAllByText(base.assistant_text!);
    expect(getAgentRelatedPage).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('Trace',{selector:'summary'}));
    await waitFor(()=>expect(document.querySelector('.world-plan-agent-conversation__message--assistant > .source-citation-evidence')).not.toBeNull());
    const ordinary=document.querySelector('.world-plan-agent-conversation__message--assistant > .source-citation-evidence')!;
    const marker=ordinary.querySelector('button')!;expect(marker.textContent).toBe('1');
    expect(marker.getAttribute('aria-label')).toBe('Read full document · Households · saved revision 9');
    fireEvent.click(marker);
    await screen.findByText(body);
    expect(getAgentRelatedPage).toHaveBeenCalledWith(WORLD,row.turn_id,readId);
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it("submits exact Build source pins through the same World conversation and keeps its answer on Plan", async () => {
    let current = history();
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(async (request: WorldBuildAgentTurnRequestV1) => {
      const answerTurn = { ...turn("plan", 1, "Frank and Sara operate the Rocky Talkie."),
        turn_id: request.turn_id, user_text: request.message,
        provenance: { ...turn("plan", 1, "").provenance, surface_id: "build", surface_instance_id: "build-instance",
          primary_work: { resolution: "resolved" as const, kind: "build", object_id: "source-one", revision: "2",
            content_sha256: SHA, object_revision: null, work_revision_id: null, revision_n: null } } };
      current = history([answerTurn]);
      const response = playResponse({ graph_request: { mode: "world" } } as WorldPlayAgentTurnRequestV1);
      return { ...response, client_thread_id: request.client_thread_id, turn_id: request.turn_id,
        surface: { ...response.surface, surface_id: "build", instance_id: "build-instance" },
        primary_work: { ...response.primary_work, kind: "build", object_id: "source-one", expected_revision: 2, revision_used: 2 },
        client_work_state_reported: "saved_dirty", graph: { ...response.graph, status: "ready", world_id: "native-world-one",
          campaign_id: "", scope_mode: "world", revision_id: "native-revision-one", focus: { kind: "none" } },
        conversation: { ...response.conversation, client_thread_id: request.client_thread_id, turn_id: request.turn_id } };
    });
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Who operates the radio?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request = vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0];
    expect(request.primary_work).toEqual({ kind: "build", object_id: "source-one", expected_revision: 2, expected_content_sha256: SHA });
    expect(request.client_work_state).toBe("saved_dirty");
    expect(JSON.stringify(request)).not.toContain("markdown");
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    await screen.findByText("Frank and Sara operate the Rocky Talkie.");
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    await screen.findByText("Frank and Sara operate the Rocky Talkie.");
  });

  it.each([
    [409, "build_source_unavailable"], [403, "graph_auth_required"],
  ] as const)("restores the Build question after refusal before dispatch: %s %s", async (status, code) => {
    vi.mocked(postWorldBuildAgentTurn).mockRejectedValue(new LiveApiError("Saved source unavailable", status, { code }));
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Who operates the radio?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0];
    const key=canonicalPendingKey(WORLD,request.turn_id), keptKey=`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
    await waitFor(()=>expect(localStorage.getItem(keptKey)).not.toBeNull());
    const bytes=localStorage.getItem(keptKey);
    openConversationOptions();
    const kept=await screen.findByLabelText('Requests kept for later');
    fireEvent.click(within(kept).getByText(/Kept for later/));
    fireEvent.click(await within(kept).findByRole('button',{name:'Edit a copy'}));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Who operates the radio?"));
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(bytes);
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it("recovers a rejected Build message and sends it with the current saved revision", async () => {
    vi.mocked(postWorldBuildAgentTurn).mockRejectedValueOnce(
      new LiveApiError("Saved source unavailable", 409, {code: "build_source_unavailable"}),
    );
    const mounted = render(<Harness initial="build" buildSourceRevision={1} />);
    fireEvent.click(await screen.findByRole("button", {name: "Open"}));
    const input = await screen.findByLabelText("Message DungeonBuddy");
    const message = "Who operates the radio?";
    fireEvent.change(input, {target: {value: message}});
    fireEvent.click(screen.getByRole("button", {name: "Send message"}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0];
    const key=canonicalPendingKey(WORLD,request.turn_id),keptKey=`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
    await waitFor(()=>expect(localStorage.getItem(keptKey)).not.toBeNull());
    const bytes=localStorage.getItem(keptKey);
    openConversationOptions();
    await waitFor(()=>expect(localStorage.getItem(key)).toBeNull());
    mounted.rerender(<Harness initial="build" buildSourceRevision={2} />);
    fireEvent.change(input, {target: {value: "Other draft"}});
    const kept=await screen.findByLabelText('Requests kept for later');
    fireEvent.click(within(kept).getByText(/Kept for later/));
    const restore=within(kept).getByRole('button',{name:'Edit a copy'});
    expect(restore).toBeDisabled();
    fireEvent.change(input, {target: {value: ""}});
    fireEvent.click(restore);
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(bytes);

    expect(input).toHaveValue(message);
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", {name: "Send message"}));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(2));
    const [original, resent] = vi.mocked(postWorldBuildAgentTurn).mock.calls.map(([request]) => request);
    expect(original.primary_work.expected_revision).toBe(1);
    expect(resent.primary_work.expected_revision).toBe(2);
    expect(resent.turn_id).not.toBe(original.turn_id);
    expect(resent).not.toHaveProperty("retry_of");
  });

  it.each(["build", "play"] as const)("opens the closed %s options from the authorization recovery button", async surface => {
    vi.mocked(postWorldBuildAgentTurn).mockRejectedValue(new LiveApiError("Unauthorized", 401));
    vi.mocked(postWorldPlayAgentTurn).mockRejectedValue(new LiveApiError("Unauthorized", 401));
    render(<Harness initial={surface} buildBridge={surface==='build'?retryBridge():undefined} />);
    fireEvent.click(await screen.findByRole("button", {name: "Open"}));
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    const options = screen.getByTitle("Conversation options").closest("details")!;
    expect(options).not.toHaveAttribute("open");
    fireEvent.change(input, {target: {value: "Help with this page"}});
    fireEvent.click(screen.getByRole("button", {name: "Send message"}));
    fireEvent.click(await screen.findByRole("button", {name: "Open Settings"}));
    expect(options).toHaveAttribute("open");
    await waitFor(() => expect(screen.getByRole("button", {name: "Connect local session"})).toBeVisible());
    fireEvent.click(screen.getByRole("button", {name: "Close connection settings"}));
    expect(screen.queryByRole("button", {name: "Connect local session"})).not.toBeInTheDocument();
  });

  it("keeps Build tools and keyboard help in Options with native composer sizing", async () => {
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    expect(input).toHaveAttribute("rows", "1");
    expect(input.style.height).toBe("");
    fireEvent.change(input, { target: { value: "First line\nSecond line\nThird line" } });
    expect(input).toHaveValue("First line\nSecond line\nThird line");
    fireEvent.change(input, { target: { value: "" } });
    expect(input).toHaveValue("");
    const options = screen.getByTitle("Conversation options").closest("details")!;
    expect(options).toContainElement(screen.getByLabelText("Agent tools and access"));
    fireEvent.click(screen.getByTitle("Conversation options"));
    expect(within(options).getByText("World Graph and sources")).toBeVisible();
    expect(within(options).getByText("Generate images")).toBeVisible();
    expect(within(options).getByText("Open an editable saved page first.")).toBeVisible();
    expect(within(options).getByText("Enter to send · Shift+Enter for a new line.")).toBeVisible();
    expect(screen.queryByText("Conversation", { selector: "strong" })).not.toBeInTheDocument();
  });

  it("keeps an unanswered Build request in Options without resending", async () => {
    vi.mocked(postWorldBuildAgentTurn).mockRejectedValue(new LiveApiError("The Plan Graph provider did not return a durably acknowledged answer.", 503, { code: "plan_context_delivery_failure" }));
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const input = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, { target: { value: "Do you have image tools?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    openConversationOptions();
    expect(await screen.findByLabelText('Requests kept for later')).toHaveTextContent("Do you have image tools?");
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
  });

  it.each(["correct", "wrong_hash", "wrong_key", "same_id", "same_id_wrong_hash", "removed", "removed_wrong_hash", "replaced"] as const)("recovers Build using the durable correlation and exact source basis: %s", async scenario => {
    let current: WorldAgentConversationHistoryResponse = history();
    let submitted!: WorldBuildAgentTurnRequestV1;
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(async request => {
      submitted = request;
      throw new Error("Connection lost after submit");
    });
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Who operates the radio?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    await screen.findByText("Buddy is checking saved history for this reply.");
    const storedKey = `${legacyPendingKey(WORLD)}:retained:${submitted.turn_id}`;
    await waitFor(()=>expect(localStorage.getItem(storedKey)).not.toBeNull());
    const bytes = localStorage.getItem(storedKey);
    const replacement = JSON.stringify({ replacement: 'newer request bytes must survive' });
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Keep my next question" } });
    if (scenario === "removed" || scenario === "removed_wrong_hash") localStorage.removeItem(storedKey);
    if (scenario === "replaced") localStorage.setItem(storedKey, replacement);
    current = { ...history(), schema: "dmb_agent_conversation_history_v3", turns: [{
      ...turn("plan", 1, "Frank and Sara operate the Rocky Talkie."),
      turn_id: scenario.startsWith("same_id") ? submitted.turn_id : "00000000-0000-4000-8000-000000000055", user_text: submitted.message,
      idempotency_key: (scenario === "wrong_key" || scenario.startsWith("same_id")) ? "00000000-0000-4000-8000-000000000099" : await expectedHistoryCorrelationKey(WORLD, submitted.turn_id),
      provenance: { ...turn("plan", 1, "").provenance, surface_id: "build", surface_instance_id: "build-instance",
        primary_work: { resolution: "resolved", kind: "build", object_id: "source-one", revision: "2",
          content_sha256: (scenario === "wrong_hash" || scenario === "removed_wrong_hash" || scenario === "same_id_wrong_hash") ? "b".repeat(64) : SHA,
          object_revision: null, work_revision_id: null, revision_n: null } },
    }] };
    const proposalReads = vi.mocked(listBuildProposals).mock.calls.length;
    await screen.findByText("Frank and Sara operate the Rocky Talkie.",{}, {timeout:4000});
    if (scenario === "correct" || scenario === "removed" || scenario === "same_id") {
      await waitFor(() => expect(screen.getByRole("button", { name: "Send message" })).toBeEnabled());
      await waitFor(() => expect(vi.mocked(listBuildProposals).mock.calls.length).toBeGreaterThan(proposalReads));
      expect(pendingTurnEntries(localStorage,WORLD)).toEqual([]);
      expect(localStorage.getItem(storedKey)).toBeNull();
      expect(screen.queryByRole("button", { name: "Retry", exact: true })).not.toBeInTheDocument();
    } else {
      expect(vi.mocked(listBuildProposals).mock.calls.length).toBe(proposalReads);
      if (scenario !== "replaced") expect(localStorage.getItem(storedKey)).toBe(scenario==="removed_wrong_hash"?null:bytes);
      if (scenario !== "replaced") expect(screen.getByText("Buddy is checking saved history for this reply.")).toBeVisible();
      await waitFor(()=>expect(screen.getByRole("button", { name: "Send message" })).toBeEnabled());
    }
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Keep my next question");
    if (scenario === "replaced") {
      await waitFor(()=>expect(screen.queryByText("Buddy is checking saved history for this reply.")).toBeNull());
      expect(localStorage.getItem(storedKey)).toBe(replacement);
    }
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

  it.each([["Who is the mayor of Greyford?", false], ["Tell me about him.", true], ["What happens in this scene?", true]] as const)(
    "asks about saved Adventure without a writable editor: %s", async (message, dirty) => {
      const bridge = {canCaptureAuthoring: () => false, capture:vi.fn(), sealAuthoring:vi.fn(),
        freezeComposedAuthoring:vi.fn(), apply:vi.fn(), restoreSelection:vi.fn()};
      vi.mocked(postWorldPlanAgentTurn).mockImplementationOnce(async request => ({
        ...planResponse(request), client_work_state_reported:request.client_work_state, schema:"dmb_agent_turn_response_v2" as const,
        plan_context:await planGraphContext("plan_only_graph_unused",{request}),
      }));
      render(<Harness initial="plan" planDirty={dirty} editBridge={bridge} />);
      fireEvent.click(await screen.findByRole("button", {name:"Open"}));
      await screen.findByText("Original Plan answer");
      fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {target:{value:message}});
      fireEvent.click(screen.getByRole("button", {name:"Send message"}));
      await waitFor(() => expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
      const request = vi.mocked(postWorldPlanAgentTurn).mock.calls[0][0];
      expect(request).toMatchObject({message, primary_work:{kind:"plan",expected_revision:7}});
      expect(request).not.toHaveProperty("plan_authoring_capture");
      expect(request).not.toHaveProperty("plan_placement_catalog");
      await waitFor(() => expect(Object.keys(localStorage).filter(k => k.startsWith("dmb:world-plan-pending-ask:v1:"))).toEqual([]));
      if (dirty) expect(screen.getByText(/Unsaved changes are unavailable/)).toBeVisible();
      expect(bridge.freezeComposedAuthoring).not.toHaveBeenCalled();
      expect(bridge.capture).not.toHaveBeenCalled();
      expect(bridge.apply).not.toHaveBeenCalled();
    });

  it("keeps document questions and mixed edits on the saved path", () => {
    for (const text of ["Where is it?", "Tell me about him", "What does this page say about session one?", "Where is the selected passage?",
      "Who lives in the city? Add a section to my draft.", "What happened here last session?"]) {
      expect(asksWorldOnly(text)).toBe(false);
    }
  });

  it.each([["build",false],["plan",false],["build",true],["plan",true]] as const)(
    "sends a World question from %s (saved %s) without editor work", async (initial, saved) => {
    const prior = {...turn("plan", 1, "Original Plan answer"), turn_id: "11111111-1111-4111-8111-222222222222"};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([prior]));
    vi.mocked(postWorldQuestion).mockImplementationOnce(() => new Promise(() => {}));
    const bridge = retryBridge();
    const plan = {capture:vi.fn(), sealAuthoring:vi.fn(), freezeComposedAuthoring:vi.fn(),
      apply:vi.fn(), restoreSelection:vi.fn()};
    render(<Harness initial={initial} admitted={saved} blank={!saved} buildBridge={bridge} editBridge={plan} />);
    const question = saved ? "What do we know about Mirathorn? Cite the session evidence." : "Who lives in Mirathorn?";
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const box = await screen.findByLabelText("Message DungeonBuddy");
    await screen.findByText("Original Plan answer");
    vi.clearAllMocks();
    fireEvent.change(box, {target:{value:question}});
    await waitFor(() => expect(screen.getByRole("button",{name:"Send message"})).toBeEnabled());
    if (initial === "build") fireEvent.keyDown(box, {key:"Enter"});
    else fireEvent.click(screen.getByRole("button",{name:"Send message"}));
    await waitFor(() => expect(postWorldQuestion).toHaveBeenCalledTimes(1));
    const request = vi.mocked(postWorldQuestion).mock.calls[0]![0];
    expect(request).toMatchObject({surface:{surface_id:initial},primary_work:null,client_work_state:saved ? "none" : "new_unsaved",
      owner_scope:{world_id:WORLD},message:question,graph_request:{mode:"world",world_id:WORLD}});
    expect(request.surface.instance_id).toBe(request.turn_id);
    expect(request.surface.instance_id.length).toBeLessThanOrEqual(128);
    expect(request.conversation_baseline.expected_active_conversation_id).toBe(history().conversation_id);
    expect(request).not.toHaveProperty("working_text");
    for (const fn of [getWorldTurnOutcome,bridge.capture,bridge.captureContext,plan.capture,plan.sealAuthoring,plan.freezeComposedAuthoring,
      getWorldAgentConversationHistory,getWorkspaceDocumentSnapshot,getCommittedPageSnapshot,
      getWorldOwnedPlanCommittedRevision,postWorldBuildAgentTurn,postWorldPlanAgentTurn,
      createWorkspaceDocument]) expect(fn).not.toHaveBeenCalled();
  });

  it.each(["immediate","poll","unseen","peer","remount","stalled"])("recovers a committed World answer automatically (%s)", async mode => {
    const row = turn("plan", 2, "A courier lives there.");
    vi.mocked(postWorldQuestion).mockImplementationOnce(async (req, _frames, _reply, observer) => {
      observer?.onDispatch?.();
      const provenance = {...row.provenance,surface_instance_id:req.surface.instance_id,primary_work:row.provenance.selected_object};
      const saved = {...row,turn_id:"22222222-2222-4222-8222-222222222222",user_text:req.message,provenance,
        idempotency_key:await expectedHistoryCorrelationKey(WORLD,req.turn_id)};
      vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([saved]));
      const status = {surface_id:"plan",surface_instance_id:req.turn_id,world_id:WORLD,conversation_id:history().conversation_id,
        turn_id:saved.turn_id,client_turn_id:req.turn_id,graph_write:false,revision:1};
      if (mode === "peer") {
        localStorage.removeItem("dmb:world-question:v2:local:"+WORLD+":"+req.turn_id);
        throw new Error("peer recovered first");
      }
      if (mode === "unseen") vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:"unseen"});
      else if (mode !== "immediate") vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({...status,status:"running"});
      if (mode === "stalled") {
        vi.mocked(getWorldTurnOutcome).mockImplementationOnce((_w,_t,_c,opts)=>new Promise((_resolve,reject)=>{
          opts?.signal?.addEventListener('abort',()=>reject(new Error('aborted')));
        }));
        throw new Error("lost connection");
      }
      if (mode === "remount") vi.mocked(getWorldTurnOutcome).mockResolvedValue({...status,status:"running"});
      else vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({...status,status:"completed"}).mockResolvedValueOnce({status:"found",saved_turn:{
        ...saved,schema:"dmb_saved_turn_v1",status:"completed",world_id:WORLD,conversation_id:history().conversation_id,
        client_turn_id:req.turn_id,client_thread_id:req.client_thread_id}});
      throw new Error("lost connection");
    });
    const mounted = render(<Harness blank />);
    fireEvent.click(await screen.findByRole("button",{name:"Open"}));
    await screen.findByText("Original Plan answer");
    const box = screen.getByLabelText("Message DungeonBuddy");
    fireEvent.change(box,{target:{value:"Who lives here?"}});
    await waitFor(() => expect(screen.getByRole("button",{name:"Send message"})).toBeEnabled());
    fireEvent.submit(box.closest("form")!);
    if (mode === "unseen") {
      await screen.findByText("Recovering your reply…");
      expect(box).toHaveValue("");
      fireEvent.change(box,{target:{value:"New idea"}});
    }
    let release: (() => void) | undefined;
    if (mode === "remount" || mode === "stalled") {
      await screen.findByText("Recovering your reply…");
      mounted.unmount();
      if (mode === "remount") {
        const gate = new Promise<void>(resolve => { release = resolve; });
        onTestFinished(() => release?.());
        void navigator.locks.request(pendingTurnSlotLock(WORLD), () => gate);
      }
      render(<Harness blank />);
      fireEvent.click(await screen.findByRole("button",{name:"Open"}));
    }
    expect(await screen.findByText(row.assistant_text,{}, {timeout:2500})).toBeVisible();
    if (mode === "remount") {
      const composer = screen.getByLabelText("Message DungeonBuddy");
      expect(composer).toHaveValue("");
      fireEvent.change(composer,{target:{value:"Next question"}});
      const send = () => screen.getByRole("button",{name:"Send message"});
      expect(send()).toBeDisabled();
      release!();
      await waitFor(() => expect(send()).toBeEnabled());
    }
    await waitFor(() => expect(screen.queryByText("Recovering your reply…")).toBeNull());
    expect(screen.queryByRole("button",{name:"Check reply"})).toBeNull();
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue(mode === "unseen" ? "New idea" : mode === "remount" ? "Next question" : "");
    expect(screen.queryByText(/couldn’t send your question/)).toBeNull();
    expect(postWorldQuestion).toHaveBeenCalledTimes(1);
    expect(getWorldTurnOutcome).toHaveBeenCalledTimes(mode === "peer" ? 0 : mode === "poll" || mode === "unseen" ? 3 : 2);
    if (mode === "stalled") await waitFor(()=>expect(vi.mocked(getWorldTurnOutcome).mock.lastCall?.[3]?.signal?.aborted).toBe(true));
    expect(Object.keys(localStorage).filter(k=>k.startsWith("dmb:world-question:"))).toHaveLength(0);
  });

  it("binds an abandoned first question to its assigned light history before the next Send",async()=>{
    const initial="plan";
    const previous=turn("plan",2,"Interrupted");
    const other = {schema:"dmb_agent_turn_request_v1",client_thread_id:"other",turn_id:"old",
      conversation_baseline:{expected_active_conversation_id:null,expected_pointer_revision:0,observed_reply_id:null},
      surface:{surface_id:"plan",instance_id:"old"},owner_scope:{kind:"world",world_id:WORLD},
      primary_work:null,client_work_state:"new_unsaved",graph_request:{mode:"world",world_id:WORLD,
        campaign_id:null,revision_pin:null,focus:{kind:"none",session_id:null,campaign_id:null}},
      graph_selection:null,message:previous.user_text};
    localStorage.setItem("dmb:world-question:v1:local:" + WORLD, JSON.stringify(other));
    vi.mocked(getWorldAgentConversationHistory)
      .mockResolvedValueOnce({...history(),conversation_id:null,active_conversation_id:null,pointer_revision:0,conversation_state:"absent"})
      .mockResolvedValue(history([{...previous,assistant_text:null,lifecycle_status:"accepted",
        provenance:{...previous.provenance,surface_instance_id:"old",primary_work:previous.provenance.selected_object}}]));
    vi.mocked(getWorldTurnOutcome).mockResolvedValue({status:"abandoned",turn_id:"22222222-2222-4222-8222-222222222222",
      world_id:WORLD,conversation_id:history().conversation_id,client_turn_id:"old",surface_id:"plan",surface_instance_id:"old",
      revision:1,graph_write:false});
    render(<Harness initial={initial} blank />);
    fireEvent.click(await screen.findByRole("button",{name:"Open"}));
    await screen.findByText(/Interrupted in this conversation/);
    await waitFor(()=>expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue(previous.user_text));
    expect(screen.getByRole("button",{name:"Send message"})).toBeEnabled();
    expect(localStorage.getItem("dmb:world-question:v1:local:"+WORLD)).toBeNull();
    expect(postWorldQuestion).not.toHaveBeenCalled();
    vi.mocked(postWorldQuestion).mockReturnValueOnce(new Promise(()=>{}));
    fireEvent.click(screen.getByRole("button",{name:"Send message"}));
    await waitFor(()=>expect(postWorldQuestion).toHaveBeenCalledTimes(1));
    expect(vi.mocked(postWorldQuestion).mock.calls[0]![0].conversation_baseline).toEqual({
      expected_active_conversation_id:history().conversation_id,expected_pointer_revision:1,observed_reply_id:null});
    vi.mocked(getWorldTurnOutcome).mockReset();
  });

  it.each(["build","plan"] as const)("restores an abandoned %s question without a resend or a dismissal",async initial=>{
    const previous=turn("plan",2,"Interrupted");
    const other = {schema:"dmb_agent_turn_request_v1",client_thread_id:"other",turn_id:"old",
      conversation_baseline:{expected_active_conversation_id:history().conversation_id,expected_pointer_revision:1,observed_reply_id:null},
      surface:{surface_id:"plan",instance_id:"plan-instance"},owner_scope:{kind:"world",world_id:WORLD},
      primary_work:null,client_work_state:"new_unsaved",graph_request:{mode:"world",world_id:WORLD,
        campaign_id:null,revision_pin:null,focus:{kind:"none",session_id:null,campaign_id:null}},
      graph_selection:null,message:previous.user_text};
    localStorage.setItem("dmb:world-question:v1:local:" + WORLD, JSON.stringify(other));
    vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:"abandoned",turn_id:"22222222-2222-4222-8222-222222222222",
      world_id:WORLD,conversation_id:history().conversation_id,client_turn_id:"old",surface_id:"plan",surface_instance_id:"plan-instance",
      revision:1,graph_write:false});
    render(<Harness initial={initial} blank />);
    fireEvent.click(await screen.findByRole("button",{name:"Open"}));
    await screen.findByText(/Interrupted in this conversation/);
    await waitFor(()=>expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue(previous.user_text));
    expect(screen.getByRole("button",{name:"Send message"})).toBeEnabled();
    expect(localStorage.getItem("dmb:world-question:v1:local:"+WORLD)).toBeNull();
    expect(postWorldQuestion).not.toHaveBeenCalled();
  });

  it("preserves a new message when a different tab owns the World question slot", async () => {
    render(<Harness blank />);
    fireEvent.click(await screen.findByRole("button",{name:"Open"}));
    await screen.findByText("Original Plan answer");
    const box = screen.getByLabelText("Message DungeonBuddy");
    const previous = turn("plan", 2, "The older answer.");
    const other = {schema:"dmb_agent_turn_request_v1",client_thread_id:"other",turn_id:"old",
      conversation_baseline:{expected_active_conversation_id:history().conversation_id,expected_pointer_revision:1,observed_reply_id:null},
      surface:{surface_id:"plan",instance_id:"plan-instance"},owner_scope:{kind:"world",world_id:WORLD},
      primary_work:null,client_work_state:"new_unsaved",graph_request:{mode:"world",world_id:WORLD,
        campaign_id:null,revision_pin:null,focus:{kind:"none",session_id:null,campaign_id:null}},
      graph_selection:null,message:previous.user_text};
    localStorage.setItem("dmb:world-question:v1:local:" + WORLD, JSON.stringify(other));
    vi.mocked(getWorldTurnOutcome).mockResolvedValueOnce({status:"completed",turn_id:"22222222-2222-4222-8222-222222222222",
      world_id:WORLD,conversation_id:history().conversation_id,client_turn_id:"old",surface_id:"plan",surface_instance_id:"plan-instance",
      revision:1,graph_write:false}).mockResolvedValueOnce({status:"found",saved_turn:{
      ...previous,turn_id:"22222222-2222-4222-8222-222222222222",schema:"dmb_saved_turn_v1",status:"completed",
      world_id:WORLD,conversation_id:history().conversation_id,client_turn_id:"old",client_thread_id:"other",
      provenance:{...previous.provenance,primary_work:previous.provenance.selected_object}}});
    fireEvent.change(box,{target:{value:"My new question"}});
    await waitFor(() => expect(screen.getByRole("button",{name:"Send message"})).toBeEnabled());
    fireEvent.submit(box.closest("form")!);
    await waitFor(() => expect(getWorldTurnOutcome).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(screen.getByRole("button",{name:"Send message"})).toBeEnabled());
    expect(postWorldQuestion).not.toHaveBeenCalled();
    expect(box).toHaveValue("My new question");
  });

  it("retains corrupt World question bytes and refreshes the pointer before the next Send", async () => {
    const key = "dmb:world-question:v1:local:" + WORLD;
    localStorage.setItem(key, "{broken");
    render(<Harness blank />);
    fireEvent.click(await screen.findByRole("button",{name:"Open"}));
    await screen.findByText("Original Plan answer");
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history([turn("plan",1,"New thread answer")]),
      pointer_revision:2,conversation_id:"22222222-2222-4222-8222-222222222222",active_conversation_id:"22222222-2222-4222-8222-222222222222"});
    fireEvent.click(await screen.findByRole("button",{name:"Keep a copy and reset"}));
    expect(await screen.findByText("New thread answer")).toBeVisible();
    expect(localStorage.getItem(key)).toBeNull();
    expect(Object.keys(localStorage).filter(k => k.startsWith(key+":retained:")).map(k => localStorage.getItem(k))).toEqual(["{broken"]);
    expect(postWorldQuestion).not.toHaveBeenCalled();
  });

  it("isolates a paged-out World question without waiting for its outcome", async()=>{
    const request={schema:"dmb_agent_turn_request_v1",client_thread_id:"first",turn_id:"first",
      conversation_baseline:{expected_active_conversation_id:history().conversation_id,expected_pointer_revision:0,observed_reply_id:null},
      surface:{surface_id:"plan",instance_id:"first"},owner_scope:{kind:"world",world_id:WORLD},
      primary_work:null,client_work_state:"new_unsaved",graph_request:{mode:"world",world_id:WORLD,
        campaign_id:null,revision_pin:null,focus:{kind:"none",session_id:null,campaign_id:null}},
      graph_selection:null,message:"Create a person named Witness."};
    localStorage.setItem("dmb:world-question:v2:local:"+WORLD+":first",JSON.stringify(request));
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({
      ...history([turn('plan',52,'Newest answer')]),next_before_sequence:52,
    });
    vi.mocked(getWorldTurnOutcome).mockImplementation(()=>new Promise(()=>{}));
    render(<Harness blank />);
    fireEvent.click(await screen.findByRole("button",{name:"Open"}));
    await screen.findByText("Newest answer");
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"),{target:{value:"New question"}});
    const send = screen.getByRole("button",{name:"Send message"});
    await waitFor(()=>expect(send).toBeEnabled());
    fireEvent.click(send);
    await waitFor(()=>expect(postWorldQuestion).toHaveBeenCalledOnce());
    expect(getWorldTurnOutcome).not.toHaveBeenCalled();
    expect(localStorage.getItem("dmb:world-question:v2:local:"+WORLD+":first")).toBe(JSON.stringify(request));
  });

  it("finds a first Graph command after reload using only the assigned conversation messages",async()=>{
    const prior=turn("plan",2,"first");
    const root="22222222-2222-4222-8222-222222222222";
    const request={schema:"dmb_agent_turn_request_v1",client_thread_id:"first",turn_id:"first",
      conversation_baseline:{expected_active_conversation_id:null,expected_pointer_revision:0,observed_reply_id:null},
      surface:{surface_id:"plan",instance_id:"first"},owner_scope:{kind:"world",world_id:WORLD},
      primary_work:null,client_work_state:"new_unsaved",graph_request:{mode:"world",world_id:WORLD,
        campaign_id:null,revision_pin:null,focus:{kind:"none",session_id:null,campaign_id:null}},
      graph_selection:null,message:"Create a person named Witness."};
    localStorage.setItem("dmb:world-question:v2:local:"+WORLD+":first",JSON.stringify(request));
    const provenance={...prior.provenance,surface_instance_id:"first",primary_work:prior.provenance.selected_object,
      direct_graph_write:true as const,graph_write_root_turn_id:root};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([{...prior,turn_id:root,
      assistant_text:null,lifecycle_status:"unconfirmed",user_text:request.message,provenance}]));
    vi.mocked(getWorldTurnOutcome).mockImplementation(async (_w,_t,_c,options) => options?.statusOnly ?
      {status:"effect_uncertain",surface_id:"plan",surface_instance_id:"first",world_id:WORLD,conversation_id:history().conversation_id,
        turn_id:root,client_turn_id:"first",graph_write:true,revision:1,continuation:true} : {status:"found",saved_turn:{
      schema:"dmb_saved_turn_v1",status:"unconfirmed",revision:1,turn_id:root,world_id:WORLD,conversation_id:history().conversation_id,
      client_turn_id:"first",provenance,user_text:request.message,assistant_text:null}});
    vi.mocked(continueWorldTurn).mockRejectedValue(Object.assign(new Error("Preparation incomplete"),{status:409}));
    render(<Harness blank />);
    fireEvent.click(await screen.findByRole("button",{name:"Open"}));
    await waitFor(()=>expect(continueWorldTurn).toHaveBeenCalled());
    await waitFor(()=>expect(localStorage.getItem("dmb:world-question:v2:local:"+WORLD+":first")).toBeNull());
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"),{target:{value:"My next question"}});
    await waitFor(()=>expect(screen.getByRole("button",{name:"Send message"})).toBeEnabled());
    expect(screen.queryByRole("button",{name:"Retry Graph change"})).toBeNull();
    expect(postWorldQuestion).not.toHaveBeenCalled();
    vi.mocked(getWorldTurnOutcome).mockReset();
  });

  it.each([
    ["build", "edge:tower"], ["plan", "edge:tower"], ["build", null], ["plan", null],
    ["plan", "edge:tower", "edge:mill"],
  ] as const)("links saved Graph records after an interrupted %s command (edge %s)", async (initial, assertion_id, extra?: string) => {
    const message = assertion_id ? "Create a person named Witness and connect it to Tower as located in."
      : "Create Witness without any connections";
    const receipt = {node_id:"person:witness",assertion_id,...(extra ? {additional_assertion_id:extra} : {})};
    const root = "22222222-2222-4222-8222-222222222222";
    const prior = turn("plan", 2, "Saved Witness.");
    vi.mocked(postWorldQuestion).mockImplementation(async (req, _frames, _reply, observer) => {
      observer?.onDispatch?.();
      const provenance = {...prior.provenance, surface_id:initial, surface_instance_id:req.surface.instance_id,
        primary_work:prior.provenance.selected_object, direct_graph_write:true as const, graph_write_root_turn_id:root};
      const row = {...prior,turn_id:root,provenance,user_text:message,graph_write_receipt:receipt};
      const identity = {conversation_id:history().conversation_id,turn_id:root,revision:1};
      const state = {...identity,surface_id:initial,surface_instance_id:req.turn_id,world_id:WORLD,
        client_turn_id:req.turn_id,graph_write:true};
      vi.mocked(getWorldTurnOutcome).mockResolvedValue({...state,status:"effect_uncertain",continuation:true});
      vi.mocked(continueWorldTurn).mockRejectedValueOnce(Object.assign(new Error("Graph busy"), {status:503}));
      vi.mocked(continueWorldTurn).mockImplementationOnce(async () => {
        vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([row]));
        vi.mocked(getWorldTurnOutcome).mockImplementation(async (_w,_t,_c,options) => options?.statusOnly
          ? {...state,status:"completed",revision:2}
          : {status:"found",saved_turn:{...state,schema:"dmb_saved_turn_v1",status:"completed",revision:2,
              provenance,user_text:message,assistant_text:"Saved Witness.",graph_write_receipt:receipt}});
        throw new Error("lost continuation acknowledgement");
      });
      throw new Error("lost Graph receipt");
    });
    render(<Harness initial={initial} admitted={false} blank />);
    fireEvent.click(await screen.findByRole("button",{name:"Open"}));
    await screen.findByText("Original Plan answer");
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"),{target:{value:message}});
    fireEvent.click(screen.getByRole("button",{name:"Send message"}));
    expect(await screen.findByRole("link",{name:"Open saved node"})).toHaveAttribute("href","/graph?world="+WORLD+"&node=person%3Awitness");
    if (extra) expect(screen.getByRole("link", {name:"Open saved relationship 2"}))
      .toHaveAttribute("href","/graph?world="+WORLD+"&edge=edge%3Amill");
    const relationship = screen.queryByRole("link", {name:extra ? "Open saved relationship 1" : "Open saved relationship"});
    if (assertion_id) expect(relationship).toHaveAttribute("href","/graph?world="+WORLD+"&edge=edge%3Atower");
    else expect(relationship).toBeNull();
    expect(postWorldQuestion).toHaveBeenCalledTimes(1);
    expect(vi.mocked(continueWorldTurn).mock.calls).toEqual(Array(2).fill([vi.mocked(postWorldQuestion).mock.calls[0][0],
      {conversation_id:history().conversation_id,turn_id:root,revision:1},expect.any(AbortSignal)]));
    expect(createWorkspaceDocument).not.toHaveBeenCalled();
    vi.mocked(postWorldQuestion).mockReset();
  });

  it("keeps unsent Build messages with each local draft while switching", async () => {
    vi.mocked(listWorkspacePageInventory).mockResolvedValue({
      schema_version: "dmb_workspace_document_registry_v1", records: [],
      campaign_tags: [], next_before_updated_at: null, next_before_document_id: null,
    });
    const open = (id:string) => {
      window.history.pushState({}, "", `/build?world=${WORLD}&localDraft=${id}`);
      window.dispatchEvent(new PopStateEvent("popstate"));
    };
    open("first");
    render(<RealBuildPageHarness />);
    fireEvent.click(await screen.findByRole("button", {name:"Open"}));
    const box = () => screen.getByLabelText("Message DungeonBuddy");
    await screen.findByLabelText("Message DungeonBuddy");
    fireEvent.change(box(),{target:{value:"First page note"}});
    act(()=>open("second"));
    await waitFor(()=>expect(box()).toHaveValue(""));
    fireEvent.change(box(),{target:{value:"Different note"}});
    act(()=>open("first"));
    await waitFor(()=>expect(box()).toHaveValue("First page note"));
  });

  function mockBuildPage(source: WorkspaceDocumentSnapshot) {
    vi.mocked(listWorkspacePageInventory).mockResolvedValue({
      schema_version: "dmb_workspace_document_registry_v1", records: [source.record],
      campaign_tags: [], next_before_updated_at: null, next_before_document_id: null,
    });
    vi.mocked(getWorkspaceDocumentSnapshot).mockResolvedValue(source);
    vi.mocked(getCommittedPageSnapshot).mockResolvedValue(source);
  }

  it.each(["saved", "draft"] as const)("reopens %s Build with a ready composer", async mode => {
    const source = buildSourceSnapshot();
    if (mode === "draft") {
      source.committed_markdown = null;
      source.committed_content_sha256 = null;
      source.record.content_status = "draft";
    }
    mockBuildPage(source);
    window.history.pushState({}, "", `/build?world=${WORLD}&documentId=${source.record.document_id}`);

    render(<RealBuildPageHarness />);
    await screen.findByTestId("build-markdown-editor");
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    await screen.findByText("Original Plan answer");
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {target: {value: "Pending note"}});
    const send = () => screen.getByRole("button", { name: "Send message" });
    await waitFor(() => expect(send()).toBeEnabled());
    expect(readActiveConversationMessages).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Close conversation" }));
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    expect(readActiveConversationMessages).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Pending note");
    expect(send()).toBeEnabled();
  });

  it("retries failed draft Build history on reopen and honors an explicit refresh", async () => {
    render(<Harness initial="build" admitted={false} />);
    const open = () => fireEvent.click(screen.getByRole("button", {name: "Open", exact:true}));
    const close = () => fireEvent.click(screen.getByRole("button", {name: "Close conversation"}));
    await screen.findByRole("button", {name: "Open", exact:true});
    expect(readActiveConversationMessages).not.toHaveBeenCalled();
    open();
    await screen.findByText("Original Plan answer");
    vi.mocked(readActiveConversationMessages).mockRejectedValueOnce(new Error("Fixture refresh failed"));
    fireEvent.click(screen.getByRole("button", {name:"Refresh shared history fixture"}));
    await screen.findByText(/Fixture refresh failed/);
    close();
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([turn("plan", 2, "Refreshed answer")]));
    open();
    await screen.findByText("Refreshed answer");
    expect(readActiveConversationMessages).toHaveBeenCalledTimes(3);
    expect(postWorldQuestion).not.toHaveBeenCalled();
  });

  it("clears saved Build context and keeps World chat available on return to empty", async () => {
    const source = buildSourceSnapshot();
    mockBuildPage(source);
    window.history.pushState({}, "", `/build?world=${WORLD}`);

    render(<RealBuildPageHarness />);
    const sourceSelector = await screen.findByRole("button", { name: "Open Build document" });
    await waitFor(() => expect(sourceSelector).toBeEnabled());
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));

    const emptyComposer = await screen.findByLabelText("Message DungeonBuddy");
    expect(emptyComposer).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Choose a source" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Open source actions" })).not.toBeInTheDocument();
    fireEvent.submit(emptyComposer.closest("form")!);
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    expect(createWorkspaceDocument).not.toHaveBeenCalled();

    fireEvent.click(sourceSelector);
    const picker = await screen.findByRole("dialog", { name: "Switch Build document" });
    fireEvent.click(within(picker).getByRole("button", { name: "Pages", exact: true }));
    fireEvent.click(await within(picker).findByRole("button", { name: source.record.title, exact: true }));
    await screen.findByTestId("build-markdown-editor");
    openConversationOptions();
    fireEvent.click(screen.getByRole("button", { name: "Show context" }));
    expect(await screen.findByText(/Buddy uses the saved source “City of Mirathorn”/)).toBeVisible();
    const savedComposer = screen.getByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(savedComposer).toBeEnabled());

    window.history.pushState({}, "", `/build?world=${WORLD}`);
    fireEvent(window, new PopStateEvent("popstate"));
    await screen.findByTestId("build-surface-empty");
    openConversationOptions();
    fireEvent.click(screen.getByRole("button", { name: "Show context" }));
    expect(await screen.findByText(/No page text is included/)).toBeVisible();
    expect(screen.queryByText(/Buddy uses the saved source “City of Mirathorn”/)).not.toBeInTheDocument();
    expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled();
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    fireEvent.submit(screen.getByLabelText("Message DungeonBuddy").closest("form")!);
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    expect(createWorkspaceDocument).not.toHaveBeenCalled();
  });

  it.each(["failed", "interrupted", "wrong_key", "wrong_basis", "wrong_conversation", "duplicate", "changed_envelope", "newer_pending"] as const)("reconciles terminal Graph Ask safely: %s", async (scenario) => {
    const terminal = scenario === "failed" ? "failed" : "interrupted";
    let current: WorldAgentConversationHistoryResponse = history();
    let request!: WorldPlanAgentTurnRequestV1;
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    vi.mocked(postWorldPlanAgentTurn).mockImplementation(async (value) => {
      request = value;
      throw new LiveApiError("Provider outcome uncertain", 503, { code: "provider_lifecycle_unavailable" });
    });
    render(<Harness />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(screen.getByRole("button", { name: "New conversation" })).toBeEnabled());
    fireEvent.change(composer, { target: { value: "Tell me all about Mirathorn." } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(composer).toHaveValue(request.message));
    await waitFor(() => expect(screen.getByRole("button", { name: "New conversation" })).toBeEnabled());
    const key = Object.keys(localStorage).find(key => key.startsWith("dmb:world-plan-pending-ask:v1:"))!;
    const envelope = localStorage.getItem(key);
    const context = await planGraphContext("plan_only_graph_unused", { request, completion: false, execution: {
      schema: "dmb_agent_plan_world_graph_execution_projection_v1", claimability: "blocked_unknown_or_sent",
      authorization_state: "outcome_unknown", automatic_redispatch: false,
    } });
    const row = { ...turn("plan", 1, ""), turn_id: "00000000-0000-4000-8000-000000000090",
      idempotency_key: await expectedHistoryCorrelationKey(WORLD, request.turn_id),
      user_text: request.message, assistant_text: null, lifecycle_status: "running" as const,
      provenance: { ...turn("plan", 1, "").provenance, primary_work: {
        resolution: "resolved" as const, kind: "plan", object_id: "plan-one", revision: "7",
        object_revision: 7, revision_n: 2, work_revision_id: WORK_REVISION, content_sha256: SHA,
      } }, plan_context: context };
    vi.mocked(getWorldAgentConversationHistory).mockClear();
    current = { ...history(), schema: "dmb_agent_conversation_history_v3", turns: [row] };
    fireEvent(window, new Event("online"));
    await waitFor(() => expect(document.querySelector(`[data-turn-id="${row.turn_id}"]`)).toHaveClass(
      "world-plan-agent-conversation__turn--running",
    ));
    expect(getWorldAgentConversationHistory).not.toHaveBeenCalledWith(WORLD, expect.objectContaining({limit:1}));
    await waitFor(() => expect(screen.queryByRole("article", { name: "Submitted message" })).not.toBeInTheDocument());
    await waitFor(() => expect(screen.getByRole("button", { name: "New conversation" })).toBeEnabled());
    // A newer draft must survive reconciliation of the older request.
    fireEvent.change(composer, { target: { value: "What about Sara?" } });
    const terminalRow = { ...row, lifecycle_status: terminal };
    if (scenario === "wrong_key") terminalRow.idempotency_key = "00000000-0000-4000-8000-000000000091";
    if (scenario === "wrong_basis") terminalRow.provenance.primary_work.content_sha256 = "b".repeat(64);
    let rows = [terminalRow];
    if (scenario === "duplicate") rows = [terminalRow, { ...terminalRow, turn_id: "00000000-0000-4000-8000-000000000092", sequence: 2 }];
    if (scenario === "changed_envelope") {
      const replacement = JSON.parse(envelope!);
      replacement.request.message = "A newer request with different intent";
      localStorage.setItem(key, JSON.stringify(replacement));
    }
    if (scenario === "newer_pending") await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Seed newer pending request" })); });
    current = { ...current, turns: rows,
      ...(scenario === "wrong_conversation" ? { conversation_id: "other-conversation", active_conversation_id: "other-conversation", pointer_revision: 2 } : {}) };
    const readsBeforeRefresh = vi.mocked(getWorldAgentConversationHistory).mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "Refresh shared history fixture" }));
    await waitFor(()=>expect(vi.mocked(getWorldAgentConversationHistory).mock.calls.length).toBeGreaterThan(readsBeforeRefresh));
    if (scenario !== "failed" && scenario !== "interrupted") {
      expect(screen.queryByText(/Check the previous request before sending/)).not.toBeInTheDocument();
      if (scenario !== 'newer_pending') await waitFor(() => expect(screen.getByRole("button", { name: "New conversation" })).toBeEnabled());
      expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1);
      expect(localStorage.getItem(key)).not.toBeNull();
      if (['wrong_key','wrong_basis','wrong_conversation','duplicate'].includes(scenario)) expect(localStorage.getItem(key)).toBe(envelope);
      return;
    }
    await waitFor(() => expect(screen.getByRole("button", { name: "New conversation" })).toBeEnabled());
    expect(composer).toHaveValue("What about Sara?");
    await waitFor(() => expect(screen.getByRole("button", { name: "Send message" })).toBeEnabled());
    expect([...document.querySelectorAll('.world-plan-agent-conversation__message--user p')].filter(node=>node.textContent===request.message && !node.closest('details:not([open])'))).toHaveLength(1);
    expect(screen.queryByRole('article',{name:'Submitted message'})).not.toBeInTheDocument();
    expect(localStorage.getItem(key)).toBe(envelope);
    expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1);
    expect(postWorldAgentNewConversation).not.toHaveBeenCalled();
  });

  it("keeps the same transcript and composer draft for a Plan and its admitted run", async () => {
    const references = [authoredRef("west-gate")];
    writeComposerReferences(sessionStorage, WORLD, "plan-one", null, references, null, "plan");
    const view = render(<Harness parentPlanId="plan-one" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await screen.findByText("Original Plan answer");
    fireEvent.change(await screen.findByLabelText("Message DungeonBuddy"), { target: { value: "Ask about the west gate" } });
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    expect(await screen.findByLabelText("Message DungeonBuddy")).toHaveValue("Ask about the west gate");
    expect(screen.getByRole("region", { name: "Play request references" })).toHaveTextContent(references[0].label);
    expect(screen.getByText("Original Plan answer")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Ask about both gates" } });
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    expect(await screen.findByLabelText("Message DungeonBuddy")).toHaveValue("Ask about both gates");
    expect(readComposerReferences(sessionStorage, WORLD, "plan-one", "plan").references).toEqual(references);
    fireEvent.click(screen.getByRole("button", { name: "Switch Plan document" }));
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("");
    view.unmount();
    render(<Harness initial="play" parentPlanId="plan-one" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    expect(await screen.findByLabelText("Message DungeonBuddy")).toHaveValue("Ask about both gates");
    expect(screen.getByRole("region", { name: "Play request references" })).toHaveTextContent(references[0].label);
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
  });

  it("preserves a retained Run reference draft alongside the shared adventure draft", async () => {
    const planReference = authoredRef("prep-selection");
    const runReference = authoredRef("run-selection");
    writeComposerReferences(sessionStorage, WORLD, "plan-one", null, [planReference], null, "plan");
    const original = writeComposerReferences(sessionStorage, WORLD, RUN, null, [runReference], null, "play");
    render(<Harness parentPlanId="plan-one" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await screen.findByText("Original Plan answer");
    fireEvent.change(await screen.findByLabelText("Message DungeonBuddy"), { target: { value: "Question for the prepared scene" } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Switch surface" })); });
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Question for the prepared scene");
    expect(screen.getByRole("region", { name: "Play request references" })).toHaveTextContent(planReference.label);
    const openRunDraft = screen.getByRole("button", { name: "Open saved Run draft" });
    await waitFor(() => expect(openRunDraft).toBeEnabled());
    await act(async () => { fireEvent.click(openRunDraft); });
    await waitFor(() => expect(screen.getByRole("region", { name: "Play request references" })).toHaveTextContent(runReference.label));
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("");
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Temporary Run question" } });
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "" } });
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("");
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Return to Adventure draft" })); });
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveFocus();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Switch surface" })); });
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Question for the prepared scene");
    expect(readComposerReferences(sessionStorage, WORLD, RUN, "play")).toEqual(original);
  });

  it("submits shared adventure references with the admitted Run request", async () => {
    const references = [authoredRef("west-gate")];
    writeComposerReferences(sessionStorage, WORLD, "plan-one", null, references, null, "plan");
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(() => new Promise(() => {}));
    render(<Harness initial="play" parentPlanId="plan-one" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    fireEvent.change(composer, { target: { value: "What do we know about the gate?" } });
    const send = screen.getByRole("button", { name: "Send message" });
    await waitFor(() => expect(send).toBeEnabled());
    fireEvent.click(send);
    await waitFor(() => expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    const request = vi.mocked(postWorldPlayAgentTurn).mock.calls[0]![0];
    expect(request.primary_work.object_id).toBe(RUN);
    expect(request.authored_references).toEqual(authoredReferences(references));
    expect(readComposerReferences(sessionStorage, WORLD, "plan-one", "plan").submittedTurnId).toBe(request.turn_id);
  });

  it("keeps archived Run reference recovery reachable from the shared draft", async () => {
    const unreadable = "Retained Run reference bytes";
    sessionStorage.setItem(composerReferenceKey(WORLD, RUN, "play"), unreadable);
    await recoverComposerReferences(sessionStorage, WORLD, RUN, unreadable, "play");
    render(<Harness initial="play" parentPlanId="plan-one" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    fireEvent.click(await screen.findByRole("button", { name: "Open saved Run draft" }));
    const records = await screen.findByLabelText("Retained reference drafts");
    expect(records).toHaveTextContent(unreadable);
    fireEvent.click(screen.getByRole("button", { name: "Return to Adventure draft" }));
    expect(screen.queryByLabelText("Retained reference drafts")).not.toBeInTheDocument();
  });

  it("keeps one transcript and restores unsent drafts to their original Plan or Run", async () => {
    render(<Harness />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await screen.findByText("Original Plan answer");
    fireEvent.change(composer, { target: { value: "Rewrite this Plan scene" } });
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    expect(await screen.findByTestId("world-agent-conversation-host")).toBeInTheDocument();
    openConversationOptions();
    expect(screen.getByRole("button",{name:"Show Test World · Play · The Crossing · West Gate"})).toBeInTheDocument();
    expect(await screen.findByLabelText("Message DungeonBuddy")).toHaveValue("");
    expect(screen.getAllByRole("textbox")).toHaveLength(1);
    expect(screen.getByText("Original Plan answer")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "What happens at the gate?" } });
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    expect(await screen.findByLabelText("Message DungeonBuddy")).toHaveValue("Rewrite this Plan scene");
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    expect(await screen.findByLabelText("Message DungeonBuddy")).toHaveValue("What happens at the gate?");
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it.each(['exact', 'exact-removed', 'replaced-after-remount', 'other-edition', 'other-scene', 'failed', 'interrupted'] as const)("reconciles an uncertain Play turn after switching to Plan only for its exact basis: %s", async mode => {
    let phase: "initial" | "pending" | "completed" = "initial";
    let playTurnId = "";
    let submitted: WorldPlayAgentTurnRequestV1 | null = null;
    function contextForHistory() {
      const r = structuredClone(submitted!);
      if (mode === 'other-edition') r.primary_work.play_content_basis = { edition_revision: 1,
        edition_revision_id: '00000000-0000-4000-8000-000000000044', content_sha256: 'b'.repeat(64) };
      if (mode === 'other-scene') r.play_target.scene_id = 'scene:other';
      return nativePlayContextFixture(r, "Recovered Play answer");
    }
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async (_world, options) => {
      const key = submitted ? await expectedHistoryCorrelationKey(WORLD, playTurnId) : null;
      const turns = [
      {...turn("plan", 1, "Original Plan answer"),idempotency_key:'11111111-1111-4111-8111-000000000001'},
      ...(phase === "initial" ? [] : [{ ...turn("play", 2, "Recovered Play answer"),
        turn_id: playTurnId, idempotency_key:key!, user_text: "What happens next?", assistant_text: phase === "pending" || mode === 'failed' || mode === 'interrupted' ? null : "Recovered Play answer",
        lifecycle_status: phase === "pending" ? "running" as const : mode === 'failed' || mode === 'interrupted' ? mode : "completed" as const,
        ...(submitted ? { play_context: { ...contextForHistory(), delivery_replay: true,
          ...(phase === "pending" || mode === 'failed' || mode === 'interrupted' ? { completion: null,
            execution: { schema: 'dmb_agent_plan_world_graph_execution_projection_v1' as const,
              claimability: 'safe_to_reclaim_without_dispatch' as const, authorization_state: 'none' as const, automatic_redispatch: false as const } } : {}) }, provenance: nativePlayProvenanceFixture(contextForHistory()) } : {}) }]),
      ];
      return {...history(),schema:'dmb_agent_conversation_history_v3',turns:options?.beforeSequence === undefined
        ? turns : turns.filter(row=>row.sequence===options.beforeSequence!-1)};
    });
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(async (request) => {
      submitted = request;
      playTurnId = request.turn_id;
      phase = "pending";
      throw new Error("Connection lost after submit");
    });
    const view = render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: "What happens next?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await screen.findByText("Buddy is checking saved history for this reply.");
    const retained=`${legacyPendingKey(WORLD)}:retained:${playTurnId}`;
    await waitFor(() => expect(localStorage.getItem(retained)).not.toBeNull());
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    const pendingBytes = localStorage.getItem(retained);
    view.unmount();
    render(<Harness initial="plan" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
    await waitFor(() => expect(document.querySelector(`[data-turn-id="${playTurnId}"]`)).toHaveClass(
      "world-plan-agent-conversation__turn--running",
    ));
    // Only the second turn is running. Historical details for the first may arrive independently.
    expect(getWorldAgentConversationHistory).not.toHaveBeenCalledWith(WORLD, expect.objectContaining({limit:1,beforeSequence:3}));
    expect(localStorage.getItem(retained)).toBe(pendingBytes);
    if (mode === "replaced-after-remount") localStorage.setItem(retained,"replacement");
    if (mode === "exact-removed") {
      fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Keep the next Plan question" } });
      localStorage.removeItem(retained);
    }
    phase = "completed";
    fireEvent(window,new Event("focus"));
    if (mode === 'failed' || mode === 'interrupted') {
      await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled(), { timeout: 7000 });
      expect(screen.queryByText("Recovered Play answer")).not.toBeInTheDocument();
      await waitFor(()=>expect(screen.queryByText("Buddy is checking saved history for this reply.")).toBeNull(),{timeout:7000});
      expect(window.localStorage.getItem(canonicalPendingKey(WORLD,playTurnId))).toBeNull();
      expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${playTurnId}`)).toBe(pendingBytes);
    } else if (mode === 'exact' || mode === 'exact-removed') {
      await waitFor(() => expect(screen.getByText("Recovered Play answer")).toBeInTheDocument(), { timeout: 7000 });
      await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
      expect(screen.queryByText(/Connection lost after submit/)).not.toBeInTheDocument();
      await waitFor(()=>expect(localStorage.getItem(retained)).toBeNull());
      if (mode === "exact-removed") {
        await waitFor(() => expect(screen.getByRole("button", { name: "Send message" })).toBeEnabled());
        expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Keep the next Plan question");
      }
    } else {
      await waitFor(() => expect(screen.getByText("Recovered Play answer")).toBeInTheDocument(), { timeout: 7000 });
      expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled();
      if (mode === "replaced-after-remount") {
        await waitFor(()=>expect(getWorldAgentConversationHistory).toHaveBeenCalledWith(WORLD,
          expect.objectContaining({limit:1,beforeSequence:3,includeTurnCorrelation:true})));
        await waitFor(()=>expect(screen.queryByText("Buddy is checking saved history for this reply.")).toBeNull());
        expect(localStorage.getItem(retained)).toBe("replacement");
        fireEvent.change(screen.getByLabelText("Message DungeonBuddy"),{target:{value:"An unrelated question"}});
        await waitFor(()=>expect(screen.getByRole("button",{name:"Send message"})).toBeEnabled());
      } else expect(window.localStorage.getItem(retained)).toBe(pendingBytes);
    }
    await waitFor(() => expect(getWorldAgentConversationHistory).toHaveBeenCalledWith(WORLD,
      expect.objectContaining({limit:1,beforeSequence:3,includeTurnCorrelation:true})));
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
  });

  it.each(['build', 'play'] as const)('copies kept %s references only on explicit edit and retains the original', async surface => {
    const refs = surface === 'build' ? authoredReferences([authoredRef('original-box')]) : authoredReferences([{
      schema:'dmb_authored_source_reference_v1',managed_world_id:WORLD,native_world_id:'native',binding_version:1,
      knowledge_revision:'selected-revision',source_artifact_id:'source-20',source_revision_id:'saved-20',
      evidence_ref_id:'opening-20',content_sha256:'a'.repeat(64),selection_kind:'section',section_id:'b'.repeat(64),label:'Session 20 ending',
    }]);
    const page = surface === 'build' ? 'source-one' : RUN;
    writeComposerReferences(sessionStorage, WORLD, page, null, refs.references, null, surface);
    const send = surface === 'build' ? vi.mocked(postWorldBuildAgentTurn) : vi.mocked(postWorldPlayAgentTurn);
    send.mockRejectedValueOnce(new LiveApiError('Source context changed', 409, {code: surface === 'build' ? 'build_editor_context_changed' : 'authored_source_unavailable'}));
    render(<Harness initial={surface} buildBridge={surface === 'build' ? retryBridge() : undefined} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open'}));
    const input = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target: {value: 'Original reference question'}});
    fireEvent.click(screen.getByRole('button', {name: 'Send message'}));
    await waitFor(()=>expect(send).toHaveBeenCalledTimes(1));
    const request = send.mock.calls[0]![0], key = canonicalPendingKey(WORLD, request.turn_id), keptKey=`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
    await waitFor(()=>expect(localStorage.getItem(keptKey)).not.toBeNull());
    const bytes=localStorage.getItem(keptKey);
    openConversationOptions();
    const kept = await screen.findByLabelText('Requests kept for later');
    fireEvent.click(within(kept).getByText(/Kept for later/));
    const copy = within(kept).getByRole('button', {name: 'Edit a copy'});
    await waitFor(() => expect(copy).toBeEnabled());
    const previousDraft = readComposerReferences(sessionStorage, WORLD, page, surface);
    const newerRefs = refs.references.map(ref => ({...ref, label: 'Newer reference'}));
    const newerDraft = writeComposerReferences(sessionStorage, WORLD, page, previousDraft.serialized, newerRefs, null, surface);
    fireEvent.click(copy);
    expect(input).toHaveValue('');
    expect(readComposerReferences(sessionStorage, WORLD, page, surface)).toEqual(newerDraft);
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(bytes);
    sessionStorage.setItem(composerReferenceKey(WORLD, page, surface), previousDraft.serialized!);
    fireEvent.click(copy);
    expect(input).toHaveValue('Original reference question');
    expect(readComposerReferences(sessionStorage, WORLD, page, surface).references).toEqual(refs.references);
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(bytes);
    expect(send).toHaveBeenCalledTimes(1);
  });

  it.each(['build', 'play'] as const)('preserves a %s request when another tab opens before the first tab is rejected', async surface => {
    const send = surface === 'build' ? vi.mocked(postWorldBuildAgentTurn) : vi.mocked(postWorldPlayAgentTurn);
    let rejectFirst!: (reason: Error) => void;
    send.mockImplementationOnce(() => new Promise((_resolve, reject) => { rejectFirst = reject; }));
    const first = render(<Harness initial={surface} buildBridge={surface === 'build' ? retryBridge() : undefined} />);
    fireEvent.click(await within(first.container).findByRole('button', {name: 'Open'}));
    const input = await within(first.container).findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(input).toBeEnabled());
    fireEvent.change(input, {target: {value: 'Shared uncertain request'}});
    fireEvent.click(within(first.container).getByRole('button', {name: 'Send message'}));
    await waitFor(() => expect(send).toHaveBeenCalledTimes(1));
    const request = send.mock.calls[0]![0], key = canonicalPendingKey(WORLD, request.turn_id);
    const bytes = localStorage.getItem(key); expect(bytes).not.toBeNull();
    fireEvent.change(input, {target: {value: 'First tab newer draft'}});
    const second = render(<Harness initial={surface} buildBridge={surface === 'build' ? retryBridge() : undefined} />);
    fireEvent.click(await within(second.container).findByRole('button', {name: 'Open'}));
    const options = await within(second.container).findByTitle('Conversation options');
    fireEvent.click(options);
    const secondKept=await within(second.container).findByLabelText('Requests kept for later');
    fireEvent.click(within(secondKept).getByText(/Kept for later/));
    expect(send).toHaveBeenCalledTimes(1);
    await act(async () => rejectFirst(new LiveApiError('First tab denied', 403, {code: 'world_owner_unverified'})));
    await waitFor(() => expect(within(first.container).getByRole('button', {name: 'Send message'})).not.toHaveTextContent('Working…'));
    expect(input).toHaveValue('First tab newer draft');
    await waitFor(() => expect(localStorage.getItem(key)).toBeNull());
    const optionsFirst = within(first.container).getByTitle('Conversation options');
    fireEvent.click(optionsFirst);
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(bytes);
    expect(input).toHaveValue('First tab newer draft');
    const kept = await within(first.container).findByLabelText('Requests kept for later');
    fireEvent.click(within(kept).getByText(/Kept for later/));
    const editCopy = within(kept).getByRole('button', {name: 'Edit a copy'});
    expect(editCopy).toBeDisabled();
    fireEvent.change(input, {target: {value: ''}});
    await waitFor(() => expect(editCopy).toBeEnabled());
    fireEvent.click(editCopy);
    expect(input).toHaveValue('Shared uncertain request');
    expect(within(first.container).getByText(/sending again can repeat it/)).toBeInTheDocument();
    expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(bytes);
    expect(send).toHaveBeenCalledTimes(1);
    second.unmount(); first.unmount();
  });

  async function inspectKeptPlayRequest() {
    openConversationOptions();
    const retained = await screen.findByLabelText("Requests kept for later");
    fireEvent.click(within(retained).getByText(/Kept for later/));
    expect(screen.queryByRole('button',{name:/Restore request|Retry exact saved turn/})).toBeNull();
  }

  it("keeps an interrupted Play request available for inspection from Plan", async () => {
    let firstRequest: WorldPlayAgentTurnRequestV1 | null = null;
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(async (request) => {
      firstRequest = request;
      throw new Error("Connection closed before admission");
    });
    const view = render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: "What happens at the gate?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(()=>expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    const storageKey = `${legacyPendingKey(WORLD)}:retained:${firstRequest!.turn_id}`;
    await waitFor(() => expect(localStorage.getItem(storageKey)).not.toBeNull());
    const frozen = window.localStorage.getItem(storageKey);
    expect(JSON.parse(frozen ?? "null").request.graph_request).toEqual({ mode: "world", world_id: WORLD,
      campaign_id: null, revision_pin: null, focus: { kind: "none", session_id: null, campaign_id: null } });
    expect(JSON.parse(frozen ?? "null").request.play_target).toEqual({ beat_id: "beat:crossing",
      scene_id: "scene:west-gate", marker_grammar_version: "v2" });
    view.unmount();
    render(<Harness initial="plan" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    expect(window.localStorage.getItem(storageKey)).toBe(frozen);
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "My next draft" } });
    await waitFor(() => expect(screen.getByRole("button", { name: "Send message" })).toBeEnabled());
    await inspectKeptPlayRequest();
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("button", { name: "Retry exact saved turn" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("My next draft");
  });

  it.each([0, 3])("recovers the exact saved session edition basis %s without substituting the current head", async edition => {
    const basis = { edition_revision: edition, edition_revision_id: edition ? "00000000-0000-4000-8000-000000000099" : null, content_sha256: SHA };
    const request: WorldPlayAgentTurnRequestV1 = {
      schema: "dmb_agent_turn_request_v1", client_thread_id: "00000000-0000-4000-8000-000000000021", turn_id: "00000000-0000-4000-8000-000000000022",
      surface: { surface_id: "play", instance_id: "play-instance" }, owner_scope: { kind: "world", world_id: WORLD },
      primary_work: { kind: "run", object_id: RUN, expected_revision: 3, play_content_basis: basis },
      play_target: { beat_id: "beat:crossing", scene_id: "scene:west-gate", marker_grammar_version: "v2" },
      client_work_state: "saved_clean", graph_request: { mode: "world", world_id: WORLD, campaign_id: null,
        revision_pin: null, focus: { kind: "none", session_id: null, campaign_id: null } }, graph_selection: null, message: "Saved edition question",
    };
    const key = `dmb:world-play-pending-turn:v1:${encodeURIComponent(WORLD)}`;
    window.localStorage.setItem(key, JSON.stringify({ schema: "dmb_world_play_pending_turn_v1", request }));
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(async posted => playResponse(posted));
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await inspectKeptPlayRequest();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    const saved = localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`);
    expect(JSON.parse(saved!).request.primary_work.play_content_basis).toEqual(basis);
  });

  it("retains and refuses a retired graphless Play request without dispatch", async () => {
    const request = {
      schema: "dmb_agent_turn_request_v1",
      client_thread_id: "00000000-0000-4000-8000-000000000021",
      turn_id: "00000000-0000-4000-8000-000000000022",
      surface: { surface_id: "play", instance_id: "play-instance" },
      owner_scope: { kind: "world", world_id: WORLD },
      primary_work: { kind: "run", object_id: RUN, expected_revision: 3 },
      client_work_state: "saved_clean", graph_request: { mode: "none" },
      graph_selection: null, message: "Old saved Play question",
    };
    const storageKey = `dmb:world-play-pending-turn:v1:${encodeURIComponent(WORLD)}`;
    const serialized = JSON.stringify({ schema: "dmb_world_play_pending_turn_v1", request });
    window.localStorage.setItem(storageKey, serialized);
    const kept = {...nativePlayRequestFixture(), turn_id: "11111111-1111-4111-8111-111111111111",
      client_thread_id: "22222222-2222-4222-8222-222222222222", message: "Independently retained question"};
    window.localStorage.setItem(`${storageKey}:retained:${kept.turn_id}`,
      JSON.stringify({schema:"dmb_world_play_pending_turn_v1", request:kept}));
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(async (posted) => playResponse(posted));
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await screen.findByText(/saved Play request is malformed/i);
    openConversationOptions();
    const retained = await screen.findByLabelText("Requests kept for later");
    fireEvent.click(within(retained).getByText(/Kept for later/));
    expect(within(retained).getByText(kept.message)).toBeVisible();
    expect(window.localStorage.getItem(storageKey)).toBe(serialized);
    expect(screen.queryByRole("button", { name: "Retry exact saved turn" })).not.toBeInTheDocument();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it("preserves the exact native World for a saved Play request", async () => {
    const request: WorldPlayAgentTurnRequestV1 = {
      schema: "dmb_agent_turn_request_v1",
      client_thread_id: "00000000-0000-4000-8000-000000000031",
      turn_id: "00000000-0000-4000-8000-000000000032",
      surface: { surface_id: "play", instance_id: "play-instance" },
      owner_scope: { kind: "world", world_id: WORLD },
      primary_work: { kind: "run", object_id: RUN, expected_revision: 3, play_content_basis: { edition_revision: 0, edition_revision_id: null, content_sha256: SHA } },
      play_target: { beat_id: "beat:one", scene_id: "scene:gate", marker_grammar_version: "v2" },
      client_work_state: "saved_clean",
      graph_request: { mode: "world", world_id: WORLD, campaign_id: null,
        revision_pin: null, focus: { kind: "none", session_id: null, campaign_id: null } },
      graph_selection: null, message: "Saved Graph question",
    };
    const storageKey = legacyPendingKey(WORLD);
    const bytes = JSON.stringify({ schema: "dmb_world_play_pending_turn_v1", request });
    window.localStorage.setItem(storageKey, bytes);
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await inspectKeptPlayRequest();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    expect(window.localStorage.getItem(`${storageKey}:retained:${request.turn_id}`)).toBe(bytes);
    expect(playResponse(request).graph.world_id).toBe("native-world-one");
    expect(request.owner_scope.world_id).toBe(WORLD);
  });

  it.each(["Graph unavailable", "unavailable Graph receipt"])(
    "keeps the exact Play request without showing an answer or reposting when %s", async failure => {
      const post = vi.mocked(postWorldPlayAgentTurn);
      if (failure === "Graph unavailable") {
        post.mockRejectedValue(new LiveApiError("Native World binding unavailable", 503, { code: "graph_unavailable" }));
      } else {
        post.mockImplementation(async request => {
          const response = playResponse(request);
          return { ...response, graph: { ...response.graph, status: "unavailable" as const } };
        });
      }
      render(<Harness initial="play" />);
      fireEvent.click(await screen.findByRole("button", { name: "Open" }));
      const composer = await screen.findByLabelText("Message DungeonBuddy");
      await waitFor(() => expect(composer).toBeEnabled());
      fireEvent.change(composer, { target: { value: "What does the Graph say?" } });
      fireEvent.click(screen.getByRole("button", { name: "Send message" }));
      await waitFor(()=>expect(Object.keys(localStorage).some(key=>key.startsWith(legacyPendingKey(WORLD)+':retained:'))).toBe(true));
      expect(screen.queryByText("Original Play answer")).not.toBeInTheDocument();
      expect(post).toHaveBeenCalledTimes(1);
      const posted = post.mock.calls[0]![0];
      expect(posted.graph_request.mode).toBe("world");
      const key = `${legacyPendingKey(WORLD)}:retained:${posted.turn_id}`;
      expect(JSON.parse(localStorage.getItem(key) ?? "null")?.request).toEqual(posted);
      expect(pendingTurnEntries(localStorage, WORLD)).toEqual([]);
    },
  );

  it("does not expose a saved Play request after the selected World changes", async () => {
    vi.mocked(postWorldPlayAgentTurn).mockRejectedValue(new Error("Connection closed before admission"));
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: "Question for World one" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postWorldPlayAgentTurn).toHaveBeenCalledOnce());
    const request = vi.mocked(postWorldPlayAgentTurn).mock.calls[0][0];
    const storageKey = `dmb:world-play-pending-turn:v1:${encodeURIComponent(WORLD)}:retained:${request.turn_id}`;
    await waitFor(() => expect(window.localStorage.getItem(storageKey)).toContain("Question for World one"));
    const frozen = window.localStorage.getItem(storageKey);
    openConversationOptions();
    expect(await screen.findByLabelText("Requests kept for later")).toHaveTextContent("Question for World one");
    fireEvent.click(screen.getByRole("button", { name: "Switch World" }));
    await waitFor(() => expect(screen.queryByLabelText("Requests kept for later")).not.toBeInTheDocument());
    await waitFor(() => expect(screen.queryByRole("button", { name: "Retry exact saved turn" })).not.toBeInTheDocument());
    expect(window.localStorage.getItem(storageKey)).toBe(frozen);
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
  });

  it.each([
    [401, "local_session_required"], [403, "world_owner_unverified"],
  ])("releases a Play draft after a definite pre-dispatch refusal %s", async (status, code) => {
    vi.mocked(postWorldPlayAgentTurn).mockRejectedValue(new LiveApiError("Refused before provider dispatch", status, { code }));
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: "Ask about this Run" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Ask about this Run"));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
    expect(screen.queryByRole("button", { name: "Retry exact saved turn" })).not.toBeInTheDocument();
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
  });

  it.each([false, true])("releases an unadmitted stale Build request and preserves a newer draft: %s", async newerDraft => {
    let reject!: (error: Error) => void;
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(() => new Promise((_, fail) => { reject = fail; }));
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: "Propose an Economy section" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    if (newerDraft) fireEvent.change(composer, { target: { value: "My next thought" } });
    reject(new LiveApiError("The conversation changed since this request was prepared.", 409, { code: "build_editor_context_changed" }));
    await waitFor(() => expect(composer).toHaveValue(newerDraft ? "My next thought" : "Propose an Economy section"));
    await waitFor(() => expect(screen.getByRole("button", { name: "Send message" })).toBeEnabled());
    expect(localStorage.getItem(canonicalPendingKey(WORLD,vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0].turn_id))).toBeNull();
    expect(screen.queryByRole("button", { name: "Retry", exact: true })).not.toBeInTheDocument();
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

  it("shows authored context for a historical Play answer in the shared Build conversation", async () => {
    const row = turn("play", 1, "A useful arrival cue");
    row.provenance.primary_work.object_id = "00000000-0000-4000-8000-000000000070";
    row.provenance.supporting_work = [{ resolution: "resolved", kind: "dmb_play_runbook_v1",
      object_id: "00000000-0000-4000-8000-000000000071", revision: "9", content_sha256: SHA,
      object_revision: 9, work_revision_id: WORK_REVISION, revision_n: 2 }];
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),schema:'dmb_agent_conversation_history_v3',turns:[{...row,idempotency_key:'11111111-1111-4111-8111-000000000001'}]});
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await screen.findByText("A useful arrival cue");
    fireEvent.click(screen.getByText('Trace',{selector:'summary'}));
    await waitFor(()=>expect(document.querySelector('.world-plan-agent-conversation__evidence-trail')).not.toBeNull());
    const trail = document.querySelector<HTMLDetailsElement>(".world-plan-agent-conversation__evidence-trail")!;
    fireEvent.click(trail.querySelector("summary")!);
    expect(within(trail).getByRole("region", { name: "Authored Play context" })).toBeInTheDocument();
    expect(within(trail).getByRole("button", { name: "Open pinned Runbook" })).toBeInTheDocument();
    expect(within(trail).queryByText("No Graph citations were saved with this answer.")).not.toBeInTheDocument();
  });

  it.each(["plan", "play", "build"] as const)("defers %s readiness until Conversation options opens", async initial => {
    render(<Harness initial={initial} />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
    expect(getBuddyReadiness).not.toHaveBeenCalled();
    const options = openConversationOptions();
    expect(await within(options).findByText("Buddy · configured")).toBeVisible();
    expect(getBuddyReadiness).toHaveBeenCalledTimes(1);
    expect(getBuddyReadiness).toHaveBeenCalledWith(initial, expect.any(Boolean), WORLD);
    fireEvent.click(screen.getByTitle("Conversation options"));
    fireEvent(options, new Event("toggle"));
    openConversationOptions();
    fireEvent(options, new Event("toggle"));
    expect(getBuddyReadiness).toHaveBeenCalledTimes(1);
    fireEvent.click(within(options).getByText("Buddy · configured"));
    fireEvent.click(within(options).getByRole("button", { name: "Check readiness" }));
    await waitFor(() => expect(getBuddyReadiness).toHaveBeenCalledTimes(2));
  });

  it.each(["plan", "play", "build"] as const)("keeps %s draft editable while a prior request blocks sending", async initial => {
    render(<Harness initial={initial} />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(composer).toBeEnabled());
    expect(document.querySelector(".world-plan-agent-conversation__composer .buddy-readiness")).toBeNull();
    const readiness = document.querySelector(".buddy-readiness")!;
    expect(readiness).not.toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Seed newer pending request" }));
    expect(screen.queryByRole("button", { name: "Check saved request" })).not.toBeInTheDocument();
    expect(composer).toBeEnabled();
    fireEvent.change(composer, { target: { value: "Keep this next thought" } });
    fireEvent.keyDown(composer, { key: "Enter", code: "Enter" });
    expect(composer).toHaveValue("Keep this next thought");
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    expect(composer).toHaveValue("Keep this next thought");
  });

  it("keeps local session settings out of hosted Conversation options", async () => {
    const auth = vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
      status: "authenticated", subject: "owner", displayName: "Owner",
    });
    try {
      vi.mocked(postWorldPlayAgentTurn).mockRejectedValueOnce(new LiveApiError("Unauthorized", 401));
      render(<Harness initial="play" />);
      fireEvent.click(await screen.findByRole("button", { name: "Open" }));
      const input = await screen.findByLabelText("Message DungeonBuddy");
      await waitFor(() => expect(input).toBeEnabled());
      fireEvent.click(screen.getByTitle("Conversation options"));
      expect(screen.queryByRole("button", { name: "Settings", exact: true })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Connect local session" })).not.toBeInTheDocument();
      fireEvent.change(input, { target: { value: "Help with this page" } });
      fireEvent.click(screen.getByRole("button", { name: "Send message" }));
      const signIn = await screen.findByRole("link", { name: "Sign in to DungeonMind" });
      expect(signIn.getAttribute("href")).toContain("/api/auth/login?return_to=");
      expect(screen.queryByRole("button", { name: "Open Settings" })).not.toBeInTheDocument();
    } finally {
      auth.mockRestore();
    }
  });

  it("prepends a requested Play history page without moving the reader or duplicating turns", async () => {
    const messages = vi.mocked(readActiveConversationMessages), prior = messages.getMockImplementation();
    const readStatus = vi.fn((row: ReturnType<typeof turn>) => row.lifecycle_status);
    messages.mockImplementation(async (world,before) => {
      const page = before === undefined ? [turn("play",2,"Middle answer"),turn("play",3,"Latest answer")] : [turn("play",1,"Oldest answer")];
      return {schema:'dmb_active_conversation_messages_v4',world_id:world,conversation_state:'active',
        conversation_id:'11111111-1111-4111-8111-111111111111',active_conversation_id:'11111111-1111-4111-8111-111111111111',pointer_revision:1,
        messages:page.map(row=>({turn_id:row.turn_id,sequence:row.sequence,get status() { return readStatus(row); },user_text:row.user_text,assistant_text:row.assistant_text,
          citation_preview:null,reply_object:null,authored_references:null,revision:1,idempotency_key:`11111111-1111-4111-8111-${String(row.sequence).padStart(12,'0')}`,provenance:row.provenance})),
        next_before_sequence:before === undefined ? 2 : null};
    });
    try {
    render(<Harness initial="play"/>);
    fireEvent.click(await screen.findByRole("button",{name:"Open",exact:true}));
    await screen.findByText("Latest answer");
    expect(screen.getByText("Middle answer")).toBeVisible();
    const input = screen.getByLabelText("Message DungeonBuddy");
    readStatus.mockClear();
    fireEvent.change(input, {target: {value: "Unsent draft"}});
    expect(readStatus).not.toHaveBeenCalled();
    const viewport=screen.getByRole("log",{name:"Conversation messages"});
    Object.defineProperties(viewport,{
      clientHeight:{configurable:true,value:120},
      scrollHeight:{configurable:true,get:()=>200+viewport.querySelectorAll("article").length*80},
    });
    viewport.scrollTop=40;fireEvent.scroll(viewport);
    const before=viewport.scrollHeight;
    fireEvent.click(screen.getByRole("button",{name:"Load earlier messages"}));
    await screen.findByText("Oldest answer");
    expect(input).toHaveValue("Unsent draft");
    expect(readStatus).toHaveBeenCalled();
    expect(viewport.scrollTop).toBe(40+viewport.scrollHeight-before);
    expect(screen.getAllByText("Middle answer")).toHaveLength(1);
    expect(screen.queryByRole("button",{name:"Load earlier messages"})).toBeNull();
    expect(messages).toHaveBeenCalledWith(WORLD,2,expect.any(AbortSignal));
    expect(getWorldAgentConversationHistory).not.toHaveBeenCalled();
    } finally {
      messages.mockReset();
      if (prior) messages.mockImplementation(prior);
    }
  });

  it("uses the compact dock, loaded exchanges and conversation options in Play", async () => {
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([
      turn("plan", 1, "Older Plan answer"), turn("play", 2, "Latest Play answer"),
    ]));
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    expect(await screen.findByText("Latest Play answer")).toBeInTheDocument();
    expect(screen.getByText("Older Plan answer")).toBeVisible();
    expect(screen.queryByText(/Earlier conversation/)).not.toBeInTheDocument();
    expect(screen.getByText("Older Plan answer")).toBeInTheDocument();
    expect(screen.getByRole("log", { name: "Conversation messages" })).toBeInTheDocument();
    fireEvent.click(screen.getByTitle("Conversation options"));
    expect(screen.getByRole("button", { name: "Settings" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "New conversation" })).toBeInTheDocument();
  });

  it("offers hosted sign-in when New Conversation authorization fails", async () => {
    const auth = vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
      status: "authenticated", subject: "owner", displayName: "Owner",
    });
    try {
      vi.mocked(postWorldAgentNewConversation).mockRejectedValueOnce(new LiveApiError("Unauthorized", 401));
      render(<Harness initial="play" />);
      fireEvent.click(await screen.findByRole("button", { name: "Open" }));
      await screen.findByText("Original Plan answer");
      fireEvent.click(screen.getByTitle("Conversation options"));
      fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
      expect(await screen.findByRole("link", { name: "Sign in to DungeonMind" })).toBeInTheDocument();
      expect(screen.queryByText(/Reconnect in Settings/)).not.toBeInTheDocument();
    } finally {
      auth.mockRestore();
    }
  });

  it.each(["reopen","delete"] as const)("can %s a saved conversation without retrying a retained New Conversation command", async operation => {
    const pointer = history();
    const commandId = "55555555-5555-4555-8555-555555555555";
    const key = `dmb:world-agent-new-conversation:v1:${encodeURIComponent(WORLD)}:${commandId}`;
    const retained = JSON.stringify({schema:"dmb_world_pending_new_conversation_v1", worldId:WORLD, documentId:null,
      request:{schema:"dmb_agent_new_conversation_v1", command_id:commandId, expected_pointer_revision:pointer.pointer_revision,
        expected_active_conversation_id:pointer.active_conversation_id}});
    localStorage.setItem(key, retained);
    Object.defineProperty(HTMLDialogElement.prototype,"showModal",{configurable:true,value(this:HTMLDialogElement){this.setAttribute("open","");}});
    Object.defineProperty(HTMLDialogElement.prototype,"close",{configurable:true,value(this:HTMLDialogElement){this.removeAttribute("open");}});
    const savedId = "33333333-3333-4333-8333-333333333333";
    if (operation === "reopen") {
      vi.mocked(resumeConversation).mockImplementationOnce(async command => {
        vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({
          ...history([turn("play", 1, "Reopened saved answer")]), conversation_id:savedId,
          active_conversation_id:savedId, pointer_revision:command.expected_pointer_revision+1,
        });
        return {world_id:command.world_id,conversation_id:savedId,command_id:command.command_id,
          command_kind:"reopen",pointer_revision:command.expected_pointer_revision+1,active_conversation_id:savedId,
          recorded_at:"2026-10-24T00:00:00Z"};
      });
    } else {
      vi.mocked(changeConversationLifecycle).mockImplementationOnce(async (command, operation) => ({
        world_id:command.world_id, conversation_id:command.conversation_id, command_id:command.command_id,
        command_kind:operation, pointer_revision:command.expected_pointer_revision+1,
        active_conversation_id:command.expected_active_conversation_id, recorded_at:"2026-10-24T00:00:00Z",
      }));
    }
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button",{name:"Open",exact:true}));
    await waitFor(() => expect(screen.getByRole("button",{name:"New conversation",exact:true})).toBeEnabled());
    fireEvent.click(screen.getByRole("button",{name:"Conversation history"}));
    if (operation === "reopen") {
      const action = await screen.findByRole("button",{name:"Continue conversation"});
      await waitFor(()=>expect(action).toBeEnabled());
      fireEvent.click(action);
      expect(await screen.findByText("Reopened saved answer")).toBeVisible();
      expect(screen.queryByRole("dialog",{name:"Conversations"})).not.toBeInTheDocument();
      expect(screen.getByRole("textbox",{name:"Message DungeonBuddy"})).toBeEnabled();
      expect(resumeConversation).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
        world_id:WORLD,conversation_id:savedId,
        expected_pointer_revision:pointer.pointer_revision,expected_active_conversation_id:pointer.active_conversation_id,
      }));
      fireEvent.click(screen.getByRole("button",{name:"Seed newer pending request"}));
      fireEvent.click(screen.getByRole("button",{name:"Conversation history"}));
      const blocked = await screen.findByRole("button",{name:"Continue conversation"});
      expect(blocked).toBeDisabled();
      expect(blocked).toHaveAttribute("title","Wait for the current message to finish.");
      expect(resumeConversation).toHaveBeenCalledTimes(1);
    } else {
      fireEvent.click(await screen.findByRole("checkbox",{name:"Select Archived named work"}));
      const deleteSelected=screen.getByRole("button",{name:"Delete selected permanently"});
      expect(deleteSelected).toBeEnabled();
      fireEvent.click(deleteSelected);
      await waitFor(()=>expect(changeConversationLifecycle).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
        world_id:WORLD, conversation_id:"33333333-3333-4333-8333-333333333333",
        expected_pointer_revision:pointer.pointer_revision, expected_active_conversation_id:pointer.active_conversation_id,
      }),"delete"));
      expect(await screen.findByText("1 permanently deleted. 0 failed. 0 skipped.")).toBeVisible();
    }
    expect(localStorage.getItem(key)).toBe(retained);
    expect(postWorldAgentNewConversation).not.toHaveBeenCalled();
  });

  it("starts a World conversation from Play with the same saved-command path", async () => {
    vi.mocked(postWorldAgentNewConversation).mockImplementation(async (worldId, request) => {
      vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({ ...history(),
        conversation_id: "22222222-2222-4222-8222-222222222222", active_conversation_id: "22222222-2222-4222-8222-222222222222", pointer_revision: 2 });
      return { schema: "dmb_agent_new_conversation_response_v1", world_id: worldId,
        conversation_id: "22222222-2222-4222-8222-222222222222", active_conversation_id: "22222222-2222-4222-8222-222222222222", pointer_revision: request.expected_pointer_revision + 1 };
    });
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await screen.findByText("Original Plan answer");
    fireEvent.click(screen.getByTitle("Conversation options"));
    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    await waitFor(() => expect(postWorldAgentNewConversation).toHaveBeenCalledTimes(1));
    expect(vi.mocked(postWorldAgentNewConversation).mock.calls[0]?.[0]).toBe(WORLD);
    await waitFor(() => expect(screen.queryByText("Original Plan answer")).not.toBeInTheDocument());
    expect(screen.queryByText(/No messages yet/)).not.toBeInTheDocument();
    expect(screen.queryByText(/New World conversation confirmed/)).not.toBeInTheDocument();
  });

  it("keeps a local Plan proposal in the shared transcript while Play shows it read-only", async () => {
    render(<Harness />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await screen.findByText("Original Plan answer");
    fireEvent.click(screen.getByRole("button", { name: "Seed Plan proposal" }));
    expect(await screen.findByText("Rewrite the crossing scene")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    expect(await screen.findByText("Rewrite the crossing scene")).toBeInTheDocument();
    expect(screen.getByText("Return to Plan to review or apply this proposal.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Apply changes" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    expect(await screen.findByText("Rewrite the crossing scene")).toBeInTheDocument();
  });

  it("freezes the admitted Play request and shows its late reply on Plan without redispatch", async () => {
    let release!: (value: Awaited<ReturnType<typeof postWorldPlayAgentTurn>>) => void;
    const deferred = new Promise<Awaited<ReturnType<typeof postWorldPlayAgentTurn>>>((resolve) => { release = resolve; });
    vi.mocked(postWorldPlayAgentTurn).mockReturnValue(deferred);
    const mounted = render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: "What happens now?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    const request = vi.mocked(postWorldPlayAgentTurn).mock.calls[0]?.[0] as WorldPlayAgentTurnRequestV1;
    expect(request).toMatchObject({ surface: { surface_id: "play", instance_id: "play-instance" },
      owner_scope: { kind: "world", world_id: WORLD },
      primary_work: { kind: "run", object_id: RUN, expected_revision: 3 },
      graph_request: { mode: "world", world_id: WORLD, campaign_id: null, revision_pin: null,
        focus: { kind: "none", session_id: null, campaign_id: null } }, graph_selection: null });
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([
      turn("plan", 1, "Original Plan answer"), turn("play", 2, "Original Play answer"),
    ]));
    release(playResponse(request));
    await waitFor(() => expect(screen.getByText("Original Play answer")).toBeInTheDocument());
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Close conversation" }));
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await waitFor(() => expect(screen.getByText("Original Play answer")).toBeInTheDocument());
    mounted.unmount();
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await waitFor(() => expect(screen.getByText("Original Play answer")).toBeInTheDocument());
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
  });

  it("keeps a deferred Plan answer pinned to its Plan when it arrives in Play", async () => {
    let release!: (value: Awaited<ReturnType<typeof postWorldPlanAgentTurn>>) => void;
    vi.mocked(postWorldPlanAgentTurn).mockReturnValue(new Promise((resolve) => { release = resolve; }));
    render(<Harness />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await screen.findByText("Original Plan answer");
    await disablePlanWorldFacts();
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: "What changed in the Plan?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    const request = vi.mocked(postWorldPlanAgentTurn).mock.calls[0]![0];
    expect(request).toMatchObject({ surface: { surface_id: "plan", instance_id: "plan-instance" },
      primary_work: { kind: "plan", object_id: "plan-one", expected_revision: 7,
        expected_revision_n: 2, expected_content_sha256: SHA }, graph_request: { mode: "none" } });
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    const lateTurn = { ...turn("plan", 2, "Late Plan answer"), turn_id: request.turn_id,
      user_text: request.message, provenance: { ...turn("plan", 2, "Late Plan answer").provenance,
        surface_instance_id: request.surface.instance_id,
        primary_work: { resolution: "resolved" as const, kind: "plan", object_id: "plan-one",
          revision: "7", content_sha256: SHA, object_revision: 7, work_revision_id: WORK_REVISION,
          revision_n: 2 } } };
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([turn("plan", 1, "Original Plan answer"), lateTurn]));
    release(planResponse(request));
    expect(await screen.findByText("Late Plan answer")).toBeInTheDocument();
    expect(screen.getByTestId("world-agent-conversation-host")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {name: "Switch surface"}));
    await screen.findByText("Saved Plan");
    expect(screen.queryByText(/Message not sent. Review this draft/)).toBeNull();
    expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1);
  });

  it("blocks an unadmitted Run and isolates a replacement World", async () => {
    render(<Harness initial="play" admitted={false} />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    expect(await screen.findByLabelText("Message DungeonBuddy")).toBeDisabled();
    expect(await screen.findByText("Original Plan answer")).toBeInTheDocument();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Switch World" }));
    await waitFor(() => expect(screen.queryByText("Original Plan answer")).not.toBeInTheDocument());
  });

  it.each([false,true])("keeps failed draft memory and warning through actual keyed World remounts: blocked=%s",async blocked=>{
    if(blocked)sessionStorage.setItem('dmb:conversation-composer-drafts:v1:A','unknown bytes');
    function DraftProbe(){
      const state=useWorldAgentConversationState()!;
      return <><textarea aria-label="Draft probe" value={state.composerDrafts['build:doc']??''}
        onChange={event=>state.setComposerDrafts(d=>({...d,'build:doc':event.target.value}))}/>
        <span role="status">{state.composerDraftWarning}</span></>;
    }
    function Fixture({world}:{world:string}){
      return <AgentInteractionProvider><WorldAgentConversationProvider key={world} worldId={world}><DraftProbe/></WorldAgentConversationProvider></AgentInteractionProvider>;
    }
    const view=render(<Fixture world="A"/>);
    const write=Storage.prototype.setItem;
    const denied=vi.spyOn(Storage.prototype,'setItem').mockImplementation(function(key,value){
      if(this===window.sessionStorage)throw new DOMException('quota','QuotaExceededError');
      return write.call(this,key,value);
    });
    try{
      fireEvent.change(screen.getByLabelText('Draft probe'),{target:{value:'Unsent memory-only thought'}});
      const warning=screen.getByRole('status').textContent;
      expect(warning).toBeTruthy();
      denied.mockRestore();
      view.rerender(<Fixture world="B"/>);
      expect(screen.getByLabelText('Draft probe')).toHaveValue('');
      view.rerender(<Fixture world="A"/>);
      expect(screen.getByLabelText('Draft probe')).toHaveValue('Unsent memory-only thought');
      expect(screen.getByRole('status').textContent).toBe(warning);
      if(blocked)expect(sessionStorage.getItem('dmb:conversation-composer-drafts:v1:A')).toBe('unknown bytes');
    }finally{denied.mockRestore();}
  });

  it.each(["plan", "play", "build"] as const)("restores complete unsent %s text after remount without sending it", async initial => {
    const mounted=render(<Harness initial={initial}/>);
    fireEvent.click(await screen.findByRole("button",{name:"Open",exact:true}));
    const input=await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(()=>expect(input).toBeEnabled());
    const text="  A next thought 🕯️\nKeep the exact wording.  ";
    fireEvent.change(input,{target:{value:text}});
    mounted.unmount();
    render(<Harness initial={initial}/>);
    fireEvent.click(await screen.findByRole("button",{name:"Open",exact:true}));
    await waitFor(()=>expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue(text));
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it("keeps the composer usable and warns when its tab recovery write fails",async()=>{
    const write=Storage.prototype.setItem;
    const denied=vi.spyOn(Storage.prototype,'setItem').mockImplementation(function(key,value){
      if(this===window.sessionStorage&&key.startsWith('dmb:conversation-composer-drafts:'))throw new DOMException('quota','QuotaExceededError');
      return write.call(this,key,value);
    });
    try{
      render(<Harness initial="build"/>);
      fireEvent.click(await screen.findByRole("button",{name:"Open",exact:true}));
      const input=await screen.findByLabelText("Message DungeonBuddy");
      await waitFor(()=>expect(input).toBeEnabled());
      fireEvent.change(input,{target:{value:'Keep this text in memory'}});
      expect(input).toHaveValue('Keep this text in memory');
      expect(await screen.findByText(COMPOSER_DRAFT_WRITE_WARNING)).toBeVisible();
      expect(screen.getByRole("button",{name:"Send message"})).toBeEnabled();
    }finally{denied.mockRestore();}
  });

  it("retains each Plan draft in its own document slot while another Plan opens blank", async () => {
    render(<Harness />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    fireEvent.change(composer, { target: { value: "Rewrite this Plan scene" } });
    fireEvent.click(screen.getByRole("button", { name: "Switch Plan document" }));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue(""));
    fireEvent.click(screen.getByRole("button", { name: "Switch Plan document" }));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Rewrite this Plan scene"));
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
  });
  it("retains an unsent Play question while the session note save gate unmounts transport", async () => {
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: "Keep my unsent scene question" } });
    fireEvent.click(screen.getByRole("button", { name: "Use session copy" }));
    await screen.findByRole("status", { name: "Play conversation unavailable" });
    expect(screen.queryByLabelText("Message DungeonBuddy")).not.toBeInTheDocument();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Use session copy" }));
    await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Keep my unsent scene question"));
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it("proposes a scene from Play chat, reviews media/table/callout content, and applies only a guarded session save", async () => {
    const markdown = '<!-- dmb-playable-element:v2 kind=beat id=beat:road -->\n## Road\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->\n### Gate\n\nOriginal scene.\n\n![Gate map](dmb-media:dddddddd-dddd-4ddd-8ddd-dddddddddddd "dmb-image:v1 width=30 collapsed=true")\n';
    const runId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
    const origin = { playable_artifact_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", playable_revision: 1,
      playable_work_revision_id: WORK_REVISION, playable_content_sha256: await contentSha256(markdown) };
    const content: PlayRunContent = { schema_version: "dmb_world_play_run_content_v1", world_id: WORLD, run_id: runId,
      origin, source: "pinned", edition_revision: 0, edition_revision_id: null, markdown, content_sha256: origin.playable_content_sha256,
      committed_at: "2026-10-18T00:00:00Z", structure_sha256: SHA, observed_run_revision: 3 };
    const before = '\nOriginal scene.\n\n![Gate map](dmb-media:dddddddd-dddd-4ddd-8ddd-dddddddddddd "dmb-image:v1 width=30 collapsed=true")\n';
    const replacement = '\nRevised scene.\n\n| Object | State |\n| --- | --- |\n| Lantern | Lit |\n\n> [!READ-ALOUD]\n> The blue lantern glows.\n\n![Gate map](dmb-media:dddddddd-dddd-4ddd-8ddd-dddddddddddd "dmb-image:v1 width=60 collapsed=true")\n';
    const candidate = markdown.slice(0, markdown.length-before.length)+replacement;
    const record: PlaySceneEditRecord = { schema_version: "dmb_play_scene_edit_proposal_v1", world_id: WORLD, run_id: runId,
      proposal_id: "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee", instruction: "Revise the scene", status: "ready", failure_code: null,
      created_at: "2026-10-18T01:00:00Z", updated_at: "2026-10-18T01:00:00Z",
      basis: { run_revision: 3, scene_id: "scene:gate", content_basis: { edition_revision: 0, edition_revision_id: null, content_sha256: content.content_sha256 }, origin, scene_note_sha256: null },
      result: { schema_version: "dmb_play_scene_edit_result_v1", before_markdown: before, replacement_markdown: replacement, candidate_markdown: candidate, candidate_sha256: await contentSha256(candidate),
        body_start_utf8: new TextEncoder().encode(markdown.slice(0, markdown.length-before.length)).length, body_end_utf8: new TextEncoder().encode(markdown).length,
        summary: "A clearer gate scene.", assumptions: [], model: "test", model_observed: true, model_latency_ms: 1, wall_latency_ms: 2 } };
    let finishProposal!: (record: PlaySceneEditRecord) => void;
    vi.mocked(proposePlaySceneEdit).mockReturnValue(new Promise(resolve => { finishProposal = resolve; }));
    vi.mocked(listPlaySceneEdits).mockResolvedValue([]);
    vi.mocked(getWorldPlayRunContent).mockResolvedValue({ ...content, source: "edition", edition_revision: 1,
      edition_revision_id: record.proposal_id, markdown: candidate, content_sha256: record.result!.candidate_sha256 });
    vi.mocked(putWorldPlayRunContentCommand).mockImplementation(async (_run, _world, commandId, request) => ({
      schema_version: "dmb_world_play_run_content_receipt_v1", world_id: WORLD, run_id: runId, command_id: commandId,
      request_sha256: await sha256Hex(canonicalJson({ world_id: WORLD, run_id: runId, command_id: commandId, ...request })), origin,
      expected_edition_revision: 0, expected_content_sha256: content.content_sha256, accepted_edition_revision: 1,
      accepted_edition_revision_id: record.proposal_id, accepted_content_sha256: record.result!.candidate_sha256,
      committed_at: "2026-10-18T01:00:00Z", observed_run_revision: 3 }));
    render(<Harness initial="play" editContent={content} />);
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.click(screen.getByTitle("Conversation options"));
    fireEvent.click(screen.getByRole("button", { name: "Propose scene edit", exact: true }));
    fireEvent.change(composer, { target: { value: "Revise the scene" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message", exact: true }));
    await waitFor(() => expect(proposePlaySceneEdit).toHaveBeenCalledTimes(1));
    expect(screen.getByRole("button", { name: "New conversation" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Send message", exact: true })).toBeDisabled();
    fireEvent.change(composer, { target: { value: "A newer draft" } });
    await act(async () => finishProposal(record));
    expect(await screen.findByText("A clearer gate scene.")).toBeInTheDocument();
    expect(composer).toHaveValue("A newer draft");
    await waitFor(() => expect(screen.getByRole("button", { name: "New conversation" })).toBeEnabled());
    let finishLate!: (record: PlaySceneEditRecord) => void;
    vi.mocked(listPlaySceneEdits).mockResolvedValue([record]);
    vi.mocked(proposePlaySceneEdit).mockReturnValueOnce(new Promise(resolve => { finishLate = resolve; }));
    vi.useFakeTimers();
    try {
      fireEvent.click(screen.getByRole("button", { name: "Send message", exact: true }));
      expect(proposePlaySceneEdit).toHaveBeenCalledTimes(2);
      await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });
      expect(screen.getByRole("button", { name: "New conversation" })).toBeEnabled();
      expect(composer).toHaveValue("A newer draft");
      expect(screen.getByText(/scene edit is still taking longer than expected/)).toBeInTheDocument();
    } finally { vi.useRealTimers(); }
    let rejectPlan!: (error: Error) => void;
    vi.mocked(postWorldPlanAgentTurn).mockImplementationOnce(() => new Promise((_resolve, reject) => { rejectPlan = reject; }));
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    const planComposer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(planComposer).toBeEnabled());
    fireEvent.change(planComposer, { target: { value: "A separate Plan request" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message", exact: true }));
    await waitFor(() => expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    await act(async () => finishLate(record));
    expect(screen.getByRole("button", { name: "New conversation" })).toBeDisabled();
    await act(async () => rejectPlan(new Error("Plan request interrupted")));
    fireEvent.click(screen.getByRole("button", { name: "Switch surface" }));
    expect(await screen.findByText("A clearer gate scene.")).toBeInTheDocument();
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("A newer draft");
    expect(screen.getByRole("table")).toHaveTextContent("Lantern");
    expect(screen.getByText("The blue lantern glows.")).toBeInTheDocument();
    expect(document.querySelector('[data-media-asset-id="dddddddd-dddd-4ddd-8ddd-dddddddddddd"]')).not.toBeNull();
    expect(putWorldPlayRunContentCommand).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Apply to session copy" }));
    await waitFor(() => expect(putWorldPlayRunContentCommand).toHaveBeenCalledOnce());
    expect(vi.mocked(putWorldPlayRunContentCommand).mock.calls[0][3]).toMatchObject({ expected_run_revision: 3, markdown: candidate, expected_origin: origin });
    await waitFor(() => expect(screen.queryByRole("status", { name: "Play conversation unavailable" })).not.toBeInTheDocument());
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    expect(content.markdown).toBe(markdown);
  });

  it("unmounts Play transport for a session copy and ignores a late history result", async () => {
    let resolve!: (value: WorldAgentConversationHistoryResponseV1) => void;
    vi.mocked(getWorldAgentConversationHistory).mockReturnValue(new Promise(done => { resolve = done; }));
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    await waitFor(() => expect(getWorldAgentConversationHistory).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "Use session copy" }));
    expect(await screen.findByRole("status", { name: "Play conversation unavailable" })).toHaveTextContent("temporarily unavailable");
    await act(async () => resolve(history([turn("play", 2, "Late original-pin reply")])));
    expect(screen.queryByLabelText("Message DungeonBuddy")).not.toBeInTheDocument();
    expect(screen.queryByText("Late original-pin reply")).not.toBeInTheDocument();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it("does not revive a session-copy composer when an original-pin in-flight reply arrives", async () => {
    let resolve!: (value: Awaited<ReturnType<typeof postWorldPlayAgentTurn>>) => void;
    vi.mocked(postWorldPlayAgentTurn).mockReturnValue(new Promise(done => { resolve = done; }));
    render(<Harness initial="play" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open" }));
    const composer = await screen.findByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: "Original pin question" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postWorldPlayAgentTurn).toHaveBeenCalledOnce());
    const request = vi.mocked(postWorldPlayAgentTurn).mock.calls[0][0];
    fireEvent.click(screen.getByRole("button", { name: "Use session copy" }));
    await screen.findByRole("status");
    await act(async () => resolve(playResponse(request)));
    expect(screen.queryByLabelText("Message DungeonBuddy")).not.toBeInTheDocument();
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("button", { name: /retry.*request/i })).not.toBeInTheDocument();
  });

  it.each(['plan','play','build'] as const)('renders sealed Rules history and source controls on %s without losing the composer', async initial => {
    const { context, answer, capsule } = rulesAnswerFixture();
    const b = context.accepted_binding;
    const row = { ...turn('play', 1, answer), schema: 'dmb_agent_conversation_history_mixed_turn_v1' as const,
      turn_id: b.turn_id, idempotency_key: '66666666-6666-4666-8666-666666666666', rules_context: context };
    const page = { ...history(), schema: 'dmb_agent_conversation_history_v4' as const,
      conversation_id: b.conversation_id, active_conversation_id: b.conversation_id, turns: [row] };
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(page);
    vi.mocked(getHistoricalRulesPassage).mockResolvedValue(capsule);
    render(<Harness initial={initial} />);
    fireEvent.click(await screen.findByRole('button', { name: 'Open' }));
    await screen.findAllByText(answer);
    const composer = await screen.findByLabelText('Message DungeonBuddy');
    fireEvent.change(composer, { target: { value: 'Keep this unsent draft' } });
    expect(getHistoricalRulesPassage).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('Trace', {selector:'summary'}));
    fireEvent.click(await screen.findByText('Rules references', { selector: 'summary' }));
    fireEvent.click(await screen.findByRole('button', { name: /Inspect Rules source/ }));
    expect(await screen.findByRole('region', { name: 'Cited rules passage' })).toHaveTextContent(capsule.support.excerpt_text);
    expect(getHistoricalRulesPassage).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText('Message DungeonBuddy')).toBe(composer);
    expect(composer).toHaveValue('Keep this unsent draft');
    fireEvent.click(screen.getByRole('button', { name: /^(Close conversation|Close chat|Collapse)$/ }));
    expect(screen.queryByRole('region', { name: 'Cited rules passage' })).not.toBeInTheDocument();
    fireEvent.click(await screen.findByRole('button', { name: 'Open' }));
    expect(getHistoricalRulesPassage).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Keep this unsent draft');
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it('keeps Rules text alongside an independently approved Build base answer', async () => {
    const base = await buildGraphContext();
    const { context, answer, ruleText } = rulesAnswerFixture(base), b = context.accepted_binding;
    const authority = base.receipt.graph_authority;
    const ref = (kind: string, object_id: string, revision: string) => ({ resolution: 'resolved' as const, kind, object_id, revision,
      content_sha256: null, object_revision: null, work_revision_id: null, revision_n: null });
    const original = turn('plan', 1, answer);
    const row = { ...original, schema: 'dmb_agent_conversation_history_mixed_turn_v1' as const,
      turn_id: b.turn_id, idempotency_key: '66666666-6666-4666-8666-666666666666', rules_context: context,
      provenance: { ...original.provenance, surface_id: 'build', surface_instance_id: 'build-instance',
        supporting_work: [ref('dmb_build_source_visibility_v1', base.receipt.source_basis.visibility, '1'),
          ref('dmb_build_graph_binding_v1', authority.native_world_id, String(authority.binding_version)),
          ref('world_graph_revision', authority.native_world_id, authority.graph_revision)],
        primary_work: { resolution: 'resolved' as const, kind: 'build', object_id: 'source-one', revision: '2', content_sha256: SHA,
          object_revision: null, work_revision_id: null, revision_n: null } } };
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({ ...history(), schema: 'dmb_agent_conversation_history_v4',
      conversation_id: b.conversation_id, active_conversation_id: b.conversation_id, turns: [row] });
    render(<Harness initial='plan' />);
    fireEvent.click(await screen.findByRole('button', { name: 'Open' }));
    await waitFor(() => expect(document.querySelector('.world-plan-agent-conversation__message--assistant .world-plan-agent-answer')).toHaveTextContent(ruleText));
    const visibleAnswer = document.querySelector('.world-plan-agent-conversation__message--assistant .world-plan-agent-answer');
    expect(visibleAnswer).toBeVisible();
    expect(visibleAnswer).toHaveTextContent(base.completion!.answer_segments[0].text);
    expect(getHistoricalRulesPassage).not.toHaveBeenCalled();
  });

  it.each(['text','world','conversation','seal'] as const)('rejects mismatched mixed history %s before displaying source controls', async kind => {
    const { context, answer } = rulesAnswerFixture(), b = context.accepted_binding;
    const row = { ...turn('play', 1, answer), schema: 'dmb_agent_conversation_history_mixed_turn_v1' as const,
      turn_id: b.turn_id, idempotency_key: '66666666-6666-4666-8666-666666666666', rules_context: context };
    if (kind === 'text') row.assistant_text += ' changed';
    if (kind === 'world') b.world_id = 'other-world';
    if (kind === 'conversation') b.conversation_id = b.turn_id;
    if (kind === 'seal') context.accepted_binding_sha256 = '0'.repeat(64);
    else context.accepted_binding_sha256 = fixtureHash(rulesCanonical(b));
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({ ...history(), schema: 'dmb_agent_conversation_history_v4',
      conversation_id: '11111111-1111-4111-8111-111111111111', active_conversation_id: '11111111-1111-4111-8111-111111111111', turns: [row] });
    render(<Harness initial='play' />);
    fireEvent.click(await screen.findByRole('button', { name: 'Open' }));
    await screen.findByText(row.user_text);
    fireEvent.click(screen.getByText('Trace', {selector:'summary'}));
    await screen.findByText('Reply details contained an invalid Graph-context receipt. The saved message and page suggestion were kept.');
    expect(screen.queryByText('Rules references')).not.toBeInTheDocument();
    expect(getHistoricalRulesPassage).not.toHaveBeenCalled();
  });

  it.each(['approved','unclaimed','bad_seal','bad_owner'] as const)('validates a live mixed Build reply before settling recovery: %s', async mode => {
    const base = await buildGraphContext();
    const fixture = mode === 'approved' ? rulesAnswerFixture(base) : rulesUnclaimedFixture(base), context = fixture.context, b = context.accepted_binding;
    const current: WorldAgentConversationHistoryResponse = history();
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(async request => {
      const { play_context: _unusedNativeContext, ...reply } = playResponse({ ...nativePlayRequestFixture(), client_thread_id: request.client_thread_id, turn_id: request.turn_id });
      const contextForReply = structuredClone(context);
      if (mode === 'bad_seal') contextForReply.accepted_binding_sha256 = '0'.repeat(64);
      const conversation = { ...reply.conversation, conversation_id: mode === 'bad_owner' ? b.turn_id : b.conversation_id };
      return { ...reply, schema: 'dmb_agent_rules_turn_response_v1', surface: { ...reply.surface, surface_id: 'build', instance_id: 'build-instance' },
        primary_work: { ...reply.primary_work, kind: 'build', object_id: 'source-one', revision_used: 2, expected_revision: 2 },
        client_work_state_reported: request.client_work_state, conversation,
        graph: base ? { ...reply.graph, world_id: base.receipt.graph_authority.native_world_id, revision_id: base.receipt.graph_authority.graph_revision } : reply.graph,
        answer: { ...reply.answer, text: fixture.answer, graph_grounded: b.graph_used }, rules_context: contextForReply };
    });
    render(<Harness initial='build' />);
    fireEvent.click(await screen.findByRole('button', { name: 'Open' }));
    const composer = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: 'Discuss the source and occupied space.' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
    await waitFor(() => expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const storageKey = canonicalPendingKey(WORLD,vi.mocked(postWorldBuildAgentTurn).mock.calls[0]![0].turn_id);
    if (mode === 'bad_seal' || mode === 'bad_owner') {
      await screen.findByText('The Rules reply did not match its accepted answer and sources. Buddy will check saved history.');
      expect(localStorage.getItem(storageKey)).not.toBeNull();
    } else {
      await waitFor(() => expect(pendingTurnEntries(localStorage,WORLD)).toEqual([]));
      expect(localStorage.getItem(storageKey)).toBeNull();
      expect(screen.queryByText(/Rules reply did not match/)).not.toBeInTheDocument();
    }
    expect(getHistoricalRulesPassage).not.toHaveBeenCalled();
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

  it('rehydrates native Play synthesis with separate note and reflection links',async()=>{
    const request=nativePlayRequestFixture();request.primary_work.object_id='22222222-2222-4222-8222-222222222222';
    const base=nativePlayContextFixture(request);
    const text='The rehearsal kept the decision open; the reflection proposes talking next.';
    base.completion={schema:'dmb_surface_evidence_completion_v4',surface_id:'play',context_receipt_sha256:base.receipt.context_receipt_sha256,
      answer_basis:'mixed_evidence',answer_context_status:'authored_grounded',citation_map:null,source_citations:[],native_source_citations:[],answer_segments:[
        {kind:'session_summary',text,supports:[0,1].map(i=>({kind:'authored_excerpt' as const,text:'Saved source text.',source_kind:'session' as const,
          source_name:'Saved rehearsal',object_id:base.receipt.play_basis.run_id,revision:'4',body_sha256:'b'.repeat(64),owner_sha256:'c'.repeat(64),
          source_handle:'q'+'a'.repeat(64),block_handle:'b'+String(i+3).repeat(64),partition_version:'markdown_source_blocks_v1' as const,
          byte_start:0,byte_end:18,block_sha256:'b'.repeat(64),entry_identity:String(i+1).repeat(64),source_ordinal:i,
          entry_kind:i?'closing_reflections' as const:'scene_note' as const,element_id:i?null:'scene:gate',checkpoint_content_sha256:base.receipt.play_basis.content_sha256}))}]};
    const row={...turn('play',1,text),play_context:base,provenance:nativePlayProvenanceFixture(base)};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),schema:'dmb_agent_conversation_history_v3',turns:[{...row,idempotency_key:'11111111-1111-4111-8111-000000000001'}]});
    render(<Harness initial="play"/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    fireEvent.click(await screen.findByText('Trace',{selector:'summary'}));
    expect(await screen.findByLabelText('Saved session summary')).toHaveTextContent(text);
    expect(screen.getByRole('link',{name:'1'})).toHaveAttribute('title','Saved rehearsal · Scene notes');
    expect(screen.getByRole('link',{name:'2'})).toHaveAttribute('title','Saved rehearsal · Closing reflections');
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it.each(['plan','play'] as const)('rehydrates quoted Play evidence on %s with the same source authority',async initial=>{
    const base=nativePlayContextFixture(nativePlayRequestFixture());
    const entry=base.receipt.play_sources.entries[0]!;
    const text='Frozen Play quotation.';
    base.completion={schema:'dmb_surface_evidence_completion_v1',surface_id:'play',context_receipt_sha256:base.receipt.context_receipt_sha256,
      answer_basis:'mixed_evidence',answer_context_status:'authored_grounded',citation_map:null,source_citations:[],answer_segments:[
        {kind:'authored_quote',text,source_kind:'play',source_handle:entry.source_id,source_name:'Saved Play scene',
          object_id:entry.locator.run_id,revision:String(entry.locator.run_revision),body_sha256:entry.text_sha256,owner_sha256:entry.payload_sha256}]};
    const row={...turn('play',1,text),play_context:base,provenance:nativePlayProvenanceFixture(base)};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(),schema:'dmb_agent_conversation_history_v3',turns:[{...row,idempotency_key:'11111111-1111-4111-8111-000000000001'}]});
    render(<Harness initial={initial}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    if (initial === 'plan') {
      fireEvent.click(await screen.findByRole('button', {name:'Show citations'}));
    } else {
      fireEvent.click(await screen.findByText('Trace',{selector:'summary'}));
    }
    const attribution = await screen.findByText('Saved Play scene · quoted excerpt');
    expect(Boolean(attribution.closest('details'))).toBe(initial !== 'plan');
    expect((await screen.findByText(text)).closest('blockquote')).not.toBeNull();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
  });

  it.each(['plan', 'play', 'build'] as const)('hosts native Play mixed evidence on %s without source reads or composer replacement', async initial => {
    const base = nativePlayContextFixture(nativePlayRequestFixture(), 'The saved scene note describes the crossing.');
    const f = rulesAnswerFixture(base), b = f.context.accepted_binding;
    const row = { ...turn('play', 1, f.answer), schema: 'dmb_agent_conversation_history_mixed_turn_v1' as const,
      turn_id: b.turn_id, idempotency_key: '66666666-6666-4666-8666-666666666666', rules_context: f.context,
      provenance: nativePlayProvenanceFixture(base) };
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({ ...history(), schema: 'dmb_agent_conversation_history_v4',
      conversation_id: b.conversation_id, active_conversation_id: b.conversation_id, turns: [row] });
    vi.mocked(getHistoricalRulesPassage).mockResolvedValue(f.capsule);
    render(<Harness initial={initial} />);
    fireEvent.click(await screen.findByRole('button', { name: 'Open' }));
    await screen.findByText(/saved scene note describes the crossing/);
    const composer = await screen.findByLabelText('Message DungeonBuddy');
    fireEvent.change(composer, { target: { value: 'Keep this surface draft' } });
    expect(getHistoricalRulesPassage).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('Trace', {selector:'summary'}));
    fireEvent.click(await screen.findByText('Rules references', { selector: 'summary' }));
    fireEvent.click(await screen.findByRole('button', { name: /Inspect Rules source/ }));
    expect(await screen.findByRole('region', { name: 'Cited rules passage' })).toHaveTextContent(f.capsule.support.excerpt_text);
    expect(screen.getByLabelText('Message DungeonBuddy')).toBe(composer);
    expect(composer).toHaveValue('Keep this surface draft');
    expect(getHistoricalRulesPassage).toHaveBeenCalledTimes(1);
  });

  it.each(['ordinary', 'mixed', 'unclaimed', 'unclaimed-edition', 'unclaimed-scene', 'edition', 'scene', 'world', 'note', 'text'] as const)('admits only the exact native Play live reply before settling recovery: %s', async mode => {
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(async request => {
      const sourceRequest = structuredClone(request);
      if (mode === 'edition' || mode === 'unclaimed-edition') sourceRequest.primary_work.play_content_basis = { edition_revision: 2,
        edition_revision_id: '00000000-0000-4000-8000-000000000044', content_sha256: 'b'.repeat(64) };
      if (mode === 'scene' || mode === 'unclaimed-scene') sourceRequest.play_target.scene_id = 'scene:other';
      if (mode === 'world') sourceRequest.owner_scope.world_id = 'other-world';
      const base = nativePlayContextFixture(sourceRequest), response = { ...playResponse(request), play_context: base };
      if (mode === 'note') base.receipt.play_basis.scene_note += ' changed';
      if (mode === 'text') response.answer.text = 'An uncommitted answer';
      if (mode === 'mixed' || mode.startsWith('unclaimed')) {
        const f = mode === 'mixed' ? rulesAnswerFixture(base) : rulesUnclaimedFixture(base), b = f.context.accepted_binding;
        const row = { ...turn('play', 1, f.answer), schema: 'dmb_agent_conversation_history_mixed_turn_v1' as const,
          turn_id: b.turn_id, user_text: request.message, idempotency_key: '66666666-6666-4666-8666-666666666666',
          provenance: nativePlayProvenanceFixture(base), rules_context: f.context };
        if (mode === 'mixed' || mode === 'unclaimed') vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({ ...history(), schema: 'dmb_agent_conversation_history_v4',
          conversation_id: b.conversation_id, active_conversation_id: b.conversation_id, turns: [row] });
        const { play_context: _unusedNativeContext, ...mixedResponse } = response;
        return { ...mixedResponse, schema: 'dmb_agent_rules_turn_response_v1',
          conversation: { ...response.conversation, conversation_id: b.conversation_id },
          answer: { ...response.answer, text: f.answer }, rules_context: f.context };
      }
      if (mode === 'ordinary') vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({ ...history(), schema: 'dmb_agent_conversation_history_v2',
        turns: [{ ...turn('play', 1, response.answer.text), turn_id: request.turn_id, user_text: request.message,
          play_context: base, provenance: nativePlayProvenanceFixture(base) }] });
      return response;
    });
    render(<Harness initial='play' />);
    fireEvent.click(await screen.findByRole('button', { name: 'Open' }));
    const composer = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: 'What rules apply at this crossing?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
    await waitFor(() => expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    const key = canonicalPendingKey(WORLD,vi.mocked(postWorldPlayAgentTurn).mock.calls[0]![0].turn_id);
    if (mode === 'ordinary' || mode === 'mixed' || mode === 'unclaimed') {
      await waitFor(() => expect(window.localStorage.getItem(key)).toBeNull());
      if (mode !== 'unclaimed') await screen.findByText(/Original Play answer/);
      if (mode === 'mixed' || mode === 'unclaimed') {
        fireEvent.click(await screen.findByText('Trace', {selector:'summary'}));
        await screen.findByText('Rules references', { selector: 'summary' });
      }
    } else {
      await screen.findByText(/reply did not match.*(Run edition|accepted answer)/);
      expect(window.localStorage.getItem(key)).not.toBeNull();
      expect(screen.queryByText('An uncommitted answer')).not.toBeInTheDocument();
    }
    expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1);
    expect(getHistoricalRulesPassage).not.toHaveBeenCalled();
  });

  it.each([["plan", "passage"], ["plan", "ruling"], ["play", "ruling"], ["plan", "ordinary"], ["play", "ordinary"], ["plan", "click"], ["play", "click"]] as const)
  ("uses the existing %s request owner for a %s composer send", async (surface, route) => {
    const question = route === "passage" || route === "ruling" ? "What do we know about Mirathorn?"
      : "Can I willingly end movement in another creature’s space?";
    vi.mocked(postWorldPlanAgentTurn).mockRejectedValueOnce(new Error("Fixture stops after request"));
    vi.mocked(postWorldPlayAgentTurn).mockRejectedValueOnce(new Error("Fixture stops after request"));
    render(<Harness initial={surface} />);
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    const input = await screen.findByLabelText("Message DungeonBuddy");
    fireEvent.change(input, { target: { value: question } });
    const standard = screen.getByRole("button", { name: "Send message" });
    await waitFor(() => expect(standard).toBeEnabled());
    const form = input.closest("form")!;
    const search = document.createElement("input");
    search.type = "search";
    form.append(search);
    expect(fireEvent.keyDown(search, {key: "Enter"})).toBe(false);
    search.remove();
    expect(form.querySelectorAll('button[type="submit"]')).toHaveLength(1);
    expect(screen.queryByText(/Ask a question with Find source passages/)).toBeNull();
    if (route === "passage" || route === "ruling") {
      if (screen.queryByTitle("Conversation options")) openConversationOptions();
      const evidence = screen.getByRole("group", {name: "Evidence requests"});
      expect(form).not.toContainElement(evidence);
      if (surface === "play") expect(within(evidence).queryByText("Find source passages")).toBeNull();
      fireEvent.click(within(evidence).getByRole("button", {name: route === "passage" ? "Find source passages" : "Ask for a ruling"}));
    }
    else if (route === "click") fireEvent.click(standard);
    else fireEvent.keyDown(input, { key: "Enter" });
    const owner = surface === "plan" ? vi.mocked(postWorldPlanAgentTurn) : vi.mocked(postWorldPlayAgentTurn);
    await waitFor(() => expect(owner).toHaveBeenCalledTimes(1));
    const request = owner.mock.calls[0]![0];
    if (route === "ruling") {
      expect(request.message).toContain("published adventure");
      expect(request.message).toContain("search for and open the supporting sections before answering");
      expect(request.message).toContain("If you verified support only at the document level, say so and cite the document");
      expect(request.message).toContain("cite the exact passages you verified");
      expect(request.message).toContain("what the GM has to decide");
      expect(request.message.endsWith(question)).toBe(true);
    } else if (route === "passage") {
      expect(request.message).toContain("exact passages in the published adventure saved in this World");
      expect(request.message).toContain("say what is missing");
      expect(request.message.endsWith(question)).toBe(true);
    } else expect(request.message).toBe(question);
    expect(request.owner_scope).toEqual({ kind: "world", world_id: WORLD });
    if (surface === "plan") {
      expect(request).toMatchObject({ primary_work: { kind: "plan", object_id: "plan-one" } });
      expect((request as WorldPlanAgentTurnRequestV1).plan_requested_operation).toBe(route === "ordinary" || route === "click" ? undefined : "discuss");
    } else expect(request).toMatchObject({ primary_work: { kind: "run", object_id: RUN }, play_target: { scene_id: "scene:west-gate" } });
  });

  it.each(['live','lost'] as const)('settles a Graph-off Plan Rules reply with the original saved Plan: %s', async mode => {
    const f = rulesAnswerFixture(), conversationId = f.context.accepted_binding.conversation_id;
    let current: WorldAgentConversationHistoryResponse = {...history(),conversation_id:conversationId,active_conversation_id:conversationId};
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    vi.mocked(postWorldPlanAgentTurn).mockImplementation(async request => {
      expect(request.graph_request).toEqual({mode:'none'});
      expect(request.plan_context_policy).toBeUndefined();
      const row = {...turn('plan',1,f.answer),schema:'dmb_agent_conversation_history_mixed_turn_v1' as const,
        turn_id:f.context.accepted_binding.turn_id,user_text:request.message,
        idempotency_key:await expectedHistoryCorrelationKey(WORLD,request.turn_id),rules_context:f.context,
        provenance:{...turn('plan',1,f.answer).provenance,primary_work:{resolution:'resolved' as const,kind:'plan',object_id:'plan-one',
          revision:'7',content_sha256:SHA,object_revision:7,work_revision_id:WORK_REVISION,revision_n:2}}};
      current = {...current,schema:'dmb_agent_conversation_history_v4',turns:[row]};
      if (mode === 'lost') throw new Error('Connection lost after accepted Plan Rules reply');
      const reply = planResponse(request);
      return {...reply,schema:'dmb_agent_rules_turn_response_v1',conversation:{...reply.conversation,conversation_id:conversationId},
        answer:{...reply.answer,text:f.answer},rules_context:f.context};
    });
    render(<Harness initial='plan' />);
    fireEvent.click(await screen.findByRole('button',{name:'Open'}));
    const composer = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.click(screen.getByRole('button',{name:'Use Test World facts · On'}));
    fireEvent.change(composer,{target:{value:'What occupancy rule applies?'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(() => expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(Object.keys(localStorage).filter(k => k.startsWith('dmb:world-plan-pending-ask:v1:'))).toEqual([]),{timeout:7000});
    await screen.findByText(f.answer);
    expect(getHistoricalRulesPassage).not.toHaveBeenCalled();
  });

  it.each(['live','lost','ordinary','edition','scene','seal','note-body'] as const)('settles Graph-off Play only with its exact source identity: %s', async mode => {
    const seed = rulesAnswerFixture(), conversationId = seed.context.accepted_binding.conversation_id;
    let current: WorldAgentConversationHistoryResponse = { ...history(), conversation_id:conversationId, active_conversation_id:conversationId };
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    vi.mocked(postWorldPlayAgentTurn).mockImplementation(async request => {
      expect(request.graph_request).toEqual({mode:'none'});
      const sourceRequest = structuredClone(request);
      if (mode === 'edition') sourceRequest.primary_work.play_content_basis = {edition_revision:2,
        edition_revision_id:'00000000-0000-4000-8000-000000000044',content_sha256:'b'.repeat(64)};
      if (mode === 'scene') sourceRequest.play_target.scene_id = 'scene:other';
      const source = nativePlaySourceFixture(sourceRequest), f = rulesAnswerFixture();
      if (mode === 'seal') source.context.basis_sha256 = '0'.repeat(64);
      if (mode === 'note-body') Object.assign(source.context.basis,{scene_note:'Private note bytes must not be in this projection.'});
      const {play_context:_graph,...reply} = playResponse(request);
      const ordinary = mode === 'ordinary';
      if (mode === 'live' || mode === 'lost' || ordinary) {
        const row = { ...turn('play',1,ordinary ? 'Ordinary Graph-off answer' : f.answer),
          turn_id:f.context.accepted_binding.turn_id,user_text:request.message,
          provenance:source.provenance,idempotency_key:await expectedHistoryCorrelationKey(WORLD,request.turn_id),
          play_source_context:{...source.context,delivery_replay:true} };
        current = { ...current,schema:'dmb_agent_conversation_history_v4',turns:[ordinary
          ? {...row,schema:'dmb_agent_conversation_history_play_source_turn_v1'}
          : {...row,schema:'dmb_agent_conversation_history_play_rules_turn_v1',lifecycle_status:'completed',assistant_text:f.answer,rules_context:f.context}] };
      }
      if (mode === 'lost') throw new Error('Connection lost after accepted Graph-off Play answer');
      const common = {...reply,conversation:{...reply.conversation,conversation_id:conversationId},play_source_context:source.context};
      return ordinary ? {...common,schema:'dmb_agent_play_source_turn_response_v1',answer:{...reply.answer,text:'Ordinary Graph-off answer'}}
        : {...common,schema:'dmb_agent_play_rules_turn_response_v1',answer:{...reply.answer,text:f.answer},rules_context:f.context};
    });
    render(<Harness initial='play' />);
    fireEvent.click(await screen.findByRole('button',{name:'Open'}));
    const composer = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(composer).toBeEnabled());
    if (!screen.queryByRole('button',{name:'Use Test World facts · On'})) {
      openConversationOptions();
      fireEvent.click(screen.getByRole('button',{name:/^Show .*Play/}));
    }
    fireEvent.click(screen.getByRole('button',{name:'Use Test World facts · On'}));
    fireEvent.change(composer,{target:{value:'What occupancy rule applies?'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(() => expect(postWorldPlayAgentTurn).toHaveBeenCalledTimes(1));
    const pendingKey = canonicalPendingKey(WORLD,vi.mocked(postWorldPlayAgentTurn).mock.calls[0]![0].turn_id);
    if (mode === 'live' || mode === 'lost' || mode === 'ordinary') {
      await waitFor(() => expect(localStorage.getItem(pendingKey)).toBeNull(),{timeout:7000});
      await screen.findByText(mode === 'ordinary' ? 'Ordinary Graph-off answer' : fText());
      fireEvent.change(composer,{target:{value:'Keep this next thought'}});
      expect(composer).toHaveValue('Keep this next thought');
    } else {
      await screen.findByText(/reply did not match the saved Run edition/);
      expect(localStorage.getItem(pendingKey)).not.toBeNull();
    }
    expect(getHistoricalRulesPassage).not.toHaveBeenCalled();
    function fText() { return seed.answer; }
  });

  it.each(['live', 'lost', 'foreign-work', 'lost-foreign-work'] as const)('settles unclaimed Plan Rules replies only with the original frozen receipt: %s', async mode => {
    const seed = rulesAnswerFixture();
    let current: WorldAgentConversationHistoryResponse = { ...history(), conversation_id: seed.context.accepted_binding.conversation_id,
      active_conversation_id: seed.context.accepted_binding.conversation_id };
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => current);
    vi.mocked(postWorldPlanAgentTurn).mockImplementation(async request => {
      const base = await planGraphContext('plan_only_graph_unused', { request });
      if (mode.includes('foreign-work')) {
        base.receipt.plan_basis.work_revision_id = '00000000-0000-4000-8000-000000000099';
        const { context_receipt_sha256: _, ...body } = base.receipt;
        base.receipt.context_receipt_sha256 = fixtureHash(rulesCanonical(body));
      }
      const f = rulesUnclaimedFixture(base), b = f.context.accepted_binding;
      if (mode.startsWith('lost')) {
        const row = { ...turn('plan', 1, f.answer), schema: 'dmb_agent_conversation_history_mixed_turn_v1' as const,
          turn_id: b.turn_id, idempotency_key: await expectedHistoryCorrelationKey(WORLD, request.turn_id),
          user_text: request.message, rules_context: f.context,
          provenance: { ...turn('plan', 1, f.answer).provenance,
            primary_work: { resolution: 'resolved' as const, kind: 'plan', object_id: 'plan-one', revision: '7', content_sha256: SHA,
              object_revision: 7, work_revision_id: base.receipt.plan_basis.work_revision_id, revision_n: 2 } } };
        current = { ...current, schema: 'dmb_agent_conversation_history_v4', turns: [row] };
        throw new Error('Connection lost after the accepted Rules answer');
      }
      const response = planResponse(request);
      return { ...response, schema: 'dmb_agent_rules_turn_response_v1',
        conversation: { ...response.conversation, conversation_id: b.conversation_id },
        answer: { ...response.answer, text: f.answer }, rules_context: f.context };
    });
    render(<Harness initial='plan' />);
    fireEvent.click(await screen.findByRole('button', { name: 'Open' }));
    const composer = await screen.findByLabelText('Message DungeonBuddy');
    await waitFor(() => expect(composer).toBeEnabled());
    fireEvent.change(composer, { target: { value: 'What occupancy rules apply here?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
    await waitFor(() => expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1));
    const pending = () => Object.keys(localStorage).filter(k => k.startsWith('dmb:world-plan-pending-ask:v1:'));
    if (mode === 'live' || mode === 'lost') {
      await waitFor(() => expect(pending()).toHaveLength(0), { timeout: 7000 });
    } else {
      if (mode.startsWith('lost')) await screen.findByText(seed.ruleText, {}, { timeout: 7000 });
      else await screen.findByText(/durable Ask result did not identify/);
      expect(pending()).toHaveLength(1);
    }
    expect(getHistoricalRulesPassage).not.toHaveBeenCalled();
    expect(postWorldPlanAgentTurn).toHaveBeenCalledTimes(1);
  });

  it.each(['object','source'] as const)('serializes %s references and reopens the exact pending snapshot after reload',async kind=>{
    const original=authoredReferences([kind==='object'?authoredRef('original-box'):{schema:'dmb_authored_source_reference_v1',managed_world_id:WORLD,native_world_id:'native',binding_version:1,knowledge_revision:'selected-revision',source_artifact_id:'source-8',source_revision_id:'saved-source-8',evidence_ref_id:'opening-8',content_sha256:'a'.repeat(64),selection_kind:'section',section_id:'b'.repeat(64),label:'original-box'}]);
    writeComposerReferences(sessionStorage,WORLD,'source-one',null,original.references);
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history());
    let reject!:(reason:unknown)=>void;
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise((_,r)=>{reject=r}));
    const mounted=render(<Harness initial="build" buildBridge={retryBridge()}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');
    expect(within(screen.getByLabelText('Message Graph context')).getByText('@original-box')).toBeVisible();
    fireEvent.change(input,{target:{value:'Discuss the selected box.'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];expect(request.build_authored_references).toEqual(original);
    const key=canonicalPendingKey(WORLD,request.turn_id),pending=localStorage.getItem(key);
    expect(pending).not.toBeNull();expect(JSON.parse(pending!).request.build_authored_references).toEqual(original);
    fireEvent.change(input,{target:{value:'Keep my newer draft'}});
    await act(async()=>reject(new LiveApiError('Session changed',401,{code:'local_graph_session_changed'})));
    const draft=readComposerReferences(sessionStorage,WORLD,'source-one');
    writeComposerReferences(sessionStorage,WORLD,'source-one',draft.serialized,[authoredRef('newer-box')]);
    mounted.unmount();render(<Harness initial="build" buildBridge={retryBridge()}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    expect(await screen.findByLabelText('Message DungeonBuddy')).toHaveValue('Keep my newer draft');
    expect(screen.getByText('@newer-box')).toBeVisible();openConversationOptions();
    await waitFor(()=>expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(pending));
    expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
    expect(readComposerReferences(sessionStorage,WORLD,'source-one').references[0].node_id).toBe('newer-box');
  });

  it.each([['object',false],['source',false],['object',true],['source',true]] as const)('retries from saved %s references while preserving unrelated composer references (hydrated: %s)',async(kind,hydrated)=>{
    const base=turn('plan',1,''),id='22222222-2222-4222-8222-000000000001',cid=history().conversation_id!;
    const frozen=authoredReferences([kind==='object'?authoredRef('failed-box'):{schema:'dmb_authored_source_reference_v1',managed_world_id:WORLD,native_world_id:'native',binding_version:1,knowledge_revision:'selected-revision',source_artifact_id:'source-8',source_revision_id:'saved-source-8',evidence_ref_id:'opening-8',content_sha256:'a'.repeat(64),selection_kind:'section',section_id:'b'.repeat(64),label:'failed-box'}]);
    const terminal={...base,turn_id:id,idempotency_key:'11111111-1111-4111-8111-000000000001',authored_references:frozen,lifecycle_status:'interrupted' as const,provenance:{...base.provenance,surface_id:'build',primary_work:{...base.provenance.primary_work,kind:'build',object_id:'source-one'}},retry_context:{schema:'dmb_turn_retry_context_row_v2' as const,authored_references:frozen,world_id:WORLD,conversation_id:cid,turn_id:id,revision:4,root_id:id,predecessor_id:null,successor_id:null,ordinal:0,eligible:true,reason:'ready' as const}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history([terminal]),schema:'dmb_agent_conversation_history_v3'});
    const snapshot=draftSnapshot();
    vi.mocked(readDiscussionRetryInput).mockResolvedValue({schema:'dmb_build_retained_discussion_retry_input_v1',world_id:WORLD,conversation_id:cid,turn_id:id,revision:4,pointer_revision:1,surface_instance_id:'original-build',message:base.user_text,client_work_state:'saved_dirty',snapshot,snapshot_sha256:fixtureHash(rulesCanonical(snapshot)),authored_references:frozen});
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise(()=>{}));
    const newer=writeComposerReferences(sessionStorage,WORLD,'source-one',null,[authoredRef('newer-box')]);
    const bridge=retryBridge();render(<Harness initial="build" buildBridge={bridge}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    fireEvent.change(await screen.findByLabelText('Message DungeonBuddy'),{target:{value:'My newer note'}});
    expect(vi.mocked(getWorldAgentConversationHistory).mock.calls.filter(([,options])=>options?.limit===1)).toHaveLength(0);
    expect(readDiscussionRetryInput).not.toHaveBeenCalled();
    if(hydrated){fireEvent.click(screen.getByText('Trace',{selector:'summary'}));await screen.findByText('Retry this saved request.');}
    await openOriginalRequestOptions();
    const retry=await screen.findByRole('button',{name:'Resume original request'});fireEvent.click(retry);fireEvent.click(retry);
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0]).toMatchObject({retry_of:{turn_id:id,revision:4},build_authored_references:frozen,message:base.user_text});
    expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('My newer note');
    expect(readComposerReferences(sessionStorage,WORLD,'source-one')).toEqual(newer);
    expect(bridge.captureContext).not.toHaveBeenCalled();
    expect(vi.mocked(getWorldAgentConversationHistory).mock.calls.filter(([,options])=>options?.limit===1)).toHaveLength(1);
    expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0].retry_of).toHaveProperty('retained_snapshot_sha256');
    expect(vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0].build_write_capability).toBeUndefined();
  });

  it.each([false,true])('captures a fresh same-page authoring retry after the exact host refusal (hydrated: %s)',async hydrated=>{
    const base=turn('plan',1,''),id='22222222-2222-4222-8222-000000000001',cid=history().conversation_id!;
    const frozen=authoredReferences([authoredRef('failed-box')]);
    const terminal={...base,turn_id:id,idempotency_key:'11111111-1111-4111-8111-000000000001',authored_references:frozen,lifecycle_status:'interrupted' as const,
      provenance:{...base.provenance,surface_id:'build',primary_work:{...base.provenance.primary_work,kind:'build',object_id:'source-one'}},
      retry_context:{schema:'dmb_turn_retry_context_row_v2' as const,authored_references:frozen,world_id:WORLD,conversation_id:cid,turn_id:id,revision:4,root_id:id,predecessor_id:null,successor_id:null,ordinal:0,eligible:true,reason:'ready' as const}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history([terminal]),schema:'dmb_agent_conversation_history_v3'});
    vi.mocked(readDiscussionRetryInput).mockRejectedValue(new LiveApiError('Authoring needs its target',409,{code:'build_authoring_retry_required'}));
    vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise(()=>{}));
    const newer=writeComposerReferences(sessionStorage,WORLD,'source-one',null,[authoredRef('newer-box')]);
    const bridge=retryBridge();render(<Harness initial="build" buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');fireEvent.change(input,{target:{value:'Keep my newer note'}});
    if(hydrated){fireEvent.click(screen.getByText('Trace',{selector:'summary'}));await screen.findByText('Retry this saved request.');}
    await openOriginalRequestOptions();
    const retry=await screen.findByRole('button',{name:'Resume original request'});fireEvent.click(retry);fireEvent.click(retry);
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];
    expect(request).toMatchObject({message:base.user_text,primary_work:{object_id:'source-one'},retry_of:{turn_id:id,revision:4},build_authored_references:frozen});
    expect(request.retry_of).not.toHaveProperty('retained_snapshot_sha256');
    expect(request.build_write_capability).toBeDefined();expect(request.build_draft_context?.snapshot).toEqual(draftSnapshot());
    expect(bridge.capture).toHaveBeenCalledTimes(1);expect(bridge.captureContext).toHaveBeenCalledTimes(1);
    expect(input).toHaveValue('Keep my newer note');expect(readComposerReferences(sessionStorage,WORLD,'source-one')).toEqual(newer);
  });

  it('refuses fresh authoring recovery on a different page without capturing or sending',async()=>{
    const base=turn('plan',1,''),id='22222222-2222-4222-8222-000000000001',cid=history().conversation_id!;
    const terminal={...base,turn_id:id,idempotency_key:'11111111-1111-4111-8111-000000000001',lifecycle_status:'interrupted' as const,
      provenance:{...base.provenance,surface_id:'build',primary_work:{...base.provenance.primary_work,kind:'build',object_id:'source-other'}},
      retry_context:{world_id:WORLD,conversation_id:cid,turn_id:id,revision:4,root_id:id,predecessor_id:null,successor_id:null,ordinal:0,eligible:true,reason:'ready' as const}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history([terminal]),schema:'dmb_agent_conversation_history_v3'});
    vi.mocked(readDiscussionRetryInput).mockRejectedValue(new LiveApiError('Authoring needs its target',409,{code:'build_authoring_retry_required'}));
    const bridge=retryBridge();render(<Harness initial="build" buildBridge={bridge}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await openOriginalRequestOptions();
    fireEvent.click(await screen.findByRole('button',{name:'Resume original request'}));
    expect(await screen.findByText('Open the page this request was made from, then retry. Its authoring target needs fresh page context. Nothing was sent.')).toHaveAttribute('role','alert');
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();expect(bridge.capture).not.toHaveBeenCalled();expect(bridge.captureContext).not.toHaveBeenCalled();
  });

  it.each(['read-world','read-surface','read-page','capture-world','capture-surface','capture-page'] as const)('does not send fresh authoring after a late %s change',async change=>{
    const base=turn('plan',1,''),id='22222222-2222-4222-8222-000000000001',cid=history().conversation_id!;
    const terminal={...base,turn_id:id,idempotency_key:'11111111-1111-4111-8111-000000000001',lifecycle_status:'interrupted' as const,
      provenance:{...base.provenance,surface_id:'build',primary_work:{...base.provenance.primary_work,kind:'build',object_id:'source-one'}},
      retry_context:{world_id:WORLD,conversation_id:cid,turn_id:id,revision:4,root_id:id,predecessor_id:null,successor_id:null,ordinal:0,eligible:true,reason:'ready' as const}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history([terminal]),schema:'dmb_agent_conversation_history_v3'});
    const error=new LiveApiError('Authoring needs its target',409,{code:'build_authoring_retry_required'});
    let rejectRead!:(reason:Error)=>void, finishCapture!:(value:CapturedBuildInsertion)=>void;
    const bridge=retryBridge();
    if(change.startsWith('read-'))vi.mocked(readDiscussionRetryInput).mockImplementation(()=>new Promise((_,reject)=>{rejectRead=reject;}));
    else {vi.mocked(readDiscussionRetryInput).mockRejectedValue(error);vi.mocked(bridge.capture).mockImplementation(()=>new Promise(resolve=>{finishCapture=resolve;}));}
    const view=render(<Harness initial="build" buildBridge={bridge}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    await openOriginalRequestOptions();
    fireEvent.click(await screen.findByRole('button',{name:'Resume original request'}));
    await waitFor(()=>expect(change.startsWith('read-')?readDiscussionRetryInput:bridge.capture).toHaveBeenCalledTimes(1));
    if(change.endsWith('page'))view.rerender(<Harness initial="build" buildBridge={bridge} buildSourceRevision={3}/>);
    else fireEvent.click(screen.getByRole('button',{name:change.endsWith('world')?'Switch World':'Switch surface'}));
    await act(async()=>{if(change.startsWith('read-'))rejectRead(error);else finishCapture(insertionCapture());});
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    if(change.startsWith('read-'))expect(bridge.capture).not.toHaveBeenCalled();
  });

  it.each(["plan", "play", "build"] as const)("shows unconfirmed %s delivery without offering a new attempt", async initial => {
    const base = turn(initial === "play" ? "play" : "plan", 1, "");
    const row = {...base, lifecycle_status: "unconfirmed" as const, assistant_text: null,
      idempotency_key: "11111111-1111-4111-8111-000000000001",
      provenance: initial !== "build" ? base.provenance : {...base.provenance, surface_id: "build",
        primary_work: {...base.provenance.primary_work, kind: "build", object_id: "source-one"}}};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({...history(), schema:"dmb_agent_conversation_history_v3", turns:[row]});
    render(<Harness initial={initial}/>);
    fireEvent.click(await screen.findByRole("button", {name:"Open", exact:true}));
    expect(await screen.findByText(/lost contact before it could confirm/)).toBeVisible();
    expect(screen.queryByRole("button", {name:/retry|resume original request/i})).toBeNull();
    fireEvent.click(screen.getByText("Trace",{selector:"summary"}));
    await waitFor(() => expect(document.querySelector(".world-plan-agent-conversation__turn--interrupted")).toBeTruthy());
    expect(screen.getByText(/lost contact before it could confirm/)).toBeVisible();
    expect(screen.queryByRole("button", {name:/retry|resume original request/i})).toBeNull();
    const input = await screen.findByLabelText("Message DungeonBuddy");
    fireEvent.change(input, {target:{value:"My next question"}});
    expect(screen.getByRole("button", {name:"Send message"})).toBeEnabled();
    expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
    expect(postWorldQuestion).not.toHaveBeenCalled();
  });

  it.each(["checking", "running"] as const)("rechecks a locked history row in a fresh tab without a local request (%s)", async status => {
    const row = turn("plan", 1, "The worker finished.");
    let locked = true;
    vi.mocked(getWorldAgentConversationHistory).mockImplementation(async () => history([
      locked ? {...row, lifecycle_status:status, assistant_text:null} : row,
    ]));
    render(<Harness initial="plan"/>);
    fireEvent.click(await screen.findByRole("button", {name:"Open", exact:true}));
    if (status === "checking") expect(await screen.findByText("Checking the saved reply…")).toBeVisible();
    else expect(await screen.findByText("plan question")).toBeVisible();
    const input = await screen.findByLabelText("Message DungeonBuddy");
    fireEvent.change(input, {target:{value:"Keep my draft"}});
    locked = false;
    expect(await screen.findByText("The worker finished.", {}, {timeout:3500})).toBeVisible();
    expect(input).toHaveValue("Keep my draft");
    expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();
    expect(postWorldQuestion).not.toHaveBeenCalled();
  });

  it("refreshes a lightweight page without revisiting previous revisions", async () => {
    const page = await readActiveConversationMessages(WORLD);
    const revision = vi.fn(() => 1);
    Object.defineProperty(page.messages[0]!, "revision", { get: revision, enumerable: true });
    vi.mocked(readActiveConversationMessages).mockResolvedValueOnce(page);
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    await screen.findByText("Original Plan answer");
    revision.mockClear();
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([turn("plan", 1, "Updated answer")]));
    fireEvent.click(screen.getByRole("button", { name: "Refresh shared history fixture" }));
    expect(await screen.findByText("Updated answer")).toBeVisible();
    expect(revision).not.toHaveBeenCalled();
  });

  it.each(["same", "revision", "text", "pointer"])("retains verified details only on an exact refresh: %s", async change => {
    const row = { ...turn("plan", 1, "Verified answer"), idempotency_key: "11111111-1111-4111-8111-000000000001" };
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue({ ...history([row]), schema: "dmb_agent_conversation_history_v3", turns: [row] });
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    const refresh = screen.getByRole("button", { name: "Refresh shared history fixture" });
    fireEvent.click(await screen.findByText("Trace", { selector: "summary" }));
    await waitFor(() => expect(refresh).toHaveAttribute("data-verified-count", "1"));
    const next = await readActiveConversationMessages(WORLD);
    // An open Trace may request replacement details. Do not let that mask stale reuse.
    vi.mocked(getWorldAgentConversationHistory).mockRejectedValue(new Error("Replacement details unavailable"));
    if (change === "revision") next.messages[0]!.revision++;
    if (change === "pointer") next.pointer_revision++;
    if (change === "text") next.messages[0]!.assistant_text = "Updated answer";
    const second = { ...next.messages[0]!, turn_id: "turn-2", sequence: 2, assistant_text: "Refresh complete",
      idempotency_key: "11111111-1111-4111-8111-000000000002" };
    const messages = change === "same" ? [second, ...next.messages] : [...next.messages, second];
    vi.mocked(readActiveConversationMessages).mockResolvedValueOnce({ ...next, messages });
    fireEvent.click(refresh);
    await screen.findByText("Refresh complete");
    expect(refresh).toHaveAttribute("data-verified-count", change === "same" ? "1" : "0");
  });

  it("renders Build composer changes without rescanning saved messages for each turn", async () => {
    const rows = Array.from({ length: 19 }, (_, index) => turn("plan", index + 1, `Saved answer ${index + 1}`));
    const prior = turn("plan", 20, "");
    const failed = { ...prior, lifecycle_status: "failed" as const, assistant_text: null,
      provenance: { ...prior.provenance, surface_id: "build", primary_work: { ...prior.provenance.primary_work,
        kind: "build", object_id: "source-one" } } };
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history([...rows, failed]));
    const page = await readActiveConversationMessages(WORLD);
    vi.mocked(readActiveConversationMessages).mockResolvedValueOnce(page);
    const find = vi.spyOn(page.messages, "find");
    render(<Harness initial="build" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open", exact: true }));
    expect(await screen.findByText("Saved answer 19")).toBeVisible();
    expect(screen.getByRole("button", { name: "Retry", exact: true })).toBeVisible();
    const input = screen.getByLabelText("Message DungeonBuddy");
    await waitFor(() => expect(input).toBeEnabled());
    find.mockClear();
    fireEvent.change(input, { target: { value: "New question" } });
    expect(input).toHaveValue("New question");
    expect(find).not.toHaveBeenCalled();
  });

  it.each(['details-failure','ineligible','ineligible-original','retained-failure','late-world','late-surface'] as const)('keeps a lightweight Build retry unsent after %s',async failure=>{
    const ineligible = failure === 'ineligible' || failure === 'ineligible-original';
    const prior=turn('plan',1,''),id='22222222-2222-4222-8222-000000000001',cid=history().conversation_id!;
    const terminal={...prior,turn_id:id,idempotency_key:'11111111-1111-4111-8111-000000000001',lifecycle_status:'interrupted' as const,
      provenance:{...prior.provenance,surface_id:'build',primary_work:{...prior.provenance.primary_work,kind:'build',object_id:'source-one'}},
      retry_context:{world_id:WORLD,conversation_id:cid,turn_id:id,revision:4,root_id:id,predecessor_id:null,successor_id:null,ordinal:0,eligible:!ineligible,reason:ineligible?'unknown_outcome' as const:'ready' as const}};
    const saved={...history([terminal]),schema:'dmb_agent_conversation_history_v3' as const};
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(saved);
    const snapshot=draftSnapshot();
    let resolveOriginal!:(value:Awaited<ReturnType<typeof readDiscussionRetryInput>>)=>void;
    const original={schema:'dmb_build_retained_discussion_retry_input_v1' as const,world_id:WORLD,conversation_id:cid,turn_id:id,revision:4,pointer_revision:1,surface_instance_id:'original-build',message:prior.user_text,client_work_state:'saved_dirty' as const,snapshot,snapshot_sha256:fixtureHash(rulesCanonical(snapshot)),authored_references:null};
    vi.mocked(readDiscussionRetryInput).mockImplementation(()=>new Promise(resolve=>{resolveOriginal=resolve;}));
    if(failure==='retained-failure')vi.mocked(readDiscussionRetryInput).mockRejectedValue(new Error('Original draft unavailable'));
    const bridge=retryBridge();render(<Harness initial='build' buildBridge={bridge}/>);
    fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
    fireEvent.change(input,{target:{value:'Keep this newer note'}});
    if(failure==='details-failure')vi.mocked(getWorldAgentConversationHistory).mockRejectedValue(new Error('Exact attempt unavailable'));
    const label = failure === 'details-failure' || failure === 'ineligible' ? 'Retry' : 'Resume original request';
    if(label==='Resume original request') await openOriginalRequestOptions();
    fireEvent.click(await screen.findByRole('button',{name:label}));
    if(failure==='late-world'||failure==='late-surface'){
      await waitFor(()=>expect(readDiscussionRetryInput).toHaveBeenCalledTimes(1));
      fireEvent.click(screen.getByRole('button',{name:failure==='late-world'?'Switch World':'Switch surface'}));
      await act(async()=>resolveOriginal(original));
    }else{
      if (ineligible) {
        expect(await screen.findByText(/Retry is unavailable for this reply/)).toHaveAttribute('role','status');
        expect(screen.queryByRole('button',{name:'Retry',exact:true})).not.toBeInTheDocument();
        expect(screen.queryByText('Original request options')).not.toBeInTheDocument();
      } else {
        await waitFor(()=>expect(screen.getByRole('button',{name:label})).toHaveAttribute('aria-busy','false'));
        expect(screen.getByText(failure==='details-failure'?'Exact attempt unavailable':'Original draft unavailable')).toHaveAttribute('role','alert');
      }
      if (failure === "ineligible") {
        const page = await readActiveConversationMessages(WORLD);
        const refresh = screen.getByRole("button", { name: "Refresh shared history fixture" });
        const changed = { ...page, messages: page.messages.map(row => ({ ...row, revision: row.revision + 1 })) };
        vi.mocked(readActiveConversationMessages).mockResolvedValueOnce(changed);
        fireEvent.click(refresh);
        expect(await screen.findByRole("button", { name: "Retry", exact: true })).toBeVisible();
        expect(screen.queryByText(/Retry is unavailable for this reply/)).not.toBeInTheDocument();
      }
      expect(input).toHaveValue('Keep this newer note');
    }
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();expect(postWorldPlanAgentTurn).not.toHaveBeenCalled();expect(postWorldPlayAgentTurn).not.toHaveBeenCalled();expect(bridge.captureContext).not.toHaveBeenCalled();
    if(ineligible||failure==='details-failure')expect(readDiscussionRetryInput).not.toHaveBeenCalled();
  });

  it.each(['references','text'])('preserves a deliberate empty composer selection after newer %s edits and rejection',async kind=>{
    const scope={managed_world_id:WORLD,native_world_id:'native',binding_version:1,revision_id:'selected-revision',scope_mode:'world' as const,campaign_id:null};
    vi.mocked(getNativeGraphObjects).mockResolvedValueOnce({schema:'dmb_native_graph_objects_v1',scope,
      identity:{space_id:'native',revision_id:'selected-revision'},objects:[{id:'newer-box',names:[]}],connections:0,completeness:{status:'complete',reason:null}});
      const original=authoredReferences([authoredRef('original-box')]);writeComposerReferences(sessionStorage,WORLD,'source-one',null,original.references);
      vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history());let reject!:(reason:unknown)=>void;
      vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise((_,r)=>{reject=r}));
      render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
      const input=await screen.findByLabelText('Message DungeonBuddy');fireEvent.change(input,{target:{value:'Discuss the original box.'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
      await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
      const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];expect(readComposerReferences(sessionStorage,WORLD,'source-one').submittedTurnId).toBe(request.turn_id);
      if(kind==='references'){
        const composer=within(screen.getByLabelText('Message Graph context'));
        fireEvent.click(within(screen.getByRole('region',{name:'World conversation'})).getByRole('button',{name:'@ Reference'}));fireEvent.click(await composer.findByRole('button',{name:'Use newer-box as context'}));
        fireEvent.click(composer.getByRole('button',{name:'Remove reference newer-box'}));
      }else{fireEvent.change(input,{target:{value:'A newer thought'}});fireEvent.change(input,{target:{value:''}});}
      const cleared=readComposerReferences(sessionStorage,WORLD,'source-one');expect(cleared.references).toEqual([]);expect(cleared.submittedTurnId).toBeNull();
      await act(async()=>reject(new LiveApiError('Source context changed',422,{code:'build_editor_context_changed'})));
      expect(readComposerReferences(sessionStorage,WORLD,'source-one')).toEqual(cleared);expect(input).toHaveValue('');
      const key=canonicalPendingKey(WORLD,request.turn_id),keptKey=`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`;
      await waitFor(()=>expect(localStorage.getItem(keptKey)).not.toBeNull());const bytes=localStorage.getItem(keptKey);
      await waitFor(()=>expect(localStorage.getItem(key)).toBeNull());
      expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(bytes);expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
      fireEvent.change(input,{target:{value:'A new independent draft.'}});expect(screen.getByRole('button',{name:'Send message'})).toBeEnabled();
      vi.mocked(postWorldBuildAgentTurn).mockReturnValue(new Promise(()=>{}));fireEvent.click(screen.getByRole('button',{name:'Send message'}));
      await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(2));const next=vi.mocked(postWorldBuildAgentTurn).mock.calls[1][0];
      expect(next.message).toBe('A new independent draft.');expect(next.turn_id).not.toBe(request.turn_id);expect(next.build_authored_references).toBeUndefined();expect(localStorage.getItem(`${legacyPendingKey(WORLD)}:retained:${request.turn_id}`)).toBe(bytes);
  });

  it('restores a rejected request only while its exact submission marker owns the composer',async()=>{
    const original=authoredReferences([authoredRef('original-box')]);writeComposerReferences(sessionStorage,WORLD,'source-one',null,original.references);
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history());let reject!:(reason:unknown)=>void;
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise((_,r)=>{reject=r}));
    render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');fireEvent.change(input,{target:{value:'Discuss the original box.'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    await act(async()=>reject(new LiveApiError('Source context changed',422,{code:'build_editor_context_changed'})));
    await waitFor(()=>expect(Object.keys(localStorage).some(key=>key.startsWith(legacyPendingKey(WORLD)+':retained:'))).toBe(true));
    expect(input).toHaveValue('');await waitFor(()=>expect(pendingTurnEntries(localStorage,WORLD)).toEqual([]));
    openConversationOptions();
    const kept=await screen.findByLabelText('Requests kept for later');fireEvent.click(within(kept).getByText(/Kept for later/));
    fireEvent.click(await within(kept).findByRole('button',{name:'Edit a copy'}));
    expect(input).toHaveValue('Discuss the original box.');
    expect(readComposerReferences(sessionStorage,WORLD,'source-one').references).toEqual(original.references);expect(readComposerReferences(sessionStorage,WORLD,'source-one').submittedTurnId).toBeNull();
    expect(pendingTurnEntries(localStorage,WORLD)).toEqual([]);expect(within(screen.getByLabelText('Message Graph context')).getByText('@original-box')).toBeVisible();
  });

  it.each(['mounted','remounted'])('refuses automatic restoration after failed marker retirement: %s',async mode=>{
    const original=authoredReferences([authoredRef('original-box')]);writeComposerReferences(sessionStorage,WORLD,'source-one',null,original.references);
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history());let reject!:(reason:unknown)=>void;
    vi.mocked(postWorldBuildAgentTurn).mockImplementation(()=>new Promise((_,r)=>{reject=r}));
    const mounted=render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    let input=await screen.findByLabelText('Message DungeonBuddy');fireEvent.change(input,{target:{value:'Discuss the original box.'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0],before=readComposerReferences(sessionStorage,WORLD,'source-one');
    expect(before.submittedTurnId).toBe(request.turn_id);
    const write=Storage.prototype.setItem;
    const spy=vi.spyOn(Storage.prototype,'setItem').mockImplementation(function(key,value){if(key===composerReferenceKey(WORLD,'source-one'))throw new DOMException('Storage write denied','QuotaExceededError');return write.call(this,key,value)});
    try{
      fireEvent.change(input,{target:{value:'A newer thought'}});fireEvent.change(input,{target:{value:''}});
      expect(readComposerReferences(sessionStorage,WORLD,'source-one')).toEqual(before);
      if(mode==='remounted'){
        await act(async()=>reject(new LiveApiError('Session changed',401,{code:'local_graph_session_changed'})));
        mounted.unmount();render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
        input=await screen.findByLabelText('Message DungeonBuddy');
      } else await act(async()=>reject(new LiveApiError('Source context changed',422,{code:'build_editor_context_changed'})));
      expect(input).toHaveValue('');expect(readComposerReferences(sessionStorage,WORLD,'source-one')).toEqual(before);
      await waitFor(()=>expect(pendingTurnEntries(localStorage,WORLD).some(item=>JSON.parse(item.bytes).request.turn_id===request.turn_id)
        || !!localStorage.getItem(legacyPendingKey(WORLD)+':retained:'+request.turn_id)).toBe(true));
      expect(within(screen.getByLabelText('Message Graph context')).queryByText('@original-box')).toBeNull();
      expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
    }finally{spy.mockRestore();}
  });

  it('recovers unreadable composer references explicitly without replacing the message',async()=>{
    const key=composerReferenceKey(WORLD,'source-one'),raw='malformed reference draft';sessionStorage.setItem(key,raw);
    vi.mocked(getWorldAgentConversationHistory).mockResolvedValue(history());
    render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');fireEvent.change(input,{target:{value:'Keep my newer words.'}});
    expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();fireEvent.click(screen.getByRole('button',{name:'Retain unreadable copy and reset references'}));
    await waitFor(()=>expect(screen.queryByRole('button',{name:'Retain unreadable copy and reset references'})).toBeNull());
    expect(input).toHaveValue('Keep my newer words.');expect(readComposerReferences(sessionStorage,WORLD,'source-one').references).toEqual([]);expect(screen.getByRole('button',{name:'Send message'})).toBeEnabled();
    openConversationOptions();expect(await screen.findByLabelText('Retained reference drafts')).toHaveTextContent(raw);expect(postWorldBuildAgentTurn).not.toHaveBeenCalled();
  });

  it.each([false, true])('reads a historical rejected-reference receipt without resending (pending copy: %s)',async pending=>{
    writeComposerReferences(sessionStorage,WORLD,'source-one',null,[authoredRef('original-box')]);
    vi.mocked(postWorldBuildAgentTurn).mockRejectedValueOnce(new LiveApiError('Source changed',422,{code:'build_editor_context_changed'}));
    const mounted=render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');fireEvent.change(input,{target:{value:'Historical selected object.'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(Object.keys(localStorage).some(key=>key.startsWith(legacyPendingKey(WORLD)+':retained:'))).toBe(true));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0], key=`dmb:world-play-pending-turn:v1:${encodeURIComponent(WORLD)}:retained:${request.turn_id}`, bytes=localStorage.getItem(key)!;
    expect(bytes).toContain("Historical selected object.");
    mounted.unmount();localStorage.removeItem(key);
    const receiptKey=`dmb:rejected-authored-build:v1:${encodeURIComponent(WORLD)}:${encodeURIComponent('source-one')}:${request.turn_id}`;
    const receipt=JSON.stringify({schema:'dmb_rejected_authored_build_request_v1',world_id:WORLD,document_id:'source-one',turn_id:request.turn_id,reason_code:'build_editor_context_changed',original_bytes:bytes});
    localStorage.setItem(receiptKey,receipt);
    const pendingKey = canonicalPendingKey(WORLD, request.turn_id);
    const other = receiptKey.replace(request.turn_id, '99999999-9999-4999-8999-999999999999');
    if (pending) {
      localStorage.setItem(pendingKey, bytes);
      const remove = Storage.prototype.removeItem;
      vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(function(this: Storage, name) {
        remove.call(this, name);
        if (this === localStorage && name === pendingKey) this.setItem(other, 'unreadable');
      });
    }
    render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    openConversationOptions();const retained=await screen.findByLabelText('Retained rejected requests');
    expect(retained).toHaveTextContent('Historical selected object.');
    if (pending) {
      expect(localStorage.getItem(pendingKey)).toBeNull();
      expect(await screen.findByText(/1 retained rejection copy needs inspection/)).toBeVisible();
      expect(localStorage.getItem(other)).toBe('unreadable');
    }
    expect(localStorage.getItem(receiptKey)).toBe(receipt);expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

  it('retains an ambiguous request alongside an unrelated corrupt historical receipt',async()=>{
    const corruptKey=`dmb:rejected-authored-build:v1:${encodeURIComponent(WORLD)}:other-page:99999999-9999-4999-8999-999999999999`,corrupt='unreadable unrelated receipt';
    localStorage.setItem(corruptKey,corrupt);
    writeComposerReferences(sessionStorage,WORLD,'source-one',null,[authoredRef('original-box')]);
    vi.mocked(postWorldBuildAgentTurn).mockRejectedValueOnce(new LiveApiError('Source changed',422,{code:'build_editor_context_changed'}));
    const mounted=render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    const input=await screen.findByLabelText('Message DungeonBuddy');fireEvent.change(input,{target:{value:'Original selected object.'}});fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(Object.keys(localStorage).some(key=>key.startsWith(legacyPendingKey(WORLD)+':retained:'))).toBe(true));
    const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0], key=`dmb:world-play-pending-turn:v1:${encodeURIComponent(WORLD)}:retained:${request.turn_id}`, bytes=localStorage.getItem(key);
    expect(bytes).not.toBeNull();expect(localStorage.getItem(corruptKey)).toBe(corrupt);
    mounted.unmount();render(<Harness initial="build" buildBridge={retryBridge()}/>);fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
    openConversationOptions();
    expect(await screen.findByLabelText("Requests kept for later")).toHaveTextContent("Original selected object.");
    expect(screen.getByText(/1 retained rejection copy needs inspection/)).toBeVisible();
    expect(localStorage.getItem(key)).toBe(bytes);expect(localStorage.getItem(corruptKey)).toBe(corrupt);expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1);
  });

describe('first visible construction hands attention to the page',()=>{
 it.each(['prose','table','plan','newer-draft'] as const)('uses actual %s stream visibility without losing a newer composer',async(kind)=>{
  const editor=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:'<p>Author page</p>'});
  const state:BuildComposeEditorState={editor,worldId:WORLD,documentId:'source-one',revision:2,contentSha256:SHA,visibility:'internal',draftGeneration:0,selectionGeneration:0,canEdit:true};
  const bridge=createBuildComposeBridge(()=>state,()=>undefined);
  const before=JSON.stringify(editor.getJSON());
  let emit!:(progress:BuildObjectConstructionProgress)=>void;
  vi.mocked(postWorldBuildAgentTurn).mockImplementation((_request,onProgress)=>{emit=onProgress!;return new Promise(()=>{});});
  const view=render(<Harness initial="build" buildBridge={bridge}/>);
  screen.getByRole('region',{name:'Build workspace'}).append(editor.view.dom);
  try{
   fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));
   const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
   fireEvent.change(input,{target:{value:'Write one proposed paragraph on this page.'}});
   fireEvent.click(screen.getByRole('button',{name:'Send message',exact:true}));
   await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));
   const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];const capability=request.build_write_capability!;
   if(kind==='newer-draft'){fireEvent.change(input,{target:{value:'Keep my newer thought'}});input.focus();}
   const prose={schema:'dmb_build_construction_v1' as const,action_id:capability.idempotency_key,reservation_sha256:SHA,
    conversation_id:capability.conversation_id,basis:capability.basis,origin:{client_turn_id:request.turn_id,durable_turn_id:'durable',turn_attempt:1,broker_operation_id:'op:1',arguments_sha256:SHA},provider_attempt_id:'provider',sequence:1,status:'building' as const,markdown:''};
   const plan={schema:'dmb_build_plan_construction_v2' as const,placement_id:'placement',basis:capability.basis,world_id:WORLD,
    conversation_id:capability.conversation_id,client_turn_id:request.turn_id,durable_turn_id:'durable',turn_attempt:1,working_snapshot_sha256:SHA,provider_attempt_id:'provider',sequence:1,status:'building' as const,objective:null,steps:[]};
   await act(async()=>emit(kind==='plan'?plan:prose));
   expect(screen.getByRole('button',{name:'Close conversation'})).toBeVisible();
   const filled=kind==='plan'?{...plan,sequence:2,objective:'Keep the wick dry.'}:kind==='table'?{...prose,sequence:2,markdown:'| Check |\n| --- |\n| Lid |\n'}:{...prose,sequence:2,markdown:'A covered box shelters the spare wick.'};
   await act(async()=>emit(filled));
   await screen.findByRole('region',{name:kind==='plan'?'Plan construction':'Object construction'});
   if(kind==='newer-draft'){
    expect(screen.getByRole('button',{name:'Close conversation'})).toBeVisible();expect(input).toHaveValue('Keep my newer thought');expect(input).toHaveFocus();
   }else{
    await waitFor(()=>expect(screen.queryByRole('button',{name:'Close conversation'})).not.toBeInTheDocument());
    fireEvent.click(screen.getByRole('button',{name:'Open',exact:true}));
    await act(async()=>emit({...filled,sequence:3}));
    expect(screen.getByRole('button',{name:'Close conversation'})).toBeVisible();
   }
   expect(JSON.stringify(editor.getJSON())).toBe(before);
  }finally{view.unmount();editor.destroy();}
 });
 it.each(['incomplete','stale'] as const)('does not close conversation for %s construction',async(kind)=>{
  const editor=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:'<p>Author page</p>'});
  const state:BuildComposeEditorState={editor,worldId:WORLD,documentId:'source-one',revision:2,contentSha256:SHA,visibility:'internal',draftGeneration:0,selectionGeneration:0,canEdit:true};
  const bridge=createBuildComposeBridge(()=>state,()=>undefined);let emit!:(progress:BuildObjectConstructionProgress)=>void;
  vi.mocked(postWorldBuildAgentTurn).mockImplementation((_request,onProgress)=>{emit=onProgress!;return new Promise(()=>{});});
  const view=render(<Harness initial="build" buildBridge={bridge}/>);screen.getByRole('region',{name:'Build workspace'}).append(editor.view.dom);
  try{
   fireEvent.click(await screen.findByRole('button',{name:'Open',exact:true}));const input=await screen.findByLabelText('Message DungeonBuddy');await waitFor(()=>expect(input).toBeEnabled());
   fireEvent.change(input,{target:{value:'Write one proposed paragraph on this page.'}});fireEvent.click(screen.getByRole('button',{name:'Send message',exact:true}));
   await waitFor(()=>expect(postWorldBuildAgentTurn).toHaveBeenCalledTimes(1));const request=vi.mocked(postWorldBuildAgentTurn).mock.calls[0][0];const cap=request.build_write_capability!;
   if(kind==='stale'){editor.commands.insertContent('New author writing');state.draftGeneration++;}
   await act(async()=>emit({schema:'dmb_build_construction_v1',action_id:cap.idempotency_key,reservation_sha256:SHA,conversation_id:cap.conversation_id,basis:cap.basis,
    origin:{client_turn_id:request.turn_id,durable_turn_id:'durable',turn_attempt:1,broker_operation_id:'op:1',arguments_sha256:SHA},provider_attempt_id:'provider',sequence:1,status:kind==='incomplete'?'incomplete':'building',markdown:'A proposed description.'}));
   if(kind==='incomplete')await screen.findByRole('region',{name:'Object construction'});
   expect(screen.getByRole('button',{name:'Close conversation'})).toBeVisible();
  }finally{view.unmount();editor.destroy();}
 });
});

});

it.each(["build","plan"] as const)("invalidates stale %s editor registrations and withholds guest work", surface => {
  const guest = vi.spyOn(guestSession, "guestBuildActive").mockReturnValue(false);
  const auth = vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
    status:"authenticated",subject:"gm",displayName:null,
  });
  try {
    const initialProps: Parameters<typeof useWorkingTarget>[0] = {
      title:"Keeper",editor: {isEditable:true, state:{doc:{content:{size:12000},
        textBetween:vi.fn((a:number,b:number) => a + "-" + b)},selection:{from:9000,to:9005}}} as unknown as import("@tiptap/core").Editor,
      surface,worldId:WORLD,localId:"local",generation:0,editable:true,populated:false,
      documentId:null,revision:null,dirty:false,
    };
    const hook = renderHook(useWorkingTarget,{initialProps});
    const empty = hook.result.current;
    expect(empty()).toEqual({state:"empty",account:"user:gm",surface,worldId:WORLD,localId:"local",
      documentId:null,revision:null,generation:0});
    hook.rerender({...initialProps,editor:{...initialProps.editor} as import("@tiptap/core").Editor});
    expect(empty()).toBeNull();
    expect(hook.result.current()?.state).toBe("empty");
    hook.rerender({...initialProps,populated:true,generation:1});
    const populated = hook.result.current;
    expect(populated()?.state).toBe("populated");
    const ask = (message:string, world= WORLD, account="user:gm") =>
      discussionExcerpt(populated, message, account, world, surface);
    for (const question of ["Who guards the keep?", "Where did our adventure end?",
      "What do we know about The Draft House?",
      "Please create a location named My Draft and connect it to Tower as located in."]) {
      expect(ask(question)).toBeUndefined();
    }
    expect(ask("Read this draft", "other")).toBeUndefined();
    expect(ask("Read this draft", WORLD, "other")).toBeUndefined();
    expect(initialProps.editor!.state.doc.textBetween).not.toHaveBeenCalled();
    expect(ask("Compare the selected text to the recap")).toEqual({
      title:"Keeper",text:"0-8000",selection:"9000-9005",truncated:true,
    });
    const saved = {...initialProps,generation:1,documentId:"saved",revision:1};
    hook.rerender(saved);
    expect(populated()).toBeNull();
    expect(ask("Read this draft")).toBeUndefined();
    expect(hook.result.current()?.state).toBe("saved");
    hook.rerender({...saved,dirty:true,generation:2});
    expect(hook.result.current()?.state).toBe("dirty");
    for (const unavailable of [{editable:false},{worldId:null},{revision:null}]) {
      hook.rerender({...saved,...unavailable});
      expect(hook.result.current()).toBeNull();
    }
    guest.mockReturnValue(true);
    hook.rerender(initialProps);
    expect(hook.result.current()).toBeNull();
    guest.mockReturnValue(false);
    hook.rerender(initialProps);
    expect(hook.result.current()).toBeNull();
    const fresh = {...initialProps,editor:{...initialProps.editor} as import("@tiptap/core").Editor};
    hook.rerender(fresh);
    const last = hook.result.current;
    expect(last()).toBeTruthy();
    auth.mockReturnValue({status:"authenticated",subject:"different",displayName:null});
    hook.rerender(fresh);
    expect(last()).toBeNull();
    expect(hook.result.current.excerpt()).toBeUndefined();
    auth.mockReturnValue({status:"authenticated",subject:"gm",displayName:null});
    hook.rerender({...fresh,title:"Other account's text"});
    expect(hook.result.current.excerpt()).toBeUndefined();
    auth.mockReturnValue({status:"authenticated",subject:"different",displayName:null});
    hook.rerender({...initialProps,editor:{...initialProps.editor} as import("@tiptap/core").Editor});
    expect(hook.result.current()?.account).toBe("user:different");
    const replacement = hook.result.current;
    hook.unmount();
    expect(replacement()).toBeNull();
  } finally { guest.mockRestore(); auth.mockRestore(); }
});

it.each(["build","plan"] as const)("writes once to the original empty %s editor with undo", surface => {
  const guest = vi.spyOn(guestSession, "guestBuildActive").mockReturnValue(false);
  const auth = vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
    status:"authenticated",subject:"gm",displayName:null,
  });
  const editor = new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:""});
  const input = document.createElement("input");
  document.body.appendChild(input);
  const initialProps = {editor, title:"", titleInput:{current:input}, createBranch:vi.fn(() => true), surface, worldId:WORLD, localId:"draft", generation:0,
    editable:true,populated:false,documentId:null,revision:null,dirty:false};
  const hook = renderHook(useWorkingTarget, {initialProps});
  try {
    const prepare = (message="Start this page with a sentence about dusk.") =>
      prepareDraftTurn(hook.result.current,message,"user:gm",WORLD,surface);
    for (const question of ["What should I write on this page?", "Suggest an opening.",
        "Write a short opening in chat based on this page", "Write a scene set in the adventure",
        "Write some ideas for this page", "Start this page with a storm?"]) {
      expect(prepare(question).apply).toBeUndefined();
    }
    const focus = vi.spyOn(input, "focus").mockImplementation(() => undefined);
    expect(prepare("Title this page Dusk").apply?.("Dusk")).toBe(false);
    focus.mockRestore();
    const branch = prepare("Draft three scenes in this adventure with combat only if talks fail.");
    if (surface === "plan") expect(branch.content?.requested_change).toBe("branch");
    else expect(branch.apply).toBeUndefined();
    const switched = prepare("Start this page with a scene set in Harrow Gate.");
    expect(switched.apply).toBeDefined();
    hook.rerender({...initialProps,localId:"other"});
    expect(switched.apply?.("Never here")).toBe(false);
    expect(branch.apply?.("Stale")).toBeFalsy();
    expect(initialProps.createBranch).not.toHaveBeenCalled();
    const stale = prepare();
    editor.commands.insertContent("Mine");
    expect(stale.apply?.("Never here")).toBe(false);
    expect(editor.getText()).toBe("Mine");
    editor.commands.undo();
    expect(prepare().apply?.("# Unsafe heading")).toBe(false);
    const turn = prepare();
    expect(turn.content?.requested_change).toBe("opening");
    expect(turn.apply?.("Dusk fell.")).toBe(true);
    expect(turn.apply?.("Dusk fell.")).toBe(false);
    expect(editor.getText()).toBe("Dusk fell.");
    expect(prepare().apply).toBeUndefined();
    editor.commands.undo();
    expect(editor.isEmpty).toBe(true);
    editor.commands.redo();
    expect(editor.getText()).toBe("Dusk fell.");
  } finally {input.remove();hook.unmount();editor.destroy();guest.mockRestore();auth.mockRestore();}
});

it.each(["build","plan"] as const)("revises the exact %s selection and appends only once", surface => {
  const guest = vi.spyOn(guestSession, "guestBuildActive").mockReturnValue(false);
  const auth = vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
    status:"authenticated",subject:"gm",displayName:null,
  });
  const editor = new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:"<p>The red door.</p><p>Knock twice.</p>"});
  const basis = {documentId:"saved",revision:2};
  const initialProps: Parameters<typeof useWorkingTarget>[0] = {editor, title:"Watch", createBranch:vi.fn(), surface, worldId:WORLD, localId:"draft", generation:0,
    editable:true,populated:true,...basis,dirty:false};
  const hook = renderHook(useWorkingTarget, {initialProps});
  try {
    const fork = "Draft three scenes in this adventure with combat only if talks fail.";
    expect(usesLocalSavedEdit(hook.result.current, fork, surface)).toBe(false);
    const revise = "Replace the selected text with blue.";
    const append = "Append a warning to this page.";
    const prepare = (message:string, target=basis) =>
      prepareDraftTurn(hook.result.current,message,"user:gm",WORLD,surface,target);
    expect(prepare(revise).apply).toBeUndefined();
    editor.commands.setTextSelection({from:5,to:8});
    expect(prepare(revise,{...basis,revision:1}).apply).toBeUndefined();
    const stale = prepare(revise);
    expect(stale.content?.selection).toBe("red");
    editor.commands.setTextSelection(1);
    editor.commands.setTextSelection({from:5,to:8});
    expect(stale.apply?.("old")).toBe(false);
    editor.commands.setTextSelection({from:4,to:9});
    const turn = prepare(revise);
    expect(turn.apply?.("blue")).toBe(true);
    expect(turn.apply?.("blue")).toBe(false);
    expect(editor.getText()).toBe("The blue door.\n\nKnock twice.");
    const add = prepare(append);
    expect(add.apply?.("Beware.")).toBe(true);
    expect(add.apply?.("Beware.")).toBe(false);
    expect(editor.getText()).toBe("The blue door.\n\nKnock twice.\n\nBeware.");
    editor.commands.undo();
    expect(editor.getText()).toBe("The blue door.\n\nKnock twice.");
    const section = "Add a section about weather to this page.";
    if (surface === "build") {
      expect(prepare(section).apply?.("## Rain\n\n[Wet](https://example.org)")).toBe(false);
      expect(prepare(section).apply?.("## Rain")).toBe(false);
      expect(prepare(section).apply?.("## Rain\n\nWater rises.")).toBe(true);
      expect(editor.getJSON().content?.at(-2)).toMatchObject({type:"heading",attrs:{level:2}});
      editor.commands.undo();
      expect(editor.getText()).toBe("The blue door.\n\nKnock twice.");
    } else expect(prepare(section).apply).toBeUndefined();
    const changed = prepare(append);
    hook.rerender({...initialProps,revision:3});
    expect(changed.apply?.("Old")).toBe(false);
    const before = editor.getJSON();
    editor.commands.clearContent();
    expect(usesLocalSavedEdit(hook.result.current, fork, surface)).toBe(surface === "plan");
    editor.commands.setContent(before);
    hook.rerender({...initialProps,documentId:null,revision:null});
    expect(prepareDraftTurn(hook.result.current,append,"user:gm",WORLD,surface).apply?.("Wait.")).toBe(true);
  } finally {hook.unmount();editor.destroy();guest.mockRestore();auth.mockRestore();}
});
