import {webcrypto} from 'node:crypto';
import {beforeEach,afterEach,expect,it,vi} from 'vitest';
import {authenticatedApiFetch} from './liveApi';
import {loadRecapSnapshot,sha256,witnessFromLines,readContext,buildExtension,extendEvidence,prepareRecap,confirmRecap,type Snapshot,type Context,type Confirmation} from './nativeRecapPublicationApi';
vi.mock('./liveApi',async original=>({...await original<typeof import('./liveApi')>(),authenticatedApiFetch:vi.fn()}));
let s:Snapshot;
beforeEach(async()=>{vi.stubGlobal('crypto',webcrypto);s={worldId:'managed',nativeWorldId:'native',bindingVersion:3,runId:'run',runRevision:2,campaignId:'campaign',sessionId:'session-8',artifactId:'app-source',sourceRevisionId:'00000000-0000-4000-8000-000000000001',sourceSha256:await sha256('😀 Ari arrived.\r\n'),candidateSha256:'a'.repeat(64),spanIndexSha256:'b'.repeat(64),sourceMarkdown:'😀 Ari arrived.\r\n'};});
afterEach(()=>{vi.restoreAllMocks();vi.unstubAllGlobals();vi.mocked(authenticatedApiFetch).mockReset();});
function respond(body:unknown,status=200){vi.mocked(authenticatedApiFetch).mockResolvedValueOnce({response:Response.json(body,{status})} as Awaited<ReturnType<typeof authenticatedApiFetch>>);}
function context():Context{return {schema:'dmb_native_recap_review_context_v1',publication:'not_performed',binding:{managed_world_id:'managed',native_world_id:'native',binding_version:3},campaign_id:'campaign',session_id:'session-8',source_artifact_id:s.artifactId,source_revision_id:s.sourceRevisionId,source_sha256:s.sourceSha256,native_source:{admission_id:'admission-real',source_artifact_id:'native-source',source_revision_id:'native-revision',body_sha256:s.sourceSha256},source_support:[],records:[],held_records:[],candidate_inventory:{},source_order:{},prepare_coordinates:{managed_world_id:'managed',campaign_id:'campaign',run_id:'run',expected_run_revision:2,candidate_sha256:s.candidateSha256,source_admission_run_id:'actual-admission-run',expected_parent_revision_id:'rev:parent',expected_source_authority_epoch:4}};}
function packet(c=context()):Confirmation{return {envelope:{purpose:'dmb_native_recap_confirm_v1',producer:'dungeonbuddy:reviewed-recap',prepared_change_id:'change',prepared_digest:'d'.repeat(64),expires_at:'2026-12-01T00:00:00Z',binding:c.binding as Record<string,string|number>,parent_context:{revision_id:'rev:parent',source_epoch:4},review:{...c.prepare_coordinates,selections:[]}},prepared:{opaque:'preserve'},token:'signed'};}
it('pins exact APP UUID, extraction revision and hashes in the read-only context request',async()=>{respond(context());await readContext(s);expect(JSON.parse(String(vi.mocked(authenticatedApiFetch).mock.calls[0][1]?.body))).toEqual({managed_world_id:'managed',campaign_id:'campaign',session_id:'session-8',run_id:'run',expected_run_revision:2,candidate_sha256:'a'.repeat(64),source_artifact_id:'app-source',source_revision_id:s.sourceRevisionId,source_sha256:s.sourceSha256});});
it.each(['world','space','source','revision','candidate','admission','epoch'])('refuses hostile context %s',async damage=>{const c=context();if(damage==='world')c.binding.managed_world_id='foreign';if(damage==='space')c.binding.native_world_id='foreign';if(damage==='source')c.source_artifact_id='foreign';if(damage==='revision')c.source_revision_id='foreign';if(damage==='candidate')c.prepare_coordinates.candidate_sha256='f'.repeat(64);if(damage==='admission')c.prepare_coordinates.source_admission_run_id='';if(damage==='epoch')c.prepare_coordinates.expected_source_authority_epoch=0;respond(c);await expect(readContext(s)).rejects.toThrow('does not match');});
it('derives non-BMP and CRLF witness bytes, not UTF16 or display offsets',async()=>{const w=await witnessFromLines(s,1,1,'Ari');expect(w).toEqual({startByte:5,endByte:8,text:'Ari',sha256:await sha256('Ari')});});
it('allows a deliberate proper subrange on a one-line source but refuses full context interval and duplicates',async()=>{s.sourceMarkdown='Ari arrived.';s.sourceSha256=await sha256(s.sourceMarkdown);await expect(witnessFromLines(s,1,1,s.sourceMarkdown)).rejects.toThrow('whole-body');expect((await witnessFromLines(s,1,1,'Ari')).endByte).toBe(3);s.sourceMarkdown='Ari Ari';s.sourceSha256=await sha256(s.sourceMarkdown);await expect(witnessFromLines(s,1,1,'Ari')).rejects.toThrow('exactly once');});
it('refuses source hash drift, stale line bounds and broken surrogate boundaries',async()=>{await expect(witnessFromLines({...s,sourceMarkdown:s.sourceMarkdown+'tail'},1,1,'Ari')).rejects.toThrow();await expect(witnessFromLines(s,2,2,'Ari')).rejects.toThrow('bounds');await expect(witnessFromLines(s,1,1,'\ud83d')).rejects.toThrow();});
it.each(['none','space','parent','source','admission','count','range','hash','binding','unchanged','skipped','self'])('extension validates actual Core receipt fields (%s)',async damage=>{
 const w=await witnessFromLines(s,1,1,'Ari'),request=buildExtension(s,context(),w,'extension:stable','2026-11-19T00:00:00Z');
 const receipt={schema_version:'dm_native_source_evidence_extension_receipt_v1',space_id:'native',extension_id:request.extension_id,original_admission_id:request.original_admission_id,original_admission_sha256:'c'.repeat(64),intent_sha256:'d'.repeat(64),source_artifact_id:'native-source',source_revision_id:'native-revision',source_authority_epoch:5,bindings:[{client_ref:request.spans[0].client_ref,span_id:'span',evidence_ref_id:'evidence'}],proofs:[{schema_version:'dm_native_utf8_span_v1',source_revision_id:'native-revision',span_id:'span',evidence_ref_id:'evidence',start_byte:5,end_byte:8,slice_sha256:w.sha256}],publication_receipt:{schema_version:'dm_knowledge_publication_receipt_v1',command_sha256:'a'.repeat(64),graph_payload_sha256:'b'.repeat(64),status:'published',space_id:'native',publication_id:request.extension_id,expected_parent_revision_id:'rev:parent',published_revision_id:'rev:extended'}};
 if(damage==='unchanged')receipt.source_authority_epoch=4;
 if(damage==='skipped')receipt.source_authority_epoch=6;
 if(damage==='self')receipt.publication_receipt.published_revision_id=request.expected_parent_revision_id;
 if(damage==='space')receipt.space_id='foreign';if(damage==='parent')receipt.publication_receipt.expected_parent_revision_id='rev:other';if(damage==='source')receipt.source_revision_id='other';if(damage==='admission')receipt.original_admission_id='other';if(damage==='count')receipt.proofs=[];if(damage==='range')receipt.proofs[0].start_byte=0;if(damage==='hash')receipt.proofs[0].slice_sha256='f'.repeat(64);if(damage==='binding')receipt.bindings[0].evidence_ref_id='other';
 respond({status:'committed',receipt});if(damage==='none')await expect(extendEvidence(s,request)).resolves.toHaveProperty('status','committed');else await expect(extendEvidence(s,request)).rejects.toThrow();
 expect(JSON.parse(String(vi.mocked(authenticatedApiFetch).mock.calls[0][1]?.body))).toEqual(request);
});
it.each(['none','body','epoch','schema','mixed','downgrade','status','header','child','command',
  'change','parent','span','foreign','self','substitution','origin'])('checks the record extension reply (%s)', async damage => {
  const w = await witnessFromLines(s, 1, 1, 'Ari');
  const request = buildExtension(s, context(), w, 'extension:stable', '2026-11-19T00:00:00Z');
  const publication = {
    schema_version: 'dm_knowledge_publication_receipt_v2', status: 'published',
    space_id: s.nativeWorldId, publication_id: request.extension_id,
    header_sha256: 'a'.repeat(64), change_sha256: 'b'.repeat(64),
    // Generated by Core RecordExtensionProof.command_sha256 for the exact UTF-8 fixture.
    command_sha256: '72bd85005ac9deb391c5a80dace89f9626e4646b2ae007f4c69ce0e228440773',
    expected_parent_revision_id: request.expected_parent_revision_id,
    published_revision_id: 'rev:' + 'a'.repeat(32),
  };
  const binding = {
    client_ref: request.spans[0].client_ref,
    span_id: 'span:0c9703ecc7d755223bb74330266835f7069c0c2a31889dbd6205a962bc79d9e9',
    evidence_ref_id: 'ev:b31443c73abc886795c362ef24dd04ada6807700781b6df54346a15c82c7d62f',
  };
  const receipt = {
    schema_version: 'dm_native_source_evidence_extension_receipt_v2',
    space_id: s.nativeWorldId, extension_id: request.extension_id,
    original_admission_id: request.original_admission_id, original_admission_sha256: 'd'.repeat(64),
    intent_sha256: 'e'.repeat(64), origin: {namespace: 'test', object_id: 'Ari 🗺', revision_id: 'v1'}, body_sha256: request.expected_body_sha256,
    source_artifact_id: request.source_artifact_id, source_revision_id: request.source_revision_id,
    source_authority_epoch: request.expected_source_authority_epoch + 1,
    bindings: [binding], publication_receipt: publication,
    proofs: [{schema_version: 'dm_native_utf8_span_v1', source_revision_id: request.source_revision_id,
      span_id: binding.span_id, evidence_ref_id: binding.evidence_ref_id, start_byte: w.startByte,
      end_byte: w.endByte, slice_sha256: w.sha256}],
  };
  if (damage === 'self') request.expected_parent_revision_id = publication.expected_parent_revision_id = publication.published_revision_id;
  if (damage === 'substitution') publication.command_sha256 = 'f'.repeat(64);
  if (damage === 'origin') receipt.origin.revision_id = 'other';
  if (damage === 'body') receipt.body_sha256 = 'f'.repeat(64);
  if (damage === 'epoch') receipt.source_authority_epoch++;
  if (damage === 'schema') publication.schema_version = 'dm_knowledge_publication_receipt_v1';
  if (damage === 'mixed') Object.assign(publication, {graph_payload_sha256: 'f'.repeat(64)});
  if (damage === 'downgrade') receipt.schema_version = 'dm_native_source_evidence_extension_receipt_v1';
  if (damage === 'status') publication.status = 'pending';
  if (damage === 'header') publication.header_sha256 = 'a'.repeat(32);
  if (damage === 'child') publication.published_revision_id = 'rev:' + 'f'.repeat(32);
  if (damage === 'command') publication.command_sha256 = '';
  if (damage === 'change') publication.change_sha256 = 'invalid';
  if (damage === 'parent') publication.expected_parent_revision_id = 'other';
  if (damage === 'span') receipt.proofs[0].end_byte++;
  if (damage === 'foreign') publication.publication_id = 'other';
  respond({status:'committed', receipt});
  const result = extendEvidence(s, request);
  if (damage === 'none') await expect(result).resolves.toEqual({status:'committed', receipt});
  else await expect(result).rejects.toThrow(damage === 'span' ? 'span proof' : 'Retain and retry');
  const init = vi.mocked(authenticatedApiFetch).mock.calls[0][1];
  expect(new Headers(init?.headers).get('Accept')).toBe('application/json;profile=dm_native_source_evidence_extension_receipt_v2, application/json');
  expect(init?.body).toBe(JSON.stringify(request));
});
it('rejects wrong confirmation receipts and preserves the full signed packet on exact replay',async()=>{const p=packet(),result={prepared_change_id:'change',dungeonmind_publication_id:'change',expected_parent_revision_id:'rev:parent',child_revision_id:'rev:child'};respond({status:'committed',recovered:true,result});await confirmRecap(s,p);expect(vi.mocked(authenticatedApiFetch).mock.calls[0][1]?.body).toBe(JSON.stringify(p));respond({status:'committed',recovered:false,result:{...result,dungeonmind_publication_id:'other'}});await expect(confirmRecap(s,p)).rejects.toThrow('unverified');});
it('does not accept changed evidence/choices in a preparation envelope',async()=>{const c=context(),p=packet(c);p.envelope.review={...c.prepare_coordinates,selections:[{kind:'node',record_id:'injected',action:'defer'}]};respond({status:'prepared',publication:'not_performed',run_id:s.runId,run_revision:s.runRevision,candidate_sha256:s.candidateSha256,source_revision_id:s.sourceRevisionId,native_source_admission_id:c.native_source.admission_id,expected_parent_revision_id:'rev:parent',expected_source_authority_epoch:4,records:[],...p});await expect(prepareRecap(s,c,[])).rejects.toThrow();});


it.each(['none','body','uuid','revision','binding','candidate'])('joins real client read contracts without confusing tagged hash and APP UUID (%s)',async damage=>{
 const run={runId:s.runId,runRevision:s.runRevision,runStatus:'reviewable',sourceArtifactId:s.artifactId,campaignId:s.campaignId,sessionId:s.sessionId,profileId:'recap_category_v1@1.0',createdAt:null,updatedAt:null,sourceRevisionId:s.sourceRevisionId,sourceSha256:s.sourceSha256,unavailableReason:null};
 const catalog={schema:'dmb_saved_recap_runs_v1',managedWorldId:s.worldId,nativeWorldId:s.nativeWorldId,bindingVersion:3,runs:[run]};
 const source={schema:'dmb_saved_recap_source_v1',managedWorldId:s.worldId,nativeWorldId:s.nativeWorldId,bindingVersion:3,run:{...run},sourceProse:s.sourceMarkdown};
 const projection={schema:'dmb_exact_run_candidate_projection_v1',trustBoundary:'unpublished_candidate',runId:s.runId,runRevision:s.runRevision,runStatus:'reviewable',profileId:run.profileId,sourceDomain:'recap',sourceArtifactId:s.artifactId,sourceRevisionId:'sha256:'+s.sourceSha256,sourceSha256:'sha256:'+s.sourceSha256,candidateSha256:'sha256:'+s.candidateSha256,spanIndexSha256:'sha256:'+s.spanIndexSha256,campaignId:s.campaignId,sessionId:s.sessionId,managedWorldId:s.worldId,nativeWorldId:s.nativeWorldId,bindingVersion:3,sourceMarkdown:s.sourceMarkdown,narrativeMarkdown:s.sourceMarkdown,projectedMarkdown:s.sourceMarkdown,sourceDisplaySegments:[{sourceStart:0,sourceEnd:Array.from(s.sourceMarkdown).length,displayStart:0,displayEnd:Array.from(s.sourceMarkdown).length}],nodes:[],edges:[],nodeViews:{},sourceSpans:[],mentionsCount:0,unlinkedNodeCount:0,beatCount:0,diagnostics:[]};
 if(damage==='body')source.sourceProse+='uncited changed tail';if(damage==='uuid')source.run.sourceRevisionId='sha256:'+s.sourceSha256;if(damage==='revision')run.runRevision++;if(damage==='binding')projection.bindingVersion++;if(damage==='candidate')projection.candidateSha256='sha256:'+'f'.repeat(64);
 vi.mocked(authenticatedApiFetch).mockImplementation(async path=>({response:Response.json(String(path).includes('candidate-projection?')?projection:String(path).includes('recap-inspection?')?source:catalog)}) as Awaited<ReturnType<typeof authenticatedApiFetch>>);
 const promise=loadRecapSnapshot(s.worldId,s.campaignId,s.runId,s.runRevision,s.candidateSha256,s.artifactId,s.sourceSha256);
 if(damage==='none')expect((await promise).snapshot).toEqual(s);else await expect(promise).rejects.toThrow();
});
