import type { PlanViewProjection } from "../../api/types";
import type { PlanDocumentDescriptor, PlanSurfaceConfig } from "../types";
import type { SurfaceInteractionWorkObjectIdentity } from "../../surfaceInteraction/types";
import { requestedSessionNumberFromLocation } from "../../graphLens/sessionCampaignContext";
import {
  buildPlanContextFromPlanView,
  createPlanSessionDescriptor,
  type PlanSessionLocationOverrides,
} from "./planSessionDescriptor";

// Inline authoring is paused. Skip its document scans and action models too.
export const SHOW_PLAN_INLINE_TOOLBAR = false;

export const PLAN_SURFACE_SPIKE_THEME_ID = "mireward-runbook";

export const PLAN_SURFACE_THEME_TOKENS: Record<string, string> = {
  "--fg": "var(--text, #e8eaef)",
  "--fg-mute": "var(--text-muted, #9aa3b5)",
  "--border": "#2a3142",
  "--bg-card": "var(--panel, #171b24)",
  "--bg-input": "#12141a",
  "--accent": "#7aa2f7",
  "--radius": "10px",
  "--mono": "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
};

export { buildPlanContextFromPlanView } from "./planSessionDescriptor";

export function planLocationOverridesFromSearch(
  search: string | null | undefined = typeof window !== "undefined" ? window.location.search : null,
): PlanSessionLocationOverrides {
  return {
    memorySession: requestedSessionNumberFromLocation(search),
  };
}

export function createPlanSurfaceConfig(
  planView: PlanViewProjection,
  planningDocument: PlanDocumentDescriptor,
  locationSearch: string | null | undefined = typeof window !== "undefined"
    ? window.location.search
    : null,
  canvasOverrides?: {
    documentId?: string | null;
    workObject?: SurfaceInteractionWorkObjectIdentity | null;
  },
): PlanSurfaceConfig {
  const overrides = planLocationOverridesFromSearch(locationSearch);
  const sessionDescriptor = createPlanSessionDescriptor(planView, planningDocument, overrides);
  const durableDocumentId = canvasOverrides?.documentId !== undefined
    ? canvasOverrides.documentId
    : planningDocument.documentId;
  const workObject = canvasOverrides?.workObject ?? {
    kind: "document" as const,
    id: planningDocument.documentId,
  };
  return {
    id: "plan",
    label: "Plan",
    context: buildPlanContextFromPlanView(planView, planningDocument, overrides),
    sessionDescriptor,
    tools: [
      { id: "recap", label: "Recap", size: "wide" },
      { id: "party-registry", label: "Party Registry", size: "wide" },
      { id: "statblock", label: "Statblock", size: "wide" },
    ],
    canvas: {
      documentId: durableDocumentId,
      workObject,
    },
    theme: {
      themeId: PLAN_SURFACE_SPIKE_THEME_ID,
      tokens: PLAN_SURFACE_THEME_TOKENS,
    },
  };
}
