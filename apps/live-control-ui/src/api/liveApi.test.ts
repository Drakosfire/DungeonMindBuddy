import { afterEach, describe, expect, it, vi } from "vitest";

import {
  getNativeGraphObjects,
  inspectCurrentWorldEntity,
  activateStatblockRetrieval,
  commitTiptapMarkdownWrite,
  invalidateHostedGraphAccess,
  commitWorldRunbookMarkdownWrite,
  admitNativeWorldSource,
  createWorldContainer,
  createWorldOwnedPlan,
  createWorldOwnedRunbook,
  getWorldOwnedRunbook,
  getWorldOwnedRunbookCommittedRevision,
  getWorldOwnedRunbookSnapshot,
  listWorldOwnedPlans,
  listWorldPlanInventoryPage,
  listWorkspacePageInventory,
  listWorldOwnedRunbooks,
  createWorkspaceDocument,
  DEFAULT_PLANNING_MANIFEST_PATH,
  getArtifact,
  getSurfaceSessionViews,
  getPlayActiveRun,
  getWorldPlayActiveRun,
  getBuildSourceNavigation,
  getCapabilities,
  getGraphIngestRuns,
  getNativeWorldSourceAdmissionStatus,
  getGoldGraphProjection,
  LiveApiError,
  isValidWorldPlanGraphContextFailure,
  NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT,
  listWorldContainers,
  listWorkspaceDocuments,
  putPlayRun,
  getPlayRun,
  putPlayActiveRun,
  putWorldPlayActiveRun,
  putPlayRunReferenceManifest,
  getWorldPlayRun,
  getWorldPlayRunOpening,
  listWorldPlayRuns,
  putWorldPlayRun,
  putWorldPlayRunProgress,
  putWorldPlayRunRebase,
  prepareWorldRunbookMarkdownWrite,
  postLiveQuery,
  postIndexAgentTurn,
  postWorldPlanDocumentEditProposal,
  getWorldPlanDocumentEditActions,
  postWorldPlanAgentTurn,
  postThreatQueryHydration,
  postWorldGraphProjection,
  postManagedWorldGraphProjection,
  postWorldGraphCompleteObject,
  postWorldGraphSourceAnchorRead,
  setNativeGraphAccessToken,
  getGeneratedStatblock,
  getStatblockWorkbenchDraft,
  getStatblockWorkbenchSample,
  getStatblockCandidate,
  createThreatDraft,
  generateThreatDraftCandidate,
  getThreatDraft,
  validateStatblockDefinition,
  acceptThreatDraftMechanics,
  beginThreatPublicationOperation,
  confirmThreatPublicationCommit,
  getAcceptanceOperation,
  getThreatPublicationCommit,
  reconcileAcceptanceOperation,
  reviseThreatDraftCandidate,
  prepareThreatIdentityCandidates,
  listGeneratedStatblocks,
  listStatblockWorkbenchDrafts,
  postCommand,
  postCitationSource,
  postStatblockWorkbenchCommand,
  prepareTiptapMarkdownWrite,
  storeStatblockWorkbenchDraft,
  verifyStatblockRetrieval,
} from "./liveApi";
import type {
  CreateWorkspaceDocumentRequest,
  ProjectionCommand,
  ProjectionWriteResult,
  StoreStatblockDraftRequest,
  TiptapMarkdownWritePrepareResponse,
  WorldPlanAgentTurnRequestV1,
  WorldPlanDocumentEditProposalRequest,
  WorkspaceDocumentRecord,
} from "./types";

afterEach(() => setNativeGraphAccessToken(null));

it("resolves an explicit current World link with one entity request", async () => {
  setNativeGraphAccessToken("test-only-local-operator-credential-value");
  const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse({}));
  try {
    await inspectCurrentWorldEntity("world-a", "ent:mill", new AbortController().signal);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/native-graph-inspection/read");
    expect(JSON.parse(String(init?.body))).toEqual({
      resolve: "current", scope: {managed_world_id: "world-a", scope_mode: "world", campaign_id: null},
      selection: {kind: "entity", entity_id: "ent:mill"},
    });
  } finally {
    fetchSpy.mockRestore();
  }
});

it("requests only the Graph object index for the selected World", async () => {
  setNativeGraphAccessToken("test-only-local-operator-credential-value");
  const scope = {managed_world_id: "world-a", scope_mode: "world" as const, campaign_id: null};
  const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse({objects: []}));
  try {
    await getNativeGraphObjects(scope);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/native-graph-inspection/catalog");
    expect(JSON.parse(String(init?.body))).toEqual({...scope, view: "objects"});
  } finally {
    fetchSpy.mockRestore();
  }
});

describe("Index Agent turn transport", () => {
  afterEach(() => vi.restoreAllMocks());

  it("posts the exact no-work/no-graph Index request to the accepted endpoint", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const request = {
      schema: "dmb_agent_turn_request_v1" as const,
      client_thread_id: "thread-1",
      turn_id: "turn-1",
      surface: { surface_id: "index" as const, instance_id: "index-instance" },
      owner_scope: { kind: "world" as const, world_id: "world-a" },
      primary_work: null,
      client_work_state: "none" as const,
      graph_request: { mode: "none" as const },
      graph_selection: null,
      message: "Hello",
    };
    const response = { schema: "dmb_agent_turn_response_v1", turn_id: "turn-1" };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(response));
    await expect(postIndexAgentTurn(request)).resolves.toEqual(response);
    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe("/api/live/agent/turn");
    expect(fetchSpy.mock.calls[0]?.[1]?.method).toBe("POST");
    expect(JSON.parse(String(fetchSpy.mock.calls[0]?.[1]?.body))).toEqual(request);
  });

  it("preserves endpoint rejection as an API error", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(
      { detail: "World ownership changed" },
      { ok: false, status: 409, statusText: "Conflict" },
    ));
    await expect(postIndexAgentTurn({
      schema: "dmb_agent_turn_request_v1",
      client_thread_id: "thread-1",
      turn_id: "turn-1",
      surface: { surface_id: "index", instance_id: "index-instance" },
      owner_scope: { kind: "world", world_id: "world-a" },
      primary_work: null,
      client_work_state: "none",
      graph_request: { mode: "none" },
      graph_selection: null,
      message: "Hello",
    })).rejects.toMatchObject({ name: "LiveApiError", status: 409 });
  });

  it("sends the in-memory credential on graph-enabled Agent requests", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema: "dmb_agent_turn_response_v1" }),
    );
    const request = {
      schema: "dmb_agent_turn_request_v1",
      client_thread_id: "thread-graph-auth",
      turn_id: "turn-graph-auth",
      surface: { surface_id: "index", instance_id: "index-instance" },
      owner_scope: { kind: "world", world_id: "world-a" },
      primary_work: null,
      client_work_state: "none",
      graph_request: {
        mode: "world",
        world_id: "world-a",
        campaign_id: null,
        revision_pin: null,
        focus: { kind: "none", session_id: null, campaign_id: null },
      },
      graph_selection: null,
      message: "Read the graph.",
    } as unknown as IndexAgentTurnRequestV1;

    await postIndexAgentTurn(request);
    expect(new Headers(fetchSpy.mock.calls[0]?.[1]?.headers).get("Authorization")).toBe(
      "Bearer test-only-local-operator-credential-value",
    );
  });
});

describe("World Plan Agent turn transport", () => {
  afterEach(() => vi.restoreAllMocks());

  it.each([
    ["managed_world_unresolved", 404],
    ["native_binding_invalid", 409],
    ["graph_revision_unavailable", 409],
    ["graph_read_failed", 503],
    ["graph_evidence_invalid", 502],
    ["provider_envelope_over_budget", 413],
    ["receipt_freeze_failed", 503],
  ] as const)("accepts the mapped pre-dispatch failure %s at HTTP %s", (failureCode, status) => {
    const failure = {
      schema: "dmb_plan_world_graph_context_failure_v1",
      status: "pre_dispatch_failed",
      failure_code: failureCode,
      provider_dispatched: false,
      automatic_downgrade: false,
    } as const;

    expect(isValidWorldPlanGraphContextFailure(failure, failureCode, status)).toBe(true);
  });

  it.each([
    {
      label: "unknown failure codes",
      failure: {
        schema: "dmb_plan_world_graph_context_failure_v1",
        status: "pre_dispatch_failed",
        failure_code: "unknown_pre_dispatch_failure",
        provider_dispatched: false,
        automatic_downgrade: false,
      },
      responseCode: "unknown_pre_dispatch_failure",
      responseStatus: 413,
    },
    {
      label: "contradictory response codes",
      failure: {
        schema: "dmb_plan_world_graph_context_failure_v1",
        status: "pre_dispatch_failed",
        failure_code: "native_binding_invalid",
        provider_dispatched: false,
        automatic_downgrade: false,
      },
      responseCode: "provider_envelope_over_budget",
      responseStatus: 413,
    },
    {
      label: "an HTTP status outside the mapped pair",
      failure: {
        schema: "dmb_plan_world_graph_context_failure_v1",
        status: "pre_dispatch_failed",
        failure_code: "provider_envelope_over_budget",
        provider_dispatched: false,
        automatic_downgrade: false,
      },
      responseCode: "provider_envelope_over_budget",
      responseStatus: 503,
    },
    {
      label: "missing response codes",
      failure: {
        schema: "dmb_plan_world_graph_context_failure_v1",
        status: "pre_dispatch_failed",
        failure_code: "provider_envelope_over_budget",
        provider_dispatched: false,
        automatic_downgrade: false,
      },
      responseCode: null,
      responseStatus: 413,
    },
    {
      label: "malformed failures with extra fields",
      failure: {
        schema: "dmb_plan_world_graph_context_failure_v1",
        status: "pre_dispatch_failed",
        failure_code: "provider_envelope_over_budget",
        provider_dispatched: false,
        automatic_downgrade: false,
        retryable: true,
      },
      responseCode: "provider_envelope_over_budget",
      responseStatus: 413,
    },
  ] as const)("rejects $label", ({ failure, responseCode, responseStatus }) => {
    expect(isValidWorldPlanGraphContextFailure(failure, responseCode, responseStatus)).toBe(false);
  });

  it("posts the exact saved-Plan no-graph request to the accepted endpoint", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const request: WorldPlanAgentTurnRequestV1 = {
      schema: "dmb_agent_turn_request_v1",
      client_thread_id: "thread-world-plan",
      turn_id: "turn-world-plan",
      surface: { surface_id: "plan", instance_id: "plan-instance" },
      owner_scope: { kind: "world", world_id: "world-a" },
      primary_work: { kind: "plan", object_id: "document-1", expected_revision: 3 },
      client_work_state: "saved_dirty",
      graph_request: { mode: "none" },
      graph_selection: null,
      message: "How should I organize this session?",
    };
    const response = { schema: "dmb_agent_turn_response_v1", turn_id: request.turn_id,
      client_thread_id: request.client_thread_id, surface: request.surface,
      owner_scope: { owner_id: request.owner_scope.world_id } };
    const dispatch = vi.fn();
    const terminal = vi.fn();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
      expect(dispatch).toHaveBeenCalledTimes(1);
      expect(terminal).not.toHaveBeenCalled();
      return mockJsonResponse(response);
    });

    await expect(postWorldPlanAgentTurn(request, undefined, {onDispatch:dispatch,onTerminal:terminal})).resolves.toEqual(response);

    expect(terminal).toHaveBeenCalledTimes(1);
    expect(fetchSpy).toHaveBeenCalledTimes(1);

    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe("/api/live/agent/turn");
    expect(fetchSpy.mock.calls[0]?.[1]?.method).toBe("POST");
    expect(JSON.parse(String(fetchSpy.mock.calls[0]?.[1]?.body))).toEqual(request);
    expect(new Headers(fetchSpy.mock.calls[0]?.[1]?.headers).get("Authorization")).toBe(
      "Bearer test-only-local-operator-credential-value",
    );
    expect(fetchSpy.mock.calls[0]?.[1]?.redirect).toBe("error");
    expect(JSON.stringify(request)).not.toContain("local-plan:");
    expect(String(fetchSpy.mock.calls[0]?.[1]?.body)).not.toContain("test-only-local-operator-credential-value");
  });

  it("transports only the versioned Playable identity with a committed Plan basis", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const request: WorldPlanAgentTurnRequestV1 = {
      schema: "dmb_agent_turn_request_v1",
      client_thread_id: "thread-world-plan-target",
      turn_id: "turn-world-plan-target",
      surface: { surface_id: "plan", instance_id: "plan-instance" },
      owner_scope: { kind: "world", world_id: "world-a" },
      primary_work: {
        kind: "plan",
        object_id: "document-1",
        expected_revision: 3,
        expected_revision_n: 4,
        expected_content_sha256: "b".repeat(64),
      },
      playable_target: {
        schema: "dmb_plan_playable_target_v1",
        kind: "scene",
        id: "scene:arrival",
      },
      client_work_state: "saved_dirty",
      graph_request: { mode: "none" },
      graph_selection: null,
      message: "What happens at arrival?",
    };
    const response = { schema: "dmb_agent_turn_response_v1", turn_id: request.turn_id };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(response));

    await expect(postWorldPlanAgentTurn(request)).resolves.toEqual(response);

    const body = String(fetchSpy.mock.calls[0]?.[1]?.body);
    expect(JSON.parse(body)).toEqual(request);
    expect(body).not.toContain("scene body text");
    expect(body).not.toContain("committed_plan_markdown");
  });
});

describe("World Plan edit proposal transport", () => {
  afterEach(() => vi.restoreAllMocks());

  it("posts the exact session-free World proposal contract to its separate endpoint", async () => {
    const request: WorldPlanDocumentEditProposalRequest = {
      idempotency_key: "00000000-0000-4000-8000-000000000020",
      document_id: "document-1",
      world_id: "world-a",
      base_revision: 3,
      base_content_sha256: "a".repeat(64),
      draft_markdown: "# Local draft",
      draft_sha256: "b".repeat(64),
      target_kind: "replace_selection",
      selected_text: "Local draft",
      instruction: "Make it more tense.",
      conversation_history: [],
    };
    const response = { schema_version: "dmb_world_plan_document_edit_proposal_v1" };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(response));

    await expect(postWorldPlanDocumentEditProposal(request)).resolves.toEqual(response);

    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe("/api/live/world-plan-edit/propose");
    expect(fetchSpy.mock.calls[0]?.[1]?.method).toBe("POST");
    expect(JSON.parse(String(fetchSpy.mock.calls[0]?.[1]?.body))).toEqual(request);
    expect(JSON.stringify(request)).not.toContain("session");
    expect(JSON.stringify(request)).not.toContain("campaign_id");
  });

  it("transports a typed selected-card body request and its correlated v2 receipt unchanged", async () => {
    const request: WorldPlanDocumentEditProposalRequest = {
      idempotency_key: "00000000-0000-4000-8000-000000000022",
      document_id: "document-1",
      world_id: "world-a",
      base_revision: 3,
      base_content_sha256: "a".repeat(64),
      draft_markdown: "<!-- dmb-playable-element:v1 kind=scene id=scene:arrival -->\n## Arrival\nThe gate opens.\n",
      draft_sha256: "b".repeat(64),
      target_kind: "replace_playable_body",
      selected_text: "",
      playable_target: { kind: "scene", id: "scene:arrival" },
      body_serialization_version: "plan-playable-body-markdown-v1",
      target_body_markdown: "The gate opens.\n",
      target_body_sha256: "c".repeat(64),
      instruction: "Make the opening more urgent.",
      conversation_history: [],
    };
    const response = {
      schema_version: "dmb_world_plan_document_edit_proposal_v2",
      action_id: "00000000-0000-4000-8000-000000000023",
      idempotency_key: request.idempotency_key,
      document_id: request.document_id,
      world_id: request.world_id,
      base_revision: request.base_revision,
      base_content_sha256: request.base_content_sha256,
      draft_sha256: request.draft_sha256,
      target_kind: "replace_playable_body",
      selected_text_sha256: null,
      playable_target: request.playable_target,
      marker_grammar_version: "v1",
      body_scope: "heading_body",
      range_semantics_version: "plan-playable-ranges-v1",
      body_serialization_version: request.body_serialization_version,
      target_body_sha256: request.target_body_sha256,
      replacement_markdown: "A more urgent gate opening.",
      summary: "Escalates the entrance.",
      assumptions: [],
      model: "test-model",
      model_observed: true,
      model_latency_ms: 1,
      wall_latency_ms: 2,
      usage: null,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(response));

    await expect(postWorldPlanDocumentEditProposal(request)).resolves.toEqual(response);
    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe("/api/live/world-plan-edit/propose");
    expect(JSON.parse(String(fetchSpy.mock.calls[0]?.[1]?.body))).toEqual(request);
    expect(response.idempotency_key).toBe(request.idempotency_key);
    expect(response.playable_target).toEqual(request.playable_target);
    expect(response.target_body_sha256).toBe(request.target_body_sha256);
  });

  it("reads the bounded World Plan action status projection by exact route identity", async () => {
    const response = {
      schema_version: "dmb_world_plan_action_projection_v1",
      basis: {
        world_id: "world-a",
        document_id: "document-1",
        object_revision: 3,
        work_revision_id: "00000000-0000-4000-8000-000000000021",
        revision_n: 1,
        content_sha256: "a".repeat(64),
      },
      actions: [],
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(response));
    await expect(getWorldPlanDocumentEditActions("world a", "document/1")).resolves.toEqual(response);
    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe(
      "/api/live/world-plan-edit/actions?world_id=world+a&document_id=document%2F1",
    );
  });
});

function mockJsonResponse(
  payload: unknown,
  options: { ok?: boolean; status?: number; statusText?: string } = {},
): Response {
  const ok = options.ok ?? true;
  const status = options.status ?? (ok ? 200 : 500);
  const statusText = options.statusText ?? (ok ? "OK" : "Error");
  return {
    ok,
    status,
    statusText,
    text: async () => JSON.stringify(payload),
    clone: () => Response.json(payload, { status }),
  } as Response;
}

type DynamicLiveApi = typeof import("./liveApi");
let destinationTestApi: DynamicLiveApi | null = null;

async function importLiveApiForBaseUrl(baseUrl: string): Promise<DynamicLiveApi> {
  vi.stubEnv("VITE_LIVE_API_BASE_URL", baseUrl);
  vi.resetModules();
  destinationTestApi = await import("./liveApi");
  return destinationTestApi;
}

function graphTurnRequest(mode: "world" | "none" = "world") {
  return {
    schema: "dmb_agent_turn_request_v1",
    client_thread_id: "thread-local-destination",
    turn_id: "turn-local-destination",
    surface: { surface_id: "index", instance_id: "index-instance" },
    owner_scope: { kind: "world", world_id: "world-a" },
    primary_work: null,
    client_work_state: "none",
    graph_request: mode === "none"
      ? { mode: "none" }
      : {
          mode: "world",
          world_id: "world-a",
          campaign_id: null,
          revision_pin: null,
          focus: { kind: "none", session_id: null, campaign_id: null },
        },
    graph_selection: null,
    message: "Read the graph.",
  };
}

describe("local operator API destination policy", () => {
  afterEach(() => {
    destinationTestApi?.setNativeGraphAccessToken(null);
    destinationTestApi = null;
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
    vi.resetModules();
  });

  it("allows a relative same-origin request only on a loopback page origin", async () => {
    const pageHostname = new URL(window.location.href).hostname.replace(/^\[|\]$/g, "").toLowerCase();
    expect(["localhost", "127.0.0.1", "::1"]).toContain(pageHostname);
    const api = await importLiveApiForBaseUrl("");
    api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema: "dmb_agent_turn_response_v1" }),
    );

    await api.postIndexAgentTurn(
      graphTurnRequest() as unknown as Parameters<DynamicLiveApi["postIndexAgentTurn"]>[0],
    );

    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe("/api/live/agent/turn");
    expect(new Headers(fetchSpy.mock.calls[0]?.[1]?.headers).get("Authorization")).toBe(
      "Bearer test-only-local-operator-credential-value",
    );
    expect(fetchSpy.mock.calls[0]?.[1]?.redirect).toBe("error");
  });

  it.each(["http://127.0.0.1:7865", "http://localhost:7865"])(
    "allows an explicit loopback API origin: %s",
    async (baseUrl) => {
      const api = await importLiveApiForBaseUrl(baseUrl);
      api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
      const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
        mockJsonResponse({ schema: "dmb_agent_turn_response_v1" }),
      );

      await api.postIndexAgentTurn(
        graphTurnRequest() as unknown as Parameters<DynamicLiveApi["postIndexAgentTurn"]>[0],
      );

      expect(String(fetchSpy.mock.calls[0]?.[0])).toBe(`${baseUrl}/api/live/agent/turn`);
      expect(new Headers(fetchSpy.mock.calls[0]?.[1]?.headers).get("Authorization")).toBe(
        "Bearer test-only-local-operator-credential-value",
      );
      expect(fetchSpy.mock.calls[0]?.[1]?.redirect).toBe("error");
    },
  );

  it("blocks a graph request to a non-loopback API base before fetch", async () => {
    const api = await importLiveApiForBaseUrl("https://api.example.invalid");
    api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch");

    await expect(api.postIndexAgentTurn(
      graphTurnRequest() as unknown as Parameters<DynamicLiveApi["postIndexAgentTurn"]>[0],
    )).rejects.toMatchObject({
      name: "LiveApiError",
      status: 0,
      message: expect.stringContaining("loopback"),
    });
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("applies the destination guard to identity-candidate publication reads", async () => {
    const api = await importLiveApiForBaseUrl("https://api.example.invalid");
    api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch");

    await expect(api.prepareThreatIdentityCandidates("draft-a", "operation-a")).rejects.toMatchObject({
      name: "LiveApiError",
      status: 0,
      message: expect.stringContaining("loopback"),
    });
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("blocks graph:none Agent turns at a non-loopback API base before fetch", async () => {
    const api = await importLiveApiForBaseUrl("https://api.example.invalid");
    api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch");

    await expect(api.postIndexAgentTurn(
      graphTurnRequest("none") as unknown as Parameters<DynamicLiveApi["postIndexAgentTurn"]>[0],
    )).rejects.toMatchObject({ name: "LiveApiError", status: 0, message: expect.stringContaining("loopback") });
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("blocks graph:none World Plan Ask at a non-loopback API base before fetch", async () => {
    const api = await importLiveApiForBaseUrl("https://api.example.invalid");
    api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch");

    await expect(api.postWorldPlanAgentTurn({
      schema: "dmb_agent_turn_request_v1",
      client_thread_id: "thread-plan-auth",
      turn_id: "turn-plan-auth",
      surface: { surface_id: "plan", instance_id: "plan-instance" },
      owner_scope: { kind: "world", world_id: "world-a" },
      primary_work: {
        kind: "plan",
        object_id: "document-a",
        expected_revision: 4,
        expected_revision_n: 7,
        expected_content_sha256: "a".repeat(64),
      },
      client_work_state: "saved_clean",
      graph_request: { mode: "none" },
      graph_selection: null,
      message: "Summarize this plan.",
    })).rejects.toMatchObject({
      name: "LiveApiError",
      status: 0,
      message: expect.stringContaining("loopback"),
    });
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("protects World Agent history and New Conversation with the in-memory credential", async () => {
    const api = await importLiveApiForBaseUrl("");
    api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema: "dmb_agent_conversation_history_v1", turns: [] }),
    );

    await api.getWorldAgentConversationHistory("world-a", { limit: 50 });
    await api.postWorldAgentNewConversation("world-a", {
      schema: "dmb_agent_new_conversation_v1",
      command_id: "command-a",
      expected_pointer_revision: 4,
      expected_active_conversation_id: "conversation-a",
    });

    expect(fetchSpy).toHaveBeenCalledTimes(2);
    for (const [, init] of fetchSpy.mock.calls) {
      expect(new Headers(init?.headers).get("Authorization")).toBe(
        "Bearer test-only-local-operator-credential-value",
      );
      expect(init?.redirect).toBe("error");
    }
    expect(String(fetchSpy.mock.calls[0]?.[0])).toContain("/api/live/agent/worlds/world-a/conversation?");
    expect(String(fetchSpy.mock.calls[1]?.[0])).toBe("/api/live/agent/worlds/world-a/conversation/new");
    expect(String(fetchSpy.mock.calls[1]?.[1]?.body)).not.toContain("test-only-local-operator-credential-value");
  });

  it("opts into persisted turn correlation only when requested", async () => {
    const api = await importLiveApiForBaseUrl("");
    api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema: "dmb_agent_conversation_history_v3", turns: [] }),
    );

    await api.getWorldAgentConversationHistory("world-a", { limit: 25, includeTurnCorrelation: true });

    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe(
      "/api/live/agent/worlds/world-a/conversation?limit=25&include_turn_correlation=true",
    );
  });

  it("blocks World Agent history and New Conversation at a non-loopback API base", async () => {
    const api = await importLiveApiForBaseUrl("https://api.example.invalid");
    api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch");

    await expect(api.getWorldAgentConversationHistory("world-a", { limit: 50 }))
      .rejects.toMatchObject({ name: "LiveApiError", status: 0, message: expect.stringContaining("loopback") });
    await expect(api.postWorldAgentNewConversation("world-a", {
      schema: "dmb_agent_new_conversation_v1",
      command_id: "command-b",
      expected_pointer_revision: 4,
      expected_active_conversation_id: "conversation-a",
    })).rejects.toMatchObject({ name: "LiveApiError", status: 0, message: expect.stringContaining("loopback") });
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("never injects the local credential into unrelated API requests", async () => {
    const api = await importLiveApiForBaseUrl("");
    api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema_version: "0.1.0", capabilities: [] }),
    );

    await api.getCapabilities({ target_type: "event", target_id: "evt-1" });

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    expect(new Headers(fetchSpy.mock.calls[0]?.[1]?.headers).get("Authorization")).toBeNull();
  });

  it("clears the in-memory credential before the next protected request", async () => {
    const api = await importLiveApiForBaseUrl("");
    api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    api.setNativeGraphAccessToken(null);
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "test-csrf" }))
      .mockResolvedValueOnce(mockJsonResponse({ schema: "dmb_agent_conversation_history_v1", turns: [] }));

    await api.getWorldAgentConversationHistory("world-a", { limit: 50 });

    expect(fetchSpy).toHaveBeenCalledTimes(2);
    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe("/api/live/agent/local-session");
    expect(new Headers(fetchSpy.mock.calls[1]?.[1]?.headers).get("Authorization")).toBeNull();
    expect(fetchSpy.mock.calls[1]?.[1]?.redirect).toBe("error");
  });

  it("restores a local session after reload, sends CSRF on writes, and requires explicit reconnect after revocation", async () => {
    const api = await importLiveApiForBaseUrl("");
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "reload-csrf" }))
      .mockResolvedValueOnce(mockJsonResponse({ schema: "dmb_agent_conversation_history_v1", turns: [] }))
      .mockResolvedValueOnce(mockJsonResponse({ schema: "dmb_agent_new_conversation_response_v1" }))
      .mockResolvedValueOnce(Response.json({ status: "revoked" }))
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "new-csrf" }));

    await api.getWorldAgentConversationHistory("world-a");
    await api.postWorldAgentNewConversation("world-a", {
      schema: "dmb_agent_new_conversation_v1",
      command_id: "command-a",
      expected_pointer_revision: 4,
      expected_active_conversation_id: "conversation-a",
    });
    expect(new Headers(fetchSpy.mock.calls[2]?.[1]?.headers).get("X-DMB-Graph-CSRF")).toBe("reload-csrf");
    expect(new Headers(fetchSpy.mock.calls[2]?.[1]?.headers).get("Authorization")).toBeNull();
    expect(fetchSpy.mock.calls[2]?.[1]?.credentials).toBe("same-origin");

    await api.revokeNativeGraphSession();
    expect(fetchSpy.mock.calls[3]?.[1]?.method).toBe("DELETE");
    expect(new Headers(fetchSpy.mock.calls[3]?.[1]?.headers).get("X-DMB-Graph-CSRF")).toBe("reload-csrf");
    await expect(api.getWorldAgentConversationHistory("world-a")).rejects.toMatchObject({ status: 401 });
    expect(fetchSpy).toHaveBeenCalledTimes(4);
    await expect(api.connectNativeGraphSession()).resolves.toBe("new-csrf");
    expect(fetchSpy.mock.calls[4]?.[1]?.method).toBe("GET");
    expect(fetchSpy.mock.calls[5]?.[1]?.method).toBe("POST");
  });

  it("renews an expired cookie and retries only the current correlated turn", async () => {
    const api = await importLiveApiForBaseUrl("");
    let providerWork = 0;
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "stale-csrf" }))
      .mockResolvedValueOnce(Response.json({ detail: { code: "graph_auth_required" } }, { status: 401 }))
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "fresh-csrf" }))
      .mockImplementationOnce(async () => { providerWork += 1; return mockJsonResponse({ schema: "dmb_agent_turn_response_v1" }); });
    await api.postIndexAgentTurn(graphTurnRequest() as unknown as Parameters<DynamicLiveApi["postIndexAgentTurn"]>[0]);
    const turns = fetchSpy.mock.calls.filter(([url]) => String(url) === "/api/live/agent/turn");
    expect(turns).toHaveLength(2);
    expect(turns[0][1]?.body).toBe(turns[1][1]?.body);
    expect(new Headers(turns[1][1]?.headers).get("X-DMB-Graph-CSRF")).toBe("fresh-csrf");
    expect(new Headers(turns[1][1]?.headers).get("Authorization")).toBeNull();
    expect(fetchSpy).toHaveBeenCalledTimes(5);
    expect(providerWork).toBe(1);
  });

  it("revalidates a cached session when Connect is pressed after server-side expiry", async () => {
    const api = await importLiveApiForBaseUrl("");
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "stale-csrf" }))
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "fresh-csrf" }));
    await expect(api.ensureNativeGraphSession()).resolves.toBe("stale-csrf");
    await expect(api.connectNativeGraphSession()).resolves.toBe("fresh-csrf");
    expect(fetchSpy.mock.calls.map(([, init]) => init?.method)).toEqual(["GET", "GET", "POST"]);
  });

  it("does not resurrect an in-flight session result after revoke", async () => {
    const api = await importLiveApiForBaseUrl("");
    let releaseStatus!: (response: Response) => void;
    const pendingStatus = new Promise<Response>((resolve) => { releaseStatus = resolve; });
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockReturnValueOnce(pendingStatus)
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "server-csrf" }))
      .mockResolvedValueOnce(Response.json({ status: "revoked" }));

    const pendingEnsure = api.ensureNativeGraphSession();
    const rejectedEnsure = expect(pendingEnsure).rejects.toMatchObject({ status: 401 });
    const pendingRevoke = api.revokeNativeGraphSession();
    releaseStatus(Response.json({ status: "active", csrf_token: "stale-csrf" }));
    await rejectedEnsure;
    await pendingRevoke;
    expect(fetchSpy.mock.calls[2]?.[1]?.method).toBe("DELETE");
    expect(new Headers(fetchSpy.mock.calls[2]?.[1]?.headers).get("X-DMB-Graph-CSRF")).toBe("server-csrf");
    await expect(api.getWorldAgentConversationHistory("world-a")).rejects.toMatchObject({ status: 401 });
    expect(fetchSpy).toHaveBeenCalledTimes(3);
  });

  it("waits for an in-flight revoke before an explicit reconnect", async () => {
    const api = await importLiveApiForBaseUrl("");
    let releaseRevoke!: (response: Response) => void;
    const pendingRevokeResponse = new Promise<Response>((resolve) => { releaseRevoke = resolve; });
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "first-csrf" }))
      .mockReturnValueOnce(pendingRevokeResponse)
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "second-csrf" }));

    await api.ensureNativeGraphSession();
    const revoke = api.revokeNativeGraphSession();
    const reconnect = api.connectNativeGraphSession();
    expect(fetchSpy).toHaveBeenCalledTimes(2);
    releaseRevoke(Response.json({ status: "revoked" }));
    await revoke;
    await expect(reconnect).resolves.toBe("second-csrf");
    expect(fetchSpy.mock.calls.map(([, init]) => init?.method)).toEqual(["GET", "DELETE", "GET", "POST"]);
  });

  it("does not let an old protected rejection invalidate a newer connected session", async () => {
    const api = await importLiveApiForBaseUrl("");
    let releaseOldRequest!: (response: Response) => void;
    const oldResponse = new Promise<Response>((resolve) => { releaseOldRequest = resolve; });
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "old-csrf" }))
      .mockReturnValueOnce(oldResponse)
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "new-csrf" }))
      .mockResolvedValueOnce(mockJsonResponse({ schema: "dmb_agent_conversation_history_v1", turns: [] }));

    await api.ensureNativeGraphSession();
    const oldRequest = api.getWorldAgentConversationHistory("world-a");
    const rejectedOldRequest = expect(oldRequest).rejects.toMatchObject({ status: 401 });
    await vi.waitFor(() => expect(fetchSpy).toHaveBeenCalledTimes(2));
    await expect(api.connectNativeGraphSession()).resolves.toBe("new-csrf");
    releaseOldRequest(mockJsonResponse({ detail: "expired" }, { ok: false, status: 401 }));
    await rejectedOldRequest;
    await api.getWorldAgentConversationHistory("world-a");
    expect(fetchSpy).toHaveBeenCalledTimes(5);
  });
});

describe("Threat publication API", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  const draftId = "11111111-1111-4111-8111-111111111111";
  const operationId = "22222222-2222-4222-8222-222222222222";
  const proposalId = "33333333-3333-4333-8333-333333333333";
  const commitId = "44444444-4444-4444-8444-444444444444";

  const beginRequest = {
    schema: "dmb_begin_threat_publication_operation_request_v1" as const,
    operation_id: operationId,
    expected_draft_version: 2,
    expected_parent_revision_id: "rev-head-1",
    actor: "gm",
    operator_note: null,
  };

  const readyOperation = {
    schema: "dmb_threat_publication_operation_v1" as const,
    operation_id: operationId,
    request_digest: "sha256:req",
    source_snapshot: {
      schema: "dmb_threat_publication_source_v1" as const,
      draft_id: draftId,
      draft_version: 2,
      world_id: "world-1",
      campaign_id: "campaign-1",
      focus: null,
      name: "Tripod",
      slug_hint: null,
      description: "desc",
      threat_kind: "aberration",
      intended_roles: [] as string[],
      tags: [] as string[],
      generation_intent: {
        ruleset: { system: "dnd5e", edition: "2014", house_ruleset_id: null },
        target_cr: null,
        complexity: null,
        must_include: [] as string[],
        must_avoid: [] as string[],
      },
      encounter_context: { party_level: 5, party_size: 4, terrain_notes: [] as string[] },
      graph_context_snapshot: {
        graph_revision_id: null,
        selected_node_ids: [] as string[],
        admitted_source_anchor_ids: [] as string[],
      },
      accepted_mechanics_ref: {
        provider: "dungeonmind" as const,
        statblock_id: "sb_1",
        revision_id: "rev_1",
        contract: "dungeonmind.dungeonbuddy-statblocks",
        contract_version: "1.0.0",
        definition_digest: `sha256:${"a".repeat(64)}`,
        accepted_from_candidate_id: null,
        accepted_from_draft_version: 2,
        accepted_at: "2026-08-01T00:00:00.000Z",
      },
    },
    source_digest: "sha256:source",
    expected_parent_revision_id: "rev-head-1",
    state: "ready" as const,
    stale_reasons: [] as string[],
    supersedes_operation_id: null,
    superseded_by_operation_id: null,
    cancelled_by: null,
    cancellation_note: null,
    operator_note: null,
    created_by: "gm",
    created_at: "2026-08-04T00:00:00.000Z",
    updated_at: "2026-08-04T00:00:00.000Z",
  };

  const operationEnvelope = {
    schema: "dmb_threat_publication_operation_response_v1" as const,
    draft_id: draftId,
    result_label: "publication_ready" as const,
    operation: readyOperation,
    message: null,
  };

  const noRecordEnvelope = {
    schema: "dmb_threat_publication_operation_response_v1" as const,
    draft_id: draftId,
    result_label: "publication_busy" as const,
    operation: null,
    message: "Another publication operation is active.",
  };

  it("begin posts exact path + body; 201/200 returns envelope", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(operationEnvelope, { ok: true, status: 201 }))
      .mockResolvedValueOnce(mockJsonResponse(operationEnvelope, { ok: true, status: 200 }));

    const created = await beginThreatPublicationOperation(draftId, beginRequest);
    expect(created).toEqual(operationEnvelope);
    expect(fetchSpy.mock.calls[0][0]).toBe(
      `/api/live/threat-drafts/${draftId}/publication-operations`,
    );
    expect(fetchSpy.mock.calls[0][1]?.method).toBe("POST");
    expect(JSON.parse(String(fetchSpy.mock.calls[0][1]?.body))).toEqual(beginRequest);

    const replayed = await beginThreatPublicationOperation(draftId, beginRequest);
    expect(replayed).toEqual(operationEnvelope);
    expect(fetchSpy.mock.calls[1][0]).toBe(
      `/api/live/threat-drafts/${draftId}/publication-operations`,
    );
  });

  it("sends the in-memory credential on the identity-candidate graph read", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const response = {
      schema: "dmb_threat_publication_identity_response_v1",
      draft_id: draftId,
      operation_id: operationId,
      result_label: "publication_identity_candidates_ready",
      candidate_set: {
        schema: "dmb_threat_identity_candidate_set_v1",
        draft_id: draftId,
        operation_id: operationId,
        candidates: [],
        candidate_set_digest: "sha256:" + "b".repeat(64),
      },
      predecessor_usable: true,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse(response),
    );

    await prepareThreatIdentityCandidates(draftId, operationId);

    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe(
      `/api/live/threat-drafts/${draftId}/publication-operations/${operationId}/identity-candidates/prepare`,
    );
    expect(new Headers(init?.headers).get("Authorization")).toBe(
      "Bearer test-only-local-operator-credential-value",
    );
    expect(String(init?.body)).not.toContain("test-only-local-operator-credential-value");
  });

  it("begin 409 with valid publication envelope returns envelope (does not throw)", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse(noRecordEnvelope, { ok: false, status: 409, statusText: "Conflict" }),
    );

    const result = await beginThreatPublicationOperation(draftId, beginRequest);
    expect(result).toEqual(noRecordEnvelope);
    expect(result.result_label).toBe("publication_busy");
  });

  it("begin 503 with valid envelope returns envelope", async () => {
    const unavailableEnvelope = {
      ...noRecordEnvelope,
      result_label: "publication_graph_unavailable" as const,
      message: "Graph unavailable.",
    };
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse(unavailableEnvelope, { ok: false, status: 503, statusText: "Service Unavailable" }),
    );

    const result = await beginThreatPublicationOperation(draftId, beginRequest);
    expect(result).toEqual(unavailableEnvelope);
    expect(result.result_label).toBe("publication_graph_unavailable");
  });

  it("begin 500 or 418 with JSON lacking result_label throws LiveApiError", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        mockJsonResponse({ schema: "dmb_error_v1", message: "Internal error" }, { ok: false, status: 500 }),
      )
      .mockResolvedValueOnce(
        mockJsonResponse({ detail: "I am a teapot" }, { ok: false, status: 418, statusText: "I'm a teapot" }),
      );

    await expect(beginThreatPublicationOperation(draftId, beginRequest)).rejects.toMatchObject({
      name: "LiveApiError",
      status: 500,
    });
    await expect(beginThreatPublicationOperation(draftId, beginRequest)).rejects.toMatchObject({
      name: "LiveApiError",
      status: 418,
    });
  });

  it("begin 500 integrity envelope with known label is preserved", async () => {
    const integrityEnvelope = {
      ...noRecordEnvelope,
      result_label: "publication_integrity_failure" as const,
      message: "Ledger integrity failure.",
    };
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse(integrityEnvelope, { ok: false, status: 500, statusText: "Internal Server Error" }),
    );

    const result = await beginThreatPublicationOperation(draftId, beginRequest);
    expect(result).toEqual(integrityEnvelope);
    expect(result.result_label).toBe("publication_integrity_failure");
  });

  it("wrong schema or unknown result_label fails closed", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        mockJsonResponse(
          {
            schema: "dmb_unrelated_schema_v1",
            draft_id: draftId,
            result_label: "publication_ready",
          },
          { ok: true, status: 200 },
        ),
      )
      .mockResolvedValueOnce(
        mockJsonResponse(
          {
            schema: "dmb_threat_publication_operation_response_v1",
            draft_id: draftId,
            result_label: "not_a_real_label",
          },
          { ok: true, status: 200 },
        ),
      )
      .mockResolvedValueOnce(
        mockJsonResponse(
          {
            schema: "dmb_threat_publication_operation_response_v1",
            result_label: "publication_ready",
          },
          { ok: true, status: 200 },
        ),
      );

    await expect(beginThreatPublicationOperation(draftId, beginRequest)).rejects.toMatchObject({
      name: "LiveApiError",
      message: expect.stringMatching(/schema|result_label|status|record/i),
      status: 200,
    });
    await expect(beginThreatPublicationOperation(draftId, beginRequest)).rejects.toMatchObject({
      name: "LiveApiError",
      status: 200,
    });
    await expect(beginThreatPublicationOperation(draftId, beginRequest)).rejects.toMatchObject({
      name: "LiveApiError",
      status: 200,
    });
  });

  it("publication_ready without operation record fails closed", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse(
        {
          schema: "dmb_threat_publication_operation_response_v1",
          draft_id: draftId,
          result_label: "publication_ready",
          operation: null,
          message: null,
        },
        { ok: true, status: 201 },
      ),
    );

    await expect(beginThreatPublicationOperation(draftId, beginRequest)).rejects.toMatchObject({
      name: "LiveApiError",
      status: 201,
    });
  });

  it("operation source_snapshot draft_id mismatch fails closed", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse(
        {
          ...operationEnvelope,
          operation: {
            ...readyOperation,
            source_snapshot: {
              ...readyOperation.source_snapshot,
              draft_id: "99999999-9999-4999-8999-999999999999",
            },
          },
        },
        { ok: true, status: 201 },
      ),
    );

    await expect(beginThreatPublicationOperation(draftId, beginRequest)).rejects.toMatchObject({
      name: "LiveApiError",
      status: 201,
    });
  });

  it("impossible HTTP status for result_label fails closed", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse(operationEnvelope, { ok: false, status: 409, statusText: "Conflict" }),
    );

    await expect(beginThreatPublicationOperation(draftId, beginRequest)).rejects.toMatchObject({
      name: "LiveApiError",
      status: 409,
    });
  });

  it("commit envelope missing retry_allowed fails closed", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse(
        {
          schema: "dmb_threat_publication_commit_response_v1",
          draft_id: draftId,
          operation_id: operationId,
          proposal_id: proposalId,
          commit_id: commitId,
          result_label: "publication_commit_recovery_pending",
          commit_admitted: false,
          commit: null,
          message: null,
        },
        { ok: false, status: 503 },
      ),
    );

    await expect(getThreatPublicationCommit(draftId, operationId, commitId)).rejects.toMatchObject({
      name: "LiveApiError",
      status: 503,
    });
  });

  it("publication_commit_verified with commit null fails closed", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse(
        {
          schema: "dmb_threat_publication_commit_response_v1",
          draft_id: draftId,
          operation_id: operationId,
          proposal_id: proposalId,
          commit_id: commitId,
          result_label: "publication_commit_verified",
          commit_admitted: false,
          commit: null,
          retry_allowed: false,
          message: null,
        },
        { ok: true, status: 200 },
      ),
    );

    await expect(getThreatPublicationCommit(draftId, operationId, commitId)).rejects.toMatchObject({
      name: "LiveApiError",
      status: 200,
    });
  });

  it("preserves unknown commit admission when the ledger cannot be read", async () => {
    const envelope = {
      schema: "dmb_threat_publication_commit_response_v1",
      draft_id: draftId,
      operation_id: operationId,
      proposal_id: proposalId,
      commit_id: commitId,
      result_label: "publication_commit_storage_unavailable" as const,
      commit_admitted: null,
      commit: null,
      retry_allowed: false,
      message: "publication commit ledger unavailable",
    };
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse(envelope, { ok: false, status: 503, statusText: "Service Unavailable" }),
    );

    const result = await getThreatPublicationCommit(draftId, operationId, commitId);

    expect(result).toEqual(envelope);
    expect(result.commit_admitted).toBeNull();
  });

  it("begin HTML/non-JSON error body throws", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: false,
      status: 502,
      statusText: "Bad Gateway",
      text: async () => "<html><body>Bad Gateway</body></html>",
    } as Response);

    await expect(beginThreatPublicationOperation(draftId, beginRequest)).rejects.toSatisfy(
      (error: unknown) =>
        error instanceof Error
        && (error.name === "LiveApiError" || error.name === "Error")
        && String(error.message).length > 0,
    );
  });

  it("getThreatPublicationCommit GETs exact commit path (never latest)", async () => {
    const commitRecord = {
      schema: "dmb_threat_publication_commit_v1" as const,
      commit_id: commitId,
      request_digest: "sha256:req",
      draft_id: draftId,
      operation_id: operationId,
      proposal_id: proposalId,
      proposal_request_digest: "sha256:preq",
      sealed_proposal_digest: `sha256:${"a".repeat(64)}`,
      sealed_proposal_version: 1,
      resolution_id: "55555555-5555-4555-8555-555555555555",
      source_digest: "sha256:source",
      resolution_request_digest: "sha256:resreq",
      candidate_set_digest: "sha256:candidates",
      world_id: "world-1",
      campaign_id: "campaign-1",
      expected_parent_revision_id: "rev-head-1",
      expected_contribution_id: "contrib-1",
      expected_contribution_source_payload_sha256: `sha256:${"b".repeat(64)}`,
      accepted_assertion_ids: ["assert-1"],
      decision: "create_new" as const,
      threat_node_id: "threat:new-1",
      selected_target: null,
      external_resource_node_id: "resource-1",
      binding_id: "binding-1",
      binding_edge_id: "edge-1",
      state: "committed_verified" as const,
      merge_attempt_count: 1 as const,
      committed_revision_id: "rev-head-2",
      recovered_via_operation_lookup: false,
      verification_status: "passed" as const,
      verification_codes: [] as string[],
      warnings: [] as string[],
      created_by: "gm",
      operator_note: null,
      created_at: "2026-08-04T00:00:00.000Z",
      updated_at: "2026-08-04T00:00:00.000Z",
    };
    const commitEnvelope = {
      schema: "dmb_threat_publication_commit_response_v1" as const,
      draft_id: draftId,
      operation_id: operationId,
      proposal_id: proposalId,
      commit_id: commitId,
      result_label: "publication_commit_verified" as const,
      commit_admitted: true,
      commit: commitRecord,
      retry_allowed: false,
      message: null,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(commitEnvelope));

    const result = await getThreatPublicationCommit(draftId, operationId, commitId);

    expect(result).toEqual(commitEnvelope);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe(
      `/api/live/threat-drafts/${draftId}/publication-operations/${operationId}/commits/${commitId}`,
    );
    expect(init?.method).toBeUndefined();
    expect(String(url)).not.toContain("latest");
    expect(String(url)).not.toContain("current");
  });

  it("confirmThreatPublicationCommit POSTs exact path + body", async () => {
    const confirmRequest = {
      schema: "dmb_confirm_threat_publication_request_v1" as const,
      commit_id: commitId,
      sealed_proposal_digest: `sha256:${"a".repeat(64)}`,
      expected_parent_revision_id: "rev-head-1",
      actor: "gm",
      operator_note: null,
    };
    const commitEnvelope = {
      schema: "dmb_threat_publication_commit_response_v1" as const,
      draft_id: draftId,
      operation_id: operationId,
      proposal_id: proposalId,
      commit_id: commitId,
      result_label: "publication_commit_verified" as const,
      commit_admitted: true,
      commit: {
        schema: "dmb_threat_publication_commit_v1" as const,
        commit_id: commitId,
        request_digest: "sha256:req",
        draft_id: draftId,
        operation_id: operationId,
        proposal_id: proposalId,
        proposal_request_digest: "sha256:preq",
        sealed_proposal_digest: `sha256:${"a".repeat(64)}`,
        sealed_proposal_version: 1,
        resolution_id: "55555555-5555-4555-8555-555555555555",
        source_digest: "sha256:source",
        resolution_request_digest: "sha256:resreq",
        candidate_set_digest: "sha256:candidates",
        world_id: "world-1",
        campaign_id: "campaign-1",
        expected_parent_revision_id: "rev-head-1",
        expected_contribution_id: "contrib-1",
        expected_contribution_source_payload_sha256: `sha256:${"b".repeat(64)}`,
        accepted_assertion_ids: ["assert-1"],
        decision: "create_new" as const,
        threat_node_id: "threat:new-1",
        selected_target: null,
        external_resource_node_id: "resource-1",
        binding_id: "binding-1",
        binding_edge_id: "edge-1",
        state: "committed_verified" as const,
        merge_attempt_count: 1 as const,
        committed_revision_id: "rev-head-2",
        recovered_via_operation_lookup: false,
        verification_status: "passed" as const,
        verification_codes: [] as string[],
        warnings: [] as string[],
        created_by: "gm",
        operator_note: null,
        created_at: "2026-08-04T00:00:00.000Z",
        updated_at: "2026-08-04T00:00:00.000Z",
      },
      retry_allowed: false,
      message: null,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(commitEnvelope));

    const result = await confirmThreatPublicationCommit(
      draftId,
      operationId,
      proposalId,
      confirmRequest,
    );

    expect(result).toEqual(commitEnvelope);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe(
      `/api/live/threat-drafts/${draftId}/publication-operations/${operationId}/proposals/${proposalId}/commits`,
    );
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual(confirmRequest);
  });

  it("propagates fetch transport rejection", async () => {
    const transportError = new TypeError("Failed to fetch");
    vi.spyOn(globalThis, "fetch").mockRejectedValue(transportError);

    await expect(beginThreatPublicationOperation(draftId, beginRequest)).rejects.toBe(transportError);
  });

  it("createThreatDraft via apiFetch still throws LiveApiError on ok:false without publication envelope", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse(
        {
          schema: "dmb_world_graph_projection_error_v1",
          code: "draft_conflict",
          message: "Draft version conflict.",
        },
        { ok: false, status: 409, statusText: "Conflict" },
      ),
    );

    await expect(
      createThreatDraft({
        world_id: "world_eldyrwild",
        campaign_id: "campaign_longmont_c2",
        focus: { session: 22, prep_label: null },
        name: "Test Threat",
        slug_hint: null,
        description: "Desc",
        threat_kind: "creature",
        intended_roles: [],
        tags: [],
        generation_intent: {
          ruleset: { system: "dnd5e", edition: "2024", house_ruleset_id: null },
          target_cr: "2",
          complexity: null,
          must_include: [],
          must_avoid: [],
        },
        encounter_context: { party_level: null, party_size: null, terrain_notes: [] },
        graph_context_snapshot: {
          graph_revision_id: "rev_1",
          selected_node_ids: [],
          admitted_source_anchor_ids: [],
        },
        created_by: "gm",
      }),
    ).rejects.toMatchObject({
      name: "LiveApiError",
      status: 409,
      message: "Draft version conflict.",
    });
  });
});

describe("liveApi getBuildSourceNavigation", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("GETs source-navigation with artifact and span query params", async () => {
    const response = {
      schema: "dmb_build_source_navigation_v1",
      status: "exact",
      sourceArtifactId: "artifact-hesta",
      sourceSpanRefId: "span-2",
      documentId: "11111111-1111-4111-8111-111111111111",
      worldId: "the-glass-orchard",
      campaignId: "the-glass-orchard",
      artifactDocumentRevision: 2,
      currentDocumentRevision: 2,
      artifactContentSha256: "sha256:artifact",
      currentContentSha256: "sha256:artifact",
      startLine: 5,
      endLine: 7,
      canHighlight: true,
      message: "",
      diagnostics: [],
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(response));

    const result = await getBuildSourceNavigation({
      sourceArtifactId: "artifact-hesta",
      sourceSpanRefId: "span-2",
    });

    expect(result).toEqual(response);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe(
      "/api/live/source-navigation?source_artifact_id=artifact-hesta&source_span_ref_id=span-2",
    );
    expect(String(url)).not.toContain("documentId");
    expect(String(url)).not.toContain("startLine");
  });
});

describe("liveApi artifact/capability helpers", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("getArtifact calls expected endpoint with target query params only", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(mockJsonResponse({ schema_version: "0.1.0" }));

    await getArtifact({ target_type: "roll_table", target_id: "T-WX" });

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toContain("/api/live/artifact?");
    expect(String(url)).toContain("target_type=roll_table");
    expect(String(url)).toContain("target_id=T-WX");
    expect(String(url)).not.toContain("source_path");
    expect(String(url)).not.toContain("file_path");
    expect(String(url)).not.toContain("absolute_path");
    expect(String(url)).not.toContain("relative_path");
  });

  it("getCapabilities calls expected endpoint with target query params only", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(mockJsonResponse({ schema_version: "0.1.0", capabilities: [] }));

    await getCapabilities({ target_type: "event", target_id: "evt-1" });

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toContain("/api/live/capabilities?");
    expect(String(url)).toContain("target_type=event");
    expect(String(url)).toContain("target_id=evt-1");
    expect(String(url)).not.toContain("source_path");
    expect(String(url)).not.toContain("file_path");
    expect(String(url)).not.toContain("absolute_path");
    expect(String(url)).not.toContain("relative_path");
  });

  it("getGraphIngestRuns builds expected query string", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema_version: "dmb_graph_ingest_run_registry_v1", version: "1", runs: [] }),
    );

    await getGraphIngestRuns({
      campaignId: "c2",
      sessionId: "session-22",
      status: "preview_union_store_ready",
      requirePreviewUnionStore: true,
    });

    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toContain("/api/live/graph-preview/graph-ingest/runs?");
    expect(String(url)).toContain("campaign_id=c2");
    expect(String(url)).toContain("session_id=session-22");
    expect(String(url)).toContain("status=preview_union_store_ready");
    expect(String(url)).toContain("require_preview_union_store=true");
  });

  it("postWorldGraphProjection posts only the World Graph request contract", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const request = {
      schema: "dmb_world_graph_projection_request_v1" as const,
      worldId: "eldyrwild",
      campaignId: "longmont-c2",
      focus: { kind: "session" as const, sessionId: "session-21" },
      admissibility: "gm" as const,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_world_graph_projection_v1",
        snapshot: {},
        summary: {},
        nodes: [],
        relationships: [],
        attributes: [],
        evidence: [],
        sourceArtifacts: [],
        diagnostics: [],
      }),
    );

    await postWorldGraphProjection(request);

    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/world-graph/projection");
    expect(String(url)).not.toContain("?");
    expect(init?.method).toBe("POST");
    expect(new Headers(init?.headers).get("Authorization")).toBe(
      "Bearer test-only-local-operator-credential-value",
    );
    expect(JSON.parse(String(init?.body))).toEqual(request);
    expect(Object.keys(JSON.parse(String(init?.body)))).toEqual([
      "schema",
      "worldId",
      "campaignId",
      "focus",
      "admissibility",
    ]);
  });

  it("postManagedWorldGraphProjection sends only managed identity and native Graph auth", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const request = {
      schema: "dmb_managed_world_graph_projection_request_v1" as const,
      managedWorldId: "elderwyld",
      revisionPin: null,
      queryText: null,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_managed_world_graph_projection_v1",
        managedWorldId: "elderwyld",
        nativeWorldId: "eldyrwild",
        bindingVersion: 1,
        projection: { schema: "dmb_world_graph_projection_v1", snapshot: {} },
      }),
    );

    await postManagedWorldGraphProjection(request);

    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/world-graph/managed-projection");
    expect(init?.method).toBe("POST");
    expect(new Headers(init?.headers).get("Authorization")).toBe(
      "Bearer test-only-local-operator-credential-value",
    );
    expect(JSON.parse(String(init?.body))).toEqual(request);
    expect(JSON.stringify(JSON.parse(String(init?.body)))).not.toContain("eldyrwild");
    expect(Object.keys(JSON.parse(String(init?.body)))).toEqual([
      "schema",
      "managedWorldId",
      "revisionPin",
      "queryText",
    ]);
  });

  it("emits a value-free event when the in-memory Graph credential changes", () => {
    const dispatchSpy = vi.spyOn(window, "dispatchEvent");
    setNativeGraphAccessToken("private-test-credential");
    const event = dispatchSpy.mock.calls[0]?.[0];
    expect(event?.type).toBe(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT);
    expect("detail" in (event ?? {})).toBe(false);
    expect(JSON.stringify(event)).not.toContain("private-test-credential");
  });

  it("postWorldGraphCompleteObject posts the complete-object request contract", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const request = {
      schema: "dmb_world_graph_object_projection_request_v1" as const,
      worldId: "eldyrwild",
      campaignId: "longmont-c2",
      nodeId: "pc:karsemine",
      focus: { kind: "none" as const, sessionId: null },
      admissibility: "gm" as const,
      originSurface: "plan" as const,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_world_graph_object_projection_v1",
        found: true,
        completeness: { status: "complete", truncatedFields: [] },
        snapshot: {},
        requestedNodeId: "pc:karsemine",
        resolvedNodeId: "pc:karsemine",
        node: null,
        relatedNodes: [],
        semanticFingerprint: "fp",
      }),
    );

    await postWorldGraphCompleteObject(request);

    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/world-graph/retrieval/complete-object");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual(request);
  });

  it("getGoldGraphProjection calls gold projection endpoint with read-only query params", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        campaign_id: "longmont-c1",
        session_id: "session-1",
        source_kind: "gold_fixture",
        gold_fixture_id: "graph-memory:session-1-candidate-graph-gold:v0",
        gold_fixture_relpath: "evals/graph_benchmark_gold/candidate_graph/longmont-c1/session-01/candidate_graph_gold.json",
        focus: {},
        node_views: {},
        mentions: [],
      }),
    );

    await getGoldGraphProjection({
      campaignId: "longmont-c1",
      sessionId: "session-1",
    });

    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe(
      "/api/live/graph-preview/gold-review/projection?campaign_id=longmont-c1&session_id=session-1",
    );
    expect(String(url)).not.toContain("/author");
    expect(String(url)).not.toContain("/write");
  });

  it("getStatblockWorkbenchSample calls expected sample endpoint", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema_version: "dmb_statblock_workbench_sample_v1",
        mode: "sample_mock",
        artifact: {},
        command_status: "ok",
        diagnostics: [],
        available_actions: [],
      }),
    );

    await getStatblockWorkbenchSample();

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/statblocks/workbench/sample");
  });

  it("postThreatQueryHydration posts exact SBW10a request body", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_threat_query_hydration_response_v1",
        worldId: "eldyrwild",
        campaignId: "longmont-c2",
        scopeMode: "world",
        revisionId: "rev-1",
        queryText: "threat:tripod-null-calf",
        resultLabel: "threat_query_hydration_empty",
        hits: [],
        diagnostics: [],
        message: null,
      }),
    );

    await postThreatQueryHydration({
      schema: "dmb_threat_query_hydration_request_v1",
      worldId: "eldyrwild",
      campaignId: "longmont-c2",
      scopeMode: "world",
      revisionPin: "rev-1",
      queryText: "threat:tripod-null-calf",
      focusNodeIds: ["threat:tripod-null-calf"],
      maxHits: 64,
      includeMechanics: true,
    });

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/threats/query-hydration");
    expect(init?.method).toBe("POST");
    expect(new Headers(init?.headers).get("Authorization")).toBe(
      "Bearer test-only-local-operator-credential-value",
    );
    expect(JSON.parse(String(init?.body))).toEqual({
      schema: "dmb_threat_query_hydration_request_v1",
      worldId: "eldyrwild",
      campaignId: "longmont-c2",
      scopeMode: "world",
      revisionPin: "rev-1",
      queryText: "threat:tripod-null-calf",
      focusNodeIds: ["threat:tripod-null-calf"],
      maxHits: 64,
      includeMechanics: true,
    });
  });

  it("createThreatDraft posts exact ThreatDraft create body to collection route", async () => {
    const request = {
      world_id: "world_eldyrwild",
      campaign_id: "campaign_longmont_c2",
      focus: { session: 22, prep_label: null },
      name: "Mireward Latchling",
      slug_hint: null,
      description: "A newly authored Mireward threat.",
      threat_kind: "creature",
      intended_roles: [],
      tags: [],
      generation_intent: {
        ruleset: { system: "dnd5e", edition: "2024", house_ruleset_id: null },
        target_cr: "2",
        complexity: null,
        must_include: [],
        must_avoid: [],
      },
      encounter_context: {
        party_level: null,
        party_size: null,
        terrain_notes: [],
      },
      graph_context_snapshot: {
        graph_revision_id: "rev_exact_1",
        selected_node_ids: [],
        admitted_source_anchor_ids: [],
      },
      created_by: "gm",
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_threat_draft_v1",
        draft_id: "11111111-1111-4111-8111-111111111111",
        version: 1,
        world_id: request.world_id,
        campaign_id: request.campaign_id,
        name: request.name,
        description: request.description,
        threat_kind: request.threat_kind,
        workflow_state: "drafting",
        created_by: request.created_by,
        created_at: "2026-07-26T00:00:00Z",
        updated_at: "2026-07-26T00:00:00Z",
      }),
    );

    const created = await createThreatDraft(request);

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/threat-drafts");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual(request);
    expect(created.draft_id).toBe("11111111-1111-4111-8111-111111111111");
    expect(created.version).toBe(1);
  });

  it("generateThreatDraftCandidate posts to exact draft generate route", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_generate_threat_draft_candidate_response_v1",
        draft_id: "draft-1",
        generated_from_draft_version: 1,
        request_id: "req-1",
        outcome: "success",
        candidate_ref: {
          candidate_id: "cand-1",
          generated_from_draft_version: 1,
          request_id: "req-1",
          created_at: "2026-01-01T00:00:00Z",
          status: "active",
        },
        candidate: { candidate_id: "cand-1" },
        cache_status: "stored",
      }),
    );

    await generateThreatDraftCandidate("draft-1", { expected_draft_version: 1 });

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/threat-drafts/draft-1/candidates:generate");
    expect(init?.method).toBe("POST");
  });

  it("getThreatDraft uses exact encoded draft ID", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_threat_draft_v1",
        draft_id: "draft x",
        version: 2,
        world_id: "world",
        campaign_id: "campaign",
        focus: null,
        name: "Threat",
        description: "Desc",
        threat_kind: "creature",
        intended_roles: ["skirmisher"],
        tags: [],
        generation_intent: {
          ruleset: { system: "dnd5e", edition: "2024", house_ruleset_id: null },
          target_cr: "2",
          complexity: null,
          must_include: [],
          must_avoid: [],
        },
        encounter_context: { party_level: 5, party_size: 4, terrain_notes: ["marsh"] },
        graph_context_snapshot: {
          graph_revision_id: "rev_1",
          selected_node_ids: [],
          admitted_source_anchor_ids: [],
        },
        candidate_refs: [],
        accepted_mechanics_ref: null,
        workflow_state: "candidate_ready",
        created_by: "gm",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      }),
    );

    await getThreatDraft("draft x");

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/threat-drafts/draft%20x");
  });

  it("reviseThreatDraftCandidate posts exact encoded draft ID and body", async () => {
    const request = {
      request_id: "req-revise-1",
      expected_draft_version: 3,
      editor_state_revision: "7",
      source_definition: {
        identity: { name: "Working Copy" },
        ruleset: { system: "dnd5e", edition: "2024" },
      },
      revision_instructions: ["Increase AC", "Add reaction"],
      preserve_element_keys: true,
      ruleset: { system: "dnd5e", edition: "2024", house_ruleset_id: null },
      intent: {
        target_cr: "3",
        roles: ["brute"],
        complexity: null,
        must_include: ["reach"],
        must_avoid: [],
      },
      context: { party_level: 6, party_size: 5, terrain_notes: ["cavern"] },
      source: { name_hint: "Threat Name", description: "Threat description" },
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_revise_candidate_from_edited_definition_response_v1",
        result: "revise_claimed",
        request_id: request.request_id,
        request_digest: `sha256:${"a".repeat(64)}`,
        source_definition_digest: `sha256:${"b".repeat(64)}`,
        instruction_options_digest: `sha256:${"c".repeat(64)}`,
      }),
    );

    await reviseThreatDraftCandidate("draft/with/slash", request as never);

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/threat-drafts/draft%2Fwith%2Fslash/candidates:revise");
    expect(init?.method).toBe("POST");
    const body = JSON.parse(String(init?.body));
    expect(body.request_id).toBe(request.request_id);
    expect(body.expected_draft_version).toBe(3);
    expect(body.editor_state_revision).toBe("7");
    expect(body.source_definition).toEqual(request.source_definition);
    expect(body.revision_instructions).toEqual(request.revision_instructions);
    expect(body.preserve_element_keys).toBe(true);
    expect(body.ruleset).toEqual(request.ruleset);
    expect(body.intent).toEqual(request.intent);
    expect(body.context).toEqual(request.context);
    expect(body.source).toEqual(request.source);
  });

  it("getStatblockCandidate reads exact candidate id", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_statblock_candidate_read_v1",
        candidate_id: "cand-1",
        status: "active",
        candidate: { candidate_id: "cand-1" },
      }),
    );

    await getStatblockCandidate("cand-1");

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/statblock-candidates/cand-1");
  });

  it("validateStatblockDefinition posts exact working-copy definition", async () => {
    const definition = { identity: { name: "Test" } };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_statblock_definition_validation_v1",
        outcome: "success",
        definition_digest: "sha256:abc",
        validation_receipt: {
          status: "valid",
          mode: "editor_preview",
          validator_version: "1",
          canonicalizer_version: "1",
          definition_digest: "sha256:abc",
          issues: [],
        },
      }),
    );

    await validateStatblockDefinition({ definition: definition as never });

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/statblock-definitions:validate");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({ definition });
  });

  it("postStatblockWorkbenchCommand posts command body to Workbench command endpoint", async () => {
    const request = {
      command_type: "statblock.draft.generate" as const,
      requested_by: "human" as const,
      as_artifact: true,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema_version: "dmb_statblock_workbench_command_v1",
        mode: "mock_command",
        artifact: null,
        command_status: "ok",
        diagnostics: [],
        available_actions: [],
      }),
    );

    await postStatblockWorkbenchCommand(request);

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/statblocks/workbench/command");
    expect(init?.method).toBe("POST");
    expect(init?.headers).toEqual({ "Content-Type": "application/json" });
    expect(JSON.parse(String(init?.body))).toEqual(request);
  });

  it("storeStatblockWorkbenchDraft posts draft body to Workbench drafts endpoint", async () => {
    const request: StoreStatblockDraftRequest = {
      source: "workbench",
      artifact: {
        artifact_id: "statblock-draft-test",
        draft_id: "draft-test",
        title: "Test",
        markdown: "## Test",
        structured_statblock: {},
        combat_defaults: {},
        warnings: [],
        provenance: {},
        review_status: "needs_dm_review",
        lifecycle_state: "live_draft",
        storage_status: "not_stored",
        corpus_status: "not_promoted",
        source_refs: [],
        breadcrumbs: [],
        created_by: "agent",
        created_at: "2026-06-09T00:00:00Z",
        updated_at: "2026-06-09T00:00:00Z",
      },
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema_version: "dmb_statblock_draft_store_v1", record: {}, diagnostics: [] }),
    );

    await storeStatblockWorkbenchDraft(request);

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/statblocks/workbench/drafts");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual(request);
  });

  it("listStatblockWorkbenchDrafts calls expected drafts endpoint", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema_version: "dmb_statblock_draft_list_v1", drafts: [] }),
    );

    await listStatblockWorkbenchDrafts();

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/statblocks/workbench/drafts");
  });

  it("getStatblockWorkbenchDraft encodes artifact id in read endpoint", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema_version: "dmb_statblock_draft_read_v1", record: {} }),
    );

    await getStatblockWorkbenchDraft("statblock:draft test");

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/statblocks/workbench/drafts/statblock%3Adraft%20test");
  });

  it("listGeneratedStatblocks calls expected generated view endpoint", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema_version: "dmb_generated_statblock_list_v1", statblocks: [], diagnostics: [] }),
    );

    await listGeneratedStatblocks();

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/statblocks/view/generated");
  });

  it("getGeneratedStatblock encodes artifact id in generated view endpoint", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema_version: "dmb_generated_statblock_detail_v1" }),
    );

    await getGeneratedStatblock("statblock:draft test");

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/statblocks/view/generated/statblock%3Adraft%20test");
  });

  it("acceptThreatDraftMechanics posts to mechanics:accept", async () => {
    const request = {
      operation_id: "11111111-1111-4111-8111-111111111111",
      expected_draft_version: 2,
      definition: { name: "Ironhide" },
      validation_receipt: {
        status: "valid",
        mode: "editor_preview",
        validator_version: "1",
        canonicalizer_version: "1",
        definition_digest: `sha256:${"a".repeat(64)}`,
        issues: [],
      },
      validation_definition_digest: `sha256:${"a".repeat(64)}`,
      change_summary: "Accept validated working copy",
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_accept_threat_draft_mechanics_response_v1",
        draft_id: "draft-1",
        operation_id: request.operation_id,
        result_label: "mechanics_saved",
      }),
    );

    await acceptThreatDraftMechanics("draft 1", request as never);

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/threat-drafts/draft%201/mechanics:accept");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual(request);
  });

  it("getAcceptanceOperation and reconcileAcceptanceOperation hit exact routes", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        mockJsonResponse({
          schema: "dmb_read_acceptance_operation_response_v1",
          draft_id: "draft-1",
          operation: null,
          result_label: null,
        }),
      )
      .mockResolvedValueOnce(
        mockJsonResponse({
          schema: "dmb_accept_threat_draft_mechanics_response_v1",
          draft_id: "draft-1",
          operation_id: "op-1",
          result_label: "mechanics_saved",
        }),
      );

    await getAcceptanceOperation("draft 1", "op 1");
    await reconcileAcceptanceOperation("draft 1", "op 1");

    expect(String(fetchSpy.mock.calls[0][0])).toBe(
      "/api/live/threat-drafts/draft%201/acceptance-operations/op%201",
    );
    expect(String(fetchSpy.mock.calls[1][0])).toBe(
      "/api/live/threat-drafts/draft%201/acceptance-operations/op%201:reconcile",
    );
    expect(fetchSpy.mock.calls[1][1]?.method).toBe("POST");
  });

  it("posts Tiptap Markdown prepare and commit requests", async () => {
    const request = {
      document_id: "11111111-1111-4111-8111-111111111111",
      markdown: "# Title",
      expected_revision: 2,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse({ schema_version: "dmb_tiptap_markdown_write_prepare_v1" }))
      .mockResolvedValueOnce(mockJsonResponse({ schema_version: "dmb_tiptap_markdown_write_commit_v1" }));

    await prepareTiptapMarkdownWrite(request);
    await commitTiptapMarkdownWrite({ ...request, writer_confirm_token: "token" });

    expect(String(fetchSpy.mock.calls[0][0])).toBe("/api/live/tiptap/markdown-write/prepare");
    expect(JSON.parse(String(fetchSpy.mock.calls[0][1]?.body))).toEqual(request);
    expect(String(fetchSpy.mock.calls[1][0])).toBe("/api/live/tiptap/markdown-write/commit");
    expect(JSON.parse(String(fetchSpy.mock.calls[1][1]?.body))).toEqual({
      ...request,
      writer_confirm_token: "token",
    });
  });

  it("retries an admitted Page commit with identical bytes after a transport failure", async () => {
    const request = {
      document_id: "11111111-1111-4111-8111-111111111111",
      markdown: "# Title",
      expected_revision: 2,
      writer_confirm_token: "token",
    };
    const receipt = { schema_version: "dmb_tiptap_markdown_write_commit_v1", committed_revision: 3 };
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce(mockJsonResponse(receipt));

    await expect(commitTiptapMarkdownWrite({ ...request, canRetryExactPageCommit: () => true })).resolves.toEqual(receipt);

    expect(fetchSpy).toHaveBeenCalledTimes(2);
    expect(fetchSpy.mock.calls[0][1]?.body).toBe(JSON.stringify(request));
    expect(fetchSpy.mock.calls[1]).toEqual(fetchSpy.mock.calls[0]);
  });

  it.each(["scope changed", "draft changed", "version conflict", "second transport failure"])(
    "stops Page commit recovery on %s",
    async (failure) => {
      const request = {
        document_id: "11111111-1111-4111-8111-111111111111",
        markdown: "# Title",
        expected_revision: 2,
        writer_confirm_token: "token",
        canRetryExactPageCommit: () => failure !== "draft changed",
      };
      const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
        if (failure === "scope changed") invalidateHostedGraphAccess("replacement-account");
        if (failure === "version conflict") return mockJsonResponse({ detail: "authored Page revision changed" }, { ok: false, status: 409 });
        throw new TypeError("Failed to fetch");
      });

      try {
        await expect(commitTiptapMarkdownWrite(request)).rejects.toThrow(failure === "version conflict" ? "revision changed" : "Failed to fetch");
        expect(fetchSpy).toHaveBeenCalledTimes(failure === "second transport failure" ? 2 : 1);
      } finally {
        if (failure === "scope changed") invalidateHostedGraphAccess(null);
      }
    },
  );

  it("activateStatblockRetrieval posts encoded activation request", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema_version: "dmb_statblock_retrieval_activation_v1" }),
    );

    await activateStatblockRetrieval("statblock:draft test");

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/statblocks/workbench/drafts/statblock%3Adraft%20test/retrieval/activate");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({});
  });

  it("verifyStatblockRetrieval posts encoded verification request", async () => {
    const request = { query: "Find generated statblock AC" };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema_version: "dmb_statblock_retrieval_verify_v1" }),
    );

    await verifyStatblockRetrieval("statblock:draft test", request);

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/statblocks/workbench/drafts/statblock%3Adraft%20test/retrieval/verify");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual(request);
  });

  it("postCommand posts command body unchanged to commands endpoint", async () => {
    const command: ProjectionCommand = {
      command_type: "append_observation",
      target: {
        target_type: "roll_table",
        target_id: "T-WX",
        label: "Storm weather",
        source_status: "authoritative",
        metadata: {},
      },
      lane: "observed_play",
      payload: {
        observation: "Remember this as wagon axle pressure.",
        session_clock: "live-control",
        visibility: "live_note",
      },
      evidence: [],
      requested_by: {
        requester_type: "human_ui",
        requester_id: "live-control-ui",
      },
      idempotency_key: "ui-append-observation:roll_table:T-WX:test-id",
    };
    const expected: ProjectionWriteResult = {
      write_id: "write-test-1",
      status: "accepted",
      events_appended: ["evt-observation-1"],
      jobs_queued: [],
      artifacts_changed: [],
      invalidations: [
        {
          projection_key: "live.events",
          target: null,
          reason: "append_observation appended live event",
        },
      ],
      conflicts: [],
      diagnostics: [],
      metadata: {},
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(expected));

    const response = await postCommand(command);

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/commands");
    expect(init?.method).toBe("POST");
    const body = JSON.parse(String(init?.body));
    expect(body).toEqual(command);
    expect(JSON.stringify(body)).not.toContain("source_path");
    expect(JSON.stringify(body)).not.toContain("file_path");
    expect(JSON.stringify(body)).not.toContain("absolute_path");
    expect(JSON.stringify(body)).not.toContain("relative_path");
    expect(response).toEqual(expected);
  });
});

describe("liveApi World Graph error preservation", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("preserves World Graph error code and diagnostics on LiveApiError", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({
      schema: "dmb_world_graph_projection_error_v1",
      code: "projection_integrity_error",
      message: "Projection integrity check failed.",
      statusCode: 409,
      diagnostics: [{ code: "missing_node", message: "Node npc-glowkindle is missing.", severity: "error" }],
    }, { status: 409, statusText: "Conflict" }));

    await expect(
      postWorldGraphProjection({
        schema: "dmb_world_graph_projection_request_v1",
        worldId: "eldyrwild",
        campaignId: "longmont-c2",
        focus: { kind: "session", sessionId: "session-21" },
        admissibility: "gm",
      }),
    ).rejects.toMatchObject({
      name: "LiveApiError",
      status: 409,
      message: "Projection integrity check failed.",
      code: "projection_integrity_error",
      diagnostics: [
        {
          code: "missing_node",
          message: "Node npc-glowkindle is missing.",
          severity: "error",
        },
      ],
    });

    expect(fetchSpy).toHaveBeenCalledTimes(1);
  });
});

describe("liveApi postLiveQuery Hermes serializer", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("omits manifest_path and hermes_session_id for Hermes requests", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ answer: "ok", classification: {} }),
    );

    await postLiveQuery("Who is Glowkindle?", "longmont-c2", 22, "hermes", {
      hermesSessionId: "hermes-session-should-not-send",
      hermesSessionPointer: "hptr-should-send",
      agentThreadId: "thread-1",
      traceRequested: true,
    });

    const [, init] = fetchSpy.mock.calls[0];
    const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
    expect(body).not.toHaveProperty("manifest_path");
    expect(body).not.toHaveProperty("hermes_session_id");
    expect(body).toMatchObject({
      campaign_id: "longmont-c2",
      session: 22,
      mode: "live",
      query_backend: "hermes",
      text: "Who is Glowkindle?",
      agent_thread_id: "thread-1",
      trace_requested: true,
      hermes_session_pointer: "hptr-should-send",
    });
  });

  it("sends the in-memory credential only when legacy query includes graph context", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ answer: "ok", classification: {} }),
    );

    await postLiveQuery("Read the graph.", "longmont-c2", 29, "hermes", {
      worldGraphContext: {
        schema: "dmb_agent_world_graph_query_context_request_v1",
        world_id: "eldyrwild",
        campaign_id: "longmont-c2",
        focus: { kind: "none", session_id: null, campaign_id: null },
        admissibility: "gm",
        revision_pin: null,
        scope_mode: "world",
      },
    });
    expect(new Headers(fetchSpy.mock.calls[0]?.[1]?.headers).get("Authorization")).toBe(
      "Bearer test-only-local-operator-credential-value",
    );

    fetchSpy.mockClear();
    await postLiveQuery("Graphless question.", "longmont-c2", 29, "hermes");
    expect(new Headers(fetchSpy.mock.calls[0]?.[1]?.headers).get("Authorization")).toBeNull();
  });

  it("includes manifest_path and hermes_session_id for live requests", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ answer: "ok", classification: {} }),
    );

    await postLiveQuery("Who is Glowkindle?", "longmont-c2", 22, "live", {
      hermesSessionId: "hermes-session-live",
      agentThreadId: "thread-2",
      traceRequested: false,
    });

    const [, init] = fetchSpy.mock.calls[0];
    const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
    expect(body).toHaveProperty("manifest_path", DEFAULT_PLANNING_MANIFEST_PATH);
    expect(body).toHaveProperty("hermes_session_id", "hermes-session-live");
    expect(body).toMatchObject({
      campaign_id: "longmont-c2",
      session: 22,
      mode: "live",
      query_backend: "live",
      text: "Who is Glowkindle?",
      agent_thread_id: "thread-2",
      trace_requested: false,
    });
  });

  it("includes world_graph_context for Hermes when provided and omits prior-turn fields", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const worldGraphContext = {
      schema: "dmb_agent_world_graph_query_context_request_v1" as const,
      world_id: "eldyrwild",
      campaign_id: "longmont-c2",
      focus: { kind: "session" as const, session_id: "session-22" },
      admissibility: "gm" as const,
      revision_pin: null,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ answer: "ok", classification: {} }),
    );

    await postLiveQuery("Tripod threat?", "longmont-c2", 22, "hermes", {
      worldGraphContext,
    });

    const [, init] = fetchSpy.mock.calls[0];
    const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
    expect(body.world_graph_context).toEqual(worldGraphContext);
    expect(body).not.toHaveProperty("prior_turns");
    expect(body).not.toHaveProperty("history");
    expect(body).not.toHaveProperty("capability_policy");
    expect(body).not.toHaveProperty("graph_root");
  });

  it("includes surface_context for Hermes when provided and omits it when absent", async () => {
    const surfaceContext = {
      schema: "dmb_agent_surface_context_request_v1" as const,
      surface_id: "plan",
      campaign_id: "longmont-c2",
      document_id: "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
      session_number: 27,
      pointers: [],
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ answer: "ok", classification: {} }),
    );

    await postLiveQuery("What does Lysandra know about the swarm?", "longmont-c2", 27, "hermes", {
      surfaceContext,
    });
    let body = JSON.parse(String(fetchSpy.mock.calls[0][1]?.body)) as Record<string, unknown>;
    expect(body.surface_context).toEqual(surfaceContext);
    expect(JSON.stringify(body)).not.toContain("ambient");

    await postLiveQuery("What does Lysandra know about the swarm?", "longmont-c2", 27, "hermes");
    body = JSON.parse(String(fetchSpy.mock.calls[1][1]?.body)) as Record<string, unknown>;
    expect(body).not.toHaveProperty("surface_context");
  });

  it("never serializes surface_context for Live requests", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ answer: "ok", classification: {} }),
    );

    await postLiveQuery("Live question?", "longmont-c2", 22, "live", {
      surfaceContext: {
        schema: "dmb_agent_surface_context_request_v1",
        surface_id: "plan",
        campaign_id: "longmont-c2",
        document_id: null,
        session_number: 22,
        pointers: [],
      },
    });

    const body = JSON.parse(String(fetchSpy.mock.calls[0][1]?.body)) as Record<string, unknown>;
    expect(body).not.toHaveProperty("surface_context");
  });

  it("omits conversation_history on first Hermes turn and includes normalized pairs on follow-up", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ answer: "ok", classification: {} }),
    );

    await postLiveQuery("First question?", "longmont-c2", 22, "hermes");
    let body = JSON.parse(String(fetchSpy.mock.calls[0][1]?.body)) as Record<string, unknown>;
    expect(body).not.toHaveProperty("conversation_history");

    await postLiveQuery("Follow-up?", "longmont-c2", 22, "hermes", {
      conversationHistory: [
        { role: "user", content: "First question?" },
        { role: "assistant", content: "First answer." },
      ],
    });
    body = JSON.parse(String(fetchSpy.mock.calls[1][1]?.body)) as Record<string, unknown>;
    expect(body.conversation_history).toEqual([
      { role: "user", content: "First question?" },
      { role: "assistant", content: "First answer." },
    ]);
    expect(body.text).toBe("Follow-up?");
    expect(JSON.stringify(body)).not.toContain("RAW_TRACE_SECRET");
  });

  it("never serializes conversation_history for Live requests", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ answer: "ok", classification: {} }),
    );

    await postLiveQuery("Live question?", "longmont-c2", 22, "live", {
      conversationHistory: [
        { role: "user", content: "prior" },
        { role: "assistant", content: "answer" },
      ],
    });

    const body = JSON.parse(String(fetchSpy.mock.calls[0][1]?.body)) as Record<string, unknown>;
    expect(body).not.toHaveProperty("conversation_history");
  });
});

describe("liveApi postWorldGraphSourceAnchorRead", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("posts camelCase body to source-anchor read endpoint", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const request = {
      schema: "dmb_world_graph_source_anchor_read_request_v1" as const,
      worldId: "eldyrwild",
      campaignId: "longmont-c2",
      focus: { kind: "session" as const, sessionId: "session-22" },
      admissibility: "gm" as const,
      revisionPin: "rev:031c50b108af3c2523ee04accbf6ea4d",
      anchorId: "source-anchor:v1:05beab431e789dc9577e0b0b3472071c89682454944bc08a7d7ba8e76257d63e",
      maxChars: 4000,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_world_graph_source_anchor_read_v1",
        outcome: "enough",
        anchorId: request.anchorId,
        truncated: false,
        diagnostics: [],
      }),
    );

    await postWorldGraphSourceAnchorRead(request);

    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/world-graph/retrieval/source-anchor/read");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual(request);
    expect(Object.keys(JSON.parse(String(init?.body)))).toEqual([
      "schema",
      "worldId",
      "campaignId",
      "focus",
      "admissibility",
      "revisionPin",
      "anchorId",
      "maxChars",
    ]);
    expect(JSON.parse(String(init?.body)).focus).toEqual({
      kind: "session",
      sessionId: "session-22",
    });
  });
});

describe("liveApi citation source helper", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("postCitationSource posts to /api/live/citation-source with path body", async () => {
    const expected = {
      schema_version: "dmb_citation_source_v1",
      path: "corpus/locations/north_reach_gate.md",
      content_type: "text/markdown",
      content: "# North Reach Gate",
      truncated: false,
      highlight: {
        line_start: null,
        line_end: null,
        text_excerpt: null,
        match_source: "none",
      },
      diagnostics: [],
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(expected));

    const response = await postCitationSource({ path: "corpus/locations/north_reach_gate.md" });

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/citation-source");
    expect(init?.method).toBe("POST");
    const body = JSON.parse(String(init?.body));
    expect(body).toEqual({ path: "corpus/locations/north_reach_gate.md" });
    expect(response).toEqual(expected);
  });
});

function worldbuildingRecord(overrides: Partial<WorkspaceDocumentRecord> = {}): WorkspaceDocumentRecord {
  const documentId = overrides.document_id ?? "11111111-1111-4111-8111-111111111111";
  return {
    schema_version: "dmb_workspace_document_record_v1",
    document_id: documentId,
    title: "World Lore",
    campaign_id: "eldyrwild",
    target_session: null,
    kind: "worldbuilding_source",
    target_relpath: `out/workspace/worldbuilding/${documentId}.md`,
    status: "active",
    content_status: "draft",
    revision: 1,
    created_at: "2026-07-22T00:00:00Z",
    updated_at: "2026-07-22T00:00:00Z",
    source_domain: "worldbuilding",
    document_class: "lore",
    authority_state: "draft",
    visibility_state: "internal",
    ...overrides,
  };
}

describe("liveApi world container contracts", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("listWorldContainers GETs /api/live/world-containers", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema_version: "dmb_world_container_registry_v1",
        records: [],
      }),
    );

    const listed = await listWorldContainers();

    expect(listed.schema_version).toBe("dmb_world_container_registry_v1");
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    expect(String(fetchSpy.mock.calls[0][0])).toBe("/api/live/world-containers");
    expect(fetchSpy.mock.calls[0][1]?.method).toBeUndefined();
  });

  it("createWorldContainer POSTs name-only body to /api/live/world-containers", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema_version: "dmb_world_container_record_v1",
        world_id: "44444444-4444-4444-8444-444444444444",
        name: "The Glass Orchard",
        source_root_relpath: "corpus/the-glass-orchard-markdown",
        created_at: "2026-07-22T00:00:00Z",
      }),
    );

    await createWorldContainer({ name: "The Glass Orchard" });

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/world-containers");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({ name: "The Glass Orchard" });
  });

  it("keeps World-owned Plan inventory/create on explicit V2 routes and scopes", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(mockJsonResponse({
      schema_version: "dmb_workspace_document_registry_v2",
      scope_mode: "world",
      world_id: "world-one",
      records: [],
    })).mockResolvedValueOnce(mockJsonResponse({
      schema_version: "dmb_world_owned_plan_record_v2",
      scope_mode: "world",
      document_id: "doc-one",
      title: "Plan",
      campaign_id: null,
      world_id: "world-one",
      target_session: null,
      kind: "plan",
      target_relpath: null,
      status: "active",
      content_status: "draft",
      revision: 1,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    }));

    await expect(listWorldOwnedPlans("world one")).resolves.toMatchObject({ world_id: "world-one" });
    await createWorldOwnedPlan({
      schema_version: "dmb_workspace_document_create_v2",
      scope_mode: "world",
      world_id: "world-one",
      title: "Plan",
    });
    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe("/api/live/workspace-documents/world-plans?world_id=world%20one");
    expect(String(fetchSpy.mock.calls[1]?.[0])).toBe("/api/live/workspace-documents/world-plans");
    expect(JSON.parse(String(fetchSpy.mock.calls[1]?.[1]?.body))).toMatchObject({
      schema_version: "dmb_workspace_document_create_v2",
      scope_mode: "world",
      world_id: "world-one",
    });
  });
});

describe("liveApi workspace worldbuilding contracts", () => {
  it("keeps native source identity and authority server-owned", async () => {
    const status = { schema_version: "dmb_native_world_source_admission_status_v1", state: "pending" };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(status));

    await expect(getNativeWorldSourceAdmissionStatus("doc / one", 4)).resolves.toEqual(status);
    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe(
      "/api/live/workspace-documents/doc%20%2F%20one/native-world-source?expected_revision=4",
    );
    expect(fetchSpy.mock.calls[0]?.[1]?.body).toBeUndefined();

    const bodySha256 = "a".repeat(64);
    await admitNativeWorldSource("doc / one", 4, bodySha256);
    expect(String(fetchSpy.mock.calls[1]?.[0])).toBe(
      "/api/live/workspace-documents/doc%20%2F%20one/native-world-source",
    );
    expect(fetchSpy.mock.calls[1]?.[1]?.method).toBe("POST");
    expect(JSON.parse(String(fetchSpy.mock.calls[1]?.[1]?.body))).toEqual({
      expected_revision: 4,
      expected_body_sha256: bodySha256,
    });
  });

  it("posts worldbuilding create payloads and returns registry-owned targets", async () => {
    const record = worldbuildingRecord();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(record));

    const request: CreateWorkspaceDocumentRequest = {
      title: "World Lore",
      campaign_id: "eldyrwild",
      kind: "worldbuilding_source",
      source_domain: "worldbuilding",
      document_class: "lore",
      authority_state: "draft",
      visibility_state: "internal",
    };
    const created = await createWorkspaceDocument(request);

    expect(created.target_relpath).toBe(`out/workspace/worldbuilding/${record.document_id}.md`);
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining("/api/live/workspace-documents"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify(request),
      }),
    );
  });

  it("posts world_id on world-scoped worldbuilding create requests", async () => {
    const record = worldbuildingRecord({
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
      target_relpath:
        "corpus/eldyrwild-markdown/_dungeonbuddy/sources/11111111-1111-4111-8111-111111111111/source.md",
    });
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(record));

    const request: CreateWorkspaceDocumentRequest = {
      title: "Imported Source",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
      kind: "worldbuilding_source",
      source_domain: "worldbuilding",
      document_class: "lore",
      authority_state: "draft",
      visibility_state: "internal",
    };
    await createWorkspaceDocument(request);

    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining("/api/live/workspace-documents"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify(request),
      }),
    );
  });

  it("omits write_mode from tiptap prepare when absent", async () => {
    const prepare = {
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: "11111111-1111-4111-8111-111111111111",
      title: "World Lore",
      target_relpath: "out/workspace/worldbuilding/11111111-1111-4111-8111-111111111111.md",
      target_display_path: "out/workspace/worldbuilding/11111111-1111-4111-8111-111111111111.md",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_phase: "prepare",
      writer_confirm_token: "token",
      writer_diff: "",
      warnings: [],
      diagnostics: [],
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(prepare));

    await prepareTiptapMarkdownWrite({
      document_id: prepare.document_id,
      markdown: "# Title\n",
      expected_revision: 1,
    });

    const body = JSON.parse(String(fetchSpy.mock.calls[0]?.[1]?.body));
    expect(body.write_mode).toBeUndefined();
  });

  it("posts source_import write_mode on tiptap prepare/commit", async () => {
    const prepare = {
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: "11111111-1111-4111-8111-111111111111",
      title: "World Lore",
      target_relpath:
        "corpus/eldyrwild-markdown/_dungeonbuddy/sources/11111111-1111-4111-8111-111111111111/source.md",
      target_display_path:
        "corpus/eldyrwild-markdown/_dungeonbuddy/sources/11111111-1111-4111-8111-111111111111/source.md",
      registry_revision: 1,
      file_exists: false,
      writer_ok: true,
      writer_phase: "prepare",
      writer_confirm_token: "token",
      writer_diff: "",
      warnings: [],
      diagnostics: [],
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(prepare));

    await prepareTiptapMarkdownWrite({
      document_id: prepare.document_id,
      markdown: "| a | b |\n",
      expected_revision: 1,
      write_mode: "source_import",
    });

    expect(JSON.parse(String(fetchSpy.mock.calls[0]?.[1]?.body))).toEqual({
      document_id: prepare.document_id,
      markdown: "| a | b |\n",
      expected_revision: 1,
      write_mode: "source_import",
    });
  });

  it("lists worldbuilding_source documents by kind", async () => {
    const record = worldbuildingRecord();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema_version: "dmb_workspace_document_registry_v1",
        records: [record],
      }),
    );

    const listed = await listWorkspaceDocuments({ kind: "worldbuilding_source" });
    expect(listed.records).toHaveLength(1);
    expect(listed.records[0]?.kind).toBe("worldbuilding_source");
    expect(String(fetchSpy.mock.calls[0]?.[0])).toContain("kind=worldbuilding_source");
  });

  it("surfaces prepare diagnostics when writer_ok is false", async () => {
    const prepare = {
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: "11111111-1111-4111-8111-111111111111",
      title: "World Lore",
      target_relpath: "out/workspace/worldbuilding/11111111-1111-4111-8111-111111111111.md",
      target_display_path: "out/workspace/worldbuilding/11111111-1111-4111-8111-111111111111.md",
      registry_revision: 1,
      file_exists: false,
      writer_ok: false,
      writer_phase: "prepare",
      writer_confirm_token: null,
      writer_diff: "",
      warnings: ["Commit blocked: unsupported Markdown would be lossy."],
      diagnostics: ["line 2: unsupported Markdown block would be lossy on commit"],
    };
    vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(prepare));

    const response = await prepareTiptapMarkdownWrite({
      document_id: prepare.document_id,
      markdown: "| a | b |\n",
      expected_revision: 1,
    });
    expect(response.writer_ok).toBe(false);
    expect(response.writer_confirm_token).toBeNull();
    expect(response.diagnostics.some((item) => item.includes("lossy"))).toBe(true);
  });

  it("fetches workspace document snapshots", async () => {
    const record = worldbuildingRecord({ revision: 2, content_status: "committed" });
    const snapshotPayload = {
      schema_version: "dmb_workspace_document_snapshot_v1",
      record,
      markdown: "# Committed\n",
      content_sha256: "sha-committed",
      file_fingerprint: "present",
      file_exists: true,
      loaded_revision: 2,
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(snapshotPayload));

    const { getWorkspaceDocumentSnapshot } = await import("./liveApi");
    const snapshot = await getWorkspaceDocumentSnapshot(record.document_id);

    expect(snapshot.markdown).toBe("# Committed\n");
    expect(snapshot.loaded_revision).toBe(2);
    expect(String(fetchSpy.mock.calls[0]?.[0])).toContain(`/workspace-documents/${record.document_id}/snapshot`);
  });
});

describe("World Play V2 API transport", () => {
  afterEach(() => vi.restoreAllMocks());

  const worldId = "world one";
  const documentId = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
  const runId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
  const sha = "a".repeat(64);
  const book = {
    schema_version: "dmb_world_owned_runbook_record_v2",
    scope_mode: "world",
    document_id: documentId,
    title: "North Gate",
    campaign_id: null,
    world_id: worldId,
    target_session: null,
    kind: "runbook",
    target_relpath: null,
    status: "active",
    content_status: "committed",
    revision: 7,
    created_at: "2026-09-30T00:00:00Z",
    updated_at: "2026-09-30T00:00:00Z",
  };
  const run = {
    schema_version: "dmb_world_play_run_record_v2",
    run_id: runId,
    world_id: worldId,
    playable_artifact_id: documentId,
    playable_revision: 7,
    playable_work_revision_id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    playable_content_sha256: sha,
    run_revision: 4,
    created_at: "2026-09-30T00:00:00Z",
    updated_at: "2026-09-30T00:00:00Z",
    progress: { current_scene_id: null, current_beat_id: null, resolved_beat_ids: [], selections: {}, notes_by_element_id: {} },
  };
  const manifest = {
    schema_version: "dmb_play_run_reference_manifest_v1",
    run_id: runId,
    playable_artifact_id: documentId,
    playable_revision: 7,
    playable_content_sha256: sha,
    elements: [],
    sealed_at: "2026-09-30T00:00:00Z",
  };

  it("rejects a World Run opening with a foreign record or mismatched manifest", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse({run: {...run, world_id: "other"}, manifest}))
      .mockResolvedValueOnce(mockJsonResponse({run, manifest: {...manifest, run_id: documentId}}));
    await expect(getWorldPlayRunOpening(runId, worldId)).rejects.toThrow("selected World");
    await expect(getWorldPlayRunOpening(runId, worldId)).rejects.toThrow("requested Run");
    expect(fetchSpy).toHaveBeenCalledTimes(2);
  });

  it("uses World V2 routes, owner data, exact revision pins, and CAS request bodies", async () => {
    setNativeGraphAccessToken("test-only-local-operator-credential-value");
    const committed = {
      schema_version: "dmb_workspace_committed_revision_v2",
      scope_mode: "world",
      world_id: worldId,
      document_id: documentId,
      kind: "runbook",
      campaign_id: null,
      title: "North Gate",
      status: "active",
      object_revision: 7,
      work_revision_id: run.playable_work_revision_id,
      revision_n: 7,
      markdown: "# Gate\n",
      content_sha256: sha,
      has_divergent_working_copy: false,
      target_relpath: null,
    };
    const responses = [
      { schema_version: "dmb_world_owned_runbooks_list_v2", scope_mode: "world", world_id: worldId, records: [book] },
      book,
      book,
      { schema_version: "dmb_workspace_runbook_snapshot_v2", record: book, markdown: "# Gate\n", content_sha256: sha, file_fingerprint: "fp", file_exists: true, loaded_revision: 7 },
      committed,
      {
        schema_version: "dmb_tiptap_markdown_write_prepare_v2",
        scope_mode: "world",
        world_id: worldId,
        document_id: documentId,
        title: "North Gate",
        target_relpath: `runbook:${documentId}`,
        target_display_path: `runbook:${documentId}`,
        registry_revision: 7,
        file_exists: false,
        writer_ok: true,
        writer_confirm_token: "token",
        warnings: [],
        diagnostics: [],
      },
      {
        schema_version: "dmb_tiptap_markdown_write_commit_v2",
        scope_mode: "world",
        world_id: worldId,
        document_id: documentId,
        title: "North Gate",
        target_relpath: `runbook:${documentId}`,
        target_display_path: `runbook:${documentId}`,
        registry_revision: 8,
        committed_revision: 7,
        committed_record: book,
        normalized_content_sha256: sha,
        writer_ok: true,
        diagnostics: [],
      },
      { schema_version: "dmb_world_play_runs_list_v2", records: [run] },
      run,
      {schema_version:"dmb_world_session_creation_v1",state:"applied",run,manifest,receipt:{}},
      { ...run, run_revision: 5 },
      { ...run, run_revision: 6, playable_revision: 8, playable_content_sha256: "b".repeat(64) },
      { run, manifest },
    ];
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async () => mockJsonResponse(responses.shift()));
    const playInventoryController = new AbortController();

    await listWorldOwnedRunbooks(worldId);
    await createWorldOwnedRunbook({ world_id: worldId, title: "North Gate" });
    await getWorldOwnedRunbook(documentId, worldId);
    await getWorldOwnedRunbookSnapshot(documentId, worldId);
    await getWorldOwnedRunbookCommittedRevision(documentId, worldId, 7, sha);
    await prepareWorldRunbookMarkdownWrite(worldId, { document_id: documentId, markdown: "# Gate\n", expected_revision: 7 });
    await commitWorldRunbookMarkdownWrite(worldId, { document_id: documentId, markdown: "# Gate\n", writer_confirm_token: "token", expected_revision: 7 });
    await listWorldPlayRuns(worldId, { signal: playInventoryController.signal });
    await getWorldPlayRun(runId, worldId);
    await putWorldPlayRun(runId, worldId, {schema_version:"dmb_world_session_create_v1", playable_artifact_id: documentId, expected_playable_revision: 7, expected_playable_work_revision_id:run.playable_work_revision_id, expected_playable_content_sha256: sha,entry_scene_id:null,encounters:[] });
    const progress = { expected_run_revision: 4, progress: run.progress };
    const rebase = { expected_run_revision: 4, target_playable_revision: 8, target_playable_content_sha256: "b".repeat(64) };
    await putWorldPlayRunProgress(runId, worldId, progress);
    await putWorldPlayRunRebase(runId, worldId, rebase);
    expect(await getWorldPlayRunOpening(runId, worldId)).toEqual({ run, manifest });

    expect(fetchSpy.mock.calls.map(([url]) => String(url))).toEqual([
      "/api/live/workspace-documents/world-runbooks?world_id=world%20one",
      "/api/live/workspace-documents/world-runbooks",
      `/api/live/workspace-documents/world-runbooks/${documentId}?world_id=world%20one`,
      `/api/live/workspace-documents/world-runbooks/${documentId}/snapshot?world_id=world%20one`,
      `/api/live/workspace-documents/world-runbooks/${documentId}/committed-revision/7?world_id=world+one&expected_sha256=${sha}`,
      `/api/live/workspace-documents/world-runbooks/${documentId}/tiptap/prepare?world_id=world%20one`,
      `/api/live/workspace-documents/world-runbooks/${documentId}/tiptap/commit?world_id=world%20one`,
      "/api/live/world-play-runs/v2?world_id=world%20one",
      `/api/live/world-play-runs/v2/${runId}?world_id=world%20one`,
      `/api/live/world-play-runs/v2/${runId}?world_id=world%20one`,
      `/api/live/world-play-runs/v2/${runId}/progress?world_id=world%20one`,
      `/api/live/world-play-runs/v2/${runId}/rebase?world_id=world%20one`,
      `/api/live/world-play-runs/v2/${runId}/opening?world_id=world%20one`,
    ]);
    expect(fetchSpy.mock.calls[7]?.[1]?.signal).toBeInstanceOf(AbortSignal);
    expect(fetchSpy.mock.calls[7]?.[1]?.signal).not.toBe(playInventoryController.signal);
    expect(JSON.parse(String(fetchSpy.mock.calls[1]?.[1]?.body))).toMatchObject({ scope_mode: "world", world_id: worldId });
    expect(JSON.parse(String(fetchSpy.mock.calls[5]?.[1]?.body))).toMatchObject({ scope_mode: "world", world_id: worldId });
    expect(JSON.parse(String(fetchSpy.mock.calls[10]?.[1]?.body))).toEqual(progress);
    expect(JSON.parse(String(fetchSpy.mock.calls[11]?.[1]?.body))).toEqual(rebase);
  });

  it("limits World history to the selected playable artifact", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({ schema_version: "dmb_world_play_runs_list_v2", records: [run] }),
    );
    await listWorldPlayRuns(worldId, { artifactId: documentId });
    expect(fetchSpy.mock.calls[0]?.[0]).toContain(
      `/api/live/world-play-runs/v2?world_id=world%20one&playable_artifact_id=${documentId}`,
    );
    await listWorldPlayRuns(worldId, { artifactId: documentId, latestOnly: true });
    expect(fetchSpy.mock.calls[1]?.[0]).toContain(`&playable_artifact_id=${documentId}&latest_only=true`);
  });

  it("rejects foreign and campaign-shaped V2 ownership responses", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse({ ...book, world_id: "world-other" }))
      .mockResolvedValueOnce(mockJsonResponse({ ...book, campaign_id: worldId }))
      .mockResolvedValueOnce(mockJsonResponse({ ...run, campaign_id: worldId }))
      .mockResolvedValueOnce(mockJsonResponse({ ...run, world_id: "world-other" }));
    await expect(getWorldOwnedRunbook(documentId, worldId)).rejects.toThrow(/selected World/);
    await expect(getWorldOwnedRunbook(documentId, worldId)).rejects.toThrow(/selected World/);
    await expect(getWorldPlayRun(runId, worldId)).rejects.toThrow(/V2 contract/);
    await expect(getWorldPlayRun(runId, worldId)).rejects.toThrow(/V2 contract/);
    expect(fetchSpy).toHaveBeenCalledTimes(4);
  });

  it("rejects missing World scope and malformed exact revision pins before transport", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    await expect(createWorldOwnedRunbook({ world_id: " ", title: "North Gate" })).rejects.toThrow(/World ID/);
    await expect(getWorldOwnedRunbookCommittedRevision(documentId, worldId, 7)).rejects.toThrow(/both revision/);
    await expect(getWorldOwnedRunbookCommittedRevision(documentId, worldId, -1, sha)).rejects.toThrow(/positive revision/);
    expect(fetchSpy).not.toHaveBeenCalled();
  });
});

describe("liveApi PR380B World Graph recap client", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("postWorldGraphRecapProjection POSTs /api/live/world-graph/recap-projection", async () => {
    const mod = await import("./liveApi");
    mod.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    expect(mod).toHaveProperty("postWorldGraphRecapProjection");
    const postRecap = (mod as { postWorldGraphRecapProjection: (body: unknown) => Promise<unknown> })
      .postWorldGraphRecapProjection;
    const request = {
      schema: "dmb_world_graph_projection_request_v1",
      worldId: "eldyrwild",
      campaignId: "longmont-c2",
      scopeMode: "campaign",
      focus: { kind: "session", sessionId: "session-23", campaignId: "longmont-c2" },
      admissibility: "gm",
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJsonResponse({
        schema: "dmb_world_graph_recap_projection_v1",
        campaignId: "longmont-c2",
        sessionId: "session-23",
        graphId: "rev-1",
        snapshot: {},
        markdown: "",
        focus: {},
        nodeViews: {},
        mentions: [],
        sourceSpans: [],
        diagnostics: [],
        trustBoundary: { canTrust: [], cannotTrust: [] },
      }),
    );

    await postRecap(request);

    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe("/api/live/world-graph/recap-projection");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual(request);
  });
});

describe("Play Run start API", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  const runId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
  const artifactId = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
  const sha = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
  const runRecord = {
    schema_version: "dmb_play_run_record_v1" as const,
    run_id: runId,
    campaign_id: "longmont-c2",
    playable_artifact_id: artifactId,
    playable_revision: 7,
    playable_content_sha256: sha,
    run_revision: 1,
    created_at: "2026-08-17T00:00:00Z",
    updated_at: "2026-08-17T00:00:00Z",
    progress: {
      current_scene_id: null,
      current_beat_id: null,
      resolved_beat_ids: [],
      selections: {},
      notes_by_element_id: {},
    },
  };
  const manifestRecord = {
    schema_version: "dmb_play_run_reference_manifest_v1" as const,
    run_id: runId,
    playable_artifact_id: artifactId,
    playable_revision: 7,
    playable_content_sha256: sha,
    elements: [{ kind: "scene" as const, element_id: "scene:gate" }],
    sealed_at: "2026-08-17T00:00:00Z",
  };

  it("PUTs exact Run create body to /play-runs/{run_id}", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(runRecord));
    const request = {
      playable_artifact_id: artifactId,
      expected_playable_revision: 7,
      expected_playable_content_sha256: sha,
    };
    const result = await putPlayRun(runId, request);
    expect(result).toEqual(runRecord);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe(`/api/live/play-runs/${runId}`);
    expect(init?.method).toBe("PUT");
    expect(JSON.parse(String(init?.body))).toEqual(request);
  });

  it("GETs a Run and opts into native-ready first admission on the same path", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(runRecord));
    await expect(getPlayRun(runId)).resolves.toEqual(runRecord);
    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe(`/api/live/play-runs/${runId}`);
    await expect(getPlayRun(runId, { ensureNativeReady: true })).resolves.toEqual(runRecord);
    expect(String(fetchSpy.mock.calls[1]?.[0])).toBe(
      `/api/live/play-runs/${runId}?ensure_native_ready=true`,
    );
  });

  it("seals the reference manifest with PUT and no request body", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockJsonResponse(manifestRecord));
    const result = await putPlayRunReferenceManifest(runId);
    expect(result).toEqual(manifestRecord);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(String(url)).toBe(`/api/live/play-runs/${runId}/reference-manifest`);
    expect(init?.method).toBe("PUT");
    expect(init?.body).toBeUndefined();
  });

  it("reads and writes the Play active-Run pointer with exact paths and body", async () => {
    const active = {
      schema_version: "dmb_play_active_run_v1" as const,
      run_id: runId,
      selected_at: "2026-08-17T00:00:00Z",
    };
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(active))
      .mockResolvedValueOnce(mockJsonResponse(active));

    await expect(getPlayActiveRun()).resolves.toEqual(active);
    await expect(putPlayActiveRun(runId)).resolves.toEqual(active);

    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe("/api/live/play-active-run");
    expect(fetchSpy.mock.calls[0]?.[1]?.method).toBeUndefined();
    expect(String(fetchSpy.mock.calls[1]?.[0])).toBe("/api/live/play-active-run");
    expect(fetchSpy.mock.calls[1]?.[1]?.method).toBe("PUT");
    expect(JSON.parse(String(fetchSpy.mock.calls[1]?.[1]?.body))).toEqual({ run_id: runId });
  });

  it("reads and writes the World-scoped active Run through the v2 endpoint", async () => {
    const active = {
      schema_version: "dmb_world_play_active_run_v2" as const,
      world_id: "world-b",
      run_id: runId,
      selected_at: "2026-10-06T00:00:00Z",
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(mockJsonResponse(active))
      .mockResolvedValueOnce(mockJsonResponse(active));

    await expect(getWorldPlayActiveRun("world-b")).resolves.toEqual(active);
    await expect(putWorldPlayActiveRun("world-b", runId)).resolves.toEqual(active);

    expect(String(fetchSpy.mock.calls[0]?.[0])).toBe(
      "/api/live/world-play-runs/v2/active?world_id=world-b",
    );
    expect(fetchSpy.mock.calls[0]?.[1]?.method).toBeUndefined();
    expect(String(fetchSpy.mock.calls[1]?.[0])).toBe(
      "/api/live/world-play-runs/v2/active?world_id=world-b",
    );
    expect(fetchSpy.mock.calls[1]?.[1]?.method).toBe("PUT");
    expect(JSON.parse(String(fetchSpy.mock.calls[1]?.[1]?.body))).toEqual({ run_id: runId });
  });
});


describe("bounded local cookie recovery", () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllEnvs(); });
  const rejection = () => Response.json({ detail: { code: "graph_auth_required" } }, { status: 401 });

  it("shares one renewal across concurrent history and command callers, preserving command CAS", async () => {
    const api = await importLiveApiForBaseUrl("");
    let booted = false;
    let release!: () => void;
    const gate = new Promise<void>((resolve) => { release = resolve; });
    const businessCommands = new Set<string>();
    let commandWork = 0;
    let statusCalls = 0;
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      if (String(url) === "/api/live/agent/local-session") {
        if (init?.method === "POST") { await gate; booted = true; return Response.json({ status: "active", csrf_token: "fresh" }); }
        statusCalls += 1;
        return statusCalls === 1 ? Response.json({ status: "active", csrf_token: "old" }) : new Response(null, { status: 401 });
      }
      if (!booted) return rejection();
      if (String(url).endsWith("/new")) {
        const id = JSON.parse(String(init?.body)).command_id;
        if (!businessCommands.has(id)) { businessCommands.add(id); commandWork += 1; }
        return Response.json({ schema: "synthetic-success" });
      }
      return Response.json({ schema: "dmb_agent_conversation_history_v3", turns: [] });
    });
    await api.ensureNativeGraphSession();
    const command = { schema: "dmb_agent_new_conversation_request_v1" as const, command_id: "frozen-command", expected_pointer_revision: 7, expected_active_conversation_id: "prior-conversation" };
    const requests = [api.getWorldAgentConversationHistory("world-a"), api.postWorldAgentNewConversation("world-a", command)];
    await vi.waitFor(() => expect(fetchSpy.mock.calls.filter(([url, init]) => String(url).endsWith("/local-session") && init?.method === "POST")).toHaveLength(1));
    release();
    await Promise.all(requests);
    expect(commandWork).toBe(1);
    expect(statusCalls).toBe(2);
    const attempts = fetchSpy.mock.calls.filter(([url]) => String(url).endsWith("/new"));
    expect(attempts).toHaveLength(2);
    expect(attempts[0][1]?.body).toBe(attempts[1][1]?.body);
    expect(JSON.parse(String(attempts[1][1]?.body))).toMatchObject(command);
  });

  it("stops after a failed renewal and performs no command/provider work", async () => {
    const api = await importLiveApiForBaseUrl("");
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "old" }))
      .mockResolvedValueOnce(rejection())
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(new Response(null, { status: 503 }));
    await expect(api.getWorldAgentConversationHistory("world-a")).rejects.toMatchObject({ code: "local_graph_session_recovery_failed", status: 503 });
    expect(fetchSpy).toHaveBeenCalledTimes(4);
    expect(fetchSpy.mock.calls.filter(([url]) => String(url).includes("/conversation"))).toHaveLength(1);
  });

  it("does not recover intentional invalid bearer credentials or untrusted 401 responses", async () => {
    const api = await importLiveApiForBaseUrl("");
    api.setNativeGraphAccessToken("synthetic-intentional-invalid-bearer");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(rejection());
    await expect(api.getWorldAgentConversationHistory("world-a")).rejects.toMatchObject({ status: 401 });
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    expect(new Headers(fetchSpy.mock.calls[0][1]?.headers).get("Authorization")).toBe("Bearer synthetic-intentional-invalid-bearer");
    api.setNativeGraphAccessToken(null);
    fetchSpy.mockReset().mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "old" }))
      .mockResolvedValueOnce(Response.json({ detail: { code: "different_auth_failure" } }, { status: 401 }));
    await expect(api.getWorldAgentConversationHistory("world-a")).rejects.toMatchObject({ status: 401 });
    expect(fetchSpy).toHaveBeenCalledTimes(2);
  });

  it("bounds a repeated protected rejection to one renewed retry", async () => {
    const api = await importLiveApiForBaseUrl("");
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "old" }))
      .mockResolvedValueOnce(rejection())
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "new" }))
      .mockResolvedValueOnce(rejection());
    await expect(api.getWorldAgentConversationHistory("world-a")).rejects.toMatchObject({ status: 401 });
    expect(fetchSpy).toHaveBeenCalledTimes(4);
  });

  it("refreshes stale CSRF for a read-only Graph POST without changing request bytes", async () => {
    const api = await importLiveApiForBaseUrl("");
    const fetchSpy = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "old" }))
      .mockResolvedValueOnce(Response.json({ detail: { code: "graph_auth_csrf_rejected" } }, { status: 403 }))
      .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "new" }))
      .mockResolvedValueOnce(Response.json({ schema: "synthetic-graph" }));
    await api.postManagedWorldGraphProjection({ world_id: "world-a" } as Parameters<DynamicLiveApi["postManagedWorldGraphProjection"]>[0]);
    const calls = fetchSpy.mock.calls.filter(([url]) => String(url) === "/api/live/world-graph/managed-projection");
    expect(calls).toHaveLength(2);
    expect(calls[0][1]?.body).toBe(calls[1][1]?.body);
  });
});


it("does not resurrect or replay an action when explicitly revoked during renewal", async () => {
  const api = await importLiveApiForBaseUrl("");
  let release!: (response: Response) => void;
  const renewal = new Promise<Response>((resolve) => { release = resolve; });
  const fetchSpy = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "old" }))
    .mockResolvedValueOnce(Response.json({ detail: { code: "graph_auth_required" } }, { status: 401 }))
    .mockReturnValueOnce(renewal)
    .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "revoke-csrf" }))
    .mockResolvedValueOnce(Response.json({ status: "revoked" }));
  const action = api.getWorldAgentConversationHistory("world-a");
  const rejected = expect(action).rejects.toMatchObject({ code: "local_graph_session_recovery_failed" });
  await vi.waitFor(() => expect(fetchSpy).toHaveBeenCalledTimes(3));
  const revoke = api.revokeNativeGraphSession();
  release(Response.json({ status: "active", csrf_token: "obsolete" }));
  await rejected;
  await revoke;
  await expect(api.getWorldAgentConversationHistory("world-a")).rejects.toMatchObject({ status: 401 });
  expect(fetchSpy.mock.calls.filter(([url]) => String(url).includes("conversation"))).toHaveLength(1);
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
});


it("does not renew an origin rejection", async () => {
  const api = await importLiveApiForBaseUrl("");
  const fetchSpy = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "old" }))
    .mockResolvedValueOnce(Response.json({ detail: { code: "graph_auth_origin_rejected" } }, { status: 403 }));
  await expect(api.getWorldAgentConversationHistory("world-a")).rejects.toMatchObject({ status: 403 });
  expect(fetchSpy).toHaveBeenCalledTimes(2);
  vi.restoreAllMocks(); vi.unstubAllEnvs();
});


it("renews auth but never replays an uncorrelated unsafe turn", async () => {
  const api = await importLiveApiForBaseUrl("");
  const fetchSpy = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "old" }))
    .mockResolvedValueOnce(Response.json({ detail: { code: "graph_auth_required" } }, { status: 401 }))
    .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "new" }));
  const request = { ...graphTurnRequest(), turn_id: "" };
  await expect(api.postIndexAgentTurn(request as unknown as Parameters<DynamicLiveApi["postIndexAgentTurn"]>[0]))
    .rejects.toMatchObject({ status: 401 });
  expect(fetchSpy.mock.calls.filter(([url]) => String(url) === "/api/live/agent/turn")).toHaveLength(1);
  expect(fetchSpy).toHaveBeenCalledTimes(3);
  vi.restoreAllMocks(); vi.unstubAllEnvs();
});


it.each([
  ["/api/live/world-graph/retrieval/unknown-write", "POST"],
  ["/api/live/world-graph/retrieval/complete-object", "PATCH"],
  ["/api/live/agent/worlds/world-a/conversation/new", "PUT"],
])("renews but never replays unsupported %s %s", async (path, method) => {
  const api = await importLiveApiForBaseUrl("");
  const fetchSpy = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "old" }))
    .mockResolvedValueOnce(Response.json({ detail: { code: "graph_auth_required" } }, { status: 401 }))
    .mockResolvedValueOnce(Response.json({ status: "active", csrf_token: "new" }));
  const body = JSON.stringify({ command_id: "fixed", expected_pointer_revision: 4, expected_active_conversation_id: null });
  const result = await api.authenticatedApiFetch(path, { method, body });
  expect(result.response.status).toBe(401);
  expect(fetchSpy.mock.calls.filter(([url]) => String(url) === path)).toHaveLength(1);
  expect(fetchSpy).toHaveBeenCalledTimes(3);
  vi.restoreAllMocks(); vi.unstubAllEnvs();
});

it('authenticates Markdown saves containing saved-media references', async () => {
  setNativeGraphAccessToken('test-only-local-operator-credential-value');
  const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(mockJsonResponse({writer_ok:true}));
  await prepareTiptapMarkdownWrite({document_id:'edge',expected_revision:1,
    markdown:'![Edge](dmb-media:ac6c15cc-8c68-4732-8ae2-d9f3f051393a)'});
  expect(new Headers(fetchSpy.mock.calls[0]?.[1]?.headers).get('Authorization')).toBe('Bearer test-only-local-operator-credential-value');
  expect(String(fetchSpy.mock.calls[0]?.[0])).toBe('/api/live/tiptap/markdown-write/prepare');
});

it.each(["/content", "/content/revisions/1", "/content/commands/11111111-1111-4111-8111-111111111111"])("authenticates the exact World session content path %s", async suffix => {
  const api = await import("./liveApi");
  api.setNativeGraphAccessToken("test-only-local-operator-credential-value");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  await api.authenticatedApiFetch(`/api/live/world-play-runs/v2/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa${suffix}?world_id=world`);
  expect(new Headers(fetch.mock.calls[0][1]?.headers).get("Authorization")).toBe("Bearer test-only-local-operator-credential-value");
  expect(fetch.mock.calls[0][1]?.redirect).toBe("error");
  fetch.mockRestore();
});


it.each(['prepare','confirm'])('authenticates first-World %s through the actual bearer transport',async action=>{
  const api=await importLiveApiForBaseUrl('');
  api.setNativeGraphAccessToken('test-only-local-operator-credential-value');
  const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValue(Response.json({}));
  const path=`/api/live/extract-promote/worldbuilding/first-world/${action}`;
  const body=JSON.stringify({schema:'exact-command',plan:{nativeTarget:'fixed'}});
  await api.authenticatedApiFetch(path,{method:'POST',body});
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][0]).toBe(path);
  expect(new Headers(fetch.mock.calls[0][1]?.headers).get('Authorization')).toBe('Bearer test-only-local-operator-credential-value');
  expect(fetch.mock.calls[0][1]).toMatchObject({method:'POST',body,redirect:'error',credentials:'same-origin'});
  vi.restoreAllMocks();vi.unstubAllEnvs();
});

it.each(['prepare','confirm'])('acquires a local session and sends CSRF for first-World %s',async action=>{
  const api=await importLiveApiForBaseUrl('');
  const fetch=vi.spyOn(globalThis,'fetch')
    .mockResolvedValueOnce(Response.json({status:'active',csrf_token:'first-world-csrf'}))
    .mockResolvedValueOnce(Response.json({}));
  const path=`/api/live/extract-promote/worldbuilding/first-world/${action}`;
  await api.authenticatedApiFetch(path,{method:'POST',body:JSON.stringify({plan:'fixed'})});
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(fetch.mock.calls[1][0]).toBe(path);
  expect(new Headers(fetch.mock.calls[1][1]?.headers).get('X-DMB-Graph-CSRF')).toBe('first-world-csrf');
  expect(fetch.mock.calls[1][1]).toMatchObject({redirect:'error',credentials:'same-origin'});
  vi.restoreAllMocks();vi.unstubAllEnvs();
});

it.each(['prepare','confirm'])('refuses non-loopback first-World %s before sending credentials',async action=>{
  const api=await importLiveApiForBaseUrl('https://example.invalid');
  api.setNativeGraphAccessToken('test-only-local-operator-credential-value');
  const fetch=vi.spyOn(globalThis,'fetch');
  await expect(api.authenticatedApiFetch(`/api/live/extract-promote/worldbuilding/first-world/${action}`,
    {method:'POST',body:'{}'})).rejects.toThrow('loopback');
  expect(fetch).not.toHaveBeenCalled();
  vi.restoreAllMocks();vi.unstubAllEnvs();
});

it("forwards exact World Plan cursor timestamps and cancellation", async () => {
  const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({
    world_id: "world one", records: [], next_before_updated_at: null, next_before_document_id: null,
  }));
  const controller = new AbortController();
  const updatedAt = "2026-01-01T00:00:00.123456Z";
  await listWorldPlanInventoryPage("world one", { updatedAt, documentId: "cursor-id" }, controller.signal);
  const url = new URL(String(fetchSpy.mock.calls[0][0]), "http://localhost");
  expect(url.pathname).toBe("/api/live/workspace-documents/world-plans/page");
  expect(url.searchParams.get("world_id")).toBe("world one");
  expect(url.searchParams.get("before_updated_at")).toBe(updatedAt);
  expect(url.searchParams.get("before_document_id")).toBe("cursor-id");
  expect(fetchSpy.mock.calls[0][1]?.signal).toBe(controller.signal);
  fetchSpy.mockRestore();
});

it("forwards authored-page scope, cursor and cancellation", async () => {
  const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({ records: [] }));
  const controller = new AbortController();
  const updatedAt = "2026-01-01T00:00:00.123456Z";
  await listWorkspacePageInventory(
    { worldId: "world one", campaignId: "campaign one", status: "discarded" },
    { updatedAt, documentId: "cursor-id" },
    controller.signal,
  );
  const url = new URL(String(fetchSpy.mock.calls[0][0]), "http://localhost");
  expect(url.pathname).toBe("/api/live/workspace-documents/pages/inventory");
  expect(Object.fromEntries(url.searchParams)).toEqual({
    world_id: "world one", campaign_id: "campaign one", status: "discarded",
    before_updated_at: updatedAt, before_document_id: "cursor-id",
  });
  expect(fetchSpy.mock.calls[0][1]?.signal).toBe(controller.signal);
  fetchSpy.mockRestore();
});

it.each([true, false])("loads surface views with combined response supported: %s", async (supported) => {
  const surface = { catalog: [], layout: {}, state: {} };
  const views = { events: [{ id: "event" }], jobs: [], plan_view: { timeline: [] } };
  const fetch = vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input);
    if (path.endsWith("/surface?include_session_views=true")) {
      return Response.json(supported ? { ...surface, ...views } : surface);
    }
    if (path.endsWith("/events")) return Response.json({ events: views.events });
    if (path.endsWith("/jobs")) return Response.json({ jobs: views.jobs });
    if (path.endsWith("/plan-view")) return Response.json(views.plan_view);
    throw new Error("Unexpected request: " + path);
  });
  vi.stubGlobal("fetch", fetch);

  expect(await getSurfaceSessionViews()).toEqual({ ...surface, ...views });
  expect(fetch).toHaveBeenCalledTimes(supported ? 1 : 4);
});


it("refuses unbound related-recap discovery without network IO", async () => {
  const api = await import("./liveApi");
  const fetch = vi.spyOn(globalThis, "fetch");
  await expect(api.postWorldGraphRecapContextReadV2({
    schema: "dmb_recap_context_read_request_v2", worldId: "native", campaignId: "", scopeMode: "world",
    revisionPin: "revision", contextAnchorId: "dm-context-anchor:v2:exact", maxChars: 12000, focus: { kind: "none", sessionId: null, campaignId: null }, admissibility: "gm",
  })).rejects.toMatchObject({ name: "LiveApiError", status: 410, code: "recap_context_retired" });
  expect(fetch).not.toHaveBeenCalled();
});

it("admits exact hosted Plan title search and rejects duplicate search selectors", async () => {
  const api = await importLiveApiForBaseUrl("");
  const browser = window;
  vi.stubGlobal("window", { location: new URL("https://buddy.example/"), document: browser.document });
  const fetchMock = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ records: [] }));
  try {
    const before = { updatedAt: "2026-01-01T00:00:00.123456Z", documentId: "cursor-id" };
    await api.listWorldPlanInventoryPage("elderwyld", before, undefined, { titleQuery: "Warehouse map", limit: 24 });
    const path = String(fetchMock.mock.calls.at(-1)?.[0]);
    expect(new URLSearchParams(path.split("?")[1]).get("title_query")).toBe("Warehouse map");
    await expect(api.authenticatedApiFetch(path + "&title_query=duplicate")).rejects.toThrow();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  } finally {
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  }
});
