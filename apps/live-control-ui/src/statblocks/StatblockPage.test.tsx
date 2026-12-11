import {act,cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import * as api from '../api/liveApi';
import * as variantApi from '../api/conversationDraftApi';
import fixture from '../../../../tests/fixtures/statblocks/v1/exact-revision-response.json';
import type {OpenSavedMechanicsVersion} from './revision/savedMechanicsRevisionTypes';
import {SavedStatblockFullView,StatblockPage} from './StatblockPage';
import {useSelectedWorld} from '../selectedWorld/SelectedWorldContext';
vi.mock('../api/liveApi',async original=>({
 LiveApiError:(await original<typeof import('../api/liveApi')>()).LiveApiError,
 getThreatDraft:vi.fn(),prepareNativeThreat:vi.fn(),openSavedMechanicsVersion:vi.fn(),
 listSavedMechanicsVersions:vi.fn(),saveMechanicsRevision:vi.fn(),
}));
vi.mock('../api/conversationDraftApi',()=>({openSavedConversationVariant:vi.fn(),saveConversationVariantPortrait:vi.fn()}));
vi.mock('../media/DeferredMediaImageWizard',()=>({DeferredMediaImageWizard:({onChoose}:{
 onChoose:(image:{asset_id:string},result:undefined,placement:{signal:AbortSignal})=>void;
})=><button onClick={()=>onChoose(
 {asset_id:'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'},undefined,{signal:new AbortController().signal}
)}>Choose saved test portrait</button>}));
vi.mock('../media/SavedMediaImage',()=>({SavedMediaImage:()=>null}));
vi.mock('../chrome/AppChrome',()=>({AppChrome:({children}:{children:React.ReactNode})=><>{children}</>}));
vi.mock('../selectedWorld/SelectedWorldContext',()=>({useSelectedWorld:vi.fn()}));
const target={worldId:'test-world',draftId:'draft-a',revisionId:fixture.revision_id};
const packet=():OpenSavedMechanicsVersion=>({world_id:target.worldId,draft_id:target.draftId,locator:{provider:'dungeonmind',statblock_id:fixture.statblock_id,revision_id:fixture.revision_id,definition_digest:fixture.definition_digest,contract:fixture.contract,contract_version:fixture.contract_version},resource:structuredClone(fixture) as OpenSavedMechanicsVersion['resource']});
const selectedWorld = {kind:'managed',worldId:'test-world'} as ReturnType<typeof useSelectedWorld>;
beforeEach(()=>{vi.resetAllMocks();vi.mocked(useSelectedWorld).mockReturnValue(selectedWorld);localStorage.clear();vi.mocked(api.openSavedMechanicsVersion).mockResolvedValue(packet());});
afterEach(cleanup);
it('reads only the explicit revision despite a different local selected-version hint',async()=>{
 localStorage.setItem('dmb-manual-mechanics:hint:selected','some-other-revision');render(<SavedStatblockFullView target={target}/>);
 await screen.findByRole('heading',{name:fixture.definition.identity.name});
 expect(api.openSavedMechanicsVersion).toHaveBeenCalledExactlyOnceWith(target.draftId,target.worldId,target.revisionId);
 expect(api.listSavedMechanicsVersions).not.toHaveBeenCalled();expect(api.saveMechanicsRevision).not.toHaveBeenCalled();
 expect(screen.queryByLabelText('Creature name')).toBeNull();
 expect(screen.getByRole('button',{name:'Edit this version'})).toBeDisabled();
});
it('keeps read failure explicit and retries the same target',async()=>{
 vi.mocked(api.openSavedMechanicsVersion).mockRejectedValueOnce(new Error('Exact revision unavailable'));render(<SavedStatblockFullView target={target}/>);
 expect(await screen.findByRole('alert')).toHaveTextContent('Exact revision unavailable');fireEvent.click(screen.getByRole('button',{name:'Retry statblock'}));
 await screen.findByRole('heading',{name:fixture.definition.identity.name});expect(api.openSavedMechanicsVersion).toHaveBeenCalledTimes(2);expect(api.listSavedMechanicsVersions).not.toHaveBeenCalled();
});
it('ignores a delayed previous-target read and hides the prior render immediately',async()=>{
 let finish!:(value:OpenSavedMechanicsVersion)=>void;vi.mocked(api.openSavedMechanicsVersion).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve}));
 const view=render(<SavedStatblockFullView target={target}/>);await waitFor(()=>expect(api.openSavedMechanicsVersion).toHaveBeenCalledTimes(1));
 const next={...target,revisionId:'rev_next'},value=packet();value.locator.revision_id=next.revisionId;value.resource.revision_id=next.revisionId;value.resource.definition.identity.name='Next exact creature';
 vi.mocked(api.openSavedMechanicsVersion).mockResolvedValueOnce(value);view.rerender(<SavedStatblockFullView target={next}/>);await screen.findByRole('heading',{name:'Next exact creature'});
 await act(async()=>finish(packet()));expect(screen.queryByRole('heading',{name:fixture.definition.identity.name})).toBeNull();expect(screen.getByRole('heading',{name:'Next exact creature'})).toBeVisible();
});
it.each(['/statblock?world=foreign&draft=d&revision=r','/statblock?world=test-world&draft=d','/statblock?world=test-world&draft=d&revision=r&revision=s'])(
 'does not read an inadmissible page target %s',url=>{window.history.replaceState({},'',url);render(<StatblockPage/>);expect(screen.getByRole('alert')).toBeInTheDocument();
  expect(screen.getByRole('link',{name:'Open Combat Tracker'})).toHaveAttribute('href','/combat?world=test-world');
  expect(api.openSavedMechanicsVersion).not.toHaveBeenCalled();
  expect(variantApi.openSavedConversationVariant).not.toHaveBeenCalled();
 });

it('opens creature review from the admitted revision without reading the draft again',async()=>{
 const current={...packet(),creature_review_draft_version:2};
 vi.mocked(api.openSavedMechanicsVersion).mockResolvedValueOnce(current);
 vi.mocked(api.prepareNativeThreat).mockRejectedValueOnce(new Error('The creature draft changed; reopen it'));
 render(<SavedStatblockFullView target={target}/>);
 const open=await screen.findByRole('button',{name:'Open creature review'});
 fireEvent.click(open);
 expect(api.getThreatDraft).not.toHaveBeenCalled();
 expect(api.prepareNativeThreat).not.toHaveBeenCalled();
 fireEvent.click(await screen.findByRole('button',{name:'Review creature creation'}));
 expect(api.prepareNativeThreat).toHaveBeenCalledExactlyOnceWith(target.draftId,target.worldId,2,undefined,current.locator);
 expect(await screen.findByRole('alert')).toHaveTextContent('The creature draft changed; reopen it');
 expect(screen.getByRole('heading',{name:fixture.definition.identity.name})).toBeVisible();
});

it.each([{world_id:'foreign'}, {creature_review_draft_version:0}])('withholds creature review for an ineligible receipt %o',async fields=>{
 vi.mocked(api.openSavedMechanicsVersion).mockResolvedValueOnce({...packet(),creature_review_draft_version:2,...fields});
 render(<SavedStatblockFullView target={target}/>);
 await screen.findByRole('heading',{name:fixture.definition.identity.name});
 expect(screen.queryByRole('button',{name:'Open creature review'})).not.toBeInTheDocument();
});

it('places the retained PDF portrait inside the left column of the saved statblock', async () => {
 const saved = packet();
 saved.resource.asset_bindings = [];
 saved.pdf_portrait = 'retained-jpeg';
 vi.mocked(api.openSavedMechanicsVersion).mockResolvedValueOnce(saved);
 const {container} = render(<SavedStatblockFullView target={target}/>);
 const portrait = await screen.findByRole('img', {name: `Source artwork for ${fixture.definition.identity.name}`});
 expect(portrait).toHaveAttribute('src', 'data:image/jpeg;base64,retained-jpeg');
 expect(container.querySelector('.statblock-campaign-grid > .statblock-campaign-col')).toContainElement(portrait);
});

it('waits for World verification before showing recovery or reading an exact link',async()=>{
 window.history.replaceState({},'',`/statblock?world=test-world&draft=draft-a&revision=${fixture.revision_id}`);
 vi.mocked(useSelectedWorld).mockReturnValue({kind:'loading',requestedWorldId:'test-world'});
 const view=render(<StatblockPage/>);
 expect(screen.getByRole('status')).toHaveTextContent('Opening saved statblock');
 expect(screen.queryByRole('alert')).not.toBeInTheDocument();
 expect(screen.queryByRole('link',{name:'Return to Home'})).not.toBeInTheDocument();
 expect(api.openSavedMechanicsVersion).not.toHaveBeenCalled();
 vi.mocked(useSelectedWorld).mockReturnValue(selectedWorld);
 view.rerender(<StatblockPage/>);
 await screen.findByRole('heading',{name:fixture.definition.identity.name});
 expect(api.openSavedMechanicsVersion).toHaveBeenCalledExactlyOnceWith(target.draftId,target.worldId,target.revisionId);
});

it('retries only the exact saved conversation variant',async()=>{
 const review='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
 window.history.replaceState({},'',`/statblock?world=test-world&conversation=${review}&turn=${review}&variantReview=${review}`);
 const {locator,resource}=packet();
 const open=vi.mocked(variantApi.openSavedConversationVariant);
 open.mockRejectedValueOnce(new Error('Variant temporarily unavailable')).mockResolvedValueOnce({locator,revision:resource});
 render(<StatblockPage/>);
 expect(await screen.findByRole('alert')).toHaveTextContent('Variant temporarily unavailable');
 fireEvent.click(screen.getByRole('button',{name:'Retry saved variant'}));
 await screen.findByRole('heading',{name:fixture.definition.identity.name});
 expect(open).toHaveBeenCalledTimes(2);
 expect(open.mock.calls[1]).toEqual(open.mock.calls[0]);
 expect(api.openSavedMechanicsVersion).not.toHaveBeenCalled();
});

it('retains the exact portrait command until the new revision reopens',async()=>{
 const review='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
 const url=`/statblock?world=test-world&conversation=${review}&turn=${review}&variantReview=${review}`;
 window.history.replaceState({},'',url);
 const {locator,resource}=packet();
 const illustrated={...locator,revision_id:'rev_portrait'};
 vi.mocked(variantApi.openSavedConversationVariant)
  .mockResolvedValueOnce({locator,revision:resource})
  .mockRejectedValueOnce(new Error('Revision temporarily unavailable'))
  .mockResolvedValue({locator:illustrated,revision:{...resource,revision_id:illustrated.revision_id}});
 vi.mocked(variantApi.saveConversationVariantPortrait).mockResolvedValue(illustrated);
 render(<StatblockPage/>);
 const picker=await screen.findByRole('button',{name:'Generate or choose portrait'});
 await waitFor(()=>expect(picker).toBeEnabled());
 fireEvent.click(picker);
 fireEvent.click(await screen.findByRole('button',{name:'Choose saved test portrait'}));
 fireEvent.click(await screen.findByRole('button',{name:'Save new portrait version'}));
 expect(await screen.findByRole('alert')).toHaveTextContent('Revision temporarily unavailable');
 const command=vi.mocked(variantApi.saveConversationVariantPortrait).mock.calls[0][2];
 expect(command.base).toEqual(locator);
 fireEvent.click(screen.getByRole('button',{name:'Retry portrait Save'}));
 await waitFor(()=>expect(window.location.search).toContain(`variantPortrait=${command.operation_id}`));
 expect(vi.mocked(variantApi.saveConversationVariantPortrait).mock.calls[1][2]).toEqual(command);
 expect(variantApi.openSavedConversationVariant).toHaveBeenLastCalledWith(
  expect.objectContaining({reviewId:review,portraitOperationId:command.operation_id}),review,command.operation_id,
 );
});
