import { observeDocumentReceipt } from "../agentInteraction/documentReceipt";
import { chooseAdventure } from "../test/chooseAdventure";
import { readSelectedPlanDraft } from "./clearTrashedPlanRecovery";
import { withPlanStructureEditing } from "./planCardEditing";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Editor, JSONContent } from "@tiptap/core";

import * as projections from "./components/WorldPlanCardProjection";
import * as importer from "../tiptap/markdown/markdownToTiptap";
import * as liveApi from "../api/liveApi";
import type { WorldOwnedPlanRecordV2 } from "../api/types";
import { AgentInteractionProvider } from "../agentInteraction/AgentInteractionProvider";
import { SelectedWorldProvider } from "../selectedWorld/SelectedWorldContext";
import { SurfaceContextProvider } from "../surfaceInteraction/contextHost";
import { PeekRegionProvider } from "../surfaceInteraction/peekHost";
import { markdownToTiptapDoc } from "../tiptap/markdown/markdownToTiptap";
import { PlanSurfacePage } from "./PlanSurfacePage.testHost";
import {
  buildWorldPlanCardProjectionModel,
  WorldPlanCardProjection,
  worldPlanCardTargetKeys,
} from "./components/WorldPlanCardProjection";

vi.mock("./components/WorldPlanAgentConversation", () => ({
  WorldPlanAgentConversation: (props: Record<string, unknown>) => <output data-testid="agent-state">{JSON.stringify({
    worldId: props.worldId, documentId: props.documentId, revision: props.revision,
    pin: props.snapshotPin, displayed: props.displayedSavedScene,
    target: props.playableTarget, basis: props.playableTargetBasis, stale: props.playableTargetStale,
    editTarget: props.playableEditTarget, dirty: props.savedDirty, saveInFlight: props.saveInFlight,
  })}</output>,
}));

const worldId = "card-projection-world";
const secondWorldId = "card-projection-world-b";
const documentId = "saved-card-plan";
const secondDocumentId = "saved-card-plan-b";
const thirdDocumentId = "saved-card-plan-c";
const initialMarkdown = [
  "<!-- dmb-playable-element:v2 kind=beat id=beat:gate beat_kind=spine -->",
  "## The gate",
  "The guard is waiting.",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->",
  "### Arrival",
  "Scene overview.",
  "<!-- dmb-playable-element:v2 kind=choice id=choice:route scene=scene:arrival -->",
  "### Choose a route",
  "Two paths are open.",
  "<!-- dmb-playable-element:v2 kind=option id=option:run -->",
  "- Run through the gate",
  "Move quickly.",
].join("\n") + "\n";
const readerFidelityV2Markdown = [
  "<!-- dmb-playable-element:v2 kind=beat id=beat:gate-call beat_kind=spine -->",
  "## Hold the gate",
  "The objective is to keep the gate open.",
  "",
  "Pressure: rain is filling the lower street.",
  "",
  "Role: the scout handles the signal.",
  "",
  "The bell rings twice before the courier arrives.",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:gate-call -->",
  "### Arrival at [North Gate](dmb-node:loc_north_gate)",
  "The wet stones shine beneath the wall.",
  "",
  "A **brass** bell hangs beside the gate.",
  "",
  "Speak with [Caelynn](dmb-node:pc_caelynn) and review [Gate procedure](#dmb-ref:citation:gate-procedure).",
  "",
  "- Inspect the north hinge",
  "  - Ask the keeper for the iron key",
  "",
  "1. Sound the bell",
  "2. Raise the lantern",
  "   - Keep the shutter closed",
  "",
  "## General Runbook direction",
  "Do not show this ordinary section in Cards.",
].join("\n") + "\n";
const initialDigest = "a".repeat(64);

const committedDigest = "b".repeat(64);
let originalScrollIntoViewDescriptor: PropertyDescriptor | undefined;
let scrollIntoViewWasPatched = false;

const record: WorldOwnedPlanRecordV2 = {
  schema_version: "dmb_world_owned_plan_record_v2",
  scope_mode: "world",
  document_id: documentId,
  title: "Arrival Plan",
  campaign_id: null,
  world_id: worldId,
  target_session: null,
  kind: "plan",
  target_relpath: `out/workspace/plan/${documentId}.md`,
  status: "active",
  content_status: "committed",
  revision: 4,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

// Keep testing option destination behavior while its inline controls are hidden.
vi.mock("./config/planSurfaceConfig", async importOriginal => ({
  ...await importOriginal<typeof import("./config/planSurfaceConfig")>(),
  SHOW_PLAN_INLINE_TOOLBAR: true,
}));

function renderPlan(selectedWorldId = worldId) {
  return render(
    <SelectedWorldProvider locationSnapshot={`/plan?world=${selectedWorldId}`}>
      <AgentInteractionProvider>
        <SurfaceContextProvider>
          <PeekRegionProvider><PlanSurfacePage /></PeekRegionProvider>
        </SurfaceContextProvider>
      </AgentInteractionProvider>
    </SelectedWorldProvider>,
  );
}

type FixtureContentStatus = WorldOwnedPlanRecordV2["content_status"] | "unknown";

function installApiMocks(
  initialSource = initialMarkdown,
  initialContentStatus: FixtureContentStatus = "committed",
) {
  let savedMarkdown = initialSource;
  let savedRevision = 4;
  let savedDigest = initialDigest;
  let savedContentStatus = initialContentStatus;
  const listWorlds = vi.spyOn(liveApi, "listWorldContainers").mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: [{
      schema_version: "dmb_world_container_record_v1",
      world_id: worldId,
      name: "Card Projection World",
      source_root_relpath: "corpus/card-projection-world",
      created_at: "2026-01-01T00:00:00Z",
    }],
  });
  vi.spyOn(liveApi, "getManagedWorldPlanContext").mockResolvedValue({
    schema_version: "dmb_managed_world_plan_context_v2",
    scope_mode: "world",
    world_id: worldId,
    campaign_id: null,
    session: null,
    authoritative: false,
    generated_at: "2026-01-01T00:00:00Z",
    derived_from: ["managed_world_container"],
    timeline: [],
  });
  vi.spyOn(liveApi, "listWorldOwnedPlans").mockImplementation(async () => ({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [{ ...record, content_status: savedContentStatus as WorldOwnedPlanRecordV2["content_status"], revision: savedRevision }],
  }));
  vi.spyOn(liveApi, "getWorldOwnedPlanSnapshot").mockImplementation(async () => ({
    schema_version: "dmb_workspace_document_snapshot_v2",
    record: { ...record, content_status: savedContentStatus as WorldOwnedPlanRecordV2["content_status"], revision: savedRevision },
    markdown: savedMarkdown,
    content_sha256: savedDigest,
    file_fingerprint: "postgres",
    file_exists: true,
    loaded_revision: savedRevision,
  }));
  const prepare = vi.spyOn(liveApi, "prepareTiptapMarkdownWrite").mockImplementation(async (request) => ({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2",
    scope_mode: "world",
    world_id: worldId,
    document_id: documentId,
    title: request.title,
    target_relpath: record.target_relpath!,
    target_display_path: record.target_relpath!,
    registry_revision: savedRevision + 1,
    file_exists: true,
    writer_ok: true,
    writer_confirm_token: "card-projection-prepared",
    warnings: [],
    diagnostics: [],
  }));
  const commit = vi.spyOn(liveApi, "commitWorldOwnedPlanMarkdownWrite").mockImplementation(async (request) => {
    savedMarkdown = request.markdown;
    savedRevision = request.expected_revision + 1;
    savedDigest = committedDigest;
    savedContentStatus = "committed";
    return {
      schema_version: "dmb_tiptap_markdown_write_commit_v2",
      scope_mode: "world",
      world_id: worldId,
      document_id: documentId,
      title: record.title,
      target_relpath: record.target_relpath!,
      target_display_path: record.target_relpath!,
      registry_revision: savedRevision,
      committed_revision: savedRevision,
      committed_record: { ...record, content_status: "committed", revision: savedRevision },
      normalized_content_sha256: committedDigest,
      revision_n: 2, work_revision_id: "811dca41-e054-4265-af4d-a95842d24f16",
      writer_ok: true,
      writer_phase: "commit",
      diagnostics: [],
    };
  });
  return { listWorlds, prepare, commit, readServer: () => ({ savedMarkdown, savedRevision, savedDigest }) };
}

afterEach(() => {
  if (scrollIntoViewWasPatched) {
    if (originalScrollIntoViewDescriptor) {
      Object.defineProperty(HTMLElement.prototype, "scrollIntoView", originalScrollIntoViewDescriptor);
    } else {
      Reflect.deleteProperty(HTMLElement.prototype, "scrollIntoView");
    }
    originalScrollIntoViewDescriptor = undefined;
    scrollIntoViewWasPatched = false;
  }
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
  sessionStorage.clear();
  window.history.replaceState({}, "", "/");
});

const navigationMarkdown = [
  "<!-- dmb-playable-element:v2 kind=beat id=beat:road beat_kind=spine -->",
  "## North road",
  "Keep the lantern lit.",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:lantern -->",
  "### Lantern Gate",
  "> [!READ-ALOUD]",
  "> The lantern shines through the mist.",
  "",
  "Original lantern cue.",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:regent -->",
  "### Glass Regent",
  "Boss mechanics remain in full: " + "Legendary action; lair action. ".repeat(100),
  "<!-- dmb-playable-element:v2 kind=beat id=beat:harbor beat_kind=optional -->",
  "## Harbor arrival",
  "Watch the tide.",
  "<!-- dmb-playable-element:v2 kind=scene id=scene:census -->",
  "### Harbor Census",
  "![Harbor map](dmb-media:ac6c15cc-8c68-4732-8ae2-d9f3f051393a \"dmb-image:v1 width=55 collapsed=true\")",
  "",
  "| Name | Duty |",
  "| --- | --- |",
  ...Array.from({ length: 18 }, (_, i) => `| Citizen ${i + 1} | Gate watch |`),
  "<!-- dmb-playable-element:v2 kind=choice id=choice:crossing scene=scene:census -->",
  "### Choose the crossing",
  "<!-- dmb-playable-element:v2 kind=option id=option:wait -->",
  "- Wait",
  "<!-- dmb-playable-element:v2 kind=option id=option:boat -->",
  "- Take the boat",
  "<!-- dmb-playable-element:v2 kind=option id=option:walk -->",
  "- Walk the boardwalk",
].join("\n") + "\n";


function agentState() { return JSON.parse(screen.getByTestId("agent-state").textContent ?? "{}"); }
function liveEditor() { return (screen.getByTestId("world-owned-plan-markdown-editor").querySelector(".ProseMirror") as HTMLElement & { editor: Editor }).editor; }
async function openCards() {
  await screen.findByRole("region", { name: "Focused card" });
}
async function savePlan() {
  const host = await screen.findByRole("group", { name: "Adventure document actions" }); const save = await within(host).findByRole("button", { name: "Save Adventure" });
  await waitFor(() => expect(save).toBeEnabled()); fireEvent.click(save);
  await screen.findByText("Saved to this World.");
}
async function mountOwner(source = initialMarkdown, contentStatus: FixtureContentStatus = "committed") {
  const apis = installApiMocks(source, contentStatus);
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${documentId}`);
  const mounted = renderPlan(); await screen.findByTestId("world-owned-plan");
  await waitFor(() => expect(liveEditor()).toBeDefined());
  return { apis, mounted };
}
function renderReadonly(markdown = readerFidelityV2Markdown, sceneId = "scene:gate-call", extra: Partial<React.ComponentProps<typeof WorldPlanCardProjection>> = {}) {
  const imported = markdownToTiptapDoc(markdown);
  return render(<WorldPlanCardProjection worldId={worldId} documentId={documentId}
    document={imported.doc} markdown={markdown} sourceWarnings={[]} sceneId={sceneId}
    basis={{ status: "verified", revision: 4, contentSha256: initialDigest }} isDirty={false}
    onReturnToDocument={vi.fn()} {...extra} />);
}

it("makes duplicate current marker identities unavailable to card and Agent targets", () => {
  const source = initialMarkdown + "\n<!-- dmb-playable-element:v2 kind=scene id=scene:arrival -->\n### Duplicate\nBody.\n";
  const model = buildWorldPlanCardProjectionModel({ document: markdownToTiptapDoc(source).doc, markdown: source });
  expect(model.status).toBe("blocked"); expect(worldPlanCardTargetKeys(model).size).toBe(0);
  renderReadonly(source, "scene:arrival");
  expect(screen.getByRole("alert")).toBeInTheDocument(); expect(screen.queryByTestId("world-plan-scene-reader")).toBeNull();
});

it("preserves authored blocks and inert references with a compact Beat disclosure in the current readonly card", () => {
  renderReadonly(); const reader = screen.getByTestId("world-plan-scene-reader");
  const body = reader.querySelector(".shared-scene-card__body")!;
  expect([...body.children].map(e => e.tagName)).toEqual(["P", "P", "P", "UL", "OL"]);
  expect(body.querySelector("strong")).toHaveTextContent("brass");
  expect(body.querySelector("ul > li > ul")).not.toBeNull(); expect(body.querySelector("ol > li > ul")).not.toBeNull();
  expect(body.querySelector('[data-graph-node-id="pc_caelynn"]')).toHaveTextContent("Caelynn");
  expect(body.querySelector('[data-md-ref-id="gate-procedure"]')).toHaveTextContent("Gate procedure");
  expect(body.querySelector("script")).toBeNull(); expect(reader.querySelectorAll(".ProseMirror, [data-node-view-wrapper]")).toHaveLength(0);
  expect(reader).not.toHaveTextContent("Do not show this ordinary section");
  const context = within(reader).getByRole("region", { name: "Authored Beat context" });
  expect(context).toHaveAttribute("data-beat-id", "beat:gate-call");
  expect(context.querySelector(".world-plan-scene-reader__objective")).toHaveTextContent("keep the gate open");
  const details = context.querySelector("details")!; expect(details).not.toHaveAttribute("open");
  fireEvent.click(within(context).getByText("Beat details")); expect(details).toHaveAttribute("open");
  expect(details).toHaveTextContent("Pressure: rain"); expect(details).toHaveTextContent("Role: the scout");
  expect(details).toHaveTextContent("The bell rings twice");
});
it("opts into exact Graph reference activation in Cards without changing authored content", () => {
  const onActivateGraphNode = vi.fn();
  const imported = markdownToTiptapDoc(readerFidelityV2Markdown);
  render(
    <WorldPlanCardProjection
      worldId={worldId}
      documentId={documentId}
      document={imported.doc}
      markdown={readerFidelityV2Markdown}
      sourceWarnings={[]}
      basis={{ status: "verified", revision: 4, contentSha256: initialDigest }}
      isDirty={false}
      sceneId="scene:gate-call"
      onReturnToDocument={vi.fn()}
      onActivateGraphNode={onActivateGraphNode}
    />,
  );

  const cards = screen.getByTestId("world-plan-scene-reader");
  const reference = within(cards).getByRole("button", { name: "Caelynn" });
  expect(reference).toHaveAttribute("data-graph-node-id", "pc_caelynn");
  fireEvent.click(reference);

  expect(onActivateGraphNode).toHaveBeenCalledTimes(1);
  expect(onActivateGraphNode).toHaveBeenCalledWith("pc_caelynn", reference);
  expect(cards).toHaveTextContent("Speak with Caelynn and review Gate procedure.");
});

it("escapes markup-like reference labels and mounts no editor or reference NodeView in Cards", () => {
  const imported = markdownToTiptapDoc(readerFidelityV2Markdown);
  const escapedDoc = JSON.parse(JSON.stringify(imported.doc)) as JSONContent;
  const markupLabel = "<img src=x onerror=alert(1)>";
  const replaceReferenceLabels = (node: JSONContent) => {
    if (node.type === "graphNodeReference") {
      node.attrs = { ...node.attrs, label: markupLabel };
    }
    node.content?.forEach(replaceReferenceLabels);
  };
  escapedDoc.content?.forEach(replaceReferenceLabels);

  render(
    <WorldPlanCardProjection
      worldId={worldId}
      documentId={documentId}
      document={escapedDoc}
      markdown={readerFidelityV2Markdown}
      sourceWarnings={[]}
      basis={{ status: "verified", revision: 4, contentSha256: initialDigest }}
      isDirty={false}
      sceneId="scene:gate-call"
      onReturnToDocument={vi.fn()}
    />,
  );

  const cards = screen.getByTestId("world-plan-scene-reader");
  const graphPills = cards.querySelectorAll<HTMLElement>('[data-plan-card-reference="graph"]');
  expect(graphPills.length).toBe(2);
  for (const pill of graphPills) {
    expect(pill.textContent).toBe(markupLabel);
    expect(pill.innerHTML).toContain("&lt;img");
    expect(pill.querySelector("img")).toBeNull();
  }
  expect(cards.querySelectorAll(".ProseMirror, [data-node-view-wrapper], .react-renderer")).toHaveLength(0);
  expect(cards.querySelectorAll("button[data-graph-node-id]")).toHaveLength(0);
});

it("shows unsafe authored links as unavailable instead of serializing them", () => {
  const imported = markdownToTiptapDoc(readerFidelityV2Markdown);
  const unsafeDoc = JSON.parse(JSON.stringify(imported.doc)) as JSONContent;
  let changed = false;
  const injectUnsafeLink = (node: JSONContent) => {
    if (!changed && node.type === "text" && node.text === "The wet stones shine beneath the wall.") {
      node.marks = [{ type: "link", attrs: { href: "javascript:alert(1)" } }];
      changed = true;
    }
    node.content?.forEach(injectUnsafeLink);
  };
  unsafeDoc.content?.forEach(injectUnsafeLink);
  expect(changed).toBe(true);

  render(
    <WorldPlanCardProjection
      worldId={worldId}
      documentId={documentId}
      document={unsafeDoc}
      markdown={readerFidelityV2Markdown}
      sourceWarnings={[]}
      basis={{ status: "verified", revision: 4, contentSha256: initialDigest }}
      isDirty={false}
      sceneId="scene:gate-call"
      onReturnToDocument={vi.fn()}
    />,
  );

  const cards = screen.getByTestId("world-plan-scene-reader");
  const sceneCard = cards.querySelector('[data-element-id="scene:gate-call"]');
  expect(sceneCard).toHaveTextContent("cannot be displayed safely in Cards");
  expect(sceneCard?.querySelector('a[href^="javascript:"]')).toBeNull();
});


it("keeps the surface-selected card while a newer verified basis replaces its source provenance", () => {
  const imported = markdownToTiptapDoc(initialMarkdown);
  const props = { worldId, documentId, document: imported.doc, markdown: initialMarkdown, sourceWarnings: [], sceneId: "scene:arrival", isDirty: false, onReturnToDocument: vi.fn() };
  const view = render(<WorldPlanCardProjection {...props} basis={{ status: "verified", revision: 4, contentSha256: initialDigest }} />);
  expect(screen.getByTestId("world-plan-scene-reader").querySelector("[data-scene-card]")).toHaveAttribute("data-source-revision", "4");
  view.rerender(<WorldPlanCardProjection {...props} basis={{ status: "verified", revision: 5, contentSha256: committedDigest }} />);
  const card = screen.getByTestId("world-plan-scene-reader").querySelector("[data-scene-card]");
  expect(card).toHaveAttribute("data-scene-id", "scene:arrival"); expect(card).toHaveAttribute("data-source-revision", "5");
  expect(card).toHaveAttribute("data-content-sha256", committedDigest); expect(screen.queryByText("Back to outline")).toBeNull();
});

it("keeps current draft Agent Edit targeting separate from committed Ask authority", async () => {
  const { apis } = await mountOwner(); await openCards();
  fireEvent.click(screen.getByRole("button", { name: "Show card: Arrival" }));
  expect(agentState()).toMatchObject({ target: { kind: "scene", id: "scene:arrival" }, basis: { revision: 4, contentSha256: initialDigest } });
  const editor = liveEditor();
  act(() => { editor.commands.insertContent("Unsaved draft "); });
  await openCards(); fireEvent.click(screen.getByRole("button", { name: "Show card: Arrival" }));
  expect(agentState()).toMatchObject({ dirty: true, basis: { revision: 4, contentSha256: initialDigest } });
  const edit = vi.fn(); const keys = worldPlanCardTargetKeys(buildWorldPlanCardProjectionModel({document: editor.getJSON(), markdown: initialMarkdown}));
  renderReadonly(initialMarkdown, "scene:arrival", { isDirty: true, editableTargetKeys: keys, onSelectEditTarget: edit });
  fireEvent.click(screen.getByRole("button", { name: "Use scene for Agent edit" }));
  expect(edit).toHaveBeenCalledExactlyOnceWith({ kind: "scene", id: "scene:arrival" });
  expect(agentState().basis).toEqual({ revision: 4, contentSha256: initialDigest });
  expect(apis.prepare).not.toHaveBeenCalled(); expect(apis.commit).not.toHaveBeenCalled();
});

it.each(["pending", "failed"] as const)("opens a saved card while Plan inventory is %s", async status => {
  installApiMocks();
  vi.mocked(liveApi.listWorldOwnedPlans).mockImplementationOnce(() => status === "pending"
    ? new Promise(() => {})
    : Promise.reject(new Error("Plan inventory unavailable")));
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${documentId}`);
  renderPlan();
  const picker = await screen.findByRole("button", { name: "Load Adventure" });
  await waitFor(() => expect(picker).toBeEnabled());
  expect(liveApi.listWorldOwnedPlans).not.toHaveBeenCalled();
  fireEvent.click(picker);
  fireEvent.click(screen.getByRole("button", { name: "Close adventure picker" }));
  await openCards();
  expect(screen.getByRole("button", { name: "Show card: Arrival" })).toBeInTheDocument();
  expect(picker).toHaveValue(documentId);
  expect(liveApi.listWorldOwnedPlans).toHaveBeenCalledOnce();
  if (status === "failed") {
    fireEvent.click(await screen.findByRole("button", { name: "Retry loading saved Adventures" }));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Retry loading saved Adventures" })).toBeNull());
    expect(liveApi.listWorldOwnedPlans).toHaveBeenCalledTimes(2);
    expect(screen.getByRole("button", { name: "Load Adventure" })).toHaveValue(documentId);
    expect(screen.getByRole("button", { name: "Load Adventure" })).toHaveFocus();
  }
});

it.each([
  [-1, record.title],
  [1, "Listed title"],
])("reconciles a saved Plan with a delayed inventory revision offset %d", async (offset, expectedTitle) => {
  const apis = installApiMocks();
  type Inventory = Awaited<ReturnType<typeof liveApi.listWorldOwnedPlans>>;
  let resolveInventory!: (value: Inventory) => void;
  vi.mocked(liveApi.listWorldOwnedPlans).mockReturnValueOnce(new Promise(resolve => { resolveInventory = resolve; }));
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${documentId}`);
  renderPlan();
  await openCards();
  const picker = screen.getByRole("button", { name: "Load Adventure" });
  fireEvent.click(picker);
  fireEvent.click(screen.getByRole("button", { name: "Close adventure picker" }));
  act(() => { liveEditor().commands.insertContent("New text"); });
  await savePlan();
  await act(async () => resolveInventory({
    schema_version: "dmb_workspace_document_registry_v2",
    scope_mode: "world",
    world_id: worldId,
    records: [{ ...record, title: "Listed title", revision: apis.readServer().savedRevision + offset }],
  }));
  fireEvent.click(picker);
  expect(screen.getByRole("button", { name: expectedTitle })).toHaveAttribute("aria-current", "page");
});

it("uses surface-owned card arrows without switching views", async () => {
  const { apis } = await mountOwner(navigationMarkdown); const scrolled: HTMLElement[] = [];
  originalScrollIntoViewDescriptor = Object.getOwnPropertyDescriptor(HTMLElement.prototype, "scrollIntoView"); scrollIntoViewWasPatched = true;
  HTMLElement.prototype.scrollIntoView = function () { scrolled.push(this); };
  await openCards(); const arrows = screen.getByRole("navigation", { name: "Card navigation" });
  expect(within(arrows).getByRole("button", { name: "Previous card" })).toBeDisabled();
  fireEvent.click(within(arrows).getByRole("button", { name: "Next card" }));
  expect(screen.getByRole("button", { name: "Show card: Glass Regent" })).toHaveAttribute("aria-current", "true");
  expect(scrolled).toHaveLength(0);
  expect(apis.commit).not.toHaveBeenCalled();
});

it("opens a saved Adventure without scene markers without a second card import", async () => {
  const source = "# Harbor\n\nA boat arrives.\n";
  const imports = vi.spyOn(importer, "markdownToTiptapDoc");
  const savedModel = vi.spyOn(projections, "buildWorldPlanCardProjectionModel");
  await mountOwner(source);
  expect(liveEditor().getText()).toContain("A boat arrives.");
  expect(agentState().revision).toBe(4);
  expect(screen.getByRole("button", { name: "Compose layout" })).toBeEnabled();
  // Editor import and independent layout reconstruction each read the full source once.
  expect(imports.mock.calls.filter(([text]) => text === source)).toHaveLength(2);
  expect(savedModel).not.toHaveBeenCalled();
  expect(agentState().target).toBeNull();
});

it("admits the first draft scene as an Ask target only after it is saved", async () => {
  await mountOwner("# Harbor\n\nA boat arrives.\n");
  act(() => { withPlanStructureEditing(liveEditor(), () => liveEditor().commands.setContent(markdownToTiptapDoc(initialMarkdown).doc, true)); });
  await openCards();
  expect(screen.queryByRole("button", { name: "Compose layout" })).not.toBeInTheDocument();
  const selectArrival = () => fireEvent.click(screen.getByRole("button", { name: "Show card: Arrival" }));
  selectArrival();
  expect(agentState()).toMatchObject({target: null, basis: null});
  await savePlan();
  await waitFor(() => expect(agentState()).toMatchObject({displayed:"scene:arrival",
    pin:{worldId,documentId,objectRevision:6,revisionN:2,contentSha256:committedDigest,
      workRevisionId:"811dca41-e054-4265-af4d-a95842d24f16"}}));
  selectArrival();
  expect(agentState()).toMatchObject({target: {kind: "scene", id: "scene:arrival"}, basis: {revision: 6}});
});

it.each([true,false])("publishes the current card after autosave only with a matching revision (matches=%s)",async matches=>{
  const {apis}=await mountOwner();
  await openCards();
  const commit=apis.commit.getMockImplementation()!;
  if(!matches)apis.commit.mockImplementationOnce(async request=>({...await commit(request),committed_revision:1}));
  act(()=>{liveEditor().commands.insertContent("Autosave witness ");});
  expect(agentState().displayed).toBeUndefined();
  await waitFor(()=>expect(agentState()).toMatchObject({dirty:false,saveInFlight:false,revision:6}),{timeout:3000});
  expect(apis.commit).toHaveBeenCalledTimes(1);
  if(matches)expect(agentState()).toMatchObject({displayed:"scene:arrival",
    pin:{worldId,documentId,objectRevision:6,revisionN:2,contentSha256:committedDigest}});
  else expect(agentState().pin).toBeUndefined();
});

it("indexes only the changed scene tree during an ordinary edit", async () => {
  await mountOwner();
  await openCards();
  const keys = vi.spyOn(projections, "worldPlanCardTargetKeys");
  act(() => { liveEditor().commands.insertContent("Morning fog. "); });
  expect(agentState()).toMatchObject({dirty: true, basis: {revision: 4, contentSha256: initialDigest}});
  expect(keys).toHaveBeenCalledTimes(1);
});

it("clears the committed Ask target when a new draft scene is not in the saved Plan", async () => {
  const { apis } = await mountOwner(); await openCards(); fireEvent.click(screen.getByRole("button", { name: "Show card: Arrival" }));
  expect(agentState().target).toEqual({kind:"scene", id:"scene:arrival"});
  const source = initialMarkdown + "\n<!-- dmb-playable-element:v2 kind=scene id=scene:new -->\n### New draft scene\nDraft only.\n";
  act(() => { withPlanStructureEditing(liveEditor(), () => liveEditor().commands.setContent(markdownToTiptapDoc(source).doc)); });
  await openCards(); fireEvent.click(screen.getByRole("button", { name: "Show card: New draft scene" }));
  expect(agentState().target).toBeNull(); expect(agentState().basis).toBeNull(); expect(apis.commit).not.toHaveBeenCalled();
});

it("keeps one draft through Cards, ordinary Save and fresh reopen at the exact committed revision", async () => {
  const { apis, mounted } = await mountOwner(); const editor = liveEditor();
  act(() => { editor.commands.insertContent("Saved revision witness "); });
  const draft = editor.getJSON(); await openCards(); await savePlan();
  expect(liveEditor()).toBe(editor); expect(editor.getJSON()).toEqual(draft);
  expect(apis.prepare).toHaveBeenCalledTimes(1); expect(apis.commit).toHaveBeenCalledTimes(1);
  expect(apis.commit.mock.calls[0][0]).toMatchObject({expected_revision:5,world_id:worldId,document_id:documentId});
  expect(apis.readServer()).toMatchObject({savedRevision:6,savedDigest:committedDigest});
  expect(apis.readServer().savedMarkdown).toContain("dmb-playable-element:v2");
  mounted.unmount(); localStorage.clear(); renderPlan(); await screen.findByTestId("world-owned-plan"); await openCards();
  expect(liveEditor()).not.toBe(editor); expect(liveEditor().getJSON()).toEqual(draft); expect(agentState().revision).toBe(6);
  expect(apis.commit).toHaveBeenCalledTimes(1);
});

it("keeps a server draft uncommitted until Save then reopens the committed current card", async () => {
  const { apis, mounted } = await mountOwner(initialMarkdown.replace("Scene overview.", "Server draft witness."), "draft");
  await openCards(); fireEvent.click(screen.getByRole("button", {name:"Show card: Arrival"}));
  expect(agentState().basis).toBeNull(); expect(apis.prepare).not.toHaveBeenCalled();
  expect(liveEditor().getText()).toContain("Server draft witness."); await savePlan();
  mounted.unmount(); localStorage.clear(); renderPlan(); await screen.findByTestId("world-owned-plan"); await openCards();
  fireEvent.click(screen.getByRole("button", {name:"Show card: Arrival"}));
  expect(agentState()).toMatchObject({basis:{revision:6,contentSha256:committedDigest}});
  expect(liveEditor().getText()).toContain("Server draft witness."); expect(apis.commit).toHaveBeenCalledTimes(1);
});

it("keeps unknown saved authority unavailable while still allowing the current draft to be read", async () => {
  const { apis } = await mountOwner(initialMarkdown, "unknown"); await openCards();
  fireEvent.click(screen.getByRole("button", {name:"Show card: Arrival"}));
  expect(agentState().basis).toBeNull(); expect(agentState().target).toBeNull();
  expect(liveEditor().getText()).toContain("Scene overview."); expect(apis.commit).not.toHaveBeenCalled();
});

it("round-trips current v2 references, callouts, tables and media through Cards Save and reopen", async () => {
  const { apis, mounted } = await mountOwner(navigationMarkdown + "\nParagraph [Caelynn](#dmb-ref:npc:caelynn).\n\n> [!RULES] Travel\n> Rules witness.\n");
  const editor = liveEditor(); act(() => { editor.commands.insertContentAt(2, "V2 writer witness "); });
  const draft = editor.getJSON(); await openCards(); fireEvent.click(screen.getByRole("button",{name:"Show card: Harbor Census"}));
  expect(liveEditor()).toBe(editor); await savePlan();
  expect(apis.readServer().savedMarkdown).toContain("width=55 collapsed=true");
  expect(apis.readServer().savedMarkdown).toContain("[Caelynn](#dmb-ref:npc:caelynn)");
  expect(apis.readServer().savedMarkdown).toContain("| Name | Duty |"); expect(apis.readServer().savedMarkdown).toContain("[!RULES]");
  mounted.unmount(); localStorage.clear(); renderPlan(); await screen.findByTestId("world-owned-plan"); await openCards();
  expect(liveEditor().getJSON()).toEqual(draft); expect(apis.commit).toHaveBeenCalledTimes(1);
});

it("preserves an uncertain commit draft and fences Agent authority without retrying on view changes", async () => {
  const { apis } = await mountOwner(); let reject!: (error:Error)=>void;
  apis.commit.mockImplementationOnce(() => new Promise((_, rejection) => { reject = rejection; }));
  const editor = liveEditor(); act(() => { editor.commands.insertContentAt(2,"Pending witness "); }); const draft=editor.getJSON();
  await openCards(); const host=await screen.findByRole("group", { name: "Adventure document actions" }); fireEvent.click(await within(host).findByRole("button",{name:"Save Adventure"}));
  await waitFor(()=>expect(apis.commit).toHaveBeenCalledTimes(1));
  expect(agentState().saveInFlight).toBe(true); await openCards();
  expect(editor.getJSON()).toEqual(draft); expect(apis.prepare).toHaveBeenCalledTimes(1);
  const local=JSON.parse(readSelectedPlanDraft(`dmb:world-plan-local-draft:v2:${worldId}`)??"null");
  expect(local.pending_write).toMatchObject({phase:"commit",base_revision:4,prepared_revision:5});
  await act(async()=>{reject(new Error("commit response failed"));});
  expect(await screen.findByText("commit response failed")).toBeInTheDocument();
  expect(editor.getJSON()).toEqual(draft); expect(apis.commit).toHaveBeenCalledTimes(1);
});

it("invalidates scene and Agent identity when the document or World changes", async () => {
  const { apis, mounted } = await mountOwner(); await openCards(); fireEvent.click(screen.getByRole("button",{name:"Show card: Arrival"}));
  const second={...record,document_id:secondDocumentId,title:"Second Plan",revision:12};
  vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({schema_version:"dmb_workspace_document_registry_v2",scope_mode:"world",world_id:worldId,records:[record,second]});
  // A fresh owner mount reads the new document catalog; the picker then performs the identity transition.
  mounted.unmount(); localStorage.clear(); const next=renderPlan(); await screen.findByTestId("world-owned-plan");
  const nextSource=initialMarkdown.replaceAll("scene:arrival","scene:second").replaceAll("Arrival","Second scene");
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({schema_version:"dmb_workspace_document_snapshot_v2",record:second,markdown:nextSource,content_sha256:"c".repeat(64),file_fingerprint:"postgres",file_exists:true,loaded_revision:12});
  await waitFor(() => expect(screen.getByLabelText("Load Adventure")).toBeEnabled());
  await chooseAdventure(secondDocumentId);
  await waitFor(()=>expect(agentState().documentId).toBe(secondDocumentId)); await openCards();
  expect(screen.queryByRole("button",{name:"Show card: Arrival"})).toBeNull(); expect(agentState().basis?.contentSha256).not.toBe(initialDigest);
  next.unmount(); localStorage.clear();
  const other={...second,document_id:thirdDocumentId,world_id:secondWorldId,title:"Other World Plan",revision:21};
  vi.mocked(liveApi.listWorldContainers).mockResolvedValue({schema_version:"dmb_world_container_registry_v1",records:[{schema_version:"dmb_world_container_record_v1",world_id:secondWorldId,name:"Other World",source_root_relpath:"corpus/other",created_at:record.created_at}]});
  vi.mocked(liveApi.listWorldOwnedPlans).mockResolvedValue({schema_version:"dmb_workspace_document_registry_v2",scope_mode:"world",world_id:secondWorldId,records:[other]});
  vi.mocked(liveApi.getManagedWorldPlanContext).mockResolvedValue({schema_version:"dmb_managed_world_plan_context_v2",scope_mode:"world",world_id:secondWorldId,campaign_id:null,session:null,authoritative:false,generated_at:record.created_at,derived_from:[],timeline:[]});
  vi.mocked(liveApi.getWorldOwnedPlanSnapshot).mockResolvedValue({schema_version:"dmb_workspace_document_snapshot_v2",record:other,markdown:nextSource,content_sha256:"d".repeat(64),file_fingerprint:"postgres",file_exists:true,loaded_revision:21});
  window.history.replaceState({},"",`/plan?world=${secondWorldId}&documentId=${thirdDocumentId}`); renderPlan(secondWorldId);
  await waitFor(()=>expect(agentState()).toMatchObject({worldId:secondWorldId,documentId:thirdDocumentId,revision:21}));
  expect(apis.commit).not.toHaveBeenCalled();
});

it("navigates the thumbnail deck across Beats and retains scene and deck scroll through Document/Cards without writes", async () => {
  const {apis}=await mountOwner(navigationMarkdown); await openCards(); const deck=screen.getByRole("navigation",{name:"Contents"});
  const list=within(deck).getByRole("list"); list.scrollTop=80;
  fireEvent.click(within(deck).getByRole("button",{name:"Show card: Harbor Census"}));
  await openCards(); expect(screen.getByRole("navigation",{name:"Contents"})).toBe(deck);
  expect(list.scrollTop).toBe(80); expect(within(deck).getByRole("button",{name:"Show card: Harbor Census"})).toHaveAttribute("aria-current","true");
  expect(apis.prepare).not.toHaveBeenCalled(); expect(apis.commit).not.toHaveBeenCalled();
});

it.each([
  ["scene:regent", "Take the boat → Glass Regent", "Glass Regent", "Harbor Census"],
  ["beat:harbor", "Take the boat → Harbor arrival (opens Harbor Census)", "Harbor Census", "Harbor Census"],
])("previews the authored destination %s without writing the Plan", async (target, label, destination, origin) => {
  const source = navigationMarkdown.replace("id=option:boat -->", `id=option:boat activates=${target} -->`);
  const { apis } = await mountOwner(source);
  await openCards();
  const deck = screen.getByRole("navigation", { name: "Contents" });
  const paths = within(deck).getByRole("list", { name: `Paths from ${origin}` });
  expect(within(paths).getAllByRole("listitem")).toHaveLength(1);
  expect(within(paths).getByRole("button", { name: /^Insert card on Take the boat to / })).toBeEnabled();
  fireEvent.click(within(paths).getByRole("button", { name: label }));
  expect(within(deck).getByRole("button", { name: `Show card: ${destination}` })).toHaveAttribute("aria-current", "true");
  expect(apis.prepare).not.toHaveBeenCalled();
  expect(apis.commit).not.toHaveBeenCalled();
});

it("keeps whole-document source editing disabled in a focused scene", async () => {
  const { apis } = await mountOwner(navigationMarkdown);
  await openCards();
  const toolbar = await screen.findByTestId("markdown-editor-toolbar");
  expect(within(toolbar).getByRole("button", { name: "Edit Markdown source" })).toBeDisabled();
  expect(apis.prepare).not.toHaveBeenCalled();
  expect(apis.commit).not.toHaveBeenCalled();
});

it("opens and exits raw source without a write for an Adventure without scenes", async () => {
  const source = "# Harbor\n\nA boat arrives.\n";
  const { apis } = await mountOwner(source);
  const toolbar = await screen.findByTestId("markdown-editor-toolbar");
  fireEvent.click(within(toolbar).getByRole("button", { name: "Edit Markdown source" }));
  expect(screen.getByRole("textbox", { name: "Plan Markdown" })).toHaveValue(source);
  fireEvent.click(within(toolbar).getByRole("button", { name: "Return to editor" }));
  expect(screen.queryByRole("textbox", { name: "Plan Markdown" })).not.toBeInTheDocument();
  expect(apis.prepare).not.toHaveBeenCalled();
  expect(apis.commit).not.toHaveBeenCalled();
});

it("authors an option destination through Edit and reopens it in saved Cards", async () => {
  const { apis, mounted } = await mountOwner(navigationMarkdown);
  const toolbar = await screen.findByTestId("markdown-editor-toolbar");
  const option = within(toolbar).getByText("Choose the crossing · Take the boat", { selector: "summary" }).closest("details")!;
  fireEvent.click(within(toolbar).getByText("Option destinations", { selector: "summary" }));
  fireEvent.click(option.querySelector("summary")!);
  const target = within(option).getByRole("checkbox", { name: "Glass Regent (scene)" });
  fireEvent.click(target);
  await waitFor(() => expect(target).toBeChecked());
  await openCards();
  expect(target).toBeEnabled();
  expect(apis.commit).not.toHaveBeenCalled();
  await savePlan();
  expect(apis.readServer().savedMarkdown).toContain("id=option:boat activates=scene:regent");
  mounted.unmount();
  localStorage.clear();
  renderPlan();
  await screen.findByTestId("world-owned-plan");
  await openCards();
  fireEvent.click(screen.getByRole("button", { name: "Take the boat → Glass Regent" }));
  expect(screen.getByRole("button", { name: "Show card: Glass Regent" })).toHaveAttribute("aria-current", "true");
});

it("retains the same editor, draft media, caret and undo history while browsing scenes and switching views", async () => {
  const {apis}=await mountOwner(navigationMarkdown); const editor=liveEditor(); const accepted=editor.getJSON();
  act(()=>{editor.commands.insertContent("Draft lantern ");
    let media=-1; editor.state.doc.descendants((node,pos)=>{if(node.type.name==="mediaImage")media=pos;});
    editor.commands.command(({tr})=>{tr.setNodeMarkup(media,undefined,{...tr.doc.nodeAt(media)!.attrs,width:70,collapsed:false});return true;});});
  const draft=editor.getJSON(); await openCards(); fireEvent.click(screen.getByRole("button",{name:"Show card: Harbor Census"})); const caret=editor.state.selection.toJSON();
  await openCards(); expect(liveEditor()).toBe(editor); expect(editor.getJSON()).toEqual(draft); expect(editor.state.selection.toJSON()).toEqual(caret);
  fireEvent.click(screen.getByRole("button", { name: "Show card: Lantern Gate" }));
  act(()=>{for(let remaining=20;remaining>0 && editor.commands.undo();remaining--){/* original user history */}}); expect(editor.getJSON()).toEqual(accepted); expect(apis.commit).not.toHaveBeenCalled();
});

it("opens an saved adventure directly on its opening card", async () => {
  installApiMocks(navigationMarkdown); window.history.replaceState({},"",`/plan?world=${worldId}&documentId=${documentId}&view=cards`);renderPlan();
  const first=await screen.findByRole("button",{name:"Show card: Lantern Gate"}); await waitFor(()=>expect(first).toHaveAttribute("aria-current","true"));
  await openCards(); expect(first).toHaveAttribute("aria-current","true"); expect(screen.queryByText("Back to outline")).toBeNull();
});
it("opens Cards directly at a scene with no outline destination and retains its editor across disclosure and views", async () => {
  const apis = installApiMocks(navigationMarkdown);
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${documentId}&view=cards`);
  renderPlan();
  await screen.findByTestId("world-owned-plan");
  const first = await screen.findByRole("button", { name: "Show card: Lantern Gate" });
  await waitFor(() => expect(first).toHaveAttribute("aria-current", "true"));
  expect(screen.queryByRole("button", { name: "Scene outline", exact: true })).toBeNull();
  expect(screen.queryByRole("heading", { name: "Plan cards", exact: true })).toBeNull();
  const dom = screen.getByTestId("world-owned-plan-markdown-editor").querySelector(".ProseMirror") as HTMLElement & { editor: Editor };
  const editor = dom.editor;
  const accepted = editor.getJSON();
  act(() => {
    editor.commands.insertContent("Draft continuity ");
    let mediaPos = -1;
    editor.state.doc.descendants((node, pos) => { if (node.type.name === "mediaImage") mediaPos = pos; });
    expect(mediaPos).toBeGreaterThanOrEqual(0);
    editor.commands.command(({ tr }) => { tr.setNodeMarkup(mediaPos, undefined,
      { ...tr.doc.nodeAt(mediaPos)!.attrs, width: 70, collapsed: false }); return true; });
  });
  const draft = editor.getJSON();
  const initialCaret = editor.state.selection.toJSON();
  fireEvent.click(screen.getByRole("button", { name: "Collapse Contents", exact: true }));
  fireEvent.click(screen.getByRole("button", { name: "Expand Contents", exact: true }));
  expect(editor.state.selection.toJSON()).toEqual(initialCaret);
  fireEvent.click(screen.getByRole("button", { name: "Show card: Glass Regent" }));
  const caret = editor.state.selection.toJSON();
  expect(screen.getByRole("button", { name: "Show card: Glass Regent" })).toHaveAttribute("aria-current", "true");
  expect(screen.getByRole("button", { name: "Show card: Glass Regent" })).toHaveAttribute("aria-current", "true");
  expect(screen.queryByRole("heading", { name: "Plan cards", exact: true })).toBeNull();
  expect(dom.editor).toBe(editor);
  expect(editor.getJSON()).toEqual(draft);
  expect(editor.state.selection.toJSON()).toEqual(caret);
  fireEvent.click(screen.getByRole("button", { name: "Show card: Lantern Gate" }));
  act(() => { for (let remaining=20; remaining>0 && editor.commands.undo(); remaining--) { /* retained user history */ } });
  expect(editor.getJSON()).toEqual(accepted);
  expect(apis.prepare).not.toHaveBeenCalled();
  expect(apis.commit).not.toHaveBeenCalled();
});

it("opens the saved card from an Adventure link without reporting a missing starter card", async () => {
  const apis = installApiMocks(navigationMarkdown);
  window.history.replaceState({}, "", `/adventure?world=${worldId}&documentId=${documentId}&card=scene%3Aregent&view=cards`);
  renderPlan();
  const selected = await screen.findByRole("button", { name: "Show card: Glass Regent" });
  expect(selected).toHaveAttribute("aria-current", "true");
  expect(screen.queryByText(/no longer in this draft/)).toBeNull();
  expect(apis.commit).not.toHaveBeenCalled();
});

it("opens Cards directly at the first remaining scene when the selected marker disappears", async () => {
  const apis = installApiMocks(navigationMarkdown);
  window.history.replaceState({}, "", `/plan?world=${worldId}&documentId=${documentId}&view=cards`);
  renderPlan();
  const selected = await screen.findByRole("button", { name: "Show card: Glass Regent" });
  fireEvent.click(selected);
  expect(selected).toHaveAttribute("aria-current", "true");
  const dom = screen.getByTestId("world-owned-plan-markdown-editor").querySelector(".ProseMirror") as HTMLElement & { editor: Editor };
  act(() => { withPlanStructureEditing(dom.editor, () => dom.editor.commands.setContent(markdownToTiptapDoc(navigationMarkdown.replace("id=scene:regent", "id=scene:renamed-regent")).doc)); });
  await waitFor(() => expect(screen.getByRole("button", { name: "Show card: Lantern Gate" })).toHaveAttribute("aria-current", "true"));
  expect(screen.queryByRole("heading", { name: "Plan cards", exact: true })).toBeNull();
  expect(screen.queryByRole("button", { name: "Scene outline", exact: true })).toBeNull();
  expect(await screen.findByText("The previous card is no longer in this draft. Showing Lantern Gate.")).toBeVisible();
  act(() => { withPlanStructureEditing(dom.editor, () => dom.editor.commands.setContent(markdownToTiptapDoc(navigationMarkdown).doc)); });
  await screen.findByRole("button", { name: "Show card: Glass Regent" });
  expect(screen.queryByText(/no longer in this draft/)).toBeNull();
  expect(apis.commit).not.toHaveBeenCalled();
});

it("opens the recorded PDF citation from a freshly mounted Plan card", async () => {
  const turnId = "00000000-0000-4000-8000-000000000001";
  const reference = `[PDF page 13](#dmb-ref:citation:pdf_${turnId}_0)`;
  const markdown = initialMarkdown.replace("Scene overview.", `Scene overview. ${reference}`);
  const hash = "a".repeat(64);
  const citation = {
    segment_index: 0, assertion_id: "assertion:rescue", read_event_id: "read",
    provider_attempt_id: "attempt", envelope_sha256: hash, context_receipt_sha256: hash,
    managed_world_id: worldId, native_world_id: "native", read_revision_id: "graph:original",
    assertion_sha256: hash, evidence_ref_id: "pdf-region:test",
    source_artifact_id: "pdf:source", source_revision_id: "pdf:revision",
    region: { schema_version: "dm_native_pdf_region_v1", source_revision_id: "pdf:revision",
      content_sha256: hash, page: 13, left: .5, top: .05, right: .95, bottom: .48 },
  };
  const read = vi.spyOn(liveApi, "getAgentNativeAssertionSource").mockResolvedValue({
    schema: "dmb_native_assertion_pdf_source_read_v1", world_id: worldId, turn_id: turnId,
    citation_index: 0, citation, png_base64: "iVBORw0KGgo=",
  });
  try {
    const opened = renderReadonly(markdown, "scene:arrival");
    fireEvent.click(await screen.findByRole("button", {name: "PDF page 13"}));
    await screen.findByRole("img", {name: /page 13/i});
    opened.unmount();
    renderReadonly(markdown, "scene:arrival", {basis: {
      status: "verified", revision: 5, contentSha256: committedDigest,
    }});
    fireEvent.click(await screen.findByRole("button", {name: "PDF page 13"}));
    await screen.findByRole("img", {name: /page 13/i});
    expect(read.mock.calls).toEqual([[worldId, turnId, 0], [worldId, turnId, 0]]);
  } finally {
    read.mockRestore();
  }
});

it("identifies a missing linked card and clears the notice on deliberate navigation", async () => {
  const apis = installApiMocks(navigationMarkdown);
  window.history.replaceState({}, "", `/adventure?world=${worldId}&documentId=${documentId}&card=scene%3Agone&view=cards`);
  renderPlan();
  expect(await screen.findByText(/The linked card is unavailable in this draft. Showing/)).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Show card: Glass Regent" }));
  expect(screen.queryByText(/The linked card is unavailable/)).toBeNull();
  expect(apis.commit).not.toHaveBeenCalled();
});

it("refreshes the mounted outline on a matching conversation save and Undo", async () => {
  const apis = installApiMocks(navigationMarkdown);
  window.history.replaceState({}, "", `/adventure?world=${worldId}&documentId=${documentId}&view=cards`);
  renderPlan();
  const original = "Show card: Glass Regent";
  await screen.findByRole("button", { name: original });
  const read = vi.mocked(liveApi.getWorldOwnedPlanSnapshot);
  const saved = await read.mock.results[0].value;
  const notice = {world:worldId, documentId, turn:"insert", undone:false};
  const count = read.mock.calls.length;
  act(() => observeDocumentReceipt({...notice, documentId: secondDocumentId}));
  expect(read).toHaveBeenCalledTimes(count);
  function next(revision:number, markdown:string) {
    read.mockResolvedValueOnce({...saved, markdown, loaded_revision:revision,
      record:{...saved.record, revision}, content_sha256:committedDigest});
  }
  next(5, navigationMarkdown.replace("Glass Regent", "New encounter"));
  act(() => observeDocumentReceipt(notice));
  await screen.findByRole("button", {name:"Show card: New encounter"});
  next(6, navigationMarkdown);
  act(() => observeDocumentReceipt({...notice, undone:true}));
  await screen.findByRole("button", {name:original});
  expect(apis.commit).not.toHaveBeenCalled();
});

it("preserves typing during a conversation snapshot read", async () => {
  const {apis} = await mountOwner();
  const read = vi.mocked(liveApi.getWorldOwnedPlanSnapshot);
  const saved = await read.mock.results[0].value;
  let resolve!: (value: typeof saved) => void;
  read.mockImplementationOnce(() => new Promise(done => { resolve = done; }));
  act(() => observeDocumentReceipt({world:worldId, documentId, turn:"move", undone:false}));
  act(() => { liveEditor().commands.insertContent("A local note "); });
  await act(async () => resolve({...saved, loaded_revision:5, record:{...saved.record, revision:5},
    markdown:navigationMarkdown, content_sha256:committedDigest}));
  expect(liveEditor().getText()).toContain("A local note");
  expect(agentState()).toMatchObject({dirty:true, revision:4});
  expect(apis.commit).not.toHaveBeenCalled();
});

it("retains an edit during opening and clears a failed refresh notice after Undo", async () => {
  installApiMocks(navigationMarkdown);
  const read = vi.mocked(liveApi.getWorldOwnedPlanSnapshot);
  const saved = await read.getMockImplementation()!(documentId);
  let resolve!: (value: typeof saved) => void;
  read.mockImplementationOnce(() => new Promise(done => { resolve = done; }));
  read.mockResolvedValueOnce({...saved, loaded_revision:5, record:{...saved.record,revision:5},
    markdown:navigationMarkdown.replace("Glass Regent","New encounter"), content_sha256:committedDigest});
  window.history.replaceState({}, "", `/adventure?world=${worldId}&documentId=${documentId}&view=cards`);
  renderPlan();
  await waitFor(() => expect(read).toHaveBeenCalledTimes(1));
  const notice = {world:worldId, documentId, turn:"insert", undone:false};
  act(() => observeDocumentReceipt(notice));
  await act(async () => resolve(saved));
  await screen.findByRole("button", {name:"Show card: New encounter"});
  read.mockRejectedValueOnce(new Error("offline"));
  act(() => observeDocumentReceipt({...notice, turn:"move"}));
  await screen.findByText(/Could not refresh the Adventure/);
  read.mockResolvedValueOnce({...saved, loaded_revision:7, record:{...saved.record,revision:7}});
  act(() => observeDocumentReceipt({...notice, turn:"move", undone:true}));
  await screen.findByRole("button", {name:"Show card: Glass Regent"});
  expect(screen.queryByText(/Could not refresh the Adventure/)).toBeNull();
});
