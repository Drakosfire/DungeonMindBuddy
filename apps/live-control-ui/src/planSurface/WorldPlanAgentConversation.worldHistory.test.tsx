import { EmptyPlayableBodyError, PlayableBodyTargetError } from "./agentEdit/planPlayableBodyTarget";
import * as turnApi from "../api/worldTurnApi";
import * as attempts from "../agentInteraction/conversationAttemptGroups";
import { canonicalPendingKey, legacyPendingKey } from '../agentInteraction/pendingTurnSlot';
import pendingBuildWire from '../test/pending-build-page-api.json';
import {writeComposerReferences,readComposerReferences} from '../agentInteraction/authoredGraphReferences';
import {BrowserReplyTiming} from '../agentInteraction/browserReplyTiming';
import {rulesAnswerFixture,fixtureHash} from '../test/rulesAnswerFixture';
import sharedWire from '../test/surface-native-http.json';
import openingWire from '../test/surface-native-plan-opening-http.json';
import {canonical} from '../shared/sourcePassageProtocol';
import {capturePlanPlacementCatalog} from './agentEdit/planPlacementCatalog';
import {sealWorldPlanAuthoringTarget} from './agentEdit/planAgentEditProposal';
vi.mock("../api/buildDocumentProposalApi", async original => ({
  ...await original<typeof import("../api/buildDocumentProposalApi")>(), listBuildProposals: async () => [],
}));
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useEffect } from "react";
import { Editor } from "@tiptap/core";
import { DEFAULT_MARKDOWN_EDITOR_EXTENSIONS } from "../tiptap/MarkdownEditorCore";
import { markdownToTiptapDoc } from "../tiptap/markdown/markdownToTiptap";
import { webcrypto, createHash } from "node:crypto";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import * as liveApi from "../api/liveApi";
import * as guestSession from "../guestWorld/guestBuildSession";
import * as buildProposalApi from "../api/buildDocumentProposalApi";
import * as conversationLibraryApi from "../api/conversationLibraryApi";
import type {
  AgentInteractionThread,
  AgentInteractionTurn,
  WorldAgentConversationHistoryResponse,
  WorldAgentConversationHistoryResponseV1,
  WorldAgentConversationHistoryResponseV2,
  WorldAgentConversationHistoryTurnV1,
  WorldAgentConversationHistoryTurnV2,
  WorldAgentConversationHistoryPlanTurnV3,
  WorldPlanAgentPlanContextV2,
  WorldPlanSourceOpenTargetV2,
  WorldPlanAgentTurnResponseV2,
  WorldPlanAgentTurnRequestV1,
  WorldPlanActionProjection,
  WorldPlanGraphAnswerContextStatusV1,
  WorldPlanGraphExecutionProjectionV1,
} from "../api/types";

const harness = vi.hoisted(() => ({
  worldId: "",
  documentId: "",
  host: null as HTMLElement | null,
  agent: null as any,
}));

vi.mock("../selectedWorld/SelectedWorldContext", async original => ({
  ...await original<typeof import("../selectedWorld/SelectedWorldContext")>(),
  useSelectedWorld: () => ({ kind: "managed", worldId: harness.worldId }),
}));
vi.mock("../agentInteraction/AskPluginSlot", () => ({
  useAskPluginSlotOptional: () => ({ hostElement: harness.host }),
  useRegisterAskPluginPresence: () => undefined,
}));
vi.mock("../agentInteraction/useAgentInteraction", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../agentInteraction/useAgentInteraction")>();
  return {
    useAgentInteraction: () => harness.agent ?? actual.useAgentInteraction(),
  };
});
vi.mock("../agentInteraction/usePublishAgentSurfaceContext", () => ({
  usePublishAgentSurfaceContext: () => undefined,
}));

import * as hostedAuth from "../auth/HostedAuthGate";
import { AgentInteractionProvider } from "../agentInteraction/AgentInteractionProvider";
import { WorldAgentConversationProvider, useWorldAgentConversationState } from "../agentInteraction/WorldAgentConversation";
import { activeThreadStorageKey, loadAgentThreadById, persistAgentThread } from "../agentInteraction/agentInteractionStorage";
import { useAgentInteraction } from "../agentInteraction/useAgentInteraction";
import { commandCanonicalDigest, verifiedCommandResolution, confirmedNewConversationStatus, newConversationRequestFingerprint, WorldPlanAgentConversation } from "./components/WorldPlanAgentConversation";
import { captureWorldPlanEditTarget, previewWorldPlanEditProposal, type WorldPlanEditEditorState } from "./agentEdit/planAgentEditProposal";
import type { PlanConversationPresentationHosts } from "./components/PlanConversationDockAdapter";
import { AGENT_TURN_HISTORY_CAP, threadIndexStorageKey, threadStorageKey } from "./components/agentInteractionHistory";

const worldId = "world-conversation-test";
const documentId = "saved-plan-test";
const surfaceInstanceId = "plan-surface-test";
const namespace = `world-plan-agent:world:${encodeURIComponent(worldId)}:document:${encodeURIComponent(documentId)}`;
const workRevisionId = "00000000-0000-4000-8000-000000000011";
const contentSha256 = "a".repeat(64);
const legacyThreadId = "legacy-thread-test";
const pendingAskClearedEventName = "dmb:world-plan-pending-ask-cleared:v1";
const pendingAskAcceptedEventName = "dmb:world-plan-ask-accepted:v1";
const detailObservers: MutationObserver[] = [];
const pendingAskEventListeners: { eventName: string; listener: EventListener }[] = [];

function getGraphContextToggle() {
  return screen.queryByRole("button", { name: "Use Test World facts · On" })
    ?? screen.getByRole("button", { name: "Use Test World facts · Off" });
}

function ensureWorldGraphAskEnabled() {
  const toggle = getGraphContextToggle();
  if (toggle.getAttribute("aria-pressed") !== "true") fireEvent.click(toggle);
}

function ensureWorldGraphAskDisabled() {
  const toggle = getGraphContextToggle();
  if (toggle.getAttribute("aria-pressed") === "true") fireEvent.click(toggle);
}

async function expandAnswerEvidence(index = 0) {
  await screen.findAllByText("Trace", {selector:"summary"});
  const controls = Array.from(document.querySelectorAll<HTMLSummaryElement>(
    ".world-plan-agent-conversation__turn-details > summary",
  ));
  const control = controls[index];
  if (!control) throw new Error(`Answer evidence trail ${index + 1} is not mounted.`);
  const disclosure = control.parentElement;
  if (disclosure instanceof HTMLDetailsElement && !disclosure.open) fireEvent.click(control);
  return disclosure;
}

async function expandAllAnswerEvidence() {
  await waitForConversationReady();
  await screen.findAllByText("Trace", {selector:"summary"});
  document.querySelectorAll<HTMLSummaryElement>(".world-plan-agent-conversation__turn-details > summary").forEach((control) => {
    const disclosure = control.parentElement;
    if (disclosure instanceof HTMLDetailsElement && !disclosure.open) fireEvent.click(control);
  });
}

function openLatestTurnDetails() {
  const transcript = screen.getByRole("region", { name: "World conversation transcript" });
  const latestTurn = transcript.querySelector("article[data-sequence]");
  const details = latestTurn?.querySelector(".world-plan-agent-conversation__turn-details");
  if (details && !details.hasAttribute("open")) fireEvent.click(details.querySelector("summary")!);
}

async function openRecoveryDetails() {
  const recovery = await waitFor(() => {
    const found = document.querySelector<HTMLElement>(".world-plan-agent-conversation__recovery-details");
    if (!found) throw new Error("Saved request recovery has not loaded yet");
    return found;
  });
  if (!recovery.hasAttribute("open")) fireEvent.click(recovery.querySelector("summary")!);
  for (const nested of recovery.querySelectorAll<HTMLElement>("details")) {
    if (!nested.hasAttribute("open")) fireEvent.click(nested.querySelector("summary")!);
  }
}

function makeTurn(
  sequence: number,
  turnId: string,
  userText: string,
  assistantText: string | null,
  surfaceId = "plan",
): WorldAgentConversationHistoryTurnV1 {
  return {
    turn_id: turnId,
    sequence,
    lifecycle_status: "completed",
    user_text: userText,
    assistant_text: assistantText,
    provenance: {
      world_id: worldId,
      surface_resolution: "resolved",
      surface_id: surfaceId,
      surface_instance_id: `${surfaceId}-instance`,
      primary_work: {
        resolution: "resolved",
        kind: surfaceId === "plan" ? "plan" : "build",
        object_id: surfaceId === "plan" ? documentId : "other-work",
        revision: null,
        content_sha256: null,
        object_revision: surfaceId === "plan" ? 7 : null,
        work_revision_id: surfaceId === "plan" ? workRevisionId : null,
        revision_n: surfaceId === "plan" ? 1 : null,
      },
      supporting_work: [],
      selected_object: {
        resolution: "absent",
        kind: null,
        object_id: null,
        revision: null,
        content_sha256: null,
        object_revision: null,
        work_revision_id: null,
        revision_n: null,
      },
    },
  };
}

function history(
  conversationId: string | null,
  pointerRevision: number,
  turns: WorldAgentConversationHistoryTurnV1[],
  nextBeforeSequence: number | null = null,
): WorldAgentConversationHistoryResponse {
  const absent = conversationId === null;
  return {
    schema: turns.some(row => "idempotency_key" in row) ? "dmb_agent_conversation_history_v4" : "dmb_agent_conversation_history_v1",
    world_id: worldId,
    conversation_state: absent ? "absent" : "active",
    conversation_id: conversationId,
    active_conversation_id: conversationId,
    pointer_revision: pointerRevision,
    turns,
    next_before_sequence: nextBeforeSequence,
  };
}

// Captured from SERVER #926 head 746711815577e022e6961b32c135395e00d36531 with the
// APP-STATE execution types from 7a8365a5a354e9d3c85e788112f7904f1e517cce:
// get_world_conversation_history -> project_plan_turn_context -> FastAPI response serializer.
// Mount this v2 wire body unchanged to join the accepted producer projection to the consumer.
const serverHistoryProjection: WorldAgentConversationHistoryResponseV2 = {
  "active_conversation_id": "00000000-0000-4000-8000-000000000031",
  "conversation_id": "00000000-0000-4000-8000-000000000031",
  "conversation_state": "active",
  "next_before_sequence": null,
  "pointer_revision": 4,
  "schema": "dmb_agent_conversation_history_v2",
  "turns": [
    {
      "assistant_text": "The western gate is watched.",
      "lifecycle_status": "completed",
      "plan_context": {
        "completion": {
          "answer_basis": "committed_plan_plus_world_graph",
          "answer_context_status": "graph_grounded",
          "answer_segments": [
            {
              "claim_id": "claim-internal-test",
              "evidence_ref_ids": [
                "evidence-internal-test"
              ],
              "graph_revision": "graph-revision-test",
              "kind": "graph_claim",
              "target_id": "assertion-internal-test",
              "target_kind": "assertion",
              "text": "The western gate is watched."
            }
          ],
          "citation_map": {
            "context_receipt_sha256": "c67e5dc4a2ef13672c0373330c8fd560dea3be9906045fcdce3ee30a7e791fec",
            "entries": [
              {
                "claim_id": "claim-internal-test",
                "evidence_ref_ids": [
                  "evidence-internal-test"
                ],
                "graph_revision": "graph-revision-test",
                "source_opened": false,
                "target_id": "assertion-internal-test",
                "target_kind": "assertion"
              }
            ],
            "schema": "dmb_graph_citation_map_v1"
          },
          "context_receipt_sha256": "c67e5dc4a2ef13672c0373330c8fd560dea3be9906045fcdce3ee30a7e791fec",
          "schema": "dmb_plan_world_graph_completion_v1"
        },
        "delivery_replay": false,
        "execution": {
          "authorization_state": "response_received",
          "automatic_redispatch": false,
          "claimability": "completed",
          "schema": "dmb_agent_plan_world_graph_execution_projection_v1"
        },
        "receipt": {
          "assembled_input": {
            "assembled_input_sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
            "assembler_version": "assembler-v1",
            "budget_policy_version": "budget-v1",
            "context_window_limit": 100,
            "dispatched_assertion_ids": [
              "assertion-internal-test"
            ],
            "dispatched_evidence_ref_ids": [
              "evidence-internal-test"
            ],
            "dispatched_packet_sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
            "dispatched_relationship_ids": [],
            "included_history": [],
            "output_token_reserve": 10,
            "packet_disposition": "included",
            "packet_disposition_reason": null,
            "provider_envelope_input_tokens": 10,
            "provider_model_name": "synthetic-model",
            "provider_model_version": "1",
            "source_token_accounting": [],
            "tokenizer_name": "utf8_json_bytes_plus_64_per_node_v1",
            "tokenizer_version": "v1"
          },
          "context_receipt_sha256": "c67e5dc4a2ef13672c0373330c8fd560dea3be9906045fcdce3ee30a7e791fec",
          "evidence_mode": "metadata_only",
          "graph_authority": {
            "admissibility_version": "gm-v1",
            "binding_version": 2,
            "campaign_id": null,
            "graph_revision": "graph-revision-test",
            "managed_world_id": "world-conversation-test",
            "native_world_id": "native-world-internal-test",
            "scope_mode": "world"
          },
          "graph_packet": {
            "candidate_assertion_ids": [
              "assertion-internal-test"
            ],
            "candidate_evidence_ref_ids": [
              "evidence-internal-test"
            ],
            "candidate_relationship_ids": [],
            "coverage_status": "complete",
            "evidence_sufficiency_policy_version": "sufficiency-v1",
            "evidence_sufficiency_status": "sufficient",
            "omission_reasons": [],
            "packet_serializer_version": "canonical-json-utf8-v1",
            "result_limit": 32,
            "retrieval_packet_sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
            "retrieval_status": "complete",
            "schema": "dmb_plan_world_graph_packet_v1",
            "selection_policy_version": "selection-v1",
            "truncated": false
          },
          "plan_basis": {
            "content_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "document_id": "saved-plan-test",
            "object_revision": 7,
            "revision_n": 1,
            "work_revision_id": "00000000-0000-4000-8000-000000000011",
            "world_id": "world-conversation-test"
          },
          "plan_context_policy": {
            "policy": "auto_plan_world",
            "schema": "dmb_plan_context_policy_v1"
          },
          "playable_target": null,
          "receipt_serializer_version": "canonical-json-utf8-v1",
          "schema": "dmb_agent_plan_world_graph_context_receipt_v1",
          "source_opened": false
        },
        "schema": "dmb_agent_plan_world_graph_context_response_v2"
      },
      "provenance": {
        "primary_work": {
          "content_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
          "kind": "plan",
          "object_id": "saved-plan-test",
          "object_revision": 7,
          "resolution": "resolved",
          "revision": "7",
          "revision_n": 1,
          "work_revision_id": "00000000-0000-4000-8000-000000000011"
        },
        "selected_object": {
          "content_sha256": null,
          "kind": null,
          "object_id": null,
          "object_revision": null,
          "resolution": "absent",
          "revision": null,
          "revision_n": null,
          "work_revision_id": null
        },
        "supporting_work": [],
        "surface_id": "plan",
        "surface_instance_id": "plan-main",
        "surface_resolution": "resolved",
        "world_id": "world-conversation-test"
      },
      "sequence": 1,
      "turn_id": "00000000-0000-4000-8000-000000000021",
      "user_text": "Who watches the western gate?"
    }
  ],
  "world_id": "world-conversation-test"
};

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

// Exact SERVER #930 response body emitted by get_world_conversation_history ->
// project_plan_turn_context -> FastAPI serialization; SHA-256: 9bcefddc6b4bd9854f8842f280a6c30d01e0eec5d493836f12685021c5682b46.
// The separate serverHistoryProjection above retains the non-null execution witness.
const serverCardTargetHistoryProjection: WorldAgentConversationHistoryResponseV2 = {
    "active_conversation_id": "00000000-0000-4000-8000-000000000031",
    "conversation_id": "00000000-0000-4000-8000-000000000031",
    "conversation_state": "active",
    "next_before_sequence": null,
    "pointer_revision": 4,
    "schema": "dmb_agent_conversation_history_v2",
    "turns": [
      {
        "assistant_text": "The western gate is watched.",
        "lifecycle_status": "completed",
        "plan_context": {
          "completion": {
            "answer_basis": "committed_plan_plus_world_graph",
            "answer_context_status": "graph_grounded",
            "answer_segments": [
              {
                "claim_id": "claim-internal-test",
                "evidence_ref_ids": [
                  "evidence-internal-test"
                ],
                "graph_revision": "graph-revision-3",
                "kind": "graph_claim",
                "target_id": "assertion-internal-test",
                "target_kind": "assertion",
                "text": "The western gate is watched."
              }
            ],
            "citation_map": {
              "context_receipt_sha256": "63043187af13a39b0f4792b664e905e1e52354b4a9a00c208e65474de40512b2",
              "entries": [
                {
                  "claim_id": "claim-internal-test",
                  "evidence_ref_ids": [
                    "evidence-internal-test"
                  ],
                  "graph_revision": "graph-revision-3",
                  "source_opened": false,
                  "target_id": "assertion-internal-test",
                  "target_kind": "assertion"
                }
              ],
              "schema": "dmb_graph_citation_map_v1"
            },
            "context_receipt_sha256": "63043187af13a39b0f4792b664e905e1e52354b4a9a00c208e65474de40512b2",
            "schema": "dmb_plan_world_graph_completion_v1"
          },
          "delivery_replay": false,
          "execution": null,
          "receipt": {
            "assembled_input": {
              "assembled_input_sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
              "assembler_version": "assembler-v1",
              "budget_policy_version": "budget-v1",
              "context_window_limit": 100,
              "dispatched_assertion_ids": [
                "assertion-internal-test"
              ],
              "dispatched_evidence_ref_ids": [
                "evidence-internal-test"
              ],
              "dispatched_packet_sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
              "dispatched_relationship_ids": [],
              "included_history": [],
              "output_token_reserve": 10,
              "packet_disposition": "included",
              "packet_disposition_reason": null,
              "provider_envelope_input_tokens": 10,
              "provider_model_name": "synthetic-model",
              "provider_model_version": "1",
              "source_token_accounting": [],
              "tokenizer_name": "utf8_json_bytes_plus_64_per_node_v1",
              "tokenizer_version": "v1"
            },
            "context_receipt_sha256": "63043187af13a39b0f4792b664e905e1e52354b4a9a00c208e65474de40512b2",
            "evidence_mode": "metadata_only",
            "graph_authority": {
              "admissibility_version": "gm-v1",
              "binding_version": 2,
              "campaign_id": null,
              "graph_revision": "graph-revision-3",
              "managed_world_id": "world-conversation-test",
              "native_world_id": "native:one",
              "scope_mode": "world"
            },
            "graph_packet": {
              "candidate_assertion_ids": [
                "assertion-internal-test"
              ],
              "candidate_evidence_ref_ids": [
                "evidence-internal-test"
              ],
              "candidate_relationship_ids": [],
              "coverage_status": "complete",
              "evidence_sufficiency_policy_version": "sufficiency-v1",
              "evidence_sufficiency_status": "sufficient",
              "omission_reasons": [],
              "packet_serializer_version": "canonical-json-utf8-v1",
              "result_limit": 32,
              "retrieval_packet_sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
              "retrieval_status": "complete",
              "schema": "dmb_plan_world_graph_packet_v1",
              "selection_policy_version": "selection-v1",
              "truncated": false
            },
            "plan_basis": {
              "content_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
              "document_id": "saved-plan-test",
              "object_revision": 7,
              "revision_n": 1,
              "work_revision_id": "00000000-0000-4000-8000-000000000011",
              "world_id": "world-conversation-test"
            },
            "plan_context_policy": {
              "policy": "auto_plan_world",
              "schema": "dmb_plan_context_policy_v1"
            },
            "playable_target": {
              "id": "scene:opening",
              "kind": "scene",
              "marker_grammar_version": "v1",
              "schema": "dmb_plan_playable_target_receipt_v1"
            },
            "receipt_serializer_version": "canonical-json-utf8-v1",
            "schema": "dmb_agent_plan_world_graph_context_receipt_v1",
            "source_opened": false
          },
          "schema": "dmb_agent_plan_world_graph_context_response_v2"
        },
        "provenance": {
          "primary_work": {
            "content_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "kind": "plan",
            "object_id": "saved-plan-test",
            "object_revision": 7,
            "resolution": "resolved",
            "revision": "7",
            "revision_n": 1,
            "work_revision_id": "00000000-0000-4000-8000-000000000011"
          },
          "selected_object": {
            "content_sha256": null,
            "kind": null,
            "object_id": null,
            "object_revision": null,
            "resolution": "absent",
            "revision": null,
            "revision_n": null,
            "work_revision_id": null
          },
          "supporting_work": [
            {
              "content_sha256": null,
              "kind": "dmb_plan_playable_target_v1",
              "object_id": "scene:opening",
              "object_revision": null,
              "resolution": "resolved",
              "revision": "v1",
              "revision_n": null,
              "work_revision_id": null
            }
          ],
          "surface_id": "plan",
          "surface_instance_id": "plan-main",
          "surface_resolution": "resolved",
          "world_id": "world-conversation-test"
        },
        "sequence": 2,
        "turn_id": "00000000-0000-4000-8000-000000000032",
        "user_text": "Who watches the western gate?"
      },
      {
        "assistant_text": "A legacy answer",
        "lifecycle_status": "completed",
        "provenance": {
          "primary_work": {
            "content_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "kind": "plan",
            "object_id": "saved-plan-test",
            "object_revision": 7,
            "resolution": "resolved",
            "revision": "7",
            "revision_n": 1,
            "work_revision_id": "00000000-0000-4000-8000-000000000011"
          },
          "selected_object": {
            "content_sha256": null,
            "kind": null,
            "object_id": null,
            "object_revision": null,
            "resolution": "absent",
            "revision": null,
            "revision_n": null,
            "work_revision_id": null
          },
          "supporting_work": [
            {
              "content_sha256": null,
              "kind": "dmb_plan_playable_target_v1",
              "object_id": "scene:opening",
              "object_revision": null,
              "resolution": "resolved",
              "revision": "v1",
              "revision_n": null,
              "work_revision_id": null
            }
          ],
          "surface_id": "plan",
          "surface_instance_id": "plan-main",
          "surface_resolution": "resolved",
          "world_id": "world-conversation-test"
        },
        "sequence": 1,
        "turn_id": "00000000-0000-4000-8000-000000000033",
        "user_text": "A legacy question"
      }
    ],
    "world_id": "world-conversation-test"
  };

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
      world_id: worldId,
      document_id: documentId,
      object_revision: options.request?.primary_work.expected_revision ?? 7,
      work_revision_id: workRevisionId,
      revision_n: options.request?.primary_work.expected_revision_n ?? 1,
      content_sha256: options.request?.primary_work.expected_content_sha256 ?? contentSha256,
    },
    playable_target: options.request?.playable_target ? {
      schema: "dmb_plan_playable_target_receipt_v1" as const,
      kind: options.request.playable_target.kind,
      id: options.request.playable_target.id,
      marker_grammar_version: "v1" as const,
    } : null,
    graph_authority: {
      managed_world_id: worldId,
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
      source_token_accounting: [{ source_kind: "plan" as const, source_id: documentId, input_tokens: 200 }],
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

function currentRecapPage(): Awaited<ReturnType<typeof liveApi.postWorldGraphRecapContextReadV2>> {
  return {
      schema: "dmb_recap_context_read_v2", outcome: "truncated",
      snapshot: { worldId: "native-world-internal-test", campaignId: "", scopeMode: "world",
        revisionId: "graph-revision-test", headRevisionId: "graph-revision-test", isHead: true,
        focus: { kind: "none", sessionId: null, campaignId: null }, admissibility: "gm" },
      contextAnchorId: "dm-context-anchor:v2:test",
      context: { contextAnchorId: "dm-context-anchor:v2:test", worldId: "native-world-internal-test",
        campaignId: "longmont-c2", graphRevisionId: "graph-revision-test", sourceArtifactId: "artifact-test",
        sourceRevisionId: "source-revision-test", sourceUri: "repo://recaps/session-22.md", contentSha256: "e".repeat(64),
        expectedSessionId: "session-22", canonicalHeading: "# Session 22 Recap", legacySessionHeading: "## Session 22:", legacyRecapMarker: "**Recap**:",
        selectorSchema: "dm_recap_context_section_selector_v2", selectorPolicy: "markdown-session-recap-v2" },
      mediaType: "text/markdown", content: "Related Session 22 passage", headingLine: 1, selectedForm: "canonical_h1", sessionHeadingLine: 1, recapMarkerLine: null, lineStart: 2, lineEnd: 3,
      sectionSha256: "a".repeat(64), offsetChars: 0, truncated: true, nextContinuation: "recap-page:v2:" + "b".repeat(64) + ":26", diagnostics: [],
    };
}

function sourceOpenTargets(): WorldPlanSourceOpenTargetV2[] {
  const authority = {
    claim_id: "claim-internal-test", source_artifact_id: "artifact-test", source_revision_id: "source-revision-test", source_name: null,
    managed_world_id: worldId, native_world_id: "native-world-internal-test", binding_version: 3,
    scope_mode: "world" as const, campaign_id: null,
    focus: { kind: "none" as const, session_id: null, campaign_id: null },
    admissibility: "gm" as const, graph_revision: "graph-revision-test",
  };
  return [
    { ...authority, schema: "dmb_agent_evidence_anchor_open_target_v1", kind: "evidence_anchor",
      anchor_id: "anchor-test", evidence_ref_id: "evidence-internal-test", source_read_id: null, read_outcome: null },
    { ...authority, schema: "dmb_agent_related_recap_context_open_target_v2", kind: "related_recap_context",
      context_anchor_id: "dm-context-anchor:v2:test", provenance_evidence_ref_id: "evidence-internal-test",
      source_campaign_id: "longmont-c2", source_uri: "repo://recaps/session-22.md", content_sha256: "e".repeat(64), expected_session_id: "session-22",
      canonical_heading: "# Session 22 Recap", legacy_session_heading: "## Session 22:", legacy_recap_marker: "**Recap**:", selector_schema: "dm_recap_context_section_selector_v2",
      selector_policy: "markdown-session-recap-v2" },
  ];
}

async function resealPlanGraphContext(context: WorldPlanAgentPlanContextV2): Promise<WorldPlanAgentPlanContextV2> {
  const { context_receipt_sha256: _ignored, ...receiptPayload } = context.receipt;
  const digest = await sha256Hex(canonicalJson(receiptPayload));
  context.receipt.context_receipt_sha256 = digest;
  if (context.completion) {
    context.completion.context_receipt_sha256 = digest;
    if (context.completion.citation_map) context.completion.citation_map.context_receipt_sha256 = digest;
  }
  return context;
}

async function historyV2(
  conversationId: string | null,
  pointerRevision: number,
  turns: WorldAgentConversationHistoryTurnV2[],
  nextBeforeSequence: number | null = null,
): Promise<WorldAgentConversationHistoryResponseV2> {
  const absent = conversationId === null;
  return {
    schema: "dmb_agent_conversation_history_v2",
    world_id: worldId,
    conversation_state: absent ? "absent" : "active",
    conversation_id: conversationId,
    active_conversation_id: conversationId,
    pointer_revision: pointerRevision,
    turns: turns.map(({ idempotency_key: _key, ...turn }: WorldAgentConversationHistoryTurnV2 & { idempotency_key?: string }) => turn),
    next_before_sequence: nextBeforeSequence,
  };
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

async function historyV3(
  conversationId: string | null,
  pointerRevision: number,
  turns: WorldAgentConversationHistoryPlanTurnV3[],
): Promise<WorldAgentConversationHistoryResponse> {
  const absent = conversationId === null;
  return {
    schema: "dmb_agent_conversation_history_v3",
    world_id: worldId,
    conversation_state: absent ? "absent" : "active",
    conversation_id: conversationId,
    active_conversation_id: conversationId,
    pointer_revision: pointerRevision,
    turns,
    next_before_sequence: null,
  };
}

function withPersistedCorrelation(
  turn: WorldAgentConversationHistoryTurnV2,
  idempotencyKey: string,
  durableTurnId = "00000000-0000-4000-8000-000000000090",
): WorldAgentConversationHistoryPlanTurnV3 {
  if (!turn.plan_context) throw new Error("The synthetic v3 history row must include the producer's Plan receipt/completion projection.");
  return { ...turn, turn_id: durableTurnId, idempotency_key: idempotencyKey };
}

async function policyResponse(
  request: WorldPlanAgentTurnRequestV1,
  conversationId: string,
  answer: string,
  status: WorldPlanGraphAnswerContextStatusV1 = "graph_grounded",
): Promise<WorldPlanAgentTurnResponseV2> {
  const legacy = agentResponse(request, conversationId, answer);
  const graphGrounded = status === "graph_grounded" || status === "graph_grounded_partial";
  return {
    ...legacy,
    schema: "dmb_agent_turn_response_v2",
    answer: { ...legacy.answer, graph_grounded: graphGrounded },
    plan_context: await planGraphContext(status, { request }),
  };
}

function agentResponse(request: WorldPlanAgentTurnRequestV1, conversationId: string, answer: string) {
  return {
    schema: "dmb_agent_turn_response_v1",
    client_thread_id: request.client_thread_id,
    turn_id: request.turn_id,
    surface: {
      surface_id: "plan",
      instance_id: request.surface.instance_id,
      status: "resolved",
    },
    owner_scope: {
      status: "resolved",
      kind: "world",
      owner_id: worldId,
      name: "Test World",
    },
    primary_work: {
      status: "resolved",
      kind: "plan",
      object_id: documentId,
      revision_used: request.primary_work.expected_revision,
      expected_revision: request.primary_work.expected_revision,
      content_basis: {
        world_id: worldId,
        document_id: documentId,
        object_revision: request.primary_work.expected_revision,
        work_revision_id: workRevisionId,
        revision_n: request.primary_work.expected_revision_n,
        content_sha256: request.primary_work.expected_content_sha256,
        committed_status: "committed",
        has_divergent_working_copy: false,
      },
    },
    client_work_state_reported: request.client_work_state,
    graph: {
      status: "not_requested",
      world_id: null,
      campaign_id: null,
      scope_mode: null,
      revision_id: null,
      focus: null,
      selection_node_id: null,
      selection_found: null,
      head_revision_id: null,
      is_head: null,
    },
    conversation: {
      client_thread_id: request.client_thread_id,
      turn_id: request.turn_id,
      pointer_status: "accepted",
      pointer_id: null,
      conversation_id: conversationId,
    },
    answer: {
      status: "ok",
      text: answer,
      code: null,
      message: null,
      graph_grounded: false,
      trace: {},
    },
  };
}

function durableReplayResponse(request: WorldPlanAgentTurnRequestV1, conversationId: string, answer: string) {
  const accepted = agentResponse(request, conversationId, answer);
  return {
    ...accepted,
    primary_work: { ...accepted.primary_work, content_basis: null },
    conversation: { ...accepted.conversation, pointer_status: "reused" },
    answer: {
      ...accepted.answer,
      trace: {
        schema: "dmb_agent_turn_trace_v1",
        trace_id: "00000000-0000-4000-8000-000000000099",
        agent_thread_id: request.client_thread_id,
        turn_id: request.turn_id,
        runtime: "durable_receipt",
        backend: "application_state",
        mode: "replay",
        status: "ok",
        usage: {},
        model_calls: [],
        spans: [],
        steps: [],
        context_summary: {},
        artifact_refs: [],
        warnings: ["durable_turn_replay_no_provider_dispatch"],
        conversation_context: "durable_replay",
      },
    },
  };
}

function fullLegacyThread(): AgentInteractionThread {
  const thread = legacyThread();
  const first = thread.turns[0]!;
  return {
    ...thread,
    turns: Array.from({ length: AGENT_TURN_HISTORY_CAP }, (_, index) => ({
      ...first,
      turnId: `legacy-turn-${index + 1}`,
      askedAt: `2026-01-01T00:${String(index).padStart(2, "0")}:00.000Z`,
      completedAt: `2026-01-01T00:${String(index).padStart(2, "0")}:30.000Z`,
      question: `Legacy question ${index + 1}`,
      answer: `Legacy answer ${index + 1}`,
    })),
  };
}

function ActualProviderScopeInitializer() {
  const agent = useAgentInteraction();
  useEffect(() => {
    agent.rehydrateScope({
      campaignId: namespace,
      sessionNumber: null,
      surfaceId: "plan",
      documentId,
    });
    agent.setPaneOpen(true);
  }, []);
  return null;
}

async function sha256Hex(value: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function readBlob(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error ?? new Error("Could not read exported history."));
    reader.readAsText(blob);
  });
}

function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });
  return { promise, resolve, reject };
}

interface ConversationTestProps {
  playMode?:Parameters<typeof WorldPlanAgentConversation>[0]["playMode"];
  documentId?: string;
  revision?: number;
  editBridge?: any;
  playableTarget?: { kind: "scene" | "beat" | "choice" | "option"; id: string } | null;
  playableEditTarget?: { kind: "scene" | "beat" | "choice" | "option"; id: string; generation: number } | null;
  playableEditTargetGeneration?: number;
  playableEditTargetDirty?: boolean;
  playableEditTargetStale?: boolean;
  playableTargetBasis?: { revision: number; contentSha256: string } | null;
  playableTargetStale?: boolean;
  selectionGeneration?: number;
  draftGeneration?: number;
  savedDirty?: boolean;
  presentationHosts?: PlanConversationPresentationHosts;
  onSavePlan?: () => void;
  imagePromptHost?: { unavailableReason: string | null; open: (prompt: string) => boolean };
  savePlanEnabled?: boolean;
  editorSelectionActive?: boolean;
  playableTargetLabel?: string;
  playableEditTargetLabel?: string;
}

function conversationElement(props: ConversationTestProps = {}) {
  const revision = props.revision ?? 7;
  const playableTarget = props.playableTarget ?? null;
  const hasExplicitTargetBasis = Object.prototype.hasOwnProperty.call(props, "playableTargetBasis");
  const playableTargetBasis = hasExplicitTargetBasis
    ? props.playableTargetBasis ?? null
    : playableTarget ? { revision: 7, contentSha256 } : null;
  return (
    <WorldPlanAgentConversation
      worldId={worldId}
      worldName="Test World"
      playMode={props.playMode}
      documentId={props.documentId ?? documentId}
      surfaceInstanceId={surfaceInstanceId}
      revision={revision}
      editBridge={props.editBridge ?? null}
      draftGeneration={props.draftGeneration ?? 0}
      selectionGeneration={props.selectionGeneration ?? 0}
      savedDirty={props.savedDirty ?? false}
      pageReady
      saveInFlight={false}
      presentationHosts={props.presentationHosts}
      onSavePlan={props.onSavePlan}
      imagePromptHost={props.imagePromptHost}
      savePlanEnabled={props.savePlanEnabled}
      editorSelectionActive={props.editorSelectionActive}
      playableTargetLabel={props.playableTargetLabel}
      playableEditTargetLabel={props.playableEditTargetLabel}
      playableTarget={playableTarget}
      playableEditTarget={props.playableEditTarget}
      playableEditTargetGeneration={props.playableEditTargetGeneration}
      playableEditTargetDirty={props.playableEditTargetDirty ?? false}
      playableEditTargetStale={props.playableEditTargetStale ?? false}
      playableTargetBasis={playableTargetBasis}
      playableTargetStale={props.playableTargetStale ?? false}
    />
  );
}

function historyTurnForAsk(
  request: WorldPlanAgentTurnRequestV1,
  answer: string,
): WorldAgentConversationHistoryTurnV1 & { idempotency_key: string } {
  const turn = makeTurn(1, request.turn_id, request.message, answer);
  turn.provenance.surface_id = request.surface.surface_id;
  turn.provenance.surface_instance_id = request.surface.instance_id;
  turn.provenance.primary_work = {
    ...turn.provenance.primary_work,
    revision: String(request.primary_work.expected_revision),
    content_sha256: request.primary_work.expected_content_sha256,
    object_revision: request.primary_work.expected_revision,
    work_revision_id: workRevisionId,
    revision_n: request.primary_work.expected_revision_n,
  };
  turn.provenance.supporting_work = request.playable_target ? [{
    resolution: "resolved",
    kind: "dmb_plan_playable_target_v1",
    object_id: request.playable_target.id,
    revision: "v1",
    content_sha256: null,
    object_revision: null,
    work_revision_id: null,
    revision_n: null,
  }] : [];
  const hash = createHash('sha1').update(Buffer.from('6ba7b8119dad11d180b400c04fd430c8','hex'))
    .update(`dmb-agent-turn:${worldId}:${request.turn_id}`).digest().subarray(0,16);
  hash[6] = (hash[6] & 0x0f) | 0x50; hash[8] = (hash[8] & 0x3f) | 0x80;
  const hex = hash.toString('hex');
  return {...turn,idempotency_key:`${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`};
}

function policyHistoryTurn(
  sequence: number,
  turnId: string,
  question: string,
  answer: string | null,
  context: WorldPlanAgentPlanContextV2,
  lifecycle: WorldAgentConversationHistoryTurnV2["lifecycle_status"] = "completed",
  request?: WorldPlanAgentTurnRequestV1,
): WorldAgentConversationHistoryTurnV2 {
  const turn = makeTurn(sequence, turnId, question, answer);
  const work=context.receipt.schema==='dmb_surface_native_context_receipt_v1'?context.receipt.work_context:context.receipt;
  const basis = work.plan_basis;
  if (request) {
    turn.provenance.surface_id = request.surface.surface_id;
    turn.provenance.surface_instance_id = request.surface.instance_id;
  }
  turn.provenance.primary_work = {
    resolution: "resolved",
    kind: "plan",
    object_id: basis.document_id,
    revision: String(basis.object_revision),
    content_sha256: basis.content_sha256,
    object_revision: basis.object_revision,
    work_revision_id: basis.work_revision_id,
    revision_n: basis.revision_n,
  };
  const target = work.playable_target;
  turn.provenance.supporting_work = target ? [{
    resolution: "resolved",
    kind: "dmb_plan_playable_target_v1",
    object_id: target.id,
    revision: target.marker_grammar_version,
    content_sha256: null,
    object_revision: null,
    work_revision_id: null,
    revision_n: null,
  }] : [];
  return { ...turn, lifecycle_status: lifecycle, plan_context: context };
}

async function failedV3HistoryTurn(
  correlatedRequest: WorldPlanAgentTurnRequestV1,
  options: {
    rowRequest?: WorldPlanAgentTurnRequestV1;
    durableTurnId?: string;
    execution?: WorldPlanGraphExecutionProjectionV1;
  } = {},
): Promise<WorldAgentConversationHistoryPlanTurnV3> {
  const rowRequest = options.rowRequest ?? correlatedRequest;
  const context = await planGraphContext("plan_only_graph_unused", {
    request: rowRequest,
    completion: false,
    execution: options.execution ?? {
      schema: "dmb_agent_plan_world_graph_execution_projection_v1",
      claimability: "blocked_unknown_or_sent",
      authorization_state: "response_received",
      automatic_redispatch: false,
    },
  });
  const turn = policyHistoryTurn(
    1,
    correlatedRequest.turn_id,
    correlatedRequest.message,
    null,
    context,
    "failed",
    rowRequest,
  );
  return withPersistedCorrelation(
    turn,
    await expectedHistoryCorrelationKey(worldId, correlatedRequest.turn_id),
    options.durableTurnId ?? "ce97be5a-18b5-4fb5-a820-8161716fe516",
  );
}

function legacyThread(): AgentInteractionThread {
  const turn: AgentInteractionTurn = {
    turnId: "legacy-turn-1",
    askedAt: "2026-01-01T00:00:00.000Z",
    completedAt: "2026-01-01T00:01:00.000Z",
    question: "Legacy question",
    answer: "Legacy only fact",
    backend: "hermes",
    status: "ok",
  };
  return {
    threadId: legacyThreadId,
    title: "Old local thread",
    createdAt: "2026-01-01T00:00:00.000Z",
    updatedAt: "2026-01-01T00:01:00.000Z",
    campaignId: namespace,
    session: null,
    documentId,
    surfaceId: "plan",
    activeBackend: "hermes",
    hermesSession: { sessionId: "legacy-provider-session", pointerId: "legacy-pointer" },
    turns: [turn],
  };
}

function setHarness() {
  harness.worldId = worldId;
  harness.documentId = documentId;
  harness.host = document.createElement("div");
  document.body.appendChild(harness.host);
  const thread = legacyThread();
  harness.agent = {
    activeThread: thread,
    scope: {
      campaignId: namespace,
      surfaceId: "plan",
      sessionNumber: null,
      documentId,
    },
    paneState: { isOpen: true },
    updateThread: vi.fn((nextThread: AgentInteractionThread) => { harness.agent.activeThread = nextThread; }),
    createThread: vi.fn(),
  };
  return thread;
}

async function mountComponent(
  revision = 7,
  editBridge: any = null,
  playableTarget: { kind: "scene" | "beat" | "choice" | "option"; id: string } | null = null,
  playableTargetStale = false,
  editScope: Partial<ConversationTestProps> = {},
) {
  const mounted = render(conversationElement({
    ...editScope,
    revision,
    editBridge,
    playableTarget,
    playableTargetStale,
  }));
  // These legacy controller tests exercise Plan-only request/recovery behavior.
  // Graph-context behavior has dedicated tests that opt in explicitly.
  ensureWorldGraphAskDisabled();
  await waitForConversationReady();
  return mounted;
}

function committedRevision(selectedDocumentId = documentId) {
  return {
    schema_version: "dmb_workspace_committed_revision_v2",
    scope_mode: "world",
    world_id: worldId,
    campaign_id: null,
    document_id: selectedDocumentId,
    kind: "plan",
    status: "active",
    object_revision: 7,
    work_revision_id: workRevisionId,
    revision_n: 1,
    content_sha256: contentSha256,
    markdown: "# Saved Plan",
    has_divergent_working_copy: false,
  };
}

async function capturedCardBodyEdit(targetBodyMarkdown: string) {
  const target = { kind: "scene" as const, id: "scene:arrival" };
  const targetBodySha256 = await sha256Hex(targetBodyMarkdown);
  const bodyTarget = {
    target,
    markerGrammarVersion: "v2" as const,
    bodyScope: "heading_body" as const,
    rangeSemanticsVersion: "plan-playable-ranges-v1" as const,
    bodySerializationVersion: "plan-playable-body-markdown-v1" as const,
    targetBodyMarkdown,
    targetBodySha256,
    from: 10,
    to: 30,
    rootStartIndex: 0,
    rootEndIndex: 2,
    protectedReferences: [],
  };
  return {
    editor: { isDestroyed: false },
    request: {
      document_id: documentId,
      world_id: worldId,
      session: 1,
      base_revision: 7,
      base_content_sha256: contentSha256,
      draft_markdown: "# Draft Plan\n\nScene content.",
      draft_sha256: "d".repeat(64),
      target_kind: "replace_playable_body" as const,
      selected_text: "",
      playable_target: target,
      body_serialization_version: bodyTarget.bodySerializationVersion,
      target_body_markdown: targetBodyMarkdown,
      target_body_sha256: targetBodySha256,
    },
    from: bodyTarget.from,
    to: bodyTarget.to,
    editorJson: "{}",
    selectionJson: "[]",
    draftGeneration: 0,
    selectionGeneration: 0,
    playableTargetGeneration: 2,
    playableBodyTarget: bodyTarget,
  };
}

function setupApi(initialHistory: WorldAgentConversationHistoryResponse, inspectSavedReplies = true) {
  vi.spyOn(liveApi, "getWorldAgentTurnContextTrace").mockImplementation(async (world, turn) => ({
    schema: "dmb_agent_turn_context_trace_response_v1", world_id: world, turn_id: turn, attempts: [],
  }));
  let currentHistory = initialHistory;
  let currentBasis = committedRevision();
  let olderPage: WorldAgentConversationHistoryResponse | null = null;
  let olderHandler: (() => Promise<WorldAgentConversationHistoryResponse>) | null = null;
  const historyCalls: Array<{ limit?: number; beforeSequence?: number; signal?: AbortSignal }> = [];
  const liveHistory = (page: WorldAgentConversationHistoryResponse): WorldAgentConversationHistoryResponse => ({
...page,
    schema: page.schema === 'dmb_agent_conversation_history_v4' ? page.schema : 'dmb_agent_conversation_history_v3',
    turns: page.turns.map(turn => ({ ...turn, idempotency_key: 'idempotency_key' in turn ? turn.idempotency_key : '00000000-0000-4000-8000-000000000099' }))
} as WorldAgentConversationHistoryResponse);
  const messages = (page: WorldAgentConversationHistoryResponse) => { const wire = liveHistory(page); return { schema: "dmb_active_conversation_messages_v4" as const, world_id: wire.world_id, conversation_state: wire.conversation_state, conversation_id: wire.conversation_id, active_conversation_id: wire.active_conversation_id, pointer_revision: wire.pointer_revision, next_before_sequence: wire.next_before_sequence ?? null, messages: wire.turns.map(turn => ({ turn_id: turn.turn_id, sequence: turn.sequence, status: turn.lifecycle_status, user_text: turn.user_text, assistant_text: turn.assistant_text, citation_preview: null, reply_object: null, authored_references: turn.authored_references??null, revision: 1, idempotency_key: "idempotency_key" in turn ? turn.idempotency_key : "", provenance: turn.provenance })) }; };
  const getMessages = vi.spyOn(conversationLibraryApi, 'readActiveConversationMessages').mockImplementation(async (_world, before, signal) => {
    historyCalls.push({ limit: 50, beforeSequence: before, signal });
    const page = liveHistory(before !== undefined ? (olderHandler ? await olderHandler() : olderPage ?? currentHistory) : currentHistory);
    return messages(page);
  });

  const getHistory = vi.spyOn(liveApi, "getWorldAgentConversationHistory").mockImplementation(async (_world, options = {}) => {
    // Text arrives before independently inspected receipts, as on the live read path.
    await new Promise(resolve => setTimeout(resolve, 20));
    if (options.limit === 1) { const page = liveHistory(currentHistory); const row = page.turns.find(turn => turn.sequence === options.beforeSequence! - 1) ?? (olderPage ? liveHistory(olderPage).turns.find(turn => turn.sequence === options.beforeSequence! - 1) : undefined); return { ...page, turns: row ? [row] : [], next_before_sequence: null } as WorldAgentConversationHistoryResponse; }
    if (options.beforeSequence !== undefined) {
      if (olderHandler) return olderHandler();
      if (olderPage) return olderPage;
    }
    return liveHistory(currentHistory);
  });
  const getPlanBasis = vi.spyOn(liveApi, "getWorldOwnedPlanCommittedRevision")
    .mockImplementation(async () => currentBasis as any);
  vi.spyOn(liveApi, "getWorldPlanDocumentEditActions").mockResolvedValue({
    schema_version: "dmb_world_plan_action_projection_v1",
    basis: {
      world_id: worldId,
      document_id: documentId,
      object_revision: 7,
      work_revision_id: workRevisionId,
      revision_n: 1,
      content_sha256: contentSha256,
    },
    actions: [],
  });
  vi.spyOn(liveApi, "getWorldPlanConversationActions").mockImplementation(async (_world, conversationId) => ({
    schema_version: "dmb_world_plan_action_conversation_projection_v1",
    world_id: worldId, conversation_id: conversationId,
    actions: [], next_before_action_sequence: null,
  }));
  if (inspectSavedReplies) {
    // Existing citation/action cases exercise replies explicitly opened by the user.
    // Opening latency and lazy-read regressions opt out of this interaction helper.
    const clicked = new WeakSet<Element>();
    const observer = new MutationObserver(() => {
      for (const button of screen.queryAllByText('Trace', {selector: 'summary'})) if (!clicked.has(button) && !button.closest("details")?.open) {
        clicked.add(button); act(() => fireEvent.click(button));
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });
    detailObservers.push(observer);
  }
  return {
    getHistory,
    getMessages,
    messages,
    getPlanBasis,
    historyCalls,
    setCurrent(value: WorldAgentConversationHistoryResponse) { currentHistory = value; },
    setPlanBasis(value: ReturnType<typeof committedRevision>) { currentBasis = value; },
    setOlder(value: WorldAgentConversationHistoryResponse) { olderPage = value; },
    setOlderHandler(value: () => Promise<WorldAgentConversationHistoryResponse>) { olderHandler = value; },
  };
}

function pendingAskKeys(): string[] {
  return Object.keys(localStorage).filter((key) =>
    key.startsWith(`dmb:world-plan-pending-ask:v1:${encodeURIComponent(worldId)}:${encodeURIComponent(documentId)}:`));
}

async function waitForConversationReady(details = true) {
  await waitFor(() => expect(screen.getByRole("region", { name: "World conversation transcript" })).toHaveAttribute("aria-busy", "false"));
  if (details) {
    // These existing action/citation tests start from explicitly opened saved replies.
    for (const button of screen.queryAllByText('Trace', {selector: 'summary'})) if (!button.closest('details')?.open) fireEvent.click(button);
    await waitFor(() => expect(screen.queryAllByText('Loading reply details…')).toHaveLength(0));
  }

}

async function leavePendingGraphAsk(
  playableTarget: { kind: "scene" | "beat" | "choice" | "option"; id: string },
  initialHistory: WorldAgentConversationHistoryResponseV1 = history("conversation-a", 10, []),
  revisionN = 1,
  requestIds?: { clientThreadId: string; turnId: string },
  inspectSavedReplies = true,
) {
  const api = setupApi(initialHistory, inspectSavedReplies);
  if (revisionN !== 1) api.setPlanBasis({ ...committedRevision(), revision_n: revisionN });
  const sent: WorldPlanAgentTurnRequestV1[] = [];
  const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
    sent.push(request);
    throw new Error("connection reset after dispatch");
  });
  const mounted = render(conversationElement({ playableTarget, selectionGeneration: 0 }));

  await waitForConversationReady();
  ensureWorldGraphAskEnabled();
  fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
    target: { value: "Who watches the western gate?" },
  });
  if (requestIds) {
    vi.spyOn(crypto, "randomUUID")
      .mockReturnValueOnce(requestIds.clientThreadId)
      .mockReturnValueOnce(requestIds.turnId);
  }
  fireEvent.click(screen.getByRole("button", { name: "Send message" }));
  expect(await screen.findByText(/outcome of this Ask is uncertain/)).toBeInTheDocument();
  expect(await screen.findByText(/Saved Asks stay in browser storage/)).toBeInTheDocument();
  // An uncertain submission stays in recovery. Prefilling it risks a duplicate.
  expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("");
  expect(JSON.parse(localStorage.getItem(pendingAskKeys()[0]!)!).request.message).toBe("Who watches the western gate?");
  expect(screen.getByRole("button", { name: "Refresh World history" })).toBeEnabled();
  expect(postAsk).toHaveBeenCalledTimes(1);
  expect(pendingAskKeys()).toHaveLength(1);
  return { api, mounted, postAsk, request: sent[0]! };
}

function capturePendingAskEvents(eventName: string): CustomEvent<unknown>[] {
  const events: CustomEvent<unknown>[] = [];
  const listener: EventListener = (event) => events.push(event as CustomEvent<unknown>);
  pendingAskEventListeners.push({ eventName, listener });
  window.addEventListener(eventName, listener);
  return events;
}

function pendingCommandKeys(): string[] {
  return Object.keys(localStorage).filter((key) =>
    key.startsWith(`dmb:world-agent-new-conversation:v1:${encodeURIComponent(worldId)}:`));
}

beforeAll(() => {
  Object.defineProperty(globalThis, "crypto", { configurable: true, value: webcrypto });
});

beforeEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
  sessionStorage.clear();
  setHarness();
});

afterEach(() => {
  detailObservers.splice(0).forEach(observer => observer.disconnect());
  cleanup();
  vi.restoreAllMocks();
  for (const { eventName, listener } of pendingAskEventListeners.splice(0)) {
    window.removeEventListener(eventName, listener);
  }
  localStorage.clear();
  document.body.innerHTML = "";
  harness.host = null;
});

const cardEditScope: Partial<ConversationTestProps> = {
  playableEditTarget: { kind: "scene", id: "scene:arrival", generation: 2 },
  playableEditTargetGeneration: 2,
};

describe("World Plan conversation consumer", () => {

  it.each(["authenticated", "local_operator"] as const)(
    "loads legacy Plan action projections only for the local operator (%s)",
    async (status) => {
      vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
        status, subject: status === "authenticated" ? "pilot-owner" : null,
        displayName: null,
      });
      const api = setupApi(history("conversation-a", 4, []));
      const documentActions = vi.mocked(liveApi.getWorldPlanDocumentEditActions);
      const conversationActions = vi.mocked(liveApi.getWorldPlanConversationActions);

      await mountComponent();
      await waitForConversationReady();
      expect(api.getMessages).toHaveBeenCalledWith(worldId, undefined, expect.any(AbortSignal), undefined);

      if (status === "local_operator") {
        expect(documentActions).toHaveBeenCalledWith(worldId, documentId);
        await waitFor(() => expect(conversationActions).toHaveBeenCalledWith(worldId, "conversation-a"));
      } else {
        expect(documentActions).not.toHaveBeenCalled();
        expect(conversationActions).not.toHaveBeenCalled();
      }
    },
  );

  it.each(["failed", "indeterminate", "pending"] as const)("mounts lazy evidence inspection for a %s saved Action without an Ask identity", async (status) => {
    setupApi(history("conversation-a", 4, []));
    const action = {
      action_id: "00000000-0000-4000-8000-000000000091", action_type: "revise" as const,
      status,
      basis: { world_id: worldId, document_id: documentId, object_revision: 6,
        work_revision_id: workRevisionId, revision_n: 1, content_sha256: contentSha256 },
      instruction: "Add a sourced arrival detail", assistant_summary: null,
      action_sequence: 1, accepted_at: "2026-10-18T00:00:00Z", completed_at: null,
      playable_target_receipt: null,
      consultation: { receipt: { origin_conversation_id: "conversation-a", origin_pointer_revision: 4,
        draft_sha256: "d".repeat(64), selected_text_sha256: "e".repeat(64), continuation: null }, result: null },
    };
    vi.mocked(liveApi.getWorldPlanConversationActions).mockResolvedValue({
      schema_version: "dmb_world_plan_action_conversation_projection_v1", world_id: worldId,
      conversation_id: "conversation-a", actions: [action], next_before_action_sequence: null,
    });
    const load = vi.spyOn(liveApi, "getPlanActionPromptIndex").mockResolvedValue({
      schema: "dmb_plan_action_prompt_index_v1", world_id: worldId, action_id: action.action_id, references: [],
    });
    const diagnostics = vi.spyOn(liveApi, "getPlanActionTerminalDiagnostic").mockResolvedValue({
      schema: "dmb_plan_action_terminal_diagnostic_read_v1", world_id: worldId,
      action_id: action.action_id, status, availability: "unavailable", diagnostic: null,
    });
    await mountComponent(); await waitForConversationReady();
    const article = await waitFor(() => {
      const element = document.querySelector(`article[data-plan-action-id="${action.action_id}"]`);
      if (!element) throw new Error("failed Action missing"); return element as HTMLElement;
    });
    expect(article).toHaveTextContent(status === "failed" ? "This Plan edit failed" : "no confirmed completion");
    expect(diagnostics).not.toHaveBeenCalled(); expect(load).not.toHaveBeenCalled();
    const diagnosticDetails = within(article).getByText("Failure details").closest("details")!;
    diagnosticDetails.open = true; fireEvent(diagnosticDetails, new Event("toggle"));
    await within(article).findByText(/No valid terminal report/);
    expect(diagnostics).toHaveBeenCalledWith(worldId, action.action_id, expect.any(AbortSignal));
    const details = within(article).getByText("The Prompt").closest("details")!;
    details.open = true; fireEvent(details, new Event("toggle"));
    await within(article).findByText(/No complete request was captured/);
    expect(load).toHaveBeenCalledWith(worldId, action.action_id, expect.any(AbortSignal));
  });

  it("shows a durable sourced edit clarification without Apply and sends a short linked reply through the Plan turn and reopens historical evidence", async () => {
    const api = setupApi(history("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", 4, []));
    const selected = "Draft excerpt";
    const selectedDigest = await sha256Hex(selected);
    const editorJson = JSON.stringify({type:"doc",content:[{type:"paragraph",content:[{type:"text",text:selected}]}]});
    const savedAnchor = {
      schema_version: "dmb_plan_selection_anchor_v1" as const,
      editor_format: "world-plan-tiptap-json-v1" as const,
      editor_json_sha256: await sha256Hex(editorJson),
      anchor: 1, head: 14, from: 1, to: 14, section: null,
    };
    const captured = {
      editor: { isDestroyed: false },
      request: {
        document_id: documentId, world_id: worldId, session: 1,
        base_revision: 7, base_content_sha256: contentSha256,
        draft_markdown: "# Draft\n\nDraft excerpt.",
        draft_sha256: "d".repeat(64),
        target_kind: "replace_selection" as const,
        selected_text: selected,
        selection_anchor: savedAnchor,
      },
      from: 1, to: 14, editorJson, selectionJson: JSON.stringify({type:"text",anchor:1,head:14}),
      draftGeneration: 0, selectionGeneration: 0,
    };
    const bridge = { capture: vi.fn(async () => captured), sealAuthoring:sealWorldPlanAuthoringTarget,
      capturePlacementCatalog:vi.fn(async (_target, capture) => ({
        schema:"dmb_plan_placement_catalog_v2", original_capture_sha256:await sha256Hex(canonicalJson(capture)),
        editor_sha256:capture.editor_sha256, entries:[],
      })),
      restoreSelection: vi.fn(async () => captured), apply: vi.fn(async () => undefined),
      preview: vi.fn(() => ({ before: { markdown: "# Draft\n\nDraft excerpt." },
        after: { markdown: "# Draft\n\nHer mother guards the door." } })) };
    const clarificationId = "00000000-0000-4000-8000-000000000081";
    const proposalId = "00000000-0000-4000-8000-000000000083";
    const proposalResultId = "00000000-0000-4000-8000-000000000084";
    const source = {
      schema: "dmb_agent_evidence_anchor_open_target_v1" as const,
      kind: "evidence_anchor" as const,
      claim_id: "claim:owner", anchor_id: "anchor:owner",
      evidence_ref_id: "evidence:owner", source_artifact_id: "artifact:owner",
      source_revision_id: "source-r1", source_name: null, managed_world_id: worldId,
      native_world_id: "native-test", binding_version: 1,
      graph_revision: "graph-r1", source_read_id: "read:owner",
      read_outcome: "enough" as const,
    };
    const actions: WorldPlanActionProjection[] = [];
    vi.mocked(liveApi.getWorldPlanDocumentEditActions).mockImplementation(async () => ({
      schema_version: "dmb_world_plan_action_projection_v1",
      basis: {
        world_id: worldId, document_id: documentId, object_revision: 7,
        work_revision_id: workRevisionId, revision_n: 1, content_sha256: contentSha256,
      },
      actions: [], // The question is older than the current action list.
    }));
    vi.mocked(liveApi.getWorldPlanConversationActions).mockImplementation(async (_world, conversationId) => ({
      schema_version: "dmb_world_plan_action_conversation_projection_v1",
      world_id: worldId, conversation_id: conversationId,
      actions: conversationId === "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb" ? actions : [],
      next_before_action_sequence: null,
    }));
    actions.push({
      action_id: clarificationId, action_type: "revise", status: "completed",
      basis: {
        world_id: worldId, document_id: documentId, object_revision: 7,
        work_revision_id: workRevisionId, revision_n: 1, content_sha256: contentSha256,
      },
      instruction: "Change Mira into the door keeper.",
      selection_anchor: savedAnchor,
      assistant_summary: "Mira owns the observatory. Did you mean her mother?",
      action_sequence: 1, accepted_at: "2026-10-12T00:00:00Z",
      completed_at: "2026-10-12T00:00:01Z", playable_target_receipt: null,
      consultation: {
        receipt: { origin_conversation_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", origin_pointer_revision: 4,
          draft_sha256: captured.request.draft_sha256, selected_text_sha256: selectedDigest, continuation: null },
        result: {
          kind: "clarification", result_id: "00000000-0000-4000-8000-000000000082",
          message: "Mira owns the observatory. Did you mean her mother?",
        },
      },
      source_open_targets: [source],
    });
    const pending = deferred<never>();
    const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockReturnValue(pending.promise);
    const readSource = vi.spyOn(liveApi, "postWorldGraphSourceAnchorRead").mockResolvedValue({
      schema: "dmb_world_graph_source_anchor_read_v1", outcome: "enough",
      snapshot: {
        worldId: "native-test", campaignId: "", scopeMode: "world",
        revisionId: "graph-r1", headRevisionId: "graph-r1", isHead: true,
        focus: { kind: "none", sessionId: null, campaignId: null }, admissibility: "gm",
      },
      anchorId: "anchor:owner", evidenceRefId: "evidence:owner",
      sourceArtifactId: "artifact:owner", sourceDomain: "recap", locatorKind: "heading",
      mediaType: "text/markdown", content: "Mira owns the observatory.",
      contentSha256: "f".repeat(64), lineStart: 1, lineEnd: 1,
      truncated: false, diagnostics: [],
    });
    let mounted = await mountComponent(7, bridge, null, false, {
      editorSelectionActive: true, draftGeneration: 0, selectionGeneration: 0,
    });
    await waitForConversationReady();ensureWorldGraphAskEnabled();
    await waitFor(() => expect(liveApi.getWorldPlanConversationActions).toHaveBeenCalledWith(worldId, "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"));
    expect(actions).toHaveLength(1);
    const clarification = await waitFor(() => {
      const article = document.querySelector(`article[data-plan-action-id="${clarificationId}"]`);
      if (!article) throw new Error("Saved clarification is not in the conversation");
      return article;
    });
    expect(clarification.closest("article")).not.toHaveTextContent("Apply changes");
    expect(screen.queryByRole("region", { name: "Review proposed Plan edit" })).not.toBeInTheDocument();
    fireEvent.click(within(clarification as HTMLElement).getByRole("button", { name: "Open evidence" }));
    expect(await within(clarification as HTMLElement).findByText("Mira owns the observatory.")).toBeInTheDocument();
    expect(readSource).toHaveBeenCalledWith(expect.objectContaining({
      worldId: "native-test", revisionPin: "graph-r1", anchorId: "anchor:owner",
    }), { worldId, actionId: clarificationId, claimId: "claim:owner" });
    mounted.unmount();
    mounted = await mountComponent(7, bridge, null, false, {
      editorSelectionActive: true, draftGeneration: 0, selectionGeneration: 0,
    });
    await waitFor(() => {
      expect(document.querySelector(`article[data-plan-action-id="${clarificationId}"]`)).toBeTruthy();
    });
    ensureWorldGraphAskEnabled();
    bridge.restoreSelection.mockRejectedValueOnce(new Error("The saved selection no longer matches this Plan. Start a fresh edit."));
    fireEvent.click(screen.getByRole("button", { name: "Reply about this edit" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Start a fresh edit");
    expect(post).toHaveBeenCalledTimes(0);
    expect(bridge.apply).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Reply about this edit" }));
    await waitFor(() => expect(bridge.restoreSelection).toHaveBeenCalledWith(savedAnchor,
      captured.request.draft_sha256, selectedDigest, {
        worldId, documentId, baseRevision: 7, baseContentSha256: contentSha256,
      }, expect.any(Function)));
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "Write that as an image prompt." },
    });
    selectExplicitPlanChange();
    expect(screen.getByRole("button", { name: "Propose edit" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Send message" })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "Her mother." },
    });
    selectExplicitPlanChange();
    const evidence = screen.getByRole("button", { name: "Find source passages" });
    expect(evidence).toBeDisabled();
    fireEvent.click(evidence);
    expect(post).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Her mother.");
    fireEvent.click(screen.getByRole("button", { name: "Propose edit" }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    const sent = post.mock.calls[0]![0];
    expect(sent).toMatchObject({message:"Her mother.", plan_requested_operation:"write_current_page",
      plan_authoring_capture:{target_kind:"replace_selection", saved_reply:{
        action_id:clarificationId, clarification_id:"00000000-0000-4000-8000-000000000082",
        selection_anchor:savedAnchor,
      }}});
    expect(bridge.capturePlacementCatalog.mock.calls[0]![1]).toEqual(sent.plan_authoring_capture);
    expect(bridge.apply).not.toHaveBeenCalled();
    await act(async()=>pending.reject(new Error("Synthetic unknown native outcome")));
    mounted.unmount();
    for (const key of Object.keys(localStorage)) {
      if (localStorage.getItem(key)?.includes("Her mother.")) localStorage.removeItem(key);
    }
    actions[0] = {...actions[0]!, reply_consumed:true};
    mounted = await mountComponent(7, bridge);
    expect(await screen.findByRole("button", {name:"Reply about this edit"})).toBeDisabled();
    mounted.unmount();
    // Read a previously stored consultation independently of new Pi submissions.
    {
      const proposalResult = {
        kind: "proposal", result_id: proposalResultId,
        message: "The observatory belongs to Mira; the proposed change names her mother at the door.",
        answer_segments: [{
          kind: "graph_claim", claim_id: "claim:owner", text: "Mira owns the observatory.",
          target_kind: "assertion", target_id: "node:mira", graph_revision: "graph-r1",
          evidence_ref_ids: ["evidence:owner"],
        }],
        citation_map: { schema: "dmb_graph_citation_map_v2", entries: [{
          claim_id: "claim:owner", target_kind: "assertion", target_id: "node:mira",
          graph_revision: "graph-r1", evidence_ref_ids: ["evidence:owner"],
          source_opened: true, source_read_ids: ["read:owner"],
        }] },
      };
      actions.push({
        action_id: proposalId, action_type: "revise", status: "completed",
        basis: { world_id: worldId, document_id: documentId, object_revision: 7,
          work_revision_id: workRevisionId, revision_n: 1, content_sha256: contentSha256 },
        instruction: "Her mother.", assistant_summary: "Make the figure Mira's mother.",
        selection_anchor: savedAnchor,
        action_sequence: 2, accepted_at: "2026-10-12T00:00:02Z", completed_at: "2026-10-12T00:00:03Z",
        playable_target_receipt: null,
        consultation: { receipt: { origin_conversation_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", origin_pointer_revision: 4,
          draft_sha256: captured.request.draft_sha256, selected_text_sha256: selectedDigest,
          continuation: { continuation_of_action_id: clarificationId } }, result: proposalResult },
        source_open_targets: [source],
      } as WorldPlanActionProjection);
    }
    mounted = await mountComponent(7, bridge, null, false, {
      editorSelectionActive: true, draftGeneration: 1, selectionGeneration: 0,
    });
    await waitFor(() => expect(document.querySelector(`article[data-plan-action-id="${clarificationId}"]`)).toBeTruthy());
    const savedProposal = await waitFor(() => {
      const article = document.querySelector(`article[data-plan-action-id="${proposalId}"]`);
      if (!article) throw new Error("Saved proposal support is not in the conversation");
      return article;
    });
    expect(within(savedProposal as HTMLElement).getByRole("region", { name: "Supporting World facts" }))
      .toHaveTextContent("Mira owns the observatory.");
    const supportingFacts = within(savedProposal as HTMLElement).getByRole("region", {name:"Supporting World facts"});
    expect(supportingFacts).toHaveTextContent("Buddy read a source passage for this fact.");
    readSource.mockRejectedValueOnce(new Error("source unavailable"));
    fireEvent.click(within(supportingFacts).getByRole("button", { name: "Open evidence" }));
    expect(await within(supportingFacts).findByRole("alert")).toHaveTextContent("pinned source passage is unavailable");
    expect(within(savedProposal as HTMLElement).queryByRole("button", { name: "Apply changes" })).not.toBeInTheDocument();
    const savedAction = actions.find((action) => action.action_id === proposalId)!;
    actions[actions.indexOf(savedAction)] = {
      ...savedAction,
      consultation: { ...savedAction.consultation!, result: {
        ...savedAction.consultation!.result!,
        citation_map: { schema: "dmb_graph_citation_map_v2", entries: [{
          claim_id: "claim:owner", target_kind: "assertion", target_id: "node:mira",
          graph_revision: "graph-r1", evidence_ref_ids: ["evidence:owner"],
          source_opened: false, source_read_ids: [],
        }] },
      } },
      source_open_targets: [{ ...source, source_read_id: null, read_outcome: null }],
    } as WorldPlanActionProjection;
    mounted.unmount();
    mounted = await mountComponent(7, bridge, null, false, {
      editorSelectionActive: true, draftGeneration: 1, selectionGeneration: 0,
    });
    const metadataOnly = await screen.findByText("Buddy used a Graph fact; it did not read the source passage.");
    expect(metadataOnly.closest("article")).toHaveAttribute("data-plan-action-id", proposalId);
    expect(within(metadataOnly.closest("article")!).getByRole("button", { name: "Open evidence" })).toBeInTheDocument();
    actions[actions.indexOf(actions.find((action) => action.action_id === proposalId)!)] = {
      ...savedAction, basis: { ...savedAction.basis, world_id: "other-world" },
    };
    mounted.unmount();
    mounted = await mountComponent(7, bridge, null, false, {
      editorSelectionActive: true, draftGeneration: 1, selectionGeneration: 0,
    });
    await waitFor(() => expect(document.querySelector(`article[data-plan-action-id="${clarificationId}"]`)).toBeTruthy());
    expect(document.querySelector(`article[data-plan-action-id="${proposalId}"]`)).toBeNull();
    actions[actions.indexOf(actions.find((action) => action.action_id === proposalId)!)] = {
      ...savedAction, consultation: {
        ...savedAction.consultation!, receipt: {
          ...savedAction.consultation!.receipt, origin_pointer_revision: 3,
        },
      },
    };
    mounted.unmount();
    mounted = await mountComponent(7, bridge, null, false, {
      editorSelectionActive: true, draftGeneration: 1, selectionGeneration: 0,
    });
    await waitFor(() => expect(document.querySelector(`article[data-plan-action-id="${clarificationId}"]`)).toBeTruthy());
    expect(document.querySelector(`article[data-plan-action-id="${proposalId}"]`)).toBeNull();
    actions[actions.indexOf(actions.find((action) => action.action_id === proposalId)!)] = savedAction;
    expect(screen.queryByRole("button", { name: "Apply changes" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save Adventure" })).not.toBeInTheDocument();
    expect(bridge.apply).not.toHaveBeenCalled();
    vi.spyOn(liveApi, "postWorldAgentNewConversation").mockImplementation(async (_world, command) => {
      api.setCurrent(history("conversation-b", command.expected_pointer_revision + 1, []));
      return {
        schema: "dmb_agent_new_conversation_response_v1", world_id: worldId,
        conversation_id: "conversation-b", active_conversation_id: "conversation-b",
        pointer_revision: command.expected_pointer_revision + 1,
      } as any;
    });
    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    await waitFor(() => expect(pendingCommandKeys()).toHaveLength(0));
    await waitFor(() => expect(document.querySelector(`article[data-plan-action-id="${clarificationId}"]`)).toBeNull());
    expect(document.querySelector(`article[data-plan-action-id="${proposalId}"]`)).toBeNull();
    mounted.unmount();
  });
  it.each(["cursor", "scene", "selection", "missing", "stale", "late"])("shows actual target and fences real capture for %s", async (mode) => {
    setupApi(history("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", 4, []));
    const source = "# Breaking the Siege\n<!-- dmb-playable-element:v1 kind=scene id=scene:opening -->\n## Something Is Still Moving\nOpening body.\n<!-- dmb-playable-element:v1 kind=scene id=scene:next -->\n## Other Scene\nOther body.\n";
    const digest = await sha256Hex(source);
    const basis = { ...committedRevision(), markdown: source, content_sha256: digest };
    vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockResolvedValue(basis as any);
    const editor = new Editor({ element: document.createElement("div"), extensions: DEFAULT_MARKDOWN_EDITOR_EXTENSIONS, content: markdownToTiptapDoc(source).doc });
    try {
      let state: WorldPlanEditEditorState = { editor, documentId, worldId, baseRevision: 7, baseContentSha256: digest,
        sourceMarkdown: source, draftGeneration: 0, selectionGeneration: 0, canEdit: true };
      const props: ConversationTestProps = {};
      if (mode !== "cursor") {
        props.playableTarget = { kind: "scene", id: "scene:opening" };
        props.playableTargetLabel = "Something Is Still Moving";
        props.playableTargetBasis = { revision: 7, contentSha256: digest };
        if (mode !== "missing") state.currentSceneTarget = props.playableTarget;
        state.currentSceneTargetLabel = "Something Is Still Moving";
        if (mode === "stale") state.currentSceneTargetStale = true;
      }
      if (mode === "selection") {
        let position = 0;
        editor.state.doc.descendants((node, pos) => { if (node.isText && node.text === "Opening body.") position = pos; });
        editor.commands.setTextSelection({ from: position, to: position + 7 });
        state = { ...state, selectionGeneration: 1, playableTarget: { kind: "scene", id: "scene:opening" }, playableTargetGeneration: 2 };
        Object.assign(props, { editorSelectionActive: true, selectionGeneration: 1,
          playableEditTarget: { kind: "scene", id: "scene:opening", generation: 2 }, playableEditTargetGeneration: 2 });
      }
      let captured: any;
      const bridge = { capture: vi.fn(async () => { captured = await captureWorldPlanEditTarget(state, () => state); return captured; }),
        sealAuthoring:sealWorldPlanAuthoringTarget,
        capturePlacementCatalog:(target:any,capture:any)=>capturePlanPlacementCatalog(target.editor,capture),
        preview: previewWorldPlanEditProposal, apply: vi.fn() };
      const result=deferred<never>();
      const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockReturnValue(result.promise);
      const mounted = render(conversationElement({ ...props, editBridge: bridge }));
      await waitForConversationReady();ensureWorldGraphAskEnabled();
      const target = screen.getByLabelText("Actual Plan change target");
      expect(target).toBeVisible();
      expect(target).toHaveTextContent(mode === "cursor" ? "Insert at editor cursor" : mode === "selection" ? "Replace selected editor text" : "Something Is Still Moving (scene:opening)");
      let release!: (value: any) => void;
      if (mode === "late") vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockImplementationOnce(() => new Promise((resolve) => { release = resolve; }));
      const before = editor.getJSON();
      fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "For this Plan, propose appending one cue to the opening scene, Something Is Still Moving." } });
      selectExplicitPlanChange();
    fireEvent.keyDown(screen.getByLabelText("Message DungeonBuddy"), { key: "Enter" });
      if (mode === "missing") {
        expect(await screen.findByRole("alert")).toHaveTextContent("no longer matches the displayed change target");
      } else if (mode === "stale") {
        expect(await screen.findByRole("alert")).toHaveTextContent("selected card is stale");
      } else if (mode === "late") {
        await waitFor(() => expect(release).toBeDefined());
        state = { ...state, currentSceneTarget: { kind: "scene", id: "scene:next" }, currentSceneTargetLabel: "Other Scene" };
        mounted.rerender(conversationElement({ ...props, editBridge: bridge, playableTarget: state.currentSceneTarget, playableTargetLabel: "Other Scene" }));
        await act(async () => release(basis));
        expect(screen.getByLabelText("Actual Plan change target")).toHaveTextContent("Other Scene (scene:next)");
      } else {
        await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
        const request=post.mock.calls[0]![0];
        expect(request.plan_requested_operation).toBe('write_current_page');
        expect(request.plan_authoring_capture?.target_kind).toBe(mode === 'cursor' ? 'insert_at_caret' : mode === 'selection' ? 'replace_selection' : 'replace_playable_body');
        expect(request.plan_placement_catalog?.entries.length).toBeGreaterThan(0);
        if(mode==='scene')expect(request.playable_target).toMatchObject({kind:'scene',id:'scene:opening'});
        await act(async()=>result.reject(new Error('Synthetic unknown native outcome')));
      }
      if (mode === "missing" || mode === "stale" || mode === "late") expect(post).not.toHaveBeenCalled();
      expect(editor.getJSON()).toEqual(before);
      expect(bridge.apply).not.toHaveBeenCalled();
    } finally { editor.destroy(); }
  });
  it.each([false,true])('reads retained historical proposal history without executable review or dispatch; applied=%s',async(applied)=>{
    setupApi(history('conversation-a',4,[]));
    const retained:AgentInteractionTurn={turnId:'retained-proposal',askedAt:'2026-10-12T00:00:00Z',completedAt:'2026-10-12T00:00:01Z',
      question:'Revise the opening.',answer:'Revised scene.',backend:'plan_edit',status:'ok',
      planEdit:{proposalSummary:'Revised scene.',replacementMarkdown:'The revised scene opens.',applied,targetKind:'replace_playable_body'}};
    harness.agent.activeThread={...harness.agent.activeThread,worldPlanProposalHistory:'world_plan_proposals_v1',turns:[retained]};
    persistAgentThread(harness.agent.activeThread);
    const historyKey=threadStorageKey(namespace,harness.agent.activeThread.threadId),historyBytes=localStorage.getItem(historyKey);
    const draftKey=`dmb:world-plan-local-draft:v2:${worldId}`,draftBytes=JSON.stringify({document_id:documentId,markdown:'# Unsaved Plan\nKeep this draft.',title:'Unsaved title'});
    localStorage.setItem(draftKey,draftBytes);
    const native=vi.spyOn(turnApi,'postWorldPlanAgentTurn');
    const bridge={capture:vi.fn(),apply:vi.fn()};
    render(conversationElement({...cardEditScope,editBridge:bridge}));await waitForConversationReady();
    await screen.findByText('Revise the opening.');
    expect(screen.queryByRole('button',{name:'Apply to draft'})).not.toBeInTheDocument();
    expect(screen.queryByRole('button',{name:'Save Adventure'})).not.toBeInTheDocument();
    expect(native).not.toHaveBeenCalled();expect(bridge.capture).not.toHaveBeenCalled();
    expect(localStorage.getItem(historyKey)).toBe(historyBytes);expect(localStorage.getItem(draftKey)).toBe(draftBytes);
  });
  it.each([
    ["discuss", "original"], ["discuss", "newer"], ["discuss", "cleared"],
    ["propose", "original"], ["propose", "newer"], ["propose", "cleared"],
  ] as const)("clears accepted %s immediately and preserves %s draft after failure without resending", async (kind, draft) => {
    setupApi(history("conversation-a", 4, []));
    const captured = await capturedCardBodyEdit("Original body.\n");
    const bridge = { capture: vi.fn(async () => captured), apply: vi.fn() };
    let reject!: (reason: Error) => void;
    const pending = new Promise<any>((_resolve, fail) => { reject = fail; });
    const post=vi.spyOn(turnApi,"postWorldPlanAgentTurn").mockReturnValue(pending);
    await mountComponent(7, bridge, null, false, cardEditScope);
    await waitForConversationReady();ensureWorldGraphAskEnabled();
    const input = screen.getByLabelText("Message DungeonBuddy");
    const raw = kind === "discuss" ? "  What follows?  " : "  Revise the opening.  ";
    fireEvent.change(input, { target: { value: raw } });
    if(kind==='propose')selectExplicitPlanChange();
    fireEvent.keyDown(input, { key: "Enter" });
    expect(input).toHaveValue("");
    expect(screen.getAllByRole("article", { name: "Submitted message" })).toHaveLength(1);
    expect(screen.getByRole("article", { name: "Submitted message" })).toHaveTextContent(raw.trim());
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    if (draft !== "original") fireEvent.change(input, { target: { value: "Newer typed draft" } });
    if (draft === "cleared") fireEvent.change(input, { target: { value: "" } });
    await act(async () => reject(new Error("Transport failed")));
    await screen.findByText(/Transport failed/);
    expect(input).toHaveValue(draft === "original" ? raw : draft === "newer" ? "Newer typed draft" : "");
    expect(post).toHaveBeenCalledTimes(1);
    expect(bridge.apply).not.toHaveBeenCalled();
    {
      const envelope = JSON.parse(localStorage.getItem(pendingAskKeys()[0]!)!);
      expect(envelope.request.message).toBe(raw.trim());
      expect(envelope.request.plan_requested_operation).toBe(kind==='propose'?'write_current_page':undefined);
    }
  });
  it("echoes Discuss immediately before preparation completes and settles to one durable message", async () => {
    const api = setupApi(history("conversation-a", 4, []));
    await mountComponent();
    await waitForConversationReady();
    let release!: (value: any) => void;
    vi.mocked(liveApi.getWorldOwnedPlanCommittedRevision).mockImplementation(() => new Promise((resolve) => { release = resolve; }));
    const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      api.setCurrent(history("conversation-a", 4, [historyTurnForAsk(request, "Durable reply")]));
      return agentResponse(request, "conversation-a", "Durable reply") as any;
    });
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "What happens next?" } });
    fireEvent.keyDown(screen.getByLabelText("Message DungeonBuddy"), { key: "Enter" });
    expect(screen.getByRole("article", { name: "Submitted message" })).toHaveTextContent("What happens next?");
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("");
    expect(post).not.toHaveBeenCalled();
    await act(async () => release(committedRevision()));
    await screen.findByText("Durable reply");
    await waitFor(() => expect(screen.queryByRole("article", { name: "Submitted message" })).not.toBeInTheDocument());
    expect(screen.getAllByText("What happens next?")).toHaveLength(1);
    expect(post).toHaveBeenCalledTimes(1);
  });

  it("rejects a delayed pre-reset transcript instead of repopulating the confirmed fresh conversation", async () => {
    const api = setupApi(history("conversation-a", 4, [makeTurn(1, "old", "Old message", "Old reply")]));
    vi.spyOn(liveApi, "postWorldAgentNewConversation").mockResolvedValue({
      schema: "dmb_agent_new_conversation_response_v1", world_id: worldId,
      conversation_id: "conversation-b", active_conversation_id: "conversation-b", pointer_revision: 5,
    } as any);
    await mountComponent();
    await screen.findByText("Old message");
    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    await screen.findByText(/has not reached the confirmed new conversation/);
    expect(screen.getByRole("region", { name: "World conversation transcript" })).not.toHaveTextContent("Old message");
    api.setCurrent(history("conversation-b", 5, []));
    fireEvent.click(screen.getByRole("button", { name: "Refresh World history" }));
    await waitForConversationReady();
    expect(pendingCommandKeys()).toHaveLength(0);
  });

  it("keeps a first-message echo out of a different conversation while preserving its uncertain request", async () => {
    const api = setupApi(history(null, 0, []));
    const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockRejectedValue(new Error("Unknown outcome"));
    render(conversationElement());
    await waitForConversationReady();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "My first question" } });
    fireEvent.keyDown(screen.getByLabelText("Message DungeonBuddy"), { key: "Enter" });
    await screen.findByText(/outcome.*uncertain/);
    expect(screen.getByRole("article", { name: "Submitted message" })).toHaveTextContent("My first question");
    const key = pendingAskKeys()[0]!;
    const bytes = localStorage.getItem(key);
    api.setCurrent(history("other-conversation", 1, [makeTurn(1, "other", "Other question", "Other reply")]));
    fireEvent.click(screen.getByText(/Needs attention/));
    fireEvent.click(screen.getByRole("button", { name: "Refresh World history" }));
    await screen.findByText("Other reply");
    expect(screen.queryByRole("article", { name: "Submitted message" })).not.toBeInTheDocument();
    expect(screen.getByRole("region", { name: "World conversation transcript" })).not.toHaveTextContent("My first question");
    expect(localStorage.getItem(key)).toBe(bytes);
    expect(post).toHaveBeenCalledTimes(1);
  });

  it("reconciles a confirmed reset after storage cleanup failure without retiring the fresh local thread twice", async () => {
    const api = setupApi(history("00000000-0000-0000-0000-000000000002", 4, []));
    harness.agent.activeThread = { ...harness.agent.activeThread, turns: [], worldPlanProposalHistory: "world_plan_proposals_v1" };
    vi.spyOn(liveApi, "postWorldAgentNewConversation").mockImplementation(async () => {
      api.setCurrent(history("00000000-0000-0000-0000-000000000003", 5, []));
      return { schema: "dmb_agent_new_conversation_response_v1", world_id: worldId,
        conversation_id: "00000000-0000-0000-0000-000000000003", active_conversation_id: "00000000-0000-0000-0000-000000000003", pointer_revision: 5 } as any;
    });
    vi.spyOn(liveApi, "postWorldCommandResolution").mockImplementation(async request => await terminalResponse(request, "confirmed") as any);
    const realRemove = Storage.prototype.removeItem;
    let failed = false;
    vi.spyOn(Storage.prototype, "removeItem").mockImplementation(function (this: Storage, key: string) {
      if (!failed && pendingCommandKeys().includes(key)) { failed = true; throw new Error("Cleanup failed"); }
      realRemove.call(this, key);
    });
    await mountComponent();
    await waitForConversationReady();
    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    await screen.findByText("Cleanup failed");
    await waitFor(() => expect(harness.agent.updateThread).toHaveBeenCalledTimes(1));
    const freshThreadId = harness.agent.activeThread.threadId;
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Fresh unsent draft" } });
    expect(screen.queryByRole("button", { name: "Retry saved New Conversation command" })).toBeNull();
    await waitFor(() => expect(pendingCommandKeys()).toHaveLength(0));
    expect(harness.agent.updateThread).toHaveBeenCalledTimes(1);
    expect(harness.agent.activeThread.threadId).toBe(freshThreadId);
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Fresh unsent draft");
  });
  it.each([
    "What changes after the rescue?",
    "Tell me about Lysandra.",
    "Could we talk about making this scene shorter?",
    "Add a lantern to the warehouse scene.",
    "Please rewrite the scene opening.",
    "Can you make the card more concise?",
    "Could you rewrite the scene opening?",
    "I want you to add a sensory detail.",
    "I want to add a sensory detail.",
    "Could we add a choice here?",
    "Why did the scene move to the warehouse?",
    "This scene needs a location.",
    "Could this include a sensory detail?",
    "Use your second idea.",
    "For this disposable synthetic Plan only, propose appending exactly this line to the selected Quiet test scene body: Optional GM cue: Ask each player what they notice first. Preserve all existing text and playable markers; make no other change.",
    "Please propose appending a GM cue to this scene.",
    "Could you propose to edit the scene opening?",
    "Propose three ways to resolve the siege",
    "For this Plan, please propose three ways to resolve the siege.",
    "For this Plan, could you please append a GM cue?",
    "For this disposable synthetic Plan only, what would appending a GM cue change?",
    "For this Plan, if we propose appending a GM cue, would that help?",
    "Should we propose appending a GM cue?",
])("leaves ordinary message destination to the semantic Agent: %s",async message=>{
    setupApi(history("conversation-a",1,[]));render(conversationElement({editBridge:{}}));await waitForConversationReady();
    fireEvent.change(screen.getByRole('textbox',{name:'Message DungeonBuddy'}),{target:{value:message}});
    expect(screen.getByRole('button',{name:'Send message'})).toBeInTheDocument();
    expect(screen.queryByRole('button',{name:'Propose edit'})).not.toBeInTheDocument();
  });

  it.each([
    "Write that as an image prompt and lets generate one",
    "Please draft an image prompt for the boardwalk.",
    "Write an image prompt based on this scene.",
    "Write an image prompt without adding it to the Plan.",
    "Write an image prompt and add details from the Plan.",
  ])("submits image preparation as Ask and opens only the explicit Studio handoff: %s", async message => {
    const api = setupApi(history("conversation-a", 4, []));
    const prompt = "A timber walkway over dark water, with a damaged crossing.";
    const open = vi.fn(() => true);
    const capture = vi.fn();
    const apply = vi.fn();
    const ask = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async request => {
      const response = await policyResponse(request, "conversation-a", prompt, "plan_only_insufficient_evidence");
      response.plan_context!.completion!.answer_segments = [{ kind: "proposal", label: "image_prompt", text: prompt }];
      api.setCurrent(await historyV2("conversation-a", 5, [{
        ...historyTurnForAsk(request, prompt), plan_context: response.plan_context,
      }]));
      return response;
    });
    harness.agent.setPaneOpen = vi.fn();
    render(conversationElement({ editBridge: { capture, apply }, imagePromptHost: { open, unavailableReason: null } }));
    await waitForConversationReady();
    fireEvent.change(screen.getByRole("textbox", { name: "Message DungeonBuddy" }), { target: { value: message } });
    expect(screen.queryByRole("button", { name: "Propose edit" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    const studio = await screen.findByRole("button", { name: "Open Image Studio" });
    expect(ask).toHaveBeenCalledTimes(1);
    expect(ask.mock.calls[0]![0].message).toBe(message);
    expect(capture).not.toHaveBeenCalled();
    expect(apply).not.toHaveBeenCalled();
    expect(open).not.toHaveBeenCalled();
    fireEvent.click(studio);
    expect(open).toHaveBeenCalledExactlyOnceWith(prompt);
    expect(apply).not.toHaveBeenCalled();
  });

  it.each([
    "Write an image prompt and add a paragraph to this scene.",
    "Prepare an image prompt; append a GM cue to the selected scene.",
    "Write an image prompt and revise the paragraph in the selected scene.",
  ])("keeps an explicit separate surface mutation behind proposal preview: %s", async message => {
    setupApi(history("conversation-a", 1, []));
    const capture = vi.fn();
    const apply = vi.fn();
    const open = vi.fn();
    render(conversationElement({ editBridge: { capture, apply }, imagePromptHost: { open, unavailableReason: null } }));
    await waitForConversationReady();
    fireEvent.change(screen.getByRole("textbox", { name: "Message DungeonBuddy" }), { target: { value: message } });
    selectExplicitPlanChange();
    expect(screen.getByRole("button", { name: "Propose edit" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Send message" })).not.toBeInTheDocument();
    expect(capture).not.toHaveBeenCalled();
    expect(apply).not.toHaveBeenCalled();
    expect(open).not.toHaveBeenCalled();
  });

  it.each(["This scene needs a location.", "Write that as an image prompt."])(
    "lets the user correct an inferred route for the current message: %s", async message => {
    setupApi(history("conversation-a", 1, []));
    render(conversationElement({ editBridge: {} }));
    await waitForConversationReady();

    const input = screen.getByRole("textbox", { name: "Message DungeonBuddy" });
    fireEvent.change(input, { target: { value: message } });
    expect(screen.getByRole("button", { name: "Send message" })).toBeInTheDocument();
    fireEvent.click(screen.getByText("Automatic · Change"));
    fireEvent.click(screen.getByRole("button", { name: "Request a Plan change" }));
    selectExplicitPlanChange();
    expect(screen.getByRole("button", { name: "Propose edit" })).toBeInTheDocument();
    expect(screen.getByText(/Buddy will show a preview/)).toBeInTheDocument();

    fireEvent.change(input, { target: { value: "Why is the location important?" } });
    expect(screen.getByRole("button", { name: "Send message" })).toBeInTheDocument();
  });

  it("lets the user correct the scoped proposal imperative back to discussion", async () => {
    setupApi(history("conversation-a", 1, []));
    render(conversationElement({ editBridge: {} }));
    await waitForConversationReady();
    fireEvent.change(screen.getByRole("textbox", { name: "Message DungeonBuddy" }), {
      target: { value: "For this disposable synthetic Plan only, propose appending exactly this line to the selected Quiet test scene body: Optional GM cue: Ask each player what they notice first. Preserve all existing text and playable markers; make no other change." },
    });
    selectExplicitPlanChange();
    expect(screen.getByRole("button", { name: "Propose edit" })).toBeInTheDocument();
    fireEvent.click(screen.getByText("Plan change · Change"));
    fireEvent.click(screen.getByRole("button", { name: "Answer as a question" }));
    expect(screen.getByRole("button", { name: "Send message" })).toBeInTheDocument();
  });

  it("does not pull the reader away from older messages when a new reply arrives", async () => {
    const api = setupApi(history("conversation-a", 1, [makeTurn(1, "turn-a", "First question", "First answer")]));
    const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      const secondTurn = historyTurnForAsk(request, "Second answer");
      secondTurn.sequence = 2;
      api.setCurrent(history("conversation-a", 2, [
        makeTurn(1, "turn-a", "First question", "First answer"),
        secondTurn,
      ]));
      return agentResponse(request, "conversation-a", "Second answer") as any;
    });
    const viewport = document.createElement("div");
    Object.defineProperties(viewport, {
      clientHeight: { configurable: true, value: 100 },
      scrollHeight: { configurable: true, value: 500 },
    });
    viewport.scrollTop = 0;
    const messageHost = document.createElement("div");
    const composerHost = document.createElement("div");
    const contextHost = document.createElement("div");
    const refreshedContextHost = document.createElement("div");
    let nextFrameId = 0;
    const pendingFrames = new Map<number, FrameRequestCallback>();
    const requestFrame = vi.spyOn(window, "requestAnimationFrame").mockImplementation((callback) => {
      const frameId = ++nextFrameId;
      pendingFrames.set(frameId, callback);
      return frameId;
    });
    const cancelFrame = vi.spyOn(window, "cancelAnimationFrame").mockImplementation((frameId) => {
      pendingFrames.delete(frameId);
    });
    viewport.append(messageHost);
    document.body.append(viewport, composerHost, contextHost);

    const { rerender } = render(conversationElement({
      presentationHosts: { header: null, context: contextHost, messages: messageHost, composer: composerHost },
    }));

    expect(await screen.findByText("First answer")).toBeInTheDocument();
    await waitForConversationReady();
    expect(screen.queryByRole("button", { name: "Jump to latest reply" })).not.toBeInTheDocument();
    expect(viewport.scrollTop).toBe(0);
    ensureWorldGraphAskDisabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "What comes next?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("Second answer")).toBeInTheDocument();
    await waitFor(() => expect(pendingFrames.size).toBe(1));
    const framesBeforeRerender = requestFrame.mock.calls.length;
    const canceledFrameId = [...pendingFrames.keys()][0]!;
    rerender(conversationElement({
      presentationHosts: { header: null, context: refreshedContextHost, messages: messageHost, composer: composerHost },
    }));
    await waitFor(() => expect(requestFrame.mock.calls.length).toBeGreaterThan(framesBeforeRerender));
    expect(cancelFrame).toHaveBeenCalledWith(canceledFrameId);
    const [latestFrameId, latestFrame] = [...pendingFrames.entries()][0]!;
    expect(latestFrameId).not.toBe(canceledFrameId);
    act(() => latestFrame(0));
    const jumpButton = await screen.findByRole("button", { name: "Jump to latest reply" });
    vi.spyOn(viewport, "getBoundingClientRect").mockReturnValue({top:100} as DOMRect);
    const reply = viewport.querySelectorAll<HTMLElement>(".world-plan-agent-conversation__message--assistant");
    vi.spyOn(reply[reply.length-1]!, "getBoundingClientRect").mockReturnValue({top:320} as DOMRect);
    fireEvent.click(jumpButton);
    // A long reply starts below the current viewport: jump to its beginning,
    // rather than the bottom of all 500px of transcript.
    expect(viewport.scrollTop).toBe(220);
    expect(screen.queryByRole("button", { name: "Jump to latest reply" })).not.toBeInTheDocument();
  });

  it("does not offer a jump to a failed turn that includes error text", async () => {
    const api = setupApi(history("conversation-a", 1, [makeTurn(1, "turn-a", "First question", "First answer")]));
    const failedTurn = makeTurn(2, "turn-b", "Second question", "Provider failed before answering");
    failedTurn.lifecycle_status = "failed";
    api.setCurrent(history("conversation-a", 2, [
      makeTurn(1, "turn-a", "First question", "First answer"),
      failedTurn,
    ]));
    const viewport = document.createElement("div");
    Object.defineProperties(viewport, {
      clientHeight: { configurable: true, value: 100 },
      scrollHeight: { configurable: true, value: 500 },
    });
    viewport.scrollTop = 0;
    const messageHost = document.createElement("div");
    const composerHost = document.createElement("div");
    const contextHost = document.createElement("div");
    viewport.append(messageHost);
    document.body.append(viewport, composerHost, contextHost);
    render(conversationElement({
      presentationHosts: { header: null, context: contextHost, messages: messageHost, composer: composerHost },
    }));

    expect(await screen.findByText("Provider failed before answering")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Jump to latest reply" })).not.toBeInTheDocument();
  });

  it("keeps Plan scope, edit intent, and Graph source explicit in the conversation controls", async () => {
    setupApi(history("conversation-a", 1, []));
    render(conversationElement({
      playableTarget: { kind: "scene", id: "scene:arrival" },
      playableEditTarget: { kind: "choice", id: "choice:retreat", generation: 2 },
      editBridge: {},
    }));
    await waitForConversationReady();

    const context = screen.getByRole("group", { name: "What Buddy uses and where changes go" });
    expect(within(context).getByRole("region", { name: "Question sources" })).toHaveTextContent("The saved Plan.");
    expect(within(context).getByRole("group", { name: "Question focus" })).toHaveTextContent("Focus: arrival");
    expect(within(context).getByRole("region", { name: "Plan changes" })).toHaveTextContent(
      "Buddy will propose changes to the selected card and show a preview before you apply them.",
    );
    expect(within(context).getByRole("group", { name: "Selected change target" })).toHaveTextContent("Target: retreat");
    expect(within(context).getByRole("button", { name: "Clear Ask target" })).toBeInTheDocument();
    expect(within(context).getByRole("button", { name: "Clear edit target" })).toBeInTheDocument();

    const composer = screen.getByRole("region", { name: "Conversation composer" });
    expect(within(composer).getByRole("textbox", { name: "Message DungeonBuddy" })).toBeInTheDocument();
    expect(within(composer).queryByRole("radio")).not.toBeInTheDocument();
    expect(within(context).getByRole("button", { name: "Use Test World facts · On" })).toHaveAttribute("aria-pressed", "true");
  });

  it("defaults a fresh Plan conversation to its saved Plan and World context", async () => {
    setupApi(history("conversation-a", 1, []));
    render(conversationElement());
    await waitForConversationReady();
    const context = screen.getByRole("group", { name: "What Buddy uses and where changes go" });
    expect(within(context).getByRole("region", { name: "Question sources" })).toHaveTextContent("The saved Plan in full.");
    expect(within(context).getByRole("button", { name: "Use Test World facts · On" })).toHaveAttribute("aria-pressed", "true");
    expect(within(context).getByRole("region", { name: "Plan changes" })).toHaveTextContent(
      "Buddy will propose changes to the cursor in the Plan and show a preview before you apply them.",
    );
  });

  it("refreshes the World after a new conversation commits across a document switch", async () => {
    const api = setupApi(history("conversation-a", 1, []));
    const result = deferred<any>();
    const start = vi.spyOn(liveApi, "postWorldAgentNewConversation").mockReturnValue(result.promise);
    const view = render(conversationElement());
    await waitForConversationReady();
    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    await waitFor(() => expect(start).toHaveBeenCalledOnce());
    harness.agent.scope.campaignId = `world-plan-agent:world:${encodeURIComponent(worldId)}:document:other-plan`;
    harness.agent.activeThread.campaignId = harness.agent.scope.campaignId;
    harness.agent.scope.documentId = "other-plan";
    harness.agent.activeThread.documentId = "other-plan";
    view.rerender(conversationElement({documentId:"other-plan"}));
    await waitForConversationReady();
    api.setCurrent(history("conversation-b", 2, [makeTurn(1,"turn-b","Fresh question","Fresh result")]));
    await act(async () => result.resolve({schema:"dmb_agent_new_conversation_response_v1",
      world_id:worldId,conversation_id:"conversation-b",active_conversation_id:"conversation-b",pointer_revision:2}));
    expect(await screen.findByText("Fresh question")).toBeVisible();
    expect(start).toHaveBeenCalledOnce();
  });

  it("withholds submission until the new conversation is acknowledged", async () => {
    setupApi(history("conversation-a", 1, []));
    const start = vi.spyOn(liveApi, "postWorldAgentNewConversation").mockImplementation(() => new Promise(() => {}));
    const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
    await mountComponent();
    await waitForConversationReady();
    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    await waitFor(() => expect(start).toHaveBeenCalledOnce());
    const input = screen.getByLabelText("Message DungeonBuddy");
    fireEvent.change(input, {target: {value: "For the next thread"}});
    expect(screen.getByRole("button", {name:"Send message"})).toBeDisabled();
    fireEvent.keyDown(input, {key: "Enter"});
    fireEvent.submit(input.closest("form")!);
    expect(post).not.toHaveBeenCalled();
    expect(input).toHaveValue("For the next thread");
  });

  it("explains why New conversation is disabled while a message is in progress", async () => {
    setupApi(history("conversation-a", 1, []));
    const header = document.createElement("div");
    const messages = document.createElement("div");
    const composer = document.createElement("div");
    document.body.append(header, messages, composer);
    const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(() => new Promise(() => undefined));
    const view = render(conversationElement({
      presentationHosts: { header, context: null, messages, composer },
    }));
    await waitForConversationReady();
    const input = screen.getByLabelText("Message DungeonBuddy");
    fireEvent.change(input, { target: { value: "What happens next?" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(await screen.findByRole("button", { name: "New conversation" })).toBeDisabled();
    expect(screen.getByText("Unavailable right now: Wait for the current message to finish.")).toBeVisible();
    expect(screen.getByRole("button", { name: "New conversation" })).toHaveAttribute(
      "aria-describedby", "world-plan-new-conversation-disabled-reason",
    );
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    view.unmount();
  });

  it("shows all loaded exchanges in one continuous reading path", async () => {
    setupApi(history("conversation-a", 2, [
      makeTurn(1, "turn-1", "Earlier question", "Earlier answer"),
      makeTurn(2, "turn-2", "Latest question", "Latest answer"),
    ]));
    render(conversationElement());

    const transcript = await screen.findByRole("region", { name: "World conversation transcript" });
    expect(within(transcript).getByText("Latest question")).toBeInTheDocument();
    expect(within(transcript).getByText("Latest answer")).toBeInTheDocument();
    expect(within(transcript).getByText("Earlier question")).toBeVisible();
    expect(within(transcript).getByText("Earlier answer")).toBeVisible();
    expect(within(transcript).queryByText(/Earlier conversation/)).toBeNull();
  });

  it("accepts a question beyond the retired character allowance", async () => {
    setupApi(history("conversation-a", 1, []));
    render(conversationElement());
    await waitForConversationReady();
    const input = screen.getByRole("textbox", { name: "Message DungeonBuddy" });
    const message = "Discuss the swamp road. ".repeat(400);
    expect(message.length).toBeGreaterThan(8000);
    expect(input).not.toHaveAttribute("maxlength");
    fireEvent.change(input, { target: { value: message } });
    expect(input).toHaveValue(message);
    expect(screen.getByRole("button", { name: "Send message" })).toBeEnabled();
    expect(screen.queryByText(/Shorten this message/)).not.toBeInTheDocument();
  });

  it("uses the selected card as the Propose target without showing overridden section controls", async () => {
    setupApi(history("conversation-a", 1, []));
    render(conversationElement({
      playableEditTarget: { kind: "scene", id: "scene:recovery", generation: 2 },
      editBridge: {},
    }));
    await waitForConversationReady();

    const context = screen.getByRole("group", { name: "What Buddy uses and where changes go" });
    expect(within(context).getByRole("region", { name: "Plan changes" })).toHaveTextContent("Buddy will propose changes to the selected card");
    expect(within(context).getByRole("group", { name: "Selected change target" })).toHaveTextContent("Target: recovery");
    expect(within(context).getByRole("button", { name: "Clear edit target" })).toBeInTheDocument();

    const composer = screen.getByRole("region", { name: "Conversation composer" });
    expect(within(composer).queryByRole("combobox", { name: "Plan section (optional)" })).not.toBeInTheDocument();
    expect(within(composer).queryByRole("button", { name: "Refresh sections" })).not.toBeInTheDocument();
    expect(within(composer).queryByText(/Use selection; otherwise insert at cursor/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Talk through the saved Plan, or choose Propose edit/)).not.toBeInTheDocument();
    expect(within(composer).getByRole("textbox", { name: "Message DungeonBuddy" })).toBeInTheDocument();
  });

  it("keeps Ask and Edit targets distinct without a header revision read", async () => {
    setupApi(history("conversation-a", 1, []));
    render(conversationElement({
      playableTarget: { kind: "scene", id: "scene:arrival" },
      playableEditTarget: { kind: "choice", id: "choice:retreat", generation: 2 },
      playableEditTargetDirty: true,
    }));

    const header = document.querySelector(".world-plan-agent-conversation__header")!;
    await waitFor(() => expect(screen.getByRole("textbox", { name: "Message DungeonBuddy" })).toBeEnabled());
    expect(liveApi.getWorldOwnedPlanCommittedRevision).not.toHaveBeenCalled();
    expect(header).toHaveTextContent("The saved Plan.");
    expect(header).toHaveTextContent("Focus: arrival");
    expect(header).toHaveTextContent("Target: retreat");
    expect(within(header).getByRole("button", { name: "Clear Ask target" })).toBeInTheDocument();
    expect(within(header).getByRole("button", { name: "Clear edit target" })).toBeInTheDocument();

    fireEvent.click(screen.getByText("Advanced details"));
    expect(screen.getByRole("region", { name: "Ask target details" })).toHaveTextContent(
      "Ask uses the committed Plan. Unsaved editor changes are excluded",
    );
    expect(screen.getByRole("region", { name: "Edit target details" })).toHaveTextContent(
      "This proposal uses the unsaved Plan draft. Apply changes only the mounted draft; Save keeps the changes.",
    );
  });

  it("submits on plain Enter, preserves newline and IME keys, and blocks a duplicate while busy", async () => {
    const api = setupApi(history("conversation-a", 4, []));
    let releaseResponse: ((response: any) => void) | null = null;
    const response = new Promise<any>((resolve) => { releaseResponse = resolve; });
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockReturnValue(response);
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskDisabled();
    const textarea = screen.getByLabelText("Message DungeonBuddy");
    fireEvent.change(textarea, { target: { value: "  What happens at the opening?  " } });

    expect(fireEvent.keyDown(textarea, { key: "Enter", code: "Enter", shiftKey: true })).toBe(true);
    expect(fireEvent.keyDown(textarea, { key: "Enter", code: "Enter", isComposing: true })).toBe(true);
    expect(fireEvent.keyDown(textarea, { key: "Enter", code: "Enter", ctrlKey: true })).toBe(true);
    expect(postAsk).not.toHaveBeenCalled();

    expect(fireEvent.keyDown(textarea, { key: "Enter", code: "Enter" })).toBe(false);
    await waitFor(() => expect(postAsk).toHaveBeenCalledTimes(1));
    expect(fireEvent.keyDown(textarea, { key: "Enter", code: "Enter" })).toBe(true);
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(postAsk.mock.calls[0]![0].message).toBe("What happens at the opening?");

    const request = postAsk.mock.calls[0]![0];
    api.setCurrent(history("conversation-a", 5, [historyTurnForAsk(request, "The path opens quietly.")]));
    await act(async () => {
      releaseResponse?.(agentResponse(request, "conversation-a", "The path opens quietly."));
      await response;
    });
    expect(await screen.findByText("The path opens quietly.")).toBeInTheDocument();
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("");
    const transcript = screen.getByRole("region", { name: "World conversation transcript" });
    expect(within(transcript).getByText("What happens at the opening?").closest(".world-plan-agent-conversation__message"))
      .toHaveClass("world-plan-agent-conversation__message--user");
    expect(within(transcript).getByText("The path opens quietly.").closest(".world-plan-agent-conversation__message"))
      .toHaveClass("world-plan-agent-conversation__message--assistant");
  });

  it.each(["A newer draft", "First question"])("preserves newly typed %s when the previous Ask completes", async (newDraft) => {
    const api = setupApi(history("conversation-a", 4, []));
    let releaseResponse: ((response: any) => void) | null = null;
    const response = new Promise<any>((resolve) => { releaseResponse = resolve; });
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockReturnValue(response);
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskDisabled();
    const textarea = screen.getByLabelText("Message DungeonBuddy");
    fireEvent.change(textarea, { target: { value: "First question" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postAsk).toHaveBeenCalledTimes(1));
    expect(textarea).toHaveValue("");
    fireEvent.change(textarea, { target: { value: newDraft } });

    const request = postAsk.mock.calls[0]![0];
    api.setCurrent(history("conversation-a", 5, [historyTurnForAsk(request, "The answer arrives.")]));
    await act(async () => {
      releaseResponse?.(agentResponse(request, "conversation-a", "The answer arrives."));
      await response;
    });
    expect(await screen.findByText("The answer arrives.")).toBeInTheDocument();
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue(newDraft);
  });

  it("mounts the exact SERVER history projection and renders its validated citation", async () => {
    const api = setupApi(serverHistoryProjection);

    render(conversationElement());

    await waitFor(() => expect(screen.getAllByText("The western gate is watched.")).toHaveLength(2));
    expect(await screen.findByText("Grounded in World Graph evidence.")).toBeInTheDocument();
    expect(screen.getByText("graph-revision-test")).toBeInTheDocument();
    expect(screen.getByText(
      "The server recorded this Ask as complete. Its structured outcome is shown above; this turn will not be automatically resent.",
    )).toBeInTheDocument();
    const evidenceSummary = screen.getByText("1 evidence reference");
    const evidenceDetails = evidenceSummary.closest("details")!;
    fireEvent.click(evidenceSummary);
    expect(within(evidenceDetails).getByText("evidence-internal-test")).toBeInTheDocument();
    expect(api.getMessages).toHaveBeenCalledWith(worldId, undefined, expect.any(AbortSignal), undefined);
    expect(api.getHistory).toHaveBeenCalledWith(worldId, { limit: 1, beforeSequence: 2, includeTurnCorrelation: true, signal: expect.any(AbortSignal) });
  });

  it("renders SERVER answer prose as readable rich text while preserving its evidence details", async () => {
    const segments = [
      "**Saved Plan:** The western gate is watched.",
      "**Evidence:** One graph reference.",
      "**Next:** Keep A sealed gate and a watchful guard on duty.",
    ];
    const answer = segments.join("\n");
    const projection = {
      ...serverHistoryProjection,
      turns: serverHistoryProjection.turns.map((turn, index) => index === 0
        ? {
          ...turn,
          assistant_text: answer,
          plan_context: {
            ...turn.plan_context,
            completion: {
              ...turn.plan_context.completion!,
              answer_segments: [
                { ...turn.plan_context.completion!.answer_segments[0]!, text: segments[0]! },
                {
                  kind: "plan_claim" as const,
                  text: segments[1]!,
                  plan_content_sha256: turn.plan_context.receipt.plan_basis.content_sha256,
                },
                { kind: "connective" as const, text: segments[2]! },
              ],
            },
          },
        }
        : turn),
    } satisfies WorldAgentConversationHistoryResponseV2;
    setupApi(projection);

    render(conversationElement());

    const transcript = await screen.findByRole("region", { name: "World conversation transcript" });
    expect(await within(transcript).findByText("Saved Plan:", { selector: "strong" })).toBeInTheDocument();
    expect(within(transcript).getByText("Evidence:", { selector: "strong" })).toBeInTheDocument();
    expect(within(transcript).getByText("Next:", { selector: "strong" })).toBeInTheDocument();
    expect(transcript.querySelector(".world-plan-agent-answer")).toHaveTextContent("Next: Keep A sealed gate and a watchful guard on duty.");
    const renderedAnswer = transcript.querySelector(".world-plan-agent-answer")!;
    expect(renderedAnswer).not.toHaveTextContent("**Saved Plan:**");
    expect(renderedAnswer.querySelectorAll(":scope > p")).toHaveLength(1);
    expect(renderedAnswer.querySelectorAll("strong")).toHaveLength(3);
    expect(await screen.findByText("Grounded in World Graph evidence.")).toBeInTheDocument();
    const evidenceSummary = screen.getByText("1 evidence reference");
    fireEvent.click(evidenceSummary);
    expect(within(evidenceSummary.closest("details")!).getByText("evidence-internal-test")).toBeInTheDocument();
  });

  it("keeps SERVER's card-A receipt and provenance after selection changes and history reloads", async () => {
    const api = setupApi(serverCardTargetHistoryProjection);
    const cardA = { kind: "scene" as const, id: "scene:opening" };
    const cardB = { kind: "scene" as const, id: "scene:ending" };
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
    const mounted = render(conversationElement({ playableTarget: cardA, selectionGeneration: 0 }));

    await waitFor(() => expect(screen.getAllByText("The western gate is watched.")).toHaveLength(2));
    expect(await screen.findByText("Grounded in World Graph evidence.")).toBeInTheDocument();
    expect(screen.getAllByText(/Playable target: scene scene:opening/)).toHaveLength(2);
    expect(screen.getByText("graph-revision-3")).toBeInTheDocument();
    const evidenceSummary = screen.getByText("1 evidence reference");
    fireEvent.click(evidenceSummary);
    expect(screen.getByText("evidence-internal-test")).toBeInTheDocument();
    expect(Array.from(screen.getByRole("region", { name: "World conversation transcript" }).querySelectorAll("article"))
      .map((article) => article.getAttribute("data-sequence"))).toEqual(["1", "2"]);

    mounted.rerender(conversationElement({ playableTarget: cardB, selectionGeneration: 1 }));
    expect(screen.getByRole("group", { name: "Question focus" })).toHaveTextContent("Focus: ending");
    expect(screen.getAllByText(/Playable target: scene scene:opening/)).toHaveLength(2);
    expect(screen.queryByText(/Playable target: scene scene:ending/)).not.toBeInTheDocument();

    const callsBeforeReload = api.historyCalls.length;
    mounted.unmount();
    render(conversationElement({ playableTarget: cardB, selectionGeneration: 1 }));

    await waitFor(() => expect(screen.getAllByText("The western gate is watched.")).toHaveLength(2));
    expect(await screen.findByText("Grounded in World Graph evidence.")).toBeInTheDocument();
    expect(screen.getAllByText(/Playable target: scene scene:opening/)).toHaveLength(2);
    expect(screen.getByText("evidence-internal-test")).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Question focus" })).toHaveTextContent("Focus: ending");
    expect(api.historyCalls).toHaveLength(callsBeforeReload + 1);
    expect(postAsk).not.toHaveBeenCalled();
  });

  it.each(["omitted", "mismatched"] as const)(
    "rejects the SERVER Graph history projection when card provenance is %s",
    async (failure) => {
      const projection = JSON.parse(JSON.stringify(serverCardTargetHistoryProjection)) as WorldAgentConversationHistoryResponseV2;
      const graphTurn = projection.turns[0]! as WorldAgentConversationHistoryTurnV2;
      if (failure === "omitted") {
        graphTurn.provenance.supporting_work = [];
      } else {
        graphTurn.provenance.supporting_work[0]!.object_id = "scene:ending";
      }
      setupApi(projection);

      render(conversationElement({ playableTarget: { kind: "scene", id: "scene:ending" } }));

      expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
      expect(screen.getByText("The western gate is watched.")).toBeInTheDocument();
      expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
      expect(screen.queryByText(/Playable target: scene scene:ending/)).not.toBeInTheDocument();
    },
  );

  it.each(["duplicate", "mixed"] as const)(
    "rejects SERVER history with %s sequence order",
    async (failure) => {
      const projection = JSON.parse(JSON.stringify(serverCardTargetHistoryProjection)) as WorldAgentConversationHistoryResponseV2;
      if (failure === "duplicate") {
        projection.turns[1]!.sequence = projection.turns[0]!.sequence;
      } else {
        projection.turns.push({
          ...projection.turns[1]!,
          sequence: 3,
          turn_id: "00000000-0000-4000-8000-000000000034",
        });
      }
      setupApi(projection);

      render(conversationElement());

      expect(await screen.findByText(/invalid saved-message metadata/)).toBeInTheDocument();
      expect(screen.queryByText("The western gate is watched.")).not.toBeInTheDocument();
      expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
    },
  );

  it('uses the reviewed Graph by default without an authority selector or client Graph identities', async()=>{
    setupApi(history('conversation-a',4,[]));
    const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockRejectedValue(new Error('Synthetic stop after request capture'));
    render(conversationElement());
    await waitForConversationReady();
    expect(screen.queryByLabelText('Plan Graph source')).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'What did B do?'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
    const request=post.mock.calls[0]![0];
    expect(request.plan_context_policy).toEqual({schema:'dmb_plan_context_policy_v2',policy:'auto_plan_world',graph_source:'reviewed_native_graph'});
    expect(request.graph_request).toEqual({mode:'none'});
    expect(request.graph_selection).toBeNull();
    expect(JSON.stringify(request)).not.toMatch(/native_world_id|assertion_id|revision_pin/);
  });

  it("sends the explicit additive Graph policy with the committed Plan and card pins, then reads v2 history citations", async () => {
    const api = setupApi(history("conversation-a", 4, []));
    const card = { kind: "scene" as const, id: "scene:opening" };
    let captured: WorldPlanAgentTurnRequestV1 | null = null;
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      captured = request;
      const response = await policyResponse(request, "conversation-a", "The western gate is watched.");
      const turn = {
        ...historyTurnForAsk(request, "The western gate is watched."),
        plan_context: response.plan_context,
      };
      api.setCurrent(await historyV2("conversation-a", 5, [turn]));
      return response;
    });

    render(conversationElement({ playableTarget: card, savedDirty: true }));
    await waitForConversationReady();
    const graphToggle = getGraphContextToggle();
    expect(graphToggle).toHaveAttribute("aria-pressed", "true");
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "Who watches the western gate?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText("Grounded in World Graph evidence.")).toBeInTheDocument();
    expect(await screen.findByText("graph-revision-test")).toBeInTheDocument();
    const evidenceSummary = screen.getByText("1 evidence reference");
    const evidenceDetails = evidenceSummary.closest("details")!;
    expect(evidenceDetails).not.toHaveAttribute("open");
    fireEvent.click(evidenceSummary);
    expect(within(evidenceDetails).getByText("evidence-internal-test")).toBeInTheDocument();
    expect(await screen.findByText(/Playable target: scene scene:opening · marker grammar v1/)).toBeInTheDocument();
    fireEvent.click(screen.getByText("Advanced details"));
    expect(screen.getByRole("region", { name: "Ask target details" })).toHaveTextContent(
      "Ask uses the committed Plan. Unsaved editor changes are excluded",
    );
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(captured).toMatchObject({
      schema: "dmb_agent_turn_request_v1",
      plan_context_policy: { schema: "dmb_plan_context_policy_v2", policy: "auto_plan_world", graph_source: "reviewed_native_graph" },
      primary_work: {
        kind: "plan",
        object_id: documentId,
        expected_revision: 7,
        expected_revision_n: 1,
        expected_content_sha256: contentSha256,
      },
      playable_target: { schema: "dmb_plan_playable_target_v1", ...card },
      client_work_state: "saved_dirty",
      graph_request: { mode: "none" },
      graph_selection: null,
    });
    expect(Object.keys(captured ?? {}).sort()).toEqual([
      "client_thread_id", "client_work_state", "graph_request", "graph_selection", "message", "owner_scope",
      "plan_context_policy", "playable_target", "primary_work", "schema", "surface", "turn_id",
    ]);
    expect(JSON.stringify(captured)).not.toContain("unsaved editor bytes");
    expect(JSON.stringify(captured)).not.toContain("native_world_id");
    expect(JSON.stringify(captured)).not.toContain("graph_revision");
    expect(getGraphContextToggle()).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByText(/assertion-internal-test|native-world-internal-test/)).not.toBeInTheDocument();
  });

  it("renders each validated v2 completion outcome and safe execution recovery guidance", async () => {
    const outcomes: Array<[WorldPlanGraphAnswerContextStatusV1, WorldPlanGraphExecutionProjectionV1, string]> = [
      ["graph_grounded", {
        schema: "dmb_agent_plan_world_graph_execution_projection_v1",
        claimability: "completed", authorization_state: "response_received", automatic_redispatch: false,
      }, "Grounded in World Graph evidence."],
      ["graph_grounded_partial", {
        schema: "dmb_agent_plan_world_graph_execution_projection_v1",
        claimability: "blocked_unknown_or_sent", authorization_state: "outcome_unknown", automatic_redispatch: false,
      }, "Partially grounded in World Graph evidence; coverage was incomplete."],
      ["plan_only_insufficient_evidence", {
        schema: "dmb_agent_plan_world_graph_execution_projection_v1",
        claimability: "safe_to_reclaim_without_dispatch", authorization_state: "none", automatic_redispatch: false,
      }, "No sufficient World Graph evidence was available; this answer uses the saved Plan context only."],
      ["plan_only_graph_unused", {
        schema: "dmb_agent_plan_world_graph_execution_projection_v1",
        claimability: "explicit_new_attempt_required", authorization_state: "known_not_sent", automatic_redispatch: false,
      }, "Graph context was available; no Graph claims were cited or used in the structured answer."],
    ];
    const turns: WorldAgentConversationHistoryTurnV2[] = [];
    for (const [status, execution] of outcomes) {
      const context = await planGraphContext(status, { execution });
      turns.push(policyHistoryTurn(
        turns.length + 1,
        `status-turn-${turns.length + 1}`,
        `Question ${status}`,
        `Answer ${status}`,
        context,
      ));
    }
    setupApi(await historyV2("conversation-a", 8, turns));

    render(conversationElement());

    for (const [, , label] of outcomes) expect(await screen.findByText(label)).toBeInTheDocument();
    const basisLabels = screen.getAllByLabelText("Answer sources").map((element) => element.textContent);
    expect(basisLabels).toEqual(["World + Plan", "World + Plan · partial", "Plan only", "Plan only"]);
    expect(screen.queryByLabelText("Turn surface")).not.toBeInTheDocument();
    expect(screen.getByText(/provider dispatch did not begin\. Submit a new Ask if you want another attempt/)).toBeInTheDocument();
    expect(screen.getByText(/attempt outcome is unknown\. Refresh World history before taking another action/)).toBeInTheDocument();
    expect(screen.getByText(/A new attempt requires a new Ask/)).toBeInTheDocument();
    expect(screen.queryByText(/assertion-internal-test|context_receipt_sha256/)).not.toBeInTheDocument();
    expect(screen.getAllByText("graph-revision-test")).toHaveLength(2);
  });

  it("rejects an unknown completion status instead of labeling it Plan only", async () => {
    const context = await planGraphContext("plan_only_graph_unused");
    context.completion!.answer_context_status = "abstained" as any;
    setupApi(await historyV2("conversation-a", 4, [policyHistoryTurn(
      1, "unknown-basis", "Question", "Unverified answer", context,
    )]));
    render(conversationElement());
    expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
    expect(screen.getByText("Unverified answer")).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
  });

  it("accepts parent-validated tool evidence when the initial Graph receipt was insufficient", async () => {
    const api = setupApi(history("conversation-a", 4, []));
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      const response = await policyResponse(request, "conversation-a", "The tool found a watched gate.", "graph_grounded");
      const context = response.plan_context;
      context.receipt.graph_packet.candidate_assertion_ids = [];
      context.receipt.graph_packet.candidate_relationship_ids = [];
      context.receipt.graph_packet.candidate_evidence_ref_ids = [];
      context.receipt.graph_packet.retrieval_status = "empty";
      context.receipt.graph_packet.evidence_sufficiency_status = "insufficient";
      context.receipt.graph_packet.omission_reasons = ["no_claim_ready_evidence"];
      context.receipt.assembled_input.packet_disposition = "omitted_insufficient";
      context.receipt.assembled_input.packet_disposition_reason = "insufficient_evidence";
      context.receipt.assembled_input.dispatched_packet_sha256 = null;
      context.receipt.assembled_input.dispatched_assertion_ids = [];
      context.receipt.assembled_input.dispatched_relationship_ids = [];
      context.receipt.assembled_input.dispatched_evidence_ref_ids = [];
      const claim = context.completion!.answer_segments[0]!;
      expect(claim.kind).toBe("graph_claim");
      if (claim.kind !== "graph_claim") throw new Error("Fixture expected one Graph claim.");
      claim.target_id = "tool-assertion-test";
      claim.evidence_ref_ids = ["tool-evidence-test"];
      const citation = context.completion!.citation_map!.entries[0]!;
      citation.target_id = claim.target_id;
      citation.evidence_ref_ids = claim.evidence_ref_ids;
      await resealPlanGraphContext(context);
      api.setCurrent(await historyV2("conversation-a", 5, [policyHistoryTurn(
        1, request.turn_id, request.message, "The tool found a watched gate.", context,
      )]));
      return response;
    });

    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Check the northern gate." } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText("Grounded in World Graph evidence.")).toBeInTheDocument();
    expect(await screen.findByText("The tool found a watched gate.")).toBeInTheDocument();
    expect(screen.getByText(/source text not opened\./)).toBeInTheDocument();
    const details = screen.getByText("1 evidence reference").closest("details")!;
    fireEvent.click(screen.getByText("1 evidence reference"));
    expect(within(details).getByText("tool-evidence-test")).toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
  });

  it("accepts a V2 source-opened citation in ordinary saved history", async () => {
    const context = await planGraphContext("graph_grounded");
    const completion = context.completion! as unknown as Record<string, unknown>;
    const citationMap = completion.citation_map as Record<string, unknown>;
    const entries = citationMap.entries as Array<Record<string, unknown>>;
    completion.schema = "dmb_plan_world_graph_completion_v2";
    citationMap.schema = "dmb_graph_citation_map_v2";
    entries[0]!.source_opened = true;
    entries[0]!.source_read_ids = ["source-read:one"];
    setupApi(await historyV2("conversation-a", 5, [policyHistoryTurn(
      1, "v2-read-turn", "What does the source say?", "The western gate is watched.", context,
    )]));

    render(conversationElement());
    expect((await screen.findAllByText("The western gate is watched.")).length).toBeGreaterThan(0);
    expect(await screen.findByText(/source passage read\./)).toBeInTheDocument();
    expect(screen.queryByText(/source text not opened\./)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Open evidence" })).not.toBeInTheDocument();
    expect(screen.queryByText(/invalid Graph-context receipt/)).not.toBeInTheDocument();
  });

  it.each([24, 64, 65])("validates the bounded cited-source choice count %s in saved history", async (count) => {
    const context = await planGraphContext("graph_grounded");
    const completion = context.completion! as unknown as Record<string, unknown>;
    const citationMap = completion.citation_map as Record<string, unknown>;
    const entries = citationMap.entries as Array<Record<string, unknown>>;
    completion.schema = "dmb_plan_world_graph_completion_v2";
    citationMap.schema = "dmb_graph_citation_map_v2";
    entries[0]!.source_opened = true;
    entries[0]!.source_read_ids = Array.from({ length: 25 }, (_, index) => `read-${String(index).padStart(5, "0")}`);
    const target = sourceOpenTargets().find((row) => row.kind === "evidence_anchor")!;
    context.source_open_targets = Array.from({ length: Math.min(count, 64) }, (_, index) => ({
      ...target, anchor_id: `anchor-${index}`,
    }));
    context.evidence_anchor_statuses = [{ schema: "dmb_agent_evidence_anchor_status_v1",
      claim_id: "claim-internal-test", status: "available", target_count: count }];
    setupApi(await historyV2("conversation-a", 5, [policyHistoryTurn(
      1, "many-source-turn", "What is known?", "The western gate is watched.", context,
    )]));
    render(conversationElement());
    if (count > 64) {
      expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
      expect(screen.getByText("The western gate is watched.")).toBeInTheDocument();
      expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
    } else {
      expect((await screen.findAllByText("The western gate is watched.")).length).toBeGreaterThan(0);
      expect(screen.queryByText(/invalid Graph-context receipt/)).not.toBeInTheDocument();
    }
  });

  it("rejects a source-read citation beyond the APP outer capacity", async () => {
    const context = await planGraphContext("graph_grounded");
    const completion = context.completion! as unknown as Record<string, unknown>;
    const citationMap = completion.citation_map as Record<string, unknown>;
    const entries = citationMap.entries as Array<Record<string, unknown>>;
    completion.schema = "dmb_plan_world_graph_completion_v2";
    citationMap.schema = "dmb_graph_citation_map_v2";
    entries[0]!.source_opened = true;
    entries[0]!.source_read_ids = Array.from({ length: 16_385 }, (_, index) => `read-${String(index).padStart(5, "0")}`);
    setupApi(await historyV2("conversation-a", 5, [policyHistoryTurn(
      1, "over-capacity-source-turn", "What is known?", "The western gate is watched.", context,
    )]));
    render(conversationElement());
    expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
    expect(screen.getByText("The western gate is watched.")).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
  });

  it.each([true, false])("opens a saved claim's exact source inline without posting an Ask (previously read: %s)", async previouslyRead => {
    const context = await planGraphContext("graph_grounded");
    const completion = context.completion! as unknown as Record<string, any>;
    completion.schema = "dmb_plan_world_graph_completion_v2";
    completion.citation_map.schema = "dmb_graph_citation_map_v2";
    completion.citation_map.entries[0].source_opened = previouslyRead;
    completion.citation_map.entries[0].source_read_ids = previouslyRead ? ["read-exact"] : [];
    context.source_open_targets = sourceOpenTargets().filter(target => target.kind === "evidence_anchor")
      .map(target => ({...target, source_name:"Session 29 recap", source_read_id:previouslyRead ? "read-exact" : null, read_outcome:previouslyRead ? "enough" : null}));
    setupApi(await historyV2("conversation-a", 5, [policyHistoryTurn(
      1, "inline-source-turn", "What is known?", "The western gate is watched.", context,
    )]));
    const ask = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
    const read = vi.spyOn(liveApi, "postWorldGraphSourceAnchorRead").mockResolvedValue({
      schema:"dmb_world_graph_source_anchor_read_v1",outcome:"enough",
      snapshot:{worldId:"native-world-internal-test",campaignId:"",scopeMode:"world",
        revisionId:"graph-revision-test",headRevisionId:"graph-revision-test",isHead:true,
        focus:{kind:"none",sessionId:null,campaignId:null},admissibility:"gm"},
      anchorId:"anchor-test",evidenceRefId:"evidence-internal-test",sourceArtifactId:"artifact-test",
      sourceDomain:"recap",sourceName:"Session 29 recap",locatorKind:"heading",mediaType:"text/markdown",content:"Exact inline source passage",
      contentSha256:"f".repeat(64),lineStart:1,lineEnd:2,truncated:false,diagnostics:[],
    });
    render(conversationElement());
    const citation = await screen.findByRole("button",{name:"Open source 1"});
    expect(citation).toHaveAttribute("title","Session 29 recap");
    expect(read).not.toHaveBeenCalled();
    fireEvent.click(citation);
    const passage=await screen.findByLabelText("Evidence passage");
    expect(passage).toHaveTextContent("Exact inline source passage");expect(passage).toBeVisible();
    expect(document.getElementById("buddy-details-inline-source-turn")).toHaveAttribute("open");
    expect(read).toHaveBeenCalledOnce();
    expect(read).toHaveBeenCalledWith(
      expect.objectContaining({anchorId: "anchor-test", revisionPin: "graph-revision-test"}),
      {worldId, turnId: "inline-source-turn", claimId: "claim-internal-test"},
    );
    expect(screen.getAllByText("Session 29 recap").length).toBeGreaterThan(0);
    expect(screen.queryByText("source-revision-test")).not.toBeInTheDocument();
    expect(screen.queryByText("artifact-test")).not.toBeInTheDocument();
    expect(ask).not.toHaveBeenCalled();
  });

  it("opens exact evidence and related recap targets from saved World history without a provider repost", async () => {
    const context = await planGraphContext("graph_grounded");
    context.source_open_targets = sourceOpenTargets();
    context.evidence_anchor_statuses = [{ schema: "dmb_agent_evidence_anchor_status_v1",
      claim_id: "claim-internal-test", status: "partial", target_count: 1 }];
    context.related_recap_context_statuses = [{ schema: "dmb_agent_related_recap_context_status_v2",
      claim_id: "claim-internal-test", status: "partial", choice_count: 1 }];
    setupApi(await historyV2("conversation-a", 5, [policyHistoryTurn(
      1, "source-open-turn", "What is known?", "The western gate is watched.", context,
    )]));
    const ask = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
    const evidenceRead = vi.spyOn(liveApi, "postWorldGraphSourceAnchorRead").mockResolvedValue({
      schema: "dmb_world_graph_source_anchor_read_v1", outcome: "enough",
      snapshot: { worldId: "native-world-internal-test", campaignId: "", scopeMode: "world",
        revisionId: "graph-revision-test", headRevisionId: "graph-revision-test", isHead: true,
        focus: { kind: "none", sessionId: null, campaignId: null }, admissibility: "gm" },
      anchorId: "anchor-test", evidenceRefId: "evidence-internal-test", sourceArtifactId: "artifact-test",
      sourceDomain: "recap", locatorKind: "heading", mediaType: "text/markdown", content: "Exact evidence passage",
      contentSha256: "f".repeat(64), lineStart: 1, lineEnd: 2, truncated: false, diagnostics: [],
    });
    const recapRead = vi.spyOn(liveApi, "postWorldGraphRecapContextReadV2").mockResolvedValue({
      schema: "dmb_recap_context_read_v2", outcome: "truncated",
      snapshot: { worldId: "native-world-internal-test", campaignId: "", scopeMode: "world",
        revisionId: "graph-revision-test", headRevisionId: "graph-revision-test", isHead: true,
        focus: { kind: "none", sessionId: null, campaignId: null }, admissibility: "gm" },
      contextAnchorId: "dm-context-anchor:v2:test",
      context: { contextAnchorId: "dm-context-anchor:v2:test", worldId: "native-world-internal-test",
        campaignId: "longmont-c2", graphRevisionId: "graph-revision-test", sourceArtifactId: "artifact-test",
        sourceRevisionId: "source-revision-test", sourceUri: "repo://recaps/session-22.md", contentSha256: "e".repeat(64),
        expectedSessionId: "session-22", canonicalHeading: "# Session 22 Recap", legacySessionHeading: "## Session 22:", legacyRecapMarker: "**Recap**:",
        selectorSchema: "dm_recap_context_section_selector_v2", selectorPolicy: "markdown-session-recap-v2" },
      mediaType: "text/markdown", content: "Related Session 22 passage", headingLine: 1, selectedForm: "canonical_h1", sessionHeadingLine: 1, recapMarkerLine: null, lineStart: 2, lineEnd: 3,
      sectionSha256: "a".repeat(64), offsetChars: 0, truncated: true, nextContinuation: "recap-page:v2:" + "b".repeat(64) + ":26", diagnostics: [],
    });

    const mounted = render(conversationElement());
    const evidenceTrail = await screen.findByText("Trace");
    if (!evidenceTrail.closest('details')?.open) fireEvent.click(evidenceTrail);
    const openEvidence = await screen.findByRole("button", { name: "Open evidence" });
    expect(openEvidence.closest("details")).toBe(evidenceTrail.closest("details"));
    expect(screen.getByText(/Some Graph passages could not be shown/)).toBeInTheDocument();
    expect(screen.getByText(/Some related recap passages could not be shown/)).toBeInTheDocument();
    fireEvent.click(openEvidence);
    expect(await screen.findByLabelText("Evidence passage")).toHaveTextContent("Exact evidence passage");
    expect(evidenceRead).toHaveBeenCalledWith(expect.objectContaining({
      worldId: "native-world-internal-test", scopeMode: "world", campaignId: "",
      revisionPin: "graph-revision-test", anchorId: "anchor-test", admissibility: "gm",
    }), expect.objectContaining({ worldId, claimId: expect.any(String), turnId: expect.any(String) }));
    fireEvent.click(screen.getByRole("button", { name: "Open related recap context" }));
    expect(await screen.findByLabelText("Related recap context passage")).toHaveTextContent("Related Session 22 passage");
    expect(screen.getByText("Partial passage. More source text may be available.")).toBeInTheDocument();
    expect(recapRead).toHaveBeenCalledWith(expect.objectContaining({
      revisionPin: "graph-revision-test", contextAnchorId: "dm-context-anchor:v2:test",
    }), expect.objectContaining({ worldId, turnId: expect.any(String) }));
    const firstPage = await recapRead.mock.results[0]!.value;
    recapRead.mockResolvedValue({ ...firstPage, outcome: "enough", content: " — final Ω beat", offsetChars: [...firstPage.content!].length,
      truncated: false, nextContinuation: null });
    fireEvent.click(screen.getByRole("button", { name: "Load more context" }));
    await waitFor(() => expect(screen.getByLabelText("Related recap context passage")).toHaveTextContent("Related Session 22 passage — final Ω beat"));
    expect(recapRead).toHaveBeenLastCalledWith(expect.objectContaining({continuation: firstPage.nextContinuation, maxChars: 12000}), expect.objectContaining({ worldId }));
    expect(screen.queryByRole("button", {name: "Load more context"})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close passage" }));
    expect(screen.queryByLabelText("Related recap context passage")).not.toBeInTheDocument();
    recapRead.mockResolvedValue(firstPage);
    fireEvent.click(screen.getByRole("button", {name: "Open related recap context"}));
    expect(await screen.findByLabelText("Related recap context passage")).toHaveTextContent("Related Session 22 passage");
    expect(recapRead).toHaveBeenLastCalledWith(expect.objectContaining({continuation: null}), expect.objectContaining({ worldId }));
    mounted.unmount();
    render(conversationElement());
    await expandAnswerEvidence();
    fireEvent.click(await screen.findByRole("button", {name: "Open related recap context"}));
    expect(await screen.findByLabelText("Related recap context passage")).toHaveTextContent("Related Session 22 passage");
    expect(recapRead).toHaveBeenLastCalledWith(expect.objectContaining({continuation: null}), expect.objectContaining({ worldId }));
    expect(ask).not.toHaveBeenCalled();
  });

  it.each([403, 404, 409, 410, 500])("keeps saved recap unavailable after read refusal %s without provider repost", async (status) => {
    const context = await planGraphContext("graph_grounded");
    context.source_open_targets = [sourceOpenTargets()[1]!];
    setupApi(await historyV2("conversation-a", 5, [policyHistoryTurn(
      1, "unavailable-recap-turn", "What happened?", "The gate is watched.", context,
    )]));
    const ask = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
    const read = vi.spyOn(liveApi, "postWorldGraphRecapContextReadV2")
      .mockRejectedValue(new liveApi.LiveApiError("Saved context unavailable.", status));
    render(conversationElement());
    await expandAnswerEvidence();
    fireEvent.click(await screen.findByRole("button", { name: "Open related recap context" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/could not open this pinned passage/);
    expect(screen.queryByLabelText("Related recap context passage")).not.toBeInTheDocument();
    expect(read).toHaveBeenCalledTimes(1);
    expect(read).toHaveBeenCalledWith(expect.anything(), expect.objectContaining({
      worldId, turnId: "unavailable-recap-turn", claimId: "claim-internal-test",
    }));
    expect(ask).not.toHaveBeenCalled();
  });

  it.each(["offset", "section", "form", "marker", "selector", "extra", "old_cursor"])("rejects changed V2 continuation %s", async (fault) => {
    const context = await planGraphContext("graph_grounded");
    context.source_open_targets = [sourceOpenTargets()[1]!];
    setupApi(await historyV2("conversation-a", 5, [policyHistoryTurn(1, "v2-page-turn", "What happened?", "The gate is watched.", context)]));
    const first = currentRecapPage();
    const next = { ...first, content: "FORGED_NEXT_PASSAGE", offsetChars: [...first.content!].length };
    if (fault === "offset") next.offsetChars += 1;
    if (fault === "section") next.sectionSha256 = "f".repeat(64);
    if (fault === "form") { next.selectedForm = "legacy_h2"; next.recapMarkerLine = 2; next.lineStart = 3; }
    if (fault === "marker") next.recapMarkerLine = 2;
    if (fault === "selector") next.context = { ...first.context!, legacySessionHeading: "## Session 99:" };
    if (fault === "extra") next.context = { ...first.context!, unexpected: true } as typeof next.context;
    if (fault === "old_cursor") next.nextContinuation = "recap-page:v1:" + "b".repeat(64) + ":26";
    vi.spyOn(liveApi, "postWorldGraphRecapContextReadV2").mockResolvedValueOnce(first).mockResolvedValueOnce(next);
    render(conversationElement());
    await expandAnswerEvidence();
    fireEvent.click(await screen.findByRole("button", { name: "Open related recap context" }));
    await screen.findByLabelText("Related recap context passage");
    fireEvent.click(screen.getByRole("button", {name: "Load more context"}));
    expect(await screen.findByRole("alert")).toHaveTextContent(/unavailable or did not match/);
    expect(screen.queryByText("FORGED_NEXT_PASSAGE")).not.toBeInTheDocument();
  });

  it.each(["close", "Plan", "World"])("discards a late current context page after %s switch", async (change) => {
    const context = await planGraphContext("graph_grounded");
    context.source_open_targets = [sourceOpenTargets()[1]!];
    setupApi(await historyV2("conversation-a", 5, [policyHistoryTurn(1, "v2-late-turn", "What happened?", "The gate is watched.", context)]));
    const first = currentRecapPage();
    let finish!: (page: typeof first) => void;
    vi.spyOn(liveApi, "postWorldGraphRecapContextReadV2").mockResolvedValueOnce(first).mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    const mounted = render(conversationElement());
    await expandAnswerEvidence();
    fireEvent.click(await screen.findByRole("button", {name: "Open related recap context"}));
    await screen.findByLabelText("Related recap context passage");
    fireEvent.click(screen.getByRole("button", {name: "Load more context"}));
    if (change === "close") fireEvent.click(screen.getByRole("button", {name: "Close passage"}));
    else mounted.rerender(conversationElement(change === "Plan" ? {documentId:"other-plan"} : {worldId:"other-world"}));
    await act(async () => finish({...first, content:"LATE_CONTEXT_PASSAGE", offsetChars:[...first.content!].length}));
    expect(screen.queryByText("LATE_CONTEXT_PASSAGE")).not.toBeInTheDocument();
  });

  it("keeps a larger verified source set behind a compact choice list", async () => {
    const context = await planGraphContext("graph_grounded");
    const evidence = sourceOpenTargets()[0]!;
    if (evidence.kind !== "evidence_anchor") throw new Error("Expected evidence fixture.");
    context.source_open_targets = [0, 1, 2, 3].map((index) => ({ ...evidence, anchor_id: `anchor-${index}` }));
    setupApi(await historyV2("conversation-a", 5, [policyHistoryTurn(
      1, "multiple-source-turn", "What is known?", "The western gate is watched.", context,
    )]));
    render(conversationElement());
    await expandAnswerEvidence();
    const more = await screen.findByText("Show 1 more passage");
    expect(more.closest("details")).not.toHaveAttribute("open");
    fireEvent.click(more);
    expect(screen.getAllByRole("button", { name: /Open evidence/ })).toHaveLength(4);
  });

  it("distinguishes absent recap context from unavailable recap metadata on demand", async () => {
    const first = await planGraphContext("graph_grounded");
    first.related_recap_context_statuses = [{ schema: "dmb_agent_related_recap_context_status_v2",
      claim_id: "claim-internal-test", status: "no_context", choice_count: 0 }];
    const second = await planGraphContext("graph_grounded");
    second.related_recap_context_statuses = [{ schema: "dmb_agent_related_recap_context_status_v2",
      claim_id: "claim-internal-test", status: "metadata_unavailable", choice_count: 0 }];
    setupApi(await historyV2("conversation-a", 5, [
      policyHistoryTurn(1, "no-recap-turn", "First question", "First answer", first),
      policyHistoryTurn(2, "metadata-unavailable-turn", "Second question", "Second answer", second),
    ]));
    render(conversationElement());
    await expandAllAnswerEvidence();
    expect(screen.getByText("No related recap passage matched this claim.")).toBeInTheDocument();
    expect(screen.getByText("Related recap details could not be checked for this claim.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Open related recap context" })).not.toBeInTheDocument();
  });

  it("fails closed when a source reader returns a different evidence identity", async () => {
    const context = await planGraphContext("graph_grounded");
    context.source_open_targets = sourceOpenTargets();
    setupApi(await historyV2("conversation-a", 5, [policyHistoryTurn(
      1, "source-mismatch-turn", "What is known?", "The western gate is watched.", context,
    )]));
    vi.spyOn(liveApi, "postWorldGraphSourceAnchorRead").mockResolvedValue({
      schema: "dmb_world_graph_source_anchor_read_v1", outcome: "enough",
      snapshot: { worldId: "native-world-internal-test", campaignId: "", scopeMode: "world",
        revisionId: "graph-revision-test", headRevisionId: "graph-revision-test", isHead: true,
        focus: { kind: "none", sessionId: null, campaignId: null }, admissibility: "gm" },
      anchorId: "anchor-test", evidenceRefId: "other-evidence", sourceArtifactId: "artifact-test",
      sourceDomain: "recap", locatorKind: "heading", mediaType: "text/markdown", content: "Wrong passage",
      contentSha256: "f".repeat(64), lineStart: 1, lineEnd: 2, truncated: false, diagnostics: [],
    });
    render(conversationElement());
    await expandAnswerEvidence();
    fireEvent.click(await screen.findByRole("button", { name: "Open evidence" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/unavailable or did not match/);
    expect(screen.queryByText("Wrong passage")).not.toBeInTheDocument();
  });

  it("rejects a projected opener bound to a foreign native World", async () => {
    const context = await planGraphContext("graph_grounded");
    context.source_open_targets = [{ ...sourceOpenTargets()[0]!, native_world_id: "foreign-world" }];
    setupApi(await historyV2("conversation-a", 5, [policyHistoryTurn(
      1, "foreign-source-turn", "What is known?", "Unverified answer", context,
    )]));
    render(conversationElement());
    expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Open evidence" })).not.toBeInTheDocument();
    expect(screen.getByText("Unverified answer")).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
  });

  it("offers the persisted source target after a fresh answer and ignores a late read after Plan switch", async () => {
    const api = setupApi(history("conversation-a", 4, []));
    const read = vi.spyOn(liveApi, "postWorldGraphSourceAnchorRead");
    let finishRead!: (value: any) => void;
    read.mockImplementation(() => new Promise((resolve) => { finishRead = resolve; }));
    const ask = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      const response = await policyResponse(request, "conversation-a", "The western gate is watched.");
      response.plan_context.source_open_targets = [sourceOpenTargets()[0]!];
      api.setCurrent(await historyV2("conversation-a", 5, [policyHistoryTurn(
        1, request.turn_id, request.message, response.answer.text, response.plan_context, "completed", request,
      )]));
      return response;
    });
    const mounted = render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Who watches the gate?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    openLatestTurnDetails();
    fireEvent.click(await screen.findByRole("button", { name: "Open evidence" }));
    expect(read).toHaveBeenCalledTimes(1);
    expect(ask).toHaveBeenCalledTimes(1);

    mounted.rerender(conversationElement({ documentId: "other-plan" }));
    await act(async () => finishRead({
      schema: "dmb_world_graph_source_anchor_read_v1", outcome: "enough",
      snapshot: { worldId: "native-world-internal-test", campaignId: "", scopeMode: "world",
        revisionId: "graph-revision-test", headRevisionId: "graph-revision-test", isHead: true,
        focus: { kind: "none", sessionId: null, campaignId: null }, admissibility: "gm" },
      anchorId: "anchor-test", evidenceRefId: "evidence-internal-test", sourceArtifactId: "artifact-test",
      sourceDomain: "recap", locatorKind: "heading", mediaType: "text/markdown", content: "Late prior passage",
      contentSha256: "f".repeat(64), lineStart: 1, lineEnd: 2, truncated: false, diagnostics: [],
    }));
    expect(screen.queryByText("Late prior passage")).not.toBeInTheDocument();
    expect(ask).toHaveBeenCalledTimes(1);
  });

  it("accepts mixed initial and tool citations for a partial completion with truncated retrieval", async () => {
    const api = setupApi(history("conversation-a", 4, []));
    vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      const response = await policyResponse(request, "conversation-a", "The gate is watched, and a patrol circles it.", "graph_grounded_partial");
      const context = response.plan_context;
      context.completion!.answer_segments.push(
        { kind: "connective", text: " A patrol also circles it." },
        {
          kind: "graph_claim",
          claim_id: "tool-claim-test",
          text: "A patrol circles it.",
          target_kind: "relationship",
          target_id: "tool-relationship-test",
          graph_revision: "graph-revision-test",
          evidence_ref_ids: ["tool-evidence-test"],
        },
      );
      context.completion!.citation_map!.entries.push({
        claim_id: "tool-claim-test",
        target_kind: "relationship",
        target_id: "tool-relationship-test",
        graph_revision: "graph-revision-test",
        evidence_ref_ids: ["tool-evidence-test"],
        source_opened: false,
      });
      await resealPlanGraphContext(context);
      api.setCurrent(await historyV2("conversation-a", 5, [policyHistoryTurn(
        1, request.turn_id, request.message, "The gate is watched, and a patrol circles it.", context,
      )]));
      return response;
    });

    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Describe the gate patrol." } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText("Partially grounded in World Graph evidence; coverage was incomplete.")).toBeInTheDocument();
    const evidenceSummaries = screen.getAllByText("1 evidence reference");
    expect(evidenceSummaries).toHaveLength(2);
    for (const summary of evidenceSummaries) fireEvent.click(summary);
    expect(screen.getByText("evidence-internal-test")).toBeInTheDocument();
    expect(screen.getByText("tool-evidence-test")).toBeInTheDocument();
  });

  it("keeps pending, interrupted, and failed policy turns without inventing a completion", async () => {
    const turns: WorldAgentConversationHistoryTurnV2[] = [];
    for (const lifecycle of ["accepted", "interrupted", "failed"] as const) {
      const context = await planGraphContext("plan_only_graph_unused", { completion: false, execution: null });
      turns.push(policyHistoryTurn(
        turns.length + 1,
        `incomplete-${lifecycle}`,
        `Question ${lifecycle}`,
        null,
        context,
        lifecycle,
      ));
    }
    setupApi(await historyV2("conversation-a", 9, turns));

    render(conversationElement());

    expect(await screen.findByText("Question failed")).toBeInTheDocument();
    await waitForConversationReady();
    const failed = screen.getByText("Question failed").closest("article")!;
    fireEvent.click(failed.querySelector("details > summary")!);
    expect(within(failed).getByText("This World history turn failed; no final Graph-context completion was recorded.")).toBeInTheDocument();
    expect(within(failed).getByText("World history records this turn as failed. The execution disposition was not recorded. The saved turn is not automatically reposted; this view offers no retry.")).toBeInTheDocument();
    expect(within(failed).queryByText("No final Graph-context completion has been recorded for this turn yet.")).not.toBeInTheDocument();
    expect(screen.queryByText(/Graph context was available; no Graph claims/)).not.toBeInTheDocument();
  });

  it("rejects a v2 history citation that does not map to its validated graph claim", async () => {
    const context = await planGraphContext("graph_grounded");
    context.completion!.citation_map!.entries[0]!.target_id = "unsupported-claim-target";
    const turn = policyHistoryTurn(1, "bad-citation-turn", "Question", "Should not display", context);
    setupApi(await historyV2("conversation-a", 10, [turn]));

    render(conversationElement());

    expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
    expect(screen.getByText("Should not display")).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
  });

  it("accepts a valid receipt for a different historical Plan when that turn provenance matches", async () => {
    const context = await planGraphContext("graph_grounded");
    context.receipt.plan_basis.document_id = "older-plan-test";
    context.receipt.plan_basis.object_revision = 3;
    context.receipt.plan_basis.work_revision_id = "00000000-0000-4000-8000-000000000099";
    context.receipt.plan_basis.revision_n = 2;
    context.receipt.plan_basis.content_sha256 = "b".repeat(64);
    await resealPlanGraphContext(context);
    const turn = policyHistoryTurn(1, "older-plan-turn", "What did the north gate reveal?", "A watch patrol circles the gate.", context);
    setupApi(await historyV2("conversation-a", 11, [turn]));

    render(conversationElement());

    expect(await screen.findByText("A watch patrol circles the gate.")).toBeInTheDocument();
    expect(await screen.findByText("Grounded in World Graph evidence.")).toBeInTheDocument();
  });

  it.each(["accepted", "running", "failed", "interrupted"] as const)(
    "shows the exact frozen Plan context for %s history without a completed answer", async (status) => {
      const context = await planGraphContext("graph_grounded");
      context.completion = null;
      context.delivery_replay = true;
      context.source_open_targets = [];
      context.evidence_anchor_statuses = [];
      context.related_recap_context_statuses = [];
      context.execution = {
        schema: "dmb_agent_plan_world_graph_execution_projection_v1",
        claimability: "blocked_unknown_or_sent", authorization_state: "outcome_unknown", automatic_redispatch: false,
      };
      const turn = policyHistoryTurn(1, "unfinished-plan-turn", "Keep this saved question", "", context);
      turn.lifecycle_status = status;
      turn.assistant_text = null;
      setupApi(await historyV2("conversation-a", 12, [turn]));
      render(conversationElement());
      expect(await screen.findByText("Keep this saved question")).toBeInTheDocument();
      expect(screen.queryByText(/Reply details contained an invalid|invalid saved-message metadata/)).not.toBeInTheDocument();
      expect(screen.queryByText("Grounded in World Graph evidence.")).not.toBeInTheDocument();
    },
  );

  it("rejects a failed Plan history row carrying completed claims", async () => {
    const context = await planGraphContext("graph_grounded");
    context.delivery_replay = true;
    const turn = policyHistoryTurn(1, "invalid-failed-plan", "Must not appear", "", context);
    turn.lifecycle_status = "failed";
    setupApi(await historyV2("conversation-a", 12, [turn]));
    render(conversationElement());
    expect(await screen.findByText(/Reply details contained an invalid|invalid saved-message metadata/)).toBeInTheDocument();
    expect(screen.getByText("Must not appear")).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
  });

  it("rejects a completed Plan history row without its completed answer", async () => {
    const context = await planGraphContext("graph_grounded");
    context.completion = null;
    context.source_open_targets = [];
    context.evidence_anchor_statuses = [];
    context.related_recap_context_statuses = [];
    const turn = policyHistoryTurn(1, "invalid-completed-plan", "Must not appear", "", context);
    setupApi(await historyV2("conversation-a", 12, [turn]));
    render(conversationElement());
    expect(await screen.findByText(/Reply details contained an invalid|invalid saved-message metadata/)).toBeInTheDocument();
    expect(screen.getByText("Must not appear")).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
  });

  it("rejects internally valid history receipts for a foreign World or mismatched Plan revision", async () => {
    const foreignContext = await planGraphContext("graph_grounded");
    foreignContext.receipt.plan_basis.world_id = "foreign-world-test";
    foreignContext.receipt.graph_authority.managed_world_id = "foreign-world-test";
    await resealPlanGraphContext(foreignContext);
    setupApi(await historyV2("conversation-a", 12, [policyHistoryTurn(
      1, "foreign-world-turn", "Foreign?", "Must not display", foreignContext,
    )]));
    const foreignView = render(conversationElement());
    expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
    expect(screen.getByText("Must not display")).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
    foreignView.unmount();

    vi.restoreAllMocks();
    localStorage.clear();
    const wrongRevisionContext = await planGraphContext("graph_grounded");
    wrongRevisionContext.receipt.plan_basis.object_revision = 8;
    await resealPlanGraphContext(wrongRevisionContext);
    const wrongRevisionTurn = policyHistoryTurn(
      1, "wrong-plan-revision-turn", "Wrong revision?", "Must also not display", wrongRevisionContext,
    );
    wrongRevisionTurn.provenance.primary_work.revision = "7";
    wrongRevisionTurn.provenance.primary_work.object_revision = 7;
    setupApi(await historyV2("conversation-a", 13, [wrongRevisionTurn]));
    render(conversationElement());

    expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
    expect(screen.getByText("Must also not display")).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
  });

  it("rejects completed policy history without completion and in-progress history with final completion", async () => {
    const missingCompletion = await planGraphContext("plan_only_graph_unused", { completion: false });
    setupApi(await historyV2("conversation-a", 14, [policyHistoryTurn(
      1, "completed-without-completion", "Missing completion?", "Must not display", missingCompletion,
    )]));
    const missingView = render(conversationElement());
    expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
    expect(screen.getByText("Must not display")).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
    missingView.unmount();

    vi.restoreAllMocks();
    localStorage.clear();
    const finalCompletion = await planGraphContext("plan_only_graph_unused");
    setupApi(await historyV2("conversation-a", 15, [policyHistoryTurn(
      1, "running-with-completion", "Premature completion?", "Also must not display", finalCompletion, "running",
    )]));
    render(conversationElement());

    expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
    expect(screen.getByText("Also must not display")).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer sources")).not.toBeInTheDocument();
  });

  it("keeps a malformed policy response pending instead of accepting its prose", async () => {
    setupApi(history("conversation-a", 4, []));
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      const response = await policyResponse(request, "conversation-a", "Unsupported answer.");
      response.plan_context.completion!.citation_map!.entries[0]!.target_id = "unsupported-target";
      return response;
    });
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Ask for a grounded answer." } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/outcome of this Ask is uncertain/)).toBeInTheDocument();
    expect(screen.queryByText("Unsupported answer.")).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(pendingAskKeys()).toHaveLength(1);
  });

  it("rejects a completion citation map that is not one-to-one with graph claims", async () => {
    setupApi(history("conversation-a", 4, []));
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      const response = await policyResponse(request, "conversation-a", "Structurally unsupported answer.");
      response.plan_context.completion!.citation_map!.entries = [];
      return response;
    });
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Ask with a malformed map." } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/outcome (?:is uncertain|of this Ask is uncertain)/)).toBeInTheDocument();
    expect(screen.queryByText("Structurally unsupported answer.")).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(pendingAskKeys()).toHaveLength(1);
  });

  it("clears a definitive pre-dispatch failure from pending recovery", async () => {
    setupApi(history("conversation-a", 4, []));
    liveApi.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: false,
      status: 413,
      statusText: "Payload Too Large",
      text: async () => JSON.stringify({
        detail: {
          code: "provider_envelope_over_budget",
          message: "The selected model context cannot contain this request.",
          plan_context_failure: {
            schema: "dmb_plan_world_graph_context_failure_v1",
            status: "pre_dispatch_failed",
            failure_code: "provider_envelope_over_budget",
            provider_dispatched: false,
            automatic_downgrade: false,
          },
        },
      }),
    } as Response);
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Check the north gate." } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/server confirmed provider dispatch did not begin/)).toBeInTheDocument();
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Check the north gate.");
    expect(screen.getByText(/provider_envelope_over_budget/)).toBeInTheDocument();
    expect(screen.getByText(/no answer was saved/)).toBeInTheDocument();
    expect(screen.queryByText(/outcome of this Ask is uncertain/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();
    const turnCall = fetchSpy.mock.calls.find(([url]) => String(url) === "/api/live/agent/turn");
    expect(turnCall).toBeDefined();
    expect(JSON.parse(String(turnCall?.[1]?.body))).toHaveProperty(
      "plan_context_policy",
      { schema: "dmb_plan_context_policy_v2", policy: "auto_plan_world", graph_source: "reviewed_native_graph" },
    );
    expect(pendingAskKeys()).toEqual([]);
    expect(screen.queryByRole("region", { name: "Pending Ask recovery" })).not.toBeInTheDocument();
    expect(fetchSpy.mock.calls.filter(([url]) => String(url) === "/api/live/agent/turn")).toHaveLength(1);
    const dispatchCalls = fetchSpy.mock.calls
      .map(([url, init]) => [String(url), init?.method ?? "GET"])
      .filter(([url]) => url === "/api/live/agent/turn" || url === "/api/live/agent/readiness?surface=plan&world_graph=true");
    expect(dispatchCalls).toEqual([
      ["/api/live/agent/readiness?surface=plan&world_graph=true", "GET"],
      ["/api/live/agent/turn", "POST"],
    ]);
  });

  it("allows a fresh Graph Ask after clearing a definitive pre-dispatch failure", async () => {
    const api = setupApi(history("conversation-a", 4, []));
    const failure = new liveApi.LiveApiError("The selected model context cannot contain this request.", 413, {
      code: "provider_envelope_over_budget",
      planContextFailure: {
        schema: "dmb_plan_world_graph_context_failure_v1",
        status: "pre_dispatch_failed",
        failure_code: "provider_envelope_over_budget",
        provider_dispatched: false,
        automatic_downgrade: false,
      },
    });
    const requests: WorldPlanAgentTurnRequestV1[] = [];
    const answer = "The fresh Graph Ask was answered.";
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      requests.push(request);
      if (requests.length === 1) throw failure;
      const response = await policyResponse(request, "conversation-a", answer);
      const completedTurn = {
        ...historyTurnForAsk(request, answer),
        plan_context: response.plan_context,
      };
      api.setCurrent(await historyV2("conversation-a", 4, [completedTurn]));
      return response;
    });
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "Ask once before fixing the budget." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/no answer was saved/)).toBeInTheDocument();
    expect(pendingAskKeys()).toEqual([]);
    expect(postAsk).toHaveBeenCalledTimes(1);
    await waitForConversationReady();

    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "Ask again after fixing the request budget." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(answer)).toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(2);
    expect(requests[1]!.turn_id).not.toBe(requests[0]!.turn_id);
    expect(pendingAskKeys()).toEqual([]);
  });

  it("does not repost an uncertain Graph-context Ask from browser recovery", async () => {
    const api = setupApi(history("00000000-0000-4000-8000-000000000225", 4, []));
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockRejectedValue(new Error("connection reset after dispatch"));
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Check the north gate." } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/outcome of this Ask is uncertain/)).toBeInTheDocument();
    api.getMessages.mockClear();
    fireEvent.click(await screen.findByRole("button", { name: "Refresh World history" }));
    await waitFor(() => expect(api.getMessages).toHaveBeenCalled());
    expect(await screen.findByText(/Saved Asks stay in browser storage/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(pendingAskKeys()).toHaveLength(1);
  });

  it("keeps Hermes initialization 503 unresolved without a dispatch receipt", async () => {
    setupApi(history("conversation-a", 4, []));
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockRejectedValue(
      new liveApi.LiveApiError("Hermes runtime initialization failed.", 503, {
        code: "hermes_agent_init_error",
      }),
    );
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "Ask about the northern gate." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/outcome of this Ask is uncertain/)).toBeInTheDocument();
    expect(screen.getByText(/Hermes runtime initialization failed\./)).toBeInTheDocument();
    expect(screen.queryByText(/provider dispatch did not begin/)).not.toBeInTheDocument();
    expect(screen.queryByText(/no answer was saved/)).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(pendingAskKeys()).toHaveLength(1);
  });

  it.each([
    {
      label: "provider dispatch is reported",
      status: 503,
      code: "provider_outcome_unknown",
      failureCode: "provider_outcome_unknown",
      providerDispatched: true,
      extraFailureField: false,
    },
    {
      label: "the failure code is unrecognized",
      status: 413,
      code: "unknown_pre_dispatch_failure",
      failureCode: "unknown_pre_dispatch_failure",
      providerDispatched: false,
      extraFailureField: false,
    },
    {
      label: "the response and failure codes contradict each other",
      status: 413,
      code: "provider_envelope_over_budget",
      failureCode: "native_binding_invalid",
      providerDispatched: false,
      extraFailureField: false,
    },
    {
      label: "the HTTP status contradicts the failure code",
      status: 413,
      code: "native_binding_invalid",
      failureCode: "native_binding_invalid",
      providerDispatched: false,
      extraFailureField: false,
    },
    {
      label: "the top-level response code is missing",
      status: 413,
      code: null,
      failureCode: "provider_envelope_over_budget",
      providerDispatched: false,
      extraFailureField: false,
    },
    {
      label: "the failure contains unrecognized fields",
      status: 413,
      code: "provider_envelope_over_budget",
      failureCode: "provider_envelope_over_budget",
      providerDispatched: false,
      extraFailureField: true,
    },
  ] as const)("keeps a Graph Ask pending when $label", async ({
    status,
    code,
    failureCode,
    providerDispatched,
    extraFailureField,
  }) => {
    setupApi(history("conversation-a", 4, []));
    liveApi.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: false,
      status,
      statusText: "Injected failure",
      text: async () => JSON.stringify({
        detail: {
          ...(code === null ? {} : { code }),
          message: `The injected failure is ${code}.`,
          plan_context_failure: {
            schema: "dmb_plan_world_graph_context_failure_v1",
            status: "pre_dispatch_failed",
            failure_code: failureCode,
            provider_dispatched: providerDispatched,
            automatic_downgrade: false,
            ...(extraFailureField ? { retryable: true } : {}),
          },
        },
      }),
    } as Response);
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Check the north gate." } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/outcome of this Ask is uncertain/)).toBeInTheDocument();
    expect(screen.queryByText(/server confirmed provider dispatch did not begin/)).not.toBeInTheDocument();
    expect(pendingAskKeys()).toHaveLength(1);
    expect(fetchSpy.mock.calls.filter(([url]) => String(url) === "/api/live/agent/turn")).toHaveLength(1);
    const dispatchCalls = fetchSpy.mock.calls
      .map(([url, init]) => [String(url), init?.method ?? "GET"])
      .filter(([url]) => url === "/api/live/agent/turn" || url === "/api/live/agent/readiness?surface=plan&world_graph=true");
    expect(dispatchCalls).toEqual([
      ["/api/live/agent/readiness?surface=plan&world_graph=true", "GET"],
      ["/api/live/agent/turn", "POST"],
    ]);
  });

  it("keeps verified messages and typing focus during a pending history check without reposting", async () => {
    const saved = history("conversation-a", 4, [makeTurn(1, "saved-turn", "Earlier question", "Verified existing reply")]);
    const api = setupApi(saved);
    const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockRejectedValue(new Error("connection lost"));
    const mounted = render(conversationElement());
    await screen.findByText("Verified existing reply");
    ensureWorldGraphAskEnabled();
    const textarea = screen.getByLabelText("Message DungeonBuddy");
    fireEvent.change(textarea, { target: { value: "Check the north gate" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await screen.findByText(/outcome of this Ask is uncertain/);
    fireEvent.change(textarea, { target: { value: "Keep this newer draft" } });
    textarea.focus();
    const existingReply = screen.getByText("Verified existing reply");
    let release!: (value: WorldAgentConversationHistoryResponse) => void;
    api.getMessages.mockReturnValueOnce(new Promise((resolve) => { release = value => resolve(api.messages(value)); }));
    const reads = api.getMessages.mock.calls.length;
    fireEvent(window, new Event("online"));
    await waitFor(() => expect(api.getMessages.mock.calls.length).toBeGreaterThan(reads));
    expect(screen.getByText("Verified existing reply")).toBe(existingReply);
    expect(screen.queryByText("Loading conversation…")).not.toBeInTheDocument();
    expect(textarea).toBeEnabled();
    expect(textarea).toHaveFocus();
    expect(textarea).toHaveValue("Keep this newer draft");
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    await act(async () => release(saved));
    expect(screen.getByText("Verified existing reply")).toBe(existingReply);
    expect(textarea).toHaveFocus();
    expect(post).toHaveBeenCalledTimes(1);
    mounted.unmount();
  });

  it("automatically reconciles a lost Graph Ask without reposting or showing an empty transcript", async () => {
    const { api, mounted, postAsk, request } = await leavePendingGraphAsk({ kind: "scene", id: "scene:opening" });
    expect(screen.queryByText(/No messages yet/i)).not.toBeInTheDocument();
    const context = await planGraphContext("graph_grounded", { request, execution: null });
    const correlationKey = await expectedHistoryCorrelationKey(worldId, request.turn_id);
    const completed = withPersistedCorrelation(policyHistoryTurn(
      1, request.turn_id, request.message, "The western gate is watched.", context, "completed", request,
    ), correlationKey, "00000000-0000-4000-8000-000000000091");
    api.setCurrent(await historyV3("conversation-a", 10, [completed]));
    await waitFor(() => expect(pendingAskKeys()).toEqual([]), { timeout: 5000 });
    expect(await screen.findAllByText("The western gate is watched.")).not.toHaveLength(0);
    expect(screen.queryByText(/outcome of this Ask is uncertain/)).not.toBeInTheDocument();
    expect(screen.queryByRole("article", { name: "Submitted message" })).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
    const readCount = api.getMessages.mock.calls.length;
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 1200)); });
    expect(api.getMessages).toHaveBeenCalledTimes(readCount);
    mounted.unmount();
  }, 10000);

  it("checks an unresolved Graph Ask again on reconnect without changing its saved request", async () => {
    const { api, mounted, postAsk } = await leavePendingGraphAsk({ kind: "scene", id: "scene:opening" });
    const key = pendingAskKeys()[0]!;
    const saved = localStorage.getItem(key);
    const readCount = api.getMessages.mock.calls.length;
    fireEvent(window, new Event("online"));
    await waitFor(() => expect(api.getMessages.mock.calls.length).toBeGreaterThan(readCount));
    expect(localStorage.getItem(key)).toBe(saved);
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(screen.queryByText(/No messages yet/i)).not.toBeInTheDocument();
    mounted.unmount();
  });

  it.each([true, false])("correlates running history with a different durable turn ID, matching request key: %s", async (matchingKey) => {
    const { api, mounted, postAsk, request } = await leavePendingGraphAsk({ kind: "scene", id: "scene:opening" });
    const context = await planGraphContext("graph_grounded", { request, execution: {
      schema: "dmb_agent_plan_world_graph_execution_projection_v1", claimability: "blocked_unknown_or_sent",
      authorization_state: "response_received", automatic_redispatch: false,
    } });
    context.completion = null;
    const correlationKey = await expectedHistoryCorrelationKey(worldId, request.turn_id);
    const running = withPersistedCorrelation(policyHistoryTurn(
      1, request.turn_id, request.message, null, context, "running", request,
    ), matchingKey ? correlationKey : "00000000-0000-4000-8000-000000000092", "00000000-0000-4000-8000-000000000091");
    api.setCurrent(await historyV3("conversation-a", 10, [running]));
    fireEvent(window, new Event("online"));
    await screen.findByText(/Turn 1 · running/);
    if (matchingKey) {
      await waitFor(() => expect(screen.queryByRole("article", { name: "Submitted message" })).not.toBeInTheDocument());
    } else {
      expect(screen.getByRole("article", { name: "Submitted message" })).toHaveTextContent(request.message);
    }
    expect(screen.getByRole("region", { name: "World conversation transcript" })).toHaveTextContent(request.message);
    expect(pendingAskKeys()).toHaveLength(1);
    expect(postAsk).toHaveBeenCalledTimes(1);
    mounted.unmount();
  });

  it.each(["ready", "stale-revision", "foreign-document", "busy-host", "missing-host", "ordinary-idea"])("offers a typed image seed only to its ready Plan host (%s)", async (scenario) => {
    const prompt = "A broken boardwalk above dark water. No town or tower.";
    const context = await planGraphContext("plan_only_insufficient_evidence", { execution: null });
    context.completion!.answer_segments = [{ kind: "proposal", label: scenario === "ordinary-idea" ? "invented_idea" : "image_prompt", text: prompt }];
    const turn = policyHistoryTurn(1, "image-turn", "Make an image prompt", prompt, context);
    setupApi(await historyV2("conversation-a", 4, [turn]));
    const open = vi.fn(() => true);
    harness.agent.setPaneOpen = vi.fn();
    if (scenario === "foreign-document") {
      harness.agent.scope.campaignId = `world-plan-agent:world:${encodeURIComponent(worldId)}:document:another-plan`;
      harness.agent.activeThread.campaignId = harness.agent.scope.campaignId;
      harness.agent.scope.documentId = "another-plan";
      harness.agent.activeThread.documentId = "another-plan";
    }
    await mountComponent(scenario === "stale-revision" ? 8 : 7, null, null, false, {
      documentId: scenario === "foreign-document" ? "another-plan" : documentId,
      imagePromptHost: scenario === "missing-host" ? undefined : { open, unavailableReason: scenario === "busy-host" ? "Studio already open" : null },
    });
    await screen.findAllByText(prompt);
    expect(open).not.toHaveBeenCalled();
    if (scenario === "ordinary-idea") {
      expect(screen.queryByRole("button", { name: "Open Image Studio" })).not.toBeInTheDocument();
      return;
    }
    const action = screen.getByRole("button", { name: "Open Image Studio" });
    if (scenario === "ready") {
      expect(action).toBeEnabled();
      fireEvent.click(action);
      expect(open).toHaveBeenCalledExactlyOnceWith(prompt);
      expect(harness.agent.setPaneOpen).toHaveBeenCalledWith(false);
    } else {
      expect(action).toBeDisabled();
      fireEvent.click(action);
      expect(open).not.toHaveBeenCalled();
      expect(harness.agent.setPaneOpen).not.toHaveBeenCalled();
    }
  });

  it.each(["correlated", "unrelated", "durable-id-only"])("settles a shared pending Plan lock only for correlated completed history (%s)", async (correlation) => {
    const matchingKey = correlation === "correlated";
    const api = setupApi(history("conversation-a", 10, []));
    let request!: WorldPlanAgentTurnRequestV1;
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (value) => {
      request = value;
      throw new Error("connection reset after dispatch");
    });
    render(<WorldAgentConversationProvider worldId={worldId}>
      {conversationElement()}
    </WorldAgentConversationProvider>);
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Who watches the western gate?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await screen.findByText(/outcome of this Ask is uncertain/);
    expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled();
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "A newer unsent question" } });
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    const context = await planGraphContext("graph_grounded", { request, execution: null });
    const completed = withPersistedCorrelation(policyHistoryTurn(
      1, request.turn_id, request.message, "The western gate is watched.", context, "completed", request,
    ), await expectedHistoryCorrelationKey(worldId, matchingKey ? request.turn_id : "another-request"),
    "00000000-0000-4000-8000-000000000091");
    expect(completed.turn_id).not.toBe(request.turn_id);
    if (correlation === "durable-id-only") completed.turn_id = request.turn_id;
    api.setCurrent(await historyV3("conversation-a", 10, [completed]));
    fireEvent.click(screen.getByRole("button", { name: "Refresh World history" }));
    await screen.findAllByText("The western gate is watched.");
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("A newer unsent question");
    if (matchingKey) {
      await waitFor(() => expect(pendingAskKeys()).toEqual([]));
      await waitFor(() => expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled());
      fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "What happens next?" } });
      await waitFor(() => expect(screen.getByRole("button", { name: "Send message" })).toBeEnabled());
    } else {
      expect(pendingAskKeys()).toHaveLength(1);
      expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled();
      expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    }
    expect(postAsk).toHaveBeenCalledTimes(1);
  });

  it.each(["ordinary", "startup-navigation", "other-entry-envelope", "clock-unavailable"] as const)(
    "reconciles a lost Graph Ask from exact history after remount with %s", async (scenario) => {
    vi.stubGlobal("navigation", {currentEntry:{key:"same-entry"}});
    const cardA = { kind: "scene" as const, id: "scene:opening" };
    const cardB = { kind: "scene" as const, id: "scene:ending" };
    const { api, mounted, postAsk, request } = await leavePendingGraphAsk(cardA, history("conversation-a", 10, []), 3);
    const storageKey = pendingAskKeys()[0]!;
    const originalEnvelope = localStorage.getItem(storageKey);
    mounted.unmount();
    const pending = JSON.parse(originalEnvelope!);
    expect(pending.replySend).toEqual(["same-entry", performance.timeOrigin, expect.any(Number)]);
    pending.replySend = ["same-entry", performance.timeOrigin - 1000, 10];
    localStorage.setItem(storageKey, JSON.stringify(pending));
    const otherId = "d8ba9e68-a8fc-4821-8ce0-51e675afa6a2";
    const otherKey = storageKey.replace(request.turn_id, otherId);
    if (scenario === "other-entry-envelope") {
      localStorage.setItem(otherKey, JSON.stringify({...pending,
        replySend: ["other-entry", performance.timeOrigin - 1500, 10],
        request: {...pending.request, turn_id: otherId, message:"Other pending Ask"},
      }));
    }
    vi.stubGlobal("navigation", {
      currentEntry:{key:scenario === "startup-navigation" ? "new-entry" : "same-entry"},
      activation:{navigationType:"reload", entry:{key:"same-entry"}},
    });
    const navigation = vi.spyOn(performance, "getEntriesByType").mockReturnValue([
      {type:"reload"} as PerformanceNavigationTiming,
    ]);
    if (scenario === "clock-unavailable") navigation.mockImplementation(() => { throw new Error("Timing API unavailable"); });
    const resume = vi.spyOn(BrowserReplyTiming, "resume");
    try {
      const context = await planGraphContext("graph_grounded", { request, execution: null });
      const answer = "The western gate is watched.";
      const correlationKey = await expectedHistoryCorrelationKey(worldId, request.turn_id);
      const completedTurn = withPersistedCorrelation(policyHistoryTurn(
        1, request.turn_id, request.message, answer, context, "completed", request,
      ), correlationKey, "00000000-0000-4000-8000-000000000091");
      expect(completedTurn.turn_id).not.toBe(request.turn_id);
      expect(completedTurn.plan_context.receipt.plan_basis).toMatchObject({ object_revision: 7, revision_n: 3 });
      api.setCurrent(await historyV3("conversation-a", 10, [completedTurn]));

      render(conversationElement({ playableTarget: cardB, selectionGeneration: 1 }));

      await waitFor(() => expect(screen.getAllByText(answer)).toHaveLength(2));
      expect(await screen.findByText("Grounded in World Graph evidence.")).toBeInTheDocument();
      expect(screen.getByRole("group", { name: "Question focus" })).toHaveTextContent("Focus: ending");
      const transcript = screen.getByRole("region", { name: "World conversation transcript" });
      const answerTurn = transcript.querySelector("article");
      expect(answerTurn).toHaveTextContent(cardA.id);
      expect(answerTurn).not.toHaveTextContent(cardB.id);
      await waitFor(() => expect(localStorage.getItem(storageKey)).toBeNull());
      expect(pendingAskKeys()).toEqual(scenario === "other-entry-envelope" ? [otherKey] : []);
      expect(JSON.parse(originalEnvelope ?? "{}").request.playable_target.id).toBe(cardA.id);
      expect(postAsk).toHaveBeenCalledTimes(1);
      const timing = resume.mock.results.find(row => row.type === "return" && row.value?.recovered)?.value;
      if (scenario !== "clock-unavailable") {
        expect(timing?.turnId).toBe(request.turn_id);
        await waitFor(() => expect(timing?.elapsedFromSend()?.find(row => row.phase === "saved-reply-render")
          ?.elapsedMs).toBeGreaterThan(990));
        expect(timing?.historyDelivery()?.saved?.source).toBe("active-messages");
      } else {
        expect(resume).toHaveReturnedWith(null);
        expect(timing).toBeUndefined();
      }
    } finally {
      navigation.mockRestore();
      resume.mockRestore();
      vi.unstubAllGlobals();
    }
  });

  it("reconciles the first Ask when its completed turn opened the World conversation", async () => {
    const cardA = { kind: "scene" as const, id: "scene:opening" };
    const { api, mounted, postAsk, request } = await leavePendingGraphAsk(cardA, history(null, 0, []), 3);
    const storageKey = pendingAskKeys()[0]!;
    expect(JSON.parse(localStorage.getItem(storageKey) ?? "{}").origin).toMatchObject({
      pointerRevision: 0,
      conversationId: null,
    });
    mounted.unmount();

    const context = await planGraphContext("graph_grounded", { request, execution: null });
    const answer = "The western gate is watched.";
    const correlationKey = await expectedHistoryCorrelationKey(worldId, request.turn_id);
    const completedTurn = withPersistedCorrelation(policyHistoryTurn(
      1, request.turn_id, request.message, answer, context, "completed", request,
    ), correlationKey, "00000000-0000-4000-8000-000000000092");
    api.setCurrent(await historyV3("first-conversation", 1, [completedTurn]));

    render(conversationElement({ playableTarget: cardA, selectionGeneration: 1 }));

    await waitFor(() => expect(screen.getAllByText(answer)).toHaveLength(2));
    await waitFor(() => expect(pendingAskKeys()).toEqual([]));
    expect(screen.queryByRole("region", { name: "Pending Ask recovery" })).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
  });

  it("classifies an exact v3 failed turn while preserving the failed and unmatched local Ask records", async () => {
    const playableTarget = { kind: "scene" as const, id: "scene:opening" };
    const clientTurnId = "55e38574-2d69-429e-9f91-e593e96b7830";
    const durableTurnId = "ce97be5a-18b5-4fb5-a820-8161716fe516";
    const { api, mounted, postAsk, request } = await leavePendingGraphAsk(
      playableTarget,
      history("conversation-a", 10, []),
      1,
      { clientThreadId: "2d7c2e17-5525-43a8-824c-adc54d4b0470", turnId: clientTurnId },
    );
    expect(request.turn_id).toBe(clientTurnId);
    const failedStorageKey = pendingAskKeys()[0]!;
    const failedBytes = localStorage.getItem(failedStorageKey)!;
    const failedEnvelope = JSON.parse(failedBytes);
    const unknownIds = [
      "9e316000-0000-4000-8000-000000000001",
      "5f700000-0000-4000-8000-000000000002",
      "b1f59500-0000-4000-8000-000000000003",
    ];
    const unknownRecords = unknownIds.map((turnId, index) => {
      const envelope = {
        ...failedEnvelope,
        request: {
          ...failedEnvelope.request,
          client_thread_id: `2d7c2e17-5525-43a8-824c-adc54d4b000${index + 1}`,
          turn_id: turnId,
          message: `Unmatched saved question ${index + 1}`,
        },
      };
      const origin = envelope.origin;
      const basis = [origin.objectRevision, origin.workRevisionId, origin.revisionN, origin.contentSha256, turnId].join("|");
      const storageKey = `dmb:world-plan-pending-ask:v1:${encodeURIComponent(worldId)}:${encodeURIComponent(documentId)}:${encodeURIComponent(basis)}`;
      const serialized = JSON.stringify(envelope);
      localStorage.setItem(storageKey, serialized);
      return { storageKey, serialized, turnId };
    });
    mounted.unmount();

    const failedTurn = await failedV3HistoryTurn(request, { durableTurnId });
    expect(failedTurn.turn_id).toBe(durableTurnId);
    api.setCurrent(await historyV3("conversation-a", 10, [failedTurn]));
    render(conversationElement({ playableTarget, editBridge: {} }));

    expect(await screen.findByText("Buddy couldn’t finish this reply. Your Plan was not changed.")).toBeInTheDocument();
    await waitForConversationReady();
    openLatestTurnDetails();
    const graphRecovery = await screen.findByRole("region", { name: "World Graph evidence and recovery" });
    await waitFor(() => expect(graphRecovery).toHaveTextContent("Exact V3 World history records this turn as failed."));
    expect(graphRecovery).toHaveTextContent("This World history turn failed; no final Graph-context completion was recorded.");
    expect(graphRecovery).toHaveTextContent("The provider returned a response; no final Graph-context completion was recorded.");
    expect(graphRecovery).toHaveTextContent("The saved turn is not automatically reposted; this view offers no retry.");
    expect(graphRecovery).not.toHaveTextContent("No final Graph-context completion has been recorded for this turn yet.");
    expect(graphRecovery).not.toHaveTextContent("Refresh World history before taking another action");
    expect(graphRecovery).not.toHaveTextContent("This saved turn will not be automatically reposted");
    expect(screen.getByText("This World history turn failed; no final Graph-context completion was recorded.")).toBeInTheDocument();
    expect(screen.queryByText(/awaiting exact completed history match/)).not.toBeInTheDocument();
    const failedSummary = screen.getByText(`Graph Ask · ${clientTurnId} · failure confirmed`);
    fireEvent.click(failedSummary);
    expect(screen.getByText("Status · terminal failure confirmed in saved World history")).toBeInTheDocument();
    for (const record of unknownRecords) fireEvent.click(screen.getByText(`Graph Ask · ${record.turnId}`));
    expect(screen.getAllByText("Status · outcome not confirmed in saved World history")).toHaveLength(3);

    fireEvent.click(screen.getByText(/Needs attention/));
    const pending = screen.getByRole("region", { name: "Saved Ask recovery records" });
    expect(pending).toHaveTextContent("Ask recovery · 3 outcomes unconfirmed · 1 recorded failure · 4 saved");
    expect(pending).toHaveTextContent("3 Ask outcomes remain unconfirmed in saved World history; 1 failed turn is already recorded. All 4 Ask records remain saved. Refresh never reposts them.");
    const body = screen.getByRole("region", { name: "Saved World Plan conversation" })
      .querySelector(".world-plan-agent-conversation__body");
    const composer = screen.getByRole("region", { name: "Conversation composer" });
    expect(body).not.toContainElement(composer);
    expect(composer).toContainElement(screen.getByLabelText("Message DungeonBuddy"));
    expect(composer).toContainElement(screen.getByRole("textbox", { name: "Message DungeonBuddy" }));
    expect(within(composer).queryByRole("radio")).not.toBeInTheDocument();
    expect(localStorage.getItem(failedStorageKey)).toBe(failedBytes);
    for (const record of unknownRecords) expect(localStorage.getItem(record.storageKey)).toBe(record.serialized);
    expect(pendingAskKeys()).toHaveLength(4);
    expect(postAsk).toHaveBeenCalledTimes(1);

    const historyCallCount = api.historyCalls.length;
    await openRecoveryDetails();
    fireEvent.click(screen.getByRole("button", { name: "Refresh World history" }));
    await waitFor(() => expect(api.historyCalls.length).toBeGreaterThan(historyCallCount));
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(localStorage.getItem(failedStorageKey)).toBe(failedBytes);
    for (const record of unknownRecords) expect(localStorage.getItem(record.storageKey)).toBe(record.serialized);
    expect(pendingAskKeys()).toHaveLength(4);
  });

  it("shows a recorded World-history failure after switching Plans without a local envelope", async () => {
    const otherPlanId = "62a91472";
    const playableTarget = { kind: "scene" as const, id: "scene:opening" };
    const { api, mounted, postAsk, request } = await leavePendingGraphAsk(playableTarget);
    const failedStorageKey = pendingAskKeys()[0]!;
    const failedBytes = localStorage.getItem(failedStorageKey)!;
    expect(JSON.parse(failedBytes).origin.documentId).toBe(documentId);
    mounted.unmount();

    const failedTurn = await failedV3HistoryTurn(request);
    api.setCurrent(await historyV3("conversation-a", 10, [failedTurn]));
    api.setPlanBasis(committedRevision(otherPlanId));
    harness.agent.scope = {
      campaignId: `world-plan-agent:world:${encodeURIComponent(worldId)}:document:${encodeURIComponent(otherPlanId)}`,
      surfaceId: "plan",
      sessionNumber: null,
      documentId: otherPlanId,
    };
    harness.agent.activeThread = null;

    render(conversationElement({ documentId: otherPlanId }));

    expect(await screen.findByText("Buddy couldn’t finish this reply. Your Plan was not changed.")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Trace"));
    const graphRecovery = await screen.findByRole("region", { name: "World Graph evidence and recovery" });
    expect(graphRecovery).toHaveTextContent("World history records this turn as failed.");
    expect(graphRecovery).toHaveTextContent("World history records this turn as failed.");
    expect(graphRecovery).not.toHaveTextContent("Exact V3 World history records this turn as failed.");
    expect(graphRecovery).toHaveTextContent("This World history turn failed; no final Graph-context completion was recorded.");
    expect(graphRecovery).toHaveTextContent("The provider returned a response; no final Graph-context completion was recorded.");
    expect(graphRecovery).toHaveTextContent("The saved turn is not automatically reposted; this view offers no retry.");
    expect(graphRecovery).not.toHaveTextContent("No final Graph-context completion has been recorded for this turn yet.");
    expect(graphRecovery).not.toHaveTextContent("Refresh World history before taking another action");
    expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();
    expect(localStorage.getItem(failedStorageKey)).toBe(failedBytes);
    expect(Object.keys(localStorage).some((key) => key.startsWith(
      `dmb:world-plan-pending-ask:v1:${encodeURIComponent(worldId)}:${encodeURIComponent(otherPlanId)}:`,
    ))).toBe(false);
    expect(postAsk).toHaveBeenCalledTimes(1);
  });

  it("preserves the explicit-new-attempt disposition alongside an exact failed V3 turn", async () => {
    const playableTarget = { kind: "scene" as const, id: "scene:opening" };
    const { api, mounted, postAsk, request } = await leavePendingGraphAsk(playableTarget);
    const storageKey = pendingAskKeys()[0]!;
    const originalBytes = localStorage.getItem(storageKey);
    mounted.unmount();

    const failedTurn = await failedV3HistoryTurn(request, {
      execution: {
        schema: "dmb_agent_plan_world_graph_execution_projection_v1",
        claimability: "explicit_new_attempt_required",
        authorization_state: "known_not_sent",
        automatic_redispatch: false,
      },
    });
    api.setCurrent(await historyV3("conversation-a", 10, [failedTurn]));
    render(conversationElement({ playableTarget, editBridge: {} }));

    expect(await screen.findByText("Buddy couldn’t finish this reply. Your Plan was not changed.")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Trace"));
    const graphRecovery = await screen.findByRole("region", { name: "World Graph evidence and recovery" });
    await waitFor(() => expect(graphRecovery).toHaveTextContent("Exact V3 World history records this turn as failed."));
    expect(graphRecovery).toHaveTextContent("Execution disposition requires a separate new Ask for any new attempt.");
    expect(graphRecovery).toHaveTextContent("The saved turn is not automatically reposted; this view offers no retry.");
    expect(graphRecovery).not.toHaveTextContent("Refresh World history before taking another action");
    expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();
    expect(screen.getByText(`Graph Ask · ${request.turn_id} · failure confirmed`)).toBeInTheDocument();
    expect(localStorage.getItem(storageKey)).toBe(originalBytes);
    expect(pendingAskKeys()).toEqual([storageKey]);
    expect(postAsk).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["none", "Execution disposition: provider dispatch did not begin.", false],
    ["known_not_sent", "Execution disposition: provider dispatch did not begin.", false],
    ["response_received", "Execution projection conflicts: claimability is safe to reclaim without dispatch while authorization state is provider response received.", true],
    ["sdk_entered", "Execution projection conflicts: claimability is safe to reclaim without dispatch while authorization state is provider call entered.", true],
  ] as const)("gates a safe-to-reclaim execution statement on %s authorization", async (authorizationState, expectedDisposition, isConflict) => {
    const playableTarget = { kind: "scene" as const, id: "scene:opening" };
    const { api, mounted, postAsk, request } = await leavePendingGraphAsk(playableTarget);
    const storageKey = pendingAskKeys()[0]!;
    const originalBytes = localStorage.getItem(storageKey);
    mounted.unmount();

    const failedTurn = await failedV3HistoryTurn(request, {
      execution: {
        schema: "dmb_agent_plan_world_graph_execution_projection_v1",
        claimability: "safe_to_reclaim_without_dispatch",
        authorization_state: authorizationState,
        automatic_redispatch: false,
      },
    });
    api.setCurrent(await historyV3("conversation-a", 10, [failedTurn]));
    render(conversationElement({ playableTarget, editBridge: {} }));

    expect(await screen.findByText(`Graph Ask · ${request.turn_id} · failure confirmed`)).toBeInTheDocument();
    openLatestTurnDetails();
    const graphRecovery = screen.getByRole("region", { name: "World Graph evidence and recovery" });
    expect(graphRecovery).toHaveTextContent(expectedDisposition);
    if (isConflict) expect(graphRecovery).not.toHaveTextContent("provider dispatch did not begin");
    await waitFor(() => expect(graphRecovery).toHaveTextContent("Exact V3 World history records this turn as failed."));
    expect(graphRecovery).toHaveTextContent("The saved turn is not automatically reposted; this view offers no retry.");
    expect(graphRecovery).not.toHaveTextContent("Refresh World history before taking another action");
    expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();
    expect(localStorage.getItem(storageKey)).toBe(originalBytes);
    expect(pendingAskKeys()).toEqual([storageKey]);
    expect(postAsk).toHaveBeenCalledTimes(1);

    const historyCallCount = api.historyCalls.length;
    expect(screen.queryByRole("button", { name: "Refresh World history" })).not.toBeInTheDocument();
    expect(api.historyCalls).toHaveLength(historyCallCount);
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(localStorage.getItem(storageKey)).toBe(originalBytes);
    expect(pendingAskKeys()).toEqual([storageKey]);
  });

  it.each([
    "ambiguous",
    "target-mismatch",
    "conversation-mismatch",
    "surface-mismatch",
    "plan-basis-mismatch",
    "receipt-digest-mismatch",
    "completed-without-completion",
    "legacy-v2",
  ] as const)("leaves a failed Ask unclassified when history is %s", async (historyCase) => {
    const playableTarget = { kind: "scene" as const, id: "scene:opening" };
    const { api, mounted, postAsk, request } = await leavePendingGraphAsk(playableTarget);
    const storageKey = pendingAskKeys()[0]!;
    const originalBytes = localStorage.getItem(storageKey);
    mounted.unmount();

    let rowRequest = request;
    if (historyCase === "target-mismatch") {
      rowRequest = { ...request, playable_target: { schema: "dmb_plan_playable_target_v1", kind: "scene", id: "scene:ending" } };
    } else if (historyCase === "surface-mismatch") {
      rowRequest = { ...request, surface: { surface_id: "build", instance_id: "build-instance" } };
    } else if (historyCase === "plan-basis-mismatch") {
      rowRequest = {
        ...request,
        primary_work: {
          ...request.primary_work,
          expected_revision_n: request.primary_work.expected_revision_n + 1,
          expected_content_sha256: "b".repeat(64),
        },
      };
    }

    if (historyCase === "legacy-v2") {
      const context = await planGraphContext("plan_only_graph_unused", {
        request: rowRequest,
        completion: false,
        execution: {
          schema: "dmb_agent_plan_world_graph_execution_projection_v1",
          claimability: "blocked_unknown_or_sent",
          authorization_state: "response_received",
          automatic_redispatch: false,
        },
      });
      api.setCurrent(await historyV2("conversation-a", 10, [policyHistoryTurn(
        1, request.turn_id, request.message, null, context, "failed", rowRequest,
      )]));
    } else {
      const failedTurn = await failedV3HistoryTurn(request, {
        rowRequest,
        durableTurnId: "ce97be5a-18b5-4fb5-a820-8161716fe517",
        execution: historyCase === "completed-without-completion" ? {
          schema: "dmb_agent_plan_world_graph_execution_projection_v1",
          claimability: "completed",
          authorization_state: "response_received",
          automatic_redispatch: false,
        } : undefined,
      });
      if (historyCase === "receipt-digest-mismatch") {
        failedTurn.plan_context.receipt.context_receipt_sha256 = "f".repeat(64);
      }
      if (historyCase === "ambiguous") {
        const duplicate = { ...failedTurn, sequence: 2, turn_id: "ce97be5a-18b5-4fb5-a820-8161716fe518" };
        api.setCurrent(await historyV3("conversation-a", 10, [failedTurn, duplicate]));
      } else {
        const conversationId = historyCase === "conversation-mismatch" ? "conversation-b" : "conversation-a";
        const pointerRevision = historyCase === "conversation-mismatch" ? 11 : 10;
        api.setCurrent(await historyV3(conversationId, pointerRevision, [failedTurn]));
      }
    }

    render(conversationElement({ playableTarget, editBridge: {} }));
    expect(await screen.findByText("Needs attention · 1 outcome unconfirmed")).toBeInTheDocument();
    fireEvent.click(screen.getByText(/Needs attention/));
    if (historyCase !== "receipt-digest-mismatch") {
      openLatestTurnDetails();
      const failedTurnArticle = screen.getByRole("region", { name: "World conversation transcript" })
        .querySelector("article[data-sequence]");
      const graphRecovery = failedTurnArticle
        ? within(failedTurnArticle).queryByRole("region", { name: "World Graph evidence and recovery" })
        : null;
      if (graphRecovery) {
        expect(graphRecovery).not.toHaveTextContent("Exact V3 World history records this turn as failed.");
        expect(graphRecovery).toHaveTextContent("This World history turn failed; no final Graph-context completion was recorded.");
        expect(graphRecovery).toHaveTextContent("World history records this turn as failed.");
        expect(graphRecovery).not.toHaveTextContent("Refresh World history before taking another action");
        if (historyCase === "completed-without-completion") {
          expect(graphRecovery).toHaveTextContent("Execution projection conflicts: claimability is completed while authorization state is provider response received.");
        }
      }
    }
    expect(screen.queryByText(`Graph Ask · ${request.turn_id} · failure confirmed`)).not.toBeInTheDocument();
    fireEvent.click(screen.getByText(/Needs attention/));
    fireEvent.click(screen.getByText(`Graph Ask · ${request.turn_id}`));
    expect(screen.getByText("Status · outcome not confirmed in saved World history")).toBeInTheDocument();
    expect(localStorage.getItem(storageKey)).toBe(originalBytes);
    expect(pendingAskKeys()).toEqual([storageKey]);
    expect(postAsk).toHaveBeenCalledTimes(1);
  });

  it("refreshes World history without reposting or clearing an unmatched Graph Ask", async () => {
    const playableTarget = { kind: "scene" as const, id: "scene:opening" };
    const { api, mounted, postAsk } = await leavePendingGraphAsk(playableTarget);
    mounted.rerender(conversationElement({ playableTarget, selectionGeneration: 0, editBridge: {} }));
    const beforeRefresh = api.historyCalls.length;

    fireEvent.click(screen.getByRole("button", { name: "Refresh World history" }));

    await waitFor(() => expect(api.historyCalls.length).toBeGreaterThan(beforeRefresh));
    expect(api.historyCalls.at(-1)).toMatchObject({ limit: 50 });
    expect(api.getHistory).not.toHaveBeenCalled();
    expect(pendingAskKeys()).toHaveLength(1);
    expect(postAsk).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByText(/Needs attention/));
    const conversation = screen.getByRole("region", { name: "Saved World Plan conversation" });
    const body = conversation.querySelector(".world-plan-agent-conversation__body");
    const transcript = screen.getByRole("region", { name: "World conversation transcript" });
    const recovery = screen.getByRole("region", { name: "Pending Ask recovery" });
    const composer = screen.getByRole("region", { name: "Conversation composer" });
    expect(recovery).toHaveTextContent("Pending recovery · 1");
    expect(body).not.toBeNull();
    expect(body).toContainElement(transcript);
    expect(body).toContainElement(recovery);
    expect(body).not.toContainElement(composer);
    expect(composer?.parentElement).toBe(conversation);
    expect(composer).toContainElement(screen.getByRole("textbox", { name: "Message DungeonBuddy" }));
    expect(within(composer).queryByRole("radio")).not.toBeInTheDocument();
  });

  it("does not heuristically clear a text-matching v2 history row without persisted correlation", async () => {
    const cardA = { kind: "scene" as const, id: "scene:opening" };
    const { api, mounted, postAsk, request } = await leavePendingGraphAsk(cardA);
    const storageKey = pendingAskKeys()[0]!;
    mounted.unmount();
    const context = await planGraphContext("graph_grounded", { request, execution: null });
    const answer = "The western gate is watched.";
    // This deliberately resembles the legacy heuristic fields, including a coincident turn UUID.
    const matchingTextOnlyRow = policyHistoryTurn(
      1, request.turn_id, request.message, answer, context, "completed", request,
    );
    api.setCurrent(await historyV2("conversation-a", 10, [matchingTextOnlyRow]));

    render(conversationElement({ playableTarget: cardA }));

    await screen.findAllByText(answer);
    await waitFor(() => expect(pendingAskKeys()).toEqual([storageKey]));
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Refresh World history" })).toBeInTheDocument();
  });

  it("keeps a pending Graph Ask when more than one v3 row has its persisted key", async () => {
    const cardA = { kind: "scene" as const, id: "scene:opening" };
    const { api, mounted, postAsk, request } = await leavePendingGraphAsk(cardA);
    const storageKey = pendingAskKeys()[0]!;
    mounted.unmount();
    const context = await planGraphContext("graph_grounded", { request, execution: null });
    const answer = "The western gate is watched.";
    const correlationKey = await expectedHistoryCorrelationKey(worldId, request.turn_id);
    const first = withPersistedCorrelation(
      policyHistoryTurn(1, request.turn_id, request.message, answer, context, "completed", request),
      correlationKey,
      "00000000-0000-4000-8000-000000000093",
    );
    const duplicate = { ...first, sequence: 2, turn_id: "00000000-0000-4000-8000-000000000094" };
    api.setCurrent(await historyV3("conversation-a", 10, [first, duplicate]));

    render(conversationElement({ playableTarget: cardA }));

    await screen.findAllByText(answer);
    await waitFor(() => expect(pendingAskKeys()).toEqual([storageKey]));
    expect(postAsk).toHaveBeenCalledTimes(1);
  });

  it.each(["target-mismatch", "conversation-mismatch", "unfinished", "execution-not-completed", "ambiguous", "replacement-bytes"] as const)(
    "keeps the Graph Ask pending when history is %s",
    async (historyCase) => {
      const cardA = { kind: "scene" as const, id: "scene:opening" };
      const cardB = { kind: "scene" as const, id: "scene:ending" };
      const { api, mounted, postAsk, request } = await leavePendingGraphAsk(cardA);
      const storageKey = pendingAskKeys()[0]!;
      const originalEnvelope = localStorage.getItem(storageKey);
      mounted.unmount();
      let expectedEnvelope = originalEnvelope;
      if (historyCase === "replacement-bytes") {
        const replacement = JSON.parse(originalEnvelope ?? "{}") as { createdAt?: string };
        replacement.createdAt = "replacement-after-history-read";
        expectedEnvelope = JSON.stringify(replacement);
        const originalGetItem = Storage.prototype.getItem;
        let matchingReads = 0;
        vi.spyOn(Storage.prototype, "getItem").mockImplementation(function (this: Storage, key: string) {
          if (key === storageKey && ++matchingReads === 3) {
            this.setItem(key, expectedEnvelope!);
            return expectedEnvelope!;
          }
          return originalGetItem.call(this, key);
        });
      }

      let receiptRequest = request;
      let context: WorldPlanAgentPlanContextV2;
      let lifecycle: WorldAgentConversationHistoryTurnV2["lifecycle_status"] = "completed";
      let answer: string | null = "The western gate is watched.";
      if (historyCase === "target-mismatch") {
        receiptRequest = {
          ...request,
          playable_target: { schema: "dmb_plan_playable_target_v1", ...cardB },
        };
        context = await planGraphContext("graph_grounded", { request: receiptRequest, execution: null });
      } else if (historyCase === "conversation-mismatch") {
        context = await planGraphContext("graph_grounded", { request, execution: null });
      } else if (historyCase === "unfinished") {
        lifecycle = "running";
        answer = null;
        context = await planGraphContext("graph_grounded", { request, completion: false, execution: null });
      } else if (historyCase === "execution-not-completed") {
        context = await planGraphContext("graph_grounded", {
          request,
          execution: {
            schema: "dmb_agent_plan_world_graph_execution_projection_v1",
            claimability: "blocked_unknown_or_sent",
            authorization_state: "outcome_unknown",
            automatic_redispatch: false,
          },
        });
      } else {
        context = await planGraphContext("graph_grounded", { request, execution: null });
      }

      const correlationKey = await expectedHistoryCorrelationKey(worldId, request.turn_id);
      const completedTurn = withPersistedCorrelation(policyHistoryTurn(
        1, request.turn_id, request.message, answer, context, lifecycle, receiptRequest,
      ), correlationKey, "00000000-0000-4000-8000-000000000095");
      const turns = historyCase === "ambiguous"
        ? [completedTurn, { ...completedTurn, sequence: 2, turn_id: "00000000-0000-4000-8000-000000000096" }]
        : [completedTurn];
      const conversationId = historyCase === "conversation-mismatch" ? "conversation-b" : "conversation-a";
      const pointerRevision = historyCase === "conversation-mismatch" ? 11 : 10;
      api.setCurrent(await historyV3(conversationId, pointerRevision, turns));

      render(conversationElement({ playableTarget: cardB, selectionGeneration: 1 }));

      if (historyCase === "ambiguous") {
        await waitFor(() => expect(screen.getAllByText(answer!)).toHaveLength(4));
      } else if (historyCase === "unfinished") {
        expect(await screen.findByText("No final Graph-context completion has been recorded for this turn yet.")).toBeInTheDocument();
      } else {
        await waitFor(() => expect(screen.getAllByText(answer!)).toHaveLength(2));
      }
      await waitFor(() => expect(pendingAskKeys()).toEqual([storageKey]));
      expect(localStorage.getItem(storageKey)).toBe(expectedEnvelope);
      fireEvent.click(screen.getByText(/Needs attention/));
      expect(screen.getByRole("region", { name: "Pending Ask recovery" })).toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();
      expect(postAsk).toHaveBeenCalledTimes(1);
    },
  );

  it("directs an authorization-rejected Graph Ask to refresh history before another action", async () => {
    setupApi(history("conversation-a", 4, []));
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockRejectedValue(new liveApi.LiveApiError("Unauthorized", 401));
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Check the north gate." } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/Reconnect in Settings, then refresh World history before taking another action/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(pendingAskKeys()).toHaveLength(1);
  });

  it("keeps an explicitly Plan-only Ask on the byte-compatible v1 request shape", async () => {
    const api = setupApi(history("conversation-a", 4, []));
    let captured: WorldPlanAgentTurnRequestV1 | null = null;
    vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      captured = request;
      api.setCurrent(history("conversation-a", 5, [historyTurnForAsk(request, "A saved-Plan answer.")]));
      return agentResponse(request, "conversation-a", "A saved-Plan answer.") as any;
    });
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskDisabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Ask without Graph context" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    expect(await screen.findByText("A saved-Plan answer.")).toBeInTheDocument();
    expect(captured?.schema).toBe("dmb_agent_turn_request_v1");
    expect(captured).not.toHaveProperty("plan_context_policy");
    expect(Object.keys(captured ?? {}).sort()).toEqual([
      "client_thread_id", "client_work_state", "graph_request", "graph_selection", "message", "owner_scope",
      "primary_work", "schema", "surface", "turn_id",
    ]);
  });

  it("renders the immutable target, grammar, and exact WorkRevision from history", async () => {
    const turn = makeTurn(1, "target-turn", "What happens at arrival?", "The arrival is guarded.");
    turn.provenance.primary_work = {
      ...turn.provenance.primary_work,
      revision: "7",
      content_sha256: contentSha256,
      object_revision: 7,
      work_revision_id: workRevisionId,
      revision_n: 4,
    };
    turn.provenance.supporting_work = [{
      resolution: "resolved",
      kind: "dmb_plan_playable_target_v1",
      object_id: "scene:arrival",
      revision: "v1",
      content_sha256: null,
      object_revision: null,
      work_revision_id: null,
      revision_n: null,
    }];
    setupApi(history("conversation-a", 1, [turn]));

    await mountComponent();

    expect(await screen.findByText(/Playable target: scene scene:arrival · marker grammar v1 · committed Plan saved-plan-test, object revision 7/)).toBeInTheDocument();
    expect(screen.getByText(new RegExp(`WorkRevision ${workRevisionId}, revision 4, SHA-256 ${contentSha256}`))).toBeInTheDocument();
  });

  it("settles a successful late Ask as history for its original card after selection changes", async () => {
    const api = setupApi(history("conversation-a", 10, []));
    const response = deferred<ReturnType<typeof agentResponse>>();
    const sent: WorldPlanAgentTurnRequestV1[] = [];
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      sent.push(request);
      return response.promise as any;
    });
    const cardA = { kind: "scene" as const, id: "scene:opening" };
    const cardB = { kind: "scene" as const, id: "scene:ending" };
    const mounted = render(conversationElement({ playableTarget: cardA, selectionGeneration: 0 }));

    await waitForConversationReady();
    ensureWorldGraphAskDisabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "What happens at the opening?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postAsk).toHaveBeenCalledTimes(1));
    const originalRequest = sent[0]!;
    expect(originalRequest).toMatchObject({
      message: "What happens at the opening?",
      playable_target: { schema: "dmb_plan_playable_target_v1", ...cardA },
      primary_work: {
        object_id: documentId,
        expected_revision: 7,
        expected_content_sha256: contentSha256,
      },
    });
    expect(pendingAskKeys()).toHaveLength(1);

    mounted.rerender(conversationElement({ playableTarget: cardB, selectionGeneration: 1 }));
    const selectedCardForB = screen.getByRole("group", { name: "Question focus" });
    const selectedCardForBBeforeSettlement = selectedCardForB.textContent;

    const answer = "The opening is guarded by two sentries.";
    const acceptedTurn = historyTurnForAsk(originalRequest, answer);
    await act(async () => {
      api.setCurrent(history("conversation-a", 11, [acceptedTurn]));
      response.resolve(agentResponse(originalRequest, "conversation-a", answer));
      await response.promise;
    });

    expect(await screen.findByText(answer)).toBeInTheDocument();
    expect(await screen.findByText(/original selected card scene:opening at committed Plan object revision 7/)).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/original selected card scene:opening at committed Plan object revision 7/))
      .toHaveTextContent("World history refreshed."));
    expect(await screen.findByText(new RegExp(`Playable target: scene scene:opening · marker grammar v1 · committed Plan ${documentId}, object revision 7, WorkRevision ${workRevisionId}, revision 1, SHA-256 ${contentSha256}`))).toBeInTheDocument();
    expect(selectedCardForB.textContent).toBe(selectedCardForBBeforeSettlement);
    expect(screen.getByRole("region", { name: "World conversation transcript" }).querySelector("article"))
      .toHaveTextContent("scene:opening");
    expect(screen.getByRole("region", { name: "World conversation transcript" }).querySelector("article"))
      .not.toHaveTextContent("scene:ending");
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(sent).toEqual([originalRequest]);
    expect(pendingAskKeys()).toHaveLength(0);

    mounted.unmount();
    render(conversationElement({ playableTarget: cardA, selectionGeneration: 2 }));
    expect(await screen.findByText(answer)).toBeInTheDocument();
    expect(await screen.findByText(/Playable target: scene scene:opening · marker grammar v1/)).toBeInTheDocument();
  });

  it("settles a confirmed Graph Ask only after its correlated V3 receipt loads", async () => {
    const api = setupApi(history("conversation-a", 10, []));
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      const response = await policyResponse(request, "conversation-a", "The western gate is watched.");
      const turn = withPersistedCorrelation(policyHistoryTurn(
        1, request.turn_id, request.message, "The western gate is watched.", response.plan_context, "completed", request,
      ), await expectedHistoryCorrelationKey(worldId, request.turn_id));
      api.setCurrent(await historyV3("conversation-a", 10, [turn]));
      return response;
    });
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Who watches the western gate?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitForConversationReady();
    expect(screen.queryByText("The server confirmed this Ask. World history refreshed.")).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getAllByText("The western gate is watched.")).toHaveLength(2));
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(pendingAskKeys()).toHaveLength(0);
  });

  it("distinguishes a confirmed Ask from a failed history refresh and settles after a matching retry", async () => {
    const api = setupApi(history("conversation-a", 10, []));
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      api.setCurrent(history("conversation-a", 11, [historyTurnForAsk(request, "Confirmed answer.")]));
      return agentResponse(request, "conversation-a", "Confirmed answer.") as any;
    });
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskDisabled();
    api.getMessages.mockRejectedValueOnce(new Error("History transport failed"));
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "What happens next?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    expect(await screen.findByText(/World history refresh failed/)).toHaveTextContent("The server confirmed this Ask.");
    expect(screen.getByText("History transport failed")).toBeInTheDocument();
    expect(pendingAskKeys()).toHaveLength(0);
    fireEvent.click(screen.getAllByRole("button", { name: "Refresh World history" }).find((button) => !button.hasAttribute("disabled"))!);
    expect(await screen.findByText("Confirmed answer.")).toBeInTheDocument();
    await waitForConversationReady();
    expect(screen.queryByText("The server confirmed this Ask. World history refreshed.")).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
  });

  it.each(["conversation", "request"] as const)("does not settle a notice from a superseded history generation or another %s", async (mismatch) => {
    const api = setupApi(history("conversation-a", 10, []));
    const staleHistory = deferred<WorldAgentConversationHistoryResponse>();
    const events = capturePendingAskEvents(pendingAskClearedEventName);
    let request!: WorldPlanAgentTurnRequestV1;
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (value) => {
      request = value;
      return agentResponse(value, "conversation-a", "Original answer.") as any;
    });
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskDisabled();
    api.getMessages.mockReturnValueOnce(staleHistory.promise.then(api.messages));
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Keep this request pinned." } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await screen.findByText("The server confirmed this Ask. Refreshing World history.");
    await waitFor(() => expect(events).toHaveLength(1));
    const unrelatedTurn = historyTurnForAsk(request, "Original answer.");
    if (mismatch === "request") { unrelatedTurn.turn_id = "another-request"; unrelatedTurn.idempotency_key = "00000000-0000-4000-8000-000000000099"; }
    api.setCurrent(history(mismatch === "conversation" ? "conversation-b" : "conversation-a", 12, [unrelatedTurn]));
    await act(async () => {
      window.dispatchEvent(new CustomEvent(pendingAskClearedEventName, { detail: events[0]!.detail }));
    });
    await screen.findByText("Original answer.");
    await act(async () => {
      staleHistory.resolve(history("conversation-a", 11, [historyTurnForAsk(request, "Original answer.")]));
      await staleHistory.promise;
    });
    expect(screen.getByText("The server confirmed this Ask. Refreshing World history.")).toBeInTheDocument();
    api.setCurrent(history("conversation-a", 11, [historyTurnForAsk(request, "Original answer.")]));
    await act(async () => {
      window.dispatchEvent(new CustomEvent(pendingAskClearedEventName, { detail: events[0]!.detail }));
    });
    await waitForConversationReady();
    expect(screen.queryByText("The server confirmed this Ask. World history refreshed.")).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
  });

  it("reconciles an unconfirmed saved Plan Ask with the pane closed without resending", async () => {
    const {api,mounted,postAsk}=await leavePendingGraphAsk({kind:"scene",id:"scene:gate"});
    const key=pendingAskKeys()[0];const bytes=localStorage.getItem(key);
    mounted.unmount();harness.agent.paneState.isOpen=false;
    const calls=api.historyCalls.length;render(conversationElement());
    await waitFor(()=>expect(api.historyCalls.length).toBeGreaterThan(calls));
    expect(localStorage.getItem(key)).toBe(bytes);
    expect(postAsk).toHaveBeenCalledTimes(1);
  });

  it("settles an accepted Ask across SPA unmount and remount", async () => {
    const api = setupApi(history("conversation-a", 10, []));
    const response = deferred<ReturnType<typeof agentResponse>>();
    const sent: WorldPlanAgentTurnRequestV1[] = [];
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      sent.push(request);
      return response.promise as any;
    });
    const mounted = render(conversationElement());

    await waitForConversationReady();
    ensureWorldGraphAskDisabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "What is the saved Plan's opening?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postAsk).toHaveBeenCalledTimes(1));

    const originalRequest = sent[0]!;
    const storageKey = pendingAskKeys()[0]!;
    const originalBytes = localStorage.getItem(storageKey)!;
    expect(originalBytes).toContain(originalRequest.turn_id);

    mounted.unmount();
    render(conversationElement());
    await openRecoveryDetails();
    expect(await screen.findByText(/Saved World history has not confirmed this Ask/)).toBeInTheDocument();
    expect(pendingAskKeys()).toEqual([storageKey]);
    expect(postAsk).toHaveBeenCalledTimes(1);

    const historyCallsBeforeSettlement = api.historyCalls.length;
    const canonicalConversationId = "00000000-0000-4000-8000-000000000222";
    const answer = "The saved Plan opens at the north gate.";
    const acceptedTurn = historyTurnForAsk(originalRequest, answer);
    const clearEvents = capturePendingAskEvents(pendingAskClearedEventName);
    const acceptedEvents = capturePendingAskEvents(pendingAskAcceptedEventName);

    await act(async () => {
      api.setCurrent(history(canonicalConversationId, 11, [acceptedTurn]));
      response.resolve(agentResponse(originalRequest, canonicalConversationId, answer));
      await response.promise;
    });

    expect(originalRequest.turn_id).not.toBe(canonicalConversationId);
    expect(await screen.findByText(answer)).toBeInTheDocument();
    expect(api.historyCalls).toHaveLength(historyCallsBeforeSettlement + 1);
    expect(pendingAskKeys()).toEqual([]);
    expect(localStorage.getItem(storageKey)).toBeNull();
    expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(sent).toEqual([originalRequest]);
    expect(screen.getByRole("region", { name: "World conversation transcript" }).querySelector("article"))
      .toHaveTextContent(answer);

    expect(clearEvents).toHaveLength(1);
    expect(acceptedEvents).toHaveLength(0);
    const detail = clearEvents[0]!.detail as Record<string, unknown>;
    expect(Object.keys(detail).sort()).toEqual(["key", "origin", "version"]);
    expect(detail).toEqual({
      version: 1,
      key: storageKey,
      origin: {
        worldId,
        documentId,
        objectRevision: 7,
        workRevisionId,
        revisionN: 1,
        contentSha256,
      },
    });
    expect(JSON.stringify(detail)).not.toContain(answer);
    expect(JSON.stringify(detail)).not.toContain(originalRequest.message);
  });

  it("ignores pending Ask cleared events for another scope or with malformed origin", async () => {
    const api = setupApi(history("conversation-a", 10, []));
    render(conversationElement());

    await waitForConversationReady();
    const initialHistoryCalls = api.historyCalls.length;
    const otherWorldId = "another-world";
    const otherScopeKey = "dmb:world-plan-pending-ask:v1:"
      + encodeURIComponent(otherWorldId) + ":" + encodeURIComponent(documentId) + ":test";
    const malformedOriginKey = "dmb:world-plan-pending-ask:v1:"
      + encodeURIComponent(worldId) + ":" + encodeURIComponent(documentId) + ":test";

    await act(async () => {
      window.dispatchEvent(new CustomEvent(pendingAskClearedEventName, {
        detail: {
          version: 1,
          key: otherScopeKey,
          origin: {
            worldId: otherWorldId,
            documentId,
            objectRevision: 7,
            workRevisionId,
            revisionN: 1,
            contentSha256,
          },
        },
      }));
      window.dispatchEvent(new CustomEvent(pendingAskClearedEventName, {
        detail: {
          version: 1,
          key: malformedOriginKey,
          origin: {
            worldId,
            documentId,
            objectRevision: 7,
            workRevisionId,
            revisionN: 1,
            contentSha256,
            unexpected: "must be ignored",
          },
        },
      }));
    });

    expect(api.historyCalls).toHaveLength(initialHistoryCalls);
    expect(pendingAskKeys()).toEqual([]);
  });

  it("preserves replacement recovery bytes when a captured Ask succeeds after unmount", async () => {
    const api = setupApi(history("conversation-a", 10, []));
    const response = deferred<ReturnType<typeof agentResponse>>();
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async () => {
      return response.promise as any;
    });
    const mounted = render(conversationElement());

    await waitForConversationReady();
    ensureWorldGraphAskDisabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "Original captured request" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postAsk).toHaveBeenCalledTimes(1));

    const originalRequest = postAsk.mock.calls[0]![0];
    const storageKey = pendingAskKeys()[0]!;
    const originalBytes = localStorage.getItem(storageKey)!;
    const replacement = JSON.parse(originalBytes);
    replacement.request.message = "Replacement recovery must remain";
    const replacementBytes = JSON.stringify(replacement);
    localStorage.setItem(storageKey, replacementBytes);

    mounted.unmount();
    render(conversationElement());
    await openRecoveryDetails();
    expect(await screen.findByText(/Saved World history has not confirmed this Ask/)).toBeInTheDocument();
    const clearEvents = capturePendingAskEvents(pendingAskClearedEventName);
    const acceptedEvents = capturePendingAskEvents(pendingAskAcceptedEventName);
    const canonicalConversationId = "00000000-0000-4000-8000-000000000223";
    const answer = "The original request completed on the server.";
    const historyCallsBeforeSettlement = api.historyCalls.length;

    await act(async () => {
      api.setCurrent(history(canonicalConversationId, 11, [
        historyTurnForAsk(originalRequest, answer),
      ]));
      response.resolve(agentResponse(originalRequest, canonicalConversationId, answer));
      await response.promise;
    });

    expect(localStorage.getItem(storageKey)).toBe(replacementBytes);
    expect(pendingAskKeys()).toEqual([storageKey]);
    expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();
    expect(await screen.findByText(answer)).toBeInTheDocument();
    expect(api.historyCalls).toHaveLength(historyCallsBeforeSettlement + 1);
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(clearEvents).toHaveLength(0);
    expect(acceptedEvents).toHaveLength(1);
    const detail = acceptedEvents[0]!.detail as Record<string, unknown>;
    expect(Object.keys(detail).sort()).toEqual(["key", "origin", "version"]);
    expect(JSON.stringify(detail)).not.toContain(answer);
  });

  it.each(["network rejection", "malformed response"])(
    "recovers an unmounted %s from exact history without reposting",
    async (firstOutcome) => {
      const api = setupApi(history("conversation-a", 10, []));
      const firstResponse = deferred<unknown>();
      const requests: WorldPlanAgentTurnRequestV1[] = [];
      const canonicalConversationId = "00000000-0000-4000-8000-000000000224";
      const answer = "The exact recovered Plan answer.";
      const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
        requests.push(request);
        if (requests.length === 1) return firstResponse.promise as any;
        api.setCurrent(history(canonicalConversationId, 11, [
          historyTurnForAsk(request, answer),
        ]));
        return agentResponse(request, canonicalConversationId, answer) as any;
      });
      const mounted = render(conversationElement());

      await waitForConversationReady();
      ensureWorldGraphAskDisabled();
      fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
        target: { value: "Keep this exact request recoverable" },
      });
      fireEvent.click(screen.getByRole("button", { name: "Send message" }));
      await waitFor(() => expect(postAsk).toHaveBeenCalledTimes(1));

      const storageKey = pendingAskKeys()[0]!;
      const originalBytes = localStorage.getItem(storageKey)!;
      const originalRequest = requests[0]!;
      mounted.unmount();
      render(conversationElement());
      await openRecoveryDetails();
      expect(await screen.findByText(/Saved World history has not confirmed this Ask/)).toBeInTheDocument();
      const clearEvents = capturePendingAskEvents(pendingAskClearedEventName);
      const acceptedEvents = capturePendingAskEvents(pendingAskAcceptedEventName);

      await act(async () => {
        if (firstOutcome === "network rejection") {
          firstResponse.reject(new Error("connection lost"));
          await firstResponse.promise.catch(() => undefined);
        } else {
          firstResponse.resolve({});
          await firstResponse.promise;
        }
      });

      expect(localStorage.getItem(storageKey)).toBe(originalBytes);
      expect(pendingAskKeys()).toEqual([storageKey]);
      expect(postAsk).toHaveBeenCalledTimes(1);
      expect(clearEvents).toHaveLength(0);
      expect(acceptedEvents).toHaveLength(0);
      expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();

      const accepted = historyTurnForAsk(originalRequest,answer);
      api.setCurrent(history("conversation-a",10,[accepted]));
      fireEvent.click(screen.getByRole("button",{name:"Refresh World history"}));
      expect(await screen.findByText(answer)).toBeInTheDocument();
      await waitFor(() => expect(pendingAskKeys()).toEqual([]));
      expect(postAsk).toHaveBeenCalledTimes(1);
      expect(requests).toEqual([originalRequest]);
      expect(pendingAskKeys()).toEqual([]);
      expect(localStorage.getItem(storageKey)).toBeNull();
      expect(clearEvents).toHaveLength(1);
      expect(acceptedEvents).toHaveLength(0);
    },
  );

  it("keeps a late same-card Ask attributed to its old committed basis after the basis changes", async () => {
    const api = setupApi(history("conversation-a", 10, []));
    const response = deferred<ReturnType<typeof agentResponse>>();
    const sent: WorldPlanAgentTurnRequestV1[] = [];
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      sent.push(request);
      return response.promise as any;
    });
    const sameCard = { kind: "scene" as const, id: "scene:arrival" };
    const mounted = render(conversationElement({ playableTarget: sameCard, selectionGeneration: 0 }));

    await waitForConversationReady();
    ensureWorldGraphAskDisabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "What changes at arrival?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postAsk).toHaveBeenCalledTimes(1));
    const originalRequest = sent[0]!;
    const newDigest = "b".repeat(64);

    mounted.rerender(conversationElement({
      revision: 8,
      playableTarget: sameCard,
      playableTargetBasis: { revision: 8, contentSha256: newDigest },
      selectionGeneration: 1,
      draftGeneration: 1,
      savedDirty: true,
    }));
    const selectedCardAfterBasisChange = screen.getByRole("group", { name: "Question focus" });
    expect(selectedCardAfterBasisChange).toHaveTextContent("Focus: arrival");
    fireEvent.click(screen.getByText("Advanced details"));
    const askTargetDetails = screen.getByRole("region", { name: "Ask target details" });
    expect(await within(askTargetDetails).findByText(/Card basis · object revision 8/)).toBeInTheDocument();
    expect(askTargetDetails).toHaveTextContent(newDigest);

    const answer = "The arrival now has a verified historical answer.";
    const acceptedTurn = historyTurnForAsk(originalRequest, answer);
    await act(async () => {
      api.setCurrent(history("conversation-a", 11, [acceptedTurn]));
      response.resolve(agentResponse(originalRequest, "conversation-a", answer));
      await response.promise;
    });

    expect(await screen.findByText(answer)).toBeInTheDocument();
    expect(await screen.findByText(/original selected card scene:arrival at committed Plan object revision 7/)).toBeInTheDocument();
    expect(await screen.findByText(new RegExp(`Playable target: scene scene:arrival · marker grammar v1 · committed Plan ${documentId}, object revision 7, WorkRevision ${workRevisionId}, revision 1, SHA-256 ${contentSha256}`))).toBeInTheDocument();
    expect(selectedCardAfterBasisChange).toHaveTextContent("Focus: arrival");
    expect(selectedCardAfterBasisChange).not.toHaveTextContent(contentSha256);
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(sent[0]).toEqual(originalRequest);
    expect(originalRequest.primary_work.expected_revision).toBe(7);
    expect(originalRequest.primary_work.expected_content_sha256).toBe(contentSha256);
  });

  it("keeps a late Ask with a malformed target receipt generic after selection changes and reopen", async () => {
    const api = setupApi(history("conversation-a", 10, []));
    const response = deferred<ReturnType<typeof agentResponse>>();
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async () => {
      return response.promise as any;
    });
    const cardA = { kind: "scene" as const, id: "scene:opening" };
    const cardB = { kind: "scene" as const, id: "scene:ending" };
    const mounted = render(conversationElement({ playableTarget: cardA, selectionGeneration: 0 }));

    await waitForConversationReady();
    ensureWorldGraphAskDisabled();
    ensureWorldGraphAskDisabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "What happens at the opening?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() => expect(postAsk).toHaveBeenCalledTimes(1));
    const originalRequest = postAsk.mock.calls[0]![0];
    const acceptedTurn = historyTurnForAsk(originalRequest, "The opening has a safe generic historical answer.");
    acceptedTurn.provenance.supporting_work = [{
      resolution: "resolved",
      kind: "dmb_plan_playable_target_v1",
      object_id: "scene:invalid/id",
      revision: "v1",
      content_sha256: null,
      object_revision: null,
      work_revision_id: null,
      revision_n: null,
    }];

    mounted.rerender(conversationElement({ playableTarget: cardB, selectionGeneration: 1 }));
    await act(async () => {
      api.setCurrent(history("conversation-a", 11, [acceptedTurn]));
      response.resolve(agentResponse(originalRequest, "conversation-a", "The opening has a safe generic historical answer."));
      await response.promise;
    });

    const answer = "The opening has a safe generic historical answer.";
    expect(await screen.findByText(answer)).toBeInTheDocument();
    await waitForConversationReady();
    const transcript = screen.getByRole("region", { name: "World conversation transcript" });
    const row = transcript.querySelector("article")!;
    expect(within(row).getByRole("alert")).toHaveTextContent("Target receipt unavailable");
    expect(row).not.toHaveTextContent("Playable target:");
    expect(row).not.toHaveTextContent(cardA.id);
    expect(row).not.toHaveTextContent(cardB.id);

    mounted.unmount();
    render(conversationElement({ playableTarget: cardA, selectionGeneration: 2 }));
    expect(await screen.findByText(answer)).toBeInTheDocument();
    await waitForConversationReady();
    const reopenedTranscript = screen.getByRole("region", { name: "World conversation transcript" });
    const reopenedRow = reopenedTranscript.querySelector("article")!;
    expect(within(reopenedRow).getByRole("alert")).toHaveTextContent("Target receipt unavailable");
    expect(reopenedRow).not.toHaveTextContent("Playable target:");
    expect(reopenedRow).not.toHaveTextContent(cardA.id);
  });

  it.each([null, { revision: 6, contentSha256 }])("blocks explicit Plan writes with missing or stale basis %j", async playableTargetBasis => {
    setupApi(history("conversation-a", 1, []));
    const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
    const capture = vi.fn();
    render(conversationElement({ playableTarget: {kind:"scene", id:"scene:arrival"},
      playableTargetBasis, editorSelectionActive:true, editBridge: {capture, apply:vi.fn()} }));
    await waitForConversationReady();
    const input = screen.getByLabelText("Message DungeonBuddy");
    fireEvent.change(input, {target: {value: "Write a cue."}});
    selectExplicitPlanChange();
    expect(screen.getByRole("button", {name:"Propose edit"})).toBeDisabled();
    fireEvent.keyDown(input, { key: "Enter" });
    fireEvent.submit(input.closest("form")!);
    expect(post).not.toHaveBeenCalled();
    expect(capture).not.toHaveBeenCalled();
    expect(input).toHaveValue("Write a cue.");
  });

  it("blocks a stale targeted Ask before browser persistence or API dispatch", async () => {
    setupApi(history("conversation-a", 1, []));
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn");

    await mountComponent(7, null, { kind: "scene", id: "scene:arrival" }, true);
    await waitForConversationReady();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {
      target: { value: "Ask about the deleted card." },
    });
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    fireEvent.submit(screen.getByLabelText("Message DungeonBuddy").closest("form")!);

    expect(postAsk).not.toHaveBeenCalled();
    expect(pendingAskKeys()).toHaveLength(0);
  });

  it("keeps local connection controls inside settings with an explicit close", async () => {
    setupApi(history("conversation-a", 1, []));
    await mountComponent();
    await screen.findByLabelText("Message DungeonBuddy");
    expect(screen.queryByRole("button", {name: "Connect local session"})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {name: "Settings"}));
    expect(screen.getByRole("heading", {name: "Local connection"})).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {name: "Close connection settings"}));
    expect(screen.queryByRole("button", {name: "Connect local session"})).not.toBeInTheDocument();
  });

  it.each(["valid", "receipt", "source", "graph-claim", "name"])("renders final source-only Build evidence after sufficient discovery: %s", async (mutation) => {
    const context = await planGraphContext("graph_grounded");
    const { plan_basis: _basis, plan_context_policy: _policy, playable_target: _target, ...receipt } = context.receipt;
    const turnId = "11111111-1111-4111-8111-111111111111";
    const passage = "The tower watches the river.";
    const passageHash = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(passage))), b => b.toString(16).padStart(2, "0")).join("");
    const knowledge = { schema: "dmb_build_graph_context_response_v1" as const, saved_source_name: "Named authored source",
      receipt: {...receipt, schema: "dmb_build_graph_context_receipt_v1" as const,
        source_basis: {world_id: worldId, document_id: "other-work", registry_revision: 1, content_sha256: contentSha256, visibility: "internal" as const},
        graph_authority: {...receipt.graph_authority, admissibility_version: "gm-v1"}},
      completion: {schema: "dmb_build_graph_completion_v1" as const, context_receipt_sha256: receipt.context_receipt_sha256,
        answer_basis: "saved_source" as const, answer_context_status: "source_only_insufficient_evidence" as const,
        answer_segments: [{kind: "saved_source_claim" as const, text: passage, content_sha256: contentSha256}], citation_map: null},
      execution: null, delivery_replay: true, source_open_targets: [], evidence_anchor_statuses: [], related_recap_context_statuses: []};
    expect(knowledge.receipt.graph_packet.evidence_sufficiency_status).toBe("sufficient");
    expect(knowledge.receipt.assembled_input.packet_disposition).toBe("included");
    const {context_receipt_sha256: _oldHash, ...receiptForHash} = knowledge.receipt;
    const digest = await sha256Hex(canonicalJson(receiptForHash));
    knowledge.receipt.context_receipt_sha256 = digest;
    knowledge.completion.context_receipt_sha256 = digest;
    if (mutation === "name") knowledge.saved_source_name = {} as never;
    if (mutation === "receipt") knowledge.receipt.context_receipt_sha256 = "f".repeat(64);
    if (mutation === "source") knowledge.completion.answer_segments[0]!.content_sha256 = "f".repeat(64);
    if (mutation === "graph-claim") knowledge.completion.answer_segments = [{kind: "graph_claim", text: passage} as never];
    const turn = makeTurn(1, turnId, "What does the lore say?", passage, "build");
    turn.provenance.primary_work = {...turn.provenance.primary_work, revision: "1", content_sha256: contentSha256};
    turn.provenance.supporting_work = [
      ["dmb_build_source_visibility_v1", "internal", "1"],
      ["dmb_build_graph_binding_v1", receipt.graph_authority.native_world_id, String(receipt.graph_authority.binding_version)],
      ["world_graph_revision", receipt.graph_authority.native_world_id, receipt.graph_authority.graph_revision],
    ].map(([kind, object_id, revision]) => ({resolution: "resolved", kind, object_id, revision,
      content_sha256: null, object_revision: null, work_revision_id: null, revision_n: null}));
    const target = {schema: "dmb_saved_build_section_target_v1" as const, kind: "saved_build_section" as const,
      world_id: worldId, turn_id: turnId, segment_index: 0, section_event_id: turnId, section_read_id: turnId,
      source_basis: knowledge.receipt.source_basis, source_class: "saved_authored_source_not_played_truth" as const,
      line_start: 1, line_end: 1, excerpt_sha256: passageHash, text_sha256: passageHash};
    setupApi({...history("conversation-a", 1, []), schema: "dmb_agent_conversation_history_v2",
      turns: [{...turn, knowledge_context: {...knowledge, saved_source_sections: [target]}}]} as WorldAgentConversationHistoryResponse);
    const open = vi.spyOn(liveApi, "getAgentSavedSection").mockResolvedValue({
      schema: "dmb_saved_build_section_read_v1", target, content: passage});
    await mountComponent();
    if (mutation !== "valid") {
      expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
      expect(open).not.toHaveBeenCalled();
      return;
    }
    expect(await screen.findByText("What does the lore say?")).toBeInTheDocument();
    expect(screen.getByLabelText("Message DungeonBuddy")).toBeEnabled();
    expect(screen.queryByText(/invalid Graph-context receipt/)).not.toBeInTheDocument();
    openLatestTurnDetails();
    fireEvent.click(screen.getByRole("button", {name: "Read Named authored source · lines 1–1"}));
    await screen.findByRole("region", {name: "Opened saved-source section"});
    expect(open).toHaveBeenCalledWith(target);
  });

  it.each([false,true])("rehydrates passage-backed Plan history and opens its named source (mixed=%s)",async(mixed)=>{
    const context=await planGraphContext('graph_grounded');
    const turnId='11111111-1111-4111-8111-111111111111',passage='The keeper lights three copper lanterns.';
    const hash=await sha256Hex(passage);
    const citation={segment_index:0,text_sha256:hash,provider_attempt_id:turnId,envelope_sha256:'c'.repeat(64),
      read_event_id:turnId,source_name:'Reedbridge notes',receipt:{source_read_id:'read-source',anchor_id:'anchor',evidence_ref_id:'evidence',
        source_artifact_id:'source',source_revision_id:'revision',outcome:'enough' as const,content_sha256:hash,
        line_start:5,line_end:5,returned_chars:passage.length,truncated:false as const,evidence_sufficiency_status:'sufficient' as const}};
    context.completion={schema:'dmb_surface_source_completion_v1',surface_id:'plan',context_receipt_sha256:context.receipt.context_receipt_sha256,
      answer_basis:'opened_source_passages',answer_context_status:'source_grounded',
      answer_segments:[{kind:'source_passage_claim',text:passage}],citation_map:null,source_citations:[citation]};
    if(mixed) {
      const b=context.receipt.plan_basis;
      context.completion={...context.completion,schema:'dmb_surface_evidence_completion_v1',answer_basis:'mixed_evidence',answer_segments:[
        {kind:'source_passage_claim',text:passage},
        {kind:'authored_quote',text:'A proposed outing.',source_kind:'plan',source_handle:'q1',source_name:'Committed Plan',
          object_id:b.document_id,revision:b.work_revision_id,body_sha256:b.content_sha256,owner_sha256:b.content_sha256}]};
    }
    context.source_open_targets=[];context.evidence_anchor_statuses=[];context.related_recap_context_statuses=[];
    const answer=context.completion!.answer_segments.map(s=>s.text).join('\n');
    const turn=policyHistoryTurn(1,turnId,'What does the source say?',answer,context);
    setupApi({...history('conversation-a',1,[]),schema:'dmb_agent_conversation_history_v2',turns:[turn]} as WorldAgentConversationHistoryResponse);
    const open=vi.spyOn(liveApi,'getAgentSourcePassage').mockResolvedValue({schema:'dmb_agent_source_passage_read_v1',
      target:{schema:'dmb_agent_source_passage_open_target_v1',kind:'source_passage',world_id:worldId,turn_id:turnId,citation_index:0},citation,content:passage});
    await mountComponent(); await screen.findByText('What does the source say?');
    if(mixed) expect(screen.getByText('A proposed outing.').closest('blockquote')).not.toBeNull();
    expect(screen.getByLabelText('Answer sources')).toHaveTextContent(/^Sources$/);expect(open).not.toHaveBeenCalled();
    openLatestTurnDetails();
    fireEvent.click((mixed ? within(screen.getByLabelText('Source-supported statement')) : within(screen.getByText('Trace',{selector:'summary'}).closest('details')!)).getByRole('button',{name:'Read Reedbridge notes · lines 5–5'}));
    await screen.findByRole('region',{name:'Opened source passage'});expect(open).toHaveBeenCalledWith(worldId,turnId,0);
  });

  it.each(['exact','fresh','foreign-world','extra-authority','graph-alias','citation-family','digest'])("rehydrates native-body Plan history with closed source ownership: %s",async change=>{
    const old=await planGraphContext('graph_grounded');
    const turnId='11111111-1111-4111-8111-111111111111',text='The keeper lights three copper lanterns.';
    const hash=await sha256Hex(text);
    const receipt:import('../api/types').PlanSourceContextReceiptV1={schema:'dmb_plan_source_context_receipt_v1',
      receipt_serializer_version:'canonical-json-utf8-v1',context_receipt_sha256:'0'.repeat(64),
      plan_context_policy:old.receipt.plan_context_policy,plan_basis:old.receipt.plan_basis,playable_target:null,
      source_authority:{schema_version:'dmb_native_corpus_authority_v1',managed_world_id:worldId,native_world_id:'native-world',
        binding_version:1,provisioning_id:null,revision_id:'rev:source-original',acquisition_epoch:4,
        domain_ref:{authority_id:'domain',revision:'1',descriptor_sha256:'e'.repeat(64)},
        profile_ref:{authority_id:'profile',revision:'1',descriptor_sha256:'f'.repeat(64)},
        scope:'gm_world_cross_campaign_source_inspection',role:'gm'},graph_capability:null,
      assembled_input:{assembler_version:'plan_source_jev_initial_v1',provider_model_name:'jev',provider_model_version:'1',
        tokenizer_name:'test',tokenizer_version:'1',provider_envelope_input_tokens:12,output_token_reserve:10,
        context_window_limit:100,included_history:[],assembled_input_sha256:'c'.repeat(64)}};
    const citation:import('../api/types').NativeBodyExcerptCitationV1={segment_index:0,text_sha256:hash,
      provider_attempt_id:turnId,envelope_sha256:'b'.repeat(64),read_event_id:turnId,catalog_sha256:'d'.repeat(64),
      source_artifact_id:'source:lanterns',native_source_revision_id:'rev:source-original',content_sha256:hash,
      excerpt_sha256:hash,section_id:'e'.repeat(64),selector_policy:'native_full_document_v1',source_name:'Lantern notes',
      section_title:'Full document',line_start:1,line_end:1};
    const context:import('../api/types').AgentPlanSourceContextResponseV1={schema:'dmb_agent_plan_source_context_response_v1',
      receipt,completion:{schema:'dmb_surface_evidence_completion_v5',surface_id:'plan',context_receipt_sha256:receipt.context_receipt_sha256,
        answer_basis:'mixed_evidence',answer_context_status:'source_grounded',answer_segments:[{kind:'source_passage_claim',text}],
        citation_map:null,source_citations:[],native_source_citations:[],native_body_citations:[citation]},
      execution:old.execution,delivery_replay:false,source_open_targets:[],evidence_anchor_statuses:[],related_recap_context_statuses:[]};
    if(change==='foreign-world')receipt.source_authority.managed_world_id='foreign';
    if(change==='extra-authority')Object.assign(receipt.source_authority,{campaign_id:'invented'});
    if(change==='graph-alias')Object.assign(receipt,{graph_authority:{graph_revision:'rev:source-original'}});
    if(change==='citation-family')Object.assign(citation,{app_source_revision_id:turnId});
    await resealPlanGraphContext(context);
    if(change==='digest')receipt.context_receipt_sha256='a'.repeat(64);
    const turn=policyHistoryTurn(1,turnId,'What do the native notes say?',text,context);
    const api=setupApi({...history('conversation-a',1,[]),schema:'dmb_agent_conversation_history_v2',turns:change==='fresh'?[]:[turn]} as WorldAgentConversationHistoryResponse);
    if(change==='fresh')vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockImplementation(async request=>{
      receipt.plan_context_policy=request.plan_context_policy!;
      receipt.plan_basis={...receipt.plan_basis,object_revision:request.primary_work.expected_revision,
        revision_n:request.primary_work.expected_revision_n,content_sha256:request.primary_work.expected_content_sha256};
      await resealPlanGraphContext(context);
      api.setCurrent(await historyV3('conversation-a',1,[withPersistedCorrelation(
        policyHistoryTurn(1,turnId,request.message,text,context,'completed',request),
        await expectedHistoryCorrelationKey(worldId,request.turn_id),turnId)]));
      const response=await policyResponse(request,'conversation-a',text);
      return {...response,answer:{...response.answer,graph_grounded:false},plan_context:context};
    });
    const open=vi.spyOn(liveApi,'getAgentNativeBodyExcerpt').mockResolvedValue({schema:'dmb_agent_native_body_excerpt_read_v2',
      world_id:worldId,turn_id:turnId,citation_index:0,citation,content:text,display_label:'Lantern notes'});
    await mountComponent();
    if(change==='fresh') {
      await screen.findByRole('textbox',{name:'Message DungeonBuddy'});
      ensureWorldGraphAskEnabled();
      fireEvent.change(screen.getByRole('textbox',{name:'Message DungeonBuddy'}),{target:{value:'What do the native notes say?'}});
      fireEvent.click(screen.getByRole('button',{name:'Send message'}));
      await screen.findByText(text);
    }
    if(!['exact','fresh'].includes(change)) {
      await screen.findByText(/invalid Graph-context receipt/);expect(open).not.toHaveBeenCalled();return;
    }
    await screen.findByText('What do the native notes say?');
    await waitForConversationReady();
    openLatestTurnDetails();
    fireEvent.click(screen.getByRole('button',{name:'Read source · Full document'}));
    await screen.findByRole('region',{name:'Opened source section'});
    expect(open).toHaveBeenCalledWith(worldId,turnId,0);
  });

  it.each(['exact','fresh','foreign-world','extra-query','foreign-campaign'])("rehydrates native-statement Plan history: %s",async change=>{
    const old=await planGraphContext('graph_grounded');
    const turnId='11111111-1111-4111-8111-111111111111',text='Source reports: an uncertain escape.',passage='A reports that B fled; uncertain.';
    const ref={authority_id:'domain',revision:'1',descriptor_sha256:'e'.repeat(64)};
    const authority:import('../api/types').NativePlanQueryAuthorityV1={schema:'dmb_native_plan_query_authority_v1',
      managed_world_id:worldId,native_world_id:'native-world',binding_version:1,revision_id:'rev:R',domain_ref:ref,profile_ref:ref,
      acquisition_epoch:4,role:'gm',scope_mode:'world',campaign_id:null,session_id:null};
    const receipt:import('../api/types').PlanNativeContextReceiptV1={schema:'dmb_plan_native_context_receipt_v1',
      receipt_serializer_version:'canonical-json-utf8-v1',context_receipt_sha256:'0'.repeat(64),
      plan_context_policy:old.receipt.plan_context_policy,plan_basis:old.receipt.plan_basis,playable_target:null,
      source_authority:{schema_version:'dmb_native_corpus_authority_v1',managed_world_id:worldId,native_world_id:'native-world',
        binding_version:1,provisioning_id:null,revision_id:'rev:R',acquisition_epoch:4,domain_ref:ref,profile_ref:ref,
        scope:'gm_world_cross_campaign_source_inspection',role:'gm'},graph_capability:null,
      assembled_input:{assembler_version:'plan_source_jev_initial_v1',provider_model_name:'jev',provider_model_version:'1',
        tokenizer_name:'test',tokenizer_version:'1',provider_envelope_input_tokens:12,output_token_reserve:10,
        context_window_limit:100,included_history:[],assembled_input_sha256:'c'.repeat(64)},
      native_query:{schema:'dmb_native_plan_query_v1',authority,question:'What was reported?',search_result_sha256:'f'.repeat(64),
        discovered_entity_ids:['ent:statement'],matches:[{statement_id:'ent:statement',discovered_entity_ids:['ent:statement'],
          discovery_assertion_ids:['assertion:summary'],campaign_id:'c1',logical_source:{namespace:'source',object_id:'recap'},
          episode:'episode-1',label:'Recap · episode-1'}],status:'complete',gap_codes:[],universal_absence_claimed:false}};
    const citation:import('../api/types').NativeStatementClauseCitationV1={segment_index:0,statement_id:'ent:statement',
      provider_attempt_id:turnId,envelope_sha256:'b'.repeat(64),context_receipt_sha256:receipt.context_receipt_sha256,
      managed_world_id:worldId,native_world_id:'native-world',campaign_id:'c1',read_revision_id:'rev:R',publication_revision_id:'rev:C',
      source_artifact_id:'source',source_revision_id:'source:1',body_sha256:'c'.repeat(64),start_byte:0,
      end_byte:new TextEncoder().encode(passage).length,clause_sha256:await sha256Hex(passage),semantic_digest:'d'.repeat(64)};
    const context:import('../api/types').AgentPlanNativeContextResponseV1={schema:'dmb_agent_plan_native_context_response_v1',receipt,
      completion:{schema:'dmb_surface_evidence_completion_v6',surface_id:'plan',context_receipt_sha256:receipt.context_receipt_sha256,
        answer_basis:'mixed_evidence',answer_context_status:'source_grounded',answer_segments:[{kind:'source_passage_claim',text}],
        citation_map:null,source_citations:[],native_source_citations:[],native_body_citations:[],native_clause_citations:[citation]},
      execution:old.execution,delivery_replay:false,source_open_targets:[],evidence_anchor_statuses:[],related_recap_context_statuses:[]};
    if(change==='foreign-world')authority.managed_world_id='foreign';
    if(change==='extra-query')Object.assign(receipt.native_query,{fallback_graph_revision:'invented'});
    if(change==='foreign-campaign')citation.campaign_id='foreign';
    await resealPlanGraphContext(context);citation.context_receipt_sha256=receipt.context_receipt_sha256;
    const turn=policyHistoryTurn(1,turnId,'What was reported?',text,context);
    const api=setupApi({...history('conversation-a',1,[]),schema:'dmb_agent_conversation_history_v2',turns:change==='fresh'?[]:[turn]} as WorldAgentConversationHistoryResponse);
    if(change==='fresh')vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockImplementation(async request=>{
      receipt.plan_context_policy=request.plan_context_policy!;
      receipt.plan_basis={...receipt.plan_basis,object_revision:request.primary_work.expected_revision,
        revision_n:request.primary_work.expected_revision_n,content_sha256:request.primary_work.expected_content_sha256};
      if(receipt.native_query.schema==='dmb_native_plan_query_v1')receipt.native_query.question=request.message;
      await resealPlanGraphContext(context);citation.context_receipt_sha256=receipt.context_receipt_sha256;
      api.setCurrent(await historyV3('conversation-a',1,[withPersistedCorrelation(
        policyHistoryTurn(1,turnId,request.message,text,context,'completed',request),
        await expectedHistoryCorrelationKey(worldId,request.turn_id),turnId)]));
      const response=await policyResponse(request,'conversation-a',text);
      return {...response,answer:{...response.answer,graph_grounded:false},plan_context:context};
    });
    const open=vi.spyOn(liveApi,'getAgentNativeSourceClause').mockResolvedValue({schema:'dmb_native_statement_clause_read_v1',
      world_id:worldId,turn_id:turnId,citation_index:0,citation,content:passage});
    await mountComponent();
    if(change==='fresh') {
      await screen.findByRole('textbox',{name:'Message DungeonBuddy'});ensureWorldGraphAskEnabled();
      fireEvent.change(screen.getByRole('textbox',{name:'Message DungeonBuddy'}),{target:{value:'What was reported?'}});
      fireEvent.click(screen.getByRole('button',{name:'Send message'}));await screen.findByText(text);
    }
    if(!['exact','fresh'].includes(change)) {
      await screen.findByText(/invalid Graph-context receipt/);expect(open).not.toHaveBeenCalled();return;
    }
    await screen.findByText('What was reported?');
    await waitForConversationReady();
    openLatestTurnDetails();
    fireEvent.click(screen.getByRole('button',{name:'Read source statement · c1'}));
    await screen.findByRole('region',{name:'Opened source section'});
    expect(open).toHaveBeenCalledWith(worldId,turnId,0);
  });

  it.each(['exact','fresh','provider-capacity','fresh-provider-capacity','request-admission','fresh-request-admission','delayed-request-admission','request-admission-root','producer','revision','extra','provenance','world','interrupted','mixed-approved','mixed-unclaimed','unavailable','question','mixed-approved-question','mixed-unclaimed-question'])("consumes shared native Plan context in ordinary conversation and history: %s",async change=>{
    const old=await planGraphContext('graph_grounded'),turnId='11111111-1111-4111-8111-111111111111';
    const fixture=change.includes('request-admission')?openingWire:sharedWire;
    const context=JSON.parse(JSON.stringify(fixture.context).replaceAll(fixture.context.receipt.work_context.plan_basis.world_id,worldId)) as import('../api/types').PlanSurfaceNativeContextResponseV1;
    const fresh=change==='fresh'||change==='fresh-provider-capacity'||change==='fresh-request-admission';
    const delayed=change==='delayed-request-admission';
    if(change.endsWith('provider-capacity')){
      context.receipt.assembled_input.context_window_limit=null;
      context.receipt.assembled_input.output_token_reserve=0;
    }
    const work=context.receipt.work_context;
    work.plan_basis=old.receipt.plan_basis;
    const question=context.receipt.native_query.schema!=='dmb_native_plan_query_unavailable_v1'?context.receipt.native_query.question:'';
    if(change==='unavailable'){
      context.receipt.native_query={schema:'dmb_native_plan_query_unavailable_v1',managed_world_id:worldId,reason:'native_graph_head_unavailable'};
      context.completion!.answer_context_status='insufficient_evidence';context.completion!.native_assertion_citations=[];
      context.completion!.answer_segments=[{kind:'limitation',code:'partial_retrieval',text:'The requested Graph evidence is unavailable.',question_phrase:null}];
    }
    const answer=context.completion!.answer_segments.map(s=>s.text).join('\n');
    const seal=async(turn:WorldAgentConversationHistoryTurnV2)=>{
      context.receipt.provenance_sha256=await sha256Hex(canonicalJson(turn.provenance));
      await resealPlanGraphContext(context);
      context.completion?.native_assertion_citations.forEach(c=>c.context_receipt_sha256=context.receipt.context_receipt_sha256);
    };
    const turn=policyHistoryTurn(1,turnId,question,answer,context);
    await seal(turn);
    if(change==='question'||change.endsWith('-question'))turn.user_text='An unrelated question about a different event.';
    const citation=context.completion!.native_assertion_citations[0]!;
    if(change==='request-admission-root'&&context.receipt.assembled_input.assembler_version==='native_plan_request_admission_v1')context.receipt.assembled_input.manifest_sha256='0'.repeat(64);
    if(change==='producer')citation.provider_attempt_id='00000000-0000-4000-8000-000000000001';
    if(change==='revision')citation.read_revision_id='rev:foreign';
    if(change==='extra')Object.assign(context,{source_open_targets:[]});
    if(change==='provenance')context.receipt.provenance_sha256='0'.repeat(64);
    if(change==='world')context.receipt.work_context.plan_basis.world_id='foreign';
    if(change==='interrupted'){
      turn.lifecycle_status='interrupted';turn.assistant_text=null;context.completion=null;
      context.execution={schema:'dmb_agent_plan_world_graph_execution_projection_v1',claimability:'blocked_unknown_or_sent',authorization_state:'outcome_unknown',automatic_redispatch:false};
    }
    let page:WorldAgentConversationHistoryResponse={...history('conversation-a',1,[]),schema:'dmb_agent_conversation_history_v2',turns:fresh?[]:[turn]};
    if(change.startsWith('mixed-')){
      const approved=change.startsWith('mixed-approved'),f=rulesAnswerFixture(approved?context:null);
      f.context.accepted_binding.world_id=worldId;f.context.accepted_binding.turn_id=turnId;
      f.context.accepted_binding.graph_used=approved;
      if(!approved){f.context.accepted_binding.base_disposition='unclaimed';f.context.unclaimed_context={schema:'dmb_agent_rules_unclaimed_context_v1',receipt:context.receipt,completion:null,execution:context.execution!,delivery_replay:false};}
      f.context.accepted_binding_sha256=fixtureHash(canonicalJson(f.context.accepted_binding));
      const {plan_context:_,...envelope}=turn;
      page={...history(f.context.accepted_binding.conversation_id,1,[]),schema:'dmb_agent_conversation_history_v4',turns:[{...envelope,schema:'dmb_agent_conversation_history_mixed_turn_v1',idempotency_key:turnId,lifecycle_status:'completed',assistant_text:f.answer,rules_context:f.context}]};
    }
    const api=setupApi(page,!delayed);
    const hydration=deferred<void>();
    if(delayed){const read=api.getHistory.getMockImplementation()!;api.getHistory.mockImplementation(async(...args)=>{await hydration.promise;return read(...args);});}
    const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn');
    if(fresh)post.mockImplementation(async request=>{
      work.plan_context_policy=request.plan_context_policy as import('../api/types').WorldPlanContextPolicyV2;
      work.plan_basis={...work.plan_basis,object_revision:request.primary_work.expected_revision,revision_n:request.primary_work.expected_revision_n,content_sha256:request.primary_work.expected_content_sha256};
      if(context.receipt.native_query.schema!=='dmb_native_plan_query_unavailable_v1')context.receipt.native_query.question=request.message;
      const row=policyHistoryTurn(1,turnId,request.message,answer,context,'completed',request);await seal(row);
      api.setCurrent(await historyV3('conversation-a',1,[withPersistedCorrelation(row,await expectedHistoryCorrelationKey(worldId,request.turn_id),turnId)]));
      const response = await policyResponse(request,'conversation-a',answer);
      return {...response,answer:{...response.answer,saved_statblocks:[]},plan_context:context};
    });
    const open=vi.spyOn(liveApi,'getAgentNativeAssertionSource').mockResolvedValue({...fixture.source,world_id:worldId,turn_id:turnId,citation});
    if(delayed){
      render(conversationElement());await waitForConversationReady(false);
      expect(await screen.findByText(answer)).toBeInTheDocument();expect(api.getHistory).not.toHaveBeenCalled();
      fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Keep this unsent draft'}});
      fireEvent.click(screen.getByText('Trace',{selector:'summary'}));
      await waitFor(()=>expect(api.getHistory).toHaveBeenCalledTimes(1));
      expect(screen.getByText(answer)).toBeInTheDocument();expect(open).not.toHaveBeenCalled();
      await act(async()=>hydration.resolve());
    }else await mountComponent();
    if(fresh){
      await screen.findByRole('textbox',{name:'Message DungeonBuddy'});ensureWorldGraphAskEnabled();
      fireEvent.change(screen.getByRole('textbox',{name:'Message DungeonBuddy'}),{target:{value:question}});
      fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    }
    if(!['exact','fresh','provider-capacity','fresh-provider-capacity','request-admission','fresh-request-admission','delayed-request-admission','interrupted','mixed-approved','mixed-unclaimed','unavailable'].includes(change)){
      await screen.findByText(/invalid Graph-context receipt/);expect(open).not.toHaveBeenCalled();return;
    }
    await screen.findByText(question);
    if(change==='interrupted'){
      expect(screen.queryByText(answer)).toBeNull();expect(open).not.toHaveBeenCalled();expect(post).not.toHaveBeenCalled();return;
    }
    if(change==='mixed-unclaimed'){
      await screen.findByText('Occupied 🦉 space is constrained.');expect(screen.queryByText(answer)).toBeNull();expect(open).not.toHaveBeenCalled();return;
    }
    if(change==='unavailable'){await screen.findByText(answer);expect(open).not.toHaveBeenCalled();return;}
    await screen.findByText(answer);
    expect(screen.getAllByText('Trace',{selector:'summary'})).toHaveLength(1);
    expect(screen.queryByText('Graph record details')).not.toBeInTheDocument();
    fireEvent.click(await screen.findByRole('button',{name:'Read Graph assertion source'}));
    await screen.findByRole('region',{name:'Opened source section'});
    expect(open).toHaveBeenCalledWith(worldId,turnId,0);
    if(delayed){expect(api.getHistory).toHaveBeenCalledTimes(1);expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Keep this unsent draft');}
  });

  it("rehydrates a cited session summary with its immutable original instead of a quote",async()=>{
    const context=await planGraphContext('graph_grounded');
    const turnId='11111111-1111-4111-8111-111111111111',text='No fight occurred; the next route remains open.';
    const body=await sha256Hex(text);
    context.completion={schema:'dmb_surface_evidence_completion_v4',surface_id:'plan',
      context_receipt_sha256:context.receipt.context_receipt_sha256,answer_basis:'mixed_evidence',
      answer_context_status:'authored_grounded',citation_map:null,source_citations:[],native_source_citations:[],
      answer_segments:[{kind:'session_summary',text:'The saved rehearsal left the next route unresolved.',supports:[{
        kind:'authored_excerpt',text,source_kind:'session',source_name:'Gate rehearsal — notes and reflections',
        source_handle:'q'+'a'.repeat(64),object_id:turnId,revision:'4',body_sha256:body,owner_sha256:'c'.repeat(64),
        block_handle:'b'+'d'.repeat(64),partition_version:'markdown_source_blocks_v1',byte_start:0,
        byte_end:new TextEncoder().encode(text).length,block_sha256:body,entry_identity:'e'.repeat(64),
        source_ordinal:0,entry_kind:'closing_reflections',element_id:null,checkpoint_content_sha256:'f'.repeat(64)}]}]};
    context.source_open_targets=[];context.evidence_anchor_statuses=[];context.related_recap_context_statuses=[];
    const turn=policyHistoryTurn(1,turnId,'What should we carry forward?','The saved rehearsal left the next route unresolved.',context);
    setupApi({...history('conversation-a',1,[]),schema:'dmb_agent_conversation_history_v2',turns:[turn]} as WorldAgentConversationHistoryResponse);
    await mountComponent();
    const summary=await screen.findByLabelText('Saved session summary');
    expect(summary.textContent).toContain('next route unresolved');
    const link=within(summary).getByRole('link',{name:'1'});
    expect(link.getAttribute('href')).toContain('evidence_revision=4#source-0-');
    expect(link).toHaveAttribute('title','Gate rehearsal — notes and reflections · Closing reflections');
    expect(summary.querySelector('blockquote')).toBeNull();
    expect(screen.queryByText(/invalid Graph-context receipt/)).not.toBeInTheDocument();
  });

  it.each(['valid','conversation','provenance','receipt','completion','world']
    .flatMap(mutation => [['historical',mutation],['shared',mutation]] as const))(
    'rehydrates %s Build page draft history with exact bindings: %s',async (format,mutation)=>{
      const c=structuredClone(pendingBuildWire) as any;
      const chat=c.receipt.conversation_observation.conversation_id;
      const turnId='11111111-1111-4111-8111-111111111111';
      const question='Create a new page titled "Maelthor" from the context we just discussed. Do not search again.';
      const answer=c.completion.answer_segments.map((row:any)=>row.text).join('\n');
      const turn=makeTurn(1,turnId,question,answer,'build');
      c.receipt.work_context.source_basis={world_id:worldId,document_id:'other-work',registry_revision:3,
        content_sha256:contentSha256,visibility:'internal'};
      c.receipt.source_observation.managed_world_id=worldId;
      turn.provenance.primary_work={...turn.provenance.primary_work,revision:'3',content_sha256:contentSha256};
      c.receipt.provenance_sha256=await sha256Hex(canonicalJson(turn.provenance));
      const observation=c.receipt.conversation_observation;
      const source=c.receipt.source_observation;
      if(format==='shared'){
        c.schema='dmb_agent_surface_native_context_response_v1';
        c.receipt.schema='dmb_surface_native_context_receipt_v1';
        c.receipt.native_query={schema:'dmb_native_build_request_query_v1',question,
          conversation_observation:observation};
        c.receipt.source_authority=source;
        delete c.receipt.conversation_observation;
        delete c.receipt.source_observation;
      }
      const {context_receipt_sha256:_old,...payload}=c.receipt;
      c.receipt.context_receipt_sha256=await sha256Hex(canonicalJson(payload));
      c.completion.context_receipt_sha256=c.receipt.context_receipt_sha256;
      if(mutation==='conversation'){
        observation.conversation_id='22222222-2222-4222-8222-222222222222';
        const {context_receipt_sha256:_oldChat,...changedPayload}=c.receipt;
        c.receipt.context_receipt_sha256=await sha256Hex(canonicalJson(changedPayload));
        c.completion.context_receipt_sha256=c.receipt.context_receipt_sha256;
      }
      if(mutation==='provenance')turn.provenance.surface_instance_id='changed';
      if(mutation==='receipt')c.receipt.context_receipt_sha256='0'.repeat(64);
      if(mutation==='completion')c.completion=null;
      if(mutation==='world')source.managed_world_id='foreign';
      setupApi({...history(chat,1,[]),schema:'dmb_agent_conversation_history_v2',
        turns:[{...turn,knowledge_context:c}]} as WorldAgentConversationHistoryResponse);
      await mountComponent();
      if(mutation==='valid'){
        expect(await screen.findByText(question)).toBeInTheDocument();
        expect(screen.queryByText(/invalid Graph-context receipt/)).not.toBeInTheDocument();
        expect(screen.getByText(/Authored note context: Maelthor stands/)).toBeInTheDocument();
      }else expect(await screen.findByText(/invalid Graph-context receipt/)).toBeInTheDocument();
    });

  it.each([false,true])("rehydrates source-only Build history and opens its exact passage separately from the Prompt (named=%s)", async named => {
    const context = await planGraphContext("graph_grounded");
    const { plan_basis: _basis, plan_context_policy: _policy, playable_target: _target, ...receipt } = context.receipt;
    const turnId = "11111111-1111-4111-8111-111111111111";
    const passage = "The tower watches the river.";
    const passageHash = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(passage))), b => b.toString(16).padStart(2, "0")).join("");
    const citation = {...(named ? {source_name:"River Watch — synthetic source"} : {}),segment_index: 0, text_sha256: passageHash, provider_attempt_id: turnId,
      envelope_sha256: "c".repeat(64), read_event_id: turnId, receipt: {
        source_read_id: "source-read", anchor_id: "anchor", evidence_ref_id: "evidence",
        source_artifact_id: "artifact", source_revision_id: "revision", outcome: "enough" as const,
        content_sha256: passageHash, line_start: 1, line_end: 1, returned_chars: passage.length,
        truncated: false as const, evidence_sufficiency_status: "sufficient" as const}};
    const knowledge = { schema: "dmb_build_graph_context_response_v1" as const, saved_source_name: null,
      receipt: {...receipt, schema: "dmb_build_graph_context_receipt_v1" as const,
        source_basis: {world_id: worldId, document_id: "other-work", registry_revision: 1, content_sha256: contentSha256, visibility: "internal" as const},
        graph_authority: {...receipt.graph_authority, admissibility_version: "gm-v1"}},
      completion: {schema: named ? "dmb_build_graph_completion_v3" as const : "dmb_build_graph_completion_v2" as const, context_receipt_sha256: receipt.context_receipt_sha256,
        answer_basis: "opened_source_passages" as const, answer_context_status: "source_grounded" as const,
        answer_segments: [{kind: "source_passage_claim" as const, text: passage}], citation_map: null, source_citations: [citation]},
      execution: null, delivery_replay: true, source_open_targets: [], evidence_anchor_statuses: [], related_recap_context_statuses: []};
    const {context_receipt_sha256: _oldHash, ...receiptForHash} = knowledge.receipt;
    const digest = await sha256Hex(canonicalJson(receiptForHash));
    knowledge.receipt.context_receipt_sha256 = digest;
    knowledge.completion.context_receipt_sha256 = digest;
    const turn = makeTurn(1, turnId, "What does the lore say?", passage, "build");
    turn.provenance.primary_work = {...turn.provenance.primary_work, revision: "1", content_sha256: contentSha256};
    turn.provenance.supporting_work = [
      ["dmb_build_source_visibility_v1", "internal", "1"],
      ["dmb_build_graph_binding_v1", receipt.graph_authority.native_world_id, String(receipt.graph_authority.binding_version)],
      ["world_graph_revision", receipt.graph_authority.native_world_id, receipt.graph_authority.graph_revision],
    ].map(([kind, object_id, revision]) => ({resolution: "resolved", kind, object_id, revision,
      content_sha256: null, object_revision: null, work_revision_id: null, revision_n: null}));
    setupApi({...history("conversation-a", 1, []), schema: "dmb_agent_conversation_history_v2",
      turns: [{...turn, knowledge_context: knowledge}]} as WorldAgentConversationHistoryResponse);
    const open = vi.spyOn(liveApi, "getAgentSourcePassage").mockResolvedValue({
      schema: "dmb_agent_source_passage_read_v1", target: {schema: "dmb_agent_source_passage_open_target_v1",
        kind: "source_passage", world_id: worldId, turn_id: turnId, citation_index: 0}, citation, content: passage});
    await mountComponent();
    expect(await screen.findByText("What does the lore say?")).toBeInTheDocument();
    expect(screen.getByLabelText("Answer sources")).toHaveTextContent(/^Sources$/);
    expect(open).not.toHaveBeenCalled();
    openLatestTurnDetails();
    fireEvent.click(within(screen.getByText("Trace", {selector: "summary"}).closest("details")!).getByRole("button", {name: named ? "Read River Watch — synthetic source · lines 1–1" : "Read passage 1"}));
    await screen.findByRole("region", {name: "Opened source passage"});
    expect(open).toHaveBeenCalledWith(worldId, turnId, 0);
    expect(screen.queryByRole("tab", {name: "The Prompt"})).not.toBeInTheDocument();
  });

  it("renders retained Build suggestion content in Plan without exposing page-write controls", async () => {
    const turnId="11111111-1111-4111-8111-111111111111";
    const acknowledgement="A preview is ready. Review it before inserting it into the page. Nothing has been saved or published.";
    setupApi(history("conversation-a",1,[makeTurn(1,turnId,"Develop the old bath house.",acknowledgement,"build")]));
    const list=vi.spyOn(buildProposalApi,"listBuildProposals").mockResolvedValue([{
      schema_version:'dmb_build_document_proposal_v1',action_id:'proposal',
      reservation:{idempotency_key:'proposal',conversation_id:'conversation-a',expected_pointer_revision:1,
        basis:{world_id:worldId,document_id:'original-build-page',registry_revision:1,content_sha256:contentSha256,
          draft_sha256:'b'.repeat(64),editor_sha256:'e'.repeat(64),visibility:'internal',caret:1,draft_generation:0,selection_generation:0},
        instruction:'Develop the bath house',origin:{client_turn_id:'client',durable_turn_id:turnId,turn_attempt:1,broker_operation_id:'op',arguments_sha256:'a'.repeat(64)}},
      request_fingerprint:'c'.repeat(64),after_turn_sequence:1,revision:1,state:'proposed',created_at:'',updated_at:'',claim_expires_at:'',
      authorization:null,failure_code:null,inserted_in_draft:false,
      proposal:{replacement_markdown:'## The bath house welcomes you\nThe towel bows politely.',summary:'Bath house',assumptions:[]}
    }]);
    await mountComponent();
    const suggestion=await screen.findByRole('region',{name:'Page suggestion'});
    expect(within(suggestion).getByText('The towel bows politely.')).toBeInTheDocument();
    expect(screen.queryByText(acknowledgement)).not.toBeInTheDocument();
    expect(within(suggestion).getByRole('heading',{name:'The bath house welcomes you'})).toBeInTheDocument();
    expect(screen.queryByRole('button',{name:'Review suggestion on page'})).not.toBeInTheDocument();
    expect(within(suggestion).getByText('Open its original page to review this suggestion.')).toBeInTheDocument();
    expect(list).toHaveBeenCalledTimes(1);
  });

  it("rehydrates an owned page proposal without calling it Graph grounded", async () => {
    const context = await planGraphContext("graph_grounded");
    const { plan_basis: _basis, plan_context_policy: _policy, playable_target: _target, ...receipt } = context.receipt;
    const turnId = "11111111-1111-4111-8111-111111111111";
    const passage = "A preview is ready. Review it before inserting it into the page. Nothing has been saved or published.";
    const knowledge = { schema: "dmb_build_graph_context_response_v1" as const, saved_source_name: null,
      receipt: {...receipt, schema: "dmb_build_graph_context_receipt_v1" as const,
        source_basis: {world_id: worldId, document_id: "other-work", registry_revision: 1, content_sha256: contentSha256, visibility: "internal" as const},
        graph_authority: {...receipt.graph_authority, admissibility_version: "gm-v1"}},
      completion: {schema: "dmb_build_authoring_completion_v1" as const, context_receipt_sha256: receipt.context_receipt_sha256,
        answer_basis: "prepared_page_proposal" as const, answer_context_status: "proposal_ready" as const,
        answer_segments: [{kind: "connective" as const, text: passage}], citation_map: null,
        action_id: turnId, provider_attempt_id: turnId, reservation_sha256: "c".repeat(64),
        proposal_result_sha256: "d".repeat(64), envelope_sha256: "e".repeat(64)},
      execution: null, delivery_replay: true, source_open_targets: [], evidence_anchor_statuses: [], related_recap_context_statuses: []};
    const {context_receipt_sha256: _oldHash, ...receiptForHash} = knowledge.receipt;
    const digest = await sha256Hex(canonicalJson(receiptForHash));
    knowledge.receipt.context_receipt_sha256 = digest;
    knowledge.completion.context_receipt_sha256 = digest;
    const turn = makeTurn(1, turnId, "Please add an invented NPC.", passage, "build");
    turn.provenance.primary_work = {...turn.provenance.primary_work, revision: "1", content_sha256: contentSha256};
    turn.provenance.supporting_work = [
      ["dmb_build_source_visibility_v1", "internal", "1"],
      ["dmb_build_graph_binding_v1", receipt.graph_authority.native_world_id, String(receipt.graph_authority.binding_version)],
      ["world_graph_revision", receipt.graph_authority.native_world_id, receipt.graph_authority.graph_revision],
    ].map(([kind, object_id, revision]) => ({resolution: "resolved", kind, object_id, revision,
      content_sha256: null, object_revision: null, work_revision_id: null, revision_n: null}));
    setupApi({...history("conversation-a", 1, []), schema: "dmb_agent_conversation_history_v2",
      turns: [{...turn, knowledge_context: knowledge}]} as WorldAgentConversationHistoryResponse);
    await mountComponent();
    expect(await screen.findByText("Please add an invented NPC.")).toBeInTheDocument();
    expect(screen.queryByText(passage)).not.toBeInTheDocument();
    expect(screen.getByText("Open the suggestion’s original page to review it.")).toBeInTheDocument();
    expect(screen.getByLabelText("Answer sources")).toHaveAttribute("title", "Authored page suggestion; review and placement are managed on the page.");
    expect(turn.assistant_text).toBe(passage);
    expect(knowledge.completion.answer_segments[0].text).toBe(passage);
    expect(screen.getByLabelText("Answer sources")).toHaveTextContent(/^Page proposal$/);
    expect(screen.queryByText("World + Source")).not.toBeInTheDocument();
  });

  it("loads the latest page, merges older turns by durable ID, and preserves server ordering", async () => {
    const api = setupApi(history("conversation-a", 5, [
      makeTurn(2, "turn-2", "Middle question", "Middle answer"),
      makeTurn(3, "turn-3", "Newest question", "Newest answer", "build"),
    ], 2));
    api.setOlder(history("conversation-a", 5, [
      makeTurn(1, "turn-1", "Oldest question", "Oldest answer"),
      makeTurn(2, "turn-2", "Middle question", "Middle answer"),
    ]));

    await mountComponent();
    expect(await screen.findByText("Newest question")).toBeInTheDocument();
    expect(screen.getByText(/Historical surface: build/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Load earlier messages" }));
    expect(await screen.findByText("Oldest question")).toBeInTheDocument();
    await waitFor(() => expect(screen.getAllByText("Middle question")).toHaveLength(1));
    expect(api.historyCalls).toEqual([
      { limit: 50, beforeSequence: undefined, signal: expect.any(AbortSignal) },
      { limit: 50, beforeSequence: 2, signal: expect.any(AbortSignal) },
    ]);
    const transcript = screen.getByRole("region", { name: "World conversation transcript" });
    const renderedTurns = Array.from(transcript.querySelectorAll("article"))
      .map((article) => article.getAttribute("data-sequence"));
    expect(renderedTurns).toEqual(["1", "2", "3"]);
  });

  it("keeps the reader anchored when older turns are prepended to the continuous transcript", async () => {
    const api = setupApi(history("conversation-a", 5, [
      makeTurn(2, "turn-2", "Middle question", "Middle answer"),
      makeTurn(3, "turn-3", "Newest question", "Newest answer", "build"),
    ], 2));
    api.setOlder(history("conversation-a", 5, [
      makeTurn(1, "turn-1", "Oldest question", "Oldest answer"),
      makeTurn(2, "turn-2", "Middle question", "Middle answer"),
    ]));

    const viewport = document.createElement("div");
    const messageHost = document.createElement("div");
    viewport.append(messageHost);
    Object.defineProperties(viewport, {
      clientHeight: { configurable: true, value: 120 },
      scrollHeight: {
        configurable: true,
        get: () => {
          const visibleTurns = [...messageHost.querySelectorAll("article")].filter((article) => {
            const disclosure = article.closest("details");
            return !disclosure || disclosure.open;
          });
          return 200 + visibleTurns.length * 80;
        },
      },
    });
    document.body.append(viewport);

    render(conversationElement({
      presentationHosts: { header: null, context: null, messages: messageHost, composer: null },
    }));
    expect(await screen.findByText("Newest question")).toBeInTheDocument();
    viewport.scrollTop = 40;
    const beforeScrollHeight = viewport.scrollHeight;

    fireEvent.click(screen.getByRole("button", { name: "Load earlier messages" }));
    expect(await screen.findByText("Oldest question")).toBeInTheDocument();
    const addedHeight = viewport.scrollHeight - beforeScrollHeight;
    expect(addedHeight).toBe(80);
    expect(viewport.scrollTop).toBe(40 + addedHeight);
    viewport.remove();
  });

  it("keeps the newer v2 receipt and execution sidecar when an older page repeats the same turn", async () => {
    const latestContext = await planGraphContext("graph_grounded", {
      execution: {
        schema: "dmb_agent_plan_world_graph_execution_projection_v1",
        claimability: "completed", authorization_state: "response_received", automatic_redispatch: false,
      },
    });
    const staleContext = await planGraphContext("plan_only_insufficient_evidence", {
      execution: {
        schema: "dmb_agent_plan_world_graph_execution_projection_v1",
        claimability: "safe_to_reclaim_without_dispatch", authorization_state: "none", automatic_redispatch: false,
      },
    });
    const latestTurn = policyHistoryTurn(2, "shared-policy-turn", "Was the gate watched?", "The western gate is watched.", latestContext);
    const staleDuplicate: WorldAgentConversationHistoryTurnV2 = {
      ...latestTurn,
      plan_context: staleContext,
    };
    const api = setupApi(await historyV2("conversation-a", 5, [latestTurn], 2));
    api.setOlder(await historyV2("conversation-a", 5, [
      makeTurn(1, "legacy-before-policy", "What is the opening?", "A saved-plan opening."),
      staleDuplicate,
    ]));

    render(conversationElement());
    expect(await screen.findByText("Grounded in World Graph evidence.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Load earlier messages" }));
    expect(await screen.findByText("A saved-plan opening.")).toBeInTheDocument();
    await waitFor(() => expect(screen.getAllByText("The western gate is watched.")).toHaveLength(2));
    expect(await screen.findByText("Grounded in World Graph evidence.")).toBeInTheDocument();
    expect(screen.queryByText(/No sufficient World Graph evidence was available/)).not.toBeInTheDocument();
    const transcript = screen.getByRole("region", { name: "World conversation transcript" });
    expect(transcript.querySelectorAll('[data-sequence="2"]')).toHaveLength(1);
  });

  it("unlocks older paging after navigation invalidates a pending page and discards its stale response", async () => {
    const oldLatest = history("conversation-a", 5, [
      makeTurn(3, "turn-3", "Current A turn", "A answer"),
    ], 3);
    const movedPointer = history("conversation-b", 6, [
      makeTurn(2, "turn-b2", "Fresh B turn", "Fresh answer"),
    ], 2);
    const api = setupApi(oldLatest);
    let releaseStalePage!: (value: WorldAgentConversationHistoryResponseV1) => void;
    const stalePage = new Promise<WorldAgentConversationHistoryResponseV1>((resolve) => { releaseStalePage = resolve; });
    api.setOlderHandler(() => stalePage);
    vi.spyOn(liveApi, "postWorldAgentNewConversation").mockImplementation(async (_world, request) => {
      api.setCurrent(movedPointer);
      return {
        schema: "dmb_agent_new_conversation_response_v1",
        world_id: worldId,
        conversation_id: "conversation-b",
        active_conversation_id: "conversation-b",
        pointer_revision: request.expected_pointer_revision + 1,
      } as any;
    });

    await mountComponent();
    expect(await screen.findByText("Current A turn")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Load earlier messages" }));
    await waitFor(() => expect(api.historyCalls.some((call) => call.beforeSequence === 3)).toBe(true));

    const abandonedPage = api.historyCalls.find(call => call.beforeSequence === 3)?.signal;
    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    expect(await screen.findByText("Fresh B turn")).toBeInTheDocument();
    expect(abandonedPage?.aborted).toBe(true);
    expect(api.historyCalls).toContainEqual({ limit: 50, beforeSequence: undefined, signal: expect.any(AbortSignal) });

    await act(async () => {
      releaseStalePage(history("conversation-a", 5, [
        makeTurn(1, "stale-a-page", "Stale older page", "Must be discarded"),
      ], null));
    });
    expect(screen.queryByText("Stale older page")).not.toBeInTheDocument();
    const olderButton = screen.getByRole("button", { name: "Load earlier messages" });
    await waitFor(() => expect(olderButton).toBeEnabled());

    api.setOlderHandler(async () => history("conversation-b", 6, [
      makeTurn(1, "turn-b1", "Fresh older B turn", "Older B answer"),
    ], null));
    fireEvent.click(olderButton);
    expect(await screen.findByText("Fresh older B turn")).toBeInTheDocument();
    expect(api.historyCalls).toContainEqual({ limit: 50, beforeSequence: 2, signal: expect.any(AbortSignal) });
  });

  it("keeps Diagnostics selected while the saved turn loads", async () => {
    const context = await planGraphContext("graph_grounded");
    const api = setupApi({ ...history("conversation-a", 4, []), schema: "dmb_agent_conversation_history_v2",
      turns: [policyHistoryTurn(1, "turn-trace", "Question", "Answer", context)] }, false);
    render(conversationElement());
    await screen.findByText("Question");
    await waitForConversationReady(false);
    const gate = deferred<void>();
    const read = api.getHistory.getMockImplementation()!;
    api.getHistory.mockImplementationOnce(async (...args) => {
      await gate.promise;
      return read(...args);
    });
    fireEvent.click(screen.getByText("Trace", {selector: "summary"}));
    await screen.findByText("Loading reply details…");
    expect(screen.queryByRole("button", {name: "Show citations"})).not.toBeInTheDocument();
    const diagnostics = screen.getByRole("tab", {name: "Diagnostics"});
    diagnostics.focus();
    fireEvent.click(diagnostics);
    gate.resolve();
    await waitFor(() => expect(screen.queryByText("Loading reply details…")).not.toBeInTheDocument());
    expect(screen.queryByText("Retry details")).not.toBeInTheDocument();
    expect(screen.getByRole("tab", {name: "Diagnostics", selected: true})).toBe(diagnostics);
    expect(diagnostics).toHaveFocus();
    expect(liveApi.getWorldAgentTurnContextTrace).toHaveBeenCalledTimes(1);
  });

  it("loads the persisted execution trace only when the turn Debug is expanded", async () => {
    const context = await planGraphContext("graph_grounded");
    setupApi({ ...history("conversation-a", 4, []), schema: "dmb_agent_conversation_history_v2",
      turns: [policyHistoryTurn(1, "turn-trace", "Question", "Answer", context)] }, false);
    const loadTrace = vi.mocked(liveApi.getWorldAgentTurnContextTrace).mockResolvedValue({
      schema: "dmb_agent_turn_context_trace_response_v1", world_id: worldId, turn_id: "turn-trace",
      attempts: [{ schema: "dmb_turn_context_trace_v1", trace_id: "trace", world_id: worldId,
        turn_id: "turn-trace", conversation_id: "conversation-a", attempt: 1, execution_start_sequence: 0,
        started_at: "2026-10-13T00:00:00Z", closed_at: "2026-10-13T00:00:01Z", terminal_status: "completed",
        capture_status: "complete", capture_failure_code: null, observations: [{kind: "provider_call", sequence: 0,
          elapsed_ms: 1000, provider: "openai-api", model: "trace-model", outcome: "response_received", input_tokens: 42, output_tokens: 7}] }],
    });
    render(conversationElement());
    await screen.findByText("Question");
    await waitForConversationReady(false);
    expect(loadTrace).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText("Trace"));
    await screen.findByRole("tab", { name: "Execution timeline" });
    fireEvent.click(screen.getByRole("tab", { name: "Execution timeline" }));
    await screen.findByText("Ask the answer writer");
    fireEvent.click(screen.getByRole("tab", { name: "Diagnostics" }));
    await screen.findByText(/trace-model/);
    expect(screen.getByText(/Provider-reported usage: 42 input · 7 output/)).toBeInTheDocument();
    expect(loadTrace).toHaveBeenCalledWith(worldId, "turn-trace", expect.any(AbortSignal));
    openLatestTurnDetails();
    fireEvent.click(screen.getByRole("tab", { name: "Prompt" }));
    await screen.findByText(/No complete request was captured for this call/);
    expect(loadTrace).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByText("Trace"));
    fireEvent.click(screen.getByText("Trace"));
    expect(loadTrace).toHaveBeenCalledTimes(1);
  });

  it("keeps frozen-receipt status out of the chat and tucks it under Debug", async () => {
    const api = setupApi(history("conversation-a", 4, []), false);
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      const pendingTurn = historyTurnForAsk(request, "");
      pendingTurn.assistant_text = null;
      pendingTurn.lifecycle_status = "running";
      api.setCurrent(history("conversation-a", 4, [pendingTurn]));
      throw new Error("Plan Graph delivery stopped after its receipt was frozen.");
    });
    render(conversationElement());
    await waitForConversationReady(false);
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Query the graph about Mirathorn." } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText("Query the graph about Mirathorn.")).toBeInTheDocument();
    expect(screen.queryByText("No answer has been saved yet.")).not.toBeInTheDocument();
    expect(screen.queryByText("Buddy is working on this reply…")).not.toBeInTheDocument();
    const deliveryDiagnostic = screen.getByText(/Delivery · The outcome of this Ask is uncertain/);
    expect(deliveryDiagnostic).not.toBeVisible();
    const disclosure = deliveryDiagnostic.closest("details");
    expect(disclosure).not.toBeNull();
    fireEvent.click(within(disclosure!).getByText("Details"));
    expect(deliveryDiagnostic).toBeVisible();
    expect(screen.queryByText("Buddy is working on this reply…")).not.toBeInTheDocument();
    expect(screen.getByRole("article", { name: "Submitted message" })).toHaveTextContent("Query the graph about Mirathorn.");
    expect(postAsk).toHaveBeenCalledTimes(1);
  });

  it("keeps an uncertain Graph Ask in recovery when the Plan basis changes", async () => {
    const api = setupApi(history("00000000-0000-4000-8000-000000000226", 4, []));
    const thread = legacyThread();
    const localKey = threadStorageKey(namespace, legacyThreadId);
    const legacyBytes = JSON.stringify(thread);
    localStorage.setItem(localKey, legacyBytes);
    harness.agent.activeThread = thread;

    const createObjectUrl = vi.fn(() => "blob:legacy-export");
    const revokeObjectUrl = vi.fn();
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    const oldCreate = Object.getOwnPropertyDescriptor(URL, "createObjectURL");
    const oldRevoke = Object.getOwnPropertyDescriptor(URL, "revokeObjectURL");
    Object.defineProperty(URL, "createObjectURL", { configurable: true, value: createObjectUrl });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revokeObjectUrl });

    const sent: WorldPlanAgentTurnRequestV1[] = [];
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      expect(pendingAskKeys()).toHaveLength(1);
      sent.push(request);
      if (sent.length === 1) {
        api.setCurrent(history("00000000-0000-4000-8000-000000000227", 6, [
          makeTurn(1, "turn-c1", "Current C question", "Current C answer"),
        ]));
        throw new Error("connection reset after dispatch");
      }
      throw new Error("Graph-context Ask must not be reposted from browser recovery");
    });

    const first = await mountComponent();
    ensureWorldGraphAskEnabled();
    fireEvent.click(screen.getByText("Advanced details"));
    expect(await screen.findByRole("region", { name: "Local-only legacy Plan history" })).toBeInTheDocument();
    expect(screen.getByText("Legacy only fact")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Export local history JSON" }));
    expect(createObjectUrl).toHaveBeenCalledWith(expect.objectContaining({ type: "application/json" }));
    await waitFor(() => expect(revokeObjectUrl).toHaveBeenCalledWith("blob:legacy-export"));
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "What is the plan?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    expect(await screen.findByText(/outcome of this Ask is uncertain/)).toBeInTheDocument();

    const storedKey = pendingAskKeys()[0]!;
    const storedRaw = localStorage.getItem(storedKey)!;
    const storedEnvelope = JSON.parse(storedRaw);
    expect(storedEnvelope.request).toEqual(sent[0]);
    expect(storedEnvelope.origin).toMatchObject({
      worldId,
      documentId,
      objectRevision: 7,
      workRevisionId,
      revisionN: 1,
      contentSha256,
      pointerRevision: 4,
      conversationId: "00000000-0000-4000-8000-000000000226",
    });
    expect(storedEnvelope.request).not.toHaveProperty("work_revision_id");
    expect(JSON.stringify(storedEnvelope.request)).not.toContain(workRevisionId);
    expect(localStorage.getItem(localKey)).toBe(legacyBytes);
    expect(harness.agent.updateThread).not.toHaveBeenCalled();

    first.unmount();
    api.setPlanBasis({
      ...committedRevision(),
      object_revision: 8,
      work_revision_id: "00000000-0000-4000-8000-000000000012",
      revision_n: 2,
      content_sha256: "b".repeat(64),
      markdown: "# Changed Plan",
    });
    harness.host = document.createElement("div");
    document.body.appendChild(harness.host);
    await mountComponent(8);
    expect(await screen.findByText("Current C question")).toBeInTheDocument();
    const recovery = await screen.findByText("Saved request recovery · 1");
    expect(screen.queryByText(/Needs attention ·/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();
    fireEvent.click(recovery);
    fireEvent.click(screen.getByText(`Graph Ask · ${sent[0]!.turn_id}`));
    expect(await screen.findByText(/Saved World history has not confirmed this Ask/)).toBeInTheDocument();
    expect(screen.getByText(/Refresh checks its original conversation and Plan basis without reposting it/)).toBeInTheDocument();
    expect(api.getPlanBasis).toHaveBeenCalledTimes(1);
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(sent).toHaveLength(1);
    expect(localStorage.getItem(storedKey)).toBe(storedRaw);
    expect(pendingAskKeys()).toEqual([storedKey]);
    expect(screen.getByText("Current C answer")).toBeInTheDocument();
    expect(localStorage.getItem(localKey)).toBe(legacyBytes);
    expect(harness.agent.updateThread).not.toHaveBeenCalled();

    if (oldCreate) Object.defineProperty(URL, "createObjectURL", oldCreate);
    else delete (URL as any).createObjectURL;
    if (oldRevoke) Object.defineProperty(URL, "revokeObjectURL", oldRevoke);
    else delete (URL as any).revokeObjectURL;
  });

  it("does not dispatch Ask when browser storage cannot save the exact recovery envelope", async () => {
    setupApi(history("conversation-a", 4, []));
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
    const originalSetItem = Storage.prototype.setItem;
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (key, value) {
      if (key.startsWith("dmb:world-plan-pending-ask:v1:")) throw new Error("quota exceeded");
      return originalSetItem.call(this, key, value);
    });

    await mountComponent();
    await waitForConversationReady();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Do not lose this request" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/Ask was not sent because its recovery envelope could not be saved/)).toBeInTheDocument();
    expect(postAsk).not.toHaveBeenCalled();
  });

  it("keeps an auth-rejected Ask pending while reconnecting and checking history without reposting", async () => {
    const api = setupApi(history("conversation-a", 4, []));
    const requests: WorldPlanAgentTurnRequestV1[] = [];
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      requests.push(request);
      if (requests.length === 1) throw new liveApi.LiveApiError("Unauthorized", 401);
      api.setCurrent(history("conversation-a", 4, [
        makeTurn(1, request.turn_id, request.message, "Authorized retry answer"),
      ]));
      return agentResponse(request, "conversation-a", "Authorized retry answer") as any;
    });

    await mountComponent();
    await waitForConversationReady();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Keep this exact ask" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/Local authorization was rejected/)).toBeInTheDocument();
    expect(pendingAskKeys()).toHaveLength(1);
    expect(postAsk).toHaveBeenCalledTimes(1);
    const savedRequest = JSON.parse(localStorage.getItem(pendingAskKeys()[0]!)!).request;

    expect(screen.getByRole("button", { name: "Open Settings" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Connect local session", hidden: true })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open Settings" }));
    expect(screen.getByRole("button", { name: "Connect local session" })).toBeVisible();
    vi.spyOn(liveApi, "connectNativeGraphSession").mockResolvedValue("test-csrf");
    fireEvent.click(screen.getByRole("button", { name: "Connect local session" }));
    expect(await screen.findByText(/Local Agent and Graph session active/)).toBeInTheDocument();
    const reads = api.historyCalls.length;
    fireEvent.click(screen.getByRole("button", { name: "Refresh World history" }));
    await waitFor(() => expect(api.historyCalls.length).toBeGreaterThan(reads));
    expect(screen.queryByRole("button",{name:"Retry saved Ask"})).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(requests).toEqual([savedRequest]);
    expect(pendingAskKeys()).toHaveLength(1);
  });

  it("starts exactly one fresh conversation while the old resolution is unavailable", async () => {
    const api = setupApi(history("conversation-a", 10, [
      makeTurn(1, "turn-a", "Earlier question", "Earlier answer"),
    ]));
    vi.spyOn(liveApi, "postWorldCommandResolution").mockRejectedValue(new Error("offline"));
    const requests: any[] = [];
    const postNew = vi.spyOn(liveApi, "postWorldAgentNewConversation").mockImplementation(async (_world, request) => {
      expect(pendingCommandKeys()).toHaveLength(requests.length + 1);
      requests.push(request);
      if (requests.length === 1) throw new Error("connection lost after command");
      api.setCurrent(history("conversation-b", 11, []));
      return {
        schema: "dmb_agent_new_conversation_response_v1",
        world_id: worldId,
        conversation_id: "conversation-b",
        active_conversation_id: "conversation-b",
        pointer_revision: 11,
      } as any;
    });

    await mountComponent();
    expect(await screen.findByText("Earlier question")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    expect(await screen.findByText(/command outcome is uncertain/)).toBeInTheDocument();
    const storedCommand = JSON.parse(localStorage.getItem(pendingCommandKeys()[0]!)!);
    expect(storedCommand.request).toEqual(requests[0]);
    expect(requests[0]).toMatchObject({
      schema: "dmb_agent_new_conversation_v1",
      expected_pointer_revision: 10,
      expected_active_conversation_id: "conversation-a",
    });

    expect(screen.queryByRole("button", { name: "Retry saved New Conversation command" })).toBeNull();
    const plus = screen.getByRole("button", { name: "New conversation" });
    await waitFor(() => expect(plus).toBeEnabled());
    fireEvent.click(plus);
    fireEvent.click(plus);
    await waitFor(() => expect(postNew).toHaveBeenCalledTimes(2));
    await waitForConversationReady();
    expect(requests[1]).toEqual({...requests[0], command_id: expect.not.stringMatching(requests[0].command_id)});
    expect(pendingCommandKeys()).toHaveLength(1);
    expect(harness.agent.updateThread).not.toHaveBeenCalled();
    expect(harness.agent.createThread).not.toHaveBeenCalled();
  });

  it("does not repost an old pending Ask into a newly active World conversation", async () => {
    const api = setupApi(history("conversation-a", 10, []));
    const sent: WorldPlanAgentTurnRequestV1[] = [];
    const postAsk = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      sent.push(request);
      if (sent.length === 1) throw new Error("temporary network failure");
      return agentResponse(request, "conversation-a", "Old conversation answer") as any;
    });
    vi.spyOn(liveApi, "postWorldAgentNewConversation").mockImplementation(async (_world, request) => {
      api.setCurrent(history("conversation-b", 11, []));
      return {
        schema: "dmb_agent_new_conversation_response_v1",
        world_id: worldId,
        conversation_id: "conversation-b",
        active_conversation_id: "conversation-b",
        pointer_revision: 11,
      } as any;
    });

    await mountComponent();
    await waitForConversationReady();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Keep this in conversation A" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    expect(await screen.findByText(/outcome (?:is uncertain|of this Ask is uncertain)/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    await waitFor(() => expect(pendingCommandKeys()).toHaveLength(0));
    await waitForConversationReady();
    expect(screen.queryByRole("button",{name:"Refresh World history"})).toBeNull();
    expect(screen.queryByText(/needs a history check/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Retry saved Ask" })).not.toBeInTheDocument();
    expect(postAsk).toHaveBeenCalledTimes(1);
    expect(pendingAskKeys()).toHaveLength(1);
    expect(screen.queryByText("Old conversation answer")).not.toBeInTheDocument();
    expect(screen.getByRole("region", { name: "World conversation transcript" })).not.toHaveTextContent("Keep this in conversation A");
    expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("");
    expect(JSON.parse(localStorage.getItem(pendingAskKeys()[0]!)!).request.message).toBe("Keep this in conversation A");
    expect(harness.agent.updateThread).not.toHaveBeenCalled();
  });

  it("keeps a null-basis Ask response pending unless it carries the durable receipt replay trace", async () => {
    setupApi(history("conversation-a", 4, []));
    const requests: WorldPlanAgentTurnRequestV1[] = [];
    vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockImplementation(async (request) => {
      requests.push(request);
      const response = agentResponse(request, "conversation-a", "Unverified response");
      response.primary_work.content_basis = null as any;
      response.conversation.pointer_status = "reused";
      return response as any;
    });

    await mountComponent();
    await waitForConversationReady();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Do not accept this result" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText(/The saved Plan identity or committed revision could not be verified/)).toBeInTheDocument();
    expect(requests).toHaveLength(1);
    expect(requests[0]?.message).toBe("Do not accept this result");
    expect(pendingAskKeys()).toHaveLength(1);
  });

  it("reads each archived Plan thread once and preserves local history while typing", async () => {
    setupApi(history("conversation-a", 4, []));
    const legacy = fullLegacyThread();
    persistAgentThread(legacy);
    const archived: AgentInteractionThread = {
      ...legacy, threadId: "older-proposals", worldPlanProposalHistory: "world_plan_proposals_v1",
      turns: [{
        ...legacy.turns[0]!, turnId: "older-edit", question: "Revise the opening.", backend: "plan_edit",
        planEdit: { proposalSummary: "Revised scene.", replacementMarkdown: "The revised scene opens.",
          applied: false, targetKind: "replace_playable_body" },
      }],
    };
    localStorage.setItem(`dmb:world-plan-local-proposal-order:v1:${encodeURIComponent(namespace)}:older-proposals`, JSON.stringify({
      schema: "dmb_world_plan_local_proposal_order_v1",
      positions: [{ turnId: "older-edit", conversationId: "conversation-b", afterSequence: 7, ordinal: 1 }],
    }));
    persistAgentThread(archived);
    persistAgentThread({ ...legacy, threadId: "broken" });
    localStorage.setItem(threadStorageKey(namespace, "broken"), "{");
    const indexKey = threadIndexStorageKey(namespace, "plan", documentId);
    const index = JSON.parse(localStorage.getItem(indexKey)!);
    index.threads.unshift({ threadId: "\ud800", title: "Invalid ID" }, { threadId: "foreign", title: "Wrong Plan" });
    localStorage.setItem(indexKey, JSON.stringify(index));
    localStorage.setItem(threadStorageKey(namespace, "foreign"), JSON.stringify({
      ...legacyThread(), threadId: "foreign", documentId: "another-plan",
    }));
    harness.agent.activeThread = { ...legacy, threadId: "current", turns: [], worldPlanProposalHistory: "world_plan_proposals_v1" };
    const reads = vi.spyOn(Storage.prototype, "getItem");
    await mountComponent();
    await waitForConversationReady();
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Keep the draft" } });
    fireEvent.click(screen.getByText("Advanced details"));
    expect(await screen.findByText("Legacy question 20")).toBeInTheDocument();
    const proposal = screen.getByText("Revise the opening.").closest("article");
    expect(proposal).toHaveAttribute("data-after-sequence", "7");
    expect(proposal).toHaveAttribute("data-world-conversation-id", "conversation-b");
    const keys = [indexKey,
      ...[legacy.threadId, archived.threadId, "broken"].map(id => threadStorageKey(namespace, id))];
    expect(keys.map(key => reads.mock.calls.filter(([name]) => name === key).length)).toEqual([1, 1, 1, 1]);
  });

  it("keeps a full-cap legacy thread byte-for-byte exportable across reload and composer edits", async () => {
    const api = setupApi(history("conversation-a", 4, []));
    harness.agent = null;
    const legacy = fullLegacyThread();
    persistAgentThread(legacy);
    const legacyKey = threadStorageKey(namespace, legacy.threadId);
    const legacyBytes = localStorage.getItem(legacyKey);
    expect(legacyBytes).toBeTruthy();
    expect(JSON.parse(legacyBytes!).turns).toHaveLength(AGENT_TURN_HISTORY_CAP);

    const createdBlobs: Blob[] = [];
    const oldCreate = Object.getOwnPropertyDescriptor(URL, "createObjectURL");
    const oldRevoke = Object.getOwnPropertyDescriptor(URL, "revokeObjectURL");
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      value: vi.fn((blob: Blob) => {
        createdBlobs.push(blob);
        return "blob:legacy-export";
      }),
    });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);

    try {
      const renderRealProvider = () => render(
        <AgentInteractionProvider>
          <ActualProviderScopeInitializer />
          <WorldPlanAgentConversation
            worldId={worldId}
            worldName="Test World"
            documentId={documentId}
            surfaceInstanceId={surfaceInstanceId}
            revision={7}
            editorSelectionActive
            draftGeneration={0}
            selectionGeneration={0}
            savedDirty={false}
            pageReady
            saveInFlight={false}
          />
        </AgentInteractionProvider>,
      );

      let view = renderRealProvider();
      expect(await screen.findByText("Legacy question 20")).toBeInTheDocument();
      fireEvent.click(screen.getByText("Advanced details"));
      expect(screen.getByRole("region", { name: "Local-only legacy Plan history" })).toBeInTheDocument();
      fireEvent.click(screen.getByRole("button", { name: "Export local history JSON" }));
      expect(await readBlob(createdBlobs[0]!)).toBe(legacyBytes);

      fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Keep this newer draft.'}});
      expect(localStorage.getItem(legacyKey)).toBe(legacyBytes);
      fireEvent.click(screen.getByRole("button", { name: "Export local history JSON" }));
      expect(await readBlob(createdBlobs[1]!)).toBe(legacyBytes);
      view.unmount();
      api.setPlanBasis(committedRevision());

      harness.host = document.createElement("div");
      document.body.appendChild(harness.host);
      view = renderRealProvider();
      expect(await screen.findByRole("region", { name: "World conversation transcript" })).toBeInTheDocument();
      fireEvent.click(screen.getByText("Advanced details"));
      expect(await screen.findByRole("region", { name: "Local-only legacy Plan history" })).toBeInTheDocument();
      expect(localStorage.getItem(legacyKey)).toBe(legacyBytes);
      view.unmount();
    } finally {
      if (oldCreate) Object.defineProperty(URL, "createObjectURL", oldCreate);
      else delete (URL as any).createObjectURL;
      if (oldRevoke) Object.defineProperty(URL, "revokeObjectURL", oldRevoke);
      else delete (URL as any).revokeObjectURL;
    }
  });
  it.each(["confirmed", "absent", "conflict", "unavailable", "replacement", "unmount", "scope-change", "storage-failure"])("checks saved reset status without reposting: %s", async (mode) => {
    setupApi(history("conversation-a", 10, [makeTurn(1, "turn-a", "Earlier question", "Earlier answer")]));
    const commandId = "00000000-0000-0000-0000-000000000001";
    const key = `dmb:world-agent-new-conversation:v1:${encodeURIComponent(worldId)}:${commandId}`;
    const request = { schema: "dmb_agent_new_conversation_v1" as const, command_id: commandId,
      expected_pointer_revision: 10, expected_active_conversation_id: "conversation-a" };
    const raw = JSON.stringify({ schema: "dmb_world_pending_new_conversation_v1", worldId, documentId, request });
    localStorage.setItem(key, raw);
    const post = vi.spyOn(liveApi, "postWorldAgentNewConversation");
    const result = deferred<any>();
    vi.spyOn(liveApi, "getWorldAgentNewConversationStatus").mockReturnValue(result.promise);
    const mounted = render(conversationElement());
    await screen.findByText("Earlier question");
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "Retain my active draft" } });
    await waitFor(() => expect(liveApi.getWorldAgentNewConversationStatus).toHaveBeenCalledWith(worldId, request));
    const response = { schema: "dmb_agent_new_conversation_status_v1", world_id: worldId, command_id: commandId,
      command_kind: "new", expected_pointer_revision: 10, expected_active_conversation_id: "conversation-a",
      request_fingerprint: await newConversationRequestFingerprint(worldId, request), status: "confirmed",
      receipt: { schema: "dmb_agent_new_conversation_receipt_v1", conversation_id: "00000000-0000-0000-0000-000000000002",
        active_conversation_id: "00000000-0000-0000-0000-000000000002", pointer_revision: 11, recorded_at: "2026-10-08T00:00:00Z" } };
    if (mode === "absent") Object.assign(response, { status: "absent", receipt: null });
    if (mode === "conflict") response.request_fingerprint = "f".repeat(64);
    if (mode === "replacement") localStorage.setItem(key, raw + " ");
    if (mode === "unmount") mounted.unmount();
    if (mode === "scope-change") mounted.rerender(conversationElement({ documentId: "other-document" }));
    if (mode === "storage-failure") vi.spyOn(Storage.prototype, "removeItem").mockImplementation(() => { throw new Error("storage unavailable"); });
    await act(async () => {
      if (mode === "unavailable") result.reject(new Error("status unavailable")); else result.resolve(response);
      await result.promise.catch(() => {});
    });
    if (mode === "confirmed") await waitFor(() => expect(localStorage.getItem(key)).toBeNull());
    else expect(localStorage.getItem(key)).not.toBeNull();
    expect(post).not.toHaveBeenCalled();
    expect(harness.agent.updateThread).not.toHaveBeenCalled();
    expect(harness.agent.createThread).not.toHaveBeenCalled();
    if (mode !== "unmount" && mode !== "scope-change") {
      expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("Retain my active draft");
      expect(screen.getByText("Earlier question")).toBeInTheDocument();
    }
  });

  it("matches the Python full canonical command fingerprint including unicode and null", async () => {
    const request = { schema: "dmb_agent_new_conversation_v1" as const, command_id: "00000000-0000-0000-0000-000000000001", expected_pointer_revision: 0, expected_active_conversation_id: null };
    const bytes = '{"expected_active_conversation_id":null,"expected_pointer_revision":0,"world_id":"w\\u00f6rld\\ud83d\\ude00"}';
    expect(await newConversationRequestFingerprint("wörld😀", request)).toBe(Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(bytes))), (byte) => byte.toString(16).padStart(2, "0")).join(""));
    expect(await confirmedNewConversationStatus({ status: "confirmed" }, "wörld😀", request)).toBe(false);
  });

  async function terminalResponse(request: any, outcome = "retired") {
    const { command_id: _commandId, ...original } = request.original_command;
    const { resolution_operation_id: _operationId, ...operation } = request;
    const created = "00000000-0000-0000-0000-000000000003";
    const record: any = {
      schema: "dmb_agent_new_conversation_resolution_record_v1", request, original_command_kind: "new",
      original_request_fingerprint: await commandCanonicalDigest(original),
      resolution_request_fingerprint: await commandCanonicalDigest(operation),
      observed_pointer: { world_id: request.original_command.world_id, revision: request.expected_current_pointer_revision,
        active_conversation_id: request.expected_current_active_conversation_id }, outcome, actor: "synthetic-gm",
      recorded_at: "2026-10-08T00:00:00+00:00", record_serializer_version: "canonical-json-ascii-v1",
      confirmed_receipt: outcome === "confirmed" ? { world_id: request.original_command.world_id, command_id: request.original_command.command_id,
        command_kind: "new", conversation_id: created, active_conversation_id: created,
        pointer_revision: request.original_command.expected_pointer_revision + 1, recorded_at: "2026-10-08T00:00:00Z" } : null,
      occupied_receipt: outcome === "submitted_binding_blocked" ? { world_id: request.original_command.world_id,
        command_id: request.original_command.command_id, command_kind: "new", request_fingerprint: "f".repeat(64), receipt_sha256: "a".repeat(64) } : null,
      retirement_operation_id: outcome === "retired" ? request.resolution_operation_id : null,
    };
    record.record_sha256 = await commandCanonicalDigest(record);
    return { schema: "dmb_agent_new_conversation_resolution_response_v1", status: "terminal", record };
  }

  function seedTerminalCommand() {
    const id = "00000000-0000-0000-0000-000000000001";
    const key = `dmb:world-agent-new-conversation:v1:${encodeURIComponent(worldId)}:${id}`;
    const raw = JSON.stringify({ schema: "dmb_world_pending_new_conversation_v1", worldId, documentId, account: "local",
      request: { schema: "dmb_agent_new_conversation_v1", command_id: id, expected_pointer_revision: 0, expected_active_conversation_id: null } });
    localStorage.setItem(key, raw);
    const resolutionKey = `dmb:world-command-resolution:v1:${encodeURIComponent(worldId)}:${encodeURIComponent(documentId)}:${id}`;
    return { key, raw, resolutionKey };
  }

  it.each(["retired", "confirmed", "submitted_binding_blocked", "absent", "unavailable", "op-conflict", "bad-digest",
    "replaced-original", "replaced-resolution", "unmount", "scope-change", "storage-save-fail", "storage-clear-fail"])("settles only verified automatic terminal resolution: %s", async (mode) => {
    const active = "00000000-0000-0000-0000-000000000002";
    setupApi(history(active, 10, [makeTurn(1, "turn-1", "Retained question", "Retained answer")]));
    const saved = seedTerminalCommand();
    const result = deferred<any>();
    const post = vi.spyOn(liveApi, "postWorldCommandResolution").mockImplementation(async (request) => {
      const bytes = localStorage.getItem(saved.resolutionKey);
      expect(bytes).not.toBeNull();
      expect(JSON.parse(bytes!).request).toEqual(request);
      return result.promise;
    });
    const reset = vi.spyOn(liveApi, "postWorldAgentNewConversation");
    const ask = vi.spyOn(turnApi, "postWorldPlanAgentTurn");
    const setItem = Storage.prototype.setItem;
    if (mode === "storage-save-fail") vi.spyOn(Storage.prototype, "setItem").mockImplementation(function(this: Storage, key, value) {
      if (key === saved.resolutionKey) throw new Error("storage unavailable");
      setItem.call(this, key, value);
    });
    const mounted = render(conversationElement());
    await screen.findByText("Retained question");
    fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), { target: { value: "My active composer draft" } });
    if (mode === "storage-save-fail") {
      expect(post).not.toHaveBeenCalled(); expect(localStorage.getItem(saved.key)).toBe(saved.raw); return;
    }
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    const request = post.mock.calls[0]![0];
    const identity = localStorage.getItem(saved.resolutionKey)!;
    const response = await terminalResponse(request, ["confirmed", "submitted_binding_blocked"].includes(mode) ? mode : "retired");
    if (mode === "bad-digest") response.record.actor = "forged";
    if (mode === "replaced-original") localStorage.setItem(saved.key, saved.raw + " ");
    if (mode === "replaced-resolution") localStorage.setItem(saved.resolutionKey, identity + " ");
    if (mode === "unmount") mounted.unmount();
    if (mode === "scope-change") mounted.rerender(conversationElement({ documentId: "other-plan" }));
    if (mode === "storage-clear-fail") vi.spyOn(Storage.prototype, "removeItem").mockImplementation(() => { throw new Error("storage unavailable"); });
    await act(async () => {
      if (mode === "unavailable" || mode === "op-conflict") result.reject(new Error(mode === "op-conflict" ? "use_original_resolution_record" : "server unavailable"));
      else result.resolve(mode === "absent" ? { schema: response.schema, status: "absent", record: null } : response);
      await result.promise.catch(() => {});
    });
    if (["retired", "confirmed"].includes(mode)) {
      await waitFor(() => expect(localStorage.getItem(saved.key)).toBeNull());
      expect(localStorage.getItem(saved.resolutionKey)).toBe(identity);
    } else {
      expect(localStorage.getItem(saved.key)).not.toBeNull(); expect(localStorage.getItem(saved.resolutionKey)).not.toBeNull();
    }
    expect(reset).not.toHaveBeenCalled(); expect(ask).not.toHaveBeenCalled();
    expect(harness.agent.updateThread).not.toHaveBeenCalled(); expect(harness.agent.createThread).not.toHaveBeenCalled();
    if (!["unmount", "scope-change"].includes(mode)) {
      expect(screen.getByLabelText("Message DungeonBuddy")).toHaveValue("My active composer draft");
      expect(screen.getByText("Retained answer")).toBeInTheDocument();
    }
  });

  it("reads a lost resolution response after reload with its original operation/CAS and no reset POST", async () => {
    const active = "00000000-0000-0000-0000-000000000002";
    const api = setupApi(history(active, 10, []));
    const saved = seedTerminalCommand();
    let request: any;
    const post = vi.spyOn(liveApi, "postWorldCommandResolution").mockImplementation(async (body) => {
      request = body; throw new Error("lost resolution response");
    });
    const mounted = render(conversationElement()); await waitForConversationReady();
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    const raw = localStorage.getItem(saved.resolutionKey);
    mounted.unmount();
    api.setCurrent(history(active, 20, []));
    const lookup = vi.spyOn(liveApi, "getWorldCommandResolution").mockResolvedValue(await terminalResponse(request) as any);
    render(conversationElement()); await waitForConversationReady();
    await waitFor(() => expect(localStorage.getItem(saved.key)).toBeNull());
    expect(lookup).toHaveBeenCalledWith(request); expect(post).toHaveBeenCalledTimes(1);
    expect(JSON.parse(raw!).request.expected_current_pointer_revision).toBe(10);
  });

  it.each([10, 11])("recovers an absent resolution at pointer %i without replaying the start", async revision => {
    const active = "00000000-0000-0000-0000-000000000002";
    const api = setupApi(history(active, 10, []));
    const saved = seedTerminalCommand();
    const post = vi.spyOn(liveApi, "postWorldCommandResolution").mockRejectedValueOnce(new Error("offline"))
      .mockImplementation(async request => await terminalResponse(request) as any);
    const reset = vi.spyOn(liveApi, "postWorldAgentNewConversation");
    const first = render(conversationElement());
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    first.unmount();
    api.setCurrent(history(active, revision, []));
    vi.spyOn(liveApi, "getWorldCommandResolution").mockResolvedValue({
      schema:"dmb_agent_new_conversation_resolution_response_v1", status:"absent", record:null,
    });
    const status = vi.spyOn(liveApi, "getWorldAgentNewConversationStatus").mockRejectedValue(new Error("unavailable"));
    render(conversationElement());
    if (revision === 10) {
      await waitFor(() => expect(localStorage.getItem(saved.key)).toBeNull());
      expect(post.mock.calls[1]).toEqual(post.mock.calls[0]);
    } else {
      await waitFor(() => expect(status).toHaveBeenCalledTimes(1));
      expect(post).toHaveBeenCalledTimes(1);
      expect(localStorage.getItem(saved.key)).toBe(saved.raw);
    }
    expect(reset).not.toHaveBeenCalled();
  });

  it("does not publish or dispatch a start queued across an account change", async () => {
    setupApi(history("conversation-a", 10, []));
    const reset = vi.spyOn(liveApi, "postWorldAgentNewConversation");
    const view = render(conversationElement());
    await waitForConversationReady();
    const gate = deferred<void>();
    const lock = vi.spyOn(navigator.locks, "request").mockImplementationOnce(async (_name, callback) => {
      await gate.promise;
      return (callback as LockGrantedCallback<unknown>)(null);
    });
    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    expect(lock).toHaveBeenCalled();
    expect(pendingCommandKeys()).toHaveLength(0);
    vi.spyOn(hostedAuth, "useHostedAuthStatus").mockReturnValue({
      status:"authenticated", subject:"other", displayName:null,
    });
    view.rerender(conversationElement());
    await act(async () => { gate.resolve(); await gate.promise; });
    expect(reset).not.toHaveBeenCalled();
    expect(pendingCommandKeys()).toHaveLength(0);
  });

  it("ignores commands owned by another account", async () => {
    setupApi(history("00000000-0000-0000-0000-000000000002", 10, []));
    const saved = seedTerminalCommand();
    const other = JSON.stringify({...JSON.parse(saved.raw), account:"user:other"});
    localStorage.setItem(saved.key, other);
    const post = vi.spyOn(liveApi, "postWorldCommandResolution");
    render(conversationElement()); await waitForConversationReady();
    expect(screen.getByRole("button", {name:"New conversation"})).toBeEnabled();
    expect(post).not.toHaveBeenCalled();
    expect(localStorage.getItem(saved.key)).toBe(other);
  });

  it("refuses a blocked certificate whose alleged occupied fingerprint is the submitted binding", async () => {
    const command = { schema: "dmb_agent_new_conversation_resolution_request_v1" as const, resolution_operation_id: crypto.randomUUID(),
      original_command: { world_id: worldId, command_id: crypto.randomUUID(), expected_pointer_revision: 0, expected_active_conversation_id: null },
      expected_current_pointer_revision: 0, expected_current_active_conversation_id: null };
    const response = await terminalResponse(command, "submitted_binding_blocked");
    response.record.occupied_receipt.request_fingerprint = response.record.original_request_fingerprint;
    const { record_sha256: _digest, ...payload } = response.record;
    response.record.record_sha256 = await commandCanonicalDigest(payload);
    expect(await verifiedCommandResolution(response, command)).toBeNull();
  });

  it.each([false,true])('rehydrates an object-only clarification inline with typed choices %s', async(withOptions)=>{
    const context=await planGraphContext('graph_grounded');
    const {plan_basis:_basis,plan_context_policy:_policy,playable_target:_target,...receipt}=context.receipt;
    const turnId='11111111-1111-4111-8111-111111111111';
    const knowledge={schema:'dmb_build_graph_context_response_v1' as const,saved_source_name:null,
      receipt:{...receipt,schema:'dmb_build_graph_context_receipt_v1' as const,
        source_basis:{world_id:worldId,document_id:'other-work',registry_revision:1,content_sha256:contentSha256,visibility:'internal' as const},
        graph_authority:{...receipt.graph_authority,admissibility_version:'gm-v1'}},
      completion:{schema:'dmb_build_intentional_response_completion_v1' as const,context_receipt_sha256:receipt.context_receipt_sha256,
        answer_basis:'conversation' as const,answer_context_status:'discussion' as const,answer_segments:[],citation_map:null,source_citations:[],
        collaboration:{kind:'questions' as const,questions:[{text:'Which shop should we develop?',
          ...(withOptions ? {options:['The bakery','The bookshop']} : {})}]}},
      execution:null,delivery_replay:true,source_open_targets:[],evidence_anchor_statuses:[],related_recap_context_statuses:[]};
    const {context_receipt_sha256:_hash,...forHash}=knowledge.receipt;
    const digest=await sha256Hex(canonicalJson(forHash));
    knowledge.receipt.context_receipt_sha256=digest;knowledge.completion.context_receipt_sha256=digest;
    const turn=makeTurn(1,turnId,'Ask which shop I want to develop.','','build');
    turn.provenance.primary_work={...turn.provenance.primary_work,revision:'1',content_sha256:contentSha256};
    turn.provenance.supporting_work=[
      ['dmb_build_source_visibility_v1','internal','1'],
      ['dmb_build_graph_binding_v1',receipt.graph_authority.native_world_id,String(receipt.graph_authority.binding_version)],
      ['world_graph_revision',receipt.graph_authority.native_world_id,receipt.graph_authority.graph_revision],
    ].map(([kind,object_id,revision])=>({resolution:'resolved',kind,object_id,revision,content_sha256:null,object_revision:null,work_revision_id:null,revision_n:null}));
    setupApi({...history('conversation-a',1,[]),schema:'dmb_agent_conversation_history_v2',turns:[{...turn,knowledge_context:knowledge}]} as WorldAgentConversationHistoryResponse);
    await mountComponent();
    if (withOptions) {
      const option = await screen.findByRole('button',{name:'The bakery'});
      expect(option).toBeDisabled();
      expect(screen.getByRole('group',{name:'Which shop should we develop?'})).toBeInTheDocument();
    } else {
      expect(await screen.findByRole('region',{name:'Clarifying questions'})).toBeInTheDocument();
      expect(screen.getByLabelText('Question 1')).toHaveValue('Which shop should we develop?');
    }
    expect(screen.queryByText(/invalid Graph-context receipt/)).not.toBeInTheDocument();
  });

});


function selectExplicitPlanChange(){
  if(screen.queryByRole('button',{name:'Propose edit'}))return;
  const summary=screen.getByText('Automatic · Change');
  if(!summary.closest('details')?.open)fireEvent.click(summary);
  fireEvent.click(screen.getByRole('button',{name:'Request a Plan change'}));
}

it.each(["discussion", "explicit edit", "stale card"])("separates card body availability from conversation for %s", async mode => {
  setupApi(history("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", 4, []));
  const failure = mode === "stale card" ? new PlayableBodyTargetError("Stale card") : new EmptyPlayableBodyError("Empty card");
  const bridge = {capture: vi.fn().mockRejectedValue(failure), sealAuthoring: vi.fn(), capturePlacementCatalog: vi.fn(), apply: vi.fn()};
  const outcome = deferred<never>();
  const post = vi.spyOn(turnApi, "postWorldPlanAgentTurn").mockReturnValue(outcome.promise);
  const playableTarget = {kind: "scene", id: "scene:arrival"} as const;
  render(conversationElement({editBridge: bridge, playableTarget}));
  await waitForConversationReady();
  ensureWorldGraphAskEnabled();
  fireEvent.change(screen.getByLabelText("Message DungeonBuddy"), {target: {value: "Tell me about the old harbor."}});
  if (mode === "explicit edit") selectExplicitPlanChange();
  fireEvent.click(screen.getByRole("button", {name: mode === "explicit edit" ? "Propose edit" : "Send message"}));
  if (mode === "discussion") {
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    const request = post.mock.calls[0]![0];
    expect(request.playable_target).toMatchObject(playableTarget);
    expect(request.plan_authoring_capture).toBeUndefined();
    expect(request.plan_placement_catalog).toBeUndefined();
    await act(async () => outcome.reject(new Error("Synthetic test completion")));
  } else {
    expect(await screen.findByText(failure.message)).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  }
  expect(bridge.sealAuthoring).not.toHaveBeenCalled();
});

it('sends a guest Plan discussion without capturing an editor write target', async () => {
  vi.stubEnv('VITE_HOSTED_GUEST_BUDDY', '1');
  const guest = vi.spyOn(guestSession, 'guestBuildActive').mockReturnValue(true);
  setupApi(history('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 4, []));
  const bridge = {capture: vi.fn(), sealAuthoring: vi.fn(), capturePlacementCatalog: vi.fn(), apply: vi.fn()};
  const listProposals = vi.spyOn(buildProposalApi, 'listBuildProposals');
  const received = deferred<void>(), outcome = deferred<never>();
  const post = vi.spyOn(turnApi, 'postWorldPlanAgentTurn').mockImplementation(() => { received.resolve(); return outcome.promise; });
  try {
    render(conversationElement({editBridge: bridge, savedDirty: true, draftGeneration: 1}));
    await waitForConversationReady();
    expect(listProposals).not.toHaveBeenCalled();
    ensureWorldGraphAskEnabled();
    await act(async () => {
      fireEvent.change(screen.getByLabelText('Message DungeonBuddy'), {target: {value: 'What happened at the carnival?'}});
      fireEvent.click(screen.getByRole('button', {name: 'Send message'}));
      await received.promise;
    });
    const request = post.mock.calls[0]![0];
    expect(request.plan_context_policy?.schema).toBe('dmb_plan_context_policy_v2');
    expect(request.plan_authoring_capture).toBeUndefined();
    expect(request.plan_placement_catalog).toBeUndefined();
    expect(bridge.capture).not.toHaveBeenCalled();
    expect(bridge.sealAuthoring).not.toHaveBeenCalled();
    await act(async () => outcome.reject(new Error('Synthetic test completion')));
  } finally {
    guest.mockRestore();
    vi.unstubAllEnvs();
  }
});

it('sends a guest question with a selected graph reference', async () => {
  vi.stubEnv('VITE_HOSTED_GUEST_BUDDY', '1');
  const guest = vi.spyOn(guestSession, 'guestBuildActive').mockReturnValue(true);
  setupApi(history('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 4, []));
  writeComposerReferences(sessionStorage, worldId, documentId, null, [{
    schema: 'dmb_authored_graph_reference_v1', managed_world_id: worldId, native_world_id: 'native-world',
    binding_version: 1, graph_revision: 'graph-r1', node_id: 'selected-object', label: 'Selected object',
  }], null, 'plan');
  const received = deferred<void>(), outcome = deferred<never>();
  const post = vi.spyOn(turnApi, 'postWorldPlanAgentTurn').mockImplementation(() => { received.resolve(); return outcome.promise; });
  try {
    render(conversationElement());
    await waitForConversationReady();
    ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText('Message DungeonBuddy'), {target: {value: 'Explain this connection.'}});
    await act(async () => { fireEvent.click(screen.getByRole('button', {name: 'Send message'})); await received.promise; });
    expect(post.mock.calls[0]![0].authored_references?.references[0]?.schema).toBe('dmb_authored_graph_reference_v1');
    await act(async () => outcome.reject(new Error('Synthetic test completion')));
  } finally {
    guest.mockRestore();
    vi.unstubAllEnvs();
  }
});

it.each(['automatic','discuss','write_current_page'] as const)('freezes the page catalog and %s operation before native dispatch',async(operation)=>{
  setupApi(history('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',4,[]));
  const ref={schema:'dmb_authored_graph_reference_v1' as const,managed_world_id:worldId,native_world_id:'native-world',binding_version:1,graph_revision:'graph-r1',node_id:'selected-object',label:'Selected object'};
  writeComposerReferences(sessionStorage,worldId,documentId,null,[ref],null,'plan');
  const markdown='# Plan\n\n## Preparation objective\n\nKeep options open.\n\n## Beat\n\nExisting body.';
  const editor=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:markdownToTiptapDoc(markdown).doc});
  const state:WorldPlanEditEditorState={editor,worldId,documentId,baseRevision:7,baseContentSha256:contentSha256,
    sourceMarkdown:markdown,draftGeneration:1,selectionGeneration:0,canEdit:true};
  const bridge={capture:()=>captureWorldPlanEditTarget(state,()=>state),sealAuthoring:sealWorldPlanAuthoringTarget,
    capturePlacementCatalog:(target:any,capture:any)=>capturePlanPlacementCatalog(target.editor,capture),apply:vi.fn()};
  const received=deferred<void>(),outcome=deferred<never>();
  const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockImplementation(()=>{received.resolve();return outcome.promise;});
  try{
    render(conversationElement({editBridge:bridge,savedDirty:true,draftGeneration:1}));
    await waitForConversationReady();ensureWorldGraphAskEnabled();
    fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Insert a briefing after Preparation objective and before Beat.'}});
    if(operation!=='automatic'){
      fireEvent.click(screen.getByText('Automatic · Change'));
      fireEvent.click(screen.getByRole('button',{name:operation==='discuss'?'Answer as a question':'Request a Plan change'}));
    }
    await act(async()=>{fireEvent.click(screen.getByRole('button',{name:operation==='write_current_page'?'Propose edit':'Send message'}));await received.promise;});
    expect(post).toHaveBeenCalledTimes(1);
    const request=post.mock.calls[0]![0],capture=request.plan_authoring_capture!,catalog=request.plan_placement_catalog!;
    expect(request.plan_requested_operation).toBe(operation==='automatic'?undefined:operation);
    expect(request.authored_references).toEqual({schema:'dmb_authored_references_v2',references:[ref]});
    expect(capture.editor_json).toBe(JSON.stringify(editor.getJSON()));
    expect(catalog.original_capture_sha256).toBe(await sha256Hex(canonical(capture)));
    expect(catalog.entries.find(row=>row.selector==='after:1')?.root_boundary).toBe(3);
    expect(request.message).toBe('Insert a briefing after Preparation objective and before Beat.');
    await act(async()=>{outcome.reject(new Error('Synthetic unknown outcome'));});
    const pending=JSON.parse(localStorage.getItem(pendingAskKeys()[0]!)!).request;
    expect(pending.plan_placement_catalog).toEqual(catalog);
    expect(pending.plan_requested_operation).toBe(request.plan_requested_operation);
  }finally{await act(async()=>{cleanup();editor.destroy();});}
});


it.each(['discuss','write_current_page'] as const)('retries retained %s with its original references, preserving the newer composer',async(operation)=>{
  const ref={schema:'dmb_authored_graph_reference_v1' as const,managed_world_id:worldId,native_world_id:'native-world',binding_version:1,graph_revision:'graph-r1',node_id:'original-object',label:'Original reference'};
  const newer={...ref,node_id:'newer-object',label:'Newer reference'};
  const turn={...makeTurn(1,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','Original request',null),lifecycle_status:'interrupted' as const,
    plan_requested_operation:operation,authored_references:{schema:'dmb_authored_references_v2' as const,references:[ref]}};
  setupApi(history('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',4,[turn]));
  writeComposerReferences(sessionStorage,worldId,documentId,null,[newer],null,'plan');
  const pending=deferred<never>(),post=vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockReturnValue(pending.promise);
  const view=render(conversationElement());await waitForConversationReady();ensureWorldGraphAskEnabled();
  fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Keep this newer draft.'}});
  fireEvent.click(screen.getByText('Automatic · Change'));
  fireEvent.click(screen.getByRole('button',{name:operation==='discuss'?'Request a Plan change':'Answer as a question'}));
  fireEvent.click(screen.getByRole('button',{name:'Retry question'}));
  await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
  const request=post.mock.calls[0]![0];expect(request.message).toBe('Original request');
  expect(request.plan_requested_operation).toBe(operation);expect(request.authored_references).toEqual(turn.authored_references);
  expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Keep this newer draft.');
  expect(readComposerReferences(sessionStorage,worldId,documentId,'plan').references).toEqual([newer]);
  await act(async()=>pending.reject(new Error('Synthetic uncertain retry')));
  const key=pendingAskKeys()[0]!,raw=localStorage.getItem(key)!;view.unmount();render(conversationElement());await waitForConversationReady();
  expect(post).toHaveBeenCalledTimes(1);expect(localStorage.getItem(key)).toBe(raw);
  expect(JSON.parse(raw).request.plan_requested_operation).toBe(operation);
});

it('does not send an explicit Plan change with World context disabled',async()=>{
  setupApi(history('conversation-a',4,[]));const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn');
  await mountComponent(7, { capture: vi.fn(), apply: vi.fn() }); await waitForConversationReady();
  fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Write a cue.'}});selectExplicitPlanChange();
  fireEvent.click(screen.getByRole('button',{name:'Propose edit'}));
  expect(await screen.findByText(/Enable World context to send this native Plan operation/)).toBeInTheDocument();
  expect(post).not.toHaveBeenCalled();
  expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Write a cue.');
});

it.each(['save',null,{}])('rejects malformed retained Plan operation metadata: %j',async(operation)=>{
  const turn={...makeTurn(1,'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','Retained request',null),plan_requested_operation:operation};
  setupApi(history('conversation-a',4,[turn as any]));const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn');
  render(conversationElement());await screen.findByText(/contained an invalid Graph-context receipt/);
  expect(screen.queryByRole('button',{name:'Retry question'})).not.toBeInTheDocument();expect(post).not.toHaveBeenCalled();
});

it('retains a pending request with an invalid explicit operation without replaying it',async()=>{
  const {mounted,postAsk}=await leavePendingGraphAsk({kind:'scene',id:'scene:arrival'});
  const key=pendingAskKeys()[0]!,value=JSON.parse(localStorage.getItem(key)!);value.request.plan_requested_operation='save';
  const raw=JSON.stringify(value);localStorage.setItem(key,raw);mounted.unmount();render(conversationElement({playableTarget:{kind:'scene',id:'scene:arrival'}}));
  await waitForConversationReady();await openRecoveryDetails();
  expect(screen.getByText(/saved Ask envelope does not match/)).toBeInTheDocument();
  expect(localStorage.getItem(key)).toBe(raw);expect(postAsk).toHaveBeenCalledTimes(1);
});


it('continues an archived conversation from the visible history control while preserving message and references',async()=>{
 const current='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',old='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
 const api=setupApi(history(current,4,[]));
 const ref={schema:'dmb_authored_graph_reference_v1' as const,managed_world_id:worldId,native_world_id:'native-world',binding_version:1,graph_revision:'graph-r1',node_id:'selected-object',label:'Retained object'};
 writeComposerReferences(sessionStorage,worldId,documentId,null,[ref],null,'plan');
 const summary=(id:string)=>({conversation_id:id,world_id:worldId,title:id===current?'Current work':'Older work',name_revision:0,status:id===current?'active' as const:'archived' as const,turn_count:1,created_at:'2026-11-05T12:00:00Z',updated_at:'2026-11-05T12:00:00Z'});
 Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value:function(this:HTMLDialogElement){this.setAttribute('open','');}});
 vi.spyOn(conversationLibraryApi,'listConversations').mockResolvedValue({schema:'dmb_conversation_library_v1',world_id:worldId,status:'all',items:[summary(current),summary(old)],next_before:null});
 vi.spyOn(conversationLibraryApi,'readConversationName').mockImplementation(async(_world,id)=>summary(id));
 vi.spyOn(conversationLibraryApi,'readConversationMessages').mockImplementation(async(_world,id)=>({schema:'dmb_conversation_messages_v1',world_id:worldId,conversation_id:id,messages:[],next_before_sequence:null}));
 vi.spyOn(conversationLibraryApi,'readConversationTurns').mockImplementation(async(_world,id)=>({schema:'dmb_conversation_library_turns_v3',world_id:worldId,conversation_id:id,turns:[],next_before_sequence:null}));
 let finishResume!:()=>void;
 const resume=vi.spyOn(conversationLibraryApi,'resumeConversation').mockImplementation(async command=>{
  await new Promise<void>(resolve=>{finishResume=resolve;});
  api.setCurrent(history(old,5,[makeTurn(1,'saved-old-turn','Older discussion','Earlier supported reply')]));
  return {...command,command_kind:'reopen',active_conversation_id:old,pointer_revision:5,recorded_at:'2026-11-05T12:00:00Z'};
 });
 const mount=()=>render(<WorldAgentConversationProvider worldId={worldId}>{conversationElement()}</WorldAgentConversationProvider>);
 const mounted=mount();await waitForConversationReady();
 fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Keep this unsent thought'}});
 fireEvent.click(screen.getByRole('button',{name:'Conversation history'}));
 fireEvent.click(await screen.findByRole('button',{name:/Older work/}));
 fireEvent.click(await screen.findByRole('button',{name:'Continue conversation',exact:true}));
 await waitFor(()=>expect(resume).toHaveBeenCalledTimes(1));
 fireEvent.click(screen.getByRole('button',{name:'Close conversations'}));
 expect(screen.getByRole('button',{name:'Send message',exact:true})).toBeDisabled();
 fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Keep this newer unsent thought'}});
 await act(async()=>finishResume());
 await screen.findByText('Earlier supported reply');expect(screen.queryByText(/Refreshing the active conversation/)).not.toBeInTheDocument();expect(resume).toHaveBeenCalledWith(expect.objectContaining({conversation_id:old,expected_pointer_revision:4,expected_active_conversation_id:current}));
 expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Keep this newer unsent thought');
 expect(readComposerReferences(sessionStorage,worldId,documentId,'plan').references).toEqual([ref]);
 mounted.unmount();mount();await waitForConversationReady();expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Keep this newer unsent thought');expect(readComposerReferences(sessionStorage,worldId,documentId,'plan').references).toEqual([ref]);
});

it('archives the current conversation without losing a newer unsent draft or its references',async()=>{
 const current='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',api=setupApi(history(current,4,[]));
 const ref={schema:'dmb_authored_graph_reference_v1' as const,managed_world_id:worldId,native_world_id:'native-world',binding_version:1,graph_revision:'graph-r1',node_id:'selected-object',label:'Retained object'};
 writeComposerReferences(sessionStorage,worldId,documentId,null,[ref],null,'plan');
 Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value:function(this:HTMLDialogElement){this.setAttribute('open','');}});
 const summary={conversation_id:current,world_id:worldId,title:'Current work',name_revision:0,status:'active' as const,turn_count:0,created_at:'2026-11-05T12:00:00Z',updated_at:'2026-11-05T12:00:00Z'};
 vi.spyOn(conversationLibraryApi,'listConversations').mockResolvedValue({schema:'dmb_conversation_library_v1',world_id:worldId,status:'all',items:[summary],next_before:null});
 vi.spyOn(conversationLibraryApi,'readConversationName').mockResolvedValue(summary);
 vi.spyOn(conversationLibraryApi,'readConversationMessages').mockResolvedValue({schema:'dmb_conversation_messages_v1',world_id:worldId,conversation_id:current,messages:[],next_before_sequence:null});
 vi.spyOn(conversationLibraryApi,'readConversationTurns').mockResolvedValue({schema:'dmb_conversation_library_turns_v3',world_id:worldId,conversation_id:current,turns:[],next_before_sequence:null});
 let finish!:()=>void;
 const archive=vi.spyOn(conversationLibraryApi,'changeConversationLifecycle').mockImplementation(async(command,operation)=>{await new Promise<void>(resolve=>{finish=resolve;});api.setCurrent(history(null,5,[]));return {...command,command_kind:operation,active_conversation_id:null,pointer_revision:5,recorded_at:'2026-11-05T12:00:00Z'};});
 const mount=()=>render(<WorldAgentConversationProvider worldId={worldId}>{conversationElement()}</WorldAgentConversationProvider>);
 const mounted=mount();await waitForConversationReady();fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Keep this idea'}});
 fireEvent.click(screen.getByRole('button',{name:'Conversation history'}));fireEvent.click(await screen.findByText('•••'));fireEvent.click(screen.getByRole('button',{name:'Archive conversation'}));await waitFor(()=>expect(archive).toHaveBeenCalledTimes(1));
 expect(screen.getByRole('button',{name:'Send message',exact:true})).toBeDisabled();fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Newer idea while waiting'}});await act(async()=>finish());
 await screen.findByText('Conversation archived.');
 expect(screen.getByRole('dialog',{name:'Conversations'})).toHaveAttribute('open');
 fireEvent.click(screen.getByRole('button',{name:'Close conversations'}));
 await waitFor(()=>expect(screen.getByRole('button',{name:'Send message',exact:true})).not.toBeDisabled());expect(archive).toHaveBeenCalledWith(expect.objectContaining({conversation_id:current,expected_pointer_revision:4}),'archive');
 expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Newer idea while waiting');expect(readComposerReferences(sessionStorage,worldId,documentId,'plan').references).toEqual([ref]);
 mounted.unmount();mount();await waitForConversationReady();expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Newer idea while waiting');expect(readComposerReferences(sessionStorage,worldId,documentId,'plan').references).toEqual([ref]);
});

it('keeps toolbar references and completed activity out of the composer',async()=>{
 setupApi(history('conversation-a',2,[makeTurn(1,'turn-1','Question','Answer')]));
 const header=document.createElement('div'),toolbar=document.createElement('div'),messages=document.createElement('div'),composer=document.createElement('div');document.body.append(header,toolbar,messages,composer);
 const view=render(conversationElement({presentationHosts:{header,newConversation:toolbar,context:null,messages,composer}}));
 await waitForConversationReady();expect(within(toolbar).getByRole('button',{name:'Conversation history'}).querySelector('svg')).not.toBeNull();
 expect(within(toolbar).getByRole('button',{name:'@ Reference'})).toHaveTextContent('@');expect(within(composer).queryByRole('button',{name:'@ Reference'})).toBeNull();
 expect(within(composer).queryByText('Reply details')).toBeNull();expect(screen.getByText('Trace',{selector:'summary'}).closest('details')).toHaveAttribute('open');
 view.unmount();header.remove();toolbar.remove();messages.remove();composer.remove();
});

it('keeps completed activity accessible while a presentation menu host is unavailable',async()=>{
 setupApi(history('conversation-a',2,[makeTurn(1,'turn-1','Question','Answer')]));
 const composer=document.createElement('div');document.body.append(composer);
 const view=render(conversationElement({presentationHosts:{header:null,context:null,messages:null,composer}}));
 expect(await within(composer).findByText('Reply details')).toBeInTheDocument();
 view.unmount();composer.remove();
});


it('opens saved text through the light owner without fetching receipts or retry metadata, then scopes one explicit detail read', async () => {
  const turn = makeTurn(1, 'saved-turn', 'Small question', 'A saved short answer');
  const page = history('conversation-a', 4, [turn]);
  const api = setupApi(page, false);
  const light = api.messages(page);
  const status = vi.fn(() => turn.lifecycle_status);
  Object.defineProperty(light.messages[0]!, "status", { get: status, enumerable: true });
  api.getMessages.mockResolvedValueOnce(light);
  render(conversationElement());
  await waitForConversationReady(false);
  expect(screen.getByText('A saved short answer')).toBeInTheDocument();
  expect(api.getHistory).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText('Trace', {selector: 'summary'}));
  await waitFor(() => expect(api.getHistory).toHaveBeenCalledWith(worldId, expect.objectContaining({ limit: 1, beforeSequence: 2, includeTurnCorrelation: true })));
  await waitFor(() => expect(screen.getByText('Trace', {selector: 'summary'})).toBeInTheDocument());
  expect(status).toHaveBeenCalledTimes(1);
});


it('keeps saved text and the composer draft when explicit details fail, then retries only on demand', async () => {
  const api = setupApi(history('conversation-a', 4, [makeTurn(1, 'saved-turn', 'Small question', 'A saved short answer')]), false);
  render(conversationElement()); await waitForConversationReady(false);
  fireEvent.change(screen.getByLabelText('Message DungeonBuddy'), { target: { value: 'My unsent draft' } });
  api.getHistory.mockRejectedValueOnce(new Error('Synthetic detail failure'));
  fireEvent.click(screen.getByText('Trace', {selector: 'summary'}));
  expect(await screen.findByRole('alert')).toHaveTextContent('Synthetic detail failure');
  expect(screen.getByText('A saved short answer')).toBeInTheDocument(); expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('My unsent draft');
  expect(api.getHistory).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole('button', { name: 'Retry details' }));
  await waitFor(() => expect(screen.queryByRole('button', { name: 'Loading reply details…' })).not.toBeInTheDocument());
  expect(api.getHistory).toHaveBeenCalledTimes(2); expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('My unsent draft');
});

it.each(['conversation', 'turn', 'text'])('refuses mismatched lazy %s details without replacing saved text', async mismatch => {
  const turn = makeTurn(1, 'saved-turn', 'Small question', 'A saved short answer');
  const api = setupApi(history('conversation-a', 4, [turn]), false);
  render(conversationElement()); await waitForConversationReady(false);
  const full = { ...turn, idempotency_key: '00000000-0000-4000-8000-000000000099', ...(mismatch === 'turn' ? { turn_id: 'different-turn' } : mismatch === 'text' ? { assistant_text: 'Substituted answer' } : {}) };
  api.getHistory.mockResolvedValueOnce({ ...history(mismatch === 'conversation' ? 'other-conversation' : 'conversation-a', 4, [full]), schema: 'dmb_agent_conversation_history_v3' } as any);
  fireEvent.click(screen.getByText('Trace', {selector: 'summary'}));
  expect(await screen.findByRole('alert')).toHaveTextContent(mismatch === 'conversation' || mismatch === 'turn' || mismatch === 'text' ? 'no longer match' : 'invalid Graph-context receipt');
  expect(screen.getByText('A saved short answer')).toBeInTheDocument(); expect(screen.queryByText('Substituted answer')).not.toBeInTheDocument();
});


it('shows saved text immediately but keeps Send gated until a retained pending request is verified', async () => {
  const target = {kind: 'scene' as const, id: 'scene:opening'};
  const {api, mounted, postAsk, request} = await leavePendingGraphAsk(target, history('conversation-a', 10, []), 1, undefined, false);
  mounted.unmount();
  const failed = await failedV3HistoryTurn(request);
  const page = await historyV3('conversation-a', 10, [failed]);
  api.setCurrent(page);
  const details = deferred<WorldAgentConversationHistoryResponse>();
  api.getHistory.mockReturnValueOnce(details.promise);
  render(conversationElement({playableTarget: target, editBridge: {}}));
  expect(await screen.findByText(request.message)).toBeInTheDocument();
  await waitFor(() => expect(api.getHistory).toHaveBeenCalled());
  fireEvent.change(screen.getByLabelText('Message DungeonBuddy'), {target: {value: 'Keep my next idea'}});
  expect(screen.getByRole('button', {name: 'Send message'})).toBeDisabled();
  fireEvent.keyDown(screen.getByLabelText('Message DungeonBuddy'), {key: 'Enter'});
  expect(postAsk).toHaveBeenCalledTimes(1);
  expect(pendingAskKeys()).toHaveLength(1);
  await act(async () => { details.resolve(page); await details.promise; });
  expect(await screen.findByText(`Graph Ask · ${request.turn_id} · failure confirmed`)).toBeInTheDocument();
  expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Keep my next idea');
  expect(postAsk).toHaveBeenCalledTimes(1);
});

it('keeps a docked Adventure retry observable through a disconnect without streaming',async()=>{
  const failed={...makeTurn(1,'00000000-0000-4000-8000-000000000229','Original question',null),lifecycle_status:'interrupted' as const};
  const api=setupApi(history('00000000-0000-4000-8000-000000000228',4,[failed]),false);
  const pending=deferred<never>();
  const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockReturnValue(pending.promise);
  const messages=document.createElement('div'),composer=document.createElement('div');
  document.body.append(messages,composer);
  const presentationHosts={header:null,context:null,messages,composer};
  const view=render(<WorldAgentConversationProvider worldId={worldId}>{conversationElement({presentationHosts})}</WorldAgentConversationProvider>);
  try {
    await waitForConversationReady(false);
    api.getMessages.mockClear();
    fireEvent.click(screen.getByRole('button',{name:'Retry question'}));
    await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
    expect(post.mock.calls[0][3]).toBeUndefined();
    await waitFor(()=>expect(api.getMessages).toHaveBeenCalled());
    api.getMessages.mockClear();
    await act(async()=>pending.reject(new Error('connection reset after dispatch')));
    await waitFor(()=>expect(api.getMessages).toHaveBeenCalled());
    expect(post).toHaveBeenCalledTimes(1);
  } finally {
    view.unmount();
    messages.remove();
    composer.remove();
  }
});

it.each(['ready','claimed','foreign','disconnect','unreserved','stream','wrong-key','wrong-chat'])('reads streamed Adventure activity without a premature history request · %s',async mode=>{
  const api=setupApi(mode === 'unreserved' ? history(null,0,[]) : history('00000000-0000-4000-8000-000000000228',4,[]),false);
  const pending=deferred<ReturnType<typeof agentResponse>>();
  const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockReturnValue(pending.promise as any);
  const messages=document.createElement("div"),composer=document.createElement('div');
  document.body.append(messages,composer);
  const presentationHosts={header:null,context:null,messages,composer};
  const view=render(<WorldAgentConversationProvider worldId={worldId}>{conversationElement({presentationHosts})}</WorldAgentConversationProvider>);
  try {
    await waitForConversationReady(false);
    api.getMessages.mockClear();
    fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Look for the guards in this source.'}});
    fireEvent.click(screen.getByRole('button',{name:'Send message'}));
    await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
    const request=post.mock.calls[0][0],durable='44444444-4444-4444-8444-444444444444';
    expect(screen.getByText('Getting things ready…')).toBeInTheDocument();
    expect(api.getMessages).not.toHaveBeenCalled();
    if (mode === 'disconnect') {
      await act(async()=>pending.reject(new Error('connection reset after dispatch')));
      await waitFor(()=>expect(api.getMessages).toHaveBeenCalled());
      expect(post).toHaveBeenCalledTimes(1);
      expect(pendingAskKeys()).toHaveLength(1);
      return;
    }
    const row={...makeTurn(1,durable,mode === 'foreign' ? 'Other request' : request.message,''),assistant_text:null,lifecycle_status:"running" as const,
      idempotency_key:await expectedHistoryCorrelationKey(worldId,request.turn_id)};
    api.setCurrent(await historyV3('00000000-0000-4000-8000-000000000228',4,[row]));
    api.getHistory.mockClear();
    expect(api.getMessages).not.toHaveBeenCalled();
    if (mode !== 'ready') {
      const claim = ['stream','wrong-key','wrong-chat'].includes(mode) ? {
        surface: 'plan' as const, document_id: documentId,
        conversation_id: mode === 'wrong-chat' ? durable : '00000000-0000-4000-8000-000000000228',
        turn_id: durable, idempotency_key: mode === 'wrong-key' ? durable : row.idempotency_key,
      } : undefined;
      await act(async()=>post.mock.calls[0][3]!({kind:'activity_available',claim}));
      if (mode === 'unreserved') {
        expect(api.getMessages).not.toHaveBeenCalled();
        await act(async()=>post.mock.calls[0][3]!({kind:'context_ready'}));
        await act(async()=>post.mock.calls[0][3]!({kind:'text',sequence:1,text:'A guard stands watch.'}));
        expect(await screen.findByText('A guard stands watch.')).toBeInTheDocument();
        expect(api.getMessages).not.toHaveBeenCalled();
        return;
      }
      if (mode !== 'stream') await waitFor(()=>expect(api.getMessages).toHaveBeenCalledTimes(1));
    }
    await act(async()=>post.mock.calls[0][3]!({kind:'context_ready'}));
    const read=vi.mocked(liveApi.getWorldAgentTurnContextTrace);
    if (mode === 'foreign') {
      expect(api.getMessages).toHaveBeenCalledTimes(1);
      expect(read).not.toHaveBeenCalled();
      expect(screen.getByText('Getting things ready…')).toBeInTheDocument();
      return;
    }
    await waitFor(()=>expect(read).toHaveBeenCalledWith(worldId,durable,expect.any(AbortSignal)));
    expect(screen.queryByText('Getting things ready…')).toBeNull();
    expect(screen.getByText('Getting the notes together…')).toBeInTheDocument();
    expect(screen.queryByText('Waiting for this reply…')).not.toBeInTheDocument();
    expect(document.querySelector('[data-turn-id="'+durable+'"] .world-plan-agent-conversation__message--assistant')).toBeNull();
    expect(api.getMessages).toHaveBeenCalledTimes(mode === 'stream' ? 0 : 1);
    if (mode === 'stream') {
      fireEvent.click(screen.getByText('Getting the notes together…'));
      await waitFor(() => expect(document.getElementById('buddy-details-'+durable)).toHaveAttribute('open'));
      expect(api.getMessages).toHaveBeenCalledTimes(1);
      expect(screen.queryByText('Getting things ready…')).toBeNull();
      fireEvent.click(screen.getByText('Trace'));
      expect(await screen.findByText('Getting the notes together…')).toBeInTheDocument();
      expect(api.getMessages).toHaveBeenCalledTimes(1);
      return;
    }
    expect(api.getHistory).not.toHaveBeenCalled();
  } finally {
    view.unmount();
    messages.remove();
    composer.remove();
  }
});

it.each(['accepted','running'] as const)('keeps live activity bound to admitted metadata without hydrating pending receipts · %s',async lifecycle=>{
  const api=setupApi(history('conversation-a',4,[]),false);
  const pending=deferred<ReturnType<typeof agentResponse>>();
  const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockReturnValue(pending.promise as any);
  function RefreshProbe() {
    const state = useWorldAgentConversationState();
    return <button onClick={() => state?.setHistoryRefreshNonce(value => value + 1)}>Refresh activity fixture</button>;
  }
  render(<WorldAgentConversationProvider worldId={worldId}><RefreshProbe />{conversationElement()}</WorldAgentConversationProvider>);
  await waitForConversationReady(false);ensureWorldGraphAskEnabled();
  fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Look for the guards in this source.'}});
  fireEvent.click(screen.getByRole('button',{name:'Send message'}));
  await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
  const request=post.mock.calls[0][0],durable='44444444-4444-4444-8444-444444444444';
  expect(screen.getByText('Getting things ready…')).toBeInTheDocument();
  const row={...makeTurn(1,durable,request.message,''),assistant_text:null,lifecycle_status:lifecycle,
    idempotency_key:await expectedHistoryCorrelationKey(worldId,request.turn_id)};
  api.setCurrent(await historyV3('conversation-a',4,[row]));
  api.getHistory.mockClear();
  fireEvent.click(screen.getByRole('button',{name:'Refresh activity fixture'}));
  const read=vi.mocked(liveApi.getWorldAgentTurnContextTrace);
  await waitFor(()=>expect(read).toHaveBeenCalledWith(worldId,durable,expect.any(AbortSignal)));
  expect(screen.queryByText('Getting things ready…')).toBeNull();
  expect(screen.getByText('Getting the notes together…')).toBeInTheDocument();
  expect(screen.queryByText('Waiting for this reply…')).not.toBeInTheDocument();
  expect(document.querySelector('[data-turn-id="'+durable+'"] .world-plan-agent-conversation__message--assistant')).toBeNull();
  const signal=read.mock.calls.at(-1)![2] as AbortSignal;
  fireEvent.click(screen.getByRole('button',{name:'Refresh activity fixture'}));
  await waitFor(()=>expect(api.getMessages.mock.calls.length).toBeGreaterThan(2));
  expect(signal.aborted).toBe(false);
  expect(screen.queryByText('Getting things ready…')).toBeNull();
  expect(screen.queryByText('Waiting for this reply…')).not.toBeInTheDocument();
  expect(document.querySelector('[data-turn-id="'+durable+'"] .world-plan-agent-conversation__message--assistant')).toBeNull();
  const reads=read.mock.calls.length;
  await waitFor(()=>expect(read.mock.calls.length).toBeGreaterThan(reads),{timeout:3500});
  expect(post).toHaveBeenCalledTimes(1);
  expect(api.getHistory).not.toHaveBeenCalled();
});


it('keeps one reply Details view open through completion while the activity shortcut stays out of it',async()=>{
  const running={...makeTurn(1,'activity-turn','Question',null),lifecycle_status:'running' as const};
  const api=setupApi(history('conversation-a',4,[running]),false);
  function RefreshProbe(){const state=useWorldAgentConversationState();return <button onClick={()=>state?.setHistoryRefreshNonce(value=>value+1)}>Refresh completion fixture</button>;}
  render(<WorldAgentConversationProvider worldId={worldId}><RefreshProbe/>{conversationElement()}</WorldAgentConversationProvider>);
  await waitForConversationReady(false);fireEvent.click(screen.getByText('Trace',{selector:'summary'}));
  await waitFor(()=>expect(screen.getByText('Trace',{selector:'summary'}).closest('details')).toHaveAttribute('open'));
  api.setCurrent(history('conversation-a',4,[makeTurn(1,'activity-turn','Question','Completed reply')]));
  fireEvent.click(screen.getByRole('button',{name:'Refresh completion fixture'}));await screen.findByText('Completed reply');
  expect(screen.getAllByText('Trace',{selector:'summary'})).toHaveLength(1);
  expect(screen.getByText('Trace',{selector:'summary'}).closest('details')).toHaveAttribute('open');
  expect(document.querySelector('details.buddy-activity')).toBeNull();
});

it.each(['conversation','turn'])('does not open another %s reply when inspecting the current reply',async change=>{
  const api=setupApi(history('conversation-a',4,[makeTurn(1,'activity-turn','Question','Answer')]),false);
  function RefreshProbe(){const state=useWorldAgentConversationState();return <button onClick={()=>state?.setHistoryRefreshNonce(value=>value+1)}>Refresh identity fixture</button>;}
  render(<WorldAgentConversationProvider worldId={worldId}><RefreshProbe/>{conversationElement()}</WorldAgentConversationProvider>);
  await waitForConversationReady(false);fireEvent.click(screen.getByText('Trace',{selector:'summary'}));
  await waitFor(()=>expect(screen.getByText('Trace',{selector:'summary'}).closest('details')).toHaveAttribute('open'));
  api.setCurrent(history(change==='conversation'?'conversation-b':'conversation-a',change==='conversation'?5:4,[makeTurn(2,'new-turn','New question','New reply')]));
  fireEvent.click(screen.getByRole('button',{name:'Refresh identity fixture'}));await screen.findByText('New reply');
  expect(screen.getByText('Trace',{selector:'summary'}).closest('details')).not.toHaveAttribute('open');
  expect(document.querySelector('details.buddy-activity')).toBeNull();
});

it.each(['applied', 'discarded'] as const)('shows terminal Adventure review %s without fetching full history', async state => {
  const turn = makeTurn(1, 'review-turn', 'Suggest a change', 'Proposed text');
  const page = history('conversation-a', 4, [turn]);
  const api = setupApi(page, false);
  api.getMessages.mockImplementation(async () => {
    const light = api.messages(page);
    return {...light, messages: light.messages.map(row => ({...row, plan_review_state: state}))};
  });
  render(conversationElement());
  await waitForConversationReady(false);
  expect(screen.getByText(state === 'applied' ? 'Suggestion saved on the Plan.' : 'Suggestion discarded.')).toBeVisible();
  expect(screen.queryByText('Proposed text')).toBeNull();
  expect(api.getHistory).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText('Trace', {selector:'summary'}));
  await waitFor(() => expect(api.getHistory).toHaveBeenCalledTimes(1));
  await act(async () => { await api.getHistory.mock.results[0]!.value; });
  expect(screen.getByText(state === 'applied' ? 'Suggestion saved on the Plan.' : 'Suggestion discarded.')).toBeVisible();
  expect(screen.queryByText('Proposed text')).toBeNull();
});

it('shows native citations on initial lightweight history without opening Details',async()=>{
  const {savedCitationPreviewFixture}=await import('../test/savedCitationPreviewFixture');
  const {preview,answer,body,citation}=await savedCitationPreviewFixture('plan');
  const turn=makeTurn(1,'saved-native-turn','Which bridge?',answer);
  const page=history('conversation-a',4,[turn]);const api=setupApi(page,false);
  api.getMessages.mockImplementation(async()=>{const light=api.messages(page);return {...light,messages:light.messages.map(row=>({...row,citation_preview:preview}))};});
  const source=vi.spyOn(liveApi,'getAgentNativeBodyExcerpt').mockResolvedValue({schema:'dmb_agent_native_body_excerpt_read_v2',world_id:worldId,turn_id:turn.turn_id,citation_index:0,citation,content:body,display_label:'Bridge recap'});
  render(conversationElement());await waitForConversationReady(false);
  expect(screen.getByRole('button',{name:'Read source · Full document'})).toBeInTheDocument();expect(api.getHistory).not.toHaveBeenCalled();expect(source).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'My unsent message'}});
  fireEvent.click(screen.getByRole('button',{name:'Read source · Full document'}));
  expect(await screen.findByText(body)).toBeInTheDocument();expect(source).toHaveBeenCalledExactlyOnceWith(worldId,turn.turn_id,0);expect(api.getHistory).not.toHaveBeenCalled();
  expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('My unsent message');
  expect(screen.getByText('Trace').closest('details')).not.toHaveAttribute('open');
  expect(screen.queryByRole('button',{name:'Show citations'})).not.toBeInTheDocument();
});

it('keeps uncited lightweight reply text mounted when exact details hydrate',async()=>{
  const turn=makeTurn(1,'plain-saved-turn','Which bridge?','Saved plain reply');
  const page=history('conversation-a',4,[turn]);const api=setupApi(page,false);
  render(conversationElement());await waitForConversationReady(false);
  const before=await screen.findByText('Saved plain reply');
  expect(api.getHistory).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText('Trace'));
  await waitFor(()=>expect(api.getHistory).toHaveBeenCalledTimes(1));
  await waitFor(()=>expect(screen.queryByText('Loading reply details…')).not.toBeInTheDocument());
  expect(screen.getByText('Saved plain reply')).toBe(before);
});

it.each(['completed','interrupted'] as const)('shows saved selections before Details on an initial %s message and preserves them during hydration',async status=>{
 const ref={schema:'dmb_authored_graph_reference_v1' as const,managed_world_id:worldId,native_world_id:'native',binding_version:1,graph_revision:'pinned',node_id:'selected-node',label:'Selected saved object'};
 const selected={schema:'dmb_authored_references_v2' as const,references:[ref]};
 const turn={...makeTurn(1,'saved-reference-turn','Use my selection',status==='completed'?'Saved reply':null),lifecycle_status:status};
 const page=history('conversation-a',4,[turn]);const api=setupApi(page,false);
 // The saved input stays visible even when full reply details omit it.
 api.getMessages.mockImplementation(async()=>{const light=api.messages(page);return {...light,messages:light.messages.map(row=>({...row,authored_references:selected}))};});
 render(conversationElement());await waitForConversationReady(false);
 const chip=screen.getByRole('button',{name:'Inspect Selected saved object'});
 expect(api.getHistory).not.toHaveBeenCalled();
 fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'My unsent draft'}});
 fireEvent.click(screen.getByText('Trace',{selector:'summary'}));
 await waitFor(()=>expect(api.getHistory).toHaveBeenCalledTimes(1));
 await waitFor(()=>expect(screen.queryByText('Loading reply details…')).not.toBeInTheDocument());
 expect(screen.getByRole('button',{name:'Inspect Selected saved object'})).toBe(chip);
 expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('My unsent draft');
 expect(screen.queryByRole('button',{name:'Remove reference Selected saved object'})).not.toBeInTheDocument();
});

it('loads selected references on an older lightweight page without loading reply details',async()=>{
 const ref={schema:'dmb_authored_graph_reference_v1' as const,managed_world_id:worldId,native_world_id:'native',binding_version:1,graph_revision:'pinned',node_id:'older-node',label:'Earlier selected object'};
 const older={...makeTurn(1,'older-reference-turn','Earlier request','Earlier answer'),authored_references:{schema:'dmb_authored_references_v2' as const,references:[ref]}};
 const api=setupApi(history('conversation-a',4,[makeTurn(2,'newer-turn','New request','New answer')],2),false);
 api.setOlder(history('conversation-a',4,[older]));
 render(conversationElement());await waitForConversationReady(false);
 fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Unsent during pagination'}});
 fireEvent.click(screen.getByRole('button',{name:'Load earlier messages'}));
 expect(await screen.findByRole('button',{name:'Inspect Earlier selected object'})).toBeInTheDocument();
 expect(api.getHistory).not.toHaveBeenCalled();
 expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Unsent during pagination');
});


it('opens a lightweight saved Plan page review through one exact read without opening Details',async()=>{
 const turn=makeTurn(1,'saved-page-review','Create The Old Bath House','Preview ready');
 const page=history('conversation-a',4,[turn]);const api=setupApi(page,false);
 api.getMessages.mockImplementation(async()=>{const light=api.messages(page);return {...light,messages:light.messages.map(row=>({...row,reply_object:{kind:'page_object' as const,object_kind:'connected_page' as const,source:{world_id:worldId,conversation_id:light.conversation_id!,turn_id:row.turn_id,document_id:row.provenance.primary_work.object_id!,surface_id:'plan' as const}}}))};});
 render(conversationElement());await waitForConversationReady(false);
 expect(api.getHistory).not.toHaveBeenCalled();fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Keep my next thought'}});
 fireEvent.click(screen.getByRole('button',{name:'Review new page'}));await waitFor(()=>expect(api.getHistory).toHaveBeenCalledTimes(1));
 await waitFor(()=>expect(screen.queryByText('Loading reply sources…')).not.toBeInTheDocument());
 expect(screen.getByText('Trace',{selector:'summary'}).closest('details')).not.toHaveAttribute('open');
 expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Keep my next thought');
});


it('keeps the saved Plan review, text and unsent draft when its exact read fails',async()=>{
 const turn=makeTurn(1,'failed-page-review-read','Create The Old Bath House','Preview stays here');
 const page=history('conversation-a',4,[turn]);const api=setupApi(page,false);
 api.getMessages.mockImplementation(async()=>{const light=api.messages(page);return {...light,messages:light.messages.map(row=>({...row,reply_object:{kind:'page_object' as const,object_kind:'connected_page' as const,source:{world_id:worldId,conversation_id:light.conversation_id!,turn_id:row.turn_id,document_id:row.provenance.primary_work.object_id!,surface_id:'plan' as const}}}))};});
 api.getHistory.mockRejectedValue(new Error('Exact page review temporarily unavailable'));
 render(conversationElement());await waitForConversationReady(false);fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Keep drafting'}});
 fireEvent.click(screen.getByRole('button',{name:'Review new page'}));await screen.findByText('Exact page review temporarily unavailable');
 expect(screen.getByText('Preview stays here')).toBeInTheDocument();expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Keep drafting');
 expect(screen.getByRole('button',{name:'Review new page'})).toBeEnabled();
 expect(screen.getByText('Trace',{selector:'summary'}).closest('details')).not.toHaveAttribute('open');
});


it.each([undefined,'discuss','write_current_page'] as const)('retries a lightweight failed Plan only after exact inspection with its saved references and operation %s',async operation=>{
 const ref={schema:'dmb_authored_graph_reference_v1' as const,managed_world_id:worldId,native_world_id:'native',binding_version:1,graph_revision:'pinned',node_id:'original-node',label:'Original selection'};
 const references={schema:'dmb_authored_references_v2' as const,references:[ref]};
 const failed={...makeTurn(1,'light-retry','Original Plan question',null),lifecycle_status:'interrupted' as const,authored_references:references,...(operation?{plan_requested_operation:operation}:{})};
 const api=setupApi(history('conversation-a',4,[failed]),false);
 const pending=deferred<never>(),post=vi.spyOn(turnApi,'postWorldPlanAgentTurn').mockReturnValue(pending.promise);
 render(conversationElement());await waitForConversationReady(false);
 const retry=screen.getByRole('button',{name:'Retry question'});
 expect(api.getHistory).not.toHaveBeenCalled();expect(post).not.toHaveBeenCalled();
 fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'My newer independent draft'}});
 fireEvent.click(retry);await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
 const request=post.mock.calls[0][0];expect(request.message).toBe('Original Plan question');expect(request.authored_references).toEqual(references);expect(request.plan_requested_operation).toBe(operation);
 expect(api.getHistory).toHaveBeenCalledExactlyOnceWith(worldId,expect.objectContaining({limit:1,beforeSequence:2,includeTurnCorrelation:true}));
 expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('My newer independent draft');
 expect(screen.getByText('Trace',{selector:'summary'}).closest('details')).not.toHaveAttribute('open');
});

it.each([true,false])('never resubmits a linked reply against today’s selection after inspection=%s',async inspect=>{
 const turn={...makeTurn(1,'saved-link','Her mother.',null),lifecycle_status:'interrupted' as const,
   plan_requested_operation:'write_current_page' as const,saved_plan_reply:true as const};
 setupApi(history('conversation-a',4,[turn]),inspect);
 const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn');
 render(conversationElement({selectionGeneration:9}));
 await waitForConversationReady(inspect);
 fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'My newer draft'}});
 const retry=screen.queryByRole('button',{name:'Retry question'});
 if(retry)fireEvent.click(retry);
 expect(await screen.findByText(/This answer belongs to an earlier selection/)).toBeInTheDocument();
 expect(post).not.toHaveBeenCalled();
 expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('My newer draft');
});

it.each(['read-failure','foreign-pointer','changed-references','changed-editor'] as const)('keeps a lightweight Plan retry unsent after %s',async failure=>{
 const failed={...makeTurn(1,'guarded-light-retry','Retained question',null),lifecycle_status:'failed' as const};
 const page=history('conversation-a',4,[failed]),api=setupApi(page,false);
 const post=vi.spyOn(turnApi,'postWorldPlanAgentTurn');
 const gate=deferred<WorldAgentConversationHistoryResponse>();
 if(failure==='read-failure')api.getHistory.mockRejectedValue(new Error('Exact original unavailable'));
 const view=render(conversationElement());await waitForConversationReady(false);
 // Keep the display copy fixed while the deliberate exact read returns the changed owner.
 if(failure==='foreign-pointer'||failure==='changed-references')api.getMessages.mockResolvedValue(api.messages(page));
 if(failure==='foreign-pointer')api.setCurrent(history('conversation-b',5,[failed]));
 if(failure==='changed-references')api.setCurrent(history('conversation-a',4,[{...failed,authored_references:{schema:'dmb_authored_references_v2',references:[{schema:'dmb_authored_graph_reference_v1',managed_world_id:worldId,native_world_id:'native',binding_version:1,graph_revision:'pinned',node_id:'invented-node',label:'Changed input'}]}}]));
 if(failure==='changed-editor')api.getHistory.mockReturnValue(gate.promise);
 fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'Keep this newer draft'}});
 fireEvent.click(screen.getByRole('button',{name:'Retry question'}));
 if(failure==='changed-editor'){
  await waitFor(()=>expect(api.getHistory).toHaveBeenCalledTimes(1));
  view.rerender(conversationElement({revision:8}));
  gate.resolve({...page,schema:'dmb_agent_conversation_history_v3',turns:page.turns.map(row=>({...row,idempotency_key:'00000000-0000-4000-8000-000000000099'}))});
 }
 await waitFor(()=>expect(screen.getByRole('button',{name:'Retry question'})).toHaveAttribute('aria-busy','false'));
 expect(post).not.toHaveBeenCalled();expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('Keep this newer draft');
 if(failure!=='changed-editor')expect(screen.getByRole('alert')).toBeInTheDocument();
});


it('renders both saved Graph links on reopening from lightweight messages', async () => {
  const turn = makeTurn(1, '33333333-3333-4333-8333-333333333331', 'Create and connect', 'Saved both records.');
  const page = history('conversation-a', 4, [turn]);
  const api = setupApi(page, false);
  api.getMessages.mockImplementation(async () => {
    const light = api.messages(page);
    return {
      ...light, messages: light.messages.map(row => ({
        ...row, graph_write_receipt: { node_id: 'entity:node', assertion_id: 'assertion:edge',
          change: {before:null, after:'Elira → leads → Northern Watch'} },
      })),
    };
  });
  render(conversationElement());
  await waitForConversationReady(false);
  expect(screen.getByRole('link', { name: 'Open saved node' }))
    .toHaveAttribute('href', '/graph?' + new URLSearchParams({ world: worldId, node: 'entity:node' }));
  expect(screen.getByRole('link', { name: 'Open saved relationship' }))
    .toHaveAttribute('href', '/graph?' + new URLSearchParams({ world: worldId, edge: 'assertion:edge' }));
  const toggle = screen.getByText('View changes');
  expect(toggle.closest('details')).not.toHaveAttribute('open');
  fireEvent.click(toggle);
  expect(toggle.closest('details')).toHaveAttribute('open');
  expect(screen.getByText('Elira → leads → Northern Watch')).toBeVisible();
  expect(api.getHistory).not.toHaveBeenCalled();
  const undo = vi.spyOn(conversationLibraryApi, 'undoSavedAction')
    .mockRejectedValueOnce(new Error('Lost acknowledgement'))
    .mockResolvedValueOnce({operation_id:turn.turn_id,receipt:'42'});
  fireEvent.click(screen.getByRole('button', {name:'Undo'}));
  fireEvent.click(await screen.findByRole('button', {name:'Check Undo'}));
  expect(await screen.findByText('Undone')).toBeVisible();
  expect(screen.queryByRole('link', {name:'Open saved relationship'})).toBeNull();
  expect(undo).toHaveBeenCalledTimes(2);
  expect(undo).toHaveBeenCalledWith(worldId,'conversation-a',turn.turn_id);
  undo.mockRestore();
});

it('renders a saved statblock link from lightweight messages without treating it as history authority',async()=>{
 const turn=makeTurn(1,'33333333-3333-4333-8333-333333333331','Find the Meat Mind statblock','Found it');
 const page=history('conversation-a',4,[turn]);const api=setupApi(page,false);
 const reference={name:'Meat Mind',world_id:worldId,draft_id:'33333333-3333-4333-8333-333333333333',revision_id:'rev_dda9582a88ad4724997306791736975b'};
 api.getMessages.mockImplementation(async()=>{const light=api.messages(page);return {...light,messages:light.messages.map(row=>({...row,saved_statblocks:[reference]}))} as Awaited<ReturnType<typeof conversationLibraryApi.readActiveConversationMessages>>;});
 render(conversationElement());await waitForConversationReady(false);
 expect(screen.getByRole('link',{name:'Open Meat Mind statblock'})).toHaveAttribute('href',expect.stringContaining('revision=rev_dda9582a88ad4724997306791736975b'));
 expect(screen.queryByRole('group',{name:'World history unavailable'})).not.toBeInTheDocument();
 expect(api.getHistory).not.toHaveBeenCalled();
});

it.each(['completed','interrupted'] as const)('renders mixed Play references on initial %s lightweight history without loading receipts',async status=>{
 const {default:wire}=await import('../test/surface-native-play-http.json');
 const selected:import('../api/types').AuthoredReferencesV2=structuredClone(wire.request.authored_references);
 selected.references.push({schema:'dmb_authored_graph_reference_v1',managed_world_id:worldId,native_world_id:'native',binding_version:1,graph_revision:'pinned',node_id:'node',label:'Selected Play object'});
 selected.references[0]!.managed_world_id=worldId;
 selected.references[0]!.label='Selected Play passage';
 const provenance={...structuredClone(wire.provenance),world_id:worldId};
 const turn={...makeTurn(1,'saved-play-reference','Use the selected Play passage',status==='completed'?'Saved Play answer':null),provenance,lifecycle_status:status};
 const page=history('conversation-a',4,[turn]);const api=setupApi(page,false);
 api.getMessages.mockImplementation(async()=>{const light=api.messages(page);return {...light,messages:light.messages.map(row=>({...row,authored_references:selected}))} as Awaited<ReturnType<typeof conversationLibraryApi.readActiveConversationMessages>>;});
 render(conversationElement());await waitForConversationReady(false);
 expect(screen.getByText('Use the selected Play passage')).toBeInTheDocument();
 expect(screen.getByText('@Selected Play passage')).toBeInTheDocument();
 expect(screen.getByRole('button',{name:'Inspect Selected Play object'})).toBeInTheDocument();
 expect(screen.queryByRole('group',{name:'World history unavailable'})).not.toBeInTheDocument();
 expect(api.getHistory).not.toHaveBeenCalled();
 fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'My unsent draft'}});
 expect(screen.getByText('@Selected Play passage')).toBeInTheDocument();
 expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('My unsent draft');
});

it.each(['foreign-world','invalid-object','unknown-surface'] as const)('rejects %s in lightweight Play reference metadata',async fault=>{
 const {default:wire}=await import('../test/surface-native-play-http.json');
 const source={...structuredClone(wire.request.authored_references.references[0]!),managed_world_id:worldId,label:'Selected Play passage'};
 const selected={schema:'dmb_authored_references_v2',references:[fault==='invalid-object'?{schema:'dmb_authored_graph_reference_v1',managed_world_id:worldId,native_world_id:'native',binding_version:1,graph_revision:'pinned',node_id:'',label:'Selected Play passage'}:{...source,managed_world_id:fault==='foreign-world'?'other-world':worldId}]};
 const provenance={...structuredClone(wire.provenance),world_id:worldId,...(fault==='unknown-surface'?{surface_id:'unknown'}:{})};
 const turn={...makeTurn(1,'invalid-play-reference','Do not admit this selection',null),provenance,lifecycle_status:'interrupted' as const};
 const page=history('conversation-a',4,[turn]);const api=setupApi(page,false);
 api.getMessages.mockImplementation(async()=>{const light=api.messages(page);return {...light,messages:light.messages.map(row=>({...row,authored_references:selected}))} as Awaited<ReturnType<typeof conversationLibraryApi.readActiveConversationMessages>>;});
 render(conversationElement());
 expect(await screen.findByRole('group',{name:'World history unavailable'})).toBeInTheDocument();
 expect(api.getHistory).not.toHaveBeenCalled();
 expect(screen.queryByText('@Selected Play passage')).not.toBeInTheDocument();
});

it.each([true, false])('retains mixed references through Play submission and pending-request reload, open=%s',async(open)=>{
 const {default:wire}=await import('../test/surface-native-play-http.json');
 const runId=wire.request.primary_work.object_id;
 const source={...structuredClone(wire.request.authored_references.references[0]!),managed_world_id:worldId};
 const object:import('../api/types').AuthoredGraphReferenceV1={schema:'dmb_authored_graph_reference_v1',managed_world_id:worldId,native_world_id:source.native_world_id,binding_version:source.binding_version,graph_revision:source.knowledge_revision,node_id:'node:selected',label:'Selected Play object'};
 const refs=[source,object];
 writeComposerReferences(sessionStorage,worldId,runId,null,refs,null,'play');
 const observed = open ? "a1b21e44-b363-4eb4-95cd-7c25b0f54280" : null;
 const api=setupApi(history('be7a8094-0e68-4abc-ab94-eb46074048bb',4,observed?[makeTurn(1, observed, 'What is here?', 'The mill.')]:[]),false);
 const post=vi.spyOn(turnApi,'postWorldPlayAgentTurn').mockImplementation(()=>new Promise(()=>{}));
 const playMode={admittedRun:{worldId,runId,runRevision:wire.request.primary_work.expected_revision,
  contentBasis:wire.request.primary_work.play_content_basis,surfaceInstanceId:wire.request.surface.instance_id,
  beatId:wire.request.play_target.beat_id,sceneId:wire.request.play_target.scene_id}};
 const view=render(conversationElement({playMode}));await waitForConversationReady(false);
 const input=screen.getByLabelText('Message DungeonBuddy');
 await waitFor(()=>expect(input).toBeEnabled());
 fireEvent.click(screen.getByRole('button',{name:'@ Reference'}));
 expect(screen.getByRole('button',{name:'Objects',exact:true})).toBeInTheDocument();
 expect(screen.getByRole('button',{name:'Sources',exact:true})).toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'@ Reference'}));
 fireEvent.change(input,{target:{value:'Use these selected references without changing the Run.'}});
 fireEvent.click(screen.getByRole('button',{name:'Send message'}));
 await waitFor(()=>expect(post).toHaveBeenCalledTimes(1));
 expect(post.mock.calls[0]![0].authored_references).toEqual({schema:'dmb_authored_references_v2',references:refs});
 expect(post.mock.calls[0]![0].conversation_baseline).toEqual({
   expected_active_conversation_id:'be7a8094-0e68-4abc-ab94-eb46074048bb',
   expected_pointer_revision:4,observed_reply_id:observed,
 });
 const id=post.mock.calls[0]![0].turn_id,key=canonicalPendingKey(worldId,id),saved=localStorage.getItem(key);
 expect(JSON.parse(saved!).request.conversation_baseline).toEqual(post.mock.calls[0]![0].conversation_baseline);
 expect(saved).not.toBeNull();
 view.unmount();
 harness.agent.paneState.isOpen=open;
 const reloaded=render(conversationElement({playMode}));
 const retainedKey=`${legacyPendingKey(worldId)}:retained:${id}`;
 await waitFor(()=>expect(localStorage.getItem(retainedKey)).toBe(saved));
 if(!open){
   expect(screen.queryByLabelText('Message DungeonBuddy')).toBeNull();
   harness.agent.paneState.isOpen=true;
   reloaded.rerender(conversationElement({playMode}));
 }
 await waitForConversationReady(false);
 fireEvent.click(screen.getByTitle('Conversation options'));
 const kept=await screen.findByLabelText('Requests kept for later');
 fireEvent.click(within(kept).getByText(/Kept for later/));
 expect(within(kept).getByLabelText('Kept request references')).toHaveTextContent('Selected Play object');
 expect(localStorage.getItem(retainedKey)).toBe(saved);
 expect(post).toHaveBeenCalledTimes(1);
 expect(api.getHistory).not.toHaveBeenCalled();
});

it.each(['failed','interrupted'] as const)('retains the lightweight %s reply notice and recovery controls',async lifecycle=>{
 const turn={...makeTurn(1,'terminal-empty','Keep the failure visible',null),lifecycle_status:lifecycle};
 setupApi(history('conversation-a',4,[turn]),false);render(conversationElement());await waitForConversationReady(false);
 expect(await screen.findByText('This reply did not finish.')).toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'Reply error report'})).not.toBeInTheDocument();
 expect(screen.getAllByText('Trace',{selector:'summary'})).toHaveLength(1);
 expect(screen.queryByText('Waiting for this reply…')).not.toBeInTheDocument();
 expect(document.querySelector('[data-turn-id="terminal-empty"] .world-plan-agent-conversation__message--assistant')).not.toBeNull();
 expect(screen.getByRole('button',{name:'Retry question'})).toBeInTheDocument();
});

it.each([true, false])('uses the reviewed statblock entry point on lightweight reopen (%s)', async reviewed => {
  const turn = makeTurn(1, '33333333-3333-4333-8333-333333333331',
    'Draft a variant for review', 'Writer statblock copy', 'build');
  const page = history('conversation-a', 4, [turn]);
  const api = setupApi(page, false);
  api.getMessages.mockImplementation(async () => {
    const light = api.messages(page);
    return {
      ...light,
      messages: light.messages.map(row => ({
        ...row, conversation_draft_available: true as const,
        ...(reviewed ? { variant_draft_reviewed: true as const } : {}),
      })),
    };
  });
  render(conversationElement());
  await screen.findByRole('button', { name: 'Open draft' });
  const displayed = reviewed ? 'Open the statblock draft to review the mechanics.' : 'Writer statblock copy';
  const suppressed = reviewed ? 'Writer statblock copy' : 'Open the statblock draft to review the mechanics.';
  expect(screen.getByText(displayed)).toBeInTheDocument();
  expect(screen.queryByText(suppressed)).not.toBeInTheDocument();
  expect(api.getHistory).not.toHaveBeenCalled();
});

it("skips transcript grouping in a closed Run and shows saved history on reopening", async () => {
  setupApi(history("conversation-a", 4, [makeTurn(1, "old", "Old message", "Old reply")]), false);
  const groups = vi.spyOn(attempts, "groupConversationAttempts");
  const props = { playMode: { admittedRun: null } };
  harness.agent.paneState.isOpen = false;
  const view = render(conversationElement(props));
  expect(groups).not.toHaveBeenCalled();
  harness.agent.paneState.isOpen = true;
  view.rerender(conversationElement(props));
  await waitForConversationReady(false);
  expect(await screen.findByText("Old reply")).toBeInTheDocument();
  expect(groups).toHaveBeenCalled();
  groups.mockClear();
  harness.agent.paneState.isOpen = false;
  view.rerender(conversationElement(props));
  expect(groups).not.toHaveBeenCalled();
  expect(screen.queryByText("Old reply")).toBeNull();
});

it("reports a shared stale scene once and keeps independent edit warnings", async () => {
  setupApi(history("conversation-a", 2, [makeTurn(1, "turn-1", "Question", "Answer")]));
  const messages = document.createElement("div");
  const context = document.createElement("div");
  const props: ConversationTestProps = {
    presentationHosts: { header: null, context, messages, composer: null },
    playableTarget: { kind: "scene", id: "scene:opening" },
    playableTargetStale: true,
  };
  const view = render(conversationElement(props));
  await within(messages).findByText("Answer");
  expect(within(messages).getByRole("alert")).toHaveTextContent("Select the scene again before asking or proposing changes.");
  expect(within(context).queryByRole("alert")).toBeNull();
  const composer = document.createElement("div");
  const docked = { ...props, presentationHosts: { header: null, context, messages, composer } };
  view.rerender(conversationElement(docked));
  expect(within(messages).queryByRole("alert")).toBeNull();
  expect(within(context).queryByRole("alert")).toBeNull();
  expect(within(composer).getByRole("alert")).toHaveTextContent("Select the scene again");
  view.rerender(conversationElement({
    ...docked,
    playableEditTarget: { kind: "beat", id: "beat:arrival", generation: 1 },
    playableEditTargetStale: true,
  }));
  expect(within(composer).getAllByRole("alert")).toHaveLength(2);
  view.rerender(conversationElement({ ...docked, playableTargetStale: false }));
  expect(within(composer).queryByRole("alert")).toBeNull();
});

it('keeps a newer draft and Send available if optional paging fails', async()=>{
  const api=setupApi(history('conversation-a',4,[makeTurn(52,'latest','Recent question','Recent answer')],52),false);
  render(conversationElement());await waitForConversationReady(false);
  api.getMessages.mockRejectedValueOnce(new TypeError('connection lost'));
  fireEvent.change(screen.getByLabelText('Message DungeonBuddy'),{target:{value:'New draft'}});
  fireEvent.click(screen.getByRole('button',{name:'Load earlier messages'}));
  expect(await screen.findByText(/Earlier messages could not load/)).toBeVisible();
  expect(screen.getByLabelText('Message DungeonBuddy')).toHaveValue('New draft');
  expect(screen.getByRole('button',{name:'Send message'})).toBeEnabled();
  expect(screen.getByRole('button',{name:'New conversation'})).toBeEnabled();
});

it('restores a pending Graph question without blocking the composer or requiring full history', async () => {
  const id = '33333333-3333-4333-8333-333333333331';
  const page = history('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 4, [makeTurn(1, id, 'Save the connection', 'Which Shepherd?')]);
  const api = setupApi(page, false);
  api.getMessages.mockImplementation(async () => {
    const light = api.messages(page);
    return {...light, messages: light.messages.map(row => ({...row, user_question: {
      surfaces:["build","plan"], question_turn: id, mode:'choose' as const, prompt:'Which Shepherd do you mean?', preview:'… → leads → Northern Watch', consequence:'Choose a match to save this connection.',
      choices: ['Ferryman', 'Keeps the flock'].map((detail, i) => ({
        name: 'Shepherd', kind: 'person', detail, key: id.slice(0, -1) + i, view: {path:'/graph', parameter:'node', id:'node-' + i}
      }))
    }}))};
  });
  render(conversationElement());
  await waitForConversationReady(false);
  expect(screen.getByRole('group', {name: 'Which Shepherd do you mean?'})).toBeInTheDocument();
  expect(screen.getByRole('button', {name: /Shepherd.*Ferryman/})).toBeEnabled();
  expect(screen.getByRole('button', {name: 'Cancel request'})).toBeEnabled();
  expect(screen.getByLabelText('Message DungeonBuddy')).toBeEnabled();
  expect(api.getHistory).not.toHaveBeenCalled();
  const post = vi.spyOn(turnApi, 'postWorldQuestion').mockRejectedValueOnce(
    new liveApi.LiveApiError('Changed', 409, {code:'question_answer_stale'}));
  api.getMessages.mockResolvedValue(api.messages(page));
  fireEvent.click(screen.getByRole('button', {name:/Shepherd.*Ferryman/}));
  await waitFor(()=>expect(post).toHaveBeenCalledOnce());
  await waitFor(()=>expect(screen.queryByRole('group',{name:'Which Shepherd do you mean?'})).toBeNull());
  expect(screen.getByLabelText('Message DungeonBuddy')).toBeEnabled();
  expect(screen.getByRole('button',{name:'New conversation'})).toBeEnabled();
});

it.each(['Apply', 'Dismiss'])('restores a requested preview and retires stale %s without blocking chat', async control => {
  const id = '33333333-3333-4333-8333-333333333332';
  const page = history('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 4, [makeTurn(1, id, 'Preview this', 'Preview only.')]);
  const api = setupApi(page, false);
  api.getMessages.mockImplementation(async () => {
    const light = api.messages(page);
    return {...light, messages: light.messages.map(row => ({...row, user_question: {
      surfaces:["build","plan"], question_turn: id, mode:'preview' as const, prompt:'Proposed change', preview:'One → two',
      consequence:'Apply saves the change.', choices:[]
    }}))};
  });
  render(conversationElement());
  await waitForConversationReady(false);
  expect(screen.getByRole('group', {name:'Proposed change'})).toHaveTextContent('One → two');
  expect(screen.queryByRole('button', {name:'Send answer'})).toBeNull();
  const post = vi.spyOn(turnApi, 'postWorldQuestion').mockRejectedValueOnce(
    new liveApi.LiveApiError('Changed', 409, {code:'question_answer_stale'}));
  api.getMessages.mockResolvedValue(api.messages(page));
  fireEvent.click(screen.getByRole('button', {name:control}));
  await waitFor(()=>expect(post).toHaveBeenCalledOnce());
  await waitFor(()=>expect(screen.queryByRole('group', {name:'Proposed change'})).toBeNull());
  expect(screen.getByLabelText('Message DungeonBuddy')).toBeEnabled();
  expect(screen.getByRole('button',{name:'New conversation'})).toBeEnabled();
});

it('drops stale saved Graph links after full inspection when only the undo receipt changes', async () => {
  const change = {before:null, after:'Elira → leads → Northern Watch'};
  const receipt = {node_id:'node', assertion_id:'edge', change};
  const turn = {...makeTurn(1,'33333333-3333-4333-8333-333333333331','Connect','Saved.'), graph_write_receipt:receipt};
  const other = {...makeTurn(2,'33333333-3333-4333-8333-333333333332','Connect again','Saved again.'),
    graph_write_receipt:{...receipt, assertion_id:'other'}};
  const page = history('conversation-a',4,[turn,other]);
  const api = setupApi(page);
  let undone = false;
  api.getMessages.mockImplementation(async () => {
    const light = api.messages(page);
    const latest = undone ? {...change,undo:{operation_id:turn.turn_id,receipt:'1'}} : change;
    return {...light,messages:light.messages.map(row => ({...row,graph_write_receipt:{
      ...(row.sequence === 1 ? receipt : other.graph_write_receipt), change:latest}}))};
  });
  render(conversationElement());
  await waitForConversationReady();
  await waitFor(() => expect(api.getHistory).toHaveBeenCalled());
  await waitFor(() => expect(api.getHistory).toHaveBeenCalledTimes(2));
  await waitFor(() => expect(screen.queryByText('Loading reply details…')).toBeNull());
  // Another surface has undone the first. Undoing the second refreshes both.
  const undo = vi.spyOn(conversationLibraryApi,'undoSavedAction')
    .mockResolvedValueOnce({operation_id:other.turn_id,receipt:'2'});
  undone = true;
  fireEvent.click(screen.getAllByRole('button',{name:'Undo'})[1]!);
  await waitFor(() => expect(screen.getAllByText('Undone')).toHaveLength(2));
  undo.mockRestore();
  expect(screen.queryByRole('button',{name:'Undo'})).toBeNull();
  expect(screen.queryByRole('link',{name:'Open saved relationship'})).toBeNull();
});

it.each(['unavailable','stale','saved','lost acknowledgement','foreign history','wrong key','wrong instance','wrong scene','foreign','missing owner'])('only answers an offered question from the current Run, %s', async outcome => {
  const eligible = outcome !== 'unavailable';
  const historyReply=['lost acknowledgement','foreign history','wrong key','wrong instance'].includes(outcome);
  const {nativePlaySourceFixture} = await import('../test/nativePlayContextFixture');
  const {default:wire}=await import('../test/surface-native-play-http.json');
  const id='33333333-3333-4333-8333-333333333331';
  const page=history('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',4,[makeTurn(1,id,'Correct the record','Which page?')]);
  const api=setupApi(page,false);
  const light=api.messages(page);
  api.getMessages.mockResolvedValue({...light,messages:light.messages.map(row=>({...row,user_question:{
    surfaces:eligible?['build','play']:['build'], question_turn:id,mode:'choose' as const,prompt:'Which page?',
    preview:'Correct the record',consequence:'Choose the account to change.',
    choices:[{name:'Journal',kind:'page',detail:'Founding',key:id,view:{path:'/build',parameter:'documentId',id:'doc'}}],
  }}))});
  const playMode={admittedRun:{worldId,runId:wire.request.primary_work.object_id,runRevision:wire.request.primary_work.expected_revision,
    contentBasis:wire.request.primary_work.play_content_basis,surfaceInstanceId:wire.request.surface.instance_id,
    beatId:wire.request.play_target.beat_id,sceneId:wire.request.play_target.scene_id}};
  const post=vi.spyOn(turnApi,'postWorldPlayAgentTurn').mockImplementationOnce(async request=>{
    if (outcome==='stale') throw new liveApi.LiveApiError('Changed',409,{code:'question_answer_stale'});
    const {context,provenance} = nativePlaySourceFixture(outcome==='wrong scene'||outcome==='foreign history'
      ? {...request,play_target:{...request.play_target,scene_id:'scene:different'}} : request);
    if (historyReply) {
      if (outcome==='wrong instance') provenance.surface_instance_id='another-instance';
      const saved={...page,schema:'dmb_agent_conversation_history_v4',turns:[...page.turns,{
        schema:'dmb_agent_conversation_history_play_source_turn_v1',
        turn_id:outcome==='wrong key'?request.turn_id:'33333333-3333-4333-8333-333333333332',
        idempotency_key:outcome==='wrong key'?id:await expectedHistoryCorrelationKey(worldId,request.turn_id),
        sequence:2,lifecycle_status:'completed',
        user_text:request.message,assistant_text:'Recovered Run answer.',
        provenance:{...provenance,capability_reply:true},play_source_context:{...context,delivery_replay:true},
      }]} as WorldAgentConversationHistoryResponse;
      api.setCurrent(saved);
      api.getMessages.mockResolvedValue(api.messages(saved));
      throw new TypeError('connection lost after commit');
    }
    const base=agentResponse(request as unknown as WorldPlanAgentTurnRequestV1,
      outcome==='foreign'?id:page.conversation_id!, 'Saved.');
    return {...base,schema:'dmb_agent_play_source_turn_response_v1',
      surface:{...base.surface,surface_id:'play'},
      primary_work:{...base.primary_work,kind:'run',object_id:request.primary_work.object_id,content_basis:null},
      conversation:{...base.conversation,pointer_status:'reused'},
      ...(outcome==='missing owner'?{}:{capability_reply:true}),play_source_context:context,
    } as unknown as Awaited<ReturnType<typeof turnApi.postWorldPlayAgentTurn>>;
  });
  render(conversationElement({playMode}));
  await waitForConversationReady(false);
  const input=screen.getByLabelText('Message DungeonBuddy');
  await waitFor(()=>expect(input).toBeEnabled());
  const button=screen.queryByRole('button',{name:/Journal.*Founding/});
  if (!eligible) {
    expect(button).toBeNull();
    expect(post).not.toHaveBeenCalled();
    return;
  }
  expect(button).toBeEnabled();
  fireEvent.change(input,{target:{value:'Separate unsent note'}});
  api.getMessages.mockResolvedValue(light);
  fireEvent.click(button!);
  await waitFor(()=>expect(post).toHaveBeenCalledOnce());
  const request=post.mock.calls[0]![0];
  expect(request.conversation_baseline).toEqual({expected_active_conversation_id:page.conversation_id,expected_pointer_revision:4,
    observed_reply_id:id,question_answer:{action:'select',key:id,question_turn:id}});
  expect(request.primary_work).toEqual({kind:"run",object_id:playMode.admittedRun.runId,
    expected_revision:playMode.admittedRun.runRevision,play_content_basis:playMode.admittedRun.contentBasis});
  expect(request.authored_references).toBeUndefined();
  const key=canonicalPendingKey(worldId,request.turn_id);
  const retainedKey=`${legacyPendingKey(worldId)}:retained:${request.turn_id}`;
  if (outcome==='lost acknowledgement') {
    expect(await screen.findByText('Recovered Run answer.')).toBeVisible();
    await waitFor(()=>expect(localStorage.getItem(retainedKey)).toBeNull());
    expect(post).toHaveBeenCalledOnce();
  } else if (outcome!=='stale' && outcome!=='saved') {
    if (historyReply) expect(await screen.findByText('Recovered Run answer.')).toBeVisible();
    await waitFor(()=>expect(localStorage.getItem(retainedKey)).not.toBeNull());
    expect(JSON.parse(localStorage.getItem(retainedKey)!).request).toEqual(request);
    expect(post).toHaveBeenCalledOnce();
    return;
  }
  await waitFor(()=>expect(screen.queryByRole('button',{name:/Journal.*Founding/})).toBeNull());
  expect(localStorage.getItem(key)).toBeNull();
  expect(localStorage.getItem(retainedKey)).toBeNull();
  expect(input).toHaveValue('Separate unsent note');
  expect(screen.getByRole('button',{name:'New conversation'})).toBeEnabled();
});
