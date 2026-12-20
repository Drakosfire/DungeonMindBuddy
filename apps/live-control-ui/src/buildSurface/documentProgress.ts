import type {DocumentReceipts} from "../api/documentReceipts";

export type Basis = {worldId: string; documentId: string; revision: number; digest: string};

// An authorized full snapshot replaces the previous observation. Do not infer
// phases from time, candidate counts or the order of transport callbacks.
export function documentProgress(data: DocumentReceipts | undefined, basis: Basis) {
  const item = data?.current;
  const clock = item?.progress;
  if (!data || !item || !clock || clock.version !== 1 || item.source !== "requested"
      || !item.operation_id || typeof item.operation_id !== "string"
      || data.world_id !== basis.worldId || data.document_id !== basis.documentId
      || data.revision !== basis.revision || item.revision !== basis.revision
      || data.content_sha256 !== basis.digest || item.content_sha256 !== basis.digest
      || data.state !== item.state) return null;
  const start = Date.parse(clock.scheduled_at);
  const end = clock.completed_at === null ? null : Date.parse(clock.completed_at);
  if (!Number.isFinite(start) || (end !== null && (!Number.isFinite(end) || end < start))) return null;
  const settled = end !== null && item.attempt_state === "finished" && item.refresh_pending === false;
  const phase = (() => {
    if (item.state === "failed" || item.state === "superseded" || item.state === "unknown") return item.state;
    if (settled && (item.state === "completed" || item.state === "partial") && item.extraction === "reviewable") return "settled";
    if (end !== null) return "unknown";
    if (item.state === "queued" && item.attempt_state === "queued") return "queued";
    if (item.state === "processing" && item.attempt_state === "reading") return "reading";
    if (item.state === "reconciling" && item.extraction === "reviewable") return item.attempt_state === "publishing" ? "publishing" : "reconciling";
    if (item.state === "interrupted") return "interrupted";
    return "unknown";
  })();
  const evidence = item.extraction === "reviewable" && item.run_id && item.source_artifact_id
    && item.session && item.campaign_id && ["settled","publishing","reconciling"].includes(phase)
    ? {run: item.run_id, source: item.source_artifact_id, campaign: item.campaign_id, session: item.session}
    : null;
  return {operation: item.operation_id, phase, start, end, evidence,
    elapsedMs: (now: number) => {
      const until = end ?? (["queued","reading","publishing","reconciling"].includes(phase) ? now : NaN);
      return Number.isFinite(until) && until >= start ? until - start : null;
    }};
}
