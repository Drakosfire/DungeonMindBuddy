import { apiFetch } from "../../api/liveTransport";
import type { HistoricalEvidence, RecapReference } from "./historyScopeApi";
import type { ThreadText } from "./looseEndsApi";

export type RecapDecision = {
  action: "track" | "link" | "dismiss";
  thread_id: string | null;
  reason: string;
  decided_at: string;
};

export type RecapSuggestion = {
  slot: number;
  kind: "new" | "changed" | "partial" | "resolved" | "conflict";
  title: string;
  explanation: string;
  thread_id: string | null;
  evidence: HistoricalEvidence[];
  needs_refresh: boolean;
  review: RecapDecision | null;
};

export type RecapReview = {
  work_id: number;
  result_version: number;
  source: RecapReference;
  state: "pending" | "failed" | "ready";
  revised: boolean;
  suggestions: RecapSuggestion[];
  previous_reviews: Array<{ revision_n: number; title: string; review: RecapDecision }>;
};

export type RecapInbox = { enabled: boolean; recaps: RecapReview[] };

export type RecapCommand =
  | (ThreadText & { action: "track"; reason: string })
  | { action: "link"; thread_id: string; version: number; reason: string }
  | { action: "dismiss"; reason: string };

function path(worldId: string) {
  return `/api/live/worlds/${encodeURIComponent(worldId)}/loose-ends/recaps`;
}

export function readRecapInbox(worldId: string, signal: AbortSignal) {
  return apiFetch<RecapInbox>(`${path(worldId)}/reviews`, { signal, cache: "no-store" });
}

function post(worldId: string, suffix: string, command: unknown, signal: AbortSignal) {
  return apiFetch<RecapInbox>(`${path(worldId)}/${suffix}`, {
    method: "POST", body: command === undefined ? undefined : JSON.stringify(command), signal, cache: "no-store",
  });
}

export function setRecapReview(worldId: string, enabled: boolean, signal: AbortSignal) {
  return post(worldId, "setting", { enabled }, signal);
}

export function retryRecapReview(worldId: string, workId: number, signal: AbortSignal) {
  return post(worldId, `reviews/${workId}/retry`, undefined, signal);
}

export function submitRecapReview(worldId: string, workId: number, version: number, slot: number, command: RecapCommand, signal: AbortSignal) {
  return post(worldId, `reviews/${workId}/versions/${version}/suggestions/${slot}`, command, signal);
}
