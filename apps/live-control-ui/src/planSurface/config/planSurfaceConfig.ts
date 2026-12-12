import { requestedSessionNumberFromLocation } from "../../graphLens/sessionCampaignContext";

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

export function planLocationOverridesFromSearch(
  search: string | null | undefined = typeof window !== "undefined" ? window.location.search : null,
) {
  return {
    memorySession: requestedSessionNumberFromLocation(search),
  };
}
