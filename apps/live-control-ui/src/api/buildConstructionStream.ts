import { isRetrievalNeighborhood, type RetrievalNeighborhood } from './retrievalNeighborhood'
import type {WorldBuildAgentTurnRequestV1, WorldPlanAgentTurnRequestV1, WorldPlayAgentTurnRequestV1, WorldPlanAgentTurnResponse} from './types';
import type {BuildProposalBasis} from './buildDocumentProposalApi';

export interface BuildConstructionProgress {
  schema:'dmb_build_construction_v1'; action_id:string; reservation_sha256:string;
  conversation_id:string; basis:BuildProposalBasis;
  origin:{client_turn_id:string;durable_turn_id:string;turn_attempt:number;broker_operation_id:string;arguments_sha256:string};
  provider_attempt_id:string; sequence:number; status:'building'|'incomplete'|'ready'; markdown:string;
}
interface BuildPlanProgressBase {
  placement_id:string; basis:BuildProposalBasis;
  world_id:string; conversation_id:string; client_turn_id:string; durable_turn_id:string; turn_attempt:number;
  working_snapshot_sha256:string; provider_attempt_id:string; sequence:number; status:'building'|'incomplete';
  steps:{text:string;kind:'discuss'|'prepare_insertion'}[];
}
export type BuildPlanConstructionProgress=BuildPlanProgressBase&({schema:'dmb_build_plan_construction_v1'}|{schema:'dmb_build_plan_construction_v2';objective:string|null}|{schema:'dmb_build_plan_construction_v3';objective:string|null;steps:{text:string;kind:'discuss'|'prepare_insertion';selected:boolean}[]});
export type BuildObjectConstructionProgress=BuildConstructionProgress|BuildPlanConstructionProgress;
export const constructionPlacementId=(p:BuildObjectConstructionProgress)=>p.schema==='dmb_build_construction_v1'?p.action_id:p.placement_id;
const exact=(v:object,keys:string[])=>Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const uuid=(v:unknown)=>typeof v==='string'&&/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(v);
async function snapshotDigest(snapshot:unknown){
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(stable(snapshot)));
  return Array.from(new Uint8Array(bytes),byte=>byte.toString(16).padStart(2,'0')).join('');
}
export class ConstructionStreamError extends Error {
  constructor(public status:number,public detail:unknown){super('The saved request needs checking.');}
}
function normalized(value:unknown):unknown{
  if(Array.isArray(value))return value.map(normalized);
  if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value)
    .filter(([,v])=>v!==undefined).sort(([a],[b])=>a.localeCompare(b)).map(([k,v])=>[k,normalized(v)]));
  return value;
}
const stable=(value:unknown):string=>JSON.stringify(normalized(value));

export type DocumentActivity = {surface: "plan" | "build"; document_id: string; conversation_id: string; idempotency_key: string; turn_id: string};
export type BuildReplyEvent = {kind: "activity_available"; claim?: DocumentActivity} | {kind: "context_ready"} | {kind: "text"; sequence: number; text: string};

export type RetrievalFrame =
  | { sequence: number; stage: 'intent'; options: string[]; selected: string }
  | { sequence: number; stage: 'native_retrieval' }
  | { sequence: number; stage: 'source'; operation: 'search' | 'read'; label: string | null }
  | { sequence: number; stage: 'pruning'; total: number; labels: string[] }
  | { sequence: number; stage: 'names'; labels: Record<string, string>; kinds?: Record<string, string> }
  | { sequence: number; stage: 'hop'; from_id: string; to_id: string; from_label: string | null; to_label: string | null;
      predicate?: string | null; predicate_direction?: 'incoming' | 'outgoing' | null; neighborhood?: RetrievalNeighborhood | null };

function isRetrievalFrame(value: unknown, previous: number): value is RetrievalFrame {
  if (!value || typeof value !== 'object') return false;
  const frame = value as Partial<RetrievalFrame>;
  if (frame.sequence !== previous + 1 || frame.sequence > 41) return false;
  if (frame.stage === 'native_retrieval') return true;
  if (frame.stage === 'names') {
    const validEntries = (entries: unknown, maxLength: number) => Boolean(entries && typeof entries === 'object'
      && !Array.isArray(entries) && Object.entries(entries).length <= 32
      && Object.entries(entries).every(([id, value]) => id.length > 0 && id.length <= 256
        && typeof value === 'string' && value.trim() && value.length <= maxLength));
    return validEntries(frame.labels, 128) && (frame.kinds === undefined || validEntries(frame.kinds, 64));
  }
  if (frame.stage === 'source') {
    return (frame.operation === 'search' && frame.label === null)
      || (frame.operation === 'read' && (frame.label === null
        || typeof frame.label === 'string' && frame.label.length <= 128));
  }
  if (frame.stage === 'pruning') {
    return typeof frame.total === 'number' && Number.isSafeInteger(frame.total) && frame.total > 0
      && Array.isArray(frame.labels) && frame.labels.length <= Math.min(8, frame.total)
      && frame.labels.every(label => typeof label === 'string' && label.length <= 128);
  }
  if (frame.stage === 'intent') {
    return Array.isArray(frame.options) && frame.options.length <= 8
      && frame.options.every(option => typeof option === 'string' && option.length <= 64)
      && typeof frame.selected === 'string' && frame.options.includes(frame.selected);
  }
  const id = (value: unknown) => typeof value === 'string' && value.length > 0 && value.length <= 256;
  const label = (value: unknown) => value === null || typeof value === 'string' && value.length <= 128;
  return frame.stage === 'hop' && id(frame.from_id) && id(frame.to_id)
    && label(frame.from_label) && label(frame.to_label)
    && (frame.predicate == null || id(frame.predicate))
    && (frame.predicate_direction == null || frame.predicate_direction === 'incoming' || frame.predicate_direction === 'outgoing');
}

export type PlayFieldOrigin = Readonly<{field:"scene_note"|"closing_reflections"; review_revision:number}>;
export type SavedDiscussionOrigin =
  | {work:import("./types").WorldBuildAgentTurnRequestV1["primary_work"]; text_selection?:true}
  | {work:import("./types").WorldPlanAgentTurnRequestV1["primary_work"];
      playable_target?:import("./types").WorldPlanSelectedPlayableTargetV1; scene_saved?:true; text_selection?:true}
  | {work:import("./types").WorldPlayAgentTurnRequestV1["primary_work"];play_field?:PlayFieldOrigin;play_target:import("./types").WorldPlayTarget};

export type SavedLineup = Readonly<{encounter_id:string;revision:number}>;
export type PendingScene = Readonly<{document_id:string; scene_id:string; generation:number}>;
export type SavedSceneReply = Readonly<{target:PendingScene; revision:number; revision_n:number;
  work_revision_id:string; content_sha256:string}>;

export type DiscussionRequest = Omit<import("./types").WorldQuestionRequest, "surface" | "working_text" | "client_work_state"> & {
  authored_references?: import("./types").AuthoredReferencesV2;
  origin_work?: SavedDiscussionOrigin;
  saved_lineup?: SavedLineup;
  pending_scene?: PendingScene;
  surface: {surface_id:import("./types").DiscussionSurface; instance_id:string};
  client_work_state:"none";
};

export type StreamedWorldTurn = import("./types").WorldQuestionRequest | WorldBuildAgentTurnRequestV1 | WorldPlanAgentTurnRequestV1 | WorldPlayAgentTurnRequestV1;
export type RetrievalObserver = (frames: RetrievalFrame[]) => void;

/** Verify delivery identity without interpreting the reply's domain details. */
export function matchesTerminalReply(request: StreamedWorldTurn | DiscussionRequest, response: unknown) {
  if (response === null || typeof response !== "object") return false;
  const value = response as {
    turn_id?: unknown; client_thread_id?: unknown;
    surface?: { surface_id?: unknown; instance_id?: unknown };
    owner_scope?: { owner_id?: unknown };
  };
  return value.turn_id === request.turn_id && value.client_thread_id === request.client_thread_id
    && value.surface?.surface_id === request.surface.surface_id
    && value.surface?.instance_id === request.surface.instance_id
    && value.owner_scope?.owner_id === request.owner_scope.world_id;
}

/** One POST, one terminal. Missing transport output is uncertainty, never a retry. */
export async function readBuildConstructionStream(response:Response, request:StreamedWorldTurn | DiscussionRequest,
  onProgress:(progress:BuildObjectConstructionProgress)=>void, assertCurrent:()=>void=()=>undefined,
  onReply?:(event:BuildReplyEvent)=>void,
  onRetrieval?:RetrievalObserver, onTerminal?:()=>void,
  onDraft?:(event:Record<string,unknown>,open:()=>boolean)=>void):Promise<WorldPlanAgentTurnResponse> {
  if(!response.headers.get('content-type')?.startsWith('text/event-stream')||!response.body)
    throw new Error('The reply stream is unavailable. Check the saved request.');
  const reader=response.body.getReader();const decoder=new TextDecoder('utf-8',{fatal:true});
  let partialLine = "";
  const dataLines: string[] = [];
  let sequence=0;let identity:string|null=null;
  let retrievalSequence = 0;
  let activityAvailable = false;
  let replyReady = false;
  let draftOpen = !!onDraft;
  let replySequence = 0;
  let replyLength = 0;
  let replyInvalid = false;

  function reply(event: Record<string, unknown>) {
    if (!onReply || replyInvalid) return;
    if (event.kind === "activity_available") {
      if (activityAvailable || replyReady) return;
      activityAvailable = true;
      const claim = event.claim as Record<string, unknown> | undefined;
      const work = request.primary_work;
      const matched = claim && (work?.kind === "plan" || work?.kind === "build")
        && claim.surface === work.kind && claim.world_id === request.owner_scope.world_id
        && claim.document_id === work.object_id && uuid(claim.conversation_id)
        && uuid(claim.idempotency_key) && uuid(claim.turn_id);
      try { onReply(matched ? {kind: "activity_available", claim: {
        surface: work.kind, document_id: work.object_id, conversation_id: claim.conversation_id as string,
        idempotency_key: claim.idempotency_key as string, turn_id: claim.turn_id as string,
      }} : {kind: "activity_available"}); } catch { /* Observation only. */ }
      return;
    }
    if (event.kind === "reply_context_ready") {
      if (replyReady) return;
      replyReady = true;
      try { onReply({kind: "context_ready"}); } catch { /* Observation only. */ }
      return;
    }
    if (!replyReady || event.sequence !== replySequence + 1 || typeof event.text !== "string"
      || !event.text || replyLength + event.text.length > 262144) {
      replyInvalid = true;
      return;
    }
    replySequence += 1;
    replyLength += event.text.length;
    try { onReply({kind: "text", sequence: replySequence, text: event.text}); } catch { /* Observation only. */ }
  }
  const capability="build_write_capability" in request ? request.build_write_capability : undefined;
  let expectedBasis:string|null=null;
  try{if(capability)expectedBasis=stable(capability.basis);}catch{/* An invalid preview basis cannot discard the saved command result. */}
  let workingHash:string|null=null;
  try{if("build_draft_context" in request && request.build_draft_context)workingHash=await snapshotDigest(request.build_draft_context.snapshot);}catch{/* Preview hashing cannot discard the saved command result. */}
  let previousSteps:BuildPlanConstructionProgress['steps']=[];let incomplete=false;let previousObjective:string|null=null;
  function progress(value:unknown){
    if(!capability||expectedBasis===null||!value||typeof value!=='object')return;
    if(['dmb_build_plan_construction_v1','dmb_build_plan_construction_v2','dmb_build_plan_construction_v3'].includes(String((value as {schema?:string}).schema))){
      const p=value as BuildPlanConstructionProgress;
      if(!workingHash||!exact(p,['schema','placement_id','basis','world_id','conversation_id','client_turn_id','durable_turn_id','turn_attempt','working_snapshot_sha256','provider_attempt_id','sequence','status','steps',...(p.schema!=='dmb_build_plan_construction_v1'?['objective']:[])])
        ||p.placement_id!==capability.idempotency_key||p.world_id!==request.owner_scope.world_id
        ||p.conversation_id!==capability.conversation_id||p.client_turn_id!==request.turn_id
        ||!uuid(p.durable_turn_id)||!uuid(p.provider_attempt_id)||!Number.isSafeInteger(p.turn_attempt)||p.turn_attempt<1
        ||p.working_snapshot_sha256!==workingHash||stable(p.basis)!==expectedBasis
        ||!Number.isSafeInteger(p.sequence)||p.sequence<=sequence||!['building','incomplete'].includes(p.status)
        ||!Array.isArray(p.steps)||p.steps.some(row=>!row||typeof row!=='object'||!exact(row,p.schema==='dmb_build_plan_construction_v3'?['text','kind','selected']:['text','kind'])||p.schema==='dmb_build_plan_construction_v3'&&(!('selected' in row)||typeof row.selected!=='boolean')||typeof row.text!=='string'||!row.text.trim()||!['discuss','prepare_insertion'].includes(row.kind))
        ||p.schema!=='dmb_build_plan_construction_v1'&&(!(p.objective===null||typeof p.objective==='string'&&!!p.objective.trim())||p.objective===null&&p.steps.length>0||previousObjective!==null&&p.objective!==previousObjective)
        ||p.steps.length<previousSteps.length||previousSteps.some((row,index)=>{
          const step=p.steps[index];
          return row.text!==step.text||row.kind!==step.kind
            ||("selected" in row?row.selected:undefined)!==("selected" in step?step.selected:undefined);
        })
        ||incomplete&&p.status!=='incomplete')return;
      const next=stable([p.schema,p.placement_id,p.durable_turn_id,p.turn_attempt,p.provider_attempt_id,p.working_snapshot_sha256]);
      if(identity!==null&&identity!==next)return;
      identity=next;sequence=p.sequence;if(p.schema!=='dmb_build_plan_construction_v1')previousObjective=p.objective;for(let index=previousSteps.length;index<p.steps.length;index++)previousSteps.push({...p.steps[index]});incomplete=p.status==='incomplete';
      try{onProgress(p);}catch{/* Observation cannot change the final receipt. */}
      return;
    }
    const p=value as BuildConstructionProgress;
    if(p.schema!=='dmb_build_construction_v1'||p.action_id!==capability.idempotency_key
      ||p.conversation_id!==capability.conversation_id||stable(p.basis)!==expectedBasis
      ||p.origin?.client_turn_id!==request.turn_id||typeof p.origin?.durable_turn_id!=='string'
      ||!Number.isSafeInteger(p.origin.turn_attempt)||p.origin.turn_attempt<1
      ||typeof p.origin.broker_operation_id!=='string'||!p.origin.broker_operation_id
      ||!/^[a-f0-9]{64}$/.test(p.origin.arguments_sha256)||!/^[a-f0-9]{64}$/.test(p.reservation_sha256)
      ||typeof p.provider_attempt_id!=='string'||!p.provider_attempt_id
      ||!Number.isSafeInteger(p.sequence)||p.sequence<=sequence||typeof p.markdown!=='string'
      ||!['building','incomplete','ready'].includes(p.status))return;
    const next=stable([p.schema,p.action_id,p.reservation_sha256,p.origin,p.provider_attempt_id]);
    if(identity!==null&&next!==identity)return;
    identity=next;sequence=p.sequence;
    // A retired view cannot interrupt the durable command's final reconciliation.
    try{onProgress(p);}catch{/* Preview is observation only. */}
  }
  try{
    while(true){
      const chunk=await reader.read();assertCurrent();
      // Scan only new text. A large terminal JSON line can span many reads.
      const text = decoder.decode(chunk.value, {stream: !chunk.done});
      let start = 0;
      let end: number;
      while ((end = text.indexOf("\n", start)) >= 0) {
        let line = partialLine + text.slice(start, end);
        partialLine = "";
        start = end + 1;
        if (line.endsWith("\r")) line = line.slice(0, -1);
        if (line) {
          if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
          continue;
        }
        const data = dataLines.join("\n");
        dataLines.length = 0;
        if(!data)continue;
        const event=JSON.parse(data) as Record<string,unknown>;
        if(event.schema!=='dmb_build_turn_stream_v1'||event.client_turn_id!==request.turn_id)
          throw new Error('The reply stream belongs to another request. Check its saved outcome.');
        // Even malformed reply output closes the earlier private read window.
        if (event.kind === "reply_context_ready" || event.kind === "reply_text") draftOpen = false;
        if(event.kind==='draft_requested'){
          if (draftOpen && onDraft) {
            const read = onDraft;
            onDraft = undefined;
            read(event, () => draftOpen);
          }
          continue;
        }
        if(event.kind==='construction'){progress(event.progress);continue;}
        if(event.kind==='activity_available'||event.kind==='reply_context_ready'||event.kind==='reply_text'){reply(event);continue;}
        if (event.kind === 'retrieval_trail') {
          const frames: RetrievalFrame[] = [];
          if (onRetrieval && Array.isArray(event.frames) && event.frames.length <= 41) {
            for (const frame of event.frames) {
              if (!isRetrievalFrame(frame, retrievalSequence)) break;
              if (frame.stage === 'hop' && frame.neighborhood != null && !isRetrievalNeighborhood(frame.neighborhood)) {
                frames.push({...frame, neighborhood: null});
              } else {
                frames.push(frame);
              }
              retrievalSequence += 1;
            }
            if (frames.length) try { onRetrieval(frames); } catch { /* Observation only. */ }
          }
          continue;
        }
        if(event.kind==='error'&&Number.isSafeInteger(event.status)){
          try { onTerminal?.(); } catch { /* Observation only. */ }
          throw new ConstructionStreamError(event.status as number,event.detail);
        }
        if(event.kind==='result'&&event.response&&typeof event.response==='object'){
          const matches = matchesTerminalReply(request, event.response);
          if (request.primary_work === null && !matches) throw new Error("The reply belongs to another World question.");
          if (onTerminal && matches) {
            try { onTerminal(); } catch { /* Observation only. */ }
          }
          return event.response as WorldPlanAgentTurnResponse;
        }
        throw new Error('The reply stream was invalid. Check the saved request.');
      }
      partialLine += text.slice(start);
      if(chunk.done)throw new Error('The reply stream stopped. Check the saved request before retrying.');
    }
  }finally{
    draftOpen = false;
    try{await reader.cancel();}catch{/* Cleanup cannot replace an already observed outcome. */}
    reader.releaseLock();
  }
}
