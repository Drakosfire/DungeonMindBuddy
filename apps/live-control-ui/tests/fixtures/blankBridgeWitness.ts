/** Offline synthetic witness for the editor/App ownership test. */
import {readFileSync} from 'node:fs';
import {webcrypto} from 'node:crypto';
import {JSDOM} from 'jsdom';

const input=JSON.parse(readFileSync(0,'utf8'));
const dom=new JSDOM('<!doctype html><html><body></body></html>');
for(const [name,value] of Object.entries({window:dom.window,document:dom.window.document,
 navigator:dom.window.navigator,Node:dom.window.Node,Event:dom.window.Event,CustomEvent:dom.window.CustomEvent,
 MutationObserver:dom.window.MutationObserver,crypto:webcrypto,cancelAnimationFrame:()=>{}}))
 Object.defineProperty(globalThis,name,{value,configurable:true});
const {Editor}=await import('@tiptap/core');
const {DEFAULT_MARKDOWN_EDITOR_EXTENSIONS}=await import('../../src/tiptap/MarkdownEditorCore');
const {tiptapJsonToSemanticMarkdown}=await import('../../src/tiptap/markdown/calloutMarkdown');
const {markdownToTiptapDoc}=await import('../../src/tiptap/markdown/markdownToTiptap');
const {createBuildComposeBridge}=await import('../../src/buildSurface/buildComposeBridge');
const basis=input.basis;
const editor=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,
 content:input.mode==='inspect'?markdownToTiptapDoc(input.savedMarkdown).doc:'<p></p>'});
const state={editor,worldId:basis.world_id,documentId:basis.document_id,
 revision:input.mode==='inspect'?input.savedRevision:basis.registry_revision,
 contentSha256:input.mode==='inspect'?input.savedDigest:basis.content_sha256,
 visibility:basis.visibility,draftGeneration:basis.draft_generation,selectionGeneration:basis.selection_generation,
 canEdit:true,pagePresentation:null,savedMarkdown:input.mode==='inspect'?input.savedMarkdown:''};
const bridge=createBuildComposeBridge(()=>state,()=>{});
try{
 if(input.mode==='inspect'){
  const inspection=await bridge.inspectProposal(basis,input.afterEditorSha256,input.afterDraftSha256);
  console.log(JSON.stringify({state:inspection.state,markdown:tiptapJsonToSemanticMarkdown(editor.getJSON())}));
 }else{
  const captured=await bridge.capture();
  if(input.mode==='capture')console.log(JSON.stringify({basis:captured.basis,draft:captured.draftMarkdown,
   pageBodyOffer:captured.pageBodyOffer,pageEndOffer:captured.pageEndOffer}));
  else if(input.mode==='apply'){
   if(JSON.stringify(captured.basis)!==JSON.stringify(basis))throw new Error('Captured basis changed');
   const chosen=await bridge.restore(basis,input.target==='page_body'?captured.pageBodyOffer:undefined,
    input.target==='page_end'?captured.pageEndOffer:undefined);
   const prepared=await bridge.prepareProposal(chosen,input.replacement);
   bridge.applyPrepared(prepared);
   console.log(JSON.stringify({afterEditorSha256:prepared.afterEditorSha256,afterDraftSha256:prepared.afterDraftSha256,
    markdown:tiptapJsonToSemanticMarkdown(editor.getJSON())}));
  }else throw new Error('Unsupported witness mode');
 }
}finally{editor.destroy();dom.window.close();}
