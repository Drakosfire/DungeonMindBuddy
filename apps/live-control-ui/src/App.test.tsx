import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import * as liveApi from "./api/liveApi";
import type {
  WorldGraphProjection,
  WorldGraphProjectionRequest,
  WorkspaceCommittedRevision,
  WorkspaceDocumentSnapshot,
} from "./api/types";
import { fixtureWorkspaceDocumentRecord, FIXTURE_DOC_ID } from "./planSurface/config/planSessionDescriptor";
import { NORTH_GATE_RUNBOOK_TARGET_RELPATH } from "./tiptap/descriptors/tiptapRunbookDescriptors";
import { makeCapabilityResponse, makeRollTableArtifact, mockCatalog, mockLayout, mockPlanView, mockState } from "./test/fixtures";

const playShellHarness = vi.hoisted(() => ({ active: false }));
const indexGraphApiHarness = vi.hoisted(() => ({
  api: {
    readGraph: vi.fn(),
    prepare: vi.fn(),
    confirm: vi.fn(),
    readOperation: vi.fn(),
  },
}));
vi.mock("./nativeGraphDemo/buddyIndexGraphApi", () => ({
  createBuddyIndexGraphApi: () => indexGraphApiHarness.api,
}));
vi.mock("./localWorld/indexedDbLocalWorldRepository", async importOriginal => {
  const actual = await importOriginal<typeof import("./localWorld/indexedDbLocalWorldRepository")>();
  const { InMemoryLocalWorldRepository } = await import("./localWorld/inMemoryLocalWorldRepository");
  return { ...actual, openIndexedDbLocalWorldRepository: async () => ({
    status: "opened" as const, repository: new InMemoryLocalWorldRepository(),
  }) };
});

vi.mock("./selectedWorld/SelectedWorldContext", async importOriginal => {
  const actual = await importOriginal<typeof import("./selectedWorld/SelectedWorldContext")>();
  return { ...actual, SelectedWorldProvider: (props: { children: React.ReactNode; locationSnapshot: string }) =>
    playShellHarness.active ? <>{props.children}</> : <actual.SelectedWorldProvider {...props} /> };
});

const indexGraph = {
  world_id: "private-app-test-space",
  revision_id: "revision-app-test-1",
  graph_sha256: "sha256:app-test-graph",
  nodes: [
    { id: "entity:lina", name: "Lina", kind: "person" },
    { id: "entity:pike", name: "Pike", kind: "person" },
  ],
  edges: [{ id: "assertion:knows", source_id: "entity:lina", target_id: "entity:pike", predicate: "knows" }],
  storage: "postgres",
  limitations: ["Event typing is not available in this native profile."],
  capabilities: { create: true, connect: true, rename: false, delete: false, object_kinds: ["person", "location"] },
};

vi.mock("./api/liveApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api/liveApi")>();
  return {
    ...actual,
    getSurface: vi.fn(),
    getSurfaceSessionViews: vi.fn(),
    getEvents: vi.fn(),
    getJobs: vi.fn(),
    getPlanView: vi.fn(),
    getGraphIngestRuns: vi.fn(),
    getGoldReviewSessions: vi.fn(),
    getManualReviewBeds: vi.fn(),
    getArtifact: vi.fn(),
    getCapabilities: vi.fn(),
    prepareTiptapMarkdownWrite: vi.fn(),
    commitTiptapMarkdownWrite: vi.fn(),
    listWorkspaceDocuments: vi.fn(),
    getWorkspaceDocument: vi.fn(),
    getWorkspaceDocumentAny: vi.fn(),
    getWorkspaceDocumentSnapshot: vi.fn(),
    getPlayActiveRun: vi.fn(),
    getSourceSessions: vi.fn().mockResolvedValue([]),
    putPlayActiveRun: vi.fn(),
    getCommittedWorkspaceRevision: vi.fn(),
    createWorkspaceDocument: vi.fn(),
    postWorldGraphProjection: vi.fn(),
    listPlayRuns: vi.fn(),
    getPlayRun: vi.fn(),
    getPlayRunReferenceManifest: vi.fn(),
    putPlayRun: vi.fn(),
    putPlayRunReferenceManifest: vi.fn(),
    putPlayRunProgress: vi.fn(),
  };
});

function northGateRunbookRecord() {
  return fixtureWorkspaceDocumentRecord({
    document_id: FIXTURE_DOC_ID,
    title: "North Gate Session Runbook",
    kind: "runbook",
    target_relpath: NORTH_GATE_RUNBOOK_TARGET_RELPATH,
    target_session: 23,
    revision: 1,
  });
}

function fixtureSnapshot(
  overrides: Partial<WorkspaceDocumentSnapshot> = {},
): WorkspaceDocumentSnapshot {
  const record = overrides.record ?? fixtureWorkspaceDocumentRecord();
  return {
    schema_version: "dmb_workspace_document_snapshot_v1",
    record,
    markdown: "",
    content_sha256: "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    file_fingerprint: "absent",
    file_exists: false,
    loaded_revision: record.revision,
    ...overrides,
  };
}

function matchingWorldGraphProjection(
  request: WorldGraphProjectionRequest,
): WorldGraphProjection {
  return {
    schema: "dmb_world_graph_projection_v1",
    snapshot: {
      worldId: request.worldId,
      campaignId: request.campaignId,
      revisionId: "rev-1",
      headRevisionId: "rev-1",
      isHead: true,
      focus: request.focus,
      admissibility: request.admissibility,
      scopeMode: request.scopeMode,
    },
    summary: {
      nodeCount: 0,
      relationshipCount: 0,
      attributeCount: 0,
      evidenceCount: 0,
      sourceArtifactCount: 0,
      projectionTruncated: false,
    },
    nodes: [],
    relationships: [],
    attributes: [],
    evidence: [],
    sourceArtifacts: [],
    diagnostics: [],
  };
}

describe("App inspector integration", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    playShellHarness.active = false;
    window.history.pushState({}, "", "/");
    localStorage.clear();
    indexGraphApiHarness.api.readGraph.mockResolvedValue(indexGraph);
    indexGraphApiHarness.api.prepare.mockResolvedValue({
      status: "prepared", operation_id: "app-test-op", parent_revision_id: indexGraph.revision_id, review: { summary: "Create an object." },
    });
    indexGraphApiHarness.api.confirm.mockResolvedValue({ status: "committed", graph: indexGraph });
    indexGraphApiHarness.api.readOperation.mockResolvedValue({ status: "not_found", operation_id: "app-test-op" });
    vi.mocked(liveApi.getSurface).mockResolvedValue({
      catalog: mockCatalog,
      layout: mockLayout,
      state: mockState,
    });
    vi.mocked(liveApi.getSurfaceSessionViews).mockResolvedValue({
      catalog: mockCatalog,
      layout: mockLayout,
      state: mockState,
      events: [],
      jobs: [],
      plan_view: mockPlanView,
    });
    vi.mocked(liveApi.getEvents).mockResolvedValue({ events: [] });
    vi.mocked(liveApi.getJobs).mockResolvedValue({ jobs: [] });
    vi.mocked(liveApi.getPlanView).mockResolvedValue(mockPlanView);
    vi.mocked(liveApi.getGraphIngestRuns).mockResolvedValue({
      schema_version: "dmb_graph_ingest_run_registry_v1",
      version: "test",
      runs: [],
    });
    vi.mocked(liveApi.getGoldReviewSessions).mockResolvedValue({
      schema_version: "dmb_graph_gold_review_sessions_v1",
      version: "test",
      sessions: [],
    });
    vi.mocked(liveApi.getManualReviewBeds).mockResolvedValue({
      schema_version: "dmb_graph_manual_review_beds_v1",
      version: "test",
      beds: [],
    });
    vi.mocked(liveApi.getArtifact).mockResolvedValue(makeRollTableArtifact());
    vi.mocked(liveApi.getCapabilities).mockResolvedValue(makeCapabilityResponse());
    vi.mocked(liveApi.listWorkspaceDocuments).mockImplementation(async (params) => {
      if (params?.kind === "runbook") {
        return {
          schema_version: "dmb_workspace_document_registry_v1",
          records: [northGateRunbookRecord()],
        };
      }
      return {
        schema_version: "dmb_workspace_document_registry_v1",
        records: [fixtureWorkspaceDocumentRecord()],
      };
    });
    vi.mocked(liveApi.getWorkspaceDocument).mockImplementation(async (documentId) => {
      if (documentId === FIXTURE_DOC_ID) {
        return northGateRunbookRecord();
      }
      return fixtureWorkspaceDocumentRecord({ document_id: documentId });
    });
    vi.mocked(liveApi.getWorkspaceDocumentAny).mockImplementation(async (documentId) => {
      if (documentId === FIXTURE_DOC_ID) return northGateRunbookRecord();
      return fixtureWorkspaceDocumentRecord({ document_id: documentId });
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockImplementation(async (payload) => {
      if (payload.kind === "runbook") {
        return northGateRunbookRecord();
      }
      if (payload.kind === "worldbuilding_source") {
        const documentId = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
        return fixtureWorkspaceDocumentRecord({
          document_id: documentId,
          title: payload.title,
          campaign_id: payload.campaign_id,
          target_session: null,
          kind: "worldbuilding_source",
          target_relpath: `out/workspace/worldbuilding/${documentId}.md`,
          source_domain: "worldbuilding",
          document_class: payload.document_class ?? "lore",
          authority_state: payload.authority_state ?? "draft",
          visibility_state: payload.visibility_state ?? "internal",
        });
      }
      return fixtureWorkspaceDocumentRecord();
    });
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockImplementation(async (documentId) => {
      if (documentId === FIXTURE_DOC_ID) {
        return fixtureSnapshot({ record: northGateRunbookRecord() });
      }
      if (documentId === "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb") {
        return fixtureSnapshot({
          record: fixtureWorkspaceDocumentRecord({
            document_id: documentId,
            title: "Untitled worldbuilding source",
            campaign_id: "longmont-c2",
            target_session: null,
            kind: "worldbuilding_source",
            target_relpath: `out/workspace/worldbuilding/${documentId}.md`,
            source_domain: "worldbuilding",
            document_class: "lore",
            authority_state: "draft",
            visibility_state: "internal",
          }),
          markdown: "",
        });
      }
      return fixtureSnapshot({ record: fixtureWorkspaceDocumentRecord({ document_id: documentId }) });
    });
    vi.mocked(liveApi.listPlayRuns).mockResolvedValue({
      schema_version: "dmb_play_runs_list_v1",
      records: [],
    });
    vi.mocked(liveApi.getPlayActiveRun).mockResolvedValue({
      schema_version: "dmb_play_active_run_v1",
      run_id: null,
      selected_at: null,
    });
    vi.mocked(liveApi.putPlayActiveRun).mockResolvedValue({
      schema_version: "dmb_play_active_run_v1",
      run_id: null,
      selected_at: null,
    });
    vi.mocked(liveApi.getPlayRun).mockRejectedValue(new liveApi.LiveApiError("not found", 404));
    vi.mocked(liveApi.getPlayRunReferenceManifest).mockRejectedValue(
      new liveApi.LiveApiError("not found", 404),
    );
    vi.mocked(liveApi.putPlayRun).mockRejectedValue(new liveApi.LiveApiError("not found", 404));
    vi.mocked(liveApi.putPlayRunReferenceManifest).mockRejectedValue(new liveApi.LiveApiError("not found", 404));
    vi.mocked(liveApi.putPlayRunProgress).mockRejectedValue(new liveApi.LiveApiError("not found", 404));
    vi.mocked(liveApi.getCommittedWorkspaceRevision).mockRejectedValue(
      new liveApi.LiveApiError("not found", 404),
    );
    vi.mocked(liveApi.postWorldGraphProjection).mockImplementation(async (request) =>
      matchingWorldGraphProjection(request),
    );
  });

  it("renders the Buddy graph at /graph with older browser Worlds kept secondary", async () => {
    window.history.pushState({}, "", "/graph");
    render(<App />);

    expect(await screen.findByRole("heading", { name: /buddy graph playground/i })).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Lina, person" })).toBeInTheDocument();
    expect(screen.getByText("Buddy playground · private graph")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Graph tools" }));
    expect(screen.getByRole("button", { name: "Add object" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Connect" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "More graph actions" }));
    expect(screen.getByRole("button", { name: "Export snapshot" })).toBeInTheDocument();
    expect(screen.getByText("Existing browser-only Worlds and notes")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "My World" })).not.toBeInTheDocument();

    await userEvent.setup().click(screen.getByText("Existing browser-only Worlds and notes"));
    expect(await screen.findByRole("heading", { name: "My World" })).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Mara Venn, person" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create World" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Edit World title" })).toBeInTheDocument();
    const navigation = screen.getByRole("navigation", { name: "Command board navigation" });
    expect(within(navigation).getByRole("link", { name: "Adventure" })).toHaveAttribute("href", "/adventure");
    expect(within(navigation).getByRole("link", { name: "Build" })).toHaveAttribute("href", "/build");
    expect(screen.queryByRole("link", { name: /live control/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /live play/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /retrieval/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /tiptap|developer spike/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Graph tools" }));
    expect(within(screen.getByTestId("surface-context-module")).getByRole("button", { name: "Add object" })).toBeInTheDocument();
    await userEvent.setup().type(screen.getByLabelText("Create a World"), "Chrome-owned World");
    await userEvent.setup().click(screen.getByRole("button", { name: "Create World" }));
    expect(await screen.findByRole("heading", { name: "Chrome-owned World" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Graph tools" }));
    expect(within(screen.getByTestId("surface-context-module")).getByRole("button", { name: "Add object" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Projection" })).not.toBeInTheDocument();
    expect(liveApi.getSurface).not.toHaveBeenCalled();
  });

  it("links the landing page to core product surfaces and opens Graph", async () => {
    render(<App />);

    const nav = await screen.findByRole("navigation", { name: "Command board navigation" });
    const links = within(nav).getAllByRole("link");
    expect(await screen.findByRole("heading", { name: "Your world, ready for the table." })).toBeInTheDocument();
    expect(links.map((link) => link.getAttribute("href"))).toEqual([
      "/",
      "/build",
      "/adventure",
      "/graph",
      "/ingest",
      "/combat",
    ]);
    expect(within(nav).queryByRole("link", { name: "Live Control" })).not.toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: "Live play" })).not.toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: "Tiptap Spike" })).not.toBeInTheDocument();
    fireEvent.click(within(nav).getByRole("link", { name: "Graph" }));
    expect(window.location.pathname).toBe("/graph");
    expect(await screen.findByRole("heading", { name: /buddy graph playground/i })).toBeInTheDocument();
  });
  it("opens empty inspector from app chrome control", async () => {
    const user = userEvent.setup();
    window.history.pushState({}, "", "/surface");
    render(<App />);

    await waitFor(() => {
      expect(screen.queryByRole("button", { name: "Tools" })).not.toBeInTheDocument();
    });
    expect(screen.queryByRole("button", { name: "Edit" })).not.toBeInTheDocument();
    expect(liveApi.getSurfaceSessionViews).toHaveBeenCalledTimes(1);
    await user.click(screen.getByRole("button", { name: /inspector/i }));
    expect(await screen.findByText(/Select a timeline ref or record event to inspect/i)).toBeInTheDocument();
  });

  it("renders plan surface from /plan", async () => {
    const worlds = vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [{
        schema_version: "dmb_world_container_record_v1",
        world_id: "eldyrwild",
        name: "Eldyrwild",
        source_root_relpath: "",
        created_at: "2026-01-01T00:00:00Z",
      }],
    });
    const recoveryKey = "dmb:world-plan-local-draft:v2:eldyrwild";
    const recovery = JSON.stringify({
      schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world",
      world_id: "eldyrwild", document_id: null, title: "Unsaved session",
      markdown: "# Recollections\nStill drafting.", revision: null,
    });
    localStorage.setItem(recoveryKey, recovery);
    try {
      window.history.pushState({}, "", "/plan");
      render(<App />);

      expect(await screen.findByRole("heading", { name: "Plan your next session" })).toBeInTheDocument();
      const picker = screen.getByRole("region", { name: "Choose your World" });
      expect(await within(picker).findByRole("link", { name: /Eldyrwild/ })).toHaveAttribute("href", "/adventure?world=eldyrwild");
      expect(screen.queryByTestId("plan-canvas-title")).not.toBeInTheDocument();
      expect(screen.queryByLabelText("Plan canvas")).not.toBeInTheDocument();
      expect(screen.queryByRole("navigation", { name: "Toolbox tools" })).not.toBeInTheDocument();
      expect(liveApi.getPlanView).not.toHaveBeenCalled();
      expect(liveApi.listWorkspaceDocuments).not.toHaveBeenCalled();
      expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
      expect(localStorage.getItem(recoveryKey)).toBe(recovery);
    } finally {
      worlds.mockRestore();
    }
  });

  it("renders the first-use Ingest landing from /ingest", async () => {
    window.history.pushState({}, "", "/ingest");
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Give your World a little more to remember." })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ingest", hidden: true })).toHaveClass("active");
    expect(screen.queryByRole("heading", { name: "Graph Review Workbench" })).not.toBeInTheDocument();
    expect(liveApi.getGraphIngestRuns).not.toHaveBeenCalled();
    expect(liveApi.getGoldReviewSessions).not.toHaveBeenCalled();
  });

  it("E1 bare /build: real App shows empty state and New source without auto-create", async () => {
    window.history.pushState({}, "", "/build");
    render(<App />);

    expect(await screen.findByTestId("build-surface-empty")).toBeInTheDocument();
    expect(screen.getByTestId("build-document-create-open")).toBeInTheDocument();
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    expect(screen.queryByTestId("build-markdown-editor")).not.toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Command board navigation" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Build", hidden: true })).toHaveClass("active");
  });

  it("E1/E5: real App /build route renders composition and native object inspection", async () => {
    const buildDocId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
    const buildRecord = fixtureWorkspaceDocumentRecord({
      document_id: buildDocId,
      world_id: "eldyrwild",
      title: "Faction Notes",
      campaign_id: "longmont-c1",
      target_session: null,
      kind: "worldbuilding_source",
      target_relpath: `out/workspace/worldbuilding/${buildDocId}.md`,
      source_domain: "worldbuilding",
      document_class: "faction",
      authority_state: "draft",
      visibility_state: "internal",
      content_status: "committed",
      revision: 2,
    });
    vi.mocked(liveApi.getWorkspaceDocumentAny).mockResolvedValue(buildRecord);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      fixtureSnapshot({
        record: buildRecord,
        markdown: "# Faction Notes\n",
        content_sha256: "sha-build-e1",
        loaded_revision: 2,
        file_fingerprint: "present",
        file_exists: true,
      }),
    );
    const scope = {managed_world_id:"eldyrwild",native_world_id:"eldyrwild",binding_version:3,revision_id:"native-rev",scope_mode:"world" as const,campaign_id:null};
    const nativeCatalog = {schema:"dmb_native_graph_objects_v1",scope,identity:{space_id:"eldyrwild",revision_id:"native-rev"},
      objects:[{id:"ent:glowkindle",names:[]}],connections:0,completeness:{status:"complete",reason:null}};
    const nativeDetail = {schema:"dmb_native_graph_entity_v1",scope,entity:{found:true,assertions:[],evidence:[],completeness:{status:"complete",reason:null}}};


    const fetchSpy=vi.spyOn(globalThis,'fetch').mockImplementation(async input=>{
      const path=new URL(String(input),window.location.origin).pathname;
      const value=path==='/api/live/world-containers'?{schema_version:'dmb_world_container_registry_v1',records:[{schema_version:'dmb_world_container_record_v1',world_id:'eldyrwild',name:'World',source_root_relpath:'',created_at:'2026-01-01T00:00:00Z'}]}
        :path===`/api/live/workspace-documents/${buildDocId}`?buildRecord
        :path.startsWith(`/api/live/workspace-documents/${buildDocId}/snapshot`)?fixtureSnapshot({record:buildRecord,markdown:'# Faction Notes\n',content_sha256:'sha-build-e1',loaded_revision:2,file_fingerprint:'present',file_exists:true})
        :path==='/api/live/native-graph-inspection/catalog'?nativeCatalog
        :path==='/api/live/native-graph-inspection/read'?nativeDetail
        :path.startsWith('/api/live/world-mechanics/associations')?[]:undefined;
      if(value===undefined)throw new Error(`Unhandled App fixture request: ${path}`);
      return new Response(JSON.stringify(value),{status:200,headers:{'Content-Type':'application/json'}});
    });
    liveApi.setNativeGraphAccessToken("test-only-local-operator-credential-value");
    try {
    window.history.pushState({}, "", `/build?documentId=${buildDocId}&campaign=longmont-c1`);
    render(<App />);

    expect(await screen.findByTestId("build-surface-shell", {}, { timeout: 4000 })).toBeInTheDocument();
    expect(screen.getByTestId("build-markdown-editor")).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Command board navigation" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Build", hidden: true })).toHaveClass("active");

    await waitFor(() => {
      expect(screen.queryByRole("button", { name: "Tools" })).not.toBeInTheDocument();
    });
    expect(screen.queryByRole("button", { name: "Edit" })).not.toBeInTheDocument();
    expect(screen.queryByTestId("surface-edit-host")).not.toBeInTheDocument();
    expect(screen.queryByTestId("surface-tool-host")).not.toBeInTheDocument();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Link existing node" }));
    await waitFor(() => {
      expect(screen.getByTestId("build-reference-search-projection")).toBeInTheDocument();
    });
    await user.type(await screen.findByRole("searchbox",{name:"Find an object"}), "glow");
    expect(fetchSpy.mock.calls.some(([url,options])=>String(url)==='/api/live/native-graph-inspection/catalog'&&JSON.parse(String(options?.body)).view==='objects')).toBe(true);
    await user.click(screen.getByRole("button", { name: "ent:glowkindle", exact:true }));
    expect(await screen.findByRole("article",{name:"Reviewed object details"})).toHaveTextContent("ent:glowkindle");
    expect(fetchSpy.mock.calls.some(([url,options])=>String(url)==='/api/live/native-graph-inspection/read'&&JSON.parse(String(options?.body)).scope.revision_id==='native-rev')).toBe(true);

    await waitFor(() => {
      expect(document.querySelectorAll(".surface-projection-host")).toHaveLength(1);
    });
    expect(screen.queryByTestId("surface-tool-host")).not.toBeInTheDocument();
    expect(screen.queryByTestId("surface-edit-host")).not.toBeInTheDocument();
    } finally { liveApi.setNativeGraphAccessToken(null); fetchSpy.mockRestore(); }
  });

  it("E7: route remount keeps singular Agent chrome without drawers", async () => {
    const buildDocId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
    const buildRecord = fixtureWorkspaceDocumentRecord({
      document_id: buildDocId,
      title: "Faction Notes",
      campaign_id: "longmont-c1",
      target_session: null,
      kind: "worldbuilding_source",
      target_relpath: `out/workspace/worldbuilding/${buildDocId}.md`,
      source_domain: "worldbuilding",
      document_class: "faction",
      authority_state: "draft",
      visibility_state: "internal",
      content_status: "committed",
      revision: 2,
    });
    const planId = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
    const planRecord = {
      schema_version: "dmb_world_owned_plan_record_v2", scope_mode: "world",
      document_id: planId, title: "E7 saved Plan", campaign_id: null, world_id: "eldyrwild",
      target_session: null, kind: "plan", target_relpath: `out/workspace/plan/${planId}.md`,
      status: "active", content_status: "committed", revision: 1,
      created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z",
    } satisfies import("./api/types").WorldOwnedPlanRecordV2;
    const planMarkdown = "# E7 saved Plan\nA quiet gate.\n";
    const planDigest = "b".repeat(64);
    const snapshot = fixtureSnapshot({
        record: buildRecord,
        markdown: "# Faction Notes\n",
        content_sha256: "sha-build-e7",
        loaded_revision: 2,
        file_fingerprint: "present",
        file_exists: true,
      });
    const snapshotRead = vi.mocked(liveApi.getWorkspaceDocumentSnapshot);
    const priorSnapshot = snapshotRead.getMockImplementation();
    snapshotRead.mockResolvedValue(snapshot);
    const priorDocument = vi.mocked(liveApi.getWorkspaceDocumentAny).getMockImplementation();
    const page = vi.spyOn(liveApi, "getCommittedPageSnapshot").mockResolvedValue(snapshot);
    const worlds = vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [{ schema_version: "dmb_world_container_record_v1", world_id: "eldyrwild",
        name: "Eldyrwild", source_root_relpath: "", created_at: "2026-01-01T00:00:00Z" }],
    });
    vi.mocked(liveApi.getWorkspaceDocumentAny).mockImplementation(async (id) => {
      if (id === planId) return planRecord;
      if (id === buildDocId) return buildRecord;
      throw new Error(`Unexpected E7 document: ${id}`);
    });
    const inventory = vi.spyOn(liveApi, "listWorkspacePageInventory").mockResolvedValue({
      schema_version: "dmb_workspace_document_registry_v1", records: [buildRecord],
      campaign_tags: null, next_before_updated_at: null, next_before_document_id: null,
    });
    const context = vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue({
      schema_version: "dmb_managed_world_plan_context_v2", scope_mode: "world",
      world_id: "eldyrwild", campaign_id: null, session: null, authoritative: false,
      generated_at: "2026-01-01T00:00:00Z", derived_from: ["managed_world_container"], timeline: [],
    });
    const plans = vi.spyOn(liveApi, "listWorldOwnedPlans").mockResolvedValue({
      schema_version: "dmb_workspace_document_registry_v2", scope_mode: "world",
      world_id: "eldyrwild", records: [planRecord],
    });
    const planSnapshot = vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockResolvedValue({
      schema_version: "dmb_workspace_document_snapshot_v2", record: planRecord,
      markdown: planMarkdown, content_sha256: planDigest, file_fingerprint: "present",
      file_exists: true, loaded_revision: 1,
    });
    const committed = vi.spyOn(liveApi, "getWorldOwnedPlanCommittedRevision").mockResolvedValue({
      schema_version: "dmb_workspace_committed_revision_v2", scope_mode: "world",
      world_id: "eldyrwild", campaign_id: null, document_id: planId, kind: "plan",
      title: planRecord.title, status: "active", object_revision: 1,
      work_revision_id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc", revision_n: 1,
      markdown: planMarkdown, content_sha256: planDigest, has_divergent_working_copy: false,
      target_relpath: planRecord.target_relpath,
    });
    const history = vi.spyOn(liveApi, "getWorldAgentConversationHistory").mockResolvedValue({
      schema: "dmb_agent_conversation_history_v1", world_id: "eldyrwild",
      conversation_state: "absent", conversation_id: null, active_conversation_id: null,
      pointer_revision: 0, turns: [], next_before_sequence: null,
    });
    try {

    window.history.pushState({}, "", `/build?documentId=${buildDocId}&campaign=longmont-c1`);
    const { unmount: unmountBuild } = render(<App />);

    expect(await screen.findByTestId("build-surface-shell")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByTestId("surface-tool-host")).not.toBeInTheDocument();
      expect(screen.queryByTestId("surface-edit-host")).not.toBeInTheDocument();
      expect(document.querySelectorAll('[data-testid="agent-interaction-chrome"]')).toHaveLength(0);
    });

    expect(snapshotRead).toHaveBeenCalledWith(buildDocId);
    expect(page).not.toHaveBeenCalled();
    expect(screen.getByTestId("build-markdown-editor")).toHaveTextContent("Faction Notes");
    unmountBuild();
    expect(document.querySelectorAll('[data-testid="surface-tool-host"], [data-testid="surface-edit-host"], [data-testid="agent-interaction-chrome"], .plan-conversation-dock')).toHaveLength(0);

    window.history.pushState({}, "", `/plan?world=eldyrwild&documentId=${planId}`);
    const { unmount: unmountPlan } = render(<App />);

    await waitFor(() => {
      const editor = screen.getByLabelText("Markdown plan");
      expect(editor).toBeInTheDocument();
      expect(editor).toHaveTextContent("A quiet gate.");
    });
    expect(planSnapshot).toHaveBeenCalledWith(planId);
    expect(context).toHaveBeenCalledWith("eldyrwild");
    expect(plans).toHaveBeenCalledWith("eldyrwild");
    await userEvent.setup().click(await screen.findByRole("button", { name: "Open", exact: true }));
    expect(await screen.findByPlaceholderText("Ask Buddy, or tell it what to change…")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByTestId("surface-tool-host")).not.toBeInTheDocument();
      expect(document.querySelectorAll(".plan-conversation-dock")).toHaveLength(1);
      expect(document.querySelectorAll('[data-testid="agent-interaction-chrome"]')).toHaveLength(0);
      expect(screen.getAllByPlaceholderText("Ask Buddy, or tell it what to change…")).toHaveLength(1);
      expect(screen.queryByTestId("surface-edit-host")).not.toBeInTheDocument();
    });

    await waitFor(() => expect(committed).toHaveBeenCalledWith(planId));
    unmountPlan();
    expect(document.querySelectorAll('[data-testid="surface-tool-host"], [data-testid="surface-edit-host"], [data-testid="agent-interaction-chrome"], .plan-conversation-dock')).toHaveLength(0);

    window.history.pushState({}, "", `/build?documentId=${buildDocId}&campaign=longmont-c1`);
    render(<App />);

    expect(await screen.findByTestId("build-surface-shell")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByTestId("surface-tool-host")).not.toBeInTheDocument();
      expect(screen.queryByTestId("surface-edit-host")).not.toBeInTheDocument();
      expect(document.querySelectorAll('[data-testid="agent-interaction-chrome"]')).toHaveLength(0);
    });
    expect(screen.getByTestId("build-markdown-editor")).toHaveTextContent("Faction Notes");
    expect(snapshotRead).toHaveBeenCalledTimes(2);
    expect(page).not.toHaveBeenCalled();
    } finally {
      history.mockRestore(); committed.mockRestore(); planSnapshot.mockRestore();
      plans.mockRestore(); context.mockRestore(); inventory.mockRestore();
      worlds.mockRestore(); page.mockRestore();
      snapshotRead.mockReset();
      if (priorSnapshot) snapshotRead.mockImplementation(priorSnapshot);
      const documentRead = vi.mocked(liveApi.getWorkspaceDocumentAny);
      documentRead.mockReset();
      if (priorDocument) documentRead.mockImplementation(priorDocument);
    }
  });

  describe("current Play shell", () => {
  // World route admission has its own real-provider suite. This shell cohort keeps
  // the campaign API scope fixed while exercising App routing and current-v2 cards.
  beforeEach(() => { playShellHarness.active = true; });

  function nativeReadyCalls() {
    return vi.mocked(liveApi.getPlayRun).mock.calls.filter(([, options]) => options?.ensureNativeReady === true);
  }
  const PLAY_RUN_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
  const PLAY_ARTIFACT_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
  const PLAY_SHA = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";
  const PLAY_MARKDOWN = [
    "<!-- dmb-playable-element:v2 kind=beat id=beat:approach -->",
    "## Approach", "",
    "<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->",
    "### Gate", "", "Approach body.",
    "",
  ].join("\n");
  const PLAY_SHA_R4 = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
  const PLAY_MARKDOWN_R4 = [
    "<!-- dmb-playable-element:v2 kind=beat id=beat:approach -->",
    "## Approach", "",
    "<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->",
    "### Gate", "",
    "R4 replacement beat that must not mix with R3 Approach body.",
    "",
  ].join("\n");

  const PLAY_V2_MARKDOWN = [
    "<!-- dmb-playable-element:v2 kind=beat id=beat:one beat_kind=spine -->",
    "## Beat 1",
    "",
    "<!-- dmb-playable-element:v2 kind=scene id=scene:a -->",
    "### Scene A",
    "",
    "Scene A unique body.",
    "",
    "<!-- dmb-playable-element:v2 kind=beat id=beat:two beat_kind=optional -->",
    "## Beat 2",
    "",
  ].join("\n");

  function v2Manifest() {
    return {
      schema_version: "dmb_play_run_reference_manifest_v2" as const,
      run_id: PLAY_RUN_ID,
      playable_artifact_id: PLAY_ARTIFACT_ID,
      playable_revision: 3,
      playable_content_sha256: PLAY_SHA,
      sealed_at: "2026-08-17T00:00:00Z",
      beats: [
        { beat_id: "beat:one", beat_kind: "spine" as const },
        { beat_id: "beat:two", beat_kind: "optional" as const },
      ],
      scenes: [{ scene_id: "scene:a", beat_id: "beat:one" }],
      choices: [],
      options: [],
      edges: [],
    };
  }

  function mockV2PlayRun(
    progress: {
      current_beat_id: string | null;
      current_scene_id: string | null;
    } = { current_beat_id: null, current_scene_id: null },
  ) {
    const record = {
      ...playRunRecord(),
      progress: {
        ...playRunRecord().progress,
        current_beat_id: progress.current_beat_id,
        current_scene_id: progress.current_scene_id,
      },
    };
    vi.mocked(liveApi.getPlayRun).mockResolvedValue(record);
    vi.mocked(liveApi.getPlayRunReferenceManifest).mockResolvedValue(v2Manifest());
    vi.mocked(liveApi.getCommittedWorkspaceRevision).mockResolvedValue(
      playCommittedRevision({ markdown: PLAY_V2_MARKDOWN }),
    );
    return record;
  }

  function playCommittedRevision(
    overrides: Partial<WorkspaceCommittedRevision> = {},
  ): WorkspaceCommittedRevision {
    return {
      schema_version: "dmb_workspace_committed_revision_v1",
      document_id: PLAY_ARTIFACT_ID,
      kind: "runbook",
      campaign_id: "longmont-c2",
      title: "North Gate Runbook",
      status: "active",
      object_revision: 3,
      work_revision_id: "11111111-1111-4111-8111-111111111111",
      revision_n: 3,
      markdown: PLAY_MARKDOWN,
      content_sha256: PLAY_SHA,
      has_divergent_working_copy: false,
      target_relpath: `out/workspace/runbooks/${PLAY_ARTIFACT_ID}.md`,
      ...overrides,
    };
  }

  function playRunRecord() {
    return {
      schema_version: "dmb_play_run_record_v1" as const,
      run_id: PLAY_RUN_ID,
      campaign_id: "longmont-c2",
      playable_artifact_id: PLAY_ARTIFACT_ID,
      playable_revision: 3,
      playable_content_sha256: PLAY_SHA,
      run_revision: 4,
      created_at: "2026-08-17T00:00:00Z",
      updated_at: "2026-08-17T00:00:00Z",
      progress: {
        current_scene_id: "scene:gate",
        current_beat_id: "beat:approach",
        resolved_beat_ids: [] as string[],
        selections: {} as Record<string, string>,
        notes_by_element_id: {} as Record<string, string>,
      },
    };
  }

  function mockReadyPlayRun() {
    const record = playRunRecord();
    vi.mocked(liveApi.getPlayRun).mockResolvedValue(record);
    vi.mocked(liveApi.getPlayRunReferenceManifest).mockResolvedValue({
      schema_version: "dmb_play_run_reference_manifest_v2",
      run_id: PLAY_RUN_ID,
      playable_artifact_id: PLAY_ARTIFACT_ID,
      playable_revision: 3,
      playable_content_sha256: PLAY_SHA,
      sealed_at: "2026-08-17T00:00:00Z",
      beats: [{ beat_id: "beat:approach" }],
      scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }],
      choices: [], options: [], edges: [],
    });
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      fixtureSnapshot({
        record: fixtureWorkspaceDocumentRecord({
          document_id: PLAY_ARTIFACT_ID,
          title: "North Gate Runbook",
          kind: "runbook",
          revision: 3,
          content_status: "committed",
        }),
        markdown: PLAY_MARKDOWN,
        content_sha256: PLAY_SHA,
        loaded_revision: 3,
        file_exists: true,
        file_fingerprint: "present",
      }),
    );
    vi.mocked(liveApi.getCommittedWorkspaceRevision).mockResolvedValue(playCommittedRevision());
    return record;
  }

  it("rejects old card grammar in the real App without publishing or writing session authority", async () => {
    mockReadyPlayRun();
    vi.mocked(liveApi.getCommittedWorkspaceRevision).mockResolvedValue(playCommittedRevision({
      markdown: "<!-- dmb-playable-element:v1 kind=scene id=scene:gate -->\n## Gate\nOld card source.\n",
    }));
    vi.mocked(liveApi.getPlayRunReferenceManifest).mockResolvedValue({
      schema_version: "dmb_play_run_reference_manifest_v1", run_id: PLAY_RUN_ID,
      playable_artifact_id: PLAY_ARTIFACT_ID, playable_revision: 3, playable_content_sha256: PLAY_SHA,
      sealed_at: "2026-08-17T00:00:00Z", elements: [{kind:"scene",element_id:"scene:gate"}],
    });
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);
    const blocked = await screen.findByTestId("play-status-unsupported_playable");
    expect(blocked).toHaveTextContent("Play requires v2 markers");
    expect(blocked).toHaveAttribute("data-play-campaign-id", "");
    expect(blocked).toHaveAttribute("data-play-document-id", "");
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
    expect(liveApi.putPlayActiveRun).not.toHaveBeenCalled();
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
    expect(liveApi.putPlayRun).not.toHaveBeenCalled();
    expect(liveApi.putPlayRunReferenceManifest).not.toHaveBeenCalled();
  });

  it("mounts /play through shared AppChrome without auto-selecting a Run", async () => {
    vi.mocked(liveApi.listPlayRuns).mockResolvedValue({
      schema_version: "dmb_play_runs_list_v1",
      records: [playRunRecord()],
    });
    window.history.pushState({}, "", "/play");
    render(<App />);

    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Adventure", hidden: true })).toHaveClass("active");
    expect(screen.getByRole("navigation", { name: "Command board navigation" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Bring your next session to life" })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Campaign run" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Bring your next session to life" })).toBeInTheDocument();
    expect(liveApi.getPlayActiveRun).toHaveBeenCalledTimes(1);
    expect(liveApi.getSourceSessions).not.toHaveBeenCalled();
    expect(liveApi.getPlayRun).not.toHaveBeenCalled();
    expect(liveApi.putPlayRun).not.toHaveBeenCalled();
    expect(liveApi.putPlayActiveRun).not.toHaveBeenCalled();
    expect(screen.queryByTestId("play-start-run-submit")).not.toBeInTheDocument();
    expect(await screen.findByRole("link", { name: /Resume session/ })).toHaveAttribute(
      "href",
      `/adventure?run=${PLAY_RUN_ID}&mode=run`,
    );
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
    expect(screen.queryByText(/ofConks/i)).not.toBeInTheDocument();
  });

  it("explicit chooser prefers an older active Run without opening it", async () => {
    const active = playRunRecord();
    vi.mocked(liveApi.getPlayActiveRun).mockResolvedValue({
      schema_version: "dmb_play_active_run_v1", run_id: active.run_id, selected_at: active.updated_at,
    });
    vi.mocked(liveApi.listPlayRuns).mockResolvedValue({
      schema_version: "dmb_play_runs_list_v1",
      records: [
        { ...active, run_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", updated_at: "2026-08-18T00:00:00Z" },
        active,
      ],
    });
    window.history.pushState({}, "", "/adventure?mode=run&choose=1");
    render(<App />);

    expect(await screen.findByTestId(`play-session-${active.run_id}`)).toBeVisible();
    expect(liveApi.getPlayActiveRun).toHaveBeenCalledTimes(1);
    expect(liveApi.getPlayRun).not.toHaveBeenCalled();
    expect(liveApi.putPlayActiveRun).not.toHaveBeenCalled();
  });

  it("resumes the exact active Run from bare /play without opening the chooser or creating a Run", async () => {
    mockReadyPlayRun();
    vi.mocked(liveApi.getPlayActiveRun).mockResolvedValue({
      schema_version: "dmb_play_active_run_v1",
      run_id: PLAY_RUN_ID,
      selected_at: "2026-08-17T00:00:00Z",
    });
    window.history.pushState({}, "", "/play");
    render(<App />);

    expect(await screen.findByTestId("play-current-moment-cockpit")).toBeInTheDocument();
    expect(window.location.pathname).toBe("/adventure");
    expect(new URLSearchParams(window.location.search).get("run")).toBe(PLAY_RUN_ID);
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(PLAY_RUN_ID, { ensureNativeReady: true });
    expect(liveApi.listPlayRuns).not.toHaveBeenCalled();
    expect(liveApi.putPlayRun).not.toHaveBeenCalled();
    await waitFor(() => expect(liveApi.putPlayActiveRun).toHaveBeenCalledWith(PLAY_RUN_ID));
    expect(liveApi.putPlayActiveRun).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId("play-run-chooser")).not.toBeInTheDocument();
  });

  it("falls back to the chooser with a warning when active selection cannot be read", async () => {
    vi.mocked(liveApi.getPlayActiveRun).mockRejectedValue(
      new liveApi.LiveApiError("active selection unavailable", 503),
    );
    vi.mocked(liveApi.listPlayRuns).mockResolvedValue({
      schema_version: "dmb_play_runs_list_v1",
      records: [playRunRecord()],
    });
    window.history.pushState({}, "", "/play");
    render(<App />);

    expect(await screen.findByTestId("play-active-run-warning")).toHaveTextContent(
      /Resume state is unavailable/i,
    );
    expect(screen.getByTestId("play-run-chooser")).toBeInTheDocument();
    expect(liveApi.getPlayRun).not.toHaveBeenCalled();
    expect(liveApi.putPlayRun).not.toHaveBeenCalled();
    expect(liveApi.putPlayActiveRun).not.toHaveBeenCalled();
    expect(await screen.findByRole("link", { name: /Resume session/ })).toHaveAttribute(
      "href",
      `/adventure?run=${PLAY_RUN_ID}&mode=run`,
    );
  });

  it("shows a development Play setup hint when application state is unavailable", async () => {
    const unavailable = new liveApi.LiveApiError(
      "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL is not set; DungeonBuddy application state is unavailable",
      503,
    );
    vi.mocked(liveApi.getPlayActiveRun).mockRejectedValue(unavailable);
    vi.mocked(liveApi.listPlayRuns).mockRejectedValue(unavailable);
    vi.mocked(liveApi.listWorkspaceDocuments).mockRejectedValue(unavailable);
    window.history.pushState({}, "", "/play");
    render(<App />);

    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(await screen.findByTestId("play-active-run-warning")).toHaveTextContent(
      /Resume state is unavailable/i,
    );
    expect(screen.getByTestId("play-local-setup-hint")).toHaveTextContent("Local Play setup is incomplete");
    await waitFor(() => {
      expect(screen.getByTestId("play-run-chooser")).toHaveTextContent(
        /DungeonBuddy application state is unavailable/i,
      );
    });
    expect(screen.queryByText(/Run recovery is pending/i)).not.toBeInTheDocument();
    expect(liveApi.getPlayRun).not.toHaveBeenCalled();
    expect(liveApi.putPlayRun).not.toHaveBeenCalled();
    expect(screen.queryByTestId("play-current-moment-cockpit")).not.toBeInTheDocument();
  });

  it("does not show a Play setup hint when application state is available", async () => {
    vi.mocked(liveApi.listPlayRuns).mockResolvedValue({
      schema_version: "dmb_play_runs_list_v1",
      records: [playRunRecord()],
    });
    window.history.pushState({}, "", "/play");
    render(<App />);

    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: /Resume session/ })).toBeInTheDocument();
    expect(screen.queryByTestId("play-local-setup-hint")).not.toBeInTheDocument();
    expect(screen.queryByText(/Local Play setup is incomplete/i)).not.toBeInTheDocument();
  });

  it("keeps existing Runs openable when Start Run discovery fails", async () => {
    vi.mocked(liveApi.listPlayRuns).mockResolvedValue({
      schema_version: "dmb_play_runs_list_v1",
      records: [playRunRecord()],
    });
    vi.mocked(liveApi.listWorkspaceDocuments).mockRejectedValue(
      new liveApi.LiveApiError("workspace documents unavailable", 503),
    );
    window.history.pushState({}, "", "/play");
    render(<App />);

    expect(await screen.findByRole("link", { name: /Resume session/ })).toHaveAttribute(
      "href",
      `/adventure?run=${PLAY_RUN_ID}&mode=run`,
    );
    expect(screen.getByRole("heading", {name:"Bring your next session to life"})).toBeInTheDocument();
    expect(screen.getByRole("link", {name:/Resume session/})).toBeInTheDocument();
    expect(liveApi.putPlayRun).not.toHaveBeenCalled();
  });

  it("keeps the active Run open without showing a Load control", async () => {
    mockReadyPlayRun();
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-current-moment-cockpit")).toBeInTheDocument();
    await waitFor(() => expect(liveApi.putPlayActiveRun).toHaveBeenCalledWith(PLAY_RUN_ID));
    expect(screen.queryByTestId("play-load-run")).not.toBeInTheDocument();
    expect(liveApi.putPlayRun).not.toHaveBeenCalled();
  });

  it("keeps a READY Run usable when the active-selection write fails", async () => {
    mockReadyPlayRun();
    vi.mocked(liveApi.putPlayActiveRun).mockRejectedValue(
      new liveApi.LiveApiError("active selection unavailable", 503),
    );
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-current-moment-cockpit")).toBeInTheDocument();
    expect(await screen.findByTestId("play-active-run-save-warning")).toHaveTextContent(
      /Run is open, but Resume state could not be saved/i,
    );
    expect(screen.getByTestId("play-surface-ready")).toBeInTheDocument();
    expect(liveApi.putPlayActiveRun).toHaveBeenCalledTimes(1);
  });

  it("serializes delayed active writes so a newer READY Run remains selected", async () => {
    const otherRunId = "cccccccc-cccc-4ccc-8ccc-cccccccccccc";
    const firstRun = playRunRecord();
    const secondRun = { ...firstRun, run_id: otherRunId };
    const activeState = (runId: string) => ({
      schema_version: "dmb_play_active_run_v1" as const,
      run_id: runId,
      selected_at: "2026-08-17T00:00:00Z",
    });
    const manifestFor = (run: typeof firstRun) => ({
      schema_version: "dmb_play_run_reference_manifest_v2" as const,
      run_id: run.run_id,
      playable_artifact_id: run.playable_artifact_id,
      playable_revision: run.playable_revision,
      playable_content_sha256: run.playable_content_sha256,
      sealed_at: "2026-08-17T00:00:00Z",
      beats: [{ beat_id: "beat:approach" }],
      scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }],
      choices: [], options: [], edges: [],
    });
    let releaseFirst: (value: ReturnType<typeof activeState>) => void = () => undefined;
    const delayedFirst = new Promise<ReturnType<typeof activeState>>((resolve) => {
      releaseFirst = resolve;
    });

    vi.mocked(liveApi.getPlayRun).mockImplementation(async (runId) => (
      runId === PLAY_RUN_ID ? firstRun : secondRun
    ));
    vi.mocked(liveApi.getPlayRunReferenceManifest).mockImplementation(async (runId) => (
      manifestFor(runId === PLAY_RUN_ID ? firstRun : secondRun)
    ));
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      fixtureSnapshot({
        record: fixtureWorkspaceDocumentRecord({
          document_id: PLAY_ARTIFACT_ID,
          title: "North Gate Runbook",
          kind: "runbook",
          revision: 3,
          content_status: "committed",
        }),
        markdown: PLAY_MARKDOWN,
        content_sha256: PLAY_SHA,
        loaded_revision: 3,
        file_exists: true,
        file_fingerprint: "present",
      }),
    );
    vi.mocked(liveApi.getCommittedWorkspaceRevision).mockResolvedValue(playCommittedRevision());
    vi.mocked(liveApi.putPlayActiveRun).mockImplementation(async (runId) => (
      runId === PLAY_RUN_ID ? delayedFirst : activeState(runId)
    ));

    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);
    expect(await screen.findByTestId("play-current-moment-cockpit")).toHaveAttribute("data-play-run-id", PLAY_RUN_ID);
    await waitFor(() => expect(liveApi.putPlayActiveRun).toHaveBeenCalledWith(PLAY_RUN_ID));

    window.history.pushState({}, "", `/play?run=${otherRunId}`);
    window.dispatchEvent(new PopStateEvent("popstate"));
    await waitFor(() => expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-play-run-id", otherRunId));
    expect(liveApi.putPlayActiveRun).toHaveBeenCalledTimes(1);

    releaseFirst(activeState(PLAY_RUN_ID));
    await waitFor(() => expect(liveApi.putPlayActiveRun).toHaveBeenCalledWith(otherRunId));
    expect(liveApi.putPlayActiveRun.mock.calls.map(([runId]) => runId)).toEqual([
      PLAY_RUN_ID,
      otherRunId,
    ]);
    expect(liveApi.putPlayRun).not.toHaveBeenCalled();
  });

  it("requires a World before offering session creation from the root chooser", async () => {
    window.history.pushState({}, "", "/play?choose=1");
    render(<App />);
    expect(await screen.findByTestId("play-run-chooser")).toBeInTheDocument();
    expect(screen.queryByTestId("play-start-run-submit")).not.toBeInTheDocument();
    expect(screen.queryByTestId("play-current-moment-cockpit")).not.toBeInTheDocument();
    expect(liveApi.putPlayRun).not.toHaveBeenCalled();
    expect(liveApi.putPlayRunReferenceManifest).not.toHaveBeenCalled();
    expect(liveApi.putPlayActiveRun).not.toHaveBeenCalled();
  });

  it.each([`/play?run=${PLAY_RUN_ID}`, `/adventure?mode=run&run=${PLAY_RUN_ID}`])("loads only the exact Run UUID from %s", async href => {
    mockReadyPlayRun();
    window.history.pushState({}, "", href);
    render(<App />);

    expect(await screen.findByTestId("play-current-moment-cockpit")).toBeInTheDocument();
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(PLAY_RUN_ID, { ensureNativeReady: true });
    expect(nativeReadyCalls()).toHaveLength(1);
    expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-play-run-id", PLAY_RUN_ID);
    expect(screen.getByRole("heading", { name: "Gate", exact: true })).toBeInTheDocument();
    expect(screen.getByTestId("play-surface-ready")).toHaveAttribute("data-play-campaign-id", "longmont-c2");
    expect(screen.getByTestId("play-surface-ready")).toHaveAttribute("data-play-document-id", PLAY_ARTIFACT_ID);
    expect(screen.queryByTestId("play-run-chooser")).not.toBeInTheDocument();
    expect(document.querySelectorAll(".surface-projection-host").length).toBeLessThanOrEqual(1);
    expect(screen.queryByText(/ofConks/i)).not.toBeInTheDocument();
  });

  it("does not auto-select another Run for a malformed run query", async () => {
    vi.mocked(liveApi.listPlayRuns).mockResolvedValue({
      schema_version: "dmb_play_runs_list_v1",
      records: [playRunRecord()],
    });
    window.history.pushState({}, "", "/play?run=not-a-uuid");
    render(<App />);

    expect(await screen.findByTestId("play-status-miss")).toBeInTheDocument();
    expect(liveApi.getPlayRun).not.toHaveBeenCalled();
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
  });

  it("blocks recovery-pending Runs before presenting mutation controls", async () => {
    vi.mocked(liveApi.getPlayRun).mockRejectedValue(
      new liveApi.LiveApiError("Play Run rebase recovery is pending", 503),
    );
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-status-recovery_pending")).toBeInTheDocument();
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Make .+ current$/ })).not.toBeInTheDocument();
  });

  it("blocks a newer committed Runbook without overlaying Runtime", async () => {
    mockReadyPlayRun();
    vi.mocked(liveApi.getCommittedWorkspaceRevision).mockResolvedValue(
      playCommittedRevision({
        object_revision: 4,
        revision_n: 4,
        markdown: `${PLAY_MARKDOWN}\nNewer prose that must not render.\n`,
      }),
    );
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-status-integrity_failure")).toBeInTheDocument();
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
    expect(screen.queryByText(/Newer prose that must not render/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Make .+ current$/ })).not.toBeInTheDocument();
    expect(screen.getByTestId("play-status-integrity_failure")).toHaveAttribute("data-play-campaign-id", "");
    expect(screen.getByTestId("play-status-integrity_failure")).toHaveAttribute("data-play-document-id", "");
  });

  it("does not publish unadmitted campaign or document authority after integrity failure", async () => {
    mockReadyPlayRun();
    vi.mocked(liveApi.getPlayRunReferenceManifest).mockResolvedValue({
      schema_version: "dmb_play_run_reference_manifest_v2",
      run_id: PLAY_RUN_ID,
      playable_artifact_id: PLAY_ARTIFACT_ID,
      playable_revision: 99,
      playable_content_sha256: PLAY_SHA,
      sealed_at: "2026-08-17T00:00:00Z",
      beats: [{ beat_id: "beat:approach" }],
      scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }],
      choices: [], options: [], edges: [],
    });
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-status-integrity_failure")).toBeInTheDocument();
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
    expect(screen.getByTestId("play-status-integrity_failure")).toHaveAttribute("data-play-campaign-id", "");
    expect(screen.getByTestId("play-status-integrity_failure")).toHaveAttribute("data-play-document-id", "");
  });

  it("discards a stale exact-Run load after the route changes", async () => {
    const otherRunId = "cccccccc-cccc-4ccc-8ccc-cccccccccccc";
    let resolveFirst: (value: ReturnType<typeof playRunRecord>) => void = () => undefined;
    const firstLoad = new Promise<ReturnType<typeof playRunRecord>>((resolve) => {
      resolveFirst = resolve;
    });
    vi.mocked(liveApi.getPlayRun).mockImplementation(async (runId) => {
      if (runId === PLAY_RUN_ID) return firstLoad;
      return { ...playRunRecord(), run_id: otherRunId };
    });
    vi.mocked(liveApi.getPlayRunReferenceManifest).mockImplementation(async (runId) => ({
      schema_version: "dmb_play_run_reference_manifest_v2",
      run_id: runId,
      playable_artifact_id: PLAY_ARTIFACT_ID,
      playable_revision: 3,
      playable_content_sha256: PLAY_SHA,
      sealed_at: "2026-08-17T00:00:00Z",
      beats: [{ beat_id: "beat:approach" }],
      scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }],
      choices: [], options: [], edges: [],
    }));
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(
      fixtureSnapshot({
        record: fixtureWorkspaceDocumentRecord({
          document_id: PLAY_ARTIFACT_ID,
          title: "North Gate Runbook",
          kind: "runbook",
          revision: 3,
          content_status: "committed",
        }),
        markdown: PLAY_MARKDOWN,
        content_sha256: PLAY_SHA,
        loaded_revision: 3,
        file_exists: true,
        file_fingerprint: "present",
      }),
    );
    vi.mocked(liveApi.getCommittedWorkspaceRevision).mockResolvedValue(playCommittedRevision());

    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);
    expect(await screen.findByText(/Loading exact Run/i)).toBeInTheDocument();

    window.history.pushState({}, "", `/play?run=${otherRunId}`);
    window.dispatchEvent(new PopStateEvent("popstate"));

    await waitFor(() => expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-play-run-id", otherRunId));
    resolveFirst(playRunRecord());
    await waitFor(() => {
      expect(screen.getByTestId("play-current-moment-cockpit")).not.toHaveAttribute("data-play-run-id", PLAY_RUN_ID);
    });
    expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-play-run-id", otherRunId);
  });

  it("does not keep R3 authored content READY after a concurrent rebase 409 reconciliation", async () => {
    const user = userEvent.setup();
    mockReadyPlayRun();
    const r3Run = { ...playRunRecord(), progress: { ...playRunRecord().progress, current_scene_id: null } };
    const r4Run = {
      ...playRunRecord(),
      playable_revision: 4,
      playable_content_sha256: PLAY_SHA_R4,
      run_revision: 20,
      progress: {
        ...playRunRecord().progress,
        current_scene_id: "scene:gate",
        current_beat_id: "beat:approach",
      },
    };
    let boundRevision = 3;
    vi.mocked(liveApi.putPlayRunProgress).mockImplementation(async () => {
      boundRevision = 4;
      throw new liveApi.LiveApiError("CAS conflict", 409);
    });
    vi.mocked(liveApi.getPlayRun).mockImplementation(async () => (boundRevision === 3 ? r3Run : r4Run));
    vi.mocked(liveApi.getPlayRunReferenceManifest).mockImplementation(async () => ({
      schema_version: "dmb_play_run_reference_manifest_v2",
      run_id: PLAY_RUN_ID,
      playable_artifact_id: PLAY_ARTIFACT_ID,
      playable_revision: boundRevision,
      playable_content_sha256: boundRevision === 3 ? PLAY_SHA : PLAY_SHA_R4,
      sealed_at: "2026-08-17T00:00:00Z",
      beats: [{ beat_id: "beat:approach" }],
      scenes: [{ scene_id: "scene:gate", beat_id: "beat:approach" }],
      choices: [], options: [], edges: [],
    }));
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockImplementation(async () =>
      fixtureSnapshot({
        record: fixtureWorkspaceDocumentRecord({
          document_id: PLAY_ARTIFACT_ID,
          title: "North Gate Runbook",
          kind: "runbook",
          revision: boundRevision,
          content_status: "committed",
        }),
        markdown: boundRevision === 3 ? PLAY_MARKDOWN : PLAY_MARKDOWN_R4,
        content_sha256: boundRevision === 3 ? PLAY_SHA : PLAY_SHA_R4,
        loaded_revision: boundRevision,
        file_exists: true,
        file_fingerprint: "present",
      }),
    );
    vi.mocked(liveApi.getCommittedWorkspaceRevision).mockImplementation(async () =>
      playCommittedRevision({
        object_revision: boundRevision,
        revision_n: boundRevision,
        markdown: boundRevision === 3 ? PLAY_MARKDOWN : PLAY_MARKDOWN_R4,
        content_sha256: boundRevision === 3 ? PLAY_SHA : PLAY_SHA_R4,
      }),
    );

    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-current-moment-cockpit")).toBeInTheDocument();
    await user.click(screen.getByRole("button", {name:"Show scene: Gate", exact:true}));
    expect(screen.getByTestId("play-workspace-inspect")).toHaveTextContent("Approach body.");
    expect(screen.queryByText(/R4 replacement beat/i)).not.toBeInTheDocument();

    await user.click(screen.getByTestId("play-make-current"));

    await waitFor(() => {
      expect(screen.getByTestId("play-workspace-inspect")).toHaveTextContent("R4 replacement beat that must not mix with R3 Approach body.");
    });
    expect(screen.queryByTestId("play-cas-conflict")).not.toBeInTheDocument();
    expect(await screen.findByTestId("play-current-moment-cockpit")).toBeInTheDocument();
    expect(screen.getByTestId("play-workspace-inspect")).toHaveTextContent("R4 replacement beat that must not mix with R3 Approach body.");
    expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-current-scene-id", "scene:gate");
  });

  it("loads a v2 Run through native-ready GET and does not PUT seed progress", async () => {
    const seeded = mockV2PlayRun({ current_beat_id: "beat:one", current_scene_id: null });
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-current-moment-cockpit")).toBeInTheDocument();
    expect(screen.queryByText("v2 Run READY")).not.toBeInTheDocument();
    expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-current-beat-id", "beat:one");
    expect(screen.getByTestId("play-current-scene")).toHaveTextContent("No Scene is current");
    expect(screen.getByTestId("play-surface-ready")).toHaveAttribute("data-play-grammar", "v2");
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(PLAY_RUN_ID, { ensureNativeReady: true });
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
    expect(seeded.progress.current_beat_id).toBe("beat:one");
  });

  it("does not reseed a v2 Run that already has a durable current Beat", async () => {
    mockV2PlayRun({ current_beat_id: "beat:two", current_scene_id: null });
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-current-moment-cockpit")).toBeInTheDocument();
    expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-current-beat-id", "beat:two");
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(PLAY_RUN_ID, { ensureNativeReady: true });
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
    expect(screen.getByTestId("play-surface-ready")).toHaveAttribute("data-play-grammar", "v2");
  });

  it("does not PUT seed progress when native-ready GET already returns a current Beat", async () => {
    mockV2PlayRun({ current_beat_id: "beat:one", current_scene_id: null });
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-current-moment-cockpit")).toBeInTheDocument();
    expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-current-beat-id", "beat:one");
    expect(nativeReadyCalls()).toHaveLength(1);
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(PLAY_RUN_ID, { ensureNativeReady: true });
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
    expect(screen.getByTestId("play-surface-ready")).toHaveAttribute("data-play-grammar", "v2");
  });

  it("does not seed when native-ready GET refuses a mismatched v2 authority set", async () => {
    vi.mocked(liveApi.getPlayRun).mockRejectedValue(
      new liveApi.LiveApiError(
        "sealed v2 manifest disagrees with pinned WorkRevision on Beat kind or membership",
        422,
      ),
    );
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-status-integrity_failure")).toBeInTheDocument();
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(PLAY_RUN_ID, { ensureNativeReady: true });
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
    expect(screen.queryByTestId("play-current-moment-cockpit")).not.toBeInTheDocument();
    expect(screen.queryByTestId("play-surface-ready")).not.toBeInTheDocument();
  });

  it("admits the Run returned by native-ready GET after a rebase, without a seed PUT", async () => {
    const empty = mockV2PlayRun();
    const rebasedMarkdown = [
      "<!-- dmb-playable-element:v2 kind=beat id=beat:rebased beat_kind=spine -->",
      "## Rebased",
      "",
    ].join("\n");
    const rebasedRun = {
      ...empty,
      playable_revision: 4,
      playable_content_sha256: PLAY_SHA_R4,
      run_revision: 7,
      progress: {
        ...empty.progress,
        current_beat_id: "beat:rebased",
        current_scene_id: null,
      },
    };
    vi.mocked(liveApi.getPlayRun).mockResolvedValue(rebasedRun);
    vi.mocked(liveApi.getPlayRunReferenceManifest).mockResolvedValue({
      ...v2Manifest(),
      playable_revision: 4,
      playable_content_sha256: PLAY_SHA_R4,
      beats: [{ beat_id: "beat:rebased", beat_kind: "spine" as const }],
      scenes: [],
      choices: [],
      options: [],
      edges: [],
    });
    vi.mocked(liveApi.getCommittedWorkspaceRevision).mockResolvedValue(
      playCommittedRevision({
        markdown: rebasedMarkdown,
        revision_n: 4,
        object_revision: 4,
        content_sha256: PLAY_SHA_R4,
      }),
    );
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-current-moment-cockpit")).toBeInTheDocument();
    expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-current-beat-id", "beat:rebased");
    expect(liveApi.putPlayRunProgress).not.toHaveBeenCalled();
    expect(nativeReadyCalls()).toHaveLength(1);
    expect(liveApi.getPlayRun).toHaveBeenCalledWith(PLAY_RUN_ID, { ensureNativeReady: true });
    expect(liveApi.getPlayRunReferenceManifest).toHaveBeenCalledTimes(1);
    expect(liveApi.getCommittedWorkspaceRevision).toHaveBeenCalledTimes(1);
    expect(vi.mocked(liveApi.getCommittedWorkspaceRevision).mock.calls[0]?.[1]).toBe(4);
    expect(screen.getByTestId("play-surface-ready")).toHaveAttribute("data-play-grammar", "v2");
  });

  it("reflects Make Current from the returned authoritative v2 Run", async () => {
    const user = userEvent.setup();
    const seeded = mockV2PlayRun({ current_beat_id: "beat:one", current_scene_id: null });
    const madeCurrent = {
      ...seeded,
      run_revision: seeded.run_revision + 1,
      progress: {
        ...seeded.progress,
        current_beat_id: "beat:one",
        current_scene_id: "scene:a",
      },
    };
    vi.mocked(liveApi.putPlayRunProgress).mockResolvedValue(madeCurrent);
    window.history.pushState({}, "", `/play?run=${PLAY_RUN_ID}`);
    render(<App />);

    expect(await screen.findByTestId("play-workspace-beat-only")).toBeInTheDocument();
    expect(screen.queryByText("v2 Run READY")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Make Scene A current" }));
    expect(await screen.findByTestId("play-workspace-current")).toHaveTextContent("Scene A unique body.");
    expect(screen.getByTestId("play-current-moment-cockpit")).toHaveAttribute("data-current-scene-id", "scene:a");
    expect(liveApi.putPlayRunProgress).toHaveBeenCalledTimes(1);
    expect(vi.mocked(liveApi.putPlayRunProgress).mock.calls[0]?.[1]).toEqual({
      expected_run_revision: seeded.run_revision,
      progress: expect.objectContaining({
        current_beat_id: "beat:one",
        current_scene_id: "scene:a",
      }),
    });
    expect(screen.getByTestId("play-surface-ready")).toHaveAttribute("data-play-grammar", "v2");
  });

  });
});
