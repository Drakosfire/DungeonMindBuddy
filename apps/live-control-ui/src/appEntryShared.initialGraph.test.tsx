// @vitest-environment jsdom
import { useEffect, useState } from "react";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ManagedWorldGraph } from "./appEntryShared";
import { WarmWorldGraphProvider } from "./WarmWorldGraphProvider";

const { readGraph } = vi.hoisted(() => ({ readGraph: vi.fn() }));
const timing = vi.hoisted(() => ({ defer: false }));
vi.mock("./nativeGraphDemo/graphStartupTiming", () => ({
  get deferGraphWarmupForTiming() { return timing.defer; },
}));
vi.mock("./nativeGraphDemo/managedNativeGraphApi", () => ({
  createManagedNativeGraphApi: () => ({ api: { readGraph }, invalidate: vi.fn() }),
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
