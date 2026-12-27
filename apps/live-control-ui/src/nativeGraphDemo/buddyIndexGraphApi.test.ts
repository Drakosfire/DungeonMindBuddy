import { describe, expect, it, vi } from "vitest";
import { createBuddyIndexGraphApi } from "./buddyIndexGraphApi";
import type { NativeGraph, NativePrepareRequest } from "./nativeGraphDemoApi";

const graph: NativeGraph = {
  world_id: "private-space-1",
  revision_id: "revision-1",
  graph_sha256: "sha256:graph-1",
  nodes: [],
  edges: [],
  storage: "postgres",
  limitations: ["Event typing is not available in this native profile."],
  capabilities: { create: true, connect: true, rename: false, delete: false, object_kinds: ["person", "location"] },
};

function jsonResponse(value: unknown, status = 200): Response {
  return new Response(JSON.stringify(value), { status, headers: { "Content-Type": "application/json" } });
}

describe("Buddy index graph API", () => {
  it("rotates the session token when the guest resets", async () => {
    const calls: Array<{ path: string; init?: RequestInit }> = [];
    const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      calls.push({ path, init });
      if (path.endsWith("/session")) return jsonResponse({ csrf_token: "before" });
      if (path.endsWith("/reset")) return jsonResponse({ csrf_token: "after" });
      if (path.endsWith("/prepare")) return jsonResponse({ status: "prepared", operation_id: "op-1", parent_revision_id: "revision-1", review: { summary: "Create Mira." } });
      return jsonResponse(graph);
    });
    const api = createBuddyIndexGraphApi({ fetcher });
    await api.readGraph();
    await api.reset();
    await api.prepare({ operation_id: "op-1", expected_revision_id: "revision-1", kind: "create_object", name: "Mira", object_kind: "person" });
    expect(new Headers(calls.find(({ path }) => path.endsWith("/reset"))?.init?.headers).get("X-DMB-Index-Graph-CSRF")).toBe("before");
    expect(new Headers(calls.find(({ path }) => path.endsWith("/prepare"))?.init?.headers).get("X-DMB-Index-Graph-CSRF")).toBe("after");
  });
  it("bootstraps one same-origin session, then uses the scoped routes and mutation CSRF header", async () => {
    const calls: Array<{ path: string; init?: RequestInit }> = [];
    const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      calls.push({ path, init });
      if (path.endsWith("/session")) return jsonResponse({ csrf_token: "csrf-private" });
      if (path.endsWith("/graph")) return jsonResponse(graph);
      if (path.endsWith("/prepare")) return jsonResponse({
        status: "prepared", operation_id: "op-1", parent_revision_id: graph.revision_id, review: { summary: "Create Mira." },
      });
      if (path.endsWith("/confirm")) return jsonResponse({ status: "committed", graph });
      return jsonResponse({ status: "not_found", operation_id: "op/one" });
    });
    const api = createBuddyIndexGraphApi({ fetcher });

    await api.readGraph();
    await api.prepare({
      operation_id: "op-1",
      expected_revision_id: graph.revision_id,
      kind: "create_object",
      name: "Mira",
      object_kind: "person",
    });
    await api.confirm("op-1");
    await api.readOperation("op/one");

    expect(calls.map(({ path }) => path)).toEqual([
      "/api/live/index-graph/session",
      "/api/live/index-graph/graph",
      "/api/live/index-graph/prepare",
      "/api/live/index-graph/confirm",
      "/api/live/index-graph/operations/op%2Fone",
    ]);
    expect(calls[0]?.init).toMatchObject({ method: "POST", credentials: "same-origin", cache: "no-store", redirect: "error" });
    expect(new Headers(calls[0]?.init?.headers).has("X-DMB-Index-Graph-CSRF")).toBe(false);
    for (const index of [1, 4]) {
      expect(calls[index]?.init).toMatchObject({ credentials: "same-origin", cache: "no-store", redirect: "error" });
      expect(new Headers(calls[index]?.init?.headers).has("X-DMB-Index-Graph-CSRF")).toBe(false);
    }
    for (const index of [2, 3]) {
      expect(calls[index]?.init?.method).toBe("POST");
      expect(new Headers(calls[index]?.init?.headers).get("X-DMB-Index-Graph-CSRF")).toBe("csrf-private");
      expect(new Headers(calls[index]?.init?.headers).get("Content-Type")).toBe("application/json");
    }
    expect(calls[2]?.init?.body).toBe(JSON.stringify({
      operation_id: "op-1", expected_revision_id: graph.revision_id, kind: "create_object", name: "Mira", object_kind: "person",
    }));
    expect(calls[3]?.init?.body).toBe(JSON.stringify({ operation_id: "op-1" }));
    expect(calls.every(({ path }) => !path.includes("csrf-private"))).toBe(true);
  });

  it("shares concurrent session bootstrap and keeps graph response validation", async () => {
    let resolveSession!: (response: Response) => void;
    const sessionWait = new Promise<Response>((resolve) => { resolveSession = resolve; });
    const fetcher = vi.fn(async (input: RequestInfo | URL) => String(input).endsWith("/session")
      ? sessionWait
      : jsonResponse({ ...graph, capabilities: undefined }));
    const api = createBuddyIndexGraphApi({ fetcher });

    const first = api.readGraph();
    const second = api.readGraph();
    await Promise.resolve();
    expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/session"))).toHaveLength(1);
    resolveSession(jsonResponse({ csrf_token: "csrf-private" }));

    await expect(Promise.all([first, second])).rejects.toMatchObject({ code: "invalid_response" });
    expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/graph"))).toHaveLength(2);
  });

  it("negotiates a verified save scoped to the displayed guest World and exact draft", async () => {
    const operation: NativePrepareRequest = {
      operation_id: "op-1", expected_revision_id: graph.revision_id,
      kind: "create_object", name: "Mira", object_kind: "person",
    };
    const receipt = {
      schema: "dmb_guest_graph_change_v1", world_id: graph.world_id,
      status: "committed", operation_id: operation.operation_id,
      change: {
        kind: "create_object", created_node_id: "entity:mira", expected_revision_id: graph.revision_id,
        committed_revision_id: "revision-3", verified_revision_id: "revision-3",
      },
      display_patch: { node: { id: "entity:mira", name: "Mira", kind: "person" }, node_position: 0 },
    };
    let reply: unknown = receipt;
    const fetcher = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const path = String(input);
      if (path.endsWith("/session")) return jsonResponse({ csrf_token: "csrf-private" });
      if (path.endsWith("/graph")) return jsonResponse(graph);
      return jsonResponse(reply);
    });
    const api = createBuddyIndexGraphApi({ fetcher });
    await api.readGraph();

    const expected = { status: "verified_change", operation_id: operation.operation_id, world_id: graph.world_id,
      change: receipt.change, guest_display_patch: receipt.display_patch };
    await expect(api.confirmChange!(operation)).resolves.toEqual(expected);
    await expect(api.readChange!(operation)).resolves.toEqual(expected);
    expect(fetcher.mock.calls.slice(2).map(([path]) => path)).toEqual([
      "/api/live/index-graph/confirm", "/api/live/index-graph/operations/read",
    ]);
    for (const [, init] of fetcher.mock.calls.slice(2)) {
      expect(init?.method).toBe("POST");
      expect(init?.body).toBe(JSON.stringify({ operation_id: operation.operation_id, draft: operation }));
      expect(new Headers(init?.headers).get("X-Buddy-Graph-Response")).toBe("change-v1");
      expect(new Headers(init?.headers).get("X-Buddy-Graph-Display")).toBe("name-keys-v1");
      expect(new Headers(init?.headers).get("X-DMB-Index-Graph-CSRF")).toBe("csrf-private");
    }

    for (const invalid of [
      { ...receipt, world_id: "" },
      { ...receipt, operation_id: "other-operation" },
      { ...receipt, change: { ...receipt.change, expected_revision_id: "other-parent" } },
      { ...receipt, change: { ...receipt.change, verified_revision_id: "revision-4" } },
    ]) {
      reply = invalid;
      await expect(api.readChange!(operation)).rejects.toMatchObject({ code: "invalid_response" });
    }

    reply = { status: "committed", operation_id: operation.operation_id, graph: { ...graph, revision_id: "revision-3" } };
    await expect(api.confirmChange!(operation)).resolves.toEqual(reply);
    await expect(api.readChange!(operation)).resolves.toEqual(reply);
  });

  it("keeps the new guest receipt usable when a Graph read from before reset completes last", async () => {
    const newGraph = { ...graph, world_id: "replacement-world", revision_id: "replacement-revision" };
    let resolveOldGraph!: (response: Response) => void;
    const oldGraph = new Promise<Response>(resolve => { resolveOldGraph = resolve; });
    const operation: NativePrepareRequest = {
      operation_id: "op-2", expected_revision_id: newGraph.revision_id, kind: "create_object", name: "Mira", object_kind: "person",
    };
    let reads = 0;
    let oldRequestStarted!: () => void;
    const oldRequest = new Promise<void>(resolve => { oldRequestStarted = resolve; });
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/session")) return jsonResponse({ csrf_token: "before" });
      if (path.endsWith("/reset")) return jsonResponse({ csrf_token: "after" });
      if (path.endsWith("/graph")) {
        reads += 1;
        if (reads === 1) return jsonResponse(graph);
        if (reads === 2) {
          oldRequestStarted();
          return oldGraph;
        }
        return jsonResponse(newGraph);
      }
      return jsonResponse({
        schema: "dmb_guest_graph_change_v1", world_id: newGraph.world_id, operation_id: operation.operation_id,
        status: "committed", change: {
          kind: "create_object", expected_revision_id: newGraph.revision_id, created_node_id: "entity:mira",
          committed_revision_id: "replacement-saved", verified_revision_id: "replacement-saved",
        },
      });
    });
    const api = createBuddyIndexGraphApi({ fetcher });
    await api.readGraph();
    const pending = api.readGraph();
    await oldRequest;
    await api.reset();
    expect(await api.readGraph()).toEqual(newGraph);
    resolveOldGraph(jsonResponse(graph));
    await pending;
    await expect(api.confirmChange!(operation)).resolves.toMatchObject({
      status: "verified_change", world_id: newGraph.world_id, operation_id: operation.operation_id,
    });
  });

  it("does not send a graph request or mutation when session bootstrap fails", async () => {
    const fetcher = vi.fn(async (input: RequestInfo | URL) => String(input).endsWith("/session")
      ? jsonResponse({ error: "Local guest graph is unavailable.", code: "index_graph_unavailable" }, 503)
      : jsonResponse(graph));
    const api = createBuddyIndexGraphApi({ fetcher });

    await expect(api.readGraph()).rejects.toMatchObject({ code: "index_graph_unavailable", status: 503 });
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(String(fetcher.mock.calls[0]?.[0])).toBe("/api/live/index-graph/session");
  });

  it("does not replay an unknown mutation after an auth failure; a later explicit read can resume", async () => {
    let prepareCalls = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith("/session")) return jsonResponse({ csrf_token: `csrf-${fetcher.mock.calls.filter(([url]) => String(url).endsWith("/session")).length}` });
      if (path.endsWith("/prepare")) {
        prepareCalls += 1;
        return jsonResponse({ error: "The session expired.", code: "session_expired" }, 401);
      }
      return jsonResponse({ status: "not_found", operation_id: "op-1" });
    });
    const api = createBuddyIndexGraphApi({ fetcher });
    const request = { operation_id: "op-1", expected_revision_id: "revision-1", kind: "create_object" as const, name: "Mira", object_kind: "person" as const };

    await expect(api.prepare(request)).rejects.toMatchObject({ code: "session_expired", status: 401 });
    expect(prepareCalls).toBe(1);
    expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/session"))).toHaveLength(1);

    await api.readOperation("op-1");
    expect(prepareCalls).toBe(1);
    expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/session"))).toHaveLength(2);
    const readCall = fetcher.mock.calls.find(([path]) => String(path).endsWith("/operations/op-1"));
    expect(readCall?.[1]?.method).toBeUndefined();
  });

  it("fails closed on an invalid session body and transport loss", async () => {
    const malformed = createBuddyIndexGraphApi({ fetcher: vi.fn(async () => jsonResponse({ csrf_token: " " })) });
    await expect(malformed.readGraph()).rejects.toMatchObject({ code: "network_error" });

    const disconnected = createBuddyIndexGraphApi({ fetcher: vi.fn(async () => { throw new Error("connection refused"); }) });
    await expect(disconnected.readGraph()).rejects.toMatchObject({ code: "network_error" });
  });
});
