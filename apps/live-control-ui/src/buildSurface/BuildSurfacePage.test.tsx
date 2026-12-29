import { createHash } from "node:crypto";
import { baseCandidateDefinition } from "../test/statblockEditorFixtures";
import {BuildEmptyLanding} from "./BuildSurfaceShell";
import { SelectedWorldProvider } from "../selectedWorld/SelectedWorldContext";
import { pdfRegionKey, retainedPdfKey, type RetainedPdf } from "../api/retainedPdfRegions";
import type { ReactNode } from "react";
import type { Editor } from "@tiptap/core";
import { tiptapJsonToSemanticMarkdown } from "../tiptap/markdown/calloutMarkdown";
import { markdownToTiptapDoc } from "../tiptap/markdown/markdownToTiptap";
vi.mock("./BuildPdfPreview", () => ({
  BuildPdfPreview: ({ initialFile, initialRetained, toolbarControls }: {
    initialFile?: File; initialRetained?: RetainedPdf | string; toolbarControls?: ReactNode;
  }) => <>{initialFile?.name ?? (typeof initialRetained === "string" ? initialRetained : initialRetained?.name)}{toolbarControls}</>,
}));
import { fireEvent } from "@testing-library/react";
import { StrictMode, useState } from "react";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as liveApi from "../api/liveApi";
import { WorkspacePrimaryNavigation } from "../chrome/WorkspacePrimaryNavigation";
import { AppChrome } from "../chrome/AppChrome";
import type { MarkdownCanvasSessionValue } from "../markdownCanvas/markdownCanvasTypes";
import * as markdownCanvasSessionModule from "../markdownCanvas/MarkdownCanvasSession";
import { useAgentInteraction } from "../agentInteraction/AgentInteractionProvider";
import { AgentInteractionProvider } from "../agentInteraction/AgentInteractionProvider";
import { AskPluginSlotProvider } from "../agentInteraction/AskPluginSlot";
import { MarkdownCanvasSessionProvider, useMarkdownCanvasSession } from "../markdownCanvas/MarkdownCanvasSession";
import { SurfaceContextProvider } from "../surfaceInteraction/contextHost";
import { PeekRegionProvider } from "../surfaceInteraction/peekHost";
import { session23WorldGraphRecapFixture } from "../test/worldGraphRecapFixture";
import { LegacyProjectionHostAdapter } from "../planSurface/projection/LegacyProjectionHostAdapter";
import {
  buildInitialWorkspaceDocumentLocalState,
  workspaceDocumentStorageKey,
} from "../tiptap/state/tiptapLocalState";
import { BUILD_MARKDOWN_CANVAS } from "./buildMarkdownCanvasAdapter";
import { BUILD_SAVE_CONFLICTS_WITH } from "./buildDocumentCommands";
import { writeBuildLastCampaignId } from "./buildBareEntryCampaign";
import { BuildIngestToolbar } from "./BuildIngestToolbar";
import { BuildSurfacePage } from "./BuildSurfacePage";
import { BuildSurfaceShell } from "./BuildSurfaceShell";
import type { BuildReferenceContextBinding } from "./reference/buildBuildSurfaceInteractionPublication";
import { BUILD_FIND_EXISTING_TOOL_ID, BUILD_REFERENCE_CONTEXT_BINDING_ID } from "./reference/buildReferenceIds";
import { BuildReferenceCapability } from "./reference/BuildReferenceCapability";

function renderBuildPage({ withConversationDock = false, managedWorld = false, withProjectionLauncher = false }: { withConversationDock?: boolean; managedWorld?: boolean; withProjectionLauncher?: boolean } = {}) {
  const page = <>
    <SurfaceContextProvider>
      <PeekRegionProvider>
        <WorkspacePrimaryNavigation route="build"><BuildSurfacePage /></WorkspacePrimaryNavigation>
        {withProjectionLauncher && <TestBuildLinkNode />}
        <LegacyProjectionHostAdapter />
      </PeekRegionProvider>
    </SurfaceContextProvider>
  </>;
  return render(
    <AgentInteractionProvider>
      {managedWorld ? <SelectedWorldProvider locationSnapshot={window.location.href}>{page}</SelectedWorldProvider>
        : withConversationDock ? <AskPluginSlotProvider>{page}</AskPluginSlotProvider> : page}
    </AgentInteractionProvider>,
  );
}

function expectBuildSaveState(state: "unsaved" | "saved") {
  const status = within(screen.getByTestId("build-document-status")).getByRole("status");
  expect(status).toHaveAttribute("data-save-state", state);
}

function mockUntitledDraftCreate(documentId = DOC_ID, campaignId = "longmont-c2") {
  vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue({
    schema_version: "dmb_workspace_document_record_v1",
    document_id: documentId,
    title: "Untitled worldbuilding source",
    campaign_id: campaignId,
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
  });
  vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({
    schema_version: "dmb_workspace_document_snapshot_v1",
    record: {
      schema_version: "dmb_workspace_document_record_v1",
      document_id: documentId,
      title: "Untitled worldbuilding source",
      campaign_id: campaignId,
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
    },
    markdown: "",
    content_sha256: "sha-empty",
    file_fingerprint: "absent",
    file_exists: false,
    loaded_revision: 1,
  });
}

function TestBuildLinkNode() {
  const { openTool } = useAgentInteraction();
  return <button type="button" onClick={() => openTool(BUILD_FIND_EXISTING_TOOL_ID)}>Link node</button>;
}

function BuildPublicationProbe() {
  const { surfaceInteractionPublication } = useAgentInteraction();
  const hasTools = (surfaceInteractionPublication?.tools.length ?? 0) > 0;
  return (
    <p data-testid="build-projection-enabled">
      {hasTools ? "enabled" : "inactive"}
    </p>
  );
}

vi.mock("../api/liveApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/liveApi")>();
  return {
    ...actual,
    admitNativeWorldSource: vi.fn(),
    createWorkspaceDocument: vi.fn(),
    listWorkspacePageInventory: vi.fn(),
    listWorldContainers: vi.fn(),
    getWorkspaceDocumentSnapshot: vi.fn(),
    getCommittedPageSnapshot: vi.fn(),
    updateWorkspaceDocumentMetadata: vi.fn(),
    prepareTiptapMarkdownWrite: vi.fn(),
    commitTiptapMarkdownWrite: vi.fn(),
    postWorldGraphProjection: vi.fn(),
    getNativeGraphObjects: vi.fn(),
    inspectNativeGraph: vi.fn(),
    listWorldMechanicsAssociations: vi.fn(),
  };
});

const DOC_ID = "11111111-1111-4111-8111-111111111111";
const DOC_B = "22222222-2222-4222-8222-222222222222";

function buildLongmontSnapshot(documentId: string, title: string, markdown = "# Build Source\n") {
  return {
    schema_version: "dmb_workspace_document_snapshot_v1" as const,
    record: {
      schema_version: "dmb_workspace_document_record_v1" as const,
      document_id: documentId,
      title,
      campaign_id: "longmont-c1",
      world_id: "eldyrwild",
      target_session: null,
      kind: "worldbuilding_source" as const,
      target_relpath: `out/workspace/worldbuilding/${documentId}.md`,
      status: "active" as const,
      content_status: "committed" as const,
      revision: 2,
      created_at: "2026-07-22T00:00:00Z",
      updated_at: "2026-07-22T00:00:00Z",
      source_domain: "worldbuilding" as const,
      document_class: "faction" as const,
      authority_state: "draft" as const,
      visibility_state: "internal" as const,
    },
    markdown,
    committed_markdown: markdown,
    committed_content_sha256: `sha-${documentId}`,
    content_sha256: `sha-${documentId}`,
    file_fingerprint: "postgres" as const,
    file_exists: false,
    loaded_revision: 2,
  };
}

function graphProjectionWithGlowkindle() {
  return {
    schema: "dmb_world_graph_projection_v1" as const,
    snapshot: {
      worldId: "eldyrwild",
      campaignId: "longmont-c1",
      revisionId: "rev-1",
      headRevisionId: "rev-1",
      isHead: true,
      focus: { kind: "none" as const, sessionId: null },
      admissibility: "gm" as const,
      scopeMode: "campaign" as const,
    },
    summary: {
      nodeCount: 1,
      relationshipCount: 0,
      attributeCount: 0,
      evidenceCount: 0,
      sourceArtifactCount: 0,
      projectionTruncated: false,
    },
    nodes: [
      {
        nodeId: "npc-glowkindle",
        label: "Glowkindle",
        kind: "npc",
        role: "merchant",
        aliases: ["Glow"],
        sourceDomains: ["recap"],
        evidenceBadges: [],
        adjacency: [],
        suggestedExpansions: [],
        evidenceRefIds: [],
        sourceArtifactIds: [],
        anchoredToFocusSession: true,
        summary: "A friendly merchant.",
      },
    ],
    relationships: [],
    attributes: [],
    evidence: [],
    sourceArtifacts: [],
    diagnostics: [],
  };
}

describe("BuildSurfacePage", () => {
  beforeEach(() => {
    vi.mocked(liveApi.getCommittedPageSnapshot).mockImplementation(id => liveApi.getWorkspaceDocumentSnapshot(id));
    vi.clearAllMocks();
    const scope = {managed_world_id:"eldyrwild",native_world_id:"eldyrwild",binding_version:3,revision_id:"native-rev",scope_mode:"world" as const,campaign_id:null};
    vi.mocked(liveApi.getNativeGraphObjects).mockResolvedValue({schema:"dmb_native_graph_objects_v1",scope,identity:{space_id:"eldyrwild",revision_id:"native-rev"},objects:[{id:"ent:glowkindle",names:[]}],connections:0,completeness:{status:"complete",reason:null}});
    vi.mocked(liveApi.inspectNativeGraph).mockResolvedValue({schema:"dmb_native_graph_entity_v1",scope,entity:{found:true,assertions:[],evidence:[],completeness:{status:"complete",reason:null}}});
    vi.mocked(liveApi.listWorldMechanicsAssociations).mockResolvedValue([]);
    localStorage.clear();
    sessionStorage.clear();
    window.history.pushState({}, "", "/build");
    vi.mocked(liveApi.listWorkspacePageInventory).mockResolvedValue({ campaign_tags: [], next_before_updated_at: null, next_before_document_id: null,
      schema_version: "dmb_workspace_document_registry_v1",
      records: [],
    });
  });

  it("loads the saved World's Page list only when the picker opens and retries on reopen", async ({onTestFinished}) => {
    const snapshot = buildLongmontSnapshot(DOC_ID, "Saved Page");
    const other = buildLongmontSnapshot(DOC_B, "Another saved Page");
    const metadata = vi.spyOn(liveApi, "getWorkspaceDocumentAny").mockResolvedValue(snapshot.record);
    onTestFinished(() => metadata.mockRestore());
    window.history.replaceState({}, "", `/build?world=eldyrwild&documentId=${DOC_ID}`);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshot);
    vi.mocked(liveApi.listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records:[{schema_version:"dmb_world_container_record_v1", world_id:"eldyrwild",
        name:"Fixture World", source_root_relpath:"", created_at:""}],
    });
    const inventory = vi.mocked(liveApi.listWorkspacePageInventory);
    inventory.mockRejectedValueOnce(new Error("Unavailable")).mockResolvedValue({
      schema_version:"dmb_workspace_document_registry_v1", records:[snapshot.record, other.record],
      campaign_tags:[], next_before_updated_at:null, next_before_document_id:null,
    });
    const user = userEvent.setup();

    renderBuildPage({managedWorld:true});
    await screen.findByRole("button", {name:"Switch World: Fixture World"});
    await screen.findByTestId("build-markdown-editor");
    expect(inventory).not.toHaveBeenCalled();

    const opener = screen.getByRole("button", {name:"Open Build document"});
    const open = async () => {
      await user.click(opener);
      return within(await screen.findByRole("dialog", { name:"Switch Build document" }));
    };
    const failedPicker = await open();
    expect(await failedPicker.findByText("Pages unavailable")).toBeVisible();
    await user.click(failedPicker.getByRole("button", {name:"Close document picker"}));

    const picker = await open();
    await user.click(picker.getByRole("button", {name:"Pages"}));
    expect(await picker.findByRole("button", {name:"Another saved Page"})).toBeVisible();
    await user.click(picker.getByRole("button", {name:"Close document picker"}));

    const reopened = await open();
    await user.click(reopened.getByRole("button", {name:"Pages"}));
    expect(reopened.getByRole("button", {name:"Another saved Page"})).toBeVisible();
    expect(inventory.mock.calls).toEqual([[{worldId:"eldyrwild"}, undefined], [{worldId:"eldyrwild"}, undefined]]);
  });

  it("passes the exact document revision straight to preview without paging the catalog", async () => {
    window.history.replaceState({}, "", "/build?world=elderwyld&pdf=srev%3Alate");
    vi.mocked(liveApi.listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [{schema_version: "dmb_world_container_record_v1", world_id: "elderwyld",
        name: "Elderwyld", source_root_relpath: "", created_at: ""}],
    });
    const catalog = vi.spyOn(liveApi, "authenticatedApiFetch");
    try {
      renderBuildPage({managedWorld:true});
      expect(await screen.findByText("srev:late")).toBeVisible();
      expect(catalog.mock.calls.some(([path]) => path.includes("build-pdf-sources"))).toBe(false);
    } finally {
      catalog.mockRestore();
    }
  });

  it("opens a retained PDF directly in Build from its saved document URL", async () => {
    const locator = { source_revision_id: "saved-pdf", content_sha256: "digest",
      page: 1, left: 0, top: 0, right: 1, bottom: 1 };
    const key = retainedPdfKey("elderwyld") + pdfRegionKey(locator);
    localStorage.setItem(key, JSON.stringify({ name: "MeatMindNode.pdf", locator }));
    window.history.replaceState({}, "", "/build?world=elderwyld&pdf=saved-pdf");
    vi.mocked(liveApi.listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [{ schema_version: "dmb_world_container_record_v1", world_id: "elderwyld",
        name: "Elderwyld", source_root_relpath: "", created_at: "" }],
    });
    try {
      renderBuildPage({ managedWorld: true });
      expect(await within(await screen.findByRole("region", { name: "PDF workspace" })).findByText("MeatMindNode.pdf")).toBeVisible();
      expect(within(screen.getByRole("navigation", {name:"Command board navigation"}))
        .getByRole("button", { name: "Open Build document" })).toBeInTheDocument();
    } finally {
      localStorage.removeItem(key);
    }
  });

  it("keeps dirty PDF review edits on cancel and opens a page in the same World on confirmation", async () => {
    window.history.replaceState({}, "", "/build?world=elderwyld&pdfReview=review");
    vi.mocked(liveApi.listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [{schema_version: "dmb_world_container_record_v1", world_id: "elderwyld", name: "Elderwyld", source_root_relpath: "", created_at: ""}],
    });
    mockUntitledDraftCreate(DOC_ID, "elderwyld");
    const snapshot = await liveApi.getWorkspaceDocumentSnapshot(DOC_ID);
    vi.mocked(liveApi.listWorkspacePageInventory).mockResolvedValue({
      schema_version: "dmb_workspace_document_registry_v1", campaign_tags: [],
      next_before_updated_at: null, next_before_document_id: null,
      records: [{...snapshot.record, world_id: "elderwyld", title: "Warehouse"}],
    });
    const request = vi.spyOn(liveApi, "authenticatedApiFetch").mockImplementation(async () => ({
      response: Response.json({revision: 4, definition: baseCandidateDefinition(), regions: []}), csrf: null, requestEpoch: 0,
    }));
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    try {
      renderBuildPage({managedWorld:true});
      const name = await screen.findByRole("textbox", {name:"Creature name"});
      fireEvent.change(name, {target:{value:"Unsaved creature"}});
      fireEvent.click(await screen.findByRole("button", {name:"Open document"}));
      const page = await screen.findByRole("button", {name:"Warehouse"});
      fireEvent.click(page);
      expect(name).toHaveValue("Unsaved creature");
      expect(window.location.search).toContain("pdfReview=review");
      confirm.mockReturnValue(true);
      fireEvent.click(page);
      expect(window.location.search).toBe("?world=elderwyld&documentId=" + DOC_ID);
    } finally { request.mockRestore(); confirm.mockRestore(); }
  });

  it("opens the PDF import viewer on a canvas file drop", async () => {
    window.history.replaceState({}, "", "/build?world=elderwyld");
    vi.mocked(liveApi.listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [{schema_version: "dmb_world_container_record_v1", world_id: "elderwyld", name: "Elderwyld", source_root_relpath: "", created_at: ""}],
    });
    renderBuildPage({managedWorld: true});
    await screen.findByRole("button", {name: "Switch World: Elderwyld"});
    const canvas = await screen.findByRole("textbox", { name: "Page text" });
    fireEvent.drop(canvas, {dataTransfer: {files: [new File(["%PDF"], "creature.pdf", {type: "application/pdf"})]}});
    expect(await within(screen.getByRole("region", {name: "PDF workspace"})).findByText("creature.pdf")).toBeVisible();
    expect(canvas).not.toBeInTheDocument();
    expect(within(screen.getByRole("navigation", { name: "Command board navigation" }))
      .getByRole("button", { name: "Open document" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", {name: "Close PDF"}));
    expect(screen.queryByText("creature.pdf")).not.toBeInTheDocument();
  });

  it("E2: bare /build offers an editable draft and shared conversation dock without creating", async () => {
    mockUntitledDraftCreate();
    const { container } = renderBuildPage({ withConversationDock: true });

    const landing = await screen.findByTestId("build-surface-empty");
    expect(landing).toHaveClass("build-empty-landing");
    const title = within(landing).getByRole("textbox", { name: "Page title" });
    expect(title).toHaveAttribute("placeholder", "Give this page a title");
    expect(title).toHaveValue("");
    expect(landing.closest(".build-surface-shell")).toBe(landing);
    expect(landing.closest('[data-document-surface="build"]')).not.toBeNull();
    expect(await within(landing).findByRole("textbox", { name: "Page text" })).toHaveAttribute("contenteditable", "true");
    expect(within(landing).queryByRole("button", { name: /save page|open (a saved page|document)|bring existing notes|import source|delete draft/i })).not.toBeInTheDocument();
    expect(container.querySelector(".plan-conversation-dock")).toBeInTheDocument();
    expect(screen.queryByRole("complementary", {name:"Document context"})).not.toBeInTheDocument();
    expect(screen.queryByText("Page details")).not.toBeInTheDocument();
    const toolbar = within(screen.getByTestId("surface-context-host"));
    expect(toolbar.getByRole("button", { name: "Save page" })).toBeDisabled();
    expect(toolbar.getByRole("button", { name: "Use mill example" })).toBeEnabled();
    expect(within(landing).getByRole("textbox", {name:"Page text"})).toHaveTextContent(/^$/);
    const navigation = within(screen.getByRole("navigation", { name: "Command board navigation" }));
    expect(toolbar.getByRole("button", { name: "New page" })).toBeInTheDocument();
    expect(toolbar.queryByRole("button", { name: "Import a document" })).toBeNull();
    expect(toolbar.queryByRole("button", { name: "Open Build document" })).toBeNull();
    expect(navigation.queryByRole("button", { name: "New page" })).not.toBeInTheDocument();
    expect(navigation.getByRole("button", { name: "Open Build document" })).toBeInTheDocument();
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    expect(screen.queryByTestId("build-markdown-editor")).not.toBeInTheDocument();
  });

  it("E2: /build?campaign=longmont-c2 still does not auto-create", async () => {
    mockUntitledDraftCreate();
    window.history.pushState({}, "", "/build?campaign=longmont-c2");
    renderBuildPage();

    expect(await screen.findByTestId("build-surface-empty")).toBeInTheDocument();
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
  });

  it("opens documents from primary navigation and imports from New page", async () => {
    const user = userEvent.setup();
    mockUntitledDraftCreate();
    renderBuildPage();
    const toolbar = within(await screen.findByTestId("surface-context-host"));
    const open = await within(screen.getByRole("navigation", {name:"Command board navigation"})).findByRole("button", { name: "Open Build document" });
    await user.click(open);
    const picker = await screen.findByRole("dialog", { name: "Switch Build document" });
    expect(picker).toHaveClass("build-document-picker");
    await user.click(within(picker).getByRole("button", { name: "Close document picker" }));
    expect(open).toHaveFocus();
    const newPage = toolbar.getByRole("button", { name: "New page" });
    await user.click(newPage);
    const importSource = toolbar.getByRole("button", { name: "Import a document" });
    await user.click(importSource);
    const importer = await screen.findByRole("dialog", { name: "Import source" });
    expect(importer).toHaveClass("build-document-picker");
    expect(within(importer).getByRole("textbox", { name: "Markdown" })).toBeInTheDocument();
    await user.click(within(importer).getByRole("button", { name: "Close import source" }));
    expect(importer).not.toBeInTheDocument();
    expect(newPage).toHaveFocus();
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
  });

  it("opens the pasted Page with one editor read while native admission is pending", async () => {
    const user = userEvent.setup();
    const markdown = "# Orchard field notes\n\nThe bridge is open.\n";
    const digest = createHash("sha256").update(markdown).digest("hex");
    const saved = buildLongmontSnapshot(DOC_B, "Orchard field notes", markdown);
    const record = { ...saved.record, campaign_id: "eldyrwild" };
    const snapshot = { ...saved, record, content_sha256: digest, committed_content_sha256: digest };

    window.history.replaceState({}, "", "/build?world=eldyrwild");
    vi.mocked(liveApi.listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [{ schema_version: "dmb_world_container_record_v1", world_id: "eldyrwild",
        name: "Eldyrwild", source_root_relpath: "", created_at: "" }],
    });
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue({
      ...record, content_status: "draft", revision: 1,
    });
    const locator = record.target_relpath;
    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1", document_id: DOC_B, title: record.title,
      target_relpath: locator, target_display_path: locator, registry_revision: 1,
      file_exists: false, writer_ok: true, writer_confirm_token: "import-token", warnings: [], diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1", document_id: DOC_B, title: record.title,
      target_relpath: locator, target_display_path: locator, registry_revision: 2, committed_revision: 2,
      committed_record: record, normalized_content_sha256: digest, writer_ok: true, diagnostics: [],
    });
    vi.mocked(liveApi.admitNativeWorldSource).mockReturnValueOnce(new Promise(() => {}));
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshot);

    renderBuildPage({ managedWorld: true });
    await user.click(await screen.findByRole("button", { name: "New page", exact: true }));
    await user.click(screen.getByRole("button", { name: "Import a document" }));
    const importer = within(await screen.findByRole("dialog", { name: "Import source" }));
    fireEvent.change(importer.getByRole("textbox", { name: "Markdown" }), { target: { value: markdown } });
    const submit = importer.getByRole("button", { name: "Import source", exact: true });
    expect(submit).toBeEnabled();
    await user.click(submit);

    expect(await screen.findByText("The bridge is open.")).toBeVisible();
    expect(screen.getByTestId("build-markdown-editor").querySelector('[contenteditable="true"]')).not.toBeNull();
    expect(liveApi.getWorkspaceDocumentSnapshot).toHaveBeenCalledExactlyOnceWith(DOC_B);
    expect(liveApi.getCommittedPageSnapshot).not.toHaveBeenCalled();
    expect(liveApi.admitNativeWorldSource).toHaveBeenCalledExactlyOnceWith(DOC_B, 2, digest);
    expect(liveApi.commitTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
  });

  it("E2: New page opens the editor immediately and only Save creates a source", async () => {
    const user = userEvent.setup();
    mockUntitledDraftCreate();
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue({
      schema_version: "dmb_workspace_document_record_v1",
      document_id: DOC_ID,
      title: "Ironveil Property",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
      target_session: null,
      kind: "worldbuilding_source",
      target_relpath: `out/workspace/worldbuilding/${DOC_ID}.md`,
      status: "active",
      content_status: "draft",
      revision: 1,
      created_at: "2026-07-22T00:00:00Z",
      updated_at: "2026-07-22T00:00:00Z",
      source_domain: "worldbuilding",
      document_class: "lore",
      authority_state: "draft",
      visibility_state: "internal",
    });

    const snapshot = await liveApi.getWorkspaceDocumentSnapshot(DOC_ID);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({
      ...snapshot, record: { ...snapshot.record, world_id: "eldyrwild", title: "Ironveil Property" },
    });

    renderBuildPage();
    await user.click(screen.getByRole("button", { name: "New page", exact: true }));
    await user.click(screen.getByRole("button", { name: "Blank page" }));
    expect(new URL(location.href).searchParams.get("localDraft")).toBeTruthy();
    expect(screen.queryByTestId("build-document-create-form")).not.toBeInTheDocument();
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    await user.type(await screen.findByRole("textbox", { name: "Page title" }), "Ironveil Property");
    await user.click(screen.getByRole("button", { name: "Save page", exact: true }));
    await user.selectOptions(screen.getByTestId("build-document-create-destination"), "campaign:longmont-c2");
    await user.click(screen.getByTestId("build-document-create-submit"));

    await waitFor(() => {
      expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
    });
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledWith({
      title: "Ironveil Property",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
      kind: "worldbuilding_source",
      source_domain: "worldbuilding",
      document_class: "lore",
      authority_state: "draft",
      visibility_state: "internal",
    });
    expect(await screen.findByTestId("build-markdown-editor")).not.toHaveTextContent("The mill at dusk");
    await waitFor(() => expect(screen.getByTestId("build-navbar-save")).toBeDisabled());
    expect(liveApi.prepareTiptapMarkdownWrite).not.toHaveBeenCalled();
    // New starter drafts remain immediately editable.
    expect(await screen.findByTestId("build-markdown-editor")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Read source" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit source" })).not.toBeInTheDocument();
    expect(new URL(window.location.href).searchParams.get("documentId")).toBe(DOC_ID);
  });

  it("carries text written before creating a source into its editable canvas", async () => {
    const user = userEvent.setup();
    mockUntitledDraftCreate();
    const snapshot = await liveApi.getWorkspaceDocumentSnapshot(DOC_ID);
    const record = { ...snapshot.record, world_id: "eldyrwild", title: "The hidden bell" };
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(record);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({ ...snapshot, record });

    renderBuildPage();
    await user.type(await screen.findByRole("textbox", { name: "Page title" }), record.title);
    const editable = await screen.findByRole("textbox", { name: "Page text" }) as HTMLElement & { editor: Editor };
    act(() => { editable.editor.commands.insertContent("A blue flame burns below the pier.", { updateSelection: false }); });
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Save page", exact: true }));
    const form = await screen.findByTestId("build-document-create-form");
    await user.selectOptions(within(form).getByTestId("build-document-create-destination"), "campaign:longmont-c2");
    await user.click(within(form).getByRole("button", { name: "Save page", exact: true }));
    await waitFor(() => expect(screen.getByTestId("build-markdown-editor")).toHaveTextContent("A blue flame burns below the pier."));
    expect(liveApi.createWorkspaceDocument).toHaveBeenCalledTimes(1);
  });

  it("inserts and undoes the example without changing a title or saving", async () => {
    const user = userEvent.setup();
    renderBuildPage();
    const body = await screen.findByRole("textbox",{name:"Page text"}) as HTMLElement & {editor:Editor};
    const title = screen.getByRole("textbox",{name:"Page title"});
    await user.type(title,"Old bridge");
    await user.click(screen.getByRole("button",{name:"Use mill example"}));
    expect(body).toHaveTextContent("The mill at dusk");
    act(()=>{body.editor.commands.undo();});
    expect(body).toHaveTextContent(/^$/);
    expect(title).toHaveValue("Old bridge");
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
  });

  it("loads the mill only on request with native image, table and !Blocks and keeps edits and removals", async () => {
    const user = userEvent.setup();
    mockUntitledDraftCreate();
    const { unmount } = renderBuildPage();
    const editable = await screen.findByRole("textbox", { name: "Page text" }) as HTMLElement & { editor: Editor };

    expect(editable).toHaveTextContent(/^$/);
    await user.click(screen.getByRole("button", { name: "Use mill example" }));
    expect(screen.queryByRole("button", { name: "Use mill example" })).toBeNull();
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    expect(within(editable).getByRole("img", { name: "The old mill at dusk" })).toBeInTheDocument();
    expect(within(editable).getByRole("table")).toBeInTheDocument();
    expect(editable.querySelectorAll("details[data-md-callout][open]")).toHaveLength(4);
    expect(editable.querySelectorAll("aside[data-md-decision-consequence] .md-dc-pane")).toHaveLength(2);
    const gmNote = editable.querySelector('[data-md-callout="gm-note"]');
    expect(gmNote).toHaveTextContent("How to write a Rules block");
    const example = gmNote?.querySelector("code + br + code")?.parentElement;
    const shownMarkdown = Array.from(example?.querySelectorAll("code") ?? []).map(node => node.textContent).join("\n");
    expect(shownMarkdown).toBe("> [!RULES]\n> Crossing the slick beam requires a balance check.");
    expect(markdownToTiptapDoc(shownMarkdown).doc.content?.[0]).toMatchObject({
      type: "callout", attrs: { kind: "rules" },
    });
    expect(gmNote?.nextElementSibling).toHaveAttribute("data-md-callout", "rules");
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();

    const markdown = tiptapJsonToSemanticMarkdown(editable.editor.getJSON());
    expect(markdown).toContain("![The old mill at dusk](dmb-illustration:mill-at-dusk)");
    expect(markdown).toContain("| Clue | Where to find it |");
    for (const marker of ["READ-ALOUD", "GM-NOTE", "RULES", "WARNING", "DECISION-CONSEQUENCE"]) {
      expect(markdown).toContain(`> [!${marker}]`);
    }
    const reopened = markdownToTiptapDoc(markdown);
    expect(reopened.diagnostics).toEqual([]);
    expect(tiptapJsonToSemanticMarkdown(reopened.doc)).toBe(markdown);
    expect(markdownToTiptapDoc("![Unapproved](dmb-illustration:other)").diagnostics).not.toEqual([]);
    expect(markdownToTiptapDoc("![Unapproved](https://example.com/mill.webp)").diagnostics).not.toEqual([]);

    const doc = editable.editor.state.doc;
    let imagePosition = 0;
    doc.descendants((node, pos) => {
      if (node.type.name === "starterIllustration") imagePosition = pos;
    });
    act(() => {
      editable.editor.chain().setNodeSelection(imagePosition).deleteSelection()
        .insertContentAt(1, "The party arrives. ").run();
    });
    expect(within(editable).queryByRole("img")).not.toBeInTheDocument();
    await user.type(screen.getByRole("textbox", { name: "Page title" }), "A bell at the mill");
    unmount();
    renderBuildPage();
    const recovered = await screen.findByRole("textbox", { name: "Page text" });
    expect(recovered).toHaveTextContent("The party arrives.");
    expect(screen.getByRole("textbox", { name: "Page title" })).toHaveValue("A bell at the mill");
    expect(within(recovered).queryByRole("img")).not.toBeInTheDocument();
    expect(within(recovered).getByRole("table")).toBeInTheDocument();
  });

  it("opens separate local drafts, preserves the prior draft and deletes only the selected draft", async () => {
    mockUntitledDraftCreate();
    renderBuildPage();
    const user = userEvent.setup();
    const oldTitle = await screen.findByRole("textbox", { name: "Page title" });
    await user.type(oldTitle, "Earlier draft");
    const priorUrl = window.location.href;

    await user.click(screen.getByRole("button", { name: "New page", exact: true }));
    await user.click(screen.getByRole("button", { name: "Blank page" }));
    expect(window.location.href).not.toBe(priorUrl);
    expect(screen.getByRole("textbox", { name: "Page title" })).toHaveValue("");
    expect(screen.getByRole("textbox", { name: "Page title" })).toHaveFocus();
    await user.type(screen.getByRole("textbox", { name: "Page title" }), "Second draft");
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    try {
      await user.click(screen.getByRole("button", { name: "Delete draft" }));
      expect(screen.getByRole("textbox", { name: "Page title" })).toHaveValue("Second draft");
      await user.click(screen.getByRole("button", { name: "Delete draft" }));
      expect(screen.getByRole("textbox", { name: "Page title" })).toHaveValue("");
      const nextUrl = window.location.href;
      act(() => {
        window.history.replaceState({}, "", priorUrl);
        window.dispatchEvent(new PopStateEvent("popstate"));
      });
      expect(screen.getByRole("textbox", { name: "Page title" })).toHaveValue("Earlier draft");
      act(() => {
        window.history.replaceState({}, "", nextUrl);
        window.dispatchEvent(new PopStateEvent("popstate"));
      });
      expect(screen.getByRole("textbox", { name: "Page title" })).toHaveValue("");
      expect(screen.getByRole("textbox", { name: "Page text" })).toHaveTextContent(/^$/);
      expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    } finally {
      confirm.mockRestore();
    }
  });

  it("keeps a draft through New page and Back when browser storage rejects an edit", async () => {
    mockUntitledDraftCreate();
    renderBuildPage();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "New page", exact: true }));
    await user.click(screen.getByRole("button", { name: "Blank page" }));
    const draftUrl = window.location.href;
    const write = vi.spyOn(Storage.prototype, "setItem").mockImplementationOnce(() => {
      throw new Error("Browser storage blocked");
    });
    try {
      fireEvent.change(screen.getByRole("textbox", { name: "Page title" }), { target: { value: "Retain this draft" } });
      expect(screen.getByText(/Browser draft recovery is unavailable/)).toBeInTheDocument();
      await user.click(screen.getByRole("button", { name: "New page", exact: true }));
    await user.click(screen.getByRole("button", { name: "Blank page" }));
      expect(screen.getByRole("textbox", { name: "Page title" })).toHaveValue("");
      act(() => {
        window.history.replaceState({}, "", draftUrl);
        window.dispatchEvent(new PopStateEvent("popstate"));
      });
      expect(screen.getByRole("textbox", { name: "Page title" })).toHaveValue("Retain this draft");
      expect(screen.getByText(/Browser draft recovery is unavailable/)).toBeInTheDocument();
    } finally {
      write.mockRestore();
    }
  });

  it("keeps the starter editable if browser storage blocks creation", async () => {
    const user = userEvent.setup();
    mockUntitledDraftCreate();
    renderBuildPage();
    const page = await screen.findByRole("main", { name: "New Build page" });
    await user.type(within(page).getByRole("textbox", { name: "Page title" }), "Keep this draft");
    const editor = await within(page).findByRole("textbox", { name: "Page text" }) as HTMLElement & { editor: Editor };
    act(() => { editor.editor.commands.insertContent("Keep this paragraph.", { updateSelection: false }); });
    const toolbar = within(screen.getByTestId("surface-context-host"));
    expect(toolbar.getByText("Draft on this device")).toBeInTheDocument();
    expect(toolbar.getByRole("button", { name: "Delete draft" })).toBeInTheDocument();
    expect(within(page).queryByRole("button", { name: "Delete draft" })).not.toBeInTheDocument();
    await user.click(toolbar.getByRole("button", { name: "Save page", exact: true }));
    const form = await screen.findByTestId("build-document-create-form");
    await user.selectOptions(within(form).getByTestId("build-document-create-destination"), "campaign:longmont-c2");

    const removeItem = vi.spyOn(Storage.prototype, "removeItem").mockImplementation(() => { throw new Error("Browser storage blocked"); });
    try {
      await user.click(within(form).getByRole("button", { name: "Save page", exact: true }));
      expect(await within(form).findByRole("alert")).toHaveTextContent("Browser storage blocked");
      expect(within(form).getByRole("button", { name: "Save page", exact: true })).toBeEnabled();
      expect(editor).toHaveTextContent("Keep this paragraph.");
      expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    } finally {
      removeItem.mockRestore();
    }
  });

  it("keeps navbar Save disabled until a new blank source has edits", async () => {
    const user = userEvent.setup();
    const createdId = "33333333-3333-4333-8333-333333333333";
    let activeSession: MarkdownCanvasSessionValue | null = null;
    const useSession = markdownCanvasSessionModule.useMarkdownCanvasSession;
    const sessionSpy = vi.spyOn(markdownCanvasSessionModule, "useMarkdownCanvasSession").mockImplementation(() => {
      activeSession = useSession();
      return activeSession;
    });
    mockUntitledDraftCreate(createdId, "longmont-c2");
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue({
      schema_version: "dmb_workspace_document_record_v1",
      document_id: createdId,
      title: "First notes",
      campaign_id: "longmont-c2",
      world_id: "eldyrwild",
      target_session: null,
      kind: "worldbuilding_source",
      target_relpath: `out/workspace/worldbuilding/${createdId}.md`,
      status: "active",
      content_status: "draft",
      revision: 1,
      created_at: "2026-07-22T00:00:00Z",
      updated_at: "2026-07-22T00:00:00Z",
      source_domain: "worldbuilding",
      document_class: "lore",
      authority_state: "draft",
      visibility_state: "internal",
    });

    renderBuildPage();
    await user.click(screen.getByTestId("build-document-create-open"));
    await user.click(screen.getByRole("button", { name: "Blank page" }));
    const blankPage = await screen.findByRole("textbox", { name: "Page text" }) as HTMLElement & { editor: Editor };
    act(() => { blankPage.editor.commands.clearContent(); });
    await user.type(screen.getByRole("textbox", { name: "Page title" }), "First notes");
    await user.click(screen.getByRole("button", { name: "Save page", exact: true }));
    await user.selectOptions(screen.getByTestId("build-document-create-destination"), "campaign:longmont-c2");
    await user.click(screen.getByTestId("build-document-create-submit"));

    await screen.findByTestId("build-markdown-editor");
    await waitFor(() => expect(activeSession?.editor).not.toBeNull());
    expect(activeSession?.phase).toBe("ready_clean");
    expect(activeSession?.saveDisabled).toBe(true);
    expect(screen.getByTestId("build-navbar-save")).toBeDisabled();
    act(() => activeSession!.editor!.chain().focus().insertContent("A first note").run());
    await waitFor(() => expectBuildSaveState("unsaved"));
    expect(activeSession?.saveDisabled).toBe(false);
    expect(screen.getByTestId("build-navbar-save")).toBeEnabled();
    sessionSpy.mockRestore();
  });

  it("keeps one editor usable and navigates changed duplicate headings", async () => {
    const user = userEvent.setup();
    const snapshot = buildLongmontSnapshot(DOC_ID, "Mirathorn", "# Mirathorn\n\n## Guard\n\n## Guard\n");
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshot);
    let current!: MarkdownCanvasSessionValue;
    function Probe() { current = useMarkdownCanvasSession(); return null; }
    function Workspace() {
      return <AppChrome activeRoute="build" workspaceLayout="bounded">
        <MarkdownCanvasSessionProvider documentId={DOC_ID} surface="build" kind="worldbuilding_source" saveConflictsWith={BUILD_SAVE_CONFLICTS_WITH}>
          <BuildReferenceCapability documentId={DOC_ID}><BuildSurfaceShell /><Probe /></BuildReferenceCapability>
        </MarkdownCanvasSessionProvider>
      </AppChrome>;
    }
    render(<AgentInteractionProvider><SurfaceContextProvider><PeekRegionProvider><Workspace /></PeekRegionProvider></SurfaceContextProvider></AgentInteractionProvider>);
    const mountedEditor = await screen.findByTestId("build-markdown-editor");
    await user.click(screen.getByText("Format and outline", { selector: "summary" }));
    const outline = await screen.findByRole("navigation", { name: "On this page" });
    const guards = within(outline).getAllByRole("button", { name: "Guard", exact: true });
    expect(guards).toHaveLength(2);
    await user.click(guards[1]);
    const secondHeadingPosition = current.editor!.state.selection.from;
    await act(async () => { current.editor!.chain().focus().insertContentAt(1, "New ").run(); });
    expect(screen.getByTestId("build-markdown-editor")).toBe(mountedEditor);
    expect(current.dirty).toBe(true);
    expect(current.editor!.getText()).toContain("New Mirathorn");
    expect(within(screen.getByRole("navigation", { name: "On this page" })).getByRole("button", { name: "New Mirathorn", exact: true })).toBeInTheDocument();
    const updatedGuards = within(screen.getByRole("navigation", { name: "On this page" })).getAllByRole("button", { name: "Guard", exact: true });
    await user.click(updatedGuards[1]);
    expect(current.editor!.state.selection.from).toBe(secondHeadingPosition + 4);
    const disclosure = screen.getByText("Format and outline", { selector: "summary" });
    await user.click(disclosure);
    await waitFor(() => expect(outline).not.toBeInTheDocument());
    await act(async () => { current.editor!.chain().focus().insertContentAt(1, "Closed ").run(); });
    expect(outline).not.toBeInTheDocument();
    await user.click(disclosure);
    expect(await screen.findByRole("button", { name: "Closed New Mirathorn", exact: true })).toBeInTheDocument();
    expect(liveApi.prepareTiptapMarkdownWrite).not.toHaveBeenCalled();
  });

  it("opens a saved source directly editable with live outline and formatting beside it", async () => {
    const user = userEvent.setup();
    const snapshot = buildLongmontSnapshot(DOC_ID, "Mirathorn", "# Mirathorn\n\n## Guard headquarters\n");
    vi.mocked(liveApi.listWorkspacePageInventory).mockResolvedValue({ campaign_tags: [], next_before_updated_at: null, next_before_document_id: null, schema_version: "dmb_workspace_document_registry_v1", records: [snapshot.record] });
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshot);
    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&campaign=longmont-c1`);
    renderBuildPage();
    const editor = await screen.findByTestId("build-markdown-editor");
    expect(editor.querySelector("[contenteditable=\"true\"]")).not.toBeNull();
    expect(screen.queryByRole("button", { name: "Read source" })).not.toBeInTheDocument();
    expect(screen.getByTestId("build-navbar-save")).toBeDisabled();
    await user.click(screen.getByText("Format and outline", { selector: "summary" }));
    expect(within(await screen.findByRole("navigation", { name: "On this page" })).getByRole("button", { name: "Guard headquarters" })).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Text formatting" })).toBeInTheDocument();
    expect(editor.querySelector("[contenteditable=\"true\"]")).not.toBeNull();
    expect(liveApi.prepareTiptapMarkdownWrite).not.toHaveBeenCalled();
  });

  it("loads snapshot markdown when reopening with documentId", async () => {
    window.history.pushState({}, "", `/build?documentId=${DOC_ID}`);
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({
      schema_version: "dmb_workspace_document_snapshot_v1",
      record: {
        schema_version: "dmb_workspace_document_record_v1",
        document_id: DOC_ID,
        title: "Reopened Lore",
        campaign_id: "eldyrwild",
        target_session: null,
        kind: "worldbuilding_source",
        target_relpath: `out/workspace/worldbuilding/${DOC_ID}.md`,
        status: "active",
        content_status: "committed",
        revision: 3,
        created_at: "2026-07-22T00:00:00Z",
        updated_at: "2026-07-22T00:00:00Z",
        source_domain: "worldbuilding",
        document_class: "lore",
        authority_state: "reviewed",
        visibility_state: "internal",
      },
      markdown: "# Reopened Lore\n\nExact snapshot body.\n",
      content_sha256: "sha-reopened",
      file_fingerprint: "present",
      file_exists: true,
      loaded_revision: 3,
    });

    renderBuildPage();

    await waitFor(() => {
      expect(liveApi.getWorkspaceDocumentSnapshot).toHaveBeenCalledWith(DOC_ID);
    });
    expect(await screen.findByTestId("build-surface-shell")).toBeInTheDocument();
    await waitFor(() => {
      expectBuildSaveState("saved");
    });
    expect(liveApi.getWorkspaceDocumentSnapshot).toHaveBeenCalledTimes(1);
    expect(liveApi.getCommittedPageSnapshot).not.toHaveBeenCalled();
  });

  it("follows browser back/forward documentId changes", async () => {
    const otherId = "22222222-2222-4222-8222-222222222222";
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockImplementation(async (id: string) => ({
      schema_version: "dmb_workspace_document_snapshot_v1",
      record: {
        schema_version: "dmb_workspace_document_record_v1",
        document_id: id,
        title: id === DOC_ID ? "Doc A" : "Doc B",
        campaign_id: "eldyrwild",
        target_session: null,
        kind: "worldbuilding_source",
        target_relpath: `out/workspace/worldbuilding/${id}.md`,
        status: "active",
        content_status: "draft",
        revision: 1,
        created_at: "2026-07-22T00:00:00Z",
        updated_at: "2026-07-22T00:00:00Z",
        source_domain: "worldbuilding",
        document_class: "lore",
        authority_state: "draft",
        visibility_state: "internal",
      },
      markdown: `# ${id}\n`,
      content_sha256: `sha-${id}`,
      file_fingerprint: "absent",
      file_exists: false,
      loaded_revision: 1,
    }));

    window.history.pushState({}, "", `/build?documentId=${DOC_ID}`);
    renderBuildPage();
    await waitFor(() => {
      expect(screen.getByTestId("build-canvas-title")).toHaveTextContent("Doc A");
    });

    window.history.pushState({}, "", `/build?documentId=${otherId}`);
    window.dispatchEvent(new PopStateEvent("popstate"));
    await waitFor(() => {
      expect(screen.getByTestId("build-canvas-title")).toHaveTextContent("Doc B");
    });

    await act(async () => {
      window.history.pushState({}, "", "/build");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(await screen.findByTestId("build-surface-empty")).toBeInTheDocument();
    expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
  });

  it("recovers dirty local draft after switching A → B → A", async () => {
    const user = userEvent.setup();
    const records = [
      {
        schema_version: "dmb_workspace_document_record_v1" as const,
        document_id: DOC_ID,
        title: "Source A",
        campaign_id: "longmont-c1",
        target_session: null,
        kind: "worldbuilding_source" as const,
        target_relpath: `out/workspace/worldbuilding/${DOC_ID}.md`,
        status: "active" as const,
        content_status: "draft" as const,
        revision: 1,
        created_at: "2026-07-22T00:00:00Z",
        updated_at: "2026-07-22T00:00:00Z",
        source_domain: "worldbuilding" as const,
        document_class: "lore",
        authority_state: "draft" as const,
        visibility_state: "internal" as const,
      },
      {
        schema_version: "dmb_workspace_document_record_v1" as const,
        document_id: DOC_B,
        title: "Source B",
        campaign_id: "longmont-c2",
        target_session: null,
        kind: "worldbuilding_source" as const,
        target_relpath: `out/workspace/worldbuilding/${DOC_B}.md`,
        status: "active" as const,
        content_status: "draft" as const,
        revision: 1,
        created_at: "2026-07-22T00:00:00Z",
        updated_at: "2026-07-22T00:00:00Z",
        source_domain: "worldbuilding" as const,
        document_class: "lore",
        authority_state: "draft" as const,
        visibility_state: "internal" as const,
      },
    ];
    vi.mocked(liveApi.listWorkspacePageInventory).mockResolvedValue({ campaign_tags: [], next_before_updated_at: null, next_before_document_id: null,
      schema_version: "dmb_workspace_document_registry_v1",
      records,
    });
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockImplementation(async (id: string) => {
      const record = records.find((entry) => entry.document_id === id)!;
      return {
        schema_version: "dmb_workspace_document_snapshot_v1" as const,
        record,
        markdown: `# ${record.title}\n`,
        content_sha256: `sha-${id}`,
        file_fingerprint: "absent" as const,
        file_exists: false,
        loaded_revision: 1,
      };
    });

    const localA = buildInitialWorkspaceDocumentLocalState({
      documentId: DOC_ID,
      title: "Source A",
      campaignId: "longmont-c1",
      kind: "worldbuilding_source",
      targetSession: null,
      surface: "build",
      baseRevision: 1,
      baseContentSha256: `sha-${DOC_ID}`,
      starterContent: {
        type: "doc",
        content: [
          {
            type: "paragraph",
            content: [{ type: "text", text: "Alpha draft note" }],
          },
        ],
      },
    });
    localA.dirty = true;
    localA.exported_markdown = "# Source A\n\nAlpha draft note\n";
    window.localStorage.setItem(workspaceDocumentStorageKey(DOC_ID), JSON.stringify(localA));

    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&campaign=longmont-c1`);
    renderBuildPage();
    expect(await screen.findByTestId("build-markdown-editor")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByTestId("build-document-status")).toHaveTextContent(/Unsaved|dirty|local/i);
    });

    await user.click(screen.getByTestId("build-document-select"));
    await user.click(screen.getByRole("button", { name: "Pages", exact: true }));
    await user.click(screen.getByRole("button", { name: "Source B", exact: true }));
    await waitFor(() => {
      expect(screen.getByTestId("build-canvas-title")).toHaveTextContent("Source B");
    });

    await user.click(screen.getByTestId("build-document-select"));
    await user.click(screen.getByRole("button", { name: "Pages", exact: true }));
    await user.click(screen.getByRole("button", { name: "Source A", exact: true }));
    await waitFor(() => {
      expect(screen.getByTestId("build-canvas-title")).toHaveTextContent("Source A");
    });
    await waitFor(() => {
      expect(screen.getByTestId("build-document-status")).toHaveTextContent(/Unsaved|dirty|local/i);
    });
    const stored = JSON.parse(
      window.localStorage.getItem(workspaceDocumentStorageKey(DOC_ID)) ?? "{}",
    ) as { dirty?: boolean; exported_markdown?: string };
    expect(stored.dirty).toBe(true);
    expect(stored.exported_markdown).toContain("Alpha draft note");
  });

  it("PR380B: preserves graph pointer params when opening document from URL", async () => {
    window.history.pushState(
      {},
      "",
      `/build?documentId=${DOC_ID}&campaign=longmont-c2&graphNodeId=pc_caelynn&graphRevision=${session23WorldGraphRecapFixture.snapshot.revisionId}`,
    );
    const snapshot = buildLongmontSnapshot(DOC_ID, "Pointer source");
    const record = { ...snapshot.record, campaign_id: "longmont-c2" };
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({ ...snapshot, record });
    const completeObject = vi.spyOn(liveApi, "postWorldGraphCompleteObject").mockResolvedValue({
      schema: "dmb_world_graph_object_projection_v1",
      found: true,
      completeness: { status: "complete", truncatedFields: [] },
      snapshot: session23WorldGraphRecapFixture.snapshot,
      requestedNodeId: "pc_caelynn",
      resolvedNodeId: "pc_caelynn",
      node: session23WorldGraphRecapFixture.nodeViews.pc_caelynn,
      relatedNodes: [],
      semanticFingerprint: "fp-entry-fixture",
    });
    try {
      const { unmount } = renderBuildPage();
      expect(await screen.findByTestId("build-surface-shell")).toBeInTheDocument();
      await waitFor(() => expect(screen.getByTestId("build-graph-object-context")).toHaveTextContent("Caelynn"));
      expect(liveApi.getWorkspaceDocumentSnapshot).toHaveBeenCalledWith(DOC_ID);
      expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
      const params = new URLSearchParams(window.location.search);
      expect(params.get("documentId")).toBe(DOC_ID);
      expect(params.get("graphNodeId")).toBe("pc_caelynn");
      expect(params.get("graphRevision")).toBe(session23WorldGraphRecapFixture.snapshot.revisionId);
      expect(completeObject).toHaveBeenCalledTimes(1);
      expect(completeObject).toHaveBeenCalledWith({
        schema: "dmb_world_graph_object_projection_request_v1",
        worldId: "eldyrwild", campaignId: "longmont-c2", nodeId: "pc_caelynn",
        admissibility: "gm", revisionPin: session23WorldGraphRecapFixture.snapshot.revisionId,
        originSurface: "build", focus: { kind: "none", sessionId: null },
      });
      expect(liveApi.postWorldGraphProjection).not.toHaveBeenCalled();
      unmount();
      completeObject.mockClear();
      vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({
        ...snapshot, record: { ...record, world_id: "different-world" },
      });
      renderBuildPage();
      await waitFor(() => expect(screen.getByTestId("build-canvas-title")).toHaveTextContent("Pointer source"));
      await waitFor(() => expectBuildSaveState("saved"));
      expect(liveApi.getWorkspaceDocumentSnapshot).toHaveBeenLastCalledWith(DOC_ID);
      expect(screen.queryByTestId("build-graph-object-context")).not.toBeInTheDocument();
      expect(completeObject).not.toHaveBeenCalled();
      expect(liveApi.postWorldGraphProjection).not.toHaveBeenCalled();
      expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    } finally {
      completeObject.mockRestore();
    }
  });

  it.each([
    ["Rules Lawyer", "rules-lookup"],
    ["Statblocks", "statblock-workbench"],
  ])("opens %s directly from blank Build", async (label, projection) => {
    const user = userEvent.setup();
    window.history.replaceState({}, "", "/build");
    renderBuildPage();
    const toolbar = within(await screen.findByRole("navigation", { name: "Command board navigation" }));
    await user.click(await toolbar.findByRole("button", { name: "Toolbox" }));
    await user.click(await toolbar.findByRole("button", { name: label, exact: true }));
    await waitFor(() => expect(document.querySelector(".surface-projection-host")).toHaveAttribute("data-projection-key", projection));
    await user.keyboard("{Escape}");
    await waitFor(() => expect(toolbar.getByRole("button", {name:"Toolbox"})).toHaveFocus());
  });

  it("E5: Build Link node opens shared native inspection", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({
      schema_version: "dmb_workspace_document_snapshot_v1",
      record: {
        schema_version: "dmb_workspace_document_record_v1",
        document_id: DOC_ID,
        world_id: "eldyrwild",
        title: "Faction Notes",
        campaign_id: "longmont-c1",
        target_session: null,
        kind: "worldbuilding_source",
        target_relpath: `out/workspace/worldbuilding/${DOC_ID}.md`,
        status: "active",
        content_status: "draft",
        revision: 1,
        created_at: "2026-07-22T00:00:00Z",
        updated_at: "2026-07-22T00:00:00Z",
        source_domain: "worldbuilding",
        document_class: "faction",
        authority_state: "draft",
        visibility_state: "internal",
      },
      markdown: "# Faction Notes\n",
      content_sha256: "sha-faction",
      file_fingerprint: "absent",
      file_exists: false,
      loaded_revision: 1,
    });
    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&campaign=longmont-c1`);
    renderBuildPage();

    await user.click(await screen.findByRole("button", { name: "Toolbox" }));
    const linkNode = await screen.findByRole("button", { name: "Link existing node" });
    await waitFor(() => expect(linkNode).toBeEnabled());
    await user.click(linkNode);

    await waitFor(() => {
      expect(screen.getByTestId("build-reference-search-projection")).toBeInTheDocument();
    });
    const host = document.querySelector(".surface-projection-host");
    expect(host).toBeTruthy();
    expect(
      within(host as HTMLElement).getByRole("button", { name: "Find existing object" }),
    ).toHaveAttribute("aria-pressed", "true");

    await user.type(screen.getByRole("searchbox",{name:"Find an object"}), "glow");
    await user.click(screen.getByRole("button",{name:"ent:glowkindle",exact:true}));
    expect(await screen.findByRole("article",{name:"Reviewed object details"})).toHaveTextContent("ent:glowkindle");
    expect(liveApi.postWorldGraphProjection).not.toHaveBeenCalled();
  });

  it("E11: native object inspection and close leave dirty document authority unchanged", async () => {
    const user = userEvent.setup();
    const markdownBody = "# Faction Notes\n\nKeep this body intact.\n";
    const editorJson = {
      type: "doc",
      content: [
        {
          type: "heading",
          attrs: { level: 1 },
          content: [{ type: "text", text: "Dirty faction draft" }],
        },
      ],
    };
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({
      schema_version: "dmb_workspace_document_snapshot_v1",
      record: {
        schema_version: "dmb_workspace_document_record_v1",
        document_id: DOC_ID,
        world_id: "eldyrwild",
        title: "Faction Notes",
        campaign_id: "eldyrwild",
        target_session: null,
        kind: "worldbuilding_source",
        target_relpath: `out/workspace/worldbuilding/${DOC_ID}.md`,
        status: "active",
        content_status: "committed",
        revision: 2,
        created_at: "2026-07-22T00:00:00Z",
        updated_at: "2026-07-22T00:00:00Z",
        source_domain: "worldbuilding",
        document_class: "faction",
        authority_state: "draft",
        visibility_state: "internal",
      },
      markdown: markdownBody,
      content_sha256: "sha-faction-e11",
      file_fingerprint: "present",
      file_exists: true,
      loaded_revision: 2,
    });
    const local = buildInitialWorkspaceDocumentLocalState({
      documentId: DOC_ID,
      title: "Faction Notes",
      campaignId: "eldyrwild",
      kind: "worldbuilding_source",
      targetSession: null,
      surface: "build",
      baseRevision: 2,
      baseContentSha256: "sha-faction-e11",
      starterContent: editorJson,
    });
    local.dirty = true;
    local.exported_markdown = "# Dirty faction draft\n";
    local.tiptap_json = editorJson;
    window.localStorage.setItem(workspaceDocumentStorageKey(DOC_ID), JSON.stringify(local));

    let latestContext: BuildReferenceContextBinding | null = null;

    function AuthorityProbe() {
      const session = useMarkdownCanvasSession();
      return (
        <pre data-testid="authority-probe">
          {JSON.stringify({
            documentId: session.documentId,
            dirty: session.dirty,
            phase: session.phase,
            statusLabel: session.statusLabel,
            editorContent: session.editorContent,
            lastCommitReceipt: session.lastCommitReceipt,
            activeCommand: session.activeCommand,
            saveDisabled: session.saveDisabled,
          })}
        </pre>
      );
    }

    function InteractionProbe() {
      const interaction = useAgentInteraction();
      const binding = interaction.surfaceInteractionPublication?.projectionBindings.find(
        (entry) => entry.id === BUILD_REFERENCE_CONTEXT_BINDING_ID,
      );
      latestContext = (binding?.value as BuildReferenceContextBinding | undefined) ?? null;
      return null;
    }

    function readAuthoritySnapshot() {
      const probe = JSON.parse(screen.getByTestId("authority-probe").textContent || "{}") as {
        documentId: string;
        dirty: boolean;
        phase: string;
        statusLabel: string;
        editorContent: unknown;
        lastCommitReceipt: unknown;
        activeCommand: unknown;
        saveDisabled: boolean;
      };
      const storedRaw = window.localStorage.getItem(workspaceDocumentStorageKey(DOC_ID));
      expect(storedRaw).toBeTruthy();
      const stored = JSON.parse(storedRaw!) as {
        dirty: boolean;
        exported_markdown: string;
        base_revision: number;
        base_content_sha256: string;
        tiptap_json: unknown;
      };
      const saveButton = screen.queryByRole("button", { name: /^Save$/i });
      return {
        documentId: probe.documentId,
        dirty: probe.dirty,
        phase: probe.phase,
        statusLabel: probe.statusLabel,
        editorContent: probe.editorContent,
        lastCommitReceipt: probe.lastCommitReceipt,
        activeCommand: probe.activeCommand,
        saveDisabled: probe.saveDisabled,
        exportedMarkdown: stored.exported_markdown,
        baseRevision: stored.base_revision,
        baseDigest: stored.base_content_sha256,
        tiptapJson: stored.tiptap_json,
        prepareCalls: vi.mocked(liveApi.prepareTiptapMarkdownWrite).mock.calls.length,
        commitCalls: vi.mocked(liveApi.commitTiptapMarkdownWrite).mock.calls.length,
        saveControlDisabled: saveButton ? (saveButton as HTMLButtonElement).disabled : null,
        saveLabel: saveButton?.textContent ?? null,
      };
    }

    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&campaign=longmont-c1`);
    render(
      <AgentInteractionProvider>
        <MarkdownCanvasSessionProvider
          documentId={DOC_ID}
          surface={BUILD_MARKDOWN_CANVAS.surface}
          kind={BUILD_MARKDOWN_CANVAS.kind}
          saveConflictsWith={BUILD_SAVE_CONFLICTS_WITH}
        >
          <BuildReferenceCapability documentId={DOC_ID} />
          <BuildIngestToolbar documentId={DOC_ID} />
          <BuildSurfaceShell />
          <TestBuildLinkNode />
          <AuthorityProbe />
          <InteractionProbe />
        </MarkdownCanvasSessionProvider>
        <LegacyProjectionHostAdapter />
      </AgentInteractionProvider>,
    );

    await waitFor(() => {
      expect(JSON.parse(screen.getByTestId("authority-probe").textContent || "{}").statusLabel).toBe(
        "Unsaved local changes",
      );
    });
    const before = readAuthoritySnapshot();
    expect(before.dirty).toBe(true);
    expect(before.baseRevision).toBe(2);
    expect(before.baseDigest).toBe("sha-faction-e11");
    expect(before.lastCommitReceipt).toBeNull();
    expect(before.activeCommand).toBeNull();
    expect(before.prepareCalls).toBe(0);
    expect(before.commitCalls).toBe(0);
    expect(before.editorContent).toEqual(editorJson);

    await user.click(screen.getByRole("button", { name: "Link node" }));
    await waitFor(() => {
      expect(screen.getByTestId("build-reference-search-projection")).toBeInTheDocument();
    });
    await user.type(screen.getByRole("searchbox",{name:"Find an object"}), "glow");
    await user.click(screen.getByRole("button", { name: "ent:glowkindle", exact:true }));
    expect(await screen.findByRole("article",{name:"Reviewed object details"})).toHaveTextContent("ent:glowkindle");

    await user.click(screen.getByRole("button", { name: "Close toolbox" }));
    await waitFor(() => {
      expect(screen.queryByRole("article",{name:"Reviewed object details"})).not.toBeInTheDocument();
    });

    await waitFor(() => expect(latestContext?.worldId).toBe("eldyrwild"));
    const after = readAuthoritySnapshot();
    expect(after).toEqual(before);
  });

  it("E3: navbar Save commits dirty document via prepare/commit", async () => {
    const user = userEvent.setup();
    const dirtyMarkdown = "# Dirty faction draft\n";
    const editorJson = {
      type: "doc",
      content: [
        {
          type: "heading",
          attrs: { level: 1 },
          content: [{ type: "text", text: "Dirty faction draft" }],
        },
      ],
    };
    const snapshot = buildLongmontSnapshot(DOC_ID, "Faction Notes", "# Faction Notes\n\nKeep this body intact.\n");

    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshot);
    vi.mocked(liveApi.postWorldGraphProjection).mockResolvedValue(graphProjectionWithGlowkindle());

    const local = buildInitialWorkspaceDocumentLocalState({
      documentId: DOC_ID,
      title: "Faction Notes",
      campaignId: "longmont-c1",
      kind: "worldbuilding_source",
      targetSession: null,
      surface: "build",
      baseRevision: 2,
      baseContentSha256: snapshot.content_sha256,
      starterContent: editorJson,
    });
    local.dirty = true;
    local.exported_markdown = dirtyMarkdown;
    local.tiptap_json = editorJson;
    window.localStorage.setItem(workspaceDocumentStorageKey(DOC_ID), JSON.stringify(local));

    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_ID,
      title: "Faction Notes",
      target_relpath: snapshot.record.target_relpath,
      target_display_path: snapshot.record.target_relpath,
      registry_revision: 2,
      file_exists: true,
      writer_ok: true,
      writer_phase: "prepare",
      writer_confirm_token: "confirm-token",
      writer_diff: "+dirty\n",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_ID,
      title: "Faction Notes",
      target_relpath: snapshot.record.target_relpath,
      target_display_path: snapshot.record.target_relpath,
      registry_revision: 3,
      committed_revision: 3,
      committed_record: {
        ...snapshot.record,
        revision: 3,
        content_status: "committed",
      },
      normalized_content_sha256: "sha-committed-e3",
      writer_ok: true,
      bytes_written: 42,
      file_fingerprint: "fp-committed-e3",
      diagnostics: [],
    });

    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&campaign=longmont-c1`);
    const { unmount } = renderBuildPage();

    await waitFor(() => {
      expectBuildSaveState("unsaved");
    });
    expect(screen.queryByTestId("build-save-button")).not.toBeInTheDocument();

    await user.click(
      screen.getByTestId("build-navbar-save"),
    );

    await waitFor(() => {
      expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
      expect(liveApi.commitTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
    });
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({ document_id: DOC_ID }),
    );

    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({
      ...snapshot,
      markdown: dirtyMarkdown,
      content_sha256: "sha-committed-e3",
      loaded_revision: 3,
      record: {
        ...snapshot.record,
        revision: 3,
        content_status: "committed",
      },
    });

    unmount();
    renderBuildPage();

    await waitFor(() => {
      expectBuildSaveState("saved");
    });
    expect(liveApi.getWorkspaceDocumentSnapshot).toHaveBeenCalledWith(DOC_ID);
  });

  it("E3 StrictMode: toolbar Save still commits once after effect rehearsal", async () => {
    const user = userEvent.setup();
    const dirtyMarkdown = "# StrictMode dirty draft\n";
    const editorJson = {
      type: "doc",
      content: [
        {
          type: "heading",
          attrs: { level: 1 },
          content: [{ type: "text", text: "StrictMode dirty draft" }],
        },
      ],
    };
    const snapshot = buildLongmontSnapshot(DOC_ID, "Faction Notes", "# Faction Notes\n\nKeep this body intact.\n");

    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshot);
    vi.mocked(liveApi.postWorldGraphProjection).mockResolvedValue(graphProjectionWithGlowkindle());

    const local = buildInitialWorkspaceDocumentLocalState({
      documentId: DOC_ID,
      title: "Faction Notes",
      campaignId: "longmont-c1",
      kind: "worldbuilding_source",
      targetSession: null,
      surface: "build",
      baseRevision: 2,
      baseContentSha256: snapshot.content_sha256,
      starterContent: editorJson,
    });
    local.dirty = true;
    local.exported_markdown = dirtyMarkdown;
    local.tiptap_json = editorJson;
    window.localStorage.setItem(workspaceDocumentStorageKey(DOC_ID), JSON.stringify(local));

    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_ID,
      title: "Faction Notes",
      target_relpath: snapshot.record.target_relpath,
      target_display_path: snapshot.record.target_relpath,
      registry_revision: 2,
      file_exists: true,
      writer_ok: true,
      writer_phase: "prepare",
      writer_confirm_token: "confirm-token-strict",
      writer_diff: "+strict\n",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_ID,
      title: "Faction Notes",
      target_relpath: snapshot.record.target_relpath,
      target_display_path: snapshot.record.target_relpath,
      registry_revision: 3,
      committed_revision: 3,
      committed_record: {
        ...snapshot.record,
        revision: 3,
        content_status: "committed",
      },
      normalized_content_sha256: "sha-committed-strict",
      writer_ok: true,
      bytes_written: 42,
      file_fingerprint: "fp-committed-strict",
      diagnostics: [],
    });

    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&campaign=longmont-c1`);
    render(
      <StrictMode>
        <AgentInteractionProvider>
          <SurfaceContextProvider>
            <PeekRegionProvider>
              <BuildSurfacePage />
              <LegacyProjectionHostAdapter />
            </PeekRegionProvider>
          </SurfaceContextProvider>
        </AgentInteractionProvider>
      </StrictMode>,
    );

    await waitFor(() => {
      expectBuildSaveState("unsaved");
    });

    await user.click(
      screen.getByTestId("build-navbar-save"),
    );

    await waitFor(() => {
      expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
      expect(liveApi.commitTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
    });
    expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
      expect.objectContaining({ document_id: DOC_ID }),
    );
  });

  it("E4: native inspection failure leaves canvas dirty with toolbar Save available", async () => {
    const editorJson = {
      type: "doc",
      content: [{ type: "paragraph", content: [{ type: "text", text: "Dirty draft" }] }],
    };
    const snapshot = buildLongmontSnapshot(DOC_ID, "Faction Notes");

    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshot);
    vi.mocked(liveApi.postWorldGraphProjection).mockRejectedValue(new Error("graph projection unavailable"));

    const local = buildInitialWorkspaceDocumentLocalState({
      documentId: DOC_ID,
      title: "Faction Notes",
      campaignId: "longmont-c1",
      kind: "worldbuilding_source",
      targetSession: null,
      surface: "build",
      baseRevision: 2,
      baseContentSha256: snapshot.content_sha256,
      starterContent: editorJson,
    });
    local.dirty = true;
    local.exported_markdown = "Dirty draft\n";
    local.tiptap_json = editorJson;
    window.localStorage.setItem(workspaceDocumentStorageKey(DOC_ID), JSON.stringify(local));

    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&campaign=longmont-c1`);
    renderBuildPage();

    await waitFor(() => {
      expect(screen.getByTestId("build-surface-shell")).toBeInTheDocument();
      expect(screen.getByTestId("build-markdown-editor")).toBeInTheDocument();
      expectBuildSaveState("unsaved");
    });

    const stored = JSON.parse(
      window.localStorage.getItem(workspaceDocumentStorageKey(DOC_ID)) || "{}",
    ) as { dirty: boolean; exported_markdown: string };
    expect(stored.dirty).toBe(true);
    expect(stored.exported_markdown).toBe("Dirty draft\n");

    expect(
      screen.getByTestId("build-navbar-save"),
    ).toBeInTheDocument();
  });

  it("E6: switching from document A to B clears the reviewed object and rebinds reference context", async () => {
    const user = userEvent.setup();
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockImplementation(async (id: string) =>
      buildLongmontSnapshot(id, id === DOC_ID ? "Doc A" : "Doc B"),
    );
    vi.mocked(liveApi.postWorldGraphProjection).mockResolvedValue(graphProjectionWithGlowkindle());

    let latestContext: BuildReferenceContextBinding | null = null;

    function PublicationProbe() {
      const { surfaceInteractionPublication } = useAgentInteraction();
      const binding = surfaceInteractionPublication?.projectionBindings.find(
        (entry) => entry.id === BUILD_REFERENCE_CONTEXT_BINDING_ID,
      );
      latestContext = (binding?.value as BuildReferenceContextBinding | undefined) ?? null;
      return null;
    }

    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&campaign=longmont-c1`);
    render(
      <AgentInteractionProvider>
        <SurfaceContextProvider>
          <PeekRegionProvider>
            <BuildSurfacePage />
            <LegacyProjectionHostAdapter />
            <PublicationProbe />
            <TestBuildLinkNode />
          </PeekRegionProvider>
        </SurfaceContextProvider>
      </AgentInteractionProvider>,
    );

    await waitFor(() => {
      expect(latestContext?.documentId).toBe(DOC_ID);
    });

    await user.click(screen.getByRole("button", { name: "Link node" }));
    await waitFor(() => {
      expect(screen.getByTestId("build-reference-search-projection")).toBeInTheDocument();
    });
    await user.type(screen.getByRole("searchbox",{name:"Find an object"}), "glow");
    await user.click(screen.getByRole("button", { name: "ent:glowkindle", exact:true }));
    expect(await screen.findByRole("article",{name:"Reviewed object details"})).toHaveTextContent("ent:glowkindle");

    window.history.pushState({}, "", `/build?documentId=${DOC_B}&campaign=longmont-c1`);
    window.dispatchEvent(new PopStateEvent("popstate"));

    await waitFor(() => {
      expect(screen.getByTestId("build-canvas-title")).toHaveTextContent("Doc B");
    });
    await waitFor(() => {
      expect(latestContext?.documentId).toBe(DOC_B);
    });
    expect(screen.queryByRole("article",{name:"Reviewed object details"})).not.toBeInTheDocument();

    expect(liveApi.prepareTiptapMarkdownWrite).not.toHaveBeenCalled();
    expect(liveApi.commitTiptapMarkdownWrite).not.toHaveBeenCalled();
  });

  it("dirty rename → Save → hard reopen keeps new title and body", async () => {
    const user = userEvent.setup();
    const dirtyMarkdown = "The western warehouse is empty during festival season.\n";
    const editorJson = {
      type: "doc",
      content: [
        {
          type: "paragraph",
          content: [{ type: "text", text: "The western warehouse is empty during festival season." }],
        },
      ],
    };
    const snapshot = buildLongmontSnapshot(DOC_ID, "Ironveil Property", "# Ironveil Property\n");

    vi.mocked(liveApi.listWorkspacePageInventory).mockResolvedValue({ campaign_tags: [], next_before_updated_at: null, next_before_document_id: null,
      schema_version: "dmb_workspace_document_registry_v1",
      records: [snapshot.record],
    });
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshot);
    vi.mocked(liveApi.postWorldGraphProjection).mockResolvedValue(graphProjectionWithGlowkindle());

    const local = buildInitialWorkspaceDocumentLocalState({
      documentId: DOC_ID,
      title: "Ironveil Property",
      campaignId: "longmont-c1",
      kind: "worldbuilding_source",
      targetSession: null,
      surface: "build",
      baseRevision: 2,
      baseContentSha256: snapshot.content_sha256,
      starterContent: editorJson,
    });
    local.dirty = true;
    local.exported_markdown = dirtyMarkdown;
    local.tiptap_json = editorJson;
    window.localStorage.setItem(workspaceDocumentStorageKey(DOC_ID), JSON.stringify(local));

    // Hold registry refresh so the list stays stale after rename; selector must overlay live title.
    let resolveList: ((value: Awaited<ReturnType<typeof liveApi.listWorkspacePageInventory>>) => void) | null =
      null;
    let listCalls = 0;
    vi.mocked(liveApi.listWorkspacePageInventory).mockImplementation(() => {
      listCalls += 1;
      if (listCalls === 1) {
        return Promise.resolve({
          campaign_tags: [], next_before_updated_at: null, next_before_document_id: null,
          schema_version: "dmb_workspace_document_registry_v1",
          records: [snapshot.record],
        });
      }
      return new Promise((resolve) => {
        resolveList = resolve;
      });
    });

    vi.mocked(liveApi.updateWorkspaceDocumentMetadata).mockResolvedValue({
      ...snapshot.record,
      title: "Ironveil Manufactory Grounds",
      revision: 3,
    });

    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&campaign=longmont-c1`);
    const { unmount } = renderBuildPage();

    await waitFor(() => {
      expectBuildSaveState("unsaved");
    });
    const heading = screen.getByRole("heading", { name: "Ironveil Property", level: 1 });
    const header = heading.closest("header")!;
    expect(header).toHaveAccessibleName("Document title");
    expect(screen.getByTestId("build-markdown-editor")).not.toContainElement(heading);
    expect(within(header).getByTestId("build-document-rename-open")).not.toBeDisabled();

    await user.click(screen.getByTestId("build-document-rename-open"));
    const titleInput = screen.getByTestId("build-document-rename-title");
    await user.clear(titleInput);
    await user.type(titleInput, "Ironveil Manufactory Grounds");
    await user.click(screen.getByTestId("build-document-rename-submit"));

    await waitFor(() => {
      expect(liveApi.updateWorkspaceDocumentMetadata).toHaveBeenCalledWith(
        DOC_ID,
        expect.objectContaining({
          title: "Ironveil Manufactory Grounds",
          expected_revision: 2,
        }),
      );
    });
    await waitFor(() => {
      expect(screen.getByTestId("build-canvas-title")).toHaveTextContent("Ironveil Manufactory Grounds");
    });
    // Stale list still held — selector must already show Canvas title.
    fireEvent.click(screen.getByTestId("build-document-select"));
    expect(
      within(screen.getByRole("dialog", { name: "Switch Build document" })).getByRole("button", {
        name: "Ironveil Manufactory Grounds",
      }),
    ).toBeInTheDocument();
    expectBuildSaveState("unsaved");

    vi.mocked(liveApi.prepareTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_prepare_v1",
      document_id: DOC_ID,
      title: "Ironveil Manufactory Grounds",
      target_relpath: snapshot.record.target_relpath,
      target_display_path: snapshot.record.target_relpath,
      registry_revision: 3,
      file_exists: true,
      writer_ok: true,
      writer_phase: "prepare",
      writer_confirm_token: "confirm-token",
      writer_diff: "+dirty\n",
      warnings: [],
      diagnostics: [],
    });
    vi.mocked(liveApi.commitTiptapMarkdownWrite).mockResolvedValue({
      schema_version: "dmb_tiptap_markdown_write_commit_v1",
      document_id: DOC_ID,
      title: "Ironveil Manufactory Grounds",
      target_relpath: snapshot.record.target_relpath,
      target_display_path: snapshot.record.target_relpath,
      registry_revision: 4,
      committed_revision: 4,
      committed_record: {
        ...snapshot.record,
        title: "Ironveil Manufactory Grounds",
        revision: 4,
        content_status: "committed",
      },
      normalized_content_sha256: "sha-renamed-saved",
      writer_ok: true,
      bytes_written: 64,
      file_fingerprint: "fp-renamed-saved",
      diagnostics: [],
    });

    await user.click(
      screen.getByTestId("build-navbar-save"),
    );

    await waitFor(() => {
      expect(liveApi.prepareTiptapMarkdownWrite).toHaveBeenCalledWith(
        expect.objectContaining({
          document_id: DOC_ID,
          expected_revision: 3,
        }),
      );
      expect(liveApi.commitTiptapMarkdownWrite).toHaveBeenCalledTimes(1);
    });

    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({
      ...snapshot,
      markdown: dirtyMarkdown,
      content_sha256: "sha-renamed-saved",
      file_fingerprint: "fp-renamed-saved",
      loaded_revision: 4,
      record: {
        ...snapshot.record,
        title: "Ironveil Manufactory Grounds",
        revision: 4,
        content_status: "committed",
      },
    });
    vi.mocked(liveApi.listWorkspacePageInventory).mockResolvedValue({ campaign_tags: [], next_before_updated_at: null, next_before_document_id: null,
      schema_version: "dmb_workspace_document_registry_v1",
      records: [
        {
          ...snapshot.record,
          title: "Ironveil Manufactory Grounds",
          revision: 4,
          content_status: "committed",
        },
      ],
    });

    unmount();
    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&campaign=longmont-c1`);
    renderBuildPage();

    await waitFor(() => {
      expect(screen.getByTestId("build-canvas-title")).toHaveTextContent("Ironveil Manufactory Grounds");
      expectBuildSaveState("saved");
      expect(screen.getByRole("heading", { name: "Ironveil Manufactory Grounds", level: 1 })).toBeVisible();
    });
    expect(await screen.findByTestId("build-markdown-editor")).toHaveTextContent(
      /western warehouse is empty during festival season/i,
    );

    // Avoid leaking the held list promise.
    resolveList?.({
      campaign_tags: [], next_before_updated_at: null, next_before_document_id: null,
      schema_version: "dmb_workspace_document_registry_v1",
      records: [
        {
          ...snapshot.record,
          title: "Ironveil Manufactory Grounds",
          revision: 4,
          content_status: "committed",
        },
      ],
    });
  });

  it("rename does not cold-reload native object inspection", async () => {
    const user = userEvent.setup();
    const snapshot = buildLongmontSnapshot(DOC_ID, "Ironveil Property");
    vi.mocked(liveApi.listWorkspacePageInventory).mockResolvedValue({ campaign_tags: [], next_before_updated_at: null, next_before_document_id: null,
      schema_version: "dmb_workspace_document_registry_v1",
      records: [snapshot.record],
    });
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshot);
    vi.mocked(liveApi.postWorldGraphProjection).mockResolvedValue(graphProjectionWithGlowkindle());
    vi.mocked(liveApi.updateWorkspaceDocumentMetadata).mockResolvedValue({
      ...snapshot.record,
      title: "Ironveil Manufactory Grounds",
      revision: 3,
    });

    window.history.pushState({}, "", `/build?documentId=${DOC_ID}&campaign=longmont-c1`);
    renderBuildPage({ withProjectionLauncher: true });

    await waitFor(() => expect(screen.getByTestId("build-surface-shell")).toBeInTheDocument());
    await waitFor(() => expect(screen.getByTestId("build-markdown-editor")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: "Link node" }));
    await waitFor(() => {
      expect(screen.getByTestId("build-reference-search-projection")).toBeInTheDocument();
    });
    await screen.findByRole("searchbox",{name:"Find an object"});
    const projectionCallsBefore = vi.mocked(liveApi.getNativeGraphObjects).mock.calls.length;
    expect(projectionCallsBefore).toBeGreaterThan(0);

    await user.click(screen.getByTestId("build-document-rename-open"));
    const titleInput = screen.getByTestId("build-document-rename-title");
    await user.clear(titleInput);
    await user.type(titleInput, "Ironveil Manufactory Grounds");
    await user.click(screen.getByTestId("build-document-rename-submit"));

    await waitFor(() => {
      expect(screen.getByTestId("build-canvas-title")).toHaveTextContent("Ironveil Manufactory Grounds");
    });
    expect(vi.mocked(liveApi.getNativeGraphObjects).mock.calls.length).toBe(projectionCallsBefore);

    await user.type(screen.getByRole("searchbox",{name:"Find an object"}), "glow");
    await user.click(screen.getByRole("button", { name: "ent:glowkindle", exact:true }));
    expect(await screen.findByRole("article",{name:"Reviewed object details"})).toHaveTextContent("ent:glowkindle");
  });

  it.each(["clean", "dirty", "typing during read", "switch World"])(
    "handles a conversation receipt in the mounted Build editor (%s)", async scenario => {
      const {observeDocumentReceipt} = await import("../agentInteraction/documentReceipt");
      const auth = await import("../auth/HostedAuthGate");
      const {buildPageStorage,buildDraftScope} = await import("./buildStudioActions");
      const user = vi.spyOn(auth,"useHostedAuthStatus").mockReturnValue({
        status:"authenticated",subject:"owner",displayName:null,
      });
      const hostedWorld = vi.spyOn(liveApi,"getHostedWorldContainer").mockImplementation(async world => ({
        schema_version:"dmb_world_container_record_v1",world_id:world,name:world,source_root_relpath:"",created_at:"",
      }));
      const snapshot = (text:string, revision:number, world="eldyrwild") => {
        const page = buildLongmontSnapshot(DOC_ID,"Watch",text);
        page.record.world_id = world;
        page.record.revision = page.loaded_revision = revision;
        page.content_sha256 = page.committed_content_sha256 = "sha-"+text;
        return page;
      };
      const original = snapshot("Dusk",2);
      const world = original.record.world_id;
      const read = vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(original);
      const notice = {world,documentId:DOC_ID,turn:crypto.randomUUID(),undone:false};
      const open = (id:string) => {
        window.history.replaceState({}, "", "/build?world="+id+"&documentId="+DOC_ID);
        return renderBuildPage({managedWorld:true});
      };
      try {
        const view = open(world);
        const canvas = await screen.findByTestId("build-markdown-editor");
        await waitFor(()=>expect(canvas).toHaveTextContent("Dusk"));
        const editor = (canvas.querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
        const type = () => act(()=>{editor.commands.insertContentAt(1,"Private ");});
        read.mockClear();
        if (scenario==="dirty") type();
        let finish!: (value:typeof original)=>void;
        read.mockResolvedValue(snapshot("Dawn",3)).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
        act(()=>observeDocumentReceipt(notice));
        expect(read).toHaveBeenCalledTimes(scenario==="dirty"?0:1);
        if (scenario==="typing during read") type();
        if (scenario==="switch World") {
          view.unmount();
          read.mockResolvedValue(snapshot("Elsewhere",2,"elsewhere"));
          open("elsewhere");
          await screen.findByText("Elsewhere");
        }
        if (scenario!=="dirty") await act(async()=>{finish(snapshot("Dawn",3));});
        if (scenario==="clean") {
          await screen.findByText("Dawn");
          expect(screen.getByTestId("build-markdown-editor")).toHaveTextContent("Dawn");
          read.mockClear().mockResolvedValue(snapshot("Dusk",4));
          act(()=>observeDocumentReceipt({...notice,undone:true}));
          expect(read).toHaveBeenCalledTimes(1);
          expect(read.mock.calls[0][0]).toBe(DOC_ID);
          await waitFor(()=>expect(screen.getByTestId("build-markdown-editor")).toHaveTextContent("Dusk"));
        } else if (scenario==="switch World") {
          read.mockClear();
          act(()=>observeDocumentReceipt({...notice,undone:true}));
          expect(read).not.toHaveBeenCalled();
          expect(screen.getByTestId("build-markdown-editor")).toHaveTextContent("Elsewhere");
        } else {
          read.mockClear();
          act(()=>observeDocumentReceipt({...notice,undone:true}));
          expect(read).not.toHaveBeenCalled();
          const storage = buildPageStorage(buildDraftScope("authenticated","owner",world));
          await waitFor(()=>expect(storage.getItem(workspaceDocumentStorageKey(DOC_ID))).toContain("Private"));
          expect(canvas).toHaveTextContent("Private Dusk");
          expect(editor.isDestroyed).toBe(false);
        }
      } finally { read.mockReset(); user.mockRestore(); hostedWorld.mockRestore(); }
    });

  it("isolates a saved page and its recovery copies by hosted account and World", async () => {
    const auth = await import("../auth/HostedAuthGate");
    const {buildPageStorage,buildDraftScope} = await import("./buildStudioActions");
    const user = vi.spyOn(auth,"useHostedAuthStatus");
    const snapshot = buildLongmontSnapshot(DOC_ID,"Watch","# Watch posts");
    const world = snapshot.record.world_id;
    const owner = buildPageStorage(buildDraftScope("authenticated","first",world));
    const foreign = buildPageStorage(buildDraftScope("authenticated","second",world));
    const elsewhere = buildPageStorage(buildDraftScope("authenticated","first","elsewhere"));
    const key = workspaceDocumentStorageKey(DOC_ID);
    localStorage.setItem(key,"unassigned bytes");
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue(snapshot);
    const hostedWorld = vi.spyOn(liveApi,"getHostedWorldContainer").mockResolvedValue({
      schema_version:"dmb_world_container_record_v1",world_id:world,name:world,source_root_relpath:"",created_at:"",
    });
    async function open(subject:string) {
      user.mockReturnValue({status:"authenticated",subject,displayName:null});
      window.history.replaceState({}, "", "/build?world="+world+"&documentId="+DOC_ID);
      const view = renderBuildPage({managedWorld:true});
      const canvas = await screen.findByTestId("build-markdown-editor");
      await waitFor(()=>expect(canvas).toHaveTextContent("Watch posts"));
      return {view,canvas};
    }
    try {
      const first = await open("first");
      const editor = (first.canvas.querySelector(".ProseMirror") as HTMLElement & {editor:Editor}).editor;
      act(()=>{editor.commands.insertContentAt(1,"Private ");});
      await waitFor(()=>expect(owner.getItem(key)).toContain("Private"));
      first.view.unmount();
      for (const suffix of [".protected-layout.v1",".recovery.v2",".conflict-copies.v1"]) {
        owner.setItem(key+suffix,"Private");
        foreign.removeItem(key+suffix);
        expect(elsewhere.getItem(key+suffix)).toBeNull();
        expect(foreign.getItem(key+suffix)).toBeNull();
        expect(owner.getItem(key+suffix)).toBe("Private");
        owner.removeItem(key+suffix);
      }
      const second = await open("second");
      expect(second.canvas).not.toHaveTextContent("Private");
      second.view.unmount();
      expect((await open("first")).canvas).toHaveTextContent("Private");
      expect(localStorage.getItem(key)).toBe("unassigned bytes");
    } finally { user.mockRestore(); hostedWorld.mockRestore(); }
  });

  it("keeps a trailing line break in a Build draft across reload until typing resumes", async () => {
    vi.stubEnv("VITE_BUILD_AUTOSAVE","true");
    vi.stubEnv("VITE_BUILD_AUTHORING","1");
    vi.stubEnv("VITE_BUILD_RECEIPTS","1");
    const host = document.createElement("div");
    document.body.appendChild(host);
    const open = () => render(<AgentInteractionProvider><SurfaceContextProvider><PeekRegionProvider>
      <BuildEmptyLanding authenticated worldId="elderwyld" draftScope="temporary-break" saving={false}
        actionsHost={host} loadStatus="empty"/>
    </PeekRegionProvider></SurfaceContextProvider></AgentInteractionProvider>);
    try {
      const target = vi.spyOn(await import("../agentInteraction/workingTarget"), "useWorkingTarget");
      const first = open();
      const body = async () => await screen.findByRole("textbox",{name:"Page text"}) as HTMLElement & {editor:Editor};
      const original = await body();
      act(() => { original.editor.chain().insertContent("First line").setHardBreak().run(); });
      expect(screen.getByText(/trailing hard break/)).toBeVisible();
      expect(target.mock.calls.at(-1)?.[0].populated).toBe(true);
      target.mockRestore();
      first.unmount();
      open();
      const restored = await body();
      expect(restored.editor.state.doc.lastChild?.lastChild?.type.name).toBe("hardBreak");
      expect(screen.getByRole("button",{name:"Create page"})).toBeDisabled();
      expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
      act(() => { restored.editor.commands.insertContentAt(restored.editor.state.doc.content.size - 1, "Next line"); });
      expect(screen.queryByText(/trailing hard break/)).toBeNull();
      expect(restored).toHaveTextContent("Next line");
    } finally { host.remove(); vi.unstubAllEnvs(); }
  });

  it.each(["empty","error"] as const)("offers explicit creation for a restored draft without replay (%s)", async status => {
    vi.stubEnv("VITE_BUILD_AUTOSAVE","true");
    vi.stubEnv("VITE_BUILD_AUTHORING","1");
    vi.stubEnv("VITE_BUILD_RECEIPTS","1");
    const host = document.createElement("div");
    document.body.appendChild(host);
    const open = () => render(<AgentInteractionProvider><SurfaceContextProvider><PeekRegionProvider>
      <BuildEmptyLanding authenticated worldId="elderwyld" draftScope={"restore-"+status} saving={false}
        actionsHost={host} loadStatus={status}/>
    </PeekRegionProvider></SurfaceContextProvider></AgentInteractionProvider>);
    try {
      const first = open();
      const body = await screen.findByRole("textbox",{name:"Page text"}) as HTMLElement & {editor:Editor};
      act(()=>{body.editor.commands.insertContent("Remember this well.")});
      first.unmount();
      open();
      expect(await screen.findByText("Remember this well.")).toBeVisible();
      await act(async()=>{await new Promise(resolve=>setTimeout(resolve,1100));});
      expect(screen.getByRole("button",{name:"Create page"})).toBeEnabled();
      expect(liveApi.createWorkspaceDocument).not.toHaveBeenCalled();
    } finally { host.remove(); vi.unstubAllEnvs(); }
  });

  it("creates an unclassified enrolled World page and transfers prose without asking for Save", async () => {
    const auth = await import("../auth/HostedAuthGate");
    const user = vi.spyOn(auth,"useHostedAuthStatus").mockReturnValue({status:"authenticated",subject:"author",displayName:null});
    vi.stubEnv("VITE_BUILD_AUTOSAVE","true");
    const world = "elderwyld";
    vi.spyOn(liveApi,"getHostedWorldContainer").mockResolvedValue({schema_version:"dmb_world_container_record_v1",
      world_id:world,name:world,source_root_relpath:"",created_at:""});
    window.history.replaceState({}, "", "/build?world="+world+"&localDraft=garden");
    mockUntitledDraftCreate(DOC_ID, world);
    const snapshot = await liveApi.getWorkspaceDocumentSnapshot(DOC_ID);
    const record = {...snapshot.record,world_id:world,title:"Garden",require_processing_intent:true,document_class:null};
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...snapshot,record});
    vi.mocked(liveApi.createWorkspaceDocument).mockResolvedValue(record);
    try {
      renderBuildPage({managedWorld:true});
      await screen.findByRole("button",{name:"Switch World: "+world});
      fireEvent.change(await screen.findByRole("textbox",{name:"Page title"}),{target:{value:"Garden"}});
      const editable = await screen.findByRole("textbox",{name:"Page text"}) as HTMLElement & {editor:Editor};
      act(()=>{editable.editor.commands.insertContent("A hidden well.")});
      fireEvent.click(screen.getByRole("button",{name:"Create page"}));
      await waitFor(()=>expect(screen.getByTestId("build-markdown-editor")).toHaveTextContent("A hidden well."));
      const [request] = vi.mocked(liveApi.createWorkspaceDocument).mock.calls[0];
      expect(request).toMatchObject({require_processing_intent:true,world_id:world});
      expect(request.document_class).toBeUndefined();
      expect(screen.queryByTestId("build-navbar-save")).not.toBeInTheDocument();
    } finally {user.mockRestore(); vi.unstubAllEnvs();}
  });

  it.each(["open", "switch", "changed"])("reuses the World allocation after reload and keeps edits during first save (%s)", async outcome => {
    const auth = await import("../auth/HostedAuthGate");
    const { composerDraftStorageKey } = await import("../agentInteraction/conversationComposerDrafts");
    const user = vi.spyOn(auth,"useHostedAuthStatus").mockReturnValue({status:"authenticated",subject:"first",displayName:null});
    const world = "elderwyld";
    const key = composerDraftStorageKey(world);
    const { buildDraftKey, buildUnsavedStarterPrefix } = await import("./buildStudioActions");
    const local = (id:string) => "build:" + buildUnsavedStarterPrefix + buildDraftKey("authenticated","first",world,id);
    const other = local("other");
    sessionStorage.setItem(key, JSON.stringify({schema:"dmb_conversation_composer_drafts_v1",world_id:world,
      drafts:{[other]:"Separate note",[local("keeper")]:"Still typing","plan:unsaved":"Adventure"}}));
    vi.spyOn(liveApi,"getHostedWorldContainer").mockResolvedValue({schema_version:"dmb_world_container_record_v1",
      world_id:world,name:world,source_root_relpath:"",created_at:""});
    window.history.replaceState({}, "", "/build?world="+world+"&localDraft=keeper");
    mockUntitledDraftCreate(DOC_ID, world);
    const snapshot = await liveApi.getWorkspaceDocumentSnapshot(DOC_ID);
    const record = {...snapshot.record,world_id:world,title:"Keeper"};
    vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...snapshot,record});
    let resolve!: (value:typeof record)=>void;
    const pending = new Promise<typeof record>(done => {resolve=done;});
    const create = vi.mocked(liveApi.createWorkspaceDocument).mockRejectedValueOnce(new Error("Reply lost")).mockReturnValueOnce(pending);
    const save = () => screen.getByRole("button",{name:"Save page"});
    try {
      const first = renderBuildPage({managedWorld:true});
      await screen.findByRole("button",{name:"Switch World: "+world});
      fireEvent.change(await screen.findByRole("textbox",{name:"Page title"}),{target:{value:"Keeper"}});
      fireEvent.click(save());
      await waitFor(()=>expect(create).toHaveBeenCalledTimes(1));
      const request = create.mock.calls[0][0];
      expect(request.first_save_id).toMatch(/^[a-f0-9-]{36}$/);
      expect(await screen.findByText(/Reply lost/)).toHaveTextContent("same title");
      expect(window.location.search).toContain("localDraft=keeper");
      first.unmount();
      renderBuildPage({managedWorld:true});
      await screen.findByRole("button",{name:"Switch World: "+world});
      await screen.findByRole("textbox",{name:"Page text"});
      fireEvent.click(save());
      await waitFor(()=>expect(create).toHaveBeenCalledTimes(2));
      expect(create.mock.calls[1][0]).toEqual(request);
      const body = screen.getByRole("textbox",{name:"Page text"}) as HTMLElement & {editor:Editor};
      act(()=>{body.editor.commands.insertContent("The keeper waits.");});
      if (outcome === "switch") {
        act(() => {
          window.history.replaceState({}, "", "/build?world=elderwyld&localDraft=other");
          window.dispatchEvent(new PopStateEvent("popstate"));
        });
      } else if (outcome === "changed") {
        vi.mocked(liveApi.getWorkspaceDocumentSnapshot).mockResolvedValue({...snapshot,record,loaded_revision:2});
      }
      await act(async()=>{resolve(record);await pending;});
      if (outcome !== "open") {
        if (outcome === "switch") {
          expect(window.location.search).toContain("localDraft=other");
          expect(screen.getByRole("textbox",{name:"Page title"})).toHaveValue("");
        } else {
          expect(await screen.findByText(/draft or saved page changed/)).toBeVisible();
          expect(body).toHaveTextContent("The keeper waits.");
        }
        expect(JSON.parse(sessionStorage.getItem(key)!).drafts[local("keeper")]).toBe("Still typing");
        return;
      }
      await waitFor(()=>expect(screen.getByTestId("build-markdown-editor")).toHaveTextContent("The keeper waits."));
      expect(JSON.parse(sessionStorage.getItem(key)!).drafts).toEqual({[other]:"Separate note",["build:"+DOC_ID]:"Still typing","plan:unsaved":"Adventure"});
    } finally { user.mockRestore(); }
  });

  it("keeps the same local page ID separate across Worlds, accounts and unassigned storage", async () => {
    const auth = await import("../auth/HostedAuthGate");
    const {buildDraftKey,buildUnsavedStarterPrefix,retainBuildDraft} = await import("./buildStudioActions");
    const user = vi.spyOn(auth,"useHostedAuthStatus");
    const id = "shared-local-id";
    const key = (account:string, world:string|null) => buildUnsavedStarterPrefix + buildDraftKey("authenticated",account,world,id);
    const legacy = key("first",null);
    retainBuildDraft({storageKey:legacy,title:"Unassigned",content:{type:"doc",content:[]}});
    const original = sessionStorage.getItem(legacy);
    async function open(account:string, world:string) {
      user.mockReturnValue({status:"authenticated",subject:account,displayName:null});
      vi.spyOn(liveApi,"getHostedWorldContainer").mockResolvedValue({schema_version:"dmb_world_container_record_v1",
        world_id:world,name:world,source_root_relpath:"",created_at:""});
      window.history.replaceState({}, "", "/build?world="+world+"&localDraft="+id);
      const view = renderBuildPage({managedWorld:true});
      await screen.findByRole("button",{name:"Switch World: "+world});
      return {view, title:await screen.findByRole("textbox",{name:"Page title"})};
    }
    try {
      const first = await open("first","elderwyld");
      expect(first.title).toHaveValue("");
      expect(screen.getByRole("button",{name:"Download unassigned draft"})).toBeVisible();
      fireEvent.change(first.title,{target:{value:"My notes"}});
      expect(JSON.parse(sessionStorage.getItem(key("first","elderwyld"))!)).toMatchObject({generation:1,title:"My notes"});
      first.view.unmount();
      const other = await open("second","elderwyld");
      expect(other.title).toHaveValue("");
      expect(screen.queryByText("Download unassigned draft")).toBeNull();
      other.view.unmount();
      const elsewhere = await open("first","another");
      expect(elsewhere.title).toHaveValue("");
      elsewhere.view.unmount();
      expect((await open("first","elderwyld")).title).toHaveValue("My notes");
      expect(sessionStorage.getItem(legacy)).toBe(original);
    } finally { user.mockRestore(); }
  });
});
