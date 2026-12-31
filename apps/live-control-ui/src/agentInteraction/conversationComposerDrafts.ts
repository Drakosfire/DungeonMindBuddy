import {createContext,createElement,useCallback,useContext,useLayoutEffect,useMemo,useRef,useState,useSyncExternalStore,type ReactNode,type SetStateAction} from 'react';

import {isWorldSelection} from "./authoredGraphReferences";
import type {AuthoredReference} from "../api/types";
import {clientKey} from "./conversationController";

export type WorldDraft = string | {text:string; references:readonly AuthoredReference[]};
export type WorldDrafts = Record<string,WorldDraft>;

export function worldDraft(text:string,references?:readonly AuthoredReference[]):WorldDraft {
  return references?.length ? {text,references} : text;
}

function validWorldDraft(entry:unknown,scope:string) {
  if (typeof entry==="string") return true;
  if (!entry || typeof entry!=="object" || Object.keys(entry).sort().join(",")!=="references,text"
      || !("text" in entry) || typeof entry.text!=="string" || !("references" in entry)) return false;
  const [,world]=JSON.parse(scope);
  return isWorldSelection(entry.references,world) && entry.references.length>0;
}

export const COMPOSER_DRAFT_WRITE_WARNING = 'This tab couldn’t save your unsent text. Keep a copy before reloading.';
export const COMPOSER_DRAFT_READ_WARNING = 'Saved unsent text couldn’t be read. Keep a copy of new typing before reloading.';
const schema = 'dmb_conversation_composer_drafts_v1';
export const composerDraftStorageKey = (worldId:string) => `dmb:conversation-composer-drafts:v1:${encodeURIComponent(worldId)}`;
const heldDraftStorageKey = (worldId:string) => `dmb:conversation-held-drafts:v1:${encodeURIComponent(worldId)}`;
type Drafts<T extends WorldDraft=string> = Record<string,T>;
interface Snapshot<T extends WorldDraft> {worldId:string|null;drafts:Drafts<T>;warning:string|null;readBlocked:boolean}

export function registeredDraftKey(route:string|null|undefined, workspace:string) {
  return JSON.stringify(["registered",route,workspace]);
}

// A pending message belongs to the first workspace that admits it. Keep
// older unsent messages underneath it, including through a tab reload.
function admittedKey(destination:string,index:number) {
  return JSON.stringify(["admitted",destination,index]);
}

// During a thread switch earlier drafts can exist only in memory. A saved
// continuation above them must stay reachable after reload or cancellation.
function admittedSlots(drafts:WorldDrafts,destination:string,underlying?:WorldDrafts) {
  const prefix=JSON.stringify(["admitted",destination]).slice(0,-1)+",";
  return Object.keys(drafts).filter(key=>key.startsWith(prefix) && (drafts[key] || underlying?.[key]))
    .map(key=>({key,index:Number(key.slice(prefix.length,-1))}))
    .sort((a,b)=>a.index-b.index);
}

export function composerSlots(drafts:WorldDrafts,destination:string) {
  const top=admittedSlots(drafts,destination).at(-1);
  if (top) return {current:top.key,available:admittedKey(destination,top.index+1)};
  return {current:destination,available:drafts[destination]?admittedKey(destination,0):destination};
}

export function bindPendingDraft<T extends WorldDraft>(drafts:Drafts<T>,from:string,to:string):Drafts<T> {
  // An empty staged value records a clear while thread selection is pending.
  if (from===to || !Object.prototype.hasOwnProperty.call(drafts,from)) return drafts;
  const next={...drafts,[to]:drafts[from]};
  delete next[from];
  return next;
}

function validDraftKey(key:string) {
  if (!key.startsWith('["admitted",')) return validDestination(key);
  const parts:unknown=JSON.parse(key);
  if (!Array.isArray(parts) || parts.length!==3) return false;
  const [,destination,index]=parts;
  return typeof destination==="string" && validDestination(destination)
    && Number.isSafeInteger(index) && index>=0 && admittedKey(destination,index)===key;
}

function validDestination(key:string) {
  if (/^(build|plan|play|workspace):.+$/.test(key)) return true;
  if (!key.startsWith('["registered",')) return false;
  const parts:unknown=JSON.parse(key);
  if (!Array.isArray(parts) || parts.length!==3) return false;
  const [,route,workspace]=parts;
  return (route===null || (typeof route==="string" && !!route.trim()))
    && typeof workspace==="string" && /^workspace:[a-zA-Z0-9._:-]{1,128}$/.test(workspace)
    && registeredDraftKey(route,workspace)===key;
}

type DraftStorage = {
  key:(scope:string)=>string;
  validKey:(key:string)=>boolean;
  schema:string;
};
const composerStorage:DraftStorage = {key:composerDraftStorageKey,validKey:validDraftKey,schema};
const heldStorage:DraftStorage = {
  key:heldDraftStorageKey,
  validKey:key=>/^[a-f0-9-]{36}$/i.test(key),
  schema:"dmb_conversation_held_drafts_v1",
};

function load<T extends WorldDraft>(worldId:string|null,valid:(entry:unknown,scope:string)=>boolean,storage:DraftStorage):Snapshot<T> {
  const empty:Snapshot<T>={worldId,drafts:{},warning:null,readBlocked:false};
  if(!worldId)return empty;
  try {
    const raw=window.sessionStorage.getItem(storage.key(worldId));
    if(raw===null)return empty;
    const value=JSON.parse(raw);
    if(!value||Object.keys(value).sort().join(',')!=='drafts,schema,world_id'||value.schema!==storage.schema||value.world_id!==worldId||!value.drafts
      ||typeof value.drafts!=='object'||Array.isArray(value.drafts)
      ||!Object.entries(value.drafts).every(([key,text])=>storage.validKey(key)&&valid(text,worldId)))
      throw new Error('Invalid composer recovery scope or shape');
    return {...empty,drafts:value.drafts};
  } catch {
    // Unknown bytes remain intact. New typing must not erase a failed recovery.
    return {...empty,warning:COMPOSER_DRAFT_READ_WARNING,readBlocked:true};
  }
}

/** Page lifetime owns memory; sessionStorage owns only the reload copy. */
class DraftStore<T extends WorldDraft> {
  constructor(private valid:(entry:unknown,scope:string)=>boolean,private storage=composerStorage) {}
  private worlds=new Map<string|null,Snapshot<T>>();
  private listeners=new Set<()=>void>();
  subscribe=(listener:()=>void)=>{this.listeners.add(listener);return()=>{this.listeners.delete(listener);};};
  snapshot=(worldId:string|null):Snapshot<T>=>{
    let value=this.worlds.get(worldId);
    if(!value){value=load<T>(worldId,this.valid,this.storage);this.worlds.set(worldId,value);}
    return value;
  };
  update(worldId:string|null,action:SetStateAction<Drafts<T>>){
    const before=this.snapshot(worldId);
    const drafts=typeof action==='function'?action(before.drafts):action;
    if(drafts===before.drafts)return before.warning===null;
    let warning=before.warning;
    if(worldId&&!before.readBlocked){
      try {
        const retained=Object.fromEntries(Object.entries(drafts).filter(([,text])=>text!==''));
        const key=this.storage.key(worldId);
        const bytes=Object.keys(retained).length?JSON.stringify({schema:this.storage.schema,world_id:worldId,drafts:retained}):null;
        if(bytes!==null)window.sessionStorage.setItem(key,bytes);
        else window.sessionStorage.removeItem(key);
        if(window.sessionStorage.getItem(key)!==bytes)throw new Error('Composer recovery write was not retained');
        warning=null;
      } catch {warning=COMPOSER_DRAFT_WRITE_WARNING;}
    }
    this.worlds.set(worldId,{...before,drafts,warning});
    for(const listener of [...this.listeners])listener();
    return warning===null;
  }
}
function createStores(){
  return {
    text:new DraftStore<string>(entry=>typeof entry==="string"),
    world:new DraftStore<WorldDraft>(validWorldDraft),
    held:new DraftStore<WorldDraft>(validWorldDraft,heldStorage),
  };
}
const DraftOwner=createContext<ReturnType<typeof createStores>|null>(null);
export function ConversationComposerDraftProvider({children}:{children:ReactNode}){
  const [owner]=useState(createStores);
  return createElement(DraftOwner.Provider,{value:owner},children);
}

function useStores(){
  const shared=useContext(DraftOwner);
  const [isolated]=useState(createStores);
  return shared??isolated;
}

export function useConversationComposerDrafts(worldId:string|null) {
  return useScopedDrafts(useStores().text,worldId);
}

export function useWorldComposerDrafts(account:string,world:string) {
  return useScopedDrafts(useStores().world,JSON.stringify([account,world]));
}

export function useWorldHeldDrafts(account:string,world:string) {
  const store=useStores().held;
  const scope=JSON.stringify([account,world]);
  const held=useSyncExternalStore(store.subscribe,()=>store.snapshot(scope),()=>store.snapshot(scope));
  const keep=useCallback((drafts:WorldDraft[])=>{
    if (!drafts.length) return;
    // Retired owners can finish an exact outcome check during teardown.
    // They may keep text only in the account and World they originally owned.
    const added=Object.fromEntries(drafts.map(draft=>[clientKey(),draft]));
    store.update(scope,previous=>({...previous,...added}));
  },[store,scope]);
  const remove=(key:string)=>store.update(scope,previous=>{
    if (!Object.hasOwn(previous,key)) return previous;
    const next={...previous};
    delete next[key];
    return next;
  });
  return {entries:held.drafts,warning:held.warning,keep,remove};
}

/** One active writer, retired consumer callbacks never regain authority. */
function useScopedDrafts<T extends WorldDraft>(owner:DraftStore<T>,worldId:string|null) {
  const lifecycle=useRef({owner,worldId,epoch:0,mounted:true});
  if(lifecycle.current.owner!==owner||lifecycle.current.worldId!==worldId)
    lifecycle.current={owner,worldId,epoch:lifecycle.current.epoch+1,mounted:lifecycle.current.mounted};
  const epoch=lifecycle.current.epoch;
  useLayoutEffect(()=>{lifecycle.current.mounted=true;return()=>{lifecycle.current.mounted=false;};},[owner]);
  const snapshot=useSyncExternalStore(owner.subscribe,()=>owner.snapshot(worldId),()=>owner.snapshot(worldId));
  const setComposerDrafts=useCallback((action:SetStateAction<Drafts<T>>)=>{
    const current=lifecycle.current;
    if(!current.mounted||current.owner!==owner||current.worldId!==worldId||current.epoch!==epoch)return false;
    return owner.update(worldId,action);
  },[owner,worldId,epoch]);
  return {composerDrafts:snapshot.drafts,setComposerDrafts,composerDraftWarning:snapshot.warning};
}

type DraftHandoff = {
  world:string|null;
  bind?:(from:string,to:string)=>void;
  offer?:(destination:string,text:string)=>boolean;
};
const WorldHandoff=createContext<DraftHandoff|null>(null);

/** The page and dock have different lifetimes. Pages can move a draft
 * or offer new text, never read drafts, select references or submit. */
export function WorldDraftHandoffProvider({world,children}:{world:string|null;children:ReactNode}) {
  const value=useMemo<DraftHandoff>(()=>({world}),[world]);
  return createElement(WorldHandoff.Provider,{value},children);
}

export function useWorldDraftBinding(world:string,drafts:ReturnType<typeof useWorldComposerDrafts>) {
  const handoff=useContext(WorldHandoff);
  // Null scope keeps these drafts in memory until thread selection resolves.
  const [pending]=useState(()=>new DraftStore<WorldDraft>(validWorldDraft));
  const {composerDrafts:staged,setComposerDrafts:stage}=useScopedDrafts(pending,null);
  useLayoutEffect(()=>{
    if (!handoff || handoff.world!==world) return;
    handoff.bind=(from,to)=>{
      if (from===to || !/^(build|plan):.+$/.test(from) || !to.startsWith(from.split(":")[0]+":")
          || !validDestination(to)) return;
      // Keep staged values separate until thread selection resolves. A
      // staged clear shadows the previous text even after a first save.
      // DraftStore applies functional updates synchronously. Several saves
      // can finish in one React batch, so read the latest slots per move.
      const staged=pending.snapshot(null).drafts;
      const moves=new Map<string,string>();
      drafts.setComposerDrafts(previous=>{
        const saved={...previous},occupied={...previous,...staged};
        const sources=[from,...admittedSlots(occupied,from,previous).map(slot=>slot.key)];
        for (const slot of sources) {
          if (!previous[slot] && !staged[slot]) continue;
          const target=composerSlots(occupied,to).available;
          moves.set(slot,target);
          occupied[target]=previous[slot] || staged[slot];
          if (Object.hasOwn(previous,slot)) {
            saved[target]=previous[slot];
            delete saved[slot];
          }
        }
        return moves.size ? saved : previous;
      });
      if (moves.size && Object.keys(staged).length) stage(previous=>{
        const next={...previous};
        for (const [slot,target] of moves) {
          // A pending clear belonged to the previous occupant of this slot.
          if (Object.hasOwn(previous,slot)) next[target]=previous[slot];
          else delete next[target];
          delete next[slot];
        }
        return next;
      });
    };
    handoff.offer=(destination,text)=>{
      if (!validDestination(destination) || !text.trim()) return false;
      const staged=pending.snapshot(null).drafts;
      let accepted=false;
      let clear:string|undefined;
      drafts.setComposerDrafts(previous=>{
        const slots={...previous,...staged};
        const {current,available}=composerSlots(slots,destination);
        accepted=true;
        // Only an identical plain-text draft is the same handoff. Never
        // inherit a selection, even if the previous question reads the same.
        if (slots[current]===text) return previous;
        if (staged[available]==="") clear=available;
        return {...previous,[available]:text};
      });
      if (clear!==undefined) {
        const key=clear;
        stage(previous=>{
          const next={...previous};
          delete next[key];
          return next;
        });
      }
      return accepted;
    };
    return ()=>{delete handoff.bind;delete handoff.offer;};
  },[handoff,world,drafts,pending,stage]);
  return {staged,stage};
}

/** Continue an explicit page review as editable text. The legacy host
 * has one slot per page and remains in service until the shared cutover. */
export function useOfferBuildDraft(worldId:string) {
  const handoff=useContext(WorldHandoff);
  const legacy=useConversationComposerDrafts(handoff ? null : worldId);
  return (documentId:string,message:string):string|null=>{
    const key="build:"+documentId;
    if (handoff) {
      if (handoff.world!==worldId || !handoff.offer?.(key,message))
        return "Buddy couldn’t place the request in this World. Nothing was sent.";
      return null;
    }
    if (legacy.composerDraftWarning) return legacy.composerDraftWarning;
    const existing=legacy.composerDrafts[key];
    if (existing && existing!==message) return "Build kept the unsent message on this page. Nothing was sent.";
    legacy.setComposerDrafts(drafts=>drafts[key]===message?drafts:{...drafts,[key]:message});
    return null;
  };
}

/** Move only this tab's unsent message, without subscribing the editor to typing. */
export function useBindComposerDraft(worldId: string | null) {
  const owner = useContext(DraftOwner)?.text;
  const handoff=useContext(WorldHandoff);
  return useCallback((from: string, to: string) => {
    if (!worldId) return;
    if (handoff) {
      if (handoff.world===worldId) handoff.bind?.(from,to);
      return;
    }
    owner?.update(worldId, drafts => {
      if (!drafts[from] || drafts[to]) return drafts;
      const next = { ...drafts, [to]: drafts[from] };
      delete next[from];
      return next;
    });
  }, [owner, worldId, handoff]);
}
