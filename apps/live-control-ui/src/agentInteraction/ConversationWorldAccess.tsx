import {createContext,useCallback,useContext,useEffect,useLayoutEffect,useRef,useState,type ReactNode} from "react";
import {getHostedWorldContainer,listWorldContainers} from "../api/liveApi";
import {useConversationWorld} from "../selectedWorld/SelectedWorldContext";
import {UnsentMessage} from "./WorldMessageReferences";
import type {WorldDraft} from "./conversationComposerDrafts";
import {ConversationComposer} from "./ConversationComposer";
import {workspaceIntake,type Origin} from "./conversationController";

type Candidate={world_id:string;name:string};
type Pending={
  focused?:boolean;
  messages:ReturnType<typeof workspaceIntake>[];
  drafts:Record<string,string>;
};
const empty:Pending={messages:[],drafts:{}};
const RetainUnsent=createContext<((world:string,texts:WorldDraft[])=>void)|null>(null);
export const useRetainUnsent=()=>useContext(RetainUnsent);
const Handoff=createContext<{world:string;pending:Pending;clear:()=>void}|null>(null);
export const useWorldHandoff=()=>useContext(Handoff);

type Props={
  route:string;
  mode:"hosted"|"local_operator"|null;
  children:(worldId:string|null,access:ReactNode,discovering:boolean,startDiscovery:()=>void)=>ReactNode;
};

// Account lifetime. An unscoped page can continue a verified session but
// cannot infer a destination from persisted links or from message wording.
export function ConversationWorldAccess({route,mode,children}:Props) {
  const {worldId,unscoped,checking}=useConversationWorld();
  const implicit=mode!==null && unscoped;
  const [active,setActive]=useState<string|null>(null);
  const [pending,setPending]=useState(empty);
  const [held,setHeld]=useState<string[]>([]);
  const [unsent,setUnsent]=useState(new Map<string,WorldDraft[]>());
  const retain=useCallback((world:string,texts:WorldDraft[])=>{
    if (texts.length) setUnsent(previous=>new Map(previous).set(world,[...previous.get(world)??[],...texts]));
  },[]);
  const [choices,setChoices]=useState<Candidate[]>();
  const [chosen,choose]=useState<string>();
  const intended=useRef<string|undefined>(undefined);
  const [failed,setFailed]=useState(false);
  const [attempt,retry]=useState(0);
  const destination=worldId ?? (implicit || checking===active ? active : null);
  const discovering=implicit && !destination;
  // Defer an implicit catalog read until this unscoped dock opens. Closing the dock
  // must not cancel a pending message or restart a verified session.
  const [requested,setRequested]=useState(false);
  const startDiscovery=useCallback(()=>setRequested(true),[]);

  useLayoutEffect(()=>{
    if (implicit) return;
    setRequested(false);
    intended.current=undefined;
    setActive(destination);
    setChoices(undefined);
    choose(undefined);
    setFailed(false);
    // A new explicit destination cannot inherit messages awaiting clarification.
    if (pending!==empty) {
      const texts=[...pending.messages.map(message=>message.text),...Object.values(pending.drafts).filter(Boolean)];
      if (texts.length) setHeld(previous=>[...previous,...texts]);
      setPending(empty);
    }
  },[implicit,destination,pending]);

  useEffect(()=>{
    if (!discovering || !requested) return;
    const request=new AbortController();
    const {signal}=request;
    const deadline=setTimeout(()=>{request.abort();setFailed(true);},8_000);
    async function resolve() {
      let id=chosen;
      if (id) intended.current=id;
      if (!id || mode==="local_operator") {
        const {records}=await listWorldContainers(signal,attempt ? "recheck" : undefined);
        if (signal.aborted) return;
        if (records.some(item=>!item.world_id.trim() || !item.name.trim())
          || new Set(records.map(item=>item.world_id)).size!==records.length) throw new Error("Invalid World list");
        // Losing access to the intended World cannot silently select another.
        if (id) {
          if (!records.some(item=>item.world_id===id)) throw new Error("World access changed");
        } else if (records.length!==1 || (intended.current && intended.current!==records[0]!.world_id)) {
          setChoices(records);
          return;
        } else id=records[0]!.world_id;
      }
      intended.current=id;
      if (mode==="hosted") {
        const verified=await getHostedWorldContainer(id,signal);
        if (signal.aborted) return;
        if (verified.world_id!==id) throw new Error("World identity changed");
      }
      setActive(id);
    }
    void resolve().catch(()=>{if (!signal.aborted) setFailed(true);}).finally(()=>clearTimeout(deadline));
    return ()=>{clearTimeout(deadline);request.abort();};
  },[discovering,requested,chosen,attempt,mode]);

  const needsCheck=failed || choices?.length===0;
  const checkAgain=useCallback(()=>{
    // Preserve intended.current. A changed World still needs an explicit choice.
    setFailed(false);setChoices(undefined);choose(undefined);retry(n=>n+1);
  },[]);
  // Retire the reconnect handler when a World choice becomes visible.
  useLayoutEffect(()=>{
    if (!discovering || !pending.messages.length || (!needsCheck && choices && !chosen)) return;
    // A reconnect can precede the failed connection's timeout. Replace its
    // outstanding read with a fresh one, keeping any choice being verified.
    const reconnect=()=>needsCheck ? checkAgain() : retry(n=>n+1);
    window.addEventListener("online",reconnect);
    return ()=>window.removeEventListener("online",reconnect);
  },[discovering,needsCheck,pending.messages.length,choices,chosen,checkAgain]);

  const origin:Origin={surface:"workspace",instance:"admission-"+route};
  const draftKey="workspace:"+origin.instance;
  const handoff=implicit && destination && pending!==empty
    ? {world:destination,pending,clear:()=>setPending(empty)} : null;
  const recovered=destination ? unsent.get(destination) : undefined;
  const access=<>
    {recovered && <details><summary>Unsent messages in this World ({recovered.length})</summary>
      <p>Kept in this tab until reload.</p>
      {recovered.map((draft,i)=><UnsentMessage key={i} world={destination!} draft={draft}/>)}</details>}
    {held.length>0 && <details><summary>Unsent messages without a World ({held.length})</summary>
      {held.map((text,i)=><p key={i}>{text}</p>)}</details>}
    {discovering && <section aria-label="World conversation"
      onFocusCapture={()=>setPending(previous=>({...previous,focused:true}))}
      onBlurCapture={()=>setPending(previous=>({...previous,focused:false}))}>
      <ol>{pending.messages.map(message=><li key={message.key}>{message.text}</li>)}</ol>
      {needsCheck ? <>
        <p role="status">{failed ? "Buddy couldn’t verify World access." : "I couldn’t find an available World."}
          {pending.messages.length>0 && " Your messages are still here."}</p>
        <button type="button" onClick={checkAgain}>Check Worlds again</button>
      </> : choices && !chosen ? <fieldset>
        <legend>{pending.messages.length ? "Which World should receive these messages?" : "Which World do you mean?"}</legend>
        {choices.map(item=><button type="button" key={item.world_id} onClick={()=>choose(item.world_id)}>
          {item.name}{choices.some(other=>other!==item && other.name===item.name) && " ("+item.world_id+")"}
        </button>)}
      </fieldset> : <p role="status">Checking World access…</p>}
      <ConversationComposer origin={origin} text={pending.drafts[draftKey] ?? ""}
        setText={text=>setPending(previous=>({...previous,drafts:{...previous.drafts,[draftKey]:text}}))}
        owner={{accept(text) {
          const message=workspaceIntake(text,origin.instance);
          setPending(previous=>({...previous,messages:[...previous.messages,message]}));
          if (needsCheck) checkAgain();
          return message.key;
        }}}/>
    </section>}
  </>;
  return <Handoff.Provider value={handoff}>
    <RetainUnsent.Provider value={retain}>{children(destination,access,discovering,startDiscovery)}</RetainUnsent.Provider>
  </Handoff.Provider>;
}
