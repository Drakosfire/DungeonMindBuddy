import { appRouteFromLocationSnapshot, getAppLocationSnapshot, subscribeAppLocation } from "../chrome/appNavigation";
import { SELECTED_WORLD_LOCATION_CHANGED_EVENT } from "../selectedWorld/SelectedWorldContext";
import { recoveryDocumentPoints } from "../agentInteraction/recoveryStartupTiming";

const round = (value: number) => Math.round(value);

function currentSurface() {
  const snapshot = getAppLocationSnapshot();
  return {
    route: appRouteFromLocationSnapshot(snapshot),
    world: new URLSearchParams(window.location.search).get("world"),
  };
}

function safeResourceLabel(url: URL, initiator: string) {
  if (url.pathname.startsWith("/assets/") && /\.(js|css)$/.test(url.pathname)) {
    return url.pathname.split("/").at(-1);
  }
  const apiGroup = /^\/api\/live\/([a-z][a-z-]*)(?:\/|$)/.exec(url.pathname)?.[1];
  if (apiGroup) return `api/${apiGroup}`;
  return initiator;
}

export function installSurfaceResourceTiming(): () => void {
  let active = currentSurface();
  let started = 0;
  const unsubscribe = subscribeAppLocation(() => {
    const next = currentSurface();
    if (active.route === next.route && active.world === next.world) return;
    active = next;
    started = performance.now();
  });
  const syncCanonicalWorld = () => { active = currentSurface(); };
  window.addEventListener(SELECTED_WORLD_LOCATION_CHANGED_EVENT, syncCanonicalWorld);
  const report = (event: KeyboardEvent) => {
    if (!event.altKey || !event.shiftKey || event.code !== "KeyY" || event.repeat) return;
    event.preventDefault();
    const observed = performance.now();
    const navigation = performance.getEntriesByType("navigation")[0] as PerformanceNavigationTiming | undefined;
    const resources = (performance.getEntriesByType("resource") as PerformanceResourceTiming[]).flatMap(entry => {
      if (!entry.responseEnd || entry.responseEnd < started || entry.startTime > observed) return [];
      const url = new URL(entry.name);
      if (url.origin !== window.location.origin) return [];
      return [{
        label: safeResourceLabel(url, entry.initiatorType),
        startMs: round(entry.startTime - started),
        endMs: round(entry.responseEnd - started),
        transferBytes: entry.transferSize,
        bodyBytes: entry.encodedBodySize,
      }];
    });
    console.info("Surface resource timing", JSON.stringify({
      route: active.route,
      width: window.innerWidth,
      observedMs: round(observed - started),
      document: started === 0 && navigation ? {
        transferBytes: navigation.transferSize,
        bodyBytes: navigation.encodedBodySize,
        points: recoveryDocumentPoints(navigation, observed).map(([label, time]) => [label, round(time)]),
      } : null,
      resources,
    }));
  };
  document.addEventListener("keydown", report);
  return () => {
    document.removeEventListener("keydown", report);
    window.removeEventListener(SELECTED_WORLD_LOCATION_CHANGED_EVENT, syncCanonicalWorld);
    unsubscribe();
  };
}
