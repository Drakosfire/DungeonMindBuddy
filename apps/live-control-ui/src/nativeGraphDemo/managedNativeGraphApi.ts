import { advanceDisplay, openDisplay } from "./managedGraphDisplay";
import { authenticatedApiFetch } from "../api/liveApi";
import { graphStartupTimingEnabled, markGraphStartup } from "./graphStartupTiming";
import { sameInspectionPin, type InspectionPin, type NativeGraphChronology, type NativeGraphEntity } from "../api/nativeGraphInspection";
import {
  createNativeGraphDemoApi,
  NativeGraphDemoApiError,
  parseGraphConfirmation,
  parseGraphOperation,
  type VerifiedGraphChange,
  type NativeGraph,
  type NativeGraphDemoApi,
  type NativeGraphDemoTransport,
  type NativeGraphDecodedResponse,
  type NativePrepareRequest,
  type UnresolvedGraphMention,
} from "./nativeGraphDemoApi";

const BASE = "/api/live/native-graph-explorer";
const GRAPH_PATH = `${BASE}/graph`;
const MENTION_SEARCH_PATH = `${BASE}/mentions/search`;
const PREPARE_PATH = `${BASE}/prepare`;
const CONFIRM_PATH = `${BASE}/confirm`;
const OPERATIONS_READ_PATH = `${BASE}/operations/read`;
const INSPECTION_READ_PATH = "/api/live/native-graph-inspection/read";

type FetchLike = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

interface ManagedBinding {
  readonly managedWorldId: string;
  readonly nativeWorldId: string;
  readonly bindingVersion: number;
}

interface GraphEnvelope {
  readonly schema: "dmb_native_graph_explorer_v1";
  readonly managed_world_id: string;
  readonly native_world_id: string;
  readonly binding_version: number;
  readonly graph: NativeGraph;
}

export interface GraphProjectionReuse {
  entry?: { readonly validator: string; readonly envelope: GraphEnvelope };
}

export interface ManagedNativeGraphApiClient {
  readonly api: NativeGraphDemoApi;
  /** Invalidates pending replies when this verified World leaves the mounted route. */
  invalidate(): void;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function nonEmptyString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

// Managed snapshots come from JSON, so nested values are plain objects or arrays.
function freezeSnapshot(value: unknown): void {
  if (value === null || typeof value !== "object" || Object.isFrozen(value)) return;
  for (const child of Object.values(value)) freezeSnapshot(child);
  Object.freeze(value);
}

function decodedResponse(body: unknown, status = 200): NativeGraphDecodedResponse {
  return { body, status, ok: status >= 200 && status < 300 };
}

function invalidResponse(message = "The managed graph response did not match the selected World."): NativeGraphDecodedResponse {
  return decodedResponse({ error: message, code: "invalid_managed_world_response" }, 502);
}

function errorFromResponse(response: Pick<Response, "ok" | "status">, body: unknown): NativeGraphDecodedResponse {
  if (isRecord(body) && nonEmptyString(body.error) && nonEmptyString(body.code)) return decodedResponse(body, response.status);
  const detail = isRecord(body) ? body.detail : null;
  const message = isRecord(detail) && nonEmptyString(detail.message)
    ? detail.message
    : isRecord(detail) && nonEmptyString(detail.error)
      ? detail.error
      : isRecord(body) && nonEmptyString(body.message)
        ? body.message
        : `The managed graph service returned HTTP ${response.status}.`;
  const code = isRecord(detail) && nonEmptyString(detail.code)
    ? detail.code
    : isRecord(body) && nonEmptyString(body.code)
      ? body.code
      : "managed_graph_error";
  return decodedResponse({ error: message, code }, response.status);
}

async function responseBody(response: Response): Promise<unknown> {
  return response.json().catch(() => null);
}

function isInspectionPin(value: unknown): value is InspectionPin {
  return isRecord(value)
    && nonEmptyString(value.managed_world_id)
    && value.scope_mode === "world"
    && value.campaign_id === null
    && nonEmptyString(value.native_world_id)
    && Number.isSafeInteger(value.binding_version)
    && (value.binding_version as number) >= 1
    && nonEmptyString(value.revision_id);
}

function isNativeAssertion(value: unknown): boolean {
  if (!isRecord(value) || !nonEmptyString(value.assertion_id)
    || !nonEmptyString(value.subject_entity_id) || !nonEmptyString(value.predicate)
    || !isRecord(value.value) || !isRecord(value.metadata)) return false;
  const assertionValue = value.value;
  if (assertionValue.kind === "literal") {
    if (!("value" in assertionValue)) return false;
  } else if (assertionValue.kind === "term_ref") {
    if (!nonEmptyString(assertionValue.term)) return false;
  } else if (assertionValue.kind === "entity_ref") {
    if (!nonEmptyString(assertionValue.entity_id)) return false;
  } else return false;
  const metadata = value.metadata;
  return Array.isArray(metadata.scope)
    && metadata.scope.every((item) => isRecord(item) && typeof item.axis === "string" && typeof item.value === "string")
    && typeof metadata.epistemic_basis === "string"
    && typeof metadata.claim_mode === "string"
    && (metadata.lifecycle === "active" || metadata.lifecycle === "retracted"
      ? metadata.standing == null
      : metadata.lifecycle == null && typeof metadata.standing === "string")
    && Array.isArray(metadata.evidence_ref_ids)
    && metadata.evidence_ref_ids.every((id) => typeof id === "string")
    && Array.isArray(metadata.domain_metadata);
}

function isNativeGraphEntityForPin(value: unknown, pin: InspectionPin): value is NativeGraphEntity {
  if (!isRecord(value) || value.schema !== "dmb_native_graph_entity_v1"
    || !isInspectionPin(value.scope) || !sameInspectionPin(value.scope, pin)
    || !isRecord(value.entity) || typeof value.entity.found !== "boolean"
    || (value.tagged_documents !== undefined && (!Array.isArray(value.tagged_documents)
      || !value.tagged_documents.every(item => isRecord(item)
        && nonEmptyString(item.document_id) && nonEmptyString(item.title))))
    || (value.depictions !== undefined && (!Array.isArray(value.depictions)
      || !value.depictions.every(item => isRecord(item) && nonEmptyString(item.asset_id)
        && nonEmptyString(item.content_sha256) && nonEmptyString(item.media_type)
        && typeof item.width === "number" && typeof item.height === "number"
        && (item.visual_regions == null || (Array.isArray(item.visual_regions)
          && item.visual_regions.every(region => isRecord(region)
            && (region.kind === "visible_text" || region.kind === "observation")
            && nonEmptyString(region.text)
            && typeof region.region_id === "string" && /^[a-f0-9]{64}$/.test(region.region_id)
            && [region.left, region.top, region.right, region.bottom].every(Number.isSafeInteger)))))))
    || !Array.isArray(value.entity.assertions) || !value.entity.assertions.every(isNativeAssertion)
    || !Array.isArray(value.entity.evidence)
    || !value.entity.evidence.every((item) => isRecord(item)
      && nonEmptyString(item.evidence_ref_id) && typeof item.evidence_role === "string")
    || !isRecord(value.entity.completeness)) return false;
  const completeness = value.entity.completeness;
  return (completeness.status === "complete" || completeness.status === "partial")
    && (completeness.reason === null || typeof completeness.reason === "string");
}

function abortError(): DOMException {
  return new DOMException("The inspection request was cancelled.", "AbortError");
}

function isAbortError(error: unknown): boolean {
  return isRecord(error) && error.name === "AbortError";
}

function graphEnvelope(value: unknown, managedWorldId: string): GraphEnvelope | null {
  if (!isRecord(value) || value.schema !== "dmb_native_graph_explorer_v1"
    || value.managed_world_id !== managedWorldId
    || !nonEmptyString(value.native_world_id) || !Number.isSafeInteger(value.binding_version)
    || (value.binding_version as number) < 1
    || !isRecord(value.graph) || value.graph.world_id !== value.native_world_id) return null;
  return value as unknown as GraphEnvelope;
}

function expandGraphRead(value: unknown): unknown {
  if (!isRecord(value) || value.schema !== "dmb_native_graph_explorer_compact_v1") return value;
  const snapshot = value.graph;
  if (!isRecord(snapshot) || !Array.isArray(snapshot.nodes) || !Array.isArray(snapshot.edges)) return null;
  const nodes = [];
  for (const row of snapshot.nodes) {
    if (!Array.isArray(row) || row.length !== 5) return null;
    const [id, name, kind, names, terms] = row;
    if (typeof id !== "string" || typeof name !== "string" || typeof kind !== "string"
      || (names !== null && !Array.isArray(names)) || !Array.isArray(terms)) return null;
    nodes.push({ id, name, kind, presentation: {
      recorded_names: names === null ? [name] : names, classification_terms: terms,
    } });
  }
  const edges = [];
  for (const row of snapshot.edges) {
    if (!Array.isArray(row) || row.length !== 4) return null;
    const [id, source, target, predicate] = row;
    if (!Number.isSafeInteger(source) || !Number.isSafeInteger(target) || !nodes[source] || !nodes[target]) return null;
    edges.push({ id, source_id: nodes[source].id, target_id: nodes[target].id, predicate });
  }
  return { ...value, schema: "dmb_native_graph_explorer_v1", graph: { ...snapshot, nodes, edges } };
}

function bindingFromEnvelope(envelope: GraphEnvelope): ManagedBinding {
  return {
    managedWorldId: envelope.managed_world_id,
    nativeWorldId: envelope.native_world_id,
    bindingVersion: envelope.binding_version,
  };
}

function sameBinding(left: ManagedBinding, right: ManagedBinding): boolean {
  return left.managedWorldId === right.managedWorldId
    && left.nativeWorldId === right.nativeWorldId
    && left.bindingVersion === right.bindingVersion;
}

function operationIdentityMatches(
  value: Record<string, unknown>,
  managedWorldId: string,
  binding: ManagedBinding | null,
  schema = "dmb_native_graph_explorer_v1",
): boolean {
  if (value.schema !== schema
    || !nonEmptyString(value.operation_id)
    || !nonEmptyString(value.managed_world_id) || !nonEmptyString(value.native_world_id)
    || !Number.isSafeInteger(value.binding_version) || (value.binding_version as number) < 1) return false;
  const candidate: ManagedBinding = {
    managedWorldId: value.managed_world_id,
    nativeWorldId: value.native_world_id,
    bindingVersion: value.binding_version as number,
  };
  return candidate.managedWorldId === managedWorldId && binding !== null && sameBinding(candidate, binding);
}

function verifiedChange(value: Record<string, unknown>, operation: NativePrepareRequest): VerifiedGraphChange | null {
  if (value.status !== "committed" || value.graph !== undefined) return null;
  const { change } = value;
  const status = "verified_change" as const;
  const operation_id = operation.operation_id;
  if (change === null) return { status, operation_id, change };
  if (!isRecord(change) || change.kind !== operation.kind
    || !nonEmptyString(change.expected_revision_id) || change.expected_revision_id !== operation.expected_revision_id
    || !nonEmptyString(change.committed_revision_id) || !nonEmptyString(change.verified_revision_id)
    || change.committed_revision_id === change.expected_revision_id
    || change.verified_revision_id === change.expected_revision_id) return null;
  const pins = {
    expected_revision_id: change.expected_revision_id,
    committed_revision_id: change.committed_revision_id,
    verified_revision_id: change.verified_revision_id,
  };
  const { kind, created_node_id, assertion_id } = change;
  if (kind === "create_object" && nonEmptyString(created_node_id) && assertion_id === undefined) {
    return { status, operation_id, change: { ...pins, kind, created_node_id } };
  }
  if (kind === "connect" && nonEmptyString(assertion_id) && created_node_id === undefined) {
    return { status, operation_id, change: { ...pins, kind, assertion_id } };
  }
  if (kind === "create_and_connect" && nonEmptyString(created_node_id) && nonEmptyString(assertion_id)
    && operation.kind === kind && created_node_id !== operation.existing_id) {
    return { status, operation_id, change: { ...pins, kind, created_node_id, assertion_id } };
  }
  return null;
}

function withGraph(value: Record<string, unknown>, managedWorldId: string, binding: ManagedBinding | null): Record<string, unknown> | null {
  if (!operationIdentityMatches(value, managedWorldId, binding)) return null;
  const envelope = graphEnvelope(value.graph, managedWorldId);
  if (!envelope) return null;
  const receivedBinding = bindingFromEnvelope(envelope);
  if (binding && !sameBinding(receivedBinding, binding)) return null;
  if (!sameBinding(receivedBinding, binding ?? receivedBinding)) return null;
  return { ...value, graph: envelope.graph };
}

function requestRecord(init: RequestInit): Record<string, unknown> | null {
  if (typeof init.body !== "string") return null;
  try {
    const value: unknown = JSON.parse(init.body);
    return isRecord(value) ? value : null;
  } catch {
    return null;
  }
}

function decodeOperationId(path: string): string | null {
  const match = /^\/api\/operations\/([^/]+)$/.exec(path);
  if (!match) return null;
  try {
    const operationId = decodeURIComponent(match[1]);
    return nonEmptyString(operationId) ? operationId : null;
  } catch {
    return null;
  }
}

/**
 * A client is bound to one already-verified selected World. It translates the
 * common graph API into the exact managed explorer routes and never chooses a
 * native World, falls back to a playground, or retries a mutation itself.
 */
export function createManagedNativeGraphApi(
  managedWorldId: string,
  options: { readonly fetcher?: FetchLike; readonly projectionReuse?: GraphProjectionReuse } = {},
): ManagedNativeGraphApiClient {
  const fetcher = options.fetcher ?? (async (input, init) => {
    const result = await authenticatedApiFetch(String(input), init);
    return result.response;
  });
  let binding: ManagedBinding | null = null;
  let generation = 0;
  let invalidated = false;
  let lastSnapshot: NativeGraph | null = null;
  const activeControllers = new Set<AbortController>();
  let display: ReturnType<typeof openDisplay>;
  const displayKeys = new WeakMap<NativeGraph, string>();
  const projectionEntries = new WeakMap<NativeGraph, NonNullable<GraphProjectionReuse["entry"]>>();
  const snapshotPins = new WeakMap<NativeGraph, {
    readonly pin: InspectionPin;
    nodeIds?: ReadonlySet<string>;
  }>();

  function invalidManagedGraph(message: string): NativeGraphDemoApiError {
    return new NativeGraphDemoApiError(message, "invalid_managed_world_response", 502);
  }

  function registerSnapshot(graph: NativeGraph, startedGeneration: number, reuse = false): NativeGraph {
    if (invalidated || startedGeneration !== generation) {
      throw invalidManagedGraph("The selected World changed before this graph snapshot could be used.");
    }
    if (!binding || graph.world_id !== binding.nativeWorldId || !nonEmptyString(graph.revision_id)) {
      throw invalidManagedGraph("The graph snapshot did not match the verified managed World binding.");
    }
    const pin: InspectionPin = Object.freeze({
      managed_world_id: binding.managedWorldId,
      native_world_id: binding.nativeWorldId,
      binding_version: binding.bindingVersion,
      scope_mode: "world",
      campaign_id: null,
      revision_id: graph.revision_id,
    });
    if (reuse && lastSnapshot) {
      const previous = snapshotPins.get(lastSnapshot);
      if (previous && sameInspectionPin(previous.pin, pin)
        // A validated 204 returns the same frozen object. Independent full
        // replies can differ in presentation or permissions at the same pin.
        && (lastSnapshot === graph || JSON.stringify(lastSnapshot) === JSON.stringify(graph))) {
        return lastSnapshot;
      }
    }
    freezeSnapshot(graph);
    snapshotPins.set(graph, { pin });
    lastSnapshot = graph;
    return graph;
  }

  function assertCurrentSnapshot(graph: NativeGraph, nodeId?: string): InspectionPin {
    if (invalidated) throw invalidManagedGraph("The selected World changed before this graph inspection completed.");
    const snapshot = snapshotPins.get(graph);
    if (!snapshot) throw invalidManagedGraph("This graph was not read from the currently selected managed World client.");
    if (!binding || !sameInspectionPin(snapshot.pin, {
      managed_world_id: managedWorldId,
      native_world_id: binding.nativeWorldId,
      binding_version: binding.bindingVersion,
      scope_mode: "world",
      campaign_id: null,
      revision_id: graph.revision_id,
    }) || graph.world_id !== snapshot.pin.native_world_id || graph.revision_id !== snapshot.pin.revision_id) {
      throw invalidManagedGraph("The graph snapshot no longer matches its verified managed World pin.");
    }
    if (nodeId !== undefined) {
      snapshot.nodeIds ??= new Set(graph.nodes.map(node => node.id));
      if (!nonEmptyString(nodeId) || !snapshot.nodeIds.has(nodeId)) {
        throw invalidManagedGraph("The selected object is not part of this exact graph snapshot.");
      }
    }
    return snapshot.pin;
  }

  async function throwManagedResponseError(response: Pick<Response, "ok" | "status">, body: unknown): Promise<never> {
    const normalized = errorFromResponse(response, body).body;
    const message = isRecord(normalized) && nonEmptyString(normalized.error)
      ? normalized.error
      : `The managed graph service returned HTTP ${response.status}.`;
    const code = isRecord(normalized) && nonEmptyString(normalized.code) ? normalized.code : "managed_graph_error";
    throw new NativeGraphDemoApiError(message, code, response.status);
  }

  async function send(path: string, init: RequestInit, startedGeneration: number): Promise<{ response: Pick<Response, "ok" | "status">; body: unknown; headers?: Headers }> {
    if (invalidated || startedGeneration !== generation) {
      const response = invalidResponse("The selected World changed before this managed graph request completed.");
      return { response, body: response.body };
    }
    const controller = new AbortController();
    const externalSignal = init.signal;
    const abortFromCaller = () => controller.abort(externalSignal?.reason);
    if (externalSignal?.aborted) abortFromCaller();
    else externalSignal?.addEventListener("abort", abortFromCaller, { once: true });
    activeControllers.add(controller);
    try {
      if (path === GRAPH_PATH) markGraphStartup("projection request started");
      const response = await fetcher(path, {
        ...init,
        signal: controller.signal,
        cache: "no-store",
        redirect: "error",
      });
      if (path === GRAPH_PATH) {
        markGraphStartup("projection headers received");
        if (graphStartupTimingEnabled) {
          const timing = response.headers.get("server-timing");
          if (timing) console.info("Graph server timing", timing);
        }
      }
      let body: unknown = null;
      if (path === GRAPH_PATH && response.status === 204) {
        // The admitted response checks the session again during consumption.
        await response.arrayBuffer();
      } else {
        body = await responseBody(response);
      }
      if (path === GRAPH_PATH) markGraphStartup("projection body decoded");
      if (invalidated || startedGeneration !== generation) {
        const stale = invalidResponse("The selected World changed before this managed graph response was applied.");
        return { response: stale, body: stale.body };
      }
      if (controller.signal.aborted) throw abortError();
      return { response, body, headers: response.headers };
    } finally {
      externalSignal?.removeEventListener("abort", abortFromCaller);
      activeControllers.delete(controller);
    }
  }

  const transport: NativeGraphDemoTransport = async (path, init) => {
    const startedGeneration = generation;
    const method = (init.method ?? "GET").toUpperCase();
    if (path === "/api/graph" && method === "GET") {
      const entry = options.projectionReuse?.entry;
      const retained = entry?.envelope.managed_world_id === managedWorldId ? entry : undefined;
      const { response, body, headers } = await send(GRAPH_PATH, {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          ...(graphStartupTimingEnabled ? { "X-Buddy-Graph-Timing": "1" } : {}),
          "X-Buddy-Graph-Projection": retained?.validator ?? "1",
          "X-Buddy-Graph-Display": "1",
        },
        body: JSON.stringify({ managed_world_id: managedWorldId, compact: true }),
        signal: init.signal,
      }, startedGeneration);
      if (!response.ok) return errorFromResponse(response, body);
      const validator = headers?.get("X-Buddy-Graph-Projection");
      const envelope = response.status === 204
        ? retained && validator === retained.validator
          ? retained.envelope : null
        : graphEnvelope(expandGraphRead(body), managedWorldId);
      if (!envelope) return invalidResponse();
      const receivedBinding = bindingFromEnvelope(envelope);
      if (binding && !sameBinding(binding, receivedBinding)) {
        return invalidResponse("The selected World’s native binding changed. Reload the World selection before continuing.");
      }
      binding = receivedBinding;
      const key = headers?.get("X-Buddy-Graph-Display");
      if (key) displayKeys.set(envelope.graph, key);
      else displayKeys.delete(envelope.graph);
      if (options.projectionReuse && validator && /^[a-f0-9]{64}$/.test(validator)) {
        projectionEntries.set(envelope.graph, { validator, envelope });
      }
      return decodedResponse(envelope.graph);
    }

    if (path === "/api/prepare" && method === "POST") {
      const body = requestRecord(init);
      if (!body || !binding || (body.kind !== "create_object" && body.kind !== "connect" && body.kind !== "create_and_connect")
        || !nonEmptyString(body.operation_id) || !nonEmptyString(body.expected_revision_id)) {
        return invalidResponse("The managed World must be read before a write can be prepared.");
      }
      const input = body as unknown as NativePrepareRequest;
      const { response, body: value } = await send(PREPARE_PATH, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({
          ...input,
          managed_world_id: managedWorldId,
          native_world_id: binding.nativeWorldId,
          binding_version: binding.bindingVersion,
        }),
        signal: init.signal,
      }, startedGeneration);
      if (!response.ok) return errorFromResponse(response, value);
      if (!isRecord(value)) return invalidResponse();
      if (value.status === "prepared") {
        if (value.operation_id !== input.operation_id
          || !operationIdentityMatches(value, managedWorldId, binding)) return invalidResponse();
        return decodedResponse(value, response.status);
      }
      if (value.status === "already_exists") {
        const mapped = withGraph(value, managedWorldId, binding);
        return mapped && value.operation_id === input.operation_id ? decodedResponse(mapped, response.status) : invalidResponse();
      }
      if (value.status === "committed") {
        const mapped = withGraph(value, managedWorldId, binding);
        if (!mapped || value.operation_id !== input.operation_id) return invalidResponse();
        return decodedResponse({
          error: "This operation is already committed. Checking the exact operation ID for its saved receipt.",
          code: "operation_already_committed",
        }, 409);
      }
      return invalidResponse("The managed graph service returned an unsupported preparation result.");
    }

    if (path === "/api/confirm" && method === "POST") {
      const body = requestRecord(init);
      const operationId = body?.operation_id;
      if (!body || !binding || !nonEmptyString(operationId)) {
        return invalidResponse("The selected World is not verified for this operation.");
      }
      const { response, body: value } = await send(CONFIRM_PATH, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ managed_world_id: managedWorldId, operation_id: operationId }),
        signal: init.signal,
      }, startedGeneration);
      if (!response.ok) return errorFromResponse(response, value);
      if (!isRecord(value) || value.operation_id !== operationId
        || !operationIdentityMatches(value, managedWorldId, binding)) return invalidResponse();
      if (value.status === "committed") {
        const mapped = withGraph(value, managedWorldId, binding);
        return mapped ? decodedResponse(mapped, response.status) : invalidResponse();
      }
      if (value.status === "unknown" || value.status === "rejected") {
        return decodedResponse(value, response.status);
      }
      return invalidResponse("The managed graph service returned an unsupported confirmation result.");
    }

    const operationId = decodeOperationId(path);
    if (operationId && method === "GET") {
      if (!binding) return invalidResponse("The selected World is not verified for this operation.");
      const { response, body: value } = await send(OPERATIONS_READ_PATH, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ managed_world_id: managedWorldId, operation_id: operationId }),
        signal: init.signal,
      }, startedGeneration);
      if (!response.ok) return errorFromResponse(response, value);
      if (!isRecord(value) || value.operation_id !== operationId
        || !operationIdentityMatches(value, managedWorldId, binding)) return invalidResponse();
      if (value.graph !== undefined) {
        const mapped = withGraph(value, managedWorldId, binding);
        return mapped ? decodedResponse(mapped, response.status) : invalidResponse();
      }
      if (["prepared", "committed", "unknown", "rejected", "not_found"].includes(String(value.status))) {
        return decodedResponse(value, response.status);
      }
      return invalidResponse("The managed graph service returned an unsupported operation status.");
    }

    return decodedResponse({ error: "The managed graph request is unsupported.", code: "unsupported_request" }, 400);
  };

  // An older server can answer with a canvas. Validate that same reply,
  // without a second confirmation or an implicit retry on transport errors.
  async function requestChange<T extends { readonly status: string; readonly graph?: NativeGraph }>(
    path: typeof CONFIRM_PATH | typeof OPERATIONS_READ_PATH,
    input: NativePrepareRequest,
    parse: (value: unknown, operationId: string) => T,
    checkDraft = false,
  ): Promise<VerifiedGraphChange | T> {
    if (!binding || !nonEmptyString(input.operation_id) || !nonEmptyString(input.expected_revision_id)) {
      throw invalidManagedGraph("The selected World is not verified for this operation.");
    }
    const operation = { ...input };
    const base = display && display.graph === lastSnapshot && display.graph.revision_id === operation.expected_revision_id
      ? display : undefined;
    const started = generation;
    let reply: Awaited<ReturnType<typeof send>>;
    try {
      reply = await send(path, {
        method: "POST",
        headers: {
          Accept: "application/json", "Content-Type": "application/json", "X-Buddy-Graph-Response": "change-v1",
          ...(base ? { "X-Buddy-Graph-Display": base.key } : {}),
        },
        body: JSON.stringify(checkDraft && path === OPERATIONS_READ_PATH
          ? { ...operation, managed_world_id: managedWorldId, native_world_id: binding.nativeWorldId,
              binding_version: binding.bindingVersion }
          : { managed_world_id: managedWorldId, operation_id: operation.operation_id }),
      }, started);
    } catch (error) {
      if (invalidated || started !== generation) {
        throw invalidManagedGraph("The selected World changed during the graph operation.");
      }
      if (error instanceof NativeGraphDemoApiError || isAbortError(error)) throw error;
      throw new NativeGraphDemoApiError(
        error instanceof Error ? error.message : "The managed graph service could not be reached.",
        "network_error",
        0,
      );
    }
    const { response, body } = reply;
    if (!response.ok) return throwManagedResponseError(response, body);
    if (!isRecord(body) || body.operation_id !== operation.operation_id) {
      throw invalidManagedGraph("The saved operation could not be verified.");
    }
    if (operationIdentityMatches(body, managedWorldId, binding, "dmb_native_graph_change_v1")) {
      const verified = verifiedChange(body, operation);
      if (!verified) throw invalidManagedGraph("The change does not match the requested operation.");
      if (base && display === base && lastSnapshot === base.graph) {
        display = advanceDisplay(base, operation, verified, body.display);
        if (options.projectionReuse) options.projectionReuse.entry = undefined;
        if (display) {
          const next = registerSnapshot(display.graph, started);
          return { ...verified, display: { base: base.graph, next } };
        }
      }
      return verified;
    }
    if (!operationIdentityMatches(body, managedWorldId, binding)) {
      throw invalidManagedGraph("The operation does not match the selected World.");
    }
    const mapped = body.graph === undefined ? body : withGraph(body, managedWorldId, binding);
    const result = parse(mapped, operation.operation_id);
    if (result.status === "committed") {
      if (result.graph?.revision_id === operation.expected_revision_id
        || (body.created_node_id !== undefined && (operation.kind === "connect"
          || operation.kind === "create_and_connect" && body.created_node_id === operation.existing_id))) {
        throw invalidManagedGraph("The saved result conflicts with the requested change.");
      }
      if (result.graph) registerSnapshot(result.graph, started);
    }
    return result;
  }

  const baseApi = createNativeGraphDemoApi({ transport });
  const api: NativeGraphDemoApi = {
    confirmChange: input => requestChange(CONFIRM_PATH, input, parseGraphConfirmation),
    readChange: (input, checkDraft = false) => requestChange(OPERATIONS_READ_PATH, input,
      (value, id) => parseGraphOperation(value, id, checkDraft), checkDraft),
    async searchMentions(query, signal) {
      const { response, body } = await send(MENTION_SEARCH_PATH, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ managed_world_id: managedWorldId, query }),
        signal,
      }, generation);
      if (signal.aborted) throw abortError();
      if (!response.ok) await throwManagedResponseError(response, body);
      if (!isRecord(body) || body.managed_world_id !== managedWorldId || !Array.isArray(body.matches)
        || !body.matches.every((item): item is UnresolvedGraphMention => isRecord(item)
          && nonEmptyString(item.document_id)
          && nonEmptyString(item.title) && nonEmptyString(item.label))) {
        throw invalidManagedGraph("The document mentions did not match the selected World.");
      }
      return body.matches;
    },
    async readGraph(signal) {
      const startedGeneration = generation;
      const graph = await baseApi.readGraph(signal);
      const snapshot = registerSnapshot(graph, startedGeneration, true);
      display = openDisplay(snapshot, displayKeys.get(graph));
      if (options.projectionReuse) {
        const entry = projectionEntries.get(graph);
        options.projectionReuse.entry = entry && snapshot !== graph
          ? { validator: entry.validator, envelope: { ...entry.envelope, graph: snapshot } }
          : entry;
      }
      markGraphStartup("snapshot validated");
      return snapshot;
    },
    async prepare(input) {
      const startedGeneration = generation;
      const result = await baseApi.prepare(input);
      if (result.status === "already_exists") registerSnapshot(result.graph, startedGeneration);
      return result;
    },
    async confirm(operationId) {
      const startedGeneration = generation;
      const result = await baseApi.confirm(operationId);
      if (result.status === "committed") registerSnapshot(result.graph, startedGeneration);
      return result;
    },
    async readOperation(operationId) {
      const startedGeneration = generation;
      const result = await baseApi.readOperation(operationId);
      if (result.status === "committed" && result.graph) registerSnapshot(result.graph, startedGeneration);
      return result;
    },
    async readChronology(graph, signal) {
      const pin = assertCurrentSnapshot(graph);
      const { response, body } = await send(INSPECTION_READ_PATH, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ scope: pin, selection: { kind: "chronology" } }),
        signal,
      }, generation);
      if (signal.aborted) throw abortError();
      assertCurrentSnapshot(graph);
      if (!response.ok) await throwManagedResponseError(response, body);
      if (!isRecord(body) || body.schema !== "dmb_native_graph_chronology_v1"
        || !isInspectionPin(body.scope) || !sameInspectionPin(pin, body.scope)
        || !Array.isArray(body.assertions) || !body.assertions.every(isNativeAssertion) || !isRecord(body.completeness)
        || !["complete", "partial"].includes(String(body.completeness.status))) {
        throw invalidManagedGraph("Chronology does not match the selected graph revision. Refresh the graph and try again.");
      }
      return body as unknown as NativeGraphChronology;
    },
    async inspectNode(graph, nodeId, signal) {
      if (signal?.aborted) throw abortError();
      const pin = assertCurrentSnapshot(graph, nodeId);
      const startedGeneration = generation;
      let result: Awaited<ReturnType<typeof send>>;
      try {
        result = await send(INSPECTION_READ_PATH, {
          method: "POST",
          headers: { Accept: "application/json", "Content-Type": "application/json" },
          body: JSON.stringify({ scope: pin, selection: { kind: "entity", entity_id: nodeId, include_tagged_documents: true, include_depictions: true } }),
          signal,
        }, startedGeneration);
      } catch (error) {
        if (invalidated || startedGeneration !== generation) {
          throw invalidManagedGraph("The selected World changed before this graph inspection could be applied.");
        }
        if (isAbortError(error)) throw error;
        if (error instanceof NativeGraphDemoApiError) throw error;
        throw new NativeGraphDemoApiError(
          error instanceof Error ? error.message : "The managed graph inspection could not be reached.",
          "network_error",
          0,
        );
      }
      const { response, body } = result;
      if (signal?.aborted) throw abortError();
      if (invalidated || startedGeneration !== generation) {
        throw invalidManagedGraph("The selected World changed before this graph inspection could be applied.");
      }
      if (!response.ok) await throwManagedResponseError(response, body);
      if (!isNativeGraphEntityForPin(body, pin)) {
        throw invalidManagedGraph("The native inspection response did not match the selected World and exact graph revision.");
      }
      return body;
    },
  };
  return {
    api,
    invalidate() {
      if (invalidated) return;
      invalidated = true;
      generation += 1;
      binding = null;
      lastSnapshot = null;
      display = undefined;
      for (const controller of activeControllers) controller.abort();
      activeControllers.clear();
    },
  };
}
