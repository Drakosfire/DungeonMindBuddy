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

export function advanceHistoryScan(worldId: string, id: string, signal: AbortSignal) {
  const streamType = "application/x-ndjson";
  return apiFetch<HistoryScan>(path(worldId) + "scans/" + encodeURIComponent(id) + "/advance", {
    method: "POST", cache: "no-store", signal, headers: { Accept: streamType },
  }, async (response, assertCurrent) => {
    if (!response.headers.get("content-type")?.startsWith(streamType)) {
      throw new Error("The scan connection was interrupted. Resume from saved progress.");
    }
    // The server sends blank heartbeat lines, then one JSON outcome after the step commits.
    const body: unknown = await response.json().catch(() => null);
    signal.throwIfAborted();
    assertCurrent();
    if (isRecord(body) && isRecord(body.error) && typeof body.error.status === "number") {
      const { detail, status } = body.error;
      throw new LiveApiError(typeof detail === "string" ? detail : "The historical scan step could not finish.", status);
    }
    if (!isRecord(body) || !isRecord(body.scan) || body.scan.scan_id !== id) {
      throw new Error("The scan connection was interrupted. Resume from saved progress.");
    }
    return body.scan as HistoryScan;
  });
}
