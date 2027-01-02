// @vitest-environment jsdom
import { App } from "./App";
import { installSurfaceResourceTiming } from "./ui/surfaceResourceTiming";
import { SELECTED_WORLD_LOCATION_CHANGED_EVENT } from "./selectedWorld/SelectedWorldContext";
import { StrictMode } from "react";
import { decodeLocalWorldPackageZipV1 } from "./localWorld/localWorldPackageZipV1";
import { LOCAL_WORLD_NOTES_DOCUMENT_PATH } from "./localWorld/localWorldDocumentAuthoring";
import { InMemoryLocalWorldRepository, InMemoryLocalWorldStore } from "./localWorld/inMemoryLocalWorldRepository";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Blob as NodeBlob } from "node:buffer";
import { webcrypto } from "node:crypto";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const localRepositoryHarness = vi.hoisted(() => ({
  repository: null as InMemoryLocalWorldRepository | null,
}));

const managedClientHarness = vi.hoisted(() => ({
  created: [] as Array<{
    worldId: string;
    client: { api: { readGraph: () => Promise<unknown> }; invalidate: () => void };
  }>,
}));

vi.mock("./nativeGraphDemo/managedNativeGraphApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./nativeGraphDemo/managedNativeGraphApi")>();
  return {
    ...actual,
    createManagedNativeGraphApi: (...args: Parameters<typeof actual.createManagedNativeGraphApi>) => {
      const [worldId] = args;
      const client = actual.createManagedNativeGraphApi(...args);
      managedClientHarness.created.push({ worldId, client });
      return client;
    },
  };
});

vi.mock("./localWorld/indexedDbLocalWorldRepository", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./localWorld/indexedDbLocalWorldRepository")>();
  const { InMemoryLocalWorldRepository, InMemoryLocalWorldStore } = await import("./localWorld/inMemoryLocalWorldRepository");
  return {
    ...actual,
    openIndexedDbLocalWorldRepository: async () => ({
      status: "opened" as const,
      repository: localRepositoryHarness.repository!,
    }),
  };
});

vi.mock("./tiptap/MarkdownEditorCore", async importOriginal => {
  const React = await import("react");
  return {
    blankPage: (await importOriginal<typeof import("./tiptap/MarkdownEditorCore")>()).blankPage,
    MarkdownEditorCore: ({ content, editable, onUpdate, dataTestId }: {
      content: { content?: readonly { content?: readonly { text?: string }[] }[] };
      editable?: boolean;
      onUpdate?: (json: unknown, editor: { getJSON: () => unknown }, meta: { programmatic: boolean }) => void;
      dataTestId?: string;
    }) => {
      const value = (content.content ?? []).flatMap((node) => node.content ?? []).map((node) => node.text ?? "").join("\n");
      return React.createElement("textarea", {
        "data-testid": dataTestId,
        "aria-label": "World notes editor",
        disabled: !editable,
        value,
        onChange: (event: React.ChangeEvent<HTMLTextAreaElement>) => {
          const json = { type: "doc", content: [{ type: "paragraph", content: [{ type: "text", text: event.target.value }] }] };
          onUpdate?.(json, { getJSON: () => json }, { programmatic: false });
        },
      });
    },
  };
});

function response(status: number, payload: unknown): Response {
  const make = (): Response => ({
    ok: status >= 200 && status < 300,
    status,
    json: async () => payload,
    clone: make,
  } as Response);
  return make();
}

const guestGraph = {
  world_id: "private-space-guest",
  revision_id: "revision-guest-1",
  graph_sha256: "sha256:guest-graph-1",
  nodes: [
    { id: "entity:lina", name: "Lina", kind: "person" },
    { id: "entity:pike", name: "Pike", kind: "person" },
    { id: "entity:quay", name: "Amber Quay", kind: "location" },
  ],
  edges: [{ id: "assertion:lives", source_id: "entity:lina", target_id: "entity:quay", predicate: "lives_near" }],
  storage: "postgres",
  limitations: ["Event typing is not available in this native profile."],
  capabilities: { create: true, connect: true, rename: false, delete: false, object_kinds: ["person", "location"] },
};

function nativeIndexFetch(graph = guestGraph, authStatus: "local_operator" | "signed_out" = "local_operator") {
  return vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input);
    if (path === "/api/auth/session") return authStatus === "signed_out"
      ? response(401, { status: "signed_out" })
      : response(200, { status: authStatus });
    if (path === "/api/live/index-graph/session") return response(200, { csrf_token: "guest-csrf" });
    if (path === "/api/live/index-graph/graph") return response(200, graph);
    if (path.startsWith("/api/live/index-graph/nodes/") && path.endsWith("/sources")) return response(200, { sources: [{ text: "Lina lives near the quay.", role: "support", claim: "Lina · lives near · Amber Quay", qualification: "asserted · established · time unknown" }] });
    return response(404, { error: "Not found.", code: "not_found" });
  });
}

function expectOnlyScopedIndexCalls(fetchMock: ReturnType<typeof nativeIndexFetch>): void {
  expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual(expect.arrayContaining([
    "/api/auth/session",
    "/api/live/index-graph/session",
    "/api/live/index-graph/graph",
  ]));
  expect(fetchMock.mock.calls.every(([path]) => String(path) === "/api/auth/session"
    || String(path).startsWith("/api/live/index-graph/"))).toBe(true);
}

async function graphMenuAction(name: string) {
  const direct = screen.queryByRole("button", { name, exact: true });
  if (direct) return direct;
  const trigger = ["Info", "Refresh", "Export snapshot"].includes(name) ? "More graph actions" : "Graph tools";
  fireEvent.click(await screen.findByRole("button", { name: trigger, exact: true }));
  return screen.getByRole("button", { name, exact: true });
}

// Exercise the playground’s connected-only default and its reveal control for isolated
// fixture objects, without changing their graph or bypassing the real UI.
async function revealIsolatedObject(user: ReturnType<typeof userEvent.setup>, name: string, hiddenCount: number) {
  await user.click(await screen.findByRole("button", { name: "Graph view options" }));
  const reveal = await screen.findByRole("checkbox", { name: `Show objects without listed relationships (${hiddenCount} hidden)` });
  expect(reveal).not.toBeChecked();
  expect(screen.queryByRole("button", { name: `${name}, person` })).not.toBeInTheDocument();
  await user.click(reveal);
  expect(reveal).toBeChecked();
  return screen.findByRole("button", { name: `${name}, person` });
}

function managedWorldRecord(worldId: string, name: string) {
  return {
    schema_version: "dmb_world_container_record_v1",
    world_id: worldId,
    name,
    source_root_relpath: `corpus/${worldId}-markdown`,
    created_at: "2026-01-01T00:00:00Z",
  };
}

function hostedWorldEntry(worldId: string, name: string, subject = "owner-a") {
  return Response.json({
    schema_version: "dmb_hosted_world_entry_v1", status: "authenticated", subject,
    world: { ...managedWorldRecord(worldId, name), native_graph_binding: { status: "active", binding_version: 1 } },
  });
}

function managedGraphEnvelope(worldId: string, name: string) {
  const nativeWorldId = `native-${worldId}`;
  return {
    schema: "dmb_native_graph_explorer_v1",
    managed_world_id: worldId,
    native_world_id: nativeWorldId,
    binding_version: 1,
    graph: {
      ...guestGraph,
      world_id: nativeWorldId,
      revision_id: `revision-${worldId}`,
      nodes: [{ id: `entity:${worldId}`, name, kind: "person" }],
      edges: [],
      completeness: {
        status: "complete",
        listed_entities: 1,
        omitted_entities: 0,
        unexamined_entities: 0,
        listed_assertions: 0,
        omitted_assertions: 0,
        unexamined_assertions: 0,
        reasons: [],
      },
    },
  };
}

function managedServerFetch({
  authStatus = "local_operator",
  graphRead,
}: {
  authStatus?: "local_operator" | "authenticated";
  graphRead?: (worldId: string, readNumber: number) => Promise<Response> | Response;
} = {}) {
  const reads = new Map<string, number>();
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/auth/session") return Response.json({ status: authStatus, ...(authStatus === "authenticated" ? { subject: "owner-a" } : {}) });
    if (path === "/api/live/world-containers/lookup?managed_world_id=world-a") {
      return Response.json(managedWorldRecord("world-a", "World A"));
    }
    if (path === "/api/live/world-containers/lookup?managed_world_id=world-b") {
      return Response.json(managedWorldRecord("world-b", "World B"));
    }
    if (path === "/api/live/world-containers") return Response.json({
      schema_version: "dmb_world_container_registry_v1",
      records: [managedWorldRecord("world-a", "World A"), managedWorldRecord("world-b", "World B")],
    });
    if (path === "/api/live/agent/local-session") {
      return init?.method === "POST"
        ? Response.json({ status: "active", csrf_token: "managed-local-csrf" })
        : Response.json({ detail: { code: "graph_auth_required" } }, { status: 401 });
    }
    if (path === "/api/live/native-graph-explorer/graph") {
      const body = JSON.parse(String(init?.body)) as { managed_world_id: string };
      const number = (reads.get(body.managed_world_id) ?? 0) + 1;
      reads.set(body.managed_world_id, number);
      return graphRead
        ? graphRead(body.managed_world_id, number)
        : Response.json(managedGraphEnvelope(body.managed_world_id, body.managed_world_id === "world-a" ? "Aster" : "Bramble"));
    }
    return Response.json({ error: "Not found.", code: "not_found" }, { status: 404 });
  });
  return fetchMock;
}

const initialCreateObjectURL = Object.getOwnPropertyDescriptor(URL, "createObjectURL");
const initialRevokeObjectURL = Object.getOwnPropertyDescriptor(URL, "revokeObjectURL");

function restoreUrlObjectUrlMethods(): void {
  if (initialCreateObjectURL) Object.defineProperty(URL, "createObjectURL", initialCreateObjectURL);
  else Reflect.deleteProperty(URL, "createObjectURL");
  if (initialRevokeObjectURL) Object.defineProperty(URL, "revokeObjectURL", initialRevokeObjectURL);
  else Reflect.deleteProperty(URL, "revokeObjectURL");
}

describe("canonical local guest entry", () => {
  beforeEach(() => {
    vi.stubEnv("PROD", true);
    vi.stubGlobal("crypto", webcrypto as unknown as Crypto);
    vi.stubGlobal("Blob", NodeBlob);
    window.history.replaceState({}, "", "/graph");
    localStorage.clear();
    sessionStorage.clear();
    localRepositoryHarness.repository = new InMemoryLocalWorldRepository({ store: new InMemoryLocalWorldStore() });
    managedClientHarness.created = [];
  });

  afterEach(() => {
    restoreUrlObjectUrlMethods();
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
    window.history.replaceState({}, "", "/graph");
  });

  it("keeps older browser Worlds available as a secondary surface without hosted requests", async () => {
    const fetchMock = nativeIndexFetch();
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    const mounted = render(<App />);

    // The first visit also transforms the deferred graph module on a cold runner.
    expect(await screen.findByRole("button", { name: "Lina, person" }, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /buddy graph playground/i })).toBeInTheDocument();
    const launcher = screen.getByRole("button", { name: "Open conversation" });
    expect(launcher).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: "Choose World" })).toBeInTheDocument();
    expectOnlyScopedIndexCalls(fetchMock);

    await user.click(await screen.findByText("Existing browser-only Worlds and notes"));
    expect(await screen.findByRole("button", { name: "Mara Venn, person" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open conversation" })).toBe(launcher);
    expect(fetchMock.mock.calls.every(([path]) => String(path) === "/api/auth/session"
      || String(path).startsWith("/api/live/index-graph/"))).toBe(true);

    await user.click(screen.getByRole("button", { name: "Edit World title" }));
    await user.clear(screen.getByLabelText("World title"));
    await user.type(screen.getByLabelText("World title"), "Guest Harbor");
    await user.click(screen.getByRole("button", { name: "Save title" }));
    expect(await screen.findByRole("heading", { name: "Guest Harbor" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Start writing" }));
    const notes = await screen.findByRole("textbox", { name: "World notes editor" });
    fireEvent.change(notes, { target: { value: "A local note written without an account." } });
    await user.click(screen.getByRole("button", { name: "Save in this browser" }));
    expect(await screen.findAllByText("Saved in this browser")).toHaveLength(2);
    expectOnlyScopedIndexCalls(fetchMock);

    const repository = localRepositoryHarness.repository;
    expect(repository).not.toBeNull();
    const records = await repository!.listWorlds();
    expect(records.status).toBe("found");
    if (records.status !== "found") return;
    expect(records.records).toHaveLength(1);
    const worldId = records.records[0].snapshot.worldId;
    const saved = await repository!.readWorldNotes(worldId);
    expect(saved.status).toBe("found");
    if (saved.status === "found") expect(saved.state.markdown).toBe("A local note written without an account.\n");

    mounted.unmount();
    render(<App />);
    await user.click(await screen.findByText("Existing browser-only Worlds and notes"));
    await user.click(await screen.findByRole("button", { name: /Guest Harbor/ }));
    expect(await screen.findByRole("textbox", { name: "World notes editor" })).toHaveValue("A local note written without an account.");
    expectOnlyScopedIndexCalls(fetchMock);

    let exported: Blob | null = null;
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      value: vi.fn((blob: Blob) => { exported = blob; return "blob:guest-world-export"; }),
    });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    await user.click(screen.getByRole("button", { name: "Download World package" }));
    expect(await screen.findByText("Package downloaded. It includes the current local World and its stored attachments.")).toBeInTheDocument();
    expect(exported).toBeInstanceOf(NodeBlob);
    expect(exported!.size).toBeGreaterThan(22);
    const decoded = await decodeLocalWorldPackageZipV1(exported!);
    expect(decoded, decoded.status === "error" ? decoded.message : "").toMatchObject({ status: "staged" });
    if (decoded.status === "staged") {
      expect(decoded.parsed.candidate.record.snapshot.title).toBe("Guest Harbor");
      const noteRef = decoded.parsed.candidate.documents.find((reference) => reference.path === LOCAL_WORLD_NOTES_DOCUMENT_PATH);
      expect(noteRef?.status).toBe("bundled");
      const noteBytes = decoded.parsed.candidate.members.get(LOCAL_WORLD_NOTES_DOCUMENT_PATH);
      expect(noteBytes && new TextDecoder().decode(noteBytes)).toBe("A local note written without an account.\n");
    }
    expectOnlyScopedIndexCalls(fetchMock);
  });

  it("keeps older local graph editing and notes separate from the DungeonMind index graph", async () => {
    const fetchMock = nativeIndexFetch();
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    const mounted = render(<App />);

    expect(await screen.findByRole("button", { name: "Lina, person" })).toBeInTheDocument();
    await user.click(await screen.findByText("Existing browser-only Worlds and notes"));
    expect(await screen.findByRole("button", { name: "Mara Venn, person" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Edit World title" }));
    await user.clear(screen.getByLabelText("World title"));
    await user.type(screen.getByLabelText("World title"), "Guest Graph");
    await user.click(screen.getByRole("button", { name: "Save title" }));
    expect(await screen.findByRole("heading", { name: "Guest Graph" })).toBeInTheDocument();

    const mara = await screen.findByRole("button", { name: "Mara Venn, person" });
    await user.click(mara);
    await user.click(screen.getByRole("button", { name: "Rename Mara Venn" }));
    await user.clear(screen.getByRole("textbox", { name: "New name" }));
    await user.type(screen.getByRole("textbox", { name: "New name" }), "Mara Vale");
    await user.click(screen.getByRole("button", { name: "Save name" }));
    await screen.findByRole("button", { name: "Mara Vale, person" });

    await user.click(within(screen.getByRole("main", { name: "Buddy Surface" })).getByRole("button", { name: "Add object" }));
    await user.type(screen.getByRole("textbox", { name: "Object name" }), "Tomas's Cartographer");
    await user.click(screen.getByRole("button", { name: "Create object" }));
    const addedNode = await screen.findByRole("button", { name: "Tomas's Cartographer, person" });
    await user.click(addedNode);
    await user.click(screen.getByRole("button", { name: "Connect selected objects" }));
    await user.type(screen.getByRole("textbox", { name: "Relationship label" }), "travels with");
    await user.click(screen.getByRole("button", { name: "Create relationship" }));
    expect(await screen.findByRole("img", { name: "Mara Vale travels with Tomas's Cartographer" })).toBeInTheDocument();

    const repository = localRepositoryHarness.repository;
    expect(repository).not.toBeNull();
    const listed = await repository!.listWorlds();
    expect(listed.status).toBe("found");
    if (listed.status !== "found") return;
    const worldId = listed.records[0].snapshot.worldId;
    const beforeMove = await repository!.readWorld(worldId);
    expect(beforeMove.status).toBe("found");
    if (beforeMove.status !== "found") return;
    const renamedObject = beforeMove.record.snapshot.objects.find((object) => object.name === "Mara Vale");
    expect(renamedObject).toBeDefined();
    const oldPosition = beforeMove.record.layout.positions[renamedObject!.id];
    fireEvent.keyDown(screen.getByRole("button", { name: "Mara Vale, person" }), { key: "ArrowRight" });
    await waitFor(async () => {
      const moved = await repository!.readWorld(worldId);
      expect(moved.status).toBe("found");
      if (moved.status === "found") expect(moved.record.layout.positions[renamedObject!.id]).not.toEqual(oldPosition);
    });

    mounted.unmount();
    render(<App />);
    await user.click(await screen.findByText("Existing browser-only Worlds and notes"));
    await user.click(await screen.findByRole("button", { name: /Guest Graph/ }));
    expect(await screen.findByRole("button", { name: "Mara Vale, person" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Mara Vale travels with Tomas's Cartographer" })).toBeInTheDocument();
    const reopened = await repository!.readWorld(worldId);
    expect(reopened.status).toBe("found");
    if (reopened.status !== "found") return;
    expect(reopened.record.snapshot.relationships).toHaveLength(5);
    expect(reopened.record.layout.positions[renamedObject!.id]).not.toEqual(oldPosition);

    let exported: Blob | null = null;
    Object.defineProperty(URL, "createObjectURL", { configurable: true, value: vi.fn((blob: Blob) => { exported = blob; return "blob:guest-graph-export"; }) });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    await user.click(screen.getByRole("button", { name: "Download World package" }));
    expect(await screen.findByText("Package downloaded. It includes the current local World and its stored attachments.")).toBeInTheDocument();
    expect(exported).toBeInstanceOf(NodeBlob);
    const decoded = await decodeLocalWorldPackageZipV1(exported!);
    expect(decoded.status).toBe("staged");
    if (decoded.status === "staged") {
      expect(decoded.parsed.candidate.record.snapshot.objects.map((object) => object.name)).toContain("Mara Vale");
      expect(decoded.parsed.candidate.record.snapshot.relationships).toHaveLength(5);
      expect(decoded.parsed.candidate.record.layout.positions[renamedObject!.id]).not.toEqual(oldPosition);
    }
    expectOnlyScopedIndexCalls(fetchMock);
  });

  it("uses the scoped native graph at the guest index, preserves a draft, and reviews a single confirmed operation", async () => {
    let currentGraph = guestGraph;
    let resolvePrepare!: (value: Response) => void;
    const prepareResponse = new Promise<Response>((resolve) => { resolvePrepare = resolve; });
    const calls: Array<{ path: string; init?: RequestInit }> = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      calls.push({ path, init });
      if (path === "/api/auth/session") return response(200, { status: "local_operator" });
      if (path === "/api/live/index-graph/session") return response(200, { csrf_token: "guest-csrf" });
      if (path === "/api/live/index-graph/graph") return response(200, currentGraph);
      if (path === "/api/live/index-graph/prepare") return prepareResponse;
      if (path === "/api/live/index-graph/confirm") {
        const createdGraph = {
          ...currentGraph,
          revision_id: "revision-guest-2",
          graph_sha256: "sha256:guest-graph-2",
          nodes: [...currentGraph.nodes, { id: "entity:aster", name: "Aster", kind: "person" }],
        };
        currentGraph = createdGraph;
        return response(200, { status: "committed", graph: createdGraph });
      }
      return response(404, { error: "Not found.", code: "not_found" });
    });
    vi.stubGlobal("fetch", fetchMock);
    const operationId = "8e05e7e6-2ec8-43bd-bc4e-63a5b92eb84b";
    vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValue(operationId);
    const user = userEvent.setup();
    const mounted = render(<App />, { reactStrictMode: true });

    expect(await screen.findByRole("button", { name: "Lina, person" })).toBeInTheDocument();
    expect(screen.getByText("Buddy playground · private graph")).toBeInTheDocument();
    await user.click(await graphMenuAction("Info"));
    expect(screen.getByText(/Event typing is not available in this native profile/)).toBeInTheDocument();
    expect(screen.getByText("Rename is unavailable")).toBeInTheDocument();
    expect(screen.getByText("Delete is unavailable")).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/live/index-graph/session")).toHaveLength(1);
    expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/live/index-graph/graph")).toBe(true);

    await user.click(await graphMenuAction("Add object"));
    const name = screen.getByLabelText("Name");
    await user.type(name, "Aster");
    mounted.unmount();
    render(<App />, { reactStrictMode: true });
    await user.click(await graphMenuAction("Add object"));
    expect(await screen.findByDisplayValue("Aster")).toBeInTheDocument();

    const prepareButton = screen.getByRole("button", { name: "Prepare object" });
    fireEvent.click(prepareButton);
    fireEvent.click(prepareButton);
    await waitFor(() => expect(calls.filter(({ path }) => path.endsWith("/prepare"))).toHaveLength(1));
    const prepareCall = calls.find(({ path }) => path.endsWith("/prepare"));
    expect(JSON.parse(String(prepareCall?.init?.body))).toEqual({
      operation_id: operationId,
      expected_revision_id: "revision-guest-1",
      kind: "create_object",
      name: "Aster",
      object_kind: "person",
    });
    expect(new Headers(prepareCall?.init?.headers).get("X-DMB-Index-Graph-CSRF")).toBe("guest-csrf");

    resolvePrepare(response(200, {
      status: "prepared",
      operation_id: operationId,
      parent_revision_id: "revision-guest-1",
      review: { summary: "Create Aster as a native person in this private graph." },
    }));
    expect(await screen.findByText("Create Aster as a native person in this private graph.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Confirm in DungeonMind" }));
    // This legacy response has no exact created-ID receipt. Reveal the saved
    // isolate explicitly rather than identifying or selecting it by its name.
    expect(await revealIsolatedObject(user, "Aster", 2)).toBeInTheDocument();
    expect(calls.filter(({ path }) => path.endsWith("/prepare"))).toHaveLength(1);
    expect(calls.filter(({ path }) => path.endsWith("/confirm"))).toHaveLength(1);
    expect(new Headers(calls.find(({ path }) => path.endsWith("/confirm"))?.init?.headers).get("X-DMB-Index-Graph-CSRF")).toBe("guest-csrf");
    expect(fetchMock.mock.calls.every(([path]) => String(path) === "/api/auth/session"
      || String(path).startsWith("/api/live/index-graph/"))).toBe(true);
    expect(screen.getByRole("button", { name: "Choose World" })).toBeInTheDocument();
  });

  it("shows recoverable session and malformed-graph errors instead of a browser-local fallback", async () => {
    let sessionAvailable = false;
    let graphMalformed = true;
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path === "/api/auth/session") return response(200, { status: "local_operator" });
      if (path === "/api/live/index-graph/session") {
        if (!sessionAvailable) throw new Error("connection refused");
        return response(200, { csrf_token: "guest-csrf" });
      }
      if (path === "/api/live/index-graph/graph") {
        return response(200, graphMalformed ? { ...guestGraph, capabilities: undefined } : guestGraph);
      }
      return response(404, { error: "Not found.", code: "not_found" });
    });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<App />);

    expect(await screen.findByText(/connection refused/)).toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual([
      "/api/auth/session",
      "/api/live/index-graph/session",
    ]);
    expect(screen.queryByRole("button", { name: "Lina, person" })).not.toBeInTheDocument();
    sessionAvailable = true;
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText(/incomplete or unsupported response/)).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/live/index-graph/graph")).toBe(true);
    expect(screen.queryByRole("button", { name: "Lina, person" })).not.toBeInTheDocument();

    graphMalformed = false;
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("button", { name: "Lina, person" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.every(([path]) => String(path) === "/api/auth/session"
      || String(path).startsWith("/api/live/index-graph/"))).toBe(true);
  });

  it("retains local-operator access when navigating to a protected route and returning to the index", async () => {
    const indexFetch = nativeIndexFetch();
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === "/api/auth/session") return response(200, { status: "local_operator" });
      if (String(input).startsWith("/api/live/index-graph/")) return indexFetch(input);
      return response(401, { status: "signed_out" });
    });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<App />);
    expect(await screen.findByRole("button", { name: "Lina, person" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual([
      "/api/auth/session",
      "/api/live/index-graph/session",
      "/api/live/index-graph/graph",
    ]);

    await user.click(screen.getByRole("link", { name: "Adventure" }));
    await waitFor(() => expect(window.location.pathname).toBe("/adventure"));
    expect(screen.queryByRole("link", { name: "Sign in with DungeonMind" })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/auth/session")).toHaveLength(1);

    await act(async () => {
      window.history.back();
      await waitFor(() => expect(window.location.pathname).toBe("/graph"));
    });
    expect(await screen.findByRole("button", { name: "Lina, person" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/auth/session")).toHaveLength(1);
  });

  it("shows a distinct hosted signed-out playground and sign-in path without calling the local guest API", async () => {
    const fetchMock = nativeIndexFetch(guestGraph, "signed_out");
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", "/graph");

    render(<App />);

    expect(await screen.findByRole("heading", { name: "Start with a connection" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Adventure" })).toHaveAttribute("href", "/adventure");
    expect(screen.getByRole("link", { name: "Sign in with DungeonMind" })).toHaveAttribute(
      "href", "/api/auth/login?return_to=%2Fgraph",
    );
    expect(screen.queryByRole("button", { name: "Lina, person" })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual(["/api/auth/session"]);
  });

  it("opens the existing editable Graph for a signed-out Sizzek guest", async () => {
    vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
    const fetchMock = nativeIndexFetch(guestGraph, "signed_out");
    vi.stubGlobal("fetch", fetchMock);
    render(<App />);
    expect(await screen.findByRole("button", { name: "Lina, person" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Sizzek World graph" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reset guest World" })).toBeInTheDocument();
    expectOnlyScopedIndexCalls(fetchMock);
    fireEvent.click(screen.getByRole("button", { name: "Lina, person" }));
    expect(await screen.findByText(/Source evidence: Lina/)).toBeInTheDocument();
    expect(screen.getByText("Lina lives near the quay.")).toBeInTheDocument();
  });

  it.each([
    ["/graph", "Start with a connection"],
    ["/build", "Start with a page"],
    ["/plan", "Prepare an opening scene"],
    ["/play", "Start at the table"],
  ])("makes one automatic recovery attempt and keeps a starting place on %s", async (location, heading) => {
    vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
    vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "1");
    vi.stubEnv("VITE_HOSTED_GUEST_PLAN", "1");
    vi.stubEnv("VITE_HOSTED_GUEST_PLAY", "1");
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path === "/api/auth/session") return response(401, { status: "signed_out" });
      if (path === "/api/live/index-graph/session") return response(401, { code: "session_expired", error: "Your guest session expired." });
      if (path === "/api/live/index-graph/session?restart_expired=1") return response(409, { code: "session_still_active" });
      return response(404, {});
    });
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", location);
    render(<App />);
    expect(await screen.findByRole("heading", { name: heading })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open the example" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([url]) => String(url).includes("restart_expired"))).toHaveLength(1);
    expect(fetchMock.mock.calls.filter(([url]) => String(url) === "/api/live/index-graph/session")).toHaveLength(2);
  });

  it.each([
    ["/build", "documentId", "/build", "Build"],
    ["/plan", "documentId", "/adventure", "Adventure · Prep"],
    ["/adventure?mode=run", "run", "/adventure?mode=run", "Adventure · Run"],
  ])("keeps expired guest links separate from a fresh workspace on %s", async (route, selector, destination, label) => {
    vi.stubEnv("VITE_HOSTED_GUEST_PLAN", "1");
    vi.stubEnv("VITE_HOSTED_GUEST_PLAY", "1");
    vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "1");
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => String(input) === "/api/auth/session"
      ? response(401, { status: "signed_out" }) : response(401, { code: "session_expired" }));
    vi.stubGlobal("fetch", fetchMock);
    const expired = new URL(route, window.location.origin);
    expired.searchParams.set(selector, "11111111-1111-4111-8111-111111111111");
    window.history.replaceState({}, "", expired);
    render(<App />);
    const start = await screen.findByRole("link", { name: "Open workspace" });
    expect(start).toHaveAttribute("href", destination);
    expect(screen.getByRole("main")).toHaveTextContent(label);
    const observeNavigation = vi.fn((event: MouseEvent) => {
      const wasIntercepted = event.defaultPrevented;
      event.preventDefault(); // JSDOM cannot follow a native navigation.
      return wasIntercepted;
    });
    document.addEventListener("click", observeNavigation, { once: true });
    await userEvent.setup().click(start);
    expect(observeNavigation).toHaveReturnedWith(false);
    expect(fetchMock.mock.calls.map(([url]) => String(url))).toEqual(["/api/auth/session", "/api/live/index-graph/session"]);
  });

  it("offers the Sizzek Graph from Buddy Home when signed out", async () => {
    vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
    vi.stubGlobal("fetch", nativeIndexFetch(guestGraph, "signed_out"));
    window.history.replaceState({}, "", "/");
    render(<App />);
    expect(await screen.findByRole("link", { name: /explore sizzek’s apprentice/i })).toHaveAttribute("href", "/graph");
    expect(screen.getByRole("heading", { name: "Sizzek’s Apprentice" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "The mill at dusk" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Read the sources" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Open Adventure Run" })).not.toBeInTheDocument();
  });

  it("links to the ordinary guest workspaces from the Sizzek example", async () => {
    vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
    vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "1");
    vi.stubEnv("VITE_HOSTED_GUEST_PLAN", "1");
    vi.stubEnv("VITE_HOSTED_GUEST_PLAY", "1");
    vi.stubGlobal("fetch", nativeIndexFetch(guestGraph, "signed_out"));
    window.history.replaceState({}, "", "/");
    render(<App />);
    expect(await screen.findByRole("link", { name: "Explore the graph" })).toHaveAttribute("href", "/graph");
    expect(screen.getByRole("link", { name: "Read the sources" })).toHaveAttribute("href", "/build");
    expect(screen.getByRole("link", { name: "Open the adventure" })).toHaveAttribute("href", "/adventure");
    expect(screen.queryByRole("link", { name: "Open Adventure Run" })).not.toBeInTheDocument();
  });

  it.each(["/", "/#buddy-about", "/#buddy-home-main"])("keeps Home and its introductory anchors public at %s", async location => {
    const fetchMock = nativeIndexFetch(guestGraph, "signed_out");
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", location);
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Your world, ready for the table." })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sign in with DungeonMind" })).toHaveAttribute("href", `/api/auth/login?return_to=${encodeURIComponent(location)}`);
    expect(screen.queryByRole("button", { name: "Open conversation" })).toBeNull();
    expect(screen.getByRole("link", { name: "What is Buddy?" })).toHaveAttribute("href", "#buddy-about");
    expect(screen.getByRole("link", { name: "Sign in to create a World" })).toHaveAttribute("href", "/api/auth/login?return_to=%2F%23create-world");
    fireEvent.click(screen.getByRole("button", { name: "Mara Venn" }));
    expect(screen.getByRole("heading", { name: "Mara Venn" })).toBeInTheDocument();
    expect(screen.getByText(/miller's apprentice/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close note" }));
    expect(screen.queryByRole("region", { name: "Sample note" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Mara Venn" })).toHaveFocus();
    for (const link of screen.getAllByRole("link", { name: /DungeonMind.net/ })) {
      expect(link).toHaveAttribute("href", "https://www.dungeonmind.net/");
    }
    expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual(["/api/auth/session"]);
  });

  it("opens signed-in Home as a workspace with a World-scoped Build entry", async () => {
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path === "/api/auth/session") return Response.json({status: "authenticated", subject: "hosted-owner"});
      if (path === "/api/live/world-containers/lookup?managed_world_id=world-a") {
        return Response.json(managedWorldRecord("world-a", "Owned World"));
      }
      return response(404, {});
    }));
    window.history.replaceState({}, "", "/?world=world-a");
    render(<App />);
    expect(await screen.findByRole("heading", {name: "Welcome back"})).toBeInTheDocument();
    expect(await screen.findByRole("button", {name: "Open conversation"})).toBeVisible();
    expect(await screen.findByRole("link", {name: "Continue Owned World"})).toHaveAttribute("href", "/build?world=world-a");
    expect(screen.queryByRole("heading", {name: "Your world, ready for the table."})).not.toBeInTheDocument();
    expect(screen.queryByRole("img", {name: /lamplit watermill/i})).not.toBeInTheDocument();
  });

  it("gives signed-in Live Control links a recovery path without requesting operator session files", async () => {
    const fetchMock = vi.fn(async () => Response.json({ status: "authenticated", subject: "hosted-owner" }));
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", "/surface");
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Live Control is available in local operator mode" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual(["/api/auth/session"]);
    fireEvent.click(screen.getByRole("link", { name: "Return to Home" }));
    expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
  });

  it.each([true, false])("carries only a verified World through Live Control recovery (owned: %s)", async owned => {
    const worldLookup = "/api/live/world-containers/lookup?managed_world_id=world-a";
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path === "/api/auth/session") return Response.json({ status: "authenticated", subject: "hosted-owner" });
      if (path === worldLookup && owned) return Response.json(managedWorldRecord("world-a", "Owned World"));
      return response(403, {});
    });
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", "/surface?world=world-a");
    render(<App />);

    const recovery = await screen.findByRole("link", { name: "Return to Home" });
    await waitFor(() => expect(recovery).toHaveAttribute("href", owned ? "/?world=world-a" : "/"));
    expect(fetchMock.mock.calls.some(([path]) => String(path) === worldLookup)).toBe(true);
    fireEvent.click(recovery);
    expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
    expect(window.location.search).toBe(owned ? "?world=world-a" : "");
    if (owned) expect(await screen.findByRole("link", { name: "Continue Owned World" })).toBeInTheDocument();
  });

  it("never treats an unavailable authentication check as signed out or as a playground", async () => {
    const fetchMock = vi.fn(async () => response(503, { status: "unavailable" }));
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", "/graph");

    render(<App />);

    expect(await screen.findByRole("heading", { name: "Sign-in status is unavailable" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Buddy graph playground" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Lina, person" })).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  describe("secure cold hosted World entry", () => {
    const dom = (globalThis as unknown as { jsdom: { reconfigure: (options: { url: string }) => void } }).jsdom;
    let originalUrl: string;
    beforeEach(() => {
      originalUrl = window.location.href;
      dom.reconfigure({ url: "https://buddy.example/graph" });
    });
    afterEach(() => dom.reconfigure({ url: originalUrl }));

    it.each(["exact", "foreign", "unavailable"])("opens a cold Graph through the %s entry response", async entry => {
      const lookup = "/api/live/world-containers/lookup?managed_world_id=world-a";
      const graphPath = "/api/live/native-graph-explorer/graph";
      const fallback = managedServerFetch({ authStatus: "authenticated" });
      const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        if (String(input) !== lookup || new Headers(init?.headers).get("X-Buddy-World-Entry") !== "1") {
          return fallback(input, init);
        }
        if (entry === "unavailable") return Promise.resolve(response(503, {}));
        return Promise.resolve(entry === "exact" ? hostedWorldEntry("world-a", "World A")
          : hostedWorldEntry("world-b", "Foreign World"));
      });
      vi.stubGlobal("fetch", fetchMock);
      window.history.replaceState({}, "", "/graph?world=world-a");

      render(<App />);

      expect(await screen.findByRole("button", { name: "Aster, person" })).toBeVisible();
      expect(screen.getByText("World · World A")).toBeVisible();
      expect(screen.queryByText("World · Foreign World")).not.toBeInTheDocument();
      const entryPaths = fetchMock.mock.calls.map(([path]) => String(path))
        .filter(path => [lookup, graphPath, "/api/auth/session"].includes(path));
      expect(entryPaths).toEqual(entry === "exact" ? [lookup, graphPath] : [lookup, "/api/auth/session", lookup, graphPath]);
    });

    it("admits cold Build entry with the same protected World response", async () => {
      const lookup = "/api/live/world-containers/lookup?managed_world_id=world-a";
      const fallback = managedServerFetch({ authStatus: "authenticated" });
      const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) =>
        String(input) === lookup && new Headers(init?.headers).get("X-Buddy-World-Entry") === "1"
          ? Promise.resolve(hostedWorldEntry("world-a", "World A"))
          : fallback(input, init));
      vi.stubGlobal("fetch", fetchMock);
      window.history.replaceState({}, "", "/build?world=world-a");

      render(<App />);

      await waitFor(() => expect(localStorage.getItem("buddy:home-continuation:owner-a")).toContain("/build?world=world-a"));
      expect(fetchMock.mock.calls.map(([path]) => String(path))
        .filter(path => path === lookup || path === "/api/auth/session")).toEqual([lookup]);
    });

    it("opens a cold saved Build Page using only its protected editor snapshot", async () => {
      const lookup = "/api/live/world-containers/lookup?managed_world_id=world-a";
      const pageId = "11111111-1111-4111-8111-111111111111";
      const documentPath = `/api/live/workspace-documents/${pageId}`;
      const snapshotPath = `${documentPath}/snapshot`;
      const record = {
        schema_version: "dmb_workspace_document_record_v1",
        document_id: pageId,
        title: "Arrival Page",
        world_id: "world-a",
        campaign_id: "world-a",
        target_session: null,
        kind: "worldbuilding_source",
        target_relpath: null,
        status: "active",
        content_status: "committed",
        revision: 2,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      };
      const fallback = managedServerFetch({ authStatus: "authenticated" });
      const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        const path = String(input);
        if (path === lookup && new Headers(init?.headers).get("X-Buddy-World-Entry") === "1") {
          return Promise.resolve(hostedWorldEntry("world-a", "World A"));
        }
        if (path === documentPath) return Promise.resolve(Response.json(record));
        if (path === snapshotPath) {
          return Promise.resolve(Response.json({
            schema_version: "dmb_workspace_document_snapshot_v1",
            record,
            markdown: "# Arrival Page",
            committed_content_sha256: "a".repeat(64),
            committed_markdown_from_editor: true,
            content_sha256: "a".repeat(64),
            file_fingerprint: "fixture",
            file_exists: true,
            loaded_revision: 2,
          }));
        }
        return fallback(input, init);
      });
      vi.stubGlobal("fetch", fetchMock);
      window.history.replaceState({}, "", `/build?world=world-a&documentId=${pageId}`);

      render(<App />);

      expect(await screen.findByTestId("build-markdown-editor", undefined, { timeout: 4000 })).toBeVisible();
      expect(fetchMock.mock.calls.map(([path]) => String(path))
        .filter(path => [lookup, documentPath, snapshotPath, "/api/auth/session"].includes(path)))
        .toEqual([lookup, snapshotPath]);
      const snapshotCall = fetchMock.mock.calls.find(([path]) => String(path) === snapshotPath);
      expect(new Headers(snapshotCall?.[1]?.headers).get("X-Buddy-Compact-Editor-Snapshot")).toBe("1");
    });

    it("admits a cold Adventure link and reads the exact Plan separately", async () => {
      const lookup = "/api/live/world-containers/lookup?managed_world_id=world-a";
      const planId = "11111111-1111-4111-8111-111111111111";
      const snapshotPath = `/api/live/workspace-documents/${planId}/snapshot`;
      const fallback = managedServerFetch({ authStatus: "authenticated" });
      const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        if (String(input) === lookup && new Headers(init?.headers).get("X-Buddy-World-Entry") === "1") {
          return Promise.resolve(hostedWorldEntry("world-a", "World A"));
        }
        if (String(input) === snapshotPath) {
          return Promise.resolve(Response.json({
            schema_version: "dmb_workspace_document_snapshot_v2",
            record: {
              schema_version: "dmb_world_owned_plan_record_v2",
              scope_mode: "world",
              document_id: planId,
              title: "Arrival",
              world_id: "world-a",
              campaign_id: null,
              target_session: null,
              kind: "plan",
              target_relpath: null,
              status: "active",
              content_status: "committed",
              revision: 2,
              created_at: "2026-01-01T00:00:00Z",
              updated_at: "2026-01-01T00:00:00Z",
            },
            markdown: "# Arrival",
            content_sha256: "a".repeat(64),
            file_fingerprint: "fixture",
            file_exists: true,
            loaded_revision: 2,
          }));
        }
        return fallback(input, init);
      });
      vi.stubGlobal("fetch", fetchMock);
      window.history.replaceState({}, "", `/adventure?world=world-a&documentId=${planId}`);

      render(<App />);

      await waitFor(() => expect(localStorage.getItem("buddy:home-continuation:owner-a")).toContain(planId));
      expect(await screen.findByRole("button", { name: "Save Adventure", exact: true }, { timeout: 4000 })).toBeVisible();
      expect(screen.getByTestId("app-chrome-center").closest(".app-wrap"))
        .toHaveAttribute("data-workspace-layout", "content");
      expect(document.querySelector(".world-conversation-dock")).toHaveClass("world-conversation-dock--prep");
      expect(fetchMock.mock.calls.map(([path]) => String(path))
        .filter(path => path.startsWith("/api/live/plan-view?") ||
          path.startsWith("/api/live/workspace-documents/world-plans?") ||
          [lookup, snapshotPath, "/api/auth/session"].includes(path))).toEqual([lookup, snapshotPath]);
    });

    it("discards a World entry offer when the selected route changes before it arrives", async () => {
      let resolveEntry!: (response: Response) => void;
      const entry = new Promise<Response>(resolve => { resolveEntry = resolve; });
      const fallback = managedServerFetch({ authStatus: "authenticated" });
      const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        if (new Headers(init?.headers).get("X-Buddy-World-Entry") === "1") return entry;
        return fallback(input, init);
      });
      vi.stubGlobal("fetch", fetchMock);
      window.history.replaceState({}, "", "/graph?world=world-a");
      render(<App />);

      await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
      window.history.replaceState({}, "", "/graph?world=world-b");
      fireEvent.popState(window);
      await act(async () => resolveEntry(hostedWorldEntry("world-a", "Old World")));

      expect(await screen.findByText("World · World B")).toBeVisible();
      expect(screen.queryByText("World · Old World")).not.toBeInTheDocument();
      expect(fetchMock.mock.calls.filter(([path]) => String(path).endsWith("managed_world_id=world-a"))).toHaveLength(1);
      expect(fetchMock.mock.calls.filter(([path]) => String(path).endsWith("managed_world_id=world-b"))).toHaveLength(1);
      const graphCalls = () => fetchMock.mock.calls.filter(([path]) => String(path) === "/api/live/native-graph-explorer/graph");
      await waitFor(() => expect(graphCalls()).toHaveLength(1));
      expect(JSON.parse(String(graphCalls()[0][1]?.body))).toMatchObject({ managed_world_id: "world-b" });
    });

    it("keeps the signed-out screen on an explicit World deep link", async () => {
      const fetchMock = vi.fn(async (_path: RequestInfo | URL) => response(401, {}));
      vi.stubGlobal("fetch", fetchMock);
      window.history.replaceState({}, "", "/graph?world=world-a");

      render(<App />);

      expect(await screen.findByRole("heading", { name: "Sign in to DungeonMind" })).toBeVisible();
      expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual([
        "/api/live/world-containers/lookup?managed_world_id=world-a",
      ]);
    });

    it("uses the ordinary session check on an insecure non-loopback origin", async () => {
      dom.reconfigure({ url: "http://buddy.example/graph?world=world-a" });
      const fetchMock = vi.fn(async (_path: RequestInfo | URL) => response(401, {}));
      vi.stubGlobal("fetch", fetchMock);

      render(<App />);

      expect(await screen.findByRole("heading", { name: "Sign in to DungeonMind" })).toBeVisible();
      expect(fetchMock.mock.calls.map(([path]) => String(path))).toEqual(["/api/auth/session"]);
    });
  });

  it.each(["authenticated", "local_operator"] as const)(
    "loads the real selected World graph and keeps its verified title paired in %s mode",
    async (authStatus) => {
      vi.stubEnv("PROD", true);
      window.history.replaceState({}, "", "/graph?world=world-a");
      const fetchMock = managedServerFetch({
        authStatus,
        graphRead: (worldId) => {
          const envelope = managedGraphEnvelope(worldId, "Aster");
          return Response.json({
            ...envelope,
            schema: "dmb_native_graph_explorer_compact_v1",
            graph: {
              ...envelope.graph,
              nodes: envelope.graph.nodes.map(({ id, name, kind }) => [id, name, kind, null, ["dnd5e:person"]]),
            },
          });
        },
      });
      vi.stubGlobal("fetch", fetchMock);

      render(<App />, { reactStrictMode: true });

      expect((await screen.findAllByText("Aster")).length).toBeGreaterThan(0);
      expect(screen.getByText("World · World A")).toBeInTheDocument();
      expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/live/native-graph-explorer/graph")).toBe(true);
      const graphCall = fetchMock.mock.calls.find(([path]) => String(path) === "/api/live/native-graph-explorer/graph");
      expect(JSON.parse(String(graphCall?.[1]?.body))).toEqual({ managed_world_id: "world-a", compact: true });
      expect(new Headers(graphCall?.[1]?.headers).get("X-DMB-Graph-CSRF")).toBe("managed-local-csrf");
      expect(fetchMock.mock.calls.some(([path]) => String(path).startsWith("/api/live/index-graph/"))).toBe(false);
    },
  );

  it("continues the last World workspace after returning Home", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/build?world=world-a");
    vi.stubGlobal("fetch", managedServerFetch({ authStatus: "authenticated" }));
    render(<App />);
    const user = userEvent.setup();
    const navigation = within(await screen.findByRole("navigation", { name: "Command board navigation" }));
    await user.click(navigation.getByRole("link", { name: "Home", exact: true }));
    const home = within(await screen.findByRole("main", { name: "Welcome back" }));
    const continuation = await home.findByRole("link", { name: "Continue World A" });
    expect(continuation).toHaveAttribute("href", "/build?world=world-a");
    await user.click(continuation);
    expect(window.location.pathname + window.location.search).toBe("/build?world=world-a");
  });

  it.each([
    ["/", "sessions"],
    ["/?world=world-a", "sessions"],
    ["/", "connections"],
    ["/?world=world-a", "connections"],
  ])("checks external continuation on %s without retargeting focused %s", async (path, view) => {
    window.history.replaceState({}, "", path);
    const key = "buddy:home-continuation:owner-a";
    const a = JSON.stringify({ worldName: "World A", href: "/graph?world=world-a" });
    const b = JSON.stringify({ worldName: "World B", href: "/graph?world=world-b" });
    localStorage.setItem(key, a);
    vi.stubGlobal("fetch", managedServerFetch({ authStatus: "authenticated" }));
    render(<App />);
    const linkName = (world: string) => view === "sessions" ? "Open sessions in " + world : "Explore connections";
    const original = await screen.findByRole("link", { name: linkName("World A") });
    original.focus();
    expect(original).toHaveFocus();
    localStorage.setItem(key, b);
    act(() => { window.dispatchEvent(new StorageEvent("storage", { key, newValue: b, oldValue: a })); });
    expect(original).toHaveAttribute("href", "/graph?world=world-a&view=" + view);
    if (path === "/") {
      expect(original).not.toBeInTheDocument();
      const next = screen.getByRole("link", { name: linkName("World B") });
      expect(next).toHaveAttribute("href", "/graph?world=world-b&view=" + view);
      expect(next).not.toHaveFocus();
    } else {
      expect(original).toHaveFocus();
      expect(screen.getByRole("link", { name: linkName("World A") })).toBe(original);
    }
  });

  it.each([
    ["sessions", "Open sessions in World A", "Session", "combobox"],
    ["connections", "Explore connections", "Find connections", "searchbox"],
  ] as const)("opens %s and the canvas in the current document", async (view, link, control, role) => {
    window.history.replaceState({}, "", "/?world=world-a");
    const graphPath = "/api/live/native-graph-explorer/graph";
    const sessionsPath = "/api/live/native-graph-explorer/sessions";
    const backend = managedServerFetch({ authStatus: "authenticated" });
    const validator = "a".repeat(32);
    const observedValidators: (string | null)[] = [];
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) !== sessionsPath) return backend(input, init);
      expect(JSON.parse(String(init?.body))).toEqual({ managed_world_id: "world-a" });
      const name = "X-Buddy-Sessions-View";
      const offered = new Headers(init?.headers).get(name);
      observedValidators.push(offered);
      const headers = {[name]: validator};
      if (offered === validator) return Promise.resolve(new Response(null, {status: 204, headers}));
      return Promise.resolve(Response.json({
        schema: "dmb_native_sessions_v1",
        scope: { managed_world_id: "world-a", native_world_id: "native-world-a", binding_version: 1,
          revision_id: "revision-world-a", scope_mode: "world", campaign_id: null },
        claims: [], labels: {}, groups: [], related: [], narrative: { sessions: [], unplaced: 0 },
      }, {headers}));
    });
    const callsTo = (path: string) => fetchMock.mock.calls.filter(([input]) => String(input) === path);
    const directQuery = "?world=world-a&view=" + view;
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<App />);

    await user.click(await screen.findByRole("link", { name: link }));
    expect(await screen.findByRole(role, { name: control, exact: true })).toBeInTheDocument();
    expect(window.location.search).toBe(directQuery);
    expect(callsTo(sessionsPath)).toHaveLength(1);
    expect(callsTo(graphPath)).toHaveLength(0);

    await user.click(screen.getByRole("link", { name: "Home", exact: true }));
    await user.click(await screen.findByRole("link", { name: link }));
    expect(await screen.findByRole(role, { name: control, exact: true })).toBeInTheDocument();
    expect(observedValidators).toEqual([null, validator]);

    await user.click(screen.getByRole("link", { name: "Open graph", exact: true }));
    expect(await screen.findByRole("region", { name: "Local World graph canvas" })).toBeInTheDocument();
    expect(window.location.search).toBe("?world=world-a");
    expect(callsTo(graphPath)).toHaveLength(1);

    act(() => window.history.back());
    expect(await screen.findByRole(role, { name: control, exact: true })).toBeInTheDocument();
    expect(window.location.search).toBe(directQuery);

    act(() => window.history.forward());
    expect(await screen.findByRole("region", { name: "Local World graph canvas" })).toBeInTheDocument();
    expect(window.location.search).toBe("?world=world-a");
  });

  it("scopes Continue to the selected Home World and restores its saved destination on Back", async () => {
    window.history.replaceState({}, "", "/?world=world-a");
    const storageKey = "buddy:home-continuation:owner-a";
    const remembered = JSON.stringify({ worldName: "World A", href: "/graph?world=world-a" });
    localStorage.setItem(storageKey, remembered);
    vi.stubGlobal("fetch", managedServerFetch({ authStatus: "authenticated" }));
    const user = userEvent.setup();
    render(<App />);

    expect(await screen.findByRole("link", { name: "Continue World A" })).toHaveAttribute("href", "/graph?world=world-a");
    expect(screen.getByRole("link", { name: "Open sessions in World A" })).toHaveAttribute("href", "/graph?world=world-a&view=sessions");
    await user.click(screen.getByRole("button", { name: "Switch World: World A" }));
    await user.click(await screen.findByRole("button", { name: "World B", exact: true }));
    expect(await screen.findByRole("link", { name: "Continue World B" })).toHaveAttribute("href", "/build?world=world-b");
    expect(screen.queryByRole("link", { name: "Continue World A" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open sessions in World B" })).toHaveAttribute("href", "/graph?world=world-b&view=sessions");
    expect(localStorage.getItem(storageKey)).toBe(remembered);
    act(() => window.history.back());
    expect(await screen.findByRole("link", { name: "Continue World A" })).toHaveAttribute("href", "/graph?world=world-a");
  });

  it("keeps Continue on the previous workspace after a denied same-World document", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/build?world=world-a");
    const fallback = managedServerFetch({ authStatus: "authenticated" });
    let denyDocument!: () => void;
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).includes("/workspace-documents/11111111-1111-4111-8111-111111111111/snapshot")) {
        return new Promise<Response>(resolve => {
          denyDocument = () => resolve(Response.json({ detail: "Plan unavailable" }, { status: 404 }));
        });
      }
      return fallback(input, init);
    }));
    render(<App />);
    await waitFor(() => expect(localStorage.getItem("buddy:home-continuation:owner-a")).toContain("/build?world=world-a"));
    act(() => {
      window.history.pushState({}, "", "/adventure?world=world-a&documentId=11111111-1111-4111-8111-111111111111");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    await waitFor(() => expect(denyDocument).toBeDefined());
    expect(localStorage.getItem("buddy:home-continuation:owner-a")).not.toContain("11111111-1111-4111-8111-111111111111");
    await act(async () => { denyDocument(); });
    act(() => {
      window.history.pushState({}, "", "/");
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(await screen.findByRole("link", { name: "Continue World A" })).toHaveAttribute("href", "/build?world=world-a");
  });

  it("opens a World directly in Build from signed-in Home", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/");
    vi.stubGlobal("fetch", managedServerFetch({ authStatus: "authenticated" }));
    render(<App />);
    const main = await screen.findByRole("main", { name: "Welcome back" });
    expect(within(main).queryByRole("button", { name: "World A", exact: true })).not.toBeInTheDocument();
    await userEvent.setup().click(within(main).getByRole("button", { name: "Load World" }));
    const world = await within(main).findByRole("button", { name: "World A", exact: true });
    expect(within(main).queryByLabelText("New World name")).not.toBeInTheDocument();
    await userEvent.setup().click(world);
    expect(window.location.pathname + window.location.search).toBe("/build?world=world-a");
  });

  it("gives an empty authenticated Graph a starting place and World chooser", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/graph");
    const fetchMock = managedServerFetch({ authStatus: "authenticated" });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    expect(await screen.findByRole("heading", { name: "Start with a connection" })).toBeInTheDocument();
    await userEvent.setup().click(within(screen.getByRole("main")).getByRole("button", { name: "Load World" }));
    const world = await within(screen.getByRole("main")).findByRole("button", { name: "World A", exact: true });
    expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/live/native-graph-explorer/graph"
      || String(path).startsWith("/api/live/index-graph/"))).toBe(false);
    await userEvent.setup().click(world);
    expect(window.location.pathname + window.location.search).toBe("/graph?world=world-a");
  });

  it("retries the World list and creates a named World from Plan", async () => {
    window.history.replaceState({}, "", "/plan");
    const fallback = managedServerFetch({ authStatus: "authenticated" });
    let listAttempts = 0;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) !== "/api/live/world-containers") return fallback(input, init);
      if (init?.method === "POST") return Response.json(managedWorldRecord("world-a", "First adventure"));
      if (++listAttempts === 1) return Response.json({ error: "Temporarily unavailable" }, { status: 503 });
      return Response.json({ schema_version: "dmb_world_container_registry_v1", records: [], creation_available: true });
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<App />);
    const user = userEvent.setup();
    const start = within(await screen.findByRole("main", { name: "Prepare an opening scene" }));
    await user.click(start.getByRole("button", { name: "New" }));
    const retry = await start.findByRole("button", { name: "Retry World list" });
    expect(start.queryByLabelText("New World name")).not.toBeInTheDocument();
    await user.click(retry);
    const name = await start.findByLabelText("New World name");
    expect(start.getByRole("button", { name: "Create World and open Build" })).toBeDisabled();
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
    await user.type(name, "First adventure");
    await user.click(start.getByRole("button", { name: "Create World and open Build" }));
    await waitFor(() => expect(window.location.pathname + window.location.search).toBe("/build?world=world-a"));
  });

  it.each([
    ["Graph", "/graph", "Start with a connection"],
    ["Home", "/", "Welcome back"],
  ])("shows a newly created World if the user changes tabs during creation to %s", async (tab, path, heading) => {
    window.history.replaceState({}, "", "/plan");
    const fallback = managedServerFetch({ authStatus: "authenticated" });
    const world = managedWorldRecord("world-a", "First adventure");
    let completeCreation!: (value: Response) => void;
    let created = false;
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) !== "/api/live/world-containers") return fallback(input, init);
      if (init?.method === "POST") return new Promise<Response>(resolve => { completeCreation = resolve; });
      return Response.json({ schema_version: "dmb_world_container_registry_v1", records: created ? [world] : [], creation_available: true });
    }));
    render(<App />);
    const user = userEvent.setup();
    const start = within(await screen.findByRole("main", { name: "Prepare an opening scene" }));
    await user.click(start.getByRole("button", { name: "New" }));
    await user.type(await start.findByLabelText("New World name"), world.name);
    await user.click(start.getByRole("button", { name: "Create World and open Build" }));
    await waitFor(() => expect(completeCreation).toBeDefined());
    const nav = within(screen.getByRole("navigation", { name: "Command board navigation" }));
    await user.click(nav.getByRole("link", { name: tab, exact: true }));
    const newStart = within(await screen.findByRole("main", { name: heading }));
    if (tab === "Graph") {
      await user.click(newStart.getByRole("button", { name: "Load World" }));
      expect(await newStart.findByText("No managed Worlds yet.")).toBeInTheDocument();
    }
    await act(async () => { created = true; completeCreation(Response.json(world)); });
    if (tab === "Home") await user.click(newStart.getByRole("button", { name: "Load World" }));
    expect(await newStart.findByRole("button", { name: world.name })).toBeInTheDocument();
    expect(window.location.pathname + window.location.search).toBe(path);
  });

  it("opens the signed-in Home New form on demand and creates a World in Build", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/");
    const fallback = managedServerFetch({ authStatus: "authenticated" });
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) !== "/api/live/world-containers") return fallback(input, init);
      return init?.method === "POST"
        ? Response.json(managedWorldRecord("world-a", "World A"))
        : Response.json({ schema_version: "dmb_world_container_registry_v1", records: [], creation_available: true });
    }));
    const user = userEvent.setup();
    render(<App />);
    const home = within(await screen.findByRole("main", { name: "Welcome back" }));
    expect(home.queryByLabelText("New World name")).not.toBeInTheDocument();
    const trigger = home.getByRole("button", { name: "New", exact: true });
    await user.click(trigger);
    const name = await home.findByLabelText("New World name");
    expect(name).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(trigger).toHaveFocus();
    await user.click(trigger);
    await user.type(await home.findByLabelText("New World name"), "World A");
    await user.click(home.getByRole("button", { name: "Create World and open Build" }));
    await waitFor(() => expect(window.location.pathname + window.location.search).toBe("/build?world=world-a"));
  });

  it.each(["/", "/build"])("opens a newly created World in Build from the header on %s", async (startingPath) => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", startingPath);
    const fallback = managedServerFetch({ authStatus: "authenticated" });
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === "/api/live/world-containers") {
        return Promise.resolve(init?.method === "POST"
          ? Response.json(managedWorldRecord("world-a", "World A"))
          : Response.json({ schema_version: "dmb_world_container_registry_v1", records: [], creation_available: true }));
      }
      return fallback(input, init);
    }));
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole("button", { name: "Choose World" }));
    const menu = within(screen.getByRole("navigation", { name: "Command board navigation" }));
    await user.type(await menu.findByLabelText("New World name"), "World A");
    await user.click(menu.getByRole("button", { name: "Create World and open Build" }));
    await waitFor(() => expect(window.location.pathname + window.location.search).toBe("/build?world=world-a"));
  });

  it.each([true, false])("restores World creation after sign-in (creation available: %s)", async allowed => {
    window.history.replaceState({}, "", "/#create-world");
    const fallback = managedServerFetch({ authStatus: "authenticated" });
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) !== "/api/live/world-containers") return fallback(input, init);
      return Promise.resolve(init?.method === "POST"
        ? Response.json(managedWorldRecord("world-a", "World A"))
        : Response.json({ schema_version: "dmb_world_container_registry_v1", records: [], creation_available: allowed }));
    });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
    if (!allowed) {
      expect(await screen.findByText("World creation is not available for this account on this deployment.")).toBeInTheDocument();
      expect(screen.queryByLabelText("New World name")).not.toBeInTheDocument();
      expect(fetchMock.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
      return;
    }
    const name = await screen.findByLabelText("New World name");
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
    await user.type(name, "World A");
    await user.click(screen.getByRole("button", { name: "Create World and open Build" }));
    await waitFor(() => expect(window.location.pathname + window.location.search + window.location.hash).toBe("/build?world=world-a"));
  });

  it("preserves the local-operator Graph creation destination", async () => {
    window.history.replaceState({}, "", "/graph");
    vi.stubGlobal("fetch", managedServerFetch());
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole("button", { name: "Choose World" }));
    await screen.findByLabelText("New World name");
    expect(screen.getByRole("button", { name: "Create World and open Graph" })).toBeInTheDocument();
  });

  it.each(["/", "/graph", "/play"])("opens a newly created World in Build from %s with a World selected", async (startingPath) => {
    window.history.replaceState({}, "", `${startingPath}?world=world-a`);
    const fallback = managedServerFetch({ authStatus: "authenticated" });
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === "/api/live/world-containers") {
        return Promise.resolve(init?.method === "POST"
          ? Response.json(managedWorldRecord("world-b", "World B"))
          : Response.json({ schema_version: "dmb_world_container_registry_v1", records: [managedWorldRecord("world-a", "World A")], creation_available: true }));
      }
      return fallback(input, init);
    }));
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole("button", { name: "Switch World: World A" });
    await user.click(screen.getByRole("button", { name: "Switch World: World A" }));
    await user.type(await screen.findByLabelText("New World name"), "World B");
    await user.click(screen.getByRole("button", { name: "Create World and open Build" }));
    await waitFor(() => expect(window.location.pathname + window.location.search).toBe("/build?world=world-b"));
  });

  it("keeps the selected World title and error when its managed graph cannot be read", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/graph?world=world-a");
    const fetchMock = managedServerFetch({
      graphRead: () => Response.json({ error: "Native graph read is unavailable.", code: "graph_read_failed" }, { status: 503 }),
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    expect(await screen.findByText(/Native graph read is unavailable/)).toBeInTheDocument();
    expect(screen.getByText("World · World A")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Aster, person" })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([path]) => String(path).startsWith("/api/live/index-graph/"))).toBe(false);
  });

  it("keeps the shared header through page admission, World checks and route changes", async () => {
    vi.stubEnv("VITE_BUILD_AUTHORING", "1");
    vi.stubEnv("VITE_BUILD_RECEIPTS", "1");
    window.history.replaceState({}, "", "/build?world=world-a");
    const backend = managedServerFetch({ authStatus: "authenticated" });
    const documentId = "792026bc-6600-4c2d-ae55-05c045d1502f";
    let finishPage!: (response: Response) => void;
    let finishWorld!: (response: Response) => void;
    const pendingPage = new Promise<Response>(resolve => { finishPage = resolve; });
    const pendingWorld = new Promise<Response>(resolve => { finishWorld = resolve; });
    vi.stubGlobal("fetch", (path: RequestInfo | URL, init?: RequestInit) => {
      if (String(path) === `/api/live/workspace-documents/${documentId}`) return pendingPage;
      if (String(path) === "/api/live/world-containers/lookup?managed_world_id=world-b") return pendingWorld;
      return backend(path, init);
    });
    const navigate = (path: string) => act(() => {
      window.history.pushState({}, "", path);
      window.dispatchEvent(new PopStateEvent("popstate"));
    });

    render(<App />);
    const firstHeader = await screen.findByTestId("app-chrome-header");
    expect(firstHeader.parentElement).toHaveAttribute("data-build-compact", "true");
    await screen.findByTestId("build-starter-editor", {}, { timeout: 4000 });
    const header = screen.getByTestId("app-chrome-header");
    const homeLink = within(header).getByRole("link", { name: "Home", exact: true });
    const assertStable = () => {
      expect(screen.getByTestId("app-chrome-header")).toBe(header);
      expect(within(header).getByRole("link", { name: "Home", exact: true })).toBe(homeLink);
    };
    navigate(`/build?world=world-a&documentId=${documentId}`);
    const opening = await within(header).findByText("Opening page…");
    expect(header.parentElement).toHaveAttribute("data-build-compact", "true");
    expect(opening).toHaveAttribute("role", "status");
    expect(screen.getAllByText("Opening page…")).toHaveLength(1);
    assertStable();
    expect(screen.queryByTestId("build-starter-editor")).not.toBeInTheDocument();
    await act(async () => finishPage(Response.json({}, { status: 404 })));
    expect(await screen.findByRole("heading", { name: "World selection unavailable" })).toBeInTheDocument();
    expect(within(header).queryByText("Opening page…")).not.toBeInTheDocument();
    assertStable();

    navigate("/graph?world=world-b");
    expect(await screen.findByText("Verifying World selection…")).toBeInTheDocument();
    expect(header.parentElement).not.toHaveAttribute("data-build-compact");
    assertStable();
    await act(async () => finishWorld(Response.json(managedWorldRecord("world-b", "World B"))));
    expect(await screen.findByText("World · World B", {}, { timeout: 4000 })).toBeInTheDocument();
    assertStable();
    expect(within(header).getByRole("link", { name: "Graph" })).toHaveAttribute("aria-current", "page");
  }, 10000);

  it("loads the Combat picker before any Graph projection and requests Graph on navigation", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/combat?world=world-a");
    const fetchMock = managedServerFetch({ authStatus: "authenticated" });
    vi.stubGlobal("fetch", (path: RequestInfo | URL, init?: RequestInit) =>
      String(path).startsWith("/api/live/combat/encounters/picker?")
        ? Promise.resolve(Response.json([{
          encounter_id: "combat-a", revision: 1, world_id: "world-a", draft: { title: "Saved encounter" },
        }]))
        : fetchMock(path, init));
    const graphReads = () => fetchMock.mock.calls.filter(([path]) => path === "/api/live/native-graph-explorer/graph");
    render(<App />, { reactStrictMode: true });
    expect(await screen.findByRole("option", { name: "Saved encounter · rev 1" }, { timeout: 4000 })).toBeInTheDocument();
    expect(graphReads()).toHaveLength(0);
    const navigation = within(screen.getByRole("navigation", { name: "Command board navigation" }));
    await userEvent.click(navigation.getByRole("link", { name: "Graph", exact: true }));
    expect(await screen.findByText("World · World A")).toBeInTheDocument();
    expect(graphReads()).toHaveLength(1);
  });

  it("keeps Graph deferred while opening and retrying a standalone Statblock", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/statblock?world=world-a&draft=draft-a&revision=revision-a");
    const fetchMock = managedServerFetch({ authStatus: "authenticated" });
    const exact = vi.fn(() => Promise.resolve(Response.json({ detail: "Saved revision unavailable." }, { status: 404 })));
    vi.stubGlobal("fetch", (path: RequestInfo | URL, init?: RequestInit) =>
      String(path) === "/api/live/threat-drafts/draft-a/mechanics-revisions/revision-a?world_id=world-a"
        ? exact()
        : fetchMock(path, init));
    const graphReads = () => fetchMock.mock.calls.filter(([path]) => path === "/api/live/native-graph-explorer/graph");

    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: "Retry statblock" }, { timeout: 4000 }));
    await screen.findByRole("button", { name: "Retry statblock" });
    expect(exact).toHaveBeenCalledTimes(2);
    expect(graphReads()).toHaveLength(0);

    const navigation = within(screen.getByRole("navigation", { name: "Command board navigation" }));
    await userEvent.click(navigation.getByRole("link", { name: "Graph", exact: true }));
    expect(await screen.findByText("World · World A")).toBeInTheDocument();
    expect(graphReads()).toHaveLength(1);
  });

  it.each(["active", "provisioning", "inactive", "unbound"])("respects %s Graph status on Build entry", async status => {
    window.history.replaceState({}, "", "/build?world=world-a");
    const backend = managedServerFetch({ authStatus: "authenticated" });
    const world = managedWorldRecord("world-a", "World A");
    let activate!: (response: Response) => void;
    const pending = new Promise<Response>(resolve => { activate = resolve; });
    vi.stubGlobal("fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === "/api/live/world-containers/lookup?managed_world_id=world-a") {
        return Response.json({ ...world, native_graph_binding: { status, binding_version: 1 } });
      }
      if (String(input) === "/api/live/world-containers/initialize-graph?managed_world_id=world-a") return pending;
      return backend(input, init);
    });
    const reads = () => backend.mock.calls.filter(([path]) => path === "/api/live/native-graph-explorer/graph");
    render(<App />);
    await screen.findByTestId("build-starter-editor", {}, { timeout: 4000 });
    expect(reads()).toHaveLength(0);
    await userEvent.setup().click(screen.getByRole("link", { name: "Graph" }));
    if (status === "provisioning") {
      expect(await screen.findByText("Preparing your World graph…")).toBeInTheDocument();
      expect(reads()).toHaveLength(0);
      await act(async () => activate(Response.json({ ...world, native_graph_binding: { status: "active", binding_version: 1 } })));
    }
    // The server may now be ready even if the earlier World lookup was not.
    expect(await screen.findByRole("button", { name: "Aster, person" })).toBeInTheDocument();
    expect(reads()).toHaveLength(1);
  });

  it("loads the World graph on first open and reuses it across Graph visits", async () => {
    window.history.replaceState({}, "", "/build?world=world-a");
    const fetchMock = managedServerFetch({
      graphRead: (world, count) => {
        if (count === 2) return new Promise<Response>(() => {});
        const envelope = managedGraphEnvelope(world, count === 1 ? "Aster" : "Updated Aster");
        return Response.json(count === 1 ? envelope : {
          ...envelope,
          graph: { ...envelope.graph, revision_id: "revision-world-a-updated", graph_sha256: "sha256:updated" },
        });
      },
    });
    const documentId = "792026bc-6600-4c2d-ae55-05c045d1502f";
    let finishDocumentRead!: (response: Response) => void;
    const pendingDocument = new Promise<Response>(resolve => { finishDocumentRead = resolve; });
    vi.stubGlobal("fetch", (path: RequestInfo | URL, init?: RequestInit) =>
      String(path) === `/api/live/workspace-documents/${documentId}` ? pendingDocument : fetchMock(path, init));
    const user = userEvent.setup();
    const reads = () => fetchMock.mock.calls.filter(([path]) => path === "/api/live/native-graph-explorer/graph");
    const navigate = (path: string) => act(() => {
      window.history.pushState({}, "", path);
      window.dispatchEvent(new PopStateEvent("popstate"));
    });

    render(<App />);
    await screen.findByTestId("build-starter-editor", {}, { timeout: 4000 });
    expect(reads()).toHaveLength(0);
    navigate(`/build?world=world-a&documentId=${documentId}`);
    expect(await screen.findByText("Opening page…")).toBeInTheDocument();
    expect(reads()).toHaveLength(0);
    navigate("/graph?world=world-a");
    await act(async () => finishDocumentRead(Response.json({}, { status: 404 })));
    expect((await screen.findAllByText("Aster")).length).toBeGreaterThan(0);
    navigate("/build?world=world-a");
    await waitFor(() => expect(screen.queryByText("World · World A")).not.toBeInTheDocument());
    navigate("/graph?world=world-a");
    expect(await screen.findByText("World · World A")).toBeInTheDocument();
    expect(reads()).toHaveLength(1);

    await user.click(await graphMenuAction("Refresh"));
    await waitFor(() => expect(reads()).toHaveLength(2));
    navigate("/build?world=world-a");
    await waitFor(() => expect(screen.queryByText("World · World A")).not.toBeInTheDocument());
    navigate("/graph?world=world-a");
    await waitFor(() => expect(screen.getByRole("main")).toHaveTextContent("Updated Aster"));
    expect(reads()).toHaveLength(3);
  });

  it("does not apply a late World A graph response after switching to World B", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/graph?world=world-a");
    let resolveSecondA!: (value: Response) => void;
    const secondA = new Promise<Response>((resolve) => { resolveSecondA = resolve; });
    const fetchMock = managedServerFetch({
      graphRead: (worldId, readNumber) => worldId === "world-a" && readNumber === 2
        ? secondA
        : Response.json(managedGraphEnvelope(worldId, worldId === "world-a" ? "Aster" : "Bramble")),
    });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();

    render(<App />);
    expect(await screen.findByRole("button", { name: "Aster, person" })).toBeInTheDocument();
    await user.click(await graphMenuAction("Refresh"));
    await waitFor(() => expect(fetchMock.mock.calls.filter(([path, init]) => String(path) === "/api/live/native-graph-explorer/graph"
      && JSON.parse(String(init?.body)).managed_world_id === "world-a")).toHaveLength(2));

    await user.click(screen.getByRole("button", { name: "Switch World: World A" }));
    await user.click(await screen.findByRole("button", { name: "World B" }));
    expect(await screen.findByRole("button", { name: "Bramble, person" })).toBeInTheDocument();
    expect(screen.getByText("World · World B")).toBeInTheDocument();

    await act(async () => resolveSecondA(Response.json(managedGraphEnvelope("world-a", "Aster late"))));
    expect(screen.getByRole("button", { name: "Bramble, person" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Aster late, person" })).not.toBeInTheDocument();
  });

  it("owns a fresh managed client through StrictMode replay, World switching, and unmount", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/graph?world=world-a");
    const fetchMock = managedServerFetch();
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    const mounted = render(<StrictMode><App /></StrictMode>);

    expect(await screen.findByRole("button", { name: "Aster, person" })).toBeInTheDocument();
    const clientsFor = (worldId: string) => managedClientHarness.created
      .filter((entry) => entry.worldId === worldId)
      .map((entry) => entry.client);
    const worldAClients = clientsFor("world-a");
    expect(worldAClients.length).toBeGreaterThanOrEqual(2);
    const replayRetiredA = worldAClients[0];
    const liveA = worldAClients[worldAClients.length - 1];

    const callsBeforeRetiredRead = fetchMock.mock.calls.length;
    await expect(replayRetiredA.api.readGraph()).rejects.toMatchObject({
      name: "NativeGraphDemoApiError",
      code: "invalid_managed_world_response",
    });
    expect(fetchMock).toHaveBeenCalledTimes(callsBeforeRetiredRead);
    await expect(liveA.api.readGraph()).resolves.toMatchObject({
      world_id: "native-world-a",
      revision_id: "revision-world-a",
    });

    await user.click(screen.getByRole("button", { name: "Switch World: World A" }));
    await user.click(await screen.findByRole("button", { name: "World B" }));
    expect(await screen.findByRole("button", { name: "Bramble, person" })).toBeInTheDocument();
    expect(screen.getByText("World · World B")).toBeInTheDocument();

    const worldBClients = clientsFor("world-b");
    expect(worldBClients.length).toBeGreaterThanOrEqual(2);
    const liveB = worldBClients[worldBClients.length - 1];
    for (const retiredA of worldAClients) {
      await expect(retiredA.api.readGraph()).rejects.toMatchObject({
        name: "NativeGraphDemoApiError",
        code: "invalid_managed_world_response",
      });
    }
    await expect(liveB.api.readGraph()).resolves.toMatchObject({
      world_id: "native-world-b",
      revision_id: "revision-world-b",
    });

    mounted.unmount();
    await expect(liveB.api.readGraph()).rejects.toMatchObject({
      name: "NativeGraphDemoApiError",
      code: "invalid_managed_world_response",
    });
  });

  it("retains existing local-operator managed drafts under their original storage key", async () => {
    window.history.replaceState({}, "", "/graph?world=world-a");
    sessionStorage.setItem("dungeonmind-native-demo:draft:managed%3Aworld-a:native-world-a", JSON.stringify({
      version: 1, world_id: "native-world-a", pending: null, pending_phase: "prepare",
      draft: { objectName: "Pre-existing local draft", objectKind: "person", sourceId: "", targetId: "", predicate: "" },
    }));
    vi.stubGlobal("fetch", managedServerFetch());
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole("button", { name: "Aster, person" });
    expect(screen.queryByText("Existing browser-only Worlds and notes")).not.toBeInTheDocument();
    await user.click(await graphMenuAction("Add object"));
    expect(screen.getByLabelText("Name")).toHaveValue("Pre-existing local draft");
  });

  it("browses an assigned hosted World without exposing authoring", async () => {
    const dom = (globalThis as unknown as { jsdom: { reconfigure: (options: { url: string }) => void } }).jsdom;
    const originalUrl = window.location.href;
    dom.reconfigure({ url: "https://buddy.example/graph?world=world-a" });
    try {
      const fetchMock = managedServerFetch({ authStatus: "authenticated" });
      vi.stubGlobal("fetch", fetchMock);
      render(<App />);

      expect(await screen.findByRole("button", { name: "Aster, person" })).toBeInTheDocument();
      expect(screen.getByLabelText(/^Account:/)).toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Add object" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Connect" })).not.toBeInTheDocument();
      expect(screen.getByRole("link", { name: "Adventure" })).toHaveAttribute("href", "/adventure?world=world-a");
      expect(fetchMock.mock.calls.every(([path]) => [
        "/api/auth/session", "/api/live/world-containers/lookup?managed_world_id=world-a", "/api/live/native-graph-explorer/graph",
      ].includes(String(path)))).toBe(true);
    } finally {
      dom.reconfigure({ url: originalUrl });
    }
  });

  it("posts sign-out to Buddy and reports a failed response", async () => {
    window.history.replaceState({}, "", "/");
    const fetchMock = vi.fn(async (url: RequestInfo | URL, _init?: RequestInit) => {
      if (url === "/api/auth/session") return Response.json({ status: "authenticated", subject: "owner", display_name: "Aster Example" });
      if (url === "/api/auth/logout") return Response.json({}, { status: 503 });
      throw new Error(`Unexpected request: ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<App />);
    const user = userEvent.setup();
    const account = await screen.findByLabelText("Account: Aster Example");
    expect(account.textContent).toBe("");
    await user.click(account);
    expect(screen.getByText("Aster Example", { exact: true })).toBeVisible();
    const menu = account.closest("details")!;
    expect(menu).toHaveAttribute("open");
    screen.getByRole("button", { name: "Sign out" }).focus();
    await user.keyboard("{Escape}");
    expect(menu).not.toHaveAttribute("open");
    expect(account).toHaveFocus();
    expect(fetchMock).not.toHaveBeenCalledWith("/api/auth/logout", expect.anything());
    await user.click(account);
    const dialog = document.querySelector<HTMLDialogElement>('dialog[aria-label="Signing out"]')!;
    Object.defineProperty(dialog, "showModal", { value() { dialog.setAttribute("open", ""); } });
    Object.defineProperty(dialog, "close", { value() { dialog.removeAttribute("open"); } });
    expect(screen.getByRole("button", { name: "Choose World" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByText("Sign-out failed. Try again.", { exact: true })).toHaveAttribute("role", "alert");
    expect(fetchMock).toHaveBeenCalledWith("/api/auth/logout", expect.objectContaining({
      method: "POST", credentials: "same-origin",
    }));
  });

  it("opens the Build workspace for an authenticated, admitted World", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/build?world=world-a");
    vi.stubGlobal("fetch", managedServerFetch({ authStatus: "authenticated" }));
    render(<App />);

    expect(await screen.findByRole("main", { name: "New Build page" }, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Open Build document/i })).toBeInTheDocument();
  });

  it("keeps hosted PDF Build closed when the World lookup is denied", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/build?world=world-a&pdfReview=held-review");
    const fetchMock = vi.fn(async (input: RequestInfo | URL) =>
      input === "/api/auth/session"
        ? Response.json({ status: "authenticated", subject: "other-account" })
        : Response.json({}, { status: 403 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<App />);

    expect(await screen.findByRole("alert")).toHaveTextContent("World selection unavailable");
    expect(screen.queryByLabelText("Choose or drop a PDF")).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([path]) => String(path).includes("build-pdf-sources"))).toBe(false);
  });

  it("lets signed-in writers open a fresh Build draft before choosing a World", async () => {
    vi.stubEnv("PROD", true);
    window.history.replaceState({}, "", "/build");
    const fetchMock = managedServerFetch({ authStatus: "authenticated" });
    vi.stubGlobal("fetch", fetchMock);
    render(<App />);
    const editor = await screen.findByTestId("build-starter-editor");
    expect(editor).toBeEnabled();
    expect(editor).toHaveValue("");
    expect(screen.getByRole("button", { name: "Save page" })).toBeDisabled();
    await userEvent.setup().type(editor, "A first clue.");
    await userEvent.setup().click(screen.getByRole("button", { name: "Save page", exact: true }));
    expect(await screen.findByRole("option", { name: "World A" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "World B" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Choose World" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([url, options]) =>
      String(url).startsWith("/api/live/workspace-documents") && options?.method === "POST"
    )).toBe(false);
  });

  it.each([
    ["/plan", "Prepare an opening scene"], ["/play", "Start at the table"],
    ["/ingest", "Start with your notes"], ["/combat", "Prepare an encounter"],
    ["/statblock", "Open a World"],
  ])(
    "requires an admitted World before mounting %s",
    async (path, heading) => {
      window.history.replaceState({}, "", path);
      const fetchMock = managedServerFetch({ authStatus: "authenticated" });
      vi.stubGlobal("fetch", fetchMock);
      render(<App />);

      expect(await screen.findByRole("heading", { name: heading })).toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Choose World" })).not.toBeInTheDocument();
      expect(screen.getAllByTestId("world-selector")).toHaveLength(1);
      expect(within(screen.getByRole("navigation", { name: "Command board navigation" })).getByRole("button", { name: "Open document" })).toBeVisible();
      expect(fetchMock.mock.calls.map(([url]) => String(url))).toEqual(["/api/auth/session"]);
      const main = within(screen.getByRole("main"));
      const user = userEvent.setup();
      const load = main.getByRole("button", { name: "Load World" });
      await user.click(load);
      await main.findByRole("button", { name: "World A", exact: true });
      await user.keyboard("{Escape}");
      expect(load).toHaveFocus();
      expect(main.queryByRole("button", { name: "World A" })).not.toBeInTheDocument();
      expect(fetchMock.mock.calls.map(([url]) => String(url))).toEqual(["/api/auth/session", "/api/live/world-containers"]);
    },
  );

  it.each([
    ["/build", "Start with a page"], ["/plan", "Prepare an opening scene"], ["/play", "Start at the table"],
    ["/graph", "Start with a connection"], ["/ingest", "Start with your notes"], ["/combat", "Prepare an encounter"],
  ])("shows an intentional signed-out start on %s without loading private data", async (path, heading) => {
    vi.stubEnv("PROD", true);
    vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "0");
    vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "0");
    const fetchMock = vi.fn(async () => response(401, { status: "signed_out" }));
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", path);
    render(<App />);

    expect(await screen.findByRole("heading", { name: heading })).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("link", { name: "Skip to content" }));
    expect(screen.getByRole("main")).toHaveFocus();
    expect(fetchMock.mock.calls).toEqual([["/api/auth/session", expect.any(Object)]]);
  });

  it("inspects a hosted canvas point at the exact loaded pin and opens exact evidence on demand", async () => {
    const dom = (globalThis as unknown as { jsdom: { reconfigure: (options: { url: string }) => void } }).jsdom;
    const originalUrl = window.location.href;
    dom.reconfigure({ url: "https://buddy.example/graph?world=world-a" });
    const envelope = managedGraphEnvelope("world-a", "Aster");
    const pin = { managed_world_id: "world-a", native_world_id: "native-world-a", binding_version: 1,
      revision_id: "revision-world-a", scope_mode: "world", campaign_id: null };
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/auth/session") return Response.json({ status: "authenticated", subject: "hosted-owner" });
      if (path === "/api/live/world-containers/lookup?managed_world_id=world-a") {
        return Response.json(managedWorldRecord("world-a", "Owned World"));
      }
      if (path === "/api/live/native-graph-explorer/graph") return Response.json(envelope);
      if (path === "/api/live/native-graph-inspection/read") {
        const request = JSON.parse(String(init?.body));
        if (request.selection.kind === "source") {
          expect(request).toEqual({ scope: pin, selection: {
            kind: "source", assertion_id: "assertion:description", evidence_ref_id: "evidence:source",
          } });
          return Response.json({ schema: "dmb_native_graph_source_v1", scope: pin, source: { text: "Exact observatory excerpt" } });
        }
        expect(request).toEqual({ scope: pin, selection: { kind: "entity", entity_id: "entity:world-a", include_tagged_documents: true, include_depictions: true } });
        return Response.json({ schema: "dmb_native_graph_entity_v1", scope: pin, entity: {
          found: true,
          assertions: [{ assertion_id: "assertion:description", subject_entity_id: "entity:world-a", predicate: "custom:description",
            value: { kind: "literal", value: "Keeps the observatory charts." }, metadata: {
              scope: [], visibility: { kind: "public" }, epistemic_basis: "reported", claim_mode: "dungeonbuddy.claim:belief",
              standing: "provisional", evidence_ref_ids: ["evidence:source"], temporal_scope: { kind: "unknown" }, domain_metadata: [],
            } }],
          evidence: [{ evidence_ref_id: "evidence:source", evidence_role: "support" }],
          completeness: { status: "complete", reason: null },
        } });
      }
      throw new Error(`Unexpected hosted request: ${path}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    const mounted = render(<App />, { reactStrictMode: true });
    try {
      const point = await screen.findByRole("button", { name: "Aster, person" });
      expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/live/native-graph-inspection/read")).toBe(false);
      await user.click(point);
      expect(await screen.findByText("custom:description: Keeps the observatory charts.")).toBeInTheDocument();
      expect(screen.getByRole("heading", { name: "Aster" })).toBeInTheDocument();
      expect(screen.getByText(/Record status: belief · reported/)).toBeInTheDocument();
      expect(screen.getByText("Linked statblocks are unavailable for this connection.")).toBeInTheDocument();
      await user.click(screen.getByText("Other recorded information (1)"));
      await user.click(screen.getByText("Evidence and qualifications"));
      await user.click(screen.getByText("Exact record"));
      expect(screen.getByText(/"temporal_scope"/)).toHaveTextContent("unknown");
      expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/live/native-graph-inspection/read")).toHaveLength(1);
      await user.click(screen.getByRole("button", { name: "Read supporting source" }));
      expect(await screen.findByText("Exact observatory excerpt")).toBeInTheDocument();
      expect(screen.queryByRole("region", { name: "Linked statblocks" })).not.toBeInTheDocument();
      expect(screen.queryByRole("alert")).not.toBeInTheDocument();
      await user.click(screen.getByRole("button", { name: "Focus", exact: true }));
      await user.click(screen.getByRole("button", { name: "Close details" }));
      expect(screen.queryByText("custom:description: Keeps the observatory charts.")).not.toBeInTheDocument();
      const reads = fetchMock.mock.calls.filter(([path]) => String(path) === "/api/live/native-graph-inspection/read");
      expect(reads).toHaveLength(2);
      expect(reads[0][1]).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
      expect(new Headers(reads[0][1]?.headers).has("Authorization")).toBe(false);
      expect(new Headers(reads[0][1]?.headers).has("X-DMB-Graph-CSRF")).toBe(false);
      expect(fetchMock.mock.calls.every(([path]) => ["/api/auth/session", "/api/live/world-containers/lookup?managed_world_id=world-a",
        "/api/live/native-graph-explorer/graph", "/api/live/native-graph-inspection/read"].includes(String(path)))).toBe(true);
    } finally {
      mounted.unmount();
      dom.reconfigure({ url: originalUrl });
    }
  });

  it("revalidates the retained projection after Home and drops its validator on account change", async () => {
    let subject = "owner-a";
    const validator = "a".repeat(64);
    const seen: Array<string | null> = [];
    const backend = managedServerFetch({ authStatus: "authenticated" });
    vi.stubGlobal("fetch", (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/auth/session") return Promise.resolve(Response.json({ status: "authenticated", subject }));
      if (path === "/api/live/native-graph-explorer/graph") {
        const offered = new Headers(init?.headers).get("X-Buddy-Graph-Projection");
        seen.push(offered);
        const headers = { "X-Buddy-Graph-Projection": validator };
        return Promise.resolve(offered === validator
          ? new Response(null, { status: 204, headers })
          : Response.json(managedGraphEnvelope("world-a", subject === "owner-a" ? "Aster" : "Bramble"), { headers }));
      }
      return backend(input, init);
    });
    window.history.replaceState({}, "", "/graph?world=world-a");
    const user = userEvent.setup();
    render(<App />);
    expect(await screen.findByRole("button", { name: "Aster, person" })).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: "Home", exact: true }));
    await screen.findByRole("heading", { name: "Welcome back" });
    await user.click(screen.getByRole("link", { name: "Graph", exact: true }));
    expect(await screen.findByRole("button", { name: "Aster, person" })).toBeInTheDocument();
    expect(seen).toEqual(["1", validator]);
    subject = "owner-b";
    fireEvent(window, new Event("focus"));
    expect(await screen.findByRole("button", { name: "Bramble, person" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Aster, person" })).not.toBeInTheDocument();
    expect(seen).toEqual(["1", validator, "1"]);
  });

  it("rechecks World selection on account switch and isolates graph responses even for the same World ID", async () => {
    let subject = "owner-a";
    const backend = managedServerFetch();
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/auth/session") return Response.json({ status: "authenticated", subject });
      if (path === "/api/live/world-containers/lookup?managed_world_id=world-a"
        && new Headers(init?.headers).get("X-Buddy-World-Entry") === "1") {
        return hostedWorldEntry("world-a", "World A", subject);
      }
      if (path === "/api/live/native-graph-explorer/graph") {
        return Response.json(managedGraphEnvelope("world-a", subject === "owner-a" ? "Aster" : "Bramble"));
      }
      return backend(input, init);
    });
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", "/graph?world=world-a");
    render(<App />);
    await screen.findByRole("button", { name: "Aster, person" });
    subject = "owner-b";
    fireEvent(window, new Event("focus"));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Aster, person" })).not.toBeInTheDocument());
    await screen.findByRole("button", { name: "Bramble, person" });
    expect(screen.queryByRole("button", { name: "Aster, person" })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/live/world-containers/lookup?managed_world_id=world-a")).toHaveLength(2);
    subject = "owner-a";
    fireEvent(window, new Event("focus"));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Bramble, person" })).not.toBeInTheDocument());
    await screen.findByRole("button", { name: "Aster, person" });
  });

  it.each(["signed_out", "unavailable"] as const)("removes the selected graph on %s and discards its pending response", async nextStatus => {
    let status = "authenticated";
    let resolveRead!: (response: Response) => void;
    const oldResponse = new Promise<Response>(resolve => { resolveRead = resolve; });
    const backend = managedServerFetch({ graphRead: (_worldId, readNumber) => readNumber === 1
      ? Response.json(managedGraphEnvelope("world-a", "Aster")) : oldResponse });
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === "/api/auth/session") return Response.json(
        status === "authenticated" ? { status, subject: "owner-a" } : { status },
        { status: status === "signed_out" ? 401 : status === "unavailable" ? 503 : 200 });
      return backend(input, init);
    });
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", "/graph?world=world-a");
    render(<App />);
    await screen.findByRole("button", { name: "Aster, person" });
    await userEvent.click(await graphMenuAction("Refresh"));
    await waitFor(() => expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/live/native-graph-explorer/graph")).toHaveLength(2));
    status = nextStatus;
    fireEvent(window, new Event("focus"));
    await screen.findByRole("heading", { name: nextStatus === "signed_out" ? "Sign in to DungeonMind" : "Sign-in status is unavailable" });
    expect(screen.queryByRole("button", { name: "Aster, person" })).not.toBeInTheDocument();
    await act(async () => resolveRead(Response.json(managedGraphEnvelope("world-a", "Old private graph"))));
    expect(screen.queryByRole("button", { name: "Old private graph, person" })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([path]) => String(path).startsWith("/api/live/index-graph/"))).toBe(false);
  });

  it("does not select a late old-owner World list after a new login", async () => {
    let subject = "owner-a";
    let resolveOld!: (response: Response) => void;
    const oldList = new Promise<Response>(resolve => { resolveOld = resolve; });
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input) === "/api/auth/session") return Response.json({ status: "authenticated", subject });
      if (String(input) === "/api/live/world-containers/lookup?managed_world_id=world-a") return subject === "owner-a" ? oldList
        : Response.json({}, { status: 403 });
      return Response.json({}, { status: 403 });
    });
    vi.stubGlobal("fetch", fetchMock);
    window.history.replaceState({}, "", "/graph?world=world-a");
    render(<App />);
    await screen.findByText("Verifying World selection…");
    await waitFor(() => expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/live/world-containers/lookup?managed_world_id=world-a")).toHaveLength(1));
    subject = "owner-b";
    fireEvent(window, new Event("focus"));
    await screen.findByText("World selection unavailable");
    await act(async () => resolveOld(Response.json(managedWorldRecord("world-a", "Owner A secret world"))));
    expect(screen.queryByText("Owner A secret world")).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/live/native-graph-explorer/graph")).toBe(false);
  });

  it.each(["/graph?world=hosted-world", "/graph?auth_error=cancelled", "/graph#section", "/unknown-path"]) (
    "does not expose a guest surface for %s",
    async (pathname) => {
      window.history.replaceState({}, "", pathname);
      const fetchMock = vi.fn(async () => response(401, { status: "signed_out" }));
      vi.stubGlobal("fetch", fetchMock);
      render(<App />);
      expect(await screen.findByRole("link", { name: "Sign in with DungeonMind" })).toBeInTheDocument();
      expect(screen.queryByLabelText("Buddy Surface")).not.toBeInTheDocument();
      expect(fetchMock).toHaveBeenCalledTimes(1);
      expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/auth/session");
    },
  );
});

it("snapshots early resource timing and resets at a surface or World transition", () => {
  const initialUrl = location.href;
  const entries = [{
    name: `${location.origin}/api/live/workspace-documents/private-draft?world=private-world`,
    initiatorType: "fetch", startTime: 10, responseEnd: 25, transferSize: 942, encodedBodySize: 642,
  }] as PerformanceResourceTiming[];
  const now = vi.spyOn(performance, "now").mockReturnValue(40);
  const resource = vi.spyOn(performance, "getEntriesByType").mockImplementation(type => type === "resource" ? entries : []);
  const report = vi.spyOn(console, "info").mockImplementation(() => undefined);
  window.history.replaceState({}, "", "/build?surfaceTiming=1");
  const uninstall = installSurfaceResourceTiming();
  const snapshot = () => document.dispatchEvent(new KeyboardEvent("keydown", { altKey: true, shiftKey: true, code: "KeyY" }));
  try {
    snapshot();
    const [, first] = report.mock.calls[0];
    expect(JSON.parse(first as string)).toMatchObject({
      route: "build", observedMs: 40,
      resources: [{ label: "api/workspace-documents", startMs: 10, endMs: 25, transferBytes: 942, bodyBytes: 642 }],
    });
    expect(first).not.toContain("private");
    now.mockReturnValue(55);
    window.history.replaceState({}, "", "/build?world=private-world&surfaceTiming=1");
    window.dispatchEvent(new Event(SELECTED_WORLD_LOCATION_CHANGED_EVENT));
    window.dispatchEvent(new PopStateEvent("popstate"));
    snapshot();
    expect(JSON.parse(report.mock.calls[1][1] as string)).toMatchObject({
      route: "build", observedMs: 55, resources: [expect.objectContaining({ transferBytes: 942 })],
    });
    now.mockReturnValue(80);
    window.history.pushState({}, "", "/build?world=other-world");
    window.dispatchEvent(new PopStateEvent("popstate"));
    now.mockReturnValue(120);
    snapshot();
    expect(JSON.parse(report.mock.calls[2][1] as string)).toMatchObject({ route: "build", observedMs: 40, resources: [] });
  } finally {
    uninstall();
    window.history.replaceState({}, "", initialUrl);
    now.mockRestore();
    resource.mockRestore();
    report.mockRestore();
  }
});
