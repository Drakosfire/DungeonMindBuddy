type StartupPoint = "Application render requested" | "First hosted session check started" | "Hosted session accepted"
  | "First conversation controller committed";
const startup = new Map<StartupPoint, number>();

/** Document-local marks written once at the existing startup boundaries. */
export function markRecoveryStartup(point: StartupPoint) {
  if (!startup.has(point)) startup.set(point, performance.now());
}

const navigationPoints = [
  ["Navigation request started", "requestStart"],
  ["Document response started", "responseStart"],
  ["Document response ended", "responseEnd"],
  ["Document interactive", "domInteractive"],
  ["DOMContentLoaded handlers finished", "domContentLoadedEventEnd"],
  ["Window load handlers finished", "loadEventEnd"],
] as const;

export function recoveryDocumentPoints(navigation: PerformanceNavigationTiming, through: number): [string, number][] {
  const points: [string, number][] = [];
  if (Number.isFinite(navigation.startTime)) points.push(["Reload navigation started", navigation.startTime]);
  for (const [label, field] of navigationPoints) {
    const value = navigation[field];
    if (Number.isFinite(value) && value > 0 && value <= through) points.push([label, value]);
  }
  for (const [label, value] of startup) {
    if (value <= through) points.push([label, value]);
  }
  return points;
}
