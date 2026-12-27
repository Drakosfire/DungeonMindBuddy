import { apiFetch, isRecord, LiveApiError } from "../../api/liveTransport";

export type CampaignRange = { campaign_id: string; first_session: number; last_session: number };
export type RecapReference = {
  campaign_id: string; session: number; document_id: string; work_revision_id: string; revision_n: number; title: string;
};
export type CatalogRecap = RecapReference & { scanned: boolean; saved_scan?: { scan_id: string; complete: boolean } | null };
export type ScopedRecap = RecapReference & { included_text: string; clipped: boolean };
export type HistoryScope = {
  campaigns: CampaignRange[];
  cutoff: { document_id: string; work_revision_id: string; through: string } | null;
};
export type ScopeReview = {
  campaigns: Array<{
    campaign: CampaignRange;
    gaps: Array<Omit<CampaignRange, "campaign_id">>;
    unsequenced_sessions: number[];
    recaps: ScopedRecap[];
  }>;
  excluded_final_recaps: number;
  review_digest: string;
};

function path(worldId: string) {
  return `/api/live/worlds/${encodeURIComponent(worldId)}/loose-ends/history/`;
}

export function listRecapReferences(worldId: string, signal: AbortSignal) {
  return apiFetch<CatalogRecap[]>(path(worldId) + "catalog", { signal, cache: "no-store" });
}

export function reviewHistoryScope(worldId: string, scope: HistoryScope, signal: AbortSignal) {
  return apiFetch<ScopeReview>(path(worldId) + "review", {
    method: "POST", body: JSON.stringify(scope), signal, cache: "no-store",
  });
}

export type HistoricalEvidence = RecapReference & { line: number; excerpt: string };
export type HistoricalFinding = {
  title: string;
  status: "open" | "partial" | "fulfilled" | "cancelled" | "conflict" | "uncertain";
  explanation: string;
  evidence: HistoricalEvidence[];
  later_evidence: HistoricalEvidence[];
  comparison?: {
    relation: "incompatible" | "unresolved" | "compatible";
    first: { claim: string; evidence: HistoricalEvidence[] };
    second: { claim: string; evidence: HistoricalEvidence[] };
  } | null;
};
export type HistoryScan = {
  scan_id: string;
  question: string;
  scope: {
    campaigns: Array<Omit<ScopeReview["campaigns"][number], "recaps">>;
    excluded_final_recaps: number;
    boundary: (RecapReference & { through: string }) | null;
  };
  progress: { read: number; total: number; reused: number; next_source: RecapReference | null;
    preview: {statement: string; evidence: HistoricalEvidence[]} | null };
  findings: HistoricalFinding[] | null;
  created_at: string;
};

export function latestHistoryScan(worldId: string, signal: AbortSignal) {
  return apiFetch<HistoryScan | null>(path(worldId) + "latest", { signal, cache: "no-store" });
}

export function readHistoryScan(worldId: string, scanId: string, signal: AbortSignal) {
  return apiFetch<HistoryScan>(path(worldId) + "scans/" + encodeURIComponent(scanId), { signal, cache: "no-store" });
}

export function startHistoryScan(worldId: string, scanId: string, scope: HistoryScope,
  reviewDigest: string, question: string, signal: AbortSignal) {
  return apiFetch<HistoryScan>(path(worldId) + "scans", {
    method: "POST", cache: "no-store", signal,
    body: JSON.stringify({scan_id: scanId, scope, review_digest: reviewDigest, question}),
  });
}

const historyRunType = "application/vnd.buddy.history-run+json";

type HistoryRun = { scan: HistoryScan; state: "idle" | "running" | "failed"; error: string | null };

function pauseBetweenReads(signal: AbortSignal) {
  signal.throwIfAborted();
  return new Promise<void>((resolve, reject) => {
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", stop);
      resolve();
    }, 2000);
    function stop() {
      clearTimeout(timer);
      reject(signal.reason);
    }
    signal.addEventListener("abort", stop, { once: true });
  });
}

function temporaryLoss(cause: unknown) {
  return cause instanceof TypeError || cause instanceof LiveApiError && [502, 503, 504].includes(cause.status);
}

export async function advanceHistoryScan(worldId: string, id: string, signal: AbortSignal,
  onProgress?: (scan: HistoryScan) => void): Promise<HistoryScan> {
  const scanPath = path(worldId) + "scans/" + encodeURIComponent(id);
  function request(method: "GET" | "POST") {
    return apiFetch<HistoryRun>(scanPath + (method === "POST" ? "/advance" : ""), {
      method, cache: "no-store", signal, headers: { Accept: historyRunType },
    }, async (response, assertCurrent) => {
      const body: unknown = await response.json();
      signal.throwIfAborted();
      assertCurrent();
      const scan = isRecord(body) ? body.scan : undefined;
      if (!response.headers.get("content-type")?.startsWith(historyRunType) || !isRecord(body)
          || !isRecord(scan) || scan.scan_id !== id || !isRecord(scan.scope) || !Array.isArray(scan.scope.campaigns)
          || !isRecord(scan.progress) || !(scan.findings === null || Array.isArray(scan.findings))
          || (body.state !== "idle" && body.state !== "running" && body.state !== "failed")
          || !(body.error === null || typeof body.error === "string")) {
        throw new Error("Could not read the saved scan. Reopen it to resume.");
      }
      return body as HistoryRun;
    });
  }

  async function readProgress() {
    for (let attempt = 0; ; attempt++) {
      try {
        return await request("GET");
      } catch (cause) {
        signal.throwIfAborted();
        if (attempt === 2 || !temporaryLoss(cause)) throw cause;
        await pauseBetweenReads(signal);
      }
    }
  }

  let run: HistoryRun;
  try {
    run = await request("POST");
  } catch (cause) {
    signal.throwIfAborted();
    if (!temporaryLoss(cause)) throw cause;
    // A lost acknowledgement can arrive before the original POST finishes admission.
    run = await readProgress();
    for (let check = 0; check < 2 && run.state === "idle" && run.scan.findings === null; check++) {
      await pauseBetweenReads(signal);
      run = await readProgress();
    }
    if (run.state === "idle" && run.scan.findings === null) throw cause;
  }
  while (run.state === "running") {
    onProgress?.(run.scan);
    await pauseBetweenReads(signal);
    run = await readProgress();
  }
  if (run.scan.findings !== null) return run.scan;
  throw new Error(run.error || "The scan paused. Resume from saved progress.");
}
