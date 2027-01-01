import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createWorldContainer, listWorldContainers, LiveApiError } from "../api/liveApi";
import { SelectedWorldProvider } from "./SelectedWorldContext";
import { HostedAuthGate } from "../auth/HostedAuthGate";
import { WorldSelector } from "./WorldSelector";

vi.mock("../api/liveApi", async (importOriginal) => ({
  LiveApiError: (await importOriginal<typeof import("../api/liveApi")>()).LiveApiError,
  invalidateHostedGraphAccess: vi.fn(),
  listWorldContainers: vi.fn(),
  createWorldContainer: vi.fn(),
  getWorkspaceDocument: vi.fn(),
}));

describe("World selector", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.history.replaceState({}, "", "/plan?documentId=old-plan");
  });

  it("lists named server Worlds on demand and clears stale route identity", async () => {
    vi.mocked(listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [{
        schema_version: "dmb_world_container_record_v1",
        world_id: "world-b",
        name: "World B",
        source_root_relpath: "corpus/world-b-markdown",
        created_at: "2026-01-01T00:00:00Z",
      }],
    });
    const user = userEvent.setup();
    render(<SelectedWorldProvider locationSnapshot="/plan"><WorldSelector /></SelectedWorldProvider>);
    expect(listWorldContainers).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "World: Choose" }));
    await user.click(await screen.findByRole("button", { name: "World B" }));
    expect(window.location.pathname).toBe("/adventure");
    expect(window.location.search).toBe("?world=world-b");
  });

  it("offers an explicit World choice on demand when none is selected", async () => {
    vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [] });
    const user = userEvent.setup();
    render(<SelectedWorldProvider locationSnapshot="/plan"><WorldSelector compact /></SelectedWorldProvider>);
    const trigger = screen.getByRole("button", { name: "Choose World" });
    expect(trigger).toHaveTextContent("Choose World");
    expect(trigger).not.toHaveTextContent("World: Choose World");
    expect(listWorldContainers).not.toHaveBeenCalled();
    await user.click(trigger);
    expect(await screen.findByText("No managed Worlds yet.")).toBeInTheDocument();
    expect(listWorldContainers).toHaveBeenCalledTimes(1);
  });

  it("shows an opening state until the selected World resolves", async () => {
    let resolve!: (value: Awaited<ReturnType<typeof listWorldContainers>>) => void;
    vi.mocked(listWorldContainers).mockReturnValue(new Promise((done) => { resolve = done; }));
    render(<SelectedWorldProvider locationSnapshot="/plan?world=world-b"><WorldSelector compact /></SelectedWorldProvider>);
    expect(screen.getByRole("button", { name: "Opening World…; choose another World" })).toHaveTextContent("Opening World…");
    await act(async () => resolve({ schema_version: "dmb_world_container_registry_v1", records: [{
      schema_version: "dmb_world_container_record_v1", world_id: "world-b", name: "World B",
      source_root_relpath: "corpus/world-b", created_at: "2026-01-01T00:00:00Z",
    }] }));
    expect(await screen.findByRole("button", { name: "Switch World: World B" })).toHaveTextContent("World B");
  });

  it("announces indexing through the same compact World switcher", async () => {
    vi.mocked(listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1", records: [{
        schema_version: "dmb_world_container_record_v1", world_id: "world-b", name: "World B",
        source_root_relpath: "corpus/world-b", created_at: "2026-01-01T00:00:00Z",
      }],
    });
    const view = render(<SelectedWorldProvider locationSnapshot="/build?world=world-b">
      <WorldSelector compact indexing={false} />
    </SelectedWorldProvider>);
    const button = await screen.findByRole("button", {name: "Switch World: World B"});
    button.focus();
    view.rerender(<SelectedWorldProvider locationSnapshot="/build?world=world-b">
      <WorldSelector compact indexing />
    </SelectedWorldProvider>);
    expect(button).toHaveFocus();
    expect(button).toHaveAccessibleDescription("Indexing saved pages and recaps…");
    expect(screen.getByRole("status")).toHaveTextContent("Indexing saved pages and recaps…");
  });

  it("retains the unavailable state and retry option when selection fails", async () => {
    vi.mocked(listWorldContainers).mockRejectedValue(new Error("registry unavailable"));
    const user = userEvent.setup();
    render(<SelectedWorldProvider locationSnapshot="/plan?world=missing"><WorldSelector compact /></SelectedWorldProvider>);
    const trigger = await screen.findByRole("button", { name: "Switch World: Unavailable" });
    expect(trigger).toHaveTextContent("Unavailable");
    await user.click(trigger);
    expect(await screen.findByRole("button", { name: "Retry selection" })).toBeInTheDocument();
  });

  it("guides a new World creator to Build and the Graph", async () => {
    vi.mocked(listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [{
        schema_version: "dmb_world_container_record_v1",
        world_id: "world-b",
        name: "World B",
        source_root_relpath: "corpus/world-b-markdown",
        created_at: "2026-01-01T00:00:00Z",
      }],
    });
    const user = userEvent.setup();
    render(<SelectedWorldProvider locationSnapshot="/plan?world=world-b"><WorldSelector compact /></SelectedWorldProvider>);

    await user.click(await screen.findByRole("button", { name: "Switch World: World B" }));
    expect(screen.getByRole("link", { name: "Open this World in Build" })).toHaveAttribute("href", "/build?world=world-b");
    expect(screen.getByText(/A new World starts empty/i)).toBeInTheDocument();
    expect(screen.getByText(/Add content in Build, then explore its Graph/i)).toBeInTheDocument();
    expect(screen.queryByText(/cannot set up a new World yet/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/initialize its first native graph through the reviewed Build workflow/i)).not.toBeInTheDocument();
  });

  it("keeps the error visible and permits a fresh registry request", async () => {
    vi.mocked(listWorldContainers)
      .mockRejectedValueOnce(new Error("registry unavailable"))
      .mockResolvedValueOnce({ schema_version: "dmb_world_container_registry_v1", records: [] });
    const user = userEvent.setup();
    render(<SelectedWorldProvider locationSnapshot="/plan"><WorldSelector /></SelectedWorldProvider>);
    await user.click(screen.getByRole("button", { name: "World: Choose" }));
    expect(await screen.findByText("registry unavailable")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry World list" }));
    await waitFor(() => expect(listWorldContainers).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("No managed Worlds yet.")).toBeInTheDocument();
  });

  it.each([false,true])("creates a named World with optional Creative Direction (%s)", async wizard => {
    vi.mocked(listWorldContainers).mockResolvedValue({
      schema_version: "dmb_world_container_registry_v1",
      records: [],
    });
    vi.mocked(createWorldContainer).mockResolvedValue({
      schema_version: "dmb_world_container_record_v1",
      world_id: "glass-orchard",
      name: "The Glass Orchard",
      source_root_relpath: "corpus/glass-orchard-markdown",
      created_at: "2026-01-01T00:00:00Z",
    });
    const user = userEvent.setup();
    render(<SelectedWorldProvider locationSnapshot="/plan"><WorldSelector /></SelectedWorldProvider>);
    await user.click(screen.getByRole("button", { name: "World: Choose" }));
    await user.type(screen.getByLabelText("New World name"), "The Glass Orchard");
    if (wizard) await user.click(screen.getByRole("checkbox", {name:/worldbuilding wizard/}));
    await user.click(screen.getByRole("button", { name: wizard ? "Create World and open wizard" : "Create World and open Adventure" }));
    await waitFor(() => expect(window.location.search).toBe("?world=glass-orchard"));
    expect(window.location.pathname).toBe(wizard ? "/build" : "/adventure");
    expect(window.location.hash).toBe(wizard ? "#creative-direction" : "");
    expect(createWorldContainer).toHaveBeenCalledWith({ name: "The Glass Orchard" });
  });

  it("creates a named World from the index and returns to the graph instead of Plan", async () => {
    window.history.replaceState({}, "", "/");
    vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [] });
    vi.mocked(createWorldContainer).mockResolvedValue({
      schema_version: "dmb_world_container_record_v1",
      world_id: "graph-orchard",
      name: "Graph Orchard",
      source_root_relpath: "corpus/graph-orchard-markdown",
      created_at: "2026-01-01T00:00:00Z",
    });
    const user = userEvent.setup();
    render(<SelectedWorldProvider locationSnapshot="/"><WorldSelector compact creationPath="/" /></SelectedWorldProvider>);
    await user.click(screen.getByRole("button", { name: "Choose World" }));
    await user.type(screen.getByLabelText("New World name"), "Graph Orchard");
    await user.click(screen.getByRole("button", { name: "Create World" }));

    await waitFor(() => expect(window.location.pathname + window.location.search).toBe("/?world=graph-orchard"));
    expect(window.location.pathname).not.toBe("/adventure");
  });

  it("does not redirect back to the starting index after a World switch while creation is pending", async () => {
    window.history.replaceState({}, "", "/");
    vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [] });
    let resolveCreate!: (value: Awaited<ReturnType<typeof createWorldContainer>>) => void;
    vi.mocked(createWorldContainer).mockImplementation(() => new Promise((resolve) => { resolveCreate = resolve; }));
    const user = userEvent.setup();
    render(<SelectedWorldProvider locationSnapshot="/"><WorldSelector compact creationPath="/" /></SelectedWorldProvider>);
    await user.click(screen.getByRole("button", { name: "Choose World" }));
    await user.type(screen.getByLabelText("New World name"), "New World");
    await user.click(screen.getByRole("button", { name: "Create World" }));

    window.history.pushState({}, "", "/?world=another-world");
    window.dispatchEvent(new PopStateEvent("popstate"));
    await act(async () => resolveCreate({
      schema_version: "dmb_world_container_record_v1",
      world_id: "newly-created",
      name: "New World",
      source_root_relpath: "corpus/newly-created-markdown",
      created_at: "2026-01-01T00:00:00Z",
    }));

    expect(window.location.pathname + window.location.search).toBe("/?world=another-world");
  });

  it("does not navigate after the selector unmounts while preserving the created World", async () => {
    window.history.replaceState({}, "", "/");
    let created = false;
    const world = {
      schema_version: "dmb_world_container_record_v1" as const,
      world_id: "saved-after-unmount",
      name: "Saved After Unmount",
      source_root_relpath: "corpus/saved-after-unmount-markdown",
      created_at: "2026-01-01T00:00:00Z",
    };
    vi.mocked(listWorldContainers).mockImplementation(async () => ({
      schema_version: "dmb_world_container_registry_v1",
      records: created ? [world] : [],
    }));
    let resolveCreate!: (value: Awaited<ReturnType<typeof createWorldContainer>>) => void;
    vi.mocked(createWorldContainer).mockImplementation(() => new Promise((resolve) => { resolveCreate = resolve; }));
    const user = userEvent.setup();
    const view = render(<SelectedWorldProvider locationSnapshot="/"><WorldSelector compact creationPath="/" /></SelectedWorldProvider>);
    await user.click(screen.getByRole("button", { name: "Choose World" }));
    await user.type(screen.getByLabelText("New World name"), world.name);
    await user.click(screen.getByRole("button", { name: "Create World" }));
    view.unmount();

    created = true;
    await act(async () => resolveCreate(world));
    expect(window.location.pathname + window.location.search).toBe("/");

    render(<SelectedWorldProvider locationSnapshot="/"><WorldSelector compact creationPath="/" /></SelectedWorldProvider>);
    await user.click(screen.getByRole("button", { name: "Choose World" }));
    expect(await screen.findByRole("button", { name: world.name })).toBeInTheDocument();
    expect(window.location.pathname + window.location.search).toBe("/");
  });
});

beforeEach(() => { vi.clearAllMocks(); });
afterEach(() => { vi.unstubAllGlobals(); });

it("offers sign-in on Home when the World list session ends without replaying the request", async () => {
  window.history.replaceState({}, "", "/adventure?auth_error=old#start");
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ status: "authenticated", subject: "owner-a" })));
  vi.mocked(listWorldContainers).mockRejectedValueOnce(new LiveApiError("Expired", 401, { code: "authentication_required" }));
  render(<HostedAuthGate enabled><SelectedWorldProvider locationSnapshot="/adventure"><WorldSelector homeActions /></SelectedWorldProvider></HostedAuthGate>);
  fireEvent.click(await screen.findByRole("button", { name: /Load World/ }));
  expect(await screen.findByRole("link", { name: "Sign in to access your Worlds" }))
    .toHaveAttribute("href", "/api/auth/login?return_to=%2Fadventure%23start");
  expect(screen.queryByRole("button", { name: "Retry World list" })).toBeNull();
  expect(listWorldContainers).toHaveBeenCalledTimes(1);
  expect(createWorldContainer).not.toHaveBeenCalled();
});

it("offers only already-owned existing Worlds in hosted mode, with no creation shortcut", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ status: "authenticated", subject: "owner-a" })));
  vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [] });
  render(<HostedAuthGate enabled><SelectedWorldProvider locationSnapshot="/"><WorldSelector /></SelectedWorldProvider></HostedAuthGate>);
  fireEvent.click(await screen.findByRole("button", { name: "World: Choose" }));
  await screen.findByText("No existing Worlds owned by this account are available on this deployment.");
  expect(screen.getByText(/Your available Worlds are listed here/)).toBeInTheDocument();
  expect(screen.queryByLabelText("New World name")).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "New World in Build" })).not.toBeInTheDocument();
  expect(createWorldContainer).not.toHaveBeenCalled();
});

it("offers hosted creation only when advertised and reuses the retry key", async () => {
  window.sessionStorage.clear();
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ status: "authenticated", subject: "owner-a" })));
  vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [], creation_available: true });
  vi.mocked(createWorldContainer).mockRejectedValueOnce(new Error("Connection lost"))
    .mockResolvedValueOnce({ schema_version: "dmb_world_container_record_v1", world_id: "carnival", name: "Carnival", source_root_relpath: "corpus/carnival", created_at: "2026-01-01T00:00:00Z" });
  const user = userEvent.setup();
  render(<HostedAuthGate enabled><SelectedWorldProvider locationSnapshot="/"><WorldSelector compact /></SelectedWorldProvider></HostedAuthGate>);
  await user.click(await screen.findByRole("button", { name: "Choose World" }));
  await user.type(await screen.findByLabelText("New World name"), "Carnival");
  await user.click(screen.getByRole("button", { name: /Create World/ }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Connection lost");
  const first = vi.mocked(createWorldContainer).mock.calls[0][0];
  expect(first.name).toBe("Carnival");
  expect(first.request_key).toMatch(/^[A-Za-z0-9_-]{16,128}$/);
  await user.click(screen.getByRole("button", { name: /Create World/ }));
  await waitFor(() => expect(createWorldContainer).toHaveBeenCalledTimes(2));
  expect(vi.mocked(createWorldContainer).mock.calls[1][0]).toEqual(first);
});

it("does not navigate or expose an old account's creation after account switch", async () => {
  window.sessionStorage.clear();
  window.history.replaceState({}, "", "/");
  const fetchSession = vi.fn()
    .mockResolvedValueOnce(Response.json({ status: "authenticated", subject: "owner-a" }))
    .mockResolvedValue(Response.json({ status: "authenticated", subject: "owner-b" }));
  vi.stubGlobal("fetch", fetchSession);
  vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [], creation_available: true });
  let resolveCreate!: (value: Awaited<ReturnType<typeof createWorldContainer>>) => void;
  vi.mocked(createWorldContainer).mockReturnValue(new Promise((resolve) => { resolveCreate = resolve; }));
  const user = userEvent.setup();
  render(<HostedAuthGate enabled><SelectedWorldProvider locationSnapshot="/"><WorldSelector /></SelectedWorldProvider></HostedAuthGate>);
  await user.click(await screen.findByRole("button", { name: "World: Choose" }));
  await user.type(await screen.findByLabelText("New World name"), "Private Carnival");
  await user.click(screen.getByRole("button", { name: /Create World/ }));
  await act(async () => { fireEvent(window, new Event("focus")); });
  await waitFor(() => expect(fetchSession).toHaveBeenCalledTimes(2));
  await act(async () => resolveCreate({ schema_version: "dmb_world_container_record_v1", world_id: "private-carnival", name: "Private Carnival", source_root_relpath: "corpus/private", created_at: "2026-01-01T00:00:00Z" }));
  expect(window.location.pathname + window.location.search).toBe("/");
  expect(screen.queryByText("Private Carnival")).not.toBeInTheDocument();
});

it("discards an old owner's pending World list after the account changes", async () => {
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(Response.json({ status: "authenticated", subject: "owner-a" }))
    .mockResolvedValueOnce(Response.json({ status: "authenticated", subject: "owner-b" }));
  vi.stubGlobal("fetch", fetchMock);
  let resolveOld!: (value: Awaited<ReturnType<typeof listWorldContainers>>) => void;
  vi.mocked(listWorldContainers)
    .mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve; }))
    .mockResolvedValueOnce({ schema_version: "dmb_world_container_registry_v1", records: [] });
  render(<HostedAuthGate enabled><SelectedWorldProvider locationSnapshot="/"><WorldSelector /></SelectedWorldProvider></HostedAuthGate>);
  fireEvent.click(await screen.findByRole("button", { name: "World: Choose" }));
  expect(await screen.findByText("Loading Worlds…")).toBeInTheDocument();
  await act(async () => { fireEvent(window, new Event("focus")); });
  expect(screen.queryByText("Loading Worlds…")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "World: Choose" }));
  await screen.findByText("No existing Worlds owned by this account are available on this deployment.");
  await act(async () => resolveOld({ schema_version: "dmb_world_container_registry_v1", records: [{
    schema_version: "dmb_world_container_record_v1", world_id: "secret-a", name: "Owner A secret",
    source_root_relpath: "corpus/secret-a", created_at: "2026-01-01T00:00:00Z",
  }] }));
  expect(screen.queryByText("Owner A secret")).not.toBeInTheDocument();
});

it("offers creation inside the switcher and returns focus on Escape", async () => {
  vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [] });
  const user = userEvent.setup();
  render(<SelectedWorldProvider locationSnapshot="/"><WorldSelector compact creationPath="/" /></SelectedWorldProvider>);
  const entry = screen.getByRole("button", {name: "Choose World"});
  expect(screen.queryByRole("button", { name: "Start creating a World" })).not.toBeInTheDocument();
  expect(listWorldContainers).not.toHaveBeenCalled();
  await user.click(entry);
  const name = await screen.findByLabelText("New World name");
  expect(screen.queryByRole("link", { name: "New World in Build" })).not.toBeInTheDocument();
  await user.tab();
  expect(name).toHaveFocus();
  expect(entry).toHaveAttribute("aria-expanded", "true");
  await user.keyboard("{Escape}");
  expect(entry).toHaveFocus();
  expect(entry).toHaveAttribute("aria-expanded", "false");
  expect(screen.queryByLabelText("New World name")).not.toBeInTheDocument();
  expect(createWorldContainer).not.toHaveBeenCalled();
});

it("names Graph as the destination when creating from Graph", async () => {
  vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [] });
  const user = userEvent.setup();
  render(<SelectedWorldProvider locationSnapshot="/graph"><WorldSelector compact creationPath="/graph" /></SelectedWorldProvider>);
  await user.click(screen.getByRole("button", { name: "Choose World" }));
  await screen.findByLabelText("New World name");
  expect(screen.getByRole("button", { name: "Create World and open Graph" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /open Plan/ })).not.toBeInTheDocument();
});

it("does not steal focus when the World list finishes after the user moves on", async () => {
  let resolveList!: (value: Awaited<ReturnType<typeof listWorldContainers>>) => void;
  vi.mocked(listWorldContainers).mockReturnValue(new Promise((resolve) => { resolveList = resolve; }));
  const user = userEvent.setup();
  render(<><SelectedWorldProvider locationSnapshot="/"><WorldSelector compact /></SelectedWorldProvider><button>Another action</button></>);
  await user.click(screen.getByRole("button", { name: "Choose World" }));
  await user.click(screen.getByRole("button", { name: "Another action" }));
  await act(async () => resolveList({ schema_version: "dmb_world_container_registry_v1", records: [] }));
  expect(screen.getByLabelText("New World name")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Another action" })).toHaveFocus();
});

it("waits for the hosted registry before explaining creation availability", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ status: "authenticated", subject: "owner-a" })));
  let resolveList!: (value: Awaited<ReturnType<typeof listWorldContainers>>) => void;
  vi.mocked(listWorldContainers).mockReturnValue(new Promise((resolve) => { resolveList = resolve; }));
  const user = userEvent.setup();
  render(<HostedAuthGate enabled><SelectedWorldProvider locationSnapshot="/"><WorldSelector compact /></SelectedWorldProvider></HostedAuthGate>);
  await user.click(await screen.findByRole("button", { name: "Choose World" }));
  expect(screen.getByText("Loading Worlds…")).toBeInTheDocument();
  expect(screen.queryByText(/World creation is not available/i)).not.toBeInTheDocument();
  await act(async () => resolveList({ schema_version: "dmb_world_container_registry_v1", records: [], creation_available: false }));
  expect(screen.getByText("World creation is not available for this account on this deployment.")).toBeInTheDocument();
});

it("explains unavailable hosted creation without offering a mutation", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ status: "authenticated", subject: "owner-a" })));
  vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [], creation_available: false });
  const user = userEvent.setup();
  render(<HostedAuthGate enabled><SelectedWorldProvider locationSnapshot="/"><WorldSelector compact /></SelectedWorldProvider></HostedAuthGate>);
  await user.click(await screen.findByRole("button", { name: "Choose World" }));
  expect(await screen.findByText("World creation is not available for this account on this deployment.")).toBeInTheDocument();
  expect(screen.queryByLabelText("New World name")).not.toBeInTheDocument();
  expect(createWorldContainer).not.toHaveBeenCalled();
});


it("keeps visual and keyboard order aligned for creation and selection", async () => {
  vi.mocked(listWorldContainers).mockResolvedValue({ schema_version: "dmb_world_container_registry_v1", records: [{
    schema_version: "dmb_world_container_record_v1", world_id: "world-a", name: "World A",
    source_root_relpath: "corpus/world-a", created_at: "2026-01-01T00:00:00Z",
  }] });
  const user = userEvent.setup();
  render(<SelectedWorldProvider locationSnapshot="/"><WorldSelector compact /></SelectedWorldProvider>);
  const select = screen.getByRole("button", { name: "Choose World" });
  await user.click(select);
  const name = await screen.findByLabelText("New World name");
  await user.tab();
  expect(screen.getByRole("searchbox")).toHaveFocus();
  await user.tab();
  expect(name).toHaveFocus();
  await user.tab();
  expect(screen.getByRole("button", { name: "World A" })).toHaveFocus();
  expect(listWorldContainers).toHaveBeenCalledTimes(1);
});

it("filters the open navbar catalog locally and resets on reopen", async () => {
  const list = vi.mocked(listWorldContainers).mockClear().mockResolvedValue({
    schema_version: "dmb_world_container_registry_v1",
    records: ["North Bank", "South Ferry"].map((name, index) => ({
      schema_version: "dmb_world_container_record_v1" as const, world_id: "world-" + index,
      name, source_root_relpath: "corpus/world-" + index, created_at: "2026-01-01T00:00:00Z",
    })),
  });
  const user = userEvent.setup();
  render(<SelectedWorldProvider locationSnapshot="/"><WorldSelector compact /></SelectedWorldProvider>);
  const entry = screen.getByRole("button", { name: "Choose World" });
  await user.click(entry);
  const search = await screen.findByRole("searchbox", { name: "Find a World" });
  await user.type(search, " nORTH");
  expect(screen.getByRole("button", { name: "North Bank" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "South Ferry" })).toBeNull();
  await user.type(search, "x");
  expect(screen.getByText("No matching Worlds.")).toBeVisible();
  expect(list).toHaveBeenCalledTimes(1);
  await user.keyboard("{Escape}");
  expect(entry).toHaveFocus();
  await user.click(entry);
  expect(await screen.findByRole("searchbox")).toHaveValue("");
  expect(screen.getByRole("button", { name: "South Ferry" })).toBeVisible();
});
