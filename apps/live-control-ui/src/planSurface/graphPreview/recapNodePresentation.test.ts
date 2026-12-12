import { describe, expect, it } from "vitest";

import type { GraphProjectionNodeView } from "../../api/types";
import { session23UnionSupergraphFixture } from "../../test/unionSupergraphFixture";
import {
  adjacencyThreadLabel,
  buildRecapNodePresentation,
  expansionRankReasonLabel,
} from "./recapNodePresentation";
import { evidencePlanningText } from "../../graphReference/nodeGlancePresentation";
import { roleClass } from "../../graphReference/presentation";

describe("recapNodePresentation", () => {
  it("derives role class slugs", () => {
    expect(roleClass("PC")).toBe("pc");
    expect(roleClass("location")).toBe("location");
  });

  it("builds GM planning scan fields from node view evidence", () => {
    const node = session23UnionSupergraphFixture.node_views.pc_caelynn as GraphProjectionNodeView;
    const presentation = buildRecapNodePresentation(node);

    expect(presentation.summary).toContain("Read-model example global PC node");
    expect(presentation.whyNow).toBe("Held the Mireward gate during the incident");
    expect(presentation.knownBefore).toBe("Tied to Mirathorn politics in character notes");
    expect(presentation.planningChips.some((chip) => chip.label === "pc")).toBe(true);
    expect(presentation.planningChips.some((chip) => chip.label === "S23")).toBe(true);
  });

  it("keeps the first focus role in the explorer when its label is absent", () => {
    const node = session23UnionSupergraphFixture.node_views.pc_caelynn as GraphProjectionNodeView;
    const first = { ...node.evidence_badges[0], label: null, evidence_role: "scene_anchor" };
    const view = buildRecapNodePresentation({ ...node, evidence_badges: [first, ...node.evidence_badges] });
    expect(view.whyNow).toBe("scene anchor");
  });

  it("hides deterministic party stub summaries from planning glance", () => {
    const node = {
      ...(session23UnionSupergraphFixture.node_views.pc_caelynn as GraphProjectionNodeView),
      summary: "Deterministic party context anchor",
    };
    const presentation = buildRecapNodePresentation(node);
    expect(presentation.summary).toBeNull();
  });

  it("formats evidence, adjacency, and expansion labels for planning display", () => {
    const node = session23UnionSupergraphFixture.node_views.pc_caelynn as GraphProjectionNodeView;
    const focusBadge = node.evidence_badges[0];
    const adjacency = node.adjacency[1];
    const expansion = node.suggested_expansions![0];

    expect(evidencePlanningText(focusBadge)).toBe("Held the Mireward gate during the incident");
    expect(adjacencyThreadLabel(adjacency)).toBe("connected to Mirathorn");
    expect(adjacencyThreadLabel(expansion)).toBe("participated in Mireward Gate Incident");
    expect(expansionRankReasonLabel("current session")).toBe("Current session");
  });
});
