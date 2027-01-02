import type { AuthoredGraphReferenceV1 } from "../api/types";
import type { InspectionPin, NativeGraphChronology, NativeGraphEntity } from "../api/nativeGraphInspection";

export type NativeObjectKind = "person" | "location" | "event";

export interface NativeGraphNode {
  readonly id: string;
  readonly name: string;
  readonly kind: string;
  readonly name_sort_key?: string;
  readonly presentation?: {
    readonly recorded_names: readonly string[];
    readonly classification_terms: readonly string[];
  };
}

export interface NativeGraphEdge {
  readonly id: string;
  readonly source_id: string;
  readonly target_id: string;
  readonly predicate: string;
}

export interface NativeGraphCapabilities {
  readonly create: boolean;
  readonly connect: boolean;
  readonly rename: boolean;
  readonly delete: boolean;
  /** The exact typed object kinds this demo profile currently accepts. */
  readonly object_kinds: readonly NativeObjectKind[];
  /** Descriptor-approved labels usable by the managed connector. Absent in legacy demo APIs. */
  readonly allowed_predicates?: readonly string[];
  /** True only when the active native descriptor accepts custom predicate labels. */
  readonly allows_custom_predicates?: boolean;
}

/** How much of the server-owned native catalogue was examined for this read. */
export interface NativeGraphCompleteness {
  readonly status: "complete" | "partial";
  readonly listed_entities: number;
  readonly omitted_entities: number;
  readonly unexamined_entities: number;
  readonly listed_assertions: number;
  readonly omitted_assertions: number;
  readonly unexamined_assertions: number;
  readonly reasons: readonly string[];
}

export interface NativeGraph {
  readonly world_id: string;
  readonly revision_id: string;
  /** Canonical payload identity is available on exact reads. */
  readonly graph_sha256: string | null;
  /** Verified current display identity. Optimistic edits have neither identity. */
  readonly display_revision?: string;
  readonly name_order_version?: string;
  readonly nodes: readonly NativeGraphNode[];
  readonly edges: readonly NativeGraphEdge[];
  readonly storage: "postgres" | "memory";
  readonly limitations: readonly string[];
  readonly capabilities: NativeGraphCapabilities;
  /** Optional for the original standalone and guest APIs. Managed reads report it. */
  readonly completeness?: NativeGraphCompleteness;
}

export interface CreateObjectRequest {
  readonly operation_id: string;
  readonly expected_revision_id: string;
  readonly kind: "create_object";
  readonly name: string;
  readonly object_kind: NativeObjectKind;
}

export interface ConnectRequest {
  readonly operation_id: string;
  readonly expected_revision_id: string;
  readonly kind: "connect";
  readonly source_id: string;
  readonly target_id: string;
  readonly predicate: string;
}

export interface CreateAndConnectRequest extends Omit<CreateObjectRequest, "kind" | "object_kind"> {
  readonly kind: "create_and_connect";
  readonly object_kind: "person" | "location";
  readonly existing_id: string;
  readonly new_object_end: "source" | "target";
  readonly predicate: string;
}

export type NativePrepareRequest = CreateObjectRequest | ConnectRequest | CreateAndConnectRequest;

export interface PreparedOperation {
  readonly status: "prepared";
  readonly operation_id: string;
  readonly parent_revision_id: string;
  readonly review: { readonly summary: string };
}

export interface AlreadyExistsResult {
  readonly status: "already_exists";
  readonly message: string;
  readonly graph: NativeGraph;
}

export type PrepareResult = PreparedOperation | AlreadyExistsResult;

export interface CommittedResult {
  readonly status: "committed";
  readonly graph: NativeGraph;
  /** Exact durable ID from the verified native receipt, only present for committed creates. */
  readonly created_node_id?: string;
}

export type ConfirmResult = CommittedResult
  | { readonly status: "unknown"; readonly message: string; readonly operation_id?: string }
  | { readonly status: "rejected"; readonly code: string; readonly error: string; readonly operation_id?: string };

export type OperationLookupResult =
  | { readonly status: "prepared"; readonly operation_id: string; readonly parent_revision_id?: string; readonly review?: { readonly summary: string } }
  | { readonly status: "committed"; readonly operation_id: string; readonly graph?: NativeGraph; readonly created_node_id?: string }
  | { readonly status: "not_found"; readonly operation_id: string }
  | { readonly status: "rejected"; readonly operation_id: string; readonly code: string; readonly error: string }
  | { readonly status: "unknown"; readonly operation_id: string; readonly recovery_action?: "retry_prepare" | "retry_confirm" };

type FetchLike = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;
type CapabilityReader = () => string;
/**
 * Transport injection keeps the native DTO validation shared while allowing
 * Buddy to establish its own browser-scoped session and CSRF header.
 */
export type NativeGraphDecodedResponse = { status: number; ok: boolean; body: unknown };
export type NativeGraphDemoTransport = (path: string, init: RequestInit) => Promise<Response | NativeGraphDecodedResponse>;

export interface UnresolvedGraphMention {
  readonly document_id: string;
  readonly title: string;
  readonly label: string;
}

export type VerifiedGraphChange = {
  readonly status: "verified_change";
  readonly display?: { readonly base: NativeGraph; readonly next: NativeGraph };
  readonly operation_id: string;
  /** Guest receipt scope, checked against the Graph owned by the current view. */
  readonly world_id?: string;
  readonly guest_display_patch?: unknown;
  /** Null confirms the save without permitting display of its results. */
  readonly change: null | ({
    readonly expected_revision_id: string;
    readonly committed_revision_id: string;
    readonly verified_revision_id: string;
  } & (
    | { readonly kind: "create_object"; readonly created_node_id: string }
    | { readonly kind: "connect"; readonly assertion_id: string }
    | { readonly kind: "create_and_connect"; readonly created_node_id: string; readonly assertion_id: string }
  ));
};

export type NativeGraphCreateContext = Pick<NativeGraph, "world_id" | "revision_id" | "capabilities">;

export interface NativeGraphRecentEndpoint {
  readonly id: string;
  readonly label: string;
}

export interface NativeGraphRecentConnections {
  readonly scope: InspectionPin;
  readonly connections: readonly {
    readonly id: string;
    readonly predicate: string;
    readonly source: NativeGraphRecentEndpoint;
    readonly target: NativeGraphRecentEndpoint;
  }[];
}

export interface NativeGraphDemoApi {
  readCreateContext?(signal?: AbortSignal): Promise<NativeGraphCreateContext>;
  confirmChange?(operation: NativePrepareRequest): Promise<VerifiedGraphChange | ConfirmResult>;
  readChange?(operation: NativePrepareRequest, checkDraft?: boolean): Promise<VerifiedGraphChange | OperationLookupResult>;
  readInitialGraph?(): Promise<NativeGraph>;
  readGraph(signal?: AbortSignal, options?: { readonly exact?: boolean }): Promise<NativeGraph>;
  readSessions?(signal:AbortSignal,allowPreview?:boolean):Promise<{scope:InspectionPin;paths:import("./graphPaths").Paths;labels:ReadonlyMap<string,string>;preview?:true}>;
  readPaths?(graph: NativeGraph, signal: AbortSignal): Promise<import("./graphPaths").Paths>;
  readRecentConnections?(signal: AbortSignal): Promise<NativeGraphRecentConnections | null>;
  findObjects?(query: string, signal: AbortSignal): Promise<readonly AuthoredGraphReferenceV1[]>;
  searchMentions?(query: string, signal: AbortSignal): Promise<readonly UnresolvedGraphMention[]>;
  inspectCurrentNode?(nodeId: string, signal: AbortSignal): Promise<NativeGraphEntity>;
  /** Read native records from this exact returned graph snapshot, when supported. */
  readChronology?(graph: NativeGraph, signal: AbortSignal): Promise<NativeGraphChronology>;
  inspectNode?(graph: NativeGraph, nodeId: string, signal?: AbortSignal): Promise<NativeGraphEntity>;
  prepare(input: NativePrepareRequest): Promise<PrepareResult>;
  confirm(operationId: string): Promise<ConfirmResult>;
  readOperation(operationId: string): Promise<OperationLookupResult>;
}

export class NativeGraphDemoApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(message: string, code: string, status: number) {
    super(message);
    this.name = "NativeGraphDemoApiError";
    this.code = code;
    this.status = status;
  }
}

export function isGraphAccessDenied(error: unknown): boolean {
  return error instanceof NativeGraphDemoApiError && (error.status === 401 || error.status === 403);
}

const NATIVE_OBJECT_KINDS: readonly NativeObjectKind[] = ["person", "location", "event"];

function record(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function nonEmptyString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

export function parseVerifiedGraphChange(value: Record<string, unknown>, operation: NativePrepareRequest): VerifiedGraphChange | null {
  if (value.status !== "committed" || value.operation_id !== operation.operation_id || value.graph !== undefined) return null;
  const { change } = value;
  const status = "verified_change" as const;
  const operation_id = operation.operation_id;
  if (change === null) return { status, operation_id, change };
  if (!record(change) || change.kind !== operation.kind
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

function isPresentation(value: unknown): boolean {
  return record(value) && Array.isArray(value.recorded_names)
    && value.recorded_names.every((name) => typeof name === "string")
    && Array.isArray(value.classification_terms)
    && value.classification_terms.every((term) => typeof term === "string");
}

function isNativeGraphNode(value: unknown): value is NativeGraphNode {
  return record(value) && typeof value.id === "string" && Boolean(value.id)
    && typeof value.name === "string" && typeof value.kind === "string"
    && (value.name_sort_key === undefined || typeof value.name_sort_key === "string")
    && (value.presentation === undefined || isPresentation(value.presentation));
}

function isNativeGraphEdge(value: unknown): value is NativeGraphEdge {
  return record(value) && typeof value.id === "string" && Boolean(value.id)
    && typeof value.source_id === "string" && typeof value.target_id === "string"
    && typeof value.predicate === "string";
}

export function isNativeGraphCapabilities(capabilities: unknown): capabilities is NativeGraphCapabilities {
  if (!record(capabilities) || typeof capabilities.create !== "boolean" || typeof capabilities.connect !== "boolean"
    || typeof capabilities.rename !== "boolean" || typeof capabilities.delete !== "boolean"
    || !Array.isArray(capabilities.object_kinds)
    || !capabilities.object_kinds.every((kind) => NATIVE_OBJECT_KINDS.includes(kind as NativeObjectKind))) return false;
  if ((capabilities.allowed_predicates === undefined) !== (capabilities.allows_custom_predicates === undefined)) return false;
  if (capabilities.allowed_predicates !== undefined && (!Array.isArray(capabilities.allowed_predicates)
    || !capabilities.allowed_predicates.every((predicate) => typeof predicate === "string" && Boolean(predicate.trim()))
    || new Set(capabilities.allowed_predicates).size !== capabilities.allowed_predicates.length
    || typeof capabilities.allows_custom_predicates !== "boolean")) return false;
  return true;
}

function isNativeGraphMetadata(
  value: Record<string, unknown>,
  current = false,
): value is Omit<NativeGraph, "nodes" | "edges"> & Record<string, unknown> {
  if (typeof value.world_id !== "string" || !value.world_id
    || typeof value.revision_id !== "string" || !value.revision_id
    || (current
      ? value.graph_sha256 !== null || value.display_revision !== value.revision_id
      : typeof value.graph_sha256 !== "string" || value.display_revision !== undefined)
    || value.storage !== "postgres"
    || !Array.isArray(value.limitations) || !value.limitations.every((item) => typeof item === "string")
    || !isNativeGraphCapabilities(value.capabilities)
    || (value.name_order_version !== undefined && !nonEmptyString(value.name_order_version))) return false;
  if (value.completeness !== undefined) {
    if (!record(value.completeness)) return false;
    const completeness = value.completeness;
    if ((completeness.status !== "complete" && completeness.status !== "partial")
      || !Number.isSafeInteger(completeness.listed_entities) || (completeness.listed_entities as number) < 0
      || !Number.isSafeInteger(completeness.omitted_entities) || (completeness.omitted_entities as number) < 0
      || !Number.isSafeInteger(completeness.unexamined_entities) || (completeness.unexamined_entities as number) < 0
      || !Number.isSafeInteger(completeness.listed_assertions) || (completeness.listed_assertions as number) < 0
      || !Number.isSafeInteger(completeness.omitted_assertions) || (completeness.omitted_assertions as number) < 0
      || !Number.isSafeInteger(completeness.unexamined_assertions) || (completeness.unexamined_assertions as number) < 0
      || !Array.isArray(completeness.reasons) || !completeness.reasons.every((reason) => typeof reason === "string")) return false;
    if (completeness.status === "complete" && (
      completeness.omitted_entities !== 0 || completeness.unexamined_entities !== 0
      || completeness.omitted_assertions !== 0 || completeness.unexamined_assertions !== 0
    )) return false;
  }
  return true;
}

function isNativeGraph(value: unknown, current = false): value is NativeGraph {
  return record(value) && isNativeGraphMetadata(value, current)
    && Array.isArray(value.nodes) && value.nodes.every(isNativeGraphNode)
    && Array.isArray(value.edges) && value.edges.every(isNativeGraphEdge);
}

function invalidResponse(): NativeGraphDemoApiError {
  return new NativeGraphDemoApiError("The native graph service returned an incomplete or unsupported response.", "invalid_response", 200);
}

export function readNativeGraph(value: unknown, current = false): NativeGraph {
  if (!isNativeGraph(value, current)) throw invalidResponse();
  return value;
}

export function readCompactNativeGraph(value: unknown, current = false): NativeGraph | null {
  if (!record(value) || !Array.isArray(value.nodes) || !Array.isArray(value.edges)) return null;
  const nodes: NativeGraphNode[] = [];
  for (const row of value.nodes) {
    if (!Array.isArray(row) || row.length !== 5) return null;
    const [id, name, kind, names, terms] = row;
    if (typeof id !== "string" || typeof name !== "string" || typeof kind !== "string"
      || (names !== null && !Array.isArray(names)) || !Array.isArray(terms)) return null;
    const node = { id, name, kind, presentation: {
      recorded_names: names === null ? [name] : names, classification_terms: terms,
    } };
    if (!isNativeGraphNode(node)) throw invalidResponse();
    nodes.push(node);
  }
  const edges: NativeGraphEdge[] = [];
  for (const row of value.edges) {
    if (!Array.isArray(row) || row.length !== 4) return null;
    const [id, source, target, predicate] = row;
    if (!Number.isSafeInteger(source) || !Number.isSafeInteger(target)) return null;
    const sourceNode = nodes[source];
    const targetNode = nodes[target];
    if (!sourceNode || !targetNode) return null;
    const edge = { id, source_id: sourceNode.id, target_id: targetNode.id, predicate };
    if (!isNativeGraphEdge(edge)) throw invalidResponse();
    edges.push(edge);
  }
  if (!isNativeGraphMetadata(value, current)) throw invalidResponse();
  return { ...value, nodes, edges };
}

function readCapabilityFromDocument(): string {
  if (typeof document === "undefined") return "";
  return document.querySelector<HTMLMetaElement>('meta[name="native-demo-capability"]')?.content.trim() ?? "";
}

function errorFromBody(body: unknown, status: number): NativeGraphDemoApiError {
  const candidate = body && typeof body === "object" ? body as Record<string, unknown> : {};
  const message = typeof candidate.error === "string" && candidate.error.trim()
    ? candidate.error
    : `The native graph service returned HTTP ${status}.`;
  const code = typeof candidate.code === "string" && candidate.code.trim() ? candidate.code : "http_error";
  return new NativeGraphDemoApiError(message, code, status);
}

export function parseGraphConfirmation(value: unknown, operationId: string): ConfirmResult {
  if (!record(value)) throw invalidResponse();
  if (value.operation_id !== undefined && value.operation_id !== operationId) throw invalidResponse();
  if (value.status === "committed" && isNativeGraph(value.graph)) {
    if (value.created_node_id !== undefined && (typeof value.created_node_id !== "string" || !value.created_node_id
      || !value.graph.nodes.some((node) => node.id === value.created_node_id))) throw invalidResponse();
    return value as unknown as CommittedResult;
  }
  if (value.status === "unknown" && typeof value.message === "string") return value as unknown as ConfirmResult;
  if (value.status === "rejected" && typeof value.code === "string" && typeof value.error === "string") return value as unknown as ConfirmResult;
  throw invalidResponse();
}

export function parseGraphOperation(value: unknown, operationId: string, checkDraft = false): OperationLookupResult {
  if (!record(value) || value.operation_id !== operationId) throw invalidResponse();
  if (value.status === "prepared" && (value.review === undefined || record(value.review) && typeof value.review.summary === "string")) {
    return value as unknown as OperationLookupResult;
  }
  if (value.status === "committed" && (value.graph === undefined || isNativeGraph(value.graph))) {
    if (value.created_node_id !== undefined && (typeof value.created_node_id !== "string" || !value.created_node_id
      || value.graph !== undefined && !value.graph.nodes.some((node) => node.id === value.created_node_id))) throw invalidResponse();
    return value as unknown as OperationLookupResult;
  }
  if (value.status === "not_found") return value as unknown as OperationLookupResult;
  if (value.status === "unknown" && (value.recovery_action === undefined || value.recovery_action === "retry_prepare"
    || checkDraft && value.recovery_action === "retry_confirm")) {
    return value as unknown as OperationLookupResult;
  }
  if (value.status === "rejected" && typeof value.code === "string" && typeof value.error === "string") return value as unknown as OperationLookupResult;
  throw invalidResponse();
}

export function createNativeGraphDemoApi(options: {
  readonly fetcher?: FetchLike;
  readonly readCapability?: CapabilityReader;
  readonly transport?: NativeGraphDemoTransport;
  readonly guestReceipts?: boolean;
} = {}): NativeGraphDemoApi {
  const fetcher = options.fetcher ?? ((input, init) => globalThis.fetch(input, init));
  const readCapability = options.readCapability ?? readCapabilityFromDocument;
  const transport = options.transport;

  async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers);
    headers.set("Accept", "application/json");
    if (init.body !== undefined) headers.set("Content-Type", "application/json");

    if (!transport) {
      const capability = readCapability();
      if (!capability) {
        throw new NativeGraphDemoApiError(
          "The native demo capability is missing from this page. Open the demo from its local DungeonMind service.",
          "missing_capability",
          0,
        );
      }
      headers.set("X-Demo-Capability", capability);
    }

    let response: Response | NativeGraphDecodedResponse;
    try {
      const requestInit: RequestInit = {
        ...init,
        headers,
        cache: "no-store",
        credentials: "same-origin",
      };
      response = transport
        ? await transport(path, requestInit)
        : await fetcher(path, requestInit);
    } catch (error) {
      throw new NativeGraphDemoApiError(
        error instanceof Error ? error.message : "The native graph service could not be reached.",
        "network_error",
        0,
      );
    }

    const body: unknown = "json" in response ? await response.json().catch(() => null) : response.body;
    if (!response.ok) throw errorFromBody(body, response.status);
    if (body === null) throw new NativeGraphDemoApiError("The native graph service returned an unreadable response.", "invalid_response", response.status);
    return body as T;
  }

  async function requestGuestChange<T>(
    path: string, operation: NativePrepareRequest,
    parse: (value: unknown, operationId: string) => T,
  ): Promise<VerifiedGraphChange | T> {
    const value = await request<unknown>(path, {
      method: "POST", headers: { "X-Buddy-Graph-Response": "change-v1", "X-Buddy-Graph-Display": "name-keys-v1" },
      body: JSON.stringify({ operation_id: operation.operation_id, draft: operation }),
    });
    if (record(value) && value.schema === "dmb_guest_graph_change_v1") {
      const receipt = parseVerifiedGraphChange(value, operation);
      if (!nonEmptyString(value.world_id) || !receipt?.change
        || receipt.change.verified_revision_id !== receipt.change.committed_revision_id) throw invalidResponse();
      return value.display_patch === undefined ? { ...receipt, world_id: value.world_id }
        : { ...receipt, world_id: value.world_id, guest_display_patch: value.display_patch };
    }
    return parse(value, operation.operation_id);
  }

  return {
    ...(options.guestReceipts ? {
      confirmChange: (operation: NativePrepareRequest) => requestGuestChange("/api/confirm", operation, parseGraphConfirmation),
      readChange: (operation: NativePrepareRequest) => requestGuestChange(
        "/api/operations/read", operation, parseGraphOperation,
      ),
    } : {}),
    async readGraph(signal) {
      const headers = options.guestReceipts ? { "X-Buddy-Graph-Display": "name-keys-v1" } : undefined;
      return readNativeGraph(await request<unknown>("/api/graph", { signal, headers }));
    },
    async prepare(input) {
      const value = await request<unknown>("/api/prepare", { method: "POST", body: JSON.stringify(input) });
      if (!record(value)) throw invalidResponse();
      if (value.status === "prepared" && value.operation_id === input.operation_id
        && typeof value.parent_revision_id === "string" && record(value.review) && typeof value.review.summary === "string") {
        return value as unknown as PreparedOperation;
      }
      if (value.status === "already_exists" && typeof value.message === "string" && isNativeGraph(value.graph)) {
        return value as unknown as AlreadyExistsResult;
      }
      throw invalidResponse();
    },
    async confirm(operationId) {
      const value = await request<unknown>("/api/confirm", {
        method: "POST",
        body: JSON.stringify({ operation_id: operationId }),
      });
      return parseGraphConfirmation(value, operationId);
    },
    async readOperation(operationId) {
      const value = await request<unknown>(`/api/operations/${encodeURIComponent(operationId)}`);
      return parseGraphOperation(value, operationId);
    },
  };
}
