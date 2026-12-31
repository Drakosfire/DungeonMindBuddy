import {StrictMode,type ReactNode} from 'react';
import {act,cleanup,renderHook} from '@testing-library/react';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {composerDraftStorageKey,useWorldComposerDrafts,useWorldHeldDrafts,useConversationComposerDrafts,COMPOSER_DRAFT_READ_WARNING,COMPOSER_DRAFT_WRITE_WARNING} from './conversationComposerDrafts';
beforeEach(()=>sessionStorage.clear());
afterEach(()=>{cleanup();vi.restoreAllMocks();sessionStorage.clear();});
const wrap=({children}:{children:ReactNode})=><StrictMode>{children}</StrictMode>;

it("isolates World drafts by account, rejects foreign references and keeps their original bytes",()=>{
 const row={text:"Look here",references:[{schema:"dmb_authored_graph_reference_v1" as const,managed_world_id:"A",
   native_world_id:"native",binding_version:1,graph_revision:"rev",node_id:"gate",label:"Gate"}]};
 const hook=renderHook(({account,world})=>useWorldComposerDrafts(account,world),{initialProps:{account:"gm",world:"A"}});
 act(()=>hook.result.current.setComposerDrafts({"build:doc":row}));
 hook.rerender({account:"other",world:"A"});
 expect(hook.result.current.composerDrafts).toEqual({});
 hook.rerender({account:"gm",world:"B"});
 expect(hook.result.current.composerDrafts).toEqual({});
 hook.unmount();
 const key=composerDraftStorageKey(JSON.stringify(["gm","A"]));
 const corrupt=JSON.parse(sessionStorage.getItem(key)!);
 corrupt.drafts["build:doc"].references[0].managed_world_id="B";
 const bytes=JSON.stringify(corrupt);
 sessionStorage.setItem(key,bytes);
 const restored=renderHook(()=>useWorldComposerDrafts("gm","A"));
 expect(restored.result.current.composerDrafts).toEqual({});
 expect(restored.result.current.composerDraftWarning).toBe(COMPOSER_DRAFT_READ_WARNING);
 act(()=>restored.result.current.setComposerDrafts({"build:doc":"Fresh text"}));
 expect(sessionStorage.getItem(key)).toBe(bytes);
});

it('persists exact text synchronously, isolates work slots, and restores after remount',()=>{
 const first=renderHook(()=>useConversationComposerDrafts('world'),{wrapper:wrap});
 const text='  lantern 🕯️\nunfinished thought  ';
 act(()=>first.result.current.setComposerDrafts({'build:doc':text,'plan:plan':'Plan thought','play:run':'Run thought'}));
 const stored=JSON.parse(sessionStorage.getItem(composerDraftStorageKey('world'))!);
 expect(stored.drafts['build:doc']).toBe(text);
 first.unmount();
 const next=renderHook(()=>useConversationComposerDrafts('world'),{wrapper:wrap});
 expect(next.result.current.composerDrafts).toEqual(stored.drafts);
 act(()=>next.result.current.setComposerDrafts(d=>({...d,'build:doc':''})));
 expect(JSON.parse(sessionStorage.getItem(composerDraftStorageKey('world'))!).drafts).toEqual({'plan:plan':'Plan thought','play:run':'Run thought'});
 act(()=>next.result.current.setComposerDrafts({}));
 expect(sessionStorage.getItem(composerDraftStorageKey('world'))).toBeNull();
});

it('retains consecutive functional edits once each under Strict Mode',()=>{
 const hook=renderHook(()=>useConversationComposerDrafts('world'),{wrapper:wrap});
 const writes=vi.spyOn(Storage.prototype,'setItem');
 act(()=>{
  hook.result.current.setComposerDrafts(d=>({...d,'build:doc':'first'}));
  hook.result.current.setComposerDrafts(d=>({...d,'play:run':'next'}));
 });
 expect(hook.result.current.composerDrafts).toEqual({'build:doc':'first','play:run':'next'});
 expect(writes).toHaveBeenCalledTimes(2);
 expect(JSON.parse(sessionStorage.getItem(composerDraftStorageKey('world'))!).drafts).toEqual(hook.result.current.composerDrafts);
});

it('warns if storage silently fails to retain a write',()=>{
 const hook=renderHook(()=>useConversationComposerDrafts('world'));
 vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>undefined);
 act(()=>hook.result.current.setComposerDrafts({'build:doc':'keep locally'}));
 expect(hook.result.current.composerDraftWarning).toBe(COMPOSER_DRAFT_WRITE_WARNING);
 expect(hook.result.current.composerDrafts['build:doc']).toBe('keep locally');
});

it('loads each World on a prop change and rejects a retired World setter',()=>{
 const hook=renderHook(({world})=>useConversationComposerDrafts(world),{initialProps:{world:'A'}});
 act(()=>hook.result.current.setComposerDrafts({'build:doc':'A only'}));
 const retired=hook.result.current.setComposerDrafts;
 hook.rerender({world:'B'});
 expect(hook.result.current.composerDrafts).toEqual({});
 act(()=>hook.result.current.setComposerDrafts({'build:doc':'B only'}));
 act(()=>retired({'build:doc':'late A callback'}));
 expect(hook.result.current.composerDrafts).toEqual({'build:doc':'B only'});
 hook.rerender({world:'A'});
 expect(hook.result.current.composerDrafts).toEqual({'build:doc':'A only'});
});

it.each(['not json',
 ...['["registered","combat","plan:foreign"]','["registered",42,"workspace:atlas"]',
  '["registered",null,"workspace:atlas","unknown"]','["registered",'].map(key=>
  JSON.stringify({schema:'dmb_conversation_composer_drafts_v1',world_id:'world',drafts:{[key]:'preserve'}})),
 JSON.stringify({schema:'dmb_conversation_composer_drafts_v1',world_id:'world',drafts:{'build:doc':'original'},unknown_future_state:'preserve'}),JSON.stringify({schema:'dmb_conversation_composer_drafts_v1',world_id:'other',drafts:{'build:doc':'foreign'}}),
 JSON.stringify({schema:'dmb_conversation_composer_drafts_v1',world_id:'world',drafts:{'build:doc':42}})])('preserves unreadable or foreign bytes without exposing them: %s',raw=>{
 const key=composerDraftStorageKey('world');sessionStorage.setItem(key,raw);
 const hook=renderHook(()=>useConversationComposerDrafts('world'));
 expect(hook.result.current.composerDrafts).toEqual({});
 expect(hook.result.current.composerDraftWarning).toBe(COMPOSER_DRAFT_READ_WARNING);
 act(()=>hook.result.current.setComposerDrafts({'build:doc':'new in-memory text'}));
 expect(hook.result.current.composerDrafts['build:doc']).toBe('new in-memory text');
 expect(sessionStorage.getItem(key)).toBe(raw);
});

it('keeps typing on write failure, then records the latest text after access recovers',()=>{
 const hook=renderHook(()=>useConversationComposerDrafts('world'));
 const denied=vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new DOMException('quota','QuotaExceededError');});
 act(()=>hook.result.current.setComposerDrafts({'build:doc':'first'}));
 expect(hook.result.current.composerDrafts['build:doc']).toBe('first');
 expect(hook.result.current.composerDraftWarning).toBe(COMPOSER_DRAFT_WRITE_WARNING);
 denied.mockRestore();
 act(()=>hook.result.current.setComposerDrafts(d=>({...d,'build:doc':'latest'})));
 expect(hook.result.current.composerDraftWarning).toBeNull();
 expect(JSON.parse(sessionStorage.getItem(composerDraftStorageKey('world'))!).drafts['build:doc']).toBe('latest');
});

it('does not overwrite unknown stored work after a denied read',()=>{
 const key=composerDraftStorageKey('world');sessionStorage.setItem(key,'retained bytes');
 const denied=vi.spyOn(Storage.prototype,'getItem').mockImplementation(()=>{throw new DOMException('denied','SecurityError');});
 const hook=renderHook(()=>useConversationComposerDrafts('world'));
 expect(hook.result.current.composerDraftWarning).toBe(COMPOSER_DRAFT_READ_WARNING);
 denied.mockRestore();
 act(()=>hook.result.current.setComposerDrafts({'build:doc':'new'}));
 expect(sessionStorage.getItem(key)).toBe('retained bytes');
});

it('keeps independent tab session stores separate for the same World and work',()=>{
 const descriptor=Object.getOwnPropertyDescriptor(window,'sessionStorage')!;
 function store():Storage{const values=new Map<string,string>();return {get length(){return values.size;},clear:()=>values.clear(),key:i=>[...values.keys()][i]??null,
  getItem:key=>values.get(key)??null,setItem:(key,value)=>{values.set(key,value);},removeItem:key=>{values.delete(key);}};}
 const a=store(),b=store();
 try{
  Object.defineProperty(window,'sessionStorage',{value:a,configurable:true});
  const first=renderHook(()=>useConversationComposerDrafts('world'));
  act(()=>first.result.current.setComposerDrafts({'build:doc':'Tab A'}));first.unmount();
  Object.defineProperty(window,'sessionStorage',{value:b,configurable:true});
  const second=renderHook(()=>useConversationComposerDrafts('world'));
  expect(second.result.current.composerDrafts).toEqual({});
  act(()=>second.result.current.setComposerDrafts({'build:doc':'Tab B'}));second.unmount();
  Object.defineProperty(window,'sessionStorage',{value:a,configurable:true});
  const restored=renderHook(()=>useConversationComposerDrafts('world'));
  expect(restored.result.current.composerDrafts['build:doc']).toBe('Tab A');restored.unmount();
  expect(JSON.parse(b.getItem(composerDraftStorageKey('world'))!).drafts['build:doc']).toBe('Tab B');
 }finally{Object.defineProperty(window,'sessionStorage',descriptor);}
});


it('retires a first-World setter after A to B to A',()=>{
 const hook=renderHook(({world})=>useConversationComposerDrafts(world),{initialProps:{world:'A'}});
 act(()=>hook.result.current.setComposerDrafts({'build:doc':'original A'}));
 const retired=hook.result.current.setComposerDrafts;
 hook.rerender({world:'B'});hook.rerender({world:'A'});
 act(()=>hook.result.current.setComposerDrafts({'build:doc':'new A'}));
 const bytes=sessionStorage.getItem(composerDraftStorageKey('A'));
 act(()=>retired({'build:doc':'stale A'}));
 expect(hook.result.current.composerDrafts['build:doc']).toBe('new A');
 expect(sessionStorage.getItem(composerDraftStorageKey('A'))).toBe(bytes);
});

it('retires an unmounted setter before a newer same-World registry edits',()=>{
 const first=renderHook(()=>useConversationComposerDrafts('A'));
 const retired=first.result.current.setComposerDrafts;first.unmount();
 const next=renderHook(()=>useConversationComposerDrafts('A'));
 act(()=>next.result.current.setComposerDrafts({'build:doc':'new current text'}));
 const bytes=sessionStorage.getItem(composerDraftStorageKey('A'));
 act(()=>retired({'build:doc':'late retired text'}));
 expect(sessionStorage.getItem(composerDraftStorageKey('A'))).toBe(bytes);
});

it.each([false,true])('keeps failed or blocked World memory through navigation: blocked=%s',blocked=>{
 if(blocked)sessionStorage.setItem(composerDraftStorageKey('A'),'unknown retained bytes');
 const hook=renderHook(({world})=>useConversationComposerDrafts(world),{initialProps:{world:'A'}});
 const denied=vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new DOMException('quota','QuotaExceededError');});
 act(()=>hook.result.current.setComposerDrafts({'build:doc':'new memory-only A'}));
 const warning=hook.result.current.composerDraftWarning;
 denied.mockRestore();hook.rerender({world:'B'});hook.rerender({world:'A'});
 expect(hook.result.current.composerDrafts['build:doc']).toBe('new memory-only A');
 expect(hook.result.current.composerDraftWarning).toBe(warning);
});

it("isolates held drafts across Worlds and accounts with storage scoped to the tab",()=>{
  const initialProps={account:"gm",world:"A"};
  const {result,rerender,unmount}=renderHook(({account,world})=>useWorldHeldDrafts(account,world),{initialProps});
  act(()=>result.current.keep(["Keep the original text.  "]));
  rerender({account:"other",world:"A"});
  expect(result.current.entries).toEqual({});
  rerender({account:"gm",world:"B"});
  expect(result.current.entries).toEqual({});
  unmount();
  const restored=renderHook(()=>useWorldHeldDrafts("gm","A"));
  expect(Object.values(restored.result.current.entries)).toEqual(["Keep the original text.  "]);
});
