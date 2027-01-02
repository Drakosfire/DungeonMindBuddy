import { afterEach, expect, it, vi } from "vitest";

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); vi.unstubAllEnvs(); vi.resetModules(); });

async function setup(base = "") {
  vi.stubEnv("VITE_LIVE_API_BASE_URL", base);
  vi.resetModules();
  return import("./liveApi");
}

const createContextRoute = ["create-context", "/api/live/native-graph-explorer/create-context", { managed_world_id: "managed-a" }] as const;
const routes = [
  ["graph", "/api/live/native-graph-explorer/graph", { managed_world_id: "managed-a" }],
  ["prepare", "/api/live/native-graph-explorer/prepare", { managed_world_id: "managed-a", operation_id: "op-a" }],
  ["confirm", "/api/live/native-graph-explorer/confirm", { managed_world_id: "managed-a", operation_id: "op-a" }],
  ["operations-read", "/api/live/native-graph-explorer/operations/read", { managed_world_id: "managed-a", operation_id: "op-a" }],
  createContextRoute,
] as const;

it.each(routes)("authenticates only the exact managed explorer %s route", async (_name, path, body) => {
  const api = await setup();
  api.setNativeGraphAccessToken("synthetic-managed-graph-token");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));

  await api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify(body) });

  expect(fetch).toHaveBeenCalledTimes(1);
  const [url, init] = fetch.mock.calls[0]!;
  expect(url).toBe(path);
  expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer synthetic-managed-graph-token");
  expect(init).toMatchObject({ method: "POST", credentials: "same-origin", redirect: "error" });
  expect(JSON.parse(String(init?.body))).toEqual(body);
});

it("does not authorize lookalike explorer paths", async () => {
  const api = await setup();
  api.setNativeGraphAccessToken("synthetic-managed-graph-token");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));

  await api.authenticatedApiFetch("/api/live/native-graph-explorer/graph-extra", { method: "POST", body: "{}" });
  await api.authenticatedApiFetch("/api/live/native-graph-explorer/operations/read/op-a", { method: "POST", body: "{}" });

  expect(fetch).toHaveBeenCalledTimes(2);
  for (const [, init] of fetch.mock.calls) {
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
});

it("refuses a remote managed explorer destination before sending credentials", async () => {
  const api = await setup("https://outside.invalid");
  api.setNativeGraphAccessToken("synthetic-managed-graph-token");
  const fetch = vi.spyOn(globalThis, "fetch");

  await expect(api.authenticatedApiFetch(routes[0][1], { method: "POST", body: JSON.stringify(routes[0][2]) }))
    .rejects.toThrow(/loopback/);
  expect(fetch).not.toHaveBeenCalled();
});

it.each([routes[0], routes[3], createContextRoute])("renews the local graph cookie and retries the exact %s read body once", async (_name, path, body) => {
  const api = await setup();
  let sessionBoots = 0;
  let readCalls = 0;
  const bodies: string[] = [];
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
    if (String(url) === "/api/live/agent/local-session") {
      if (init?.method === "POST") {
        sessionBoots += 1;
        expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
        return Response.json({ status: "active", csrf_token: `csrf-${sessionBoots}` });
      }
      return new Response(null, { status: 401 });
    }
    readCalls += 1;
    bodies.push(String(init?.body));
    expect(new Headers(init?.headers).get("X-DMB-Graph-CSRF")).toBe(`csrf-${sessionBoots}`);
    return readCalls === 1
      ? Response.json({ detail: { code: "graph_auth_required" } }, { status: 401 })
      : Response.json({ fixture: true });
  });

  await expect(api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify(body) }))
    .resolves.toMatchObject({ response: { ok: true } });
  expect(readCalls).toBe(2);
  expect(sessionBoots).toBe(2);
  expect(bodies).toEqual([JSON.stringify(body), JSON.stringify(body)]);
  expect(fetch.mock.calls.filter(([url]) => String(url) === path)).toHaveLength(2);
});

it("does not automatically replay an uncertain managed mutation after local session recovery", async () => {
  const api = await setup();
  let sessionBoots = 0;
  let prepares = 0;
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
    if (String(url) === "/api/live/agent/local-session") {
      if (init?.method === "POST") {
        sessionBoots += 1;
        return Response.json({ status: "active", csrf_token: `csrf-${sessionBoots}` });
      }
      return new Response(null, { status: 401 });
    }
    if (String(url) === routes[1][1]) {
      prepares += 1;
      expect(new Headers(init?.headers).get("X-DMB-Graph-CSRF")).toBe("csrf-1");
      return Response.json({ detail: { code: "graph_auth_csrf_rejected" } }, { status: 403 });
    }
    return Response.json({ fixture: true });
  });

  await api.authenticatedApiFetch(routes[1][1], { method: "POST", body: JSON.stringify(routes[1][2]) });
  expect(prepares).toBe(1);
  expect(sessionBoots).toBe(2);
  expect(fetch.mock.calls.filter(([url]) => String(url) === routes[1][1])).toHaveLength(1);
});

const entityInspectionBody = {
  scope: { managed_world_id: "managed-a", native_world_id: "native-a", binding_version: 1,
    revision_id: "revision-a", scope_mode: "world", campaign_id: null },
  selection: { kind: "entity", entity_id: "entity-a" },
};
const hostedRoutes = [
  ["first-Graph preparation", "/api/live/extract-promote/worldbuilding/first-world/prepare",
    { schema: "dmb_first_world_graph_prepare_request_v1", runId: "reviewed-run", decisions: [{ assertionId: "tower", decision: "keep" }] }],
  ["first-Graph confirmation", "/api/live/extract-promote/worldbuilding/first-world/confirm",
    { schema: "dmb_first_world_graph_confirm_request_v1", plan: { runId: "reviewed-run" } }],
  ["published Plan recap", "/api/live/native-source-inspection/published-recap", { managed_world_id: "managed-a", campaign_id: "campaign-a", session_id: "session-a" }],
  ["connected-page prepare", "/api/live/connected-pages/prepare", { world_id: "managed-a", operation_id: "11111111-1111-4111-8111-111111111111" }],
  ["connected-page confirm", "/api/live/connected-pages/confirm", { world_id: "managed-a", operation_id: "11111111-1111-4111-8111-111111111111", confirm_token: "fixture" }],
  ["Image Studio save", "/api/live/media/images/11111111-1111-4111-8111-111111111111/save", {}],
  ["relationship request", "/api/live/graph-authoring/document-relationship/request", { world_id: "managed-a" }],
  ["relationship preparation", "/api/live/graph-authoring/document-relationship/native-prepare", { review: { world_id: "managed-a" } }],
  ["relationship confirmation", "/api/live/graph-authoring/document-relationship/native-confirm", { review: { world_id: "managed-a" } }],
  ["authoring identities", "/api/live/native-graph-inspection/authoring-identities", { managed_world_id: "managed-a", scope_mode: "world", campaign_id: null }],
  ["documents trash", "/api/live/world-workspace/documents/11111111-1111-4111-8111-111111111111/trash?world_id=managed-a", { expected_revision: 1 }],
  ["documents restore", "/api/live/world-workspace/documents/11111111-1111-4111-8111-111111111111/restore?world_id=managed-a", { expected_revision: 1 }],
  ["sessions delete", "/api/live/world-workspace/sessions/11111111-1111-4111-8111-111111111111/delete?world_id=managed-a", { confirmation: "a".repeat(64) }],
  ["adventures delete", "/api/live/world-workspace/adventures/11111111-1111-4111-8111-111111111111/delete?world_id=managed-a", { confirmation: "a".repeat(64) }],
  ["pages delete", "/api/live/world-workspace/pages/11111111-1111-4111-8111-111111111111/delete?world_id=managed-a", { confirmation: "a".repeat(64) }],
  ["sessions trash", "/api/live/world-workspace/sessions/11111111-1111-4111-8111-111111111111/trash?world_id=managed-a", { expected_revision: 1 }],
  ["sessions restore", "/api/live/world-workspace/sessions/11111111-1111-4111-8111-111111111111/restore?world_id=managed-a", { expected_revision: 1 }],
  ...routes,
  ["entity-inspection", "/api/live/native-graph-inspection/read", entityInspectionBody],
  ["chronology", "/api/live/native-graph-inspection/read", { ...entityInspectionBody, selection: { kind: "chronology" } }],
  ["exact-source", "/api/live/native-graph-inspection/read", { ...entityInspectionBody, selection: { kind: "source", assertion_id: "a", evidence_ref_id: "e" } }],
] as const;

function hostedOrigin(href = "https://buddy.example/") {
  vi.stubGlobal("window", { location: { href }, dispatchEvent: vi.fn() });
}

it.each(hostedRoutes)("uses only secure same-origin cookies for hosted %s, never local credentials", async (_name, path, body) => {
  const api = await setup();
  // Retain a real cached local CSRF first, then change to the hosted destination.
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ status: "active", csrf_token: "local-csrf" }));
  await api.ensureNativeGraphSession();
  api.setNativeGraphAccessToken("local-bearer");
  hostedOrigin();
  fetch.mockClear().mockResolvedValue(Response.json({ fixture: true }));

  await api.authenticatedApiFetch(path, {
    method: "POST", body: JSON.stringify(body), credentials: "include", redirect: "follow", mode: "cors",
    headers: { Authorization: "Bearer injected", "X-DMB-Graph-CSRF": "injected-csrf", Cookie: "injected-cookie",
      "X-DMS-Subject": "forged-owner", "Content-Type": "application/json", Accept: "application/json" },
  });

  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][0]).toBe(path);
  const init = fetch.mock.calls[0][1];
  expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store", mode: "same-origin" });
  expect(Object.fromEntries(new Headers(init?.headers))).toEqual({ accept: "application/json", "content-type": "application/json" });
  expect(JSON.parse(String(init?.body))).toEqual(body);
});

it("scopes the outcome header to the exact hosted document receipt read", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({fixture: true}));
  const query = "?document_id=aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa&managed_world_id=managed-a";
  const receipt = "/api/live/graph-preview/document-receipts" + query;

  await api.authenticatedApiFetch(receipt, {headers: {
    "X-Build-Receipt":"outcome", Authorization:"Bearer injected", "X-DMS-Subject":"injected",
  }});
  await api.authenticatedApiFetch(receipt);
  await api.authenticatedApiFetch(receipt, {headers: {"X-Build-Receipt":"full"}});
  await api.authenticatedApiFetch(receipt, {headers: [["X-Build-Receipt","outcome"], ["X-Build-Receipt","outcome"]]});
  await api.authenticatedApiFetch(routes[0][1],
    {method:"POST", body:JSON.stringify(routes[0][2]), headers: {"X-Build-Receipt":"outcome"}});

  expect(fetch).toHaveBeenCalledTimes(5);
  expect(fetch.mock.calls.map(([, init]) => new Headers(init?.headers).get("X-Build-Receipt")))
    .toEqual(["outcome", null, null, null, null]);
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({credentials:"same-origin", cache:"no-store", redirect:"error"});
    const headers = new Headers(init?.headers);
    expect(headers.has("Authorization")).toBe(false);
    expect(headers.has("X-DMS-Subject")).toBe(false);
  }
});

it.each(routes)("scopes the Graph timing sentinel on hosted %s", async (name, path, body) => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const post = { method: "POST", body: JSON.stringify(body) };
  await api.authenticatedApiFetch(path, { ...post, headers: { "X-Buddy-Graph-Timing": "1" } });
  await api.authenticatedApiFetch(path, { ...post, headers: { "X-Buddy-Graph-Timing": "other" } });
  const accepted = name === "graph" || name === "prepare" || name === "confirm";
  expect(fetch.mock.calls.map(([, init]) => new Headers(init?.headers).get("X-Buddy-Graph-Timing")))
    .toEqual([accepted ? "1" : null, null]);
});


it("dispatches opted-in managed Save with a single JSON content type", async () => {
  await setup();
  vi.stubGlobal("window", {
    location: new URL("https://buddy.example/graph?graphTiming=deferred"), dispatchEvent: vi.fn(),
  });
  const operationId = "4a4a77ef-4182-4050-86cf-e9c7e06935f8";
  const binding = { managed_world_id: "managed-a", native_world_id: "native-a", binding_version: 1 };
  const fetch = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({
      ...binding, schema: "dmb_native_graph_create_context_v1", revision_id: "revision-a",
      capabilities: { create: true, connect: true, rename: false, delete: false, object_kinds: ["person"] },
    }))
    .mockResolvedValueOnce(Response.json({
      ...binding, schema: "dmb_native_graph_explorer_v1", status: "prepared",
      parent_revision_id: "revision-a", operation_id: operationId, review: { summary: "Create a fixture person." },
    }))
    .mockResolvedValueOnce(Response.json({
      ...binding, schema: "dmb_native_graph_change_v1", status: "committed", operation_id: operationId,
      change: { kind: "create_object", created_node_id: "entity-a", expected_revision_id: "revision-a",
        committed_revision_id: "revision-b", verified_revision_id: "revision-b" },
    }));
  const { createManagedNativeGraphApi } = await import("../nativeGraphDemo/managedNativeGraphApi");
  const { api } = createManagedNativeGraphApi("managed-a");
  const base = await api.readCreateContext!();
  const operation = {
    operation_id: operationId, expected_revision_id: base.revision_id,
    kind: "create_object" as const, object_kind: "person" as const, name: "Fixture Person",
  };

  await expect(api.prepare(operation)).resolves.toMatchObject({ status: "prepared" });
  await expect(api.confirmChange!(operation)).resolves.toMatchObject({ status: "verified_change" });
  expect(fetch.mock.calls.map(([path, init]) => {
    const headers = new Headers(init?.headers);
    return [path, headers.get("Content-Type"), headers.get("X-Buddy-Graph-Timing")];
  })).toEqual([
    ["/api/live/native-graph-explorer/create-context", "application/json", null],
    ["/api/live/native-graph-explorer/prepare", "application/json", "1"],
    ["/api/live/native-graph-explorer/confirm", "application/json", "1"],
  ]);
});

it("uses the hosted current Graph read and requests the canonical Graph for export", async () => {
  await setup();
  hostedOrigin();
  const revision = "revision-a";
  const digest = "sha256:graph-a";
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async (_path, init) => {
    const current = new Headers(init?.headers).get("X-Buddy-Graph-Current") === "1";
    return Response.json({
      schema: current ? "dmb_native_graph_current_display_v1" : "dmb_native_graph_explorer_v1",
      managed_world_id: "managed-a",
      native_world_id: "native-a",
      binding_version: 1,
      graph: {
        world_id: "native-a", revision_id: revision,
        graph_sha256: current ? null : digest,
        ...(current ? { display_revision: revision } : {}),
        storage: "postgres", nodes: [], edges: [], limitations: [],
        capabilities: { create: false, connect: false, rename: false, delete: false, object_kinds: [] },
        completeness: {
          status: "complete", listed_entities: 0, omitted_entities: 0, unexamined_entities: 0,
          listed_assertions: 0, omitted_assertions: 0, unexamined_assertions: 0, reasons: [],
        },
      },
    });
  });
  const { createManagedNativeGraphApi } = await import("../nativeGraphDemo/managedNativeGraphApi");
  const { api } = createManagedNativeGraphApi("managed-a");

  await expect(api.readGraph()).resolves.toMatchObject({ display_revision: revision, graph_sha256: null });
  await expect(api.readGraph(undefined, { exact: true })).resolves.toMatchObject({ graph_sha256: digest });
  expect(fetch.mock.calls.map(([, init]) => new Headers(init?.headers).get("X-Buddy-Graph-Current")))
    .toEqual(["1", null]);
});

it.each(routes)("limits current Graph negotiation to an exact display request for %s", async (name, path, body) => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const current = "X-Buddy-Graph-Current";
  const display = "X-Buddy-Graph-Display";

  async function sent(headers: HeadersInit) {
    await api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify(body), headers });
    return new Headers(fetch.mock.calls.at(-1)?.[1]?.headers).get(current);
  }

  expect(await sent({ [current]: "1", [display]: "1" })).toBe(name === "graph" ? "1" : null);
  expect(await sent({ [current]: "1" })).toBeNull();
  expect(await sent({ [current]: "unexpected", [display]: "1" })).toBeNull();
  expect(await sent({ [current]: "1", [display]: "1", [current.toLowerCase()]: "1" })).toBeNull();
  expect(await sent([[current, "1"], [current, "1"], [display, "1"]])).toBeNull();
});

it("scopes the hosted Graph validator and fences confirmation consumption after account change", async () => {
  const api = await setup();
  hostedOrigin();
  api.invalidateHostedGraphAccess("owner-a");
  const validator = "a".repeat(64);
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response(null, { status: 204 }))
    .mockResolvedValueOnce(Response.json({}));
  const headers = { "X-Buddy-Graph-Projection": validator, "X-DMS-Subject": "forged" };
  const { response } = await api.authenticatedApiFetch("/api/live/native-graph-explorer/graph", {
    method: "POST", body: JSON.stringify({ managed_world_id: "managed-a", compact: true }), headers,
  });
  expect(Object.fromEntries(new Headers(fetch.mock.calls[0]?.[1]?.headers)))
    .toEqual({ "content-type": "application/json", "x-buddy-graph-projection": validator });
  api.invalidateHostedGraphAccess("owner-b");
  await expect(response.arrayBuffer()).rejects.toMatchObject({ code: "local_graph_session_changed" });
  await api.authenticatedApiFetch("/api/live/world-containers", { headers });
  expect(new Headers(fetch.mock.calls[1]?.[1]?.headers).has("X-Buddy-Graph-Projection")).toBe(false);
});

it("sends native first-Graph preparation and retained signed confirmation through the hosted client", async () => {
  await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const { prepareNativeFirstWorld, confirmNativeFirstWorld } = await import("./nativeFirstWorldPublicationApi");
  const decisions = [{ assertionId: "tower", decision: "keep" as const }];
  await prepareNativeFirstWorld({ runId: "reviewed-run", decisions });
  const signed = {
    schema: "dmb_native_first_world_confirm_request_v1",
    plan: { schema: "dmb_native_first_world_plan_v1", runId: "reviewed-run", token: "signed-plan-fixture" },
  } as Parameters<typeof confirmNativeFirstWorld>[0];
  await confirmNativeFirstWorld(signed);

  const replies = fetch.mock.calls.map(([path, init]) => [path, JSON.parse(String(init?.body))]);
  expect(replies).toEqual([
    ["/api/live/extract-promote/worldbuilding/first-world/prepare",
      { schema: "dmb_native_first_world_prepare_request_v1", runId: "reviewed-run", decisions }],
    ["/api/live/extract-promote/worldbuilding/first-world/confirm", signed],
  ]);
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  }
});

it("rejects first-Graph requests with the wrong method, scope, or envelope", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch");
  const path = "/api/live/extract-promote/worldbuilding/first-world/prepare";
  const body = { schema: "dmb_first_world_graph_prepare_request_v1", runId: "reviewed-run", decisions: [{ assertionId: "tower", decision: "keep" }] };
  const post = { method: "POST", body: JSON.stringify(body) };
  await expect(api.authenticatedApiFetch(path)).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path + "?world_id=foreign", post)).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path, { ...post, body: JSON.stringify({ ...body, runId: "" }) })).rejects.toThrow(/exact same-origin/);
  expect(fetch).not.toHaveBeenCalled();
});

it("uses only cookies for the exact hosted World list and blocks creation", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ records: [] }));
  await api.listWorldContainers();
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][0]).toBe("/api/live/world-containers");
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.createWorldContainer({ name: "Not allowed" })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses same-origin cookies for an exact hosted World creation request", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ world_id: "created" }));
  const body = { name: "Carnival", request_key: "request_key_0001" };
  await api.createWorldContainer(body);
  expect(fetch).toHaveBeenCalledTimes(1);
  const [path, init] = fetch.mock.calls[0];
  expect(path).toBe("/api/live/world-containers");
  expect(init).toMatchObject({ method: "POST", credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  expect(JSON.parse(String(init?.body))).toEqual(body);
});

it.each([
  "/api/live/native-graph-explorer.evil", "/api/live/native-graph-explorerExtra",
  "/api/live/native-graph-explorer/graph-extra", "/api/live/native-graph-explorer/graph/",
  "/api/live/native-graph-explorer/graph?world=managed-a", "/api/live/native-graph-explorer/graph#fragment",
  "/api/live/native-graph-explorer/operations/read/op-a", "/api/live/native-graph-explorer/../native-graph-explorer/graph",
  "/api/live/native-graph-explorer/%67raph", "/api/live/native-graph-inspection/catalog",
  "/api/live/native-source-inspection/read", "/api/live/agent/turn",
  "https://buddy.example/api/live/native-graph-explorer/graph",
  "https://injected:password@buddy.example/api/live/native-graph-explorer/graph",
  "//outside.invalid/api/live/native-graph-explorer/graph",
])( "blocks hosted lookalike or unsupported path %s before dispatch", async path => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch");
  await expect(api.authenticatedApiFetch(path, { method: "POST", body: "{}" })).rejects.toThrow(/loopback/);
  expect(fetch).not.toHaveBeenCalled();
});

it.each(["https://buddy.example", "https://outside.invalid"])("rejects explicit remote API base %s even on a hosted page", async base => {
  const api = await setup(base);
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch");
  await expect(api.authenticatedApiFetch(routes[0][1], { method: "POST", body: "{}" })).rejects.toThrow(/loopback/);
  expect(fetch).not.toHaveBeenCalled();
});

it("rejects insecure hosted origins, wrong methods, unknown selections and campaign inspection", async () => {
  const api = await setup();
  const fetch = vi.spyOn(globalThis, "fetch");
  hostedOrigin("http://buddy.example/");
  await expect(api.authenticatedApiFetch(routes[0][1], { method: "POST", body: "{}" })).rejects.toThrow(/HTTPS/);
  hostedOrigin();
  await expect(api.authenticatedApiFetch(routes[0][1], { method: "GET" })).rejects.toThrow(/HTTPS/);
  for (const body of [
    { ...entityInspectionBody, selection: { kind: "unknown" } },
    { ...entityInspectionBody, scope: { ...entityInspectionBody.scope, scope_mode: "campaign", campaign_id: "c" } },
  ]) {
    await expect(api.authenticatedApiFetch("/api/live/native-graph-inspection/read", { method: "POST", body: JSON.stringify(body) }))
      .rejects.toThrow(/HTTPS/);
  }
  expect(fetch).not.toHaveBeenCalled();
});

it.each([routes[1], routes[2]])("never replays a hosted %s after auth rejection or an uncertain failure", async (_name, path, body) => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ detail: { code: "graph_auth_required" } }, { status: 401 }))
    .mockRejectedValueOnce(new TypeError("lost response"));
  const init = { method: "POST", body: JSON.stringify(body) };
  const first = await api.authenticatedApiFetch(path, init);
  expect(first.response.status).toBe(401);
  expect(fetch).toHaveBeenCalledTimes(1);
  await expect(api.authenticatedApiFetch(path, init)).rejects.toThrow("lost response");
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(fetch.mock.calls.every(([url]) => url === path)).toBe(true);
});

it.each([
  ["explorer", routes[0][1], routes[0][2]],
  ["inspection", "/api/live/native-graph-inspection/read", entityInspectionBody],
] as const)("invalidates pending hosted %s reads and already-returned bodies on account changes", async (_name, path, body) => {
  const api = await setup();
  hostedOrigin();
  api.invalidateHostedGraphAccess("owner-a");
  let resolveOld!: (value: Response) => void;
  const fetch = vi.spyOn(globalThis, "fetch")
    .mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve; }))
    .mockResolvedValueOnce(Response.json({ account: "b" }));
  const old = api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify(body) });
  const oldRejection = expect(old).rejects.toThrow(/account changed/);
  await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
  api.invalidateHostedGraphAccess("owner-b");
  const current = await api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify(body) });
  resolveOld(Response.json({ account: "a" }));
  await oldRejection;
  api.invalidateHostedGraphAccess(null);
  await expect(current.response.json()).rejects.toThrow(/session changed|account changed/);
});

it("does not invalidate citation reads for inspection, but still invalidates around mutations", async () => {
  const api = await setup();
  const { getReadWaveVersion } = await import("./inFlightReads");
  api.setNativeGraphAccessToken("synthetic-managed-graph-token");
  vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  const before = getReadWaveVersion();
  await api.authenticatedApiFetch("/api/live/native-graph-inspection/read", { method: "POST", body: JSON.stringify(entityInspectionBody) });
  expect(getReadWaveVersion()).toBe(before);
  await api.authenticatedApiFetch(routes[1][1], { method: "POST", body: JSON.stringify(routes[1][2]) });
  expect(getReadWaveVersion()).toBe(before + 2);
});

it("authenticates native complete-object reads with their exact revision pin", async () => {
  const api = await setup();
  api.setNativeGraphAccessToken("synthetic-managed-graph-token");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  const request = {
    schema: "dmb_world_graph_object_projection_request_v1",
    worldId: "managed-a",
    campaignId: "campaign-a",
    revisionPin: "revision-a",
    nodeId: "entity-a",
    scopeMode: "world",
    admissibility: "gm",
  } satisfies Parameters<typeof api.postNativeWorldGraphCompleteObject>[0];

  const scope = { ...entityInspectionBody.scope, scope_mode: "world" as const };
  const signal = new AbortController().signal;
  await Promise.all([api.postNativeWorldGraphCompleteObject(request, scope, signal),
    api.postNativeWorldGraphCompleteObject(request, scope)]);

  expect(fetch).toHaveBeenCalledTimes(1);
  const [url, init] = fetch.mock.calls[0]!;
  expect(url).toBe("/api/live/native-graph-inspection/complete-object");
  expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer synthetic-managed-graph-token");
  expect(init).toMatchObject({ method: "POST", credentials: "same-origin", redirect: "error" });
  expect(JSON.parse(String(init?.body))).toEqual({ request, scope });
  expect(init?.signal?.aborted).toBe(false);
});

it("uses hosted cookies only for a complete-object read with a matching World pin", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  const scope = { ...entityInspectionBody.scope, scope_mode: "world" as const };
  const request = {
    schema: "dmb_world_graph_object_projection_request_v1",
    worldId: scope.managed_world_id,
    campaignId: "campaign-a",
    revisionPin: scope.revision_id,
    nodeId: "entity-a",
    scopeMode: "world",
    admissibility: "gm",
  } satisfies Parameters<typeof api.postNativeWorldGraphCompleteObject>[0];

  await api.postNativeWorldGraphCompleteObject(request, scope);
  expect(fetch.mock.calls[0][1]).toMatchObject({
    credentials: "same-origin", redirect: "error", cache: "no-store",
  });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.postNativeWorldGraphCompleteObject({ ...request, revisionPin: "other" }, scope))
    .rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("authenticates Build authoring identity reads for the selected World", async () => {
  const api = await setup();
  api.setNativeGraphAccessToken("synthetic-managed-graph-token");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({
    scope: { managed_world_id: "managed-a", scope_mode: "world", campaign_id: null },
    identities: [],
  }));

  await expect(api.getNativeAuthoringIdentities("managed-a")).resolves.toEqual([]);
  expect(fetch).toHaveBeenCalledTimes(1);
  const [url, init] = fetch.mock.calls[0]!;
  expect(url).toBe("/api/live/native-graph-inspection/authoring-identities");
  expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer synthetic-managed-graph-token");
  expect(init).toMatchObject({ method: "POST", credentials: "same-origin", redirect: "error" });
});

it("shares pending catalog reads within an account and fences an account switch", async () => {
  const api = await setup();
  hostedOrigin();
  api.invalidateHostedGraphAccess("owner-a");
  let resolveOld!: (response: Response) => void;
  const fetch = vi.spyOn(globalThis, "fetch")
    .mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve; }))
    .mockResolvedValueOnce(Response.json({ records: [] }))
    .mockResolvedValueOnce(Response.json({ records: [] }));
  const first = expect(api.listWorldContainers()).rejects.toThrow(/account changed|session changed/);
  const second = expect(api.listWorldContainers()).rejects.toThrow(/account changed|session changed/);
  await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
  api.invalidateHostedGraphAccess("owner-b");
  await expect(api.listWorldContainers()).resolves.toEqual({ records: [] });
  resolveOld(Response.json({ records: [{ world_id: "owner-a-world" }] }));
  await Promise.all([first, second]);
  await api.listWorldContainers();
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("admits the exact hosted Start Play preview without a local bearer", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const path = "/api/live/world-play-runs/v2/preparation?world_id=managed&entry_scene_id=scene%3Agate";
  const init = { method: "POST", body: JSON.stringify({ playable_artifact_id: "plan" }) };
  await api.authenticatedApiFetch(path, init);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "&world_id=foreign", init)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("sends exact hosted run creation and recovery through the session cookie transport", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const base = "/api/live/world-play-runs/v2/12345678-1234-1234-1234-123456789abc";
  const body = JSON.stringify({ schema_version: "dmb_world_session_create_v1" });
  await api.authenticatedApiFetch(base + "?world_id=managed", { method: "PUT", body });
  await api.authenticatedApiFetch(base + "/creation?world_id=managed");
  await api.authenticatedApiFetch(base + "/creation:cancel?world_id=managed", { method: "POST", body });
  expect(fetch).toHaveBeenCalledTimes(3);
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(base + "/creation?world_id=managed&scope=extra")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("reads effective hosted run content with the session cookie and one World selector", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const path = "/api/live/world-play-runs/v2/12345678-1234-1234-1234-123456789abc/content?world_id=managed";
  await api.authenticatedApiFetch(path);
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", cache: "no-store" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("cancels a dismissed Graph statblock read in the hosted transport", async () => {
  const api = await setup();
  hostedOrigin();
  const controller = new AbortController();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation((_url, init) =>
    new Promise((_resolve, reject) => {
      init?.signal?.addEventListener("abort", () => reject(new DOMException("Cancelled", "AbortError")));
    }),
  );
  const read = api.listWorldMechanicsAssociations("managed", "ent:one", controller.signal);
  await vi.waitFor(() => expect(fetch).toHaveBeenCalledOnce());
  controller.abort();
  await expect(read).rejects.toMatchObject({ name: "AbortError" });
  await vi.waitFor(() => expect(fetch.mock.calls[0][1]?.signal?.aborted).toBe(true));
});

it("reads one Graph node statblock through the hosted session", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json([]));
  await api.listWorldMechanicsAssociations("managed", "ent:one & two");
  const path = "/api/live/world-mechanics/associations?world_id=managed&node_id=ent%3Aone+%26+two";
  expect(fetch.mock.calls[0][0]).toBe(path);
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", cache: "no-store" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  for (const extra of ["&node_id=other", "&world_id=foreign", "&view=picker"]) {
    await expect(api.authenticatedApiFetch(path + extra)).rejects.toThrow(/exact same-origin/);
  }
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("lists hosted World mechanics from the exact picker route using session cookies", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json([]));
  await api.listWorldMechanicsAssociations("managed");
  expect(fetch.mock.calls[0][0]).toBe("/api/live/world-mechanics/associations?world_id=managed");
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", cache: "no-store" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch("/api/live/world-mechanics/associations?world_id=managed", {
    method: "POST", body: "{}",
  })).rejects.toThrow(/exact same-origin/);
  const path = "/api/live/world-mechanics/associations?world_id=managed&view=picker";
  fetch.mockResolvedValueOnce(Response.json({ draft: ["rev_a"] }));
  const signal = new AbortController().signal;
  expect((await api.loadPublishedRevisions("managed", signal)).get("draft")).toEqual(["rev_a"]);
  expect(fetch.mock.calls[1][0]).toBe(path);
  expect(fetch.mock.calls[1][1]).toMatchObject({ credentials: "same-origin", cache: "no-store", signal });
  expect(new Headers(fetch.mock.calls[1][1]?.headers).has("Authorization")).toBe(false);
  for (const extra of ["&world_id=foreign", "&view=picker", "&limit=10"]) {
    await expect(api.authenticatedApiFetch(path + extra)).rejects.toThrow(/exact same-origin/);
  }
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("opens an exact hosted statblock revision using session cookies", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const path = "/api/live/threat-drafts/12345678-1234-1234-1234-123456789abc/mechanics-revisions/rev_exact?world_id=managed";
  await api.authenticatedApiFetch(path);
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", cache: "no-store" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path, { method: "POST", body: "{}" })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("reads the hosted Ingest catalog and exact source using session cookies", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const base = "/api/live/graph-preview/extraction-runs";
  const catalog = base + "?managed_world_id=managed&campaign_id=campaign";
  const inspection = base + "/recap-run/recap-inspection?managed_world_id=managed&expected_run_revision=2&source_revision_id=12345678-1234-1234-1234-123456789abc";
  const candidate = base + "/recap-run/candidate-projection?managed_world_id=managed";
  for (const [index, path] of [catalog, inspection, candidate].entries()) {
    await api.authenticatedApiFetch(path);
    expect(fetch.mock.calls[index][1]).toMatchObject({ credentials: "same-origin", cache: "no-store" });
    expect(new Headers(fetch.mock.calls[index][1]?.headers).has("Authorization")).toBe(false);
    await expect(api.authenticatedApiFetch(path + "&managed_world_id=foreign")).rejects.toThrow(/exact same-origin/);
  }
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("reads and saves hosted Combat Tracker encounters with the session", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const base = "/api/live/combat/encounters";
  for (const [index, suffix] of ["", "/12345678-1234-1234-1234-123456789abc"].entries()) {
    const path = base + suffix + "?world_id=managed";
    await api.authenticatedApiFetch(path);
    expect(fetch.mock.calls[index][1]).toMatchObject({ credentials: "same-origin", cache: "no-store" });
    expect(new Headers(fetch.mock.calls[index][1]?.headers).has("Authorization")).toBe(false);
    await expect(api.authenticatedApiFetch(path + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
    const method = suffix ? "PUT" : "POST";
    await expect(api.authenticatedApiFetch(path, { method: suffix ? "POST" : "PUT", body: "{}" })).rejects.toThrow(/exact same-origin/);
    await expect(api.authenticatedApiFetch(path, { method })).rejects.toThrow(/exact same-origin/);
  }
  await api.authenticatedApiFetch(base + "?world_id=managed", { method: "POST", body: "{}" });
  await api.authenticatedApiFetch(base + "/12345678-1234-1234-1234-123456789abc?world_id=managed", { method: "PUT", body: "{}" });
  const picker = base + "/picker?world_id=managed";
  await api.authenticatedApiFetch(picker);
  await expect(api.authenticatedApiFetch(picker + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(picker, { body: "{}" })).rejects.toThrow(/exact same-origin/);
  for (const method of ["POST", "PUT"]) {
    await expect(api.authenticatedApiFetch(picker, { method, body: "{}" })).rejects.toThrow(/exact same-origin/);
  }
  expect(fetch).toHaveBeenCalledTimes(5);
  for (const [, init] of fetch.mock.calls.slice(2)) {
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
});

it("reads hosted saved-version history and previews exact Combat mechanics", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const draft = "12345678-1234-1234-1234-123456789abc";
  const history = `/api/live/threat-drafts/${draft}/mechanics-revisions?world_id=managed&offset=0`;
  const preview = "/api/live/combat/encounters/saved-mechanics/preview?world_id=managed";
  await api.authenticatedApiFetch(history);
  await api.authenticatedApiFetch(preview, { method: "POST", body: "{}" });
  await expect(api.authenticatedApiFetch(history + "&offset=1")).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(preview)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
});

it("routes hosted Combat adoption and recovery through same-origin session transport", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const base = "/api/live/combat/encounters/12345678-1234-1234-1234-123456789abc/mechanics-adoptions";
  const operation = "87654321-1234-1234-1234-123456789abc";
  const world = "?world_id=managed";
  await api.authenticatedApiFetch(base + world, { method: "POST", body: "{}" });
  await api.authenticatedApiFetch(base + ":cancel" + world, { method: "POST", body: "{}" });
  await api.authenticatedApiFetch(base + "/" + operation + world);
  await api.authenticatedApiFetch(base + world + "&before_operation_id=" + operation);
  await expect(api.authenticatedApiFetch(base + ":cancel" + world)).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(base + world + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(4);
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
});

it("uses the hosted session for both Combat actor previews", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  for (const kind of ["accepted-mechanics", "world-mechanics"]) {
    const path = `/api/live/combat/encounters/${kind}/preview?world_id=managed`;
    await api.authenticatedApiFetch(path, { method: "POST", body: "{}" });
    await expect(api.authenticatedApiFetch(path)).rejects.toThrow(/exact same-origin/);
    await expect(api.authenticatedApiFetch(path + "&world_id=foreign", {
      method: "POST", body: "{}",
    })).rejects.toThrow(/exact same-origin/);
  }
  expect(fetch).toHaveBeenCalledTimes(2);
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store", method: "POST" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
});

it("starts and reloads a hosted World conversation through the DungeonMind session", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const base = "/api/live/agent/worlds/managed/conversation";
  await api.authenticatedApiFetch(base + "?limit=25");
  await api.authenticatedApiFetch(base + "/new", { method: "POST", body: "{}" });
  await api.authenticatedApiFetch(base + "s/active/messages?limit=25");
  await expect(api.authenticatedApiFetch(base + "/new?world_id=foreign", {
    method: "POST", body: "{}",
  })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(3);
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
});

it("uses hosted same-origin credentials for exactly the draft read and edit routes", async () => {
  await setup();
  hostedOrigin();
  const { openConversationDraft, saveConversationDraft } = await import("./conversationDraftApi");
  const fetch = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ revision: 1, markdown: "Original" }))
    .mockResolvedValueOnce(Response.json({ revision: 2, markdown: "Edited" }));
  const scope = {
    worldId: "managed",
    conversationId: "11111111-1111-4111-8111-111111111111",
    turnId: "22222222-2222-4222-8222-222222222222",
  };
  await expect(openConversationDraft(scope)).resolves.toEqual({ revision: 1, markdown: "Original" });
  await expect(saveConversationDraft(scope, 1, "Edited")).resolves.toEqual({ revision: 2, markdown: "Edited" });
  const path = `/api/live/agent/worlds/managed/conversations/${scope.conversationId}/drafts/${scope.turnId}`;
  expect(fetch.mock.calls.map(call => call[0])).toEqual([path, path]);
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", mode: "same-origin" });
  expect(fetch.mock.calls[1][1]).toMatchObject({ method: "PUT", credentials: "same-origin", mode: "same-origin" });
  expect(JSON.parse(String(fetch.mock.calls[1][1]?.body))).toEqual({ expected_revision: 1, markdown: "Edited" });
});

it("reads earlier image directions with the exact hosted session route", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ items: [] }));
  const { listPreparedImages } = await import("../media/PreparedBuildImage");
  const conversation = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee";
  const path = `/api/live/media/images/preparations/list?world_id=elderwyld&conversation_id=${conversation}`;

  await expect(listPreparedImages("elderwyld", conversation)).resolves.toEqual([]);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][0]).toBe(path);
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "&world_id=other")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses the hosted session only for exact read-only variant approval", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ status: "unavailable" }));
  const id = "12345678-1234-1234-1234-123456789abc";
  const path = `/api/live/agent/worlds/managed/conversations/${id}/turns/${id}/variant-approval`;
  await api.authenticatedApiFetch(path);
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path, { method: "POST" })).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path + "?review=other")).rejects.toThrow(/exact same-origin/);
});

it.each(["creatures", "requests/11111111-1111-4111-8111-111111111111"])(
  "reads world mechanics through exact hosted %s route",
  async suffix => {
    const api = await setup();
    hostedOrigin();
    api.setNativeGraphAccessToken("local-bearer");
    const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
    const path = `/api/live/world-mechanics/associations/${suffix}?world_id=managed`;
    await api.authenticatedApiFetch(path);
    const [, init] = fetch.mock.calls[0];
    expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
    await expect(api.authenticatedApiFetch(path + "&world_id=other")).rejects.toThrow(/exact same-origin/);
    expect(fetch).toHaveBeenCalledTimes(1);
  },
);

it("uses the hosted session for exact saved PDF review reads", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ items: [] }));
  const list = "/api/live/agent/worlds/elderwyld/build-pdf-sources/statblock-reviews";
  const id = "12345678-1234-1234-1234-123456789abc";
  const detail = list + "/" + id;
  const status = detail + "/publication";
  const revision = status + "/statblock?draft_id=" + id + "&revision_id=rev_saved";
  for (const path of [list, detail, status, revision]) {
    await api.authenticatedApiFetch(path);
    const [url, init] = fetch.mock.calls.at(-1)!;
    expect(url).toBe(path);
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store", redirect: "error" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(detail + "?world_id=foreign")).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(revision + "&revision_id=other")).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(status, { method: "POST", body: "{}" })).rejects.toThrow(/exact same-origin/);
  const save = { method: "PUT", body: JSON.stringify({ expected_revision: 1, definition: {}, regions: [] }) };
  await api.authenticatedApiFetch(detail, save);
  const [url, init] = fetch.mock.calls.at(-1)!;
  expect(url).toBe(detail);
  expect(init).toMatchObject({ method: "PUT", credentials: "same-origin", redirect: "error" });
  expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  for (const path of [list, status, detail + "?world_id=other"]) {
    await expect(api.authenticatedApiFetch(path, save)).rejects.toThrow(/exact same-origin/);
  }
  await expect(api.authenticatedApiFetch(detail, { ...save, body: "{}" })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(5);
});

it("uses the hosted session for each exact PDF publication step", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const id = "12345678-1234-1234-1234-123456789abc";
  const root = "/api/live/agent/worlds/elderwyld/build-pdf-sources/statblock-reviews/" + id;
  const post = { method: "POST" };
  const accept = { ...post, body: JSON.stringify({
    operation_id: id, expected_revision: 1, expected_draft_version: 1,
    validation_receipt: {}, validation_definition_digest: "sha256:example",
  }) };
  for (const [path, options] of [
    ...["creature-draft", "validate", "publication"].map(operation =>
      [root + "/" + operation + "?expected_revision=1", post] as const),
    [root + "/accept/" + id, accept] as const,
  ]) {
    await api.authenticatedApiFetch(path, options);
    const [url, init] = fetch.mock.calls.at(-1)!;
    expect(url).toBe(path);
    expect(init).toMatchObject({ method: "POST", credentials: "same-origin", redirect: "error" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(root + "/publication?expected_revision=1&expected_revision=2", post)).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(root + "/validate?expected_revision=1", accept)).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(root + "/accept/" + id, post)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(4);
});

it("reads captured diagnostic prompts through the hosted session", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({ results: [] }));
  const id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee";
  await api.getWorldAgentTurnPrompt("elderwyld", id, id, id);
  await api.getWorldAgentTurnPrompts("elderwyld", id, [{ trace_id: id, provider_attempt_id: id }]);
  expect(fetch).toHaveBeenCalledTimes(2);
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store", redirect: "error" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(
    `/api/live/agent/worlds/elderwyld/conversation/turns/${id}/context-trace/prompts`,
    { method: "POST", body: JSON.stringify({ prompts: [], extra: true }) },
  )).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("reads a hosted conversation name without enabling name writes", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ title: "Saved" }));
  const path = "/api/live/agent/worlds/elderwyld/conversations/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee/name";
  await api.authenticatedApiFetch(path);
  expect(fetch).toHaveBeenCalledOnce();
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", cache: "no-store" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path, { method: "PUT", body: "{}" })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledOnce();
});

it("uses the hosted session for retained PDF evidence in Build", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const root = "/api/live/agent/worlds/elderwyld/build-pdf-sources";
  const locator = { method: "POST", body: JSON.stringify({ source_revision_id: "retained-revision" }) };
  for (const [path, request] of [
    [root + "?after=", undefined],
    [root + "?after=cursor", undefined],
    [root + "/open", locator],
    [root + "/region:validate", locator],
  ] as const) {
    await api.authenticatedApiFetch(path, request);
    const [url, init] = fetch.mock.calls.at(-1)!;
    expect(url).toBe(path);
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store", redirect: "error" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(root + "?after=&after=other")).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(root + "/open?world_id=foreign", locator)).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(root + "/ocr", locator)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(4);
});

it("uses the hosted session for binary PDF admission to the selected World", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const path = "/api/live/agent/worlds/elderwyld/build-pdf-sources?admission_id=12345678-1234-1234-1234-123456789abc";
  const body = new File(["%PDF-1.7"], "fixture.pdf", { type: "application/pdf" });
  const upload = {
    method: "POST", body,
    headers: new Headers({ "Content-Type": "application/pdf", "X-Pdf-Created-At": "2026-11-15T00:00:00Z" }),
  };
  await api.authenticatedApiFetch(path, upload);
  const [url, init] = fetch.mock.calls[0]!;
  expect(url).toBe(path);
  expect(init?.body).toBe(body);
  expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  const headers = new Headers(init?.headers);
  expect(headers.has("Authorization")).toBe(false);
  expect(headers.get("Content-Type")).toBe("application/pdf");
  expect(headers.get("X-Pdf-Created-At")).toBe(upload.headers.get("X-Pdf-Created-At"));
  await expect(api.authenticatedApiFetch(path + "&world_id=foreign", upload)).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path, { ...upload, body: "{}" })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses the hosted session to extract a statblock review from retained PDF regions", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const root = "/api/live/agent/worlds/elderwyld/build-pdf-sources/statblock-reviews/12345678-1234-1234-1234-123456789abc";
  const body = JSON.stringify({
    regions: [{ source_revision_id: "retained-revision", page: 1 }],
    instruction: "Use the printed action names.", edition: "2024", whole_pdf: true,
  });
  await api.authenticatedApiFetch(root + "/from-regions", { method: "POST", body });
  const [url, options] = fetch.mock.calls[0]!;
  expect(url).toBe(root + "/from-regions");
  expect(options).toMatchObject({ method: "POST", body, credentials: "same-origin", redirect: "error" });
  expect(new Headers(options?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(root + "/from-regions?world_id=other", { method: "POST", body })).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(root + "/from-regions", { method: "POST", body: "{}" })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses the hosted session to append a PDF review to an exact saved draft", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const id = "12345678-1234-1234-1234-123456789abc";
  const path = "/api/live/agent/worlds/elderwyld/build-pdf-sources/statblock-reviews/" + id + "/append/" + id;
  const append = { method: "POST", body: JSON.stringify({ operation_id: id, expected_revision: 1, base: { revision_id: "rev_saved" } }) };
  await api.authenticatedApiFetch(path, append);
  const [url, init] = fetch.mock.calls[0]!;
  expect(url).toBe(path);
  expect(init).toMatchObject({ ...append, credentials: "same-origin", redirect: "error" });
  expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "?world_id=other", append)).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path, { ...append, body: "{}" })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("reads image capabilities for the selected hosted World", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ models: [] }));
  const path = "/api/live/media/images/capabilities?world_id=elderwyld";
  await api.authenticatedApiFetch(path);
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", cache: "no-store" });
  await expect(api.authenticatedApiFetch(path + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledOnce();
});

it("uses the hosted session for Worldbuilding extraction of an exact saved page", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({}));
  const path = "/api/live/graph-preview/extraction-runs";
  const request = { document_id: "00000000-0000-4000-8000-000000000001",
    expected_revision: 2, expected_content_sha256: "sha256:" + "a".repeat(64) };
  await api.launchExtractionRun(request);
  expect(fetch).toHaveBeenCalledWith(path, expect.objectContaining({
    method: "POST", credentials: "same-origin", mode: "same-origin", body: JSON.stringify(request),
  }));
  await expect(api.launchExtractionRun({ ...request, expected_revision: 0 })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it.each(["prepare", "confirm"])("uses exact hosted transport for PDF Event %s", async action => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({}));
  const path = `/api/live/worlds/managed/pdf-adventure-events/${action}`;
  const init = { method: "POST", body: JSON.stringify({ fixture: true }) };
  await api.authenticatedApiFetch(path, init);
  expect(fetch).toHaveBeenCalledWith(path, expect.objectContaining({
    method: "POST", credentials: "same-origin", mode: "same-origin",
  }));
  await expect(api.authenticatedApiFetch(path + "?world_id=foreign", init)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses the hosted session for exact native Build source status and admission", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const id = "12345678-1234-1234-1234-123456789abc";
  const path = "/api/live/workspace-documents/" + id + "/native-world-source";
  await api.getNativeWorldSourceAdmissionStatus(id, 1);
  await api.admitNativeWorldSource(id, 1, "a".repeat(64));
  expect(fetch.mock.calls.map(([url]) => url)).toEqual([path + "?expected_revision=1", path]);
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", redirect: "error" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.admitNativeWorldSource(id, 1, "invalid")).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path + "?world_id=other")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it.each(["pdf", "text"])("uses the hosted session to withdraw a pinned %s source", async kind => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, { status: 204 }));
  const path = "/api/live/agent/worlds/elderwyld/build-source-withdrawals";
  const request = { method: "POST", body: JSON.stringify({ kind, revision_id: "retained-revision" }) };
  await api.authenticatedApiFetch(path, request);
  const [url, init] = fetch.mock.calls[0]!;
  expect(url).toBe(path);
  expect(init).toMatchObject({ ...request, credentials: "same-origin", redirect: "error" });
  expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "?world_id=other", request)).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path, { ...request, body: JSON.stringify({ kind }) })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses hosted cookies for exact saved statblock revision operations", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const draft = "/api/live/threat-drafts/11111111-1111-4111-8111-111111111111";
  const operation = draft + "/mechanics-revision-operations/22222222-2222-4222-8222-222222222222";
  await api.authenticatedApiFetch(draft + "/mechanics-revisions", {
    method: "POST", body: JSON.stringify({ world_id: "managed" }),
  });
  await api.authenticatedApiFetch(operation + "?world_id=managed");
  await api.authenticatedApiFetch(operation + ":recover?world_id=managed", { method: "POST" });
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(operation + "?world_id=managed&world_id=other"))
    .rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("archives only an exact saved statblock version through the hosted session", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, { status: 204 }));
  const path = "/api/live/threat-drafts/11111111-1111-4111-8111-111111111111/saved-statblock?world_id=managed";
  const init = { method: "DELETE" };
  await api.authenticatedApiFetch(path + "&expected_version=1", init);
  const [, sent] = fetch.mock.calls[0];
  expect(sent).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(new Headers(sent?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path, init)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});


it("associates mechanics with a creature in the same hosted World", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  const path = "/api/live/world-mechanics/associations?world_id=managed";
  const command = (world: string) => ({ method: "POST", body: JSON.stringify({ target: { managed_world_id: world } }) });
  await api.authenticatedApiFetch(path, command("managed"));
  const [, sent] = fetch.mock.calls[0];
  expect(sent).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(new Headers(sent?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path, command("other"))).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses the hosted session for status, prepare, and confirm of an exact creature draft", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const path = "/api/live/threat-drafts/11111111-1111-4111-8111-111111111111/native-creature";
  await api.authenticatedApiFetch(path + "?world_id=managed");
  await api.authenticatedApiFetch(path + "/prepare", { method: "POST", body: '{"world_id":"managed"}' });
  await api.authenticatedApiFetch(path + "/confirm", { method: "POST", body: '{"review":{"world_id":"managed"}}' });
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(path + "/confirm?world_id=managed", {
    method: "POST", body: '{"review":{"world_id":"managed"}}',
  })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(3);
});

it.each(["", "/11111111-1111-4111-8111-111111111111/revisions/1"])(
  "reads hosted session evidence at the exact World route %s",
  async suffix => {
    const api = await setup();
    hostedOrigin();
    api.setNativeGraphAccessToken("local-bearer");
    const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
    const path = `/api/live/world-session-evidence${suffix}?world_id=managed`;
    await api.authenticatedApiFetch(path);
    const [, init] = fetch.mock.calls[0];
    expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
    await expect(api.authenticatedApiFetch(path + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
    expect(fetch).toHaveBeenCalledTimes(1);
  },
);

it("opens a saved Play review only through the exact hosted World route", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  const path = "/api/live/world-play-runs/v2/11111111-1111-4111-8111-111111111111/review?world_id=managed";
  await api.authenticatedApiFetch(path);
  const [, init] = fetch.mock.calls[0];
  expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it.each(["", "/22222222-2222-4222-8222-222222222222"])(
  "reads owned hosted Play scene proposals at the exact route %s", async suffix => {
    const api = await setup();
    hostedOrigin();
    api.setNativeGraphAccessToken("local-bearer");
    const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
    const path = `/api/live/world-play-runs/v2/11111111-1111-4111-8111-111111111111/content/proposals${suffix}?world_id=managed`;
    await api.authenticatedApiFetch(path);
    const [, init] = fetch.mock.calls[0];
    expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
    await expect(api.authenticatedApiFetch(path + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
    expect(fetch).toHaveBeenCalledTimes(1);
  },
);

it("submits a scene proposal only at its exact hosted Play route", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  const collection = "/api/live/world-play-runs/v2/11111111-1111-4111-8111-111111111111/content/proposals";
  const init = { method: "POST", body: JSON.stringify({ instruction: "Describe the gate" }) };
  await api.authenticatedApiFetch(collection + "/22222222-2222-4222-8222-222222222222?world_id=managed", init);
  const [, sent] = fetch.mock.calls[0];
  expect(sent).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(new Headers(sent?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(collection + "?world_id=managed", init)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("saves Play progress through the exact hosted World route", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({}));
  const runId = "11111111-1111-4111-8111-111111111111";
  const path = `/api/live/world-play-runs/v2/${runId}/progress?world_id=managed`;
  const request = { method: "PUT", body: JSON.stringify({ expected_run_revision: 2, progress: {} }) };
  await api.authenticatedApiFetch(path, request);
  expect(fetch.mock.calls[0]).toEqual([path, expect.objectContaining({
    method: "PUT", credentials: "same-origin", mode: "same-origin",
  })]);
  await expect(api.authenticatedApiFetch(path + "&world_id=foreign", request)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses hosted cookies for exact owned Play review commands", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  const id = "11111111-1111-4111-8111-111111111111";
  const path = `/api/live/world-play-runs/v2/${id}/review/commands/${id}?world_id=managed`;
  for (const action of ["end", "save", "reopen"]) {
    await api.authenticatedApiFetch(path, { method: "PUT", body: JSON.stringify({ action }) });
    const [, init] = fetch.mock.calls.at(-1)!;
    expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(path, { method: "PUT", body: '{"action":"unknown"}' }))
    .rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("saves Play editions with hosted cookies and the exact commit schema", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  const id = "11111111-1111-4111-8111-111111111111";
  const path = `/api/live/world-play-runs/v2/${id}/content/commands/${id}?world_id=managed`;
  const init = { method: "PUT", body: JSON.stringify({ schema_version: "dmb_world_play_run_content_commit_v1" }) };
  await api.authenticatedApiFetch(path, init);
  const [, sent] = fetch.mock.calls[0];
  expect(sent).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(new Headers(sent?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path, { ...init, body: "{}" })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses hosted transport only for recap object requests with a matching World pin", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const path = "/api/live/native-source-inspection/published-recap/objects";
  const body = {
    managed_world_id: "managed", campaign_id: "campaign", session_id: "session",
    source_artifact_id: "source", source_revision_id: "revision",
    scope: { managed_world_id: "managed", scope_mode: "world", campaign_id: null,
      native_world_id: "native", revision_id: "graph-revision", binding_version: 1 },
  };
  await api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify(body) });
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", cache: "no-store", redirect: "error" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path, {
    method: "POST", body: JSON.stringify({ ...body, managed_world_id: "foreign" }),
  })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it.each(["conversation/turns", "plan-proposals"])("reads saved %s evidence with hosted cookies and exact citation selectors", async (subject) => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  const path = `/api/live/agent/worlds/managed/${subject}/11111111-1111-4111-8111-111111111111/graph-evidence?claim_id=claim&anchor_id=anchor`;
  await api.authenticatedApiFetch(path);
  const [, init] = fetch.mock.calls[0];
  expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "&anchor_id=foreign")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("reads exact hosted Plan terminal diagnostics using the session cookie", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ availability: "unavailable" }));
  const path = "/api/live/world-plan-edit/actions/11111111-1111-4111-8111-111111111111/terminal-diagnostic?world_id=managed";
  await api.authenticatedApiFetch(path);
  const [, init] = fetch.mock.calls[0];
  expect(init).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
  expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("sends hosted work-plan commands through exact same-origin routes", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const id = "12345678-1234-1234-1234-123456789abc";
  const path = `/api/live/agent/worlds/managed/conversations/${id}/work-plans/${id}`;
  for (const [url, method] of [[path, "GET"], [path, "PUT"], [path + "/continue", "POST"]]) {
    await api.authenticatedApiFetch(url, { method, body: method === "GET" ? undefined : "{}" });
    const [sent, init] = fetch.mock.calls.at(-1)!;
    expect(sent).toBe(url);
    expect(init).toMatchObject({ method, credentials: "same-origin", redirect: "error" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(path + "/continue", { method: "PUT", body: "{}" })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("opens and reviews an exact Plan proposal with hosted cookies", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  const path = "/api/live/agent/worlds/managed-a/plan-proposals/11111111-1111-4111-8111-111111111111/review";
  const init = { method: "POST", body: JSON.stringify({ command_id: "command", operation: "open" }) };

  await api.authenticatedApiFetch(path);
  await api.authenticatedApiFetch(path, init);
  for (const [, options] of fetch.mock.calls) {
    expect(options).toMatchObject({ credentials: "same-origin", redirect: "error", cache: "no-store" });
    expect(new Headers(options?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(path + "?world=foreign", init)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("uses hosted session cookies for Manual knowledge preview and confirmation", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const body = { worldId: "managed", campaignId: "managed", sourceRunId: "saved-build-run", proposals: [] };
  for (const phase of ["prepare", "commit"]) {
    const path = `/api/live/graph-authoring/${phase}`;
    await api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify(body) });
    const [url, init] = fetch.mock.calls.at(-1)!;
    expect(url).toBe(path);
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store", redirect: "error" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
    await expect(api.authenticatedApiFetch(path, {
      method: "POST", body: JSON.stringify({ ...body, campaignId: "foreign" }),
    })).rejects.toThrow(/exact same-origin/);
  }
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("selects a Play run through the exact hosted World route", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({}));
  const path = "/api/live/world-play-runs/v2/active?world_id=managed";
  const request = { method: "PUT", body: JSON.stringify({ run_id: "11111111-1111-4111-8111-111111111111" }) };
  await api.authenticatedApiFetch(path, request);
  expect(fetch.mock.calls[0]).toEqual([path, expect.objectContaining({
    method: "PUT", credentials: "same-origin", mode: "same-origin",
  })]);
  await expect(api.authenticatedApiFetch(path + "&world_id=foreign", request)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses the hosted session for exact conversation recovery and receipt reads", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-only-fixture");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const commandId = "11111111-1111-4111-8111-111111111111";
  const operationId = "22222222-2222-4222-8222-222222222222";
  const request = {
    schema: "dmb_agent_new_conversation_resolution_request_v1",
    resolution_operation_id: operationId,
    original_command: {
      world_id: "managed", command_id: commandId, expected_pointer_revision: 2,
      expected_active_conversation_id: null,
    },
    expected_current_pointer_revision: 3,
    expected_current_active_conversation_id: null,
  } as const;
  const path = `/api/live/agent/worlds/managed/conversation/commands/${commandId}`;
  const receipt = `${path}/resolutions/${operationId}?original_pointer_revision=2&original_active_conversation_id=null&current_pointer_revision=3&current_active_conversation_id=null`;
  await api.postWorldCommandResolution(request);
  await api.getWorldCommandResolution(request);
  expect(fetch).toHaveBeenNthCalledWith(1, path + "/resolve", expect.objectContaining({
    method: "POST", credentials: "same-origin",
  }));
  expect(fetch).toHaveBeenNthCalledWith(2, receipt, expect.objectContaining({ credentials: "same-origin" }));
  for (const [, init] of fetch.mock.calls) {
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(receipt + "&current_pointer_revision=4")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("checks recap names through the hosted World route", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({}));
  const path = "/api/live/recap-name-review";
  const request = { method: "POST", body: JSON.stringify({
    operation: "generate_recap_memory", managed_world_id: "managed", raw_text: "A keeper scouts Mireward.",
  }) };
  await api.authenticatedApiFetch(path, request);
  expect(fetch.mock.calls[0]).toEqual([path, expect.objectContaining({
    method: "POST", credentials: "same-origin", mode: "same-origin",
  })]);
  await expect(api.authenticatedApiFetch(path + "?world_id=foreign", request)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses the hosted session for exact Worldbuilding evidence corrections", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({}));
  const path = "/api/live/extract-promote/runs/saved-run/evidence-corrections";
  const init = { method: "POST", body: JSON.stringify({ parentRunId: "saved-run" }) };
  await api.authenticatedApiFetch(path, init);
  expect(fetch).toHaveBeenCalledWith(path, expect.objectContaining({
    method: "POST", credentials: "same-origin", mode: "same-origin",
  }));
  await expect(api.authenticatedApiFetch(path + "?world_id=foreign", init)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it.each([
  "/api/live/graph-preview/extraction-runs/saved-run",
  "/api/live/graph-preview/extraction-runs/run%3Areviewed",
  "/api/live/graph-preview/extraction-runs/saved-run/build-context",
  "/api/live/graph-preview/extraction-runs/run%3Areviewed/build-context",
  "/api/live/extract-promote/runs/saved-run/review-package",
  "/api/live/extract-promote/runs/run%3Areviewed/review-package",
  "/api/live/extract-promote/runs/saved-run/frozen-source-spans",
  "/api/live/extract-promote/runs/run%3Areviewed/frozen-source-spans",
])("uses the hosted session for exact saved extraction reads at %s", async path => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({}));
  await api.authenticatedApiFetch(path, { headers: { Authorization: "Bearer local-only-fixture" } });
  const [url, init] = fetch.mock.calls[0]!;
  expect(url).toBe(path);
  expect(init).toMatchObject({ credentials: "same-origin", mode: "same-origin" });
  expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "?world_id=foreign")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("reopens a Build extraction whose saved run ID contains a colon", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const base = "/api/live/graph-preview/extraction-runs/";
  await api.getExtractionRunStatus("run:reviewed");
  expect(fetch).toHaveBeenCalledWith(base + "run%3Areviewed/build-context", expect.objectContaining({
    credentials: "same-origin", mode: "same-origin", redirect: "error",
  }));
  for (const invalid of ["run%2Freviewed", "run%253Areviewed", "run%3Freviewed"]) {
    await expect(api.authenticatedApiFetch(base + invalid + "/build-context")).rejects.toThrow(/exact same-origin/);
  }
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("keeps server HTML and local setup commands out of failed authoring responses", async () => {
  const api = await setup();
  hostedOrigin();
  vi.spyOn(globalThis,"fetch").mockResolvedValue(new Response("Internal Server Error",{status:500}));
  await expect(api.createWorldOwnedPlan({
    schema_version:"dmb_workspace_document_create_v2", scope_mode:"world", world_id:"managed", title:"Plan",
  })).rejects.toMatchObject({message:"Buddy returned an unreadable response (HTTP 500).",status:500});
});

it("uses the hosted session for World Plan inventory and creation", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const path = "/api/live/workspace-documents/world-plans";
  const body = {
    schema_version: "dmb_workspace_document_create_v2", scope_mode: "world",
    world_id: "managed", title: "Plan",
  } as const;
  await api.listWorldOwnedPlans("managed");
  await api.createWorldOwnedPlan(body);
  expect(fetch).toHaveBeenNthCalledWith(1, path + "?world_id=managed", expect.objectContaining({
    credentials: "same-origin", mode: "same-origin",
  }));
  expect(fetch).toHaveBeenNthCalledWith(2, path, expect.objectContaining({
    method: "POST", credentials: "same-origin", mode: "same-origin",
  }));
  await expect(api.authenticatedApiFetch(path + "?world_id=foreign", {
    method: "POST", body: JSON.stringify(body),
  })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("loads a historical recap with the hosted session for the selected World", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-only-fixture");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({}));
  const path = "/api/live/graph-preview/extraction-runs/saved/recap-projection?managed_world_id=managed";
  await api.getHistoricalRecapWorldProjection("saved", "managed");
  expect(fetch).toHaveBeenCalledWith(path, expect.objectContaining({ credentials: "same-origin" }));
  expect(new Headers(fetch.mock.calls[0]?.[1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "&managed_world_id=foreign")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it.each([false, true])("routes recap evidence correction for hosted=%s", async (hosted) => {
  const api = await setup();
  if (hosted) hostedOrigin();
  api.setNativeGraphAccessToken("synthetic-local-token");
  const { correctRecapRunEvidence } = await import("./extractPromoteApi");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
    Response.json({ message: "Fixture refusal" }, { status: 409 }),
  );
  await expect(correctRecapRunEvidence({
    parentRunId: "saved-run", parentCandidateSha256: "a".repeat(64), corrections: [],
  }, "managed")).rejects.toThrow("Fixture refusal");
  const [url, init] = fetch.mock.calls[0]!;
  const route = "/api/live/extract-promote/runs/saved-run/recap-evidence-corrections";
  expect(url).toBe(hosted ? route + "?managed_world_id=managed" : route);
  expect(new Headers(init?.headers).get("Authorization")).toBe(
    hosted ? null : "Bearer synthetic-local-token",
  );
});

it("reopens a saved image direction under its hosted World", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const path = "/api/live/media/images/preparations/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee?world_id=elderwyld";
  await api.authenticatedApiFetch(path);
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", cache: "no-store" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledOnce();
});

it("reads hosted image model catalog pages under one World", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ models: [] }));
  const path = "/api/live/media/images/catalog?cursor=page-2&world_id=elderwyld";
  await api.authenticatedApiFetch(path);
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin", cache: "no-store" });
  await expect(api.authenticatedApiFetch(path + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path + "&unknown=value")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledOnce();
});

it("browses a hosted World library and exact private preview", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ items: [] }));
  const path = "/api/live/media/images/library?world_id=elderwyld";
  await api.authenticatedApiFetch(path);
  await api.authenticatedApiFetch("/api/live/media/images/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee");
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store" });
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
  await expect(api.authenticatedApiFetch(path + "&before_id=orphan")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("opens World Runbook inventory with the hosted session", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-only-fixture");
  const inventory = {
    schema_version: "dmb_world_owned_runbooks_list_v2",
    scope_mode: "world", world_id: "managed", records: [],
  };
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json(inventory));
  await expect(api.listWorldOwnedRunbooks("managed")).resolves.toEqual(inventory);
  const [url, init] = fetch.mock.calls[0]!;
  expect(url).toBe("/api/live/workspace-documents/world-runbooks?world_id=managed");
  expect(init).toMatchObject({ credentials: "same-origin", mode: "same-origin" });
  expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(String(url) + "&world_id=foreign")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses the hosted session for a pinned Runbook revision", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({}));
  const path = "/api/live/workspace-documents/world-runbooks/00000000-0000-4000-8000-000000000001/committed-revision/2?world_id=managed";
  const exact = path + "&expected_sha256=" + "a".repeat(64);
  await api.authenticatedApiFetch(exact);
  expect(fetch).toHaveBeenCalledWith(exact, expect.objectContaining({
    credentials: "same-origin", mode: "same-origin",
  }));
  await expect(api.authenticatedApiFetch(path)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("uses hosted transport for the exact scene template read and cancel", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const root = "/api/live/combat/scene-templates";
  const path = root + "/11111111-1111-4111-8111-111111111111/scenes/scene%3Agate?world_id=managed";
  await api.authenticatedApiFetch(path);
  const cancel = root + "/cancel?world_id=managed";
  const request = { method: "POST", body: JSON.stringify({ schema_version: "dmb_scene_template_create_v1" }) };
  await api.authenticatedApiFetch(cancel, request);
  expect(fetch.mock.calls).toEqual([
    [path, expect.objectContaining({ credentials: "same-origin", mode: "same-origin" })],
    [cancel, expect.objectContaining({ method: "POST", credentials: "same-origin", mode: "same-origin" })],
  ]);
  await expect(api.authenticatedApiFetch(cancel + "&world_id=foreign", request)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("uses hosted transport for exact run encounter routes and adoption pagination", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const id = "11111111-1111-4111-8111-111111111111";
  const root = `/api/live/combat/run-encounters/${id}/scenes/scene%3Agate`;
  const path = `${root}/encounters/${id}/mechanics-adoptions?world_id=managed&limit=5`;
  await api.authenticatedApiFetch(path);
  const materialize = root + "?world_id=managed";
  const request = { method: "POST", body: JSON.stringify({ schema_version: "dmb_scene_encounter_materialize_v1" }) };
  await api.authenticatedApiFetch(materialize, request);
  expect(fetch.mock.calls).toEqual([
    [path, expect.objectContaining({ credentials: "same-origin", mode: "same-origin" })],
    [materialize, expect.objectContaining({ method: "POST", credentials: "same-origin", mode: "same-origin" })],
  ]);
  await expect(api.authenticatedApiFetch(path + "&limit=6")).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(materialize + "&limit=5", request)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
  for (const suffix of ["", "/inspect", "/cancel"]) {
    const url = root + suffix + "?world_id=managed";
    const post = (v: number) => api.authenticatedApiFetch(url, { method: "POST",
      body: JSON.stringify({ schema_version: "dmb_scene_encounter_materialize_v" + v }) });
    for (const version of [1, 2]) {
      fetch.mockResolvedValueOnce(Response.json({}));
      await post(version);
    }
    await expect(post(3)).rejects.toThrow(/exact same-origin/);
  }
  expect(fetch).toHaveBeenCalledTimes(8);
});

it("reads the managed graph projection on the exact hosted route", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({}));
  const path = "/api/live/world-graph/managed-projection";
  const body = { schema: "dmb_managed_world_graph_projection_request_v1", managedWorldId: "managed" };
  const init = { method: "POST", body: JSON.stringify(body) };
  await api.authenticatedApiFetch(path, init);
  expect(fetch).toHaveBeenCalledWith(path, expect.objectContaining({
    method: "POST", credentials: "same-origin", mode: "same-origin",
  }));
  await expect(api.authenticatedApiFetch(path + "?world_id=foreign", init)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("reads recap usage through the exact hosted revision route", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-only-fixture");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({}));
  const path = "/api/live/graph-preview/extraction-runs/recap-run/usage?managed_world_id=managed&expected_run_revision=2";
  await api.authenticatedApiFetch(path);
  expect(fetch).toHaveBeenCalledWith(path, expect.objectContaining({ credentials: "same-origin" }));
  expect(new Headers(fetch.mock.calls[0]?.[1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "&expected_run_revision=3")).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("replays only the original one-request Page save on hosted Buddy", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-only-fixture");
  const fetch = vi.spyOn(globalThis, "fetch")
    .mockRejectedValueOnce(new TypeError("connection lost"))
    .mockResolvedValueOnce(Response.json({ document_id: "page", writer_ok: true }));
  const path = "/api/live/tiptap/markdown-write/page-save";
  const body = { world_id: "managed", document_id: "page", markdown: "Exact text",
    expected_revision: 2, expected_working_copy_revision: 4 };

  await api.saveAuthoredPage({ ...body, canRetryExactPageCommit: () => true });

  expect(fetch).toHaveBeenCalledTimes(2);
  expect(fetch.mock.calls[0]).toEqual(fetch.mock.calls[1]);
  expect(fetch).toHaveBeenCalledWith(path, expect.objectContaining({
    method: "POST", body: JSON.stringify(body), credentials: "same-origin", redirect: "error",
  }));
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "?world_id=foreign", {
    method: "POST", body: JSON.stringify(body),
  })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it.each([
  { method: "authored", kind: "worldbuilding_source", documentClass: "lore", writerOk: true, indexes: true },
  { method: "legacy", kind: "worldbuilding_source", documentClass: "recap", writerOk: true, indexes: true },
  { method: "authored", kind: "worldbuilding_source", documentClass: "recap", writerOk: false, indexes: false },
  { method: "adventure", kind: "plan", documentClass: null, writerOk: true, indexes: false },
  { method: "legacy", kind: "runbook", documentClass: null, writerOk: true, indexes: false },
])("checks indexing for $method $documentClass $kind writes only when a search source saved ($writerOk)", async ({
  method, kind, documentClass, writerOk, indexes,
}) => {
  const api = await setup();
  hostedOrigin();
  vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({
    writer_ok: writerOk,
    committed_record: { kind, document_class: documentClass, world_id: "managed" },
  }));
  const dispatch = vi.spyOn(window, "dispatchEvent");
  const request = { world_id: "managed", document_id: "saved-doc", markdown: "Saved text", expected_revision: 2 };
  if (method === "authored") {
    await api.saveAuthoredPage({ ...request, expected_working_copy_revision: 4 });
  } else if (method === "adventure") {
    await api.savePlanEditor({ ...request, title: "Adventure" });
  } else {
    await api.commitTiptapMarkdownWrite({ ...request, writer_confirm_token: "test-confirmed" });
  }
  const documentEvents = dispatch.mock.calls.map(([event]) => event as CustomEvent)
    .filter(event => event.type === "buddy:document-saved" || event.type === "buddy:search-source-saved");
  expect(documentEvents.map(event => [event.type, event.detail])).toEqual([
    ["buddy:document-saved", "saved-doc"],
    ...(indexes ? [["buddy:search-source-saved", "managed"]] : []),
  ]);
});

it("sends one exact Plan editor save through the hosted transport", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-only-fixture");
  const fetch = vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new TypeError("connection lost"));
  const path = "/api/live/tiptap/markdown-write/plan-save";
  const body = {world_id: "managed", document_id: "plan", title: "River gate", markdown: "Exact text", expected_revision: 4};

  await expect(api.savePlanEditor(body)).rejects.toThrow("connection lost");
  expect(fetch).toHaveBeenCalledWith(path, expect.objectContaining({
    method: "POST", body: JSON.stringify(body), credentials: "same-origin", redirect: "error",
  }));
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path + "?world_id=foreign", {
    method: "POST", body: JSON.stringify(body),
  })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("prepares and commits a hosted Build page containing saved artwork", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-only-fixture");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const body = {
    document_id: "12345678-1234-1234-1234-123456789abc",
    markdown: "![Artwork](dmb-media:23456789-1234-1234-1234-123456789abc)",
    expected_revision: 2,
  };
  await api.prepareTiptapMarkdownWrite(body);
  await api.commitTiptapMarkdownWrite({ ...body, writer_confirm_token: "fixture" });
  for (const [index, phase] of ["prepare", "commit"].entries()) {
    const path = "/api/live/tiptap/markdown-write/" + phase;
    expect(fetch).toHaveBeenNthCalledWith(index + 1, path, expect.objectContaining({
      method: "POST", credentials: "same-origin", mode: "same-origin", redirect: "error",
    }));
    expect(new Headers(fetch.mock.calls[index][1]?.headers).has("Authorization")).toBe(false);
    await expect(api.authenticatedApiFetch(path + "?world_id=foreign", {
      method: "POST", body: JSON.stringify(body),
    })).rejects.toThrow(/exact same-origin/);
  }
  const plan = { ...body, world_id: "managed", scope_mode: "world" } as const;
  await api.prepareTiptapMarkdownWrite({ ...plan, schema_version: "dmb_tiptap_markdown_write_prepare_v2" });
  await api.commitWorldOwnedPlanMarkdownWrite({
    ...plan, schema_version: "dmb_tiptap_markdown_write_commit_v2", writer_confirm_token: "fixture",
  });
  expect(fetch).toHaveBeenCalledTimes(4);
  for (const call of fetch.mock.calls.slice(2)) {
    expect(call[1]).toMatchObject({ credentials: "same-origin", mode: "same-origin" });
    expect(new Headers(call[1]?.headers).has("Authorization")).toBe(false);
  }
});


const nativeRecapContextBody = {
  managed_world_id: "managed-a", campaign_id: "campaign-a", session_id: "session-8", run_id: "run-a",
  expected_run_revision: 2, candidate_sha256: "a".repeat(64), source_artifact_id: "source-a",
  source_revision_id: "11111111-1111-4111-8111-111111111111", source_sha256: "b".repeat(64),
};
const nativeRecapExtensionBody = {
  managed_world_id: "managed-a", extension_id: "extension-a", original_admission_id: "admission-a",
  source_artifact_id: "native-source-a", source_revision_id: "native-revision-a",
  expected_body_sha256: "b".repeat(64), expected_parent_revision_id: "rev:parent", expected_source_authority_epoch: 3,
  created_at: "2026-11-19T20:00:00Z", spans: [{ client_ref: "witness-a", evidence_role: "support",
    start_byte: 2, end_byte: 8, expected_slice_sha256: "c".repeat(64) }],
};
const nativeRecapPublicationRoutes = [
  ["context", "/api/live/extract-promote/native-recap-context", nativeRecapContextBody],
  ["evidence extension", "/api/live/source-statements/extend-evidence", nativeRecapExtensionBody],
] as const;

it.each(nativeRecapPublicationRoutes)("authenticates exact local native Recap %s without changing its body", async (_name, path, body) => {
  const api = await setup(); api.setNativeGraphAccessToken("recap-local-token");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  await api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify(body) });
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][0]).toBe(path);
  expect(new Headers(fetch.mock.calls[0][1]?.headers).get("Authorization")).toBe("Bearer recap-local-token");
  expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toEqual(body);
});

it.each(nativeRecapPublicationRoutes)("uses only secure same-origin cookies for native Recap %s", async (_name, path, body) => {
  const api = await setup(); api.setNativeGraphAccessToken("local-token"); hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ fixture: true }));
  await api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify(body), credentials: "include", redirect: "follow",
    headers: { Authorization: "Bearer injected", "X-DMB-Graph-CSRF": "injected", Cookie: "injected", "X-DMS-Subject": "forged" } });
  expect(fetch).toHaveBeenCalledTimes(1);
  const init = fetch.mock.calls[0][1];
  expect(init).toMatchObject({ credentials: "same-origin", mode: "same-origin", redirect: "error", cache: "no-store" });
  for (const name of ["Authorization", "X-DMB-Graph-CSRF", "Cookie", "X-DMS-Subject"]) expect(new Headers(init?.headers).has(name)).toBe(false);
  expect(JSON.parse(String(init?.body))).toEqual(body);
});

it.each(nativeRecapPublicationRoutes)("blocks remote, lookalike, wrong-method and malformed native Recap %s requests", async (_name, path, body) => {
  const api = await setup(); hostedOrigin(); const fetch = vi.spyOn(globalThis, "fetch");
  for (const candidate of [path + "/", path + "-extra", path + "?world_id=foreign", path + "#fragment",
    path.replace("native-recap-context", "%6eative-recap-context").replace("extend-evidence", "%65xtend-evidence"),
    path.replace("/api/live/", "/api/live/./"), "https://buddy.example" + path, "//outside.invalid" + path]) {
    await expect(api.authenticatedApiFetch(candidate, { method: "POST", body: JSON.stringify(body) })).rejects.toThrow();
  }
  await expect(api.authenticatedApiFetch(path, { method: "GET" })).rejects.toThrow();
  await expect(api.authenticatedApiFetch(path, { method: "POST", body: "{}" })).rejects.toThrow();
  await expect(api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify({ ...body, managed_world_id: " " }) })).rejects.toThrow();
  expect(fetch).not.toHaveBeenCalled();
});

it("renews a local session once for the exact read-only Recap context", async () => {
  const api = await setup(); let boots = 0; const bodies: string[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
    if (String(url) === "/api/live/agent/local-session") {
      if (init?.method === "POST") return Response.json({ status: "active", csrf_token: `csrf-${++boots}` });
      return new Response(null, { status: 401 });
    }
    bodies.push(String(init?.body));
    return bodies.length === 1 ? Response.json({ detail: { code: "graph_auth_required" } }, { status: 401 }) : Response.json({ fixture: true });
  });
  await expect(api.authenticatedApiFetch(nativeRecapPublicationRoutes[0][1], {
    method: "POST", body: JSON.stringify(nativeRecapContextBody),
  })).resolves.toMatchObject({ response: { ok: true } });
  expect(boots).toBe(2); expect(bodies).toEqual([JSON.stringify(nativeRecapContextBody), JSON.stringify(nativeRecapContextBody)]);
});

it("never automatically replays a local evidence-extension mutation after auth rejection or response loss", async () => {
  const api = await setup(); api.setNativeGraphAccessToken("local-token");
  const fetch = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ detail: { code: "graph_auth_required" } }, { status: 401 }))
    .mockRejectedValueOnce(new TypeError("lost response"));
  const init = { method: "POST", body: JSON.stringify(nativeRecapExtensionBody) };
  expect((await api.authenticatedApiFetch(nativeRecapPublicationRoutes[1][1], init)).response.status).toBe(401);
  expect(fetch).toHaveBeenCalledTimes(1);
  await expect(api.authenticatedApiFetch(nativeRecapPublicationRoutes[1][1], init)).rejects.toThrow("lost response");
  expect(fetch).toHaveBeenCalledTimes(2);
});

// Transport-only packets exercise the mounted path/body gate, not backend
// admission or signed-plan verification (covered by nativeManualKnowledgeApi).
const manualSource={managedWorldId:'managed-a',nativeWorldId:'space:a',bindingVersion:3,
 documentId:'20000000-0000-4000-8000-000000000002',documentRevision:2,bodySha256:'a'.repeat(64),
 runId:'30000000-0000-4000-8000-000000000003',runRevision:7,appSourceArtifactId:'app:one',
 appSourceRevisionId:'40000000-0000-4000-8000-000000000004',spanIndexSha256:'b'.repeat(64)};
const manualReview={schema:'dmb_native_manual_prepare_v1',source:manualSource,
 operationId:'10000000-0000-4000-8000-000000000001',createdAt:'2026-11-20T04:00:00.123Z',
 expectedParentRevisionId:'rev:a',expectedSourceAuthorityEpoch:1,witness:{},operation:{kind:'object'}};
const nativeManualRoutes=[
 ['/api/live/graph-authoring/native-manual/context',{schema:'dmb_native_manual_context_v1',managedWorldId:manualSource.managedWorldId,documentId:manualSource.documentId,documentRevision:2,bodySha256:manualSource.bodySha256,runId:manualSource.runId,runRevision:7}],
 ['/api/live/graph-authoring/native-manual/prepare',manualReview],
 ['/api/live/graph-authoring/native-manual/confirm',{schema:'dmb_native_manual_confirm_v1',plan:{schema:'dmb_native_manual_plan_v1',token:'test-only-token',review:manualReview,publication:{space_id:'space:a',publication_id:manualReview.operationId}}}],
 ['/api/live/graph-authoring/native-profile-transition/prepare',{schema:'dmb_native_profile_transition_prepare_v1',managedWorldId:'managed-a',expectedNativeWorldId:'space:a',expectedBindingVersion:3,expectedParentRevisionId:'rev:a',publicationId:'profile:a'}],
 ['/api/live/graph-authoring/native-profile-transition/confirm',{schema:'dmb_native_profile_transition_confirm_v1',plan:{schema:'dmb_native_profile_transition_plan_v1',token:'test-only-token',managedWorldId:'managed-a',nativeWorldId:'space:a',bindingVersion:3,request:{space_id:'space:a',publication_id:'profile:a',expected_parent_revision_id:'rev:a'}}}],
] as const;
it.each(nativeManualRoutes)('authenticates exact local native manual/profile transport %s',async(path,body)=>{
 const api=await setup();api.setNativeGraphAccessToken('local-test-token');const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValue(Response.json({ok:true}));
 await api.authenticatedApiFetch(path,{method:'POST',body:JSON.stringify(body)});
 expect(fetch).toHaveBeenCalledTimes(1);expect(fetch.mock.calls[0][0]).toBe(path);expect(new Headers(fetch.mock.calls[0][1]?.headers).get('Authorization')).toBe('Bearer local-test-token');
 expect(fetch.mock.calls[0][1]).toMatchObject({credentials:'same-origin',redirect:'error'});expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toEqual(body);
});
it.each(nativeManualRoutes)('uses only same-origin hosted cookies for native manual/profile %s',async(path,body)=>{
 const api=await setup();hostedOrigin();api.setNativeGraphAccessToken('must-not-leak');const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValue(Response.json({ok:true}));
 await api.authenticatedApiFetch(path,{method:'POST',body:JSON.stringify(body),credentials:'include',redirect:'follow',headers:{Authorization:'Bearer forged','X-DMB-Graph-CSRF':'forged','X-DMS-Subject':'forged-owner','Content-Type':'application/json'}});
 expect(fetch).toHaveBeenCalledTimes(1);expect(fetch.mock.calls[0][0]).toBe(path);expect(fetch.mock.calls[0][1]).toMatchObject({credentials:'same-origin',redirect:'error',mode:'same-origin',cache:'no-store'});
 const headers=new Headers(fetch.mock.calls[0][1]?.headers);expect(headers.has('Authorization')).toBe(false);expect(headers.has('X-DMB-Graph-CSRF')).toBe(false);expect(headers.has('X-DMS-Subject')).toBe(false);
 expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toEqual(body);
});
it.each([
 '/api/live/graph-authoring/native-manual/prepare-extra','/api/live/graph-authoring/native-manual/prepare/',
 '/api/live/graph-authoring/native-manual/prepare?extra=1','/api/live/graph-authoring/native-manual/%70repare',
 '/api/live/graph-authoring/native-manual/../native-manual/prepare','https://buddy.example/api/live/graph-authoring/native-manual/prepare',
 '//outside.invalid/api/live/graph-authoring/native-profile-transition/confirm','/api/live/graph-authoring/native-profile-transition/context',
])('blocks hosted native manual/profile lookalike %s before fetch',async path=>{
 const api=await setup();hostedOrigin();const fetch=vi.spyOn(globalThis,'fetch');await expect(api.authenticatedApiFetch(path,{method:'POST',body:JSON.stringify(manualReview)})).rejects.toThrow();expect(fetch).not.toHaveBeenCalled();
});
it.each(nativeManualRoutes)('rejects malformed hosted native manual/profile packet %s',async(path)=>{
 const api=await setup();hostedOrigin();const fetch=vi.spyOn(globalThis,'fetch');await expect(api.authenticatedApiFetch(path,{method:'POST',body:'{}'})).rejects.toThrow();expect(fetch).not.toHaveBeenCalled();
});
it.each(nativeManualRoutes.filter(([path])=>!path.endsWith('/context')))('never automatically replays native manual/profile mutation %s after auth failure',async(path,body)=>{
 const api=await setup();let mutations=0;const fetch=vi.spyOn(globalThis,'fetch').mockImplementation(async(url,init)=>{
  if(String(url)==='/api/live/agent/local-session')return init?.method==='POST'?Response.json({status:'active',csrf_token:'csrf-once'}):new Response(null,{status:401});
  mutations++;return Response.json({detail:{code:'graph_auth_csrf_rejected'}},{status:401});
 });
 await api.authenticatedApiFetch(path,{method:'POST',body:JSON.stringify(body)});expect(mutations).toBe(1);expect(fetch.mock.calls.filter(([url])=>String(url)===path)).toHaveLength(1);
});
it('rejects remote API bases for native manual transport before any credential dispatch',async()=>{
 const api=await setup('https://outside.invalid');api.setNativeGraphAccessToken('must-not-leak');const fetch=vi.spyOn(globalThis,'fetch');await expect(api.authenticatedApiFetch(nativeManualRoutes[0][0],{method:'POST',body:JSON.stringify(nativeManualRoutes[0][1])})).rejects.toThrow(/loopback/);expect(fetch).not.toHaveBeenCalled();
});


it.each(["local", "hosted"])("routes a saved source anchor on %s", async destination => {
  const api = await setup();
  if (destination === "hosted") hostedOrigin();
  api.setNativeGraphAccessToken("synthetic-managed-graph-token");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const request = {
    schema: "dmb_world_graph_source_anchor_read_request_v1" as const,
    worldId: "native", campaignId: "campaign", revisionPin: "saved-revision",
    focus: { kind: "session" as const, sessionId: "session-22" },
    admissibility: "gm" as const, anchorId: "source-anchor:v1:exact", maxChars: 4000,
  };
  const turnId = "11111111-1111-4111-8111-111111111111";
  await api.postWorldGraphSourceAnchorRead(request, { worldId: "managed", turnId, claimId: "claim / original" });
  expect(fetch).toHaveBeenCalledTimes(1);
  const [url, init] = fetch.mock.calls[0]!;
  if (destination === "hosted") {
    const parsed = new URL(String(url), "https://buddy.example");
    expect(parsed.pathname).toBe(`/api/live/agent/worlds/managed/conversation/turns/${turnId}/graph-evidence`);
    expect([...parsed.searchParams]).toEqual([["claim_id", "claim / original"], ["anchor_id", request.anchorId]]);
    expect(init?.method ?? "GET").toBe("GET");
    expect(init?.body).toBeUndefined();
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  } else {
    expect(url).toBe("/api/live/world-graph/retrieval/source-anchor/read");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual(request);
  }
});

it.each(["local", "hosted"])("opens saved related recap pages through claim-bound GET on %s", async (destination) => {
  const api = await setup();
  if (destination === "hosted") hostedOrigin();
  api.setNativeGraphAccessToken("synthetic-managed-graph-token");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({ content: "Exact saved bytes." }));
  const request = {
    schema: "dmb_recap_context_read_request_v2" as const,
    worldId: "native", campaignId: "", scopeMode: "world" as const, revisionPin: "original-revision",
    contextAnchorId: "dm-context-anchor:v2:exact", maxChars: 12000, focus: { kind: "none" as const, sessionId: null, campaignId: null }, admissibility: "gm" as const,
    continuation: "recap-page:v2:second",
  };
  await expect(api.postWorldGraphRecapContextReadV2(request, {
    worldId: "managed", turnId: "11111111-1111-4111-8111-111111111111", claimId: "claim / original",
  })).resolves.toEqual({ content: "Exact saved bytes." });
  expect(fetch).toHaveBeenCalledTimes(1);
  const [url, init] = fetch.mock.calls[0]!;
  const parsed = new URL(String(url), "http://localhost");
  expect(parsed.pathname).toBe("/api/live/agent/worlds/managed/conversation/turns/11111111-1111-4111-8111-111111111111/graph-evidence");
  expect([...parsed.searchParams]).toEqual([
    ["claim_id", "claim / original"], ["anchor_id", request.contextAnchorId], ["continuation", request.continuation],
  ]);
  expect(init?.method ?? "GET").toBe("GET");
  expect(init?.body).toBeUndefined();
  expect(new Headers(init?.headers).get("Authorization")).toBe(destination === "hosted" ? null : "Bearer synthetic-managed-graph-token");
});

it.each([403, 404, 409, 500, "network"])("never falls back to public recap POST after saved GET %s", async (failure) => {
  const api = await setup();
  api.setNativeGraphAccessToken("synthetic-managed-graph-token");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
    if (failure === "network") throw new TypeError("Offline");
    return Response.json({ detail: { code: "source_passage_not_found" } }, { status: failure });
  });
  await expect(api.postWorldGraphRecapContextReadV2({
    schema: "dmb_recap_context_read_request_v2", worldId: "native", campaignId: "", scopeMode: "world",
    revisionPin: "saved-revision", contextAnchorId: "dm-context-anchor:v2:exact", maxChars: 12000, focus: { kind: "none" as const, sessionId: null, campaignId: null }, admissibility: "gm" as const,
  }, { worldId: "managed", turnId: "11111111-1111-4111-8111-111111111111", claimId: "claim" })).rejects.toThrow();
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(String(fetch.mock.calls[0]![0])).toContain("/graph-evidence?");
  expect(fetch.mock.calls[0]![1]?.method ?? "GET").toBe("GET");
});

it("delivers a terminal stream failure as a shared LiveApiError without retrying", async () => {
  const api = await setup();
  const turns = await import("./worldTurnApi");
  hostedOrigin();
  const request = {
    turn_id: "failure-test", client_thread_id: "thread-test", surface: {surface_id: "build"},
    owner_scope: {kind: "world", world_id: "managed-a"}, primary_work: {kind: "build"},
    graph_request: {mode: "world", world_id: "managed-a"},
  } as Parameters<typeof turns.postWorldBuildAgentTurn>[0];
  const frame = {
    schema: "dmb_build_turn_stream_v1", client_turn_id: request.turn_id, kind: "error",
    status: 409, detail: {code: "revision_conflict", message: "Revision changed"},
  };
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response(
    "data: " + JSON.stringify(frame) + "\n\n", {headers: {"content-type": "text/event-stream"}},
  ));
  const onTerminal = vi.fn();
  const send = turns.postWorldBuildAgentTurn(request, undefined, undefined, undefined, {onTerminal});
  await expect(send).rejects.toBeInstanceOf(api.LiveApiError);
  await expect(send).rejects.toMatchObject({status: 409, ...frame.detail});
  expect(onTerminal).toHaveBeenCalledTimes(1);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it.each([[true, true], [true, false], [false, true]])(
  "preserves the hosted saved-turn preference and scoped draft stream (stream %s, reader %s)", async (stream, reader) => {
  const api = await setup();
  const turns = await import("./worldTurnApi");
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const request = {
    turn_id:"reply-test", client_thread_id:"thread", surface:{surface_id:"play"},
    owner_scope:{kind:"world",world_id:"managed-a"}, primary_work:null,
  } as Parameters<typeof turns.postSavedDiscussion>[0];
  const result = {...request, schema:"dmb_saved_discussion_terminal_v1",
    owner_scope:{owner_id:"managed-a"}, saved_turn:{sequence:1, assistant_text:"Saved reply"}};
  const frame = {schema:"dmb_build_turn_stream_v1",client_turn_id:request.turn_id,kind:"result",response:result};
  const fetch = vi.spyOn(globalThis,"fetch").mockResolvedValueOnce(stream
    ? new Response("data: " + JSON.stringify(frame) + "\n\n",{headers:{"content-type":"text/event-stream"}})
    : Response.json(result)).mockResolvedValueOnce(Response.json({})).mockResolvedValueOnce(Response.json({}));
  await expect(turns.postSavedDiscussion(request,new AbortController().signal,vi.fn(),stream ? vi.fn() : undefined,reader ? vi.fn() : undefined))
    .resolves.toEqual(result);
  expect(fetch).toHaveBeenCalledTimes(1);
  const sent = new Headers(fetch.mock.calls[0]?.[1]?.headers);
  expect(sent.get("Prefer")).toBe("return=saved-turn");
  expect(sent.get("X-Buddy-Saved-Discussion")).toBe("compact-v1");
  expect(sent.get("X-Buddy-Draft-Stream")).toBe(stream && reader ? "1" : null);
  expect(sent.has("Authorization")).toBe(false);
  await api.authenticatedApiFetch("/api/live/agent/turn", {
    method:"POST",body:JSON.stringify(request),headers:{Prefer:"return=saved-turn, wait=30","X-Buddy-Draft-Stream":"1","X-Buddy-Saved-Discussion":"compact-v1",Accept:"text/event-stream"},
  });
  await api.authenticatedApiFetch("/api/live/native-graph-explorer/graph", {
    method:"POST",body:JSON.stringify({managed_world_id:"managed-a"}),headers:{Prefer:"return=saved-turn","X-Buddy-Draft-Stream":"1","X-Buddy-Saved-Discussion":"compact-v1",Accept:"text/event-stream"},
  });
  for (const [,init] of fetch.mock.calls.slice(1)) {
    expect(new Headers(init?.headers).has("Prefer")).toBe(false);
    expect(new Headers(init?.headers).has("X-Buddy-Saved-Discussion")).toBe(false);
  }
  const optIn = {Prefer:"return=saved-turn", Accept:"text/event-stream",
    "X-Buddy-Draft-Stream":"1", "X-Buddy-Saved-Discussion":"compact-v1"};
  fetch.mockResolvedValueOnce(Response.json({}));
  await api.authenticatedApiFetch("/api/live/agent/turn", {
    method:"POST", body:JSON.stringify(request), headers:new Headers(optIn),
  });
  expect(new Headers(fetch.mock.calls[3]?.[1]?.headers).get("X-Buddy-Draft-Stream")).toBe("1");
  expect(new Headers(fetch.mock.calls[3]?.[1]?.headers).get("X-Buddy-Saved-Discussion")).toBe("compact-v1");
  for (const headers of [
    {...optIn, "X-Buddy-Draft-Stream":"2"}, {...optIn, Accept:"application/json"},
    {...optIn, Prefer:" return=saved-turn "}, {...optIn, prefer:"return=saved-turn"}, optIn,
  ]) {
    if (headers === optIn) vi.spyOn(await import("../guestWorld/guestBuildSession"), "guestBuildActive").mockReturnValue(true);
    fetch.mockResolvedValueOnce(Response.json({}));
    await api.authenticatedApiFetch("/api/live/agent/turn", {method:"POST", body:JSON.stringify(request), headers});
  }
  for (const [,init] of [...fetch.mock.calls.slice(1,3), ...fetch.mock.calls.slice(4)]) {
    expect(new Headers(init?.headers).has("X-Buddy-Draft-Stream")).toBe(false);
  }
  expect(new Headers(fetch.mock.calls.at(-1)?.[1]?.headers).has("X-Buddy-Saved-Discussion")).toBe(false);
});

it("preserves hosted stream opt-ins only on the exact Build turn request", async () => {
  const api = await setup();
  const turns = await import("./worldTurnApi");
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const request = {
    turn_id: "reply-test", client_thread_id: "thread-test", surface: {surface_id: "build"}, owner_scope: {kind: "world", world_id: "managed-a"},
    primary_work: {kind: "build"}, graph_request: {mode: "world", world_id: "managed-a"},
  } as Parameters<typeof turns.postWorldBuildAgentTurn>[0];
  const frame = (kind: string, extra: object = {}) => "data: " + JSON.stringify({
    schema: "dmb_build_turn_stream_v1", client_turn_id: request.turn_id, kind, ...extra,
  }) + "\n\n";
  const final = {answer: {text: "Saved reply"}};
  const start = {sequence: 1, stage: "native_retrieval"};
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response(
    frame("reply_context_ready") + frame("reply_text", {sequence: 1, text: "Real answer"})
      + frame("retrieval_trail", {frames: [start]}) + frame("result", {response: final}),
    {headers: {"content-type": "text/event-stream"}},
  )).mockResolvedValueOnce(Response.json({}));
  const observe = vi.fn();
  const retrieve = vi.fn();
  await expect(turns.postWorldBuildAgentTurn(request, undefined, observe, retrieve)).resolves.toEqual(final);
  expect(retrieve).toHaveBeenCalledExactlyOnceWith([start]);
  const [url, init] = fetch.mock.calls[0]!;
  expect(url).toBe("/api/live/agent/turn");
  expect(init).toMatchObject({credentials: "same-origin", redirect: "error"});
  expect(Object.fromEntries(new Headers(init?.headers))).toEqual({
    accept: "text/event-stream", "content-type": "application/json", "x-buddy-activity-stream": "1", "x-buddy-reply-stream": "1", "x-buddy-retrieval-stream": "1",
  });
  expect(observe.mock.calls.flat()).toEqual([
    {kind: "context_ready"}, {kind: "text", sequence: 1, text: "Real answer"},
  ]);

  await api.authenticatedApiFetch("/api/live/native-graph-explorer/graph", {
    method: "POST", body: JSON.stringify({managed_world_id: "managed-a"}),
    headers: {"X-Buddy-Activity-Stream": "1", "X-Buddy-Reply-Stream": "1", "X-Buddy-Retrieval-Stream": "1"},
  });
  expect(new Headers(fetch.mock.calls[1]?.[1]?.headers).has("X-Buddy-Activity-Stream")).toBe(false);
  expect(new Headers(fetch.mock.calls[1]?.[1]?.headers).has("X-Buddy-Reply-Stream")).toBe(false);
  expect(new Headers(fetch.mock.calls[1]?.[1]?.headers).has("X-Buddy-Retrieval-Stream")).toBe(false);
});

it.each(['plan', 'play'] as const)('opts an ordinary hosted %s send into the existing retrieval stream', async surface => {
  const api = await setup();
  const turns = await import("./worldTurnApi");
  hostedOrigin();
  api.setNativeGraphAccessToken('local-bearer');
  const request = {
    turn_id: 'turn-test', client_thread_id: 'thread', owner_scope: {kind: 'world', world_id: 'managed-a'}, surface: {surface_id: surface},
    primary_work: {kind: surface === 'plan' ? 'plan' : 'run'},
  };
  const send = surface === 'plan'
    ? (observe?: Parameters<typeof turns.postWorldPlanAgentTurn>[1]) => turns.postWorldPlanAgentTurn(
        request as Parameters<typeof turns.postWorldPlanAgentTurn>[0], observe)
    : (observe?: Parameters<typeof turns.postWorldPlayAgentTurn>[1]) => turns.postWorldPlayAgentTurn(
        request as Parameters<typeof turns.postWorldPlayAgentTurn>[0], observe);
  const emit = (kind: string, fields: object) => 'data: ' + JSON.stringify({
    schema: 'dmb_build_turn_stream_v1', client_turn_id: request.turn_id, kind, ...fields,
  }) + '\n\n';
  const result = {answer: {text: 'Saved reply'}};
  const frame = {sequence: 1, stage: 'native_retrieval'};
  const fetch = vi.spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(new Response(emit('retrieval_trail', {frames: [frame]}) + emit('result', {response: result}),
      {headers: {'content-type': 'text/event-stream'}}))
    .mockResolvedValueOnce(Response.json(result));
  const observe = vi.fn();
  await expect(send(observe)).resolves.toEqual(result);
  expect(observe).toHaveBeenCalledExactlyOnceWith([frame]);
  expect(fetch.mock.calls[0]?.[0]).toBe('/api/live/agent/turn');
  expect(new Headers(fetch.mock.calls[0]?.[1]?.headers).get('X-Buddy-Retrieval-Stream')).toBe('1');
  expect(new Headers(fetch.mock.calls[0]?.[1]?.headers).has('X-Buddy-Reply-Stream')).toBe(false);
  await expect(send()).resolves.toEqual(result);
  expect(new Headers(fetch.mock.calls[1]?.[1]?.headers).has('X-Buddy-Retrieval-Stream')).toBe(false);
  if (surface === 'plan') {
    fetch.mockResolvedValueOnce(new Response(emit('activity_available', {}) + emit('result', {response: result}),
      {headers: {'content-type': 'text/event-stream'}}));
    const reply = vi.fn();
    await turns.postWorldPlanAgentTurn(request as Parameters<typeof turns.postWorldPlanAgentTurn>[0], observe, undefined, reply);
    expect(new Headers(fetch.mock.calls[2]?.[1]?.headers).get('X-Buddy-Activity-Stream')).toBe('1');
    expect(reply).toHaveBeenCalledExactlyOnceWith({kind: 'activity_available'});
  }
  expect(fetch).toHaveBeenCalledTimes(surface === 'plan' ? 3 : 2);
});

it("reads World library sessions with cookies and rejects mismatched deletion targets", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const row = {
    world_id: "managed", title: null, created_at: "2026-12-12T00:00:00Z", run_revision: 2,
    run_id: "11111111-1111-4111-8111-111111111111", playable_artifact_id: "22222222-2222-4222-8222-222222222222",
  };
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(Response.json({items:[row],has_more:true}));
  const read = () => api.listLibrarySessions("managed", new AbortController().signal);
  const next = {createdAt:row.created_at, runId:row.run_id};
  expect(await read()).toEqual({items:[row], next});
  fetch.mockResolvedValueOnce(Response.json({items:[row],has_more:true}));
  await expect(api.listLibrarySessions("managed", new AbortController().signal, next)).rejects.toThrow(/selected World/);
  expect(fetch.mock.calls[1][0]).toContain("before_created_at=2026-12-12T00%3A00%3A00Z&before_run_id=" + row.run_id);
  fetch.mockResolvedValueOnce(Response.json({items:[],has_more:true}));
  await expect(read()).rejects.toThrow(/selected World/);
  expect(fetch.mock.calls[0][0]).toBe("/api/live/world-play-runs/v2?world_id=managed&view=library");
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  for (const changes of [{world_id:"foreign"}, {campaign_id:"campaign"}, {run_revision:0}, {run_id:"bad"}, {playable_artifact_id:"bad"}]) {
    fetch.mockResolvedValueOnce(Response.json({items:[row, {...row, ...changes}],has_more:false}));
    await expect(read()).rejects.toThrow(/selected World/);
  }
});

it("requires an exact guest example revision or an explicit empty result for this World", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch");
  const read = () => api.getGuestExamplePlan("managed", new AbortController().signal);
  const pin = {document_id:"11111111-1111-4111-8111-111111111111", revision:2};
  fetch.mockResolvedValueOnce(Response.json({world_id:"managed", ...pin}));
  await expect(read()).resolves.toEqual(pin);
  fetch.mockResolvedValueOnce(Response.json({world_id:"managed", document_id:null, revision:null}));
  await expect(read()).resolves.toBeNull();
  for (const bad of [{world_id:"other"}, {document_id:"bad"}, {revision:null}, {revision:0}, {document_id:null}]) {
    fetch.mockResolvedValueOnce(Response.json({world_id:"managed", ...pin, ...bad}));
    await expect(read()).rejects.toThrow(/selected World/);
  }
});

it("shares Graph inspection catalogs only while pending in the same read wave", async () => {
  const api = await setup();
  hostedOrigin();
  api.invalidateHostedGraphAccess("owner-a");
  const { getReadWaveVersion, startReadWave } = await import("./inFlightReads");
  const scope = { managed_world_id: "managed-a", scope_mode: "world" as const, campaign_id: null };
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({ objects: [] }));
  const before = getReadWaveVersion();
  const picker = new AbortController();
  const cancelled = expect(api.getNativeGraphObjects(scope, picker.signal)).rejects.toMatchObject({ name: "AbortError" });
  const explorer = api.getNativeGraphObjects(scope);
  picker.abort();
  await cancelled;
  await expect(explorer).resolves.toEqual({ objects: [] });
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(getReadWaveVersion()).toBe(before);
  const first = api.getNativeGraphObjects(scope);
  const second = api.getNativeGraphObjects(scope);
  startReadWave();
  await Promise.all([first, second, api.getNativeGraphObjects(scope), api.getNativeNamedClasses("managed-a"),
    api.getNativeGraphObjects({ ...scope, managed_world_id: "managed-b" })]);
  expect(fetch).toHaveBeenCalledTimes(5);
});

it("shares Graph inspection details without combining pins, rich selections or accounts", async () => {
  const api = await setup();
  hostedOrigin();
  api.invalidateHostedGraphAccess("owner-a");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const read = (body: unknown) => api.authenticatedApiFetch("/api/live/native-graph-inspection/read",
    { method: "POST", body: JSON.stringify(body) });
  const { scope, selection } = entityInspectionBody;
  const responses = await Promise.all([read(entityInspectionBody), read(entityInspectionBody),
    read({ scope: { ...scope, revision_id: "revision-b" }, selection }),
    read({ scope, selection: { ...selection, include_tagged_documents: true, include_depictions: true } })]);
  expect(fetch).toHaveBeenCalledTimes(3);
  await expect(responses[0]!.response.json()).resolves.toEqual({});
  api.invalidateHostedGraphAccess("owner-b");
  await expect(responses[1]!.response.json()).rejects.toThrow(/session changed|account changed/);
});

it("shares matching visualizer mention searches without invalidating other Graph readers", async () => {
  const api = await setup();
  api.setNativeGraphAccessToken("synthetic-managed-graph-token");
  const { getReadWaveVersion } = await import("./inFlightReads");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const search = (query: string) => api.authenticatedApiFetch("/api/live/native-graph-explorer/mentions/search",
    { method: "POST", body: JSON.stringify({ managed_world_id: "managed-a", query }) });
  const before = getReadWaveVersion();
  await Promise.all([search("mill"), search("mill"), search("miller")]);
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(getReadWaveVersion()).toBe(before);
});

it("only posts an empty Undo request for an exact saved Graph turn on the hosted origin", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const id = "12345678-1234-1234-1234-123456789abc";
  const path = `/api/live/agent/worlds/managed/conversations/${id}/turns/${id}/undo`;
  await api.authenticatedApiFetch(path, { method: "POST" });
  expect(fetch.mock.calls[0][1]).toMatchObject({ credentials: "same-origin" });
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path)).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path, {method:"POST",body:"{}"})).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path + "?other=turn", {method:"POST"})).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("shares pending Build and Graph source reads without invalidating object lists", async () => {
  const api = await setup();
  hostedOrigin();
  api.invalidateHostedGraphAccess("owner-a");
  const { getReadWaveVersion } = await import("./inFlightReads");
  const before = getReadWaveVersion();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const scope = { managed_world_id: "managed-a", scope_mode: "world" as const, campaign_id: null };
  const pin = { ...entityInspectionBody.scope, ...scope };
  const source = { source_artifact_id: "artifact", source_revision_id: "source-a", evidence_ref_id: "evidence" };
  await Promise.all([
    api.getNativeGraphObjects(scope), api.getNativeSourceCatalog(scope), api.getNativeSourceCatalog(scope),
    api.readNativeSource(pin, source), api.readNativeSource(pin, source),
    api.readNativeSource(pin, { ...source, include_sections: false }),
    api.readNativeSource({ ...pin, revision_id: "other" }, source), api.getNativeGraphObjects(scope),
  ]);
  expect(fetch).toHaveBeenCalledTimes(5);
  expect(getReadWaveVersion()).toBe(before);
  await api.getNativeSourceCatalog(scope);
  expect(fetch).toHaveBeenCalledTimes(6);
  expect(fetch.mock.calls.at(-1)?.[1]?.cache).toBe("no-store");
});

it.each([
  ["coverage", { managed_world_id: "managed-a", scope_mode: "world", campaign_id: null }],
  ["published-recap", { managed_world_id: "managed-a", campaign_id: "campaign", session_id: "session" }],
  ["published-recap/objects", { managed_world_id: "managed-a", scope: entityInspectionBody.scope, entity_id: "node" }],
] as const)("shares pending %s reads only within the current account", async (suffix, body) => {
  const api = await setup();
  hostedOrigin();
  api.invalidateHostedGraphAccess("owner-a");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const read = () => api.authenticatedApiFetch("/api/live/native-source-inspection/" + suffix,
    { method: "POST", body: JSON.stringify(body) });
  const [one, two] = await Promise.all([read(), read()]);
  expect(fetch).toHaveBeenCalledTimes(1);
  await expect(one.response.json()).resolves.toEqual({});
  api.invalidateHostedGraphAccess("owner-b");
  await expect(two.response.json()).rejects.toThrow(/session changed|account changed/);
});

it("lists campaigns only through an exact hosted page GET and rejects the wrong World", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const { listBuildCampaigns } = await import("./buildCampaigns");
  const id = "12345678-1234-1234-1234-123456789abc";
  const path = "/api/live/workspace-documents/" + id + "/recap-campaigns";
  const listing = { world_id: "north", binding: "b".repeat(64), campaign_ids: ["winter"], can_create: true };
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json(listing));
  await expect(listBuildCampaigns(id, "north")).resolves.toEqual(listing);
  const [url, init] = fetch.mock.calls[0]!;
  expect(url).toBe(path);
  expect(init).toMatchObject({ cache: "no-store", credentials: "same-origin", redirect: "error" });
  expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  await expect(listBuildCampaigns(id, "south")).rejects.toThrow(/Unexpected campaign/);
  await expect(api.authenticatedApiFetch(path + "?world_id=other")).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path, { method: "POST" })).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("sends only conditional image deletes to the exact hosted artwork route", async () => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, {status: 204}));
  const path = "/api/live/media/images/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee";
  const version = '"2026-12-18T04:20:00.123456Z/staged"';
  const options = {method: "DELETE", headers: {"If-Match": version, Authorization: "local"}};
  await api.authenticatedApiFetch(path, options);
  const headers = new Headers(fetch.mock.calls[0][1]?.headers);
  expect(headers.get("If-Match")).toBe(version);
  expect(headers.has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path, {method: "DELETE"})).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path, {...options, body: "{}"})).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledOnce();
});

it("admits only scoped Players calls over hosted cookie transport", async () => {
  const api = await setup();
  api.setNativeGraphAccessToken("local-secret");
  hostedOrigin();
  const fetch = vi.spyOn(globalThis,"fetch").mockImplementation(async()=>Response.json({}));
  const path="/api/live/worlds/demo/players";
  await api.authenticatedApiFetch(path);
  await api.authenticatedApiFetch(path+"?pc_id=pc%3A1");
  await api.authenticatedApiFetch(path+"?view=sheets");
  const type="application/vnd.dungeonmind.player-sheet";
  const body=new Blob(["{}\n%PDF-test"],{type});
  await api.authenticatedApiFetch(path,{method:"POST",headers:{"Content-Type":type},body});
  await expect(api.authenticatedApiFetch(path,{method:"POST",body})).rejects.toThrow();
  await api.authenticatedApiFetch(path+"?pc_id=pc%3A1&view=sheets");
  await expect(api.authenticatedApiFetch(path+"?view=sheets&world_id=foreign")).rejects.toThrow();
  await api.authenticatedApiFetch(path+"/source?pc_id=pc%3A1&revision=1");
  const upload={method:"POST",body:new Blob(["test"]),headers:{"Content-Type":"application/pdf"}};
  await api.authenticatedApiFetch(path+"/extract?trace=true",upload);
  await expect(api.authenticatedApiFetch(path+"/extract?trace=true&world_id=foreign",upload)).rejects.toThrow();
  await api.authenticatedApiFetch(path+"/extract",{method:"POST",body:new Blob(["test"]),headers:{"Content-Type":"application/pdf"}});
  await api.authenticatedApiFetch(path,{method:"POST",body:JSON.stringify({sheet:{}})});
  await expect(api.authenticatedApiFetch(path+"?world_id=foreign")).rejects.toThrow();
  expect(fetch.mock.calls).toHaveLength(9);
  for (const [,init] of fetch.mock.calls) {
    expect(new Headers(init?.headers).has("authorization")).toBe(false);
    expect(init).toMatchObject({credentials:"same-origin",redirect:"error",cache:"no-store"});
  }
});

it("restricts hosted inventory to exact cookie-scoped selection reads", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({}));
  const path = "/api/live/world-containers/inventory";
  const init = {method: "POST", body: JSON.stringify({world_ids:["w"]})};
  await api.authenticatedApiFetch(path, init);
  expect(fetch.mock.calls[0][1]).toMatchObject({credentials:"same-origin",redirect:"error",cache:"no-store"});
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  await expect(api.authenticatedApiFetch(path+"?all", init)).rejects.toThrow();
  await expect(api.authenticatedApiFetch(path, {...init, body:'{"world_ids":["w"],"actor":"a"}'})).rejects.toThrow();
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("admits only scoped bodyless Combat effect history reads on both hosted paths",async()=>{
  const api=await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(async()=>Response.json({}));
  const id="12345678-1234-1234-1234-123456789abc";
  for(const prefix of ["","/run-encounters/"+id+"/scenes/scene%3Atest"]){
    const path="/api/live/combat"+prefix+"/encounters/"+id+"/effect-history?world_id=managed";
    await api.authenticatedApiFetch(path);
    await expect(api.authenticatedApiFetch(path+"&world_id=foreign")).rejects.toThrow(/exact same-origin/);
    await expect(api.authenticatedApiFetch(path,{method:"PUT",body:"{}"})).rejects.toThrow(/exact same-origin/);
    await expect(api.authenticatedApiFetch(path,{body:"{}"})).rejects.toThrow(/exact same-origin/);
  }
  expect(fetch).toHaveBeenCalledTimes(2);
  for(const [,init] of fetch.mock.calls){
    expect(init).toMatchObject({credentials:"same-origin",cache:"no-store"});
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
});

it("admits only scoped same-origin POST for a standard Combat cast", async () => {
  const api = await setup();
  hostedOrigin();
  api.setNativeGraphAccessToken("local-bearer");
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const path = "/api/live/combat/encounters/12345678-1234-1234-1234-123456789abc/cast?world_id=managed";
  const init = {method:"POST", body:JSON.stringify({revision:1})};
  await api.authenticatedApiFetch(path, init);
  expect(fetch.mock.calls[0][1]).toMatchObject({credentials:"same-origin", cache:"no-store"});
  expect(new Headers(fetch.mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
  for (const invalid of [path+"&world_id=other", path.replace("/cast", "/cast/other"), path.replace("12345678-", "")]) {
    await expect(api.authenticatedApiFetch(invalid, init)).rejects.toThrow(/exact same-origin/);
  }
  for (const invalid of [{}, {method:"POST"}, {...init, method:"PUT"}]) {
    await expect(api.authenticatedApiFetch(path, invalid)).rejects.toThrow(/exact same-origin/);
  }
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("allows only a dedicated visual reading trace request on image metadata", async () => {
  const api = await setup()
  hostedOrigin()
  const fetch = vi.spyOn(globalThis,"fetch").mockImplementation(async()=>Response.json({}))
  const path = "/api/live/media/images/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee/metadata?visual_trace=true"
  await api.authenticatedApiFetch(path)
  await expect(api.authenticatedApiFetch(path+"&world_id=other")).rejects.toThrow()
  await expect(api.authenticatedApiFetch(path,{method:"POST"})).rejects.toThrow()
  expect(fetch.mock.calls).toHaveLength(1)
})

it.each(routes)("scopes hosted Graph display negotiation to %s", async (name, path, body) => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const display = "X-Buddy-Graph-Display";
  const response = "X-Buddy-Graph-Response";
  const token = "c".repeat(64);
  const saved = name === "confirm" || name === "operations-read";

  async function sent(headers: HeadersInit) {
    await api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify(body), headers });
    const forwarded = new Headers(fetch.mock.calls.at(-1)?.[1]?.headers);
    expect(forwarded.has("Authorization")).toBe(false);
    expect(forwarded.has("X-DMS-Subject")).toBe(false);
    return [forwarded.get(display), forwarded.get(response)];
  }

  expect(await sent({ [display]: "1" })).toEqual([name === "graph" ? "1" : null, null]);
  expect(await sent({ [display]: token, [response]: "change-v1", Authorization: "injected", "X-DMS-Subject": "other" }))
    .toEqual(saved ? [token, "change-v1"] : [null, null]);
  expect(await sent({ [display]: token })).toEqual([null, null]);
  expect(await sent({ [display]: "invalid", [response]: "change-v1" })).toEqual([null, saved ? "change-v1" : null]);
  expect(await sent({ [display]: token, [response]: "unknown" })).toEqual([null, null]);
  expect(await sent({ [display]: token, [response]: "change-v1", [response.toLowerCase()]: "other" }))
    .toEqual([null, null]);
  expect(await sent({ [display]: "1", [display.toLowerCase()]: token })).toEqual([null, null]);
  expect(await sent([[response, "unknown"], [response, "change-v1"], [display, token]])).toEqual([null, null]);
  expect(await sent([[display, "bad"], [display, "1"]])).toEqual([null, null]);
  expect(await sent([[display, token], [display, token], [response, "change-v1"]]))
    .toEqual([null, saved ? "change-v1" : null]);
});

it.each(routes)("scopes hosted Graph revalidation to the graph read for %s", async (name, path, body) => {
  const api = await setup();
  hostedOrigin();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.json({}));
  const proof = "X-Buddy-Graph-Revalidation";
  const token = "c".repeat(64);

  async function sent(headers: HeadersInit) {
    await api.authenticatedApiFetch(path, { method: "POST", body: JSON.stringify(body), headers });
    return new Headers(fetch.mock.calls.at(-1)?.[1]?.headers).get(proof);
  }

  expect(await sent({ [proof]: token })).toBe(name === "graph" ? token : null);
  expect(await sent({ [proof]: "invalid" })).toBeNull();
  expect(await sent([[proof, token], [proof, token]])).toBeNull();
});

it("opens and saves a specific chat alternative over hosted HTTPS", async () => {
  const api = await setup();
  hostedOrigin();
  const { openConversationDraft, saveConversationDraft } = await import("./conversationDraftApi");
  const id = "11111111-1111-4111-8111-111111111111";
  const scope = {worldId: "managed", conversationId: id, turnId: id, draftNumber: 2};
  const path = `/api/live/agent/worlds/managed/conversations/${id}/drafts/${id}`;
  const fetch = vi.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({revision: 2, markdown: "Original"}))
    .mockResolvedValueOnce(Response.json({revision: 3, markdown: "Edited"}));
  expect(await openConversationDraft(scope)).toEqual({revision: 2, markdown: "Original"});
  expect(await saveConversationDraft(scope, 2, "Edited")).toEqual({revision: 3, markdown: "Edited"});
  for (const [url, init] of fetch.mock.calls) {
    expect(url).toBe(path + "?draft_number=2");
    expect(init).toMatchObject({credentials: "same-origin", mode: "same-origin"});
  }
  for (const suffix of ["0","02","129","2.0","%32","2&draft_number=1","2#other","2&extra=1"]) {
    await expect(api.authenticatedApiFetch(path + "?draft_number=" + suffix)).rejects.toThrow(/exact same-origin/);
  }
  await expect(api.authenticatedApiFetch(path + "?draft_number=2", {method:"POST"})).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it.each([false, true])("uses the exact private recap review transport (hosted=%s)", async hosted => {
  const api = await setup();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async url =>
    String(url).endsWith("/agent/local-session")
      ? Response.json({ status: "active", csrf_token: "local-review-csrf" })
      : Response.json({ enabled: true, recaps: [] }));
  if (hosted) {
    await api.ensureNativeGraphSession();
    api.setNativeGraphAccessToken("local-bearer");
    hostedOrigin();
  }
  const { readRecapInbox, retryRecapReview, setRecapReview, submitRecapReview } =
    await import("../adventure/looseEnds/recapReviewApi");
  const { signal } = new AbortController();
  const base = "/api/live/worlds/lantern-harbor/loose-ends/recaps";

  await readRecapInbox("lantern-harbor", signal);
  await setRecapReview("lantern-harbor", true, signal);
  await retryRecapReview("lantern-harbor", 3, signal);
  await submitRecapReview("lantern-harbor", 3, 2, 1, { action: "dismiss", reason: "Corrected." }, signal);

  const sends = fetch.mock.calls.filter(([url]) => String(url).startsWith(base));
  expect(sends.map(([url]) => url)).toEqual([
    base + "/reviews", base + "/setting", base + "/reviews/3/retry", base + "/reviews/3/versions/2/suggestions/1",
  ]);
  for (const [, init] of sends) {
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store", redirect: "error" });
    const headers = new Headers(init?.headers);
    expect(headers.has("Authorization")).toBe(false);
    if (init?.method === "POST") expect(headers.get("X-DMB-Graph-CSRF")).toBe(hosted ? null : "local-review-csrf");
  }
  if (hosted) {
    await expect(api.authenticatedApiFetch(base + "/reviews?world=other")).rejects.toThrow(/exact same-origin/);
    await expect(api.authenticatedApiFetch(base + "/reviews/3/retry", { method: "POST", body: "{}" }))
      .rejects.toThrow(/exact same-origin/);
  }
});

it("opens only an exact saved loose ends scan over hosted HTTPS", async () => {
  const api = await setup();
  hostedOrigin();
  const { readHistoryScan } = await import("../adventure/looseEnds/historyScopeApi");
  const scanId = "11111111-1111-4111-8111-111111111111";
  const path = `/api/live/worlds/lantern-harbor/loose-ends/history/scans/${scanId}`;
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ scan_id: scanId }));
  expect(await readHistoryScan("lantern-harbor", scanId, new AbortController().signal)).toEqual({ scan_id: scanId });
  expect(fetch).toHaveBeenCalledWith(path, expect.objectContaining({ credentials: "same-origin", cache: "no-store" }));
  await expect(api.authenticatedApiFetch(path + "?world=another")).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path, {method: "POST"})).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path, {method: "GET", body: "{}"})).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledOnce();
});

it("watches a background historical scan with one bodyless command and retryable reads", async () => {
  await setup();
  hostedOrigin();
  const { advanceHistoryScan } = await import("../adventure/looseEnds/historyScopeApi");
  const scanId = "11111111-1111-4111-8111-111111111111";
  const path = "/api/live/worlds/lantern-harbor/loose-ends/history/scans/" + scanId;
  const headers = { "content-type": "application/vnd.buddy.history-run+json" };
  const partial = {
    scan_id: scanId, findings: null, scope: { campaigns: [] }, progress: { read: 1, total: 1 },
  };
  const scan = { ...partial, findings: [] };
  const fetch = vi.spyOn(globalThis, "fetch")
    .mockRejectedValueOnce(new TypeError("Dispatch connection dropped"))
    .mockResolvedValueOnce(Response.json({ scan: partial, state: "idle", error: null }, { headers }))
    .mockResolvedValueOnce(Response.json({ scan: partial, state: "running", error: null }, { headers }))
    .mockRejectedValueOnce(new TypeError("Read connection dropped"))
    .mockResolvedValueOnce(Response.json({ scan, state: "idle", error: null }, { headers }));
  const { signal } = new AbortController();
  const onProgress = vi.fn();
  vi.useFakeTimers();
  try {
    const pending = advanceHistoryScan("lantern-harbor", scanId, signal, onProgress);
    await vi.advanceTimersByTimeAsync(6000);
    expect(await pending).toEqual(scan);
  } finally {
    vi.useRealTimers();
  }
  expect(onProgress).toHaveBeenCalledOnce();
  expect(onProgress).toHaveBeenCalledWith(partial);
  expect(fetch.mock.calls.map(([url, init]) => [url, init?.method])).toEqual([
    [path + "/advance", "POST"], [path, "GET"], [path, "GET"], [path, "GET"], [path, "GET"],
  ]);
  for (const [, init] of fetch.mock.calls) {
    expect(init).toMatchObject({ credentials: "same-origin", cache: "no-store", signal });
    expect(init?.body).toBeUndefined();
    expect(new Headers(init?.headers).get("Accept")).toBe(headers["content-type"]);
  }
  for (const invalid of [{ ...scan, scan_id: "elsewhere" }, { scan_id: scanId }]) {
    fetch.mockResolvedValueOnce(Response.json({ scan: invalid, state: "idle", error: null }, { headers }));
    await expect(advanceHistoryScan("lantern-harbor", scanId, signal)).rejects.toThrow(/Could not read the saved scan/);
  }
  fetch.mockResolvedValueOnce(Response.json({
    scan: partial, state: "failed", error: "Scope changed.",
  }, { headers }));
  await expect(advanceHistoryScan("lantern-harbor", scanId, signal)).rejects.toThrow("Scope changed.");
});

it("admits only scoped POST for encounter inventory",async()=>{
  const api=await setup();
  hostedOrigin();
  const fetch=vi.spyOn(globalThis,"fetch").mockResolvedValueOnce(Response.json({}));
  const path="/api/live/combat/encounters/11111111-1111-4111-8111-111111111111/inventory?world_id=managed";
  const request={method:"POST",body:JSON.stringify({expected_revision:289})};
  await api.authenticatedApiFetch(path,request);
  await expect(api.authenticatedApiFetch(path)).rejects.toThrow(/exact same-origin/);
  await expect(api.authenticatedApiFetch(path+"&session=4",request)).rejects.toThrow(/exact same-origin/);
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("keeps Combat sheet preloads passive without exempting cast mutations",async()=>{
  const api=await setup();
  hostedOrigin();
  const {getReadWaveVersion}=await import("./inFlightReads");
  const fetch=vi.spyOn(globalThis,"fetch").mockImplementation(async()=>Response.json({}));
  const path="/api/live/combat/encounters/12345678-1234-1234-1234-123456789abc/";
  const post=(kind:string,body:unknown)=>api.authenticatedApiFetch(path+kind+"?world_id=managed",{
    method:"POST",body:JSON.stringify(body),
  });
  const before=getReadWaveVersion();
  const query={revision:2,actor:"a",directions:true};
  await post("cast",query);
  await post("cast",{roster:true});
  await post("cast",{revision:2,actor:"a",offers:"reading"});
  const inventory={revision:1,pc_id:"p",operation_id:"s",expected_revision:2};
  await post("cast",{revision:2,actor:"a",allowances:true});
  await post("inventory",inventory);
  await post("inventory",{...inventory,run:{run_id:"r",scene_id:"s"}});
  expect(getReadWaveVersion()).toBe(before);
  await post("cast",{...query,commit:true});
  await post("cast",{revision:2,actor:"a",cast:"intent"});
  await post("inventory",{expected_revision:2,revision:1,pc_id:"p",operation_id:"s",extra:true});
  await post("inventory",{...inventory,run:{run_id:"r",scene_id:"s",extra:true}});
  await post("cast",{revision:2,actor:"a",allowances:true,commit:true});
  await post("cast",{roster:true,commit:true});
  expect(getReadWaveVersion()).toBe(before+12);
  expect(fetch).toHaveBeenCalledTimes(12);
});

it.each([false, true])("protects Creative Direction requests (hosted=%s)", async hosted => {
  const api = await setup();
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async url =>
    String(url).endsWith("/agent/local-session")
      ? Response.json({ status: "active", csrf_token: "direction-csrf" })
      : Response.json(null));
  if (hosted) {
    await api.ensureNativeGraphSession();
    api.setNativeGraphAccessToken("local-bearer");
    hostedOrigin();
  }
  const { apiFetch } = await import("./liveTransport");
  const path = "/api/live/worlds/lantern-harbor/creative-direction";
  await apiFetch(path, {cache:"no-store"});
  await apiFetch(path + "/history", {cache:"no-store"});
  await apiFetch(path, {method: "POST",cache:"no-store",body:JSON.stringify({ expected_revision: 0, markdown: "Cozy", enabled: true })});
  await apiFetch(path + "/draft", {method:"POST",cache:"no-store",
    body:JSON.stringify({question:"More warmth?",markdown:"Cozy",answers:{},history:[]})});
  const calls = fetch.mock.calls.filter(([url]) => String(url).startsWith(path));
  expect(calls).toHaveLength(4);
  for (const [, init] of calls) {
    expect(init).toMatchObject({credentials:"same-origin", cache:"no-store", redirect:"error"});
    const headers = new Headers(init?.headers);
    if (hosted) expect(headers.has("Authorization")).toBe(false);
    if (init?.method === "POST") expect(headers.get("X-DMB-Graph-CSRF")).toBe(hosted ? null : "direction-csrf");
  }
});


it("negotiates recent Connections only on hosted Sessions with one exact header", async () => {
  const transport = await setup();
  hostedOrigin();
  const path = "/api/live/native-graph-explorer/sessions";
  const name = "X-Buddy-Connections-Preview";
  const body = JSON.stringify({ managed_world_id: "managed-a" });
  const scope = {managed_world_id:"managed-a",native_world_id:"native",binding_version:1,revision_id:"r",scope_mode:"world",campaign_id:null};
  const claim = {id:"a",kind:"event",session:1,category:null,standing:"reported",modality:"completed",
    predicate:"arrived",uncertainty:null,roles:[["x","actor",0]]};
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () =>
    Response.json({schema:"dmb_native_sessions_preview_v1",scope,claims:[claim],labels:{a:"Arrival",x:"Scout"},groups:[],related:[]}),
  );
  const {createManagedNativeGraphApi}=await import("../nativeGraphDemo/managedNativeGraphApi");
  const {api}=createManagedNativeGraphApi("managed-a");
  expect((await api.readSessions!(new AbortController().signal,true)).preview).toBe(true);
  expect(new Headers(fetch.mock.calls.at(-1)?.[1]?.headers).get(name)).toBe("1");
  for(const [target,headers] of [
    [path,{[name]:"2"}],
    [path,{[name]:"1",[name.toLowerCase()]:"1"}],
    [path,[[name,"1"],[name,"1"]]],
    ["/api/live/native-graph-explorer/graph",{[name]:"1"}],
  ] as [string,HeadersInit][]){
    await transport.authenticatedApiFetch(target,{method:"POST",body,headers});
    expect(new Headers(fetch.mock.calls.at(-1)?.[1]?.headers).has(name)).toBe(false);
  }
});

it("forwards a single exact Sessions validator only on hosted Sessions", async () => {
  const transport = await setup();
  hostedOrigin();
  const path = "/api/live/native-graph-explorer/sessions";
  const name = "X-Buddy-Sessions-View";
  const validator = "a".repeat(32);
  const body = JSON.stringify({ managed_world_id: "managed-a" });
  const fetch = vi.spyOn(globalThis, "fetch").mockImplementation(async () =>
    new Response(null, {status: 204, headers: {[name]: validator}}));
  for (const [target, headers, expected] of [
    [path, {[name]: validator}, validator],
    [path, {[name]: "malformed"}, null],
    [path, {[name]: validator,[name.toLowerCase()]: validator}, null],
    [path, [[name,validator],[name,validator]], null],
    ["/api/live/native-graph-explorer/graph", {[name]: validator}, null],
  ] as [string,HeadersInit,string|null][]) {
    await transport.authenticatedApiFetch(target, {method: "POST", body, headers});
    expect(new Headers(fetch.mock.calls.at(-1)?.[1]?.headers).get(name)).toBe(expected);
  }
});
