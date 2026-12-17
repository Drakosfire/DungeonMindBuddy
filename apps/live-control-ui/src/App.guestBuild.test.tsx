// @vitest-environment jsdom
import { act, render, screen, waitFor, within } from "@testing-library/react";
import type { Editor } from "@tiptap/core";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";

vi.mock("./buildSurface/BuildPdfPreview", () => ({ BuildPdfPreview: () => null }));

function response(status: number, payload: unknown): Response {
  const make = (): Response => ({ ok: status >= 200 && status < 300, status,
    json: async () => payload, clone: make } as Response);
  return make();
}

afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); vi.restoreAllMocks(); });

it.each([false, true])("opens the existing Build workspace with expired cookie: %s", async expired => {
  vi.stubEnv("PROD", true);
  vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "1");
  const worldId = `guest-${"a".repeat(32)}`;
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/auth/session") return response(401, { status: "signed_out" });
    if (path === "/api/live/index-graph/session") return expired
      ? response(401, { code: "session_expired" }) : response(200, { csrf_token: "guest-csrf" });
    if (path === "/api/live/index-graph/session?restart_expired=1") return response(200, { csrf_token: "guest-csrf" });
    if (path === "/api/live/index-graph/world") return response(200, { world_id: worldId, name: "Sizzek World" });
    if (path.startsWith("/api/live/workspace-documents/pages/inventory")) return response(200, { schema_version: "dmb_workspace_documents_v1", records: [], campaign_tags: [] });
    if (path === "/api/live/workspace-documents" && init?.method === "POST") return response(200, {
      schema_version: "dmb_workspace_document_record_v1", document_id: "11111111-1111-4111-8111-111111111111",
      title: "Guest note", world_id: worldId, campaign_id: worldId, target_session: null,
      target_relpath: "", kind: "worldbuilding_source", status: "active", content_status: "draft", revision: 1,
      source_domain: "worldbuilding", document_class: "lore", authority_state: "draft", visibility_state: "internal",
      created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z",
    });
    return response(404, { error: "Not found.", code: "not_found" });
  });
  vi.stubGlobal("fetch", fetchMock);
  window.history.replaceState({}, "", "/build");
  render(<App />);
  expect(await screen.findByRole("navigation", { name: /navigation/i }, { timeout: 5000 })).toBeInTheDocument();
  await waitFor(() => expect(fetchMock.mock.calls.some(([path]) => String(path).startsWith("/api/live/workspace-documents/pages/inventory"))).toBe(true), { timeout: 5000 });
  expect(screen.queryByRole("heading", { name: "Sign in to DungeonMind" })).not.toBeInTheDocument();
  expect(fetchMock.mock.calls.filter(([path]) => String(path).includes("restart_expired"))).toHaveLength(expired ? 1 : 0);
  expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/live/world-containers")).toBe(false);
  const user = userEvent.setup();
  expect(within(screen.getByTestId("surface-context-host")).getByRole("button", { name: "Save page", exact: true })).toBeDisabled();
  if (expired) {
    await user.click(await screen.findByRole("button", { name: "Use mill example" }));
    await user.type(await screen.findByRole("textbox", { name: "Page title" }), "Guest note");
    const editable = await screen.findByRole("textbox", { name: "Page text" }) as HTMLElement & { editor: Editor };
    expect(editable.querySelector('img[data-dmb-illustration="mill-at-dusk"]')).toBeInTheDocument();
    expect(editable.querySelector('details[data-md-callout="warning"][open]')).toBeInTheDocument();
    act(() => { editable.editor.commands.insertContent("A note in the fresh guest World.", { updateSelection: false }); });
    expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/live/workspace-documents")).toBe(false);
    await user.click(screen.getByRole("button", { name: "Save page", exact: true }));
  } else {
    await user.click(await screen.findByTestId("build-document-create-open"));
    await user.click(screen.getByRole("button", { name: "Blank page" }));
    await user.type(await screen.findByRole("textbox", { name: "Page title" }), "Guest note");
    await user.click(screen.getByRole("button", { name: "Save page", exact: true }));
  }
  await waitFor(() => expect(fetchMock.mock.calls.some(([path, init]) => String(path) === "/api/live/workspace-documents" && init?.method === "POST")).toBe(true));
  const call = fetchMock.mock.calls.find(([path, init]) => String(path) === "/api/live/workspace-documents" && init?.method === "POST")!;
  expect(new Headers(call[1]?.headers).get("X-DMB-Index-Graph-CSRF")).toBe("guest-csrf");
  expect(JSON.parse(String(call[1]?.body))).toMatchObject({ world_id: worldId, campaign_id: worldId, title: "Guest note" });
});

it("does not mount a late guest World after sign-in", async () => {
  vi.stubEnv("PROD", true);
  vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "1");
  let signedIn = false;
  let finishWorld!: (value: Response) => void;
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input);
    if (path === "/api/auth/session") return signedIn
      ? response(200, { status: "authenticated", subject: "owner" }) : response(401, { status: "signed_out" });
    if (path === "/api/live/index-graph/session") return response(200, { csrf_token: "guest-csrf" });
    if (path === "/api/live/index-graph/world") return new Promise<Response>(resolve => { finishWorld = resolve; });
    return response(404, { error: "Not found.", code: "not_found" });
  });
  vi.stubGlobal("fetch", fetchMock);
  window.history.replaceState({}, "", "/build");
  render(<App />);
  await waitFor(() => expect(finishWorld).toBeDefined());
  signedIn = true;
  window.dispatchEvent(new Event("focus"));
  expect(await screen.findByRole("textbox", { name: "Page title" })).toBeInTheDocument();
  finishWorld(response(200, { world_id: `guest-${"a".repeat(32)}`, name: "Sizzek World" }));
  await waitFor(() => expect(screen.queryByText("Sizzek World")).not.toBeInTheDocument());
});

it("keeps a Build starting place and navigation visible during a guest outage", async () => {
  vi.stubEnv("PROD", true);
  vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "1");
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => String(input) === "/api/auth/session"
    ? response(401, { status: "signed_out" }) : response(503, { error: "unavailable" })));
  window.history.replaceState({}, "", "/build");
  render(<App />);
  expect(await screen.findByRole("heading", { name: "Start with a page" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Graph" })).toHaveAttribute("href", "/graph");
  expect(screen.getByRole("button", { name: "Open the example" })).toBeInTheDocument();
});

it.each(["wrong World", "expired session", "idle expiry"])("reuses the guest World across authoring tabs and handles %s", async (failure) => {
  vi.stubEnv("PROD", true);
  vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_PLAN", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_PLAY", "1");
  const worldId = `guest-${"a".repeat(32)}`;
  const documentId = "792026bc-6600-4c2d-ae55-05c045d1502f";
  const documentPath = `/api/live/workspace-documents/${documentId}`;
  let expired = false;
  const now = Date.now();
  vi.spyOn(Date, "now").mockImplementation(() => now + (expired ? 61_000 : 0));
  let finishDocument!: (value: Response) => void;
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input);
    if (path === "/api/auth/session") return response(401, { status: "signed_out" });
    if (path === "/api/live/index-graph/session") return expired
      ? response(401, { code: "session_expired" }) : response(200, { csrf_token: "guest-csrf" });
    if (path === "/api/live/index-graph/session?restart_expired=1") return response(200, { csrf_token: "new-guest-csrf" });
    if (path === "/api/live/index-graph/world") return response(200, {
      world_id: expired ? `guest-${"b".repeat(32)}` : worldId,
      name: expired ? "Fresh Sizzek World" : "Sizzek World", session_remaining_ms: 60_000,
    });
    if (path.startsWith("/api/live/world-play-runs/v2/active?")) return response(200, { schema_version: "dmb_world_play_active_run_v2", world_id: worldId, run_id: null, selected_at: null });
    if (path === `/api/live/world-play-runs/v2?world_id=${worldId}&view=guest-example`) return response(200, {world_id:worldId, document_id:null, revision:null});
    if (path.startsWith("/api/live/world-play-runs/v2?")) return response(200, { schema_version: "dmb_world_play_runs_list_v2", world_id: worldId, records: [], source_titles: {} });
    if (path.startsWith("/api/live/workspace-documents/world-runbooks?")) return response(200, { schema_version: "dmb_world_owned_runbooks_list_v2", scope_mode: "world", world_id: worldId, records: [] });
    if (path === documentPath) return new Promise<Response>(resolve => { finishDocument = resolve; });
    if (path.startsWith("/api/live/workspace-documents/")) return response(200, { records: [], campaign_tags: [] });
    return response(404, {});
  });
  vi.stubGlobal("fetch", fetchMock);
  const bootstrapRequests = () => fetchMock.mock.calls.map(([path]) => String(path))
    .filter(path => path.startsWith("/api/live/index-graph/"));
  window.history.replaceState({}, "", "/build");
  render(<App />);
  await screen.findByRole("textbox", { name: "Page title" });
  const user = userEvent.setup();
  const header = screen.getByTestId("app-chrome-header");
  for (const name of ["Adventure", "Run", "Build"]) {
    if (name === "Run") {
      act(() => {
        window.history.pushState({}, "", "/adventure?mode=run");
        window.dispatchEvent(new PopStateEvent("popstate"));
      });
      expect(await screen.findByRole("link", { name: "Open a Plan →" })).toHaveAttribute("href", `/adventure?world=${worldId}`);
    } else {
      await user.click(within(header).getByRole("link", { name, exact: true }));
    }
    expect(within(header).getByRole("link", { name: name === "Run" ? "Adventure" : name, exact: true }))
      .toHaveAttribute("aria-current", "page");
    expect(screen.queryByText("Verifying World selection…")).not.toBeInTheDocument();
  }
  expect(bootstrapRequests()).toEqual(["/api/live/index-graph/session", "/api/live/index-graph/world"]);
  if (failure === "idle expiry") {
    expired = true;
    await user.click(within(header).getByRole("link", { name: "Adventure", exact: true }));
    await within(header).findByText("Fresh Sizzek World");
    expect(bootstrapRequests().slice(2)).toEqual([
      "/api/live/index-graph/session", "/api/live/index-graph/session?restart_expired=1", "/api/live/index-graph/world",
    ]);
    return;
  }

  act(() => {
    window.history.pushState({}, "", `/build?world=${worldId}&documentId=${documentId}`);
    window.dispatchEvent(new PopStateEvent("popstate"));
  });
  await waitFor(() => expect(finishDocument).toBeDefined());
  expect(screen.getByText("Opening page…")).toBeInTheDocument();
  expect(screen.queryByRole("textbox", { name: "Page title" })).not.toBeInTheDocument();
  await act(async () => finishDocument(failure === "expired session"
    ? response(401, { detail: { code: "session_expired" } }) : response(200, {
    schema_version: "dmb_workspace_document_record_v1", document_id: documentId,
    kind: "worldbuilding_source", world_id: `guest-${"b".repeat(32)}`,
  })));
  expect(await screen.findByRole("heading", { name: "Start with a page" })).toBeInTheDocument();
  expect(screen.queryByRole("textbox", { name: "Page title" })).not.toBeInTheDocument();
  expect(bootstrapRequests()).toHaveLength(2);
  await user.click(within(header).getByRole("link", { name: "Build", exact: true }));
  await screen.findByRole("textbox", { name: "Page title" });
  expect(bootstrapRequests()).toHaveLength(failure === "expired session" ? 4 : 2);
});


it("keeps the header while a signed-out visitor enters and leaves the guest workspace", async () => {
  vi.stubEnv("PROD", true);
  vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "1");
  let finishWorld!: (response: Response) => void;
  const pendingWorld = new Promise<Response>(resolve => { finishWorld = resolve; });
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input);
    if (path === "/api/auth/session") return response(401, { status: "signed_out" });
    if (path === "/api/live/index-graph/session") return response(200, { csrf_token: "guest-csrf" });
    if (path === "/api/live/index-graph/world") return pendingWorld;
    if (path.startsWith("/api/live/workspace-documents/pages/inventory")) return response(200, { records: [], campaign_tags: [] });
    return response(404, {});
  });
  vi.stubGlobal("fetch", fetchMock);
  window.history.replaceState({}, "", "/");
  render(<App />);
  const header = await screen.findByTestId("app-chrome-header");
  const buildLink = within(header).getByRole("link", { name: "Build", exact: true });
  const user = userEvent.setup();
  await user.click(buildLink);
  expect(await screen.findByText("Opening page…")).toBeInTheDocument();
  expect(screen.getByTestId("app-chrome-header")).toBe(header);
  expect(screen.queryByRole("textbox", { name: "Page title" })).not.toBeInTheDocument();

  await act(async () => finishWorld(response(200, { world_id: `guest-${"c".repeat(32)}`, name: "Sizzek World" })));
  expect(await screen.findByRole("textbox", { name: "Page title" }, { timeout: 5000 })).toBeInTheDocument();
  expect(screen.getByTestId("app-chrome-header")).toBe(header);
  await user.click(screen.getByRole("button", { name: "New page", exact: true }));
  await user.click(screen.getByRole("button", { name: "Blank page" }));
  expect(new URL(window.location.href).searchParams.has("localDraft")).toBe(true);
  expect(screen.getByRole("textbox", { name: "Page title" })).toBeEnabled();
  expect(fetchMock.mock.calls.filter(([path]) => String(path) === "/api/live/index-graph/world")).toHaveLength(1);
  await user.click(within(header).getByRole("link", { name: "Home", exact: true }));
  await waitFor(() => expect(screen.queryByRole("textbox", { name: "Page title" })).not.toBeInTheDocument());
  expect(screen.getByTestId("app-chrome-header")).toBe(header);
  expect(within(header).getByRole("link", { name: "Build", exact: true })).toBe(buildLink);
  for (const [link, heading] of [
    ["Ingest", "Start with your notes"],
    ["Combat Tracker", "Prepare an encounter"],
  ]) {
    await user.click(within(header).getByRole("link", { name: link, exact: true }));
    expect(await screen.findByRole("heading", { name: heading })).toBeInTheDocument();
    expect(screen.getByTestId("app-chrome-header")).toBe(header);
    expect(within(header).getByRole("link", { name: "Build", exact: true })).toBe(buildLink);
    expect(within(header).getByRole("link", { name: "Sign in", exact: true })).toHaveAttribute(
      "href", screen.getByRole("link", { name: "Sign in with DungeonMind" }).getAttribute("href"),
    );
  }
  expect(fetchMock.mock.calls.every(([path]) => String(path) === "/api/auth/session"
    || String(path).startsWith("/api/live/index-graph/")
    || String(path).startsWith("/api/live/workspace-documents/pages/inventory"))).toBe(true);
});
