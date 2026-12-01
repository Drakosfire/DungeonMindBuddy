import { Editor } from '@tiptap/core';
import { Plugin, PluginKey } from '@tiptap/pm/state';
import { webcrypto } from 'node:crypto';
import { describe,it,expect,vi } from 'vitest';
import { DEFAULT_MARKDOWN_EDITOR_EXTENSIONS } from '../tiptap/MarkdownEditorCore';
import { tiptapJsonToSemanticMarkdown } from '../tiptap/markdown/calloutMarkdown';
import { captureBuildDraftSnapshot, createBuildComposeBridge,type BuildComposeEditorState } from './buildComposeBridge';
import { mediaMarkdown } from '../media/mediaReferences';
import { PAGE_COMPOSER_EXTENSIONS } from '../tiptap/pageComposer/PageRow';
import { captureProseTargetCatalog, resolveProseTarget } from '../documentEditing/proseTargetCatalog';
import { admittedPresentationBlocks, flattenPresentation, hydratePresentation, projectPresentation } from '../tiptap/pageComposer/presentation';
import { markdownToTiptapDoc } from '../tiptap/markdown/markdownToTiptap';
import type { BuildProseBoundaryTarget } from '../api/buildDocumentProposalApi';
vi.stubGlobal('crypto',webcrypto);
const id='ac6c15cc-8c68-4732-8ae2-d9f3f051393a';
const testDigest=async (text:string)=>Array.from(
 new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text))),x=>x.toString(16).padStart(2,'0'),
).join('');

it('captures an empty page as an insertion target without admitting structured or populated pages',async()=>{
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],content:'<p></p>'});
 try {
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(''),visibility:'internal',draftGeneration:0,selectionGeneration:0,
   canEdit:true,pagePresentation:null,savedMarkdown:''};
  const bridge=createBuildComposeBridge(()=>state,vi.fn());
  const blank=await bridge.capture();
  expect(blank.emptyPage).toBe(true);
  expect(blank.contextualProse).toBeUndefined();
  expect(blank.pageBodyOffer).toEqual({end:editor.state.doc.content.size});
  expect(blank.pageEndOffer).toEqual({end:editor.state.doc.content.size});
  const prepared=await bridge.prepareProposal(blank,'The first entry.');
  bridge.applyPrepared(prepared);
  expect(editor.getText()).toBe('The first entry.');
  expect((await bridge.capture()).emptyPage).toBeUndefined();
  await expect(bridge.prepareProposal(blank,'Stale content.')).rejects.toThrow();
  editor.commands.setContent({type:'doc',content:[{type:'paragraph',content:[{type:'text',text:'  '}]}]});
  expect((await bridge.capture()).emptyPage).toBe(true);
  editor.commands.setContent('<h2></h2>');
  expect((await bridge.capture()).emptyPage).toBeUndefined();
  editor.commands.setContent('<p></p><p></p>');
  const multiple=await bridge.capture();
  expect(multiple.emptyPage).toBe(true);
  bridge.applyPrepared(await bridge.prepareProposal(multiple,'Another first entry.'));
  expect(editor.getText().trim()).toBe('Another first entry.');
  state.canEdit=false;
  await expect(bridge.capture()).rejects.toThrow('editable');
 } finally {editor.destroy();}
});

it.each([
 ['empty',{type:'doc',content:[{type:'paragraph'}]}],
 ['whitespace',{type:'doc',content:[{type:'paragraph',content:[{type:'text',text:'  '}]}]}],
 ['multiple',{type:'doc',content:[{type:'paragraph'},{type:'paragraph'}]}],
 ['block identity',{type:'doc',content:[{type:'paragraph',attrs:{pageBlockId:'blank-block'}}]}],
] as const)('applies body and end choices safely on a %s page',async(_label,content)=>{
 for(const kind of ['body','end'] as const){
  const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],content:JSON.parse(JSON.stringify(content))});
  try{
   const before=editor.getJSON(),markdown=tiptapJsonToSemanticMarkdown(before);
   const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
    contentSha256:await testDigest(markdown),visibility:'internal',draftGeneration:0,selectionGeneration:0,
    canEdit:true,pagePresentation:null,savedMarkdown:markdown};
   const bridge=createBuildComposeBridge(()=>state,vi.fn());
   const capture=await bridge.capture();
   expect(capture.emptyPage).toBe(true);
   expect(capture.contextualProse).toBeUndefined();
   expect(capture.pageBodyOffer).toEqual({end:editor.state.doc.content.size});
   expect(capture.pageEndOffer).toEqual({end:editor.state.doc.content.size});
   const restored=await bridge.restore(capture.basis,kind==='body'?capture.pageBodyOffer:undefined,
    kind==='end'?capture.pageEndOffer:undefined);
   const prepared=await bridge.prepareProposal(restored,'The first timeline entry.');
   expect(editor.getJSON()).toEqual(before);
   bridge.applyPrepared(prepared);
   if(kind==='end')expect(editor.getJSON().content?.slice(0,before.content?.length)).toEqual(before.content);
   expect(editor.getText().trim()).toBe('The first timeline entry.');
   expect(()=>bridge.applyPrepared(prepared)).toThrow('already');
   const saved=tiptapJsonToSemanticMarkdown(editor.getJSON());
   expect(markdownToTiptapDoc(saved).doc.content?.some(node=>JSON.stringify(node).includes('The first timeline entry.'))).toBe(true);
   await expect(bridge.restore(capture.basis,kind==='body'?capture.pageBodyOffer:undefined,
    kind==='end'?capture.pageEndOffer:undefined)).rejects.toThrow('changed');
  }finally{editor.destroy();}
 }
});

it('does not offer or restore a blank whole-page target with a presentation sidecar',async()=>{
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],content:'<p></p>'});
 try{
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(''),visibility:'internal',draftGeneration:0,selectionGeneration:0,canEdit:true,
   pagePresentation:{schema_version:'dmb_page_presentation_v1',markdown_sha256:await testDigest(''),items:[]},savedMarkdown:''};
  const bridge=createBuildComposeBridge(()=>state,vi.fn());
  const capture=await bridge.capture(),before=editor.getJSON();
  expect(capture.emptyPage).toBeUndefined();
  expect(capture.contextualProse).toBeUndefined();
  expect(capture.pageBodyOffer).toBeUndefined();
  expect(capture.pageEndOffer).toBeUndefined();
  await expect(bridge.restore(capture.basis,{end:editor.state.doc.content.size})).rejects.toThrow();
  await expect(bridge.restore(capture.basis,undefined,{end:editor.state.doc.content.size})).rejects.toThrow();
  expect(editor.getJSON()).toEqual(before);
 }finally{editor.destroy();}
});

it('refuses both prepared blank targets when a presentation sidecar appears',async()=>{
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],content:'<p></p>'});
 try{
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(''),visibility:'internal',draftGeneration:0,selectionGeneration:0,
   canEdit:true,pagePresentation:null,savedMarkdown:''};
  const bridge=createBuildComposeBridge(()=>state,vi.fn());
  const capture=await bridge.capture(),before=editor.getJSON();
  const caret=await bridge.prepareProposal(capture,'Caret.');
  const body=await bridge.prepareProposal(await bridge.restore(capture.basis,capture.pageBodyOffer),'Body.');
  const end=await bridge.prepareProposal(await bridge.restore(capture.basis,undefined,capture.pageEndOffer),'End.');
  state.pagePresentation={schema_version:'dmb_page_presentation_v1',markdown_sha256:await testDigest(''),items:[]};
  expect(()=>bridge.applyPrepared(caret)).toThrow();
  expect(()=>bridge.applyPrepared(body)).toThrow();
  expect(()=>bridge.applyPrepared(end)).toThrow();
  expect(editor.getJSON()).toEqual(before);
 }finally{editor.destroy();}
});

it.each(['body','end'] as const)('does not apply a prepared blank %s target after a concurrent edit',async kind=>{
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],content:'<p></p>'});
 try{
  const changed=vi.fn();
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(''),visibility:'internal',draftGeneration:0,selectionGeneration:0,
   canEdit:true,pagePresentation:null,savedMarkdown:''};
  const bridge=createBuildComposeBridge(()=>state,changed),capture=await bridge.capture();
  const restored=await bridge.restore(capture.basis,kind==='body'?capture.pageBodyOffer:undefined,
   kind==='end'?capture.pageEndOffer:undefined);
  const prepared=await bridge.prepareProposal(restored,'Proposed entry.');
  editor.commands.insertContent('Human edit.');const newer=editor.getJSON();
  expect(()=>bridge.applyPrepared(prepared)).toThrow('changed');
  expect(editor.getJSON()).toEqual(newer);expect(changed).not.toHaveBeenCalled();
 }finally{editor.destroy();}
});

it.each(['captured','body','end'] as const)('fences a blank %s target when the editor becomes read-only',async kind=>{
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],content:'<p></p>'});
 try{
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(''),visibility:'internal',draftGeneration:0,selectionGeneration:0,
   canEdit:true,pagePresentation:null,savedMarkdown:''};
  const bridge=createBuildComposeBridge(()=>state,vi.fn()),capture=await bridge.capture();
  editor.setEditable(false,false);
  await expect(bridge.capture()).rejects.toThrow('editable');
  await expect(bridge.captureContext()).resolves.toBeDefined();
  await expect(bridge.restore(capture.basis,kind==='body'?capture.pageBodyOffer:undefined,
   kind==='end'?capture.pageEndOffer:undefined)).rejects.toThrow('editable');
  editor.setEditable(true,false);
  const restored=await bridge.restore(capture.basis,kind==='body'?capture.pageBodyOffer:undefined,
   kind==='end'?capture.pageEndOffer:undefined);
  const prepared=await bridge.prepareProposal(restored,'A first entry.'),before=editor.getJSON();
  editor.setEditable(false,false);
  expect(()=>bridge.applyPrepared(prepared)).toThrow('changed');
  expect(editor.getJSON()).toEqual(before);
  editor.setEditable(true,false);bridge.applyPrepared(prepared);
  editor.setEditable(false,false);
  expect((await bridge.inspectProposal(capture.basis,prepared.afterEditorSha256,prepared.afterDraftSha256)).state).toBe('after');
 }finally{editor.destroy();}
});

it('admits image moves only from a matching saved internal layout',async()=>{
 const asset='11111111-1111-4111-8111-111111111111';
 const source=mediaMarkdown(asset,'Marsh map')+'\n';
 const flat=markdownToTiptapDoc(source).doc;
 const content={type:'doc',content:[{type:'pageRow',attrs:{id:'row',min_height:0,line_mode:'guide'},content:[
  {type:'pageSlot',attrs:{id:'source',width:6},content:flat.content?.map(block=>({
   ...block,attrs:{...block.attrs,pageBlockId:'image-block'},
  }))},
  {type:'pageSlot',attrs:{id:'destination',width:6},content:[]},
 ]}]};
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],content});
 try {
  const projected=projectPresentation(editor.getJSON(),source,flat).presentation;
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(source),visibility:'internal',draftGeneration:0,selectionGeneration:0,
   canEdit:true,pagePresentation:null,savedMarkdown:source};
  const changed=vi.fn();
  const bridge=createBuildComposeBridge(()=>state,changed);
  expect(()=>bridge.captureImageMoves!()).toThrow('existing saved internal layout');
  state.pagePresentation=projected;
  const capture=bridge.captureImageMoves!();
  expect(capture.offers.map(offer=>offer.destination)).toEqual(['empty_right']);
  state.visibility='player_safe';
  expect(()=>bridge.applyImageMove!(capture,'image1')).toThrow('existing saved internal layout');
  state.visibility='internal';
  bridge.applyImageMove!(capture,'image1');
  expect(editor.state.doc.child(0).child(0).childCount).toBe(0);
  expect(editor.state.doc.child(0).child(1).child(0).child(0).attrs.assetId).toBe(asset);
  expect(changed).not.toHaveBeenCalled();
 } finally {
  editor.destroy();
 }
});

it('prepares one typed Graph reference at its exact boundary and refuses changed editor bytes',async()=>{
 const source='## Arrival\n\nThe gate is locked.\n\n## Rumours\n\nThe gate is locked.\n';
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],
  content:markdownToTiptapDoc(source).doc});
 try {
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(source),visibility:'internal',draftGeneration:0,selectionGeneration:0,
   canEdit:true,pagePresentation:null,savedMarkdown:source};
  const changed=vi.fn();
  const bridge=createBuildComposeBridge(()=>state,changed);
  const captured=await bridge.capture();
  const scope=()=>({editor,scopeKey:'fixture-target',draftGeneration:0,canEdit:true});
  const catalog=captureProseTargetCatalog(scope);
  const choice=catalog.choices.find(candidate=>candidate.section==='Rumours'&&candidate.operation==='insert_after')!;
  const target=resolveProseTarget(catalog,choice.selector,scope);
  const boundary:BuildProseBoundaryTarget={schema:'dmb_build_prose_boundary_target_v1',alias:choice.selector,
   catalog_sha256:await testDigest(JSON.stringify(catalog.choices)),operation:'insert_after',
   from:target.from,to:target.to,before_text_sha256:await testDigest(choice.passage)};
  const placement={basis:captured.basis,boundary,entity_kind:'threat',reference:{
   schema:'dmb_authored_graph_reference_v1' as const,managed_world_id:state.worldId,
   native_world_id:'fixture-native',binding_version:1,graph_revision:'rev:fixture',node_id:'threat:lurker',label:'Lurker',
  }};
  await expect(bridge.prepareGraphReference!({
   ...placement,basis:{...placement.basis,document_id:'foreign-page'},
  })).rejects.toThrow();
  const prepared=await bridge.prepareGraphReference!(placement);
  expect(JSON.stringify(editor.getJSON())).toBe(captured.editorJson);
  expect(changed).not.toHaveBeenCalled();
  expect(prepared.afterDraft).toBe(source+'\n[Lurker](#dmb-ref:graph-node:threat:lurker)\n');
  bridge.applyGraphReference!(prepared);
  expect(changed).toHaveBeenCalledTimes(1);
  expect(editor.getJSON().content?.at(-1)?.content).toEqual([{type:'runbookReference',attrs:{
   kind:'ref',refType:'graph-node',refId:'threat:lurker',label:'Lurker',
  }}]);
  expect(editor.commands.undo()).toBe(true);
  expect(JSON.stringify(editor.getJSON())).toBe(captured.editorJson);
  expect(()=>bridge.applyGraphReference!(prepared)).toThrow('no longer available');
  const other=await bridge.prepareGraphReference!(placement);
  editor.commands.insertContentAt(1,'Changed ');
  expect(()=>bridge.applyGraphReference!(other)).toThrow();
  expect(editor.getJSON().content?.at(-1)?.content?.[0]?.type).toBe('text');
 } finally { editor.destroy(); }
});

it.each([
 [false, false], [true, false], [false, true],
])('prepares an exact generated image with transient IDs=%s and original escapes=%s',async(transientIds,originalEscapes)=>{
 const source='- Watch the gate.\n- Leave the bell alone.\n\n## Arrival\n\nThe gate is locked.\n\n## Rumours\n\nThe gate is locked.\n';
 const saved=originalEscapes ? source.replace('Watch the gate.', 'Watch the gate\\.').trimEnd() : source;
 const document=markdownToTiptapDoc(saved).doc;
 if (transientIds) document.content?.forEach((block,index)=>{
  block.attrs={...block.attrs,pageBlockId:`pasted-${index}`};
 });
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],
  content:document});
 try {
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(saved),visibility:'internal',draftGeneration:0,selectionGeneration:0,
   canEdit:true,pagePresentation:null,savedMarkdown:saved};
  const changed=vi.fn();
  const bridge=createBuildComposeBridge(()=>state,changed);
  const captured=await bridge.capture();
  expect(captured.contextualProse).toBe(true);
  const scope=()=>({editor,scopeKey:'fixture-target',draftGeneration:0,canEdit:true});
  const catalog=captureProseTargetCatalog(scope);
  const choice=catalog.choices.find(candidate=>candidate.section==='Rumours'&&candidate.operation==='insert_after')!;
  const target=resolveProseTarget(catalog,choice.selector,scope);
  const boundary:BuildProseBoundaryTarget={schema:'dmb_build_prose_boundary_target_v1',alias:choice.selector,
   catalog_sha256:await testDigest(JSON.stringify(catalog.choices)),operation:'insert_after',
   from:target.from,to:target.to,before_text_sha256:await testDigest(choice.passage)};
  const placement={basis:captured.basis,boundary,asset_id:id,alt:'Roof at dusk',
   conversation_id:id,pointer_revision:1,anchor_text:choice.passage};
  await expect(bridge.prepareGeneratedImage!({
   ...placement,basis:{...placement.basis,document_id:'foreign-page'},
  })).rejects.toThrow();
  const prepared=await bridge.prepareGeneratedImage!(placement);
  expect(JSON.stringify(editor.getJSON())).toBe(captured.editorJson);
  expect(changed).not.toHaveBeenCalled();
  expect(prepared.afterDraft).toBe(source+'\n'+mediaMarkdown(id,placement.alt)+'\n');
  if (originalEscapes)
   expect(prepared.postimage.content_sha256).toBe(await testDigest(saved+'\n\n'+mediaMarkdown(id,placement.alt)+'\n'));
  const before=JSON.parse(captured.editorJson).content;
  const after=JSON.parse(prepared.afterEditorJson).content;
  expect(after.slice(0,-1)).toEqual(before);
  expect(after.at(-1).attrs.pageBlockId).toBe(transientIds
   ? `page-generated-image-${boundary.catalog_sha256.slice(0,32)}-${boundary.from}`
   : null);
  bridge.applyGeneratedImage!(prepared);
  expect(changed).toHaveBeenCalledTimes(1);
  expect(editor.getJSON().content?.at(-1)?.content).toEqual([{type:'mediaImage',attrs:{
   assetId:id,alt:placement.alt,width:null,collapsed:null,
  }}]);
  expect(editor.commands.undo()).toBe(true);
  expect(JSON.stringify(editor.getJSON())).toBe(captured.editorJson);
  expect(()=>bridge.applyGeneratedImage!(prepared)).toThrow('no longer available');
  const other=await bridge.prepareGeneratedImage!(placement);
  editor.commands.insertContentAt(1,'Changed ');
  expect(()=>bridge.applyGeneratedImage!(other)).toThrow();
  expect(editor.getJSON().content?.at(-1)?.content?.[0]?.type).toBe('text');
 } finally { editor.destroy(); }
});

it.each(['plain','identity-only','composed','protected','clean-arrival'] as const)('places an exact Build prose boundary on a %s page without moving its authority',async mode=>{
 const protectedBlocks = mode === 'protected' ? [
  '> [!READ-ALOUD] First sight\n> Three blue lanterns light the crossing.',
  '> [!GM-NOTE] Keep it sealed\n> Wait for the players to investigate.',
  '## Signal table\n\n| Signal | State |\n| --- | --- |\n| Blue lanterns | Lit |',
  mediaMarkdown(id, 'Saved boardwalk artwork'),
 ].join('\n\n') + '\n\n' : '';
 const markdown = mode === 'clean-arrival' ? [
  '## Arrival',
  '> [!READ-ALOUD] First sight\n> The road disappears into low gray mist.',
  'The boardwalk begins beyond the marsh. It leads toward a sealed tower. Three blue lanterns glow among the reeds.',
  '## Departure',
  'The ferryman waits beside the red gate.',
  '| Signal | State |\n| --- | --- |\n| Red gate | Closed |',
 ].join('\n\n') + '\n' : '## Arrival\n\nThe gate is locked.\n\n' + protectedBlocks + '## Rumours\n\nThe gate is locked.\n';
 const original=markdownToTiptapDoc(markdown).doc;
 original.content?.forEach((node,index)=>{node.attrs={...node.attrs,pageBlockId:`existing-${index}`};});
 if (mode==='composed') {
  original.content!.unshift({type:'pageRow',attrs:{id:'row',min_height:160,line_mode:'border'},content:[
   {type:'pageSlot',attrs:{id:'slot-left',width:7},content:[{type:'paragraph',attrs:{pageBlockId:'row-left'},content:[{type:'text',text:'Keep the map.'}]}]},
   {type:'pageSlot',attrs:{id:'slot-right',width:5},content:[]},
  ]});
 }
 const source=mode==='composed'?'Keep the map.\n\n'+markdown:markdown;
 const presentation=mode==='plain'||mode==='protected'||mode==='clean-arrival'?null:mode==='composed'
  ?projectPresentation(original,source,original).presentation
  :{schema_version:'dmb_page_presentation_v1' as const,markdown_sha256:await testDigest(source),
    items:admittedPresentationBlocks(markdown).map(({node:_node,...binding},index)=>
      ({...binding,kind:'block' as const,id:`existing-${index}`}))};
 const html = '<h2>Arrival</h2>'
  + '<details data-md-callout="read-aloud" data-md-callout-label="First sight"><summary>Read Aloud: First sight</summary><div class="md-callout-body"><p>The road disappears into low gray mist.</p></div></details>'
  + '<p>The boardwalk begins beyond the marsh. It leads toward a sealed tower. Three blue lanterns glow among the reeds.</p>'
  + '<h2>Departure</h2><p>The ferryman waits beside the red gate.</p>'
  + '<table><tbody><tr><th>Signal</th><th>State</th></tr><tr><td>Red gate</td><td>Closed</td></tr></tbody></table>';
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],
  content:mode==='clean-arrival'?'<p></p>':presentation?hydratePresentation(source,presentation):markdownToTiptapDoc(source).doc});
 try {
  if (mode === 'clean-arrival') {
   editor.view.pasteHTML(html, new Event('paste') as ClipboardEvent);
   expect(editor.getJSON().content?.every(node => typeof node.attrs?.pageBlockId === 'string')).toBe(true);
  }
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,contentSha256:await testDigest(source),
   visibility:'internal',draftGeneration:0,selectionGeneration:0,canEdit:true,pagePresentation:presentation,savedMarkdown:source};
  const changed=vi.fn(),bridge=createBuildComposeBridge(()=>state,changed);
  const ordinaryCapture = await bridge.capture();
  expect(ordinaryCapture.contextualProse).toBe(mode === 'composed' ? undefined : true);
  expect(ordinaryCapture.editorJson).toBe(JSON.stringify(editor.getJSON()));
  const local=()=>({editor,scopeKey:'fixture-target',draftGeneration:0,canEdit:true});
  const catalog=captureProseTargetCatalog(local);
  if (mode === 'protected') {
   expect(catalog.choices.map(choice => [choice.selector, choice.section])).toEqual([
    ['passage1:insert_before', 'Arrival'], ['passage1:insert_after', 'Arrival'],
    ['passage2:insert_before', 'Rumours'], ['passage2:insert_after', 'Rumours'],
   ]);
  }
  const targetSection = mode === 'protected' ? 'Rumours' : 'Arrival';
  const offered=catalog.choices.find(choice=>choice.section===targetSection&&choice.operation==='insert_after')!;
  const location=resolveProseTarget(catalog,offered.selector,local);
  if (mode === 'protected') expect(location.from).toBe(209);
  const proof:BuildProseBoundaryTarget={schema:'dmb_build_prose_boundary_target_v1',catalog_sha256:await testDigest(JSON.stringify(catalog.choices)),
   alias:offered.selector,operation:offered.operation,from:location.from,to:location.to,before_text_sha256:await testDigest(offered.passage)};
  const originalDoc=editor.getJSON(),caret=editor.state.selection.from;
  const basis={world_id:state.worldId,document_id:state.documentId,registry_revision:state.revision,content_sha256:state.contentSha256,
   visibility:state.visibility,draft_sha256:await testDigest(tiptapJsonToSemanticMarkdown(flattenPresentation(originalDoc))),
   editor_sha256:await testDigest(JSON.stringify(originalDoc)),caret,draft_generation:0,selection_generation:0};
  await expect(bridge.restore(basis,undefined,undefined,{...proof,from:proof.from-1,to:proof.to-1})).rejects.toThrow('offered');
  const captured=await bridge.restore(basis,undefined,undefined,proof);
  if (mode === 'clean-arrival') {
   const projected = projectPresentation(originalDoc, source, markdownToTiptapDoc(source).doc, null);
   expect(projected.markdown).toBe(source);
   expect(projected.presentation).toBeNull();
   const reopened = new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],
    content:markdownToTiptapDoc(projected.markdown).doc});
   try {
    const reopenedState = {...state, editor:reopened};
    const reopenedBridge = createBuildComposeBridge(() => reopenedState, changed);
    const before = reopened.getJSON();
    expect(before).not.toEqual(originalDoc);
    const originalJson = JSON.stringify(originalDoc);
    await expect(reopenedBridge.restore(basis,undefined,undefined,proof)).rejects.toThrow('page has changed');
    const restored = await reopenedBridge.restore(basis,undefined,undefined,proof,originalJson);
    expect(restored.proseTarget).toEqual(proof);
    const markdown = 'A lantern waits at the crossing.';
    const recovery = {originalEditorJson:originalJson,markdown};
    const preparedBeforeReload = await bridge.prepareProposal(captured,markdown);
    const preparedAfterReload = await reopenedBridge.prepareProposal(restored,markdown);
    expect(await reopenedBridge.inspectProposal(basis,preparedAfterReload.afterEditorSha256,
     preparedAfterReload.afterDraftSha256,proof,recovery)).toEqual({state:'before'});
    expect(await reopenedBridge.inspectProposal(basis,preparedBeforeReload.afterEditorSha256,
     preparedBeforeReload.afterDraftSha256,proof,recovery)).toEqual({state:'changed'});
    expect(reopened.getJSON()).toEqual(before);
    expect(changed).not.toHaveBeenCalled();
    reopenedState.canEdit = false;
    await expect(reopenedBridge.restore(basis,undefined,undefined,proof,originalJson)).rejects.toThrow('editable Build page');
    reopenedState.canEdit = true;
    reopened.commands.insertContentAt(proof.from, '<p>New paragraph</p>');
    await expect(reopenedBridge.restore(basis,undefined,undefined,proof,originalJson)).rejects.toThrow('page has changed');
   } finally { reopened.destroy(); }
  }
  const hasCallouts = mode !== 'plain';
  const fragment = mode === 'clean-arrival'
  ? '> [!READ-ALOUD] Arrival\n> Beyond the marsh, a boardwalk leads toward a sealed tower. Three blue lanterns glow among the reeds.\n\n> [!GM-NOTE]\n> Wait for the players to choose whether to approach the tower.'
  : hasCallouts
   ? '> [!READ-ALOUD] Crossing\n> A second lantern lights up.\n\n> [!GM-NOTE] Wait\n> Keep the gate closed.'
   : 'Bring a second lantern.\n\nCheck the supports before dusk.';
  expect(captured.basis.caret).toBe(caret);
  expect(caret).not.toBe(proof.from);
  await expect(bridge.prepareProposal(captured, fragment + '\n\n## Unexpected heading'))
   .rejects.toThrow('must add prose or semantic callouts');
  const prepared = await bridge.prepareProposal(captured,fragment);
  expect(editor.getJSON()).toEqual(originalDoc);
  const index = editor.state.doc.resolve(proof.from).index(0);
  bridge.applyPrepared(prepared);
  const after = editor.getJSON().content!;
  expect([...after.slice(0, index), ...after.slice(index + 2)]).toEqual(originalDoc.content);
  expect(await testDigest(JSON.stringify(editor.getJSON()))).toBe(prepared.afterEditorSha256);
  if (hasCallouts) {
   expect(editor.getJSON().content).toHaveLength(originalDoc.content!.length + 2);
   const trailing = after.slice(index, index + 2);
   expect(trailing.map(node => node.type)).toEqual(['callout', 'callout']);
   if (presentation) {
    const blockIds = trailing.map(node => node.attrs?.pageBlockId);
    expect(blockIds.every(id => typeof id === 'string')).toBe(true);
    expect(new Set(blockIds).size).toBe(2);
   }
   const saved = tiptapJsonToSemanticMarkdown(flattenPresentation(editor.getJSON()));
   expect(saved).toContain(fragment);
   if (mode === 'clean-arrival') {
    const reopened = markdownToTiptapDoc(saved);
    expect(reopened.diagnostics).toEqual([]);
    expect(reopened.doc).toEqual(markdownToTiptapDoc(
      markdown.replace('\n\n## Departure', '\n\n' + fragment + '\n\n## Departure'),
    ).doc);
   }
  } else {
   expect(after.slice(index, index + 2)).toMatchObject([
    {type:'paragraph',content:[{text:'Bring a second lantern.'}]},
    {type:'paragraph',content:[{text:'Check the supports before dusk.'}]},
   ]);
   const saved = tiptapJsonToSemanticMarkdown(editor.getJSON());
   expect(saved).toContain('The gate is locked.\n\n' + fragment + '\n\n## Rumours');
   const reopened = markdownToTiptapDoc(saved);
   expect(reopened.diagnostics).toEqual([]);
   expect(tiptapJsonToSemanticMarkdown(reopened.doc)).toBe(saved);
  }
  expect(changed).toHaveBeenCalledOnce();
  editor.commands.undo();
  expect(editor.getJSON()).toEqual(originalDoc);
 } finally {editor.destroy();}
});
function setup(){
 const editor=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:'<p>Edge</p>'});
 const state:BuildComposeEditorState={editor,worldId:'elderwyld',documentId:'edge',revision:1,contentSha256:'a'.repeat(64),visibility:'internal',draftGeneration:0,selectionGeneration:0,canEdit:true};
 const changed=vi.fn();return{editor,state,changed,bridge:createBuildComposeBridge(()=>state,changed)};
}
describe('Build image insertion boundary',()=>{
 it('places an image on a newly saved plain two-paragraph page without altering either paragraph',async()=>{
  const source='Demo illustration for the fictional saved scene The empty cages.\n\nTwo empty cages stand beside a carnival wagon, waiting for the party to investigate.\n';
  const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],content:markdownToTiptapDoc(source).doc});
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(source),visibility:'internal',draftGeneration:0,selectionGeneration:0,
   canEdit:true,pagePresentation:null,savedMarkdown:source};
  const bridge=createBuildComposeBridge(()=>state,()=>{});
  try{
   editor.commands.setTextSelection(editor.state.doc.content.size-2);
   const before=editor.getJSON();const captured=await bridge.capture();
   bridge.insert(captured,mediaMarkdown(id,'Saved artwork'));
   const after=editor.getJSON();
   expect(after.content?.slice(0,2)).toEqual(before.content);
   expect(after.content?.[2]?.content?.[0]?.type).toBe('mediaImage');
   const markdown=tiptapJsonToSemanticMarkdown(after);
   expect(editor.schema.nodeFromJSON(markdownToTiptapDoc(markdown).doc).toJSON()).toEqual(after);
   editor.commands.undo();expect(editor.getJSON()).toEqual(before);
   editor.commands.redo();expect(editor.getJSON()).toEqual(after);
  }finally{editor.destroy();}
 });
 it.each(['identity-only','composed'] as const)('preserves a %s page through image placement and reopen',async mode=>{
  const source='A lantern beside the booth.\n\nThe gate is closed.\n';
  const flat=markdownToTiptapDoc(source).doc;
  flat.content?.forEach((node,index)=>{node.attrs={...node.attrs,pageBlockId:`existing-${index}`};});
  const original=mode==='composed' ? {type:'doc',content:[{type:'pageRow',attrs:{id:'row',min_height:0,line_mode:'guide'},content:[
   {type:'pageSlot',attrs:{id:'slot-left',width:6},content:[flat.content![0]]},
   {type:'pageSlot',attrs:{id:'slot-right',width:6},content:[]},
  ]},flat.content![1]]} : flat;
  const presentation=mode==='composed' ? projectPresentation(original,source,original).presentation : {
   schema_version:'dmb_page_presentation_v1' as const,markdown_sha256:await testDigest(source),
   items:admittedPresentationBlocks(source).map(({node:_node,...binding},index)=>
    ({...binding,kind:'block' as const,id:`existing-${index}`})),
  };
  const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],
   content:hydratePresentation(source,presentation)});
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(source),visibility:'internal',draftGeneration:0,selectionGeneration:0,
   canEdit:true,pagePresentation:presentation,savedMarkdown:source};
  const bridge=createBuildComposeBridge(()=>state,()=>{});
  try{
   let position=0;editor.state.doc.descendants((node,pos)=>{if(!position&&node.isText)position=pos+3;});
   editor.commands.setTextSelection(position);
   const before=editor.getJSON(),captured=await bridge.capture();
   bridge.insert(captured,mediaMarkdown(id,'Ticket'));
   const after=editor.getJSON();
   expect(after.content?.[0]).toEqual(before.content?.[0]);
   expect(after.content?.[2]).toEqual(before.content?.[1]);
   const projected=projectPresentation(after,source,before,presentation,mode==='identity-only');
   expect(editor.schema.nodeFromJSON(hydratePresentation(projected.markdown,projected.presentation!)).toJSON()).toEqual(after);
   editor.commands.undo();expect(editor.getJSON()).toEqual(before);
   editor.commands.redo();expect(editor.getJSON()).toEqual(after);
  }finally{editor.destroy();}
 });
 it.each([1,15,38])('places an image after the clicked paragraph at position %i without splitting its text',async(position)=>{
  const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],
   content:'<p>The imaginary carnival opens at dusk.</p><p>The gate stays closed.</p>'});
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:'a'.repeat(64),visibility:'internal',draftGeneration:0,selectionGeneration:0,canEdit:true};
  const bridge=createBuildComposeBridge(()=>state,()=>{});
  try{
   editor.commands.setTextSelection(position);
   const before=editor.getJSON(); const capture=await bridge.capture();
   bridge.insert(capture,mediaMarkdown(id,'Ticket'));
   const after=editor.getJSON();
   expect(after.content?.[0]).toEqual(before.content?.[0]);
   expect(after.content?.[2]).toEqual(before.content?.[1]);
   const markdown=tiptapJsonToSemanticMarkdown(after);
   expect(markdown).toContain(`![Ticket](dmb-media:${id})`);
   expect(editor.schema.nodeFromJSON(markdownToTiptapDoc(markdown).doc).toJSON()).toEqual(after);
   editor.commands.undo();expect(editor.getJSON()).toEqual(before);
   editor.commands.redo();expect(editor.getJSON()).toEqual(after);
  }finally{editor.destroy();}
 });
 it('rejects non-image input without changing the document, selection or change notification',async()=>{
  const {editor,bridge,changed}=setup();
  try{
   editor.commands.setTextSelection(2);
   const before=editor.getJSON(),selection=editor.state.selection.from,canUndo=editor.can().undo(),capture=await bridge.capture();
   expect(()=>bridge.insert(capture,'Not an image')).toThrow('Choose a saved image');
   expect(editor.getJSON()).toEqual(before);
   expect(editor.state.selection.from).toBe(selection);
   expect(editor.can().undo()).toBe(canUndo);
   expect(changed).not.toHaveBeenCalled();
  }finally{editor.destroy();}
 });
 it('refuses an unsafe document before changing the editor or notifying its owner',async()=>{
  const {editor,bridge,changed}=setup();
  try{
   editor.commands.setContent({type:'doc',content:[{type:'paragraph',content:[
    {type:'text',text:'Keep this'},{type:'hardBreak'},
   ]}]});
   editor.commands.setTextSelection(2);
   const before=editor.getJSON(),selection=editor.state.selection.from,canUndo=editor.can().undo(),capture=await bridge.capture();
   expect(()=>bridge.insert(capture,mediaMarkdown(id,'Ticket'))).toThrow(/saving|structure/i);
   expect(editor.getJSON()).toEqual(before);
   expect(editor.state.selection.from).toBe(selection);
   expect(editor.can().undo()).toBe(canUndo);
   expect(changed).not.toHaveBeenCalled();
  }finally{editor.destroy();}
 });
 it.each(['filtered','appended'] as const)('refuses an editor transaction that is %s without consuming the placement',async mode=>{
  const {editor,bridge,changed}=setup();
  try{
   const predecessor=editor.getJSON();
   editor.commands.insertContent('x');
   const key=new PluginKey(`reject-image-${mode}`);
   editor.registerPlugin(mode==='filtered'
    ? new Plugin({key,filterTransaction:transaction=>!transaction.docChanged})
    : new Plugin({key,appendTransaction:(transactions,_old,state)=>transactions.some(transaction=>transaction.docChanged)
      ? state.tr.insertText('!',1) : null}));
   editor.commands.setTextSelection(2);
   const before=editor.getJSON(),selection=editor.state.selection.from,canUndo=editor.can().undo(),capture=await bridge.capture();
   expect(()=>bridge.insert(capture,mediaMarkdown(id,'Ticket'))).toThrow('cannot apply');
   expect(editor.getJSON()).toEqual(before);expect(editor.state.selection.from).toBe(selection);
   expect(editor.can().undo()).toBe(canUndo);expect(changed).not.toHaveBeenCalled();
   expect(()=>bridge.insert(capture,mediaMarkdown(id,'Ticket'))).toThrow('cannot apply');
   editor.unregisterPlugin(key);editor.commands.undo();expect(editor.getJSON()).toEqual(predecessor);
  }finally{editor.destroy();}
 });
 it.each(['heading','list','table'] as const)('places after the whole clicked %s without changing it',async kind=>{
  const source=kind==='heading'?'## The carnival\n\nFollowing paragraph.\n'
   :kind==='list'?'- First item\n- Second item\n\nFollowing paragraph.\n'
   :'| Place | Detail |\n| --- | --- |\n| Booth | Lantern |\n\nFollowing paragraph.\n';
  const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],
   content:markdownToTiptapDoc(source).doc});
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(source),visibility:'internal',draftGeneration:0,selectionGeneration:0,canEdit:true,
   pagePresentation:null,savedMarkdown:source};
  const bridge=createBuildComposeBridge(()=>state,()=>{});
  try{
   let position=0;editor.state.doc.descendants((node,pos)=>{if(!position&&node.isText)position=pos+1;});
   editor.commands.setTextSelection(position);
   const before=editor.getJSON(),capture=await bridge.capture();
   bridge.insert(capture,mediaMarkdown(id,'Ticket'));
   const after=editor.getJSON();
   expect(after.content?.[0]).toEqual(before.content?.[0]);
   expect(after.content?.[2]).toEqual(before.content?.[1]);
   expect(editor.schema.nodeFromJSON(markdownToTiptapDoc(tiptapJsonToSemanticMarkdown(after)).doc).toJSON()).toEqual(after);
   editor.commands.undo();expect(editor.getJSON()).toEqual(before);
  }finally{editor.destroy();}
 });
 it('inserts stable image once and keeps surrounding text',async()=>{
  const {editor,bridge,changed}=setup();try{
   const captured=await bridge.capture();bridge.insert(captured,mediaMarkdown(id,'Edge at dusk'));
   expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toContain(`![Edge at dusk](dmb-media:${id})`);
   expect(editor.getText()).toContain('Edge');expect(changed).toHaveBeenCalledTimes(1);
   expect(()=>bridge.insert(captured,mediaMarkdown(id,'Edge'))).toThrow('already');
  }finally{editor.destroy();}
 });
 it('refuses a changed document without modifying it',async()=>{
  const {editor,state,bridge}=setup();try{
   const captured=await bridge.capture();state.documentId='another';
   expect(()=>bridge.insert(captured,mediaMarkdown(id,'Edge'))).toThrow('changed');
   expect(editor.getJSON()).toEqual(JSON.parse(captured.editorJson));
  }finally{editor.destroy();}
 });
});


it('inserts a saved image into a draft with Shift+Enter and blank-line runs',async()=>{
 const editor=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:'<h1>Edge</h1><p>Before<br>Next line<br><br>After</p><p>End</p>'});
 const state:BuildComposeEditorState={editor,worldId:'elderwyld',documentId:'edge',revision:1,contentSha256:'a'.repeat(64),visibility:'internal',draftGeneration:0,selectionGeneration:0,canEdit:true};
 const bridge=createBuildComposeBridge(()=>state,()=>{});
 try{
  editor.commands.setTextSelection(editor.state.doc.content.size-1);
  const before=editor.getJSON();const capture=await bridge.capture();bridge.insert(capture,mediaMarkdown(id,'Edge map'));
  const markdown=tiptapJsonToSemanticMarkdown(editor.getJSON());
  expect(markdown).toContain('Before'+String.fromCharCode(92,10)+'Next line'+String.fromCharCode(92,10).repeat(2)+'After');
  expect(markdown).toContain(`![Edge map](dmb-media:${id})`);
  const {markdownToTiptapDoc}=await import('../tiptap/markdown/markdownToTiptap');
  const reopened=markdownToTiptapDoc(markdown);expect(reopened.diagnostics).toEqual([]);
  expect(tiptapJsonToSemanticMarkdown(reopened.doc)).toBe(markdown);
  editor.commands.undo();expect(editor.getJSON()).toEqual(before);
 }finally{editor.destroy();}
});

it('preserves leading, single, repeated paragraph breaks without changing enclosing structure',async()=>{
 const {markdownToTiptapDoc}=await import('../tiptap/markdown/markdownToTiptap');
 const {semanticMarkdownSerializationDiagnostics}=await import('../tiptap/markdown/semanticMarkdownSafety');
 for(const n of [1,2,3]){
  for(const lead of [false,true]){
   const content=[...(lead?[]:[{type:'text',text:'Before',marks:[{type:'bold'}]}]),...Array.from({length:n},()=>({type:'hardBreak'})),{type:'text',text:'After'}];
   const doc={type:'doc',content:[{type:'paragraph',content}]};
   expect(semanticMarkdownSerializationDiagnostics(doc)).toEqual([]);
   const md=tiptapJsonToSemanticMarkdown(doc);const reopened=markdownToTiptapDoc(md);
   expect(reopened.diagnostics).toEqual([]);expect(reopened.doc).toEqual(doc);
  }
 }
 const trailing={type:'doc',content:[{type:'paragraph',content:[{type:'text',text:'Before'},{type:'hardBreak'}]}]};
 expect(semanticMarkdownSerializationDiagnostics(trailing).length).toBeGreaterThan(0);
});

it('places a closure-bound saved image at an explicit drop and supports one Undo',async()=>{
 const {editor,bridge,state,changed}=setup();
 document.body.appendChild(editor.view.dom);
 const controller=new AbortController();
 try{
  editor.commands.setContent('<p>Before</p><p>After</p>');editor.commands.setTextSelection(1);
  const before=editor.getJSON();
  vi.spyOn(editor.view,'posAtCoords').mockReturnValue({pos:9,inside:8});
  const pending=bridge.pickInsertion!({signal:controller.signal,mode:'drag',assetId:id});
  const event=new MouseEvent('drop',{bubbles:true,cancelable:true,clientX:10,clientY:20});
  Object.defineProperty(event,'dataTransfer',{value:{getData:(key:string)=>key==='application/x-dmb-media'?id:''}});
  editor.view.dom.dispatchEvent(event);
  const target=await pending;bridge.insert(target,mediaMarkdown(id,'Edge map'));
  expect(event.defaultPrevented).toBe(true);expect(changed).toHaveBeenCalledTimes(1);
  let count=0;editor.state.doc.descendants(node=>{if(node.type.name==='mediaImage')count++;});expect(count).toBe(1);
  const md=tiptapJsonToSemanticMarkdown(editor.getJSON());expect(md.indexOf('Before')).toBeLessThan(md.indexOf('After'));expect(md.indexOf('After')).toBeLessThan(md.indexOf('![Edge map]'));
  editor.commands.undo();expect(editor.getJSON()).toEqual(before);
  state.documentId='other';
 }finally{controller.abort();editor.view.dom.remove();editor.destroy();}
});

it('rejects foreign drops, outside positions, selection replacement and cancellation without mutation',async()=>{
 for(const scenario of ['foreign','outside','selection','abort']){
  const {editor,bridge,changed}=setup();const controller=new AbortController();const before=editor.getJSON();
  try{
   vi.spyOn(editor.view,'posAtCoords').mockReturnValue(scenario==='outside'?null:{pos:1,inside:0});
   if(scenario==='selection')editor.commands.setTextSelection({from:1,to:3});
   const pending=bridge.pickInsertion!({signal:controller.signal,mode:'drag',assetId:id});
   const observed=expect(pending).rejects.toThrow();
   if(scenario==='abort')controller.abort();
   else{const event=new MouseEvent('drop',{bubbles:true,cancelable:true});Object.defineProperty(event,'dataTransfer',{value:{getData:()=>scenario==='foreign'?'different':id}});editor.view.dom.dispatchEvent(event);expect(event.defaultPrevented).toBe(true);}
   await observed;expect(editor.getJSON()).toEqual(before);expect(changed).not.toHaveBeenCalled();
  }finally{controller.abort();editor.destroy();}
 }
});


it('recovers the original position after editor recreation and ignores a later caret', async () => {
 const first=setup();
 first.editor.commands.setContent('<p>Before</p><p>After</p>');
 first.editor.commands.setTextSelection(7);
 const captured=await first.bridge.capture(); const original=first.editor.getJSON(); first.editor.destroy();
 const next=setup();
 try {
  next.editor.commands.setContent(original); next.editor.commands.setTextSelection(1);
  next.state.draftGeneration=12; next.state.selectionGeneration=20;
  const restored=await next.bridge.restore(captured.basis);
  expect(restored.basis.caret).toBe(7); expect(next.editor.state.selection.from).toBe(1);
  next.bridge.insertProposal(restored, 'A proposed culture.');
  expect(next.editor.getText()).toContain('A proposed culture.');
  const markdown=tiptapJsonToSemanticMarkdown(next.editor.getJSON());
  expect(markdown.indexOf('Before')).toBeLessThan(markdown.indexOf('A proposed culture.'));
  expect(markdown.indexOf('A proposed culture.')).toBeLessThan(markdown.indexOf('After'));
  expect(next.changed).toHaveBeenCalledTimes(1);
  next.editor.commands.undo(); expect(next.editor.getJSON()).toEqual(original);
  expect(()=>next.bridge.insertProposal(restored,'Again')).toThrow('already');
 } finally {next.editor.destroy();}
});
it('preserves strict media placement but lets the captured proposal use its own target', async () => {
 const {editor,state,bridge}=setup();
 try {
  const captured=await bridge.capture(); editor.commands.setTextSelection(3); state.selectionGeneration++;
  expect(()=>bridge.insert(captured,'Media placement')).toThrow('changed');
  bridge.insertProposal(captured,'Proposed text');
  expect(editor.getText()).toContain('Proposed text');
 } finally {editor.destroy();}
});
it.each(['worldId','documentId','revision','contentSha256','visibility','canEdit'] as const)(
 'refuses original-anchor recovery after %s drift',async field=>{
 const {editor,state,bridge}=setup();
 try {
  const captured=await bridge.capture();
  Object.assign(state,{[field]:field==='revision'?2:field==='canEdit'?false:'different'});
  const before=editor.getJSON(); await expect(bridge.restore(captured.basis)).rejects.toThrow();
  expect(editor.getJSON()).toEqual(before);
 } finally {editor.destroy();}
});
it.each(['document','digest','draft','position','missing'] as const)('rejects %s anchor drift without mutation',async scenario=>{
 const {editor,bridge}=setup();
 try {
  const captured=await bridge.capture(); const basis={...captured.basis};
  if(scenario==='document')editor.commands.insertContent('My new writing');
  if(scenario==='digest')basis.editor_sha256='f'.repeat(64);
  if(scenario==='draft')basis.draft_sha256='f'.repeat(64);
  if(scenario==='position')basis.caret=editor.state.doc.content.size+1;
  if(scenario==='missing')delete basis.editor_sha256;
  const before=editor.getJSON();await expect(bridge.restore(basis)).rejects.toThrow();expect(editor.getJSON()).toEqual(before);
 } finally {editor.destroy();}
});
it('rejects an editor replacement during asynchronous original-anchor recovery',async()=>{
 const {editor,state,bridge}=setup();let replacement:Editor|undefined;
 try {
  const captured=await bridge.capture();const pending=bridge.restore(captured.basis);
  replacement=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:editor.getJSON()});
  state.editor=replacement;
  await expect(pending).rejects.toThrow('changed');expect(replacement.getJSON()).toEqual(editor.getJSON());
 } finally {editor.destroy();replacement?.destroy();}
});


it.each(['inline','block'])('stages an exact %s selection replacement and restores it after editor recreation',async kind=>{
 const first=setup();
 first.editor.commands.setContent(kind==='inline'?'<p>Before old text after.</p>':'<p>Before</p><p>Old text</p><p>After</p>');
 const from=kind==='inline'?8:9,to=from+8;
 first.editor.commands.setTextSelection({from,to});
 const captured=await first.bridge.capture(), before=first.editor.getJSON();
 expect(captured.basis.selection).toEqual({end:to,text:kind==='inline'?'old text':'Old text'});
 const prepared=await first.bridge.prepareProposal(captured,'New wording');
 expect(first.editor.getJSON()).toEqual(before);
 first.editor.destroy();
 const next=setup();next.editor.commands.setContent(before);next.editor.commands.setTextSelection(1);
 try{
  const restored=await next.bridge.restore(captured.basis);
  const reopened=await next.bridge.prepareProposal(restored,'New wording');
  expect(reopened.afterEditorSha256).toBe(prepared.afterEditorSha256);
  next.bridge.applyPrepared(reopened);
  expect(next.editor.getText()).toContain('Before');
  expect(next.editor.getText()).toContain(kind==='inline'?'after.':'After');
  expect(next.editor.getText()).not.toContain(kind==='inline'?'old text':'Old text');
  expect(next.editor.getText()).toContain('New wording');
  if(kind==='inline')expect(next.editor.state.doc.childCount).toBe(1);
  expect(()=>next.bridge.applyPrepared(reopened)).toThrow('already');
  next.editor.commands.undo();expect(next.editor.getJSON()).toEqual(before);
 }finally{next.editor.destroy();}
});


it('refuses stale or forged replacement targets and never uses a selection for image placement',async()=>{
 const {editor,bridge,state}=setup();
 try{
  editor.commands.setContent('<p>Old text</p><p>Keep this</p>');editor.commands.setTextSelection({from:1,to:9});
  const captured=await bridge.capture(),before=editor.getJSON();
  expect(()=>bridge.insert(captured,mediaMarkdown(id,'Image'))).toThrow('requires a caret');
  await expect(bridge.restore({...captured.basis,selection:{end:9,text:'Forged'}})).rejects.toThrow('selected passage changed');
  await expect(bridge.restore({...captured.basis,selection:{end:999,text:'Old text'}})).rejects.toThrow();
  expect(editor.getJSON()).toEqual(before);
  state.documentId='another';await expect(bridge.prepareProposal(captured,'Revision')).rejects.toThrow('changed');
  state.documentId='edge';editor.commands.insertContent('New local work');state.draftGeneration++;
  const changed=editor.getJSON();await expect(bridge.restore(captured.basis)).rejects.toThrow('changed');
  expect(editor.getJSON()).toEqual(changed);
 }finally{editor.destroy();}
});


it('replaces a selection spanning paragraphs and refuses a prepared change after new local writing',async()=>{
 const {editor,bridge,state}=setup();
 try{
  editor.commands.setContent('<p>Before</p><p>Old first</p><p>Old second</p><p>After</p>');
  const from=editor.state.doc.child(0).nodeSize+1;
  const to=from+editor.state.doc.child(1).nodeSize+editor.state.doc.child(2).content.size;
  editor.commands.setTextSelection({from,to});
  const captured=await bridge.capture(),before=editor.getJSON();
  expect(captured.basis.selection?.text).toBe('Old first\nOld second');
  const prepared=await bridge.prepareProposal(captured,'New first\n\nNew second');
  expect(editor.getJSON()).toEqual(before);
  bridge.applyPrepared(prepared);
  expect(editor.getText()).toContain('Before');expect(editor.getText()).toContain('After');
  expect(editor.getText()).not.toContain('Old');expect(editor.getText()).toContain('New second');
  editor.commands.undo();expect(editor.getJSON()).toEqual(before);
  const restored=await bridge.restore(captured.basis);
  const pending=await bridge.prepareProposal(restored,'Another version');
  editor.commands.setTextSelection(1);editor.commands.insertContent('My newer writing.');state.draftGeneration++;
  const newer=editor.getJSON();expect(()=>bridge.applyPrepared(pending)).toThrow('changed');
  expect(editor.getJSON()).toEqual(newer);
 }finally{editor.destroy();}
});


it.each(['New wording','**New wording**'])('revises selected heading text inline and preserves the heading and undo: %s',async markdown=>{
 const {editor,bridge}=setup();
 try{
  editor.commands.setContent('<h2>Before old text after</h2><p>Keep this paragraph</p>');
  editor.commands.setTextSelection({from:8,to:16});
  const captured=await bridge.capture(),before=editor.getJSON();
  expect(captured.basis.selection?.text).toBe('old text');
  const prepared=await bridge.prepareProposal(captured,markdown);
  expect(editor.getJSON()).toEqual(before);
  bridge.applyPrepared(prepared);
  expect(editor.state.doc.child(0).type.name).toBe('heading');
  expect(editor.state.doc.child(0).attrs.level).toBe(2);
  expect(editor.state.doc.child(0).textContent).toBe('Before New wording after');
  expect(editor.state.doc.child(1).textContent).toBe('Keep this paragraph');
  if(markdown.startsWith('**'))expect(editor.state.doc.child(0).child(1).marks[0].type.name).toBe('bold');
  editor.commands.undo();expect(editor.getJSON()).toEqual(before);
 }finally{editor.destroy();}
});


it('captures unsaved discussion context without write permission or a usable insertion target',async()=>{
 const {editor,state}=setup();
 try{
  editor.commands.setContent('<h2>Unsaved orchid keepers</h2><p>A newer paragraph.</p>');
  editor.commands.setTextSelection({from:1,to:8});state.canEdit=false;
  const before=editor.getJSON();
  const captured=await captureBuildDraftSnapshot(()=>state);
  expect(captured.draft_markdown).toContain('Unsaved orchid keepers');
  expect(captured.draft_markdown).toContain('A newer paragraph.');
  expect(captured).not.toHaveProperty('caret');expect(captured).not.toHaveProperty('selection');
  expect(captured).not.toHaveProperty('allowed_operations');
  expect(editor.getJSON()).toEqual(before);
  expect(Object.isFrozen(captured)).toBe(true);
  editor.commands.insertContent('My next edit');state.draftGeneration++;
  const next=await captureBuildDraftSnapshot(()=>state);
  expect(next.draft_sha256).not.toBe(captured.draft_sha256);
  expect(captured.draft_markdown).not.toContain('My next edit');
 }finally{editor.destroy();}
});

it.each(['page','world','revision','generation','editor'])('rejects a changed %s during async draft capture',async changed=>{
 const {editor,state}=setup();let replacement:Editor|undefined;
 try{
  const pending=captureBuildDraftSnapshot(()=>state);
  if(changed==='page')state.documentId='other-page';
  if(changed==='world')state.worldId='other-world';
  if(changed==='revision')state.revision++;
  if(changed==='generation')state.draftGeneration++;
  if(changed==='editor'){
   replacement=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:editor.getJSON()});
   state.editor=replacement;
  }
  await expect(pending).rejects.toThrow('working draft was captured');
 }finally{editor.destroy();replacement?.destroy();}
});


it('preserves an exact proposal across a save before preparation and insertion recovery',async()=>{
 const {editor,state,bridge,changed}=setup();
 try{
  const captured=await bridge.capture();const before=editor.getJSON();
  state.revision+=1;state.contentSha256=captured.basis.draft_sha256;
  const prepared=await bridge.prepareProposal(captured,'Proposed after save');
  expect(await bridge.inspectProposal(captured.basis,prepared.afterEditorSha256,prepared.afterDraftSha256)).toMatchObject({state:'before'});
  const restored=await bridge.restore(captured.basis);
  expect(restored.basis.registry_revision).toBe(captured.basis.registry_revision);
  const reopened=await bridge.prepareProposal(restored,'Proposed after save');
  expect(reopened.afterEditorSha256).toBe(prepared.afterEditorSha256);
  bridge.applyPrepared(reopened);expect(changed).toHaveBeenCalledTimes(1);
  expect(await bridge.inspectProposal(captured.basis,prepared.afterEditorSha256,prepared.afterDraftSha256)).toMatchObject({state:'after'});
  expect(()=>bridge.applyPrepared(reopened)).toThrow('already');
  editor.commands.undo();expect(editor.getJSON()).toEqual(before);
 }finally{editor.destroy();}
});
it.each(['older','same-revision','foreign-save','changed-format','changed-text','readonly'] as const)(
 'refuses %s even when proposal recovery follows a save',async scenario=>{
 const {editor,state,bridge}=setup();
 try{
  const captured=await bridge.capture();state.revision+=1;state.contentSha256=captured.basis.draft_sha256;
  if(scenario==='older')state.revision=0;
  if(scenario==='same-revision')state.revision=captured.basis.registry_revision;
  if(scenario==='foreign-save')state.contentSha256='c'.repeat(64);
  if(scenario==='changed-format')editor.commands.setContent('<p><strong>Edge</strong></p>');
  if(scenario==='changed-text')editor.commands.insertContent('New writing');
  if(scenario==='readonly')state.canEdit=false;
  const before=editor.getJSON();await expect(bridge.restore(captured.basis)).rejects.toThrow();
  expect(editor.getJSON()).toEqual(before);
 }finally{editor.destroy();}
});


it('prepares and inserts the typed plan once, preserves prose and supports Undo',async()=>{
 const {editor,bridge,changed}=setup();
 const reference={schema:'dmb_surface_work_plan_ref_v1' as const,world_id:'elderwyld',document_id:'edge',conversation_id:'11111111-1111-4111-8111-111111111111',source_turn_id:'22222222-2222-4222-8222-222222222222',source_answer_sha256:'b'.repeat(64),title:'Work plan'};
 try{
  const before=editor.getJSON(),captured=await bridge.capture(),prepared=await bridge.prepareWorkPlan!(captured,reference);
  expect(editor.getJSON()).toEqual(before);bridge.applyWorkPlan!(prepared);
  expect(editor.getText()).toContain('Edge');expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toContain('dmb-work-plan-v1');
  expect(changed).toHaveBeenCalledTimes(1);expect(()=>bridge.applyWorkPlan!(prepared)).toThrow();
  editor.commands.undo();expect(editor.getJSON()).toEqual(before);
 }finally{editor.destroy();}
});
it('refuses mutated or selected plan placements without modifying the editor',async()=>{
 const {editor,bridge}=setup();
 const reference={schema:'dmb_surface_work_plan_ref_v1' as const,world_id:'elderwyld',document_id:'edge',conversation_id:'11111111-1111-4111-8111-111111111111',source_turn_id:'22222222-2222-4222-8222-222222222222',source_answer_sha256:'b'.repeat(64),title:'Work plan'};
 try{
  const captured=await bridge.capture(),prepared=await bridge.prepareWorkPlan!(captured,reference);prepared.reference.title='Changed after preparation';
  expect(()=>bridge.applyWorkPlan!(prepared)).toThrow(/prepared object changed/);expect(editor.getJSON()).toEqual(JSON.parse(captured.editorJson));
  editor.commands.setTextSelection({from:1,to:3});const selected=await bridge.capture();
  await expect(bridge.prepareWorkPlan!(selected,reference)).rejects.toThrow(/insertion point/);
 }finally{editor.destroy();}
});

it('picks a plan position using a local operation token without pretending it is a media asset',async()=>{
 const {editor,bridge}=setup();document.body.append(editor.view.dom);
 try{
  editor.commands.setContent('<p>Before</p><p>After</p>');editor.commands.setTextSelection(1);
  vi.spyOn(editor.view,'posAtCoords').mockReturnValue({pos:9,inside:8});
  const pending=bridge.pickWorkPlanInsertion!({signal:new AbortController().signal,operationId:'11111111-1111-4111-8111-111111111111'});
  editor.view.dom.dispatchEvent(new MouseEvent('pointerup',{bubbles:true,clientX:10,clientY:20}));
  const captured=await pending;expect(captured.basis.caret).toBe(9);expect(captured.basis.selection).toBeUndefined();
  expect(editor.getText()).toContain('Before');expect(editor.getJSON().content?.some(node=>node.type==='surfaceWorkPlan')).toBe(false);
 }finally{editor.destroy();}
});

it('offers verify-only saved projection proof after plain spacer normalization, retaining the original receipt',async()=>{
 const {editor,state,bridge}=setup();
 try{
  editor.commands.setContent('<p></p><p>Existing author text.</p>');editor.commands.setTextSelection(editor.state.doc.content.size-1);
  const captured=await bridge.capture(),prepared=await bridge.prepareProposal(captured,'A proposed bell check.');
  bridge.applyPrepared(prepared);
  const receipt={editor:prepared.afterEditorSha256,draft:prepared.afterDraftSha256};
  const {markdownToTiptapDoc}=await import('../tiptap/markdown/markdownToTiptap');
  editor.commands.setContent(markdownToTiptapDoc(tiptapJsonToSemanticMarkdown(editor.getJSON())).doc);
  state.revision++;state.contentSha256=receipt.draft;state.draftGeneration++;
  const inspected=await bridge.inspectProposal(captured.basis,receipt.editor,receipt.draft);
  expect(inspected.state).toBe('after');expect(inspected.savedProjection).toBeDefined();
  expect(inspected.savedProjection!.editorSha256).not.toBe(receipt.editor);
  expect(prepared.afterEditorSha256).toBe(receipt.editor);expect(prepared.afterDraftSha256).toBe(receipt.draft);
  inspected.savedProjection!.assertCurrent();state.canEdit=false;
  expect(()=>inspected.savedProjection!.assertCurrent()).toThrow('permission changed');
 }finally{editor.destroy();}
});
it.each(['text','marks','media','spacers','readonly','visibility','older'] as const)('refuses %s as an unproven saved projection',async change=>{
 const {editor,state,bridge}=setup();
 try{
  const captured=await bridge.capture(),prepared=await bridge.prepareProposal(captured,'A proposed bell check.');bridge.applyPrepared(prepared);
  if(change==='text')editor.commands.insertContent('Different text');
  if(change==='marks'){editor.commands.selectAll();editor.commands.toggleBold();}
  if(change==='media')editor.commands.insertContent({type:'mediaImage',attrs:{assetId:id,alt:'Other image'}});
  if(change==='spacers')editor.commands.insertContentAt(0,{type:'paragraph'});
  if(change==='readonly')state.canEdit=false;
  if(change==='visibility')state.visibility='player_safe';
  if(change==='older')state.revision=0;
  const result=await bridge.inspectProposal(captured.basis,prepared.afterEditorSha256,prepared.afterDraftSha256);
  expect(result.state).toBe('changed');expect(result.savedProjection).toBeUndefined();
 }finally{editor.destroy();}
});

it('offers whole-body replacement independently of the real selection and replaces instead of appending',async()=>{
 const {editor,bridge,state}=setup();try{
  editor.commands.setTextSelection({from:1,to:3});
  const captured=await bridge.capture();
  expect(captured.pageBodyOffer).toEqual({end:6});
  expect(captured.basis.caret).toBe(1);expect(captured.basis.selection?.text).toBe('Ed');
  const restored=await bridge.restore(captured.basis,captured.pageBodyOffer);
  const prepared=await bridge.prepareProposal(restored,'Preparation only.\n\nOffer communication before combat.');
  bridge.applyPrepared(prepared);
  expect(editor.getJSON().content).toHaveLength(2);
  expect(editor.getText()).toBe('Preparation only.\n\nOffer communication before combat.');
  expect(editor.getText()).not.toContain('Edge');
  expect((await bridge.inspectProposal(captured.basis,prepared.afterEditorSha256,prepared.afterDraftSha256)).state).toBe('after');
  state.draftGeneration++;
  expect(()=>bridge.applyPrepared(prepared)).toThrow('already');
 }finally{editor.destroy();}
});

it('restores an interrupted whole-body preparation without replaying the wrong range',async()=>{
 const {editor,bridge}=setup();try{
  const original=await bridge.capture();
  const captured=await bridge.restore(original.basis,original.pageBodyOffer);
  const prepared=await bridge.prepareProposal(captured,'New first.\n\nNew second.');
  expect((await bridge.inspectProposal(original.basis,prepared.afterEditorSha256,prepared.afterDraftSha256)).state).toBe('before');
  const retry=await bridge.prepareProposal(await bridge.restore(original.basis,original.pageBodyOffer),prepared.markdown);
  expect(retry.afterEditorSha256).toBe(prepared.afterEditorSha256);
  bridge.applyPrepared(retry);expect(editor.getJSON().content).toHaveLength(2);
  await expect(bridge.restore(original.basis,original.pageBodyOffer)).rejects.toThrow('changed');
 }finally{editor.destroy();}
});

it('refuses a stale whole-body extent or permission without changing the document',async()=>{
 const {editor,bridge,state}=setup();try{
  const captured=await bridge.capture();
  await expect(bridge.restore(captured.basis,{end:999})).rejects.toThrow('body changed');
  state.canEdit=false;
  await expect(bridge.restore(captured.basis,captured.pageBodyOffer)).rejects.toThrow('editable');
  expect(editor.getText()).toBe('Edge');
 }finally{editor.destroy();}
});

it('refuses deleting or changing a link even in an author-edited whole-page review',async()=>{
 const {editor,bridge}=setup();try{
  editor.commands.setContent('<p><a href="https://example.org/source">Source</a> context.</p>');
  const captured=await bridge.capture();expect(captured.pageBodyOffer).toBeDefined();
  const whole=await bridge.restore(captured.basis,captured.pageBodyOffer);
  await expect(bridge.prepareProposal(whole,'No reference.')).rejects.toThrow('preserve every');
  await expect(bridge.prepareProposal(whole,'[Source](https://example.org/other) context.')).rejects.toThrow('preserve every');
  const prepared=await bridge.prepareProposal(whole,'[Source](https://example.org/source) revised context.');
  bridge.applyPrepared(prepared);expect(editor.getText()).toBe('Source revised context.');
 }finally{editor.destroy();}
});

it('does not offer a whole-body target for a retained typed work plan',async()=>{
 const {editor,bridge}=setup();
 const reference={schema:'dmb_surface_work_plan_ref_v1' as const,world_id:'elderwyld',document_id:'edge',conversation_id:'11111111-1111-4111-8111-111111111111',source_turn_id:'22222222-2222-4222-8222-222222222222',source_answer_sha256:'b'.repeat(64),title:'Work plan'};
 try{
  const captured=await bridge.capture();bridge.applyWorkPlan!(await bridge.prepareWorkPlan!(captured,reference));
  const retained=editor.getJSON();const next=await bridge.capture();
  expect(next.pageBodyOffer).toBeUndefined();expect(next.pageEndOffer).toBeUndefined();
  await expect(bridge.restore(next.basis,{end:editor.state.doc.content.size})).rejects.toThrow();
  expect(editor.getJSON()).toEqual(retained);
 }finally{editor.destroy();}
});


it('appends at the frozen page end with caret at start and preserves every original node',async()=>{
 const {editor,bridge}=setup();try{
  editor.commands.setContent('<p>First original paragraph.</p><p><a href="https://example.org/source">Second original</a> paragraph.</p>');
  editor.commands.setTextSelection(1);
  const before=editor.getJSON(),selection=editor.state.selection.toJSON();
  const captured=await bridge.capture();
  expect(captured.basis.caret).toBe(1);expect(editor.state.selection.toJSON()).toEqual(selection);
  expect(captured.pageEndOffer).toEqual({end:editor.state.doc.content.size});
  const end=await bridge.restore(captured.basis,undefined,captured.pageEndOffer);
  const prepared=await bridge.prepareProposal(end,'## Readiness\n\n- Confirm the proposed route.');
  expect(editor.getJSON()).toEqual(before);
  bridge.applyPrepared(prepared);
  expect(editor.getJSON().content?.slice(0,2)).toEqual(before.content);
  expect(editor.getJSON().content?.[2].type).toBe('heading');
  expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toContain('## Readiness');
  await expect(bridge.restore(captured.basis,undefined,captured.pageEndOffer)).rejects.toThrow('changed');
 }finally{editor.destroy();}
});

it('refuses an altered or conflicting page-end offer without falling back to caret',async()=>{
 const {editor,bridge}=setup();try{
  const captured=await bridge.capture(),before=editor.getJSON();
  await expect(bridge.restore(captured.basis,undefined,{end:999})).rejects.toThrow('end changed');
  await expect(bridge.restore(captured.basis,captured.pageBodyOffer,captured.pageEndOffer)).rejects.toThrow('Conflicting');
  expect(editor.getJSON()).toEqual(before);
 }finally{editor.destroy();}
});


it("inserts an exact saved variant link and recognizes it after Markdown reopen", async () => {
 const {editor,bridge,changed}=setup();
 const variant={worldId:'elderwyld',conversationId:id,turnId:id,reviewId:id};
 const href='/statblock?world=elderwyld&conversation='+id+'&turn='+id+'&variantReview='+id;
 try {
  const capture=await bridge.capture();
  await expect(bridge.prepareProposal(capture,`[Variant](${href})`)).rejects.toThrow(/unsupported markup/);
  await bridge.placeSavedVariantLink!(capture,variant);
  const saved=tiptapJsonToSemanticMarkdown(editor.getJSON());
  expect(saved).toContain(`[Open saved statblock variant](${href})`);
  expect(editor.getText()).toContain('Edge');
  const {markdownToTiptapDoc}=await import('../tiptap/markdown/markdownToTiptap');
  editor.commands.setContent(markdownToTiptapDoc(saved).doc);
  const reopened=await bridge.capture();
  await bridge.placeSavedVariantLink!(reopened,variant);
  expect(tiptapJsonToSemanticMarkdown(editor.getJSON())).toBe(saved);
  expect(changed).toHaveBeenCalledTimes(1);
 } finally { editor.destroy(); }
});

it('applies canonical Read Aloud and GM Note blocks and reopens their saved Markdown', async () => {
  const { editor, bridge, changed } = setup();
  const { markdownToTiptapDoc } = await import('../tiptap/markdown/markdownToTiptap');
  try {
    editor.commands.setContent('<h2>Arrival</h2><p>The tower remains sealed.</p><h2>Departure</h2><p>The ferryman waits beside the red gate.</p>');
    const arrivalParagraphEnd = editor.state.doc.child(0).nodeSize + editor.state.doc.child(1).nodeSize - 1;
    editor.commands.setTextSelection(arrivalParagraphEnd);
    const before = editor.getJSON();
    const target = await bridge.capture();
    const fragment = [
      '> [!READ-ALOUD] Crossing',
      '> Three lanterns flicker above the boards.',
      '',
      '> [!GM-NOTE] Pause',
      '> Wait for the players to choose.',
    ].join('\n');
    const prepared = await bridge.prepareProposal(target, fragment);
    expect(editor.getJSON()).toEqual(before);
    bridge.applyPrepared(prepared);
    expect(changed).toHaveBeenCalledTimes(1);

    const saved = tiptapJsonToSemanticMarkdown(editor.getJSON());
    expect(saved).toContain('The tower remains sealed.');
    expect(saved).toContain('## Departure\n\nThe ferryman waits beside the red gate.');
    expect(saved.indexOf('> [!READ-ALOUD] Crossing')).toBeGreaterThan(saved.indexOf('## Arrival'));
    expect(saved.indexOf('> [!GM-NOTE] Pause')).toBeGreaterThan(saved.indexOf('> [!READ-ALOUD] Crossing'));
    expect(saved.indexOf('> [!GM-NOTE] Pause')).toBeLessThan(saved.indexOf('## Departure'));

    const reopened = markdownToTiptapDoc(saved);
    expect(reopened.diagnostics).toEqual([]);
    expect(reopened.doc.content?.filter(node => node.type === 'callout')).toEqual([
      {
        type: 'callout',
        attrs: { kind: 'read-aloud', label: 'Crossing' },
        content: [{ type: 'paragraph', content: [{ type: 'text', text: 'Three lanterns flicker above the boards.' }] }],
      },
      {
        type: 'callout',
        attrs: { kind: 'gm-note', label: 'Pause' },
        content: [{ type: 'paragraph', content: [{ type: 'text', text: 'Wait for the players to choose.' }] }],
      },
    ]);
    expect(tiptapJsonToSemanticMarkdown(reopened.doc)).toBe(saved);
  } finally {
    editor.destroy();
  }
});

it('places an image while retaining an unsaved empty paragraph and supports undo',async()=>{
 const source='First paragraph.\n\nSecond paragraph.\n';
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],content:markdownToTiptapDoc(source).doc});
 const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,contentSha256:await testDigest(source),visibility:'internal',draftGeneration:0,selectionGeneration:0,canEdit:true,pagePresentation:null,savedMarkdown:source};
 const bridge=createBuildComposeBridge(()=>state,()=>{});
 try{
  editor.commands.insertContentAt(editor.state.doc.content.size,{type:'paragraph'});
  editor.commands.setTextSelection(4);
  const before=editor.getJSON(), captured=await bridge.capture();
  bridge.insert(captured,mediaMarkdown(id,'Saved artwork'));
  const after=editor.getJSON();
  expect(after.content?.[0]).toEqual(before.content?.[0]);
  expect(after.content?.slice(2)).toEqual(before.content?.slice(1));
  const saved=projectPresentation(after,source,before);
  expect(saved.presentation?.schema_version).toBe('dmb_page_presentation_v2');
  expect(hydratePresentation(saved.markdown,saved.presentation).content?.at(-1)?.content).toBeUndefined();
  editor.commands.undo(); expect(editor.getJSON()).toEqual(before);
  editor.commands.redo(); expect(editor.getJSON()).toEqual(after);
 }finally{editor.destroy();}
});

it.each([['one', ['blank-a']], ['multiple', ['blank-a', 'blank-b']]] as const)(
 'captures and round-trips a blank page with %s retained empty paragraph identities', async (_name, ids) => {
  const presentation = {schema_version:'dmb_page_presentation_v2' as const, markdown_sha256:await testDigest(''),
   items:ids.map(id=>({kind:'empty_paragraph' as const,id}))};
  const editor = new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],
   content:hydratePresentation('',presentation)});
  try {
   const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
    contentSha256:await testDigest(''),visibility:'internal',draftGeneration:0,selectionGeneration:0,
    canEdit:true,pagePresentation:presentation,savedMarkdown:''};
   const before=editor.getJSON(),bridge=createBuildComposeBridge(()=>state,vi.fn());
   const captured=await bridge.capture();
   expect(captured.emptyPage).toBe(true);
   expect(captured.pageBodyOffer).toBeUndefined();
   expect(captured.pageEndOffer).toBeUndefined();
   const prepared=await bridge.prepareProposal(captured,'The first timeline entry.');
   expect(editor.getJSON()).toEqual(before);
   bridge.applyPrepared(prepared);
   expect(editor.getText()).toContain('The first timeline entry.');
   expect(()=>bridge.applyPrepared(prepared)).toThrow('already');
   const projected=projectPresentation(editor.getJSON(),'',before,presentation);
   expect(projected.presentation).not.toBeNull();
   for (const id of ids) expect(projected.presentation!.items.some(item=>item.id===id)).toBe(true);
   const reopened=editor.schema.nodeFromJSON(hydratePresentation(projected.markdown,projected.presentation)).toJSON();
   expect(reopened).toEqual(editor.getJSON());
  } finally { editor.destroy(); }
 });

it('rejects stale or unverified blank-page presentation targets without changing the editor',async()=>{
 const presentation={schema_version:'dmb_page_presentation_v2' as const,markdown_sha256:await testDigest(''),
  items:[{kind:'empty_paragraph' as const,id:'blank-a'}]};
 const editor=new Editor({extensions:[...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,...PAGE_COMPOSER_EXTENSIONS],
  content:hydratePresentation('',presentation)});
 try{
  const state:BuildComposeEditorState={editor,worldId:'fixture-world',documentId:'fixture-page',revision:1,
   contentSha256:await testDigest(''),visibility:'internal',draftGeneration:0,selectionGeneration:0,
   canEdit:true,pagePresentation:presentation,savedMarkdown:''};
  const bridge=createBuildComposeBridge(()=>state,vi.fn()),before=editor.getJSON(),captured=await bridge.capture();
  expect(bridge.canAutomaticallyApply!()).toBe(true);
  state.manualSaveRequired=true;expect(bridge.canAutomaticallyApply!()).toBe(false);
  state.manualSaveRequired=false;
  await expect(bridge.restore(captured.basis,{end:editor.state.doc.content.size})).rejects.toThrow('presentation layout');
  await expect(bridge.restore(captured.basis,undefined,{end:editor.state.doc.content.size})).rejects.toThrow('presentation layout');
  state.pagePresentation={...presentation,items:[{kind:'empty_paragraph',id:'different'}]};
  await expect(bridge.prepareProposal(captured,'A first entry.')).rejects.toThrow('changed');
  expect(editor.getJSON()).toEqual(before);
  const recaptured=await bridge.capture();
  expect(recaptured.emptyPage).toBeUndefined();
  expect(recaptured.pageBodyOffer).toBeUndefined();
  state.canEdit=false;
  await expect(bridge.capture()).rejects.toThrow('editable');
 }finally{editor.destroy();}
});
