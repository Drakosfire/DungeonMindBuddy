import type {NativeStatementAnswerContextV1} from '../api/types';
import {exact,canonical} from './sourcePassageProtocol';
const record=(v:unknown):v is Record<string,unknown>=>typeof v==='object'&&v!==null&&!Array.isArray(v);
const hash=(v:unknown):v is string=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
const text=(v:unknown):v is string=>typeof v==='string'&&v.trim().length>0;
export async function nativeTextDigest(value:string){
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value));
  return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
}
export function nativeAnswerText(context:NativeStatementAnswerContextV1){
  const prefix={source_report:'Source reports: ',proposal:'Possibility: ',limitation:'Limitation: '};
  return context.completion?.answer_segments.map(s=>prefix[s.kind]+s.text).join('\n')??null;
}
export function isNativeStatementContext(value:unknown,worldId:string):value is NativeStatementAnswerContextV1{
  if(!exact(value,['schema','receipt','completion','delivery_replay'])||value.schema!=='dmb_native_statement_answer_context_v1'||typeof value.delivery_replay!=='boolean')return false;
  const r=value.receipt;
  if(!exact(r,['schema','selection','frame','user_text','provenance_sha256','context_receipt_sha256'])
    ||r.schema!=='dmb_native_statement_context_receipt_v1'||!hash(r.provenance_sha256)||!hash(r.context_receipt_sha256)||!text(r.user_text))return false;
  const f=r.frame,s=r.selection;
  if(!exact(s,['schema','managedWorldId','campaignId','revisionId','subjectId','domainRef','profileRef'])||s.schema!=='dmb_native_statement_selection_v1'
    ||!exact(f,['schema','authority','managed_world_id','native_world_id','binding_version','campaign_id','role','revision_id','domain_ref','profile_ref','subject_id','status','gap_codes','supports','universal_absence_claimed'])
    ||f.schema!=='dmb_native_statement_frame_v1'||f.authority!=='native_vnext'||f.managed_world_id!==worldId||s.managedWorldId!==worldId
    ||s.campaignId!==f.campaign_id||s.revisionId!==f.revision_id||s.subjectId!==f.subject_id||!text(f.subject_id)||!f.subject_id.startsWith('ent:')
    ||!text(f.native_world_id)||!Number.isSafeInteger(f.binding_version)||Number(f.binding_version)<1||!['gm','player'].includes(String(f.role))
    ||f.universal_absence_claimed!==false||!['complete','partial','no_visible_statements'].includes(String(f.status))
    ||!Array.isArray(f.gap_codes)||!f.gap_codes.every(text)||!Array.isArray(f.supports)
    ||canonical(s.domainRef)!==canonical(f.domain_ref)||canonical(s.profileRef)!==canonical(f.profile_ref))return false;
  for(const ref of [f.domain_ref,f.profile_ref])if(!exact(ref,['authority_id','revision','descriptor_sha256'])||!text(ref.authority_id)||!text(ref.revision)||!hash(ref.descriptor_sha256))return false;
  const supports=new Map<string,Record<string,unknown>>();
  for(const support of f.supports){
    if(!record(support)||!text(support.statement_id)||supports.has(support.statement_id)||!record(support.payload)
      ||support.payload.embedded_content_factive!==false||support.payload.assertion_target!=='source_statement'
      ||!Array.isArray(support.payload.referents)||!support.payload.referents.includes(f.subject_id)
      ||!hash(support.semantic_digest)||!text(support.source_artifact_id)||!text(support.source_revision_id)||!hash(support.source_body_sha256)
      ||!Number.isSafeInteger(support.clause_start_byte)||Number(support.clause_start_byte)<0||!Number.isSafeInteger(support.clause_end_byte)
      ||Number(support.clause_end_byte)<=Number(support.clause_start_byte)||!hash(support.clause_sha256)||!text(support.clause_text)
      ||!record(support.publication_receipt)||!text(support.publication_receipt.published_revision_id))return false;
    const p=support.payload,clause=p.clause;
    if(!exact(p,['schema','clause','quote','meaning','mode','reporter','referents','uncertainty','qualifications','episode','source_order','embedded_content_factive','assertion_target','visibility','proof'])
      ||p.schema!=='dmb_source_statement_v1'||!['narrator','reported','uncertain'].includes(String(p.mode))
      ||(p.reporter!==null&&!text(p.reporter))||(p.mode==='reported'&&!text(p.reporter))
      ||!text(p.meaning)||!text(p.episode)||!Array.isArray(p.uncertainty)||!p.uncertainty.every(text)
      ||!record(p.qualifications)||!Object.keys(p.qualifications).length||!Object.values(p.qualifications).every(text)
      ||!Array.isArray(p.source_order)||p.quote!==support.clause_text
      ||!exact(clause,['world','campaign','logical_source','source_sha256','start_byte','end_byte','clause_sha256'])
      ||clause.world!==f.native_world_id||clause.campaign!==f.campaign_id||clause.source_sha256!==support.source_body_sha256
      ||clause.start_byte!==support.clause_start_byte||clause.end_byte!==support.clause_end_byte||clause.clause_sha256!==support.clause_sha256
      ||!exact(p.proof,['source_admission_id','evidence_ref_id'])||!text(p.proof.source_admission_id)||!text(p.proof.evidence_ref_id))return false;
    supports.set(support.statement_id,support);
  }
  if(f.status==='complete'&&(!supports.size||f.gap_codes.length)||f.status==='partial'&&!f.gap_codes.length
    ||f.status==='no_visible_statements'&&(supports.size||f.gap_codes.length))return false;
  const c=value.completion;
  if(c===null)return true;
  if(!exact(c,['schema','surface_id','context_receipt_sha256','answer_context_status','answer_segments','native_clause_citations'])
    ||c.schema!=='dmb_native_statement_completion_v1'||c.surface_id!=='plan'||c.context_receipt_sha256!==r.context_receipt_sha256
    ||!['source_attributed','source_attributed_partial','insufficient_evidence'].includes(String(c.answer_context_status))
    ||!Array.isArray(c.answer_segments)||!c.answer_segments.length||!Array.isArray(c.native_clause_citations))return false;
  const wanted=new Set<string>(),seen=new Set<string>();
  for(const [i,seg] of c.answer_segments.entries()){
    if(!exact(seg,['kind','text','statement_ids'])||!['source_report','proposal','limitation'].includes(String(seg.kind))||!text(seg.text)
      ||!Array.isArray(seg.statement_ids)||Boolean(seg.statement_ids.length)!==(seg.kind==='source_report')
      ||new Set(seg.statement_ids).size!==seg.statement_ids.length)return false;
    for(const id of seg.statement_ids){if(!text(id)||!supports.has(id))return false;wanted.add(`${i}:${id}`);}
  }
  for(const cite of c.native_clause_citations){
    if(!exact(cite,['segment_index','statement_id','provider_attempt_id','envelope_sha256','context_receipt_sha256','managed_world_id','native_world_id','campaign_id','read_revision_id','publication_revision_id','source_artifact_id','source_revision_id','body_sha256','start_byte','end_byte','clause_sha256','semantic_digest'])
      ||!text(cite.statement_id)||!Number.isSafeInteger(cite.segment_index)||!text(cite.provider_attempt_id)||!hash(cite.envelope_sha256)
      ||cite.context_receipt_sha256!==r.context_receipt_sha256||cite.managed_world_id!==worldId||cite.native_world_id!==f.native_world_id
      ||cite.campaign_id!==f.campaign_id||cite.read_revision_id!==f.revision_id)return false;
    const support=supports.get(cite.statement_id),key=`${cite.segment_index}:${cite.statement_id}`;
    if(!support||!wanted.has(key)||seen.has(key)||!record(support.publication_receipt)||cite.publication_revision_id!==support.publication_receipt.published_revision_id
      ||cite.source_artifact_id!==support.source_artifact_id||cite.source_revision_id!==support.source_revision_id||cite.body_sha256!==support.source_body_sha256
      ||cite.start_byte!==support.clause_start_byte||cite.end_byte!==support.clause_end_byte||cite.clause_sha256!==support.clause_sha256||cite.semantic_digest!==support.semantic_digest)return false;
    seen.add(key);
  }
  return seen.size===wanted.size&&((c.answer_context_status==='insufficient_evidence')===!seen.size)
    &&(!seen.size||c.answer_context_status===(f.status==='partial'?'source_attributed_partial':'source_attributed'));
}
export async function nativeStatementDigestsBound(context:NativeStatementAnswerContextV1,provenance:unknown){
  const {context_receipt_sha256,...payload}=context.receipt;
  if(await nativeTextDigest(canonical(payload))!==context_receipt_sha256||await nativeTextDigest(canonical(provenance))!==context.receipt.provenance_sha256)return false;
  for(const s of context.receipt.frame.supports){
    const {proof:_,...meaning}=s.payload;
    if(await nativeTextDigest(canonical(meaning))!==s.semantic_digest||await nativeTextDigest(s.clause_text)!==s.clause_sha256
      ||new TextEncoder().encode(s.clause_text).length!==s.clause_end_byte-s.clause_start_byte)return false;
  }
  return true;
}


export function isNativeClauseCitation(v:unknown,receiptHash:string):v is import('../api/types').NativeStatementClauseCitationV1 {
  return isNativeClauseCitationShape(v)&&v.context_receipt_sha256===receiptHash;
}
export function isNativeClauseCitationShape(v:unknown):v is import('../api/types').NativeStatementClauseCitationV1 {
  return exact(v,['segment_index','statement_id','provider_attempt_id','envelope_sha256','context_receipt_sha256',
    'managed_world_id','native_world_id','campaign_id','read_revision_id','publication_revision_id','source_artifact_id',
    'source_revision_id','body_sha256','start_byte','end_byte','clause_sha256','semantic_digest'])
    && Number.isSafeInteger(v.segment_index) && Number(v.segment_index)>=0
    && [v.statement_id,v.provider_attempt_id,v.managed_world_id,v.native_world_id,v.campaign_id,v.read_revision_id,
      v.publication_revision_id,v.source_artifact_id,v.source_revision_id].every(text)
    && [v.envelope_sha256,v.body_sha256,v.clause_sha256,v.semantic_digest].every(hash)
    && hash(v.context_receipt_sha256) && Number.isSafeInteger(v.start_byte) && Number(v.start_byte)>=0
    && Number.isSafeInteger(v.end_byte) && Number(v.end_byte)>Number(v.start_byte);
}

function isNativeQueryBase(v:unknown,worldId:string,schema:string,extraKeys:string[]=[]):boolean {
  if(exact(v,['schema','managed_world_id','reason']) && v.schema==='dmb_native_plan_query_unavailable_v1')
    return v.managed_world_id===worldId && ['native_graph_binding_unavailable','native_graph_head_unavailable'].includes(String(v.reason));
  if(!exact(v,['schema','authority','question','search_result_sha256','discovered_entity_ids','matches','status','gap_codes','universal_absence_claimed',...extraKeys])
    || v.schema!==schema || !text(v.question) || !hash(v.search_result_sha256)
    || v.universal_absence_claimed!==false || !Array.isArray(v.discovered_entity_ids) || !v.discovered_entity_ids.every(text)
    || new Set(v.discovered_entity_ids).size!==v.discovered_entity_ids.length || !Array.isArray(v.matches)
    || !['complete','partial'].includes(String(v.status)) || !Array.isArray(v.gap_codes) || !v.gap_codes.every(text)
    || (v.status==='partial')!==!!v.gap_codes.length) return false;
  const a=v.authority;
  return isNativeQueryAuthority(a,worldId)
    && statementMatches(v.matches,v.discovered_entity_ids,a.scope_mode==='campaign'?String(a.campaign_id):null);
}

function isNativeQueryAuthority(a:unknown,worldId:string):a is import('../api/types').NativePlanQueryV2['authority'] {
  if(!exact(a,['schema','managed_world_id','native_world_id','binding_version','revision_id','domain_ref','profile_ref',
    'acquisition_epoch','role','scope_mode','campaign_id','session_id']) || a.schema!=='dmb_native_plan_query_authority_v1'
    || a.managed_world_id!==worldId || !text(a.native_world_id) || !text(a.revision_id) || a.role!=='gm'
    || !Number.isSafeInteger(a.binding_version) || Number(a.binding_version)<1
    || !Number.isSafeInteger(a.acquisition_epoch) || Number(a.acquisition_epoch)<0
    || !['world','campaign'].includes(String(a.scope_mode)) || !(a.campaign_id===null || text(a.campaign_id))
    || a.scope_mode==='campaign' && !text(a.campaign_id) || !(a.session_id===null || text(a.session_id))
    || a.session_id!==null && !text(a.campaign_id)) return false;
  for(const r of [a.domain_ref,a.profile_ref])
    if(!exact(r,['authority_id','revision','descriptor_sha256']) || !text(r.authority_id) || !text(r.revision) || !hash(r.descriptor_sha256))return false;
  return true;
}
export function isNativePlanGraphQueryPending(q: unknown, worldId: string): q is import('../api/types').NativePlanGraphQueryPendingV1 {
  const authorityPresent = typeof q === 'object' && q !== null && 'authority' in q;
  return exact(q, ['schema', 'question', ...(authorityPresent ? ['authority'] : [])])
    && q.schema === 'dmb_native_plan_graph_query_pending_v1' && text(q.question)
    && (!authorityPresent || isNativeQueryAuthority(q.authority, worldId));
}

export function isNativeBuildQueryPending(q:unknown,worldId:string):q is import('../api/types').NativeBuildQueryPendingV1 {
  return exact(q,['schema','authority','question'])&&q.schema==='dmb_native_build_query_pending_v1'
    &&text(q.question)&&isNativeQueryAuthority(q.authority,worldId)
    &&q.authority.scope_mode==='world'&&q.authority.campaign_id===null&&q.authority.session_id===null;
}

function statementMatches(matches:unknown,discovered:unknown[],campaign:string|null):boolean {
  if(!Array.isArray(matches))return false;
  const seen=new Set<string>();
  for(const m of matches) {
    if(!exact(m,['statement_id','discovered_entity_ids','discovery_assertion_ids','campaign_id','logical_source','episode','label'])
      || !text(m.statement_id) || !m.statement_id.startsWith('ent:') || seen.has(m.statement_id)
      || !text(m.campaign_id) || campaign!==null && m.campaign_id!==campaign
      || ![m.episode,m.label].every(text) || !Array.isArray(m.discovered_entity_ids) || !m.discovered_entity_ids.length
      || !m.discovered_entity_ids.every((id:unknown)=>text(id)&&discovered.includes(id))
      || !Array.isArray(m.discovery_assertion_ids) || !m.discovery_assertion_ids.length || !m.discovery_assertion_ids.every(text)
      || !exact(m.logical_source,['namespace','object_id']) || ![m.logical_source.namespace,m.logical_source.object_id].every(text))return false;
    seen.add(m.statement_id);
  }
  return true;
}

function assertionMatches(matches:unknown,discovered:unknown[]):boolean {
  if(!Array.isArray(matches))return false;
  const seen=new Set<string>();
  return matches.every(m=>{
    if(!exact(m,['assertion_id','subject_entity_id','discovered_entity_ids','assertion_sha256','label'])
      ||typeof m.assertion_id!=='string'||!m.assertion_id||seen.has(m.assertion_id)||typeof m.subject_entity_id!=='string'
      ||typeof m.label!=='string'||!m.label||typeof m.assertion_sha256!=='string'||!/^[a-f0-9]{64}$/.test(m.assertion_sha256)
      ||!Array.isArray(m.discovered_entity_ids)||!m.discovered_entity_ids.length
      ||!m.discovered_entity_ids.every((id:unknown)=>discovered.includes(id)))return false;
    seen.add(m.assertion_id);return true;
  });
}

export function isNativePlanQuery(v:unknown,worldId:string):v is import('../api/types').PlanNativeContextReceiptV1['native_query'] {
  if(typeof v!=='object'||v===null||!('schema' in v)||v.schema!=='dmb_native_plan_query_v2')
    return isNativeQueryBase(v,worldId,'dmb_native_plan_query_v1');
  const q=v as Record<string,unknown>;
  return isNativeQueryBase(v,worldId,'dmb_native_plan_query_v2',['assertion_matches'])
    &&Array.isArray(q.discovered_entity_ids)&&assertionMatches(q.assertion_matches,q.discovered_entity_ids);
}

/** Human targets remain separate from search hits; this checks presentation only. */
export function isNativeGraphQuery(v:unknown,worldId:string):v is Exclude<import('../api/types').SurfaceNativeContextReceiptV1['native_query'],import('../api/types').NativeBuildQueryPendingV1> {
  if(typeof v!=='object'||v===null||!('schema' in v)||!['dmb_native_graph_query_v3','dmb_native_graph_query_v4'].includes(String(v.schema)))
    return isNativePlanQuery(v,worldId)&&v.schema!=='dmb_native_plan_query_v1';
  const q=v as Record<string,unknown>;
  const objectUnits=q.schema==='dmb_native_graph_query_v4';
  if(!isNativeQueryBase(q,worldId,String(q.schema),['assertion_matches','authored_targets',...(objectUnits?['object_matches',...(Object.hasOwn(q,'discovery_hops')?['discovery_hops']:[])]:[])])
    ||!Array.isArray(q.discovered_entity_ids)||!assertionMatches(q.assertion_matches,q.discovered_entity_ids)
    ||!Array.isArray(q.authored_targets)||typeof q.authority!=='object'||q.authority===null
    ||!('scope_mode' in q.authority)||q.authority.scope_mode!=='world'
    ||!('campaign_id' in q.authority)||q.authority.campaign_id!==null)return false;
  if(objectUnits){
    if(!Array.isArray(q.object_matches)||q.object_matches.length!==q.discovered_entity_ids.length)return false;
    const objects=new Set<string>();
    for(const m of q.object_matches){
      if(!exact(m,['entity_id','label'])||!text(m.entity_id)||!text(m.label)||objects.has(m.entity_id)
        ||!q.discovered_entity_ids.includes(m.entity_id))return false;
      objects.add(m.entity_id);
    }
  }
  if (objectUnits && Object.hasOwn(q, 'discovery_hops')) {
    if (!Array.isArray(q.discovery_hops) || q.discovery_hops.length > 32) return false;
    const statements = new Map((q.matches as import('../api/types').NativeGraphQueryV4['matches']).map(match => [match.statement_id, match]));
    const assertions = new Map((q.assertion_matches as import('../api/types').NativeGraphQueryV4['assertion_matches']).map(match => [match.assertion_id, match]));
    const targets = new Set(q.discovered_entity_ids);
    for (const hop of q.discovery_hops) {
      const hasPredicate = typeof hop === 'object' && hop !== null && 'predicate' in hop;
      const hasDirection = typeof hop === 'object' && hop !== null && 'predicate_direction' in hop;
      if (!exact(hop, ['relationship_id', 'from_node_id', 'to_node_id',
        ...(hasPredicate ? ['predicate'] : []), ...(hasDirection ? ['predicate_direction'] : [])])
        || (hasPredicate && (!text(hop.predicate) || Array.from(hop.predicate).length > 256))
        || (hasDirection && hop.predicate_direction !== 'incoming' && hop.predicate_direction !== 'outgoing')
        || !text(hop.relationship_id) || !text(hop.from_node_id) || !text(hop.to_node_id)
        || [hop.relationship_id, hop.from_node_id, hop.to_node_id].some(id => Array.from(id).length > 256)
        || targets.has(hop.to_node_id)) return false;
      const statement = statements.get(hop.to_node_id);
      const assertion = assertions.get(hop.relationship_id);
      if (!(statement?.discovered_entity_ids.includes(hop.from_node_id)
          && statement.discovery_assertion_ids.includes(hop.relationship_id))
        && !(assertion?.subject_entity_id === hop.to_node_id
          && assertion.discovered_entity_ids.includes(hop.from_node_id))) return false;
      targets.add(hop.to_node_id);
    }
  }
  const seen=new Set<string>();
  return q.authored_targets.every(t=>{
    if(!exact(t,['node_id','selection_revision_id','matches','assertion_matches','status','gap_codes'])
      ||!text(t.node_id)||seen.has(t.node_id)||!text(t.selection_revision_id)
      ||!['complete','partial','unavailable'].includes(String(t.status))||!Array.isArray(t.gap_codes)||!t.gap_codes.every(text)
      ||(t.status==='complete')!==!t.gap_codes.length||t.status!=='complete'&&q.status!=='partial'
      ||!statementMatches(t.matches,[t.node_id],null)||!assertionMatches(t.assertion_matches,[t.node_id]))return false;
    const matches=[...(t.matches as {discovered_entity_ids:string[]}[]),...(t.assertion_matches as {discovered_entity_ids:string[]}[])];
    if(matches.some(m=>m.discovered_entity_ids.length!==1||m.discovered_entity_ids[0]!==t.node_id)
      ||t.status==='unavailable'&&matches.length)return false;
    seen.add(t.node_id);return true;
  });
}
