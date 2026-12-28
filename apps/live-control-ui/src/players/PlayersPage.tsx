import {Progression} from "./Progression";
import {ReadingQueue} from "./ReadingQueue";
import {CharacterReader} from "./CharacterReader";
import {useEffect,useRef,useState} from "react";
import {initializeWorldGraph} from "../api/liveApi";
import {AppChrome} from "../chrome/AppChrome";
import {useSelectedWorld} from "../selectedWorld/SelectedWorldContext";
import {prepareProfile,confirmProfile} from "../api/nativeManualKnowledgeApi";
import type {ProfilePlan} from "../api/nativeManualKnowledgeTypes";
import {message,roster,type Catalog,type Snapshot} from "./api";
import {SheetReview,type Mode} from "./SheetReview";
import {Changes,Emblem,SheetView,title} from "./SheetView";
import {Inventory} from "./Inventory";
import "./players.css";

export function PlayersPage(){
  const world=useSelectedWorld();
  return <AppChrome activeRoute="players">{world.kind==="managed"?
    <Players key={world.worldId} world={world.worldId} name={world.name} provisioning={world.graphStatus==="provisioning"}/>:
    <main className="app-status"><h1>Players</h1>Select a managed World to view the roster.</main>}</AppChrome>;
}

export function Players({world,name,provisioning=false}:{world:string;name:string;provisioning?:boolean}){
  const [data,setData]=useState<Catalog>(),[versions,setVersions]=useState<Snapshot[]>([]);
  const [index,view]=useState(0),[compare,diff]=useState(false),[term,search]=useState("");
  const [mode,review]=useState<Mode>(),[error,fail]=useState(""),[loading,work]=useState(true);
  const [plan,setPlan]=useState<ProfilePlan>(),[notice,inform]=useState("");
  const initialization=useRef<ReturnType<typeof initializeWorldGraph>|null>(null);
  const seq=useRef(0);
  const failedPc=useRef<string|undefined>(undefined);
  const [panel,showPanel]=useState<"party"|"history"|null>(null);
  const partyButton=useRef<HTMLButtonElement>(null),historyButton=useRef<HTMLButtonElement>(null);
  function closePanel(){
    (panel==="party"?partyButton:historyButton).current?.focus();
    showPanel(null);
  }
  const [queue,showQueue]=useState(false);
  const [pending,switching]=useState<Snapshot>();
  const active=versions[0],selected=pending??versions[index];
  function pick(i:number){view(i);diff(false);}
  async function load(pc?:string,refresh=false) {
    const id=++seq.current;
    work(true);fail("");
    failedPc.current=undefined;
    switching(refresh?undefined:data?.sheets.find(s=>s.pc_id===pc&&s.revision>1));
    try{
      // Players is keyed by World. Share initialization across StrictMode effects.
      if(provisioning && !data){
        const pending=initialization.current??=initializeWorldGraph(world);
        try{await pending;}
        catch(e){
          if(initialization.current===pending)initialization.current=null;
          throw e;
        }
        if(id!==seq.current)return;
      }
      const list=refresh||!data?await roster(world):data;
      const current=list.sheets.find(s=>s.pc_id===pc)??list.sheets[0];
      const history=current?.revision===1?{...list,sheets:[current]}:current?await roster(world,current.pc_id):null;
      if(id!==seq.current)return;
      if(history&&(history.native_world_id!==list.native_world_id||history.binding_version!==list.binding_version))
        throw Error("The World changed. Retry to refresh the roster.");
      const latest=history?.sheets[0];
      setData(latest&&history?{...history,sheets:list.sheets.map(s=>s.pc_id===latest.pc_id?latest:s)}:list);
      setVersions(history?.sheets??[]);pick(0);setPlan(undefined);
    }catch(e){if(id===seq.current){failedPc.current=pc;fail(message(e));}}
    finally{if(id===seq.current){switching(undefined);work(false);}}
  }
  useEffect(()=>{void load();return ()=>{seq.current++;};},[world,provisioning]);
  const returnTo=useRef<HTMLButtonElement|null>(null);
  useEffect(()=>{
    if(loading||queue||mode)return;
    const button=returnTo.current;
    returnTo.current=null;
    if(button?.isConnected&&document.activeElement===document.body)button.focus({preventScroll:true});
  },[loading,queue,mode]);
  async function edit(mode:Mode,trigger:HTMLButtonElement){
    if(!data||loading)return;
    returnTo.current=trigger;
    failedPc.current=undefined;
    if(data.graph_revision){review(mode);return;}
    const id=++seq.current;
    work(true);fail("");
    try{
      const full=await roster(world,undefined,true);
      if(id!==seq.current)return;
      if(full.native_world_id!==data.native_world_id||full.binding_version!==data.binding_version||
         (active&&!full.sheets.some(s=>s.operation_id===active.operation_id))){
        fail("The World or sheet changed. Retry to refresh the roster.");return;
      }
      if(!full.graph_revision)throw Error("World catalog unavailable.");
      setData(full);
      if(mode!=="add"||full.can_create)review(mode);
    }catch(e){if(id===seq.current)fail(message(e));}
    finally{if(id===seq.current)work(false);}
  }
  async function adopt(){
    if(!data?.graph_revision)return;
    failedPc.current=undefined;
    work(true);fail("");
    try{
      if(plan){await confirmProfile(plan);setPlan(undefined);await load(active?.pc_id,true);}
      else setPlan(await prepareProfile({schema:"dmb_native_profile_transition_prepare_v1",managedWorldId:world,
        expectedNativeWorldId:data.native_world_id,expectedBindingVersion:data.binding_version,
        expectedParentRevisionId:data.graph_revision,publicationId:crypto.randomUUID()}));
    }catch(e){fail(message(e));}finally{work(false);}
  }
  const filtered=data?.sheets.filter(({sheet})=>(sheet.name+" "+sheet.player+" "+sheet.classes).toLowerCase().includes(term.trim().toLowerCase()))
    .sort((a,b)=>a.sheet.name.localeCompare(b.sheet.name));
  return <main className="pc" aria-label="Players" onKeyDown={e=>{
    if(panel&&e.key==="Escape"&&!mode&&!queue&&!e.defaultPrevented&&
      !(e.target instanceof HTMLInputElement&&e.target.value))closePanel();
  }}>
    <header className="pc-row pc-tools">
      <button ref={partyButton} aria-expanded={panel==="party"} aria-controls="pc-party"
        onClick={()=>showPanel(panel==="party"?null:"party")}>Party roster <span>{data?.sheets.length??"…"}</span></button>
      <button className="pc-gold" disabled={loading||!data||data.can_create===false} onClick={e=>void edit("add",e.currentTarget)}>＋ Add player</button>
      {(!data||selected&&active)&&<div className="pc-context" aria-hidden={!data}>
        <span className="pc-tag">{pending?"Checking history…":index?"Archived":"Current"}{!selected?" · Level —":selected.sheet.level==null?" · v"+selected.revision:" · Level "+selected.sheet.level}</span>
        <button ref={historyButton} aria-expanded={panel==="history"} aria-controls="pc-history"
          onClick={()=>showPanel(panel==="history"?null:"history")}>{active&&active.sheet.level==null?"Sheet history":"Level history"}</button>
        <button disabled={loading||index!==0} className="pc-upload" onClick={e=>void edit("update",e.currentTarget)}>↑ Upload new sheet</button>
        <button disabled={loading} onClick={e=>{returnTo.current=e.currentTarget;review("source");}}>View source</button>
      </div>}
    </header>
    {error&&<div role="alert" className="pc-row">{error}<button onClick={()=>load(failedPc.current??active?.pc_id,true)}>Retry</button></div>}
    {notice&&<p role="status">{notice}</p>}
    {data&&data.can_create===false&&<section className="pc-panel">
      <h2>Enable player characters</h2><p>This World needs the expanded graph catalog to create PCs.</p>
      {plan&&<p>Adopt the manual knowledge catalog in {name}. This changes the World’s graph profile for all future contributions, including characters, items and relationships. Existing records stay in place.</p>}
      <div className="pc-row"><button disabled={loading} onClick={adopt}>{plan?"Confirm World update":"Review World update"}</button>
        {plan&&<button disabled={loading} onClick={()=>setPlan(undefined)}>Cancel</button>}</div></section>}
    {queue&&data&&<ReadingQueue world={world} catalog={data}
      close={changed=>{showQueue(false);if(changed)void load(active?.pc_id,true);}}/>}
    <div className="pc-layout" aria-busy={loading}>
      <aside id="pc-party" aria-label="Party roster" className="pc-panel" hidden={panel!=="party"}>
        <input type="search" aria-label="Search party" placeholder="Search party…" value={term} onChange={e=>search(e.target.value)}/>
        <div className="pc-roster">{filtered?.map(({pc_id,sheet})=>
          <button key={pc_id} className="pc-choice" aria-pressed={pc_id===(pending??active)?.pc_id} onClick={()=>{inform("");closePanel();void load(pc_id);}}>
            <Emblem sheet={sheet}/><span>{sheet.name}<small>{title(sheet)}</small>{sheet.player&&<small>{sheet.player}</small>}</span></button>)}
          {filtered?.length===0&&term&&<p>No matches</p>}</div>
        {!!data?.sheets.length&&<button className="pc-wide" disabled={loading} onClick={e=>{returnTo.current=e.currentTarget;showQueue(true);}}>Review saved sheets</button>}
      </aside>
      {selected&&active&&<aside id="pc-history" className="pc-panel pc-history" aria-label="Sheet revisions" hidden={panel!=="history"}>
        <div className="pc-roster">
        {!pending&&versions.map(({revision,sheet,created_at},i)=><button disabled={loading} key={revision} className="pc-choice" aria-pressed={i===index} onClick={()=>{pick(i);closePanel();}}>
          <span className="pc-level">{sheet.level??"·"}</span><span>{sheet.level==null?"Revision "+revision:"Level "+sheet.level} {!i&&<em>Current</em>}
            {sheet.level!=null&&<small>AC {sheet.ac??"—"}　·　{sheet.max_hp??"—"} HP</small>}
            <small>v{revision} · {new Date(created_at).toLocaleDateString()}</small></span></button>)}
        </div>
        {versions.length>1&&<button disabled={loading} onClick={()=>{if(!index)view(1);diff(!compare);closePanel();}}>
          {compare?"Hide changes":index?"Compare with current":active.sheet.level==null?"Compare previous sheet":"Compare previous level"}</button>}
        <small>Each save keeps the previous version.</small>
      </aside>}
      {selected&&active?<article className="pc-panel pc-center">
        {compare&&!pending&&<Changes before={selected.sheet} after={active.sheet}/>}
        {compare&&!pending&&data&&<Progression key={JSON.stringify([selected.operation_id,active.operation_id,data.binding_version])} world={world} catalog={data} before={selected} after={active}/>}
        <SheetView key={selected.operation_id} sheet={selected.sheet} inventory={!index&&!pending&&data?<Inventory world={world} catalog={data} record={selected}/>:undefined}>{pending?<p role="status">Checking saved reading…</p>:data&&<CharacterReader world={world} record={selected} catalog={data}/>}</SheetView>
        <div className="pc-row pc-bar"><small>Revision {selected.revision} · {new Date(selected.created_at).toLocaleDateString()}</small>
          {pending?null:index?<button disabled={loading} className="pc-push" onClick={()=>pick(0)}>Back to current</button>:
          <><button className="pc-push" disabled={loading} onClick={e=>void edit("correct",e.currentTarget)}>Edit sheet</button>
          <a className="pc-gold" href={"/combat?"+new URLSearchParams({world,playerSheet:selected.operation_id})}>Add to combat</a></>}</div>
      </article>:<section className="pc-panel">
        {loading?<p role="status">Opening the roster…</p>:!error&&data?.can_create&&<><h2>Bring your party together</h2>
          <p>Choose Add player to review a character PDF or link it to an existing World character.</p></>}
      </section>}
    </div>
    {mode&&data&&<SheetReview mode={mode} world={world} catalog={data} prior={mode==="add"?undefined:selected}
      close={()=>review(undefined)} done={(s,note)=>{review(undefined);search("");inform(s.sheet.name+" saved · Revision "+s.revision+(note?" · "+note:""));void load(s.pc_id,true);}}/>}
  </main>;
}
