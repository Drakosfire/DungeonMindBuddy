import { apiFetch } from "../../api/liveTransport";

export type CampaignRange = { campaign_id: string; first_session: number; last_session: number };
export type RecapReference = {
  campaign_id: string; session: number; document_id: string; work_revision_id: string; revision_n: number; title: string;
};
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
};

function path(worldId: string) {
  return `/api/live/worlds/${encodeURIComponent(worldId)}/loose-ends/history/`;
}

export function listRecapReferences(worldId: string, signal: AbortSignal) {
  return apiFetch<RecapReference[]>(path(worldId) + "catalog", { signal, cache: "no-store" });
}

export function reviewHistoryScope(worldId: string, scope: HistoryScope, signal: AbortSignal) {
  return apiFetch<ScopeReview>(path(worldId) + "review", {
    method: "POST", body: JSON.stringify(scope), signal, cache: "no-store",
  });
}
