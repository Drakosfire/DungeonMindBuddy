import userEvent from '@testing-library/user-event';
import {act,cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {StrictMode} from 'react';
import {webcrypto} from 'node:crypto';
import {Editor} from '@tiptap/core';
import {DEFAULT_MARKDOWN_EDITOR_EXTENSIONS} from '../tiptap/MarkdownEditorCore';
import {tiptapJsonToSemanticMarkdown} from '../tiptap/markdown/calloutMarkdown';
import {markdownToTiptapDoc} from '../tiptap/markdown/markdownToTiptap';
import {createBuildComposeBridge,type BuildComposeBridge,type BuildComposeEditorState,type PreparedBuildGraphReference} from './buildComposeBridge';
import {BuildPageProposal} from './BuildPageProposal';
import {BuildGraphReferenceReview} from './BuildGraphReferenceReview';
import {BuildImageMoveReview} from './BuildImageMoveReview';
import {imageMoveReview,type BuildImageMoveReviewRecord} from '../api/buildImageMoveReviewApi';
import {BuildGraphReferenceReviewError,graphReferenceReview,type BuildGraphReferenceReviewRecord} from '../api/buildGraphReferenceReviewApi';
import {proposalReview,type BuildProposalReview} from '../api/buildProposalReviewApi';
import type {BuildProposalRecord,BuildProseBoundaryTarget} from '../api/buildDocumentProposalApi';
import {captureProseTargetCatalog,resolveProseTarget} from '../documentEditing/proseTargetCatalog';
import {canonical} from '../shared/sourcePassageProtocol';
vi.mock('../api/buildProposalReviewApi',()=>({proposalReview:vi.fn()}));
vi.mock('../api/buildGraphReferenceReviewApi',async importOriginal=>({
  ...await importOriginal<typeof import('../api/buildGraphReferenceReviewApi')>(),
  graphReferenceReview:vi.fn(),
}));
vi.mock('../api/buildImageMoveReviewApi',async importOriginal=>({
  ...await importOriginal<typeof import('../api/buildImageMoveReviewApi')>(),
  imageMoveReview:vi.fn(),
}));
let editor:Editor;let state:BuildComposeEditorState;let bridge:ReturnType<typeof createBuildComposeBridge>;
let record:BuildProposalRecord;let saved:BuildProposalReview;let lostAck=false;let lostPrepare=false;
const status=vi.fn();const complete=vi.fn();
async function digest(text:string){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text))),value=>value.toString(16).padStart(2,'0')).join('');}
beforeEach(async()=>{
 vi.clearAllMocks();sessionStorage.clear();
 let pending=Promise.resolve();
 Object.defineProperty(navigator,'locks',{configurable:true,value:{request:vi.fn((_name:string,work:()=>Promise<unknown>)=>{
   const result=pending.then(work);pending=result.then(()=>undefined,()=>undefined);return result;
 })}});
 Object.defineProperty(Range.prototype,'getClientRects',{configurable:true,value:()=>[]});
 Object.defineProperty(Range.prototype,'getBoundingClientRect',{configurable:true,value:()=>({top:0,left:0,right:0,bottom:0,width:0,height:0})});
 Object.defineProperty(document,'elementFromPoint',{configurable:true,value:()=>screen.queryByRole('textbox',{name:'Suggestion text'})});lostAck=false;lostPrepare=false;Object.defineProperty(globalThis,'crypto',{value:webcrypto,configurable:true});
 editor=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:'<p>Before</p><p>After</p>'});
 document.body.append(editor.view.dom);editor.commands.setTextSelection(7);
 state={editor,worldId:'world',documentId:'doc',revision:1,contentSha256:'a'.repeat(64),visibility:'internal',draftGeneration:0,selectionGeneration:0,canEdit:true};
 bridge=createBuildComposeBridge(()=>state,()=>undefined,vi.fn(async()=>undefined));const captured=await bridge.capture();
 record={schema_version:'dmb_build_document_proposal_v1',action_id:'action',reservation:{idempotency_key:'action',conversation_id:'conversation',expected_pointer_revision:1,basis:captured.basis,instruction:'Add culture'},
 request_fingerprint:'b'.repeat(64),after_turn_sequence:1,revision:5,state:'proposed',created_at:'',updated_at:'',claim_expires_at:'',authorization:null,failure_code:null,inserted_in_draft:false,
 proposal:{replacement_markdown:'## Culture\n\nA proposed custom.',summary:'Culture',assumptions:[]}};
 saved={schema:'dmb_build_proposal_review_v2',world_id:'world',action_id:'action',reservation_sha256:record.request_fingerprint,placement_caret:7,revision:1,state:'editing',markdown:record.proposal!.replacement_markdown,
 markdown_sha256:await digest(record.proposal!.replacement_markdown),apply:null,updated_at:''};
 vi.mocked(proposalReview).mockImplementation(async(_world,_action,command)=>{
  if(!command||command.operation==='open')return structuredClone(saved);
  if(command.expected_revision!==saved.revision)throw new Error('Saved suggestion changed');
  if(command.operation==='save')saved={...saved,revision:saved.revision+1,markdown:command.markdown!,markdown_sha256:await digest(command.markdown!)};
  if(command.operation==='move')saved={...saved,revision:saved.revision+1,placement_caret:command.placement_caret!};
  if(command.operation==='discard')saved={...saved,revision:saved.revision+1,state:'discarded'};
  if(command.operation==='replace_placement')saved={...saved,schema:'dmb_build_proposal_review_v3',revision:saved.revision+1,
    placement:command.placement!,state:'editing',apply:null,placement_caret:command.placement!.basis.caret,
    retired_placements:[...(saved.retired_placements??[]),{basis:{...(saved.placement?.basis??record.reservation.basis),caret:saved.placement_caret},markdown:saved.markdown,
      markdown_sha256:saved.markdown_sha256,apply:saved.apply,command_id:saved.placement?.command_id??null,
      disposition:saved.apply?'superseded_unresolved':'superseded_unapplied'}]};
  if(command.operation==='prepare')saved={...saved,revision:saved.revision+1,state:'applying',apply:{...(saved.page_body_target?{page_body_target:saved.page_body_target}:{}),...(saved.page_end_target?{page_end_target:saved.page_end_target}:{}),...(saved.prose_target?{prose_target:saved.prose_target}:{}),placement_caret:saved.placement_caret,apply_id:command.apply_id!,before_editor_sha256:(saved.placement?.basis??record.reservation.basis).editor_sha256!,before_draft_sha256:(saved.placement?.basis??record.reservation.basis).draft_sha256,
   after_editor_sha256:command.after_editor_sha256!,after_draft_sha256:command.after_draft_sha256!,reviewed_sha256:saved.markdown_sha256}};
  if(command.operation==='prepare'&&lostPrepare)throw new Error('Prepared outcome unavailable');
  if(command.operation==='confirm'){if(lostAck)throw new Error('Acknowledgment unavailable');saved={...saved,revision:saved.revision+1,state:'applied'};}
  return structuredClone(saved);
 });
});
afterEach(()=>{cleanup();editor.destroy();editor.view.dom.remove();Reflect.deleteProperty(Range.prototype,'getClientRects');Reflect.deleteProperty(Range.prototype,'getBoundingClientRect');Reflect.deleteProperty(document,'elementFromPoint');});
async function writeSuggestion(value:string){const box=await screen.findByRole('textbox',{name:'Suggestion text'});await userEvent.clear(box);await userEvent.type(box,value);}
function Review({source='doc:1',request=0,automatic}:{source?:string;request?:number;automatic?:{current:()=>boolean;start:()=>boolean;recover:()=>boolean}}){return <BuildPageProposal record={record} bridge={bridge} sourceKey={source} requestKey={request} automatic={automatic} onStatus={status} onComplete={complete} inspector={<p>Exact captured prompt</p>}/>;}
function automaticControl(){
 let started=false,recovered=false;
 return {current:vi.fn(()=>true),start:vi.fn(()=>{if(started)return false;started=true;return true;}),
  recover:vi.fn(()=>{if(!started||recovered)return false;recovered=true;return true;})};
}
async function blankReview(){
 editor.commands.setContent('<p></p>');editor.commands.setTextSelection(1);
 state.draftGeneration++;state.pagePresentation=null;state.savedMarkdown='';
 const captured=await bridge.capture();record.reservation.basis=captured.basis;saved.placement_caret=captured.basis.caret;
}
it('automatically saves a fresh blank-page proposal once under StrictMode',async()=>{
 await blankReview();const automatic=automaticControl();const save=vi.spyOn(bridge,'saveProposal');
 render(<StrictMode><Review automatic={automatic}/></StrictMode>);
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(editor.getText().match(/A proposed custom\./g)).toHaveLength(1);
 expect(save).toHaveBeenCalledTimes(1);
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,cmd])=>cmd?.operation==='prepare')).toHaveLength(1);
});
it('retains a cached local suggestion instead of saving automatically',async()=>{
 await blankReview();const automatic=automaticControl();
 sessionStorage.setItem('dmb:proposal-review-draft:v1:world:action',JSON.stringify({reservation:record.request_fingerprint,revision:1,markdown:saved.markdown}));
 render(<Review automatic={automatic}/>);await screen.findByRole('button',{name:'Save',exact:true});
 expect(automatic.start).not.toHaveBeenCalled();expect(saved.state).toBe('editing');expect(editor.getText()).toBe('');
});
it('does not automatically save a previously changed review',async()=>{
 await blankReview();saved.revision=2;const automatic=automaticControl();
 render(<Review automatic={automatic}/>);await screen.findByRole('button',{name:'Save',exact:true});
 expect(automatic.start).not.toHaveBeenCalled();expect(saved.state).toBe('editing');expect(editor.getText()).toBe('');
});
it('recovers one lost automatic prepare using the original receipt',async()=>{
 await blankReview();lostPrepare=true;const automatic=automaticControl();
 render(<Review automatic={automatic}/>);
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(editor.getText().match(/A proposed custom\./g)).toHaveLength(1);
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,cmd])=>cmd?.operation==='prepare')).toHaveLength(1);
 expect(automatic.recover).toHaveBeenCalled();
});
it('sends the offered Build boundary to Prepare and saves only after author review',async()=>{
 editor.commands.setTextSelection(1);
 const original=await bridge.capture();
 const context=()=>({editor,scopeKey:'test',draftGeneration:0,canEdit:true});
 const catalog=captureProseTargetCatalog(context);
 const offered=catalog.choices.find(choice=>choice.passage==='After'&&choice.operation==='insert_after')!;
 const found=resolveProseTarget(catalog,offered.selector,context);
 const proof:BuildProseBoundaryTarget={schema:'dmb_build_prose_boundary_target_v1',
  alias:offered.selector,operation:offered.operation,from:found.from,to:found.to,
  catalog_sha256:await digest(JSON.stringify(catalog.choices)),before_text_sha256:await digest(offered.passage)};
 const markdown='A lantern guard waits.\n';
 record={...record,schema_version:'dmb_build_document_proposal_v3',
  reservation:{...record.reservation,basis:original.basis,prose_target:proof},
  proposal:{target:'prose_target',replacement_markdown:markdown,summary:'A proposed lookout.',assumptions:[]}};
 saved={...saved,schema:'dmb_build_proposal_review_v5',placement_caret:1,prose_target:proof,markdown,markdown_sha256:await digest(markdown)};
 const persist=vi.spyOn(bridge,'saveProposal'),before=editor.getJSON();
 render(<Review/>);
 const button=await screen.findByRole('button',{name:'Save',exact:true});
 expect(screen.queryByRole('button',{name:'Move',exact:true})).not.toBeInTheDocument();
 expect(editor.getJSON()).toEqual(before);
 expect(persist).not.toHaveBeenCalled();
 fireEvent.click(button);
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(vi.mocked(proposalReview).mock.calls.find(([, ,cmd])=>cmd?.operation==='prepare')?.[2]).toMatchObject({prose_target:proof});
 expect(persist).toHaveBeenCalledExactlyOnceWith(original.basis,saved.apply!.after_editor_sha256,saved.apply!.after_draft_sha256,undefined,proof);
 expect(saved.apply?.placement_caret).toBe(1);
 expect(editor.getJSON().content?.slice(0,-1)).toEqual(before.content);
 expect(editor.getText()).toBe('Before\n\nAfter\n\nA lantern guard waits.');
});
it('previews callouts after the paragraph that ends at the captured caret',async()=>{
 const markdown='> [!READ-ALOUD] Arrival\n> Three lanterns light the boardwalk.\n\n> [!GM-NOTE]\n> Wait for the players to choose.';
 saved={...saved,markdown,markdown_sha256:await digest(markdown)};
 const before=editor.getJSON();
 render(<Review/>);

 const proposal=await screen.findByRole('region',{name:'Proposed page change'});
 expect(proposal.previousElementSibling).toHaveTextContent('Before');
 expect(proposal.nextElementSibling).toHaveTextContent('After');
 expect(editor.getJSON()).toEqual(before);

 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(saved.state).toBe('applied'));
 const children=editor.getJSON().content!;
 expect(children[0]).toEqual(before.content![0]);
 expect(children).toHaveLength(4);
 expect(tiptapJsonToSemanticMarkdown({type:'doc',content:children.slice(1,3)}).trim()).toBe(markdown);
 expect(children[3]).toEqual(before.content![1]);
});
it('stages outside editor JSON, edits and keeps once at its original position with one Undo',async()=>{
 const before=editor.getJSON();render(<Review/>);
 await screen.findByRole('region',{name:'Proposed page change'});
 expect(editor.getJSON()).toEqual(before);expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).not.toContain('Culture');

 await writeSuggestion('An authored revision.');
 expect(editor.getJSON()).toEqual(before);
 act(()=>editor.commands.setTextSelection(1));
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(saved.state).toBe('applied'));
 const md=tiptapJsonToSemanticMarkdown(editor.getJSON());expect(md.indexOf('Before')).toBeLessThan(md.indexOf('An authored revision.'));expect(md.indexOf('An authored revision.')).toBeLessThan(md.indexOf('After'));
 expect(saved.markdown).toContain('An authored revision.');expect(complete).toHaveBeenCalledTimes(1);
 act(()=>editor.commands.undo());expect(editor.getJSON()).toEqual(before);
});
it('retains unsaved suggestion typing through remount without entering page content',async()=>{
 const before=editor.getJSON();const view=render(<Review/>);await screen.findByRole('textbox',{name:'Suggestion text'});

 await writeSuggestion('My unfinished local copy');
 view.unmount();render(<Review/>);await screen.findByRole('textbox',{name:'Suggestion text'});

 expect(screen.getByRole('textbox',{name:'Suggestion text'})).toHaveTextContent('My unfinished local copy');expect(editor.getJSON()).toEqual(before);
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(saved.markdown.trim()).toBe('My unfinished local copy');
 expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toContain('My unfinished local copy');
});
it('discards durably without changing page JSON or undo history',async()=>{
 const before=editor.getJSON();const view=render(<Review/>);await screen.findByRole('button',{name:'Dismiss suggestion'});
 fireEvent.click(screen.getByRole('button',{name:'Dismiss suggestion'}));await waitFor(()=>expect(saved.state).toBe('discarded'));
 expect(editor.getJSON()).toEqual(before);view.unmount();render(<Review/>);
 await waitFor(()=>expect(status).toHaveBeenLastCalledWith('Suggestion discarded'));
 expect(screen.queryByRole('region',{name:'Proposed page change'})).not.toBeInTheDocument();expect(editor.getJSON()).toEqual(before);
});
it('recovers lost acknowledgment by recognizing the result without a second insertion',async()=>{
 lostAck=true;const apply=vi.spyOn(bridge,'applyPrepared');const view=render(<Review/>);await screen.findByRole('button',{name:'Save',exact:true});
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
 await screen.findByRole('button',{name:'Check insertion'});await screen.findByRole('alert');
 const after=editor.getJSON();expect(apply).toHaveBeenCalledTimes(1);expect(saved.state).toBe('applying');
 view.unmount();lostAck=false;render(<Review/>);
 fireEvent.click(await screen.findByRole('button',{name:'Check insertion'}));
 await waitFor(()=>expect(saved.state).toBe('applied'));expect(apply).toHaveBeenCalledTimes(1);expect(editor.getJSON()).toEqual(after);
});
it('rejects intervening page changes and removes stale placement without erasing writing',async()=>{
 render(<Review/>);await screen.findByRole('button',{name:'Save',exact:true});
 act(()=>editor.commands.insertContent('My new page text.'));
 await screen.findByRole('status');expect(screen.queryByRole('button',{name:'Save',exact:true})).not.toBeInTheDocument();
 expect(editor.getText()).toContain('My new page text.');expect(saved.state).toBe('editing');
});
it('leaves invalid Markdown editable without inserting it',async()=>{
 const before=editor.getJSON();render(<Review/>);await screen.findByRole('textbox',{name:'Suggestion text'});
await writeSuggestion('<script>bad</script>');
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));await screen.findByRole('alert');expect(editor.getJSON()).toEqual(before);expect(saved.state).toBe('editing');
});

it('recovers a lost prepare response before any insertion, without reserving another apply',async()=>{
 lostPrepare=true;const apply=vi.spyOn(bridge,'applyPrepared');render(<Review/>);
 fireEvent.click(await screen.findByRole('button',{name:'Save',exact:true}));
 await screen.findByRole('button',{name:'Check insertion'});expect(apply).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole('button',{name:'Check insertion'}));
 await waitFor(()=>expect(saved.state).toBe('applied'));expect(apply).toHaveBeenCalledTimes(1);
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,command])=>command?.operation==='prepare')).toHaveLength(1);
});
it('drops a late prepared response after a page switch without applying it to either page',async()=>{
 const send=vi.mocked(proposalReview).getMockImplementation()!;
 let finish!:(value:BuildProposalReview)=>void;
 vi.mocked(proposalReview).mockImplementation(async(world,action,command)=>{
  const result=await send(world,action,command);
  if(command?.operation==='prepare')return new Promise(resolve=>{finish=resolve;});
  return result;
 });
 const apply=vi.spyOn(bridge,'applyPrepared');const before=editor.getJSON();const view=render(<Review/>);
 fireEvent.click(await screen.findByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(finish).toBeTypeOf('function'));
 state.documentId='other';view.rerender(<Review source="other:1"/>);
 await act(async()=>{finish(structuredClone(saved));});
 expect(apply).not.toHaveBeenCalled();expect(editor.getJSON()).toEqual(before);
 expect(await screen.findByRole('button',{name:'Check insertion'})).not.toBeDisabled();
});
it('retains conflicting local review text and requires a deliberate copy choice',async()=>{
 const view=render(<Review/>);fireEvent.click(await screen.findByRole('textbox',{name:'Suggestion text'}));
 await writeSuggestion('My local copy');
 view.unmount();saved={...saved,revision:saved.revision+1,markdown:'A saved edit from elsewhere'};
 render(<Review/>);await screen.findByRole('button',{name:'Use saved suggestion'});
 expect(screen.getByRole('button',{name:'Save',exact:true})).toBeDisabled();
 fireEvent.click(screen.getByRole('button',{name:'Review my local copy'}));

 expect(screen.getByRole('textbox',{name:'Suggestion text'})).toHaveTextContent('My local copy');
 expect(saved.markdown).toBe('A saved edit from elsewhere');
});

it('moves a directly edited suggestion without changing page bytes and retains its chosen position through reload',async()=>{
 const before=editor.getJSON();const view=render(<Review/>);await writeSuggestion('Authored custom.');
 const input=screen.getByRole('textbox',{name:'Suggestion text'});
 act(()=>editor.commands.setTextSelection(1));
 fireEvent.click(screen.getByRole('button',{name:'Move',exact:true}));
 vi.spyOn(editor.view,'posAtCoords').mockReturnValue({pos:editor.state.selection.from,inside:0});
 fireEvent.click(editor.view.dom,{clientX:10,clientY:10});
 await waitFor(()=>expect(saved.placement_caret).toBe(1));
 expect(editor.getJSON()).toEqual(before);
 expect(screen.getByRole('textbox',{name:'Suggestion text'})).toBe(input);
 expect(input).toHaveTextContent('Authored custom.');
 view.unmount();render(<Review/>);await screen.findByRole('button',{name:'Save',exact:true});
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(saved.state).toBe('applied'));
 const md=tiptapJsonToSemanticMarkdown(editor.getJSON());
 expect(md.indexOf('Authored custom.')).toBeLessThan(md.indexOf('Before'));
 expect(saved.apply?.placement_caret).toBe(1);
 act(()=>editor.commands.undo());expect(editor.getJSON()).toEqual(before);
});
it('recovers a lost move response by reading the saved placement, never repeating the move',async()=>{
 const send=vi.mocked(proposalReview).getMockImplementation()!;
 vi.mocked(proposalReview).mockImplementation(async(world,action,command)=>{const result=await send(world,action,command);if(command?.operation==='move')throw new Error('Move response unavailable');return result;});
 render(<Review/>);await screen.findByRole('textbox',{name:'Suggestion text'});
 act(()=>editor.commands.setTextSelection(0));fireEvent.click(screen.getByRole('button',{name:'Move',exact:true}));
 vi.spyOn(editor.view,'posAtCoords').mockReturnValue({pos:editor.state.selection.from,inside:0});
 fireEvent.click(editor.view.dom,{clientX:10,clientY:10});
 await screen.findByRole('alert');await waitFor(()=>expect(screen.getByRole('button',{name:'Save',exact:true})).toBeEnabled());
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(saved.apply?.placement_caret).toBe(1);
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,command])=>command?.operation==='move')).toHaveLength(1);
});
it('accepts only this suggestion drag on the unchanged page without inserting drag DOM',async()=>{
 const before=editor.getJSON();render(<Review/>);await screen.findByRole('textbox',{name:'Suggestion text'});
 vi.spyOn(editor.view,'posAtCoords').mockReturnValue({pos:0,inside:-1});
 const transfer=(id:string)=>({types:['application/x-dmb-page-proposal'],getData:()=>id});
 fireEvent.drop(editor.view.dom,{dataTransfer:transfer('another-action'),clientX:10,clientY:10});
 expect(vi.mocked(proposalReview).mock.calls.some(([, ,command])=>command?.operation==='move')).toBe(false);
 fireEvent.drop(editor.view.dom,{dataTransfer:transfer(record.action_id),clientX:10,clientY:10});
 await waitFor(()=>expect(saved.placement_caret).toBe(0));expect(editor.getJSON()).toEqual(before);
});
it('reveals and focuses the requested proposal region in context',async()=>{
 const scroll=vi.fn();Object.defineProperty(HTMLElement.prototype,'scrollIntoView',{configurable:true,value:scroll});
 try{render(<Review request={1}/>);const host=await screen.findByRole('region',{name:'Proposed page change'});
 await waitFor(()=>expect(document.activeElement).toBe(host));expect(scroll).toHaveBeenCalledWith({block:'center',behavior:'auto'});
 }finally{Reflect.deleteProperty(HTMLElement.prototype,'scrollIntoView');}
});

it.each([{key:'End',ctrlKey:true},{key:'ArrowDown',metaKey:true}])('keeps document navigation and subsequent typing inside the suggestion: %j',async keys=>{
 const before=editor.getJSON();const selection=editor.state.selection.toJSON();render(<Review/>);
 const input=await screen.findByRole('textbox',{name:'Suggestion text'});input.focus();
 fireEvent.keyDown(input,keys);
 expect(document.activeElement).toBe(input);
 expect(input.contains(window.getSelection()?.anchorNode??null)).toBe(true);
 await userEvent.keyboard(' Authored ending.');
 expect(input).toHaveTextContent('Authored ending.');
 expect(editor.getJSON()).toEqual(before);expect(editor.state.selection.toJSON()).toEqual(selection);
});
it.each([{key:'Home',ctrlKey:true},{key:'ArrowUp',metaKey:true}])('owns extended document selection inside the suggestion: %j',async keys=>{
 const before=editor.getJSON();render(<Review/>);const input=await screen.findByRole('textbox',{name:'Suggestion text'});input.focus();
 fireEvent.keyDown(input,{key:'End',ctrlKey:true});fireEvent.keyDown(input,{...keys,shiftKey:true});
 expect(document.activeElement).toBe(input);expect(input.contains(window.getSelection()?.anchorNode??null)).toBe(true);
 expect(window.getSelection()?.toString()).toContain('Culture');expect(window.getSelection()?.toString()).toContain('A proposed custom.');
 expect(editor.getJSON()).toEqual(before);
});


it.each([false,true])('keeps an explicitly labelled selected-passage revision and recovers acknowledgment: %s',async lose=>{
 editor.commands.setTextSelection({from:1,to:7});
 const captured=await bridge.capture();record.reservation.basis=captured.basis;saved.placement_caret=captured.basis.caret;
 const before=editor.getJSON();lostAck=lose;
 const view=render(<Review/>);
 await screen.findByText('Replaces your selected passage when you Save.');
 expect(screen.queryByRole('button',{name:'Drag suggestion'})).not.toBeInTheDocument();
 expect(editor.getJSON()).toEqual(before);
 await writeSuggestion('Revised passage');
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
 if(lose){
  await screen.findByRole('button',{name:'Check insertion'});await screen.findByRole('alert');
  const after=editor.getJSON();view.unmount();lostAck=false;render(<Review/>);
  fireEvent.click(await screen.findByRole('button',{name:'Check insertion'}));
  await waitFor(()=>expect(saved.state).toBe('applied'));expect(editor.getJSON()).toEqual(after);
 }else await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(editor.getText()).not.toContain('Before');expect(editor.getText()).toContain('After');
 expect(editor.getText().match(/Revised passage/g)).toHaveLength(1);
 act(()=>editor.commands.undo());expect(editor.getJSON()).toEqual(before);
});


it('keeps a staged proposal after its exact captured draft is saved and the review reopens',async()=>{
 const before=editor.getJSON();const view=render(<Review/>);
 await screen.findByRole('button',{name:'Save',exact:true});
 view.unmount();state.revision+=1;state.contentSha256=record.reservation.basis.draft_sha256;
 render(<Review source="doc:2"/>);
 fireEvent.click(await screen.findByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(editor.getText()).toContain('A proposed custom.');
 expect(editor.getText()).toContain('Before');expect(editor.getText()).toContain('After');
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,command])=>command?.operation==='prepare')).toHaveLength(1);
 act(()=>editor.commands.undo());expect(editor.getJSON()).toEqual(before);
});


it('recovers a lost prepare after the unchanged draft saves without preparing or inserting twice',async()=>{
 lostPrepare=true;const apply=vi.spyOn(bridge,'applyPrepared');const view=render(<Review/>);
 fireEvent.click(await screen.findByRole('button',{name:'Save',exact:true}));
 await screen.findByRole('button',{name:'Check insertion'});expect(apply).not.toHaveBeenCalled();
 view.unmount();state.revision+=1;state.contentSha256=record.reservation.basis.draft_sha256;
 render(<Review source="doc:2"/>);
 fireEvent.click(await screen.findByRole('button',{name:'Check insertion'}));
 await waitFor(()=>expect(saved.state).toBe('applied'));expect(apply).toHaveBeenCalledTimes(1);
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,command])=>command?.operation==='prepare')).toHaveLength(1);
});


it('offers only Save, with details under Debug and a small dismiss control',async()=>{
 record.proposal!.assumptions=['A proposed custom'];render(<Review/>);
 await screen.findByRole('button',{name:'Save',exact:true});
 expect(screen.queryByRole('button',{name:'Keep on page'})).not.toBeInTheDocument();
 expect(screen.queryByRole('button',{name:'Save suggestion'})).not.toBeInTheDocument();
 expect(screen.getByRole('button',{name:'Dismiss suggestion'})).toHaveTextContent('×');
 expect(screen.queryByText('A proposed custom')).not.toBeInTheDocument();
 fireEvent.click(screen.getByText('Debug',{exact:true}));
 await screen.findByText('A proposed custom');
});
it('cancels click placement without moving or changing text and removes its listeners',async()=>{
 const before=editor.getJSON();const view=render(<Review/>);await writeSuggestion('My suggestion');
 const point=vi.spyOn(editor.view,'posAtCoords').mockReturnValue({pos:1,inside:0});
 fireEvent.click(screen.getByRole('button',{name:'Move',exact:true}));
 expect(editor.view.dom).toHaveClass('is-suggestion-placement-target');
 fireEvent.keyDown(document,{key:'Escape'});
 expect(editor.view.dom).not.toHaveClass('is-suggestion-placement-target');
 fireEvent.click(editor.view.dom,{clientX:10,clientY:10});
 expect(saved.placement_caret).toBe(7);expect(editor.getJSON()).toEqual(before);
 fireEvent.click(screen.getByRole('button',{name:'Move',exact:true}));
 view.unmount();point.mockClear();fireEvent.click(editor.view.dom,{clientX:10,clientY:10});
 expect(point).not.toHaveBeenCalled();expect(editor.view.dom).not.toHaveClass('is-suggestion-placement-target');
});


it('does not let a queued reveal steal focus after suggestion typing begins',async()=>{
 const frames:FrameRequestCallback[]=[];
 const raf=vi.spyOn(window,'requestAnimationFrame').mockImplementation(callback=>{frames.push(callback);return frames.length;});
 try{
  render(<Review request={1}/>);
  const box=await screen.findByRole('textbox',{name:'Suggestion text'});
  box.focus();expect(document.activeElement).toBe(box);
  act(()=>{for(const callback of frames.splice(0))callback(0);});
  expect(document.activeElement).toBe(box);
  await userEvent.type(box,' Still writing.');
  expect(box).toHaveTextContent('Still writing.');
 }finally{raf.mockRestore();}
});

it('waits for verified page persistence before confirming and recovers a failed save without reinserting',async()=>{
 let rejectSave:(reason:Error)=>void=()=>{};
 const persist=vi.spyOn(bridge,'saveProposal').mockImplementationOnce(()=>new Promise((_resolve,reject)=>{rejectSave=reject;}));
 const apply=vi.spyOn(bridge,'applyPrepared');render(<Review/>);
 fireEvent.click(await screen.findByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(persist).toHaveBeenCalledTimes(1));
 expect(saved.state).toBe('applying');expect(complete).not.toHaveBeenCalled();
 expect(screen.getByRole('status')).toHaveTextContent('Saving suggestion…');
 expect(screen.queryByRole('button',{name:'Check insertion'})).not.toBeInTheDocument();
 expect(vi.mocked(proposalReview).mock.calls.some(([, ,command])=>command?.operation==='confirm')).toBe(false);
 await act(async()=>rejectSave(new Error('The page save was not verified.')));
 await screen.findByRole('button',{name:'Check insertion'});expect(saved.state).toBe('applying');
 fireEvent.click(screen.getByRole('button',{name:'Check insertion'}));
 await waitFor(()=>expect(saved.state).toBe('applied'));expect(apply).toHaveBeenCalledTimes(1);expect(persist).toHaveBeenCalledTimes(2);
 expect(status).toHaveBeenCalledWith('Saved to page');
});


it('explicitly places retained edited text on a newer page while keeping the uncertain receipt',async()=>{
 lostAck=true;
 const view=render(<Review/>);await writeSuggestion('My retained cedar-box sentence.');
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
 await screen.findByRole('button',{name:'Check insertion'});await screen.findByRole('alert');
 const uncertain=structuredClone(saved.apply);
 act(()=>{editor.commands.setContent('<p>Newer author writing.</p>');state.revision=2;state.contentSha256='d'.repeat(64);state.draftGeneration++;});
 view.rerender(<Review source="doc:2"/>);await screen.findByRole('button',{name:'Choose a new position'});
 vi.spyOn(bridge,'pickInsertion').mockImplementation(async()=>bridge.capture());
 const before=editor.getJSON();
 fireEvent.click(screen.getByRole('button',{name:'Choose a new position'}));
 await screen.findByRole('textbox',{name:'Suggestion text'});
 expect(editor.getJSON()).toEqual(before);
 expect(saved.retired_placements?.[0].apply).toEqual(uncertain);
 const debug=screen.getByText('Debug').closest('details')!;debug.open=true;fireEvent(debug,new Event('toggle'));
 expect(await screen.findByText('Earlier insertion attempts · 1')).toBeInTheDocument();
 expect(screen.getByText(/Superseded · outcome unresolved/)).toBeInTheDocument();
 expect(screen.getByRole('textbox',{name:'Suggestion text'})).toHaveTextContent('My retained cedar-box sentence.');
 lostAck=false;
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(editor.getText()).toContain('Newer author writing.');
 expect(editor.getText().match(/My retained cedar-box sentence/g)).toHaveLength(1);
 expect(saved.apply?.apply_id).not.toBe(uncertain?.apply_id);
 expect(saved.apply?.before_editor_sha256).toBe(saved.placement?.basis.editor_sha256);
 expect(bridge.pickInsertion).toHaveBeenCalledTimes(1);
});

it('holds the tab lock through delayed prepare, then refuses an old callback on newer writing',async()=>{
 const send=vi.mocked(proposalReview).getMockImplementation()!;
 let finish!:(value:BuildProposalReview)=>void;
 vi.mocked(proposalReview).mockImplementation(async(world,action,command)=>{
   const result=await send(world,action,command);
   if(command?.operation==='prepare')return new Promise(resolve=>{finish=resolve;});
   return result;
 });
 const first=render(<Review/>);
 fireEvent.click(await screen.findByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(finish).toBeTypeOf('function'));
 act(()=>{editor.commands.setContent('<p>Newer tab writing.</p>');state.revision=2;state.contentSha256='d'.repeat(64);state.draftGeneration++;});
 const newer=editor.getJSON();
 let secondEntered=false;
 const queued=navigator.locks.request('dmb:proposal-review:world:action',async()=>{secondEntered=true;});
 await act(async()=>{await Promise.resolve();});
 expect(secondEntered).toBe(false);
 await act(async()=>{finish(structuredClone(saved));await queued;});
 expect(secondEntered).toBe(true);
 expect(editor.getJSON()).toEqual(newer);
 expect(saved.state).toBe('applying');
 expect(complete).not.toHaveBeenCalled();
 first.unmount();
});

it('refuses a stale recovery callback after another placement superseded its receipt',async()=>{
 lostAck=true;const view=render(<Review/>);
 fireEvent.click(await screen.findByRole('button',{name:'Save',exact:true}));
 await screen.findByRole('button',{name:'Check insertion'});await screen.findByRole('alert');
 const original=editor.getJSON();const apply=vi.spyOn(bridge,'applyPrepared');apply.mockClear();
 // Simulate another tab publishing a newer placement while this panel remains open.
 saved={...saved,revision:saved.revision+1,state:'editing',apply:null};
 fireEvent.click(screen.getByRole('button',{name:'Check insertion'}));
 await screen.findByRole('status',{name:'Suggestion placement unavailable'});
 expect(screen.getByRole('status',{name:'Suggestion placement unavailable'})).toHaveTextContent('retained');
 expect(apply).not.toHaveBeenCalled();expect(editor.getJSON()).toEqual(original);
 view.unmount();
});


it('shows a proposal outside a hidden table-title heading without changing its saved insertion point',async()=>{
 editor.commands.setContent(markdownToTiptapDoc('## Quarry Households\n\n| Household | Task |\n| --- | --- |\n| Copper House | Repair the hook. |').doc);
 editor.commands.setTextSelection(1);
 const captured=await bridge.capture();record.reservation.basis=captured.basis;saved.placement_caret=captured.basis.caret;
 const before=editor.getJSON();render(<Review/>);
 const proposal=await screen.findByRole('region',{name:'Proposed page change'});
 // Named-table presentation hides the source heading. Its review must be a sibling,
 // not a descendant that inherits that hidden state.
 expect(proposal.parentElement).toBe(editor.view.dom);
 const sourceHeading=editor.view.nodeDOM(0);
 expect(sourceHeading).toHaveProperty('tagName','H2');
 expect(sourceHeading?.parentNode).toBe(editor.view.dom);
 expect(sourceHeading).toHaveTextContent('Quarry Households');
 expect(editor.getJSON()).toEqual(before);
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(saved.apply?.placement_caret).toBe(1);
 const markdown=tiptapJsonToSemanticMarkdown(editor.getJSON());
 expect(markdown).toContain('Quarry Households');expect(markdown).toContain('Repair the hook.');
 expect(markdown.match(/A proposed custom\./g)).toHaveLength(1);
 act(()=>editor.commands.undo());expect(editor.getJSON()).toEqual(before);
});

it('acknowledges the same saved result after spacer recovery without another insertion or Save',async()=>{
 editor.commands.setContent('<p></p><p>Before</p><p>After</p>');editor.commands.setTextSelection(editor.state.doc.content.size-1);
 state.draftGeneration++;
 const captured=await bridge.capture();record.reservation.basis=captured.basis;saved.placement_caret=captured.basis.caret;
 const apply=vi.spyOn(bridge,'applyPrepared');
 const persist=vi.spyOn(bridge,'saveProposal').mockRejectedValueOnce(new Error('Source is protected; review current page.'));
 render(<Review/>);fireEvent.click(await screen.findByRole('button',{name:'Save',exact:true}));
 await screen.findByRole('button',{name:'Check insertion'});await screen.findByRole('alert');
 const originalReceipt=structuredClone(saved.apply);
 const body=tiptapJsonToSemanticMarkdown(editor.getJSON());expect(await digest(body)).toBe(originalReceipt!.after_draft_sha256);
 act(()=>{editor.commands.setContent(markdownToTiptapDoc(body).doc);state.draftGeneration++;state.revision=2;state.contentSha256=originalReceipt!.after_draft_sha256;});
 const {saveBuildProposal}=await import('./saveBuildProposal');
 const api=await import('../api/liveApi');
 const {fixtureWorkspaceDocumentRecord}=await import('../planSurface/config/planSessionDescriptor');
 const sourceRecord=fixtureWorkspaceDocumentRecord({document_id:'doc',world_id:'world',kind:'worldbuilding_source',revision:2,content_status:'committed'});
 const snapshot={schema_version:'dmb_workspace_document_snapshot_v1' as const,record:sourceRecord,markdown:body,content_sha256:await digest(body),file_fingerprint:'saved-file',file_exists:true,loaded_revision:2};
 const saveMarkdown=vi.fn();const owner={documentId:'doc',editor,snapshot,saveMarkdown};
 const sourceRead=vi.spyOn(api,'getCommittedPageSnapshot').mockResolvedValue(snapshot);
 const workingCopyRead=vi.spyOn(api,'getWorkspaceDocumentSnapshot').mockRejectedValue(new Error('Recovery must verify the committed page.'));
 try{
 persist.mockImplementation((basis,afterEditor,afterDraft,projection)=>saveBuildProposal(()=>owner,basis,afterEditor,afterDraft,projection));
 const currentJson=editor.getJSON(),docChanges=vi.fn();editor.on('transaction',({transaction})=>{if(transaction.docChanged)docChanges();});
 fireEvent.click(screen.getByRole('button',{name:'Check insertion'}));
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(saveMarkdown).not.toHaveBeenCalled();expect(apply).toHaveBeenCalledTimes(1);expect(sourceRead).toHaveBeenCalledTimes(1);
 expect(sourceRead).toHaveBeenCalledWith('doc');expect(workingCopyRead).not.toHaveBeenCalled();
 expect(docChanges).not.toHaveBeenCalled();expect(editor.getJSON()).toEqual(currentJson);expect(saved.apply).toEqual(originalReceipt);
 expect(editor.getText().match(/A proposed custom/g)).toHaveLength(1);expect(complete).toHaveBeenCalledWith('applied');
 }finally{sourceRead.mockRestore();workingCopyRead.mockRestore();}
});


it.each(['captured','page_body','page_end'] as const)('reviews a blank-page %s proposal through mocked save and editor reopen',async target=>{
 editor.commands.setContent('<p></p>');editor.commands.setTextSelection(1);
 const initial=tiptapJsonToSemanticMarkdown(editor.getJSON());
 state.draftGeneration++;state.contentSha256=await digest(initial);state.savedMarkdown=initial;state.pagePresentation=null;
 const {saveBuildProposal}=await import('./saveBuildProposal');
 const api=await import('../api/liveApi');
 const {fixtureWorkspaceDocumentRecord}=await import('../planSurface/config/planSessionDescriptor');
 const oldRecord={...fixtureWorkspaceDocumentRecord({document_id:'doc',world_id:'world',revision:1,content_status:'committed'}),
  kind:'worldbuilding_source' as const,world_id:'world',campaign_id:null};
 const initialSnapshot={schema_version:'dmb_workspace_document_snapshot_v1' as const,record:oldRecord,markdown:initial,
  content_sha256:await digest(initial),file_fingerprint:'before',file_exists:true,loaded_revision:1};
 let persisted=initialSnapshot;
 const saveMarkdown=vi.fn(async()=>{
  const markdown=tiptapJsonToSemanticMarkdown(editor.getJSON());
  persisted={...initialSnapshot,record:{...oldRecord,revision:2},markdown,content_sha256:await digest(markdown),
   file_fingerprint:'after',loaded_revision:2};
 });
 const owner={documentId:'doc',editor,snapshot:initialSnapshot,saveMarkdown};
 const read=vi.spyOn(api,'getCommittedPageSnapshot').mockImplementation(async()=>persisted);
 bridge=createBuildComposeBridge(()=>state,()=>undefined,(basis,afterEditor,afterDraft,projection,proseTarget)=>
  saveBuildProposal(()=>owner,basis,afterEditor,afterDraft,projection,proseTarget));
 const captured=await bridge.capture();
 record.reservation.basis=captured.basis;record.proposal!.target=target;
 record.reservation.page_body_offer=captured.pageBodyOffer;record.reservation.page_end_offer=captured.pageEndOffer;
 saved={...saved,placement_caret:captured.basis.caret,
  ...(target==='page_body'?{page_body_target:captured.pageBodyOffer}:{}),
  ...(target==='page_end'?{page_end_target:captured.pageEndOffer}:{})};
 try{
  const view=render(<Review/>);fireEvent.click(await screen.findByRole('button',{name:/^Save$/}));
  await waitFor(()=>expect(saved.state).toBe('applied'));
  expect(saveMarkdown).toHaveBeenCalledTimes(1);
  expect(persisted.markdown.match(/A proposed custom\./g)).toHaveLength(1);
  const reopened=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:markdownToTiptapDoc(persisted.markdown).doc});
  try{expect(reopened.getText()).toContain('A proposed custom.');}finally{reopened.destroy();}
  view.unmount();render(<Review/>);
  await waitFor(()=>expect(saved.state).toBe('applied'));
  expect(saveMarkdown).toHaveBeenCalledTimes(1);
 }finally{read.mockRestore();}
});

it('recognizes an already-applied insertion while the editor is read-only',async()=>{
 lostAck=true;const view=render(<Review/>);
 fireEvent.click(await screen.findByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(saved.state).toBe('applying'));
 await screen.findByRole('button',{name:'Check insertion'});
 const after=editor.getJSON();editor.setEditable(false,false);
 view.unmount();lostAck=false;render(<Review/>);
 fireEvent.click(await screen.findByRole('button',{name:'Check insertion'}));
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(editor.getJSON()).toEqual(after);
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,command])=>command?.operation==='prepare')).toHaveLength(1);
});

it('reviews the whole body explicitly and recovers a lost save acknowledgment without appending',async()=>{
 const captured=await bridge.capture();
 record.reservation.page_body_offer=captured.pageBodyOffer;
 record.proposal!.target='page_body';
 record.proposal!.replacement_markdown='Preparation only.\n\nOffer communication first.';
 saved={...saved,page_body_target:captured.pageBodyOffer,markdown:record.proposal!.replacement_markdown,
   markdown_sha256:await digest(record.proposal!.replacement_markdown)};
 lostAck=true;
 const view=render(<Review/>);await screen.findByText('Replaces the entire page body when you Save.');
 fireEvent.click(screen.getByText('Original page body'));
 expect(screen.getByText(/Before\s+After/)).toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(saved.state).toBe('applying'));
 await screen.findByRole('button',{name:'Check insertion'});
 expect(screen.queryByRole('button',{name:'Choose a new position'})).not.toBeInTheDocument();
 expect(vi.mocked(proposalReview).mock.calls.find(([, ,cmd])=>cmd?.operation==='prepare')?.[2]).toMatchObject({page_body_target:captured.pageBodyOffer});
 expect(editor.getJSON().content).toHaveLength(2);
 expect(editor.getText()).toBe('Preparation only.\n\nOffer communication first.');
 const after=editor.getJSON();view.unmount();lostAck=false;render(<Review/>);
 fireEvent.click(await screen.findByRole('button',{name:'Check insertion'}));
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(editor.getJSON()).toEqual(after);
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,cmd])=>cmd?.operation==='prepare')).toHaveLength(1);
});


it('saves a reviewed append after both original paragraphs and recovers once after lost acknowledgment',async()=>{
 editor.commands.setTextSelection(1);
 const captured=await bridge.capture(),before=editor.getJSON();
 record.reservation.basis=captured.basis;
 record.reservation.page_end_offer=captured.pageEndOffer;
 record.proposal!.target='page_end';record.proposal!.replacement_markdown='## Readiness\n\n- Check the proposed route.';
 saved={...saved,placement_caret:1,page_end_target:captured.pageEndOffer,markdown:record.proposal!.replacement_markdown,
   markdown_sha256:await digest(record.proposal!.replacement_markdown)};
 lostAck=true;
 const view=render(<Review/>);
 await screen.findByText('Adds after all existing page content when you Save. Existing text is preserved.');
 expect(screen.queryByRole('button',{name:'Move',exact:true})).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Save',exact:true}));
 await waitFor(()=>expect(saved.state).toBe('applying'));
 await screen.findByRole('button',{name:'Check insertion'});
 expect(editor.getJSON().content?.slice(0,2)).toEqual(before.content);
 expect(editor.getJSON().content?.[2].type).toBe('heading');
 expect(vi.mocked(proposalReview).mock.calls.find(([, ,cmd])=>cmd?.operation==='prepare')?.[2]).toMatchObject({page_end_target:captured.pageEndOffer});
 expect(saved.apply?.page_end_target).toEqual(captured.pageEndOffer);
 const after=editor.getJSON();view.unmount();lostAck=false;render(<Review/>);
 fireEvent.click(await screen.findByRole('button',{name:'Check insertion'}));
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(editor.getJSON()).toEqual(after);
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,cmd])=>cmd?.operation==='prepare')).toHaveLength(1);
});

it('refuses a returned review that drops the immutable page-end target',async()=>{
 const captured=await bridge.capture(),before=editor.getJSON();
 record.reservation.page_end_offer=captured.pageEndOffer;record.proposal!.target='page_end';
 render(<Review/>);
 await screen.findByText('The saved review differs from the captured page-end target.');
 expect(editor.getJSON()).toEqual(before);
 expect(vi.mocked(proposalReview).mock.calls.some(([, ,cmd])=>cmd?.operation==='prepare')).toBe(false);
});

describe('typed Graph reference Review', () => {
  const digest = 'a'.repeat(64);
  const action = 'reference-action';
  const world = 'observatory';
  const editing: BuildGraphReferenceReviewRecord = {
    schema:'dmb_build_graph_reference_review_v1', action_id:action, revision:1, state:'editing', apply:null, saved_revision:null,
    placement:{
      basis:{world_id:world,document_id:'moon-gallery',registry_revision:1,content_sha256:digest,visibility:'internal',
        caret:1,draft_sha256:digest,editor_sha256:digest,draft_generation:0,selection_generation:0},
      boundary:{schema:'dmb_build_prose_boundary_target_v1',alias:'passage1:insert_after',operation:'insert_after',
        from:9,to:9,catalog_sha256:digest,before_text_sha256:digest},
      reference:{schema:'dmb_authored_graph_reference_v1',managed_world_id:world,native_world_id:'native-vol',
        binding_version:1,graph_revision:'rev:current',node_id:'threat:lurker',label:'Moon Lurker'},
      entity_kind:'threat',
    },
  };

  function bridgeFixture() {
    const prepared = {
      captured:{editorJson:'before editor',draftMarkdown:'before draft'},
      placement:editing.placement,afterEditorJson:'after editor',afterDraft:'after draft',
      postimage:{editor_sha256:digest,draft_sha256:digest,content_sha256:digest,presentation_sha256:null},
    } as PreparedBuildGraphReference;
    return {
      prepareGraphReference:vi.fn().mockResolvedValue(prepared), applyGraphReference:vi.fn(),
      inspectProposal:vi.fn().mockResolvedValue({state:'before'}), saveProposal:vi.fn().mockResolvedValue(undefined),
    } satisfies Partial<BuildComposeBridge>;
  }

  beforeEach(() => vi.mocked(graphReferenceReview).mockReset());

  it('requires the current editable internal Build page before mounting Review', () => {
    expect(bridge.canReviewGraphReference?.(state.worldId,state.documentId)).toBe(true);
    expect(bridge.canReviewGraphReference?.(state.worldId,'different-page')).toBe(false);
    state.canEdit=false;
    expect(bridge.canReviewGraphReference?.(state.worldId,state.documentId)).toBe(false);
  });

  it.each(['conversation','document','placement'])('refuses Review from a mismatched %s before exposing Save', async mismatch=>{
    const bridge=bridgeFixture();
    const bytes=new TextEncoder().encode(canonical(editing.placement));
    const expectedHash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
      byte=>byte.toString(16).padStart(2,'0')).join('');
    vi.mocked(graphReferenceReview).mockResolvedValue({...editing,conversation_id:'conversation-one'});
    render(<BuildGraphReferenceReview world={world} action={action} bridge={bridge as unknown as BuildComposeBridge}
      conversationId={mismatch==='conversation'?'foreign':'conversation-one'}
      documentId={mismatch==='document'?'different-page':'moon-gallery'} placementSha256={mismatch==='placement'?digest:expectedHash}/>);
    expect(await screen.findByRole('alert')).toHaveTextContent('does not match this conversation and page');
    expect(screen.queryByRole('button',{name:'Insert and save reference'})).not.toBeInTheDocument();
    expect(bridge.prepareGraphReference).not.toHaveBeenCalled();
  });

  it('withholds Save and Discard when the original page is read-only', async () => {
    const bridge={...bridgeFixture(),canReviewGraphReference:()=>false};
    const bytes=new TextEncoder().encode(canonical(editing.placement));
    const expectedHash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
      byte=>byte.toString(16).padStart(2,'0')).join('');
    vi.mocked(graphReferenceReview).mockResolvedValue({...editing,conversation_id:'conversation-one'});
    render(<BuildGraphReferenceReview world={world} action={action} bridge={bridge as unknown as BuildComposeBridge}
      conversationId="conversation-one" documentId="moon-gallery" placementSha256={expectedHash}/>);
    expect(await screen.findByText('Moon Lurker',{exact:true})).toBeInTheDocument();
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  it('opens an inert review and refuses a changed Graph before applying or saving', async () => {
    const bridge = bridgeFixture();
    vi.mocked(graphReferenceReview).mockImplementation(async (_world,_action,command) => {
      if (!command) return editing;
      if (command.operation === 'prepare') return {...editing,state:'applying',revision:2,apply:command.apply};
      throw new BuildGraphReferenceReviewError(409);
    });
    render(<BuildGraphReferenceReview world={world} action={action} bridge={bridge as unknown as BuildComposeBridge} />);
    const insert = await screen.findByRole('button',{name:'Insert and save reference'});
    expect(screen.getByText('Moon Lurker')).toBeTruthy();
    expect(graphReferenceReview).toHaveBeenCalledTimes(1);
    expect(bridge.prepareGraphReference).not.toHaveBeenCalled();
    fireEvent.click(insert);
    expect(await screen.findByRole('alert')).toHaveTextContent('page or Graph reference changed');
    expect(bridge.applyGraphReference).not.toHaveBeenCalled();
    expect(bridge.saveProposal).not.toHaveBeenCalled();
  });

  it('recovers a dropped prepare reply using its same apply ID and saves once', async () => {
    const bridge = bridgeFixture();
    const onComplete = vi.fn();
    let current = editing;
    let committed = false;
    bridge.saveProposal.mockImplementation(async () => { committed = true; });
    const prepareIds: string[] = [];
    vi.mocked(graphReferenceReview).mockImplementation(async (_world,_action,command) => {
      if (!command) return current;
      if (command.operation === 'prepare') {
        prepareIds.push(command.apply.apply_id);
        current = {...editing,state:'applying',revision:2,apply:command.apply};
        if (prepareIds.length === 1) throw new Error('The prepare acknowledgement was interrupted.');
        return current;
      }
      if (command.operation === 'authorize_save') return current;
      if (command.operation !== 'confirm') throw new Error('Unexpected Review command');
      if (!committed) throw new BuildGraphReferenceReviewError(409);
      return {...current,state:'applied',revision:3,saved_revision:2};
    });
    render(<BuildGraphReferenceReview world={world} action={action} bridge={bridge as unknown as BuildComposeBridge} onComplete={onComplete} />);
    fireEvent.click(await screen.findByRole('button',{name:'Insert and save reference'}));
    const finish = await screen.findByRole('button',{name:'Finish saving reference'});
    await waitFor(() => expect(finish).not.toBeDisabled());
    expect(bridge.applyGraphReference).not.toHaveBeenCalled();
    fireEvent.click(finish);
    expect(await screen.findByRole('status')).toHaveTextContent('Graph reference saved.');
    expect(prepareIds).toHaveLength(2);
    expect(prepareIds[0]).toBe(prepareIds[1]);
    expect(bridge.applyGraphReference).toHaveBeenCalledTimes(1);
    expect(bridge.saveProposal).toHaveBeenCalledTimes(1);
    expect(onComplete).toHaveBeenCalledExactlyOnceWith('applied');
  });

  it('confirms an already committed legacy postimage without writing a new editor serialization', async () => {
    const bridge = bridgeFixture();
    const applying: BuildGraphReferenceReviewRecord = {...editing,state:'applying',revision:2,apply:{
      apply_id:'legacy-apply',editor_sha256:digest,draft_sha256:'b'.repeat(64),
      content_sha256:'b'.repeat(64),presentation_sha256:null,
    }};
    vi.mocked(graphReferenceReview).mockImplementation(async (_world,_action,command) => {
      if (!command) return applying;
      expect(command).toEqual({operation:'confirm',apply_id:'legacy-apply'});
      return {...applying,state:'applied',revision:3,saved_revision:2};
    });
    render(<BuildGraphReferenceReview world={world} action={action} bridge={bridge as unknown as BuildComposeBridge} />);
    fireEvent.click(await screen.findByRole('button',{name:'Finish saving reference'}));
    expect(await screen.findByRole('status')).toHaveTextContent('Graph reference saved.');
    expect(bridge.prepareGraphReference).not.toHaveBeenCalled();
    expect(bridge.saveProposal).not.toHaveBeenCalled();
  });
});

it('reconciles a lost image claim acknowledgment without applying or issuing a new claim', async () => {
  const placement = {
    basis:{...record.reservation.basis,draft_sha256:record.reservation.basis.content_sha256},
    presentation_sha256:'2'.repeat(64),row_id:'row',source_slot_id:'left',
    destination_slot_id:'right',image_block_id:'map',
  };
  const action = 'test-image-action';
  let stored: BuildImageMoveReviewRecord = {
    schema:'dmb_build_image_move_review_v1',action_id:action,conversation_id:'conversation',
    expected_pointer_revision:1,placement,after_editor_sha256:'3'.repeat(64),
    after_presentation_sha256:'4'.repeat(64),state:'editing',claim_id:null,saved_revision:null,
    revision:1,updated_at:'',
  };
  const commandBridge = {
    ...bridge,
    canReviewImageMove:() => true,
    prepareImageMove:vi.fn().mockResolvedValue({editorJson:'before',afterEditorJson:'after'}),
    applyPreparedImageMove:vi.fn(),
  };
  vi.mocked(imageMoveReview).mockImplementation(async (_world,_action,command) => {
    if (command?.operation === 'claim') {
      stored = {...stored,state:'claimed',claim_id:command.claim_id,revision:2};
      throw new Error('Claim acknowledgment unavailable.');
    }
    return {review:stored,issued:false};
  });
  render(<BuildImageMoveReview world="world" action={action} conversation="conversation"
    documentId="doc" savedRevision={1} bridge={commandBridge} placementSha256={await digest(canonical(placement))}/>);
  fireEvent.click(await screen.findByRole('button',{name:'Apply image move'}));
  expect(await screen.findByRole('status')).toHaveTextContent('already claimed');
  expect(screen.queryByRole('button',{name:'Apply image move'})).not.toBeInTheDocument();
  expect(commandBridge.applyPreparedImageMove).not.toHaveBeenCalled();
  expect(imageMoveReview).toHaveBeenCalledTimes(3);
  expect(vi.mocked(imageMoveReview).mock.calls.filter(call=>call[2]?.operation==='claim')).toHaveLength(1);
});

it('keeps the editor undoable after an automatic insertion',async()=>{
 await blankReview();const automatic=automaticControl();render(<Review automatic={automatic}/>);
 await waitFor(()=>expect(saved.state).toBe('applied'));
 expect(editor.getText()).toContain('A proposed custom.');
 expect(editor.commands.undo()).toBe(true);expect(editor.getText()).toBe('');
});
it('retains the suggestion if authority changes before automatic prepare',async()=>{
 await blankReview();const automatic=automaticControl();
 automatic.start.mockImplementation(()=>{automatic.current.mockReturnValue(false);return true;});
 render(<Review automatic={automatic}/>);
 await screen.findByText('The page or suggestion changed. Review the retained suggestion.');
 expect(saved.state).toBe('editing');expect(editor.getText()).toBe('');
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,cmd])=>cmd?.operation==='prepare')).toHaveLength(0);
});
it('does not repeat an automatic insertion when confirmation remains unknown',async()=>{
 await blankReview();lostAck=true;const automatic=automaticControl();render(<Review automatic={automatic}/>);
 await waitFor(()=>expect(automatic.recover).toHaveReturnedWith(true));
 await screen.findByRole('button',{name:'Check insertion'});
 expect(saved.state).toBe('applying');expect(editor.getText().match(/A proposed custom\./g)).toHaveLength(1);
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,cmd])=>cmd?.operation==='prepare')).toHaveLength(1);
});

it('does not overwrite a locally edited suggestion that appears during preparation',async()=>{
 await blankReview();const automatic=automaticControl();
 const original=bridge.prepareProposal.bind(bridge);let release!:()=>void;
 const gate=new Promise<void>(resolve=>{release=resolve;});
 const prepare=vi.spyOn(bridge,'prepareProposal').mockImplementation(async(...args)=>{await gate;return original(...args);});
 render(<Review automatic={automatic}/>);await waitFor(()=>expect(prepare).toHaveBeenCalled());
 const cached=JSON.stringify({reservation:record.request_fingerprint,revision:1,markdown:'New local words'});
 sessionStorage.setItem('dmb:proposal-review-draft:v1:world:action',cached);release();
 await screen.findByText('The page or suggestion changed. Review the retained suggestion.');
 expect(sessionStorage.getItem('dmb:proposal-review-draft:v1:world:action')).toBe(cached);
 expect(editor.getText()).toBe('');expect(saved.state).toBe('editing');
 expect(vi.mocked(proposalReview).mock.calls.filter(([, ,cmd])=>cmd?.operation==='prepare')).toHaveLength(0);
});
