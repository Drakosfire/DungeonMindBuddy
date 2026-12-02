// @vitest-environment jsdom
import { useEffect, useState } from "react";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ManagedWorldGraph, WarmWorldGraphProvider } from "./appEntryShared";

const { readGraph } = vi.hoisted(() => ({ readGraph: vi.fn() }));
vi.mock("./nativeGraphDemo/managedNativeGraphApi", () => ({
  createManagedNativeGraphApi: () => ({ api: { readGraph }, invalidate: vi.fn() }),
}));
vi.mock("./auth/HostedAuthGate", () => ({ useHostedAuthStatus: () => ({ status: "authenticated" }) }));
vi.mock("./ui/deferredComponent", () => ({ deferredComponent: () => ({ api, readOnly }: { api: { readInitialGraph: () => Promise<string> }; readOnly?: boolean }) => {
  const [state, setState] = useState("loading");
  useEffect(() => { void api.readInitialGraph().then(setState, () => setState("failed")); }, [api]);
  return <div data-testid="graph-readonly" data-readonly={String(Boolean(readOnly))}>{state}</div>;
} }));

afterEach(() => { cleanup(); vi.resetAllMocks(); });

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
