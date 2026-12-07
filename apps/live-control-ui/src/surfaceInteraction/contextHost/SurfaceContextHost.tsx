import "./surfaceNavbar.css";
import { useMemo } from "react";

import { useOptionalSurfaceContext } from "./useSurfaceContext";
import type { SurfaceContextContribution } from "./surfaceContextTypes";
import "./surfaceContext.css";

function compareContributions(
  left: SurfaceContextContribution,
  right: SurfaceContextContribution,
): number {
  if (left.order !== right.order) {
    return left.order - right.order;
  }
  return left.id.localeCompare(right.id);
}

export function SurfaceContextHost({ surfaceId, transportRef }: {
  surfaceId?: string;
  transportRef?: (element: HTMLDivElement | null) => void;
} = {}) {
  const store = useOptionalSurfaceContext();
  const contributions = store?.contributions ?? {};

  const sortedContributions = useMemo(
    () => Object.values(contributions)
      .filter(contribution => surfaceId === undefined || contribution.surfaceIdentity.surfaceId === surfaceId)
      .sort(compareContributions),
    [contributions, surfaceId],
  );

  if (!store || sortedContributions.length === 0) {
    return null;
  }

  return (
    <div className="surface-context-host" data-testid="surface-context-host">
      {transportRef && <div className="adventure-transport-controls" ref={transportRef} role="group" aria-label="Adventure playback" />}
      {sortedContributions.map((contribution) => (
        <div key={contribution.id} className="surface-context-host__slot">
          {contribution.content}
        </div>
      ))}
    </div>
  );
}
