import type {WorldBuildSourceCompletion,SurfaceSourceCompletionV1} from "../api/types";

type ObjectValue = Record<string, unknown>;
const record = (v: unknown): v is ObjectValue => !!v && typeof v === "object" && !Array.isArray(v);
export const exact = (v: unknown, keys: string[]): v is ObjectValue => record(v)
  && Object.keys(v).length === keys.length && keys.every(key => key in v);
const digest = (v: unknown): v is string => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
const uuid = (v: unknown): v is string => typeof v === "string" && /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(v);
const boundedText = (v: unknown, max: number): v is string => typeof v === "string" && !!v.trim() && v.length <= max;

/** Actual saved source stamp, without a receipt or evidence admission claim. */
export function isBuildSourceBasis(value:unknown,worldId:string):value is import('../api/types').WorldBuildGraphReceiptV1['source_basis'] {
  return exact(value,['world_id','document_id','registry_revision','content_sha256','visibility'])
    &&value.world_id===worldId&&typeof value.document_id==='string'&&!!value.document_id
    &&Number.isSafeInteger(value.registry_revision)&&Number(value.registry_revision)>0&&digest(value.content_sha256)
    &&['internal','player_safe'].includes(String(value.visibility));
}

export function isDraftReferenceClaim(v:unknown):v is Extract<import('../api/types').WorldBuildRelatedPageCompletionV1['answer_segments'][number],{kind:'draft_reference_claim'}> {
  return exact(v,['kind','text','draft_record_id'])&&v.kind==='draft_reference_claim'&&typeof v.text==='string'&&!!v.text.trim()&&uuid(v.draft_record_id);
}
export function isRelatedPageClaim(v:unknown,worldId?:string):v is Extract<import('../api/types').WorldBuildRelatedPageCompletionV1['answer_segments'][number],{kind:'related_page_claim'}> {
  if(!(exact(v,['kind','text','read_id','page'])||exact(v,['kind','text','read_id','page','passages']))
    ||v.kind!=='related_page_claim'||typeof v.text!=='string'||!v.text.trim()||!uuid(v.read_id))return false;
  if('passages' in v && (!Array.isArray(v.passages)||!v.passages.length||!v.passages.every(p=>
    exact(p,['start_byte','end_byte','content_sha256'])&&Number.isSafeInteger(p.start_byte)
    &&Number.isSafeInteger(p.end_byte)&&Number(p.start_byte)>=0&&Number(p.end_byte)>Number(p.start_byte)
    &&digest(p.content_sha256))))return false;
  const p=v.page;
  const keys=['world_id','document_id','registry_revision','title','visibility','content_sha256'];
  if(record(p) && 'recap' in p) {
    const r=p.recap;
    if(!exact(r,['document_class','campaign_id','session']) || r.document_class!=='recap'
      || typeof r.campaign_id!=='string' || !/^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(r.campaign_id)
      || !Number.isSafeInteger(r.session) || Number(r.session)<1 || Number(r.session)>2147483647)return false;
    keys.push('recap');
  }
  return exact(p,keys)&&typeof p.world_id==='string'&&!!p.world_id&&p.world_id===worldId&&uuid(p.document_id)
    &&Number.isSafeInteger(p.registry_revision)&&Number(p.registry_revision)>=1&&typeof p.title==='string'&&!!p.title.trim()&&['internal','player_safe'].includes(String(p.visibility))&&digest(p.content_sha256);
}
export function isSavedSourceClaim(v:unknown,sourceHash?:string):boolean {
  return exact(v,['kind','text','content_sha256'])&&v.kind==='saved_source_claim'&&typeof v.text==='string'&&!!v.text.trim()&&v.content_sha256===sourceHash;
}
/** Closed V2 presentation shape. APP independently owns actual receipt authorization. */
export function isBuildSourceCompletion(value: unknown, receiptHash: string, sourceHash: string, worldId?: string): value is WorldBuildSourceCompletion {
  return isSourceCompletion(value, receiptHash, sourceHash, undefined, worldId);
}
export function isSurfaceSourceCompletion(value: unknown, receiptHash: string, surface: "plan"|"play"): value is SurfaceSourceCompletionV1 {
  return isSourceCompletion(value, receiptHash, undefined, surface);
}
function isSourceCompletion(value: unknown, receiptHash: string, sourceHash?: string, surface?: "plan"|"play", worldId?:string): boolean {
  const selection = !surface && record(value) && ['dmb_build_intentional_response_completion_v3','dmb_build_relationship_review_completion_v3'].includes(String(value.schema));
  const objective = selection || !surface && record(value) && ['dmb_build_intentional_response_completion_v2','dmb_build_relationship_review_completion_v2'].includes(String(value.schema));
  const intentional = !surface && record(value) && ['dmb_build_intentional_response_completion_v1','dmb_build_intentional_response_completion_v2','dmb_build_intentional_response_completion_v3'].includes(String(value.schema));
  const relationship = intentional || !surface && record(value) && ["dmb_build_relationship_review_completion_v1","dmb_build_relationship_review_completion_v2","dmb_build_relationship_review_completion_v3"].includes(String(value.schema));
  const connected = relationship || !surface && record(value) && value.schema === "dmb_build_connected_page_review_completion_v1";
  const collaboration = connected || !surface && record(value) && value.schema === "dmb_build_collaboration_completion_v1";
  const related = collaboration || !surface && record(value) && value.schema === "dmb_build_related_page_completion_v1";
  const draft = related || !surface && record(value) && value.schema === "dmb_build_draft_context_completion_v1";
  const named = draft || surface !== undefined || (record(value) && value.schema === "dmb_build_graph_completion_v3");
  if (!exact(value, ["schema", "context_receipt_sha256", "answer_basis", "answer_context_status", "answer_segments", "citation_map", "source_citations", ...(surface ? ["surface_id"] : []), ...(collaboration ? ["collaboration"] : [])])
    || value.schema !== (surface ? "dmb_surface_source_completion_v1" : intentional ? (selection ? 'dmb_build_intentional_response_completion_v3' : objective ? 'dmb_build_intentional_response_completion_v2' : 'dmb_build_intentional_response_completion_v1') : relationship ? (selection ? 'dmb_build_relationship_review_completion_v3' : objective ? 'dmb_build_relationship_review_completion_v2' : 'dmb_build_relationship_review_completion_v1') : connected ? "dmb_build_connected_page_review_completion_v1" : collaboration ? "dmb_build_collaboration_completion_v1" : related ? "dmb_build_related_page_completion_v1" : draft ? "dmb_build_draft_context_completion_v1" : named ? "dmb_build_graph_completion_v3" : "dmb_build_graph_completion_v2") || (surface && value.surface_id !== surface) || value.context_receipt_sha256 !== receiptHash
    || value.citation_map !== null || !Array.isArray(value.answer_segments) || (!value.answer_segments.length && !intentional)
    || value.answer_segments.length > 128 || !Array.isArray(value.source_citations) || value.source_citations.length > 16384
    || !(intentional ? ['discussion',"authored_grounded","authored_grounded_partial","source_grounded","source_grounded_partial","creative_proposal","insufficient_evidence"] : draft ? ["authored_grounded","authored_grounded_partial","source_grounded","source_grounded_partial","creative_proposal","insufficient_evidence"] : ["source_grounded", "source_grounded_partial", "source_insufficient_evidence"]).includes(String(value.answer_context_status))) return false;
  if (collaboration && !isCollaboration(value.collaboration,connected,relationship,objective,selection)) return false;
  if (intentional && !value.answer_segments.length && value.collaboration === null) return false;
  const claimIndices = new Set<number>();
  let saved = false, hasDraft = false;
  for (const [index, segment] of value.answer_segments.entries()) {
    if (!record(segment) || !(draft && (segment.kind === "draft_reference_claim" || segment.kind === "related_page_claim")
      ? typeof segment.text === "string" && !!segment.text.trim() : boundedText(segment.text, 4000))) return false;
    if (segment.kind === "source_passage_claim" || segment.kind === "connective") {
      if (!exact(segment, ["kind", "text"])) return false;
      if (segment.kind === "source_passage_claim") claimIndices.add(index);
    } else if (draft && segment.kind === "draft_reference_claim") {
      if (!isDraftReferenceClaim(segment)) return false;
      hasDraft = true;
    } else if (related && segment.kind === "related_page_claim") {
      if(!isRelatedPageClaim(segment,worldId))return false;
      hasDraft=true;
    } else if (surface && segment.kind === "proposal") {
      if (!exact(segment, ["kind", "text", "label"]) || !["invented_idea", "image_prompt"].includes(String(segment.label))) return false;
    } else if (!surface && segment.kind === "saved_source_claim") {
      if(!isSavedSourceClaim(segment,sourceHash))return false;
      saved = true;
    } else return false;
  }
  if (intentional ? !['working_draft_context','saved_source','saved_source_and_opened_passages','opened_source_passages','conversation'].includes(String(value.answer_basis)) : value.answer_basis !== (draft ? "working_draft_context" : saved ? "saved_source_and_opened_passages" : "opened_source_passages")) return false;
  if (intentional && ((value.answer_context_status === 'discussion' || value.answer_basis === 'conversation') && (claimIndices.size || saved || hasDraft) || value.answer_basis === 'conversation' && value.source_citations.length)) return false;
  if (draft && (String(value.answer_context_status).startsWith("authored_grounded") !== hasDraft
    || String(value.answer_context_status).startsWith("source_grounded") && !claimIndices.size && !saved)) return false;
  if (!draft && ((surface && !["source_grounded", "source_grounded_partial"].includes(String(value.answer_context_status))) || (value.answer_context_status === "source_insufficient_evidence" ? (claimIndices.size > 0 || saved) : !claimIndices.size))) return false;
  const cited = new Set<number>(), seen = new Set<string>();
  for (const citation of value.source_citations) {
    if (!exact(citation, ["segment_index", "text_sha256", "provider_attempt_id", "envelope_sha256", "read_event_id", "receipt", ...(named ? ["source_name"] : [])])
      || !Number.isSafeInteger(citation.segment_index) || !claimIndices.has(citation.segment_index as number)
      || !digest(citation.text_sha256) || !digest(citation.envelope_sha256)
      || !uuid(citation.provider_attempt_id) || !uuid(citation.read_event_id)
      || (named && (typeof citation.source_name !== "string" || !citation.source_name.trim()))) return false;
    const r = citation.receipt;
    if (!exact(r, ["source_read_id", "anchor_id", "evidence_ref_id", "source_artifact_id", "source_revision_id", "outcome", "content_sha256", "line_start", "line_end", "returned_chars", "truncated", "evidence_sufficiency_status"])
      || !boundedText(r.source_read_id, 128) || !boundedText(r.anchor_id, 256)
      || !boundedText(r.evidence_ref_id, 1024) || !boundedText(r.source_artifact_id, 256)
      || !boundedText(r.source_revision_id, 256) || !digest(r.content_sha256)
      || r.outcome !== "enough" || r.truncated !== false || r.evidence_sufficiency_status !== "sufficient"
      || !Number.isSafeInteger(r.returned_chars) || (r.returned_chars as number) < 1 || (r.returned_chars as number) > 12000
      || !((r.line_start === null && r.line_end === null) || (Number.isSafeInteger(r.line_start)
        && Number.isSafeInteger(r.line_end) && (r.line_start as number) > 0 && (r.line_end as number) >= (r.line_start as number)))) return false;
    const key = `${citation.segment_index}/${citation.read_event_id}/${r.source_read_id}`;
    if (seen.has(key)) return false;
    seen.add(key); cited.add(citation.segment_index as number);
  }
  return cited.size === claimIndices.size;
}

export function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (record(value)) return `{${Object.keys(value).sort().map(key => `${JSON.stringify(key)}:${canonical(value[key])}`).join(",")}}`;
  return JSON.stringify(value);
}


export function isCollaboration(value:unknown,connected=false,relationship=false,objective=false,selection=false):boolean {
  if(value===null)return true;
  if(!record(value))return false;
  const text=(v:unknown)=>typeof v==='string'&&!!v.trim();
  if(relationship&&value.kind==='relationship')return exact(value,['kind','read_id','quote','source','target','predicate','label','context'])&&uuid(value.read_id)&&[value.quote,value.predicate,value.label,value.context].every(text)&&[value.source,value.target].every(e=>exact(e,['label','kind'])&&text(e.label)&&text(e.kind));
  if(connected&&value.kind==='connected_page')return exact(value,['kind','title','read_id','quote','person_label','relationships','instructions'])&&boundedText(value.title,200)&&value.title===value.title.trim()&&!/[\n\r]/.test(value.title)&&uuid(value.read_id)&&boundedText(value.quote,4000)&&typeof value.instructions==='string'&&value.instructions.length<=8000&&(value.person_label===null||boundedText(value.person_label,200)&&value.person_label===value.person_label.trim()&&!/[\n\r]/.test(value.person_label))&&Array.isArray(value.relationships)&&value.relationships.length<=2&&value.relationships.every(x=>['owns','operates'].includes(String(x)))&&new Set(value.relationships).size===value.relationships.length&&Boolean(value.person_label)===Boolean(value.relationships.length);
  if(value.kind==='plan')return exact(value,objective?['kind','objective','steps']:['kind','steps'])&&(!objective||typeof value.objective==='string'&&!!value.objective.trim())&&Array.isArray(value.steps)&&value.steps.length>0&&value.steps.every(s=>exact(s,selection?['text','kind','selected']:['text','kind'])&&(!selection||typeof s.selected==='boolean')&&text(s.text)&&['discuss','prepare_insertion'].includes(String(s.kind)));
  if(value.kind==='questions') {
    if(!exact(value,['kind','questions']) || !Array.isArray(value.questions) || !value.questions.length) return false;
    const questions = value.questions;
    return questions.every(q => {
      if(exact(q,['text'])) return text(q.text);
      if(!exact(q,['text','options']) || !text(q.text)) return false;
      if(q.options===null) return true;
      if(questions.length!==1 || !Array.isArray(q.options) || q.options.length<2 || q.options.length>5
        || !q.options.every(option => typeof option === 'string' && text(option)
          && [...option].length <= 240 && !/[\0\uD800-\uDFFF]/u.test(option))) return false;
      return new Set(q.options.map(option=>option.trim().replace(/\s+/g,' ').toLowerCase().normalize('NFC'))).size===q.options.length;
    });
  }
  return false;
}


export function isContextualChoiceRequests(value:unknown, collaboration:unknown):value is string[] {
  if (!isCollaboration(collaboration) || typeof collaboration !== 'object' || collaboration === null
    || !('kind' in collaboration) || collaboration.kind !== 'questions'
    || !('questions' in collaboration) || !Array.isArray(collaboration.questions)
    || collaboration.questions.length !== 1) return false;
  const options = collaboration.questions[0].options;
  return Array.isArray(options) && Array.isArray(value) && value.length === options.length
    && value.every(request => typeof request === 'string' && request.trim() && [...request].length <= 2000);
}
