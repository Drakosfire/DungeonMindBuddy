type RunStartupPoint =
  | "run record validated"
  | "manifest and revision validated"
  | "pinned deck checked"
  | "effective content validated"
  | "effective deck checked"
  | "current authority validated"
  | "admission ready"
  | "first card frame opportunity";

export function startRunStartupTrace(runId: string) {
  if (typeof window === "undefined" || new URLSearchParams(window.location.search).get("runTiming") !== "1") return;
  const started = performance.now();
  const points: [RunStartupPoint, number][] = [];
  const mark = (point: RunStartupPoint) => points.push([point, Math.round(performance.now() - started)]);

  return {
    mark,
    finish(documentId: string, revision: number) {
      mark("first card frame opportunity");
      const encodedRun = encodeURIComponent(runId);
      const encodedDocument = encodeURIComponent(documentId);
      const runBase = `/api/live/world-play-runs/v2/${encodedRun}`;
      const planRevision = `/api/live/workspace-documents/${encodedDocument}/committed-revision/${revision}`;
      const runbookAuthority = `/api/live/workspace-documents/world-runbooks/${encodedDocument}/committed-revision`;
      const requests = performance.getEntriesByType("resource").flatMap(entry => {
        const resource = entry as PerformanceResourceTiming;
        if (resource.startTime < started || resource.initiatorType !== "fetch" || !resource.responseEnd) return [];
        const url = new URL(resource.name);
        if (url.origin !== window.location.origin) return [];
        const path = url.pathname;
        const kind = path === runBase ? "run record"
          : path === `${runBase}/reference-manifest` ? "manifest"
          : path === `${runBase}/content` ? "effective content"
          : path === planRevision ? "pinned Plan revision"
          : path === `${runbookAuthority}/${revision}` ? "pinned Runbook revision"
          : path === runbookAuthority ? "current Runbook authority"
            : null;
        if (!kind) return [];
        return [{
          kind,
          startMs: Math.round(resource.startTime - started),
          headersMs: resource.responseStart ? Math.round(resource.responseStart - started) : null,
          endMs: Math.round(resource.responseEnd - started),
          transferBytes: resource.transferSize,
          encodedBodyBytes: resource.encodedBodySize,
          decodedBodyBytes: resource.decodedBodySize,
        }];
      });
      console.info("Run startup timing", JSON.stringify({ admissionStartMs: Math.round(started), points, requests }));
    },
  };
}
