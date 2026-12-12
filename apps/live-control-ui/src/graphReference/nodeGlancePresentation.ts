import type {
  GraphProjectionEvidenceBadge,
  GraphProjectionNodeView,
} from "../api/types";
import { primaryGameSummaryForNode } from "../graphObjectCard/graphObjectDisplay";
import type { GraphNodeGlancePresentation } from "./types";

function humanizeToken(value: string): string {
  return value.replace(/_/g, " ").trim();
}

export function evidencePlanningText(badge: GraphProjectionEvidenceBadge): string {
  const label = badge.label?.trim();
  if (label) {
    const colonIdx = label.indexOf(":");
    if (colonIdx > 0 && label.slice(0, colonIdx) === badge.source_domain) {
      const stripped = label.slice(colonIdx + 1).trim();
      return stripped || label;
    }
    return label;
  }
  return humanizeToken(badge.evidence_role);
}

function focusRelationshipText(node: GraphProjectionNodeView): string | null {
  const connections = node.suggested_expansions?.length ? node.suggested_expansions : node.adjacency;
  const focusRelationship = connections.find(
    (candidate) => candidate.anchored_to_focus_session,
  );
  if (!focusRelationship) {
    return null;
  }
  const relationship = humanizeToken(
    focusRelationship.edge_label?.trim() || focusRelationship.predicate,
  );
  if (!relationship) {
    return null;
  }
  return focusRelationship.direction === "incoming"
    ? `${focusRelationship.label} ${relationship} ${node.label}.`
    : `${node.label} ${relationship} ${focusRelationship.label}.`;
}

export function buildGraphNodeGlancePresentation(node: GraphProjectionNodeView): GraphNodeGlancePresentation {
  const focus = node.evidence_badges.find((badge) => badge.is_focus_session_evidence);
  const labeled = focus?.label?.trim() ? focus : node.evidence_badges.find(
    (badge) => badge.is_focus_session_evidence && badge.label?.trim(),
  );

  return {
    nodeId: node.node_id,
    label: node.label,
    kind: node.kind,
    role: node.role,
    summary: primaryGameSummaryForNode(node),
    whyNow: labeled ? evidencePlanningText(labeled) : focusRelationshipText(node),
    focusSession: Boolean(node.anchored_to_focus_session && focus?.session_id),
  };
}

export function fallbackGraphNodeGlancePresentation(
  nodeId: string,
  label: string,
): GraphNodeGlancePresentation {
  return {
    nodeId,
    label,
    kind: "node",
    role: "node",
    summary: null,
    whyNow: null,
    focusSession: false,
  };
}
