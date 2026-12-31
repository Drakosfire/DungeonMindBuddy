import { authenticatedApiFetch, LiveApiError } from "./liveTransport";

export const states = [
  "history_only", "not_processed", "setup", "ready", "newer", "queued", "processing", "reconciling", "interrupted",
  "completed", "partial", "failed", "superseded", "unknown", "reviewable",
] as const;
export type ProcessingState = typeof states[number];
const categories = ["created", "changed", "unchanged", "held", "rejected", "unknown"] as const;

export type Receipt = {
  state: ProcessingState;
  source: "automatic" | "requested" | "manual";
  revision: number | null;
  content_sha256: string;
  session: number | null;
  run_id: string | null;
  source_artifact_id: string | null;
  campaign_id: string | null;
  support: "supported" | "partial" | "not_visible" | "source_eligible" | "unsupported" | "unknown";
  counts: Record<typeof categories[number], number> | null;
  refresh_pending?: boolean;
  graph_check_pending?: boolean;
  attempt_state?: string | null;
  profile?: string | null;
  operation_id?: string | null;
  publication_origin_run_id?: string | null;
  progress?: {version: 1; scheduled_at: string; completed_at: string | null} | null;
  publication: string;
  extraction: string;
  updated_at: string;
};
export type DocumentReceipts = {
  document_id: string;
  world_id: string;
  revision: number;
  content_sha256: string | null;
  state: ProcessingState;
  current: Receipt | null;
  history: Receipt[];
  blockers: string[];
};

const digest = (s: unknown) => typeof s === "string" && /^[0-9a-f]{64}$/.test(s);
const positive = (n: number) => Number.isSafeInteger(n) && n > 0;
function validReceipt(item: Receipt) {
  return item && states.includes(item.state) && ["automatic", "requested", "manual"].includes(item.source)
    && (item.revision === null || positive(item.revision)) && digest(item.content_sha256)
    && (item.session === null || positive(item.session)) && typeof item.updated_at === "string"
    && Number.isFinite(Date.parse(item.updated_at)) && ["supported", "partial", "not_visible", "source_eligible", "unsupported", "unknown"].includes(item.support)
    && ["unknown", "held", "rejected", "published", "partial", "no_change", "failed"].includes(item.publication)
    && ["unknown", "draft", "prepared", "extracted", "validated", "reviewable", "promoted", "rejected",
      "incomplete", "failed", "superseded"].includes(item.extraction)
    && (item.extraction !== "reviewable" || !!item.run_id)
    && (item.state !== "completed" || (item.extraction === "reviewable" && ["published", "no_change"].includes(item.publication)))
    && (item.campaign_id === null || typeof item.campaign_id === "string")
    && (item.run_id === null ? item.source_artifact_id === null
      : typeof item.run_id === "string" && !!item.run_id && (
        (typeof item.source_artifact_id === "string" && !!item.source_artifact_id)
        || (item.source === "requested" && item.profile === "buddy-corpus-v1.1:gpt-6.1-terra"
          && item.source_artifact_id === null && typeof item.operation_id === "string" && !!item.operation_id
          && (item.publication_origin_run_id == null ? item.run_id === item.operation_id
            : item.run_id !== item.operation_id && item.run_id === item.publication_origin_run_id))))
    && (item.counts === null ? item.source === "manual" : categories.every(key => {
      const count = item.counts![key];
      return Number.isSafeInteger(count) && count >= 0;
    }));
}

export async function readDocumentReceipts(worldId: string, documentId: string, signal: AbortSignal, outcomeOnly = false) {
  const query = new URLSearchParams({document_id: documentId, managed_world_id: worldId});
  const {response} = await authenticatedApiFetch(`/api/live/graph-preview/document-receipts?${query}`, {
    signal, headers: outcomeOnly ? {"X-Build-Receipt":"outcome"} : undefined,
  });
  if (!response.ok) throw new LiveApiError("Receipt unavailable", response.status);
  const data: DocumentReceipts = await response.json();
  if (data?.document_id !== documentId || data.world_id !== worldId || !positive(data.revision)
    || (data.content_sha256 !== null && !digest(data.content_sha256)) || !states.includes(data.state)
    || !Array.isArray(data.blockers) || !data.blockers.every(b => typeof b === "string") || !Array.isArray(data.history) || !data.history.every(validReceipt)
    || (data.current === null ? !["setup", "ready", "newer", "not_processed", "history_only"].includes(data.state)
      : !validReceipt(data.current) || data.state !== data.current.state || data.current.source === "manual"
        || data.current.revision !== null && data.current.revision !== data.revision
        || data.current.content_sha256 !== data.content_sha256)) {
    throw new Error("Unconfirmed receipt");
  }
  return data;
}
