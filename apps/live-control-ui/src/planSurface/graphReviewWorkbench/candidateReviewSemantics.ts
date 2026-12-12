import type {ExactRunReviewAssertion} from '../../api/types';

const text = (value: unknown): value is string => typeof value === 'string' && !!value.trim();
/** Exact IDs only: candidate wording and summaries are never an authority join. */
export function relationshipEndpoints(a: ExactRunReviewAssertion): [string, string] | null {
  return a.kind === 'relationship' && text(a.relationshipType)
    && text(a.fromCandidateNodeId) && text(a.toCandidateNodeId)
    ? [a.fromCandidateNodeId, a.toCandidateNodeId] : null;
}

export type ReviewSemantics = ReturnType<typeof indexReviewSemantics>;

/** Scope lookups to one assertion snapshot. Display names never authorize a join. */
export function indexReviewSemantics(assertions: ExactRunReviewAssertion[]) {
  const counts = new Map<string, number>();
  const objects = new Map<string, ExactRunReviewAssertion | null>();
  const names = new Map<string | null | undefined, Map<string, ExactRunReviewAssertion>>();
  const ambiguous = new Set<ExactRunReviewAssertion>();
  const normalized = (a: ExactRunReviewAssertion) => a.label.trim().toLocaleLowerCase();

  for (const row of assertions) {
    const id = row.assertionId;
    counts.set(id, (counts.get(id) ?? 0) + 1);
    if (row.kind !== 'object') continue;
    // A repeated object ID has no unique display endpoint.
    objects.set(id, objects.has(id) ? null : row);
    const labels = names.get(row.nodeType) ?? new Map<string, ExactRunReviewAssertion>();
    const label = normalized(row);
    const previous = labels.get(label);
    if (previous) {
      ambiguous.add(previous);
      ambiguous.add(row);
    }
    labels.set(label, row);
    names.set(row.nodeType, labels);
  }

  function ready(a: ExactRunReviewAssertion): boolean {
    if (counts.get(a.assertionId) !== 1) return false;
    if (a.kind === 'object') return text(a.nodeType) && text(a.contributionKind);
    const endpoints = relationshipEndpoints(a);
    return !!endpoints && endpoints.every(id => {
      const node = objects.get(id);
      return counts.get(id) === 1 && !!node && text(node.label) && text(node.nodeType) && text(node.contributionKind);
    });
  }

  function endpoint(id: string) {
    const node = objects.get(id);
    if (!node) return 'Unresolved endpoint';
    const identity = ambiguous.has(node) ? `${node.label} [${node.assertionId}]` : node.label;
    return `${identity} (${node.nodeType || 'unresolved'})`;
  }

  function describe(a: ExactRunReviewAssertion): string {
    if (a.kind === 'object') return `Structured type: ${a.nodeType || 'unresolved'}; stored kind: ${a.contributionKind || 'unresolved'}${ambiguous.has(a) ? `; candidate: ${a.assertionId}` : ''}`;
    const pair = relationshipEndpoints(a);
    return `Structured relation: ${pair ? endpoint(pair[0]) : 'Unresolved endpoint'} → ${a.relationshipType || 'unresolved'} → ${pair ? endpoint(pair[1]) : 'Unresolved endpoint'}`;
  }
  return {ready, describe};
}
