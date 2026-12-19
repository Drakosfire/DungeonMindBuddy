import {createContext,createElement,useCallback,useContext,useLayoutEffect,useRef,useState,useSyncExternalStore,type Dispatch,type ReactNode,type SetStateAction} from 'react';

export const COMPOSER_DRAFT_WRITE_WARNING = 'This tab couldn’t save your unsent text. Keep a copy before reloading.';
export const COMPOSER_DRAFT_READ_WARNING = 'Saved unsent text couldn’t be read. Keep a copy of new typing before reloading.';
const schema = 'dmb_conversation_composer_drafts_v1';
export const composerDraftStorageKey = (worldId:string) => `dmb:conversation-composer-drafts:v1:${encodeURIComponent(worldId)}`;
type Drafts = Record<string,string>;
interface Snapshot {worldId:string|null;drafts:Drafts;warning:string|null;readBlocked:boolean}

export function registeredDraftKey(route:string|null|undefined, workspace:string) {
  return JSON.stringify(["registered",route,workspace]);
}

// A pending message belongs to the first workspace that admits it. Keep
// older unsent messages underneath it, including through a tab reload.
function admittedKey(destination:string,index:number) {
  return JSON.stringify(["admitted",destination,index]);
}

export function composerSlots(drafts:Drafts,destination:string) {
  let current=destination;
  if (!drafts[current]) return {current,available:current};
  let index=0;
  let available=admittedKey(destination,index);
  while (drafts[available]) {
    current=available;
    available=admittedKey(destination,++index);
  }
  return {current,available};
}

export function bindPendingDraft(drafts:Drafts,from:string,to:string):Drafts {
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

function load(worldId:string|null):Snapshot {
  const empty:Snapshot={worldId,drafts:{},warning:null,readBlocked:false};
  if(!worldId)return empty;
  try {
    const raw=window.sessionStorage.getItem(composerDraftStorageKey(worldId));
    if(raw===null)return empty;
    const value=JSON.parse(raw);
    if(!value||Object.keys(value).sort().join(',')!=='drafts,schema,world_id'||value.schema!==schema||value.world_id!==worldId||!value.drafts
      ||typeof value.drafts!=='object'||Array.isArray(value.drafts)
      ||!Object.entries(value.drafts).every(([key,text])=>validDraftKey(key)&&typeof text==='string'))
      throw new Error('Invalid composer recovery scope or shape');
    return {...empty,drafts:value.drafts};
  } catch {
    // Unknown bytes remain intact. New typing must not erase a failed recovery.
    return {...empty,warning:COMPOSER_DRAFT_READ_WARNING,readBlocked:true};
  }
}

/** Page lifetime owns memory; sessionStorage owns only the reload copy. */
class DraftStore {
  private worlds=new Map<string|null,Snapshot>();
  private listeners=new Set<()=>void>();
  subscribe=(listener:()=>void)=>{this.listeners.add(listener);return()=>{this.listeners.delete(listener);};};
  snapshot=(worldId:string|null):Snapshot=>{
    let value=this.worlds.get(worldId);
    if(!value){value=load(worldId);this.worlds.set(worldId,value);}
    return value;
  };
  update(worldId:string|null,action:SetStateAction<Drafts>){
    const before=this.snapshot(worldId);
    const drafts=typeof action==='function'?action(before.drafts):action;
    if(drafts===before.drafts)return;
    let warning=before.warning;
    if(worldId&&!before.readBlocked){
      try {
        const retained=Object.fromEntries(Object.entries(drafts).filter(([,text])=>text!==''));
        const key=composerDraftStorageKey(worldId);
        const bytes=Object.keys(retained).length?JSON.stringify({schema,world_id:worldId,drafts:retained}):null;
        if(bytes!==null)window.sessionStorage.setItem(key,bytes);
        else window.sessionStorage.removeItem(key);
        if(window.sessionStorage.getItem(key)!==bytes)throw new Error('Composer recovery write was not retained');
        warning=null;
      } catch {warning=COMPOSER_DRAFT_WRITE_WARNING;}
    }
    this.worlds.set(worldId,{...before,drafts,warning});
    for(const listener of [...this.listeners])listener();
  }
}
const DraftOwner=createContext<DraftStore|null>(null);
export function ConversationComposerDraftProvider({children}:{children:ReactNode}){
  const [owner]=useState(()=>new DraftStore());
  return createElement(DraftOwner.Provider,{value:owner},children);
}

/** One active writer, retired consumer callbacks never regain authority. */
export function useConversationComposerDrafts(worldId:string|null): {
  composerDrafts:Drafts;setComposerDrafts:Dispatch<SetStateAction<Drafts>>;composerDraftWarning:string|null;
} {
  const shared=useContext(DraftOwner);
  const [isolated]=useState(()=>new DraftStore());
  const owner=shared??isolated;
  const lifecycle=useRef({owner,worldId,epoch:0,mounted:true});
  if(lifecycle.current.owner!==owner||lifecycle.current.worldId!==worldId)
    lifecycle.current={owner,worldId,epoch:lifecycle.current.epoch+1,mounted:lifecycle.current.mounted};
  const epoch=lifecycle.current.epoch;
  useLayoutEffect(()=>{lifecycle.current.mounted=true;return()=>{lifecycle.current.mounted=false;};},[owner]);
  const snapshot=useSyncExternalStore(owner.subscribe,()=>owner.snapshot(worldId),()=>owner.snapshot(worldId));
  const setComposerDrafts=useCallback<Dispatch<SetStateAction<Drafts>>>(action=>{
    const current=lifecycle.current;
    if(!current.mounted||current.owner!==owner||current.worldId!==worldId||current.epoch!==epoch)return;
    owner.update(worldId,action);
  },[owner,worldId,epoch]);
  return {composerDrafts:snapshot.drafts,setComposerDrafts,composerDraftWarning:snapshot.warning};
}

/** Move only this tab's unsent message, without subscribing the editor to typing. */
export function useBindComposerDraft(worldId: string | null) {
  const owner = useContext(DraftOwner);
  return useCallback((from: string, to: string) => {
    if (!worldId) return;
    owner?.update(worldId, drafts => {
      if (!drafts[from] || drafts[to]) return drafts;
      const next = { ...drafts, [to]: drafts[from] };
      delete next[from];
      return next;
    });
  }, [owner, worldId]);
}
