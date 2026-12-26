import { apiFetch } from "../../api/liveTransport";
import type { HistoricalEvidence } from "./historyScopeApi";
import type { ScenePinTarget } from "./looseEndsApi";

export type OpportunityScene = ScenePinTarget & { sourceRevision: string | number };
export type Opportunity = {
  title: string;
  why_now: string;
  idea: string;
  evidence: HistoricalEvidence[];
  tracked_thread_id: string | null;
};
export type Suggestions = { scene_title: string | null; reviewed_recaps: number; suggestions: Opportunity[] };
export type IdeaCue = { cue_id: string; title: string; cue: string };

function worldPath(worldId: string) {
  return "/api/live/worlds/" + encodeURIComponent(worldId) + "/loose-ends";
}

function scenePath(target: ScenePinTarget) {
  return worldPath(target.worldId) + "/scene-pins/" + target.surface + "/" +
    encodeURIComponent(target.workId) + "/" + encodeURIComponent(target.sceneId) + "/ideas";
}

export function suggestOpportunities(worldId: string, focus: string, scene: OpportunityScene | undefined, signal: AbortSignal) {
  return apiFetch<Suggestions>(worldPath(worldId) + "/opportunities", {
    method: "POST", cache: "no-store", signal,
    body: JSON.stringify({ focus, scene: scene ? {
      surface: scene.surface, work_id: scene.workId, scene_id: scene.sceneId, source_revision: scene.sourceRevision,
    } : null }),
  });
}

export function listIdeaCues(target: ScenePinTarget, signal: AbortSignal) {
  return apiFetch<IdeaCue[]>(scenePath(target), { cache: "no-store", signal });
}

export function pinIdeaCue(target: ScenePinTarget, cue: IdeaCue, signal: AbortSignal) {
  return apiFetch<IdeaCue[]>(scenePath(target), { method: "POST", cache: "no-store", body: JSON.stringify(cue), signal });
}

export function unpinIdeaCue(target: ScenePinTarget, id: string, signal: AbortSignal) {
  return apiFetch<IdeaCue[]>(scenePath(target) + "/" + encodeURIComponent(id), { method: "DELETE", cache: "no-store", signal });
}
