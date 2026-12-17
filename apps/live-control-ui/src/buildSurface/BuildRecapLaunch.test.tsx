import {act,renderHook,waitFor} from '@testing-library/react';
import {beforeEach,afterEach,expect,it,vi} from 'vitest';
import * as api from '../api/buildRecapApi';
import * as live from '../api/liveApi';
import type {ExtractionRunStatusResponse,WorkspaceDocumentSnapshot} from '../api/types';
import {buildInitialWorkspaceDocumentLocalState,writeWorkspaceDocumentLocalState} from '../tiptap/state/tiptapLocalState';
import {BuildCanvasTestProvider} from './buildCanvasTestProvider';
import {useBuildExtraction} from './useBuildExtraction';
const doc='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',runId='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',hash='a'.repeat(64);
const settings={worldId:'managed-a',campaignId:'longmont-c2',session:30,evidence:[]};
const key=api.recapRecoveryKey('managed-a',doc);
function status(request:api.BuildRecapLaunchRequest):ExtractionRunStatusResponse{
  return {schema_version:'dmb_extraction_run_status_v1',run:{schema_version:'dmb_extraction_run_v1',version:'1.0',
    run_id:runId,source_artifact_id:'artifact:recap:build',source_domain:'recap',status:'reviewable',campaign_id:request.campaign_id,
    session_id:`session-${request.session}`,profile_id:'recap_category_v2@2.0',lineage:{build_launch:{schema:'dmb_build_recap_launch_v1',request,server_configuration:{profile_id:'recap_category_v2',profile_version:'2.0'}},
      world_campaign_ingest_context:{managed_world_id:'managed-a',native_world_id:'native-a'}}},
    document_id:doc,document_revision:2,source_artifact_id:'artifact:recap:build',source_content_sha256:hash,
    graph_review_handoff:{href:`/build?documentId=${doc}&revision=2&extractionRunId=${runId}&sourceArtifactId=artifact:recap:build`,
      document_id:doc,document_revision:2,extraction_run_id:runId,source_artifact_id:'artifact:recap:build'}};
}
function wrapper({children}:{children:React.ReactNode}){return <BuildCanvasTestProvider documentId={doc}>{children}</BuildCanvasTestProvider>;}
function mount(){return renderHook(({worldId,recap})=>useBuildExtraction({documentId:doc,worldId,recap}),
  {initialProps:{worldId:'managed-a',recap:settings},wrapper});}
beforeEach(()=>{
  localStorage.clear();history.replaceState({},'',`/build?documentId=${doc}`);
  writeWorkspaceDocumentLocalState(localStorage,buildInitialWorkspaceDocumentLocalState({documentId:doc,title:'External recap',campaignId:'workspace-campaign',
    kind:'worldbuilding_source',targetSession:null,surface:'build',baseRevision:2,baseContentSha256:hash,starterContent:{type:'doc',content:[]}}));
  vi.spyOn(live,'getWorkspaceDocumentSnapshot').mockResolvedValue({schema_version:'dmb_workspace_document_snapshot_v1',record:{schema_version:'dmb_workspace_document_record_v1',
    document_id:doc,title:'External recap',campaign_id:'workspace-campaign',world_id:'managed-a',kind:'worldbuilding_source',status:'active',content_status:'committed',revision:2,
    target_relpath:'corpus/managed-a-markdown/recap.md',source_domain:'worldbuilding'},loaded_revision:2,content_sha256:hash,markdown:'# External recap\n',file_exists:true} as WorkspaceDocumentSnapshot);
  vi.spyOn(live,'getExtractionRunStatus').mockRejectedValue(new Error('unexpected additional status read'));
  vi.spyOn(api,'launchBuildRecap').mockImplementation(async request=>{
    expect(JSON.parse(localStorage.getItem(key)!)).toEqual(request);return status(request);
  });
  vi.spyOn(api,'recoverBuildRecap').mockImplementation(async request=>status(request));
});
afterEach(()=>vi.restoreAllMocks());
it('saves the exact admitted request before POST and adopts its frozen run',async()=>{
  const {result}=mount();await waitFor(()=>expect(result.current.canLaunch).toBe(true));
  await act(async()=>result.current.launch());
  expect(api.launchBuildRecap).toHaveBeenCalledOnce();const request=vi.mocked(api.launchBuildRecap).mock.calls[0][0];
  expect(request).toMatchObject({document_id:doc,expected_revision:2,expected_content_sha256:hash,campaign_id:'longmont-c2',session:30,managed_world_id:'managed-a'});
  expect(result.current.run?.run_id).toBe(runId);expect(result.current.pendingRecap).toBe(false);expect(localStorage.getItem(key)).toBeNull();
});
it('recovers a lost response using the original request after next-run settings change',async()=>{
  vi.mocked(api.launchBuildRecap).mockRejectedValueOnce(new Error('lost response'));
  const view=mount();await waitFor(()=>expect(view.result.current.canLaunch).toBe(true));
  await act(async()=>view.result.current.launch());const saved=JSON.parse(localStorage.getItem(key)!);
  view.rerender({worldId:'managed-a',recap:{...settings,campaignId:'other',session:31}});
  await act(async()=>view.result.current.recoverRecap());
  expect(api.recoverBuildRecap).toHaveBeenCalledExactlyOnceWith(saved);expect(api.launchBuildRecap).toHaveBeenCalledOnce();
  expect(view.result.current.run?.campaign_id).toBe('longmont-c2');expect(view.result.current.run?.session_id).toBe('session-30');
});
it('reload retains the saved request and explicit retry sends the same identity',async()=>{
  vi.mocked(api.launchBuildRecap).mockRejectedValueOnce(new Error('lost response'));
  const first=mount();await waitFor(()=>expect(first.result.current.canLaunch).toBe(true));await act(async()=>first.result.current.launch());
  const saved=JSON.parse(localStorage.getItem(key)!);first.unmount();const next=mount();
  await waitFor(()=>expect(next.result.current.pendingRecap).toBe(true));
  await act(async()=>next.result.current.recoverRecap(true));
  expect(api.launchBuildRecap).toHaveBeenNthCalledWith(2,saved);expect(next.result.current.run?.run_id).toBe(runId);
});
it('does not dispatch if the exact recovery request cannot be saved',async()=>{
  const view=mount();await waitFor(()=>expect(view.result.current.canLaunch).toBe(true));
  const original=Storage.prototype.setItem;vi.spyOn(Storage.prototype,'setItem').mockImplementation(function(k,v){if(k===key)throw new Error('storage unavailable');original.call(this,k,v);});
  await act(async()=>view.result.current.launch());expect(api.launchBuildRecap).not.toHaveBeenCalled();
});
it('retains original World recovery and discards late launch adoption on a World change',async()=>{
  let resolve!:(value:ExtractionRunStatusResponse)=>void;vi.mocked(api.launchBuildRecap).mockImplementation(()=>new Promise(r=>{resolve=r;}));
  const view=mount();await waitFor(()=>expect(view.result.current.canLaunch).toBe(true));let operation!:Promise<void>;
  await act(async()=>{operation=view.result.current.launch();});await waitFor(()=>expect(api.launchBuildRecap).toHaveBeenCalledOnce());
  const saved=JSON.parse(localStorage.getItem(key)!);view.rerender({worldId:'managed-b',recap:{...settings,worldId:'managed-b'}});
  await act(async()=>{resolve(status(saved));await operation;});expect(view.result.current.run).toBeNull();expect(localStorage.getItem(key)).not.toBeNull();
});
it.each(['world','request','digest','revision'])('refuses a foreign %s response and retains exact recovery',async field=>{
  vi.mocked(api.launchBuildRecap).mockImplementation(async request=>{
    const response=status(request);
    if(field==='world')(response.run.lineage!.world_campaign_ingest_context as any).managed_world_id='other';
    if(field==='request')(response.run.lineage!.build_launch as any).request={...request,session:31};
    if(field==='digest')response.source_content_sha256='b'.repeat(64);
    if(field==='revision')response.document_revision=3;
    return response;
  });
  const view=mount();await waitFor(()=>expect(view.result.current.canLaunch).toBe(true));await act(async()=>view.result.current.launch());
  expect(view.result.current.handoff).toBeNull();expect(view.result.current.pendingRecap).toBe(true);expect(localStorage.getItem(key)).not.toBeNull();
});
it('keeps an unfinished request for manual status checks without automatic replay',async()=>{
  vi.mocked(api.launchBuildRecap).mockImplementation(async request=>{const response=status(request);response.run.status='draft';return response;});
  const view=mount();await waitFor(()=>expect(view.result.current.canLaunch).toBe(true));await act(async()=>view.result.current.launch());
  expect(view.result.current.pendingRecap).toBe(true);expect(view.result.current.canLaunch).toBe(false);expect(api.launchBuildRecap).toHaveBeenCalledOnce();
});
it('retains a rejected request after missing status, then permits a corrected separate launch and original recovery',async()=>{
  vi.mocked(api.launchBuildRecap).mockRejectedValueOnce(new live.LiveApiError('stale source',409));
  vi.mocked(api.recoverBuildRecap).mockRejectedValueOnce(new live.LiveApiError('not found',404));
  const view=mount();await waitFor(()=>expect(view.result.current.canLaunch).toBe(true));
  await act(async()=>view.result.current.launch());const saved=JSON.parse(localStorage.getItem(key)!);
  await act(async()=>view.result.current.recoverRecap());
  expect(view.result.current.canLaunch).toBe(false);expect(localStorage.getItem(key)).not.toBeNull();
  act(()=>view.result.current.setAsideRecap());
  expect(view.result.current.canLaunch).toBe(true);
  expect(JSON.parse(localStorage.getItem(api.recapHistoryKey('managed-a',doc))!)).toEqual([saved]);
  view.rerender({worldId:'managed-a',recap:{...settings,session:31}});
  await act(async()=>view.result.current.launch());
  const corrected=vi.mocked(api.launchBuildRecap).mock.calls[1][0];
  expect(corrected.request_id).not.toBe(saved.request_id);expect(corrected.session).toBe(31);
  view.unmount();const restored=mount();
  await waitFor(()=>expect(restored.result.current.savedRecapRequests).toHaveLength(1));
  act(()=>restored.result.current.restoreRecap(0));
  expect(restored.result.current.canLaunch).toBe(false);
  await act(async()=>restored.result.current.recoverRecap());
  expect(api.recoverBuildRecap).toHaveBeenLastCalledWith(saved);
  expect(restored.result.current.run?.session_id).toBe('session-30');
});
it('keeps uncertain requests pending if retaining their history fails',async()=>{
  vi.mocked(api.launchBuildRecap).mockRejectedValueOnce(new Error('lost response'));
  const view=mount();await waitFor(()=>expect(view.result.current.canLaunch).toBe(true));
  await act(async()=>view.result.current.launch());const raw=localStorage.getItem(key);
  const original=Storage.prototype.setItem;
  vi.spyOn(Storage.prototype,'setItem').mockImplementation(function(k,v){
    if(k===api.recapHistoryKey('managed-a',doc))throw new Error('storage full');original.call(this,k,v);
  });
  act(()=>view.result.current.setAsideRecap());
  expect(view.result.current.pendingRecap).toBe(true);expect(view.result.current.canLaunch).toBe(false);
  expect(localStorage.getItem(key)).toBe(raw);expect(view.result.current.error).toBe('storage full');
});
it('refuses malformed saved pins without throwing and retains them until explicitly set aside',async()=>{
  const malformed={request_id:runId,document_id:doc,expected_revision:2,expected_content_sha256:hash,
    managed_world_id:'managed-a',campaign_id:'longmont-c2',session:30,session_evidence:[null]};
  localStorage.setItem(key,JSON.stringify(malformed));const view=mount();
  await act(async()=>view.result.current.recoverRecap());
  expect(view.result.current.error).toContain('unavailable');expect(api.recoverBuildRecap).not.toHaveBeenCalled();
  expect(view.result.current.pendingRecap).toBe(true);
  act(()=>view.result.current.setAsideRecap());
  expect(JSON.parse(localStorage.getItem(api.recapHistoryKey('managed-a',doc))!)).toEqual([malformed]);
});

it('recovers the original v1 request after the default profile changes without generation',async()=>{
 const request:api.BuildRecapLaunchRequest={request_id:'cccccccc-cccc-4ccc-8ccc-cccccccccccc',document_id:doc,expected_revision:2,expected_content_sha256:hash,managed_world_id:'managed-a',campaign_id:'longmont-c2',session:30,session_evidence:[]};
 localStorage.setItem(key,JSON.stringify(request));
 const previous=status(request);previous.run.profile_id='recap_category_v1@1.0';
 (previous.run.lineage!.build_launch as any).server_configuration={profile_id:'recap_category_v1',profile_version:'1.0'};
 vi.mocked(api.recoverBuildRecap).mockResolvedValue(previous);
 const view=mount();await waitFor(()=>expect(view.result.current.pendingRecap).toBe(true));
 await act(async()=>view.result.current.recoverRecap());
 expect(api.launchBuildRecap).not.toHaveBeenCalled();expect(view.result.current.run?.profile_id).toBe('recap_category_v1@1.0');
});

// R0 Session 31 regression.
it('retains the Session 31 request across HTML failure and reports a read-only lookup',async()=>{
  vi.mocked(api.launchBuildRecap).mockRestore();
  vi.mocked(api.recoverBuildRecap).mockRestore();
  let reply!:(value:Response)=>void;
  const lookup=new Promise<Response>(resolve=>{reply=resolve;});
  const transport=vi.spyOn(live,'authenticatedApiFetch').mockImplementation(async (_path,init)=>{
    if(_path.includes('automatic-markdown-reader')){
      const response=Response.json({state:'complete',document_revision:2,run_document_revision:2,
        source_content_sha256:hash,run_id:'cccccccc-cccc-4ccc-8ccc-cccccccccccc'});
      return {response,csrf:null,requestEpoch:0};
    }
    const response=init?.method==='POST'
      ? new Response('<html>gateway failure</html>',{status:502})
      : await lookup;
    return {response,csrf:null,requestEpoch:0};
  });
  const first=mount();
  first.rerender({worldId:'managed-a',recap:{...settings,campaignId:'2',session:31}});
  await waitFor(()=>expect(first.result.current.canLaunch).toBe(true));
  await act(async()=>first.result.current.launch());
  expect(first.result.current.statusLabel).toMatch(/Recap outcome unknown/);
  const saved=JSON.parse(localStorage.getItem(key)!);
  expect(saved).toMatchObject({campaign_id:'2',session:31});
  expect(first.result.current.error).toMatch(/HTTP 502/);
  expect(first.result.current.error).not.toMatch(/JSON|Unexpected token|html/i);
  first.unmount();

  const next=mount();
  await waitFor(()=>expect(next.result.current.pendingRecap).toBe(true));
  let check!:Promise<void>;
  act(()=>{check=next.result.current.recoverRecap();});
  expect(next.result.current.statusLabel).toMatch(/Checking saved request/);
  const prepared=status(saved);
  prepared.run.status='prepared';
  reply(Response.json(prepared));
  await act(async()=>check);
  expect(next.result.current.run?.run_id,next.result.current.error??"run").toBe(runId);
  expect(next.result.current.pendingRecap).toBe(true);
  vi.mocked(live.getExtractionRunStatus).mockResolvedValue(prepared);
  await act(async()=>next.result.current.refresh());
  expect(live.getExtractionRunStatus).toHaveBeenLastCalledWith(runId);
  expect(next.result.current.statusLabel).toMatch(/Previous Recap run prepared/);
  const calls=transport.mock.calls.filter(([path])=>path.includes('build-recap-launches'));
  expect(calls.map(([,init])=>init?.method??'GET')).toEqual(['POST','GET']);
  expect(calls[1][0]).toContain(saved.request_id);
});

it('keeps an interrupted request through a failed lookup and a subsequent successful read',async()=>{
  vi.mocked(api.launchBuildRecap).mockImplementationOnce(async request=>{
    const interrupted=status(request);
    interrupted.run.status='incomplete';
    return interrupted;
  });
  const view=mount();
  await waitFor(()=>expect(view.result.current.canLaunch).toBe(true));
  await act(async()=>view.result.current.launch());
  expect(view.result.current.statusLabel).toContain('interrupted');
  const saved=localStorage.getItem(key);
  expect(saved).toBeTruthy();
  vi.mocked(api.recoverBuildRecap).mockRejectedValueOnce(new Error('Connection lost'));
  await act(async()=>view.result.current.recoverRecap());
  expect(view.result.current.statusLabel).toContain('unknown');
  expect(localStorage.getItem(key)).toBe(saved);
  await act(async()=>view.result.current.recoverRecap());
  expect(api.launchBuildRecap).toHaveBeenCalledOnce();
  expect(api.recoverBuildRecap).toHaveBeenLastCalledWith(JSON.parse(saved!));
  expect(view.result.current.statusLabel).toContain('Recap extraction complete');
  expect(localStorage.getItem(key)).toBeNull();
});

it('marks completed automatic recap work as previous after session or campaign changes',async()=>{
  const request={request_id:runId,document_id:doc,expected_revision:2,expected_content_sha256:hash,
    managed_world_id:'managed-a',campaign_id:settings.campaignId,session:settings.session,session_evidence:[]};
  vi.spyOn(live,'authenticatedApiFetch').mockResolvedValue({
    response:Response.json({state:'complete',document_revision:2,run_document_revision:2,
      source_content_sha256:hash,run_id:runId}),csrf:null,requestEpoch:0});
  vi.mocked(live.getExtractionRunStatus).mockResolvedValue(status(request));
  const view=mount();
  await waitFor(()=>expect(view.result.current.statusLabel).toBe('Recap processing complete'));
  for(const change of [{session:31},{campaignId:'winter'}]){
    view.rerender({worldId:'managed-a',recap:{...settings,...change}});
    expect(view.result.current.statusLabel).toMatch(/^Previous recap/);
  }
  expect(api.launchBuildRecap).not.toHaveBeenCalled();
});

it.each(['href','digest'])('retains the request and reports safe HTTP status on malformed %s',async field=>{
  const request={request_id:runId,document_id:doc,expected_revision:2,expected_content_sha256:hash,
    managed_world_id:'managed-a',campaign_id:settings.campaignId,session:settings.session,session_evidence:[]};
  localStorage.setItem(key,JSON.stringify(request));
  const body=status(request);
  const malformed=field==='href' ? {...body,graph_review_handoff:{...body.graph_review_handoff,href:42}}
    : {...body,source_content_sha256:42};
  vi.mocked(api.recoverBuildRecap).mockRestore();
  vi.spyOn(live,'authenticatedApiFetch').mockImplementation(async path=>({
    response:Response.json(path.includes('automatic-markdown-reader')?{state:'none'}:malformed),
    csrf:null,requestEpoch:0}));
  const view=mount();
  await act(async()=>view.result.current.recoverRecap());
  expect(view.result.current.error).toContain('HTTP 200');
  expect(view.result.current.error).not.toMatch(/trim|TypeError|function/);
  expect(view.result.current.statusLabel).toContain('unknown');
  expect(localStorage.getItem(key)).toBe(JSON.stringify(request));
  expect(api.launchBuildRecap).not.toHaveBeenCalled();
});

it.each(["0", "1"])("notifies the selected receipt on lost launch and recovery only when enabled (%s)", async flag => {
  vi.stubEnv("VITE_BUILD_RECEIPTS", flag);
  const changes: unknown[] = [];
  const observe = (event: Event) => changes.push((event as CustomEvent).detail);
  window.addEventListener("dmb:build-processing-changed", observe);
  try {
    vi.mocked(api.launchBuildRecap).mockRejectedValueOnce(new Error("lost response"));
    const view = mount();
    await waitFor(() => expect(view.result.current.canLaunch).toBe(true));
    await act(async () => view.result.current.launch());
    const detail = {worldId: "managed-a", documentId: doc};
    expect(changes).toEqual(flag === "1" ? [detail] : []);
    await act(async () => view.result.current.recoverRecap());
    expect(changes).toEqual(flag === "1" ? [detail, detail] : []);
    expect(api.launchBuildRecap).toHaveBeenCalledOnce();
  } finally {
    window.removeEventListener("dmb:build-processing-changed", observe);
    vi.unstubAllEnvs();
  }
});
