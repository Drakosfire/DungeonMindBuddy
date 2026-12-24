import {requestImageLibrary} from './useToolboxImages';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MediaImageWizard, type ImageGenerationPort } from './MediaImageWizard';
import * as guestSession from '../guestWorld/guestBuildSession';
const selectedWorld = vi.hoisted(() => ({ worldId: undefined as string | undefined }));
vi.mock('../selectedWorld/SelectedWorldContext', async importOriginal => {
  const actual = await importOriginal<typeof import('../selectedWorld/SelectedWorldContext')>();
  return {
    ...actual,
    useSelectedWorld: () => selectedWorld.worldId
      ? { kind: 'managed', worldId: selectedWorld.worldId }
      : actual.useSelectedWorld(),
  };
});
const tourImage=vi.hoisted(()=>({inspect:vi.fn(),generated:vi.fn(),placed:vi.fn(),captureScope:()=>null}));
vi.mock('../guidedTour/ImageObservations',()=>({useTourImage:()=>tourImage}));
const createUrlDescriptor = Object.getOwnPropertyDescriptor(URL, 'createObjectURL');
const revokeUrlDescriptor = Object.getOwnPropertyDescriptor(URL, 'revokeObjectURL');
beforeEach(() => {
  Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: vi.fn(() => 'blob:original-image') });
  Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: vi.fn() });
});
afterEach(() => {
  cleanup();
  selectedWorld.worldId = undefined;
  for (const [key, descriptor] of [['createObjectURL', createUrlDescriptor], ['revokeObjectURL', revokeUrlDescriptor]] as const) {
    if (descriptor) Object.defineProperty(URL, key, descriptor); else Reflect.deleteProperty(URL, key);
  }
});
beforeEach(()=>{tourImage.inspect.mockClear();tourImage.generated.mockClear();tourImage.placed.mockClear();});
const createPort = (): ImageGenerationPort => ({ capabilities: vi.fn().mockResolvedValue({ configured: true, library_ready: true, storage_configured: true, models: [
  { id: 'flux-2-pro', label: 'FLUX 2 Pro', formats: ['png', 'jpeg'], controls: ['seed'] },
  { id: 'gpt-image-1.5', label: 'GPT Image 1.5', formats: ['png', 'jpeg', 'webp'], controls: ['quality', 'background'] },
] }), list: vi.fn().mockResolvedValue({ items: [] }), get: vi.fn(), save: vi.fn().mockResolvedValue({ asset_id: 'asset-1', state: 'ready', delivery_url: 'https://imagedelivery.net/test/asset-1/public' }), generate: vi.fn().mockResolvedValue({ images: [{ data_url: 'data:image/png;base64,iVBORw0KGgo=', media_type: 'image/png', asset_id: 'asset-1', state: 'staged' }], prompt: 'Edge', model: 'flux-2-pro' }) });

it('keeps unsupported catalog, public save and image editing out of guest Studio', async () => {
  const guest = vi.spyOn(guestSession, 'guestBuildActive').mockReturnValue(true);
  const api = createPort(); api.catalog = vi.fn();
  await settings(api);
  expect(screen.queryByText('Explore the fal model catalog')).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Generate image' }));
  await screen.findByRole('link', { name: 'Download image' });
  expect(screen.queryByRole('button', { name: 'Save image' })).not.toBeInTheDocument();
  expect(screen.queryByText("Visual reading trace")).not.toBeInTheDocument();
  expect(api.catalog).not.toHaveBeenCalled();
  guest.mockRestore();
});
async function settings(api: ImageGenerationPort) {
  render(<MediaImageWizard onClose={() => {}} port={api} />);
  fireEvent.change(screen.getByRole('textbox', { name: /What would you like/ }), { target: { value: 'Edge' } });

  await waitFor(() => expect(screen.getByRole('button', {name: 'Generate image'})).toBeEnabled());
  fireEvent.click(screen.getByText('Details', {exact: true}));
}
describe('MediaImageWizard', () => {
  it('opens the current World library directly without generating an image', async () => {
    const api = createPort();
    selectedWorld.worldId = 'elderwyld';
    render(<MediaImageWizard onClose={() => {}} initialView="library" port={api} />);
    expect(screen.getByRole('region', { name: 'Image library' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Image library' })).toHaveFocus();
    await waitFor(() => expect(api.list).toHaveBeenCalledExactlyOnceWith('', 'elderwyld'));
    fireEvent.keyDown(screen.getByRole('tab', { name: 'Image library' }), { key: 'ArrowRight' });
    expect(screen.getByRole('tab', { name: 'Generation', selected: true })).toHaveFocus();
    expect(screen.getByRole('tabpanel', { name: 'Generation' })).toBeVisible();
    expect(api.generate).not.toHaveBeenCalled();
  });
  it('submits only explicit Generate with model-supported controls', async () => {
    const api = createPort(); await settings(api);
    expect(api.generate).not.toHaveBeenCalled();expect(tourImage.generated).not.toHaveBeenCalled();
    expect(screen.getByLabelText(/Seed/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Model'), { target: { value: 'gpt-image-1.5' } });
    expect(screen.queryByLabelText(/Seed/)).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Quality'), { target: { value: 'low' } });
    fireEvent.click(screen.getByRole('button', { name: 'Generate image' }));
    await screen.findByRole('link', { name: 'Download image' });
    const preview = screen.getByRole('figure');
    fireEvent.click(screen.getByRole('tab', {name: 'Image library'}));
    expect(preview).not.toBeVisible();
    fireEvent.click(screen.getByRole('tab', {name: 'Generation'}));
    expect(preview).toBeVisible();
    expect(api.generate).toHaveBeenCalledTimes(1);expect(tourImage.generated).toHaveBeenCalledExactlyOnceWith(['asset-1'],'flux-2-pro',null);
    expect(api.generate).toHaveBeenCalledWith(expect.objectContaining({ options: { quality: 'low', background: 'auto', output_format: 'png' } }));
  });
  it('blocks duplicate submission and retains preview after failure', async () => {
    const api = createPort(); await settings(api);
    fireEvent.click(screen.getByRole('button', { name: 'Generate image' }));
    await screen.findByRole('link', { name: 'Download image' });
    let reject!: (error: Error) => void;
    vi.mocked(api.generate).mockImplementationOnce(() => new Promise((_resolve, fail) => { reject = fail; }));
    const button = screen.getByRole('button', { name: 'Generate another image' });
    fireEvent.click(button); fireEvent.click(button);
    expect(api.generate).toHaveBeenCalledTimes(2);
    expect(screen.getByRole('button', { name: 'Close image studio' })).toBeDisabled();
    reject(new Error('Provider unavailable'));
    await screen.findByRole('alert');
    expect(screen.getByRole('link', { name: 'Download image' })).toBeInTheDocument();
    expect(api.generate).toHaveBeenCalledTimes(2);
  });
  it('saves once and reopens from the library without generation', async () => {
    const api = createPort(); await settings(api);
    fireEvent.click(screen.getByRole('button', { name: 'Generate image' }));
    await screen.findByRole('button', { name: 'Save image' });
    fireEvent.click(screen.getByRole('button', { name: 'Save image' }));
    await screen.findByText('Saved to CDN');
    expect(api.save).toHaveBeenCalledWith('asset-1');
    const record = { asset_id: 'asset-1', state: 'ready', mime_type: 'image/png', data_url: 'data:image/png;base64,original', delivery_url: 'https://imagedelivery.net/test/asset-1/public', created_at: '2026-10-16T00:00:00Z', provenance: { prompt: 'Saved swamp', model: 'flux-2-pro', settings: { width: 1536, height: 1024, options: { seed: 42, output_format: 'png' } } } };
    vi.mocked(api.list).mockResolvedValue({ items: [record] });
    vi.mocked(api.get).mockResolvedValue(record);
    fireEvent.click(screen.getByRole('tab', { name: 'Image library' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Saved swamp · Saved' }));
    await screen.findByAltText('Saved swamp');
    expect(api.generate).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByText('Details', {exact: true}));
    expect(screen.getByLabelText(/Seed/)).toHaveValue('42');
    expect(screen.getByLabelText('Shape')).toHaveValue('1536x1024');
  });
  it('retains the preview and reconciles an uncertain Save without regenerating', async () => {
    const api = createPort(); await settings(api);
    fireEvent.click(screen.getByRole('button', { name: 'Generate image' }));
    await screen.findByRole('button', { name: 'Save image' });
    vi.mocked(api.save).mockRejectedValue(new Error('Outcome unknown'));
    vi.mocked(api.get).mockResolvedValue({ asset_id: 'asset-1', state: 'unknown', mime_type: 'image/png', created_at: '', provenance: {} });
    fireEvent.click(screen.getByRole('button', { name: 'Save image' }));
    await screen.findByRole('button', { name: 'Check Save status' });
    expect(screen.getByRole('link', { name: 'Download image' })).toBeInTheDocument();
    expect(api.generate).toHaveBeenCalledTimes(1);
    expect(api.save).toHaveBeenCalledTimes(1);
    expect(api.get).toHaveBeenCalledWith('asset-1');
  });
  it('rejects invalid seed without a call', async () => {
    const api = createPort(); await settings(api);
    fireEvent.change(screen.getByLabelText(/Seed/), { target: { value: '-3' } });
    fireEvent.click(screen.getByRole('button', { name: 'Generate image' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Seed must be');
    expect(api.generate).not.toHaveBeenCalled();
  });
  it('uses the server default and keeps provider discovery explicit and non-generating', async () => {
    const api = createPort();
    vi.mocked(api.capabilities).mockResolvedValue({ configured: true, library_ready: true, storage_configured: true, default_model_id: 'gpt-image-2.5-flare', models: [
      { id: 'gpt-image-2.5-flare', label: 'Flare', formats: ['png','jpeg','webp'], controls: ['quality','background'] },
      { id: 'seedream-v5-pro', label: 'Seedream', formats: ['png','jpeg'], controls: [] },
    ] });
    api.catalog = vi.fn().mockResolvedValue({ models: [
      { endpoint_id: 'bytedance/seedream/v5/pro/text-to-image', metadata: { display_name: 'Remote Seedream' }, executable_model: 'seedream-v5-pro', selectable: true },
      { endpoint_id: 'future/model', metadata: { display_name: 'Future Model' }, executable_model: null, selectable: false },
    ], next_cursor: 'next', has_more: true, fetched_at: '2026-10-17T20:00:00Z' });
    render(<MediaImageWizard onClose={() => {}} initialPrompt="Map of Edge" port={api} />);

    fireEvent.click(screen.getByText('Details', {exact: true}));
    await screen.findByRole('option', { name: 'Flare' });
    expect(screen.getByLabelText('Model')).toHaveValue('gpt-image-2.5-flare');
    expect(api.catalog).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('Explore the fal model catalog'));
    fireEvent.click(screen.getByRole('button', { name: 'Load catalog' }));
    await screen.findByText('Remote Seedream');
    expect(screen.getByText('Not supported by this studio')).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'Use this model' })).toHaveLength(1);
    fireEvent.change(screen.getByLabelText('Format'), { target: { value: 'webp' } });
    fireEvent.click(screen.getByRole('button', { name: 'Use this model' }));
    expect(screen.getByLabelText('Model')).toHaveValue('seedream-v5-pro');
    expect(screen.getByLabelText('Format')).toHaveValue('png');
    expect(screen.queryByLabelText('Quality')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'More models' }));
    await screen.findByText('Remote Seedream');
    expect(api.catalog).toHaveBeenLastCalledWith('next');
    expect(api.generate).not.toHaveBeenCalled();
  });

  it('keeps a selected model and prompt usable when catalog discovery fails', async () => {
    const api = createPort(); api.catalog = vi.fn().mockRejectedValue(new Error('Catalog unavailable'));
    await settings(api);
    fireEvent.click(screen.getByText('Explore the fal model catalog'));
    fireEvent.click(screen.getByRole('button', { name: 'Load catalog' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Catalog unavailable');
    expect(screen.getByLabelText('Model')).toHaveValue('flux-2-pro');
    expect(screen.getByRole('button', { name: 'Generate image' })).toBeEnabled();
    expect(api.generate).not.toHaveBeenCalled();
  });

  it('collapses during generation and retains its completed image without another call', async () => {
    const api=createPort();let finish!: (value: any)=>void;
    vi.mocked(api.generate).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
    await settings(api);fireEvent.click(screen.getByRole('button',{name:'Generate image'}));
    fireEvent.click(screen.getByRole('button',{name:'Collapse image studio'}));
    expect(screen.queryByRole('button',{name:'Generate image'})).not.toBeInTheDocument();
    expect(screen.getByRole('button',{name:'Expand image studio'})).toBeEnabled();
    await act(async()=>finish({images:[{data_url:'data:image/png;base64,original',media_type:'image/png',asset_id:'asset-1',state:'staged'}],prompt:'Edge',model:'flux-2-pro'}));
    expect(screen.getByText('Image ready')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button',{name:'Expand image studio'}));
    expect(await screen.findByRole('link',{name:'Download image'})).toHaveAttribute('href','blob:original-image');
    expect(api.generate).toHaveBeenCalledTimes(1);
  });

  it('exposes Map framing and sends explicit purpose without rewriting the authored prompt',async()=>{
    const api=createPort();const caps=await api.capabilities();
    vi.mocked(api.capabilities).mockResolvedValue({...caps,map_framing:'Top-down orthographic map framing.'});
    await settings(api);
    fireEvent.change(screen.getByLabelText('Image purpose'),{target:{value:'map'}});
    expect(screen.getByText('Map framing added to your prompt')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button',{name:'Generate image'}));
    await screen.findByRole('link',{name:'Download image'});
    expect(api.generate).toHaveBeenCalledWith(expect.objectContaining({purpose:'map',prompt:'Edge'}));
    expect(screen.getByText(/DungeonBuddy’s configured fal account/)).toBeInTheDocument();
  });

  it('keeps placement errors inside studio and cancellation prevents a late placement',async()=>{
    const api=createPort();let signal:AbortSignal|undefined;
    const choose=vi.fn((_image,_result,placement)=>{signal=placement.signal;return new Promise<void>((_resolve,reject)=>placement.signal.addEventListener('abort',()=>reject(new DOMException('Cancelled','AbortError'))));});
    render(<MediaImageWizard initialPrompt="Edge" onClose={()=>{}} onChoose={choose} port={api}/>);

    fireEvent.click(await screen.findByRole('button',{name:'Generate image'}));
    fireEvent.click(await screen.findByRole('button',{name:'Save image'}));
    fireEvent.click(await screen.findByRole('button',{name:'Place on page'}));
    expect(screen.getByRole('button',{name:'Cancel placement'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button',{name:'Cancel placement'}));
    await waitFor(()=>expect(signal?.aborted).toBe(true));
    expect(choose).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('link',{name:'Download image'})).toBeInTheDocument();
    expect(api.generate).toHaveBeenCalledTimes(1);
  });

  it('browses library while generating and announces completion without stealing selection', async () => {
    const api = createPort();
    const old = { asset_id: 'old', state: 'ready', mime_type: 'image/png', delivery_url: 'https://imagedelivery.net/test/old/public', created_at: '2026-10-16', provenance: { prompt: 'Earlier image' } };
    const fresh = { asset_id: 'new', state: 'staged', mime_type: 'image/png', data_url: 'data:image/png;base64,new', created_at: '2026-10-17', provenance: { prompt: 'Edge' } };
    vi.mocked(api.list).mockResolvedValue({ items: [old] });
    vi.mocked(api.get).mockImplementation(async id => id === 'old' ? old : fresh);
    let finish!: (value: any) => void;
    vi.mocked(api.generate).mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }));
    await settings(api);
    expect(screen.queryByRole('navigation', { name: 'Image creation steps' })).not.toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: /What would you like/ })).toBeInTheDocument();
    expect(screen.getByLabelText('Model')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Generate image' }));
    expect(screen.getByRole('tab', { name: 'Image library' })).toBeEnabled();
    fireEvent.click(screen.getByRole('tab', { name: 'Image library' }));
    const card = await screen.findByRole('button', { name: 'Earlier image · Saved' });
    expect(card.querySelector('img')).toHaveAttribute('src', old.delivery_url);
    fireEvent.click(card);
    await screen.findByAltText('Earlier image');
    vi.mocked(api.list).mockResolvedValue({ items: [fresh, old] });
    await act(async () => finish({ images: [{ asset_id: 'new', state: 'staged', data_url: fresh.data_url, media_type: 'image/png' }], prompt: 'Edge', model: 'flux-2-pro' }));
    expect(screen.getByAltText('Earlier image')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Open generated image in library' }));
    await screen.findByAltText('Edge');
    expect(api.get).toHaveBeenCalledWith('new');
    expect(api.generate).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByText('Details', {exact: true}));
    expect(screen.getByRole('textbox', { name: /What would you like/ })).toHaveValue('Edge');
  });

  it('reads private staged thumbnails through the port without generation or upload', async () => {
    const api = createPort();
    vi.mocked(api.list).mockResolvedValue({ items: [{ asset_id: 'private', state: 'staged', mime_type: 'image/png', created_at: '', provenance: { prompt: 'Private map' } }] });
    vi.mocked(api.get).mockResolvedValue({ asset_id: 'private', state: 'staged', mime_type: 'image/png', data_url: 'data:image/png;base64,private', created_at: '', provenance: { prompt: 'Private map' } });
    await settings(api);
    fireEvent.click(screen.getByRole('tab', { name: 'Image library' }));
    const card = await screen.findByRole('button', { name: 'Private map · Not yet on CDN' });
    await waitFor(() => expect(card.querySelector('img')).toHaveAttribute('src', 'data:image/png;base64,private'));
    expect(api.generate).not.toHaveBeenCalled();
    expect(api.save).not.toHaveBeenCalled();
  });

});

 it.each(['map','illustration'] as const)('uses explicit %s purpose and preserves manual override',async(purpose)=>{
  const api=createPort();
  vi.mocked(api.capabilities).mockResolvedValue({configured:true,library_ready:true,storage_configured:true,map_framing:'Overhead map',models:[{id:'model',label:'Model',formats:['png'],controls:[]}]});
  render(<MediaImageWizard initialPrompt='A town' initialPurpose={purpose} onClose={()=>{}} port={api}/>);
  await screen.findByRole('option',{name:'Model'});
  expect(screen.getByLabelText('Image purpose')).toHaveValue(purpose);
  expect(api.generate).not.toHaveBeenCalled();
  const override=purpose==='map'?'illustration':'map';
  fireEvent.change(screen.getByLabelText('Image purpose'),{target:{value:override}});
  fireEvent.click(screen.getByRole('button',{name:'Generate image'}));
  await waitFor(()=>expect(api.generate).toHaveBeenCalledWith(expect.objectContaining({purpose:override})));
 });

it('keeps preview and explicit Save usable when original download metadata conflicts', async () => {
  const api = createPort();
  vi.mocked(api.generate).mockResolvedValue({
    images: [{ data_url: 'data:image/jpeg;base64,AA==', media_type: 'image/png', asset_id: 'asset-1', state: 'staged' }],
    prompt: 'Edge', model: 'flux-2-pro',
  });
  await settings(api);
  fireEvent.click(screen.getByRole('button', { name: 'Generate image' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('could not be prepared for download');
  expect(screen.getByAltText('Edge')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Save image' })).toBeEnabled();
  expect(screen.queryByRole('link', { name: 'Download image' })).not.toBeInTheDocument();
  expect(api.save).not.toHaveBeenCalled();
});

it.each(['click','drag'] as const)('places staged artwork by %s without public Save', async mode => {
 const api=createPort(); const choose=vi.fn(async()=>{});
 render(<MediaImageWizard initialPrompt="Edge" onClose={()=>{}} onChoose={choose} port={api}/>);
 fireEvent.click(await screen.findByRole('button',{name:'Generate image'}));
 const button=await screen.findByRole('button',{name:'Place on page'});
 if(mode==='click') fireEvent.click(button);
 else {
  const setData=vi.fn();fireEvent.dragStart(screen.getByAltText('Edge'),{dataTransfer:{clearData:vi.fn(),setData}});
  expect(setData).toHaveBeenCalledExactlyOnceWith('application/x-dmb-media','asset-1');
 }
 await waitFor(()=>expect(choose).toHaveBeenCalledOnce());
 expect(choose).toHaveBeenCalledWith(expect.objectContaining({state:'staged'}),expect.anything(),expect.objectContaining({mode}));
 expect(api.save).not.toHaveBeenCalled();
});

it('reports actual capability readiness without running generation or requiring prompt text',async()=>{
 const api=createPort();const mounted=render(<MediaImageWizard onClose={()=>{}} port={api}/>);
 await waitFor(()=>expect(tourImage.inspect).toHaveBeenLastCalledWith(expect.objectContaining({status:'pending',reason:expect.stringContaining('Generate an image')})));
 expect(api.generate).not.toHaveBeenCalled();mounted.unmount();expect(tourImage.inspect).toHaveBeenLastCalledWith(null);
});
it.each([{configured:false,library_ready:true,reason:'fal credential'},{configured:true,library_ready:false,reason:'library'}])('reports unavailable capability $reason without generation',async({configured,library_ready,reason})=>{
 const api=createPort();vi.mocked(api.capabilities).mockResolvedValue({configured,library_ready,storage_configured:false,models:[{id:'model',label:'Model',formats:['png'],controls:[]}]});
 render(<MediaImageWizard onClose={()=>{}} port={api}/>);
 await waitFor(()=>expect(tourImage.inspect).toHaveBeenLastCalledWith({status:'unavailable',reason:expect.stringContaining(reason)}));expect(api.generate).not.toHaveBeenCalled();
});
it('reports a real capability read error as failed',async()=>{
 const api=createPort();vi.mocked(api.capabilities).mockRejectedValue(new Error('Capability read failed.'));
 render(<MediaImageWizard onClose={()=>{}} port={api}/>);
 await waitFor(()=>expect(tourImage.inspect).toHaveBeenLastCalledWith({status:'failed',reason:'Capability read failed.'}));expect(api.generate).not.toHaveBeenCalled();
});

it('does not add a guidance launcher outside the existing tour context',async()=>{
 const api=createPort();await settings(api);expect(screen.queryByRole('button',{name:'Open guided journey'})).not.toBeInTheDocument();expect(api.generate).not.toHaveBeenCalled();
});

it('names the actual document placement control in its block instructions', async()=>{
  const api=createPort();
  render(<MediaImageWizard initialPrompt="Village" placeAfterBlock chooseLabel="Place in Plan" onClose={()=>{}} onChoose={()=>{}} port={api}/>);
  await waitFor(()=>expect(screen.getByRole('button',{name:'Generate image'})).toBeEnabled());
  fireEvent.click(screen.getByRole('button',{name:'Generate image'}));
  expect(await screen.findByRole('button',{name:'Place in Plan'})).toBeInTheDocument();
  expect(screen.queryByText(/click a block/)).not.toBeInTheDocument();
  expect(screen.getByRole('toolbar', {name:'Image Studio controls'})).toContainElement(screen.getByRole('button',{name:'Place in Plan'}));
  expect(screen.queryByRole('button',{name:'Place on page'})).not.toBeInTheDocument();
});

 it('requires explicit media Save before portrait selection, without page placement or Plan observations',async()=>{
   const api=createPort(),choose=vi.fn();
   render(<MediaImageWizard selectionOnly requireSaved chooseLabel="Use as portrait" initialPrompt="Ooze portrait" port={api} onClose={()=>{}} onChoose={choose}/>);
   fireEvent.click(screen.getByText('Details', {exact:true}));
   await screen.findByRole('option',{name:'FLUX 2 Pro'});
   expect(api.generate).not.toHaveBeenCalled();
   fireEvent.click(screen.getByRole('button',{name:'Generate image'}));
   const use=await screen.findByRole('button',{name:'Use as portrait'});
   expect(use).toBeDisabled();expect(screen.queryByText(/Save the page/)).toBeNull();
   expect(screen.getByRole('img',{name:'Edge'})).toHaveAttribute('draggable','false');
   fireEvent.click(use);expect(choose).not.toHaveBeenCalled();
   fireEvent.click(screen.getByRole('button',{name:'Save image'}));
   await waitFor(()=>expect(use).toBeEnabled());fireEvent.click(use);
   await waitFor(()=>expect(choose).toHaveBeenCalledTimes(1));
   expect(choose.mock.calls[0][0]).toMatchObject({asset_id:'asset-1',state:'ready'});
   expect(api.save).toHaveBeenCalledTimes(1);expect(api.generate).toHaveBeenCalledTimes(1);
   expect(tourImage.generated).not.toHaveBeenCalled();expect(tourImage.placed).not.toHaveBeenCalled();
 });

it('chooses a ready library portrait without generating or uploading again and retains selection failure',async()=>{
 const api=createPort(),choose=vi.fn().mockRejectedValueOnce(new Error('Recovery storage unavailable'));
 const record={asset_id:'asset-1',state:'ready',mime_type:'image/png',data_url:'data:image/png;base64,original',delivery_url:'https://imagedelivery.net/test/asset-1/public',created_at:'2026-11-08T00:00:00Z',provenance:{prompt:'Saved ooze'}};
 vi.mocked(api.list).mockResolvedValue({items:[record]});vi.mocked(api.get).mockResolvedValue(record);
 render(<MediaImageWizard selectionOnly requireSaved chooseLabel="Use as portrait" port={api} onClose={()=>{}} onChoose={choose}/>);
 await screen.findByRole('option',{name:'FLUX 2 Pro'});
 fireEvent.click(screen.getByRole('tab',{name:'Image library'}));fireEvent.click(await screen.findByRole('button',{name:'Saved ooze · Saved'}));
 fireEvent.click(await screen.findByRole('button',{name:'Use as portrait'}));
 expect(await screen.findByRole('alert')).toHaveTextContent('Recovery storage unavailable');
 expect(screen.getByRole('img',{name:'Saved ooze'})).toBeInTheDocument();
 expect(api.generate).not.toHaveBeenCalled();expect(api.save).not.toHaveBeenCalled();
 choose.mockResolvedValueOnce(undefined);fireEvent.click(screen.getByRole('button',{name:'Use as portrait'}));
 await waitFor(()=>expect(choose).toHaveBeenCalledTimes(2));
});


it('edits the prompt beside the rendered image and regenerates once from the toolbar', async () => {
 const api=createPort(); await settings(api);
 fireEvent.click(screen.getByRole('button',{name:'Generate image'}));
 await screen.findByRole('img',{name:'Edge'});
 expect(screen.queryByRole('button',{name:'Create image'})).not.toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'Open generated image in library'})).not.toBeInTheDocument();
 expect(screen.queryByText(/Drag the retained image/)).not.toBeInTheDocument();
 fireEvent.change(screen.getByRole('textbox',{name:'What would you like to see?'}),{target:{value:'A lantern-lit courtyard'}});
 vi.mocked(api.generate).mockResolvedValueOnce({images:[{data_url:'data:image/png;base64,AA==',media_type:'image/png',asset_id:'asset-2',state:'staged'}],prompt:'A lantern-lit courtyard',model:'flux-2-pro'});
 const generate=screen.getByRole('button',{name:'Generate another image'});
 expect(screen.getByRole('toolbar',{name:'Image Studio controls'})).toContainElement(generate);
 fireEvent.click(generate);
 await screen.findByRole('img',{name:'A lantern-lit courtyard'});
 expect(api.generate).toHaveBeenCalledTimes(2);
 expect(api.generate).toHaveBeenLastCalledWith(expect.objectContaining({prompt:'A lantern-lit courtyard'}));
 expect(api.save).not.toHaveBeenCalled();
});

it('escapes a clipping conversation host and keeps technical copy collapsed', async () => {
 const api=createPort(); const host=document.createElement('div'); host.style.overflow='hidden';document.body.appendChild(host);
 try {
  const mounted=render(<MediaImageWizard onClose={()=>{}} initialPrompt="Courtyard" port={api}/>,{container:host});
  await waitFor(()=>expect(screen.getByRole('button',{name:'Generate image'})).toBeEnabled());
  const studio=screen.getByRole('region',{name:'Create an image'});
  expect(host).not.toContainElement(studio);
  expect(studio.parentElement).toHaveClass('media-image-wizard-overlay');
  expect(screen.getByText('Details',{exact:true}).closest('details')).not.toHaveAttribute('open');
  expect(screen.getByText(/Generation is billed/).closest('details')).toBe(screen.getByText('Details',{exact:true}).closest('details'));
  expect(screen.getByRole('tab',{name:'Image library'})).toHaveAttribute('aria-selected','false');
  expect(screen.getByRole('tab',{name:'Generation'})).toHaveAttribute('aria-selected','true');
  mounted.unmount();expect(document.querySelector('.media-image-wizard-overlay')).toBeNull();
 } finally {host.remove();}
});


it('clears private saved artwork and its generation settings on a World switch', async () => {
  selectedWorld.worldId = 'first';
  const api = createPort();
  const saved = {
    asset_id: 'private', state: 'ready', mime_type: 'image/png', created_at: '',
    delivery_url: 'https://imagedelivery.net/test/private/public',
    provenance: { prompt: 'Private map', settings: { purpose: 'map' } },
  };
  vi.mocked(api.list).mockResolvedValue({ items: [saved] });
  vi.mocked(api.get).mockResolvedValue(saved);
  const { rerender } = render(<MediaImageWizard onClose={() => {}} port={api} />);
  await screen.findByRole('option', { name: 'FLUX 2 Pro' });
  fireEvent.click(screen.getByRole('tab', { name: 'Image library' }));
  const card = await screen.findByRole('button', { name: 'Private map · Saved' });
  expect(card.querySelector('img')).toHaveAttribute('src', saved.delivery_url);
  fireEvent.click(card);
  await screen.findByAltText('Private map');

  selectedWorld.worldId = 'second';
  rerender(<MediaImageWizard onClose={() => {}} port={api} />);
  expect(screen.queryByAltText('Private map')).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Private map · Saved' })).not.toBeInTheDocument();
  expect(screen.getByRole('textbox', { name: /What would you like/ })).toHaveValue('');
  expect(screen.getByLabelText('Image purpose')).toHaveValue('illustration');
  await waitFor(() => expect(api.capabilities).toHaveBeenCalledWith('second'));
});

it.each(["image", "map"])("uploads a private %s and offers placement without generation", async kind => {
  const api = createPort();
  selectedWorld.worldId = "test-world";
  const record = { asset_id: "uploaded", state: "staged", mime_type: "image/png", provenance: { origin: "import" } };
  api.upload = vi.fn().mockResolvedValue(record);
  // A delayed index refresh must not block the newly acknowledged asset.
  vi.mocked(api.list).mockResolvedValueOnce({items: []}).mockImplementation(() => new Promise(() => {}));
  vi.mocked(api.get).mockResolvedValue({ ...record, created_at: "", data_url: "data:image/png;base64,AAAA" });
  vi.mocked(api.capabilities).mockResolvedValue({ configured: false, library_ready: true, storage_configured: false, models: [] });
  const choose = vi.fn();
  render(<MediaImageWizard initialView="library" onClose={() => {}} onChoose={choose} port={api} />);
  const label = "Upload " + kind;
  await waitFor(() => expect(screen.getByRole("button", {name: label})).toBeEnabled());
  const file = new File(["bytes"], "map.png", {type: "image/png"});
  fireEvent.change(screen.getByLabelText(label), {target: {files: [file]}});
  const uploaded = await screen.findByRole("button", {name: "Image · Private"});
  await waitFor(() => expect(uploaded).toBeEnabled());
  expect(api.list).toHaveBeenCalledTimes(2);
  fireEvent.click(uploaded);
  fireEvent.click(await screen.findByRole("button", {name: "Place on page"}));
  expect(api.upload).toHaveBeenCalledWith("test-world", file, kind === "map", expect.any(AbortSignal));
  expect(choose.mock.calls[0][0].asset_id).toBe("uploaded");
  expect(api.generate).not.toHaveBeenCalled();
  expect(api.save).not.toHaveBeenCalled();
});

it("keeps the library usable after an upload fails", async () => {
  const api = createPort();
  selectedWorld.worldId = "test-world";
  api.upload = vi.fn().mockRejectedValue(new Error("Choose a smaller image."));
  render(<MediaImageWizard initialView="library" onClose={() => {}} port={api} />);
  await waitFor(() => expect(screen.getByRole("button", {name: "Upload map"})).toBeEnabled());
  fireEvent.change(screen.getByLabelText("Upload map"), {target: {files: [new File([], "map.png")]}});
  expect(await screen.findByRole("alert")).toHaveTextContent("Choose a smaller image.");
  expect(screen.getByRole("button", {name: "Upload map"})).toBeEnabled();
  expect(api.get).not.toHaveBeenCalled();
});

it("hides private uploads from guests", async () => {
  const guest = vi.spyOn(guestSession, "guestBuildActive").mockReturnValue(true);
  try {
    selectedWorld.worldId = "guest";
    const api = createPort();
    api.upload = vi.fn();
    render(<MediaImageWizard initialView="library" onClose={() => {}} port={api} />);
    await screen.findByText("No images yet.");
    expect(screen.queryByRole("button", {name: /Upload/})).toBeNull();
  } finally { guest.mockRestore(); }
});

it("protects pending uploads from older previews and cancels them on World switch", async () => {
  selectedWorld.worldId = "first";
  const api = createPort();
  let finish!: () => void;
  let signal!: AbortSignal;
  api.upload = (_world, _file, _map, request) => new Promise(resolve => {
    signal = request;
    finish = () => resolve({asset_id: "old", state: "staged", mime_type: "image/png", created_at: "", provenance: {}});
  });
  const studio = () => <MediaImageWizard onClose={() => {}} port={api} />;
  const {rerender} = render(studio());
  fireEvent.change(screen.getByRole("textbox", {name: /What would you like/}), {target: {value: "Edge"}});
  const generate = screen.getByRole("button", {name: "Generate image"});
  await waitFor(() => expect(generate).toBeEnabled());
  fireEvent.click(generate);
  await screen.findByRole("link", {name: "Download image"});
  fireEvent.click(screen.getByRole("tab", {name: "Image library"}));
  await screen.findByText("No images yet.");
  fireEvent.change(screen.getByLabelText("Upload map"), {target: {files: [new File([], "map.png")]}});
  expect(screen.getByRole("button", {name: "Open generated image in library"})).toBeDisabled();
  selectedWorld.worldId = "second";
  rerender(studio());
  expect(signal.aborted).toBe(true);
  await act(async () => finish());
  expect(api.get).not.toHaveBeenCalled();
});

it("pins an older duplicate once without changing the next library cursor", async () => {
  const api = createPort();
  selectedWorld.worldId = "test-world";
  const row = (id: string) => ({asset_id: id, created_at: id, state: "ready", mime_type: "image/png",
    delivery_url: "/image/" + id, provenance: {prompt: id}});
  vi.mocked(api.list).mockResolvedValue({items: [row("newest"), row("older")]});
  api.upload = vi.fn().mockResolvedValue(row("older"));
  render(<MediaImageWizard initialView="library" onClose={() => {}} port={api} />);
  await screen.findByText("newest · Saved");
  fireEvent.change(screen.getByLabelText("Upload map"), {target: {files: [new File([], "map.png")]}});
  await screen.findByText(/Latest upload/);
  expect(screen.getAllByText(/· Saved/).map(e => e.textContent)).toEqual(["older · Saved", "newest · Saved"]);
  fireEvent.click(screen.getByText("More images"));
  expect(api.list).toHaveBeenLastCalledWith("?before_time=older&before_id=older", "test-world");
});

it("requires confirmation, keeps failed images, and removes the thumbnail only after success", async () => {
  const api = createPort();
  selectedWorld.worldId = "test-world";
  const item = {asset_id: "asset", state: "ready", created_at: "now", delivery_url: "/saved", mime_type: "image/png", provenance: {prompt: "Bridge"}};
  vi.mocked(api.list).mockResolvedValue({items: [item]});
  const remove = vi.fn().mockRejectedValueOnce(new Error("Still in use")).mockResolvedValueOnce(undefined);
  api.remove = remove;
  const original = HTMLDialogElement.prototype.showModal;
  HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  try {
    render(<MediaImageWizard initialView="library" onClose={() => {}} port={api} />);
    const cross = await screen.findByRole("button", {name: "Delete image permanently"});
    fireEvent.click(cross);
    fireEvent.click(screen.getByText("Cancel"));
    expect(remove).not.toHaveBeenCalled();
    fireEvent.click(cross);
    fireEvent.click(screen.getByText("Delete permanently"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Still in use");
    expect(screen.getByText("Bridge · Saved")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Delete permanently"));
    await screen.findByText("No images yet.");
    expect(remove).toHaveBeenCalledWith(item);
    expect(screen.queryByText("Bridge · Saved")).toBeNull();
  } finally { HTMLDialogElement.prototype.showModal = original; }
});

it('resumes a collapsed generator in the library without losing its prompt', async () => {
  const port = createPort();
  render(<MediaImageWizard port={port} initialPrompt="Keep this draft" onClose={vi.fn()} />);
  await waitFor(() => expect(screen.getByRole('tab', {name: 'Image library'})).toBeEnabled());
  fireEvent.click(screen.getByRole('button', {name: 'Collapse image studio'}));
  act(() => { expect(requestImageLibrary()).toBe(false); });
  expect(screen.getByRole('tab', {name: 'Image library', selected: true})).toHaveFocus();
  fireEvent.click(screen.getByRole('tab', {name: 'Generation'}));
  expect(screen.getByDisplayValue('Keep this draft')).toBeVisible();
});

it('drops an open private trace on same-World access change', async () => {
  const {NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT} = await import('../api/liveTransport')
  const api = createPort()
  selectedWorld.worldId = 'demo'
  vi.mocked(api.generate).mockResolvedValueOnce({
    images: [], model: 'flux-2-pro', prompt: 'Edge',
    trace: {schema:'buddy_operation_trace_v1', world_id:'demo', operation:'Image generation',
      outcome:'Staged', calls:[], gaps:[]},
  })
  const original = HTMLDialogElement.prototype
  const show = vi.spyOn(original, 'showModal').mockImplementation(() => {})
  const close = original.close; original.close = vi.fn()
  try {
    await settings(api)
    fireEvent.click(screen.getByRole('button', {name:'Generate image'}))
    fireEvent.click(await screen.findByText('Diagnostics'))
    fireEvent.click(screen.getByText('Explore trace'))
    expect(await screen.findByTitle('Private trace')).toBeInTheDocument()
    act(() => { window.dispatchEvent(new Event(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT)) })
    expect(screen.queryByTitle('Private trace')).toBeNull()
    expect(screen.queryByText('Diagnostics')).toBeNull()
  } finally { show.mockRestore(); original.close = close }
})

it('never offers or requests live reader diagnostics on a guest generation', async () => {
  const transport = await import('../api/liveTransport')
  const api = createPort()
  const guest = vi.spyOn(guestSession, 'guestBuildActive').mockReturnValue(true)
  const fetch = vi.spyOn(transport, 'authenticatedApiFetch').mockImplementation(async path => ({
    response: Response.json(String(path).includes('capabilities') ? await api.capabilities()
      : String(path).endsWith('/generate') ? await api.generate({} as never) : {items:[]})
  } as Awaited<ReturnType<typeof transport.authenticatedApiFetch>>))
  try {
    render(<MediaImageWizard onClose={() => {}} initialPrompt="Edge"/>)
    const generate = screen.getByRole('button', {name:'Generate image'})
    await waitFor(() => expect(generate).toBeEnabled())
    fireEvent.click(generate)
    await screen.findByRole('link', {name:'Download image'})
    expect(screen.queryByText('Visual reading trace')).toBeNull()
    expect(fetch.mock.calls.some(([url]) => String(url).includes('visual_trace'))).toBe(false)
  } finally {
    fetch.mockRestore()
    guest.mockRestore()
  }
})
