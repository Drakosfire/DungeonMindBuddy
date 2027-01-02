import { validatePaths, validateSessionPaths } from "./graphPaths";
import { advanceDisplay, openDisplay } from "./graphDisplay";
import { authenticatedApiFetch, getNativeGraphAccessGeneration } from "../api/liveApi";
import { graphStartupTimingEnabled, markGraphStartup } from "./graphStartupTiming";
import { sameInspectionPin, type InspectionPin, type NativeGraphChronology, type NativeGraphEntity } from "../api/nativeGraphInspection";
import {
  createNativeGraphDemoApi,
  isNativeGraphCapabilities,
  NativeGraphDemoApiError,
  parseGraphConfirmation,
  parseGraphOperation,
  parseVerifiedGraphChange,
  readCompactNativeGraph,
  readNativeGraph,
  type VerifiedGraphChange,
  type NativeGraph,
  type NativeGraphDemoApi,
  type NativeGraphRecentConnections,
  type NativeGraphRecentEndpoint,
  type NativeGraphDemoTransport,
  type NativeGraphDecodedResponse,
  type NativePrepareRequest,
  type UnresolvedGraphMention,
} from "./nativeGraphDemoApi";

const BASE = "/api/live/native-graph-explorer";
const FIND_PATH = `${BASE}/find`;
const RECENT_CONNECTIONS_PATH = `${BASE}/recent-connections`;
const GRAPH_PATH = `${BASE}/graph`;
const SESSIONS_PATH = `${BASE}/sessions`;
const SESSIONS_VIEW_HEADER = "X-Buddy-Sessions-View";
const CREATE_CONTEXT_PATH = BASE + "/create-context";
const REVALIDATION_HEADER = "X-Buddy-Graph-Revalidation";
const RETAINED_RECOVERY_DELAYS_MS = [300, 900, 1_600, 2_200, 2_500, 2_500];
const RETAINED_RECOVERY_TIMEOUT_MS = 12_000;
const MENTION_SEARCH_PATH = `${BASE}/mentions/search`;
const PREPARE_PATH = `${BASE}/prepare`;
const CONFIRM_PATH = `${BASE}/confirm`;
const OPERATIONS_READ_PATH = `${BASE}/operations/read`;
const INSPECTION_READ_PATH = "/api/live/native-graph-inspection/read";

const graphTimingHeaders: Record<string, string> = graphStartupTimingEnabled
  ? { "X-Buddy-Graph-Timing": "1" } : {};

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

type SessionsView = Awaited<ReturnType<NonNullable<NativeGraphDemoApi["readSessions"]>>>;

export interface GraphProjectionReuse {
  entry?: { readonly validator: string; readonly envelope: GraphEnvelope; readonly revalidation?: string };
  sessions?: { readonly validator: string; readonly access: number; readonly view: SessionsView };
  sessionsReadSequence?: number;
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

async function responseBody(response: Response, reportInterruptedBody = false): Promise<unknown> {
  return response.json().catch((error: unknown) => {
    if (reportInterruptedBody && error instanceof TypeError) throw error;
    return null;
  });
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

function isRecentEndpoint(value: unknown): value is NativeGraphRecentEndpoint {
  return isRecord(value) && nonEmptyString(value.id) && nonEmptyString(value.label);
}

function isRecentConnections(value: unknown): value is NativeGraphRecentConnections {
  return isRecord(value) && isInspectionPin(value.scope)
    && Array.isArray(value.connections) && value.connections.length <= 8
    && value.connections.every(connection => isRecord(connection)
      && nonEmptyString(connection.id) && nonEmptyString(connection.predicate)
      && isRecentEndpoint(connection.source) && isRecentEndpoint(connection.target))
    && new Set(value.connections.map(connection => connection.id)).size === value.connections.length;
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
  options: {
    readonly fetcher?: FetchLike;
    readonly projectionReuse?: GraphProjectionReuse;
    readonly recoverInterruptedOverview?: boolean;
  } = {},
): ManagedNativeGraphApiClient {
  const fetcher = options.fetcher ?? (async (input, init) => {
    const result = await authenticatedApiFetch(String(input), init);
    return result.response;
  });
  let binding: ManagedBinding | null = null;
  let generation = 0;
  let graphReadSequence = 0;
  let installedGraphReadSequence = 0;
  let invalidated = false;
  let lastSnapshot: NativeGraph | null = null;
  const activeControllers = new Set<AbortController>();
  let display: ReturnType<typeof openDisplay>;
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
      // The display set can grow in place when an edit advances its snapshot.
      const nodeIds = display?.graph === graph ? display.nodes
        : (snapshot.nodeIds ??= new Set(graph.nodes.map(node => node.id)));
      if (!nonEmptyString(nodeId) || !nodeIds.has(nodeId)) {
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

  async function send(path: string, init: RequestInit, startedGeneration: number, reportInterruptedBody = false): Promise<{ response: Pick<Response, "ok" | "status">; body: unknown; headers?: Headers }> {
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
      if ((path === GRAPH_PATH && response.status === 202)
        || ((path === GRAPH_PATH || path === SESSIONS_PATH) && response.status === 204)) {
        // The admitted response checks the session again during consumption.
        await response.arrayBuffer();
      } else {
        body = await responseBody(response, reportInterruptedBody && response.ok);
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

  async function readRetainedGraph(
    init: Omit<RequestInit, "headers"> & { headers: Record<string, string> },
    startedGeneration: number, stillCurrent: () => boolean,
  ) {
    const controller = new AbortController();
    const signal = AbortSignal.any([
      controller.signal,
      AbortSignal.timeout(RETAINED_RECOVERY_TIMEOUT_MS),
      ...(init.signal ? [init.signal] : []),
    ]);
    // If the lost response was a newer revision, ask for its retained bytes
    // rather than the old proof. Preserve Content-Type casing for the transport.
    const headers: Record<string, string> = { ...init.headers, "X-Buddy-Graph-Projection": "1" };
    delete headers[REVALIDATION_HEADER];
    const probe = {
      ...init,
      headers,
      body: JSON.stringify({ managed_world_id: managedWorldId, compact: true, retained_only: true }),
      signal,
    };
    const canRecover = () => !signal.aborted && stillCurrent();
    activeControllers.add(controller);
    try {
      for (const delay of RETAINED_RECOVERY_DELAYS_MS) {
        if (!canRecover()) break;
        await new Promise<void>(resolve => {
          const finish = () => {
            clearTimeout(timer);
            signal.removeEventListener("abort", finish);
            resolve();
          };
          const timer = setTimeout(finish, delay);
          signal.addEventListener("abort", finish, { once: true });
        });
        if (!canRecover()) break;
        try {
          const reply = await send(GRAPH_PATH, probe, startedGeneration, true);
          if (!canRecover() || reply.response.status === 422) break;
          if (reply.response.status !== 202) {
            if (reply.response.ok) markGraphStartup("retained projection received");
            return reply;
          }
        } catch (error) {
          if (!(error instanceof TypeError)) break;
        }
      }
    } finally {
      activeControllers.delete(controller);
    }
    return undefined;
  }

  const transport: NativeGraphDemoTransport = async (path, init) => {
    const startedGeneration = generation;
    const method = (init.method ?? "GET").toUpperCase();
    if (path === "/api/prepare" && method === "POST") {
      const body = requestRecord(init);
      if (!body || !binding || (body.kind !== "create_object" && body.kind !== "connect" && body.kind !== "create_and_connect")
        || (!lastSnapshot && body.kind !== "create_object")
        || !nonEmptyString(body.operation_id) || !nonEmptyString(body.expected_revision_id)) {
        return invalidResponse("The managed World must be read before a write can be prepared.");
      }
      const input = body as unknown as NativePrepareRequest;
      const { response, body: value } = await send(PREPARE_PATH, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json", ...graphTimingHeaders },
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
        headers: { Accept: "application/json", "Content-Type": "application/json", ...graphTimingHeaders },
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
          ...(path === CONFIRM_PATH ? graphTimingHeaders : {}),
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
      const verified = parseVerifiedGraphChange(body, operation);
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
    async readCreateContext(signal) {
      const { response, body } = await send(CREATE_CONTEXT_PATH, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ managed_world_id: managedWorldId }),
        signal,
      }, generation);
      if (!response.ok) return throwManagedResponseError(response, body);
      if (!isRecord(body) || body.schema !== "dmb_native_graph_create_context_v1"
        || body.managed_world_id !== managedWorldId || !nonEmptyString(body.native_world_id)
        || !Number.isSafeInteger(body.binding_version) || (body.binding_version as number) < 1
        || !nonEmptyString(body.revision_id) || !isNativeGraphCapabilities(body.capabilities)) {
        throw invalidManagedGraph("Add could not verify the selected World.");
      }
      const receivedBinding = {
        managedWorldId,
        nativeWorldId: body.native_world_id,
        bindingVersion: body.binding_version as number,
      };
      if (binding && !sameBinding(binding, receivedBinding)) {
        throw invalidManagedGraph("The selected World’s native binding changed. Reload the World selection before continuing.");
      }
      binding = receivedBinding;
      return { world_id: body.native_world_id, revision_id: body.revision_id, capabilities: body.capabilities };
    },
    confirmChange: input => requestChange(CONFIRM_PATH, input, parseGraphConfirmation),
    readChange: (input, checkDraft = false) => requestChange(OPERATIONS_READ_PATH, input,
      (value, id) => parseGraphOperation(value, id, checkDraft), checkDraft),
    async readRecentConnections(signal) {
      const { response, body } = await send(RECENT_CONNECTIONS_PATH, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ managed_world_id: managedWorldId }),
        signal,
      }, generation);
      if (response.status === 204) return null;
      if (!response.ok) return throwManagedResponseError(response, body);
      if (!isRecentConnections(body) || body.scope.managed_world_id !== managedWorldId
        || (binding && !sameBinding(binding, {
          managedWorldId, nativeWorldId: body.scope.native_world_id, bindingVersion: body.scope.binding_version,
        }))) {
        throw invalidManagedGraph("The recent connections did not match the selected World.");
      }
      return body;
    },
    async findObjects(query, signal) {
      const { response, body } = await send(FIND_PATH, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ managed_world_id: managedWorldId, query }),
        signal,
      }, generation);
      if (!response.ok) return throwManagedResponseError(response, body);
      if (!isRecord(body) || !isInspectionPin(body.scope) || body.scope.managed_world_id !== managedWorldId
        || !Array.isArray(body.matches) || body.matches.length > 20
        || !body.matches.every((item): item is { node_id: string; label: string } => isRecord(item)
          && nonEmptyString(item.node_id) && nonEmptyString(item.label))
        || new Set(body.matches.map(item => item.node_id)).size !== body.matches.length) {
        throw invalidManagedGraph("The Graph matches could not be verified for this World.");
      }
      const pin = body.scope;
      const receivedBinding = {
        managedWorldId, nativeWorldId: pin.native_world_id, bindingVersion: pin.binding_version,
      };
      if (binding && !sameBinding(binding, receivedBinding)) {
        throw invalidManagedGraph("The selected World’s native binding changed. Reload the World selection before continuing.");
      }
      return body.matches.map(item => ({
        schema: "dmb_authored_graph_reference_v1",
        managed_world_id: pin.managed_world_id,
        native_world_id: pin.native_world_id,
        binding_version: pin.binding_version,
        graph_revision: pin.revision_id,
        node_id: item.node_id,
        label: item.label,
      }));
    },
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
    async readGraph(signal, requestOptions) {
      const currentRequested = !requestOptions?.exact;
      const startedGeneration = generation;
      const readSequence = ++graphReadSequence;
      const entry = currentRequested ? options.projectionReuse?.entry : undefined;
      const retained = entry?.envelope.managed_world_id === managedWorldId ? entry : undefined;
      const accessGeneration = currentRequested && options.recoverInterruptedOverview
        ? getNativeGraphAccessGeneration() : null;
      const init: Omit<RequestInit, "headers"> & { headers: Record<string, string> } = {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          ...graphTimingHeaders,
          "X-Buddy-Graph-Projection": retained?.validator ?? "1",
          "X-Buddy-Graph-Display": "1",
          ...(currentRequested ? { "X-Buddy-Graph-Current": "1" } : {}),
          ...(retained?.revalidation ? { [REVALIDATION_HEADER]: retained.revalidation } : {}),
        },
        body: JSON.stringify({ managed_world_id: managedWorldId, compact: true }),
        signal,
      };
      let reply: Awaited<ReturnType<typeof send>> | undefined;
      try {
        reply = await send(GRAPH_PATH, init, startedGeneration, accessGeneration !== null);
      } catch (error) {
        if (error instanceof TypeError && accessGeneration !== null) {
          const stillCurrent = () => !signal?.aborted && !invalidated && generation === startedGeneration
            && readSequence === graphReadSequence && accessGeneration === getNativeGraphAccessGeneration();
          const recovered = await readRetainedGraph(init, startedGeneration, stillCurrent);
          if (stillCurrent()) reply = recovered;
        }
        if (!reply) {
          throw new NativeGraphDemoApiError(
            error instanceof Error ? error.message : "The native graph service could not be reached.",
            "network_error",
            0,
          );
        }
      }
      const { response, body, headers } = reply;
      if (!response.ok) return throwManagedResponseError(response, body);

      const validator = headers?.get("X-Buddy-Graph-Projection");
      const current = currentRequested && (
        response.status === 204
          ? typeof retained?.envelope.graph.display_revision === "string"
          : isRecord(body) && body.schema === "dmb_native_graph_current_display_v1"
      );
      const compact = response.status !== 204 && (current
        || (isRecord(body) && body.schema === "dmb_native_graph_explorer_compact_v1"));
      const envelope = response.status === 204
        ? retained && validator === retained.validator ? retained.envelope : null
        : graphEnvelope(compact && isRecord(body) ? { ...body, schema: "dmb_native_graph_explorer_v1" } : body, managedWorldId);
      if (!envelope) throw invalidManagedGraph("The managed graph response did not match the selected World.");
      const receivedBinding = bindingFromEnvelope(envelope);
      if (binding && !sameBinding(binding, receivedBinding)) {
        throw invalidManagedGraph("The selected World’s native binding changed. Reload the World selection before continuing.");
      }
      // A delayed canvas response cannot replace the display refreshed after Save.
      if (readSequence < installedGraphReadSequence && lastSnapshot) return lastSnapshot;
      // Only the snapshot already accepted and frozen by this client can skip shape validation.
      const graph = response.status === 204 && envelope.graph === lastSnapshot ? lastSnapshot
        : compact ? readCompactNativeGraph(envelope.graph, current) : readNativeGraph(envelope.graph, current);
      if (!graph) throw invalidManagedGraph("The managed graph response did not match the selected World.");
      binding = receivedBinding;
      const snapshot = registerSnapshot(graph, startedGeneration, true);
      installedGraphReadSequence = readSequence;
      display = openDisplay(snapshot, headers?.get("X-Buddy-Graph-Display"), display);

      if (currentRequested && options.projectionReuse) {
        const proof = headers?.get(REVALIDATION_HEADER);
        options.projectionReuse.entry = validator && /^[a-f0-9]{64}$/.test(validator) ? {
          validator,
          envelope: snapshot === envelope.graph ? envelope : { ...envelope, graph: snapshot },
          ...(proof && /^[a-f0-9]{64}$/.test(proof) ? { revalidation: proof } : {}),
        } : undefined;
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
    async readSessions(signal, allowPreview=false) {
      const started = generation;
      const access=getNativeGraphAccessGeneration();
      const reuse = options.projectionReuse;
      const readSequence = (reuse?.sessionsReadSequence ?? 0) + 1;
      if (reuse) reuse.sessionsReadSequence = readSequence;
      const previous = reuse?.sessions;
      const matchesBinding = (scope: InspectionPin) => scope.managed_world_id === managedWorldId
        && (!binding || (scope.native_world_id === binding.nativeWorldId && scope.binding_version === binding.bindingVersion));
      const retained = previous?.access === access && matchesBinding(previous.view.scope) ? previous : undefined;
      const request=()=>send(SESSIONS_PATH,{
        method:"POST",
        headers:{Accept:"application/json","Content-Type":"application/json",
          ...(allowPreview?{"X-Buddy-Connections-Preview":"1"}:{}),
          ...(retained ? {[SESSIONS_VIEW_HEADER]: retained.validator} : {})},
        body:JSON.stringify({managed_world_id:managedWorldId}),signal,
      },started,true);
      // Only replay the passive request once, before parsing any catalogue.
      const retry=()=>{
        if(signal.aborted || generation!==started || invalidated || access!==getNativeGraphAccessGeneration())throw abortError();
        return request();
      };
      const {response,body,headers}=await request().then(
        result=>[502,504].includes(result.response.status)?retry():result,
        (error:unknown)=>{
          if(error instanceof TypeError)return retry();
          throw error;
        },
      );
      if(signal.aborted || generation!==started || invalidated || access!==getNativeGraphAccessGeneration())throw abortError();
      const validator = headers?.get(SESSIONS_VIEW_HEADER);
      const invalid=()=>invalidManagedGraph("Sessions do not match the current World.");
      if (response.status === 204) {
        if (!retained || validator !== retained.validator || !matchesBinding(retained.view.scope)) throw invalid();
        return retained.view;
      }
      if (reuse?.sessionsReadSequence === readSequence) delete reuse.sessions;
      if(!response.ok)await throwManagedResponseError(response,body);
      const preview=allowPreview && isRecord(body) && body.schema==="dmb_native_sessions_preview_v1";
      if(!isRecord(body)||(!preview && body.schema!=="dmb_native_sessions_v1")||!isInspectionPin(body.scope)
        ||!matchesBinding(body.scope)||!isRecord(body.labels)||Array.isArray(body.labels))throw invalid();
      const labels=new Map<string,string>();
      for(const [id,label] of Object.entries(body.labels)){
        if(!id.trim()||!nonEmptyString(label))throw invalid();
        labels.set(id,label);
      }
      const paths=validateSessionPaths(body,labels,preview);
      if(!paths)throw invalid();
      const view = {scope:body.scope,paths,labels,...(preview?{preview:true as const}:{})};
      if (!preview && validator && /^[a-f0-9]{32}$/.test(validator) && reuse?.sessionsReadSequence === readSequence) {
        freezeSnapshot(view);
        reuse.sessions = {validator, access, view};
      }
      return view;
    },
    async readPaths(graph, signal) {
      const pin = assertCurrentSnapshot(graph);
      const { managed_world_id, native_world_id, binding_version, revision_id } = pin;
      const started = generation;
      const request = () => send(BASE + "/paths", {
        method: "POST", headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ managed_world_id, native_world_id, binding_version, revision_id }), signal,
      }, started, true);
      const retry = () => {
        if (signal.aborted || graph !== lastSnapshot || generation !== started) throw abortError();
        assertCurrentSnapshot(graph);
        return request();
      };
      // Retry only an interrupted read or transient gateway failure. Never retry
      // an authority rejection, stale pin or malformed catalogue.
      const { response, body } = await request().then(
        result => [502,504].includes(result.response.status) ? retry() : result,
        (error:unknown) => {
          if (error instanceof TypeError) return retry();
          throw error;
        },
      );
      if (signal.aborted || graph !== lastSnapshot) throw abortError();
      assertCurrentSnapshot(graph);
      if (!response.ok) await throwManagedResponseError(response, body);
      const paths = isRecord(body) && body.schema === "dmb_native_graph_paths_v1"
        && isInspectionPin(body.scope) && sameInspectionPin(pin, body.scope) && validatePaths(body, graph);
      if (!paths) throw invalidManagedGraph("Connections do not match this graph. Refresh the graph and try again.");
      return paths;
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
    async inspectCurrentNode(nodeId, signal) {
      if (signal.aborted) throw abortError();
      const startedGeneration = generation;
      const { response, body } = await send(INSPECTION_READ_PATH, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({
          resolve: "current_record",
          scope: { managed_world_id: managedWorldId, scope_mode: "world", campaign_id: null },
          selection: { kind: "entity", entity_id: nodeId },
        }),
        signal,
      }, startedGeneration);
      if (signal.aborted) throw abortError();
      if (!response.ok) await throwManagedResponseError(response, body);
      if (!isRecord(body) || !isInspectionPin(body.scope) || body.scope.managed_world_id !== managedWorldId
        || (binding && (body.scope.native_world_id !== binding.nativeWorldId
          || body.scope.binding_version !== binding.bindingVersion))
        || !isRecord(body.entity) || body.entity.found !== true || !isRecord(body.entity.identity)
        || body.entity.identity.space_id !== body.scope.native_world_id
        || body.entity.identity.revision_id !== body.scope.revision_id
        || body.entity.identity.entity_id !== nodeId
        || !isNativeGraphEntityForPin(body, body.scope) || body.entity.completeness.status !== "complete") {
        throw invalidManagedGraph("The object response did not match the saved link in the selected World.");
      }
      return body;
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
