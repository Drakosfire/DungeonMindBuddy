// Read once per document so navigation can exercise a consistent warming policy.
const mode = typeof window === "undefined" ? null
  : new URLSearchParams(window.location.search).get("graphTiming");

export const graphStartupTimingEnabled = mode === "warm" || mode === "deferred";
export const warmGraphStartupForTiming = mode === "warm";

type GraphStartupPoint = "projection request started" | "projection headers received"
  | "projection body decoded" | "snapshot validated" | "linked object ready"
  | "recent connections ready" | "retained projection received" | "overview paint opportunity";

export function markGraphStartup(point: GraphStartupPoint): void {
  if (graphStartupTimingEnabled) {
    console.info("Graph startup timing", point, Math.round(performance.now()));
  }
}

export function logGraphCanvasWork(phase: string, durationMs: number): void {
  console.info("Graph canvas timing", phase, durationMs.toFixed(1));
}
