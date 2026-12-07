import type { Ref } from "react";
import { useAgentInteraction } from "../agentInteraction/useAgentInteraction";
import { COMBAT_TOOL } from "../combat/combatProjection";
import { RULES_LOOKUP_TOOL } from "../rulesLookup/rulesLookupProjection";

export const ADVENTURE_SCENE_ENCOUNTER_TOOL = { ...COMBAT_TOOL, label: "Scene encounter" };

export function AdventureToolboxAction({ buttonRef, guidedControl }: {
  buttonRef?: Ref<HTMLButtonElement>;
  guidedControl?: string;
}) {
  const { active, activateProjectionTool, close } = useAgentInteraction();
  const expanded = active?.kind === "tool";
  return <button type="button" className="surface-context-action" ref={buttonRef} data-guided-control={guidedControl}
    aria-expanded={expanded} aria-controls={expanded ? "surface-projection-drawer" : undefined}
    onClick={() => {
      if (expanded) close();
      else void activateProjectionTool(RULES_LOOKUP_TOOL.id);
    }}>
    Toolbox
  </button>;
}
