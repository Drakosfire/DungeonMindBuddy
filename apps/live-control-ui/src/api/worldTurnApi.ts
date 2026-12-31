import { guestBuildActive } from "../guestWorld/guestBuildSession";
import { apiFetch, worldTurnStreamError } from "./liveApi";
import { readBuildConstructionStream, matchesTerminalReply, ConstructionStreamError,
  type BuildObjectConstructionProgress, type RetrievalObserver, type BuildReplyEvent, type DiscussionRequest, type StreamedWorldTurn } from "./buildConstructionStream";
import type { WorldPlanAgentTurnRequestV1, WorldPlayAgentTurnRequestV1, WorldPlanAgentTurnResponse,
  WorldQuestionRequest, WorldBuildAgentTurnRequestV1 } from "./types";

interface WorldReplyTransportObserver {
  onDispatch?: () => void;
  onTerminal?: () => void;
  onDraft?: (event:Record<string,unknown>,open:()=>boolean) => void;
}

export function postWorldQuestion(
  request: WorldQuestionRequest,
  onRetrieval: RetrievalObserver,
  onReply?: (event: BuildReplyEvent) => void,
  observer?: WorldReplyTransportObserver,
): Promise<unknown> {
  return postWorldConversationTurn(request, undefined, onReply, onRetrieval, observer);
}

export function continueWorldTurn(request: StreamedWorldTurn,
  continuation: {conversation_id:string; turn_id:string; revision:number}, signal: AbortSignal) {
  const original = {...request, continuation};
  return postWorldConversationTurn(original, undefined, () => undefined, () => undefined, undefined, signal);
}

export function postWorldPlanAgentTurn(
  request: WorldPlanAgentTurnRequestV1,
  onRetrieval?: RetrievalObserver,
  observer?: WorldReplyTransportObserver,
  onReply?: (event: BuildReplyEvent) => void,
): Promise<WorldPlanAgentTurnResponse> {
  return postWorldConversationTurn(request, undefined, onReply, onRetrieval, observer);
}

export function postWorldPlayAgentTurn(
  request: WorldPlayAgentTurnRequestV1,
  onRetrieval?: RetrievalObserver,
  observer?: WorldReplyTransportObserver,
  onReply?: (event: BuildReplyEvent) => void,
): Promise<WorldPlanAgentTurnResponse> {
  return postWorldConversationTurn(request, undefined, onReply, onRetrieval, observer);
}

export async function postWorldBuildAgentTurn(
  request: WorldBuildAgentTurnRequestV1,
  onProgress?: (progress: BuildObjectConstructionProgress) => void,
  onReply?: (event: BuildReplyEvent) => void,
  onRetrieval?: RetrievalObserver,
  observer?: WorldReplyTransportObserver,
): Promise<WorldPlanAgentTurnResponse> {
  return postWorldConversationTurn(request, onProgress, onReply, onRetrieval, observer);
}

export function postSavedDiscussion(request: DiscussionRequest, signal: AbortSignal,
  onDispatch: () => void, onReply?: (event: BuildReplyEvent) => void,
  onDraft?: WorldReplyTransportObserver["onDraft"], onRetrieval?: RetrievalObserver): Promise<unknown> {
  if (guestBuildActive()) throw new Error("Saved replies require a signed-in World.");
  return postWorldConversationTurn<unknown>(request, undefined, onReply, onRetrieval, {onDispatch,onDraft}, signal, true);
}

async function postWorldConversationTurn<Result = WorldPlanAgentTurnResponse>(
  request: StreamedWorldTurn | DiscussionRequest,
  onProgress: (progress: BuildObjectConstructionProgress) => void = () => undefined,
  onReply?: (event: BuildReplyEvent) => void,
  onRetrieval?: RetrievalObserver,
  observer?: WorldReplyTransportObserver,
  signal?: AbortSignal,
  saved = false,
): Promise<Result> {
  const preference = saved ? {
    Prefer: "return=saved-turn",
    "X-Buddy-Saved-Discussion": "compact-v1",
    "X-Buddy-Loose-Ends": "1",
  } : undefined;
  if ((!onRetrieval && !(saved && onReply) && request.primary_work?.kind !== "build")
    || (guestBuildActive() && (import.meta.env.VITE_HOSTED_GUEST_BUDDY === "1"
      || import.meta.env.VITE_HOSTED_GUEST_PLAN_BUDDY === "1"
      || import.meta.env.VITE_HOSTED_GUEST_PLAY_BUDDY === "1"))) {
    const result = await apiFetch<Result>("/api/live/agent/turn", {
      method: "POST", body: JSON.stringify(request), signal, ...(preference && {headers:preference}),
    }, undefined, observer?.onDispatch);
    if (observer?.onTerminal && matchesTerminalReply(request, result)) {
      try { observer.onTerminal(); } catch { /* Observation only. */ }
    }
    return result;
  }
  try{
    return await apiFetch<Result>("/api/live/agent/turn",
      {method:"POST",body:JSON.stringify(request),signal,headers: {
        ...preference,
        ...(observer?.onDraft ? {"X-Buddy-Draft-Stream":"1"} : {}),
        ...(onReply && (request.primary_work?.kind === "plan" || request.primary_work?.kind === "build") ? {"X-Buddy-Activity-Stream": "1"} : {}),
        Accept:"text/event-stream", ...(onReply ? {"X-Buddy-Reply-Stream": "1"} : {}),
        ...((onRetrieval || saved) ? {"X-Buddy-Retrieval-Stream": "1"} : {}),
      }},
      (response,assertCurrent)=>readBuildConstructionStream<Result>(response,request,onProgress,assertCurrent,onReply,onRetrieval,observer?.onTerminal,observer?.onDraft), observer?.onDispatch);
  }catch(reason){
    if(reason instanceof ConstructionStreamError){
      throw worldTurnStreamError(reason);
    }
    throw reason;
  }
}
