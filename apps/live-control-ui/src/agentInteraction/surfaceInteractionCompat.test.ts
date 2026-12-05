import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";

import type { AppChromeAction } from "../chrome/AppChrome";
import { validateSurfaceInteractionPublication } from "../surfaceInteraction/publication";
import { GRAPH_REFERENCE_PROJECTION_ID } from "../surfaceInteraction/projection/projectionCatalog";
import {
  buildPlanSurfaceIdentity,
  validateProjectionSurfacePublication,
} from "./projectionSurfacePublication";
import { FIXTURE_DOC_ID } from "../planSurface/config/planSessionDescriptor";
import {
  LEGACY_CONTEXT_UNAVAILABLE,
  ROUTE_COMPATIBILITY_PUBLICATIONS,
  adaptProjectionSurfaceToNeutralBase,
  buildIndexRouteCompatibilityPublication,
  buildSurfaceRouteCompatibilityPublication,
} from "./surfaceInteractionCompat";

describe("surfaceInteractionCompat", () => {
  it("maps legacy Plan publication fields exactly", () => {
    const validated = validateProjectionSurfacePublication({
      identity: buildPlanSurfaceIdentity({
        documentId: FIXTURE_DOC_ID,
        campaignId: "longmont-c2",
        liveSession: 22,
        memorySession: 21,
      }),
      config: {
        id: "plan",
        label: "Plan",
        context: {
          campaignId: "longmont-c2",
          liveSession: 22,
          ingestSession: 21,
          headerLabel: "Plan",
        },
        tools: [{ id: "recap", label: "Recap", size: "wide" }],
        canvas: { documentId: FIXTURE_DOC_ID },
        theme: { themeId: "mireward" },
      },
    });
    const neutral = adaptProjectionSurfaceToNeutralBase(validated);
    expect(neutral.surfaceId).toBe("plan");
    expect(neutral.identity.surfaceId).toBe("plan");
    expect(neutral.canvas).toEqual({
      canvasId: "markdown-canvas",
      workObject: { kind: "document", id: FIXTURE_DOC_ID },
    });
    expect(neutral.agentContext).toMatchObject({
      label: "Plan",
      campaignId: "longmont-c2",
      documentId: FIXTURE_DOC_ID,
      sessionNumber: 22,
      pointers: [],
    });
    expect(neutral.tools[0]).toMatchObject({
      id: "recap",
      label: "Recap",
      activation: { kind: "projection", projectionId: "recap" },
    });
    expect(neutral.projections[0]).toEqual({
      id: "recap",
      kind: "tool",
      preferredSize: "wide",
      bindingIds: [],
    });
    expect(neutral.projections).toHaveLength(1);
    expect(neutral.projectionBindings).toEqual([]);
    expect(validateSurfaceInteractionPublication(neutral).valid).toBe(true);
  });

  it("does not invent graph-reference capability for legacy publications", () => {
    const planValidated = validateProjectionSurfacePublication({
      identity: buildPlanSurfaceIdentity({
        documentId: FIXTURE_DOC_ID,
        campaignId: "longmont-c2",
        liveSession: 22,
        memorySession: 21,
      }),
      config: {
        id: "plan",
        label: "Plan",
        context: {
          campaignId: "longmont-c2",
          liveSession: 22,
          ingestSession: 21,
          headerLabel: "Plan",
        },
        tools: [{ id: "recap", label: "Recap", size: "wide" }],
        canvas: { documentId: FIXTURE_DOC_ID },
        theme: {},
      },
    });
    const planNeutral = adaptProjectionSurfaceToNeutralBase(planValidated);
    expect(planNeutral.projections.some(
      (entry) => entry.id === GRAPH_REFERENCE_PROJECTION_ID && entry.kind === "content",
    )).toBe(false);

    // A legacy Plan does not acquire native content authority, with or without context.
    const planWithoutContext = validateProjectionSurfacePublication({
      identity: { surfaceId: "plan", instanceKey: "plan\u001fno-context" },
      config: {
        id: "plan",
        label: "Plan",
        context: null,
        tools: [{ id: "recap", label: "Recap", size: "wide" }],
        canvas: { documentId: FIXTURE_DOC_ID },
        theme: {},
      },
    });
    const planWithoutContextNeutral = adaptProjectionSurfaceToNeutralBase(planWithoutContext);
    expect(
      planWithoutContextNeutral.projections.some(
        (entry) => entry.id === GRAPH_REFERENCE_PROJECTION_ID,
      ),
    ).toBe(false);

    const ingestValidated = validateProjectionSurfacePublication({
      identity: { surfaceId: "ingest", instanceKey: "ingest\u001ftest" },
      config: {
        id: "ingest",
        label: "Ingest",
        context: {
          campaignId: "longmont-c2",
          liveSession: 22,
          ingestSession: 21,
          headerLabel: "Ingest",
        },
        tools: [{ id: "ingest-recap", label: "Recap", size: "wide" }],
        canvas: { documentId: null },
        theme: {},
      },
    });
    const ingestNeutral = adaptProjectionSurfaceToNeutralBase(ingestValidated);
    expect(ingestNeutral.projections.some((entry) => entry.id === GRAPH_REFERENCE_PROJECTION_ID)).toBe(false);

    const buildValidated = validateProjectionSurfacePublication({
      identity: { surfaceId: "build", instanceKey: "build\u001ftest" },
      config: {
        id: "build",
        label: "Build",
        context: null,
        tools: [],
        canvas: { documentId: null },
        theme: {},
      },
    });
    const buildNeutral = adaptProjectionSurfaceToNeutralBase(buildValidated);
    expect(buildNeutral.projections.some((entry) => entry.id === GRAPH_REFERENCE_PROJECTION_ID)).toBe(false);
  });

  it("does not add graph-reference content when Plan identity and config disagree", () => {
    const contradictory = validateProjectionSurfacePublication({
      identity: { surfaceId: "plan", instanceKey: "plan\u001fcontradiction" },
      config: {
        id: "ingest",
        label: "Mismatched",
        context: {
          campaignId: "longmont-c2",
          liveSession: 22,
          ingestSession: 21,
          headerLabel: "Ingest",
        },
        tools: [{ id: "ingest-recap", label: "Recap", size: "wide" }],
        canvas: { documentId: null },
        theme: {},
      },
    });
    const neutral = adaptProjectionSurfaceToNeutralBase(contradictory);
    expect(neutral.projections.some((entry) => entry.id === GRAPH_REFERENCE_PROJECTION_ID)).toBe(false);
  });

  it("disables legacy tools without render context using the stable reason", () => {
    const validated = validateProjectionSurfacePublication({
      identity: { surfaceId: "build", instanceKey: '["build","doc-1"]' },
      config: {
        id: "build",
        label: "Build",
        context: null,
        tools: [{ id: "find", label: "Find", size: "compact" }],
        canvas: { documentId: "doc-1" },
        theme: {},
      },
    });
    const neutral = adaptProjectionSurfaceToNeutralBase(validated);
    expect(neutral.tools[0]?.availability).toEqual({
      status: "disabled",
      disabledReason: LEGACY_CONTEXT_UNAVAILABLE,
    });
    expect(validateSurfaceInteractionPublication(neutral).valid).toBe(true);
  });

  it("maps local blank Plan publication with null agent documentId", () => {
    const localId = "local-plan:draft-1";
    const validated = validateProjectionSurfacePublication({
      identity: buildPlanSurfaceIdentity({
        documentId: null,
        localDraftId: localId,
        campaignId: "longmont-c2",
        liveSession: 22,
        memorySession: null,
      }),
      config: {
        id: "plan",
        label: "Plan",
        context: {
          campaignId: "longmont-c2",
          liveSession: 22,
          ingestSession: 22,
          headerLabel: "Plan",
        },
        tools: [{ id: "recap", label: "Recap", size: "wide" }],
        canvas: {
          documentId: null,
          workObject: { kind: "plan-local-draft", id: localId },
        },
        theme: {},
      },
    });
    const neutral = adaptProjectionSurfaceToNeutralBase(validated);
    expect(neutral.canvas).toEqual({
      canvasId: "markdown-canvas",
      workObject: { kind: "plan-local-draft", id: localId },
    });
    expect(neutral.agentContext?.documentId).toBeNull();
    expect(neutral.tools.length).toBeGreaterThan(0);
  });

  it("builds exact route compatibility publications", () => {
    expect(buildIndexRouteCompatibilityPublication()).toMatchObject({
      surfaceId: "index",
      label: "Command Board",
      identity: ROUTE_COMPATIBILITY_PUBLICATIONS.index.identity,
      canvas: null,
    });
    expect(buildSurfaceRouteCompatibilityPublication()).toMatchObject({
      surfaceId: "surface",
      label: "Live Control",
      identity: ROUTE_COMPATIBILITY_PUBLICATIONS.surface.identity,
    });
  });
});
