import {isSelectedPassage,type SelectedPassage} from "./selectedPassage";
import {discussionSurfaces,isConversationLifecycle} from './types';
export type SavedStatblockPdfSources = {
  scope: import('./nativeGraphInspection').InspectionPin;
  support: { assertion_id: string; evidence_ref_id: string }[];
};
import {readSavedCitationPreview,type SavedCitationPreview} from './savedCitationPreview';
import type {AuthoredReferenceInput,ConversationQuestions} from './types';
import {isCollaboration, isContextualChoiceRequests} from '../shared/sourcePassageProtocol';
import {isAuthoredReferences} from '../agentInteraction/authoredGraphReferences';
import type {ObserveHistoryStep} from '../agentInteraction/browserReplyTiming';
import {decodeRetryContext,type TurnRetryContext} from './conversationRetryApi';
import {authenticatedApiFetch,historyRequestHeader,LiveApiError} from './liveApi';
export interface ConversationSummary{conversation_id:string;world_id:string;title:string;name_revision:number;status:'active'|'archived'|'trashed';library_archived?:boolean;turn_count:number;created_at:string;updated_at:string}
export type ConversationLibraryFilter='all'|'recent'|'archived'|'explicitly_archived'|'trashed';
export interface LibraryPage{schema:'dmb_conversation_library_v1';world_id:string;status:ConversationLibraryFilter;items:ConversationSummary[];next_before:string|null}
export interface LibraryObjectSource{world_id:string;conversation_id:string;turn_id:string;document_id:string;surface_id:'build'|'plan'}
export type LibraryReplyObject=((ConversationQuestions & {continuations?:string[]})|{kind:'page_object';object_kind:'plan'|'connected_page'|'relationship'}
 |{kind:'build_graph_reference'|'build_image_move';placement_sha256:string})&{source:LibraryObjectSource};
export interface LibraryTurn{selected_passage?:SelectedPassage;authored_references?:AuthoredReferenceInput;turn_id:string;sequence:number;status:string;user_text:string;assistant_text:string|null;reply_object:LibraryReplyObject|null;retry_context:TurnRetryContext|null}
export interface LibraryTurns{schema:'dmb_conversation_library_turns_v3';world_id:string;conversation_id:string;turns:LibraryTurn[];next_before_sequence:number|null}
const uuid=(v:unknown):v is string=>typeof v==='string'&&/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(v);
function isInverse(value: unknown): value is import('./types').InverseReceipt {
  const undo = value as Record<string, unknown>;
  return exactObject(value, ['operation_id','receipt']) && uuid(undo.operation_id)
    && typeof undo.receipt === 'string' && Boolean(undo.receipt.trim());
}

function isChange(value: unknown): value is import('./types').VerifiedChange {
  const change = value as Record<string, unknown>;
  const undone = Object.hasOwn(value ?? {}, 'undo');
  return exactObject(value, ['before','after', ...(undone ? ['undo'] : [])])
    && (!undone || isInverse(change.undo))
    && (change.before === null || typeof change.before === 'string')
    && typeof change.after === 'string' && Boolean(change.after.trim()) && change.before !== change.after;
}

export async function undoSavedAction(world: string, conversation: string, turn: string) {
  const value = await read(path(world) + '/' + encodeURIComponent(conversation)
    + '/turns/' + encodeURIComponent(turn) + '/undo', {method: 'POST'});
  if (!exactObject(value, ['turn_id','undo']) || value.turn_id !== turn || !isInverse(value.undo))
    throw new Error('Could not verify Undo.');
  return value.undo;
}

export interface DocumentReversal {
  turn_id:string; original:string; document_id:string; inverse:import('./types').InverseReceipt;
}
export function isDocumentReversal(value:unknown, turn:Record<string,unknown>): value is DocumentReversal {
  if (!exactObject(value, ['turn_id','original','document_id','inverse'])) return false;
  const notice=value as Record<string,unknown>;
  const owner=turn.provenance as Record<string,unknown>|undefined;
  return turn.status==='completed' && owner?.capability_reply===true
    && owner.direct_graph_write==null && owner.graph_write_root_turn_id==null
    && !['graph_write_receipt','saved_passage','prepared_roster','saved_document','user_question'].some(k=>k in turn)
    && uuid(notice.turn_id) && notice.turn_id===turn.turn_id && uuid(notice.original)
    && notice.original!==notice.turn_id && uuid(notice.document_id) && isInverse(notice.inverse);
}

export function isSavedDocument(value: unknown, turn: Record<string, unknown>): value is import('./types').SavedDocumentLink {
  if (exactObject(value, ['kind','turn_id','encounter_id','participant_id','field','revision','change'])) {
    const note = value as Record<string,unknown>;
    const owner = turn.provenance as Record<string,unknown> | undefined;
    return owner?.capability_reply === true && owner.direct_graph_write == null && owner.graph_write_root_turn_id == null
      && !['graph_write_receipt','saved_passage','prepared_roster','user_question','document_reversal'].some(k=>k in turn)
      && note.kind === 'combat_note' && uuid(note.turn_id) && note.turn_id === turn.turn_id && uuid(note.encounter_id)
      && note.field === 'notes' && typeof note.participant_id === 'string' && !!note.participant_id
      && Array.from(note.participant_id).length <= 128
      && typeof note.revision === 'number' && Number.isSafeInteger(note.revision) && note.revision >= 2
      && isChange(note.change) && !!note.change.before;
  }
  if (exactObject(value, ['kind','turn_id','run_id','field','scene_id','run_revision','review_revision','change'])) {
    const play = value as Record<string,unknown>;
    const owner = turn.provenance as Record<string,unknown> | undefined;
    return owner?.capability_reply === true && owner.direct_graph_write == null && owner.graph_write_root_turn_id == null
      && !['graph_write_receipt','saved_passage','prepared_roster','user_question','document_reversal'].some(k=>k in turn)
      && play.kind === 'play_field' && uuid(play.turn_id) && play.turn_id === turn.turn_id && uuid(play.run_id)
      && typeof play.run_revision === 'number' && Number.isSafeInteger(play.run_revision) && play.run_revision > 0
      && typeof play.review_revision === 'number' && Number.isSafeInteger(play.review_revision) && play.review_revision >= 0
      && isChange(play.change) && !!play.change.before
      && (play.field === 'scene_note' ? typeof play.scene_id === 'string' && /^scene:[a-z0-9][a-z0-9._-]{0,127}$/.test(play.scene_id)
          : play.field === 'closing_reflections' && play.scene_id === null && play.review_revision >= 2);
  }
  if (exactObject(value, ['kind','turn_id','producer_turn_id','draft_number','revision','change'])) {
    const draft = value as Record<string,unknown>;
    const owner = turn.provenance as Record<string,unknown> | undefined;
    return owner?.capability_reply === true && owner.direct_graph_write == null && owner.graph_write_root_turn_id == null
      && !['graph_write_receipt','saved_passage','prepared_roster','user_question','document_reversal'].some(k=>k in turn)
      && draft.kind === 'chat_draft' && uuid(draft.turn_id) && draft.turn_id === turn.turn_id
      && uuid(draft.producer_turn_id) && draft.producer_turn_id !== turn.turn_id
      && typeof draft.draft_number === 'number' && Number.isSafeInteger(draft.draft_number)
      && draft.draft_number > 0 && draft.draft_number <= 2147483647
      && typeof draft.revision === 'number' && Number.isSafeInteger(draft.revision) && draft.revision > draft.draft_number
      && isChange(draft.change) && !!draft.change.before;
  }
  const adventure = Object.hasOwn(value ?? {}, 'plan_scene_id');
  if (!exactObject(value, ['turn_id','document_id','work_revision_id','title','change',
      ...(adventure ? ['plan_scene_id'] : [])])) return false;
  const link = value as Record<string, unknown>;
  const owner = turn.provenance as Record<string, unknown> | undefined;
  return owner?.capability_reply === true && owner.direct_graph_write == null && owner.graph_write_root_turn_id == null
    && !('graph_write_receipt' in turn || 'saved_passage' in turn || 'prepared_roster' in turn || 'user_question' in turn)
    && uuid(link.turn_id) && link.turn_id === turn.turn_id && uuid(link.document_id) && uuid(link.work_revision_id)
    && typeof link.title === 'string' && Boolean(link.title.trim()) && isChange(link.change)
    && (!adventure || (link.change.before !== null && typeof link.plan_scene_id === 'string'
      && /^scene:[a-zA-Z0-9][a-zA-Z0-9._:-]*$/.test(link.plan_scene_id)));
}

export function isSavedPassage(value: unknown, turn: Record<string, unknown>): value is import('./types').SavedPassageLink {
  const changed = Object.hasOwn(value ?? {}, 'change');
  if (!exactObject(value, ['turn_id', 'document_id', 'title', ...(changed ? ['change'] : [])])) return false;
  const link = value as Record<string, unknown>;
  if (changed) {
    const provenance = turn.provenance as Record<string, unknown> | undefined;
    if (!isChange(link.change) || link.change.before === null || link.turn_id !== turn.turn_id
      || provenance?.capability_reply !== true || provenance.direct_graph_write != null
      || provenance.graph_write_root_turn_id != null || "graph_write_receipt" in turn
      || "user_question" in turn) return false;
  }
  return uuid(link.turn_id) && uuid(link.document_id) && typeof link.title === 'string';
}

export function isSavedLooseEnd(value: unknown, turn: Record<string, unknown>): value is import('./types').SavedLooseEnd {
  if (!exactObject(value, ['turn_id', 'effect_id', 'action', 'title', 'playable_id', 'scene_id', 'change'])) return false;
  const receipt = value as Record<string, unknown>;
  const owner = turn.provenance as Record<string, unknown> | undefined;
  return turn.status === 'completed' && owner?.capability_reply === true
    && owner.direct_graph_write == null && owner.graph_write_root_turn_id == null
    && !['graph_write_receipt', 'saved_passage', 'prepared_roster', 'saved_document', 'document_reversal', 'user_question']
      .some(key => key in turn)
    && uuid(receipt.turn_id) && receipt.turn_id === turn.turn_id && receipt.effect_id === receipt.turn_id
    && typeof receipt.title === 'string' && Boolean(receipt.title.trim())
    && (receipt.action === 'pin' ? uuid(receipt.playable_id) && typeof receipt.scene_id === 'string'
          && /^scene:[a-z0-9][a-z0-9._-]{0,127}$/.test(receipt.scene_id)
        : receipt.action === 'track' && receipt.playable_id === null && receipt.scene_id === null)
    && isChange(receipt.change) && receipt.change.before === null && receipt.change.after === turn.assistant_text;
}

export interface PreparedRoster {
  turn_id:string
  document_id:string
  scene_id:string
  encounter_id:string
  revision:number
  roster_count:number
  outcome:'created'|'updated'|'reused'
}

// An optional preview can never withhold the surrounding reply.
export function accentPreview(turn:Record<string,unknown>):import('../ui/appearanceSettings').AppearanceAccent|undefined {
  const accent=turn.accent_preview;
  return turn.status==="completed" && (accent==="preset" || accent==="sky") ? accent : undefined;
}

export function isPreparedRoster(value:unknown, turn:Record<string,unknown>):value is PreparedRoster {
  if (!exactObject(value,['turn_id','document_id','scene_id','encounter_id','revision','roster_count','outcome'])) return false;
  const receipt = value as PreparedRoster;
  const provenance = turn.provenance as Record<string,unknown> | undefined;
  return turn.status === 'completed' && provenance?.capability_reply === true
    && provenance.direct_graph_write == null && provenance.graph_write_root_turn_id == null
    && !('graph_write_receipt' in turn || 'saved_passage' in turn || 'user_question' in turn)
    && uuid(receipt.turn_id) && receipt.turn_id === turn.turn_id
    && uuid(receipt.document_id) && uuid(receipt.encounter_id)
    && typeof receipt.scene_id === 'string' && /^scene:[a-zA-Z0-9][a-zA-Z0-9._:-]*$/.test(receipt.scene_id)
    && Number.isSafeInteger(receipt.revision) && receipt.revision > 0
    && Number.isSafeInteger(receipt.roster_count) && receipt.roster_count >= 1 && receipt.roster_count <= 100
    && ['created','updated','reused'].includes(receipt.outcome);
}

export interface UserQuestion {
  surfaces: string[]
  question_turn: string
  prompt: string
  preview: string
  consequence: string
  mode: 'choose' | 'search' | 'preview' | 'edit_title' | 'edit_location' | 'preview_title'
  no_match?: true
  choices: {key:string; name:string; kind:string; detail:string; view: {path:string; parameter:string; id:string} | null}[]
}

// A document link opens a container. Two choices in it need distinct visible
// excerpts as well as distinct keys. A node link already identifies one choice.
function distinctDestinations(choices: UserQuestion['choices']) {
  const seen = new Map<string, Set<string>>()
  for (const {view, detail} of choices) {
    if (!view) return false
    const destination = view.path + ':' + (uuid(view.id) ? view.id.toLowerCase() : view.id)
    const excerpt = detail.normalize('NFKC').trim().toLowerCase().replace(/\s+/g,' ')
    const prior = seen.get(destination)
    if (prior) {
      if (view.parameter !== 'documentId' || !excerpt || prior.has('') || prior.has(excerpt)) return false
      prior.add(excerpt)
    } else seen.set(destination, new Set([excerpt]))
  }
  return true
}

export function validQuestion(value: unknown, turn: string): value is UserQuestion {
  const question = value as UserQuestion
  const text = (s: unknown) => typeof s === 'string' && !!s.trim()
  const opportunity = (choice: UserQuestion['choices'][number]) =>
    choice.kind === 'Pin to card' || choice.kind === 'Track in ledger';
  const normalized = (name: string) => name.normalize('NFKC').trim().toLowerCase().replace(/\s+/g, ' ');
  return exactObject(question, ['surfaces','question_turn','prompt','preview','consequence','mode','choices',
      ...(Object.hasOwn(question ?? {},'no_match') ? ['no_match'] : [])])
    && Array.isArray(question.surfaces) && question.surfaces.length > 0
    && question.surfaces.every(surface => ['build','plan','index','play','workspace'].includes(surface))
    && question.question_turn === turn && text(question.prompt) && text(question.preview)
    && Array.isArray(question.choices)
    && (question.mode === 'choose' ? question.choices.length > 0 && text(question.consequence)
        : question.mode === 'preview' ? !question.choices.length && text(question.consequence)
        : (question.mode === 'search' || question.mode === 'edit_title' || question.mode === 'edit_location' || question.mode === 'preview_title') && !question.choices.length && question.consequence === '')
    && (!('no_match' in question) || (question.no_match === true && question.mode === 'search'))
    && question.choices.every(c => exactObject(c, ['key','name','kind','detail','view'])
      && uuid(c.key) && text(c.name) && text(c.kind) && typeof c.detail === 'string'
      && (c.view === null ? (
        ((c.kind === 'saved sheet' || c.kind === 'Campaign' || opportunity(c)) && c.detail === '')
        || (c.kind === 'Create separate copy' && /^[1-9][0-9]* existing$/.test(c.detail))
      ) :
        exactObject(c.view, ['path','parameter','id']) && text(c.view.id)
      && ((c.view.path === '/graph' && c.view.parameter === 'node')
        || (c.view.path === '/build' && c.view.parameter === 'documentId'))))
    && new Set(question.choices.map(c => c.key.toLowerCase())).size === question.choices.length
    && (question.choices.every(c=>c.view !== null)
      ? distinctDestinations(question.choices)
      : question.mode === 'choose' && question.choices.every(c=>c.view === null)
        && (question.choices.every(c=>c.kind !== 'saved sheet')
          || (question.choices.length > 1 && question.choices.every(c=>c.kind === 'saved sheet')))
        && (question.choices.some(opportunity)
          ? question.choices.every(opportunity) && question.choices.length <= 8
            && question.surfaces.every(surface => ['plan', 'play', 'workspace'].includes(surface))
            && new Set(question.choices.map(c => JSON.stringify([c.kind, normalized(c.name)]))).size === question.choices.length
          : new Set(question.choices.map(c => normalized(c.name))).size === question.choices.length))
}

/** An owner can answer without reserving a write. Never accept a receipt for that reply. */
export function ownerResultKeys(reply: Record<string, unknown>): string[] | null {
  if (Object.hasOwn(reply, 'capability_reply')) {
    return reply.capability_reply === true && !Object.hasOwn(reply, 'graph_write_root_turn_id')
      && !Object.hasOwn(reply, 'graph_write_receipt') ? ['capability_reply'] : null;
  }
  if (!uuid(reply.graph_write_root_turn_id)) return null;
  if (!Object.hasOwn(reply, 'graph_write_receipt')) return ['graph_write_root_turn_id'];
  return isConversationGraphWriteReceipt(reply.graph_write_receipt)
    ? ['graph_write_root_turn_id', 'graph_write_receipt'] : null;
}

export function isConversationGraphWriteReceipt(value: unknown, provenance?: unknown): value is import('./types').ConversationGraphWriteReceipt {
  if (provenance && typeof provenance === "object" && Object.hasOwn(provenance, "capability_reply")) return false;
  const more = Object.hasOwn(value ?? {}, 'additional_assertion_id');
  const changed = Object.hasOwn(value ?? {}, 'change');
  if (!exactObject(value, ['node_id', 'assertion_id', ...(more ? ['additional_assertion_id'] : []),
      ...(changed ? ['change'] : [])])) return false;
  const receipt = value as Record<string, unknown>;
  const change = receipt.change as Record<string, unknown>;
  if (changed && (more || !receipt.assertion_id || !isChange(change) || change.before !== null)) return false;
  const second = receipt.additional_assertion_id;
  if (more && (typeof second !== 'string' || !second.length || !receipt.assertion_id || second === receipt.assertion_id)) return false;
  return typeof receipt.node_id === 'string' && receipt.node_id.length > 0
    && (receipt.assertion_id === null || (typeof receipt.assertion_id === 'string' && receipt.assertion_id.length > 0));
}
const path=(world:string)=>'/api/live/agent/worlds/'+encodeURIComponent(world)+'/conversations';
async function read(url:string,init?:RequestInit,observe?:ObserveHistoryStep,placement=false){
 const finishRequest=observe?.('active-message-request');
 let response: Response;
 const accept = ['application/json', 'application/vnd.buddy.selected-passage-v1+json',
  ...(placement ? ['application/vnd.buddy.placement-v1+json'] : [])].join(',');
 try { ({response}=await authenticatedApiFetch(url,{...init,cache:'no-store',headers:{'Content-Type':'application/json',
   'X-Buddy-Loose-Ends':'1',Accept:accept}})); }
 catch (error) { finishRequest?.(); throw error; }
 if (finishRequest) finishRequest(response.headers.get(historyRequestHeader) ?? undefined);
 // An access refusal is final at headers. A delayed error body must never
 // turn it into a timeout that permits an optimistic command.
 if (response.status===401 || response.status===403) {
  void response.body?.cancel().catch(()=>{});
  throw new LiveApiError('Conversation library is unavailable.',response.status);
 }
 // Only an actual library response can establish an outage here. Session
 // bootstrap and renewal can fail with the same HTTP status before this read.
 const outage=response.status>=500 ? {code:"conversation_library_unavailable"} : undefined;
 const finishJson=observe?.('active-message-json');
 let value: any;
 try { value=await response.json(); }
 catch (error) {
  if(!response.ok)throw new LiveApiError('Conversation library is unavailable.',response.status,outage);
  throw error;
 }
 finally { finishJson?.(); }
 if(!response.ok)throw new LiveApiError(typeof value?.detail==='string'?value.detail:'Conversation library is unavailable.',response.status,outage);
 return value;
}
function summary(value:any,world:string):ConversationSummary{
 if(!value||!uuid(value.conversation_id)||value.world_id!==world||typeof value.title!=='string'||!value.title.trim()||value.title.length>320
  ||!Number.isInteger(value.name_revision)||value.name_revision<0||!['active','archived','trashed'].includes(value.status)
  ||('library_archived' in value&&typeof value.library_archived!=='boolean')
  ||!Number.isInteger(value.turn_count)||value.turn_count<0||!Number.isFinite(Date.parse(value.created_at))||!Number.isFinite(Date.parse(value.updated_at)))throw new Error('Conversation name has a different owner or invalid metadata.');
 return value;
}
export async function listConversations(world:string,status:ConversationLibraryFilter,before?:string,signal?:AbortSignal){
 const q=new URLSearchParams({status,limit:'25'});if(before)q.set('before',before);
 const value=await read(path(world)+'?'+q,{signal});
 if(value.schema!=='dmb_conversation_library_v1'||value.world_id!==world||value.status!==status||!Array.isArray(value.items)||value.items.length>25)throw new Error('Conversation list differs from this World.');
 value.items.forEach((item:any)=>summary(item,world));
 const cursor=value.next_before;
 if(cursor!==null){
  if(status==='recent'){
   const last=value.items.at(-1);
   const [activity,id,extra]=typeof cursor==='string'?cursor.split('|'):[];
   if(extra!==undefined||!uuid(id)||id!==last?.conversation_id||!Number.isFinite(Date.parse(activity))||Date.parse(activity)!==Date.parse(last.updated_at)){
    throw new Error('Recent conversation cursor differs from its page.');
   }
  }else if(!uuid(cursor))throw new Error('Conversation cursor is invalid.');
 }
 return value as LibraryPage;
}
export async function readConversationName(world:string,id:string,signal?:AbortSignal){const value=summary(await read(path(world)+'/'+encodeURIComponent(id)+'/name',{signal}),world);if(value.conversation_id!==id)throw new Error('Conversation name differs from the selection.');return value;}
export async function renameConversation(world:string,id:string,title:string,expected_revision:number){
 const value=summary(await read(path(world)+'/'+encodeURIComponent(id)+'/name',{method:'PUT',body:JSON.stringify({title,expected_revision})}),world);
 if(value.conversation_id!==id||value.title!==title.trim()||value.name_revision!==expected_revision+1)throw new Error('The exact name save could not be confirmed.');return value;
}
export async function readConversationTurns(world:string,id:string,before?:number,signal?:AbortSignal){
 const q=new URLSearchParams({limit:'50'});if(before!==undefined)q.set('before_sequence',String(before));
 const value=await read(path(world)+'/'+encodeURIComponent(id)+'/turns?'+q,{signal});
 return decodeLibraryTurns(value,world,id,before);
}
const exportPageSize = 100;

async function readExportTurnPage(
 world: string, id: string, view: 'full' | 'digest', before?: number, signal?: AbortSignal,
) {
 const query = new URLSearchParams({limit: String(exportPageSize), view});
 if (before !== undefined) query.set('before_sequence', String(before));
 return read(path(world) + '/' + encodeURIComponent(id) + '/turns?' + query, {signal});
}

function isPageDigest(value: unknown): value is string {
 return typeof value === 'string' && /^[0-9a-f]{64}$/.test(value);
}

export async function readExportTurns(world: string, id: string, before?: number, signal?: AbortSignal) {
 let value;
 try {
  value = await readExportTurnPage(world, id, 'full', before, signal);
 } catch (error) {
  if (before !== undefined || !(error instanceof LiveApiError)
   || error.status !== 422 || error.message !== 'Unexpected or repeated conversation selector') throw error;
  return {...await readConversationTurns(world, id, before, signal), page_sha256: null};
 }
 const {page_sha256, ...page} = value;
 if (!isPageDigest(page_sha256)) throw new Error('Transcript page digest is invalid.');
 return {...decodeLibraryTurns(page, world, id, before, exportPageSize), page_sha256};
}

export async function verifyExportTurns(
 world: string, id: string, expected: {page_sha256: string; next_before_sequence: number | null},
 before?: number, signal?: AbortSignal,
) {
 const value = await readExportTurnPage(world, id, 'digest', before, signal);
 if (!exactObject(value, ['schema', 'world_id', 'conversation_id', 'page_sha256', 'next_before_sequence'])
  || value.schema !== 'dmb_conversation_library_turn_digest_v1'
  || value.world_id !== world || value.conversation_id !== id
  || value.page_sha256 !== expected.page_sha256
  || value.next_before_sequence !== expected.next_before_sequence) {
  throw new Error('A reply changed during export. Retry to collect the latest saved reply.');
 }
}

export function decodeLibraryTurns(value:any,world:string,id:string,before?:number,limit: 50 | 100 = 50):LibraryTurns {
 if(!exactObject(value,['schema','world_id','conversation_id','turns','next_before_sequence'])||value.schema!=='dmb_conversation_library_turns_v3'||value.world_id!==world||value.conversation_id!==id||!Array.isArray(value.turns)||value.turns.length>limit
  ||!(value.next_before_sequence===null||Number.isInteger(value.next_before_sequence)&&value.next_before_sequence>0))throw new Error('Transcript differs from the selected conversation.');
 let last=0;for(const t of value.turns){if(!exactObject(t,['turn_id','sequence','status','user_text','assistant_text','reply_object','retry_context',...(Object.hasOwn(t,'authored_references')?['authored_references']:[]),...(Object.hasOwn(t,'selected_passage')?['selected_passage']:[])])||!uuid(t.turn_id)||!Number.isInteger(t.sequence)||t.sequence<=last||(before!==undefined&&t.sequence>=before)||typeof t.user_text!=='string'||!isConversationLifecycle(t.status)||!(t.assistant_text===null||typeof t.assistant_text==='string'))throw new Error('Transcript order or content is invalid.');if(Object.hasOwn(t,'authored_references')&&!isAuthoredReferences(t.authored_references,world))throw new Error('Transcript reference input is invalid.');if(Object.hasOwn(t,'selected_passage')&&!isSelectedPassage(t.selected_passage))delete t.selected_passage;validateReplyObject(t.reply_object,world,id,t);decodeRetryContext(t.retry_context,world,id,t.turn_id);last=t.sequence;}
 if (value.next_before_sequence !== null && value.next_before_sequence !== value.turns[0]?.sequence) {
  throw new Error('Transcript cursor differs from its page.');
 }
 return value as LibraryTurns;
}

function exactObject(value:unknown,keys:string[]):boolean{
 return !!value&&typeof value==='object'&&!Array.isArray(value)&&Object.keys(value).length===keys.length&&keys.every(k=>Object.hasOwn(value,k));
}
function validateReplyObject(value:unknown,world:string,conversation:string,turn:Pick<LibraryTurn,'turn_id'|'status'>){
 if(value===null)return;
 if(turn.status!=='completed'||!value||typeof value!=='object')throw new Error('Transcript object lacks a completed owner.');
 const obj=value as Record<string,unknown>,source=obj.source as Record<string,unknown>;
 if(!exactObject(source,['world_id','conversation_id','turn_id','document_id','surface_id'])
  ||source.world_id!==world||source.conversation_id!==conversation||source.turn_id!==turn.turn_id
  ||!['build','plan'].includes(String(source.surface_id))||source.surface_id==='plan'&&!(obj.kind==='page_object'&&obj.object_kind==='connected_page')||typeof source.document_id!=='string'||!source.document_id.trim())throw new Error('Transcript object differs from its source page.');
 if(obj.kind==='questions'&&exactObject(obj,['kind','questions','source',...(Object.hasOwn(obj,'continuations')?['continuations']:[])])) {
  const questions={kind:obj.kind,questions:obj.questions};
  if(isCollaboration(questions)
    &&(!Object.hasOwn(obj,'continuations')||isContextualChoiceRequests(obj.continuations,questions)))return;
 }
 if(obj.kind==='page_object'&&exactObject(obj,['kind','object_kind','source'])&&['plan','connected_page','relationship'].includes(String(obj.object_kind)))return;
 if((obj.kind==='build_graph_reference'||obj.kind==='build_image_move')&&source.surface_id==='build'&&exactObject(obj,['kind','placement_sha256','source'])
  &&typeof obj.placement_sha256==='string'&&/^[a-f0-9]{64}$/.test(obj.placement_sha256))return;
 throw new Error('Transcript object is invalid.');
}

/** Existing APP reopen command and durable receipt; no second switch authority. */
export interface ResumeConversationCommand {world_id:string;conversation_id:string;command_id:string;expected_pointer_revision:number;expected_active_conversation_id:string|null}
export async function resumeConversation(command:ResumeConversationCommand){
 const value=await read(path(command.world_id)+'/'+encodeURIComponent(command.conversation_id)+'/resume',{method:'POST',body:JSON.stringify(command)});
 if(!exactObject(value,['world_id','command_id','command_kind','conversation_id','active_conversation_id','pointer_revision','recorded_at'])
  ||value.world_id!==command.world_id||value.command_id!==command.command_id||value.command_kind!=='reopen'
  ||value.conversation_id!==command.conversation_id||value.active_conversation_id!==command.conversation_id
  ||value.pointer_revision!==command.expected_pointer_revision+1||!Number.isFinite(Date.parse(value.recorded_at)))throw new Error('The saved switch could not be confirmed. Refresh conversations before trying again.');
 return value;
}

export type ConversationLifecycleOperation='archive'|'trash'|'restore'|'delete';
export async function changeConversationLifecycle(command:ResumeConversationCommand,operation:ConversationLifecycleOperation,signal?:AbortSignal){
 const value=await read(path(command.world_id)+'/'+encodeURIComponent(command.conversation_id)+'/'+operation,{method:'POST',body:JSON.stringify(command),signal});
 const active=(['archive','trash','delete'].includes(operation))&&command.expected_active_conversation_id===command.conversation_id?null:command.expected_active_conversation_id;
 if(!exactObject(value,['world_id','command_id','command_kind','conversation_id','active_conversation_id','pointer_revision','recorded_at'])
  ||value.world_id!==command.world_id||value.command_id!==command.command_id||value.command_kind!==operation
  ||value.conversation_id!==command.conversation_id||value.active_conversation_id!==active
  ||value.pointer_revision!==command.expected_pointer_revision+1||!Number.isFinite(Date.parse(value.recorded_at)))throw new Error('The conversation lifecycle change could not be confirmed. Refresh conversations before retrying.');
 return value;
}

export type ConversationMessage=Pick<LibraryTurn,'turn_id'|'sequence'|'status'|'user_text'|'assistant_text'|'selected_passage'>;
export interface ConversationMessages{schema:'dmb_conversation_messages_v1';world_id:string;conversation_id:string;messages:ConversationMessage[];next_before_sequence:number|null}
export async function readConversationMessages(world:string,id:string,before?:number,signal?:AbortSignal):Promise<ConversationMessages>{
 const q=new URLSearchParams({limit:'50'});if(before!==undefined)q.set('before_sequence',String(before));
 const value=await read(path(world)+'/'+encodeURIComponent(id)+'/messages?'+q,{signal});
 if(!exactObject(value,['schema','world_id','conversation_id','messages','next_before_sequence'])||value.schema!=='dmb_conversation_messages_v1'||value.world_id!==world||value.conversation_id!==id||!Array.isArray(value.messages)||value.messages.length>50
  ||!(value.next_before_sequence===null||Number.isInteger(value.next_before_sequence)&&value.next_before_sequence>0))throw new Error('Message preview differs from the selected conversation.');
 let last=0;for(const t of value.messages){if(!exactObject(t,['turn_id','sequence','status','user_text','assistant_text',...(Object.hasOwn(t ?? {},'selected_passage')?['selected_passage']:[])])||!uuid(t.turn_id)||!Number.isInteger(t.sequence)||t.sequence<=last||(before!==undefined&&t.sequence>=before)||!isConversationLifecycle(t.status)||typeof t.user_text!=='string'||!(t.assistant_text===null||typeof t.assistant_text==='string'))throw new Error('Message preview order or content is invalid.');if(t.selected_passage!==undefined&&!isSelectedPassage(t.selected_passage))delete t.selected_passage;last=t.sequence;}
 if(value.next_before_sequence!==null&&(!value.messages.length||value.next_before_sequence!==value.messages[0].sequence))throw new Error('Message preview cursor differs from its page.');
 return value;
}

export type SuggestionBasis=import("./planAuthoringReviewApi").PlanAuthoredProposal["origin"]["basis"];
export function suggestionBasis(value:unknown,world:string):value is SuggestionBasis {
  if(!exactObject(value,["world_id","document_id","object_revision","work_revision_id","revision_n","content_sha256"])) return false;
  const b=value as SuggestionBasis;
  return b.world_id===world && uuid(b.document_id) && uuid(b.work_revision_id)
    && Number.isSafeInteger(b.object_revision) && b.object_revision>0 && Number.isSafeInteger(b.revision_n) && b.revision_n>0
    && typeof b.content_sha256==="string" && /^[a-f0-9]{64}$/.test(b.content_sha256);
}
type BuildBasis=import("./types").WorldBuildAgentTurnRequestV1["primary_work"];
export type BuildSuggestionReference={
  action:string;turn:string;revision:number;documentId:string;pageRevision:string|null;contentSha256:string|null;
};
export function buildSuggestionBasis(value:unknown):value is BuildBasis {
  if(!exactObject(value,["kind","object_id","expected_revision","expected_content_sha256"])) return false;
  const b=value as BuildBasis;
  return b.kind==="build" && typeof b.object_id==="string" && !!b.object_id.trim()
    && Number.isSafeInteger(b.expected_revision) && b.expected_revision>0
    && typeof b.expected_content_sha256==="string" && /^[a-f0-9]{64}$/.test(b.expected_content_sha256);
}
export function buildSuggestionReference(row:ActiveConversationMessages["messages"][number]):BuildSuggestionReference|undefined {
  const {build_suggestion_id:action,build_suggestion_basis:basis,turn_id:turn,revision}=row;
  const work=row.provenance.primary_work;
  if(!action) return;
  if(basis) return {action,turn,revision,documentId:basis.object_id,
    pageRevision:String(basis.expected_revision),contentSha256:basis.expected_content_sha256};
  if(work.kind==="build" && work.object_id) return {action,turn,revision,documentId:work.object_id,
    pageRevision:work.revision,contentSha256:work.content_sha256};
}

export type SuggestionReference=Pick<ActiveConversationMessages["messages"][number],
  "turn_id"|"idempotency_key"|"sequence"|"revision"|"user_text"|"assistant_text"|"plan_review_state"|"plan_suggestion_id"|"plan_suggestion_basis">
  & {provenance?:import("./types").AgentConversationTurnProvenanceV1};

/** Display/correlation metadata only; never a verified execution or action grant. */
export interface ActiveConversationMessages {
  schema: 'dmb_active_conversation_messages_v4' | 'dmb_active_conversation_messages_v5'; world_id: string; conversation_state: 'active' | 'absent';
  conversation_id: string | null; active_conversation_id: string | null; pointer_revision: number;
  messages: (ConversationMessage & { build_chat_only?: true; plan_review_state?: 'applied'|'discarded'; build_suggestion_id?: string; build_suggestion_basis?: BuildBasis; plan_suggestion_id?: string; plan_suggestion_basis?: SuggestionBasis; accent_preview?: import("../ui/appearanceSettings").AppearanceAccent; user_question?: UserQuestion; prepared_roster?: PreparedRoster; saved_document?: import('./types').SavedDocumentLink; saved_passage?: import('./types').SavedPassageLink; saved_loose_end?: import('./types').SavedLooseEnd; graph_write_receipt?: import('./types').ConversationGraphWriteReceipt; retry_lineage?: {root_id:string; predecessor_id:string|null; successor_id:string|null; ordinal:number}; author_interaction?: import('./conversationRetryApi').AuthorInteraction; reply_object: LibraryReplyObject | null; authored_references: AuthoredReferenceInput | null; revision: number; idempotency_key: string; provenance: import('./types').AgentConversationTurnProvenanceV1; citation_preview: SavedCitationPreview; conversation_draft_available?: true; conversation_draft_count?: number; variant_draft_reviewed?: true; variant_approval_requested?: true; saved_statblocks?: {name: string; world_id: string; draft_id: string; revision_id: string; pdf_sources?: SavedStatblockPdfSources | null}[] })[];
  next_before_sequence: number | null;
}
// A tab can outlive the worker that validated its active history. A focus hint
// never publishes messages or changes which revision a Send must validate.
export function warmIdleConversation(page: ActiveConversationMessages, lastRead: Record<'build' | 'adventure', number>, surface: 'build' | 'adventure') {
  const now = performance.now();
  if (!page.active_conversation_id || page.active_conversation_id !== page.conversation_id
      || now - lastRead[surface] < 120_000) return;
  lastRead[surface] = now;
  const query = new URLSearchParams({
    warm_conversation: page.active_conversation_id, warm_revision: String(page.pointer_revision), warm_surface: surface,
  });
  void authenticatedApiFetch(path(page.world_id) + '/active/messages?' + query, {
    cache: 'no-store', priority: 'low',
  }).catch(() => { /* Send always validates current history independently. */ });
}

export type ActiveSelection = Pick<ActiveConversationMessages,"active_conversation_id"|"pointer_revision">
  & {next_turn_sequence:number;reserved_by?:string};

export async function readActiveSelection(world:string,signal:AbortSignal,firstTurn?:string):Promise<ActiveSelection> {
  const query = new URLSearchParams({view:"selection"});
  if (firstTurn) query.set("first_turn_id",firstTurn);
  const value = await read(path(world) + "/active/messages?"+query,{signal});
  const reserved = value && Object.hasOwn(value,"reserved_by");
  if (!exactObject(value,["schema","world_id","active_conversation_id","pointer_revision","next_turn_sequence",
        ...(reserved ? ["reserved_by"] : [])])
      || (reserved && (!firstTurn || value.reserved_by!==firstTurn
        || value.active_conversation_id===null || value.next_turn_sequence!==1))
      || value.schema !== "dmb_active_conversation_selection_v1" || value.world_id !== world
      || !Number.isSafeInteger(value.pointer_revision) || value.pointer_revision < 0
      || !Number.isSafeInteger(value.next_turn_sequence) || value.next_turn_sequence < 1
      || (value.active_conversation_id === null ? value.next_turn_sequence !== 1
        : !uuid(value.active_conversation_id) || value.pointer_revision === 0))
    throw new Error("Invalid active conversation selection.");
  return value;
}

// Healthy history already resolves the destination. If projection fails or stalls,
// the authorized owner can establish it without returning any messages.
export async function openConversation(world:string,signal:AbortSignal):Promise<ActiveConversationMessages|ActiveSelection> {
  signal.throwIfAborted();
  const lifetime = new AbortController();
  const scope = AbortSignal.any([signal,lifetime.signal]);
  let pending:Promise<ActiveSelection>|undefined;
  const selection = () => pending ??= readActiveSelection(world,scope);
  const denied = (error:unknown) => error instanceof LiveApiError && [401,403].includes(error.status);
  let timer:ReturnType<typeof setTimeout>|undefined;
  try {
    const page = readActiveConversationMessages(world,undefined,scope);
    const delayed = new Promise<ActiveSelection>((resolve,reject)=>{
      timer = setTimeout(()=>selection().then(resolve,reject),1500);
    });
    return await Promise.race([
      page.catch(error=>{
        if (scope.aborted || denied(error)) throw error;
        return selection();
      }),
      delayed.catch(error=>{
        if (scope.aborted || denied(error)) throw error;
        return page;
      }),
      new Promise<never>((_,reject)=>scope.addEventListener("abort",()=>reject(scope.reason),{once:true})),
    ]);
  } finally {
    clearTimeout(timer);
    lifetime.abort();
  }
}

export async function readActiveConversationMessages(world: string, before?: number, signal?: AbortSignal,
  observe?: ObserveHistoryStep): Promise<ActiveConversationMessages> {
  const q = new URLSearchParams({ limit: '50', retry_lineage: 'true' }); if (before !== undefined) q.set('before_sequence', String(before));
  let v: any, fallback = false;
  try { v = await read(path(world) + '/active/messages?' + q, { signal }, observe, true); }
  catch (error) {
    // A browser can keep this bundle after a rollback to the v4-only server.
    // Only its exact unsupported-selector response permits a display-only retry.
    if (!(error instanceof LiveApiError) || error.status !== 422 || error.message !== 'Unexpected or repeated conversation selector' || signal?.aborted) throw error;
    q.delete('retry_lineage'); fallback = true;
    v = await read(path(world) + '/active/messages?' + q, { signal }, observe);
  }
  const finishValidation = observe?.('active-message-validation');
  try { return validateActiveMessages(v, world, before, fallback); }
  finally { finishValidation?.(); }
}

function validateActiveMessages(v: any, world: string, before: number | undefined, fallback: boolean): ActiveConversationMessages {
  if (fallback && v?.schema !== 'dmb_active_conversation_messages_v4') throw new Error('Fallback message projection differs from the previous server.');
  if (!exactObject(v, ['schema', 'world_id', 'conversation_state', 'conversation_id', 'active_conversation_id', 'pointer_revision', 'messages', 'next_before_sequence'])
    || !['dmb_active_conversation_messages_v4','dmb_active_conversation_messages_v5'].includes(v.schema) || v.world_id !== world || !['active', 'absent'].includes(v.conversation_state)
    || !Number.isSafeInteger(v.pointer_revision) || v.pointer_revision < 0 || !Array.isArray(v.messages) || v.messages.length > 50
    || (v.conversation_state === 'active' ? !uuid(v.conversation_id) || v.active_conversation_id !== v.conversation_id
      : v.conversation_id !== null || v.active_conversation_id !== null || v.messages.length !== 0 || v.next_before_sequence !== null)) throw new Error('Active message page has a different owner.');
  let last = 0; for (const t of v.messages) {
if (!exactObject(t, ['turn_id', 'sequence', 'status', 'user_text', 'assistant_text', 'revision', 'idempotency_key', 'provenance', 'citation_preview', 'authored_references', 'reply_object', ...(Object.hasOwn(t ?? {}, 'selected_passage') ? ['selected_passage'] : []), ...(Object.hasOwn(t ?? {}, 'build_chat_only') ? ['build_chat_only'] : []), ...(Object.hasOwn(t ?? {}, 'accent_preview') ? ['accent_preview'] : []), ...(Object.hasOwn(t ?? {}, 'prepared_roster') ? ['prepared_roster'] : []), ...(Object.hasOwn(t ?? {}, 'saved_document') ? ['saved_document'] : []), ...(Object.hasOwn(t ?? {}, 'saved_passage') ? ['saved_passage'] : []), ...(Object.hasOwn(t ?? {}, 'saved_loose_end') ? ['saved_loose_end'] : []), ...(Object.hasOwn(t ?? {}, 'user_question') ? ['user_question'] : []), ...(Object.hasOwn(t ?? {}, 'graph_write_receipt') ? ['graph_write_receipt'] : []), ...(Object.hasOwn(t ?? {}, 'saved_statblocks') ? ['saved_statblocks'] : []), ...(Object.hasOwn(t ?? {}, 'conversation_draft_count') ? ['conversation_draft_count'] : []), ...(Object.hasOwn(t ?? {}, 'conversation_draft_available') ? ['conversation_draft_available'] : []), ...(Object.hasOwn(t ?? {}, 'variant_draft_reviewed') ? ['variant_draft_reviewed'] : []), ...(Object.hasOwn(t ?? {}, 'variant_approval_requested') ? ['variant_approval_requested'] : []), ...(Object.hasOwn(t ?? {}, 'build_suggestion_id') ? ['build_suggestion_id'] : []), ...(Object.hasOwn(t ?? {}, 'build_suggestion_basis') ? ['build_suggestion_basis'] : []), ...(Object.hasOwn(t ?? {}, 'plan_suggestion_id') ? ['plan_suggestion_id'] : []), ...(Object.hasOwn(t ?? {}, 'plan_suggestion_basis') ? ['plan_suggestion_basis'] : []), ...(Object.hasOwn(t ?? {}, 'plan_review_state') ? ['plan_review_state'] : []), ...(Object.hasOwn(t ?? {}, 'author_interaction') ? ['author_interaction'] : []), ...(Object.hasOwn(t ?? {}, 'retry_lineage') ? ['retry_lineage'] : [])])
      || !uuid(t.turn_id) || !uuid(t.idempotency_key) || !Number.isSafeInteger(t.revision) || t.revision < 1 || !Number.isSafeInteger(t.sequence) || t.sequence <= last
      || before !== undefined && t.sequence >= before || !isConversationLifecycle(t.status)
      || ('author_interaction' in t && (!['select_passage','clarify_query'].includes(t.author_interaction) || t.status !== 'interrupted'
        || t.provenance?.surface_id !== 'build' || t.provenance?.primary_work?.kind !== 'build'))
      || typeof t.user_text !== 'string' || !(t.assistant_text === null || typeof t.assistant_text === 'string') || t.provenance?.world_id !== world) throw new Error('Active message metadata is invalid.');
    if (t.build_chat_only !== true || t.status !== 'completed' || 'saved_document' in t || 'saved_passage' in t || 'build_suggestion_id' in t) delete t.build_chat_only;
    if ('accent_preview' in t && !accentPreview(t)) delete t.accent_preview;
    if ('prepared_roster' in t && !isPreparedRoster(t.prepared_roster,t))
      throw new Error('Saved combat preparation is invalid.');
    if ('saved_document' in t && (t.status !== 'completed' || !isSavedDocument(t.saved_document, t)))
      throw new Error('Saved document is invalid.');
    if ('saved_loose_end' in t && !isSavedLooseEnd(t.saved_loose_end, t))
      throw new Error('Saved Loose Ends action is invalid.');
    if ('saved_passage' in t && (t.status !== 'completed' || !isSavedPassage(t.saved_passage, t)))
      throw new Error('Saved passage is invalid.');
    if ('user_question' in t && (t.status !== 'completed' || 'graph_write_receipt' in t
      || !validQuestion(t.user_question, t.turn_id))) throw new Error('Saved question is invalid.');
    if ('graph_write_receipt' in t && (t.status !== 'completed'
      || !isConversationGraphWriteReceipt(t.graph_write_receipt, t.provenance))) throw new Error('Saved Graph write receipt is invalid.');
    if ('retry_lineage' in t) {
      const r=t.retry_lineage;
      const origin=t.provenance;
      const build=origin?.surface_id==='build' && origin?.primary_work?.kind==='build';
      const discussion=discussionSurfaces.includes(origin?.surface_id) && origin?.primary_work?.resolution==='absent'
        && origin.primary_work.kind==null && !origin.capability_reply && !origin.direct_graph_write
        && typeof origin.surface_instance_id==='string' && origin.surface_instance_id.trim();
      if (v.schema!=='dmb_active_conversation_messages_v5' || !(build || discussion)
        || !exactObject(r,['root_id','predecessor_id','successor_id','ordinal']) || !uuid(r.root_id)
        || !(r.predecessor_id===null || uuid(r.predecessor_id)) || !(r.successor_id===null || uuid(r.successor_id))
        || !Number.isSafeInteger(r.ordinal) || r.ordinal<0 || r.predecessor_id===t.turn_id || r.successor_id===t.turn_id
        || (r.ordinal===0 ? r.predecessor_id!==null || r.root_id!==t.turn_id : r.predecessor_id===null || r.root_id===t.turn_id)
        || (r.ordinal===1 && r.predecessor_id!==r.root_id) || (r.ordinal>1 && r.predecessor_id===r.root_id)
        || (r.ordinal===0 && r.successor_id===null)) throw new Error('Saved retry lineage is invalid.');
    }
    if ('plan_suggestion_basis' in t && (!('plan_suggestion_id' in t) || !suggestionBasis(t.plan_suggestion_basis,world)
      || t.provenance.primary_work?.resolution!=='absent' || t.provenance.primary_work.kind!=null))
      throw new Error('Invalid Adventure suggestion origin.');
    if ('build_suggestion_basis' in t || ('build_suggestion_id' in t && t.provenance.primary_work?.resolution==='absent')) {
      // A damaged optional link cannot suppress the saved answer.
      if (v.schema!=='dmb_active_conversation_messages_v5' || t.status!=='completed'
          || t.provenance.surface_id!=='build' || t.provenance.surface_resolution!=='resolved'
          || t.provenance.primary_work?.resolution!=='absent' || t.provenance.primary_work.kind!=null
          || t.build_suggestion_id!==t.idempotency_key || !buildSuggestionBasis(t.build_suggestion_basis)
          || t.provenance.direct_graph_write || t.provenance.capability_reply || t.conversation_draft_count) {
        delete t.build_suggestion_id;
        delete t.build_suggestion_basis;
      }
    } else if ('build_suggestion_id' in t && (v.schema !== 'dmb_active_conversation_messages_v5'
      || !uuid(t.build_suggestion_id) || t.status !== 'completed' || t.provenance.surface_id !== 'build'
      || t.provenance.surface_resolution !== 'resolved' || t.provenance.primary_work?.kind !== 'build'
      || t.provenance.primary_work.resolution !== 'resolved' || typeof t.provenance.primary_work.object_id !== 'string'
      || !t.provenance.primary_work.object_id.trim()))
      throw new Error('Invalid Build suggestion reference.');
    if ('plan_suggestion_id' in t && (v.schema !== 'dmb_active_conversation_messages_v5'
      || !uuid(t.plan_suggestion_id) || 'plan_review_state' in t
      || t.status !== 'completed' || t.provenance.surface_id !== 'plan'
      || !('plan_suggestion_basis' in t) && (t.provenance.primary_work?.kind !== 'plan' || t.provenance.primary_work.resolution !== 'resolved'
      || !uuid(t.provenance.primary_work.object_id) || !Number.isSafeInteger(t.provenance.primary_work.object_revision)
      || t.provenance.primary_work.object_revision < 1)))
      throw new Error('Invalid Adventure suggestion reference.');
    if ('plan_review_state' in t && (t.status !== 'completed' || t.provenance.surface_id !== 'plan'
      || (t.plan_review_state !== 'applied' && t.plan_review_state !== 'discarded')))
      throw new Error('Invalid Adventure review status.');
    validateReplyObject(t.reply_object,world,v.conversation_id,t);
    if(t.reply_object&&(t.reply_object.source.surface_id!==t.provenance.surface_id||t.reply_object.source.document_id!==t.provenance.primary_work?.object_id))throw new Error('Saved review differs from its actual surface.');
    if (t.selected_passage !== undefined && !isSelectedPassage(t.selected_passage)) delete t.selected_passage;
    if(t.authored_references!==null&&!isAuthoredReferences(t.authored_references,world)){
      if(v.schema!=='dmb_active_conversation_messages_v5')throw new Error('Saved references have a different owner.');
      t.authored_references=null;
    }
    if (Object.hasOwn(t, 'variant_draft_reviewed') &&
      (t.variant_draft_reviewed !== true || t.conversation_draft_available !== true ||
        t.status !== 'completed' || t.provenance.surface_id !== 'build')) {
      throw new Error('Invalid reviewed statblock draft message.');
    }
    if (Object.hasOwn(t, 'variant_approval_requested') &&
      (t.variant_approval_requested !== true || t.status !== 'completed' || t.provenance.surface_id !== 'build')) {
      throw new Error('Invalid variant approval message.');
    }
    if (Object.hasOwn(t, 'conversation_draft_count') &&
      (v.schema !== 'dmb_active_conversation_messages_v5' || t.status !== 'completed'
        || !Number.isSafeInteger(t.conversation_draft_count) || t.conversation_draft_count < 1
        || t.conversation_draft_count > 128 || t.provenance.primary_work?.resolution !== 'absent'
        || t.conversation_draft_available || t.variant_approval_requested || t.plan_suggestion_id || t.plan_review_state)) {
      throw new Error('Invalid conversation draft count.');
    }
    if (Object.hasOwn(t, 'conversation_draft_available') &&
      (t.conversation_draft_available !== true || t.status !== 'completed' || t.provenance.surface_id !== 'build')) {
      throw new Error('Invalid conversation draft marker.');
    }
    if (t.saved_statblocks !== undefined && !validSavedStatblocks(t.saved_statblocks,world))
      throw new Error('Saved statblock references are invalid.');
    t.citation_preview=t.status==='completed'?readSavedCitationPreview(t.citation_preview,world,t.provenance.surface_id,t.assistant_text):null;
    last = t.sequence;
}
  validateMessageLinks(v.messages);
  if (!(v.next_before_sequence === null || v.messages.length > 0 && v.next_before_sequence === v.messages[0].sequence)) throw new Error('Active message cursor differs from its page.');
  return v;
}

export function validateMessageLinks(messages:ActiveConversationMessages["messages"]) {
  const byId=new Map<string,typeof messages[number]>(messages.map((row:typeof messages[number])=>[row.turn_id,row]));
  if (byId.size!==messages.length) throw new Error('Saved message identities are duplicated.');
  for (const row of messages) {
    const r=row.retry_lineage;
    if (!r) continue;
    const predecessor=r.predecessor_id ? byId.get(r.predecessor_id) : null;
    const successor=r.successor_id ? byId.get(r.successor_id) : null;
    if (predecessor) {
      const a=predecessor.provenance, b=row.provenance;
      const authoring=a.primary_work?.kind==='build';
      if (authoring!==(b.primary_work?.kind==='build') || (!authoring &&
        (a.surface_id!==b.surface_id || a.surface_instance_id!==b.surface_instance_id)))
        throw new Error('Saved retry origin does not match its predecessor.');
    }
    if (predecessor && (!predecessor.retry_lineage || predecessor.retry_lineage.root_id!==r.root_id
      || predecessor.retry_lineage.successor_id!==row.turn_id || predecessor.retry_lineage.ordinal+1!==r.ordinal
      || predecessor.sequence>=row.sequence)) throw new Error('Saved retry lineage does not match its predecessor.');
    if (successor && (!successor.retry_lineage || successor.retry_lineage.root_id!==r.root_id
      || successor.retry_lineage.predecessor_id!==row.turn_id || successor.retry_lineage.ordinal!==r.ordinal+1
      || successor.sequence<=row.sequence)) throw new Error('Saved retry lineage does not match its successor.');
  }
}

export function validSavedStatblocks(value: unknown, world: string):
  value is NonNullable<ActiveConversationMessages["messages"][number]["saved_statblocks"]> {
  return Array.isArray(value)
      && !value.some((reference: unknown) => !reference || typeof reference !== 'object'
        || !('name' in reference) || !('world_id' in reference)
        || !('draft_id' in reference) || !('revision_id' in reference)
        || !exactObject(reference, ['name', 'world_id', 'draft_id', 'revision_id', ...(Object.hasOwn(reference, 'pdf_sources') ? ['pdf_sources'] : [])])
        || typeof reference.name !== 'string' || reference.world_id !== world
        || !uuid(reference.draft_id) || typeof reference.revision_id !== 'string'
        || !/^rev_[a-z0-9]+$/.test(reference.revision_id)
        || ('pdf_sources' in reference && reference.pdf_sources !== null
          && !validSavedStatblockPdfSources(reference.pdf_sources, world)));
}

function validSavedStatblockPdfSources(value: unknown, world: string): boolean {
  if (!value || typeof value !== 'object') return false;
  const sources = value as SavedStatblockPdfSources;
  const scope = sources.scope;
  return exactObject(value, ['scope', 'support']) && !!scope
    && exactObject(scope, ['managed_world_id', 'native_world_id', 'scope_mode', 'campaign_id', 'binding_version', 'revision_id'])
    && scope.managed_world_id === world && scope.scope_mode === 'world' && scope.campaign_id === null
    && typeof scope.native_world_id === 'string' && !!scope.native_world_id
    && typeof scope.revision_id === 'string' && !!scope.revision_id
    && Number.isInteger(scope.binding_version) && scope.binding_version > 0
    && Array.isArray(sources.support) && sources.support.every(item => !!item
      && exactObject(item, ['assertion_id', 'evidence_ref_id'])
      && typeof item.assertion_id === 'string' && !!item.assertion_id
      && typeof item.evidence_ref_id === 'string' && /^(?:pdf-region:.+|ev:[0-9a-f]{64})$/.test(item.evidence_ref_id));
}

type CreativeLimits = {rejected:string[]; unresolved:string[]};
export type CreativeChoice = (CreativeLimits & {adopted?:string}) | {scene:string; avoid:string};
export type CreativeEntry = {
  adoption_id:string; revision_sha256:string; adopted_at:string; revised_at:string; can_undo:boolean;
  origins:{conversation:string; turn:string; sequence:number}[]; choice:CreativeChoice;
};
export type CreativeChange = {entry:CreativeEntry} & (
  {operation:'correct'|'supersede'; replacement:CreativeChoice} | {operation:'undo'|'forget'}
);

function validEntry(entry:CreativeEntry) {
  const text = (s:unknown) => typeof s === 'string' && s.trim().length>0;
  const lines = (v:unknown) => Array.isArray(v) && v.every(text);
  const c=entry?.choice;
  return uuid(entry?.adoption_id) && /^[a-f0-9]{64}$/.test(entry.revision_sha256)
    && typeof entry.can_undo==='boolean' && [entry.adopted_at,entry.revised_at].every(d=>text(d)&&Number.isFinite(Date.parse(d)))
    && Array.isArray(entry.origins) && entry.origins.length>=2 && entry.origins[1]?.turn===entry.adoption_id
    && entry.origins.every(o=>uuid(o?.conversation)&&uuid(o.turn)&&Number.isInteger(o.sequence)&&o.sequence>0)
    && c && typeof c==='object' && ('scene' in c
      ? Object.keys(c).length===2 && text(c.scene) && text(c.avoid)
      : lines(c.rejected) && lines(c.unresolved) && ('adopted' in c
        ? Object.keys(c).length===3 && text(c.adopted)
        : Object.keys(c).length===2 && c.rejected.length>0));
}
export async function creativeChoices(world:string,signal:AbortSignal,change?:CreativeChange):Promise<CreativeEntry[]>{
  const url=path(world)+'/creative-decisions';
  const {choices}=change ? await read(url+'/'+encodeURIComponent(change.entry.adoption_id),{
    signal,method:'POST',body:JSON.stringify({operation:change.operation,expected:change.entry.revision_sha256,
      ...('replacement' in change?{replacement:change.replacement}:{})}),
  }) : await read(url,{signal});
  if(!Array.isArray(choices)||!choices.every(validEntry))throw new Error('Invalid creative choices');
  return choices;
}
