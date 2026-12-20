import {act,cleanup,fireEvent,render,screen,within} from '@testing-library/react';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import type {AuthoredGraphReferenceV1} from '../api/types';
import type {NativeGraphObjectIndex} from '../api/nativeGraphInspection';
import {getNativeGraphObjects,listWorldMechanicsAssociations,inspectNativeGraph,getNativeSourceCatalog,readNativeSource} from '../api/liveApi';
import {SurfaceGraphReferenceInput} from './SurfaceGraphReferenceInput';
vi.mock('../api/liveApi',()=>({listWorldMechanicsAssociations:vi.fn().mockResolvedValue([]),getNativeGraphObjects:vi.fn(),inspectNativeGraph:vi.fn(),getNativeSourceCatalog:vi.fn(),readNativeSource:vi.fn()}));
const pin={managed_world_id:'quarry',native_world_id:'native',binding_version:3,revision_id:'rev-a',scope_mode:'world' as const,campaign_id:null};
const ids=['first-box','second-box','fellinor'];
const catalog:NativeGraphObjectIndex={schema:'dmb_native_graph_objects_v1',scope:pin,identity:{space_id:'native',revision_id:'rev-a'},completeness:{status:'complete',reason:null},connections:0,objects:ids.map((id,i)=>({id,names:[i===2?'Fellinor':'Cedar box']}))};
const reference:AuthoredGraphReferenceV1={schema:'dmb_authored_graph_reference_v1',managed_world_id:'quarry',native_world_id:'native',binding_version:3,graph_revision:'rev-a',node_id:'first-box',label:'Cedar box'};
beforeEach(()=>{vi.resetAllMocks();vi.mocked(listWorldMechanicsAssociations).mockResolvedValue([]);vi.mocked(getNativeGraphObjects).mockResolvedValue(catalog);vi.mocked(getNativeSourceCatalog).mockResolvedValue({schema:"dmb_native_source_catalog_v1",scope:pin,catalogue:{space_id:"native",revision_id:"rev-a",source_authority_epoch:1,sources:[],complete:true},navigation_complete:true});vi.mocked(inspectNativeGraph).mockResolvedValue({schema:'dmb_native_graph_entity_v1',scope:pin,entity:{found:true,assertions:[],evidence:[],completeness:{status:'complete',reason:null}}});});
afterEach(cleanup);
async function open(){fireEvent.click(screen.getByRole('button',{name:'@ Reference'}));return screen.findByRole('searchbox',{name:'Find an object'});}
it('finds Fellinor without a projection provider and selects the exact native revision without reading',async()=>{
 const change=vi.fn();render(<SurfaceGraphReferenceInput worldId="quarry" value={[]} onChange={change}/>);
 expect(getNativeGraphObjects).not.toHaveBeenCalled();expect(getNativeSourceCatalog).not.toHaveBeenCalled();
 fireEvent.change(await open(),{target:{value:'FELLINOR'}});expect(getNativeGraphObjects).toHaveBeenCalledTimes(1);
 expect(getNativeSourceCatalog).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole('button',{name:'Use Fellinor as context'}));
 expect(change).toHaveBeenCalledWith([{...reference,node_id:'fellinor',label:'Fellinor'}]);expect(inspectNativeGraph).not.toHaveBeenCalled();expect(screen.queryByRole('searchbox')).toBeNull();
 expect(getNativeGraphObjects).toHaveBeenCalledWith({managed_world_id:'quarry',scope_mode:'world',campaign_id:null},expect.any(AbortSignal));
});
it('keeps duplicate names distinct and inspection separate from selection',async()=>{
 const change=vi.fn();render(<SurfaceGraphReferenceInput worldId="quarry" value={[]} onChange={change}/>);await open();
 fireEvent.click(screen.getByRole('button',{name:'Cedar box second-box',exact:true}));await screen.findByRole('heading',{name:'Cedar box'});
 expect(inspectNativeGraph).toHaveBeenCalledWith(pin,{kind:'entity',entity_id:'second-box'},expect.any(AbortSignal));expect(change).not.toHaveBeenCalled();
 fireEvent.click(screen.getAllByRole('button',{name:'Use Cedar box as context'})[1]);expect(change).toHaveBeenCalledWith([{...reference,node_id:'second-box'}]);
});
it.each(['world','pin'] as const)('rejects a foreign %s catalogue and retains chips',async(kind)=>{
 vi.mocked(getNativeGraphObjects).mockResolvedValue({...catalog,...(kind==='world'?{scope:{...pin,managed_world_id:'foreign'}}:{identity:{space_id:'native',revision_id:'other'}})});
 const change=vi.fn();render(<SurfaceGraphReferenceInput worldId="quarry" value={[reference]} onChange={change}/>);fireEvent.click(screen.getByRole('button',{name:'@ Reference'}));
 expect(await screen.findByRole('alert')).toHaveTextContent('World changed');expect(screen.queryByRole('button',{name:/Use .* as context/})).toBeNull();expect(screen.getByText('@Cedar box')).toBeVisible();
 fireEvent.click(screen.getByRole('button',{name:'Remove reference Cedar box'}));expect(change).toHaveBeenCalledWith([]);
});
it('distinguishes failure from empty and recovers through refresh',async()=>{
 vi.mocked(getNativeGraphObjects).mockRejectedValueOnce(new Error('Authority unavailable'));render(<SurfaceGraphReferenceInput worldId="quarry" value={[reference]} onChange={vi.fn()}/>);fireEvent.click(screen.getByRole('button',{name:'@ Reference'}));
 expect(await screen.findByRole('alert')).toHaveTextContent('Authority unavailable');expect(screen.queryByText('No reviewed objects are available in this view.')).toBeNull();expect(screen.getByText('@Cedar box')).toBeVisible();
 fireEvent.click(screen.getByRole('button',{name:'Refresh reviewed Graph'}));await screen.findByRole('button',{name:'Use Fellinor as context'});
});
it('isolates simultaneous searches',async()=>{
 render(<><SurfaceGraphReferenceInput worldId="quarry" label="First context" value={[]} onChange={()=>{}}/><SurfaceGraphReferenceInput worldId="quarry" label="Second context" value={[]} onChange={()=>{}}/></>);
 for(const button of screen.getAllByRole('button',{name:'@ Reference'}))fireEvent.click(button);
 const inputs=await screen.findAllByRole('searchbox',{name:'Find an object'});expect(inputs[0].id).not.toBe(inputs[1].id);
 fireEvent.change(inputs[1],{target:{value:'Fellinor'}});expect(inputs[0]).toHaveValue('');expect(inputs[1]).toHaveValue('Fellinor');
});
it('disables selection while busy without losing the catalogue',async()=>{
 const change=vi.fn(),view=render(<SurfaceGraphReferenceInput worldId="quarry" value={[]} onChange={change}/>);await open();view.rerender(<SurfaceGraphReferenceInput worldId="quarry" value={[]} onChange={change} disabled/>);
 const button=screen.getByRole('button',{name:'Use Fellinor as context'});expect(button).toBeDisabled();fireEvent.click(button);expect(change).not.toHaveBeenCalled();
});
it('discards an old World response before selecting in the new World',async()=>{
 let finish!:(value:NativeGraphObjectIndex)=>void;vi.mocked(getNativeGraphObjects).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve}));
 const change=vi.fn(),view=render(<SurfaceGraphReferenceInput worldId="quarry" value={[reference]} onChange={change}/>);fireEvent.click(screen.getByRole('button',{name:'@ Reference'}));
 vi.mocked(getNativeGraphObjects).mockResolvedValue({...catalog,scope:{...pin,managed_world_id:'next'}});view.rerender(<SurfaceGraphReferenceInput worldId="next" value={[]} onChange={change}/>);
 await screen.findByRole('button',{name:'Use Fellinor as context'});await act(async()=>finish(catalog));fireEvent.click(screen.getByRole('button',{name:'Use Fellinor as context'}));
 expect(change).toHaveBeenCalledWith([{...reference,managed_world_id:'next',node_id:'fellinor',label:'Fellinor'}]);
});
it('shows historical selections without requesting fresh bytes or edits',()=>{
 render(<SurfaceGraphReferenceInput worldId="quarry" value={[reference]} onChange={vi.fn()} readOnly/>);expect(screen.getByText('@Cedar box')).toBeVisible();expect(screen.getByRole('button',{name:'Inspect Cedar box'})).toBeEnabled();expect(screen.queryByRole('button',{name:'@ Reference'})).toBeNull();expect(getNativeGraphObjects).not.toHaveBeenCalled();
});
it('keeps all returned objects reachable beyond the old forty-result ceiling and reports partial coverage',async()=>{
 const objects=Array.from({length:51},(_,i)=>({id:`entity-${i}`,names:[]}));
 vi.mocked(getNativeGraphObjects).mockResolvedValue({...catalog,objects,completeness:{status:'partial',reason:'Some records unavailable'}});
 render(<SurfaceGraphReferenceInput worldId="quarry" value={[]} onChange={vi.fn()}/>);await open();await screen.findByText(/51 objects.*Partial view/);
 fireEvent.click(screen.getByRole('button',{name:'Show all 51 objects'}));
 expect(within(screen.getByRole('navigation',{name:'Reviewed Graph objects'})).getAllByRole('button',{name:/Use .* as context/})).toHaveLength(51);expect(screen.getByRole('button',{name:'Use entity-50 as context'})).toBeVisible();
});

it('includes an exact source passage even when object Graph discovery is unavailable',async()=>{
 vi.mocked(getNativeGraphObjects).mockRejectedValue(new Error('Object Graph unavailable'));
 const meta={source_artifact:{source_artifact_id:'source-8',source_classification:'dungeonbuddy.source:session_recap'},source_revision:{source_revision_id:'source-8-saved',content_sha256:'a'.repeat(64)},evidence_ref_ids:['evidence-8'],origin:null,navigation:{label:'Session 8 recap',kind:'recap' as const,campaign_id:'c1',session_id:'session-8',status:'available' as const,metadata_revision:'saved',origin_matches_current_metadata:true}};
 vi.mocked(getNativeSourceCatalog).mockResolvedValue({schema:'dmb_native_source_catalog_v1',scope:pin,catalogue:{space_id:'native',revision_id:'rev-a',source_authority_epoch:1,sources:[meta],complete:true},navigation_complete:true});
 vi.mocked(readNativeSource).mockResolvedValue({schema:'dmb_native_source_body_v1',scope:pin,source:{status:'available',source_artifact_id:'source-8',source_revision_id:'source-8-saved',body_text:'# First\nOne.\n# Second\nTwo.\n',body_sha256:'a'.repeat(64),evidence_ref_id:'evidence-8',source_authority_epoch:1},section_catalog:null,authored_recap_passages:[{section_id:'c'.repeat(64),evidence_ref_id:'published-8',byte_start:13,byte_end:27}]});
 const change=vi.fn();render(<SurfaceGraphReferenceInput worldId="quarry" value={[reference]} onChange={change}/>);
 fireEvent.click(screen.getByRole('button',{name:'@ Reference'}));await screen.findByRole('alert');
 fireEvent.click(screen.getByRole('button',{name:'Sources',exact:true}));fireEvent.click(await screen.findByRole('button',{name:/Session 8 recap/}));
 await screen.findByRole('option',{name:'Published passage 1'});
 expect(screen.queryByRole('button',{name:'Include source'})).toBeNull();
 fireEvent.change(screen.getByRole('combobox',{name:'Read passage'}),{target:{value:'c'.repeat(64)}});
 fireEvent.click(screen.getByRole('button',{name:'Include passage'}));
 expect(change).toHaveBeenCalledWith([reference,{schema:'dmb_authored_source_reference_v1',managed_world_id:'quarry',native_world_id:'native',binding_version:3,knowledge_revision:'rev-a',source_artifact_id:'source-8',source_revision_id:'source-8-saved',evidence_ref_id:'published-8',content_sha256:'a'.repeat(64),selection_kind:'section',section_id:'c'.repeat(64),label:'Session 8 recap'}]);
 expect(inspectNativeGraph).not.toHaveBeenCalled();expect(screen.queryByRole('combobox',{name:'Read passage'})).toBeNull();
});

it('uses the toolbar trigger with the existing picker and retains selected chips in the composer',async()=>{
 const host=document.createElement('span');document.body.append(host);const change=vi.fn();
 const view=render(<SurfaceGraphReferenceInput worldId="quarry" label="Composer references" value={[]} onChange={change} triggerHost={host}/>);
 const trigger=within(host).getByRole('button',{name:'@ Reference'});expect(trigger).toHaveTextContent('@');
 expect(screen.queryByRole('region',{name:'Composer references'})).toBeNull();expect(getNativeGraphObjects).not.toHaveBeenCalled();
 fireEvent.click(trigger);expect(await screen.findByRole('searchbox',{name:'Find an object'})).toBeVisible();
 expect(document.getElementById(trigger.getAttribute('aria-controls')!)).toContainElement(screen.getByRole('searchbox',{name:'Find an object'}));
 fireEvent.click(screen.getByRole('button',{name:'Use Fellinor as context'}));expect(change).toHaveBeenCalledWith([{...reference,node_id:'fellinor',label:'Fellinor'}]);
 fireEvent.click(trigger);expect(await screen.findByRole('searchbox',{name:'Find an object'})).toBeVisible();
 expect(getNativeGraphObjects).toHaveBeenCalledTimes(1);fireEvent.click(trigger);
 view.rerender(<SurfaceGraphReferenceInput worldId="quarry" label="Composer references" value={[reference]} onChange={change} triggerHost={host} disabled/>);
 expect(screen.getByRole('region',{name:'Composer references'})).toHaveTextContent('@Cedar box');expect(within(host).getByRole('button')).toBeDisabled();expect(screen.queryByRole('searchbox')).toBeNull();
 view.unmount();host.remove();
});
