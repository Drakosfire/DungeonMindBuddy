// @vitest-environment jsdom
import { useContext, useEffect, useState } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ManagedWorldGraph, WarmWorldGraph } from "./appEntryShared";
import { WarmWorldGraphProvider } from "./WarmWorldGraphProvider";

const { readGraph, readOperation } = vi.hoisted(() => ({ readGraph: vi.fn(), readOperation: vi.fn() }));
const timing = vi.hoisted(() => ({ defer: false }));
vi.mock("./nativeGraphDemo/graphStartupTiming", () => ({
  get deferGraphWarmupForTiming() { return timing.defer; },
}));
vi.mock("./nativeGraphDemo/managedNativeGraphApi", () => ({
  createManagedNativeGraphApi: () => ({ api: { readGraph, readOperation }, invalidate: vi.fn() }),
}));
vi.mock("./auth/HostedAuthGate", () => ({ useHostedAuthStatus: () => ({ status: "authenticated" }) }));
vi.mock("./ui/deferredComponent", () => ({ deferredComponent: () => ({ api, readOnly }: { api: { readInitialGraph: () => Promise<string> }; readOnly?: boolean }) => {
  const [state, setState] = useState("loading");
  useEffect(() => { void api.readInitialGraph().then(setState, () => setState("failed")); }, [api]);
  return <div data-testid="graph-readonly" data-readonly={String(Boolean(readOnly))}>{state}</div>;
} }));

afterEach(() => { cleanup(); vi.resetAllMocks(); timing.defer = false; });

it("defers the measured projection until Graph opens when the comparison is enabled", async () => {
  timing.defer = true;
  readGraph.mockResolvedValue("requested graph");
  const view = render(<WarmWorldGraphProvider worldId="world"><span>Build</span></WarmWorldGraphProvider>);
  expect(readGraph).not.toHaveBeenCalled();
  view.rerender(<WarmWorldGraphProvider worldId="world"><ManagedWorldGraph worldTitle="World" stateScopeId="world" openBuildHref="/build" /></WarmWorldGraphProvider>);
  expect(await screen.findByText("requested graph")).toBeInTheDocument();
  expect(readGraph).toHaveBeenCalledTimes(1);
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
  const view = render(<WarmWorldGraphProvider worldId="new-world"><span>Opening</span></WarmWorldGraphProvider>);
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
  const workspace = (show: boolean) => <WarmWorldGraphProvider worldId="world">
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
  readGraph.mockResolvedValueOnce("before save").mockResolvedValueOnce("with relationship").mockResolvedValueOnce("after withdrawal");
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
  readGraph.mockResolvedValueOnce("before").mockResolvedValueOnce("after");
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
