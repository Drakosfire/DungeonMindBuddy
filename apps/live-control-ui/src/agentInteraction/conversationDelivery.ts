import {isSelectedPassage} from "../api/selectedPassage";
import {worldTurnIdempotencyKey} from "../shared/worldTurnIdempotencyKey";
import {guestBuildActive} from "../guestWorld/guestBuildSession";
import {apiFetch, getWorldTurnOutcome} from "../api/liveApi";
import {matchesTerminalReply, type DiscussionRequest} from "../api/buildConstructionStream";
import {postSavedDiscussion} from "../api/worldTurnApi";
import {accentPreview,buildSuggestionBasis,suggestionBasis,isConversationGraphWriteReceipt,isPreparedRoster,isDocumentReversal,isSavedDocument,isSavedLooseEnd,isSavedPassage,validQuestion,validSavedStatblocks} from "../api/conversationLibraryApi";
import {readSavedCitationPreview} from "../api/savedCitationPreview";
import {authoredReferences,isAuthoredReferences} from "./authoredGraphReferences";
import {isConversationLifecycle} from "../api/types";
import {LiveApiError} from "../api/liveTransport";
import {decodeRetryContext} from "../api/conversationRetryApi";
import {QuestionUnavailable, RetryUnavailable} from "./conversationController";
import type {Delivery, SavedReply, Submit} from "./conversationController";

const record = (v: unknown): v is Record<string, unknown> =>
  !!v && typeof v === "object" && !Array.isArray(v);
const uuid = (v: unknown): v is string => typeof v === "string"
  && /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(v);
const positive = (v: unknown): v is number => typeof v === "number" && Number.isSafeInteger(v) && v > 0;

function requestFor({message, world, baseline}: Delivery): DiscussionRequest {
  return {
    schema:"dmb_agent_turn_request_v1", turn_id:message.key, client_thread_id:message.key,
    surface:{surface_id:message.origin.surface, instance_id:message.origin.instance},
    owner_scope:{kind:"world", world_id:world},
    ...(message.references?.length && {authored_references:authoredReferences([...message.references])}),
    ...(message.origin.lineup && !message.questionAnswer && !message.retryDiscussion && !message.references?.length
      && {saved_lineup:message.origin.lineup}),
    ...(message.origin.saved && {origin_work:message.origin.saved}),
    ...(message.passage && {working_text:{title:message.passage.title, text:"", selection:message.passage.text,
      truncated:false}}),
    ...(message.origin.pendingScene && {pending_scene:message.origin.pendingScene}),
    primary_work:null, client_work_state:message.passage ? "new_unsaved" : "none", message:message.text,
    graph_request:{mode:"world", world_id:world, campaign_id:null, revision_pin:null,
      focus:{kind:"none", campaign_id:null, session_id:null}},
    graph_selection:null, conversation_baseline:baseline,
  };
}

// The server verifies the scoped idempotency digest against the retained client
// identity. Match that original identity, never transcript position or wording.
export type DiscussionLookup = Pick<Delivery, "account" | "world" | "baseline"> & {
  message: Pick<Delivery["message"], "key" | "origin" | "passage"> & {text?: string};
};

export function decodeDiscussion(delivery: DiscussionLookup, saved: unknown): SavedReply {
  const {message, world, baseline} = delivery;
  const expected = baseline.expected_active_conversation_id;
  if (!record(saved) || saved.schema !== "dmb_saved_turn_v1" || saved.world_id !== world
      || saved.client_turn_id !== message.key || saved.client_thread_id !== message.key
      || !uuid(saved.turn_id) || !uuid(saved.idempotency_key) || !uuid(saved.conversation_id)
      || (expected !== null && saved.conversation_id !== expected)
      || !positive(saved.sequence) || !positive(saved.revision)
      || !isConversationLifecycle(saved.status) || typeof saved.user_text !== "string" || !saved.user_text.trim()
      || (message.text !== undefined && saved.user_text !== message.text)
      || !record(saved.trace_ref) || saved.trace_ref.turn_id !== saved.turn_id
      || !Array.isArray(saved.attachments) || !saved.attachments.every(record)
      || !record(saved.provenance) || saved.provenance.world_id !== world
      || saved.provenance.surface_id !== message.origin.surface
      || saved.provenance.surface_instance_id !== message.origin.instance
      || saved.provenance.surface_resolution !== "resolved"
      || !record(saved.provenance.primary_work) || saved.provenance.primary_work.resolution !== "absent"
      || !(saved.assistant_text === null || typeof saved.assistant_text === "string")
      || (saved.status === "completed" && !saved.assistant_text?.trim()))
    throw new Error("Saved discussion identity or content mismatch.");
  const {direct_graph_write:direct,graph_write_root_turn_id:root,capability_reply:capability} = saved.provenance;
  const graph = saved.graph_write_receipt;
  const reversal = saved.document_reversal;
  if (reversal !== undefined && (baseline.question_answer || !isDocumentReversal(reversal,saved)))
    throw new Error("Invalid document reversal.");
  const documentLink = saved.saved_document;
  if (documentLink !== undefined && (saved.status !== "completed" || !isSavedDocument(documentLink,saved)))
    throw new Error("Invalid saved document.");
  const passage = saved.saved_passage;
  const looseEnd = saved.saved_loose_end;
  const roster = saved.prepared_roster;
  const accent = accentPreview(saved);
  if (roster !== undefined && !isPreparedRoster(roster,saved))
    throw new Error("Invalid saved combat preparation.");
  if (looseEnd !== undefined && !isSavedLooseEnd(looseEnd, saved))
    throw new Error("Invalid saved Loose Ends action.");
  if ((direct != null || root != null) && (direct !== true || root !== saved.turn_id || capability != null))
    throw new Error("Unexpected operation identity.");
  if (graph !== undefined && (saved.status !== "completed" || direct !== true || passage !== undefined
      || !isConversationGraphWriteReceipt(graph,saved.provenance)))
    throw new Error("Invalid saved Graph receipt.");
  if (passage !== undefined && (saved.status !== "completed" || direct != null || !isSavedPassage(passage,saved)))
    throw new Error("Invalid saved passage.");
  const {user_question:question,previous_question:previous} = saved;
  if (question !== undefined && (saved.status !== "completed" || capability !== true || passage !== undefined
      || !validQuestion(question,saved.turn_id)))
    throw new Error("Invalid saved question.");
  if (baseline.question_answer && (graph || question || passage || roster || documentLink || looseEnd) && previous === undefined)
    throw new Error("Missing question transition.");
  if (previous !== undefined && (saved.status !== "completed" || (direct !== true && capability !== true)
      || !uuid(previous) || previous === saved.turn_id
      || (baseline.question_answer && previous !== baseline.question_answer.question_turn)))
    throw new Error("Invalid question transition.");
  let retryDetails:Pick<SavedReply,"retry_context"|"retry_lineage"> = {};
  const retry=baseline.retry_discussion;
  try {
    const context=decodeRetryContext(saved.retry_context ?? null,world,saved.conversation_id,saved.turn_id);
    if (context && context.revision!==saved.revision) throw new Error("Retry revision differs from this reply.");
    if (retry && (!context || context.predecessor_id!==retry.turn_id || direct || capability))
      throw new Error("Unexpected retry predecessor.");
    const edge=saved.retry_lineage;
    if (edge != null || context?.predecessor_id || context?.successor_id) {
      if (!record(edge) || !context || (!context.predecessor_id && !context.successor_id)
        || edge.root_id!==context.root_id || edge.ordinal!==context.ordinal
        || edge.predecessor_id!==context.predecessor_id || edge.successor_id!==context.successor_id)
        throw new Error("Inconsistent retry lineage.");
      const {root_id,ordinal,predecessor_id,successor_id}=context;
      retryDetails={retry_lineage:{root_id,ordinal,predecessor_id,successor_id}};
    }
    if (context && !direct && !capability) retryDetails={...retryDetails,retry_context:context};
  } catch (error) {
    // Optional history metadata cannot veto a separately verified ordinary answer.
    if (retry) throw error;
    retryDetails={};
  }
  let suggestion:SavedReply["suggestion"];
  if (message.origin.surface==="plan" && saved.status==="completed" && typeof saved.assistant_text==="string"
      && !direct && !capability && !retry) {
    const base={turn_id:saved.turn_id, idempotency_key:saved.idempotency_key, sequence:saved.sequence,
      revision:saved.revision,user_text:saved.user_text,assistant_text:saved.assistant_text};
    const actions=saved.attachments.filter(row=>row.kind==="action" && row.family==="plan_authoring");
    const [action]=actions;
    if (actions.length===1 && action.turn_id===saved.turn_id && uuid(action.action_id)) {
      if ((saved.plan_review_state==="applied" || saved.plan_review_state==="discarded")
          && !("plan_suggestion_id" in saved) && !("plan_suggestion_basis" in saved)) {
        suggestion={...base,plan_review_state:saved.plan_review_state};
      } else if (!("plan_review_state" in saved) && saved.plan_suggestion_id===action.action_id
          && suggestionBasis(saved.plan_suggestion_basis,world)) {
        suggestion={...base,plan_suggestion_id:action.action_id,plan_suggestion_basis:saved.plan_suggestion_basis};
      }
    }
  }
  const excerpts=saved.attachments.filter(row=>row.kind==="selected_passage");
  const selectedPassage=excerpts.length===1 && isSelectedPassage(excerpts[0].value) ? excerpts[0].value : undefined;
  if (message.passage && saved.status==="completed"
      && (selectedPassage?.text!==message.passage.text || selectedPassage.title!==message.passage.title))
    throw new Error("The saved reply differs from the attached selection.");
  const selections=saved.attachments.filter(row=>row.kind==="authored_references");
  const references=selections.length===1 ? selections[0].value : undefined;
  const actions=saved.attachments.filter(row=>row.kind==="action");
  const [drafts]=actions;
  const basis=saved.build_suggestion_basis;
  const original=message.origin.saved?.work;
  const build:SavedReply["build"]=message.origin.surface==="build" && saved.status==="completed"
    && !direct && !capability && !retry && actions.length===1 && drafts.family==="build_authoring"
    && drafts.turn_id===saved.turn_id && drafts.action_id===saved.idempotency_key
    && saved.build_suggestion_id===saved.idempotency_key && buildSuggestionBasis(basis)
    && original?.kind==="build" && original.object_id===basis.object_id
    && original.expected_revision===basis.expected_revision && original.expected_content_sha256===basis.expected_content_sha256
    ? {action:saved.idempotency_key,turn:saved.turn_id,revision:saved.revision,documentId:basis.object_id,
       pageRevision:String(basis.expected_revision),contentSha256:basis.expected_content_sha256} : undefined;
  const count=saved.status==="completed" && !direct && !capability && !suggestion
    && actions.length===1 && drafts.family==="chat_drafts" && drafts.turn_id===saved.turn_id
    && positive(drafts.draft_count) && drafts.draft_count<=128 ? drafts.draft_count : undefined;
  return {
    ...retryDetails,
    ...(isAuthoredReferences(references,world) && {authored_references:references}),
    ...(selectedPassage && {selected_passage:selectedPassage}),
    ...(saved.build_chat_only===true && !documentLink && !passage && !reversal && !direct && !capability && saved.status==="completed" && !actions.length && {build_chat_only:true as const}),
    ...(accent && {accent_preview:accent}),
    ...(count && {conversation_draft_count:count}),
    ...(suggestion && {suggestion}),
    ...(build && {build}),
    ...(saved.status === "completed" && validSavedStatblocks(saved.saved_statblocks,world)
      && {saved_statblocks:saved.saved_statblocks}),
    ...(saved.status === "completed" && saved.citation_preview != null && {
      citation_preview:readSavedCitationPreview(saved.citation_preview,world,message.origin.surface,saved.assistant_text),
    }),
    ...(question && {user_question:question}),
    ...(previous && {previous_question:previous}),
    ...(graph && {graph_write_receipt:graph}),
    ...(documentLink && {saved_document:documentLink}),
    ...(reversal && {document_reversal:reversal}),
    ...(passage && {saved_passage:passage}),
    ...(looseEnd && {saved_loose_end:looseEnd}),
    ...(roster && {prepared_roster:roster}),
    world, conversation:saved.conversation_id, key:message.key, turn:saved.turn_id,
    sequence:saved.sequence, revision:saved.revision, status:saved.status,
    origin:message.origin, text:saved.user_text, answer:saved.status === "completed" ? saved.assistant_text : null,
    // Opaque for display specialists. No attachment grants execution authority.
    attachments:saved.attachments,
  };
}

// A typed pointer conflict still needs an exact lookup. A prior delivery
// with this key may already have a durable result.
export class ConversationChanged extends Error {}

export type ScopeCheck = (account: string, world: string) => boolean;

function check(delivery: DiscussionLookup, current: ScopeCheck, signal: AbortSignal) {
  signal.throwIfAborted();
  if (guestBuildActive() || !current(delivery.account, delivery.world)) throw new Error("Conversation scope retired.");
}

/** The only recovery operation here is an exact GET. An unseen result cannot authorize a POST. */
export async function readDiscussion(delivery: DiscussionLookup, current: ScopeCheck, signal: AbortSignal) {
  check(delivery, current, signal);
  const result = await getWorldTurnOutcome(delivery.world, delivery.message.key,
    delivery.baseline.expected_active_conversation_id, {signal});
  check(delivery, current, signal);
  if (record(result) && result.status === "unseen" && Object.keys(result).length===1) return null;
  if (!record(result) || result.status !== "found") throw new Error("Invalid discussion outcome.");
  return decodeDiscussion(delivery, result.saved_turn);
}

async function replyToDraft(delivery:Delivery, event:Record<string,unknown>, signal:AbortSignal, verify:()=>void) {
  const {message:{origin,key}, world, draftReader:reader} = delivery;
  if (!reader || event.client_turn_id !== key || event.world_id !== world
      || event.surface_id !== origin.surface || event.instance_id !== origin.instance
      || !uuid(event.request_id) || !uuid(event.turn_id) || !positive(event.attempt)) return;
  verify();
  if (event.purpose==="plan_authoring" || event.purpose==="build_authoring") {
    const {target,idempotency_key,purpose}=event;
    const build=purpose==="build_authoring";
    const surface=build ? "build" : "plan";
    const boundary=record(target) && target.saved_boundary===true;
    const placement=build ? (boundary ? reader.savedBoundary : reader.build) : reader.authoring;
    const {expected_active_conversation_id:active,expected_pointer_revision:pointer}=delivery.baseline;
    const work=origin.saved?.work;
    let capture=null;
    try {
      if (origin.surface===surface && placement && work?.kind===surface && record(target)
          && target.document_id===work.object_id && target.revision===work.expected_revision
          && target.content_sha256===work.expected_content_sha256
          && uuid(target.conversation_id) && (active===null || active===target.conversation_id)
          && positive(target.pointer_revision) && target.pointer_revision===pointer+(active===null?1:0)
          && uuid(idempotency_key) && idempotency_key===await worldTurnIdempotencyKey(world,key)) {
        verify();
        capture=await placement.read(origin,{conversationId:target.conversation_id,
          pointerRevision:target.pointer_revision,idempotencyKey:idempotency_key},verify);
        if (capture && !placement.current(origin)) capture=null;
      }
    } catch { capture=null; }
    verify();
    const body=JSON.stringify({client_turn_id:key,request_id:event.request_id,turn_id:event.turn_id,
      attempt:event.attempt,surface_id:origin.surface,instance_id:origin.instance,
      purpose,draft:null,[build ? "build" : "authoring"]:capture});
    await apiFetch<void>("/api/live/agent/worlds/"+encodeURIComponent(world)+"/conversation/draft-reply",
      {method:"POST",signal,body},async()=>undefined,()=>{
        verify();
        if (capture && !placement?.current(origin)) throw new Error("Editor selection retired.");
      });
    return;
  }
  if (event.purpose==="saved_scene") {
    if (!origin.pendingScene || origin.surface!=="plan" || !reader.receipt) return;
    // A bounded wait only for this selected action. Never open the draft reader.
    const deadline=performance.now()+4000;
    let receipt;
    do {
      verify();
      receipt=reader.receipt(origin);
      if (receipt!==undefined) break;
      await new Promise(resolve=>setTimeout(resolve,50));
    } while(performance.now()<deadline);
    verify();
    const saved_scene=receipt ?? null;
    const body=JSON.stringify({client_turn_id:key,request_id:event.request_id,turn_id:event.turn_id,
      attempt:event.attempt,surface_id:origin.surface,instance_id:origin.instance,
      purpose:"saved_scene",draft:null,saved_scene});
    await apiFetch<void>("/api/live/agent/worlds/"+encodeURIComponent(world)+"/conversation/draft-reply",
      {method:"POST",signal,body},async()=>undefined,()=>{
        verify();
        if (saved_scene && JSON.stringify(reader.receipt?.(origin))!==JSON.stringify(saved_scene))
          throw new Error("Card save retired.");
      });
    return;
  }
  if (event.purpose!==undefined && event.purpose!=="draft") return;
  let draft = null;
  try {
    const value = reader.current(origin) ? reader.read() : null;
    if (value && reader.current(origin) && !("requested_change" in value)) {
      const {title, text, selection, truncated} = value;
      if (typeof title === "string" && typeof text === "string" && typeof selection === "string"
          && typeof truncated === "boolean" && title.length <= 1024 && text.length <= 16000
          && selection.length <= 8000 && [...title].length <= 512 && [...text].length <= 8000
          && [...selection].length <= 4000) draft = {title,text,selection,truncated};
    }
  } catch { /* A retired or unavailable editor contributes no private text. */ }
  verify();
  const body = JSON.stringify({client_turn_id:key,request_id:event.request_id,turn_id:event.turn_id,
    attempt:event.attempt,surface_id:origin.surface,instance_id:origin.instance,draft});
  await apiFetch<void>("/api/live/agent/worlds/"+encodeURIComponent(world)+"/conversation/draft-reply",
    {method:"POST",signal,body}, async () => undefined, () => {
      verify();
      if (draft && !reader.current(origin)) throw new Error("Draft scope retired.");
    });
}

/** Signed-in World discussion. The guest path never requests saved-turn access. */
export function discussionTransport(current: ScopeCheck, stream = true): Submit {
  return async (delivery, signal, preview, observe) => {
    const request = requestFor(delivery);
    const verify = () => check(delivery, current, signal);
    verify();
    let text = "";
    const onDraft = stream && delivery.draftReader ? (event:Record<string,unknown>,open:()=>boolean) => {
      void replyToDraft(delivery,event,signal,() => {
        if (!open()) throw new Error("Draft read expired.");
        verify();
      }).catch(() => { /* The writer continues on its own deadline. */ });
    } : undefined;
    try {
      const result = await postSavedDiscussion(request, signal, verify, stream ? event => {
        verify();
        if (event.kind === "context_ready") observe?.(event);
        if (event.kind !== "text") return;
        text += event.text;
        preview(text);
      } : undefined,onDraft,stream && observe ? frames => {
        verify();
        observe({kind:"retrieval",frames});
      } : undefined);
      verify();
      if (!record(result) || !matchesTerminalReply(request, result) || !record(result.conversation))
        throw new Error("Unexpected discussion response.");
      const saved = decodeDiscussion(delivery, result.saved_turn);
      const matchesAnswer = result.schema === "dmb_saved_discussion_terminal_v1"
        ? !("answer" in result)
        : record(result.answer) && saved.answer === result.answer.text;
      if (saved.conversation !== result.conversation.conversation_id
          || saved.status !== "completed" || !matchesAnswer)
        throw new Error("The response differs from the saved answer.");
      return saved;
    } catch (error) {
      verify();
      // Only an explicit admission refusal rules out dispatch. Lost replies still use exact recovery.
      if (!text && delivery.baseline.retry_discussion && error instanceof LiveApiError
          && [403,404,409].includes(error.status) && error.code==="discussion_retry_unavailable")
        throw new RetryUnavailable();
      if (delivery.baseline.question_answer && error instanceof LiveApiError) {
        if (error.status === 409 && error.code === "question_answer_stale") throw new QuestionUnavailable("stale");
        if (error.status === 403 && error.code === "question_denied") throw new QuestionUnavailable("denied");
      }
      if (!text && error instanceof LiveApiError && error.status===409 && error.code==="conversation_changed")
        throw new ConversationChanged();
      const found = await readDiscussion(delivery, current, signal);
      if (!found) throw error;
      return found;
    }
  };
}
