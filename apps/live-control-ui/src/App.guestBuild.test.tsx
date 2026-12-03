// @vitest-environment jsdom
import { act, render, screen, waitFor } from "@testing-library/react";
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
  expect(await screen.findByRole("navigation", { name: /navigation/i })).toBeInTheDocument();
  await waitFor(() => expect(fetchMock.mock.calls.some(([path]) => String(path).startsWith("/api/live/workspace-documents/pages/inventory"))).toBe(true));
  expect(screen.queryByRole("heading", { name: "Sign in to DungeonMind" })).not.toBeInTheDocument();
  expect(fetchMock.mock.calls.filter(([path]) => String(path).includes("restart_expired"))).toHaveLength(expired ? 1 : 0);
  expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/live/world-containers")).toBe(false);
  const user = userEvent.setup();
  if (expired) {
    await user.type(await screen.findByRole("textbox", { name: "Page title" }), "Guest note");
    const editable = await screen.findByRole("textbox", { name: "Page text" }) as HTMLElement & { editor: Editor };
    act(() => { editable.editor.commands.insertContent("A note in the fresh guest World.", { updateSelection: false }); });
    expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/live/workspace-documents")).toBe(false);
    await user.click(screen.getByRole("button", { name: "Save page", exact: true }));
  } else {
    await user.click(await screen.findByTestId("build-document-create-open"));
    await user.type(screen.getByTestId("build-document-create-title"), "Guest note");
    await user.click(screen.getByTestId("build-document-create-submit"));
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
  expect(await screen.findByRole("heading", { name: "Start with a page" })).toBeInTheDocument();
  finishWorld(response(200, { world_id: `guest-${"a".repeat(32)}`, name: "Sizzek World" }));
  await waitFor(() => expect(screen.queryByText("Sizzek World")).not.toBeInTheDocument());
});

it("inserts a privately retained guest image into the untitled draft", async () => {
  vi.stubEnv("PROD", true);
  vi.stubEnv("VITE_HOSTED_GUEST_GRAPH", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_MEDIA", "1");
  const worldId = `guest-${"b".repeat(32)}`;
  const assetId = "22222222-2222-4222-8222-222222222222";
  const generatedPath = `/api/live/media/images/generate?world_id=${worldId}`;
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/auth/session") return response(401, { status: "signed_out" });
    if (path === "/api/live/index-graph/session") return response(200, { csrf_token: "guest-csrf" });
    if (path === "/api/live/index-graph/world") return response(200, { world_id: worldId, name: "Sizzek World" });
    if (path.startsWith("/api/live/workspace-documents/pages/inventory")) return response(200, { schema_version: "dmb_workspace_documents_v1", records: [], campaign_tags: [] });
    if (path === `/api/live/media/images/capabilities?world_id=${worldId}`) return response(200, {
      configured: true, library_ready: true, storage_configured: false,
      models: [{ id: "fixture", label: "Fixture", formats: ["png"], controls: [] }],
    });
    if (path === generatedPath && init?.method === "POST") return response(200, {
      images: [{ asset_id: assetId, state: "staged", media_type: "image/png", data_url: "data:image/png;base64,AA==" }],
      model: "fixture", prompt: "A brass key",
    });
    if (path === `/api/live/media/images/${assetId}/metadata`) return response(200, { asset_id: assetId, state: "staged" });
    return response(404, { error: "Not found." });
  });
  vi.stubGlobal("fetch", fetchMock);
  window.history.replaceState({}, "", "/build");
  render(<App />);
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Add image" }, { timeout: 8000 }));
  await user.type(await screen.findByRole("textbox", { name: "What would you like to see?" }, { timeout: 8000 }), "A brass key");
  await user.click(screen.getByRole("button", { name: "Generate image", exact: true }));
  await user.click(await screen.findByRole("button", { name: "Insert image", exact: true }));
  const editable = screen.getByRole("textbox", { name: "Page text" }) as HTMLElement & { editor: Editor };
  await waitFor(() => expect(editable.editor.getJSON().content?.[0]?.content?.[0]).toMatchObject({
    type: "mediaImage", attrs: { assetId },
  }));
  expect(fetchMock.mock.calls.some(([path]) => String(path).endsWith(`/${assetId}/metadata`))).toBe(true);
  const request = fetchMock.mock.calls.find(([path]) => String(path) === generatedPath);
  expect(new Headers(request?.[1]?.headers).get("X-DMB-Index-Graph-CSRF")).toBe("guest-csrf");
  expect(fetchMock.mock.calls.some(([path]) => String(path) === "/api/live/workspace-documents")).toBe(false);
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
