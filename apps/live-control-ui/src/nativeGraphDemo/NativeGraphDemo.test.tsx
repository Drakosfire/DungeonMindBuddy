import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Blob as NodeBlob } from "node:buffer";
import { readFileSync } from "node:fs";
import { URL as NodeURL } from "node:url";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GraphUnresolvedMentions } from "./GraphUnresolvedMentions";
import * as explorer from "./graphNodeExplorerModel";
import * as presentation from "./nativeGraphPresentation";
import * as projection from "../localWorld/worldGraphCanvas/graphProjection";
import { NativeGraphDemo, type NativeGraphDemoProps } from "./NativeGraphDemo";
import { advanceGuestDisplay } from "./graphDisplay";
import { NativeGraphDemoApiError, type NativeGraph, type NativeGraphDemoApi, type NativePrepareRequest, type OperationLookupResult, type PrepareResult } from "./nativeGraphDemoApi";
import { inspectNativeGraph } from "../api/liveApi";

vi.mock("../api/liveApi", async (loadApi) => ({
  ...await loadApi<typeof import("../api/liveApi")>(),
  inspectNativeGraph: vi.fn(),
}));
import type { AuthoredGraphReferenceV1 } from "../api/types";
import type { NativeGraphEntity } from "../api/nativeGraphInspection";
import { SurfaceContextHost, SurfaceContextProvider } from "../surfaceInteraction/contextHost";

// Focus frames the whole temporary neighborhood, not a fixed zoom or hub center.
function expectFocusedNeighborhoodInViewport(): void {
  const scene = screen.getByTestId("graph-scene");
  const svg = scene.closest("svg")!;
  const [, , width, height] = svg.getAttribute("viewBox")!.split(" ").map(Number);
  const [, cameraX, cameraY, zoom] = scene.getAttribute("transform")!
    .match(/translate\(([-.\d]+) ([-.\d]+)\) scale\(([-.\d]+)\)/)!.map(Number);
  expect(zoom).toBeGreaterThan(0);
  const nodes = scene.querySelectorAll("[data-node-id]");
  expect(nodes.length).toBeGreaterThan(0);
  for (const node of nodes) {
    const [, x, y] = node.getAttribute("transform")!.match(/translate\(([-.\d]+) ([-.\d]+)\)/)!.map(Number);
    const circle = node.querySelector(".world-graph-canvas__node-circle")!;
    const radius = Number(circle.getAttribute("r"));
    const centerX = (x + Number(circle.getAttribute("cx"))) * zoom + cameraX;
    const centerY = (y + Number(circle.getAttribute("cy"))) * zoom + cameraY;
    expect(centerX - radius * zoom).toBeGreaterThanOrEqual(0);
    expect(centerX + radius * zoom).toBeLessThanOrEqual(width);
    expect(centerY - radius * zoom).toBeGreaterThanOrEqual(0);
    expect(centerY + radius * zoom).toBeLessThanOrEqual(height);
  }
}

import { createManagedNativeGraphApi } from "./managedNativeGraphApi";

const graph: NativeGraph = {
  world_id: "space:native-demo",
  revision_id: "revision-001",
  graph_sha256: "sha256:graph-001",
  nodes: [
    { id: "entity:mara", name: "Mara", kind: "npc" },
    { id: "entity:tomas", name: "Tomas", kind: "npc" },
    { id: "entity:inn", name: "Lantern Inn", kind: "location" },
  ],
  edges: [{ id: "assertion:stays", source_id: "entity:mara", target_id: "entity:inn", predicate: "stays_at" }],
  storage: "postgres",
  limitations: ["Event typing is not available in this native profile."],
  capabilities: { create: true, connect: true, rename: false, delete: false, object_kinds: ["person", "location"] },
};

const createdGraph: NativeGraph = {
  ...graph,
  revision_id: "revision-002",
  graph_sha256: "sha256:graph-002",
  nodes: [...graph.nodes, { id: "entity:mira", name: "Mira", kind: "person" }],
};

it("finds unresolved document mentions without presenting them as Graph objects", async () => {
  const documentId = "9e5476f5-3a19-4568-8afa-c4573abdef00";
  const searchMentions = vi.fn(async () => [{ document_id: documentId, label: "Élodie", title: "Tideglass notes" }]);
  renderEmbeddedDemo({
    api: makeApi({ searchMentions }), mode: "managed", stateScopeId: "managed:pilot", openBuildHref: "/build?world=pilot",
  });
  fireEvent.click(await screen.findByRole("button", { name: "Find an object · 3 loaded" }));
  fireEvent.change(screen.getByLabelText("Search loaded objects"), { target: { value: "Élodie" } });

  const link = await screen.findByRole("link", { name: "Élodie Tideglass notes" });
  expect(link).toHaveAttribute("href", `/build?world=pilot&documentId=${documentId}`);
  expect(searchMentions).toHaveBeenCalledWith("Élodie", expect.any(AbortSignal));
  expect(screen.queryByRole("button", { name: /Explore Élodie/ })).toBeNull();
});

it("opens an exact indexed object while the canvas is still loading and ignores stale search results", async () => {
  const graphRead = deferred<NativeGraph>();
  const superseded = deferred<readonly AuthoredGraphReferenceV1[]>();
  const inspection = deferred<NativeGraphEntity>();
  const ref: AuthoredGraphReferenceV1 = {
    schema: "dmb_authored_graph_reference_v1", managed_world_id: "pilot",
    native_world_id: graph.world_id, binding_version: 2, graph_revision: graph.revision_id,
    label: "Mara", node_id: "entity:mara",
  };
  const findObjects = vi.fn((_query: string, _signal: AbortSignal) => superseded.promise)
    .mockImplementationOnce(() => superseded.promise)
    .mockResolvedValueOnce([ref]);
  const api = makeApi({ findObjects, readGraph: vi.fn(() => graphRead.promise) });
  vi.mocked(inspectNativeGraph).mockReturnValueOnce(inspection.promise);
  const showModal = HTMLDialogElement.prototype.showModal;
  const close = HTMLDialogElement.prototype.close;
  if (!showModal) HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
  if (!close) HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
  try {
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:pilot" });
    const find = screen.getByRole("button", { name: "Find an object" });
    expect(find).toBeEnabled();
    fireEvent.click(find);
    const input = screen.getByLabelText("Search by exact name");
    fireEvent.change(input, { target: { value: "Tomas" } });
    await waitFor(() => expect(findObjects).toHaveBeenCalledWith("Tomas", expect.any(AbortSignal)));
    fireEvent.change(input, { target: { value: "Mara" } });
    expect(findObjects.mock.calls[0][1].aborted).toBe(true);
    const result = await screen.findByRole("button", { name: "Open Mara (entity:mara)" });
    await act(async () => superseded.resolve([{ ...ref, label: "Tomas", node_id: "entity:tomas" }]));
    expect(screen.queryByRole("button", { name: /Open Tomas/ })).toBeNull();
    fireEvent.click(result);

    const dialog = screen.getByRole("dialog", { name: "Object · Mara" });
    expect(within(dialog).getByText("Loading selected object…")).toBeVisible();
    expect(inspectNativeGraph).toHaveBeenCalledWith({
      managed_world_id: "pilot", native_world_id: graph.world_id, binding_version: 2,
      revision_id: graph.revision_id, scope_mode: "world", campaign_id: null,
    }, { kind: "entity", entity_id: "entity:mara" }, expect.any(AbortSignal));
    fireEvent.click(within(dialog).getByRole("button", { name: "Close object preview" }));
    expect(screen.queryByRole("dialog", { name: "Object · Mara" })).toBeNull();

    findObjects.mockRejectedValueOnce(new NativeGraphDemoApiError("The Graph changed.", "stale_revision", 409))
      .mockResolvedValueOnce([ref]);
    fireEvent.click(find);
    const retry = await screen.findByRole("button", { name: "Retry search" });
    fireEvent.click(retry);
    expect(screen.getByLabelText("Search by exact name")).toHaveFocus();
    const beforeHandoff = await screen.findByRole("button", { name: "Open Mara (entity:mara)" });
    beforeHandoff.focus();
    expect(beforeHandoff).toHaveFocus();
    await act(async () => graphRead.resolve(graph));
    expect(screen.getByLabelText("Search loaded objects")).toHaveValue("Mara");
    expect(screen.getByLabelText("Search loaded objects")).toHaveFocus();
    expect(screen.getByRole("button", { name: "Explore Mara (entity:mara)" })).toBeVisible();
  } finally {
    cleanup();
    HTMLDialogElement.prototype.showModal = showModal;
    HTMLDialogElement.prototype.close = close;
  }
});

const recentConnections = {
  scope: {
    managed_world_id: "pilot", native_world_id: graph.world_id, binding_version: 2,
    revision_id: graph.revision_id, scope_mode: "world", campaign_id: null,
  },
  connections: [{
    id: "assertion:stays", predicate: "stays_at",
    source: { id: "entity:mara", label: "Mara" },
    target: { id: "entity:inn", label: "Lantern Inn" },
  }],
} as const;

it("shows recent admitted links while loading and hands keyboard focus to the complete canvas", async () => {
  const pending = deferred<NativeGraph>();
  const readRecentConnections = vi.fn(async (_signal: AbortSignal) => recentConnections);
  const api = makeApi({ readGraph: () => pending.promise, readRecentConnections });
  renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:pilot" });

  const sample = await screen.findByRole("region", { name: "Recent connections" });
  expect(within(sample).getByText("stays at")).toBeVisible();
  const link = within(sample).getByRole("link", { name: "Mara" });
  expect(link).toHaveAttribute("href", "/graph?world=pilot&node=entity%3Amara");
  expect(screen.queryByTestId("graph-scene")).toBeNull();
  link.focus();
  await act(async () => pending.resolve(graph));

  expect(screen.queryByRole("region", { name: "Recent connections" })).toBeNull();
  expect(document.getElementById("loaded-native-graph-canvas")).toHaveFocus();
  expect(screen.getByTestId("graph-scene").querySelectorAll("[data-node-id]")).toHaveLength(3);
  expect(readRecentConnections.mock.calls[0][0].aborted).toBe(true);
});

it("skips the startup sample on a fast full response", async () => {
  const readRecentConnections = vi.fn(async () => recentConnections);
  renderEmbeddedDemo({ api: makeApi({ readRecentConnections }), mode: "managed", stateScopeId: "managed:pilot" });
  expect(await screen.findByTestId("graph-scene")).toBeVisible();
  expect(readRecentConnections).not.toHaveBeenCalled();
});

it("keeps a focused recent link after failure and moves focus to its independently loaded object", async () => {
  const priorUrl = window.location.href;
  window.history.replaceState(null, "", "/graph?world=pilot");
  try {
    const pending = deferred<NativeGraph>();
    const detail = deferred<NativeGraphEntity>();
    const readGraph = vi.fn(() => pending.promise);
    const inspectCurrentNode = vi.fn(() => detail.promise);
    const api = makeApi({ readGraph, inspectCurrentNode, readRecentConnections: async () => recentConnections });
    const tree = (linkedNodeId?: string) => <SurfaceContextProvider>
      <header className="app-chrome-header"><SurfaceContextHost /></header>
      <NativeGraphDemo api={api} mode="managed" stateScopeId="managed:pilot" linkedNodeId={linkedNodeId} embedded />
    </SurfaceContextProvider>;
    const view = render(tree());
    const link = await screen.findByRole("link", { name: "Mara" });
    link.focus();
    await act(async () => pending.reject(new Error("Failed to fetch")));
    expect(screen.getByRole("button", { name: "Try again" })).toBeVisible();
    expect(link).toHaveFocus();

    fireEvent.click(link);
    const target = new URLSearchParams(window.location.search).get("node");
    expect(window.location.pathname).toBe("/graph");
    expect(target).toBe("entity:mara");
    view.rerender(tree(target!));
    expect(screen.getByRole("region", { name: "The graph is not available yet" })).toHaveFocus();
    expect(inspectCurrentNode).toHaveBeenCalledWith("entity:mara", expect.any(AbortSignal));
    expect(readGraph).toHaveBeenCalledTimes(1);

    await act(async () => detail.resolve(entityDetail(graph.revision_id, true)));
    expect(screen.getByRole("heading", { name: "Unnamed object" })).toHaveFocus();
  } finally {
    window.history.replaceState(null, "", priorUrl);
  }
});

it("removes recent connections if the full Graph denies access", async () => {
  const pending = deferred<NativeGraph>();
  const api = makeApi({ readGraph: () => pending.promise, readRecentConnections: async () => recentConnections });
  renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:pilot" });
  expect(await screen.findByRole("region", { name: "Recent connections" })).toBeVisible();
  await act(async () => pending.reject(new NativeGraphDemoApiError("Forbidden", "forbidden", 403)));
  expect(await screen.findByRole("heading", { name: "Graph access unavailable" })).toBeVisible();
  expect(screen.queryByRole("region", { name: "Recent connections" })).toBeNull();
});

it("bounds document mentions by code point and discards stale links on retyping", async () => {
  vi.useFakeTimers();
  try {
    const search = vi.fn(async (_query: string, _signal: AbortSignal) => [
      { document_id: "page", label: "Mill", title: "Notes" },
    ]);
    const mentions = (query: string) => <GraphUnresolvedMentions query={query} search={search} buildHref="/build" />;
    const { rerender } = render(mentions(" 🌿 "));
    const debounce = () => act(async () => { await vi.advanceTimersByTimeAsync(300); });
    await debounce();
    expect(search).not.toHaveBeenCalled();
    const term = "a".repeat(119) + "🌿";
    rerender(mentions(term + "extra"));
    await debounce();
    expect(search).toHaveBeenCalledWith(term, expect.any(AbortSignal));
    expect(screen.getByRole("link", { name: "Mill Notes" })).toBeVisible();
    rerender(mentions("other"));
    expect(search.mock.calls[0][1].aborted).toBe(true);
    rerender(mentions(term));
    expect(screen.queryByRole("link", { name: "Mill Notes" })).toBeNull();
    await debounce();
    expect(search).toHaveBeenCalledTimes(2);
    expect(screen.getByRole("link", { name: "Mill Notes" })).toBeVisible();
  } finally {
    vi.useRealTimers();
  }
});

const initialCreateObjectURL = Object.getOwnPropertyDescriptor(URL, "createObjectURL");
const initialRevokeObjectURL = Object.getOwnPropertyDescriptor(URL, "revokeObjectURL");

function restoreUrlObjectUrlMethods(): void {
  if (initialCreateObjectURL) Object.defineProperty(URL, "createObjectURL", initialCreateObjectURL);
  else Reflect.deleteProperty(URL, "createObjectURL");
  if (initialRevokeObjectURL) Object.defineProperty(URL, "revokeObjectURL", initialRevokeObjectURL);
  else Reflect.deleteProperty(URL, "revokeObjectURL");
}

function makeApi(overrides: Partial<NativeGraphDemoApi> = {}): NativeGraphDemoApi {
  return {
    readGraph: vi.fn().mockResolvedValue(graph),
    prepare: vi.fn().mockResolvedValue({
      status: "prepared",
      operation_id: "bb9c10ac-c94a-4693-b7bc-4d001c398770",
      parent_revision_id: graph.revision_id,
      review: { summary: "Create Mira as a native person in the current World." },
    }),
    confirm: vi.fn().mockResolvedValue({ status: "committed", created_node_id: "entity:mira", graph: createdGraph }),
    readOperation: vi.fn().mockResolvedValue({ status: "unknown", operation_id: "bb9c10ac-c94a-4693-b7bc-4d001c398770" }),
    ...overrides,
  };
}

function renderEmbeddedDemo(props: Omit<NativeGraphDemoProps, "embedded"> = {}) {
  return render(<SurfaceContextProvider>
    <header className="app-chrome-header"><SurfaceContextHost /></header>
    <NativeGraphDemo {...props} embedded />
  </SurfaceContextProvider>);
}

function graphAction(name: string) {
  const existing = screen.queryByRole("button", { name, exact: true });
  if (existing) return existing;
  const menu = ["Refresh", "Info", "Export snapshot"].includes(name) ? "More graph actions"
    : ["Show overview", "Expand neighborhood"].includes(name) ? "Focused neighborhood" : "Graph tools";
  fireEvent.click(screen.getByRole("button", { name: menu, exact: true }));
  return screen.getByRole("button", { name, exact: true });
}

function revealControl() {
  if (!screen.queryByRole("checkbox", { name: /Show objects without listed relationships/ }))
    fireEvent.click(screen.getByRole("button", { name: "Graph view options", exact: true }));
  return screen.getByRole("checkbox", { name: /Show objects without listed relationships/ });
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((accept, fail) => { resolve = accept; reject = fail; });
  return { promise, resolve, reject };
}

function entityDetail(revisionId: string, found = false, nativeWorldId = "space:native-demo"): NativeGraphEntity {
  return {
    schema: "dmb_native_graph_entity_v1",
    scope: {
      managed_world_id: "managed:world-17",
      native_world_id: nativeWorldId,
      binding_version: 1,
      revision_id: revisionId,
      scope_mode: "world",
      campaign_id: null,
    },
    entity: { found, assertions: [], evidence: [], completeness: { status: "complete", reason: null } },
  };
}

describe("NativeGraphDemo", () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    document.head.innerHTML = '<meta name="native-demo-capability" content="demo-test">';
  });

  afterEach(() => {
    cleanup();
    restoreUrlObjectUrlMethods();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  function corpusGraph(): NativeGraph {
    const nodes = Array.from({ length: 1404 }, (_, i) => ({ id: `entity:${i}`, name: `Object ${String(i).padStart(4, "0")}`, kind: i % 2 ? "npc" : "location" }));
    const edges = Array.from({ length: 559 }, (_, i) => ({
      id: `assertion:${i}`, source_id: nodes[i < 43 ? i : 800 + i - 43].id,
      target_id: nodes[i < 43 ? i + 1 : 801 + i - 43].id, predicate: "linked_to",
    }));
    return { ...graph, nodes, edges };
  }

  it("shows an unconnected node when a small managed World is reopened, and lets the owner hide it", async () => {
    const isolated: NativeGraph = { ...graph, nodes: [{ id:"entity:bridge", name:"Hollow Bridge", kind:"location" }], edges:[] };
    const api = makeApi({ readGraph: vi.fn().mockResolvedValue(isolated) });
    const view = renderEmbeddedDemo({ api, mode:"managed", stateScopeId:"managed:new-world" });
    expect(await screen.findByRole("button", {name:"Hollow Bridge, location"})).toBeInTheDocument();
    const control = revealControl();
    expect(control).toBeChecked();
    fireEvent.click(control);
    expect(screen.queryByRole("button", {name:"Hollow Bridge, location"})).not.toBeInTheDocument();
    view.unmount();
    renderEmbeddedDemo({ api, mode:"managed", stateScopeId:"managed:new-world" });
    expect(await screen.findByRole("button", {name:"Hollow Bridge, location"})).toBeInTheDocument();
  });

  it("keeps unconnected objects hidden by default in a large managed World", async () => {
    const large = corpusGraph();
    renderEmbeddedDemo({ api:makeApi({ readGraph:vi.fn().mockResolvedValue(large) }), mode:"managed", stateScopeId:"managed:large" });
    await screen.findByRole("button", {name:/Object 0000, location/});
    expect(revealControl()).not.toBeChecked();
  });

  it("shows recorded names, searches hidden alternatives and leaves native identities and exports intact", async () => {
    const namedGraph: NativeGraph = { ...graph, nodes: graph.nodes.map((node) => node.id === "entity:tomas" ? {
      ...node, name: "Multiple recorded names · tomas", kind: "object",
      presentation: { recorded_names: ["Zed", "Captain Tomas", "Tomas"], classification_terms: ["dungeonbuddy:character"] },
    } : node) };
    const api = makeApi({ readGraph: vi.fn().mockResolvedValue(namedGraph) });
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:names" });
    await screen.findByRole("button", { name: /Mara, npc/i });
    fireEvent.click(revealControl());
    expect(document.querySelector('[data-node-id="entity:tomas"]')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Find an object · 3 loaded" }));
    fireEvent.change(screen.getByLabelText("Search loaded objects"), { target: { value: "Zed" } });
    fireEvent.click(screen.getByRole("button", { name: "Explore Captain Tomas / Tomas (+1 more) (entity:tomas)" }));
    expect(await screen.findByRole("button", { name: "Captain Tomas / Tomas (+1 more), character (role unspecified)" })).toHaveAttribute("data-node-id", "entity:tomas");
    expect(screen.getByText("Recorded names (3)")).toBeInTheDocument();
    expect(namedGraph.nodes[1].name).toBe("Multiple recorded names · tomas");
    expect(namedGraph.nodes[1].kind).toBe("object");
    expect(api.prepare).not.toHaveBeenCalled();
    expect(api.confirm).not.toHaveBeenCalled();
    expect(localStorage.length).toBe(0);
  });

  it("reveals an exact committed create during recovery without guessing the object from its name", async () => {
    const operationId = "bb9c10ac-c94a-4693-b7bc-4d001c398770";
    const key = `dungeonmind-native-demo:draft:${encodeURIComponent(graph.world_id)}`;
    sessionStorage.setItem(key, JSON.stringify({ version: 1, world_id: graph.world_id,
      draft: { objectName: "Mira", objectKind: "person", sourceId: "", targetId: "", predicate: "" },
      pending: { operation_id: operationId, expected_revision_id: graph.revision_id, kind: "create_object", name: "Mira", object_kind: "person" },
      pending_phase: "confirm", placement: null,
    }));
    const readback = { ...createdGraph, nodes: [...createdGraph.nodes, { id: "entity:other-mira", name: "Mira", kind: "person" }] };
    const api = makeApi({ readOperation: vi.fn().mockResolvedValue({ status: "committed", operation_id: operationId, graph: readback, created_node_id: "entity:mira" }) });
    renderEmbeddedDemo({ api });
    await waitFor(() => expect(document.querySelector('[data-node-id="entity:mira"]')).toHaveAttribute("aria-pressed", "true"));
    expect(document.querySelector('[data-node-id="entity:other-mira"]')).not.toBeInTheDocument();
    expect(api.prepare).not.toHaveBeenCalled();
    expect(api.confirm).not.toHaveBeenCalled();
    expect(JSON.parse(sessionStorage.getItem(key) ?? "null").pending).toBeNull();
  });

  it("searches all 1404 objects and focuses/expands a late object without integrity warnings", async () => {
    const indexGraph = vi.spyOn(projection, "indexLocalWorldGraph");
    const present = vi.spyOn(presentation, "nativeGraphPresentation");
    const label = vi.spyOn(explorer, "compactNodeLabel");
    const corpus = corpusGraph();
    const filterEdges = vi.spyOn(corpus.edges, "filter");
    const api = makeApi({ readGraph: vi.fn().mockResolvedValue(corpus), inspectNode: vi.fn().mockResolvedValue(entityDetail(corpus.revision_id, false)) });
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Corpus", stateScopeId: "managed:world-17" });
    const compact = await screen.findByRole("button", { name: "Show full overview" });
    expect(document.querySelectorAll("[data-node-id]")).toHaveLength(64);
    fireEvent.click(compact);
    expect(compact).toHaveAccessibleName("Show compact overview");
    expect(localStorage.getItem("dungeonmind-native-demo:compact-overview:managed%3Aworld-17")).toBe("false");
    await screen.findByText(/561\/1404 objects shown · 559 relationships/);
    expect(document.querySelectorAll("[data-node-id]")).toHaveLength(561);
    expect(document.querySelectorAll("[data-edge-id]")).toHaveLength(559);
    expect(screen.getByTestId("graph-scene")).toHaveAttribute("data-detail", "overview");
    expect(screen.queryByLabelText("Graph projection diagnostics")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Find an object · 1404 loaded" }));
    expect(within(screen.getByRole("list", {name: "Matching graph objects"})).getAllByRole("button")).toHaveLength(20);
    fireEvent.click(screen.getByRole("button", {name: "Next objects"}));
    expect(present).toHaveBeenCalledTimes(corpus.nodes.length);
    expect(label).not.toHaveBeenCalled();
    expect(screen.getByText("Page 2 of 71")).toBeInTheDocument();
    fireEvent.keyDown(screen.getByLabelText("Search loaded objects"), { key: "Escape" });
    expect(screen.queryByLabelText("Search loaded objects")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Find an object · 1404 loaded" }));
    expect(screen.getByText("Page 2 of 71")).toBeInTheDocument();
    expect(screen.getByRole("button", {name: "Explore Object 0020 (entity:20)"})).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Search loaded objects"), {target: {value: "entity:1000"}});
    fireEvent.click(screen.getByRole("button", {name: "Explore Object 1000 (entity:1000)"}));
    await waitFor(() => expect(api.inspectNode).toHaveBeenCalledWith(corpus, "entity:1000", expect.any(AbortSignal)));
    expect(document.querySelectorAll("[data-node-id]")).toHaveLength(3);
    expect(screen.getByRole("button", {name: "Object 1000, location"})).toHaveAttribute("aria-pressed", "true");
    expectFocusedNeighborhoodInViewport();
    fireEvent.click(graphAction("Expand neighborhood"));
    expect(document.querySelectorAll("[data-node-id]")).toHaveLength(5);
    expect(document.querySelector('[data-node-id="entity:1002"]')).toBeInTheDocument();
    fireEvent.click(graphAction("Show overview"));
    expect(screen.getByRole("button", { name: "Find an object · 1404 loaded" })).toHaveFocus();
    expect(screen.queryByRole("button", { name: "Focused neighborhood" })).not.toBeInTheDocument();
    expect(document.querySelectorAll("[data-node-id]")).toHaveLength(561);
    fireEvent.click(screen.getByRole("button", { name: "Find an object · 1404 loaded" }));
    fireEvent.click(screen.getByRole("button", {name: "Explore Object 1000 (entity:1000)"}));
    expect(document.querySelectorAll("[data-node-id]")).toHaveLength(3);
    expect(filterEdges).not.toHaveBeenCalled();
    expect(indexGraph).toHaveBeenCalledTimes(1);
    expect(label.mock.calls.filter(([node]) => node.id === "entity:1000")).toHaveLength(1);
    expect(api.prepare).not.toHaveBeenCalled();
    expect(api.confirm).not.toHaveBeenCalled();
  });

  it("ranks an exact object name above a page of Event title matches", async () => {
    const corpus = corpusGraph();
    const graph = {
      ...corpus,
      nodes: [
        ...corpus.nodes.slice(0, 25).map(node => ({ ...node, name: "An Event involving Lysandra", kind: "event" })),
        { ...corpus.nodes[25]!, name: "Lysandra" },
      ],
      edges: [],
    };
    renderEmbeddedDemo({ api: makeApi({ readGraph: vi.fn().mockResolvedValue(graph) }) });
    fireEvent.click(await screen.findByRole("button", { name: "Find an object · 26 loaded" }));
    fireEvent.change(screen.getByLabelText("Search loaded objects"), { target: { value: " lysandra " } });
    const results = within(screen.getByRole("list", { name: "Matching graph objects" })).getAllByRole("button");
    expect(results[0]).toHaveAccessibleName("Explore Lysandra (entity:25)");
    expect(screen.getByText(/26 matching objects/)).toBeInTheDocument();
  });

  it("frames the overview after fitting a late isolated neighborhood", async () => {
    const corpus = corpusGraph();
    localStorage.setItem(`dungeonmind-native-demo:layout:${encodeURIComponent(corpus.world_id)}`, JSON.stringify({"entity:1403": {x: 5800, y: 5800}}));
    vi.stubGlobal("ResizeObserver", undefined);
    renderEmbeddedDemo({api: makeApi({readGraph: vi.fn().mockResolvedValue(corpus)})});
    fireEvent.click(await screen.findByRole("button", { name: "Find an object · 1404 loaded" }));
    const scene = screen.getByTestId("graph-scene");
    fireEvent.click(screen.getByRole("button", {name: "Fit graph"}));
    const overviewCamera = scene.getAttribute("transform");
    fireEvent.change(screen.getByLabelText("Search loaded objects"), {target: {value: "entity:1403"}});
    fireEvent.click(screen.getByRole("button", {name: "Explore Object 1403 (entity:1403)"}));
    fireEvent.click(screen.getByRole("button", {name: "Fit graph"}));
    expect(document.querySelectorAll("[data-node-id]")).toHaveLength(1);
    expect(scene.getAttribute("transform")).not.toBe(overviewCamera);
    fireEvent.click(graphAction("Show overview"));
    // The explicitly selected isolate remains available alongside the connected overview.
    expect(document.querySelectorAll("[data-node-id]")).toHaveLength(562);
    expect(document.querySelector('[data-node-id="entity:1403"]')).toHaveAttribute("aria-pressed", "true");
    const revealedOverviewCamera = scene.getAttribute("transform");
    fireEvent.click(screen.getByRole("button", {name: "Fit graph"}));
    expect(scene.getAttribute("transform")).toBe(revealedOverviewCamera);
  });

  it("aborts an active graph refresh on unmount", async () => {
    const graph = corpusGraph();
    const stalled = deferred<NativeGraph>();
    const readGraph = vi.fn<(signal?: AbortSignal) => Promise<NativeGraph>>()
      .mockResolvedValueOnce(graph)
      .mockReturnValueOnce(stalled.promise);
    const view = renderEmbeddedDemo({ api: makeApi({ readGraph }), mode: "managed", worldTitle: "Corpus", stateScopeId: "managed:world-17" });
    await screen.findByRole("button", { name: "Find an object · 1404 loaded" });
    const refresh = graphAction("Refresh");
    act(() => {
      refresh.click();
      refresh.click();
    });
    expect(readGraph).toHaveBeenCalledTimes(2);
    const signal = readGraph.mock.calls[1][0];
    expect(signal?.aborted).toBe(false);
    view.unmount();
    expect(signal?.aborted).toBe(true);
  });

  it.each([false, true])("clears and reframes exploration on revision refresh (after Fit: %s)", async (afterFit) => {
    const corpus = corpusGraph();
    vi.stubGlobal("ResizeObserver", undefined);
    localStorage.setItem(`dungeonmind-native-demo:layout:managed%3Aworld-17:${encodeURIComponent(corpus.world_id)}`, JSON.stringify({"entity:1403": {x: 5800, y: 5800}}));
    const revised = {...corpus, revision_id: "revision-003", graph_sha256: "sha256:graph-003"};
    localStorage.setItem("dungeonmind-native-demo:compact-overview:managed%3Aworld-17", "false");
    const delayed = deferred<NativeGraphEntity>();
    const api = makeApi({ readGraph: vi.fn().mockResolvedValueOnce(corpus).mockResolvedValueOnce(revised), inspectNode: vi.fn(() => delayed.promise) });
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Corpus", stateScopeId: "managed:world-17" });
    fireEvent.click(await screen.findByRole("button", { name: "Find an object · 1404 loaded" }));
    fireEvent.click(screen.getByRole("button", {name: "Fit graph"}));
    const scene = screen.getByTestId("graph-scene");
    const overviewCamera = scene.getAttribute("transform");
    fireEvent.change(screen.getByLabelText("Search loaded objects"), {target: {value: "Object 1403"}});
    fireEvent.click(screen.getByRole("button", {name: "Explore Object 1403 (entity:1403)"}));
    expect(document.querySelectorAll("[data-node-id]")).toHaveLength(1);
    expect(document.querySelector('[data-node-id="entity:1403"]')).toBeInTheDocument();
    if (afterFit) fireEvent.click(screen.getByRole("button", {name: "Fit graph"}));
    fireEvent.click(graphAction("Refresh"));
    await waitFor(() => expect(document.querySelectorAll("[data-node-id]")).toHaveLength(561));
    fireEvent.click(screen.getByRole("button", { name: "Find an object · 1404 loaded" }));
    expect(screen.getByLabelText("Search loaded objects")).toHaveValue("");
    expect(document.querySelectorAll("[data-node-id]")).toHaveLength(561);
    expect(screen.queryByRole("group", {name: "Neighborhood controls"})).not.toBeInTheDocument();
    expect(scene.getAttribute("transform")).toBe(overviewCamera);
    await act(async () => delayed.resolve(entityDetail(corpus.revision_id, false)));
    expect(screen.queryByText("This object is unavailable in the selected revision.")).not.toBeInTheDocument();
    expect(screen.queryByRole("complementary", {name: "Selected object details"})).not.toBeInTheDocument();
  });

  it("lets the embedded bounded index graph use the available page width", () => {
    const css = readFileSync(new NodeURL("./nativeGraphDemo.css", import.meta.url), "utf8");
    expect(css).toMatch(/\.app-wrap\[data-workspace-layout="bounded"\]:has\(\.native-demo-shell--embedded\)\s*\{\s*max-width:\s*none;\s*\}/);
    const embeddedLayout = css.match(/\.native-demo-shell--embedded > \.native-demo-layout--embedded\s*\{([^}]+)\}/)?.[1] ?? "";
    expect(embeddedLayout).toMatch(/width:\s*100%;/);
    expect(embeddedLayout).not.toMatch(/max-width|1600px/);
    expect(css).toMatch(/\.native-demo-layout\s*\{\s*width:\s*min\(1500px,\s*100%\);/);
  });

  it("uses the server graph and makes create a prepare-review-confirm sequence", async () => {
    const user = userEvent.setup();
    const api = makeApi();
    const uuid = vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValue("bb9c10ac-c94a-4693-b7bc-4d001c398770");
    render(<NativeGraphDemo api={api} />);

    expect(await screen.findByRole("heading", { name: "The living graph" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "DungeonMind native graph" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Mara, npc/i })).toHaveAttribute("data-node-id", "entity:mara");
    expect(screen.getByText(/Event typing is not supported by this DungeonMind profile yet/)).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /Event · unavailable/ })).toBeDisabled();
    expect(document.querySelector(".native-demo-graph-meta")).toHaveTextContent("3 objects");
    expect(document.querySelector(".world-graph-canvas__feedback")).toHaveTextContent("3 objects · 1 relationships");
    expect(screen.getByText(/Drag the background to pan. Drag an object to move it/)).toBeInTheDocument();
    expect(screen.queryByText(/Choose Move nodes to fix a bubble in place/)).not.toBeInTheDocument();
    expect(screen.getByText(/Rename is unavailable/)).toBeInTheDocument();
    expect(screen.getByText(/Delete is unavailable/)).toBeInTheDocument();

    await user.type(screen.getByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));

    await screen.findByText("Create Mira as a native person in the current World.");
    expect(api.prepare).toHaveBeenCalledWith({
      operation_id: "bb9c10ac-c94a-4693-b7bc-4d001c398770",
      expected_revision_id: "revision-001",
      kind: "create_object",
      name: "Mira",
      object_kind: "person",
    });
    expect(api.confirm).not.toHaveBeenCalled();
    expect(screen.getByDisplayValue("Mira")).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Confirm in DungeonMind" }));

    expect(await screen.findByText(/is committed\. The graph below is the server readback/)).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: /Mira, person/i })).toHaveAttribute("data-node-id", "entity:mira");
    expect(api.confirm).toHaveBeenCalledWith("bb9c10ac-c94a-4693-b7bc-4d001c398770");
    expect(uuid).toHaveBeenCalledOnce();
  });

  it("puts the embedded explorer in Surface context and keeps only one compact panel open", async () => {
    const user = userEvent.setup();
    const api = makeApi();
    renderEmbeddedDemo({ api });

    expect(await screen.findByRole("button", { name: /Mara, npc/i })).toBeInTheDocument();
    const navbar = within(screen.getByTestId("surface-context-host"));
    expect(navbar.getByText("Buddy playground · private graph")).toBeInTheDocument();
    expect(navbar.getByText("Saved to DungeonMind")).toBeInTheDocument();
    expect(graphAction("Add object")).toBeEnabled();
    expect(graphAction("Connect")).toBeEnabled();
    expect(graphAction("Refresh")).toBeEnabled();
    expect(graphAction("Info")).toBeEnabled();
    expect(graphAction("Export snapshot")).toBeEnabled();
    expect(navbar.getByRole("button", { name: "Fit graph" })).toBeEnabled();
    expect(document.querySelector(".native-demo-graph-meta")).toBeNull();
    const canvas = screen.getByRole("region", { name: "Local World graph canvas" });
    expect(within(canvas).queryByRole("button", { name: "Fit graph" })).not.toBeInTheDocument();
    expect(within(canvas).queryByText(/loaded objects ·/)).not.toBeInTheDocument();
    expect(document.querySelector(".native-demo-canvas-help")).toBeNull();
    await user.keyboard("{Escape}");
    await user.click(screen.getByRole("button", { name: /Mara, npc/i }));
    const find = navbar.getByRole("button", { name: "Find an object · 3 loaded" });
    await user.click(find);
    expect(screen.getByLabelText("Search loaded objects")).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(find).toHaveFocus();
    expect(screen.getByRole("complementary", { name: "Selected object details" })).toBeInTheDocument();
    const more = navbar.getByRole("button", { name: "More graph actions" });
    await user.click(more);
    expect(more).toHaveAttribute("aria-expanded", "true");
    await user.keyboard("{Escape}");
    expect(more).toHaveAttribute("aria-expanded", "false");
    expect(more).toHaveFocus();
    expect(screen.queryByRole("heading", { name: "The graph so far" })).not.toBeInTheDocument();
    expect(screen.getByTestId("graph-scene").querySelector(".world-graph-canvas__node circle")).not.toBeNull();
    expect(document.querySelector(".native-demo-shell--embedded .world-graph-canvas__viewport")).toBeInTheDocument();

    await user.click(graphAction("Add object"));
    await user.type(screen.getByLabelText("Name"), "Aster");
    await user.click(graphAction("Connect"));
    expect(screen.queryByLabelText("Name")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Relationship")).toBeInTheDocument();
    await user.click(graphAction("Add object"));
    expect(screen.getByLabelText("Name")).toHaveValue("Aster");
    expect(screen.queryByLabelText("Relationship")).not.toBeInTheDocument();

    await user.click(graphAction("Info"));
    expect(screen.queryByLabelText("Name")).not.toBeInTheDocument();
    expect(screen.getByText(/This private synthetic graph is backed by DungeonMind/)).toBeInTheDocument();
    expect(screen.getByText(/With the graph focused,.*hold Ctrl and scroll over the graph/)).toBeInTheDocument();
    expect(screen.getByText("Rename is unavailable")).toBeInTheDocument();
    expect(screen.getByText("Delete is unavailable")).toBeInTheDocument();
    expect(screen.getByText(/Clearing cookies or session expiry loses the link to this graph/)).toBeInTheDocument();
  });

  it("keeps incoming and outgoing snapshot connections in guest details", async () => {
    renderEmbeddedDemo({ api: makeApi(), mode: "guest" });
    fireEvent.click(await screen.findByRole("button", { name: "Mara, npc" }));
    expect(screen.getByText("stays_at → Lantern Inn")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Lantern Inn, location" }));
    expect(screen.getByText("Mara → stays_at → Lantern Inn")).toBeInTheDocument();
  });

  it("shows loaded snapshot connections, focuses only on request, restores focus camera and lets Fit clear focus", async () => {
    const user = userEvent.setup();
    const api = makeApi();
    let notifySvgResize!: ResizeObserverCallback;
    class TestResizeObserver {
      constructor(private readonly callback: ResizeObserverCallback) {}
      observe(target: Element) { if (target.tagName.toLowerCase() === "svg") notifySvgResize = this.callback; }
      unobserve() {}
      disconnect() {}
    }
    vi.stubGlobal("ResizeObserver", TestResizeObserver);
    renderEmbeddedDemo({ api });

    const mara = await screen.findByRole("button", { name: /Mara, npc/i });
    const canvas = document.getElementById("loaded-native-graph-canvas");
    const svg = screen.getByRole("group", { name: "DungeonMind native graph world graph" });
    expect(canvas).toBe(svg);
    canvas?.focus();
    expect(svg).toHaveFocus();
    let svgWidth = 640;
    vi.spyOn(svg, "getBoundingClientRect").mockImplementation(() => ({ width: svgWidth, height: 360, x: 0, y: 0, top: 0, right: svgWidth, bottom: 360, left: 0, toJSON: () => ({}) }));
    act(() => notifySvgResize([{ contentRect: { width: 640, height: 360 } } as ResizeObserverEntry], {} as ResizeObserver));
    const scene = screen.getByTestId("graph-scene");
    const beforeSelection = scene.getAttribute("transform");

    await user.click(mara);
    expect(screen.getByRole("heading", { name: "Mara" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Connections in this loaded snapshot" })).toBeInTheDocument();
    expect(screen.getByText("stays_at → Lantern Inn")).toBeInTheDocument();
    svgWidth = 500;
    act(() => notifySvgResize([{ contentRect: { width: 500, height: 360 } } as ResizeObserverEntry], {} as ResizeObserver));
    expect(scene.getAttribute("transform")).toBe(beforeSelection);
    expect(api.inspectNode).toBeUndefined();

    await user.click(screen.getByRole("button", { name: "Focus" }));
    await waitFor(() => expect(scene.getAttribute("transform")).not.toBe(beforeSelection));
    expectFocusedNeighborhoodInViewport();

    await user.click(screen.getByRole("button", { name: "Exit focus" }));
    await waitFor(() => expect(scene.getAttribute("transform")).toBe(beforeSelection));
    expect(screen.queryByRole("button", { name: "Exit focus" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Focus" }));
    await waitFor(() => expect(scene.getAttribute("transform")).not.toBe(beforeSelection));
    await user.click(screen.getByRole("button", { name: "Fit graph" }));
    expect(screen.queryByRole("button", { name: "Exit focus" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Close details" }));
    await waitFor(() => expect(mara).toHaveFocus());
    expect(screen.queryByRole("heading", { name: "Connections in this loaded snapshot" })).not.toBeInTheDocument();
    await user.click(mara);
    expect(screen.getByRole("heading", { name: "Connections in this loaded snapshot" })).toBeInTheDocument();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(mara).toHaveFocus());
    expect(screen.queryByRole("heading", { name: "Connections in this loaded snapshot" })).not.toBeInTheDocument();
  });

  it("shows the admitted saved object while the full Graph is still pending", async () => {
    const canvas = deferred<NativeGraph>();
    const detail = entityDetail(graph.revision_id, true);
    detail.entity.assertions = [{
      assertion_id: "assertion:saved-name", subject_entity_id: "entity:inn", predicate: "dnd5e:name",
      value: { kind: "literal", value: "Lantern Inn" },
      metadata: {
        scope: [], visibility: null, epistemic_basis: "asserted", claim_mode: "fact", standing: "provisional",
        evidence_ref_ids: [], temporal_scope: null, domain_metadata: [],
      },
    }];
    const api = makeApi({
      readGraph: vi.fn(() => canvas.promise),
      inspectCurrentNode: vi.fn().mockResolvedValue(detail),
      inspectNode: vi.fn().mockResolvedValue(detail),
    });
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "world-17", linkedNodeId: "entity:inn" });

    expect(await screen.findByRole("heading", { name: "Lantern Inn" })).toBeInTheDocument();
    expect(screen.queryByTestId("graph-scene")).not.toBeInTheDocument();
    expect(api.inspectCurrentNode).toHaveBeenCalledExactlyOnceWith("entity:inn", expect.any(AbortSignal));

    screen.getByText("Identity records and revision").focus();
    expect(screen.getByText("Identity records and revision")).toHaveFocus();
    await act(async () => { canvas.resolve(graph); });
    expect(screen.getByTestId("graph-scene")).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { name: "Lantern Inn" })).toHaveLength(1);
    await waitFor(() => expect(screen.getByRole("heading", { name: "Lantern Inn" })).toHaveFocus());
    expect(api.inspectNode).toHaveBeenCalledWith(graph, "entity:inn", expect.any(AbortSignal));
    expect(vi.mocked(api.inspectCurrentNode!).mock.calls[0][1].aborted).toBe(true);
  });

  it("cancels a linked object lookup when the World changes", async () => {
    const canvas = deferred<NativeGraph>();
    const object = deferred<NativeGraphEntity>();
    const api = makeApi({
      readGraph: vi.fn(() => canvas.promise),
      inspectCurrentNode: vi.fn(() => object.promise),
    });
    const view = renderEmbeddedDemo({
      api, mode: "managed", stateScopeId: "world-17", linkedNodeId: "entity:inn",
    });
    const signal = vi.mocked(api.inspectCurrentNode!).mock.calls[0][1];
    view.rerender(<SurfaceContextProvider>
      <SurfaceContextHost />
      <NativeGraphDemo api={api} mode="managed" stateScopeId="world-18" embedded />
    </SurfaceContextProvider>);

    expect(signal.aborted).toBe(true);
    await act(async () => { object.resolve(entityDetail(graph.revision_id, true)); });
    expect(screen.queryByRole("heading", { name: "Unnamed object" })).not.toBeInTheDocument();
  });

  it("rechecks an early object after the graph API is replaced with the same read method", async () => {
    const canvas = deferred<NativeGraph>();
    const replacement = deferred<NativeGraphEntity>();
    const read = vi.fn<NonNullable<NativeGraphDemoApi["inspectCurrentNode"]>>()
      .mockResolvedValueOnce(entityDetail(graph.revision_id, true))
      .mockReturnValueOnce(replacement.promise);
    const api = makeApi({ readGraph: vi.fn(() => canvas.promise), inspectCurrentNode: read });
    const props = { mode: "managed" as const, stateScopeId: "world-17", linkedNodeId: "entity:inn" };
    const tree = (client: NativeGraphDemoApi) => <SurfaceContextProvider>
      <SurfaceContextHost />
      <NativeGraphDemo api={client} {...props} embedded />
    </SurfaceContextProvider>;
    const view = render(tree(api));
    expect(await screen.findByRole("heading", { name: "Unnamed object" })).toBeInTheDocument();

    view.rerender(tree({ ...api }));
    expect(read.mock.calls[0][1].aborted).toBe(true);
    expect(read).toHaveBeenCalledTimes(2);
    expect(screen.queryByRole("heading", { name: "Unnamed object" })).not.toBeInTheDocument();
  });

  it("removes an early object if Graph access is denied", async () => {
    const canvas = deferred<NativeGraph>();
    const api = makeApi({
      readGraph: vi.fn(() => canvas.promise),
      inspectCurrentNode: vi.fn().mockResolvedValue(entityDetail(graph.revision_id, true)),
    });
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "world-17", linkedNodeId: "entity:inn" });
    expect(await screen.findByRole("heading", { name: "Unnamed object" })).toBeInTheDocument();

    await act(async () => {
      canvas.reject(new NativeGraphDemoApiError("World access ended", "forbidden", 403));
    });
    expect(await screen.findByRole("heading", { name: "Graph access unavailable" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Unnamed object" })).not.toBeInTheDocument();
  });

  it("opens the exact saved node from a Graph record link", async () => {
    const user = userEvent.setup();
    const project = vi.spyOn(projection, "projectLocalWorldGraph");
    renderEmbeddedDemo({ api: makeApi(), mode: "managed", stateScopeId: "world-17", linkedNodeId: "entity:inn" });
    expect(await screen.findByRole("heading", { name: "Lantern Inn" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Saved relationship" })).not.toBeInTheDocument();
    expect(new Set(project.mock.calls.map(([, options]) => options?.focusObjectId)))
      .toEqual(new Set(["entity:inn"]));
    const scene = screen.getByTestId("graph-scene");
    await user.click(await screen.findByRole("button", { name: "Exit focus" }));
    const restored = scene.getAttribute("transform");
    await user.click(screen.getByRole("button", { name: "Fit graph" }));
    expect(scene).toHaveAttribute("transform", restored);
  });

  it("opens the directed relationship identified by a Graph record link", async () => {
    const project = vi.spyOn(projection, "projectLocalWorldGraph");
    renderEmbeddedDemo({ api: makeApi(), mode: "managed", stateScopeId: "world-17", linkedEdgeId: "assertion:stays" });
    expect(await screen.findByRole("region", { name: "Saved relationship" }))
      .toHaveTextContent("Mara → stays at → Lantern Inn");
    expect(new Set(project.mock.calls.map(([, options]) => options?.focusObjectId)))
      .toEqual(new Set(["entity:mara"]));
  });

  it("shows managed inspection from the exact loaded snapshot through the shared details view", async () => {
    const user = userEvent.setup();
    const api = makeApi({ inspectNode: vi.fn().mockResolvedValue(entityDetail(graph.revision_id, false)) });
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:world-17" });
    await user.click(await screen.findByRole("button", { name: /Mara, npc/i }));

    expect(await screen.findByText("This object is unavailable in the selected revision.")).toBeInTheDocument();
    expect(api.inspectNode).toHaveBeenCalledWith(graph, "entity:mara", expect.any(AbortSignal));
    expect(screen.getByRole("navigation", { name: "Node explorer controls" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Mara" })).toBeInTheDocument();
  });

  it("keeps the inspector open without re-reading an equivalent managed snapshot", async () => {
    const fetcher = vi.fn(async (path: RequestInfo | URL) => {
      if (String(path).endsWith("/graph")) {
        return Response.json({
          schema: "dmb_native_graph_explorer_v1",
          managed_world_id: "managed:world-17",
          native_world_id: graph.world_id,
          binding_version: 1,
          graph,
        });
      }
      return Response.json(entityDetail(graph.revision_id));
    });
    const { api } = createManagedNativeGraphApi("managed:world-17", { fetcher });
    const inspect = vi.spyOn(api, "inspectNode");
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:world-17" });
    await userEvent.click(await screen.findByRole("button", { name: /Mara, npc/i }));
    await screen.findByText("This object is unavailable in the selected revision.");
    fireEvent.click(graphAction("Refresh"));
    await screen.findByText(/Latest graph revision loaded/);
    expect(screen.getByRole("heading", { name: "Mara" })).toBeInTheDocument();
    expect(inspect).toHaveBeenCalledTimes(1);
  });

  it("opens a connected object's dossier, returns Back and preserves the loaded revision", async () => {
    const user = userEvent.setup();
    const detailed = entityDetail(graph.revision_id, true);
    detailed.entity.assertions = [{ assertion_id: "assertion:stays", subject_entity_id: "entity:mara", predicate: "dungeonbuddy.custom:located_in", value: { kind: "entity_ref", entity_id: "entity:inn" }, metadata: { scope: [], visibility: null, epistemic_basis: "asserted", claim_mode: "dungeonbuddy.claim:fact", standing: "provisional", evidence_ref_ids: [], temporal_scope: null, domain_metadata: [] } }];
    const api = makeApi({ inspectNode: vi.fn().mockResolvedValue(detailed) });
    renderEmbeddedDemo({ api, mode: "managed", entityOnlyDetails: true, stateScopeId: "managed:history" });
    await user.click(await screen.findByRole("button", { name: /Mara, npc/i }));
    await user.click(await screen.findByText(/Places mentioned/));
    await user.click(screen.getByRole("button", { name: "Explore Lantern Inn" }));
    expect(await screen.findByRole("heading", { name: "Lantern Inn" })).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Back to Mara" }));
    expect(await screen.findByRole("heading", { name: "Mara" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Mara" })).toHaveFocus();
    expect(screen.queryByRole("button", { name: /^Back to/ })).not.toBeInTheDocument();
    expect(api.inspectNode).toHaveBeenLastCalledWith(graph, "entity:mara", expect.any(AbortSignal));
    expect(api.prepare).not.toHaveBeenCalled();
    expect(api.confirm).not.toHaveBeenCalled();
  });

  it("rejects late managed inspection responses after the selected node changes", async () => {
    const user = userEvent.setup();
    const maraDetail = deferred<NativeGraphEntity>();
    const api = makeApi({
      inspectNode: vi.fn((_snapshot, nodeId) => nodeId === "entity:mara" ? maraDetail.promise : Promise.reject(new Error("Tomas detail unavailable"))),
    });
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:world-17" });
    const mara = await screen.findByRole("button", { name: /Mara, npc/i });
    await user.click(mara);
    expect(await screen.findByText(/Loading this object from the loaded World revision/)).toBeInTheDocument();
    expect(api.inspectNode).toHaveBeenCalledWith(graph, "entity:mara", expect.any(AbortSignal));
    await user.click(screen.getByRole("button", { name: /Tomas, npc/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Tomas detail unavailable");

    maraDetail.resolve(entityDetail(graph.revision_id, false));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Tomas detail unavailable"));
    expect(screen.queryByText("This object is unavailable in the selected revision.")).not.toBeInTheDocument();
  });

  it("clears stale focus and refits the overview when refreshing a neighborhood", async () => {
    const user = userEvent.setup();
    const revisedGraph = { ...graph, revision_id: "revision-003", graph_sha256: "sha256:graph-003" };
    const readGraph = vi.fn().mockResolvedValueOnce(graph).mockResolvedValueOnce(revisedGraph);
    const api = makeApi({ readGraph });
    vi.stubGlobal("ResizeObserver", undefined);
    renderEmbeddedDemo({ api });
    const mara = await screen.findByRole("button", { name: /Mara, npc/i });
    const scene = screen.getByTestId("graph-scene");
    const overviewBeforeFocus = scene.getAttribute("transform");

    await user.click(mara);
    await user.click(screen.getByRole("button", { name: "Focus" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Exit focus" })).toBeInTheDocument());
    await user.click(graphAction("Refresh"));
    await waitFor(() => expect(readGraph).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Exit focus" })).not.toBeInTheDocument());
    expect(scene.getAttribute("transform")).toBe(overviewBeforeFocus);

    expect(screen.queryByRole("button", { name: "Zoom in" })).not.toBeInTheDocument();
    fireEvent.keyDown(screen.getByRole("group", { name: /world graph/i }), { key: "+" });
    const cameraBeforeSecondFocus = scene.getAttribute("transform");
    await user.click(screen.getByRole("button", { name: /Mara, npc/i }));
    expect(screen.getByRole("heading", { name: "Connections in this loaded snapshot" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Focus" }));
    await user.click(screen.getByRole("button", { name: "Exit focus" }));
    await waitFor(() => expect(scene.getAttribute("transform")).toBe(cameraBeforeSecondFocus));
  });

  it("discards managed details when the loaded snapshot changes before inspection returns", async () => {
    const user = userEvent.setup();
    const delayed = deferred<NativeGraphEntity>();
    const revisedGraph = { ...graph, revision_id: "revision-003", graph_sha256: "sha256:graph-003" };
    const readGraph = vi.fn().mockResolvedValueOnce(graph).mockResolvedValueOnce(revisedGraph);
    const api = makeApi({ readGraph, inspectNode: vi.fn(() => delayed.promise) });
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:world-17" });
    await user.click(await screen.findByRole("button", { name: /Mara, npc/i }));
    expect(await screen.findByText(/Loading this object from the loaded World revision/)).toBeInTheDocument();
    await user.click(graphAction("Refresh"));
    await waitFor(() => expect(readGraph).toHaveBeenCalledTimes(2));

    delayed.resolve(entityDetail(graph.revision_id, false));
    await waitFor(() => expect(screen.queryByText("This object is unavailable in the selected revision.")).not.toBeInTheDocument());
    expect(screen.queryByRole("heading", { name: "Mara" })).not.toBeInTheDocument();
  });

  it.each(["managed", "playground"] as const)("shows a partial native read separately from canvas projection limits in %s", async (mode) => {
    const partialGraph = {
      ...graph,
      completeness: {
        status: "partial" as const,
        listed_entities: 3,
        omitted_entities: 2,
        unexamined_entities: 0,
        listed_assertions: 1,
        omitted_assertions: 1,
        unexamined_assertions: 0,
        reasons: ["entity_name_missing", "non_graph_assertions"],
      },
    } as NativeGraph;
    const api = makeApi({ readGraph: vi.fn().mockResolvedValue(partialGraph) });
    const user = userEvent.setup();
    renderEmbeddedDemo({ api, mode, ...(mode === "managed" ? { worldTitle: "Elderwyld", stateScopeId: "managed:world-17" } : {}) });

    expect(await screen.findByRole("button", { name: /Mara, npc/i })).toBeInTheDocument();
    const navbar = within(screen.getByTestId("surface-context-host"));
    expect(navbar.getByText("Partial native read")).toBeInTheDocument();
    expect(navbar.getByText(mode === "managed" ? "3/3 objects shown · 1 relationships" : "2/3 objects shown · 1 relationships")).toBeInTheDocument();
    expect(document.querySelector(".native-demo-graph-meta")).toBeNull();
    expect(document.querySelector(".native-demo-completeness")).toBeInTheDocument();
    await user.click(navbar.getByRole("button", { name: "Partial native read" }));
    expect(screen.getByText(/2 entities omitted, 0 unexamined; 1 assertions omitted, 0 unexamined/)).toBeInTheDocument();
    expect(screen.getAllByText("Some entities have no usable name").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Some assertions could not be represented as graph edges").length).toBeGreaterThan(0);
    if (mode === "managed") return; // Only playground offers a separate prepare and review step.
    await user.click(graphAction("Add object"));
    await user.type(screen.getByLabelText("Name"), "Partial graph object");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    expect(await navbar.findByText("Review ready · partial read")).toBeInTheDocument();
  });

  it.each([false, true])("shows the loaded empty graph's available action (readOnly=%s)", async (readOnly) => {
    const pending = deferred<NativeGraph>();
    const api = makeApi({ readGraph: vi.fn().mockReturnValue(pending.promise) });
    renderEmbeddedDemo({ api, readOnly, mode: "managed", worldTitle: "Empty World", stateScopeId: "managed:empty", openBuildHref: "/build?world=empty" });
    expect(screen.getByText("Opening the DungeonMind graph…")).toBeVisible();
    expect(screen.queryByText(/This World has no objects yet/)).not.toBeInTheDocument();

    await act(async () => pending.resolve({ ...graph, nodes: [], edges: [] }));
    expect(screen.getByText(readOnly
      ? "This World has no objects yet. Use the World picker to choose another World."
      : "This World has no objects yet. Add an object to begin.")).toBeVisible();
    expect(screen.queryByRole("link", { name: "Open Build" })).not.toBeInTheDocument();

    if (readOnly) {
      fireEvent.click(screen.getByRole("button", { name: "Graph tools" }));
      expect(screen.queryByRole("button", { name: "Add object" })).not.toBeInTheDocument();
    } else {
      expect(graphAction("Add object")).toBeEnabled();
    }
  });

  it("offers same-World Build on Graph failure and keeps the retry working", async () => {
    const failed = deferred<NativeGraph>();
    const readGraph = vi.fn().mockReturnValueOnce(failed.promise).mockResolvedValueOnce(graph);
    renderEmbeddedDemo({ api: makeApi({ readGraph }), mode: "managed", stateScopeId: "managed:pilot", openBuildHref: "/build?world=pilot" });
    expect(screen.queryByRole("link", { name: "Open Build" })).not.toBeInTheDocument();

    await act(async () => failed.reject(new Error("Graph read unavailable")));
    expect(screen.getByRole("link", { name: "Open Build" })).toHaveAttribute("href", "/build?world=pilot");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(readGraph).toHaveBeenCalledTimes(2));
    expect(await screen.findByText(/Latest graph revision loaded/)).toBeVisible();
    expect(screen.queryByRole("link", { name: "Open Build" })).not.toBeInTheDocument();
  });

  it("keeps denied Graph access separate from a retryable failure", async () => {
    const api = makeApi({ readGraph: vi.fn().mockRejectedValue(new NativeGraphDemoApiError("World access required", "owned_world_access_required", 403)) });
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:pilot", openBuildHref: "/build?world=pilot" });
    expect(await screen.findByRole("heading", { name: "Graph access unavailable" })).toBeVisible();
    expect(screen.queryByRole("link", { name: "Open Build" })).not.toBeInTheDocument();
    expect(screen.queryByText(/This World has no objects yet/)).not.toBeInTheDocument();
  });

  it("hides authoring in the Tool menu when the hosted read-only boundary is active", async () => {
    const api = makeApi();
    const user = userEvent.setup();
    renderEmbeddedDemo({ api, readOnly: true, mode: "managed", worldTitle: "Elderwyld", stateScopeId: "hosted-read-only" });
    await screen.findByRole("button", { name: /Mara, npc/i });
    await user.click(screen.getByRole("button", { name: "Graph tools" }));
    for (const name of ["Add object", "Connect", "Place node", "Connect selected nodes"]) {
      expect(screen.queryByRole("button", { name, exact: true })).not.toBeInTheDocument();
    }
    expect(screen.getByRole("button", { name: "Pan graph" })).toBeEnabled();
    expect(document.querySelector(".world-graph-canvas__node-port")).toBeNull();
    expect(api.prepare).not.toHaveBeenCalled();
    expect(api.readOperation).not.toHaveBeenCalled();
  });

  it("keeps authoring controls disabled when the selected graph is read-only", async () => {
    const user = userEvent.setup();
    const readOnlyGraph = {
      ...graph,
      capabilities: { ...graph.capabilities, create: false, connect: false, object_kinds: [] },
    };
    const api = makeApi({ readGraph: vi.fn().mockResolvedValue(readOnlyGraph) });
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:world-17" });

    expect(await screen.findByRole("button", { name: /Mara, npc/i })).toBeInTheDocument();
    const navbar = within(screen.getByTestId("surface-context-host"));
    expect(graphAction("Add object")).toBeDisabled();
    expect(graphAction("Connect")).toBeDisabled();
    await user.click(graphAction("Info"));
    expect(screen.getByText("Object creation is read-only here")).toBeInTheDocument();
    expect(screen.getByText("Connections are read-only here")).toBeInTheDocument();
  });

  it("fails closed instead of showing the playground graph when managed mode has no verified API", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    renderEmbeddedDemo({ mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:world-17" });

    expect(await screen.findByRole("alert")).toHaveTextContent("This managed World graph needs its verified API binding.");
    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: /Mara, npc/i })).not.toBeInTheDocument();
  });

  it("limits managed connections to descriptor-approved predicate labels", async () => {
    const user = userEvent.setup();
    const managedGraph: NativeGraph = {
      ...graph,
      capabilities: {
        ...graph.capabilities,
        allowed_predicates: ["located_in", "allied_with"],
        allows_custom_predicates: false,
      },
    };
    const api = makeApi({ readGraph: vi.fn().mockResolvedValue(managedGraph) });
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:world-17" });
    await screen.findByRole("button", { name: /Mara, npc/i });
    await user.click(graphAction("Connect"));

    for (const label of ["From", "To"]) {
      expect(within(screen.getByLabelText(label)).getByRole("option", { name: "Mara · npc" })).toBeInTheDocument();
    }
    const relationship = screen.getByLabelText("Relationship");
    expect(relationship.tagName).toBe("SELECT");
    expect(within(relationship).getByRole("option", { name: "located_in" })).toBeInTheDocument();
    expect(within(relationship).getByRole("option", { name: "allied_with" })).toBeInTheDocument();
    fireEvent.change(relationship, { target: { value: "custom:unsupported" } });
    fireEvent.submit(relationship.closest("form")!);
    expect(api.prepare).not.toHaveBeenCalled();

    await user.selectOptions(relationship, "allied_with");
    await user.selectOptions(screen.getByLabelText("From"), "entity:mara");
    await user.selectOptions(screen.getByLabelText("To"), "entity:tomas");
    fireEvent.submit(relationship.closest("form")!);
    await waitFor(() => expect(api.prepare).toHaveBeenCalledWith(expect.objectContaining({ predicate: "allied_with" })));
  });

  it("offers registered labels and accepts only valid plain custom labels when the descriptor allows them", async () => {
    const user = userEvent.setup();
    const managedGraph: NativeGraph = {
      ...graph,
      capabilities: { ...graph.capabilities, allowed_predicates: ["located_in", "allied_with"], allows_custom_predicates: true },
    };
    const api = makeApi({ readGraph: vi.fn().mockResolvedValue(managedGraph) });
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:world-17" });
    await screen.findByRole("button", { name: /Mara, npc/i });
    await user.click(graphAction("Connect"));

    const relationship = screen.getByLabelText("Relationship");
    expect(relationship.tagName).toBe("SELECT");
    expect(within(relationship).getByRole("option", { name: "located_in" })).toBeInTheDocument();
    expect(within(relationship).getByRole("option", { name: "allied_with" })).toBeInTheDocument();
    await user.selectOptions(relationship, "__custom_predicate__");
    const customLabel = screen.getByLabelText("Custom label");
    expect(customLabel).toHaveAttribute("pattern", "[a-z0-9]+([._-][a-z0-9]+)*");
    await user.selectOptions(screen.getByLabelText("From"), "entity:mara");
    await user.selectOptions(screen.getByLabelText("To"), "entity:tomas");
    fireEvent.change(customLabel, { target: { value: "story:knows" } });
    fireEvent.submit(customLabel.closest("form")!);
    expect(api.prepare).not.toHaveBeenCalled();

    await user.clear(customLabel);
    await user.type(customLabel, "works__at");
    fireEvent.submit(customLabel.closest("form")!);
    expect(api.prepare).not.toHaveBeenCalled();

    await user.clear(customLabel);
    await user.type(customLabel, "works_at");
    fireEvent.submit(customLabel.closest("form")!);
    await waitFor(() => expect(api.prepare).toHaveBeenCalledWith(expect.objectContaining({ predicate: "works_at" })));
  });

  it("keeps pending drafts isolated by the managed World scope", async () => {
    const user = userEvent.setup();
    const guestKey = `dungeonmind-native-demo:draft:${encodeURIComponent(graph.world_id)}`;
    const managedKey = `dungeonmind-native-demo:draft:${encodeURIComponent("managed:world-17")}:${encodeURIComponent(graph.world_id)}`;
    const pending = {
      operation_id: "c965d040-2d72-49eb-b417-31ccba7c7510",
      expected_revision_id: graph.revision_id,
      kind: "create_object",
      name: "Guest-only draft",
      object_kind: "person",
    };
    const envelope = (name: string, operation: typeof pending | null) => ({
      version: 1,
      world_id: graph.world_id,
      draft: { objectName: name, objectKind: "person", sourceId: "", targetId: "", predicate: "" },
      pending: operation,
      pending_phase: "prepare",
    });
    sessionStorage.setItem(guestKey, JSON.stringify(envelope("Guest-only draft", pending)));
    sessionStorage.setItem(managedKey, JSON.stringify(envelope("Managed draft", null)));
    const api = makeApi();
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:world-17" });

    expect(await screen.findByRole("button", { name: /Mara, npc/i })).toBeInTheDocument();
    await user.click(graphAction("Add object"));
    expect(screen.getByLabelText("Name")).toHaveValue("Managed draft");
    expect(api.readOperation).not.toHaveBeenCalled();
    expect(sessionStorage.getItem(guestKey)).toContain("Guest-only draft");
  });

  it("recovers the new managed scope with the same API without writing the prior scope", async () => {
    const operationA = "c965d040-2d72-49eb-b417-31ccba7c7510";
    const operationB = "4a4a77ef-4182-4050-86cf-e9c7e06935f8";
    const keyFor = (scope: string) => `dungeonmind-native-demo:draft:${encodeURIComponent(scope)}:${encodeURIComponent(graph.world_id)}`;
    const layoutKeyFor = (scope: string) => `dungeonmind-native-demo:layout:${encodeURIComponent(scope)}:${encodeURIComponent(graph.world_id)}`;
    const makeEnvelope = (name: string, operationId: string, position: { x: number; y: number }) => ({
      version: 1,
      world_id: graph.world_id,
      draft: { objectName: name, objectKind: "person", sourceId: "", targetId: "", predicate: "" },
      pending: { operation_id: operationId, expected_revision_id: graph.revision_id, kind: "create_object", name, object_kind: "person" },
      pending_phase: "confirm",
      placement: { kind: "person", position, operation_id: operationId, base_revision_id: graph.revision_id, created_node_id: null },
    });
    sessionStorage.setItem(keyFor("managed:world-a"), JSON.stringify(makeEnvelope("Draft A", operationA, { x: 100, y: 120 })));
    sessionStorage.setItem(keyFor("managed:world-b"), JSON.stringify(makeEnvelope("Draft B", operationB, { x: 340, y: 420 })));
    const oldLookup = deferred<OperationLookupResult>();
    const api = makeApi({
      readOperation: vi.fn((operationId: string) => operationId === operationA
        ? oldLookup.promise
        : Promise.resolve({ status: "committed", operation_id: operationId, graph: createdGraph, created_node_id: "entity:mira" })),
    });
    const view = render(<NativeGraphDemo api={api} mode="managed" worldTitle="World A" stateScopeId="managed:world-a" />);
    await waitFor(() => expect(api.readOperation).toHaveBeenCalledWith(operationA));

    view.rerender(<NativeGraphDemo api={api} mode="managed" worldTitle="World B" stateScopeId="managed:world-b" />);
    await waitFor(() => expect(api.readOperation).toHaveBeenCalledWith(operationB));
    await waitFor(() => {
      expect(JSON.parse(sessionStorage.getItem(keyFor("managed:world-b")) ?? "null").pending).toBeNull();
      expect(JSON.parse(sessionStorage.getItem(keyFor("managed:world-a")) ?? "null").pending.operation_id).toBe(operationA);
      expect(JSON.parse(localStorage.getItem(layoutKeyFor("managed:world-b")) ?? "null")["entity:mira"]).toEqual({ x: 340, y: 420 });
      expect(localStorage.getItem(layoutKeyFor("managed:world-a"))).toBeNull();
    });

    oldLookup.resolve({ status: "prepared", operation_id: operationA, review: { summary: "Old scope review" } });
    await waitFor(() => expect(JSON.parse(sessionStorage.getItem(keyFor("managed:world-a")) ?? "null").pending.operation_id).toBe(operationA));
  });

  it("lays out an eventless snapshot locally but still reads sidebar completeness", async () => {
    const user = userEvent.setup();
    const readChronology = vi.fn().mockResolvedValue({ assertions: [], completeness: { status: "partial" } });
    renderEmbeddedDemo({ mode: "managed", stateScopeId: "managed:eventless", api: makeApi({ readChronology }) });
    const layouts = within(await screen.findByRole("group", { name: "Graph layout" }));
    for (const name of ["Line", "Spiral"]) {
      await user.click(layouts.getByRole("button", { name }));
      expect(layouts.queryByRole("status")).toBeNull();
      expect(screen.getByRole("button", { name: "Mara, npc" })).toBeInTheDocument();
    }
    expect(readChronology).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Chronology" }));
    expect(await screen.findByText("Partial chronology")).toBeInTheDocument();
    expect(screen.getByText("No Events in the loaded graph.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Mara, npc" }));
    expect(screen.getByText("No linked Events in this view.")).toBeInTheDocument();
    expect(screen.queryByText("No Events in the loaded graph.")).toBeNull();
    expect(readChronology).toHaveBeenCalledTimes(1);
  });

  it("requests chronology only on demand and shares a successful layout read with the sidebar", async () => {
    const user = userEvent.setup();
    const pending = deferred<never>();
    const readChronology = vi.fn().mockReturnValueOnce(pending.promise)
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValue({ assertions: [], completeness: { status: "complete" } });
    const event = { id: "arrival", name: "Arrival", kind: "object",
      presentation: { classification_terms: ["dnd5e:event"], recorded_names: [] } };
    const readGraph = vi.fn().mockResolvedValue({ ...graph, nodes: [...graph.nodes, event] });
    renderEmbeddedDemo({ mode: "managed", stateScopeId: "managed:layout", api: makeApi({ readGraph, readChronology }) });
    const layouts = within(await screen.findByRole("group", { name: "Graph layout" }));
    const choose = (name: string) => user.click(layouts.getByRole("button", { name }));
    expect(readChronology).not.toHaveBeenCalled();
    await choose("Line");
    expect(layouts.getByRole("status")).toHaveTextContent("Loading chronology");
    await choose("Spiral");
    expect(readChronology).toHaveBeenCalledTimes(1);
    await choose("Graph");
    expect(readChronology.mock.calls[0][1].aborted).toBe(true);
    await choose("Line");
    expect(await layouts.findByRole("alert")).toHaveTextContent("Chronology unavailable");
    await user.click(graphAction("Refresh"));
    await waitFor(() => expect(readChronology).toHaveBeenCalledTimes(3));
    await waitFor(() => expect(layouts.queryByRole("status")).toBeNull());
    expect(layouts.queryByRole("alert")).toBeNull();
    await user.click(graphAction("Refresh"));
    await waitFor(() => expect(readChronology).toHaveBeenCalledTimes(3));
    await choose("Graph");
    await user.click(screen.getByRole("button", { name: "Chronology" }));
    expect(screen.getByRole("complementary", { name: "Chronology" })).toBeInTheDocument();
    expect(readChronology).toHaveBeenCalledTimes(3);
  });

  it("moves incoming and outgoing focused Events to the timeline until expansion", async () => {
    const arrival = { id: "entity:arrival", name: "Arrival", kind: "event" };
    const departure = { id: "entity:departure", name: "Departure", kind: "event" };
    const snapshot = {
      ...graph,
      nodes: [...graph.nodes, arrival, departure],
      edges: [...graph.edges,
        { id: "order", source_id: arrival.id, target_id: departure.id, predicate: "dungeonbuddy.custom:precedes" },
        { id: "in", source_id: arrival.id, target_id: "entity:mara", predicate: "involves" },
        { id: "out", source_id: "entity:mara", target_id: departure.id, predicate: "participates_in" }],
    };
    const readChronology = vi.fn().mockResolvedValue({ assertions: [], completeness: { status: "complete" } });
    renderEmbeddedDemo({ mode: "managed", stateScopeId: "managed:focus", api: makeApi({
      readGraph: vi.fn().mockResolvedValue(snapshot), readChronology,
    }) });
    const mara = await screen.findByRole("button", { name: "Mara, npc" });
    expect(document.querySelector('[data-edge-id="order"]')).toBeNull();
    fireEvent.click(mara);
    fireEvent.click(screen.getByRole("button", { name: "Focus" }));
    expect(screen.queryByRole("button", { name: "Arrival, event" })).toBeNull();
    expect(readChronology).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Timeline" }));
    for (const name of ["Arrival", "Departure"]) {
      expect(await screen.findByRole("button", { name })).toHaveAttribute("data-connected", "true");
    }
    fireEvent.click(screen.getByRole("button", { name: "Lantern Inn, location" }));
    expect(screen.getByRole("button", { name: "Arrival" })).not.toHaveAttribute("data-connected");
    fireEvent.click(graphAction("Expand neighborhood"));
    expect(document.querySelector('[data-edge-id="order"]')).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Arrival, event" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Departure, event" })).toBeInTheDocument();
  });

  it("scopes sidebar chronology to the selected node and follows selection changes", async () => {
    const linked = { id: "entity:arrival", name: "Mara arrives", kind: "event" };
    const unrelated = { id: "entity:departure", name: "Tomas departs", kind: "event" };
    const isolated = { id: "entity:unplaced", name: "Unlinked Event", kind: "event" };
    const player = { id: "entity:player", name: "Iona", kind: "pc" };
    const snapshot = {
      ...graph,
      nodes: [...graph.nodes, linked, unrelated, isolated, player],
      edges: [...graph.edges,
        { id: "player-arrival", source_id: player.id, target_id: linked.id, predicate: "participates_in" },
        { id: "arrival", source_id: "entity:mara", target_id: linked.id, predicate: "participates_in" },
        { id: "departure", source_id: "entity:tomas", target_id: unrelated.id, predicate: "participates_in" }],
    };
    const user = userEvent.setup();
    const readGraph = vi.fn().mockResolvedValue(snapshot);
    const readChronology = vi.fn().mockResolvedValue({ assertions: [], completeness: { status: "complete" } });
    renderEmbeddedDemo({ mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:chronology", api: makeApi({
      readGraph, readChronology,
    }) });
    const switcher = await screen.findByRole("navigation", { name: "Graph sidebar" });
    await user.click(within(switcher).getByRole("button", { name: "Chronology" }));
    const chronology = within(screen.getByRole("complementary", { name: "Chronology" }));
    expect(chronology.getByRole("heading", { name: "World chronology · Elderwyld" })).toBeInTheDocument();
    expect(await chronology.findByRole("button", { name: unrelated.name })).toBeInTheDocument();
    expect(chronology.queryByText("No Events in the loaded graph.")).toBeNull();

    await user.click(screen.getByRole("button", { name: "Mara, npc" }));
    expect(chronology.getByRole("heading", { name: "Chronology · Mara" })).toBeInTheDocument();
    expect(chronology.getByRole("button", { name: linked.name })).toBeInTheDocument();
    expect(chronology.queryByRole("button", { name: unrelated.name })).not.toBeInTheDocument();

    const canvas = screen.getByRole("group", { name: "DungeonMind native graph world graph" });
    const layouts = within(screen.getByRole("group", { name: "Graph layout" }));
    for (const name of ["Line", "Spiral", "Graph"]) {
      const button = layouts.getByRole("button", { name });
      await user.click(button);
      expect(button).toHaveAttribute("aria-pressed", "true");
      if (name !== "Graph") {
        expect(within(canvas).getByRole("button", { name: "Unlinked Event, event" })).toBeInTheDocument();
      }
      expect(screen.getByRole("group", { name: "DungeonMind native graph world graph" })).toBe(canvas);
      expect(chronology.getByRole("heading", { name: "Chronology · Mara" })).toBeInTheDocument();
    }
    expect(readGraph).toHaveBeenCalledTimes(1);
    expect(readChronology).toHaveBeenCalledTimes(1);

    await user.click(layouts.getByRole("button", { name: "Spiral" }));
    const scene = within(canvas).getByTestId("graph-scene");
    const previousCamera = scene.getAttribute("transform");
    await user.click(chronology.getByRole("button", { name: linked.name }));
    expect(scene.getAttribute("transform")).not.toBe(previousCamera);
    expect(chronology.getByRole("heading", { name: "Chronology · Mara" })).toBeInTheDocument();
    expect(within(canvas).getByRole("button", { name: "Mara, npc" })).toHaveAttribute("aria-pressed", "true");
    await user.click(screen.getByRole("button", { name: "Object types" }));
    const types = within(screen.getByRole("group", { name: "Visible object types" }));
    await user.click(types.getByRole("checkbox", { name: "pc" }));
    await user.click(types.getByRole("checkbox", { name: "npc" }));
    expect(within(canvas).getByRole("button", { name: "Mara, npc" })).toHaveAttribute("aria-pressed", "true");
    expect(within(canvas).queryByRole("button", { name: "Tomas, npc" })).not.toBeInTheDocument();
    expect(within(canvas).queryByRole("button", { name: "Iona, pc" })).not.toBeInTheDocument();
    await user.click(types.getByRole("checkbox", { name: "pc" }));
    expect(within(canvas).getByRole("button", { name: "Iona, pc" })).toBeInTheDocument();
    expect(within(canvas).queryByRole("button", { name: "Tomas, npc" })).not.toBeInTheDocument();
    await user.click(types.getByRole("checkbox", { name: "npc" }));
    await user.keyboard("{Escape}");
    expect(readGraph).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: "Tomas, npc" }));
    expect(chronology.getByRole("heading", { name: "Chronology · Tomas" })).toBeInTheDocument();
    expect(chronology.getByRole("button", { name: unrelated.name })).toBeInTheDocument();
    expect(chronology.queryByRole("button", { name: linked.name })).not.toBeInTheDocument();
  });

  it("reveals the committed Event in the overview", async () => {
    const user = userEvent.setup();
    const initial: NativeGraph = {
      ...graph,
      capabilities: { ...graph.capabilities, object_kinds: ["person", "event"] },
      nodes: [...graph.nodes, { id: "entity:old-event", name: "Earlier Event", kind: "event" }],
    };
    const event = { id: "entity:new-event", name: "The Arrival", kind: "event" };
    renderEmbeddedDemo({ mode: "managed", stateScopeId: "managed:event-reveal", api: makeApi({
      readGraph: vi.fn().mockResolvedValue(initial),
      readChronology: vi.fn(),
      confirm: vi.fn().mockResolvedValue({
        status: "committed", created_node_id: event.id,
        graph: { ...initial, revision_id: "revision-002", nodes: [...initial.nodes, event] },
      }),
    }) });
    await screen.findByRole("navigation", { name: "Graph sidebar" });
    expect(screen.queryByRole("button", { name: /Hide Events in overview/ })).not.toBeInTheDocument();
    await user.click(graphAction("Place node"));
    await user.click(within(screen.getByTestId("node-palette")).getByRole("button", { name: "Event" }));
    await user.type(screen.getByLabelText("Name"), event.name);
    await user.click(screen.getByRole("button", { name: "Save object" }));
    expect(await screen.findByRole("button", { name: "The Arrival, event" })).toHaveAttribute("aria-pressed", "true");
  });

  it.each([false, true])("retains exact placement after readback (new node beyond initial canvas: %s)", async (beyondCanvas) => {
    const user = userEvent.setup();
    const readback = beyondCanvas ? { ...createdGraph, nodes: [
      ...Array.from({length: 600}, (_, i) => ({id: `filler:${i}`, name: `Filler ${i}`, kind: "location"})),
      ...createdGraph.nodes,
    ] } : createdGraph;
    const api = makeApi({confirm: vi.fn().mockResolvedValue({status: "committed", created_node_id: "entity:mira", graph: readback})});
    vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValue("bb9c10ac-c94a-4693-b7bc-4d001c398770");
    renderEmbeddedDemo({ api });

    const mara = await screen.findByRole("button", { name: /Mara, npc/i });
    if (beyondCanvas) {
      await user.click(mara);
      await user.click(screen.getByRole("button", { name: "Focus" }));
    }
    await user.click(graphAction("Place node"));
    const palette = screen.getByTestId("node-palette");
    expect(palette).toBeVisible();
    await user.click(within(palette).getByRole("button", { name: "Person" }));
    const draftKey = `dungeonmind-native-demo:draft:${encodeURIComponent(graph.world_id)}`;
    const storageReads = vi.spyOn(Storage.prototype, "getItem");
    try {
      await user.type(screen.getByLabelText("Name"), "Mira");
      expect(storageReads.mock.calls.filter(([key]) => key === draftKey)).toHaveLength(0);
    } finally {
      storageReads.mockRestore();
    }

    const beforePrepare = JSON.parse(sessionStorage.getItem(draftKey) ?? "null");
    expect(beforePrepare.placement).toMatchObject({ kind: "person", operation_id: null, base_revision_id: graph.revision_id });
    const placement = beforePrepare.placement.position;
    expect(api.prepare).not.toHaveBeenCalled();
    expect(localStorage.getItem(`dungeonmind-native-demo:layout:${encodeURIComponent(graph.world_id)}`)).toBeNull();

    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    expect(await screen.findByText("Create Mira as a native person in the current World.")).toBeInTheDocument();
    const prepared = JSON.parse(sessionStorage.getItem(draftKey) ?? "null");
    expect(prepared.pending.operation_id).toBe("bb9c10ac-c94a-4693-b7bc-4d001c398770");
    expect(prepared.placement).toMatchObject({ operation_id: prepared.pending.operation_id, base_revision_id: graph.revision_id, created_node_id: null });
    expect(localStorage.getItem(`dungeonmind-native-demo:layout:${encodeURIComponent(graph.world_id)}`)).toBeNull();
    const confirmButton = screen.getByRole("button", { name: "Confirm in DungeonMind" });
    confirmButton.focus();
    await user.keyboard("{Escape}");
    expect(screen.getByRole("button", { name: "Confirm in DungeonMind" })).toBeInTheDocument();
    expect(within(screen.getByTestId("surface-context-host")).getByText("Placement ready")).toBeInTheDocument();
    const afterEscape = JSON.parse(sessionStorage.getItem(draftKey) ?? "null");
    expect(afterEscape.pending.operation_id).toBe(prepared.pending.operation_id);
    expect(afterEscape.placement.operation_id).toBe(prepared.pending.operation_id);

    await user.click(screen.getByRole("button", { name: "Confirm in DungeonMind" }));
    expect(await screen.findByRole("button", { name: "Mira, person" })).toHaveAttribute("aria-pressed", "true");
    expect(document.querySelector('[data-node-id="entity:tomas"]')).not.toBeInTheDocument();
    await waitFor(() => {
      const saved = JSON.parse(localStorage.getItem(`dungeonmind-native-demo:layout:${encodeURIComponent(graph.world_id)}`) ?? "null");
      expect(saved?.["entity:mira"]).toEqual(placement);
    });
    expect(JSON.parse(sessionStorage.getItem(draftKey) ?? "null").placement).toBeNull();
  });

  it("cancels only an unprepared placement intent and keeps the typed draft through re-entry", async () => {
    const user = userEvent.setup();
    const api = makeApi();
    renderEmbeddedDemo({ api });
    await screen.findByRole("button", { name: /Mara, npc/i });

    await user.click(graphAction("Place node"));
    await user.click(within(screen.getByTestId("node-palette")).getByRole("button", { name: "Person" }));
    const nameInput = screen.getByLabelText("Name");
    await user.type(nameInput, "Mira");
    const draftKey = `dungeonmind-native-demo:draft:${encodeURIComponent(graph.world_id)}`;
    expect(JSON.parse(sessionStorage.getItem(draftKey) ?? "null").placement.operation_id).toBeNull();

    await user.click(screen.getByRole("button", { name: "Cancel placement" }));
    expect(nameInput).toHaveValue("Mira");
    expect(nameInput).toHaveFocus();
    expect(await screen.findByText(/Placement canceled\. Your name and type draft are still saved/)).toBeInTheDocument();
    expect(within(screen.getByTestId("surface-context-host")).queryByText("Placement ready")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancel placement" })).not.toBeInTheDocument();
    expect(JSON.parse(sessionStorage.getItem(draftKey) ?? "null")).toMatchObject({
      draft: { objectName: "Mira", objectKind: "person" },
      placement: null,
      pending: null,
    });
    expect(api.prepare).not.toHaveBeenCalled();

    await user.click(graphAction("Place node"));
    await user.click(within(screen.getByTestId("node-palette")).getByRole("button", { name: "Person" }));
    await user.keyboard("{Escape}");
    expect(nameInput).toHaveValue("Mira");
    expect(screen.queryByRole("button", { name: "Cancel placement" })).not.toBeInTheDocument();
    expect(JSON.parse(sessionStorage.getItem(draftKey) ?? "null")).toMatchObject({
      draft: { objectName: "Mira", objectKind: "person" },
      placement: null,
      pending: null,
    });
    expect(api.prepare).not.toHaveBeenCalled();
  });

  it("pans over native objects without persisting layout until Move nodes is chosen", async () => {
    const api = makeApi({ inspectNode: vi.fn().mockResolvedValue(entityDetail(graph.revision_id)) }), scope = "pan-mode-review";
    const key = `dungeonmind-native-demo:layout:${encodeURIComponent(scope)}:${encodeURIComponent(graph.world_id)}`;
    const original = JSON.stringify({ "entity:mara": { x: 120, y: 240 } });
    localStorage.setItem(key, original);
    renderEmbeddedDemo({ api, stateScopeId: scope });
    const node = await screen.findByRole("button", { name: /Mara, npc/i });
    const svg = screen.getByRole("group", { name: "DungeonMind native graph world graph" });
    vi.spyOn(svg, "getBoundingClientRect").mockReturnValue({ width: 960, height: 520, x: 0, y: 0, top: 0, right: 960, bottom: 520, left: 0, toJSON: () => ({}) });
    const scene = screen.getByTestId("graph-scene"), camera = scene.getAttribute("transform");
    const pointer = (target: Element, type: string, x: number, y: number) => {
      const event = new MouseEvent(type, { bubbles: true, cancelable: true, button: 0, clientX: x, clientY: y });
      Object.defineProperty(event, "pointerId", { value: 81 }); fireEvent(target, event);
    };
    pointer(node, "pointerdown", 100, 100); pointer(svg, "pointermove", 150, 140); pointer(svg, "pointerup", 150, 140);
    fireEvent.click(node);
    expect(scene.getAttribute("transform")).not.toBe(camera);
    expect(node).toHaveAttribute("transform", "translate(120 240)");
    expect(localStorage.getItem(key)).toBe(original);
    expect(api.inspectNode).not.toHaveBeenCalled();
    fireEvent.click(graphAction("Move nodes"));
    pointer(node, "pointerdown", 100, 100); pointer(svg, "pointermove", 150, 140); pointer(svg, "pointerup", 150, 140);
    await waitFor(() => expect(localStorage.getItem(key)).not.toBe(original));
    expect(JSON.parse(localStorage.getItem(key) ?? "{}")["entity:mara"]).not.toEqual({ x: 120, y: 240 });
    expect(api.prepare).not.toHaveBeenCalled(); expect(api.confirm).not.toHaveBeenCalled();
  });

  it("retries a failed clamped keyboard save and skips subsequent identical writes", async () => {
    const scope = "keyboard-layout-retry";
    const key = `dungeonmind-native-demo:layout:${scope}:${encodeURIComponent(graph.world_id)}`;
    const original = JSON.stringify({ "entity:mara": { x: 5992, y: 240 } });
    localStorage.setItem(key, original);
    const mounted = renderEmbeddedDemo({ api: makeApi(), stateScopeId: scope });
    const node = await screen.findByRole("button", { name: /Mara, npc/i });
    fireEvent.click(graphAction("Move nodes"));
    const write = vi.spyOn(Storage.prototype, "setItem");
    try {
      write.mockImplementationOnce(() => { throw new Error("storage full"); });
      fireEvent.keyDown(node, { key: "ArrowRight" });
      await waitFor(() => expect(node).toHaveAttribute("transform", "translate(6000 240)"));
      expect(localStorage.getItem(key)).toBe(original);
      fireEvent.keyDown(node, { key: "ArrowRight" });
      await waitFor(() => expect(localStorage.getItem(key)).toBe(JSON.stringify({ "entity:mara": { x: 6000, y: 240 } })));
      fireEvent.keyDown(node, { key: "ArrowRight" });
      expect(write.mock.calls.filter(([storageKey]) => storageKey === key)).toHaveLength(2);
      mounted.unmount();
      renderEmbeddedDemo({ api: makeApi(), stateScopeId: scope });
      expect(await screen.findByRole("button", { name: /Mara, npc/i }))
        .toHaveAttribute("transform", "translate(6000 240)");
    } finally {
      write.mockRestore();
    }
  });

  it("persists the first keyboard pin for an auto-positioned node", async () => {
    const scope = "keyboard-first-pin";
    const key = `dungeonmind-native-demo:layout:${scope}:${encodeURIComponent(graph.world_id)}`;
    renderEmbeddedDemo({ api: makeApi(), stateScopeId: scope });
    const node = await screen.findByRole("button", { name: /Mara, npc/i });
    expect(localStorage.getItem(key)).toBeNull();
    fireEvent.click(graphAction("Move nodes"));
    fireEvent.keyDown(node, { key: "ArrowRight" });
    await waitFor(() => {
      const pin = JSON.parse(localStorage.getItem(key) ?? "{}")["entity:mara"];
      expect(pin).toEqual({ x: expect.any(Number), y: expect.any(Number) });
      expect(node).toHaveAttribute("transform", `translate(${pin.x} ${pin.y})`);
    });
  });

  it("reloads a new keyboard pin after 4,096 retained positions", async () => {
    const scope = "keyboard-first-pin";
    const key = `dungeonmind-native-demo:layout:${scope}:${encodeURIComponent(graph.world_id)}`;
    const retained = Object.fromEntries(Array.from({ length: 4096 }, (_, index) =>
      [`omitted:${index}`, { x: 100, y: 200 }],
    ));
    localStorage.setItem(key, JSON.stringify(retained));
    const mounted = renderEmbeddedDemo({ api: makeApi(), stateScopeId: scope });
    const node = await screen.findByRole("button", { name: /Mara, npc/i });
    fireEvent.click(graphAction("Move nodes"));
    fireEvent.keyDown(node, { key: "ArrowRight" });
    await waitFor(() => {
      const pin = JSON.parse(localStorage.getItem(key) ?? "{}")["entity:mara"];
      expect(pin).toEqual({ x: expect.any(Number), y: expect.any(Number) });
      expect(node).toHaveAttribute("transform", `translate(${pin.x} ${pin.y})`);
    });
    const saved = JSON.parse(localStorage.getItem(key)!);
    const pin = saved["entity:mara"];
    expect(saved).toEqual({ ...retained, "entity:mara": pin });
    mounted.unmount();
    renderEmbeddedDemo({ api: makeApi(), stateScopeId: scope });
    expect(await screen.findByRole("button", { name: /Mara, npc/i }))
      .toHaveAttribute("transform", `translate(${pin.x} ${pin.y})`);
  });

  it("turns connector-dot drags into a relationship draft without preparing automatically", async () => {
    const api = makeApi();
    renderEmbeddedDemo({ api });
    await screen.findByRole("button", { name: /Mara, npc/i });
    expect(graphAction("Pan graph")).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(revealControl());
    const svg = screen.getByRole("group", { name: "DungeonMind native graph world graph" });
    vi.spyOn(svg, "getBoundingClientRect").mockReturnValue({ width: 960, height: 520, x: 0, y: 0, top: 0, right: 960, bottom: 520, left: 0, toJSON: () => ({}) });
    const scene = screen.getByTestId("graph-scene");
    const transform = scene.getAttribute("transform")?.match(/translate\(([-.\d]+) ([-.\d]+)\) scale\(([-.\d]+)\)/);
    expect(transform).not.toBeNull();
    const camera = { x: Number(transform?.[1]), y: Number(transform?.[2]), zoom: Number(transform?.[3]) };
    const sourceTransform = svg.querySelector('[data-node-id="entity:mara"]')?.getAttribute("transform")?.match(/translate\(([-.\d]+) ([-.\d]+)\)/);
    const targetTransform = svg.querySelector('[data-node-id="entity:tomas"]')?.getAttribute("transform")?.match(/translate\(([-.\d]+) ([-.\d]+)\)/);
    expect(sourceTransform).not.toBeNull();
    expect(targetTransform).not.toBeNull();
    const start = { x: camera.x + (Number(sourceTransform?.[1]) + 110) * camera.zoom, y: camera.y + (Number(sourceTransform?.[2]) + 56) * camera.zoom };
    const end = { x: camera.x + (Number(targetTransform?.[1]) + 56) * camera.zoom, y: camera.y + (Number(targetTransform?.[2]) + 56) * camera.zoom };
    const port = screen.getByTestId("connect-port-entity:mara");
    const pointer = (target: Element, type: "pointerdown" | "pointermove" | "pointerup", pointerId: number, point: { readonly x: number; readonly y: number }) => {
      const event = new MouseEvent(type, { bubbles: true, cancelable: true, button: 0, clientX: point.x, clientY: point.y });
      Object.defineProperty(event, "pointerId", { configurable: true, value: pointerId });
      fireEvent(target, event);
    };
    pointer(port, "pointerdown", 71, start);
    pointer(svg, "pointermove", 71, end);
    expect(screen.getByTestId("connect-preview")).toBeVisible();
    pointer(svg, "pointerup", 71, end);

    expect(await screen.findByLabelText("Relationship")).toBeInTheDocument();
    expect(screen.getByLabelText("From")).toHaveValue("entity:mara");
    expect(screen.getByLabelText("To")).toHaveValue("entity:tomas");
    expect(api.prepare).not.toHaveBeenCalled();
  });

  it("exports a pinned read-only snapshot with browser layout, not a restorable World backup", async () => {
    const user = userEvent.setup();
    const worldKey = encodeURIComponent(graph.world_id);
    localStorage.setItem(`dungeonmind-native-demo:layout:${encodeURIComponent("managed:world-17")}:${worldKey}`, JSON.stringify({ "entity:mara": { x: 120, y: 240 } }));
    vi.stubGlobal("Blob", NodeBlob);
    let exported: NodeBlob | null = null;
    Object.defineProperty(URL, "createObjectURL", { configurable: true, value: vi.fn((blob: Blob) => { exported = blob as NodeBlob; return "blob:native-graph-snapshot"; }) });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    const api = makeApi();
    renderEmbeddedDemo({ api, mode: "managed", worldTitle: "Elderwyld", stateScopeId: "managed:world-17" });

    await screen.findByRole("button", { name: /Mara, npc/i });
    const navbar = within(screen.getByTestId("surface-context-host"));
    expect(navbar.getByText("World · Elderwyld")).toBeInTheDocument();
    expect(navbar.queryByText(/private graph/i)).not.toBeInTheDocument();
    fireEvent.click(graphAction("Move nodes"));
    const node = screen.getByRole("button", { name: /Mara, npc/i });
    const storage = vi.spyOn(Storage.prototype, "setItem").mockImplementationOnce(() => { throw new Error("storage full"); });
    fireEvent.keyDown(node, { key: "ArrowRight" });
    await waitFor(() => expect(node).toHaveAttribute("transform", "translate(128 240)"));
    storage.mockRestore();
    expect(JSON.parse(localStorage.getItem(`dungeonmind-native-demo:layout:managed%3Aworld-17:${worldKey}`)!)["entity:mara"])
      .toEqual({ x: 120, y: 240 });
    await user.click(graphAction("Export snapshot"));
    expect(await screen.findByText(/not a restorable World backup/)).toBeInTheDocument();
    expect(exported).not.toBeNull();
    const payload = JSON.parse(await exported!.text());
    expect(payload).toMatchObject({
      format: "dungeonmind-index-graph-snapshot-v1",
      kind: "read-only-revision-pinned-snapshot",
      world_id: graph.world_id,
      revision_id: graph.revision_id,
      presentation: { layout_revision: 1, positions: { "entity:mara": { x: 128, y: 240 } } },
    });
    expect(payload.note).toMatch(/not a restorable World backup/);
    expect(api.prepare).not.toHaveBeenCalled();
    vi.mocked(URL.revokeObjectURL).mockClear();
    vi.mocked(HTMLAnchorElement.prototype.click).mockImplementationOnce(() => { throw new Error("click failed"); });
    await user.click(graphAction("Export snapshot"));
    expect(await screen.findByText(/snapshot could not be downloaded.*click failed/i)).toBeInTheDocument();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:native-graph-snapshot");
  });

  it("keeps the exact operation ID and form draft after an uncertain prepare response", async () => {
    const user = userEvent.setup();
    const uncertain = Object.assign(new Error("connection dropped"), { code: "network_error", status: 0 });
    const api = makeApi({
      prepare: vi.fn()
        .mockRejectedValueOnce(uncertain)
        .mockResolvedValueOnce({
          status: "prepared",
          operation_id: "4a4a77ef-4182-4050-86cf-e9c7e06935f8",
          parent_revision_id: graph.revision_id,
          review: { summary: "Create Mira as a native person in the current World." },
        }),
      readOperation: vi.fn().mockResolvedValue({ status: "not_found", operation_id: "4a4a77ef-4182-4050-86cf-e9c7e06935f8" }),
    });
    vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValue("4a4a77ef-4182-4050-86cf-e9c7e06935f8");
    render(<NativeGraphDemo api={api} />);

    await screen.findByRole("heading", { name: "The living graph" });
    await user.type(screen.getByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));

    expect(await screen.findByText(/operation ID are preserved/)).toBeInTheDocument();
    expect(api.readOperation).toHaveBeenCalledWith("4a4a77ef-4182-4050-86cf-e9c7e06935f8");
    expect(screen.getByDisplayValue("Mira")).toBeDisabled();
    const stored = JSON.parse(sessionStorage.getItem("dungeonmind-native-demo:draft:space%3Anative-demo") ?? "null");
    expect(stored.pending.operation_id).toBe("4a4a77ef-4182-4050-86cf-e9c7e06935f8");

    await user.click(screen.getByRole("button", { name: "Retry same operation ID" }));

    await screen.findByText("Create Mira as a native person in the current World.");
    expect(api.prepare).toHaveBeenCalledTimes(2);
    expect(api.prepare.mock.calls[0]?.[0]).toEqual(api.prepare.mock.calls[1]?.[0]);
  });

  it("keeps recovery controls unavailable while prepare is pending and reuses its ID after not_found", async () => {
    const user = userEvent.setup();
    const preparing = deferred<PrepareResult>();
    const operationId = "4a4a77ef-4182-4050-86cf-e9c7e06935f8";
    const api = makeApi({
      prepare: vi.fn().mockReturnValueOnce(preparing.promise).mockResolvedValueOnce({
        status: "prepared",
        operation_id: operationId,
        parent_revision_id: graph.revision_id,
        review: { summary: "Create Mira as a native person in the current World." },
      }),
      readOperation: vi.fn().mockResolvedValue({ status: "not_found", operation_id: operationId }),
    });
    vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValue(operationId);
    render(<NativeGraphDemo api={api} />);

    await screen.findByRole("heading", { name: "The living graph" });
    await user.type(screen.getByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    expect(await screen.findByText(/Status checks stay unavailable until the response settles/)).toBeInTheDocument();
    expect(api.prepare).toHaveBeenCalledTimes(1);
    expect(api.readOperation).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Check status" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry same operation ID" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Refresh and start a fresh review" })).not.toBeInTheDocument();

    await act(async () => { preparing.reject(new Error("connection dropped")); });
    expect(await screen.findByText(/missing record alone does not prove the request cannot still arrive/)).toBeInTheDocument();
    expect(api.readOperation).toHaveBeenCalledWith(operationId);
    expect(screen.queryByRole("button", { name: "Refresh and start a fresh review" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry same operation ID" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Retry same operation ID" }));
    expect(await screen.findByText("Create Mira as a native person in the current World.")).toBeInTheDocument();
    expect(api.prepare).toHaveBeenCalledTimes(2);
    expect(api.prepare.mock.calls[0]?.[0]).toEqual(api.prepare.mock.calls[1]?.[0]);
  });

  it("recovers an interrupted saved prepare after remount using the exact draft and operation ID", async () => {
    const user = userEvent.setup();
    const operationId = "4a4a77ef-4182-4050-86cf-e9c7e06935f8";
    const api = makeApi({
      prepare: vi.fn()
        .mockRejectedValueOnce(new Error("prepare response lost"))
        .mockResolvedValueOnce({ status: "prepared", operation_id: operationId, parent_revision_id: graph.revision_id, review: { summary: "Recovered Mira review." } }),
      readOperation: vi.fn().mockResolvedValue({ status: "unknown", operation_id: operationId, recovery_action: "retry_prepare" }),
    });
    const uuid = vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValue(operationId);
    const first = render(<NativeGraphDemo api={api} />);
    await screen.findByRole("heading", { name: "The living graph" });
    await user.type(screen.getByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    expect(await screen.findByRole("button", { name: "Retry same operation ID" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Confirm in DungeonMind" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Refresh and start a fresh review" })).not.toBeInTheDocument();
    first.unmount();
    render(<NativeGraphDemo api={api} />);
    await screen.findByRole("button", { name: "Retry same operation ID" });
    expect(screen.getByDisplayValue("Mira")).toBeDisabled();
    expect(api.prepare).toHaveBeenCalledTimes(1);
    await user.click(screen.getByRole("button", { name: "Retry same operation ID" }));
    expect(await screen.findByText("Recovered Mira review.")).toBeInTheDocument();
    expect(api.prepare).toHaveBeenCalledTimes(2);
    expect(api.prepare.mock.calls[1]?.[0]).toEqual(api.prepare.mock.calls[0]?.[0]);
    expect(uuid).toHaveBeenCalledTimes(1);
    expect(api.confirm).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Confirm in DungeonMind" })).toBeInTheDocument();
  });

  it("does not turn an uncertain prepare without a verified retry action into permission to replay", async () => {
    const user = userEvent.setup();
    const api = makeApi({ prepare: vi.fn().mockRejectedValue(new Error("response lost")) });
    vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValue("bb9c10ac-c94a-4693-b7bc-4d001c398770");
    render(<NativeGraphDemo api={api} />);
    await screen.findByRole("heading", { name: "The living graph" });
    await user.type(screen.getByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    await screen.findByText(/DungeonMind recorded an uncertain outcome/);
    expect(screen.queryByRole("button", { name: "Retry same operation ID" })).not.toBeInTheDocument();
    expect(api.prepare).toHaveBeenCalledTimes(1);
  });

  it("allows a fresh review only after prepare is definitively rejected stale and its exact ID is not found", async () => {
    const user = userEvent.setup();
    const firstId = "4a4a77ef-4182-4050-86cf-e9c7e06935f8";
    const secondId = "b121ad7a-c50a-4a58-9e62-91eea9e3972d";
    const latestGraph = { ...graph, revision_id: "revision-latest", graph_sha256: "sha256-latest" };
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(graph).mockResolvedValueOnce(latestGraph),
      prepare: vi.fn()
        .mockRejectedValueOnce(new NativeGraphDemoApiError("stale", "stale_revision", 409))
        .mockResolvedValueOnce({ status: "prepared", operation_id: secondId, parent_revision_id: latestGraph.revision_id, review: { summary: "Fresh review." } }),
      readOperation: vi.fn().mockResolvedValue({ status: "not_found", operation_id: firstId }),
    });
    vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValueOnce(firstId).mockReturnValueOnce(secondId);
    render(<NativeGraphDemo api={api} />);

    await screen.findByRole("heading", { name: "The living graph" });
    await user.type(screen.getByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    expect(await screen.findByText(/rejected this prepare as stale_revision, and the exact operation ID has no record/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Refresh and start a fresh review" }));
    expect(await screen.findByText(/definitive safe outcome and the latest DungeonMind graph is loaded/)).toBeInTheDocument();
    expect(api.prepare).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    expect(await screen.findByText("Fresh review.")).toBeInTheDocument();
    expect(api.prepare).toHaveBeenCalledTimes(2);
    expect(api.prepare.mock.calls[0]?.[0].operation_id).toBe(firstId);
    expect(api.prepare.mock.calls[1]?.[0].operation_id).toBe(secondId);
  });

  it("blocks names over DungeonMind's UTF-8 byte limit before allocating an operation", async () => {
    const api = makeApi();
    const uuid = vi.spyOn(globalThis.crypto, "randomUUID");
    render(<NativeGraphDemo api={api} />);

    await screen.findByRole("heading", { name: "The living graph" });
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: " " + "é".repeat(64) + " " } });
    expect(screen.getByRole("button", { name: "Prepare object" })).toBeEnabled();
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "é".repeat(65) } });
    expect(screen.getByRole("alert")).toHaveTextContent("Names must use 128 UTF-8 bytes or fewer");
    expect(screen.getByRole("button", { name: "Prepare object" })).toBeDisabled();
    expect(uuid).not.toHaveBeenCalled();
    expect(api.prepare).not.toHaveBeenCalled();
  });

  it("cancels a managed connection draft before saving and can then save it once", async () => {
    const user = userEvent.setup();
    const api = makeApi();
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test", worldTitle: "Test World" });
    async function openConnect() {
      await user.click(await screen.findByRole("button", { name: "Graph tools" }));
      await user.click(screen.getByRole("button", { name: "Connect", exact: true }));
    }
    await openConnect();
    await user.selectOptions(screen.getByLabelText("From"), "entity:mara");
    await user.selectOptions(screen.getByLabelText("To"), "entity:inn");
    await user.type(screen.getByLabelText("Relationship"), "located_in");
    await user.click(screen.getByRole("button", { name: "Cancel", exact: true }));
    expect(api.prepare).not.toHaveBeenCalled();
    expect(api.confirm).not.toHaveBeenCalled();
    await openConnect();
    expect(screen.getByText("Save applies this change to Test World.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Save connection" }));
    await waitFor(() => expect(api.confirm).toHaveBeenCalledTimes(1));
    expect(api.prepare).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
      kind: "connect", source_id: "entity:mara", target_id: "entity:inn", predicate: "located_in",
    }));
  });

  it("can resume a recovered authorized Save if recording confirmation fails", async () => {
    const user = userEvent.setup();
    const operationId = "bb9c10ac-c94a-4693-b7bc-4d001c398770";
    sessionStorage.setItem("dungeonmind-native-demo:draft:managed%3Atest:space%3Anative-demo", JSON.stringify({
      version: 1, world_id: graph.world_id, pending_phase: "prepare",
      draft: { objectName: "Mira", objectKind: "person", sourceId: "", targetId: "", predicate: "", authorizedSaveId: operationId },
      pending: { kind: "create_object", object_kind: "person", name: "Mira",
        operation_id: operationId, expected_revision_id: graph.revision_id },
    }));
    const api = makeApi({
      readChange: vi.fn().mockResolvedValue({
        status: "prepared", operation_id: operationId, review: { summary: "Create Mira." },
      }),
    });
    const setItem = Storage.prototype.setItem;
    const storage = vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (this: Storage, key, value) {
      if (value.includes('"pending_phase":"confirm"')) throw new Error("storage full");
      setItem.call(this, key, value);
    });
    render(<NativeGraphDemo api={api} mode="managed" stateScopeId="managed:test" />);
    const resume = await screen.findByRole("button", { name: "Resume save" });
    expect(api.confirm).not.toHaveBeenCalled();
    storage.mockRestore();
    await user.click(resume);
    await waitFor(() => expect(api.confirm).toHaveBeenCalledExactlyOnceWith(operationId));
    expect(api.prepare).not.toHaveBeenCalled();
  });

  it("recovers one managed Save after a lost commit response", async () => {
    const user = userEvent.setup();
    const api = makeApi({
      confirm: vi.fn().mockRejectedValue(new Error("Lost response")),
      readOperation: vi.fn().mockImplementation(async (operationId) => ({
        status: "committed", operation_id: operationId, created_node_id: "entity:mira",
        graph: createdGraph,
      })),
    });
    render(<NativeGraphDemo api={api} mode="managed" stateScopeId="managed:test" />);
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.dblClick(screen.getByRole("button", { name: "Save object" }));
    expect(await screen.findByText(/Create person is committed in DungeonMind/)).toBeInTheDocument();
    const prepare = vi.mocked(api.prepare);
    expect(prepare).toHaveBeenCalledTimes(1);
    const operationId = prepare.mock.calls[0][0].operation_id;
    expect(api.confirm).toHaveBeenCalledExactlyOnceWith(operationId);
    expect(api.readOperation).toHaveBeenCalledExactlyOnceWith(operationId);
  });

  function savedCreate(operation: NativePrepareRequest) {
    return {
      status: "verified_change", operation_id: operation.operation_id,
      change: {
        kind: "create_object", created_node_id: "entity:mira",
        expected_revision_id: graph.revision_id, committed_revision_id: createdGraph.revision_id,
        verified_revision_id: createdGraph.revision_id,
      },
    } as const;
  }

  it("saves before the canvas loads and recovers the same Save after a lost response", async () => {
    const user = userEvent.setup();
    const initial = deferred<NativeGraph>();
    const readback = deferred<NativeGraph>();
    const api = makeApi({
      readGraph: vi.fn().mockReturnValueOnce(initial.promise).mockReturnValueOnce(readback.promise),
      readCreateContext: vi.fn().mockResolvedValue({
        world_id: graph.world_id, revision_id: graph.revision_id, capabilities: graph.capabilities,
      }),
      confirmChange: vi.fn().mockRejectedValue(new Error("Lost response")),
      readChange: vi.fn(async operation => savedCreate(operation)),
    });
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test" });
    await user.click(await screen.findByRole("button", { name: "Add object" }));

    const name = await screen.findByLabelText("Name");
    expect(name).toHaveFocus();
    expect(screen.queryByTestId("graph-scene")).toBeNull();
    await user.type(name, "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    expect(await screen.findByText("Saved. Loading the current graph…")).toBeVisible();

    const prepare = vi.mocked(api.prepare);
    expect(prepare).toHaveBeenCalledTimes(1);
    const operation = prepare.mock.calls[0][0];
    expect(operation).toMatchObject({
      kind: "create_object", name: "Mira", expected_revision_id: graph.revision_id,
    });
    expect(api.confirmChange).toHaveBeenCalledExactlyOnceWith(operation);
    expect(api.readChange).toHaveBeenCalledExactlyOnceWith(operation, true);
    await act(async () => readback.resolve(createdGraph));
    expect(await screen.findByText("Saved. The current graph is ready.")).toBeVisible();
    await act(async () => initial.resolve(graph));
    expect(screen.getByRole("button", { name: "Mira, person" })).toBeVisible();
  });

  it("enables canvas controls when cold Add finds an existing object", async () => {
    const user = userEvent.setup();
    const initial = deferred<NativeGraph>();
    const api = makeApi({
      readGraph: vi.fn().mockReturnValueOnce(initial.promise),
      readCreateContext: vi.fn().mockResolvedValue({
        world_id: graph.world_id, revision_id: graph.revision_id, capabilities: graph.capabilities,
      }),
      prepare: vi.fn(async operation => ({
        status: "already_exists", operation_id: operation.operation_id, graph: createdGraph, message: "Mira already exists.",
      })),
    });
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test" });
    await user.click(await screen.findByRole("button", { name: "Add object" }));
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    expect(await screen.findByText(/Mira already exists/)).toBeVisible();
    expect(screen.queryByText("Opening the DungeonMind graph…")).toBeNull();
    expect(graphAction("Refresh")).toBeEnabled();
    expect(api.confirm).not.toHaveBeenCalled();
    await act(async () => initial.resolve(graph));
  });

  it("keeps an Add access denial when the earlier canvas response arrives", async () => {
    const user = userEvent.setup();
    const initial = deferred<NativeGraph>();
    const api = makeApi({
      readGraph: vi.fn().mockReturnValueOnce(initial.promise),
      readCreateContext: vi.fn().mockRejectedValue(
        new NativeGraphDemoApiError("World access is required.", "owned_world_access_required", 403),
      ),
    });
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test" });
    await user.click(await screen.findByRole("button", { name: "Add object" }));
    expect(await screen.findByRole("heading", { name: "Graph access unavailable" })).toBeVisible();
    await act(async () => initial.resolve(graph));
    expect(screen.getByRole("heading", { name: "Graph access unavailable" })).toBeVisible();
    expect(screen.queryByTestId("graph-scene")).toBeNull();
  });

  it("keeps the standalone draft and focus while the canvas arrives", async () => {
    const user = userEvent.setup();
    const initial = deferred<NativeGraph>();
    const api = makeApi({
      readGraph: vi.fn().mockReturnValueOnce(initial.promise),
      readCreateContext: vi.fn().mockResolvedValue({
        world_id: graph.world_id, revision_id: graph.revision_id, capabilities: graph.capabilities,
      }),
    });
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test" });
    await user.click(await screen.findByRole("button", { name: "Add object" }));
    const name = await screen.findByLabelText("Name");
    await user.type(name, "Mira");

    await act(async () => initial.resolve(graph));
    expect(screen.getByLabelText("Name")).toBe(name);
    expect(name).toHaveFocus();
    expect(name).toHaveValue("Mira");
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(await screen.findByTestId("graph-scene")).toBeVisible();
  });

  it("discards an earlier World's Add context when the selected World changes", async () => {
    const user = userEvent.setup();
    const firstGraph = deferred<NativeGraph>();
    const secondGraph = deferred<NativeGraph>();
    const firstContext = deferred<Pick<NativeGraph, "world_id" | "revision_id" | "capabilities">>();
    const second = { ...graph, world_id: "space:second", revision_id: "second-head" };
    const api = makeApi({
      readGraph: vi.fn().mockReturnValueOnce(firstGraph.promise).mockReturnValueOnce(secondGraph.promise),
      readCreateContext: vi.fn().mockReturnValueOnce(firstContext.promise).mockResolvedValueOnce(second),
    });
    const view = (scope: string) => <SurfaceContextProvider>
      <NativeGraphDemo api={api} embedded mode="managed" stateScopeId={scope} />
    </SurfaceContextProvider>;
    const { rerender } = render(view("managed:first"));
    await user.click(await screen.findByRole("button", { name: "Add object" }));
    const firstSignal = vi.mocked(api.readCreateContext!).mock.calls[0][0];

    rerender(view("managed:second"));
    expect(firstSignal?.aborted).toBe(true);
    await act(async () => firstContext.resolve(graph));
    expect(screen.queryByLabelText("Name")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Add object" }));
    expect(await screen.findByLabelText("Name")).toHaveValue("");
    expect(api.prepare).not.toHaveBeenCalled();
  });

  it("focuses the name when the canvas arrives before Add context", async () => {
    const user = userEvent.setup();
    const initial = deferred<NativeGraph>();
    const context = deferred<Pick<NativeGraph, "world_id" | "revision_id" | "capabilities">>();
    const api = makeApi({
      readGraph: vi.fn().mockReturnValueOnce(initial.promise),
      readCreateContext: vi.fn().mockReturnValueOnce(context.promise),
    });
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test" });
    await user.click(await screen.findByRole("button", { name: "Add object" }));
    await act(async () => initial.resolve(graph));
    expect(await screen.findByLabelText("Name")).toHaveFocus();
    await act(async () => context.resolve(graph));
  });

  it("reuses the unaffected canvas index after verified Add and Connect", async () => {
    const user = userEvent.setup();
    const indexGraph = vi.spyOn(projection, "indexLocalWorldGraph");
    const present = vi.spyOn(presentation, "nativeGraphPresentation");
    const added = { ...createdGraph, graph_sha256: null };
    const edge = { id: "edge:new", source_id: "entity:mira", target_id: "entity:inn", predicate: "visits" };
    const linked = { ...added, revision_id: "revision-003", edges: [...added.edges, edge] };
    const replacement = {
      ...graph,
      revision_id: "revision-004",
      graph_sha256: "sha256:graph-004",
      nodes: linked.nodes.map(node => ({ ...node, name: node.id === "entity:mira" ? "Mira Vale" : node.name })),
      edges: graph.edges.map(relationship => ({ ...relationship })),
    };
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(graph).mockResolvedValueOnce(replacement),
      confirmChange: vi.fn(async operation => operation.kind === "create_object"
        ? { ...savedCreate(operation), display: { base: graph, next: added } }
        : {
          status: "verified_change", operation_id: operation.operation_id, display: { base: added, next: linked },
          change: { kind: "connect", assertion_id: edge.id, expected_revision_id: added.revision_id,
            committed_revision_id: linked.revision_id, verified_revision_id: linked.revision_id },
        }),
    });
    render(<NativeGraphDemo api={api} mode="managed" stateScopeId="managed:test" />);
    await user.type(await screen.findByLabelText("Name"), "Mira");
    const before = indexGraph.mock.results.at(-1)?.value;
    present.mockClear();
    await user.click(screen.getByRole("button", { name: "Save object" }));
    expect(await screen.findByText("Saved. The current graph is ready.")).toBeVisible();
    const afterAdd = indexGraph.mock.results.at(-1)?.value;
    expect(afterAdd.validRelationships).toBe(before.validRelationships);
    expect(afterAdd.neighbors).toBe(before.neighbors);
    expect(afterAdd.objects.get("entity:mara")).toBe(before.objects.get("entity:mara"));
    expect(present.mock.calls.map(([node]) => node.id)).toEqual(["entity:mira"]);

    present.mockClear();
    await user.selectOptions(screen.getByLabelText("From"), "entity:mira");
    await user.selectOptions(screen.getByLabelText("To"), "entity:inn");
    await user.type(screen.getByLabelText("Relationship"), "visits");
    await user.click(screen.getByRole("button", { name: "Save connection" }));
    expect(await screen.findByText("Saved. The current graph is ready.")).toBeVisible();
    const afterConnect = indexGraph.mock.results.at(-1)?.value;
    expect(afterConnect.objects).toBe(afterAdd.objects);
    expect(afterConnect.validRelationships.map((row: { id: string }) => row.id)).toContain(edge.id);
    expect(afterConnect.relationshipCounts.get("entity:mira")).toBe(1);
    expect(present).not.toHaveBeenCalled();
    expect(api.readGraph).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: "Refresh", exact: true }));
    await waitFor(() => expect(indexGraph.mock.results.at(-1)?.value.objects.get("entity:mira").name).toBe("Mira Vale"));
    const afterRefresh = indexGraph.mock.results.at(-1)?.value;
    expect(afterRefresh.validRelationships.map((row: { id: string }) => row.id)).not.toContain(edge.id);
    expect(afterRefresh.relationshipCounts.get("entity:mira")).toBe(0);
    expect(api.readGraph).toHaveBeenCalledTimes(2);
  });

  it.each([true, false])("requires the exact base object before applying a display (match %s)", async match => {
    const user = userEvent.setup();
    const next = { ...createdGraph, graph_sha256: null };
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(graph).mockResolvedValueOnce(createdGraph),
      confirmChange: vi.fn(async operation => ({
        ...savedCreate(operation), display: { base: match ? graph : { ...graph }, next },
      })),
    });
    render(<NativeGraphDemo api={api} mode="managed" stateScopeId="managed:test" />);
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    expect(await screen.findByText("Saved. The current graph is ready.")).toBeVisible();
    expect(api.readGraph).toHaveBeenCalledTimes(match ? 1 : 2);
    expect(api.confirmChange).toHaveBeenCalledTimes(1);
  });

  it("opens the exact export separately from a verified current display", async () => {
    const user = userEvent.setup();
    const current = { ...graph, graph_sha256: null, display_revision: graph.revision_id };
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(current).mockResolvedValueOnce({
        ...createdGraph, revision_id: "revision-003",
      }),
    });
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test" });
    await screen.findByRole("button", { name: "Graph tools" });
    await user.click(graphAction("Export snapshot"));
    expect(await screen.findByText(/Review the current revision before exporting/)).toBeVisible();
    expect(api.readGraph).toHaveBeenLastCalledWith(undefined, { exact: true });
  });

  it("checks the canonical revision for export and stops if the graph advanced", async () => {
    const user = userEvent.setup();
    const next = { ...createdGraph, graph_sha256: null };
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(graph).mockResolvedValueOnce({ ...createdGraph, revision_id: "revision-003" }),
      confirmChange: vi.fn(async operation => ({ ...savedCreate(operation), display: { base: graph, next } })),
    });
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test" });
    await user.click(await screen.findByRole("button", { name: "Graph tools" }));
    await user.click(screen.getByRole("button", { name: "Add object" }));
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    await screen.findByText("Saved. The current graph is ready.");
    expect(api.readGraph).toHaveBeenCalledTimes(1);
    await user.click(graphAction("Export snapshot"));
    expect(await screen.findByText(/Review the current revision before exporting/)).toBeVisible();
    expect(api.readGraph).toHaveBeenCalledTimes(2);
  });

  it("does not export or install an older read after a newer refresh starts", async () => {
    const user = userEvent.setup();
    const next = { ...createdGraph, graph_sha256: null };
    const exporting = deferred<NativeGraph>();
    const refresh = deferred<NativeGraph>();
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    Object.defineProperty(URL, "createObjectURL", { configurable: true, value: vi.fn(() => "blob:test") });
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(graph).mockReturnValueOnce(exporting.promise).mockReturnValueOnce(refresh.promise),
      confirmChange: vi.fn(async operation => ({ ...savedCreate(operation), display: { base: graph, next } })),
    });
    renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test" });
    await user.click(await screen.findByRole("button", { name: "Graph tools" }));
    await user.click(screen.getByRole("button", { name: "Add object" }));
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    await screen.findByText("Saved. The current graph is ready.");
    await user.click(graphAction("Export snapshot"));
    await user.click(graphAction("Refresh"));
    expect(api.readGraph).toHaveBeenCalledTimes(3);
    await act(async () => exporting.resolve(createdGraph));
    expect(click).not.toHaveBeenCalled();
    await act(async () => refresh.resolve({ ...createdGraph, revision_id: "revision-003" }));
    expect(await screen.findByText(/Latest graph revision loaded/)).toBeVisible();
  });

  it("keeps a replacement read after Undo in control of the display and export", async () => {
    const user = userEvent.setup();
    const next = { ...createdGraph, graph_sha256: null };
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValue(graph),
      confirmChange: vi.fn(async operation => ({ ...savedCreate(operation), display: { base: graph, next } })),
    });
    const view = renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test" });
    await user.click(await screen.findByRole("button", { name: "Graph tools" }));
    await user.click(screen.getByRole("button", { name: "Add object" }));
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    await screen.findByText("Saved. The current graph is ready.");
    const replacement = deferred<NativeGraph>();
    const readGraph = vi.fn().mockReturnValue(replacement.promise);
    view.rerender(<SurfaceContextProvider>
      <header className="app-chrome-header"><SurfaceContextHost /></header>
      <NativeGraphDemo api={{ ...api, readGraph }} mode="managed" stateScopeId="managed:test" embedded />
    </SurfaceContextProvider>);
    expect(graphAction("Export snapshot")).toBeDisabled();
    expect(screen.queryByRole("button", { name: /Mira, /i })).toBeNull();
    await act(async () => replacement.resolve(graph));
    expect(screen.getByRole("button", { name: "Find an object · 3 loaded" })).toBeVisible();
    expect(graphAction("Refresh")).toBeEnabled();
    expect(readGraph).toHaveBeenCalledTimes(1);
  });

  it("retries a failed replacement read during a second save and reconciles that same operation", async () => {
    const user = userEvent.setup();
    const next = { ...createdGraph, graph_sha256: null };
    const late = deferred<Awaited<ReturnType<NonNullable<NativeGraphDemoApi["confirmChange"]>>>>();
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValue(graph),
      confirmChange: vi.fn().mockImplementationOnce(async operation => ({
        ...savedCreate(operation), display: { base: graph, next },
      })).mockReturnValueOnce(late.promise),
    });
    const view = renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test" });
    await user.click(await screen.findByRole("button", { name: "Graph tools" }));
    await user.click(screen.getByRole("button", { name: "Add object" }));
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    await screen.findByText("Saved. The current graph is ready.");
    await user.click(graphAction("Connect"));
    await user.selectOptions(screen.getByLabelText("From"), "entity:mira");
    await user.selectOptions(screen.getByLabelText("To"), "entity:inn");
    await user.type(screen.getByLabelText("Relationship"), "visits");
    await user.click(screen.getByRole("button", { name: "Save connection" }));
    const operation = vi.mocked(api.prepare).mock.calls[1][0];
    const linked = { ...createdGraph, revision_id: "revision-003", edges: [
      ...graph.edges, { id: "edge:new", source_id: "entity:mira", target_id: "entity:inn", predicate: "visits" },
    ] };
    const readGraph = vi.fn().mockRejectedValueOnce(new Error("Replacement failed")).mockResolvedValue(linked);
    const readChange = vi.fn().mockResolvedValue({
      status: "verified_change", operation_id: operation.operation_id,
      change: { kind: "connect", assertion_id: "edge:new", expected_revision_id: createdGraph.revision_id,
        committed_revision_id: linked.revision_id, verified_revision_id: linked.revision_id },
    });
    view.rerender(<SurfaceContextProvider>
      <header className="app-chrome-header"><SurfaceContextHost /></header>
      <NativeGraphDemo api={{ ...api, readGraph, readChange }} mode="managed" stateScopeId="managed:test" embedded />
    </SurfaceContextProvider>);
    await user.click(await screen.findByRole("button", { name: "Try again" }));
    expect(readChange).toHaveBeenCalledExactlyOnceWith(operation, true);
    await screen.findByText("Saved. The current graph is ready.");
    await act(async () => late.reject(new Error("Old response lost")));
    expect(api.prepare).toHaveBeenCalledTimes(2);
    expect(api.confirmChange).toHaveBeenCalledTimes(2);
    expect(graphAction("Refresh")).toBeEnabled();
  });

  it.each(["managed", "playground"] as const)("announces a %s verified save before readback and retries only the display after failure", async mode => {
    const user = userEvent.setup();
    const refresh = deferred<NativeGraph>();
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(graph).mockReturnValueOnce(refresh.promise).mockResolvedValueOnce(createdGraph),
      confirmChange: vi.fn(async operation => savedCreate(operation)), readChange: vi.fn(),
    });
    render(<NativeGraphDemo api={api} mode={mode} stateScopeId={`${mode}:test`}
      renderGuestStart={mode === "playground" ? () => <p>Open guest Graph</p> : undefined} />);
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: mode === "managed" ? "Save object" : "Prepare object" }));
    if (mode === "playground") {
      await user.click(await screen.findByRole("button", { name: "Confirm in DungeonMind" }));
    }
    expect(await screen.findByText("Saved. Loading the current graph…")).toBeVisible();
    expect(screen.queryByText("Mira")).toBeNull();
    await act(async () => refresh.reject(new Error("lost display")));
    expect(await screen.findByRole("alert")).toHaveTextContent("The change was saved");
    expect(screen.queryByText("Open guest Graph")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Check status" })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Reload graph" }));
    expect(await screen.findByText("Saved. The current graph is ready.")).toBeVisible();
    expect(api.confirmChange).toHaveBeenCalledExactlyOnceWith(vi.mocked(api.prepare).mock.calls[0][0]);
    expect(api.readGraph).toHaveBeenCalledTimes(3);
    expect(api.prepare).toHaveBeenCalledTimes(1);
    expect(api.readChange).not.toHaveBeenCalled();
    expect(api.confirm).not.toHaveBeenCalled();
  });

  it("refuses a guest receipt from a different World before reading the display", async () => {
    const user = userEvent.setup();
    const otherWorld = (operation: NativePrepareRequest) => ({ ...savedCreate(operation), world_id: "another-world" });
    const api = makeApi({ confirmChange: vi.fn(async operation => otherWorld(operation)), readChange: vi.fn(async operation => otherWorld(operation)) });
    render(<NativeGraphDemo api={api} mode="playground" />);
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    await user.click(await screen.findByRole("button", { name: "Confirm in DungeonMind" }));
    expect(await screen.findByText(/The graph operation changed/)).toBeVisible();
    expect(api.readGraph).toHaveBeenCalledTimes(1);
    expect(api.readChange).toHaveBeenCalledTimes(1);
    expect(screen.queryByText("Saved. The current graph is ready.")).not.toBeInTheDocument();
  });

  it.each(["position", "sort key", "mismatched node"])("applies a guest node with %s", async representation => {
    const user = userEvent.setup();
    const order = "python-casefold-v1/15.1.0";
    const keyedGraph = { ...graph, name_order_version: order,
      nodes: graph.nodes.map(node => ({ ...node, name_sort_key: node.name.toLowerCase() })) };
    const node = { id: "entity:mira", name: representation === "mismatched node" ? "Different" : "Mira", kind: "person" };
    const patch = representation === "sort key" ? {
      node: { ...node, name_sort_key: "mira" }, name_order_version: order,
    } : { node, node_position: 2 };
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(representation === "sort key" ? keyedGraph : graph).mockResolvedValueOnce(createdGraph),
      confirmChange: vi.fn(async operation => ({
        ...savedCreate(operation), world_id: graph.world_id,
        guest_display_patch: patch,
      })),
    });
    render(<NativeGraphDemo api={api} mode="playground" />);
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    await user.click(await screen.findByRole("button", { name: "Confirm in DungeonMind" }));
    expect(await screen.findByText("Saved. The current graph is ready.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Mira, person" })).toBeVisible();
    expect(api.readGraph).toHaveBeenCalledTimes(representation === "mismatched node" ? 2 : 1);
  });

  it("uses the server's guest node position across case-fold table versions", () => {
    const base = { ...graph, nodes: [{ id: "entity:omega", name: "Ω", kind: "person" }] };
    const operation = { kind: "create_object", expected_revision_id: graph.revision_id,
      operation_id: "unicode-create", object_kind: "person", name: "Ɤ" } as const;
    const node = { id: "entity:mira", name: operation.name, kind: "person" };
    const receipt = { ...savedCreate(operation), world_id: base.world_id, guest_display_patch: { node, node_position: 1 } };
    expect(advanceGuestDisplay(base, operation, receipt)?.nodes).toEqual([...base.nodes, node]);
    expect(advanceGuestDisplay(base, operation, { ...receipt, guest_display_patch: { node, node_position: 2 } })).toBeUndefined();
  });

  it("inserts a cold guest Create using the server's exact sort keys", () => {
    const earlier = { id: "entity:first", name: "꟎", name_sort_key: "꟎", kind: "person" };
    const later = { id: "entity:second", name: "꟏", name_sort_key: "꟏", kind: "person" };
    const order = "python-casefold-v1/15.1.0";
    const base = { ...graph, name_order_version: order, nodes: [earlier, later] };
    const operation = { kind: "create_object", expected_revision_id: base.revision_id,
      operation_id: "cold-create", object_kind: "person", name: "꟎" } as const;
    const node = { id: "entity:mira", name: operation.name, name_sort_key: "꟎", kind: "person" };
    const receipt = { ...savedCreate(operation), world_id: base.world_id,
      guest_display_patch: { node, name_order_version: order } };
    expect(advanceGuestDisplay(base, operation, receipt)?.nodes).toEqual([earlier, node, later]);
    expect(advanceGuestDisplay(
      { ...base, nodes: [{ ...earlier, name_sort_key: undefined }, later] }, operation, receipt,
    )).toBeUndefined();
    expect(advanceGuestDisplay(
      { ...base, nodes: [...base.nodes, { id: "entity:third", name: "Ｔ", kind: "person" }] }, operation, receipt,
    )).toBeUndefined();
    expect(advanceGuestDisplay({ ...base, name_order_version: "python-casefold-v1/17.0.0" }, operation, receipt))
      .toBeUndefined();
    expect(advanceGuestDisplay(base, operation, {
      ...receipt, guest_display_patch: { node: { id: node.id, name: node.name, kind: node.kind }, node_position: 1 },
    })).toBeUndefined();
  });

  it("applies just the verified guest relationship to the exact base revision", () => {
    const operation = { kind: "connect", operation_id: "connect", expected_revision_id: graph.revision_id,
      source_id: "entity:mara", target_id: "entity:inn", predicate: "visits" } as const;
    const edge = { id: "assertion:000", source_id: operation.source_id, target_id: operation.target_id, predicate: operation.predicate };
    const receipt = {
      status: "verified_change", operation_id: operation.operation_id, world_id: graph.world_id,
      change: { kind: "connect", expected_revision_id: graph.revision_id, committed_revision_id: "revision-003",
        verified_revision_id: "revision-003", assertion_id: edge.id },
      guest_display_patch: { edge },
    } as const;
    const next = advanceGuestDisplay(graph, operation, receipt);
    expect(next).toMatchObject({ revision_id: "revision-003", graph_sha256: null, edges: [edge, ...graph.edges] });
    expect(next?.nodes).toBe(graph.nodes);
    expect(advanceGuestDisplay({ ...graph, revision_id: "other-revision" }, operation, receipt)).toBeUndefined();
    expect(advanceGuestDisplay(graph, operation, {
      ...receipt, guest_display_patch: { edge: { ...edge, target_id: "entity:tomas" } },
    })).toBeUndefined();
  });

  it.each(["failed", "stale", "current"])("retains a verified save across a %s replacement read", async outcome => {
    const user = userEvent.setup();
    const late = deferred<NativeGraph>();
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(graph).mockReturnValueOnce(late.promise),
      confirmChange: vi.fn(async operation => savedCreate(operation)),
    });
    const view = renderEmbeddedDemo({ api, mode: "managed", stateScopeId: "managed:test" });
    await user.click(await screen.findByRole("button", { name: "Graph tools" }));
    await user.click(screen.getByRole("button", { name: "Add object" }));
    await user.type(screen.getByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    await screen.findByText("Saved. Loading the current graph…");
    const readGraph = vi.fn().mockResolvedValue(createdGraph);
    if (outcome === "failed") readGraph.mockRejectedValueOnce(new Error("unavailable"));
    if (outcome === "stale") readGraph.mockResolvedValueOnce(graph);
    const next = { ...api, readGraph, readChange: vi.fn(), readInitialGraph: vi.fn().mockResolvedValue(graph) };
    view.rerender(<SurfaceContextProvider>
      <header className="app-chrome-header"><SurfaceContextHost /></header>
      <NativeGraphDemo api={next} mode="managed" stateScopeId="managed:test" embedded />
    </SurfaceContextProvider>);
    if (outcome !== "current") {
      expect(await screen.findByRole("alert")).toHaveTextContent("The change was saved");
      expect(screen.queryByText("Lantern Inn")).toBeNull();
      await user.click(screen.getByRole("button", { name: "Reload graph" }));
    }
    await screen.findByText("Saved. The current graph is ready.");
    expect(screen.getByRole("button", { name: "Find an object · 4 loaded" })).toBeVisible();
    expect(next.readGraph).toHaveBeenCalledTimes(outcome === "current" ? 1 : 2);
    expect(next.readInitialGraph).not.toHaveBeenCalled();
    expect(next.readChange).not.toHaveBeenCalled();
    const connection = deferred<Awaited<ReturnType<NonNullable<NativeGraphDemoApi["confirmChange"]>>>>();
    vi.mocked(api.confirmChange!).mockReturnValueOnce(connection.promise);
    await user.click(screen.getByRole("button", { name: "Graph tools" }));
    await user.click(screen.getByRole("button", { name: "Connect", exact: true }));
    await user.selectOptions(screen.getByLabelText("From"), "entity:mira");
    await user.selectOptions(screen.getByLabelText("To"), "entity:inn");
    await user.type(screen.getByLabelText("Relationship"), "visits");
    await user.click(screen.getByRole("button", { name: "Save connection" }));
    expect(api.confirmChange).toHaveBeenCalledTimes(2);
    const op = vi.mocked(api.prepare).mock.calls[1][0];
    expect(op).toMatchObject({ kind: "connect", expected_revision_id: createdGraph.revision_id });
    await act(async () => late.resolve(graph));
    expect(screen.getByRole("button", { name: "Find an object · 4 loaded" })).toBeVisible();
    next.readGraph.mockResolvedValueOnce({ ...createdGraph, revision_id: "revision-003", edges: [
      ...graph.edges, { id: "edge:new", source_id: "entity:mira", target_id: "entity:inn", predicate: "visits" },
    ] });
    await act(async () => connection.resolve({ status: "verified_change", operation_id: op.operation_id, change: {
      kind: "connect", assertion_id: "edge:new", expected_revision_id: createdGraph.revision_id,
      committed_revision_id: "revision-003", verified_revision_id: "revision-003",
    } }));
    expect(await screen.findByText("Saved. The current graph is ready.")).toBeVisible();
    expect(next.readChange).not.toHaveBeenCalled();
    expect(api.readOperation).not.toHaveBeenCalled();
  });

  it("never confirms a conflicting managed review, including after another status check", async () => {
    const user = userEvent.setup();
    const conflict = new NativeGraphDemoApiError("Other draft", "operation_id_conflict", 409);
    const api = makeApi({
      prepare: vi.fn().mockRejectedValue(conflict),
      confirmChange: vi.fn(),
      readChange: vi.fn(async (op: NativePrepareRequest, checkDraft?: boolean) => {
        if (checkDraft) throw conflict;
        return { status: "prepared" as const, operation_id: op.operation_id, review: { summary: "Other review" } };
      }),
    });
    render(<NativeGraphDemo api={api} mode="managed" stateScopeId="managed:test" />);
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    await user.click(await screen.findByRole("button", { name: "Check status" }));
    await screen.findByRole("button", { name: "Check status" });
    const op = vi.mocked(api.prepare).mock.calls[0]![0];
    expect(vi.mocked(api.readChange!).mock.calls).toEqual([[op, true], [op, true]]);
    expect(api.confirmChange).not.toHaveBeenCalled();
    expect(api.confirm).not.toHaveBeenCalled();
    expect(screen.queryByText("Other review")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Resume save|Retry save/ })).not.toBeInTheDocument();
  });

  it.each([true, false])("keeps an interrupted confirmation explicit when retry is offered (%s)", async offered => {
    const user = userEvent.setup();
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(graph).mockResolvedValueOnce(createdGraph),
      confirmChange: vi.fn().mockRejectedValueOnce(new Error("lost")).mockImplementationOnce(savedCreate),
      readChange: vi.fn(async (operation: NativePrepareRequest, checkDraft?: boolean) => ({
        status: "unknown" as const, operation_id: operation.operation_id,
        recovery_action: offered && checkDraft ? "retry_confirm" as const : undefined,
      })),
    });
    render(<NativeGraphDemo api={api} mode="managed" stateScopeId="managed:test" />);
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    await screen.findByRole("button", { name: "Check status" });
    const op = vi.mocked(api.prepare).mock.calls[0]![0];
    expect(vi.mocked(api.readChange!).mock.calls).toEqual([[op, true]]);
    expect(api.confirmChange).toHaveBeenCalledExactlyOnceWith(op);
    if (!offered) {
      expect(screen.queryByRole("button", { name: "Retry save" })).not.toBeInTheDocument();
      return;
    }
    await user.click(screen.getByRole("button", { name: "Retry save" }));
    await screen.findByText("Saved. The current graph is ready.");
    expect(api.prepare).toHaveBeenCalledTimes(1);
    expect(vi.mocked(api.confirmChange!).mock.calls).toEqual([[op], [op]]);
  });

  it("recovers a lost Add by ID then connects from its verified readback revision", async () => {
    const user = userEvent.setup();
    const linked = { ...createdGraph, revision_id: "revision-003", edges: [...graph.edges, {
      id: "edge:new", source_id: "entity:mira", target_id: "entity:inn", predicate: "visits",
    }] };
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(graph).mockResolvedValueOnce(createdGraph).mockResolvedValueOnce(linked),
      confirmChange: vi.fn().mockRejectedValueOnce(new Error("connection lost"))
        .mockImplementationOnce(async op => ({ status: "verified_change", operation_id: op.operation_id, change: {
          kind: "connect", assertion_id: "edge:new", expected_revision_id: createdGraph.revision_id,
          committed_revision_id: linked.revision_id, verified_revision_id: linked.revision_id,
        } })),
      readChange: vi.fn(async operation => savedCreate(operation)),
    });
    render(<NativeGraphDemo api={api} mode="managed" stateScopeId="managed:test" />);
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    await screen.findByText("Saved. The current graph is ready.");
    await user.selectOptions(screen.getByLabelText("From"), "entity:mira");
    await user.selectOptions(screen.getByLabelText("To"), "entity:inn");
    await user.type(screen.getByLabelText("Relationship"), "visits");
    await user.click(screen.getByRole("button", { name: "Save connection" }));
    await screen.findByText("Saved. The current graph is ready.");
    const requests = vi.mocked(api.prepare).mock.calls.map(([op]) => op);
    expect(requests).toHaveLength(2);
    expect(requests[1]).toMatchObject({ kind: "connect", source_id: "entity:mira", expected_revision_id: createdGraph.revision_id });
    expect(api.readChange).toHaveBeenCalledExactlyOnceWith(requests[0], true);
    expect(vi.mocked(api.confirmChange!).mock.calls).toEqual(requests.map(op => [op]));
    expect(api.readOperation).not.toHaveBeenCalled();
    expect(api.confirm).not.toHaveBeenCalled();
  });

  it.each(["access", "world", "stale"])("keeps the old graph hidden on %s failure after a withheld save", async reason => {
    const user = userEvent.setup();
    const read = vi.fn().mockResolvedValueOnce(graph);
    if (reason === "access") read.mockRejectedValueOnce(new NativeGraphDemoApiError("Denied", "owned_world_access_required", 403));
    else read.mockResolvedValueOnce(reason === "world" ? { ...createdGraph, world_id: "other" } : graph);
    const api = makeApi({
      readGraph: read,
      confirmChange: vi.fn(async operation => ({ ...savedCreate(operation), change: null })),
    });
    render(<NativeGraphDemo api={api} mode="managed" stateScopeId="managed:test" />);
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(reason === "access" ? "Graph access is unavailable" : "The change was saved");
    expect(screen.queryByText(/Mira|Lantern Inn/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Save object" })).toBeNull();
    expect(api.readOperation).not.toHaveBeenCalled();
  });

  it("keeps the managed draft when Save is denied", async () => {
    const user = userEvent.setup();
    const api = makeApi({
      prepare: vi.fn().mockRejectedValue(new NativeGraphDemoApiError("Access denied", "owned_world_access_required", 403)),
    });
    render(<NativeGraphDemo api={api} mode="managed" stateScopeId="managed:test" />);
    await user.type(await screen.findByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Save object" }));
    await user.click(await screen.findByRole("button", { name: "Dismiss rejected operation" }));
    expect(screen.getByLabelText("Name")).toHaveValue("Mira");
    expect(api.confirm).not.toHaveBeenCalled();
  });

  it.each(["source", "target"] as const)("saves one managed write with a new %s", async (end) => {
    const user = userEvent.setup();
    const api = makeApi();
    const view = render(<NativeGraphDemo api={api} mode="managed" stateScopeId="managed:test" />);

    await user.selectOptions(await screen.findByLabelText("Objects"), end);
    await user.type(screen.getByLabelText("New object name"), "New Witness");
    await user.selectOptions(screen.getByLabelText(end === "source" ? "To" : "From"), "entity:inn");
    await user.type(screen.getByLabelText("Relationship"), "located_in");
    view.unmount();
    render(<NativeGraphDemo api={api} mode="managed" stateScopeId="managed:test" />);
    expect(await screen.findByLabelText("New object name")).toHaveValue("New Witness");
    expect(screen.getByLabelText("New object name")).toHaveAttribute("maxlength", "120");
    await user.click(screen.getByRole("button", { name: "Save object and connection" }));

    expect(api.prepare).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
      kind: "create_and_connect",
      expected_revision_id: graph.revision_id,
      name: "New Witness",
      object_kind: "person",
      existing_id: "entity:inn",
      new_object_end: end,
      predicate: "located_in",
    }));
    await waitFor(() => expect(api.confirm).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("button", { name: "Confirm in DungeonMind" })).not.toBeInTheDocument();
  });

  it("preserves a form draft across navigation and constrains directed relationship predicates", async () => {
    const user = userEvent.setup();
    const api = makeApi();
    const view = render(<NativeGraphDemo api={api} />);

    await screen.findByRole("heading", { name: "The living graph" });
    await user.type(screen.getByLabelText("Name"), "Aster");
    view.unmount();
    render(<NativeGraphDemo api={api} />);
    expect(await screen.findByDisplayValue("Aster")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("From"), "entity:mara");
    await user.selectOptions(screen.getByLabelText("To"), "entity:tomas");
    const predicate = screen.getByLabelText("Relationship");
    await user.type(predicate, "Knows people");
    expect(predicate).toHaveAttribute("pattern", "[a-z0-9]+([._-][a-z0-9]+)*");
    expect(screen.getByText(/lowercase letters, numbers, dots, underscores, and hyphens only/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Prepare connection" }));
    expect(api.prepare).not.toHaveBeenCalled();

    fireEvent.change(predicate, { target: { value: "knows_people" } });
    await user.click(screen.getByRole("button", { name: "Prepare connection" }));
    await waitFor(() => expect(api.prepare).toHaveBeenCalledWith(expect.objectContaining({
      kind: "connect",
      expected_revision_id: "revision-001",
      source_id: "entity:mara",
      target_id: "entity:tomas",
      predicate: "knows_people",
    })));
  });

  it("recovers a prepared operation by its saved ID without preparing or confirming automatically", async () => {
    sessionStorage.setItem("dungeonmind-native-demo:draft:space%3Anative-demo", JSON.stringify({
      version: 1,
      world_id: graph.world_id,
      draft: { objectName: "Recovered", objectKind: "person", sourceId: "", targetId: "", predicate: "" },
      pending: {
        operation_id: "c965d040-2d72-49eb-b417-31ccba7c7510",
        expected_revision_id: graph.revision_id,
        kind: "create_object",
        name: "Recovered",
        object_kind: "person",
      },
    }));
    const api = makeApi({
      readOperation: vi.fn().mockResolvedValue({
        status: "prepared",
        operation_id: "c965d040-2d72-49eb-b417-31ccba7c7510",
        parent_revision_id: graph.revision_id,
        review: { summary: "Recovered prepared change." },
      }),
    });
    render(<NativeGraphDemo api={api} />);

    expect(await screen.findByText("Recovered prepared change.")).toBeInTheDocument();
    expect(api.readOperation).toHaveBeenCalledWith("c965d040-2d72-49eb-b417-31ccba7c7510");
    expect(api.prepare).not.toHaveBeenCalled();
    expect(api.confirm).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Confirm in DungeonMind" })).toBeInTheDocument();
  });

  it("refreshes before editing a prepared draft and creates a new review without publishing the old one", async () => {
    const user = userEvent.setup();
    const latestGraph = { ...graph, revision_id: "revision-source-advanced", graph_sha256: "sha256-source-advanced" };
    const firstId = "4a4a77ef-4182-4050-86cf-e9c7e06935f8";
    const secondId = "b121ad7a-c50a-4a58-9e62-91eea9e3972d";
    const api = makeApi({
      readGraph: vi.fn().mockResolvedValueOnce(graph).mockResolvedValueOnce(latestGraph),
      readOperation: vi.fn().mockImplementation(async (operationId: string) => ({ status: "prepared", operation_id: operationId, review: { summary: "Prepared review remains on the server." } })),
      prepare: vi.fn()
        .mockResolvedValueOnce({ status: "prepared", operation_id: firstId, parent_revision_id: graph.revision_id, review: { summary: "First review." } })
        .mockResolvedValueOnce({ status: "prepared", operation_id: secondId, parent_revision_id: latestGraph.revision_id, review: { summary: "Edited review." } }),
    });
    vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValueOnce(firstId).mockReturnValueOnce(secondId);
    render(<NativeGraphDemo api={api} />);

    await screen.findByRole("heading", { name: "The living graph" });
    await user.type(screen.getByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    expect(await screen.findByText("First review.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Edit draft (keep review record)" }));

    expect(await screen.findByText(new RegExp(`Retained operation ID: ${firstId}`))).toBeInTheDocument();
    expect(screen.getByDisplayValue("Mira")).toBeEnabled();
    expect(api.confirm).not.toHaveBeenCalled();
    expect(api.readOperation).toHaveBeenCalledTimes(2);
    expect(api.readGraph).toHaveBeenCalledTimes(2);

    await user.type(screen.getByLabelText("Name"), " Gray");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    expect(await screen.findByText("Edited review.")).toBeInTheDocument();
    expect(api.prepare).toHaveBeenNthCalledWith(1, expect.objectContaining({ operation_id: firstId, name: "Mira", expected_revision_id: graph.revision_id }));
    expect(api.prepare).toHaveBeenNthCalledWith(2, expect.objectContaining({ operation_id: secondId, name: "Mira Gray", expected_revision_id: latestGraph.revision_id }));
    expect(api.confirm).not.toHaveBeenCalled();
  });

  it("keeps an HTTP 200 unknown confirm outcome locked to status checks", async () => {
    const user = userEvent.setup();
    const api = makeApi({
      confirm: vi.fn().mockResolvedValue({ status: "unknown", message: "Publication receipt is still being reconciled." }),
      readOperation: vi.fn().mockResolvedValue({ status: "unknown", operation_id: "bb9c10ac-c94a-4693-b7bc-4d001c398770", recovery_action: "retry_prepare" }),
    });
    vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValue("bb9c10ac-c94a-4693-b7bc-4d001c398770");
    render(<NativeGraphDemo api={api} />);

    await screen.findByRole("heading", { name: "The living graph" });
    await user.type(screen.getByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    await screen.findByText("Create Mira as a native person in the current World.");
    await user.click(screen.getByRole("button", { name: "Confirm in DungeonMind" }));

    expect(await screen.findByText(/Publication receipt is still being reconciled/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Check status" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry same operation ID" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Refresh and start a fresh review" })).not.toBeInTheDocument();
    const stored = JSON.parse(sessionStorage.getItem("dungeonmind-native-demo:draft:space%3Anative-demo") ?? "null");
    expect(stored.pending_phase).toBe("confirm");
    expect(stored.pending.operation_id).toBe("bb9c10ac-c94a-4693-b7bc-4d001c398770");
    await user.click(screen.getByRole("button", { name: "Check status" }));
    await screen.findByText(/DungeonMind recorded an uncertain outcome/);
    expect(screen.queryByRole("button", { name: "Retry same operation ID" })).not.toBeInTheDocument();
    expect(api.prepare).toHaveBeenCalledTimes(1);
    expect(api.confirm).toHaveBeenCalledTimes(1);
  });

  it("does not let a late confirmation from an unmounted instance overwrite a newer tab draft", async () => {
    const user = userEvent.setup();
    const commit = deferred<Awaited<ReturnType<NativeGraphDemoApi["confirm"]>>>();
    const api = makeApi({ confirm: vi.fn(() => commit.promise) });
    vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValue("bb9c10ac-c94a-4693-b7bc-4d001c398770");
    const first = render(<NativeGraphDemo api={api} />);

    await screen.findByRole("heading", { name: "The living graph" });
    await user.type(screen.getByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    await screen.findByText("Create Mira as a native person in the current World.");
    await user.click(screen.getByRole("button", { name: "Confirm in DungeonMind" }));
    expect(api.confirm).toHaveBeenCalledOnce();
    first.unmount();

    // Model a newer page state that owns the same tab-scoped storage key.
    sessionStorage.setItem("dungeonmind-native-demo:draft:space%3Anative-demo", JSON.stringify({
      version: 1,
      world_id: graph.world_id,
      draft: { objectName: "Aster", objectKind: "person", sourceId: "", targetId: "", predicate: "" },
      pending: null,
    }));
    render(<NativeGraphDemo api={api} />);
    const nameField = await screen.findByDisplayValue("Aster");
    await user.type(nameField, " Vale");
    expect(JSON.parse(sessionStorage.getItem("dungeonmind-native-demo:draft:space%3Anative-demo") ?? "null").draft.objectName).toBe("Aster Vale");

    commit.resolve({ status: "committed", graph: createdGraph });
    await waitFor(() => expect(JSON.parse(sessionStorage.getItem("dungeonmind-native-demo:draft:space%3Anative-demo") ?? "null").draft.objectName).toBe("Aster Vale"));
    expect(screen.getByDisplayValue("Aster Vale")).toBeInTheDocument();
  });

  it("ignores an older graph GET that returns after a newer confirmed graph readback", async () => {
    const user = userEvent.setup();
    const staleGraphRead = deferred<NativeGraph>();
    let graphReads = 0;
    const api = makeApi({
      readGraph: vi.fn(() => {
        graphReads += 1;
        return graphReads === 1 ? Promise.resolve(graph) : staleGraphRead.promise;
      }),
    });
    vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValue("bb9c10ac-c94a-4693-b7bc-4d001c398770");
    render(<NativeGraphDemo api={api} />);
    await screen.findByRole("heading", { name: "The living graph" });

    await user.click(screen.getByRole("button", { name: /Refresh/ }));
    await waitFor(() => expect(api.readGraph).toHaveBeenCalledTimes(2));
    await user.type(screen.getByLabelText("Name"), "Mira");
    await user.click(screen.getByRole("button", { name: "Prepare object" }));
    await screen.findByText("Create Mira as a native person in the current World.");
    await user.click(screen.getByRole("button", { name: "Confirm in DungeonMind" }));

    expect(await screen.findByText("revision-002")).toBeInTheDocument();
    staleGraphRead.resolve(graph);
    await waitFor(() => expect(screen.getByText("revision-002")).toBeInTheDocument());
    expect(screen.getByRole("button", { name: /Mira, person/i })).toHaveAttribute("data-node-id", "entity:mira");
  });
});
