import type {
  GraphProjectionAdjacencyCandidate,
  GraphProjectionEvidenceBadge,
  GraphProjectionNodeView,
  RecapGraphChip,
} from "../../api/types";
import { primaryGameSummaryForNode } from "../../graphObjectCard/graphObjectDisplay";
import { evidencePlanningText } from "../../graphReference/nodeGlancePresentation";

export const DEFAULT_SUGGESTED_EXPANSION_DISPLAY_CAP = 5;

function humanizeToken(value: string): string {
  return value.replace(/_/g, " ").trim();
}

export function adjacencyThreadLabel(candidate: GraphProjectionAdjacencyCandidate): string {
  const edgeLabel = candidate.edge_label?.trim();
  if (edgeLabel) {
    return `${edgeLabel} ${candidate.label}`;
  }
  return `${humanizeToken(candidate.predicate)} ${candidate.label}`;
}

export function expansionRankReasonLabel(rankReason: string): string {
  switch (rankReason) {
    case "current session":
      return "Current session";
    case "more evidence":
      return "More evidence";
    case "connected hub":
      return "Connected hub";
    default:
      return "Connected thread";
  }
}

function sessionChipLabel(sessionId: string | null | undefined): string | null {
  if (!sessionId) {
    return null;
  }
  const match = sessionId.match(/(\d+)\s*$/);
  return match ? `S${match[1]}` : sessionId;
}

function buildPlanningChips(node: GraphProjectionNodeView, focus?: GraphProjectionEvidenceBadge): RecapGraphChip[] {
  const chips: RecapGraphChip[] = [{ label: node.role, tone: "neutral" }];

  if (node.anchored_to_focus_session) {
    const focusSession = sessionChipLabel(focus?.session_id);
    if (focusSession) {
      chips.push({ label: focusSession, tone: "evidence" });
    }
  }

  const hasWorldbuilding = node.source_domains.includes("worldbuilding");
  const hasRecap = node.source_domains.includes("recap");
  if (hasWorldbuilding && !hasRecap) {
    chips.push({ label: "worldbuilding", tone: "neutral" });
  }

  return chips;
}

export function buildRecapNodePresentation(node: GraphProjectionNodeView) {
  const focusEvidence = node.evidence_badges.filter((badge) => badge.is_focus_session_evidence);
  const contextEvidence = node.evidence_badges.filter((badge) => !badge.is_focus_session_evidence);
  return {
    focusEvidence,
    contextEvidence,
    summary: primaryGameSummaryForNode(node),
    whyNow: focusEvidence.length ? evidencePlanningText(focusEvidence[0]) : null,
    knownBefore: contextEvidence.length ? evidencePlanningText(contextEvidence[0]) : null,
    planningChips: buildPlanningChips(node, focusEvidence[0]),
  };
}
