import type {
  NativeGraph, NativeGraphEdge, NativeGraphNode, NativePrepareRequest, VerifiedGraphChange,
} from "./nativeGraphDemoApi";

function record(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}

function token(value: unknown): value is string {
  return typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
}

// Match the server's (name.casefold(), id) and edge ID order. Fold one
// scalar at a time to avoid context-sensitive lowercasing (final sigma).
function folded(name: string): string {
  return Array.from(name, char => {
    if (char === "ı") return char;
    if (char === "ẞ") return "ss";
    if (/\p{Script=Cherokee}/u.test(char)) return char.toUpperCase();
    return char.toUpperCase().toLowerCase();
  }).join("");
}

function compareText(left: string, right: string): number {
  // Python compares Unicode code points, while JS compares UTF-16 units.
  const a = Array.from(left), b = Array.from(right);
  for (let i = 0; i < Math.min(a.length, b.length); i++) {
    const difference = a[i].codePointAt(0)! - b[i].codePointAt(0)!;
    if (difference) return difference;
  }
  return a.length - b.length;
}

function insert<T>(rows: readonly T[], item: T, compare: (existing: T) => number): readonly T[] {
  let low = 0, high = rows.length;
  while (low < high) {
    const mid = (low + high) >>> 1;
    if (compare(rows[mid]) < 0) low = mid + 1;
    else high = mid;
  }
  const result = rows.slice();
  result.splice(low, 0, item);
  return result;
}

function insertNode(nodes: readonly NativeGraphNode[], node: NativeGraphNode) {
  const name = folded(node.name);
  return insert(nodes, node, other => compareText(folded(other.name), name) || compareText(other.id, node.id));
}

function guestNodePosition(
  nodes: readonly NativeGraphNode[], key: string, id: string,
): number | undefined {
  let low = 0, high = nodes.length;
  while (low < high) {
    const mid = (low + high) >>> 1;
    const other = nodes[mid];
    if (other.name_sort_key === undefined) return undefined;
    const order = compareText(other.name_sort_key, key) || compareText(other.id, id);
    if (order < 0) low = mid + 1;
    else high = mid;
  }
  return low;
}

export function isOptimisticGraph(graph: NativeGraph | null): boolean {
  return graph?.graph_sha256 === null && graph.display_revision === undefined;
}

function appendDisplay(graph: NativeGraph, revisionId: string, node?: NativeGraphNode, edge?: NativeGraphEdge): NativeGraph {
  return {
    ...graph, revision_id: revisionId, graph_sha256: null, display_revision: undefined,
    nodes: node ? insertNode(graph.nodes, node) : graph.nodes,
    edges: edge ? insert(graph.edges, edge, other => compareText(other.id, edge.id)) : graph.edges,
  };
}

export function advanceGuestDisplay(graph: NativeGraph, operation: NativePrepareRequest, receipt: VerifiedGraphChange) {
  const { change, guest_display_patch: patch } = receipt;
  if (!change || receipt.world_id !== graph.world_id || change.kind !== operation.kind
    || change.expected_revision_id !== graph.revision_id || change.committed_revision_id !== change.verified_revision_id
    || !record(patch)) return undefined;
  if (change.kind === "create_object" && operation.kind === "create_object") {
    const { node, node_position } = patch;
    const name = operation.name.trim();
    if (!record(node) || node.id !== change.created_node_id || node.name !== name
      || node.kind !== operation.object_kind) return undefined;
    const created = { id: change.created_node_id, name, kind: operation.object_kind };
    const key = node.name_sort_key;
    const keyed = Object.keys(patch).length === 2 && typeof key === "string"
      && typeof patch.name_order_version === "string" && patch.name_order_version === graph.name_order_version;
    if (graph.nodes.some(existing => existing.id === node.id
      || (keyed && existing.name_sort_key === undefined))) return undefined;
    let position: number | undefined;
    if (keyed) {
      position = guestNodePosition(graph.nodes, key, created.id);
    } else if (graph.name_order_version === undefined && Object.keys(patch).length === 2 && typeof node_position === "number"
      && Number.isSafeInteger(node_position)) {
      position = node_position;
    }
    if (position === undefined || position < 0 || position > graph.nodes.length) return undefined;
    const inserted = keyed ? { ...created, name_sort_key: key } : created;
    return { ...graph, revision_id: change.committed_revision_id, graph_sha256: null,
      nodes: [...graph.nodes.slice(0, position), inserted, ...graph.nodes.slice(position)] };
  }
  if (change.kind === "connect" && operation.kind === "connect" && Object.keys(patch).length === 1) {
    const edge = patch.edge;
    const { source_id, target_id } = operation;
    const predicate = operation.predicate.trim();
    if (!record(edge) || edge.id !== change.assertion_id || edge.source_id !== source_id
      || edge.target_id !== target_id || edge.predicate !== predicate
      || source_id === target_id || graph.edges.some(existing => existing.id === edge.id)
      || !graph.nodes.some(node => node.id === source_id) || !graph.nodes.some(node => node.id === target_id)) return undefined;
    return appendDisplay(graph, change.committed_revision_id, undefined, {
      id: change.assertion_id, source_id, target_id, predicate,
    });
  }
  return undefined;
}

// A client owns just one advancing display. Keep the lookup sets private
// so adding a node never changes an earlier immutable inspection snapshot.
type GraphDisplay = {
  graph: NativeGraph;
  key: string;
  nodes: Set<string>;
  edges: Set<string>;
};

export function openDisplay(graph: NativeGraph, key: unknown, previous?: GraphDisplay): GraphDisplay | undefined {
  if (!token(key)) return undefined;
  if (previous?.graph === graph) return previous.key === key ? previous : { ...previous, key };
  const coverage = graph.completeness;
  if (!coverage || coverage.listed_entities !== graph.nodes.length
    || coverage.unexamined_entities || coverage.omitted_entities || coverage.unexamined_assertions
    || coverage.reasons.includes("core_listing_incomplete")) return undefined;
  const nodes = new Set(graph.nodes.map(node => node.id));
  const edges = new Set(graph.edges.map(edge => edge.id));
  if (nodes.size !== graph.nodes.length || edges.size !== graph.edges.length) return undefined;
  return { graph, key, nodes, edges };
}

export function advanceDisplay(
  base: GraphDisplay, operation: NativePrepareRequest,
  receipt: VerifiedGraphChange, update: unknown,
) {
  const { graph, nodes, edges } = base;
  const { change } = receipt;
  if (!change || change.kind !== operation.kind || !graph.completeness
    || graph.revision_id !== change.expected_revision_id
    || change.committed_revision_id !== change.verified_revision_id
    || !record(update) || !token(update.token) || update.token === base.key) return undefined;
  let node: NativeGraphNode | undefined;
  let edge: NativeGraphEdge | undefined;
  if (operation.kind === "connect") {
    if (update.node !== null) return undefined;
  } else {
    const item = update.node;
    if (!("created_node_id" in change) || !record(item)
      || item.id !== change.created_node_id || nodes.has(item.id)
      || item.name !== operation.name.trim() || item.kind !== operation.object_kind
      || !record(item.presentation)) return undefined;
    const { recorded_names: names, classification_terms: terms } = item.presentation;
    const term = item.kind === "person" ? "dnd5e:npc" : item.kind === "location" ? "dnd5e:location" : null;
    if (!term || !Array.isArray(names) || names.length !== 1 || names[0] !== item.name
      || !Array.isArray(terms) || terms.length !== 1 || terms[0] !== term) return undefined;
    node = { id: item.id, name: item.name, kind: operation.object_kind,
      presentation: { recorded_names: [item.name], classification_terms: [term] } };
  }
  if (operation.kind === "create_object") {
    if (update.edge !== null) return undefined;
  } else {
    const item = update.edge;
    const source = operation.kind === "connect" ? operation.source_id
      : operation.new_object_end === "source" ? node?.id : operation.existing_id;
    const target = operation.kind === "connect" ? operation.target_id
      : operation.new_object_end === "target" ? node?.id : operation.existing_id;
    if (!("assertion_id" in change) || !record(item) || !source || !target || source === target
      || item.id !== change.assertion_id || edges.has(item.id) || item.predicate !== operation.predicate.trim()
      || item.source_id !== source || item.target_id !== target
      || (node?.id !== source && !nodes.has(source)) || (node?.id !== target && !nodes.has(target))) return undefined;
    edge = { id: item.id, source_id: source, target_id: target, predicate: item.predicate };
  }
  const next: NativeGraph = {
    ...appendDisplay(graph, change.committed_revision_id, node, edge),
    completeness: {
      ...graph.completeness,
      listed_entities: graph.nodes.length + (node ? 1 : 0),
      listed_assertions: graph.completeness.listed_assertions + (node ? 2 : 0) + (edge ? 1 : 0),
    },
  };
  if (node) nodes.add(node.id);
  if (edge) edges.add(edge.id);
  return { graph: next, key: update.token, nodes, edges };
}
