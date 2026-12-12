import {act,cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react';
import {afterEach,beforeAll,beforeEach,expect,it,vi} from 'vitest';
import {LoadedWorldGraphExplorer} from './LoadedWorldGraphExplorer';
import {NativeGraphInspection} from './NativeGraphInspection';
import {NativeGraphObjectDetails} from './NativeGraphObjectDetails';
import type {NativeGraphCatalog,NativeGraphEntity,NativeGraphSource,NativeAssertion} from '../api/nativeGraphInspection';
import {getNativeGraphCatalog,listWorldMechanicsAssociations,inspectNativeGraph} from '../api/liveApi';
vi.mock('../api/liveApi',()=>({listWorldMechanicsAssociations:vi.fn().mockResolvedValue([]),getNativeGraphCatalog:vi.fn(),inspectNativeGraph:vi.fn()}));
vi.mock('../selectedWorld/SelectedWorldContext',()=>({useSelectedWorld:()=>({kind:'managed',worldId:'w',name:'World'})}));
beforeAll(()=>{HTMLDialogElement.prototype.showModal=function(){this.setAttribute('open','')};HTMLDialogElement.prototype.close=function(){this.removeAttribute('open')};});
afterEach(cleanup);
const scope={managed_world_id:'w',native_world_id:'n',binding_version:3,revision_id:'r',scope_mode:'world' as const,campaign_id:null};
const record=(id:number):NativeAssertion=>({assertion_id:`a${id}`,subject_entity_id:`e${id}`,predicate:'dnd5e:name',value:{kind:'literal',value:`Object ${id}`},metadata:{scope:[{axis:'campaign',value:'c1'}],visibility:{kind:'public'},epistemic_basis:'speculative',claim_mode:'dungeonbuddy.claim:belief',standing:'provisional',evidence_ref_ids:['ev'],temporal_scope:{kind:'unknown'},domain_metadata:[]}});
const packet:NativeGraphCatalog={schema:'dmb_native_graph_catalog_v1',scope,catalogue:{identity:{space_id:'n',revision_id:'r'},entities:Array.from({length:31},(_,i)=>({entity_id:`e${i}`})),admitted_assertion_ids:Array.from({length:30},(_,i)=>`a${i}`),completeness:{status:'complete',reason:null},request_sha256:'hash',result_digest:'digest'},assertions:Array.from({length:30},(_,i)=>record(i))};
const detail=(id=0):NativeGraphEntity=>({schema:'dmb_native_graph_entity_v1',scope,entity:{found:true,assertions:[record(id)],evidence:[{evidence_ref_id:'ev',evidence_role:'support'}],completeness:{status:'complete',reason:null}}});
const source:NativeGraphSource={schema:'dmb_native_graph_source_v1',scope,source:{status:'available',text:'Only the exact towér passage.',source_artifact_id:'src',source_revision_id:'srev',body_sha256:'body',span_sha256:'span',span_start_byte:0,span_end_byte:30,source_authority_epoch:23}};
beforeEach(()=>{vi.resetAllMocks();vi.mocked(listWorldMechanicsAssociations).mockResolvedValue([]);vi.mocked(getNativeGraphCatalog).mockResolvedValue(packet);vi.mocked(inspectNativeGraph).mockImplementation(async(_pin,s)=>s.kind==='entity'?detail(Number(s.entity_id.slice(1))):source)});
it('uses the existing modal, loads native only on explicit demand and opens only selected sources',async()=>{
 const original=JSON.stringify(packet);
 render(<LoadedWorldGraphExplorer/>);
 expect(getNativeGraphCatalog).not.toHaveBeenCalled();fireEvent.click(screen.getByRole('button',{name:'Explore graph'}));expect(await screen.findByText(/31 objects/)).toBeInTheDocument();
 expect(screen.queryByRole('group',{name:'Graph material'})).not.toBeInTheDocument();
 expect(within(screen.getByRole('navigation',{name:'Reviewed Graph objects'})).getAllByRole('button')).toHaveLength(31);
 expect(screen.getByRole('button',{name:'e30'})).toBeInTheDocument();expect(inspectNativeGraph).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole('button',{name:'Object 0'}));expect(await screen.findByText('belief · speculative')).toBeInTheDocument();expect(inspectNativeGraph).toHaveBeenCalledTimes(1);
 fireEvent.click(screen.getByRole('button',{name:'Read supporting source'}));expect(await screen.findByText(source.source.text)).toBeInTheDocument();
 expect(inspectNativeGraph).toHaveBeenLastCalledWith(scope,{kind:'source',assertion_id:'a0',evidence_ref_id:'ev'});
 fireEvent.click(screen.getByRole('button',{name:'Object 0'}));expect(screen.getByText(source.source.text)).toBeInTheDocument();expect(screen.queryByText('Loading selected object…')).not.toBeInTheDocument();expect(inspectNativeGraph).toHaveBeenCalledTimes(2);
 fireEvent.click(screen.getByRole('button',{name:'Object 1'}));await screen.findByText('Object 1 · name: Object 1');expect(screen.queryByText(source.source.text)).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Close graph'}));expect(screen.queryByRole('region',{name:'Reviewed Graph inspection'})).not.toBeInTheDocument();expect(JSON.stringify(packet)).toBe(original);
});
it('discards an old catalogue after World switch',async()=>{
 let finish!:(p:NativeGraphCatalog)=>void;vi.mocked(getNativeGraphCatalog).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve}));
 const view=render(<NativeGraphInspection worldId="w"/>);vi.mocked(getNativeGraphCatalog).mockResolvedValue({...packet,scope:{...scope,managed_world_id:'next'}});view.rerender(<NativeGraphInspection worldId="next"/>);await screen.findByText(/31 objects/);
 await act(async()=>finish({...packet,assertions:[record(999)],catalogue:{...packet.catalogue,entities:[{entity_id:'e999'}]}}));expect(screen.queryByRole('button',{name:'Object 999'})).not.toBeInTheDocument();
 expect(getNativeGraphCatalog).toHaveBeenLastCalledWith({managed_world_id:'next',scope_mode:'world',campaign_id:null},expect.any(AbortSignal));
});
it('discards a late selected detail',async()=>{
 let finish!:(p:NativeGraphEntity)=>void;vi.mocked(inspectNativeGraph).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve}));
 render(<NativeGraphInspection worldId="w"/>);await screen.findByText(/31 objects/);fireEvent.click(screen.getByRole('button',{name:'Object 0'}));fireEvent.click(screen.getByRole('button',{name:'Object 1'}));
 await waitFor(()=>expect(within(screen.getByRole('article',{name:'Reviewed object details'})).getByRole('heading')).toHaveTextContent('Object 1'));await act(async()=>finish(detail(0)));
 expect(screen.getByRole('article',{name:'Reviewed object details'})).toHaveTextContent('Object 1 · name: Object 1');expect(screen.getByRole('article',{name:'Reviewed object details'})).not.toHaveTextContent('Object 0 · name');
});
it('distinguishes complete empty from unavailable authority and permits retry',async()=>{
 vi.mocked(getNativeGraphCatalog).mockRejectedValueOnce(new Error('Authority unavailable'));render(<NativeGraphInspection worldId="w"/>);expect(await screen.findByRole('alert')).toHaveTextContent('Authority unavailable');expect(screen.queryByText(/No reviewed objects/)).not.toBeInTheDocument();
 vi.mocked(getNativeGraphCatalog).mockResolvedValue({...packet,catalogue:{...packet.catalogue,entities:[]},assertions:[]});fireEvent.click(screen.getByRole('button',{name:'Refresh reviewed Graph'}));expect(await screen.findByText('No reviewed objects are available in this view.')).toBeInTheDocument();expect(screen.getByText(/0 objects/)).toBeInTheDocument();
});

it('retains a selected refusal on repeated click and recovers through explicit refresh',async()=>{
 vi.mocked(inspectNativeGraph).mockRejectedValueOnce(new Error('Record unavailable'));
 render(<NativeGraphInspection worldId="w"/>);await screen.findByText(/31 objects/);
 fireEvent.click(screen.getByRole('button',{name:'Object 0'}));expect(await screen.findByRole('alert')).toHaveTextContent('Record unavailable');
 fireEvent.click(screen.getByRole('button',{name:'Object 0'}));expect(screen.getByRole('alert')).toHaveTextContent('Record unavailable');expect(screen.queryByText('Loading selected object…')).not.toBeInTheDocument();expect(inspectNativeGraph).toHaveBeenCalledTimes(1);
 fireEvent.click(screen.getByRole('button',{name:'Refresh reviewed Graph'}));await screen.findByText(/31 objects/);
 fireEvent.click(screen.getByRole('button',{name:'Object 0'}));expect(await screen.findByText('belief · speculative')).toBeInTheDocument();expect(inspectNativeGraph).toHaveBeenCalledTimes(2);
});

it('shows and searches every admitted name while keeping entity and source pins',async()=>{
 const names:NativeAssertion[]=[{...record(0),value:{kind:'literal',value:'Copper and Quartz Inn'}},
  {...record(0),assertion_id:'alias',value:{kind:'literal',value:'Copper & Quartz'}},
  {...record(0),assertion_id:'repeat',value:{kind:'literal',value:'Copper & Quartz'}}];
 const relation:NativeAssertion={...record(1),assertion_id:'relation',predicate:'custom:owns',value:{kind:'entity_ref',entity_id:'e0'}};
 const assertions=[...names,record(1),relation];
 const catalog:NativeGraphCatalog={...packet,assertions,catalogue:{...packet.catalogue,
  entities:[{entity_id:'e0'},{entity_id:'e1'},{entity_id:'e30'}],admitted_assertion_ids:assertions.map(a=>a.assertion_id)}};
 const original=JSON.stringify(catalog);
 vi.mocked(getNativeGraphCatalog).mockResolvedValue(catalog);
 vi.mocked(inspectNativeGraph).mockImplementation(async(_pin,selection)=>selection.kind==='source'?source:
  {...detail(),entity:{...detail().entity,assertions:selection.kind==='entity'&&selection.entity_id==='e1'?[relation]:names}});
 render(<NativeGraphInspection worldId="w"/>);
 const label='Copper & Quartz / Copper and Quartz Inn';
 await screen.findByRole('button',{name:label,exact:true});
 expect(screen.queryByRole('button',{name:'e0',exact:true})).not.toBeInTheDocument();
 expect(screen.getByRole('button',{name:'e30',exact:true})).toBeInTheDocument();
 for(const query of ['INN','&']){
  fireEvent.change(screen.getByRole('searchbox',{name:'Find an object'}),{target:{value:query}});
  expect(screen.getByRole('button',{name:label,exact:true})).toBeInTheDocument();
 }
 fireEvent.click(screen.getByRole('button',{name:label,exact:true}));
 await waitFor(()=>expect(within(screen.getByRole('article',{name:'Reviewed object details'})).getByRole('heading')).toHaveTextContent(label));
 expect(inspectNativeGraph).toHaveBeenLastCalledWith(scope,{kind:'entity',entity_id:'e0'},expect.any(AbortSignal));
 const recordView=screen.getAllByRole('region',{name:'Reviewed Graph record'}).find(r=>r.textContent?.includes('name: Copper and Quartz Inn'))!;
 fireEvent.click(within(recordView).getByRole('button',{name:'Read supporting source'}));
 expect(await screen.findByText(source.source.text)).toBeInTheDocument();
 expect(inspectNativeGraph).toHaveBeenLastCalledWith(scope,{kind:'source',assertion_id:'a0',evidence_ref_id:'ev'});
 fireEvent.change(screen.getByRole('searchbox',{name:'Find an object'}),{target:{value:''}});
 fireEvent.click(screen.getByRole('button',{name:'Object 1',exact:true}));
 expect(await screen.findByText(`Object 1 · owns: ${label}`)).toBeInTheDocument();
 expect(JSON.stringify(catalog)).toBe(original);
});

it('keeps selection labels distinct for duplicate names without repeating unnamed object IDs',async()=>{
 const duplicate=[{...record(0),value:{kind:'literal' as const,value:'Cedar box'}},{...record(1),value:{kind:'literal' as const,value:'Cedar box'}}];
 vi.mocked(getNativeGraphCatalog).mockResolvedValue({...packet,catalogue:{...packet.catalogue,entities:[{entity_id:'e0'},{entity_id:'e1'},{entity_id:'e30'}]},assertions:duplicate});
 render(<NativeGraphInspection worldId="w" onChoose={vi.fn()} selectionAction="Insert link"/>);
 expect(await screen.findByRole('button',{name:'Cedar box e0',exact:true})).toBeInTheDocument();
 expect(screen.getByRole('button',{name:'Cedar box e1',exact:true})).toBeInTheDocument();
 expect(screen.getByRole('button',{name:'e30',exact:true})).toBeInTheDocument();
});

it('keeps local detail defaults with linked statblocks and explicitly opened supporting sources',async()=>{
 render(<NativeGraphObjectDetails detail={detail()} entityId="e0" label="Object 0"/>);
 await waitFor(()=>expect(listWorldMechanicsAssociations).toHaveBeenCalledWith('w'));
 expect(await screen.findByText('No statblock linked in this view.')).toBeInTheDocument();
 expect(inspectNativeGraph).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole('button',{name:'Read supporting source'}));
 expect(await screen.findByText(source.source.text)).toBeInTheDocument();
 expect(inspectNativeGraph).toHaveBeenCalledWith(scope,{kind:'source',assertion_id:'a0',evidence_ref_id:'ev'});
 expect(screen.queryByText(/not available in the hosted explorer yet/)).not.toBeInTheDocument();
});

it('renders hosted entity facts and qualifications without mounting statblock or source loaders',async()=>{
 const partial={...detail(),entity:{...detail().entity,completeness:{status:'partial' as const,reason:'Restricted records'}}};
 render(<NativeGraphObjectDetails detail={partial} entityId="e0" label="Object 0" entityOnly/>);
 expect(screen.getByText('Source excerpts and linked statblocks are not available in the hosted explorer yet.')).toBeInTheDocument();
 expect(screen.getByText('Object 0 · name: Object 0')).toBeInTheDocument();
 expect(screen.getByText('belief · speculative')).toBeInTheDocument();
 expect(screen.getByText('Some records are unavailable.')).toBeInTheDocument();
 fireEvent.click(screen.getByText('Record qualifications'));
 expect(screen.getByText(/"temporal_scope"/)).toHaveTextContent('unknown');
 expect(screen.queryByRole('region',{name:'Linked statblocks'})).not.toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'Read supporting source'})).not.toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'Retry linked statblocks'})).not.toBeInTheDocument();
 expect(listWorldMechanicsAssociations).not.toHaveBeenCalled();
 expect(inspectNativeGraph).not.toHaveBeenCalled();
});

it.each(['pending','ready'])('removes a %s source when entity-only presentation is selected',async phase=>{
 let finish!:(value:NativeGraphSource)=>void;
 vi.mocked(inspectNativeGraph).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve}));
 const view=render(<NativeGraphObjectDetails detail={detail()} entityId="e0" label="Object 0"/>);
 fireEvent.click(screen.getByRole('button',{name:'Read supporting source'}));
 expect(screen.getByText('Opening passage…')).toBeInTheDocument();
 if(phase==='ready'){await act(async()=>finish(source));expect(screen.getByText(source.source.text)).toBeInTheDocument();}
 const loads=vi.mocked(listWorldMechanicsAssociations).mock.calls.length;
 view.rerender(<NativeGraphObjectDetails detail={detail()} entityId="e0" label="Object 0" entityOnly/>);
 if(phase==='pending')await act(async()=>finish(source));
 expect(screen.queryByText(source.source.text)).not.toBeInTheDocument();
 expect(screen.queryByRole('region',{name:'Opened source passage'})).not.toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'Read supporting source'})).not.toBeInTheDocument();
 expect(screen.getByText('Object 0 · name: Object 0')).toBeInTheDocument();
 expect(listWorldMechanicsAssociations).toHaveBeenCalledTimes(loads);
 expect(inspectNativeGraph).toHaveBeenCalledTimes(1);
});

it('opens a pinned PDF crop in the existing source disclosure', async () => {
 vi.mocked(inspectNativeGraph).mockImplementation(async (_pin, selection) => selection.kind === 'entity' ? detail() : ({
  schema: 'dmb_native_graph_pdf_region_v1', scope, evidence_ref_id: 'ev',
  region: {source_revision_id:'srev:pdf',content_sha256:'a'.repeat(64),page:2,left:0,top:0,right:1,bottom:1},
  png_base64: 'iVBORw0KGgo=',
 }));
 render(<LoadedWorldGraphExplorer/>);
 fireEvent.click(screen.getByRole('button',{name:'Explore graph'}));
 fireEvent.click(await screen.findByRole('button',{name:'Object 0'}));
 fireEvent.click(await screen.findByRole('button',{name:'Read supporting source'}));
 expect(await screen.findByRole('img',{name:'PDF evidence · Page 2'})).toHaveAttribute('src','data:image/png;base64,iVBORw0KGgo=');
});

it('uses a compact single-action picker with exact matches first and retry only after a failure', async()=>{
 const choose=vi.fn();
 vi.mocked(getNativeGraphCatalog).mockRejectedValueOnce(new Error('Authority unavailable'));
 render(<NativeGraphInspection worldId="w" compactPicker onChoose={choose}/>);
 expect(await screen.findByRole('alert')).toHaveTextContent('Authority unavailable');
 fireEvent.click(screen.getByRole('button',{name:'Retry'}));
 const search=screen.getByRole('searchbox',{name:'Find an object'});
 fireEvent.change(search,{target:{value:' Object 1 '}});
 const exact=await screen.findByRole('button',{name:'Add Object 1',exact:true});
 const picker=within(screen.getByRole('region',{name:'World objects'}));
 expect(picker.getAllByRole('button')[0]).toBe(exact);
 expect(screen.queryByRole('button',{name:'Retry'})).not.toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'Refresh reviewed Graph'})).not.toBeInTheDocument();
 expect(screen.queryByRole('article',{name:'Reviewed object details'})).not.toBeInTheDocument();
 expect(screen.queryByText(/selected published revision/)).not.toBeInTheDocument();
 fireEvent.click(exact);
 expect(choose).toHaveBeenCalledExactlyOnceWith(scope,'e1','Object 1');
 fireEvent.change(search,{target:{value:'e1'}});
 expect(picker.getAllByRole('button')[0]).toBe(exact);
 fireEvent.change(search,{target:{value:'e30'}});
 expect(screen.getByRole('button',{name:'Add e30'})).toHaveTextContent('Unnamed objecte30');
 expect(inspectNativeGraph).not.toHaveBeenCalled();
});

it.each([false, true])('explains pending publication and retries in compact mode %s', async compactPicker => {
 const code = 'native_graph_provisioning_pending';
 vi.mocked(getNativeGraphCatalog).mockRejectedValueOnce(Object.assign(new Error(JSON.stringify({code})), {code}));
 render(<NativeGraphInspection worldId="w" compactPicker={compactPicker} onChoose={vi.fn()} />);
 const alert = await screen.findByRole('alert');
 expect(alert).toHaveTextContent('Try again after publication.');
 expect(alert).not.toHaveTextContent(code);
 fireEvent.click(screen.getByRole('button', {name: compactPicker ? 'Retry' : 'Refresh reviewed Graph'}));
 expect(await screen.findByRole('button', {name: compactPicker ? 'Add Object 0' : 'Object 0 e0'})).toBeVisible();
 expect(screen.queryByRole('alert')).toBeNull();
});

it('reuses names while filtering and replaces them on catalog refresh', async () => {
 const readName = vi.fn(() => 'dnd5e:name');
 const first = {...record(0), get predicate() { return readName(); }};
 vi.mocked(getNativeGraphCatalog).mockResolvedValueOnce({...packet, assertions: [first]});
 render(<NativeGraphInspection worldId="w" />);
 await screen.findByRole('button', {name:'Object 0'});
 const reads = readName.mock.calls.length;
 fireEvent.change(screen.getByRole('searchbox'), {target:{value:'Object'}});
 expect(readName).toHaveBeenCalledTimes(reads);
 expect(screen.queryByRole('button', {name:'Object 1'})).toBeNull();
 fireEvent.click(screen.getByRole('button', {name:'Refresh reviewed Graph'}));
 expect(await screen.findByRole('button', {name:'Object 1'})).toBeVisible();
});

it('searches and links beyond the first 50 objects without expanding or reloading the catalog', async () => {
 const entities = Array.from({length: 51}, (_, i) => ({entity_id: `e${i}`}));
 vi.mocked(getNativeGraphCatalog).mockResolvedValue({
  ...packet, catalogue: {...packet.catalogue, entities}, assertions: entities.map((_, i) => record(i)),
 });
 const choose = vi.fn();
 render(<NativeGraphInspection worldId="w" onChoose={choose} selectionAction="Insert link" />);
 await screen.findByRole('button', {name:'Show all 51 objects'});
 const list = within(screen.getByRole('navigation', {name:'Reviewed Graph objects'}));
 expect(list.getAllByRole('listitem')).toHaveLength(50);
 const search = list.getByRole('searchbox');
 fireEvent.change(search, {target:{value:'Object 50'}});
 expect(list.queryByRole('button', {name:/Show all/})).toBeNull();
 fireEvent.click(list.getByRole('button', {name:'Insert link to Object 50'}));
 expect(choose).toHaveBeenCalledExactlyOnceWith(scope,'e50','Object 50');
 fireEvent.change(search, {target:{value:''}});
 fireEvent.click(list.getByRole('button', {name:'Show all 51 objects'}));
 expect(list.getAllByRole('listitem')).toHaveLength(51);
 fireEvent.click(list.getByRole('button', {name:'Show first 50'}));
 expect(list.getAllByRole('listitem')).toHaveLength(50);
 expect(getNativeGraphCatalog).toHaveBeenCalledTimes(1);
});

it('puts exact names and aliases ahead of more than 50 longer matches', async () => {
 const entities = Array.from({length: 52}, (_, i) => ({entity_id: `e${i}`}));
 const assertions = entities.map((_, i) => record(i));
 assertions[50] = {...record(50), value:{kind:'literal', value:'Object'}};
 assertions.push({...record(51), assertion_id:'alias', value:{kind:'literal', value:'Object'}});
 vi.mocked(getNativeGraphCatalog).mockResolvedValue({...packet, catalogue:{...packet.catalogue, entities}, assertions});
 render(<NativeGraphInspection worldId="w" />);
 fireEvent.change(await screen.findByRole('searchbox'), {target:{value:'object'}});
 const list = within(screen.getByRole('navigation', {name:'Reviewed Graph objects'}));
 const rows = list.getAllByRole('listitem');
 expect(rows[0]).toHaveTextContent(/^Object$/);
 expect(rows[1]).toHaveTextContent('Object / Object 51');
 expect(rows[2]).toHaveTextContent('Object 0');
 expect(list.getByRole('button', {name:'Show all 52 objects'})).toBeVisible();
});
