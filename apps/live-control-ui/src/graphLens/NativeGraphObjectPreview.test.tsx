import {cleanup,fireEvent,render,screen,within} from '@testing-library/react';
import {afterEach,beforeAll,beforeEach,expect,it,vi} from 'vitest';
import {NativeGraphObjectPreview} from './NativeGraphObjectPreview';
import {SurfaceGraphReferenceInput} from '../surface/SurfaceGraphReferenceInput';
import {inspectCurrentWorldEntity,listWorkspacePageInventory,inspectNativeGraph,listWorldMechanicsAssociations,getNativeGraphObjects,getNativeSourceCatalog} from '../api/liveApi';
import type {AuthoredGraphReferenceV1} from '../api/types';
vi.mock('../api/liveApi',()=>({inspectCurrentWorldEntity:vi.fn(),inspectNativeGraph:vi.fn(),listWorldMechanicsAssociations:vi.fn(),getNativeGraphObjects:vi.fn(),getNativeSourceCatalog:vi.fn(),listWorkspacePageInventory:vi.fn().mockResolvedValue({records:[]})}));
const ref:AuthoredGraphReferenceV1={schema:'dmb_authored_graph_reference_v1',managed_world_id:'world',native_world_id:'native',binding_version:2,graph_revision:'captured',node_id:'ooze',label:'Ooze'};
const pin={managed_world_id:'world',native_world_id:'native',binding_version:2,revision_id:'captured',scope_mode:'world' as const,campaign_id:null};
beforeAll(()=>{
 Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value:function(this:HTMLDialogElement){this.setAttribute('open','');}});
 Object.defineProperty(HTMLDialogElement.prototype,'close',{configurable:true,value:function(this:HTMLDialogElement){this.removeAttribute('open');}});
});
afterEach(cleanup);beforeEach(()=>{vi.resetAllMocks();
 vi.mocked(listWorkspacePageInventory).mockRejectedValue(new Error("No saved page fixture."));
 vi.mocked(getNativeGraphObjects).mockResolvedValue({schema:'dmb_native_graph_objects_v1',scope:pin,identity:{space_id:pin.native_world_id,revision_id:pin.revision_id},objects:[{id:ref.node_id,names:[]}],connections:0,completeness:{status:'complete',reason:null}});
 vi.mocked(getNativeSourceCatalog).mockResolvedValue({schema:'dmb_native_source_catalog_v1',scope:pin,catalogue:{space_id:pin.native_world_id,revision_id:pin.revision_id,source_authority_epoch:1,sources:[],complete:true},navigation_complete:true});
vi.mocked(listWorldMechanicsAssociations).mockResolvedValue([]);vi.mocked(inspectNativeGraph).mockResolvedValue({schema:'dmb_native_graph_entity_v1',scope:pin,entity:{found:true,assertions:[],evidence:[],completeness:{status:'complete',reason:null}}});});
it.each([false,true])('closes the native dialog while connected (pending=%s)', pending => {
 const props = pending ? { current: { label: 'Ooze', worldId: 'world', nodeId: 'ooze' } } : { reference: ref };
 vi.mocked(inspectCurrentWorldEntity).mockImplementation(() => new Promise(() => {}));
 vi.mocked(inspectNativeGraph).mockImplementation(() => new Promise(() => {}));
 const onClose = vi.fn(() => view.unmount());
 const view = render(<NativeGraphObjectPreview {...props} onClose={onClose} />);
 const dialog = screen.getByRole('dialog');
 const close = vi.fn(() => dialog.isConnected);
 Object.defineProperty(dialog, 'close', { value: close });
 fireEvent.click(within(dialog).getByRole('button', { name: pending ? 'Close object' : 'Close object preview' }));
 expect(close).toHaveReturnedWith(true);
 expect(onClose).toHaveBeenCalledTimes(1);
});
it.each([false,true])('inspects selected surface/composer references without editing or submitting (readOnly=%s)',async readOnly=>{
 const change=vi.fn();render(<SurfaceGraphReferenceInput worldId="world" value={[ref]} onChange={change} readOnly={readOnly}/>);
 expect(inspectNativeGraph).not.toHaveBeenCalled();fireEvent.click(screen.getByRole('button',{name:'Inspect Ooze'}));
 const dialog=screen.getByRole('dialog',{name:'Object · Ooze'});
 const summary=await within(dialog).findByText('Linked statblocks');
 expect(listWorldMechanicsAssociations).not.toHaveBeenCalled();
 fireEvent.click(summary);
 await within(dialog).findByText('No statblock linked in this view.');
 expect(listWorldMechanicsAssociations).toHaveBeenCalledTimes(1);
 expect(inspectNativeGraph).toHaveBeenCalledWith(pin,{kind:'entity',entity_id:'ooze'},expect.any(AbortSignal));expect(change).not.toHaveBeenCalled();if(readOnly){expect(getNativeGraphObjects).not.toHaveBeenCalled();expect(getNativeSourceCatalog).not.toHaveBeenCalled();}
 fireEvent.click(within(dialog).getByRole('button',{name:'Close object preview'}));expect(screen.queryByRole('dialog')).toBeNull();expect(screen.getByRole('button',{name:'Inspect Ooze'})).toBeVisible();
});
it.each([
 ['native_inspection_entity_unavailable','This object is unavailable in the selected revision.'],
 [undefined,'Buddy couldn’t open this version of the object.'],
])('keeps pinned failures local without displaying diagnostic details (%s)', async (code, message) => {
 const error = Object.assign(new Error('private diagnostic'), {code});
 vi.mocked(inspectNativeGraph).mockRejectedValueOnce(error);
 render(<NativeGraphObjectPreview reference={ref} onClose={vi.fn()} />);
 expect(await screen.findByRole('alert')).toHaveTextContent(message!);
 expect(screen.queryByText(error.message)).toBeNull();
 expect(inspectCurrentWorldEntity).not.toHaveBeenCalled();
});
it('fails closed on a changed inspection pin and retries without changing the reference',async()=>{
 vi.mocked(inspectNativeGraph).mockResolvedValueOnce({schema:'dmb_native_graph_entity_v1',scope:{...pin,revision_id:'latest'},entity:{found:true,assertions:[],evidence:[],completeness:{status:'complete',reason:null}}});
 render(<SurfaceGraphReferenceInput worldId="world" value={[ref]} onChange={vi.fn()} readOnly/>);fireEvent.click(screen.getByRole('button',{name:'Inspect Ooze'}));expect(await screen.findByRole('alert')).toHaveTextContent('did not match');expect(listWorldMechanicsAssociations).not.toHaveBeenCalled();fireEvent.click(screen.getByRole('button',{name:'Retry object preview'}));await screen.findByText('Linked statblocks');
});

it('retains the popup across equivalent reference hydration, and closes it on selection removal',async()=>{
 const view=render(<SurfaceGraphReferenceInput worldId="world" value={[ref]} onChange={vi.fn()} readOnly/>);fireEvent.click(screen.getByRole('button',{name:'Inspect Ooze'}));await screen.findByText('Linked statblocks');
 view.rerender(<SurfaceGraphReferenceInput worldId="world" value={[{...ref}]} onChange={vi.fn()} readOnly/>);expect(screen.getByRole('dialog',{name:'Object · Ooze'})).toBeVisible();expect(inspectNativeGraph).toHaveBeenCalledTimes(1);
 view.rerender(<SurfaceGraphReferenceInput worldId="world" value={[]} onChange={vi.fn()} readOnly/>);expect(screen.queryByRole('dialog')).toBeNull();
 view.rerender(<SurfaceGraphReferenceInput worldId="world" value={[ref]} onChange={vi.fn()} readOnly/>);expect(screen.queryByRole('dialog')).toBeNull();
});

it('uses the selected object label for its own records without a whole catalogue read',async()=>{
 vi.mocked(inspectNativeGraph).mockResolvedValueOnce({schema:'dmb_native_graph_entity_v1',scope:pin,entity:{found:true,assertions:[{assertion_id:'name',subject_entity_id:'ooze',predicate:'dnd5e:name',value:{kind:'literal',value:'Ooze'},metadata:{scope:[],visibility:{kind:'public'},epistemic_basis:'asserted',claim_mode:'fact',standing:'provisional',evidence_ref_ids:[],temporal_scope:null,domain_metadata:[]}}],evidence:[],completeness:{status:'complete',reason:null}}});
 render(<SurfaceGraphReferenceInput worldId="world" value={[ref]} onChange={vi.fn()} readOnly/>);fireEvent.click(screen.getByRole('button',{name:'Inspect Ooze'}));expect(await screen.findByText('Ooze · name: Ooze')).toBeInTheDocument();expect(getNativeGraphObjects).not.toHaveBeenCalled();expect(getNativeSourceCatalog).not.toHaveBeenCalled();
});

it('ignores a queued close event when the preview is already open again', async () => {
 render(<SurfaceGraphReferenceInput worldId="world" value={[ref]} onChange={vi.fn()}/>);
 fireEvent.click(screen.getByRole('button',{name:'Inspect Ooze'}));
 const dialog = screen.getByRole('dialog',{name:'Object · Ooze'});
 await within(dialog).findByText("Linked statblocks");
 fireEvent(dialog,new Event('close'));
 expect(dialog).toBeVisible();
 fireEvent.click(within(dialog).getByRole('button',{name:'Close object preview'}));
 expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});
