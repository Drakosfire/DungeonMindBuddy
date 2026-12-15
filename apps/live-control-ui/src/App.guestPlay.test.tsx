// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createHash } from "node:crypto";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";

function response(status: number, payload: unknown): Response {
  const make = (): Response => ({ ok: status >= 200 && status < 300, status,
    json: async () => payload, text: async () => JSON.stringify(payload), clone: make } as Response);
  return make();
}

afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); vi.restoreAllMocks(); });

it("opens the existing Play surface in the guest World", async () => {
  vi.stubEnv("PROD", true);
  vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_PLAN", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_PLAY", "1");
  const worldId = `guest-${"a".repeat(32)}`;
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input);
    if (path === "/api/auth/session") return response(401, { status: "signed_out" });
    if (path === "/api/live/index-graph/session") return response(200, { csrf_token: "guest-csrf" });
    if (path === "/api/live/index-graph/world") return response(200, { world_id: worldId, name: "Sizzek World" });
    if (path.startsWith("/api/live/world-play-runs/v2/active?")) return response(200, { schema_version: "dmb_world_play_active_run_v2", world_id: worldId, run_id: null, selected_at: null });
    if (path === `/api/live/world-play-runs/v2?world_id=${worldId}&view=guest-example`) return response(200, {world_id:worldId, document_id:null, revision:null});
    if (path.startsWith("/api/live/world-play-runs/v2?")) return response(200, { schema_version: "dmb_world_play_runs_list_v2", world_id: worldId, records: [], source_titles: {} });
    if (path.startsWith("/api/live/workspace-documents/world-runbooks?")) return response(200, { schema_version: "dmb_world_owned_runbooks_list_v2", scope_mode: "world", world_id: worldId, records: [] });
    return response(404, { detail: "Not found" });
  }));
  window.history.replaceState({}, "", "/play");
  render(<App />);
  expect(await screen.findByRole("link", { name: "Open a Plan →" }, { timeout: 10000 })).toHaveAttribute("href", `/adventure?world=${worldId}`);
  await waitFor(() => expect(screen.queryByTestId("play-existing-runs")).not.toBeInTheDocument());
  expect(screen.queryByRole("heading", { name: "Sign in to DungeonMind" })).not.toBeInTheDocument();
}, 15000);

it.each(["plan", "play"])("starts a guest session from a saved Plan via %s", async route => {
  vi.stubEnv("PROD", true);
  vi.stubEnv("VITE_HOSTED_GUEST_BUILD", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_PLAN", "1");
  vi.stubEnv("VITE_HOSTED_GUEST_PLAY", "1");
  Object.defineProperty(navigator, "locks", { configurable: true, value: { request: async (_: string, _options: unknown, action: () => unknown) => action() } });
  const worldId = `guest-${"a".repeat(32)}`;
  const documentId = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
  const revisionId = "dddddddd-dddd-4ddd-8ddd-dddddddddddd";
  const markdown = "<!-- dmb-playable-element:v2 kind=beat id=beat:opening beat_kind=spine -->\n## Opening\n";
  const digest = createHash("sha256").update(markdown).digest("hex");
  const record = { schema_version: "dmb_world_owned_plan_record_v2", scope_mode: "world", document_id: documentId, title: "Sizzek's Apprentice", campaign_id: null, world_id: worldId,
    target_session: null, kind: "plan", target_relpath: null, status: "active", content_status: "committed", revision: 2, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" };
  const snapshot = { schema_version: "dmb_workspace_document_snapshot_v2", record, markdown, content_sha256: digest, file_fingerprint: "postgres", file_exists: true, loaded_revision: 2 };
  const committed = { schema_version: "dmb_workspace_committed_revision_v2", scope_mode: "world", world_id: worldId, document_id: documentId, kind: "plan", campaign_id: null,
    title: record.title, status: "active", object_revision: 2, work_revision_id: revisionId, revision_n: 1, markdown, content_sha256: digest, has_divergent_working_copy: false, target_relpath: null };
  let createdRun = "";
  let opening: unknown;
  const runPath = /^\/api\/live\/world-play-runs\/v2\/([0-9a-f-]{36})\?/;
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/auth/session") return response(401, { status: "signed_out" });
    if (path === "/api/live/index-graph/session") return response(200, { csrf_token: "guest-csrf" });
    if (path === "/api/live/index-graph/world") return response(200, { world_id: worldId, name: "Sizzek World" });
    if (path === `/api/live/workspace-documents/${documentId}`) return response(200, record);
    if (path === `/api/live/workspace-documents/${documentId}/snapshot`) return response(200, snapshot);
    if ([`/api/live/workspace-documents/${documentId}/committed-revision`, `/api/live/workspace-documents/${documentId}/committed-revision/1`].includes(path)) return response(200, committed);
    if (path.startsWith("/api/live/plan-view?")) return response(200, { schema_version: "dmb_managed_world_plan_context_v2", scope_mode: "world", world_id: worldId, campaign_id: null, session: null, timeline: [] });
    if (path.startsWith("/api/live/workspace-documents/world-plans?")) return response(200, { world_id: worldId, records: [record] });
    if (path.startsWith("/api/live/world-play-runs/v2/active?")) return response(200, { schema_version: "dmb_world_play_active_run_v2", world_id: worldId, run_id: null, selected_at: null });
    if (path === `/api/live/world-play-runs/v2?world_id=${worldId}&view=guest-example`) return response(200, {world_id:worldId, document_id:documentId, revision:2});
    if (path.startsWith("/api/live/world-play-runs/v2?")) return response(200, { schema_version: "dmb_world_play_runs_list_v2", world_id: worldId, records: [], source_titles: {} });
    if (path.startsWith("/api/live/workspace-documents/world-runbooks?")) return response(200, { schema_version: "dmb_world_owned_runbooks_list_v2", scope_mode: "world", world_id: worldId, records: [] });
    if (path.startsWith("/api/live/world-play-runs/v2/preparation?")) {
      const source = JSON.parse(String(init?.body));
      return response(200, { request: { ...source, schema_version: "dmb_world_session_create_v1", entry_scene_id: null, encounters: [] }, scenes: [], excluded_orphan_count: 0 });
    }
    const match = runPath.exec(path);
    if (match && init?.method === "PUT") {
      createdRun = match[1];
      const request = JSON.parse(String(init.body));
      const run = { schema_version: "dmb_world_play_run_record_v2", run_id: createdRun, world_id: worldId, playable_artifact_id: documentId, playable_revision: 1,
        playable_work_revision_id: revisionId, playable_content_sha256: digest, run_revision: 1, created_at: record.created_at, updated_at: record.updated_at,
        progress: { current_scene_id: null, current_beat_id: "beat:opening", resolved_beat_ids: [], selections: {}, notes_by_element_id: {} } };
      const manifest = { schema_version: "dmb_play_run_reference_manifest_v2", run_id: createdRun,
        playable_artifact_id: documentId, playable_revision: 1, playable_content_sha256: digest,
        beats: [{ beat_id: "beat:opening", beat_kind: "spine" }], scenes: [], choices: [], options: [], edges: [], sealed_at: record.created_at };
      opening = { run, manifest, source_kind: "plan" };
      return response(200, { schema_version: "dmb_world_session_creation_v1", state: "applied", run, manifest,
        receipt: { world_id: worldId, run_id: createdRun, request, preparation_digest: `sha256:${digest}` } });
    }
    if (createdRun && path === `/api/live/world-play-runs/v2/${createdRun}/opening?world_id=${worldId}`) return response(200, opening);
    if (createdRun && path.startsWith(`/api/live/world-play-runs/v2/${createdRun}/content?`)) {
      return response(200, { schema_version: "dmb_world_play_run_content_v1", world_id: worldId, run_id: createdRun,
        origin: { playable_artifact_id: documentId, playable_revision: 1, playable_work_revision_id: revisionId, playable_content_sha256: digest },
        source: "pinned", edition_revision: 0, edition_revision_id: null, markdown, content_sha256: digest,
        structure_sha256: digest, committed_at: record.created_at, observed_run_revision: 1 });
    }
    return response(404, { detail: "Not found" });
  });
  vi.stubGlobal("fetch", fetchMock);
  window.history.replaceState({}, "", route === "plan" ? `/plan?world=${worldId}&documentId=${documentId}` : "/play");
  render(<App />);
  if (route === "plan") {
    const play = await screen.findByTestId("world-plan-start-play", {}, { timeout: 10000 });
    await waitFor(() => expect(play).toBeEnabled());
    fireEvent.click(play);
  } else {
    const start = await screen.findByTestId("play-start-run-submit", {}, { timeout: 10000 });
    await waitFor(() => expect(start).toBeEnabled());
    expect(screen.getByRole("heading", { name: record.title })).toBeVisible();
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/world-plans?"))).toBe(false);
    expect(fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/committed-revision"))).toHaveLength(1);
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === "PUT")).toBe(false);
    fireEvent.click(start);
  }
  expect(await screen.findByTestId("play-surface-ready")).toBeVisible();
  const requests = fetchMock.mock.calls.filter(([url, init]) => init?.method === "PUT" && runPath.test(String(url)));
  expect(requests).toHaveLength(1);
  const [request] = requests;
  expect(new Headers(request?.[1]?.headers).get("X-DMB-Index-Graph-CSRF")).toBe("guest-csrf");
  expect(window.location.pathname).toBe("/adventure");
  const params = new URLSearchParams(window.location.search);
  expect(params.get("mode")).toBe("run");
  expect(params.get("run")).toBe(createdRun);
}, 20000);
