import { SurfaceContextAction } from "../surfaceInteraction/contextHost";

export function WorldContextRailToggle({ expanded, controls, onToggle }: {
  expanded: boolean;
  controls: string;
  onToggle: () => void;
}) {
  return <SurfaceContextAction type="button"
    aria-expanded={expanded} aria-controls={controls}
    title={expanded ? "Hide context column" : "Show context column"}
    onClick={onToggle}>Context</SurfaceContextAction>;
}
