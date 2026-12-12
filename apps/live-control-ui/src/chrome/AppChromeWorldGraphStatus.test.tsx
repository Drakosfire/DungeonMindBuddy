import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import { AgentInteractionProvider } from "../agentInteraction/AgentInteractionProvider";
import { AskPluginSlotProvider } from "../agentInteraction/AskPluginSlot";
import { SurfaceContextProvider } from "../surfaceInteraction/contextHost";
import { PeekRegionProvider } from "../surfaceInteraction/peekHost";
import { AppChrome } from "./AppChrome";
import { AppChromeWorldGraphStatus } from "./AppChromeWorldGraphStatus";
import { getNativeGraphObjects, postManagedWorldGraphProjection, postWorldGraphProjection } from "../api/liveApi";
import type { SelectedWorldState } from "../selectedWorld/SelectedWorldContext";

const selected = vi.hoisted(() => ({ world: { kind: "managed", worldId: "elderwyld", name: "Elderwyld", documentId: null } as SelectedWorldState }));
vi.mock("../selectedWorld/SelectedWorldContext", async () => ({ ...await vi.importActual("../selectedWorld/SelectedWorldContext"), useSelectedWorld: () => selected.world }));
vi.mock("../api/liveApi", async () => ({ ...await vi.importActual("../api/liveApi"), getNativeGraphObjects: vi.fn(), postManagedWorldGraphProjection: vi.fn(), postWorldGraphProjection: vi.fn() }));
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
  HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
});
beforeEach(() => {
  vi.clearAllMocks();
  selected.world = { kind: "managed", worldId: "elderwyld", name: "Elderwyld", documentId: null };
  vi.mocked(getNativeGraphObjects).mockResolvedValue({ schema: "dmb_native_graph_objects_v1", scope: { managed_world_id: "elderwyld", native_world_id: "native", binding_version: 3, revision_id: "published", scope_mode: "world", campaign_id: null },
    identity:{ space_id: "native", revision_id: "published" },objects:[{id:"e1",names:[]}],connections:0,completeness:{ status: "complete", reason: null } });
});
afterEach(() => { cleanup(); vi.clearAllMocks(); });

it.each(["graph", "plan", "build", "ingest"] as const)("offers the route-appropriate Graph control on %s without prefetch", route => {
  render(<AgentInteractionProvider><AskPluginSlotProvider><SurfaceContextProvider><PeekRegionProvider><AppChrome activeRoute={route}><main>page</main></AppChrome></PeekRegionProvider></SurfaceContextProvider></AskPluginSlotProvider></AgentInteractionProvider>);
  const launcher = route === "graph"
    ? screen.getByRole("button", { name: "Focus graph for Elderwyld" })
    : screen.getByRole("button", { name: "Browse graph for Elderwyld" });
  expect(launcher).toHaveTextContent(route === "graph" ? "Focus graph" : "Browse graph");
  expect(launcher).not.toHaveTextContent(/Ready|0 nodes/);
  if (route === "graph") {
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  }
  expect(getNativeGraphObjects).not.toHaveBeenCalled();
  expect(postManagedWorldGraphProjection).not.toHaveBeenCalled();
  expect(postWorldGraphProjection).not.toHaveBeenCalled();
});

it("names the graph naturally when the World name includes World", () => {
  selected.world = { kind: "managed", worldId: "sizzek", name: "Sizzek World", documentId: null };
  render(<AppChromeWorldGraphStatus />);
  expect(screen.getByRole("button", { name: "Browse graph for Sizzek World" })).toBeInTheDocument();
});

it("opens the existing native inspector directly from chrome", async () => {
  render(<AppChromeWorldGraphStatus />);
  fireEvent.click(screen.getByRole("button", { name: "Browse graph for Elderwyld" }));
  expect(await screen.findByText(/1 objects.*Complete for this view/)).toBeInTheDocument();
  expect(screen.getByRole("dialog", { name: "Graph for Elderwyld" })).toBeVisible();
  expect(getNativeGraphObjects).toHaveBeenCalledWith({ managed_world_id: "elderwyld", scope_mode: "world", campaign_id: null }, expect.any(AbortSignal));
  expect(screen.queryByRole("group", { name: "Graph material" })).not.toBeInTheDocument();
  expect(postManagedWorldGraphProjection).not.toHaveBeenCalled();
  expect(postWorldGraphProjection).not.toHaveBeenCalled();
});

it("explains an unavailable canvas and clears the notice once focus succeeds", () => {
  const view = render(<><AppChromeWorldGraphStatus activeRoute="graph" /></>);
  const action = screen.getByRole("button", { name: "Focus graph for Elderwyld" });
  fireEvent.click(action);
  expect(screen.getByRole("status")).toHaveTextContent("Couldn’t focus the canvas");
  view.rerender(<><AppChromeWorldGraphStatus activeRoute="graph" /><main id="loaded-native-graph-canvas" tabIndex={-1}>Loaded graph</main></>);
  fireEvent.click(screen.getByRole("button", { name: "Focus graph for Elderwyld" }));
  expect(document.getElementById("loaded-native-graph-canvas")).toHaveFocus();
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
});

it("clears unavailable-canvas feedback when switching Worlds", () => {
  const view = render(<AppChromeWorldGraphStatus activeRoute="graph" />);
  fireEvent.click(screen.getByRole("button", { name: "Focus graph for Elderwyld" }));
  expect(screen.getByRole("status")).toBeInTheDocument();
  selected.world = { kind: "managed", worldId: "other", name: "Other World", documentId: null };
  view.rerender(<AppChromeWorldGraphStatus activeRoute="graph" />);
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Focus graph for Other World" })).toBeInTheDocument();
});

it("targets the canvas on the Graph page without opening a separate graph dialog", () => {
  render(<><AppChromeWorldGraphStatus activeRoute="graph" /><main id="loaded-native-graph-canvas" tabIndex={-1}>Loaded graph</main></>);
  const target = screen.getByRole("button", { name: "Focus graph for Elderwyld" });
  const canvas = document.getElementById("loaded-native-graph-canvas");
  fireEvent.click(target);
  expect(canvas).toHaveFocus();
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(getNativeGraphObjects).not.toHaveBeenCalled();
  expect(postManagedWorldGraphProjection).not.toHaveBeenCalled();
  expect(postWorldGraphProjection).not.toHaveBeenCalled();
});

it("reports unavailable native authority without showing classic counts or falling back", async () => {
  vi.mocked(getNativeGraphObjects).mockRejectedValue(new Error("Native authority unavailable"));
  render(<AppChromeWorldGraphStatus />);
  fireEvent.click(screen.getByRole("button", { name: "Browse graph for Elderwyld" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Native authority unavailable");
  expect(screen.queryByText(/0 objects|0 nodes|Ready/)).not.toBeInTheDocument();
  expect(postManagedWorldGraphProjection).not.toHaveBeenCalled();
  expect(postWorldGraphProjection).not.toHaveBeenCalled();
});

it("does not invent a World when none is verified", () => {
  selected.world = { kind: "legacy" };
  render(<AppChromeWorldGraphStatus />);
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
  expect(getNativeGraphObjects).not.toHaveBeenCalled();
});

it("does not advertise a loaded graph workspace while the selected World is unresolved", () => {
  selected.world = { kind: "loading", requestedWorldId: "elderwyld" };
  render(<AppChromeWorldGraphStatus activeRoute="graph" />);
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
  expect(getNativeGraphObjects).not.toHaveBeenCalled();
});
