import { useEffect, useState } from "react";
import { useAgentInteraction } from "../../agentInteraction/useAgentInteraction";
import type { SurfaceInteractionProjectionDescriptor, SurfaceInteractionToolContribution } from "../../surfaceInteraction/types";

const sourcesId = "plan-sources";
const imagesId = "plan-images";

function planTool(id: string, label: string, itemOrder: number): SurfaceInteractionToolContribution {
  return {
    id, label,
    placement: { groupId: "plan", groupLabel: "Plan", groupOrder: 50, itemOrder },
    availability: { status: "enabled" },
    activation: { kind: "projection", projectionId: id },
  };
}

export const PLAN_SOURCE_TOOL = planTool(sourcesId, "Sources", 0);
export const PLAN_IMAGES_TOOL = planTool(imagesId, "Image Library", 1);
export const PLAN_TOOLBOX_PROJECTIONS: SurfaceInteractionProjectionDescriptor[] = [sourcesId, imagesId].map(id => ({
  id, kind: "tool", preferredSize: "wide", bindingIds: [],
}));

/** The drawer hosts the tools while Plan retains their scene and document ownership. */
export function usePlanToolboxSlots(enabled: boolean) {
  const { registerProjectionCatalog } = useAgentInteraction();
  const [sourcesSlot, setSourcesSlot] = useState<HTMLDivElement | null>(null);
  const [imagesSlot, setImagesSlot] = useState<HTMLDivElement | null>(null);
  useEffect(() => {
    if (!enabled) return;
    const unregisterSources = registerProjectionCatalog({
      projectionId: sourcesId, surfaceId: "plan", kind: "tool", preferredSize: "wide",
      requiredBindingIds: [], render: () => <div ref={setSourcesSlot} />,
    });
    const unregisterImages = registerProjectionCatalog({
      projectionId: imagesId, surfaceId: "plan", kind: "tool", preferredSize: "wide",
      requiredBindingIds: [], render: () => <div ref={setImagesSlot} />,
    });
    return () => { unregisterSources(); unregisterImages(); };
  }, [enabled, registerProjectionCatalog]);
  return { sourcesSlot, imagesSlot };
}
