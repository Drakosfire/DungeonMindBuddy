import { apiFetch } from "../../api/liveTransport";

export const threadStatuses = {
  open: "Tracking", parked: "Set aside", dismissed: "Dismissed", closed: "Closed", merged: "Merged",
} as const;
export type ThreadStatus = keyof typeof threadStatuses;

export type ThreadText = { title: string; description: string; actors: string; scope_label: string };
export type Thread = ThreadText & {
  thread_id: string; status: ThreadStatus; version: number; updated_at: string;
};
export type DecisionAction = "track" | "set_aside" | "dismiss" | "close" | "reopen";
export type ThreadDetail = {
  thread: Thread;
  history: Array<{
    version: number; action: DecisionAction | "create" | "edit" | "attach_evidence" | "split" | "split_from" | "merge" | "merge_into" | "recap_review";
    previous_status: ThreadStatus | null; status: ThreadStatus; reason: string; related_thread_id: string | null; decided_at: string;
  }>;
  manual_evidence: Array<{ evidence_id: string; source_label: string; excerpt: string }>;
};

type ThreadVersion = { thread_id: string; version: number };
export type LedgerCommand =
  | (ThreadText & { action: "create"; thread_id: string })
  | (ThreadVersion & ThreadText & { action: "edit" })
  | (ThreadVersion & { action: DecisionAction; reason: string })
  | (ThreadVersion & { action: "attach_evidence"; source_label: string; excerpt: string })
  | (ThreadVersion & { action: "split"; remaining: ThreadText; separated: ThreadText; new_thread_id: string; reason: string })
  | (ThreadVersion & { action: "merge"; source_id: string; source_version: number; reason: string });

function path(worldId: string) {
  return `/api/live/worlds/${encodeURIComponent(worldId)}/loose-ends`;
}

export function listLooseEnds(worldId: string, signal: AbortSignal) {
  return apiFetch<Thread[]>(path(worldId), { signal, cache: "no-store" });
}

export function readLooseEnd(worldId: string, threadId: string, signal: AbortSignal) {
  return apiFetch<ThreadDetail>(`${path(worldId)}/${encodeURIComponent(threadId)}`, { signal, cache: "no-store" });
}

export function changeLooseEnd(worldId: string, command: LedgerCommand, signal: AbortSignal) {
  return apiFetch<ThreadDetail>(path(worldId), { method: "POST", body: JSON.stringify(command), signal, cache: "no-store" });
}

export type ScenePinTarget = { worldId: string; surface: "prep" | "run"; workId: string; sceneId: string };
export type ScenePin = { thread_id: string; title: string; cue: string };

function pinPath(target: ScenePinTarget) {
  return `${path(target.worldId)}/scene-pins/${target.surface}/${encodeURIComponent(target.workId)}/${encodeURIComponent(target.sceneId)}`;
}

export function listScenePins(target: ScenePinTarget, signal: AbortSignal) {
  return apiFetch<ScenePin[]>(pinPath(target), { signal, cache: "no-store" });
}

export function changeScenePin(target: ScenePinTarget, threadId: string, pinned: boolean, cue: string, signal: AbortSignal) {
  return apiFetch<ScenePin[]>(pinPath(target), {
    method: "POST", body: JSON.stringify({ thread_id: threadId, pinned, cue }), signal, cache: "no-store",
  });
}
