import {readFailure} from "./graphReadFailure";
import {useEffect,useMemo,useRef,useState} from "react";
import {sameInspectionPin,type NativeGraphEntity} from "../api/nativeGraphInspection";
import {interceptPrimaryNavigationClick} from "../chrome/appNavigation";
import {GraphNodeViewer} from "../graphLens/GraphNodeViewer";
import {NodeDossier} from "../graphLens/NodeDossier";
import {buildNodeExplorer} from "../graphLens/nodeExplorerModel";
import type {NativeGraphDemoApi} from "./nativeGraphDemoApi";
import {Story} from "./Story";
import {ConnectionsBrowser} from "./GraphPaths";
import {WorldDirectory} from "./WorldDirectory";
import type {PathNames, Paths} from "./graphPaths";
import "./GraphPaths.css";
import "./DirectSessions.css";

type Read = Awaited<ReturnType<NonNullable<NativeGraphDemoApi["readSessions"]>>>;
type Props={api:NativeGraphDemoApi;world:string;title:string;scope:string};

export function DirectSessions(props:Props){
  return <DirectPaths {...props} connections={false}/>;
}

export function DirectConnections(props:Props){
  return <DirectPaths {...props} connections/>;
}

function DirectPaths({api,world,title,scope,connections}:Props & {connections:boolean}){
  const viewName=connections?"Connections":"Sessions";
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
    let preview:Read|null=null;
    async function load() {
      const opening=await api.readSessions!(controller.signal,connections);
      if (!opening.preview) {
        finish(opening);
        return;
      }
      preview=opening;
      finish(preview);
      if (!controller.signal.aborted)finish(await api.readSessions!(controller.signal));
    }
    void load().catch(error=>{
      const failure=readFailure(error);
      finish(failure==="interrupted"?preview:null,failure);
    });
    return ()=>controller.abort();
  },[api,attempt,connections]);
  const graph=useMemo(()=>({nodes:Array.from(data?.labels??[],([id,name])=>({id,name}))}),[data]);
  return <main className="buddy-paths direct-sessions">
    <header><h2>{viewName} · {title}</h2><a href={"/graph?world="+encodeURIComponent(world)} onClick={interceptPrimaryNavigationClick}>Open graph</a></header>
    {data===undefined?<p role="status">Loading {viewName.toLowerCase()}…</p>:!data?<div role="alert">
      {reply?.failure==="access" ? "Check your sign-in and access to this World." :
        reply?.failure==="interrupted" ? <>
          {connections?"Connections could not finish loading.":"The session list could not finish loading."}{" "}
          <button onClick={()=>retry(n=>n+1)}>Retry</button>
        </> : <>{viewName} could not be verified for this World. Refresh the page.</>}
    </div>:<>
      {data.preview && (reply?.failure ? <div role="alert">
        Full Connections could not finish loading. <button onClick={()=>retry(n=>n+1)}>Retry</button>
      </div> : <p role="status">Loading all connections…</p>)}
      {connections
        ? <DirectConnectionViews scope={scope} paths={data.paths} graph={graph} inspect={inspect} preview={data.preview}/>
        : <Story scope={scope} paths={data.paths} graph={graph} initial={null} inspect={inspect}/>}
      {focus && data.labels.has(focus) && <Evidence key={focus} api={api} data={data} id={focus} close={()=>inspect(null)}
        connections={connections}/>}
    </>}
  </main>;
}

const connectionViews = ["Connections", "Directory", "Chronology"] as const;

function DirectConnectionViews({scope,paths,graph,inspect,preview}:{
  scope:string;paths:Paths;graph:PathNames;inspect(id:string):void;preview?:boolean
}){
  const [view,setView]=useState<(typeof connectionViews)[number]>("Connections");
  const [focus,setFocus]=useState<string|null>(null);
  const [place,setPlace]=useState("");
  function show(next:(typeof connectionViews)[number],id:string|null=focus,label=""){
    setFocus(id);
    setPlace(label);
    setView(next);
  }
  return <>
    <div className="buddy-paths-tools direct-connection-views" role="group" aria-label="Connection views">
      {connectionViews.map(name=><button key={name} type="button" aria-pressed={view===name}
        disabled={preview && name!=="Connections"} onClick={()=>show(name)}>{name}</button>)}
    </div>
    {view==="Directory"
      ? <WorldDirectory graph={graph} paths={paths} initial={focus}
          follow={(id,story)=>show(story?"Chronology":"Connections",id)}
          findScenes={label=>show("Chronology",null,label)}/>
      : view==="Chronology"
        ? <Story graph={graph} paths={paths} scope={scope} initial={focus} changeFocus={setFocus}
            initialPlace={place} inspect={inspect}/>
        : <ConnectionsBrowser graph={graph} paths={paths} initial={focus} select={setFocus} inspect={inspect} preview={preview}/>}
  </>;
}

function Evidence({api,data,id,close,connections}:{
  api:NativeGraphDemoApi;data:Read;id:string;close():void;connections:boolean
}){
  const dialog=useRef<HTMLDialogElement>(null);
  const [detail,set]=useState<NativeGraphEntity|null>();
  useEffect(()=>{
    const controller=new AbortController();
    if(!dialog.current?.open)dialog.current?.showModal();
    set(undefined);
    async function read(){
      const result=await api.inspectCurrentNode?.(id,controller.signal);
      if(!controller.signal.aborted)set(result && sameInspectionPin(result.scope,data.scope)
        ? result : null);
    }
    void read().catch(()=>{if(!controller.signal.aborted)set(null);});
    return ()=>controller.abort();
  },[api,data,id]);
  return <dialog ref={dialog} aria-label={connections?"Connection evidence":"Session evidence"} className="direct-evidence" onClose={close}>
    <button onClick={()=>dialog.current?.close()}>{connections?"Back to connections":"Back to sessions"}</button>
    {detail===undefined?<p role="status">Opening evidence…</p>:!detail?
      <p role="alert">Evidence unavailable for this version. Refresh {connections?"connections":"sessions"} and try again.</p>:
      <GraphNodeViewer label={data.labels.get(id)!}>
        <NodeDossier model={buildNodeExplorer(detail,id,data.labels)} detail={detail} entityId={id}
          labels={data.labels} showStatblocks={false} entityOnly sourceReads/>
      </GraphNodeViewer>}
  </dialog>;
}
