import {beforeEach,afterEach,expect,it,vi} from 'vitest';
import type {ExactRunReviewPackage,FirstWorldGraphPlan} from '../../api/types';
import {withFirstWorldEffect} from './firstWorldPublicationRecovery.testSupport';
import {ExtractPromoteApiError} from '../../api/extractPromoteApi';
import {locateObsoleteUnsubmittedRecovery,obsoleteUnsubmittedRecovery,archiveObsoleteUnsubmittedRecovery,firstWorldScope,firstWorldNonapplication,releaseFirstWorldRecovery,assertFirstWorldPlan,firstWorldRecoveryKey,readFirstWorldRecovery,saveFirstWorldRecovery} from './firstWorldPublicationRecovery';
const review:ExactRunReviewPackage={schema:'dmb_extract_promote_exact_run_review_v1',sourceDomain:'worldbuilding',inspectionStatus:'ready',
  runId:'run-a',sourceArtifactId:'source-a',sourceRevisionId:'sha256:'+'a'.repeat(64),worldId:'world-a',sourceProse:'A keeper.',diagnostics:[],
  assertions:[{assertionId:'keeper',kind:'object', nodeType: "npc", contributionKind: "npc",label:'Keeper',summary:'A keeper',evidence:[{sourceArtifactId:'source-a',sourceSpanRefId:'span-a',paragraphText:'A keeper.',anchorQuotes:['keeper']}]}]};
const plan:FirstWorldGraphPlan=withFirstWorldEffect({schema:'dmb_first_world_graph_plan_v3',sourceEvidenceSha256:'sha256:'+'d'.repeat(64),nativeTarget:{nativeWorldId:'world:'+'1'.repeat(32),provisioningId:'provision:'+'2'.repeat(32),bindingVersion:1},planId:'plan-a',planDigest:'sha256:'+'b'.repeat(64),decisionDigest:'sha256:'+'c'.repeat(64),
  worldId:'world-a',runId:'run-a',sourceArtifactId:'source-a',sourceRevisionId:review.sourceRevisionId,workspaceDocumentId:'doc-a',workspaceDocumentRevision:'1',
  extractionProfile:'worldbuilding_shepherds_flock_v0@0.1',acceptedAssertionIds:['assertion:keeper'],rejectedAssertionIds:[],contributionId:'contribution-a',
  contributionPayloadSha256:'d'.repeat(64),reviewedEffect:{decision_snapshot:[{assertion_id:'keeper',candidate_kind:'node',decision:'create_new',target_node_id:null}]},
  summary:{createNewNodeCount:1,acceptedEdgeCount:0,rejectedCandidateCount:0,acceptedAssertionCount:1},confirmable:true,diagnostics:[]},review);
beforeEach(()=>{localStorage.clear();Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(_key:string,action:()=>unknown)=>Promise.resolve(action())}});});
afterEach(()=>vi.restoreAllMocks());
it('retains exact plan bytes and advances submission without replacing its request',async()=>{
  await saveFirstWorldRecovery(review,plan,false,()=>true);await saveFirstWorldRecovery(review,plan,true,()=>true);
  expect(readFirstWorldRecovery(review)).toMatchObject({plan,submitted:true});
  await expect(saveFirstWorldRecovery(review,plan,false,()=>true)).rejects.toThrow('Another creation');
  await expect(saveFirstWorldRecovery(review,{...plan,planId:'another-plan'},true,()=>true)).rejects.toThrow('Another creation');
  expect(readFirstWorldRecovery(review)?.plan).toEqual(plan);
});
it('never overwrites another view that retained a different plan first',async()=>{
  await saveFirstWorldRecovery(review,plan,false,()=>true);
  await expect(saveFirstWorldRecovery(review,{...plan,planId:'another-plan'},false,()=>true)).rejects.toThrow('Another creation');
  expect(readFirstWorldRecovery(review)?.plan).toEqual(plan);
});
it('requires the original prepared request before marking it submitted',async()=>{
  await expect(saveFirstWorldRecovery(review,plan,true,()=>true)).rejects.toThrow('Another creation');expect(localStorage.length).toBe(0);
});
it.each(['worldId','runId','sourceArtifactId','sourceRevisionId'] as const)('refuses a foreign prepared %s',field=>{
  expect(()=>assertFirstWorldPlan({...plan,[field]:'other'},review)).toThrow('does not match');
});
it('refuses changed or duplicate reviewed decisions',()=>{
  expect(()=>assertFirstWorldPlan(plan,review,[{assertionId:'keeper',decision:'reject'}])).toThrow('does not match');
  const other=structuredClone(plan);other.reviewedEffect.decision_snapshot=[{assertion_id:'unknown',candidate_kind:'node',decision:'create_new'}];
  expect(()=>assertFirstWorldPlan(other,review)).toThrow('does not match');
});
it('does not write after scope changes while waiting for its browser lock',async()=>{
  let release!:()=>void,current=true;
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(_key:string,action:()=>unknown)=>new Promise((resolve,reject)=>{
    release=()=>{try{resolve(action());}catch(error){reject(error);}};
  })}});
  const pending=saveFirstWorldRecovery(review,plan,false,()=>current);current=false;release();
  await expect(pending).rejects.toThrow('selected source');expect(localStorage.length).toBe(0);
});
it('refuses malformed recovery without manufacturing a fresh plan',()=>{
  localStorage.setItem(firstWorldRecoveryKey(review),'bad json');expect(()=>readFirstWorldRecovery(review)).toThrow();
  expect(localStorage.getItem(firstWorldRecoveryKey(review))).toBe('bad json');
});
it('fails closed when cross-tab serialization is unavailable',async()=>{
  Object.defineProperty(navigator,'locks',{configurable:true,value:undefined});
  await expect(saveFirstWorldRecovery(review,plan,false,()=>true)).rejects.toThrow('across tabs');expect(localStorage.length).toBe(0);
});

it.each(['campaign','session','artifact','revision','profile','nested_campaign','proposal_source','effect_map'] as const)('refuses foreign nested scope %s',field=>{
  const altered=structuredClone(plan),meta=altered.reviewedEffect.contribution_meta as Record<string,unknown>;
  if(field==='campaign')altered.campaignScope='foreign';
  if(field==='session')Object.assign(altered,{sessionScope:'foreign'});
  if(field==='artifact')meta.source_artifact_id='foreign';
  if(field==='revision')meta.source_revision_id='sha256:'+'e'.repeat(64);
  if(field==='profile')meta.extraction_profile='foreign';
  if(field==='nested_campaign')meta.campaign_scope='foreign';
  if(field==='proposal_source')(altered.reviewedEffect.accepted_proposals as Record<string,unknown>[])[0].source_artifact_id='foreign';
  if(field==='effect_map')altered.reviewedEffect.candidate_effect_map={keeper:['foreign']};
  expect(()=>assertFirstWorldPlan(altered,review)).toThrow('foreign scope');
});

it('rejects an obsolete v1 carried creation plan without upgrading it',async()=>{
  await saveFirstWorldRecovery(review,plan,false,()=>true);
  await saveFirstWorldRecovery(review,plan,true,()=>true);
  const key=firstWorldRecoveryKey(review);
  const stored=JSON.parse(localStorage.getItem(key)!);
  stored.plan.schema='dmb_first_world_graph_plan_v1';
  delete stored.plan.nativeTarget;
  localStorage.setItem(key,JSON.stringify(stored));
  expect(()=>readFirstWorldRecovery(review)).toThrow();
  expect(JSON.parse(localStorage.getItem(key)!).plan.schema).toBe('dmb_first_world_graph_plan_v1');
});

const proof=()=>({schema:'dmb_first_world_confirm_not_invoked_v1' as const,worldId:plan.worldId,
  nativeWorldId:plan.nativeTarget.nativeWorldId,initializationId:plan.nativeTarget.provisioningId,
  planId:plan.planId,planDigest:plan.planDigest,initializationInvoked:false as const,
  validationMessage:'Invalid endpoint pair',failure:{reason:'invalid_endpoint_kinds'}});
const proofError=(value:unknown=proof())=>new ExtractPromoteApiError('Not invoked',409,'first_world_confirm_not_invoked',{
  schema:'dmb_extract_promote_error_v1',failureResult:value as Record<string,unknown>});
it.each(['worldId','nativeWorldId','initializationId','planId','planDigest','schema','initializationInvoked','validationMessage','failure'])(
  'refuses a wrong or malformed nonapplication proof %s',field=>{
    const value={...proof(),[field]:field==='initializationInvoked'?true:field==='failure'?[]:field==='validationMessage'?'':'foreign'};
    expect(firstWorldNonapplication(proofError(value),plan)).toBeNull();
  });
it('never treats a timeout or a generic conflict as nonapplication',()=>{
  expect(firstWorldNonapplication(new Error('timeout'),plan)).toBeNull();
  expect(firstWorldNonapplication(new ExtractPromoteApiError('conflict',409),plan)).toBeNull();
});
it('retains the exact submitted request despite a request-local not-invoked proof',async()=>{
  await saveFirstWorldRecovery(review,plan,false,()=>true);
  await saveFirstWorldRecovery(review,plan,true,()=>true);
  expect(firstWorldNonapplication(proofError(),plan)).toEqual(proof());
  await expect(releaseFirstWorldRecovery(review,plan,proof(),()=>true)).rejects.toThrow('retained');
  expect(readFirstWorldRecovery(review)?.submitted).toBe(true);
});
it('refuses to release a foreign retained request',async()=>{
  await saveFirstWorldRecovery(review,{...plan,planId:'foreign'},false,()=>true);
  const before=localStorage.getItem(firstWorldRecoveryKey(review));
  await expect(releaseFirstWorldRecovery(review,plan,proof(),()=>true)).rejects.toThrow('retained');
  expect(localStorage.getItem(firstWorldRecoveryKey(review))).toBe(before);
});
it('retains recovery if source changes while waiting for release ownership',async()=>{
  await saveFirstWorldRecovery(review,plan,false,()=>true);await saveFirstWorldRecovery(review,plan,true,()=>true);
  let release!:()=>void,current=true;
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(_key:string,action:()=>unknown)=>new Promise((resolve,reject)=>{
    release=()=>{try{resolve(action());}catch(error){reject(error);}};
  })}});
  const pending=releaseFirstWorldRecovery(review,plan,proof(),()=>current);current=false;
  expect(release).toBeUndefined();
  await expect(pending).rejects.toThrow('retained');expect(readFirstWorldRecovery(review)?.submitted).toBe(true);
});
it('retains recovery when storage refuses removal',async()=>{
  await saveFirstWorldRecovery(review,plan,false,()=>true);await saveFirstWorldRecovery(review,plan,true,()=>true);
  vi.spyOn(Storage.prototype,'removeItem').mockImplementation(()=>{throw new Error('storage unavailable');});
  await expect(releaseFirstWorldRecovery(review,plan,proof(),()=>true)).rejects.toThrow('retained');
  expect(readFirstWorldRecovery(review)?.submitted).toBe(true);
});

const legacyRecoveryKey=(selection=review)=>'dmb.firstWorldPublication.v1:'+firstWorldScope(selection);

it('preserves an old submitted plan and requires explicit fresh review without reposting',()=>{
  const raw=JSON.stringify({schema:'dmb_first_world_publication_recovery_v1',scope:firstWorldScope(review),submitted:true,plan:{...plan,schema:'dmb_first_world_graph_plan_v2'}});
  // Use the actual current scope, retaining the old plan bytes verbatim.
  localStorage.setItem(legacyRecoveryKey(review),raw);
  expect(()=>readFirstWorldRecovery(review)).toThrow('out of date');
  expect(localStorage.getItem(legacyRecoveryKey(review))).toBe(raw);
});

function obsoleteRecovery(submitted=false) {
  const raw=JSON.stringify({schema:'dmb_first_world_publication_recovery_v1',scope:firstWorldScope(review),
    plan:{...plan,schema:'dmb_first_world_graph_plan_v2'},submitted});
  localStorage.setItem(legacyRecoveryKey(review),raw);return raw;
}
it('archives exact obsolete unsubmitted bytes before freeing fresh review',async()=>{
  const raw=obsoleteRecovery();expect(obsoleteUnsubmittedRecovery(review)).toBe(raw);
  await archiveObsoleteUnsubmittedRecovery(review,raw,()=>true);
  expect(readFirstWorldRecovery(review)).toBeNull();
  expect(localStorage.length).toBe(1);expect(localStorage.getItem(localStorage.key(0)!)).toBe(raw);
  await saveFirstWorldRecovery(review,plan,false,()=>true);
  expect(readFirstWorldRecovery(review)?.plan).toEqual(plan);
});
it('never archives a submitted obsolete request',async()=>{
  const raw=obsoleteRecovery(true);expect(obsoleteUnsubmittedRecovery(review)).toBeNull();
  await expect(archiveObsoleteUnsubmittedRecovery(review,raw,()=>true)).rejects.toThrow('Another creation');
  expect(localStorage.getItem(legacyRecoveryKey(review))).toBe(raw);
});
it('rechecks submission and source after waiting for archive ownership',async()=>{
  const raw=obsoleteRecovery();let release!:()=>void;
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(_key:string,action:()=>unknown)=>new Promise((resolve,reject)=>{
    release=()=>{try{resolve(action());}catch(error){reject(error);}};
  })}});
  const pending=archiveObsoleteUnsubmittedRecovery(review,raw,()=>true);
  const changed=JSON.stringify({...JSON.parse(raw),submitted:true});localStorage.setItem(legacyRecoveryKey(review),changed);release();
  await expect(pending).rejects.toThrow('Another creation');
  expect(localStorage.length).toBe(1);expect(localStorage.getItem(legacyRecoveryKey(review))).toBe(changed);
});
it('preserves the active request when archive storage fails',async()=>{
  const raw=obsoleteRecovery();vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('quota');});
  await expect(archiveObsoleteUnsubmittedRecovery(review,raw,()=>true)).rejects.toThrow('quota');
  expect(localStorage.getItem(legacyRecoveryKey(review))).toBe(raw);
});
it('does not archive a foreign obsolete envelope or changed scope',async()=>{
  const raw=obsoleteRecovery();
  expect(obsoleteUnsubmittedRecovery({...review,worldId:'foreign'})).toBeNull();
  await expect(archiveObsoleteUnsubmittedRecovery(review,raw,()=>false)).rejects.toThrow('selected source');
  expect(localStorage.getItem(legacyRecoveryKey(review))).toBe(raw);
});

it('validates a retained kind independently of changed current review semantics', async () => {
  await saveFirstWorldRecovery(review,plan,false,()=>true);
  const key=firstWorldRecoveryKey(review),raw=localStorage.getItem(key);
  const changed={...review,assertions:review.assertions.map(candidate=>({...candidate,nodeType:'faction',contributionKind:'faction'}))};
  expect(readFirstWorldRecovery(changed)?.plan).toEqual(plan);
  expect(()=>assertFirstWorldPlan(plan,changed)).toThrow('reviewed structured meaning');
  expect(localStorage.getItem(key)).toBe(raw);
});

it('discovers submitted native requests by World/run after the source and candidates change',async()=>{
  const {withNativeFirstWorldPlan}=await import('./firstWorldPublicationRecovery.testSupport');
  const {retainFirstWorldRetry}=await import('./firstWorldPublicationRecovery');
  const native=withNativeFirstWorldPlan(plan,review);
  await saveFirstWorldRecovery(review,native,false,()=>true);await saveFirstWorldRecovery(review,native,true,()=>true);
  const changed={...review,sourceRevisionId:'sha256:'+'f'.repeat(64),inspectionStatus:'missing',assertions:[]};
  expect(readFirstWorldRecovery(changed)?.plan).toEqual(native);
  expect(readFirstWorldRecovery({...changed,worldId:'foreign'})).toBeNull();
  expect(readFirstWorldRecovery({...changed,runId:'foreign'})).toBeNull();
  expect(await retainFirstWorldRetry(changed,native,()=>true)).toEqual({schema:'dmb_native_first_world_confirm_request_v1',plan:native});
});

it('discovers the original v3 classic request under its original source key without upgrading it',async()=>{
  const {retainFirstWorldRetry}=await import('./firstWorldPublicationRecovery');
  const key='dmb.firstWorldPublication.v1:'+firstWorldScope(review);
  const value={schema:'dmb_first_world_publication_recovery_v1',scope:firstWorldScope(review),submitted:true,plan};
  localStorage.setItem(key,JSON.stringify(value));
  expect(readFirstWorldRecovery({worldId:review.worldId,runId:review.runId})?.plan).toEqual(plan);
  expect(await retainFirstWorldRetry(review,plan,()=>true)).toEqual({schema:'dmb_first_world_graph_confirm_request_v1',plan});
  expect(JSON.parse(localStorage.getItem(key)!)).toEqual(value);
  expect(localStorage.getItem(firstWorldRecoveryKey(review))).toBeNull();
});

it('refuses inconsistent native request envelopes and preserves their exact bytes',async()=>{
  const {withNativeFirstWorldPlan}=await import('./firstWorldPublicationRecovery.testSupport');
  const native=withNativeFirstWorldPlan(plan,review);
  await saveFirstWorldRecovery(review,native,false,()=>true);
  const key=firstWorldRecoveryKey(review),value=JSON.parse(localStorage.getItem(key)!);
  value.request.plan.publicationId='foreign'; // Shared JSON values are distinct after parsing.
  const raw=JSON.stringify(value);localStorage.setItem(key,raw);
  expect(()=>readFirstWorldRecovery(review)).toThrow();expect(localStorage.getItem(key)).toBe(raw);
});

it('retains expired native plans for server-governed receipt-first recovery',async()=>{
  const {withNativeFirstWorldPlan}=await import('./firstWorldPublicationRecovery.testSupport');
  const {retainFirstWorldRetry}=await import('./firstWorldPublicationRecovery');
  const native={...withNativeFirstWorldPlan(plan,review),createdAt:'2020-01-01T00:00:00Z',expiresAt:'2020-01-01T01:00:00Z'};
  await saveFirstWorldRecovery(review,native,false,()=>true);
  expect((await retainFirstWorldRetry(review,native,()=>true)).plan).toEqual(native);
  expect(readFirstWorldRecovery(review)?.plan).toMatchObject({createdAt:'2020-01-01T00:00:00Z'});
});

it('refuses multiple retained requests for a selected World/run without choosing a winner',async()=>{
  await saveFirstWorldRecovery(review,plan,false,()=>true);
  const legacyKey='dmb.firstWorldPublication.v1:'+firstWorldScope(review);
  const raw=JSON.stringify({schema:'dmb_first_world_publication_recovery_v1',scope:firstWorldScope(review),submitted:true,plan});
  localStorage.setItem(legacyKey,raw);
  expect(()=>readFirstWorldRecovery(review)).toThrow('Multiple');expect(localStorage.getItem(legacyKey)).toBe(raw);
});

it('uses authenticated native URLs with exact versioned bodies and preserves errors',async()=>{
  const {prepareNativeFirstWorld,confirmNativeFirstWorld}=await import('../../api/nativeFirstWorldPublicationApi');
  const live=await import('../../api/liveApi');
  const {withNativeFirstWorldPlan,nativeFirstWorldReceipt}=await import('./firstWorldPublicationRecovery.testSupport');
  const native=withNativeFirstWorldPlan(plan,review),receipt=nativeFirstWorldReceipt(native);
  const transport=vi.spyOn(live,'authenticatedApiFetch');
  transport.mockResolvedValueOnce({response:new Response(JSON.stringify(native),{status:200}),csrf:null,requestEpoch:1});
  const decisions=[{assertionId:'keeper',decision:'create_new' as const}];
  expect(await prepareNativeFirstWorld({runId:review.runId,decisions})).toEqual(native);
  expect(transport).toHaveBeenLastCalledWith('/api/live/extract-promote/worldbuilding/first-world/prepare',{
    method:'POST',body:JSON.stringify({schema:'dmb_native_first_world_prepare_request_v1',runId:review.runId,decisions})});
  const request={schema:'dmb_native_first_world_confirm_request_v1' as const,plan:native};
  transport.mockResolvedValueOnce({response:new Response(JSON.stringify(receipt),{status:200}),csrf:null,requestEpoch:1});
  expect(await confirmNativeFirstWorld(request)).toEqual(receipt);
  expect(transport).toHaveBeenLastCalledWith('/api/live/extract-promote/worldbuilding/first-world/confirm',{method:'POST',body:JSON.stringify(request)});
  transport.mockResolvedValueOnce({response:new Response(JSON.stringify({schema:'dmb_extract_promote_error_v1',code:'forbidden',message:'Owner changed'}),{status:403}),csrf:null,requestEpoch:1});
  await expect(confirmNativeFirstWorld(request)).rejects.toMatchObject({status:403,code:'forbidden',message:'Owner changed'});
});

it('retains existing context proofs, original proof epochs and unknown host metadata without relabeling',async()=>{
  const {withNativeFirstWorldPlan,withExistingFirstWorldContextBinding}=await import('./firstWorldPublicationRecovery.testSupport');
  const {retainFirstWorldRetry}=await import('./firstWorldPublicationRecovery');
  const native=withExistingFirstWorldContextBinding(withNativeFirstWorldPlan(plan,review));
  Object.assign(native.sourceStage,{futureHostMetadata:{opaque:'retained exactly'}});
  await saveFirstWorldRecovery(review,native,false,()=>true);
  const request=await retainFirstWorldRetry(review,native,()=>true);
  expect(request).toEqual({schema:'dmb_native_first_world_confirm_request_v1',plan:native});
  expect(request.plan).toMatchObject({sourceStage:{sourceAuthorityEpoch:7,existingBindings:[{evidenceRole:'context',proofAuthorityEpoch:2}],
    futureHostMetadata:{opaque:'retained exactly'}}});
  expect(readFirstWorldRecovery(review)?.request).toEqual(request);
});


it('refuses missing retained evidence instead of inventing evidence from a saved candidate',async()=>{
  await saveFirstWorldRecovery(review,plan,false,()=>true);
  const key=firstWorldRecoveryKey(review),saved=JSON.parse(localStorage.getItem(key)!);
  delete saved.plan.reviewedEffect.accepted_proposals[0].evidence_ref_ids;
  delete saved.plan.reviewedEffect.accepted_proposals[0].value.evidence;
  const raw=JSON.stringify(saved);localStorage.setItem(key,raw);
  expect(()=>readFirstWorldRecovery({worldId:review.worldId,runId:review.runId})).toThrow('materialized effect');
  expect(localStorage.getItem(key)).toBe(raw);
});

it.each(['artifact','revision','proof_revision','digest','schema','interval','epoch'] as const)(
  'refuses inconsistent existing native source %s without changing saved bytes',async damage=>{
    const {withNativeFirstWorldPlan,withExistingFirstWorldContextBinding}=await import('./firstWorldPublicationRecovery.testSupport');
    const native=withExistingFirstWorldContextBinding(withNativeFirstWorldPlan(plan,review));
    await saveFirstWorldRecovery(review,native,false,()=>true);
    const key=firstWorldRecoveryKey(review),saved=JSON.parse(localStorage.getItem(key)!);
    const binding=saved.plan.sourceStage.existingBindings[0];
    if(damage==='artifact')binding.sourceRevision.source_artifact_id='artifact:foreign';
    if(damage==='revision')binding.sourceRevision.source_revision_id='revision:foreign';
    if(damage==='proof_revision')binding.proof.source_revision_id='revision:foreign';
    if(damage==='digest')binding.sourceRevision.content_sha256='0'.repeat(64);
    if(damage==='schema')binding.sourceRevision.schema_version='dm_source_revision_v1';
    if(damage==='interval')binding.proof.end_byte=binding.proof.start_byte;
    if(damage==='epoch')binding.proofAuthorityEpoch=8;
    // Keep request/plan equality intact so this exercises the nested correlation.
    saved.request.plan=structuredClone(saved.plan);
    const raw=JSON.stringify(saved);localStorage.setItem(key,raw);
    expect(()=>readFirstWorldRecovery(review)).toThrow('existing source bindings');
    expect(localStorage.getItem(key)).toBe(raw);
});

it('refuses contradictory saved decision/effect links without using current candidates',async()=>{
  await saveFirstWorldRecovery(review,plan,false,()=>true);
  const key=firstWorldRecoveryKey(review),saved=JSON.parse(localStorage.getItem(key)!);
  saved.plan.reviewedEffect.decision_snapshot[0].decision='reject';
  const raw=JSON.stringify(saved);localStorage.setItem(key,raw);
  expect(()=>readFirstWorldRecovery({worldId:review.worldId,runId:review.runId})).toThrow('materialized effect');
  expect(localStorage.getItem(key)).toBe(raw);
});


it('locates the actual legacy key and exact obsolete bytes, independently of the current source',()=>{
  const raw=obsoleteRecovery();
  expect(locateObsoleteUnsubmittedRecovery(review)).toEqual({key:legacyRecoveryKey(review),raw});
  expect(locateObsoleteUnsubmittedRecovery({...review,sourceArtifactId:'changed-source',sourceRevisionId:'sha256:'+'f'.repeat(64)}))
    .toEqual({key:legacyRecoveryKey(review),raw});
  expect(localStorage.getItem(firstWorldRecoveryKey(review))).toBeNull();
});

it('takes both the current World/run and actual legacy source locks before archiving',async()=>{
  const raw=obsoleteRecovery(),locks:string[]=[];
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(key:string,action:()=>unknown)=>{
    locks.push(key);return Promise.resolve(action());
  }}});
  await archiveObsoleteUnsubmittedRecovery(review,raw,()=>true);
  expect(locks).toEqual([firstWorldRecoveryKey(review),legacyRecoveryKey(review)]);
  expect(localStorage.getItem(legacyRecoveryKey(review))).toBeNull();
  expect(localStorage.getItem(firstWorldRecoveryKey(review))).toBeNull();
  expect(localStorage.key(0)).toMatch(/^dmb\.firstWorldPublication\.v1:.*:obsolete:/);
  expect(localStorage.getItem(localStorage.key(0)!)).toBe(raw);
});

it('rechecks submission after waiting for the legacy lock held by an old tab',async()=>{
  const raw=obsoleteRecovery(),key=legacyRecoveryKey(review);let release!:()=>void;
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(name:string,action:()=>unknown)=>{
    if(name!==key)return Promise.resolve(action());
    return new Promise((resolve,reject)=>{release=()=>{try{resolve(action());}catch(error){reject(error);}};});
  }}});
  const pending=archiveObsoleteUnsubmittedRecovery(review,raw,()=>true);
  const submitted=JSON.stringify({...JSON.parse(raw),submitted:true});localStorage.setItem(key,submitted);release();
  await expect(pending).rejects.toThrow('Another creation');
  expect(localStorage.length).toBe(1);expect(localStorage.getItem(key)).toBe(submitted);
});

it('does not follow identical bytes moved to another key while waiting for the old-tab lock',async()=>{
  const raw=obsoleteRecovery(),key=legacyRecoveryKey(review);let release!:()=>void;
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(name:string,action:()=>unknown)=>{
    if(name!==key)return Promise.resolve(action());
    return new Promise((resolve,reject)=>{release=()=>{try{resolve(action());}catch(error){reject(error);}};});
  }}});
  const pending=archiveObsoleteUnsubmittedRecovery(review,raw,()=>true);
  localStorage.setItem(firstWorldRecoveryKey(review),raw);localStorage.removeItem(key);release();
  await expect(pending).rejects.toThrow('Another creation');
  expect(localStorage.length).toBe(1);expect(localStorage.getItem(firstWorldRecoveryKey(review))).toBe(raw);
});

it.each(['new_slot','other_legacy_source'] as const)('refuses ambiguous obsolete operations including %s',async conflict=>{
  const raw=obsoleteRecovery();
  let key=firstWorldRecoveryKey(review),other=raw;
  if(conflict==='other_legacy_source'){
    const source={...review,sourceArtifactId:'another-source',sourceRevisionId:'sha256:'+'f'.repeat(64)};
    key=legacyRecoveryKey(source);
    const value=JSON.parse(raw);Object.assign(value.plan,{sourceArtifactId:source.sourceArtifactId,sourceRevisionId:source.sourceRevisionId});
    value.scope=firstWorldScope(source);other=JSON.stringify(value);
  }
  localStorage.setItem(key,other);
  expect(locateObsoleteUnsubmittedRecovery(review)).toBeNull();expect(obsoleteUnsubmittedRecovery(review)).toBeNull();
  await expect(archiveObsoleteUnsubmittedRecovery(review,raw,()=>true)).rejects.toThrow('Another creation');
  expect(localStorage.length).toBe(2);expect(localStorage.getItem(legacyRecoveryKey(review))).toBe(raw);
  expect(localStorage.getItem(key)).toBe(other);
});

it('retains both operations when a new request appears while waiting for archive ownership',async()=>{
  const raw=obsoleteRecovery();let release!:()=>void;
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(_key:string,action:()=>unknown)=>new Promise((resolve,reject)=>{
    release=()=>{try{resolve(action());}catch(error){reject(error);}};
  })}});
  const pending=archiveObsoleteUnsubmittedRecovery(review,raw,()=>true);
  const another=JSON.stringify({submitted:true});localStorage.setItem(firstWorldRecoveryKey(review),another);release();
  await expect(pending).rejects.toThrow('Another creation');
  expect(localStorage.getItem(legacyRecoveryKey(review))).toBe(raw);
  expect(localStorage.getItem(firstWorldRecoveryKey(review))).toBe(another);
});

it('preserves the active legacy record if removal fails after an exact archive copy',async()=>{
  const raw=obsoleteRecovery();
  vi.spyOn(Storage.prototype,'removeItem').mockImplementation(()=>{throw new Error('removal denied');});
  await expect(archiveObsoleteUnsubmittedRecovery(review,raw,()=>true)).rejects.toThrow('removal denied');
  expect(localStorage.getItem(legacyRecoveryKey(review))).toBe(raw);
  const archive=Array.from({length:localStorage.length},(_,i)=>localStorage.key(i)!).find(key=>key.includes(':obsolete:'));
  expect(archive).toBeDefined();expect(localStorage.getItem(archive!)).toBe(raw);
});

it('rechecks the exact legacy record after copying bytes and never removes a submitted replacement',async()=>{
  const raw=obsoleteRecovery(),key=legacyRecoveryKey(review),submitted=JSON.stringify({...JSON.parse(raw),submitted:true});
  const setItem=Storage.prototype.setItem;
  vi.spyOn(Storage.prototype,'setItem').mockImplementation(function(name,value){
    setItem.call(this,name,value);
    if(name.startsWith(key+':obsolete:'))setItem.call(this,key,submitted);
  });
  await expect(archiveObsoleteUnsubmittedRecovery(review,raw,()=>true)).rejects.toThrow('Another creation');
  expect(localStorage.getItem(key)).toBe(submitted);
});

it('archives an obsolete envelope already in the new slot while still locking the legacy source key',async()=>{
  const raw=obsoleteRecovery();localStorage.removeItem(legacyRecoveryKey(review));localStorage.setItem(firstWorldRecoveryKey(review),raw);
  const locks:string[]=[];
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(key:string,action:()=>unknown)=>{
    locks.push(key);return Promise.resolve(action());
  }}});
  expect(locateObsoleteUnsubmittedRecovery(review)).toEqual({key:firstWorldRecoveryKey(review),raw});
  await archiveObsoleteUnsubmittedRecovery(review,raw,()=>true);
  expect(locks).toEqual([firstWorldRecoveryKey(review),legacyRecoveryKey(review)]);
  expect(localStorage.getItem(firstWorldRecoveryKey(review))).toBeNull();expect(localStorage.getItem(localStorage.key(0)!)).toBe(raw);
});

it('keeps both mismatch and foreign-scope explanations on malformed retained effects',()=>{
  const altered=structuredClone(plan);altered.reviewedEffect.contribution_meta={...altered.reviewedEffect.contribution_meta as Record<string,unknown>,campaign_scope:'foreign'};
  expect(()=>assertFirstWorldPlan(altered,review)).toThrow(/does not match.*foreign scope/);
});

it('archives the original legacy record after the selected World/run source changes',async()=>{
  const raw=obsoleteRecovery(),originalKey=legacyRecoveryKey(review);
  const current={...review,sourceArtifactId:'changed-source',sourceRevisionId:'sha256:'+'f'.repeat(64),assertions:[]};
  const locks:string[]=[];
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(key:string,action:()=>unknown)=>{
    locks.push(key);return Promise.resolve(action());
  }}});
  expect(locateObsoleteUnsubmittedRecovery(current)).toEqual({key:originalKey,raw});
  await archiveObsoleteUnsubmittedRecovery(current,raw,()=>true);
  expect(locks).toEqual([firstWorldRecoveryKey(current),originalKey]);
  expect(localStorage.getItem(originalKey)).toBeNull();expect(readFirstWorldRecovery(current)).toBeNull();
  expect(localStorage.length).toBe(1);expect(localStorage.key(0)).toContain(originalKey+':obsolete:');
  expect(localStorage.getItem(localStorage.key(0)!)).toBe(raw);
});

it.each(['worldId','runId'] as const)('never archives an obsolete record across selected %s',async field=>{
  const raw=obsoleteRecovery(),current={...review,[field]:'another-selection'};
  expect(locateObsoleteUnsubmittedRecovery(current)).toBeNull();
  await expect(archiveObsoleteUnsubmittedRecovery(current,raw,()=>true)).rejects.toThrow('Another creation');
  expect(localStorage.length).toBe(1);expect(localStorage.getItem(legacyRecoveryKey(review))).toBe(raw);
});

it('matches mixed decisions by ID and rejects duplicates without consuming saved evidence',()=>{
  const other={...review.assertions[0],assertionId:'guide',label:'Guide'};
  const pair={...review,assertions:[other,review.assertions[0]]};
  const mixed=withFirstWorldEffect({...plan,rejectedAssertionIds:['assertion:guide'],
    summary:{...plan.summary,rejectedCandidateCount:1},
    reviewedEffect:{decision_snapshot:[
      {assertion_id:'keeper',candidate_kind:'node',decision:'create_new'},
      {assertion_id:'guide',candidate_kind:'node',decision:'reject'},
    ]}},pair);
  const choices=[{assertionId:'guide',decision:'reject' as const},{assertionId:'keeper',decision:'create_new' as const}];
  assertFirstWorldPlan(mixed,pair,choices);
  assertFirstWorldPlan(mixed,pair);
  expect(()=>assertFirstWorldPlan(mixed,pair,[choices[0],choices[0]])).toThrow('does not match');
  expect(()=>assertFirstWorldPlan(mixed,{...pair,assertions:[other,other]})).toThrow('does not match');
  expect(()=>assertFirstWorldPlan({...mixed,rejectedAssertionIds:mixed.acceptedAssertionIds},pair)).toThrow('does not match');
});

it('matches evidence in either order but cannot reuse a reference for a missing one',()=>{
  const keeper=review.assertions[0];
  const ref=keeper.evidence[0];
  const two={...review,assertions:[{...keeper,evidence:[ref,{...ref,sourceSpanRefId:'span-b'}]}]};
  const retained=withFirstWorldEffect(plan,two);
  const [proposal]=retained.reviewedEffect.accepted_proposals as {value:{evidence:unknown[]}}[];
  const evidence=proposal.value.evidence;
  evidence.reverse();
  assertFirstWorldPlan(retained,two);
  evidence[1]=evidence[0];
  expect(()=>assertFirstWorldPlan(retained,two)).toThrow('retained envelope');
});

it('refuses to retain a prepared plan that changed the reviewed choice',async()=>{
  await expect(saveFirstWorldRecovery(review,plan,false,()=>true,[
    {assertionId:'keeper',decision:'reject'},
  ])).rejects.toThrow('does not match');
  expect(localStorage.length).toBe(0);
});
