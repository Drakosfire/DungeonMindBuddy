import { isConversationBaseline } from "./conversationAdmission";
import {isConversationGraphWriteReceipt} from '../api/conversationLibraryApi';
import {matchesTerminalReply} from '../api/buildConstructionStream';
import {observeTurnDelivery} from './turnDelivery';
import {postWorldQuestion} from '../api/worldTurnApi';
import {getWorldTurnOutcome, LiveApiError} from '../api/liveApi';
import type {WorldQuestionRequest, SurfaceNativeWorkContextV1} from '../api/types';
import {isRulesAnswerContext, rulesAnswerDigestsBound} from '../rulesLookup/rulesAnswerProtocol';
import {canonical, exact} from '../shared/sourcePassageProtocol';
import {nativeTextDigest} from '../shared/nativeStatementAnswerProtocol';
import {isSurfaceNativeContext, isSurfaceNativeReceipt, isWorldPlanGraphExecution} from '../shared/surfaceNativeProtocol';
import {removeConversationRequest, saveConversationRequest} from './conversationRequestStorage';
import {withPendingTurnSlot} from './pendingTurnSlot';

const record = (value: unknown): value is Record<string, unknown> =>
  !!value && typeof value === 'object' && !Array.isArray(value);
const text = (value: unknown): value is string => typeof value === 'string' && !!value.trim();
const uuid = (value: unknown): value is string => text(value)
  && /^[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}$/i.test(value);

export function worldDiscussionWork(world: string, surface: 'plan'|'build') {
  return (work: unknown): work is Extract<SurfaceNativeWorkContextV1,{surface_id:'world'}> =>
    exact(work, ['surface_id','origin_surface_id','world_id']) && work.surface_id === 'world'
    && work.origin_surface_id === surface && work.world_id === world;
}

function sameConversation(request: WorldQuestionRequest, id: unknown): id is string {
  const expected = request.conversation_baseline.expected_active_conversation_id;
  return uuid(id) && (expected === null || expected === id);
}

/** A transport terminal alone never clears the pending request. */
export async function checkedWorldReply(request: WorldQuestionRequest, reply: unknown) {
  const world = request.owner_scope.world_id;
  const work = worldDiscussionWork(world, request.surface.surface_id);
  if (!matchesTerminalReply(request, reply) || !record(reply)
      || !record(reply.conversation) || !sameConversation(request, reply.conversation.conversation_id)
      || reply.conversation.turn_id !== request.turn_id || reply.conversation.client_thread_id !== request.client_thread_id
      || !record(reply.owner_scope) || reply.owner_scope.status !== 'resolved' || reply.owner_scope.kind !== 'world'
      || !record(reply.surface) || reply.surface.status !== 'resolved'
      || reply.client_work_state_reported !== request.client_work_state
      || !record(reply.primary_work) || reply.primary_work.status !== 'absent'
      || Object.entries(reply.primary_work).some(([key, value]) => key !== 'status' && value !== null)
      || reply.plan_proposal != null || reply.knowledge_context != null || reply.lore_save_review != null
      || !record(reply.answer) || reply.answer.status !== 'ok' || !text(reply.answer.text)) return null;
  const conversationId = reply.conversation.conversation_id;
  const answer = reply.answer.text;
  if (reply.schema === 'dmb_agent_turn_response_v1') {
    if (!uuid(reply.graph_write_root_turn_id) || !record(reply.graph) || reply.graph.status !== 'not_requested'
        || (reply.graph_write_receipt !== undefined && !isConversationGraphWriteReceipt(reply.graph_write_receipt))) return null;
    return {conversationId, answer};
  }
  const valid = (value: unknown) => isSurfaceNativeContext(value, work, isWorldPlanGraphExecution);
  let proposal: string | undefined;
  let context: unknown;
  if (reply.schema === 'dmb_agent_rules_turn_response_v1') {
    const rules = reply.rules_context;
    if (!isRulesAnswerContext(rules, answer, world, valid, {conversationId},
        value => record(value) && isSurfaceNativeReceipt(value.receipt, work)
          && isWorldPlanGraphExecution(value.execution) && value.execution.claimability === 'completed')
        || !await rulesAnswerDigestsBound(rules, answer)) return null;
    context = rules.base_context ?? rules.unclaimed_context;
  } else {
    if (reply.schema !== 'dmb_agent_turn_response_v2' || !valid(reply.plan_context)
        || reply.plan_context.completion?.schema !== 'dmb_surface_native_completion_v1'
        || reply.plan_context.completion.answer_segments.map(s => s.text).join('\n') !== answer) return null;
    const segments = reply.plan_context.completion.answer_segments;
    const offer = segments.find(s => s.kind === 'revision_offer');
    if (offer && (!request.message.includes(offer.author_quote) || request.working_text?.requested_change)) return null;
    const first = segments[0];
    if (!reply.plan_context.delivery_replay && segments.slice(1).every(s => s.kind === "limitation" && s.code === "partial_retrieval")
        && first?.kind === "proposal"
        && first.label === "invented_idea") proposal = first.text;
    context = reply.plan_context;
  }
  if (!record(context) || !record(context.receipt)) return null;
  const {context_receipt_sha256, ...payload} = context.receipt;
  const query = payload.native_query;
  if (!record(query) || (query.schema !== 'dmb_native_plan_query_unavailable_v1' && query.question !== request.message)
      || await nativeTextDigest(canonical(payload)) !== context_receipt_sha256) return null;
  return {conversationId, answer, proposal};
}

// Retain the message and recovery keys, excluding the private draft excerpt, per signed-in World until delivery or readback.
// This slot never grants a retry, an editor target or a document identity.
function worldQuestionSlot(account: string, world: string) {
  if (!text(account) || !text(world)) throw new Error('A signed-in World is required.');
  return 'dmb:world-question:v1:' + encodeURIComponent(account) + ':' + encodeURIComponent(world);
}

function isQuestion(value: unknown, world: string): value is WorldQuestionRequest {
  if (!exact(value, ['schema','client_thread_id','turn_id','conversation_baseline','surface','owner_scope',
      'primary_work','client_work_state','graph_request','graph_selection','message'])) return false;
  const baseline = value.conversation_baseline;
  const graph = value.graph_request;
  return value.schema === 'dmb_agent_turn_request_v1' && text(value.turn_id) && text(value.client_thread_id)
    && text(value.message) && value.primary_work === null && value.graph_selection === null
    && (value.client_work_state === 'none' || value.client_work_state === 'new_unsaved')
    && exact(value.surface, ['surface_id','instance_id']) && text(value.surface.instance_id)
    && (value.surface.surface_id === 'build' || value.surface.surface_id === 'plan')
    && exact(value.owner_scope, ['kind','world_id']) && value.owner_scope.kind === 'world' && value.owner_scope.world_id === world
    && isConversationBaseline(baseline)
    && exact(graph, ['mode','world_id','campaign_id','revision_pin','focus']) && graph.mode === 'world'
    && graph.world_id === world && graph.revision_pin === null && graph.campaign_id === null
    && exact(graph.focus, ['kind','session_id','campaign_id']) && graph.focus.kind === 'none'
    && graph.focus.session_id === null && graph.focus.campaign_id === null;
}

export type QuestionScope = {
  conversation: string | null;
  revision: number;
  truncated?: boolean;
  superseded?: (turn:string) => boolean;
  hasInstance?: (turn:string) => boolean;
};

function questionPrefix(account:string, world:string) {
  return 'dmb:world-question:v2:' + encodeURIComponent(account) + ':' + encodeURIComponent(world) + ':';
}

function questionKey(account:string, request:WorldQuestionRequest) {
  return questionPrefix(account,request.owner_scope.world_id) + encodeURIComponent(request.turn_id);
}

function matchingKey(account:string, request:WorldQuestionRequest) {
  const key = questionKey(account,request);
  return localStorage.getItem(key) === null ? worldQuestionSlot(account,request.owner_scope.world_id) : key;
}

function belongs(request:WorldQuestionRequest, scope:QuestionScope) {
  if (scope.superseded?.(request.turn_id)) return false;
  const baseline = request.conversation_baseline;
  if (baseline.expected_active_conversation_id) return baseline.expected_active_conversation_id === scope.conversation;
  // Before first acceptance there is no ID. After assignment, only the
  // original instance in this conversation can identify a returning turn.
  return scope.conversation === null ? baseline.expected_pointer_revision === scope.revision
    : scope.hasInstance?.(request.turn_id) === true;
}

export async function deliverWorldQuestion(account: string, request: WorldQuestionRequest & Pick<QuestionScope,'hasInstance'|'superseded'|'truncated'>,
  ...observers: Tail<Parameters<typeof postWorldQuestion>>) {
  const world = request.owner_scope.world_id;
  const key = questionKey(account,request);
  const {working_text, hasInstance, superseded, truncated, ...recovery} = request;
  const bytes = JSON.stringify(recovery);
  const original: unknown = JSON.parse(bytes);
  if (!isQuestion(original, world)) throw new Error('Invalid World question.');
  const baseline = request.conversation_baseline;
  // Only the sending tab holds this turn lock. Closing that tab releases
  // observers without a heartbeat or a status poll during healthy delivery.
  return navigator.locks.request(key, {}, async () => {
    const scope = {conversation:baseline.expected_active_conversation_id,
      revision:baseline.expected_pointer_revision,hasInstance,superseded,truncated};
    const isolated = await offPageCopies(account, world, scope);
    await withPendingTurnSlot(world, () => {
      const prior = storedQuestion(account, world, scope, isolated);
      if (prior?.status === 'stored' || localStorage.getItem(key) !== null)
        throw new Error('The previous question in this conversation is still pending.');
      saveConversationRequest(localStorage, key, bytes);
    });
    if (localStorage.getItem(key) !== bytes) throw new Error('The saved request changed.');
    let reply: unknown;
    try {
      reply = await postWorldQuestion(working_text ? {...original, working_text} : original, ...observers);
    } catch (error) {
      // Only the owner can prove this exact answer was never admitted. An
      // interrupted stream or an ordinary conflict still needs reconciliation.
      if (baseline.question_answer && error instanceof LiveApiError && error.status === 409
          && error.code === 'question_answer_stale') {
        await withPendingTurnSlot(world, () => removeConversationRequest(localStorage, key, bytes));
      }
      throw error;
    }
    const result = await checkedWorldReply(original, reply);
    if (!result) throw new Error('The reply could not be verified. Check the saved turn.');
    await withPendingTurnSlot(world, () => removeConversationRequest(localStorage, key, bytes));
    return result;
  });
}
type Tail<T extends unknown[]> = T extends [unknown, ...infer Rest] ? Rest : never;

/** Keep only the submitted identity and message. The server retains working text. */
export function storedQuestion(account:string, world:string, scope?:QuestionScope, isolated?:ReadonlyMap<string,string>) {
  for (const candidate of questionCopies(account, world, scope, isolated)) return candidate;
  return null;
}

// Snapshot key names once per pass. Read each value when reached, including
// after a peer-lock probe. A usable question takes precedence over damaged data.
function* questionCopies(account:string, world:string, scope?:QuestionScope, isolated?:ReadonlyMap<string,string>) {
  const prefix = questionPrefix(account,world);
  const keys = [worldQuestionSlot(account,world)];
  for (let i=0;i<localStorage.length;i++) {
    const key=localStorage.key(i);
    if (key?.startsWith(prefix) && !key.slice(prefix.length).includes(':')) keys.push(key);
  }
  let unreadable: {status:'unreadable'; key:string; bytes:string} | null = null;
  for (const key of keys) {
    const bytes = localStorage.getItem(key);
    if (bytes === null || isolated?.get(key) === bytes) continue;
    let request: unknown;
    try { request = JSON.parse(bytes); } catch { /* Preserve the unreadable copy below. */ }
    if (!isQuestion(request, world) || (key.startsWith(prefix) && key !== questionKey(account,request))) {
      unreadable = {status:'unreadable',key,bytes};
      continue;
    }
    if (!scope || belongs(request,scope)) yield {status:'stored', request, bytes, key} as const;
  }
  if (unreadable) yield unreadable;
}

// Missing from a partial transcript is ambiguous. A live peer publishes its
// envelope under its own lock. Probe without waiting or holding the World
// slot, then exclude only the exact bytes seen while the key was unowned.
export async function offPageCopies(account:string, world:string, scope?:QuestionScope) {
  const isolated = new Map<string,string>();
  if (!scope?.truncated || !navigator.locks) return isolated;
  // Both callers rescan after the probes so new keys and changed bytes
  // are checked before dispatch or recovery.
  for (const candidate of questionCopies(account, world, scope)) {
    if (candidate.status !== 'stored' || scope.hasInstance?.(candidate.request.turn_id)) break;
    const free = await navigator.locks.request(candidate.key, {ifAvailable:true},
      lock => !!lock && localStorage.getItem(candidate.key) === candidate.bytes);
    if (!free) break;
    isolated.set(candidate.key, candidate.bytes);
  }
  return isolated;
}

export function matchesPeerQuestion(account:string,world:string,key:string,bytes:string,scope?:QuestionScope) {
  let request: unknown;
  try { request = JSON.parse(bytes); } catch { return false; }
  return isQuestion(request,world) && (!scope || belongs(request,scope))
    && (key === questionKey(account,request) || key === worldQuestionSlot(account,world));
}

export function observesQuestion(account:string,world:string,key:string|null) {
  return !key || key === worldQuestionSlot(account,world) || key.startsWith(questionPrefix(account,world));
}

export async function recoverWorldQuestion(account: string, world: string, signal?: AbortSignal,
  stored = storedQuestion(account,world)) {
  if (stored?.status !== 'stored') return stored;
  const {request, bytes, key} = stored;
  const conversation = request.conversation_baseline.expected_active_conversation_id;
  const state = await observeTurnDelivery(request, conversation, () => localStorage.getItem(key) === bytes, signal);
  if (!state) return {status:'unseen',request} as const;
  if (state.status === 'accepted' || state.status === 'running')
    return {status:'pending',request,revision:Number(state.revision),conversationId:state.conversation_id} as const;
  if (!state.graph_write && state.status === 'abandoned') return {status:'failed',request} as const;
  if (!state.graph_write && state.status === 'expired')
    return {status:'unconfirmed',request} as const;
  if (state.status !== 'completed' && !(state.graph_write ? state.status === 'effect_uncertain'
      : state.status === 'failed' || state.status === 'interrupted')) throw new Error('Unknown delivery state.');
  signal?.throwIfAborted();
  const result = await getWorldTurnOutcome(world, request.turn_id, state.conversation_id, {signal});
  if (record(result) && result.status === 'unseen') return {status: 'unseen', request} as const;
  const turn = record(result) && result.status === 'found' ? result.saved_turn : null;
  if (!record(turn) || turn.turn_id !== state.turn_id || turn.conversation_id !== state.conversation_id
      || turn.schema !== 'dmb_saved_turn_v1' || turn.world_id !== world
      || !sameConversation(request, turn.conversation_id) || turn.client_turn_id !== request.turn_id
      || turn.user_text !== request.message || !uuid(turn.turn_id)
      || !record(turn.provenance) || turn.provenance.world_id !== world
      || turn.provenance.surface_id !== request.surface.surface_id
      || turn.provenance.surface_instance_id !== request.surface.instance_id
      || !record(turn.provenance.primary_work) || turn.provenance.primary_work.resolution !== 'absent')
    throw new Error('The saved reply does not match this World question.');
  if ((turn.provenance.direct_graph_write === true) !== state.graph_write)
    throw new Error('Operation owner changed during recovery.');
  if (turn.status === 'checking' || turn.status === 'running' || turn.status === 'accepted'
      || (turn.status === 'unconfirmed' && turn.revision !== state.revision))
    return {status:'pending',request,revision:Number(state.revision),conversationId:turn.conversation_id} as const;
  if (turn.provenance.direct_graph_write === true) {
    // Local commands have no provider execution. The stored instance binds
    // the per-message client thread, and the durable turn owns both records.
    if (turn.provenance.graph_write_root_turn_id !== turn.turn_id
        || request.client_thread_id !== turn.provenance.surface_instance_id
        || request.turn_id !== request.client_thread_id
        || (turn.graph_write_receipt !== undefined && !isConversationGraphWriteReceipt(turn.graph_write_receipt)))
      throw new Error('The saved Graph operation does not match this command.');
    if (turn.status === 'unconfirmed' && state.status === 'effect_uncertain')
      return {status:'unconfirmed',request} as const;
  } else if (turn.client_thread_id !== request.client_thread_id) {
    throw new Error('The saved reply does not match this World question.');
  }
  if (turn.status === 'failed' || turn.status === 'interrupted') return {status: 'failed', request} as const;
  if (turn.status !== 'completed' || !text(turn.assistant_text)) throw new Error('Incomplete saved reply.');
  await withPendingTurnSlot(world, () => {
    signal?.throwIfAborted();
    return removeConversationRequest(localStorage, key, bytes);
  });
  return {status: 'completed', conversationId: turn.conversation_id, turnId: turn.turn_id, answer: turn.assistant_text} as const;
}

export function forgetWorldQuestion(account: string, request: WorldQuestionRequest, current?: (key: string) => boolean) {
  const world = request.owner_scope.world_id;
  return withPendingTurnSlot(world, () => {
    const key = matchingKey(account, request);
    return (!current || current(key)) && removeConversationRequest(localStorage, key, JSON.stringify(request));
  });
}


export function retainUnreadableQuestion(world: string, key:string, bytes: string) {
  return withPendingTurnSlot(world, () => {
    if (localStorage.getItem(key) !== bytes) return false;
    saveConversationRequest(localStorage, key + ':retained:' + crypto.randomUUID(), bytes);
    return removeConversationRequest(localStorage, key, bytes);
  });
}
