export interface RetrievalNeighborhood {
  revision_id: string
  nodes: {node_id: string; label: string; kind: string}[]
  links: {relationship_id: string; source_node_id: string; target_node_id: string}[]
}

export function isRetrievalNeighborhood(value: unknown): value is RetrievalNeighborhood {
  if (!value || typeof value !== 'object') return false
  const sample = value as Partial<RetrievalNeighborhood>
  const bounded = (item: unknown, limit: number) =>
    typeof item === 'string' && item.length > 0 && item.length <= limit
  if (!bounded(sample.revision_id, 256) || !Array.isArray(sample.nodes) || sample.nodes.length > 24
    || !Array.isArray(sample.links) || !sample.links.length || sample.links.length > 32) return false
  const ids = new Set<string>()
  for (const node of sample.nodes) {
    if (!node || !bounded(node.node_id, 256) || !bounded(node.label, 128) || !bounded(node.kind, 64)
      || ids.has(node.node_id)) return false
    ids.add(node.node_id)
  }
  const links = new Set<string>()
  for (const link of sample.links) {
    if (!link || !bounded(link.relationship_id, 256) || links.has(link.relationship_id)
      || link.source_node_id === link.target_node_id
      || !ids.has(link.source_node_id) || !ids.has(link.target_node_id)) return false
    links.add(link.relationship_id)
  }
  return true
}
