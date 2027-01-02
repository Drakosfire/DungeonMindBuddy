import { describe, expect, it, vi } from "vitest";
import { NativeGraphDemoApiError } from "./nativeGraphDemoApi";
import { createManagedNativeGraphApi } from "./managedNativeGraphApi";

const authHarness = vi.hoisted(() => ({ fetch: vi.fn(), generation: vi.fn(() => 0) }));
vi.mock("../api/liveApi", () => ({
  authenticatedApiFetch: authHarness.fetch,
  getNativeGraphAccessGeneration: authHarness.generation,
}));

const nativeGraph = {
  world_id: "native-world-1",
  revision_id: "revision-1",
  graph_sha256: "sha256:graph-1",
  nodes: [{ id: "entity:lina", name: "Lina", kind: "person" }],
  edges: [],
  storage: "postgres",
  limitations: [],
  capabilities: { create: true, connect: true, rename: false, delete: false, object_kinds: ["person", "location"] },
  completeness: {
    status: "complete",
    listed_entities: 1,
    omitted_entities: 0,
    unexamined_entities: 0,
    listed_assertions: 0,
    omitted_assertions: 0,
    unexamined_assertions: 0,
    reasons: [],
  },
};

function envelope(overrides: Record<string, unknown> = {}) {
  return {
    schema: "dmb_native_graph_explorer_v1",
    managed_world_id: "managed-a",
    native_world_id: "native-world-1",
    binding_version: 1,
    graph: nativeGraph,
    ...overrides,
  };
}

function response(value: unknown, status = 200): Response {
  return new Response(JSON.stringify(value), { status, headers: { "Content-Type": "application/json" } });
}

function graphEnvelope(revisionId: string) {
  return envelope({ graph: { ...nativeGraph, revision_id: revisionId } });
}

function entityDetail(scope: unknown) {
  return {
    schema: "dmb_native_graph_entity_v1",
    scope,
    entity: {
      found: true,
      assertions: [],
      evidence: [],
      completeness: { status: "complete", reason: null },
    },
  };
}

describe("managed native graph API", () => {
  it.each(["headers", "body"] as const)("recovers the retained Graph after losing %s", async loss => {
    vi.useFakeTimers();
    try {
      const interrupted = response(envelope());
      vi.spyOn(interrupted, "json").mockRejectedValue(new TypeError("Failed to fetch"));
      const fetcher = vi.fn<(path: RequestInfo | URL, init?: RequestInit) => Promise<Response>>();
      if (loss === "headers") fetcher.mockRejectedValueOnce(new TypeError("Failed to fetch"));
      else fetcher.mockResolvedValueOnce(interrupted);
      fetcher.mockResolvedValueOnce(new Response(null, { status: 202 }))
        .mockResolvedValueOnce(response(envelope()));
      const { api } = createManagedNativeGraphApi("managed-a", {
        fetcher, recoverInterruptedOverview: true,
      });

      const checked = expect(api.readGraph()).resolves.toMatchObject(nativeGraph);
      await vi.advanceTimersByTimeAsync(1_200);
      await checked;
      expect(fetcher.mock.calls.map(([, init]) => JSON.parse(String(init?.body)))).toEqual([
        { managed_world_id: "managed-a", compact: true },
        { managed_world_id: "managed-a", compact: true, retained_only: true },
        { managed_world_id: "managed-a", compact: true, retained_only: true },
      ]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("sends a single JSON content type through hosted transport when recovering Graph", async () => {
    const { authenticatedApiFetch } = await import("../api/liveTransport");
    vi.stubGlobal("window", { location: new URL("https://buddy.example/"), document: window.document });
    vi.useFakeTimers();
    const fetch = vi.spyOn(globalThis, "fetch")
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce(response(envelope()));
    try {
      const { api } = createManagedNativeGraphApi("managed-a", {
        fetcher: async (path, init) => (await authenticatedApiFetch(String(path), init)).response,
        recoverInterruptedOverview: true,
      });

      const checked = expect(api.readGraph()).resolves.toMatchObject(nativeGraph);
      await vi.advanceTimersByTimeAsync(300);
      await checked;
      expect(fetch).toHaveBeenCalledTimes(2);
      const recovery = fetch.mock.calls[1]?.[1];
      expect(new Headers(recovery?.headers).get("content-type")).toBe("application/json");
      expect(JSON.parse(String(recovery?.body))).toMatchObject({ retained_only: true });
    } finally {
      fetch.mockRestore();
      vi.useRealTimers();
      vi.unstubAllGlobals();
    }
  });

  it("recovers the newest retained display after losing an update to an older canvas", async () => {
    vi.useFakeTimers();
    try {
      const prior = response(graphEnvelope("old-revision"));
      const oldValidator = "a".repeat(64);
      const oldProof = "b".repeat(64);
      prior.headers.set("X-Buddy-Graph-Projection", oldValidator);
      prior.headers.set("X-Buddy-Graph-Revalidation", oldProof);
      const updated = response(graphEnvelope("new-revision"));
      updated.headers.set("X-Buddy-Graph-Projection", "c".repeat(64));
      const fetcher = vi.fn<(path: RequestInfo | URL, init?: RequestInit) => Promise<Response>>()
        .mockResolvedValueOnce(prior)
        .mockRejectedValueOnce(new TypeError("Failed to fetch"))
        .mockResolvedValueOnce(updated);
      const projectionReuse = {};
      const { api } = createManagedNativeGraphApi("managed-a", {
        fetcher, projectionReuse, recoverInterruptedOverview: true,
      });

      await expect(api.readGraph()).resolves.toMatchObject({ revision_id: "old-revision" });
      const checked = expect(api.readGraph()).resolves.toMatchObject({ revision_id: "new-revision" });
      await vi.advanceTimersByTimeAsync(300);
      await checked;
      const originalHeaders = new Headers(fetcher.mock.calls[1]?.[1]?.headers);
      expect(originalHeaders.get("X-Buddy-Graph-Projection")).toBe(oldValidator);
      expect(originalHeaders.get("X-Buddy-Graph-Revalidation")).toBe(oldProof);
      const recovery = fetcher.mock.calls[2]?.[1];
      const recoveryHeaders = new Headers(recovery?.headers);
      expect(recoveryHeaders.get("X-Buddy-Graph-Projection")).toBe("1");
      expect(recoveryHeaders.has("X-Buddy-Graph-Revalidation")).toBe(false);
      expect(JSON.parse(String(recovery?.body))).toMatchObject({ retained_only: true });
    } finally {
      vi.useRealTimers();
    }
  });

  it.each(["caller", "client", "account"] as const)("stops Graph recovery when the %s changes", async boundary => {
    vi.useFakeTimers();
    try {
      const controller = new AbortController();
      const fetcher = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
      const client = createManagedNativeGraphApi("managed-a", { fetcher, recoverInterruptedOverview: true });
      const checked = expect(client.api.readGraph(controller.signal)).rejects.toMatchObject({ code: "network_error" });
      await vi.advanceTimersByTimeAsync(0);
      if (boundary === "caller") controller.abort();
      if (boundary === "client") client.invalidate();
      if (boundary === "account") authHarness.generation.mockReturnValue(1);
      await vi.advanceTimersByTimeAsync(300);
      await checked;
      expect(fetcher).toHaveBeenCalledOnce();
    } finally {
      authHarness.generation.mockReturnValue(0);
      vi.useRealTimers();
    }
  });

  it("stops recovering a superseded overview read", async () => {
    vi.useFakeTimers();
    try {
      const fetcher = vi.fn().mockRejectedValueOnce(new TypeError("Failed to fetch")).mockResolvedValueOnce(response(envelope()));
      const { api } = createManagedNativeGraphApi("managed-a", { fetcher, recoverInterruptedOverview: true });
      const interrupted = expect(api.readGraph()).rejects.toMatchObject({ code: "network_error" });
      await vi.advanceTimersByTimeAsync(0);
      await expect(api.readGraph()).resolves.toMatchObject(nativeGraph);
      await vi.advanceTimersByTimeAsync(300);
      await interrupted;
      expect(fetcher).toHaveBeenCalledTimes(2);
    } finally {
      vi.useRealTimers();
    }
  });

  it("ignores a retained response when a newer read started while the probe was in flight", async () => {
    vi.useFakeTimers();
    try {
      let finishProbe!: (response: Response) => void;
      let finishNewer!: (response: Response) => void;
      const probe = new Promise<Response>(resolve => { finishProbe = resolve; });
      const newer = new Promise<Response>(resolve => { finishNewer = resolve; });
      const fetcher = vi.fn<(path: RequestInfo | URL, init?: RequestInit) => Promise<Response>>()
        .mockRejectedValueOnce(new TypeError("Failed to fetch"))
        .mockReturnValueOnce(probe)
        .mockReturnValueOnce(newer);
      const { api } = createManagedNativeGraphApi("managed-a", { fetcher, recoverInterruptedOverview: true });
      const interrupted = expect(api.readGraph()).rejects.toMatchObject({ code: "network_error" });
      await vi.advanceTimersByTimeAsync(300);
      expect(fetcher).toHaveBeenCalledTimes(2);
      const latest = expect(api.readGraph()).resolves.toMatchObject({ revision_id: "latest" });
      finishProbe(response(graphEnvelope("older")));
      await interrupted;
      finishNewer(response(graphEnvelope("latest")));
      await latest;
    } finally {
      vi.useRealTimers();
    }
  });

  it("ends retained-only polling after its budget without starting another full read", async () => {
    vi.useFakeTimers();
    try {
      const fetcher = vi.fn<(path: RequestInfo | URL, init?: RequestInit) => Promise<Response>>()
        .mockRejectedValueOnce(new TypeError("Failed to fetch"))
        .mockImplementation(async () => new Response(null, { status: 202 }));
      const { api } = createManagedNativeGraphApi("managed-a", { fetcher, recoverInterruptedOverview: true });
      const checked = expect(api.readGraph()).rejects.toMatchObject({ code: "network_error" });
      await vi.advanceTimersByTimeAsync(12_000);
      await checked;
      expect(fetcher).toHaveBeenCalledTimes(7);
      expect(fetcher.mock.calls.slice(1).every(([, init]) => JSON.parse(String(init?.body)).retained_only === true)).toBe(true);
    } finally {
      vi.useRealTimers();
    }
  });

  it("surfaces denial from the recovery read and leaves exact reads on their existing path", async () => {
    vi.useFakeTimers();
    try {
      const fetcher = vi.fn()
        .mockRejectedValueOnce(new TypeError("Failed to fetch"))
        .mockResolvedValueOnce(response({ detail: { code: "world_access_forbidden", message: "Access denied" } }, 403))
        .mockRejectedValueOnce(new TypeError("Failed to fetch"));
      const { api } = createManagedNativeGraphApi("managed-a", { fetcher, recoverInterruptedOverview: true });
      const checked = expect(api.readGraph()).rejects.toMatchObject({ status: 403, code: "world_access_forbidden" });
      await vi.advanceTimersByTimeAsync(300);
      await checked;
      await expect(api.readGraph(undefined, { exact: true })).rejects.toMatchObject({ code: "network_error" });
      expect(fetcher).toHaveBeenCalledTimes(3);
    } finally {
      vi.useRealTimers();
    }
  });

  it("checks the World and connection bounds on the startup sample", async () => {
    const preview = {
      scope: {
        managed_world_id: "managed-a", native_world_id: "native-world-1", binding_version: 1,
        scope_mode: "world", campaign_id: null, revision_id: "revision-1",
      },
      connections: [{
        id: "edge:stays", predicate: "stays_at",
        source: { id: "entity:lina", label: "Lina" },
        target: { id: "entity:inn", label: "Lantern Inn" },
      }],
    };
    const fetcher = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>()
      .mockResolvedValueOnce(response(preview))
      .mockResolvedValueOnce(response({ ...preview, scope: { ...preview.scope, managed_world_id: "managed-b" } }))
      .mockResolvedValueOnce(response({ ...preview, connections: Array.from({ length: 9 }, () => preview.connections[0]) }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    const { api } = createManagedNativeGraphApi("managed-a", { fetcher });
    const signal = new AbortController().signal;
    await expect(api.readRecentConnections!(signal)).resolves.toEqual(preview);
    expect(fetcher.mock.calls[0]?.[0]).toBe("/api/live/native-graph-explorer/recent-connections");
    await expect(api.readRecentConnections!(signal)).rejects.toBeInstanceOf(NativeGraphDemoApiError);
    await expect(api.readRecentConnections!(signal)).rejects.toBeInstanceOf(NativeGraphDemoApiError);
    await expect(api.readRecentConnections!(signal)).resolves.toBeNull();
  });

  it("opens one current record without a canvas and rejects a different returned object", async () => {
    const scope = {
      managed_world_id: "managed-a", native_world_id: "native-world-1", binding_version: 1,
      scope_mode: "world", campaign_id: null, revision_id: "revision-1",
    };
    const detail = entityDetail(scope);
    const identity = { space_id: scope.native_world_id, revision_id: scope.revision_id, entity_id: "entity:lina" };
    const fetcher = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>()
      .mockResolvedValueOnce(response({ ...detail, entity: { ...detail.entity, identity } }))
      .mockResolvedValueOnce(response({ ...detail, entity: { ...detail.entity, identity: { ...identity, entity_id: "entity:other" } } }));
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    const signal = new AbortController().signal;
    await expect(client.api.inspectCurrentNode?.("entity:lina", signal)).resolves.toMatchObject({ scope });
    expect(fetcher.mock.calls[0]?.[0]).toBe("/api/live/native-graph-inspection/read");
    expect(JSON.parse(String(fetcher.mock.calls[0]?.[1]?.body))).toEqual({
      resolve: "current_record",
      scope: { managed_world_id: "managed-a", scope_mode: "world", campaign_id: null },
      selection: { kind: "entity", entity_id: "entity:lina" },
    });
    await expect(client.api.inspectCurrentNode?.("entity:lina", signal)).rejects.toMatchObject({
      code: "invalid_managed_world_response",
    });
  });

  it("pins indexed matches without binding the canvas and then checks the loaded binding", async () => {
    const scope = {
      managed_world_id: "managed-a", native_world_id: nativeGraph.world_id, binding_version: 1,
      revision_id: nativeGraph.revision_id, scope_mode: "world", campaign_id: null,
    };
    const matches = [{ node_id: "entity:lina", label: "Lina" }];
    const fetcher = vi.fn()
      .mockResolvedValueOnce(response({ scope: { ...scope, managed_world_id: "managed-b" }, matches }))
      .mockResolvedValueOnce(response({ scope, matches }))
      .mockResolvedValueOnce(response(envelope({ binding_version: 2 })))
      .mockResolvedValueOnce(response({ scope, matches }))
      .mockResolvedValueOnce(response({ scope: { ...scope, binding_version: 2 }, matches }));
    const { api } = createManagedNativeGraphApi("managed-a", { fetcher });
    const signal = new AbortController().signal;
    await expect(api.findObjects!("Lina", signal)).rejects.toBeInstanceOf(NativeGraphDemoApiError);
    await expect(api.findObjects!("Lina", signal)).resolves.toEqual([{
      schema: "dmb_authored_graph_reference_v1", managed_world_id: "managed-a",
      native_world_id: nativeGraph.world_id, binding_version: 1, graph_revision: nativeGraph.revision_id,
      node_id: "entity:lina", label: "Lina",
    }]);
    await expect(api.readGraph()).resolves.toMatchObject(nativeGraph);
    await expect(api.findObjects!("Lina", signal)).rejects.toBeInstanceOf(NativeGraphDemoApiError);
    await expect(api.findObjects!("Lina", signal)).resolves.toEqual([expect.objectContaining({ binding_version: 2 })]);
    expect(fetcher.mock.calls[1][0]).toBe("/api/live/native-graph-explorer/find");
    expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({ managed_world_id: "managed-a", query: "Lina" });
  });

  it("uses compact Add context without fetching a canvas and refuses cold Connect", async () => {
    const operationId = "4a4a77ef-4182-4050-86cf-e9c7e06935f8";
    const fetcher = vi.fn()
      .mockResolvedValueOnce(response({
        schema: "dmb_native_graph_create_context_v1",
        managed_world_id: "managed-a", native_world_id: nativeGraph.world_id, binding_version: 1,
        revision_id: nativeGraph.revision_id, capabilities: nativeGraph.capabilities,
      }))
      .mockResolvedValueOnce(response(envelope({
        graph: undefined, status: "prepared", operation_id: operationId,
        parent_revision_id: nativeGraph.revision_id, review: { summary: "Create Mira." },
      })));
    const { api } = createManagedNativeGraphApi("managed-a", { fetcher });
    const context = await api.readCreateContext!();
    const operation = { operation_id: operationId, expected_revision_id: context.revision_id };

    await expect(api.prepare({
      ...operation, kind: "connect", source_id: "entity:lina", target_id: "entity:place", predicate: "visits",
    })).rejects.toBeInstanceOf(NativeGraphDemoApiError);
    await expect(api.prepare({
      ...operation, kind: "create_object", object_kind: "person", name: "Mira",
    })).resolves.toMatchObject({ status: "prepared", operation_id: operationId });
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual([
      "/api/live/native-graph-explorer/create-context", "/api/live/native-graph-explorer/prepare",
    ]);
    expect(JSON.parse(fetcher.mock.calls[1][1].body)).toMatchObject({
      managed_world_id: "managed-a", native_world_id: nativeGraph.world_id,
      binding_version: 1, expected_revision_id: nativeGraph.revision_id,
    });
  });

  it("rejects Add context from another managed World", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(response({
      schema: "dmb_native_graph_create_context_v1",
      managed_world_id: "managed-b", native_world_id: nativeGraph.world_id, binding_version: 1,
      revision_id: nativeGraph.revision_id, capabilities: nativeGraph.capabilities,
    }));
    const { api } = createManagedNativeGraphApi("managed-a", { fetcher });
    await expect(api.readCreateContext!()).rejects.toBeInstanceOf(NativeGraphDemoApiError);
  });

  it("keeps the newer display projection when the earlier canvas response is delayed", async () => {
    let releaseOld!: (value: Response) => void;
    const olderResponse = new Promise<Response>(resolve => { releaseOld = resolve; });
    const newerValidator = "d".repeat(64);
    const newer = response(graphEnvelope("revision-2"));
    newer.headers.set("X-Buddy-Graph-Projection", newerValidator);
    const older = response(envelope());
    older.headers.set("X-Buddy-Graph-Projection", "a".repeat(64));
    const fetcher = vi.fn().mockReturnValueOnce(olderResponse).mockResolvedValueOnce(newer)
      .mockResolvedValueOnce(new Response(null, { status: 204, headers: { "X-Buddy-Graph-Projection": newerValidator } }));
    const { api } = createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse: {} });

    const initial = api.readGraph();
    const current = await api.readGraph();
    expect(current.revision_id).toBe("revision-2");
    releaseOld(older);
    expect(await initial).toBe(current);
    expect(await api.readGraph()).toBe(current);
    expect(new Headers(fetcher.mock.calls[2][1].headers).get("X-Buddy-Graph-Projection")).toBe(newerValidator);
  });

  it("does not serialize cold, revalidated or new revision snapshots", async () => {
    const validator = "c".repeat(64);
    const headers = { "X-Buddy-Graph-Projection": validator };
    const full = response(envelope());
    full.headers.set("X-Buddy-Graph-Projection", validator);
    const fetcher = vi.fn()
      .mockResolvedValueOnce(full)
      .mockResolvedValueOnce(new Response(null, { status: 204, headers }))
      .mockResolvedValueOnce(new Response(null, { status: 204, headers }))
      .mockResolvedValueOnce(response(graphEnvelope("revision-2")));
    const projectionReuse = {};
    const first = createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse });
    const stringify = vi.spyOn(JSON, "stringify");
    try {
      const graph = await first.api.readGraph();
      const refreshed = await first.api.readGraph();
      first.invalidate();
      const second = createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse });
      const reopened = await second.api.readGraph();
      const updated = await second.api.readGraph();
      const copies = stringify.mock.calls.filter(([value]) => value === graph || value === updated);
      expect(copies).toHaveLength(0);
      expect(refreshed).toBe(graph);
      expect(reopened).toBe(graph);
      expect(updated.revision_id).toBe("revision-2");
      expect(fetcher).toHaveBeenCalledTimes(4);
    } finally {
      stringify.mockRestore();
    }
  });

  it("does not revisit graph rows when the same snapshot is revalidated", async () => {
    const readNodeId = vi.fn(() => "entity:lina");
    const readEdgeId = vi.fn(() => "assertion:connection");
    const graph = {
      ...nativeGraph,
      nodes: [
        { get id() { return readNodeId(); }, name: "Lina", kind: "person" },
        { id: "entity:place", name: "Place", kind: "location" },
      ],
      edges: [{ get id() { return readEdgeId(); }, source_id: "entity:lina", target_id: "entity:place", predicate: "visits" }],
      completeness: { ...nativeGraph.completeness, listed_entities: 2, listed_assertions: 1 },
    };
    const projection = "a".repeat(64);
    const firstDisplay = "b".repeat(64);
    const renewedDisplay = "c".repeat(64);
    const full = Response.json(envelope(), { headers: {
      "X-Buddy-Graph-Projection": projection, "X-Buddy-Graph-Display": firstDisplay,
    } });
    vi.spyOn(full, "json").mockResolvedValue(envelope({ graph }));
    const reused = new Response(null, { status: 204, headers: {
      "X-Buddy-Graph-Projection": projection, "X-Buddy-Graph-Display": renewedDisplay,
    } });
    const operationId = "4a4a77ef-4182-4050-86cf-e9c7e06935f8";
    const fetcher = vi.fn()
      .mockResolvedValueOnce(full)
      .mockResolvedValueOnce(reused)
      .mockResolvedValueOnce(response(envelope({
        graph: undefined, operation_id: operationId, status: "unknown", message: "Check the saved outcome.",
      })));
    const { api } = createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse: {} });

    const original = await api.readGraph();
    expect(readNodeId).toHaveBeenCalled();
    expect(readEdgeId).toHaveBeenCalled();
    readNodeId.mockClear();
    readEdgeId.mockClear();

    expect(await api.readGraph()).toBe(original);
    expect(readNodeId).not.toHaveBeenCalled();
    expect(readEdgeId).not.toHaveBeenCalled();
    await api.confirmChange!({
      kind: "create_object", operation_id: operationId, expected_revision_id: "revision-1",
      name: "New object", object_kind: "person",
    });
    expect(new Headers(fetcher.mock.calls[2][1].headers).get("X-Buddy-Graph-Display")).toBe(renewedDisplay);
  });

  it("retains the frozen snapshot when an equivalent full reply supplies the validator", async () => {
    const headers = { "X-Buddy-Graph-Projection": "d".repeat(64) };
    const fetcher = vi.fn()
      .mockResolvedValueOnce(response(envelope()))
      .mockResolvedValueOnce(Response.json(envelope(), { headers }))
      .mockResolvedValueOnce(new Response(null, { status: 204, headers }));
    const projectionReuse = {};
    const client = createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse });
    const graph = await client.api.readGraph();
    expect(await client.api.readGraph()).toBe(graph);
    client.invalidate();
    const next = createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse });
    expect(await next.api.readGraph()).toBe(graph);
  });

  it("keeps revalidation paired with the retained projection across clients", async () => {
    const header = "X-Buddy-Graph-Revalidation";
    const validator = "a".repeat(64);
    const headers = { "X-Buddy-Graph-Projection": validator };
    const proof = "b".repeat(64);
    const renewed = "c".repeat(64);
    const fetcher = vi.fn()
      .mockResolvedValueOnce(Response.json(envelope(), { headers: { ...headers, [header]: proof } }))
      .mockResolvedValueOnce(new Response(null, { status: 204, headers: { ...headers, [header]: renewed } }))
      .mockResolvedValueOnce(new Response(null, { status: 204, headers }))
      .mockResolvedValueOnce(Response.json(graphEnvelope("revision-2")));
    const projectionReuse = {};
    const first = createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse });
    const base = await first.api.readGraph();
    first.invalidate();
    const reopened = createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse });
    expect(await reopened.api.readGraph()).toBe(base);
    expect(await reopened.api.readGraph()).toBe(base);
    await reopened.api.readGraph();
    expect(fetcher.mock.calls.map(([, init]) => new Headers(init.headers).get(header)))
      .toEqual([null, proof, renewed, null]);
  });

  it("rejects a bodyless response with a different validator or World", async () => {
    const validator = "a".repeat(64);
    const full = response(envelope());
    full.headers.set("X-Buddy-Graph-Projection", validator);
    const empty = (digest: string) => new Response(null, {
      status: 204, headers: { "X-Buddy-Graph-Projection": digest },
    });
    const fetcher = vi.fn()
      .mockResolvedValueOnce(full)
      .mockResolvedValueOnce(empty("b".repeat(64)))
      .mockResolvedValueOnce(empty(validator));
    const projectionReuse = {};
    await createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse }).api.readGraph();
    await expect(createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse }).api.readGraph())
      .rejects.toMatchObject({ code: "invalid_managed_world_response" });
    await expect(createManagedNativeGraphApi("managed-b", { fetcher, projectionReuse }).api.readGraph())
      .rejects.toMatchObject({ code: "invalid_managed_world_response" });
  });

  it("does not use a matching confirmation after its admitted response becomes stale", async () => {
    const validator = "a".repeat(64);
    const full = response(envelope());
    full.headers.set("X-Buddy-Graph-Projection", validator);
    const stale = new Response(null, { status: 204, headers: { "X-Buddy-Graph-Projection": validator } });
    const consume = vi.spyOn(stale, "arrayBuffer").mockRejectedValueOnce(new Error("Session changed during this read."));
    const fetcher = vi.fn().mockResolvedValueOnce(full).mockResolvedValueOnce(stale);
    const projectionReuse = {};
    await createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse }).api.readGraph();

    await expect(createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse }).api.readGraph())
      .rejects.toThrow("Session changed during this read.");
    expect(consume).toHaveBeenCalledOnce();
  });

  it("reuses only equivalent snapshots from the same managed client", async () => {
    const changed = { ...nativeGraph, limitations: ["partial coverage"] };
    const fetcher = vi.fn()
      .mockResolvedValueOnce(response(envelope()))
      .mockResolvedValueOnce(response(envelope()))
      .mockResolvedValueOnce(response(envelope({ graph: changed })));
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    const first = await client.api.readGraph();
    await expect(client.api.readGraph()).resolves.toBe(first);
    const third = await client.api.readGraph();
    expect(third).not.toBe(first);
    expect(third.limitations).toEqual(changed.limitations);
    client.invalidate();
    await expect(client.api.readGraph()).rejects.toMatchObject({ code: "invalid_managed_world_response" });
  });

  it("consumes the wire body once and returns the decoded graph", async () => {
    const wireResponse = response(envelope());
    const parsed = envelope();
    const json = vi.spyOn(wireResponse, "json").mockResolvedValue(parsed);
    const clone = vi.spyOn(wireResponse, "clone");
    const client = createManagedNativeGraphApi("managed-a", { fetcher: vi.fn().mockResolvedValue(wireResponse) });

    await expect(client.api.readGraph()).resolves.toBe(parsed.graph);
    expect(json).toHaveBeenCalledTimes(1);
    expect(clone).not.toHaveBeenCalled();
  });

  it("preserves a prepare retry action only for the verified managed World and exact operation", async () => {
    const operationId = "4a4a77ef-4182-4050-86cf-e9c7e06935f8";
    const fetcher = vi.fn()
      .mockResolvedValueOnce(response(envelope()))
      .mockResolvedValueOnce(response(envelope({ graph: undefined, operation_id: operationId, status: "unknown", recovery_action: "retry_prepare" })))
      .mockResolvedValueOnce(response(envelope({ graph: undefined, managed_world_id: "another-world", operation_id: operationId, status: "unknown", recovery_action: "retry_prepare" })));
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    await client.api.readGraph();
    await expect(client.api.readOperation(operationId)).resolves.toMatchObject({ status: "unknown", recovery_action: "retry_prepare" });
    await expect(client.api.readOperation(operationId)).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    client.invalidate();
  });

  it("reads and validates a graph against the selected World and exact binding", async () => {
    const fetcher = vi.fn(async () => response(envelope()));
    const client = createManagedNativeGraphApi("managed-a", { fetcher });

    await expect(client.api.readGraph()).resolves.toMatchObject({
      world_id: "native-world-1",
      revision_id: "revision-1",
      completeness: { status: "complete", listed_entities: 1 },
    });
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls[0]?.[0]).toBe("/api/live/native-graph-explorer/graph");
    expect(JSON.parse(String(fetcher.mock.calls[0]?.[1]?.body))).toEqual({ managed_world_id: "managed-a", compact: true });
    expect(fetcher.mock.calls[0]?.[1]?.method).toBe("POST");
  });

  it("revalidates a current display and keeps exact reads separate", async () => {
    const packed = envelope({
      schema: "dmb_native_graph_current_display_v1",
      graph: {
        ...nativeGraph, graph_sha256: null, display_revision: nativeGraph.revision_id,
        nodes: [["entity:lina", "Lina", "person", null, ["dnd5e:npc"]]],
      },
    });
    const validator = "a".repeat(64);
    const revalidation = "b".repeat(64);
    const headers = { "X-Buddy-Graph-Projection": validator, "X-Buddy-Graph-Revalidation": revalidation };
    const fetcher = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>()
      .mockResolvedValueOnce(new Response(JSON.stringify(packed), { headers }))
      .mockResolvedValueOnce(new Response(null, { status: 204, headers }))
      .mockResolvedValueOnce(response(envelope()))
      .mockResolvedValueOnce(response(packed));
    const client = createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse: {} });
    const graph = await client.api.readGraph();
    expect(graph).toMatchObject({ graph_sha256: null, display_revision: nativeGraph.revision_id });
    await expect(client.api.readGraph()).resolves.toBe(graph);
    expect(new Headers(fetcher.mock.calls[1]?.[1]?.headers).get("X-Buddy-Graph-Revalidation")).toBe(revalidation);
    expect(new Headers(fetcher.mock.calls[0]?.[1]?.headers).get("X-Buddy-Graph-Current")).toBe("1");
    await expect(client.api.readGraph(undefined, { exact: true })).resolves.toMatchObject({
      graph_sha256: nativeGraph.graph_sha256,
    });
    expect(new Headers(fetcher.mock.calls[2]?.[1]?.headers).get("X-Buddy-Graph-Current")).toBeNull();
    await expect(client.api.readGraph(undefined, { exact: true })).rejects.toMatchObject({
      code: "invalid_managed_world_response",
    });
  });

  it("expands indexed Graph edges without losing recorded classifications", async () => {
    const packed = (target: number) => envelope({
      schema: "dmb_native_graph_explorer_compact_v1",
      graph: { ...nativeGraph, nodes: [
        ["entity:lina", "Lina", "person", null, ["dnd5e:person"]],
        ["entity:place", "Place", "location", [], ["dnd5e:location"]],
      ], edges: [["assertion:one", 0, target, "visits"]] },
    });
    const fetcher = vi.fn().mockResolvedValueOnce(response(packed(1)))
      .mockResolvedValueOnce(response(packed(2)));
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    await expect(client.api.readGraph()).resolves.toMatchObject({
      nodes: [
        { id: "entity:lina", presentation: { recorded_names: ["Lina"], classification_terms: ["dnd5e:person"] } },
        { id: "entity:place", presentation: { recorded_names: [], classification_terms: ["dnd5e:location"] } },
      ],
      edges: [{ id: "assertion:one", source_id: "entity:lina", target_id: "entity:place", predicate: "visits" }],
    });
    await expect(client.api.readGraph()).rejects.toMatchObject({ code: "invalid_managed_world_response" });
  });

  it.each([
    { nodes: [["", "Lina", "person", null, []]], edges: [] },
    { nodes: [["entity:lina", "Lina", "person", [42], []]], edges: [] },
    { nodes: [["entity:lina", "Lina", "person", null, [42]]], edges: [] },
    { nodes: [["entity:lina", "Lina", "person", null, []]], edges: [["", 0, 0, "visits"]] },
    { nodes: [["entity:lina", "Lina", "person", null, []]], edges: [["assertion:one", 0, 0, null]] },
  ])("rejects invalid values in compact Graph rows", async ({ nodes, edges }) => {
    const fetcher = vi.fn(async () => response(envelope({
      schema: "dmb_native_graph_explorer_compact_v1",
      graph: { ...nativeGraph, nodes, edges },
    })));
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    await expect(client.api.readGraph()).rejects.toMatchObject({ code: "invalid_response" });
  });

  it("inspects the pinned displayed revision even after the current native head advances", async () => {
    let graphReads = 0;
    const fetcher = vi.fn(async (path: RequestInfo | URL, init?: RequestInit) => {
      if (String(path).endsWith("/graph")) {
        graphReads += 1;
        return response(graphEnvelope(graphReads === 1 ? "revision-1" : "revision-2"));
      }
      if (String(path).endsWith("/native-graph-inspection/read")) {
        const request = JSON.parse(String(init?.body)) as { scope: Record<string, unknown> };
        return response(entityDetail(request.scope));
      }
      return response({ error: "unexpected route", code: "unexpected" }, 404);
    });
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    const displayedGraph = await client.api.readGraph();
    await client.api.readGraph();

    await expect(client.api.inspectNode?.(displayedGraph, "entity:lina")).resolves.toMatchObject({
      schema: "dmb_native_graph_entity_v1",
      scope: {
        managed_world_id: "managed-a",
        native_world_id: "native-world-1",
        binding_version: 1,
        scope_mode: "world",
        campaign_id: null,
        revision_id: "revision-1",
      },
    });
    expect(fetcher.mock.calls.map(([path]) => String(path))).toEqual([
      "/api/live/native-graph-explorer/graph",
      "/api/live/native-graph-explorer/graph",
      "/api/live/native-graph-inspection/read",
    ]);
    expect(JSON.parse(String(fetcher.mock.calls[2]?.[1]?.body))).toEqual({
      scope: {
        managed_world_id: "managed-a",
        native_world_id: "native-world-1",
        binding_version: 1,
        scope_mode: "world",
        campaign_id: null,
        revision_id: "revision-1",
      },
      selection: { kind: "entity", entity_id: "entity:lina", include_tagged_documents: true, include_depictions: true },
    });
  });

  it.each([
    [{ standing: "established", lifecycle: null }, true],
    [{ standing: null, lifecycle: "active" }, true],
    [{ lifecycle: "retracted" }, true],
    [{ lifecycle: "unknown" }, false],
    [{ standing: null }, false],
    [{ standing: "established", lifecycle: "active" }, false],
  ])("validates pinned assertion metadata %j", async (state, valid) => {
    const assertion = {
      assertion_id: "assertion:lina-name",
      subject_entity_id: "entity:lina",
      predicate: "dnd5e:name",
      value: { kind: "literal", value: "Lina" },
      metadata: {
        scope: [], visibility: null, epistemic_basis: "asserted", claim_mode: "fact",
        evidence_ref_ids: [], domain_metadata: [], temporal_scope: null, ...state,
      },
    };
    const fetcher = vi.fn(async (path: RequestInfo | URL, init?: RequestInit) => {
      if (String(path).endsWith("/graph")) return response(graphEnvelope("revision-1"));
      const detail = entityDetail(JSON.parse(String(init?.body)).scope);
      return response({ ...detail, entity: { ...detail.entity, assertions: [assertion] } });
    });
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    const graph = await client.api.readGraph();
    const inspected = client.api.inspectNode?.(graph, "entity:lina");
    if (valid) {
      await expect(inspected).resolves.toMatchObject({ entity: { assertions: [assertion] } });
    } else {
      await expect(inspected).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    }
  });

  it("accepts an unavailable-at-revision entity only with the exact snapshot pin", async () => {
    const fetcher = vi.fn(async (path: RequestInfo | URL, init?: RequestInit) => {
      if (String(path).endsWith("/graph")) return response(graphEnvelope("revision-1"));
      const request = JSON.parse(String(init?.body)) as { scope: Record<string, unknown> };
      return response({ ...entityDetail(request.scope), entity: {
        found: false,
        assertions: [],
        evidence: [],
        completeness: { status: "complete", reason: null },
      } });
    });
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    const graph = await client.api.readGraph();
    await expect(client.api.inspectNode?.(graph, "entity:lina")).resolves.toMatchObject({
      entity: { found: false },
      scope: { revision_id: "revision-1" },
    });
  });

  it("registers exact pins from every graph-producing operation flow", async () => {
    const operationId = "f01d8ed1-9886-4fd5-8b9f-f6c8b788084d";
    const revisions: string[] = [];
    const fetcher = vi.fn(async (path: RequestInfo | URL, init?: RequestInit) => {
      const url = String(path);
      if (url.endsWith("/graph")) return response(graphEnvelope("read-graph"));
      if (url.endsWith("/prepare")) return response({
        schema: "dmb_native_graph_explorer_v1", status: "already_exists", operation_id: operationId,
        managed_world_id: "managed-a", native_world_id: "native-world-1", binding_version: 1,
        message: "The connection is already present.", graph: graphEnvelope("prepare-result"),
      });
      if (url.endsWith("/confirm")) return response({
        schema: "dmb_native_graph_explorer_v1", status: "committed", operation_id: operationId,
        managed_world_id: "managed-a", native_world_id: "native-world-1", binding_version: 1,
        graph: graphEnvelope("confirm-result"),
      });
      if (url.endsWith("/operations/read")) return response({
        schema: "dmb_native_graph_explorer_v1", status: "committed", operation_id: operationId,
        managed_world_id: "managed-a", native_world_id: "native-world-1", binding_version: 1,
        graph: graphEnvelope("operation-result"),
      });
      if (url.endsWith("/native-graph-inspection/read")) {
        const request = JSON.parse(String(init?.body)) as { scope: { revision_id: string } };
        revisions.push(request.scope.revision_id);
        return response(entityDetail(request.scope));
      }
      return response({ error: `unexpected route ${url}`, code: "unexpected" }, 404);
    });
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    const readGraph = await client.api.readGraph();
    const prepared = await client.api.prepare({
      operation_id: operationId,
      expected_revision_id: "read-graph",
      kind: "connect",
      source_id: "entity:lina",
      target_id: "entity:lina",
      predicate: "allied_with",
    });
    const committed = await client.api.confirm(operationId);
    const recovered = await client.api.readOperation(operationId);

    const producedGraphs = [
      readGraph,
      prepared.status === "already_exists" ? prepared.graph : null,
      committed.status === "committed" ? committed.graph : null,
      recovered.status === "committed" ? recovered.graph ?? null : null,
    ];
    expect(producedGraphs.every(Boolean)).toBe(true);
    for (const graph of producedGraphs) {
      await client.api.inspectNode?.(graph!, "entity:lina");
    }
    expect(revisions).toEqual(["read-graph", "prepare-result", "confirm-result", "operation-result"]);
  });

  it.each([
    { indexed: false, extraPasses: 1 },
    { indexed: true, extraPasses: 0 },
  ])("makes $extraPasses extra node passes for first inspection", async ({ indexed, extraPasses }) => {
    const full = response(envelope());
    if (indexed) full.headers.set("X-Buddy-Graph-Display", "b".repeat(64));
    const fetcher = vi.fn().mockResolvedValueOnce(full).mockImplementationOnce(async (_path, init) => {
      const request = JSON.parse(String(init.body)) as { scope: unknown };
      return response(entityDetail(request.scope));
    });
    const { api } = createManagedNativeGraphApi("managed-a", { fetcher });
    const map = vi.spyOn(Array.prototype, "map");
    try {
      const graph = await api.readGraph();
      const passes = () => map.mock.contexts.filter(nodes => nodes === graph.nodes).length;
      const initialPasses = indexed ? 1 : 0;
      await expect(api.inspectNode?.(graph, "entity:lina", AbortSignal.abort())).rejects.toMatchObject({ name: "AbortError" });
      expect(passes()).toBe(initialPasses);
      await expect(api.inspectNode?.(graph, "entity:lina")).resolves.toMatchObject({ entity: { found: true } });
      expect(passes() - initialPasses).toBe(extraPasses);
      await expect(api.inspectNode?.(graph, "entity:unknown")).rejects.toMatchObject({ code: "invalid_managed_world_response" });
      expect(passes() - initialPasses).toBe(extraPasses);
      expect(fetcher).toHaveBeenCalledTimes(2);
    } finally {
      map.mockRestore();
    }
  });

  it("rejects cloned snapshots, unknown nodes, and response scopes outside the exact pin", async () => {
    const calls: unknown[] = [];
    const fetcher = vi.fn(async (path: RequestInfo | URL, init?: RequestInit) => {
      if (String(path).endsWith("/graph")) return response(graphEnvelope("revision-1"));
      if (String(path).endsWith("/native-graph-inspection/read")) {
        const request = JSON.parse(String(init?.body)) as { scope: Record<string, unknown> };
        calls.push(request);
        return response(entityDetail({ ...request.scope, revision_id: "revision-other" }));
      }
      return response({ error: "unexpected route", code: "unexpected" }, 404);
    });
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    const graph = await client.api.readGraph();
    await expect(client.api.inspectNode?.({ ...graph }, "entity:lina")).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    await expect(client.api.inspectNode?.(graph, "entity:unknown")).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    expect(fetcher).toHaveBeenCalledTimes(1);
    await expect(client.api.inspectNode?.(graph, "entity:lina")).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    expect(calls).toHaveLength(1);
    expect(Object.isFrozen(graph.nodes[0])).toBe(true);
    expect(() => {
      (graph.nodes as Array<{ id: string; name: string; kind: string }>).push({ id: "entity:altered", name: "Altered", kind: "person" });
    }).toThrow(TypeError);
    expect(graph.nodes.map(node => node.id)).toEqual(["entity:lina"]);
    expect(calls).toHaveLength(1);
  });

  it("skips snapshot serialization and network work for pre-aborted inspection", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(response(envelope()));
    const { api } = createManagedNativeGraphApi("managed-a", { fetcher });
    const graph = await api.readGraph();
    const caller = new AbortController();
    caller.abort();
    const serialize = vi.spyOn(JSON, "stringify");
    try {
      await expect(api.inspectNode?.(graph, "entity:lina", caller.signal)).rejects.toMatchObject({ name: "AbortError" });
      expect(serialize.mock.calls.some(([value]) => value === graph)).toBe(false);
      expect(fetcher).toHaveBeenCalledTimes(1);
    } finally {
      serialize.mockRestore();
    }
  });

  it("aborts pending inspection and rejects results from an invalidated client", async () => {
    let graphReads = 0;
    const fetcher = vi.fn(async (path: RequestInfo | URL, init?: RequestInit) => {
      if (String(path).endsWith("/graph")) {
        graphReads += 1;
        return response(graphEnvelope(`revision-${graphReads}`));
      }
      if (String(path).endsWith("/native-graph-inspection/read")) {
        return new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true });
        });
      }
      return response({ error: "unexpected route", code: "unexpected" }, 404);
    });
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    const graph = await client.api.readGraph();
    const controller = new AbortController();
    const pending = client.api.inspectNode?.(graph, "entity:lina", controller.signal);
    controller.abort();
    await expect(pending).rejects.toMatchObject({ name: "AbortError" });
    expect(fetcher.mock.calls[1]?.[1]?.signal?.aborted).toBe(true);

    const nextClient = createManagedNativeGraphApi("managed-a", { fetcher });
    const nextGraph = await nextClient.api.readGraph();
    const invalidatedInspection = nextClient.api.inspectNode?.(nextGraph, "entity:lina");
    nextClient.invalidate();
    await expect(invalidatedInspection).rejects.toMatchObject({ code: "invalid_managed_world_response" });
  });

  it.each(["caller", "World"] as const)("aborts a stalled inspection body on %s cancellation", async (owner) => {
    let startBody!: () => void;
    const bodyStarted = new Promise<void>(resolve => { startBody = resolve; });
    const bodyAborted = vi.fn();
    const fetcher = vi.fn(async (path: RequestInfo | URL, init?: RequestInit) => {
      if (String(path).endsWith("/graph")) return response(graphEnvelope("revision-1"));
      const result = response({});
      vi.spyOn(result, "json").mockImplementation(() => new Promise((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => {
          bodyAborted();
          reject(new DOMException("Aborted", "AbortError"));
        }, { once: true });
        startBody();
      }));
      return result;
    });
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    const graph = await client.api.readGraph();
    const caller = new AbortController();
    const pending = client.api.inspectNode?.(graph, "entity:lina", caller.signal);
    const outcome = expect(pending).rejects.toMatchObject(owner === "caller"
      ? { name: "AbortError" }
      : { code: "invalid_managed_world_response" });
    await bodyStarted;
    if (owner === "caller") caller.abort();
    else client.invalidate();
    expect(bodyAborted).toHaveBeenCalledTimes(1);
    await outcome;
  });

  it("binds prepare, confirm, and operation reads to the graph’s verified World", async () => {
    const operationId = "f01d8ed1-9886-4fd5-8b9f-f6c8b788084d";
    const fetcher = vi.fn(async (path: RequestInfo | URL, init?: RequestInit) => {
      const url = String(path);
      if (url.endsWith("/graph")) return response(envelope());
      if (url.endsWith("/prepare")) return response({
        schema: "dmb_native_graph_explorer_v1", status: "prepared", operation_id: operationId, managed_world_id: "managed-a",
        native_world_id: "native-world-1", binding_version: 1,
        parent_revision_id: "revision-1", review: { summary: "Create Mira." },
      });
      if (url.endsWith("/confirm")) return response({
        schema: "dmb_native_graph_explorer_v1", status: "committed", operation_id: operationId, managed_world_id: "managed-a",
        native_world_id: "native-world-1", binding_version: 1, created_node_id: "entity:lina", graph: envelope(),
      });
      if (url.endsWith("/operations/read")) return response({
        schema: "dmb_native_graph_explorer_v1", status: "prepared", operation_id: operationId, managed_world_id: "managed-a",
        native_world_id: "native-world-1", binding_version: 1,
        parent_revision_id: "revision-1", review: { summary: "Create Mira." },
      });
      return response({ error: `unexpected ${url}`, code: "unexpected" }, 404);
    });
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    await client.api.readGraph();
    const input = {
      operation_id: operationId,
      expected_revision_id: "revision-1",
      kind: "create_object" as const,
      name: "Mira",
      object_kind: "person" as const,
    };

    await expect(client.api.prepare(input)).resolves.toMatchObject({ status: "prepared", operation_id: operationId });
    await expect(client.api.confirm(operationId)).resolves.toMatchObject({
      status: "committed", graph: { world_id: "native-world-1" }, created_node_id: "entity:lina",
    });
    await expect(client.api.readOperation(operationId)).resolves.toMatchObject({ status: "prepared", operation_id: operationId });

    expect(fetcher.mock.calls.map(([path]) => String(path))).toEqual([
      "/api/live/native-graph-explorer/graph",
      "/api/live/native-graph-explorer/prepare",
      "/api/live/native-graph-explorer/confirm",
      "/api/live/native-graph-explorer/operations/read",
    ]);
    for (const index of [1, 2]) {
      expect(new Headers(fetcher.mock.calls[index]?.[1]?.headers).has("X-Buddy-Graph-Timing")).toBe(false);
    }
    const prepareBody = JSON.parse(String(fetcher.mock.calls[1]?.[1]?.body));
    expect(prepareBody).toEqual({
      ...input,
      managed_world_id: "managed-a",
      native_world_id: "native-world-1",
      binding_version: 1,
    });
    expect(JSON.parse(String(fetcher.mock.calls[2]?.[1]?.body))).toEqual({ managed_world_id: "managed-a", operation_id: operationId });
    expect(JSON.parse(String(fetcher.mock.calls[3]?.[1]?.body))).toEqual({ managed_world_id: "managed-a", operation_id: operationId });
  });

  it("rejects a graph or operation response for another managed or native World", async () => {
    const wrongGraphFetcher = vi.fn(async () => response(envelope({ managed_world_id: "managed-b" })));
    const wrongGraphClient = createManagedNativeGraphApi("managed-a", { fetcher: wrongGraphFetcher });
    await expect(wrongGraphClient.api.readGraph()).rejects.toMatchObject<Partial<NativeGraphDemoApiError>>({
      code: "invalid_managed_world_response",
    });

    let graphReads = 0;
    const wrongOperationFetcher = vi.fn(async (path: RequestInfo | URL) => {
      if (String(path).endsWith("/graph")) {
        graphReads += 1;
        return response(envelope());
      }
      return response({
        schema: "dmb_native_graph_explorer_v1", status: "prepared", operation_id: "op-a", managed_world_id: "managed-a",
        native_world_id: "native-world-other", binding_version: 1,
        parent_revision_id: "revision-1", review: { summary: "Wrong World." },
      });
    });
    const wrongOperationClient = createManagedNativeGraphApi("managed-a", { fetcher: wrongOperationFetcher });
    await wrongOperationClient.api.readGraph();
    await expect(wrongOperationClient.api.readOperation("op-a")).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    expect(graphReads).toBe(1);
  });

  it("refuses a changed native binding instead of silently following it", async () => {
    let readCount = 0;
    const fetcher = vi.fn(async () => {
      readCount += 1;
      return response(readCount === 1 ? envelope() : envelope({ binding_version: 2 }));
    });
    const client = createManagedNativeGraphApi("managed-a", { fetcher });

    await client.api.readGraph();
    await expect(client.api.readGraph()).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    expect(readCount).toBe(2);
  });

  it("does not prepare without a verified binding and does not infer another World", async () => {
    const fetcher = vi.fn(async () => response(envelope()));
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    await expect(client.api.prepare({
      operation_id: "op-a",
      expected_revision_id: "revision-1",
      kind: "create_object",
      name: "Mira",
      object_kind: "person",
    })).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("validates already-present and missing-operation envelopes without losing World identity", async () => {
    const operationId = "f01d8ed1-9886-4fd5-8b9f-f6c8b788084d";
    const fetcher = vi.fn(async (path: RequestInfo | URL) => {
      const url = String(path);
      if (url.endsWith("/graph")) return response(envelope());
      if (url.endsWith("/prepare")) return response({
        schema: "dmb_native_graph_explorer_v1", status: "already_exists", operation_id: operationId,
        managed_world_id: "managed-a", native_world_id: "native-world-1", binding_version: 1,
        message: "The exact connection is already present.", graph: envelope(),
      });
      if (url.endsWith("/operations/read")) return response({
        schema: "dmb_native_graph_explorer_v1", status: "not_found", operation_id: operationId,
        managed_world_id: "managed-a", native_world_id: "native-world-1", binding_version: 1,
      });
      return response({ error: "unexpected route", code: "unexpected" }, 404);
    });
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    await client.api.readGraph();
    await expect(client.api.prepare({
      operation_id: operationId,
      expected_revision_id: "revision-1",
      kind: "connect",
      source_id: "entity:lina",
      target_id: "entity:lina",
      predicate: "allied_with",
    })).resolves.toMatchObject({ status: "already_exists", graph: { world_id: "native-world-1" } });
    await expect(client.api.readOperation(operationId)).resolves.toMatchObject({ status: "not_found", operation_id: operationId });
  });

  it("rejects identity-free operation statuses even when no graph is returned", async () => {
    const fetcher = vi.fn(async (path: RequestInfo | URL) => String(path).endsWith("/graph")
      ? response(envelope())
      : response({ status: "not_found", operation_id: "op-a" }));
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    await client.api.readGraph();
    await expect(client.api.readOperation("op-a")).rejects.toMatchObject({ code: "invalid_managed_world_response" });
  });

  it("preserves backend error details from FastAPI detail envelopes", async () => {
    const fetcher = vi.fn(async () => response({
      detail: { code: "managed_world_unavailable", error: "The selected World has no native binding." },
    }, 409));
    const client = createManagedNativeGraphApi("managed-a", { fetcher });

    await expect(client.api.readGraph()).rejects.toMatchObject({
      code: "managed_world_unavailable",
      message: "The selected World has no native binding.",
      status: 409,
    });
  });

  it("does not turn an already-committed exact prepare retry into a fresh review", async () => {
    const operationId = "f01d8ed1-9886-4fd5-8b9f-f6c8b788084d";
    const committedEnvelope = envelope();
    const fetcher = vi.fn(async (path: RequestInfo | URL) => {
      const url = String(path);
      if (url.endsWith("/graph")) return response(envelope());
      if (url.endsWith("/prepare")) return response({
        schema: "dmb_native_graph_explorer_v1", status: "committed", operation_id: operationId, managed_world_id: "managed-a",
        native_world_id: "native-world-1", binding_version: 1,
        created_node_id: "entity:lina", graph: committedEnvelope,
      });
      if (url.endsWith("/operations/read")) return response({
        schema: "dmb_native_graph_explorer_v1", status: "committed", operation_id: operationId, managed_world_id: "managed-a",
        native_world_id: "native-world-1", binding_version: 1,
        created_node_id: "entity:lina", graph: committedEnvelope,
      });
      return response({ error: "unexpected route", code: "unexpected" }, 404);
    });
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    await client.api.readGraph();
    const input = {
      operation_id: operationId,
      expected_revision_id: "revision-1",
      kind: "create_object" as const,
      name: "Lina",
      object_kind: "person" as const,
    };

    await expect(client.api.prepare(input)).rejects.toMatchObject({ code: "operation_already_committed" });
    await expect(client.api.readOperation(operationId)).resolves.toMatchObject({
      status: "committed", operation_id: operationId, created_node_id: "entity:lina",
      graph: { world_id: "native-world-1" },
    });
    expect(fetcher.mock.calls.map(([path]) => String(path))).toEqual([
      "/api/live/native-graph-explorer/graph",
      "/api/live/native-graph-explorer/prepare",
      "/api/live/native-graph-explorer/operations/read",
    ]);
  });

  it("blocks a stale response after the selected World route is disposed", async () => {
    let resolveFetch!: (value: Response) => void;
    const fetcher = vi.fn(() => new Promise<Response>((resolve) => { resolveFetch = resolve; }));
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    const pending = client.api.readGraph();
    client.invalidate();
    resolveFetch(response(envelope()));
    await expect(pending).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    expect(fetcher.mock.calls[0]?.[1]?.signal).toBeInstanceOf(AbortSignal);
  });

  it("uses the authenticated API owner for exact managed graph routes", async () => {
    authHarness.fetch.mockImplementation(async (path: string, init: RequestInit) => ({
      response: response(envelope()), csrf: null, requestEpoch: 0,
    }));
    const client = createManagedNativeGraphApi("managed-a");
    await client.api.readGraph();
    expect(authHarness.fetch).toHaveBeenCalledWith("/api/live/native-graph-explorer/graph", expect.objectContaining({ method: "POST" }));
  });
});

it("preserves read presentation only through the bound managed graph DTO", async () => {
  const presentation = { recorded_names: ["Lina", "Lina the Bold"], classification_terms: ["dungeonbuddy:character"] };
  const value = { ...nativeGraph, nodes: [{ ...nativeGraph.nodes[0], presentation }] };
  const fetcher = vi.fn().mockResolvedValueOnce(response(envelope({ graph: value })))
    .mockResolvedValueOnce(response(envelope({ graph: { ...value,
      nodes: [{ ...value.nodes[0], presentation: { ...presentation, classification_terms: [42] } }],
    } })));
  const client = createManagedNativeGraphApi("managed-a", { fetcher });
  expect((await client.api.readGraph()).nodes[0]?.presentation).toEqual(presentation);
  await expect(client.api.readGraph()).rejects.toMatchObject({ code: "invalid_response" });
});

describe("managed change receipts", () => {
  const create = {
    operation_id: "operation-1", expected_revision_id: "revision-1",
    kind: "create_object", name: "Nara", object_kind: "person",
  } as const;
  const pins = {
    expected_revision_id: "revision-1", committed_revision_id: "revision-3", verified_revision_id: "revision-4",
  };
  const change = { ...pins, kind: "create_object", created_node_id: "entity:new" };
  const reply = {
    schema: "dmb_native_graph_change_v1", status: "committed", operation_id: create.operation_id,
    managed_world_id: "managed-a", native_world_id: nativeGraph.world_id, binding_version: 1, change,
  };

  async function setup(...replies: unknown[]) {
    const fetcher = vi.fn().mockResolvedValueOnce(response(envelope()));
    for (const value of replies) fetcher.mockResolvedValueOnce(response(value));
    const client = createManagedNativeGraphApi("managed-a", { fetcher });
    await client.api.readGraph();
    return { client, fetcher };
  }

  const key = "a".repeat(64);
  const node = {
    id: change.created_node_id, name: "Nara", kind: "person",
    presentation: { recorded_names: ["Nara"], classification_terms: ["dnd5e:npc"] },
  };
  const update = {
    ...reply, change: { ...change, verified_revision_id: pins.committed_revision_id },
    display: { token: "b".repeat(64), node, edge: null },
  };
  const connection = {
    kind: "connect", operation_id: "op-2", expected_revision_id: pins.committed_revision_id,
    source_id: node.id, target_id: "entity:lina", predicate: "knows",
  } as const;
  const edge = { id: "edge:1", source_id: connection.source_id, target_id: connection.target_id, predicate: "knows" };
  const linked = {
    ...reply, operation_id: connection.operation_id,
    change: { kind: "connect", assertion_id: edge.id, expected_revision_id: connection.expected_revision_id,
      committed_revision_id: "revision-5", verified_revision_id: "revision-5" },
    display: { token: "c".repeat(64), node: null, edge },
  };

  async function displayClient(initial: unknown = update, link: unknown = linked, full: unknown = nativeGraph) {
    const headers = { "X-Buddy-Graph-Projection": "d".repeat(64), "X-Buddy-Graph-Display": key };
    const fetcher = vi.fn()
      .mockResolvedValueOnce(Response.json(envelope({ graph: full }), { headers }))
      .mockResolvedValueOnce(response(initial)).mockResolvedValueOnce(response(link));
    const projectionReuse = {};
    const { api } = createManagedNativeGraphApi("managed-a", { fetcher, projectionReuse });
    const base = await api.readGraph();
    return { api, base, fetcher, projectionReuse };
  }

  it("advances the exact frozen display through Add and recovered Connect without another graph read", async () => {
    const { api, base, fetcher, projectionReuse } = await displayClient();
    const saved = await api.confirmChange!(create);
    if (saved.status !== "verified_change" || !saved.display) throw new Error("Missing saved display");
    const added = saved.display.next;
    expect(saved.display.base).toBe(base);
    expect(base.nodes).toHaveLength(1);
    expect(added.nodes[0]).toBe(base.nodes[0]);
    expect(added.edges).toBe(base.edges);
    expect(added.nodes[1]).toEqual(node);
    expect(Object.isFrozen(added.nodes[1].presentation)).toBe(true);
    expect(added.graph_sha256).toBeNull();
    expect(projectionReuse).toEqual({ entry: undefined });
    const recovered = await api.readChange!(connection);
    if (recovered.status !== "verified_change" || !recovered.display) throw new Error("Missing linked display");
    const next = recovered.display.next;
    expect(recovered.display.base).toBe(added);
    expect(next.nodes).toBe(added.nodes);
    expect(next.edges).toEqual([edge]);
    expect(next.revision_id).toBe("revision-5");
    expect(next.completeness).toMatchObject({ listed_entities: 2, listed_assertions: 3 });
    expect(fetcher.mock.calls.map(([, init]) => new Headers(init.headers).get("X-Buddy-Graph-Display")))
      .toEqual(["1", key, update.display.token]);
    await expect(api.inspectNode?.(base, node.id)).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    expect(fetcher).toHaveBeenCalledTimes(3);
    fetcher.mockImplementationOnce(async (_path, init) => {
      const request = JSON.parse(String(init.body)) as { scope: unknown };
      return response(entityDetail(request.scope));
    });
    await expect(api.inspectNode?.(next, node.id)).resolves.toMatchObject({ scope: { revision_id: "revision-5" } });
  });

  it.each([
    { ...update, display: undefined }, { ...update, change }, { ...update, change: null },
    { ...update, display: { ...update.display, token: key } },
    { ...update, display: { ...update.display, node: { ...node, name: "Other" } } },
    { ...update, display: { ...update.display, node: { ...node, id: "entity:other" } } },
    { ...update, display: { ...update.display, edge } },
  ])("preserves the receipt without trusting an unusable display %#", async value => {
    const { api, base } = await displayClient(value);
    expect(await api.confirmChange!(create)).toEqual({ operation_id: create.operation_id, status: "verified_change", change: value.change });
    expect(base.nodes).toHaveLength(1);
  });

  it.each([
    ["Straße", "STRASSE", "entity:z"], ["ẞ", "St", "entity:a"],
    ["ı", "İ", "entity:a"], ["\uE000", "😀", "entity:a"],
  ])("keeps Python casefold and code point order for %s", async (name, prior, id) => {
    const full = { ...nativeGraph, nodes: [{ ...node, name: prior, id }] };
    const addition = { ...node, name, presentation: { ...node.presentation, recorded_names: [name] } };
    const { api } = await displayClient({ ...update, display: { ...update.display, node: addition } }, undefined, full);
    const saved = await api.confirmChange!({ ...create, name });
    if (saved.status !== "verified_change" || !saved.display) throw new Error("Missing node");
    expect(saved.display.next.nodes.map(item => item.name)).toEqual(name === "ı" ? [prior, name] : [name, prior]);
  });

  it.each(["source", "target"] as const)("inserts a connected creation in server order with the new %s", async end => {
    const operation = { ...create, name: "Ada", kind: "create_and_connect", new_object_end: end,
      existing_id: "entity:lina", predicate: "knows" } as const;
    const [source_id, target_id] = end === "source" ? [node.id, operation.existing_id] : [operation.existing_id, node.id];
    const newEdge = { ...edge, source_id, target_id };
    const newNode = { ...node, name: "Ada", presentation: { ...node.presentation, recorded_names: ["Ada"] } };
    const both = {
      ...update, change: { ...update.change, kind: operation.kind, assertion_id: newEdge.id },
      display: { ...update.display, node: newNode, edge: newEdge },
    };
    const full = {
      ...nativeGraph, nodes: [...nativeGraph.nodes, { ...node, id: "entity:other" }],
      edges: [{ ...edge, id: "edge:2", source_id: "entity:other" }],
      completeness: { ...nativeGraph.completeness, listed_entities: 2, listed_assertions: 3 },
    };
    const { api, base } = await displayClient(both, undefined, full);
    const result = await api.confirmChange!(operation);
    if (result.status !== "verified_change" || !result.display) throw new Error("Missing pair");
    expect(result.display.next.nodes).toEqual([newNode, ...base.nodes]);
    expect(result.display.next.edges).toEqual([newEdge, ...base.edges]);
    expect(result.display.next.completeness).toMatchObject({ listed_entities: 3, listed_assertions: 6 });
    const wrong = { ...newEdge, target_id: source_id, source_id: target_id };
    const rejected = await displayClient({ ...both, display: { ...both.display, edge: wrong } }, undefined, full);
    expect(await rejected.api.confirmChange!(operation)).not.toHaveProperty("display");
    expect(rejected.base.nodes).toHaveLength(2);
  });

  it("withholds the display on a reversed link and never submits the operation again", async () => {
    const reversed = { ...edge, source_id: edge.target_id, target_id: edge.source_id };
    const { api, fetcher } = await displayClient(update, { ...linked, display: { ...linked.display, edge: reversed } });
    await api.confirmChange!(create);
    expect(await api.readChange!(connection)).not.toHaveProperty("display");
    expect(fetcher).toHaveBeenCalledTimes(3);
  });

  it("never offers a display token for an incomplete graph", async () => {
    const full = { ...nativeGraph, completeness: { ...nativeGraph.completeness, status: "partial", omitted_entities: 1 } };
    const { api, fetcher } = await displayClient(update, linked, full);
    expect(await api.confirmChange!(create)).not.toHaveProperty("display");
    expect(new Headers(fetcher.mock.calls[1][1].headers).has("X-Buddy-Graph-Display")).toBe(false);
  });

  it("validates request, save and visibility pins and never reads a canvas for a receipt", async () => {
    const { client, fetcher } = await setup(reply, { ...reply, change: null });
    await expect(client.api.confirmChange!(create)).resolves.toEqual({
      status: "verified_change", operation_id: create.operation_id, change,
    });
    await expect(client.api.readChange!(create)).resolves.toEqual({
      status: "verified_change", operation_id: create.operation_id, change: null,
    });
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual([
      "/api/live/native-graph-explorer/graph", "/api/live/native-graph-explorer/confirm",
      "/api/live/native-graph-explorer/operations/read",
    ]);
    for (const [, init] of fetcher.mock.calls.slice(1)) {
      expect(new Headers(init.headers).get("X-Buddy-Graph-Response")).toBe("change-v1");
      expect(JSON.parse(init.body)).toEqual({ managed_world_id: "managed-a", operation_id: create.operation_id });
    }
  });

  it("requires both results for a connected creation and only the edge for Connect", async () => {
    const link = { ...pins, kind: "connect", assertion_id: "assertion:1" };
    const both = { ...link, kind: "create_and_connect", created_node_id: "entity:new" };
    const combined = { ...create, kind: "create_and_connect", existing_id: "entity:old",
      new_object_end: "source", predicate: "visited" } as const;
    const { client } = await setup(...[link, both, { ...both, assertion_id: undefined },
      { ...both, created_node_id: combined.existing_id }].map(value => ({ ...reply, change: value })));
    await expect(client.api.confirmChange!({
      ...create, kind: "connect", source_id: "entity:new", target_id: "entity:old", predicate: "visited",
    })).resolves.toMatchObject({ change: link });
    await expect(client.api.readChange!(combined)).resolves.toMatchObject({ change: both });
    await expect(client.api.readChange!(combined)).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    await expect(client.api.readChange!(combined)).rejects.toMatchObject({ code: "invalid_managed_world_response" });
  });

  it.each([
    { operation_id: "other" }, { managed_world_id: "other" }, { native_world_id: "other" },
    { binding_version: 2 }, { status: "unknown" }, { graph: envelope() }, { change: undefined },
    { change: { ...change, kind: "connect" } }, { change: { ...change, expected_revision_id: "other" } },
    { change: { ...change, committed_revision_id: "revision-1" } },
    { change: { ...change, verified_revision_id: "" } }, { change: { ...change, assertion_id: "extra" } },
  ])("rejects a mismatched receipt without replaying confirmation %j", async (override) => {
    const { client, fetcher } = await setup({ ...reply, ...override });
    await expect(client.api.confirmChange!(create)).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("validates the original snapshot or uncertain reply from the same request", async () => {
    const committed = envelope({ status: "committed", operation_id: create.operation_id,
      graph: graphEnvelope("revision-3"), created_node_id: "entity:lina" });
    const { client, fetcher } = await setup(committed, { ...committed, status: "unknown", graph: undefined });
    await expect(client.api.confirmChange!(create)).resolves.toMatchObject({
      status: "committed", graph: { revision_id: "revision-3" },
    });
    await expect(client.api.readChange!(create)).resolves.toMatchObject({ status: "unknown" });
    expect(fetcher).toHaveBeenCalledTimes(3);
  });

  it.each(["confirmChange", "readChange"] as const)("rejects contradictory legacy commits in %s", async method => {
    const saved = envelope({ status: "committed", operation_id: create.operation_id,
      graph: graphEnvelope("revision-3"), created_node_id: "entity:lina" });
    const { client, fetcher } = await setup({ ...saved, graph: graphEnvelope(create.expected_revision_id) }, saved, saved);
    const request = client.api[method]!;
    await expect(request(create)).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    await expect(request({
      ...create, kind: "connect", source_id: "entity:lina", target_id: "entity:old", predicate: "visited",
    })).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    await expect(request({
      ...create, kind: "create_and_connect", existing_id: "entity:lina", new_object_end: "source", predicate: "visited",
    })).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    expect(fetcher).toHaveBeenCalledTimes(4);
  });

  it("accepts confirmation retry only on a read with the exact bound draft", async () => {
    const offer = envelope({ graph: undefined, status: "unknown", operation_id: create.operation_id, recovery_action: "retry_confirm" });
    const { client, fetcher } = await setup(offer, offer, { ...offer, operation_id: "another" });
    await expect(client.api.readChange!(create)).rejects.toMatchObject({ code: "invalid_response" });
    await expect(client.api.readChange!(create, true)).resolves.toMatchObject({ recovery_action: "retry_confirm" });
    const [path, init] = fetcher.mock.calls[2];
    expect(path).toBe("/api/live/native-graph-explorer/operations/read");
    expect(JSON.parse(init.body)).toEqual({
      ...create, managed_world_id: "managed-a", native_world_id: nativeGraph.world_id, binding_version: 1,
    });
    await expect(client.api.readChange!(create, true)).rejects.toMatchObject({ code: "invalid_managed_world_response" });
  });

  it("maps a lost confirmation without a retry", async () => {
    const { client, fetcher } = await setup();
    fetcher.mockRejectedValueOnce(new TypeError("connection lost"));
    await expect(client.api.confirmChange!(create)).rejects.toMatchObject({ code: "network_error", status: 0 });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("treats a canceled recovery as a World change on invalidation", async () => {
    const { client, fetcher } = await setup();
    fetcher.mockImplementationOnce((_, init: RequestInit) => new Promise((_, reject) => {
      init.signal!.addEventListener("abort", () => reject(new DOMException("Canceled", "AbortError")));
    }));
    const result = client.api.readChange!(create);
    client.invalidate();
    await expect(result).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("rejects replies after the selected World is invalidated", async () => {
    const { client, fetcher } = await setup();
    let release!: (value: Response) => void;
    fetcher.mockReturnValueOnce(new Promise<Response>(resolve => { release = resolve; }));
    const result = client.api.confirmChange!(create);
    client.invalidate();
    release(response(reply));
    await expect(result).rejects.toMatchObject({ code: "invalid_managed_world_response" });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
});

it("only accepts paths with a matching revision, visible nodes and directed edges", async () => {
  const graph = { ...nativeGraph, nodes: [...nativeGraph.nodes,{id:"claim",kind:"event",name:"Arrived"}],
    edges: [{id:"edge",source_id:"claim",target_id:"entity:lina",predicate:"associated_with"}],
    completeness: {...nativeGraph.completeness,listed_entities:2,listed_assertions:1} };
  const scope = {managed_world_id:"managed-a",native_world_id:graph.world_id,binding_version:1,
    revision_id:graph.revision_id,scope_mode:"world",campaign_id:null};
  const claim = {id:"claim",kind:"event",predicate:"arrived",category:null,standing:"reported",
    modality:"completed",uncertainty:null,session:3,roles:[["entity:lina","actor",0]]};
  const result = {schema:"dmb_native_graph_paths_v1",scope,claims:[claim],groups:[],related:[]};
  const fetcher = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>()
    .mockResolvedValueOnce(response(envelope({graph})))
    .mockRejectedValueOnce(new TypeError("interrupted"))
    .mockResolvedValueOnce(response(result))
    .mockResolvedValueOnce(response(null,504))
    .mockResolvedValueOnce(response(result))
    .mockResolvedValueOnce(response(null,403))
    .mockResolvedValueOnce(response({...result,scope:{...scope,revision_id:"old"}}))
    .mockResolvedValueOnce(response({...result,groups:[["entity:lina","hidden"]]}))
    .mockResolvedValueOnce(response({...result,claims:[{...claim,id:"entity:lina",roles:[["claim","actor",0]]}]}));
  const {api} = createManagedNativeGraphApi("managed-a",{fetcher});
  const current = await api.readGraph();
  const read = () => api.readPaths!(current,new AbortController().signal);
  expect((await read()).claims).toEqual([claim]);
  expect(fetcher.mock.calls[1][0]).toBe("/api/live/native-graph-explorer/paths");
  expect(fetcher.mock.calls[1][1]?.body).toEqual(fetcher.mock.calls[2][1]?.body);
  expect((await read()).claims).toEqual([claim]);
  await expect(read()).rejects.toThrow();
  expect(fetcher).toHaveBeenCalledTimes(6);
  for(let i=0;i<3;i++) await expect(read()).rejects.toThrow(/Connections do not match/);
});

it("opens sessions before graph registration and refuses stray labels and wrong Worlds",async()=>{
  const scope={managed_world_id:"managed-a",native_world_id:"native",binding_version:1,revision_id:"r",scope_mode:"world",campaign_id:null};
  const claim={id:"a",kind:"event",session:1,category:null,standing:"reported",modality:"completed",
    predicate:"arrived",uncertainty:null,roles:[["x","actor",0]]};
  const value={schema:"dmb_native_sessions_v1",scope,claims:[claim],labels:{a:"Arrival",x:"Scout"},
    groups:[],related:[],narrative:{sessions:[],unplaced:1}};
  const fetcher=vi.fn<(input:RequestInfo|URL,init?:RequestInit)=>Promise<Response>>()
    .mockResolvedValueOnce(response(value))
    .mockResolvedValueOnce(response({...value,labels:{a:"Arrival"}}))
    .mockResolvedValueOnce(response({...value,labels:{...value.labels,y:"Unrelated"}}))
    .mockResolvedValueOnce(response({...value,scope:{...scope,managed_world_id:"other"}}))
    .mockResolvedValueOnce(response({...value,narrative:null}));
  const {api}=createManagedNativeGraphApi("managed-a",{fetcher});
  const read=()=>api.readSessions!(new AbortController().signal);
  expect((await read()).labels.get("x")).toBe("Scout");
  expect(fetcher.mock.calls[0][0]).toBe("/api/live/native-graph-explorer/sessions");
  expect(JSON.parse(String(fetcher.mock.calls[0][1]?.body))).toEqual({managed_world_id:"managed-a"});
  for(let n=0;n<4;n++)await expect(read()).rejects.toThrow();
});

it("bounds Sessions recovery to one interruption on unchanged access",async()=>{
  const valid={schema:"dmb_native_sessions_v1",scope:{managed_world_id:"managed-a",native_world_id:"native",
    binding_version:1,revision_id:"r",scope_mode:"world",campaign_id:null},claims:[],labels:{},groups:[],related:[],
    narrative:{sessions:[],unplaced:0}};
  for(const status of [0,502,504,401,403,409,503,200]){
    const fetcher=vi.fn<()=>Promise<Response>>().mockResolvedValueOnce(response({},status||200))
      .mockResolvedValueOnce(response(valid));
    if(!status)fetcher.mockReset().mockRejectedValueOnce(new TypeError("interrupted")).mockResolvedValueOnce(response(valid));
    const {api}=createManagedNativeGraphApi("managed-a",{fetcher});
    const result=api.readSessions!(new AbortController().signal);
    if([0,502,504].includes(status)){
      expect((await result).scope.revision_id).toBe("r");
      expect(fetcher).toHaveBeenCalledTimes(2);
    }else{
      await expect(result).rejects.toThrow();
      expect(fetcher).toHaveBeenCalledTimes(1);
    }
  }
});

it("stops Sessions recovery on abort, changed access or a second interruption",async()=>{
  for(const mode of ["abort","access","twice"]){
    const controller=new AbortController();
    const fetcher=vi.fn(async()=>{
      if(mode==="abort")controller.abort();
      if(mode==="access")authHarness.generation.mockReturnValueOnce(999);
      throw new TypeError("offline");
    });
    const {api}=createManagedNativeGraphApi("managed-a",{fetcher});
    await expect(api.readSessions!(controller.signal)).rejects.toThrow();
    expect(fetcher).toHaveBeenCalledTimes(mode==="twice"?2:1);
  }
});

it("requires explicit opt-in for recent cards and falls back on the older Sessions contract",async()=>{
  const scope={managed_world_id:"managed-a",native_world_id:"native",binding_version:1,revision_id:"r",scope_mode:"world",campaign_id:null};
  const claim={id:"a",kind:"event",session:1,category:null,standing:"reported",modality:"completed",
    predicate:"arrived",uncertainty:null,roles:[["x","actor",0]]};
  const preview={schema:"dmb_native_sessions_preview_v1",scope,claims:[claim],labels:{a:"Arrival",x:"Scout"},
    groups:[],related:[]};
  const full={...preview,schema:"dmb_native_sessions_v1",narrative:{sessions:[],unplaced:1}};
  const fetcher=vi.fn<(input:RequestInfo|URL,init?:RequestInit)=>Promise<Response>>()
    .mockResolvedValueOnce(response(preview))
    .mockResolvedValueOnce(response(preview))
    .mockResolvedValueOnce(response(full));
  const {api}=createManagedNativeGraphApi("managed-a",{fetcher});
  const signal=new AbortController().signal;
  expect((await api.readSessions!(signal,true)).preview).toBe(true);
  await expect(api.readSessions!(signal)).rejects.toThrow();
  expect((await api.readSessions!(signal,true)).preview).toBeUndefined();
  expect(fetcher.mock.calls.map(([,init])=>JSON.parse(String(init?.body)))).toEqual(
    Array.from({length:3},()=>({managed_world_id:"managed-a"})),
  );
  expect(fetcher.mock.calls.map(([,init])=>new Headers(init?.headers).get("X-Buddy-Connections-Preview")))
    .toEqual(["1",null,"1"]);
});

it("revalidates only the complete Sessions entry for the current World and access", async () => {
  const name = "X-Buddy-Sessions-View";
  const old = "a".repeat(32);
  const current = "b".repeat(32);
  const payload = {
    schema: "dmb_native_sessions_v1",
    scope: {managed_world_id: "managed-a", native_world_id: "native", binding_version: 1,
      revision_id: "r", scope_mode: "world", campaign_id: null},
    claims: [], labels: {}, groups: [], related: [], narrative: {sessions: [], unplaced: 0},
  };
  const full = (validator: string, revision: string) => Response.json(
    {...payload, scope: {...payload.scope, revision_id: revision}}, {headers: {[name]: validator}},
  );
  const confirmed = (validator: string) => new Response(null, {status: 204, headers: {[name]: validator}});
  let finishOlder!: (reply: Response) => void;
  const fetcher = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>()
    .mockResolvedValueOnce(full(old, "old"))
    .mockImplementationOnce(() => new Promise(resolve => { finishOlder = resolve; }))
    .mockResolvedValueOnce(full(current, "current"))
    .mockResolvedValueOnce(confirmed(old))
    .mockResolvedValueOnce(confirmed(current))
    .mockResolvedValueOnce(confirmed(current))
    .mockResolvedValueOnce(confirmed(current));
  const projectionReuse = {};
  const first = createManagedNativeGraphApi("managed-a", {fetcher, projectionReuse});
  const second = createManagedNativeGraphApi("managed-a", {fetcher, projectionReuse});
  const signal = new AbortController().signal;

  await first.api.readSessions!(signal);
  const older = first.api.readSessions!(signal);
  const checked = await second.api.readSessions!(signal);
  finishOlder(full(old, "old"));
  await older;
  await expect(second.api.readSessions!(signal)).rejects.toMatchObject({code: "invalid_managed_world_response"});
  expect(await second.api.readSessions!(signal)).toBe(checked);

  const foreign = createManagedNativeGraphApi("managed-b", {fetcher, projectionReuse});
  await expect(foreign.api.readSessions!(signal)).rejects.toMatchObject({code: "invalid_managed_world_response"});
  authHarness.generation.mockReturnValue(1);
  try {
    await expect(second.api.readSessions!(signal)).rejects.toMatchObject({code: "invalid_managed_world_response"});
  } finally {
    authHarness.generation.mockReturnValue(0);
  }
  expect(fetcher.mock.calls.map(([, init]) => new Headers(init?.headers).get(name))).toEqual([
    null, old, old, current, current, null, null,
  ]);
});
