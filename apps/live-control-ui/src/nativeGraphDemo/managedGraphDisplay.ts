import type {
  NativeGraph, NativeGraphEdge, NativeGraphNode, NativePrepareRequest, VerifiedGraphChange,
} from "./nativeGraphDemoApi";

function record(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}

function token(value: unknown): value is string {
  return typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
}

// A client owns just one advancing display. Keep the lookup sets private
// so adding a node never changes an earlier immutable inspection snapshot.
export function openDisplay(graph: NativeGraph, key: unknown) {
  const coverage = graph.completeness;
  if (!token(key) || !coverage || coverage.listed_entities !== graph.nodes.length
    || coverage.unexamined_entities || coverage.omitted_entities || coverage.unexamined_assertions
    || coverage.reasons.includes("core_listing_incomplete")) return undefined;
  const nodes = new Set(graph.nodes.map(node => node.id));
  const edges = new Set(graph.edges.map(edge => edge.id));
  if (nodes.size !== graph.nodes.length || edges.size !== graph.edges.length) return undefined;
  return { graph, key, nodes, edges };
}

export function advanceDisplay(
  base: NonNullable<ReturnType<typeof openDisplay>>, operation: NativePrepareRequest,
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
    ...graph, revision_id: change.committed_revision_id, graph_sha256: null,
    nodes: node ? [...graph.nodes, node] : graph.nodes,
    edges: edge ? [...graph.edges, edge] : graph.edges,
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
