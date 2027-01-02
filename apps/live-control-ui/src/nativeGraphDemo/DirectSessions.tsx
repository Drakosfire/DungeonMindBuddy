import {readFailure} from "./graphReadFailure";
import {useEffect,useMemo,useRef,useState} from "react";
import {sameInspectionPin,type NativeGraphEntity} from "../api/nativeGraphInspection";
import {GraphNodeViewer} from "../graphLens/GraphNodeViewer";
import {NodeDossier} from "../graphLens/NodeDossier";
import {buildNodeExplorer} from "../graphLens/nodeExplorerModel";
import type {NativeGraphDemoApi} from "./nativeGraphDemoApi";
import {Story} from "./Story";
import "./GraphPaths.css";
import "./DirectSessions.css";

type Read = Awaited<ReturnType<NonNullable<NativeGraphDemoApi["readSessions"]>>>;
type Props={api:NativeGraphDemoApi;world:string;title:string;scope:string};

export function DirectSessions({api,world,title,scope}:Props){
  const [attempt,retry]=useState(0);
  const [reply,setReply]=useState<{api:NativeGraphDemoApi;data:Read|null;failure?:string}>();
  const [focus,inspect]=useState<string|null>(null);
  const data=reply?.api===api ? reply.data : undefined;
  useEffect(()=>{
    const controller=new AbortController();
    inspect(null);
    setReply(undefined);
    const finish=(data:Read|null,failure?:string)=>{
      if(!controller.signal.aborted)setReply({api,data,failure});
    };
    void api.readSessions!(controller.signal).then(finish,error=>finish(null,readFailure(error)));
    return ()=>controller.abort();
  },[api,attempt]);
  const graph=useMemo(()=>({nodes:Array.from(data?.labels??[],([id,name])=>({id,name}))}),[data]);
  return <main className="buddy-paths direct-sessions">
    <header><h2>Sessions · {title}</h2><a href={"/graph?world="+encodeURIComponent(world)}>Open graph</a></header>
    {data===undefined?<p role="status">Loading sessions…</p>:!data?<div role="alert">
      {reply?.failure==="access" ? "Check your sign-in and access to this World." :
        reply?.failure==="interrupted" ? <>The session list could not finish loading. <button onClick={()=>retry(n=>n+1)}>Retry</button></> :
        "Sessions could not be verified for this World. Refresh the page."}
    </div>:<>
      <Story scope={scope} paths={data.paths} graph={graph} initial={null} inspect={inspect}/>
      {focus && data.labels.has(focus) && <Evidence key={focus} api={api} data={data} id={focus} close={()=>inspect(null)}/>}
    </>}
  </main>;
}

function Evidence({api,data,id,close}:{api:NativeGraphDemoApi;data:Read;id:string;close():void}){
  const dialog=useRef<HTMLDialogElement>(null);
  const [detail,set]=useState<NativeGraphEntity|null>();
  useEffect(()=>{
    const controller=new AbortController();
    if(!dialog.current?.open)dialog.current?.showModal();
    async function read(){
      const result=await api.inspectCurrentNode?.(id,controller.signal);
      if(!controller.signal.aborted)set(result && sameInspectionPin(result.scope,data.scope)
        ? result : null);
    }
    void read().catch(()=>{if(!controller.signal.aborted)set(null);});
    return ()=>controller.abort();
  },[api,data,id]);
  return <dialog ref={dialog} aria-label="Session evidence" className="direct-evidence" onClose={close}>
    <button onClick={()=>dialog.current?.close()}>Back to sessions</button>
    {detail===undefined?<p role="status">Opening evidence…</p>:!detail?
      <p role="alert">Evidence unavailable for this version. Refresh sessions and try again.</p>:
      <GraphNodeViewer label={data.labels.get(id)!}>
        <NodeDossier model={buildNodeExplorer(detail,id,data.labels)} detail={detail} entityId={id}
          labels={data.labels} showStatblocks={false} entityOnly sourceReads/>
      </GraphNodeViewer>}
  </dialog>;
}
