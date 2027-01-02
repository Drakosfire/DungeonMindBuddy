// @vitest-environment jsdom
import { Suspense, use, useContext, useEffect, useState } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ManagedWorldGraph, WarmWorldGraph } from "./appEntryShared";
import { WorldWorkspaceLayout } from "./LocalWorkspace";
import { WarmWorldGraphProvider } from "./WarmWorldGraphProvider";
import { useSelectedWorld } from "./selectedWorld/SelectedWorldContext";
import { NativeGraphDemoApiError } from "./nativeGraphDemo/nativeGraphDemoApi";

const { readGraph, readOperation, confirmChange, readChange, readCreateContext, readSessions, inspectCurrentNode } = vi.hoisted(() => ({
  readGraph: vi.fn(), readOperation: vi.fn(), confirmChange: vi.fn(), readChange: vi.fn(), readCreateContext: vi.fn(),
  readSessions: vi.fn(), inspectCurrentNode: vi.fn(),
}));
vi.mock("./nativeGraphDemo/managedNativeGraphApi", () => ({
  createManagedNativeGraphApi: () => ({
    api: { readGraph, readOperation, confirmChange, readChange, readCreateContext, readSessions, inspectCurrentNode },
    invalidate: vi.fn(),
  }),
}));
vi.mock("./auth/HostedAuthGate", () => ({ useHostedAuthStatus: () => ({ status: "authenticated", subject: "owner" }) }));
vi.mock("./selectedWorld/SelectedWorldContext", async original => ({
  ...await original<typeof import("./selectedWorld/SelectedWorldContext")>(),
  useSelectedWorld: vi.fn(() => ({ kind: "managed", worldId: "world", name: "World", graphStatus: "active" })),
}));
vi.mock("./ui/deferredComponent", async original => {
  const real = await original<typeof import("./ui/deferredComponent")>();
  return { deferredComponent: (...args: Parameters<typeof real.deferredComponent>) => {
    if (args[1] === "Connections" || args[1] === "Sessions") return real.deferredComponent(...args);
    return ({ api, readOnly }: { api: { readInitialGraph: () => Promise<string> }; readOnly?: boolean }) => {
      const [state, setState] = useState("loading");
      useEffect(() => { void api.readInitialGraph().then(setState, () => setState("failed")); }, [api]);
      return <div data-testid="graph-readonly" data-readonly={String(Boolean(readOnly))}>{state}</div>;
    };
  } };
});

afterEach(() => { cleanup(); vi.resetAllMocks(); });

const checkedScope = {
  managed_world_id: "world", native_world_id: "native", binding_version: 1,
  revision_id: "rev:one", scope_mode: "world", campaign_id: null,
} as const;

function directEntry(view: "connections" | "sessions") {
  window.history.replaceState({}, "", "/graph?world=world&view=" + view);
  readSessions.mockResolvedValue({
    scope: checkedScope,
    labels: new Map([["claim-one", "Indigo guards the bridge"], ["role-one", "Indigo"]]),
    paths: {
      claims: [{
        id: "claim-one", kind: "event", standing: "observed", modality: "completed",
        uncertainty: null, category: null, predicate: "guards", session: 1,
        roles: [["role-one", "actor", 0]],
      }],
      groups: [], related: [], narrative: { sessions: [], unplaced: 1 },
    },
  });
  return render(<WorldWorkspaceLayout route="graph" pageAdmitted>
    <ManagedWorldGraph worldId="world" worldTitle="World" stateScopeId="world" openBuildHref="/build" />
  </WorldWorkspaceLayout>);
}

it("opens checked Connections from a single owner request and keeps evidence on the current pin", async () => {
  const previousUrl = window.location.href;
  const show = Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype, "showModal");
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", { configurable: true, value() { this.open = true; } });
  inspectCurrentNode.mockResolvedValue({ scope: { ...checkedScope, revision_id: "rev:withdrawn" } });
  try {
    directEntry("connections");
    const search = await screen.findByRole("searchbox", { name: "Find connections" });
    expect(screen.getByText("1 of 1 statements")).toBeInTheDocument();
    fireEvent.change(search, { target: { value: "missing" } });
    expect(screen.getByText("0 of 1 statements")).toBeInTheDocument();
    fireEvent.change(search, { target: { value: "Indigo" } });
    expect(screen.getByText("1 of 1 statements")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Directory" }));
    expect(screen.getByRole("button", { name: "Directory", pressed: true })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Chronology" }));
    expect(screen.getByRole("button", { name: "Chronology", pressed: true })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Connections", exact: true }));
    fireEvent.click(screen.getByRole("button", { name: "Inspect claim ↗" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Evidence unavailable for this version");
    expect(inspectCurrentNode).toHaveBeenCalledWith("claim-one", expect.any(AbortSignal));
    expect(readSessions).toHaveBeenCalledTimes(1);
    expect(readGraph).not.toHaveBeenCalled();
  } finally {
    if (show) Object.defineProperty(HTMLDialogElement.prototype, "showModal", show);
    else Reflect.deleteProperty(HTMLDialogElement.prototype, "showModal");
    window.history.replaceState({}, "", previousUrl);
  }
});

it("keeps direct Sessions on the owner read without loading the canvas", async () => {
  const previousUrl = window.location.href;
  try {
    directEntry("sessions");
    expect(await screen.findByRole("heading", { name: "Sessions · World" })).toBeInTheDocument();
    await waitFor(() => expect(readSessions).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("searchbox", { name: "Find connections" })).not.toBeInTheDocument();
    expect(readGraph).not.toHaveBeenCalled();
  } finally {
    window.history.replaceState({}, "", previousUrl);
  }
});

it.each(["build", "plan", "play"] as const)("stays idle on %s entry until Graph opens", async route => {
  readGraph.mockResolvedValue("requested graph");
  const view = render(<WorldWorkspaceLayout route={route} pageAdmitted><span>{route}</span></WorldWorkspaceLayout>);
  expect(readGraph).not.toHaveBeenCalled();
  view.rerender(
    <WorldWorkspaceLayout route="graph" pageAdmitted>
      <ManagedWorldGraph worldTitle="World" stateScopeId="world" openBuildHref="/build" />
    </WorldWorkspaceLayout>,
  );
  expect(await screen.findByText("requested graph")).toBeInTheDocument();
  expect(readGraph).toHaveBeenCalledTimes(1);
});

it("starts one read after Graph admission while its renderer is still loading", async () => {
  readGraph.mockResolvedValue("requested graph");
  let loadRenderer!: () => void;
  const rendererReady = new Promise<void>(resolve => { loadRenderer = resolve; });
  function GraphRenderer() {
    use(rendererReady);
    return <ManagedWorldGraph worldTitle="World" stateScopeId="world" openBuildHref="/build" />;
  }

  const entry = (pageAdmitted: boolean) => (
    <WorldWorkspaceLayout route="graph" pageAdmitted={pageAdmitted}>
      {pageAdmitted ? <Suspense fallback={<span>Loading renderer</span>}><GraphRenderer /></Suspense> : null}
    </WorldWorkspaceLayout>
  );
  const view = render(entry(false), { reactStrictMode: true });
  expect(readGraph).not.toHaveBeenCalled();
  await act(async () => { view.rerender(entry(true)); });

  expect(screen.getByText("Loading renderer")).toBeInTheDocument();
  await waitFor(() => expect(readGraph).toHaveBeenCalledTimes(1));
  await act(async () => { loadRenderer(); });
  expect(await screen.findByText("requested graph")).toBeInTheDocument();
  expect(readGraph).toHaveBeenCalledTimes(1);
});

it.each([
  "world=world&view=connections&node=node-one",
  "world=world&view=connections&edge=edge-one",
  "world=another&view=connections",
])("prefetches the canvas for a Connections URL that falls back to Graph (%s)", async (query) => {
  const previousUrl = window.location.href;
  window.history.replaceState({}, "", "/graph?" + query);
  readGraph.mockResolvedValue("requested graph");
  try {
    const view = render(<WorldWorkspaceLayout route="graph" pageAdmitted><span>Opening Graph</span></WorldWorkspaceLayout>);
    await waitFor(() => expect(readGraph).toHaveBeenCalledTimes(1));
    view.rerender(<WorldWorkspaceLayout route="graph" pageAdmitted>
      <ManagedWorldGraph worldId="world" worldTitle="World" stateScopeId="world" openBuildHref="/build" />
    </WorldWorkspaceLayout>);
    expect(await screen.findByText("requested graph")).toBeInTheDocument();
    expect(readGraph).toHaveBeenCalledTimes(1);
    expect(readSessions).not.toHaveBeenCalled();
  } finally {
    window.history.replaceState({}, "", previousUrl);
  }
});

it("leaves a provisioning World to the Graph initializer", () => {
  vi.mocked(useSelectedWorld).mockReturnValue({
    kind: "managed", worldId: "world", name: "World", documentId: null, graphStatus: "provisioning",
  });
  render(<WorldWorkspaceLayout route="graph" pageAdmitted><span>Opening Graph</span></WorldWorkspaceLayout>);
  expect(readGraph).not.toHaveBeenCalled();
});

it("cancels the early projection when the selected World changes", async () => {
  let finishPrevious!: (value: string) => void;
  readGraph.mockImplementationOnce(() => new Promise(resolve => { finishPrevious = resolve; }))
    .mockResolvedValueOnce("other graph");
  const view = render(<WorldWorkspaceLayout route="graph" pageAdmitted><span>Loading renderer</span></WorldWorkspaceLayout>);
  await waitFor(() => expect(readGraph).toHaveBeenCalledTimes(1));
  const previousSignal: AbortSignal = readGraph.mock.calls[0]![0];

  vi.mocked(useSelectedWorld).mockReturnValue({
    kind: "managed", worldId: "other", name: "Other World", documentId: null, graphStatus: "active",
  });
  view.rerender(
    <WorldWorkspaceLayout route="graph" pageAdmitted>
      <ManagedWorldGraph worldTitle="Other World" stateScopeId="other" openBuildHref="/build" />
    </WorldWorkspaceLayout>,
  );
  expect(previousSignal.aborted).toBe(true);
  expect(await screen.findByText("other graph")).toBeInTheDocument();
  await act(async () => { finishPrevious("previous graph"); });
  expect(screen.queryByText("previous graph")).not.toBeInTheDocument();
  expect(readGraph).toHaveBeenCalledTimes(2);
});

it("stays idle in Combat and shares the first read across Graph visits", async () => {
  readGraph.mockResolvedValue("requested graph");
  const graph = <ManagedWorldGraph worldTitle="World" stateScopeId="world" openBuildHref="/build" />;
  const view = render(<WarmWorldGraphProvider worldId="world" warmOnEntry={false}><span>Combat</span></WarmWorldGraphProvider>);
  expect(readGraph).not.toHaveBeenCalled();
  view.rerender(<WarmWorldGraphProvider worldId="world">{graph}</WarmWorldGraphProvider>);
  expect(await screen.findByText("requested graph")).toBeInTheDocument();
  expect(readGraph).toHaveBeenCalledTimes(1);
  view.rerender(<WarmWorldGraphProvider worldId="world" warmOnEntry={false}><span>Combat</span></WarmWorldGraphProvider>);
  view.rerender(<WarmWorldGraphProvider worldId="world">{graph}</WarmWorldGraphProvider>);
  expect(await screen.findByText("requested graph")).toBeInTheDocument();
  expect(readGraph).toHaveBeenCalledTimes(1);
});

it("reads the activated Graph without reusing a delayed pre-activation failure", async () => {
  let rejectOld!: (reason: Error) => void;
  readGraph.mockImplementationOnce(() => new Promise((_resolve, reject) => { rejectOld = reject; }))
    .mockResolvedValueOnce("fresh graph");
  const view = render(<WarmWorldGraphProvider worldId="new-world" warmOnEntry><span>Opening</span></WarmWorldGraphProvider>);
  await waitFor(() => expect(readGraph).toHaveBeenCalledTimes(1));
  view.rerender(<WarmWorldGraphProvider worldId="new-world"><ManagedWorldGraph worldTitle="World" stateScopeId="world" openBuildHref="/build" freshInitialRead /></WarmWorldGraphProvider>);
  expect(await screen.findByText("fresh graph")).toBeTruthy();
  expect(screen.getByTestId("graph-readonly").getAttribute("data-readonly")).toBe("false");
  rejectOld(new Error("not active yet"));
  await waitFor(() => expect(screen.getByText("fresh graph")).toBeTruthy());
  expect(screen.queryByText("failed")).toBeNull();
  expect(readGraph).toHaveBeenCalledTimes(2);
});

it("discards an old warm read for a chat write and Undo only once in its own World", async () => {
  const { observeGraphReceipt } = await import("./graphReceipt");
  let late!: (value: string) => void;
  readGraph.mockImplementationOnce(() => new Promise(resolve => { late = resolve; }))
    .mockResolvedValueOnce("committed").mockResolvedValueOnce("withdrawn");
  const graph = <ManagedWorldGraph worldTitle="World" stateScopeId="world" openBuildHref="/build" />;
  const workspace = (show: boolean) => <WarmWorldGraphProvider worldId="world" warmOnEntry>
    {show ? graph : <span>Build</span>}
  </WarmWorldGraphProvider>;
  const view = render(workspace(false));
  await waitFor(() => expect(readGraph).toHaveBeenCalledTimes(1));
  act(() => observeGraphReceipt("world", "turn", false));
  late("stale");
  view.rerender(workspace(true));
  expect(await screen.findByText("committed")).toBeTruthy();
  view.rerender(workspace(false));
  observeGraphReceipt("other", "turn", true);
  act(() => observeGraphReceipt("world", "turn", false));
  view.rerender(workspace(true));
  expect(await screen.findByText("committed")).toBeTruthy();
  expect(readGraph).toHaveBeenCalledTimes(2);
  view.rerender(workspace(false));
  act(() => observeGraphReceipt("world", "turn", true));
  expect(readGraph).toHaveBeenCalledTimes(2);
  view.rerender(workspace(true));
  expect(await screen.findByText("withdrawn")).toBeTruthy();
  expect(readGraph).toHaveBeenCalledTimes(3);
});

it("drops the cached relationship when the actual Undo settles after leaving the chat", async () => {
  const { SavedAction } = await import("./agentInteraction/SavedAction");
  const library = await import("./api/conversationLibraryApi");
  let finish!: () => void;
  const undo = vi.spyOn(library, "undoSavedAction").mockImplementation(() =>
    new Promise(resolve => { finish = () => resolve({operation_id:"turn", receipt:"1"}); }));
  readGraph.mockResolvedValueOnce("with relationship").mockResolvedValueOnce("after withdrawal");
  const view = render(<WarmWorldGraphProvider worldId="world"><span>Build</span></WarmWorldGraphProvider>);
  const chat = render(<SavedAction world="world" conversation="c" turn="turn" summary="Saved"
    graph={{node_id:"node", assertion_id:"edge", change:{before:null, after:"A → guides → B"}}} />);
  const graph = <ManagedWorldGraph worldTitle="World" stateScopeId="world" openBuildHref="/build" />;
  view.rerender(<WarmWorldGraphProvider worldId="world">{graph}</WarmWorldGraphProvider>);
  expect(await screen.findByText("with relationship")).toBeTruthy();
  view.rerender(<WarmWorldGraphProvider worldId="world"><span>Build</span></WarmWorldGraphProvider>);
  fireEvent.click(screen.getByRole("button", {name:"Undo"}));
  chat.unmount();
  view.rerender(<WarmWorldGraphProvider worldId="world">{graph}</WarmWorldGraphProvider>);
  expect(await screen.findByText("with relationship")).toBeTruthy();
  await act(async () => { finish(); await undo.mock.results[0]!.value; });
  expect(await screen.findByText("after withdrawal")).toBeTruthy();
  undo.mockRestore();
});

it("does not remember an operation snapshot started before a chat change", async () => {
  const { observeGraphReceipt } = await import("./graphReceipt");
  let finish!: () => void;
  readOperation.mockImplementationOnce(() => new Promise(resolve => {
    finish = () => resolve({status:"committed", graph:"stale operation"});
  }));
  readGraph.mockResolvedValueOnce("after");
  let pending!: Promise<unknown>;
  function Control() {
    const api = useContext(WarmWorldGraph);
    return api && <button onClick={() => { pending = api.readOperation("old"); }}>Check operation</button>;
  }
  const view = render(<WarmWorldGraphProvider worldId="world"><Control /></WarmWorldGraphProvider>);
  fireEvent.click(await screen.findByText("Check operation"));
  act(() => observeGraphReceipt("world", "turn", false));
  finish();
  await pending;
  view.rerender(<WarmWorldGraphProvider worldId="world">
    <ManagedWorldGraph worldTitle="World" stateScopeId="world" openBuildHref="/build" />
  </WarmWorldGraphProvider>);
  expect(await screen.findByText("after")).toBeTruthy();
});

const operation = {
  kind: "create_object", object_kind: "person", name: "Nara",
  expected_revision_id: "parent", operation_id: "one",
} as const;

function warmClient() {
  let current!: NonNullable<React.ContextType<typeof WarmWorldGraph>>;
  function Control() {
    const api = useContext(WarmWorldGraph);
    if (api) current = api;
    return null;
  }
  render(<WarmWorldGraphProvider worldId="world" warmOnEntry><Control /></WarmWorldGraphProvider>);
  return () => current;
}

it("keeps exact export out of the warm current-display slot", async () => {
  readGraph.mockResolvedValueOnce("warm current").mockResolvedValueOnce("exact export");
  const client = warmClient();
  await expect(client().readInitialGraph!()).resolves.toBe("warm current");
  await expect(client().readGraph(undefined, { exact: true })).resolves.toBe("exact export");
  expect(readGraph).toHaveBeenLastCalledWith(expect.any(AbortSignal), { exact: true });
  await expect(client().readInitialGraph!()).resolves.toBe("warm current");
  expect(readGraph).toHaveBeenCalledTimes(2);
});

it("keeps a queued export exact after an active change settles", async () => {
  readGraph.mockResolvedValueOnce("before change")
    .mockResolvedValueOnce("exact export").mockResolvedValueOnce("current after change");
  let release!: () => void;
  confirmChange.mockImplementationOnce(() => new Promise(resolve => {
    release = () => resolve({ status: "verified_change" });
  }));
  const client = warmClient();
  await expect(client().readInitialGraph!()).resolves.toBe("before change");
  const change = client().confirmChange!(operation);
  const exporting = client().readGraph(undefined, { exact: true });
  expect(readGraph).toHaveBeenCalledTimes(1);
  release();
  await change;
  await expect(exporting).resolves.toBe("exact export");
  expect(readGraph).toHaveBeenLastCalledWith(expect.any(AbortSignal), { exact: true });
  await expect(client().readInitialGraph!()).resolves.toBe("current after change");
});

it.each(["confirmChange", "readChange"] as const)("detaches the old canvas on %s without starting a full read", async method => {
  const send = method === "confirmChange" ? confirmChange : readChange;
  send.mockResolvedValueOnce({ status: "verified_change", operation_id: "one", change: null });
  let finish!: (graph: string) => void;
  readGraph.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })).mockResolvedValueOnce("current");
  const client = warmClient();
  await expect(client()[method]!(operation)).resolves.toMatchObject({ status: "verified_change" });
  finish("withdrawn");
  expect(readGraph).toHaveBeenCalledTimes(1);
  await expect(client().readInitialGraph!()).resolves.toBe("current");
  await expect(client().readInitialGraph!()).resolves.toBe("current");
  expect(readGraph).toHaveBeenCalledTimes(2);
  expect(send).toHaveBeenCalledExactlyOnceWith(operation);
});

it.each([401, 403])("requires a fresh canvas after Add context returns %i", async status => {
  let finishOldCanvas!: (graph: string) => void;
  readGraph.mockImplementationOnce(() => new Promise(resolve => { finishOldCanvas = resolve; }))
    .mockRejectedValueOnce(new NativeGraphDemoApiError("World access denied", "owned_world_access_required", status));
  readCreateContext.mockRejectedValueOnce(
    new NativeGraphDemoApiError("Add access denied", "owned_world_access_required", status),
  );
  const client = warmClient();
  await expect(client().readCreateContext!()).rejects.toThrow("Add access denied");
  await act(async () => finishOldCanvas("old authorized canvas"));

  // The same World provider survives a Graph → Build → Graph transition.
  await expect(client().readInitialGraph!()).rejects.toThrow("World access denied");
  expect(readGraph).toHaveBeenCalledTimes(2);
});

it("waits for an interrupted confirmation before a fresh read", async () => {
  let fail!: (error: Error) => void;
  confirmChange.mockImplementationOnce(() => new Promise((_, reject) => { fail = reject; }));
  readGraph.mockResolvedValueOnce("initial").mockResolvedValueOnce("after commit");
  const client = warmClient();
  const pending = client().confirmChange!(operation);
  const fresh = client().readGraph();
  expect(readGraph).toHaveBeenCalledTimes(1);
  fail(new Error("connection lost"));
  await expect(pending).rejects.toThrow("connection lost");
  await expect(fresh).resolves.toBe("after commit");
  await expect(client().readInitialGraph!()).resolves.toBe("after commit");
  expect(confirmChange).toHaveBeenCalledTimes(1);
});

it("reuses a legacy canvas only when recovery did not overlap Undo", async () => {
  const { observeGraphReceipt } = await import("./graphReceipt");
  let finish!: () => void;
  readChange.mockResolvedValueOnce({ status: "committed", graph: "saved" })
    .mockImplementationOnce(() => new Promise(resolve => {
      finish = () => resolve({ status: "committed", graph: "before Undo" });
    }));
  readGraph.mockResolvedValueOnce("initial").mockResolvedValueOnce("after Undo");
  const client = warmClient();
  await client().readChange!(operation);
  await expect(client().readInitialGraph!()).resolves.toBe("saved");
  const pending = client().readChange!(operation);
  act(() => observeGraphReceipt("world", "turn", true));
  finish();
  await pending;
  await expect(client().readInitialGraph!()).resolves.toBe("after Undo");
  expect(readGraph).toHaveBeenCalledTimes(2);
});

it.each([false, true])("opens Graph during confirmation without a stale read (fresh %s)", async freshInitialRead => {
  let finish!: () => void;
  let late!: (value: string) => void;
  confirmChange.mockImplementationOnce(() => new Promise(resolve => {
    finish = () => resolve({ status: "verified_change", operation_id: "one", change: null });
  }));
  readGraph.mockImplementationOnce(() => new Promise(resolve => { late = resolve; }))
    .mockResolvedValueOnce("after save");
  function Control() {
    const api = useContext(WarmWorldGraph);
    return api && <button onClick={() => void api.confirmChange!(operation)}>Save</button>;
  }
  const view = render(<WarmWorldGraphProvider worldId="world" warmOnEntry><Control /></WarmWorldGraphProvider>);
  fireEvent.click(await screen.findByText("Save"));
  view.rerender(<WarmWorldGraphProvider worldId="world">
    <ManagedWorldGraph freshInitialRead={freshInitialRead} worldTitle="World" stateScopeId="world" openBuildHref="/build" />
  </WarmWorldGraphProvider>);
  expect(screen.getByText("loading")).toBeTruthy();
  expect(readGraph).toHaveBeenCalledTimes(1);
  await act(async () => { finish(); });
  expect(await screen.findByText("after save")).toBeTruthy();
  await act(async () => { late("before save"); });
  expect(screen.getByText("after save")).toBeTruthy();
  expect(readGraph).toHaveBeenCalledTimes(2);
});
