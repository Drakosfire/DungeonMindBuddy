import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {afterEach,expect,it,vi} from 'vitest';
import {createHash} from 'node:crypto';
import {canonical} from '../../shared/sourcePassageProtocol';
import {sessionSummaryMarkdown} from '../../shared/sessionEvidenceCitation';
import {SavedCitationAnswer} from './SavedCitationAnswer';
import {PlanCitationTargetContext} from './SourceCitationEvidence';
import {readSavedCitationPreview} from '../../api/savedCitationPreview';
import {savedCitationPreviewFixture} from '../../test/savedCitationPreviewFixture';
import * as api from '../../api/liveApi';
import {ReadOnlyBodyContent} from '../../markdownReader/ReadOnlyBodyContent';
import {markdownToTiptapDoc} from '../../tiptap/markdown/markdownToTiptap';
import {SceneCard} from '../../shared/SceneCard';
afterEach(()=>{cleanup();vi.restoreAllMocks();});

it.each([[1,1,'Line 1'],[3,4,'Lines 3–4']] as const)(
  'shows only the cited extent of a broad read (%i–%i)',async(start,end,label)=>{
    const {preview,answer,body,citation}=await savedCitationPreviewFixture('build');
    const turnId='00000000-0000-4000-8000-000000000001';
    citation.line_start=start;
    citation.line_end=end;
    const content=start===end ? body+'\n' : body+'\n\n';
    const documentText=(start===1 ? '' : 'Opening.\n\n')+content+'Another paragraph.';
    citation.excerpt_sha256=createHash('sha256').update(content).digest('hex');
    citation.content_sha256=createHash('sha256').update(documentText).digest('hex');
    vi.spyOn(api,'getAgentNativeBodyExcerpt').mockResolvedValue({
      schema:'dmb_agent_native_body_excerpt_read_v2',world_id:'world',turn_id:turnId,
      citation_index:0,citation,content,display_label:'Bridge recap'});
    render(<SavedCitationAnswer preview={preview} answer={answer} worldId="world" turnId={turnId}/>);
    fireEvent.click(screen.getByRole('button',{name:`Read source · ${label}`}));
    await screen.findByText(body);
    expect(screen.getAllByText(`Bridge recap · ${label}`).length).toBeGreaterThan(0);
    expect(screen.queryByText(/Full document/)).not.toBeInTheDocument();
  });

it('copies a verified text citation and reopens the exact saved excerpt from a World card',async()=>{
  const {preview,answer,body,citation}=await savedCitationPreviewFixture();
  const turnId='00000000-0000-4000-8000-000000000001';
  const writeText=vi.fn().mockResolvedValue(undefined);
  const clipboard=Object.getOwnPropertyDescriptor(navigator,'clipboard');
  Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText}});
  const read=vi.spyOn(api,'getAgentNativeBodyExcerpt').mockResolvedValue({schema:'dmb_agent_native_body_excerpt_read_v2',world_id:'world',turn_id:turnId,citation_index:0,citation,content:body,display_label:'Bridge recap'});
  try {
    const conversation=render(<SavedCitationAnswer preview={preview} answer={answer} worldId="world" turnId={turnId}/>);
    expect(screen.queryByRole('button',{name:'Copy Plan citation'})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button',{name:'Read source · Full document'}));
    fireEvent.click(await screen.findByRole('button',{name:'Copy Plan citation'}));
    await screen.findByText('Citation copied');
    expect(writeText).toHaveBeenCalledWith(`[Read supporting passage](#dmb-ref:citation:excerpt_${turnId}_0)`);
    conversation.unmount();
    const content=markdownToTiptapDoc(writeText.mock.calls[0]![0]).doc.content;
    const card=render(<SceneCard identity={{worldId:'world',documentId:'run',sceneId:'scene:crossing',revision:1,
      contentSha256:null,sourceState:'run-pin'}} variant="play-current" kicker="Current scene"
      scene={{id:'scene:crossing',title:'Crossing',bodyText:'A narrow bridge.'}}
      choices={[{id:'choice:route',title:'Which route?',bodyText:'',selectedOptionId:'option:bridge',
        options:[{id:'option:bridge',title:'Cross the bridge',bodyText:'',bodyContent:content}]}]}/>);
    const consequence=await screen.findByTestId('play-decision-consequence');
    fireEvent.click(consequence.querySelector('button')!);
    await screen.findByText(body);
    card.unmount();
    render(<ReadOnlyBodyContent content={content} sceneWorldId="other-world"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Read supporting passage'}));
    await screen.findByText(/exact cited passage is unavailable/);
    expect(screen.queryByText(body)).not.toBeInTheDocument();
    expect(read.mock.calls).toEqual([['world',turnId,0],['world',turnId,0],['other-world',turnId,0]]);
  } finally {
    if(clipboard) Object.defineProperty(navigator,'clipboard',clipboard);
    else Reflect.deleteProperty(navigator,'clipboard');
  }
});

it('renders saved markers without detail or source reads and opens one exact native GET',async()=>{
  const {preview,answer,body,citation}=await savedCitationPreviewFixture();
  const source=vi.spyOn(api,'getAgentNativeBodyExcerpt').mockResolvedValue({schema:'dmb_agent_native_body_excerpt_read_v2',world_id:'world',turn_id:'turn',citation_index:0,citation,content:body,display_label:'Bridge recap'});
  const details=vi.spyOn(api,'getWorldAgentConversationHistory');
  render(<SavedCitationAnswer preview={preview} answer={answer} worldId="world" turnId="turn"/>);
  expect(screen.getByText(answer)).toBeInTheDocument();expect(source).not.toHaveBeenCalled();expect(details).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button',{name:'Read source · Full document'}));
  expect(await screen.findByText(body)).toBeInTheDocument();expect(source).toHaveBeenCalledExactlyOnceWith('world','turn',0);expect(details).not.toHaveBeenCalled();
});

it.each(['owner','citation','hash'])('retains the existing source %s check',async change=>{
  const {preview,answer,body,citation}=await savedCitationPreviewFixture();
  vi.spyOn(api,'getAgentNativeBodyExcerpt').mockResolvedValue({schema:'dmb_agent_native_body_excerpt_read_v2',world_id:change==='owner'?'other':'world',turn_id:'turn',citation_index:0,
    citation:change==='citation'?{...citation,native_source_revision_id:'newer'}:citation,content:change==='hash'?'Replacement text':body,display_label:null});
  render(<SavedCitationAnswer preview={preview} answer={answer} worldId="world" turnId="turn"/>);
  fireEvent.click(screen.getByRole('button',{name:'Read source · Full document'}));
  expect(await screen.findByText(/exact cited section is unavailable/)).toBeInTheDocument();expect(screen.queryByText('Replacement text')).toBeNull();
});

it('discards delayed old-turn source text when the displayed owner changes',async()=>{
  const {preview,answer,body,citation}=await savedCitationPreviewFixture();
  let resolve!:(v:Awaited<ReturnType<typeof api.getAgentNativeBodyExcerpt>>)=>void;
  vi.spyOn(api,'getAgentNativeBodyExcerpt').mockReturnValue(new Promise(r=>{resolve=r;}));
  const view=render(<SavedCitationAnswer preview={preview} answer={answer} worldId="world" turnId="old"/>);
  fireEvent.click(screen.getByRole('button',{name:'Read source · Full document'}));
  view.rerender(<SavedCitationAnswer preview={preview} answer={answer} worldId="world" turnId="new"/>);
  resolve({schema:'dmb_agent_native_body_excerpt_read_v2',world_id:'world',turn_id:'old',citation_index:0,citation,content:body,display_label:null});
  await waitFor(()=>expect(screen.queryByRole('region',{name:'Opened source section'})).toBeNull());expect(screen.queryByText(body)).toBeNull();
});

it('preserves family indexes when display segment order differs from the citation array',async()=>{
  const {preview,answer,body,citation}=await savedCitationPreviewFixture();
  preview.answer_segments.push({kind:'source_passage_claim',text:'The second claim.'});
  preview.native_body_citations.unshift({...citation,segment_index:1,read_event_id:'33333333-3333-4333-8333-333333333333'});
  const source=vi.spyOn(api,'getAgentNativeBodyExcerpt').mockResolvedValue({schema:'dmb_agent_native_body_excerpt_read_v2',world_id:'world',turn_id:'turn',citation_index:1,citation,content:body,display_label:null});
  render(<SavedCitationAnswer preview={preview} answer={answer+'\nThe second claim.'} worldId="world" turnId="turn"/>);
  fireEvent.click(screen.getAllByRole('button',{name:'Read source · Full document'})[0]!);
  expect(await screen.findByText(body)).toBeInTheDocument();expect(source).toHaveBeenCalledExactlyOnceWith('world','turn',1);
});

it.each(['text','index','duplicate','surface','execution','missing'])('shows text with details fallback for a malformed %s preview',async change=>{
  const {preview,answer}=await savedCitationPreviewFixture();const raw=structuredClone(preview);
  if(change==='text')raw.answer_segments[0]!.text='Different text';
  if(change==='index')raw.native_body_citations[0]!.segment_index=8;
  if(change==='duplicate')raw.native_body_citations.push(raw.native_body_citations[0]!);
  if(change==='surface')raw.surface_id='play';
  if(change==='execution')Object.assign(raw,{execution:{claimability:'completed'}});
  if(change==='missing')raw.native_body_citations=[];
  const parsed=readSavedCitationPreview(raw,'world','plan',answer);expect(parsed?.status).toBe('details_required');
  render(<SavedCitationAnswer preview={parsed} answer={answer} worldId="world" turnId="turn"/>);
  expect(screen.getByText(answer)).toBeInTheDocument();expect(screen.queryByRole('button',{name:/Read source/})).toBeNull();
});


async function relatedFixture(surface:'build'|'plan'|'play'|'workspace'='plan') {
  const {preview}=await savedCitationPreviewFixture(surface);
  const body='Edge contains the old bath house.',answer='The saved Edge page describes the bath house.';
  const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(body));
  const hash=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
  const claim={kind:'related_page_claim' as const,text:answer,read_id:'33333333-3333-4333-8333-333333333333',
    page:{world_id:'world',document_id:'44444444-4444-4444-8444-444444444444',registry_revision:3,title:'Edge',visibility:'internal' as const,content_sha256:hash}};
  preview.answer_segments=[claim];preview.native_body_citations=[];
  const result={schema:'dmb_agent_related_page_read_v1' as const,world_id:'world',turn_id:'turn',read_id:claim.read_id,page:claim.page,markdown:body};
  return {preview,answer,body,claim,result};
}

it.each(['build','plan','play','workspace'] as const)('opens a saved authored citation on %s without Details',async surface=>{
  const {preview,answer,body,claim,result}=await relatedFixture(surface);
  const parsed=readSavedCitationPreview(preview,'world',surface,answer);
  expect(parsed?.status).toBe('ready');
  const source=vi.spyOn(api,'getAgentRelatedPage').mockResolvedValue(result);
  const details=vi.spyOn(api,'getWorldAgentConversationHistory');
  const view=render(<SavedCitationAnswer preview={parsed} answer={answer} worldId="world" turnId="turn"/>);
  expect(source).not.toHaveBeenCalled();expect(details).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button',{name:'Read full document · Edge · saved revision 3'}));
  expect(await screen.findByText(body)).toBeInTheDocument();
  expect(source).toHaveBeenCalledExactlyOnceWith('world','turn',claim.read_id);
  expect(details).not.toHaveBeenCalled();
  view.unmount();
  render(<SavedCitationAnswer preview={parsed} answer={answer} worldId="world" turnId="turn"/>);
  expect(screen.getByRole('button',{name:'Read full document · Edge · saved revision 3'})).toBeInTheDocument();
  expect(source).toHaveBeenCalledTimes(1);
});

it.each(['world','turn','read','page','hash'])('refuses a changed related-page %s binding',async change=>{
  const {preview,answer,result}=await relatedFixture();
  if(change==='world')result.world_id='foreign';
  if(change==='turn')result.turn_id='another-turn';
  if(change==='read')result.read_id='another-read';
  if(change==='page')result.page={...result.page,registry_revision:4};
  if(change==='hash')result.markdown='Changed source';
  vi.spyOn(api,'getAgentRelatedPage').mockResolvedValue(result);
  render(<SavedCitationAnswer preview={preview} answer={answer} worldId="world" turnId="turn"/>);
  fireEvent.click(screen.getByRole('button',{name:'Read full document · Edge · saved revision 3'}));
  expect(await screen.findByText(/exact cited document is unavailable/)).toBeInTheDocument();
  expect(screen.queryByText('Changed source')).toBeNull();
});

it.each(['valid','recap','bytes','offset','revision'])('verifies the indexed saved passage (%s)',async mode=>{
  const {preview,answer,claim}=await relatedFixture();
  const before='Préface\n\n', passage='The old bath house stands by the river.';
  const markdown=before+passage+'\n\nUnrelated notes.';
  const encoder=new TextEncoder();
  async function digest(text:string) {
    const bytes=await crypto.subtle.digest('SHA-256',encoder.encode(text));
    return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
  }
  const page={...claim.page,content_sha256:await digest(markdown)};
  if (mode==='recap') Object.assign(page,{recap:{document_class:'recap',campaign_id:'east',session:31}});
  const span={start_byte:encoder.encode(before).length,end_byte:encoder.encode(before+passage).length,
    content_sha256:await digest(passage)};
  preview.answer_segments=[{...claim,page,passages:[span]}];
  const parsed=readSavedCitationPreview(preview,'world','plan',answer);
  expect(parsed?.status).toBe('ready');
  const read=vi.spyOn(api,'getAgentRelatedPage').mockResolvedValue({
    schema:'dmb_agent_related_page_passage_read_v1',world_id:'world',turn_id:'turn',read_id:claim.read_id,
    segment_index:0,title:mode==='revision'?'Edge · saved revision 4':'Edge · saved revision 3',
    passages:[mode==='offset'?{...span,start_byte:span.start_byte+1,end_byte:span.end_byte+1}:span],
    excerpts:[mode==='bytes'?passage.replace('old','new'):passage],
  });
  render(<SavedCitationAnswer preview={parsed} answer={answer} worldId="world" turnId="turn" evidenceScope="alice/chat" warmFirst/>);
  await waitFor(()=>expect(read).toHaveBeenCalledTimes(1));
  expect(read).toHaveBeenCalledWith('world','turn',claim.read_id,0);
  const marker=screen.getByRole('button',{name:'Read supporting passage · Edge · saved revision 3'});
  fireEvent.click(marker);
  if (mode==='valid'||mode==='recap') {
    expect(await screen.findByText(passage)).toBeVisible();
    fireEvent.click(marker);
    fireEvent.click(marker);
    expect(await screen.findByText(passage)).toBeVisible();
    expect(read).toHaveBeenCalledTimes(1);
  }
  else expect(await screen.findByText(/exact cited passage is unavailable/)).toBeVisible();
  expect(screen.queryByText('Unrelated notes.')).toBeNull();
});

it('copies a verified related-page excerpt and reopens it from a Plan or Play card', async () => {
  const {preview, answer, claim, result} = await relatedFixture();
  const turnId = '00000000-0000-4000-8000-000000000001';
  const excerpt = 'old bath house';
  const start = result.markdown.indexOf(excerpt);
  const passages = [{start_byte: start, end_byte: start + excerpt.length,
    content_sha256: createHash('sha256').update(excerpt).digest('hex')}];
  preview.answer_segments = [{...claim, passages}];
  const source = vi.spyOn(api, 'getAgentRelatedPage')
    .mockResolvedValue({schema: 'dmb_agent_related_page_passage_read_v1', world_id: 'world',
      turn_id: turnId, read_id: claim.read_id, segment_index: 0, title: 'Edge · saved revision 3',
      passages, excerpts: [excerpt]});
  const attach = vi.fn().mockReturnValue(true);
  const writeText = vi.fn().mockResolvedValue(undefined);
  const clipboard = Object.getOwnPropertyDescriptor(navigator, 'clipboard');
  Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText}});
  try {
    const reply = render(<PlanCitationTargetContext.Provider value={{identity: "scene:arrival", label: "Arrival", attach}}>
      <SavedCitationAnswer preview={preview} answer={answer} worldId="world" turnId={turnId}/>
    </PlanCitationTargetContext.Provider>);
    expect(screen.queryByRole("button", {name: "Add passage to Arrival"})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Read supporting passage · Edge · saved revision 3'}));
    fireEvent.click(await screen.findByRole('button', {name: 'Copy Plan citation'}));
    await screen.findByText('Citation copied');
    const markdown = `[Read supporting passage](#dmb-ref:citation:related_${turnId}_${claim.read_id}_0)`;
    expect(writeText).toHaveBeenCalledWith(markdown);
    fireEvent.click(screen.getByRole("button", {name: "Add passage to Arrival"}));
    expect(attach).toHaveBeenCalledExactlyOnceWith(`related_${turnId}_${claim.read_id}_0`, "Edge · saved revision 3");
    expect(screen.getByText("Passage added to the scene")).toBeInTheDocument();
    reply.unmount();
    const content = markdownToTiptapDoc(markdown).doc.content;
    const card = render(<ReadOnlyBodyContent content={content} sceneWorldId="world"/>);
    fireEvent.click(screen.getByRole('button', {name: 'Read supporting passage'}));
    expect(await screen.findByText(excerpt)).toBeVisible();
    expect(screen.queryByText(result.markdown)).not.toBeInTheDocument();
    card.unmount();
    render(<ReadOnlyBodyContent content={content} sceneWorldId="other-world"/>);
    fireEvent.click(screen.getByRole('button', {name: 'Read supporting passage'}));
    await screen.findByText(/exact cited passage is unavailable/);
    expect(screen.queryByText(excerpt)).not.toBeInTheDocument();
    expect(source.mock.calls).toEqual([
      ['world', turnId, claim.read_id, 0], ['world', turnId, claim.read_id, 0],
      ['other-world', turnId, claim.read_id, 0],
    ]);
  } finally {
    if (clipboard) Object.defineProperty(navigator, 'clipboard', clipboard);
    else Reflect.deleteProperty(navigator, 'clipboard');
  }
});

it.each(['world','surface','read','digest','extra'])('rejects malformed saved-page preview %s before showing a marker',async change=>{
  const {preview,answer,claim}=await relatedFixture();
  if(change==='world')claim.page.world_id='foreign';
  if(change==='surface')preview.surface_id='play';
  if(change==='read')claim.read_id='invalid';
  if(change==='digest')claim.page.content_sha256='invalid';
  if(change==='extra')Object.assign(claim,{execution:{}});
  expect(readSavedCitationPreview(preview,'world','plan',answer)?.status).toBe('details_required');
});


it('discards a delayed saved-page result after changing turns',async()=>{
  const {preview,answer,body,result}=await relatedFixture();
  let resolve!:(v:typeof result)=>void;
  vi.spyOn(api,'getAgentRelatedPage').mockReturnValue(new Promise(r=>{resolve=r;}));
  const view=render(<SavedCitationAnswer preview={preview} answer={answer} worldId="world" turnId="turn"/>);
  fireEvent.click(screen.getByRole('button',{name:'Read full document · Edge · saved revision 3'}));
  view.rerender(<SavedCitationAnswer preview={preview} answer={answer} worldId="world" turnId="next"/>);
  resolve(result);
  await waitFor(()=>expect(screen.queryByRole('region',{name:'Opened source document'})).toBeNull());
  expect(screen.queryByText(body)).toBeNull();
});


function summaryFixture():import('../../api/types').SessionSummarySegment {
  const hash=(s:string)=>createHash('sha256').update(s).digest('hex');
  const run='11111111-1111-4111-8111-111111111111';
  const supports=(["scene_note","closing_reflections"] as const).map((kind,ordinal)=>{
    const text=ordinal?'Ask which path next.':'The gate stayed closed. 🐸\r\n';
    const digest=hash(text),element=ordinal?null:'scene:gate';
    const entry=hash(canonical({kind,element_id:element,ordinal}));
    const parent={source_kind:'session' as const,object_id:run,revision:'54',body_sha256:digest,owner_sha256:'b'.repeat(64),entry_identity:entry};
    const source_handle='q'+hash(canonical(parent));
    const block={partition_version:'markdown_source_blocks_v1' as const,source_handle,byte_start:0,byte_end:new TextEncoder().encode(text).length,block_sha256:digest};
    return {kind:'authored_excerpt' as const,text,...parent,...block,block_handle:'b'+hash(canonical(block)),source_name:'Gate rehearsal — notes and reflections',source_ordinal:ordinal,entry_kind:kind,element_id:element,checkpoint_content_sha256:'c'.repeat(64)};
  });
  return {kind:'session_summary',text:'The rehearsal left the route unresolved.',supports};
}

it('renders exact Run entry links initially while preserving other source indexes and numbering',async()=>{
  const {preview,answer,body,citation}=await savedCitationPreviewFixture();
  const summary=summaryFixture();
  preview.answer_segments.unshift(summary);citation.segment_index=1;
  const rawAnswer=summary.text+'\n'+answer;
  const parsed=readSavedCitationPreview(preview,'world','plan',rawAnswer);
  expect(parsed?.status).toBe('ready');
  const details=vi.spyOn(api,'getWorldAgentConversationHistory');
  const source=vi.spyOn(api,'getAgentNativeBodyExcerpt').mockResolvedValue({schema:'dmb_agent_native_body_excerpt_read_v2',world_id:'world',turn_id:'turn',citation_index:0,citation,content:body,display_label:null});
  const targets=sessionSummaryMarkdown(summary,'world',1).targets;
  const view=render(<SavedCitationAnswer preview={parsed} answer={rawAnswer} worldId="world" turnId="turn"/>);
  expect(screen.getByRole('link',{name:'1'})).toHaveAttribute('href',targets[0]);
  expect(screen.getByRole('link',{name:'2'})).toHaveAttribute('href',targets[1]);
  expect(screen.getByRole('link',{name:'1'})).toHaveAttribute('title','Gate rehearsal — notes and reflections · Scene notes');
  expect(screen.getByRole('button',{name:'Read source · Full document'})).toHaveTextContent('3');
  expect(details).not.toHaveBeenCalled();expect(source).not.toHaveBeenCalled();
  expect(screen.queryByText(summary.supports[0]!.text.trim())).toBeNull();
  fireEvent.click(screen.getByRole('button',{name:'Read source · Full document'}));
  expect(await screen.findByText(body)).toBeInTheDocument();
  expect(source).toHaveBeenCalledExactlyOnceWith('world','turn',0);
  view.unmount();
  render(<SavedCitationAnswer preview={parsed} answer={rawAnswer} worldId="world" turnId="turn"/>);
  expect(screen.getByRole('link',{name:'1'})).toHaveAttribute('href',targets[0]);
  expect(details).not.toHaveBeenCalled();
});

it.each(['surface','empty','entry','digest','run','revision','extra','answer'])('refuses malformed saved summary %s',async mutation=>{
  const {preview}=await savedCitationPreviewFixture();const summary=summaryFixture();
  preview.answer_segments=[summary];preview.native_body_citations=[];
  if(mutation==='surface')preview.surface_id='play';
  if(mutation==='empty')summary.supports=[];
  if(mutation==='entry')summary.supports[0]!.entry_identity=null as unknown as string;
  if(mutation==='digest')summary.supports[0]!.body_sha256='invalid';
  if(mutation==='run')summary.supports[0]!.object_id='not-a-run';
  if(mutation==='revision')summary.supports[0]!.revision='0';
  if(mutation==='extra')Object.assign(summary.supports[0]!,{execution:{}});
  expect(readSavedCitationPreview(preview,'world',preview.surface_id,mutation==='answer'?'Different answer':summary.text)?.status).toBe('details_required');
});


it('keeps newer hydrated answer text when a summary preview is stale',async()=>{
  const {preview}=await savedCitationPreviewFixture();preview.answer_segments=[summaryFixture()];preview.native_body_citations=[];
  const view=render(<SavedCitationAnswer preview={preview} answer={preview.answer_segments[0]!.text} worldId="world" turnId="turn"/>);
  expect(screen.getByRole('link',{name:'1'})).toBeInTheDocument();
  view.rerender(<SavedCitationAnswer preview={preview} answer="A newer hydrated answer." worldId="world" turnId="turn"/>);
  expect(screen.getByText('A newer hydrated answer.')).toBeInTheDocument();
  expect(screen.queryByRole('link')).toBeNull();
  expect(screen.queryByText(preview.answer_segments[0]!.text)).toBeNull();
});

it.each(['plan', 'play'] as const)('retains separate ideas when reopening %s', async surface_id => {
  const {preview} = await savedCitationPreviewFixture();
  const answer_segments = ['1. Hide the lantern.', '1. Break the chain.'].map(text => ({kind:'proposal',text}));
  render(<SavedCitationAnswer preview={{...preview, surface_id, answer_segments, native_body_citations:[]}}
    answer={answer_segments.map(s=>s.text).join('\n')} worldId="world" turnId="turn"/>);
  const ideas = screen.getByLabelText('Proposed ideas');
  expect(ideas.querySelectorAll('ol')).toHaveLength(1);
  expect(ideas.querySelectorAll('ol > li')).toHaveLength(2);
});
