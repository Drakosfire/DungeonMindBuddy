import { useContext, useEffect, useLayoutEffect } from "react";

import { SurfaceContextActionsContext, SurfaceContributionsContext } from "./SurfaceContextProvider";
import type { SurfaceContextContribution } from "./surfaceContextTypes";

export function useSurfaceContributions() {
  return useContext(SurfaceContributionsContext);
}

export function useOptionalSurfaceContext() {
  return useContext(SurfaceContextActionsContext);
}

export function useSurfaceContextContribution(contribution: SurfaceContextContribution): void {
  const actions = useOptionalSurfaceContext();
  if (!actions) throw new Error("Surface contributions require a SurfaceContextProvider");
  const { registerContribution, updateContribution } = actions;
  const { id, order, surfaceIdentity, content } = contribution;

  useEffect(() => {
    return registerContribution({
      id,
      order,
      surfaceIdentity,
      content,
    });
  }, [id, surfaceIdentity.surfaceId, surfaceIdentity.instanceKey, registerContribution]);

  // Context controls are part of the current commit. Deferring their publication
  // to a passive effect adds another nested update for every synchronous input.
  useLayoutEffect(() => {
    updateContribution(id, { content, order, surfaceIdentity });
  }, [id, content, order, surfaceIdentity, updateContribution]);
}
