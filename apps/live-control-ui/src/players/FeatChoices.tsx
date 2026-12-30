import {useEffect,useRef,useState} from "react";
import {api,message,type Catalog,type FeatRow} from "./api";
import type {Sheet,Election,PickAward} from "./importSheet";
import {untrained} from "./SkillChoices";

type Scores=Record<string,number>;
type Step={source:string;rank:number;label:string;allowed:{key:string;label:string;variants:string[]}[];
  missing:{label:string;minimum:number;axes:string[]}[]};
type View={identity:Omit<Election,"choices">;origin:boolean;feats:FeatRow[];next?:Step;pending_branch?:number;
  electives:[string,number,string][]};

export function withoutFeats(sheet:Sheet){
  const next={...sheet};
  delete next.elective_choices;
  return next;
}

export function FeatChoices({world,catalog,sheet,set,mark}:{
  world:string;catalog:Catalog;sheet:Sheet;set:(update:(s:Sheet)=>Sheet)=>void;mark:(dirty:boolean)=>void
}){
  const [view,show]=useState<View>(),[picks,choose]=useState<PickAward[]>([]);
  const [facts,edit]=useState<Scores>({}),[checked,confirm]=useState<Scores>({});
  const [busy,wait]=useState(false),[error,fail]=useState("");
  const pending=useRef<AbortController|null>(null);
  const {classes,level,species,background,subclasses,elective_choices:prior}=sheet;
  const {native_world_id,binding_version}=catalog;
  const step=view?.next;
  useEffect(()=>()=>pending.current?.abort(),[]);
  function discard(){
    pending.current?.abort();pending.current=null;wait(false);fail("");show(undefined);
    edit({});confirm({});choose([]);mark(false);
  }
  async function ask(list:PickAward[],scores?:Scores){
    if(pending.current)return;
    const controller=new AbortController();
    pending.current=controller;mark(true);wait(true);fail("");
    try{
      const response=await api(world,"/elective-choices",{method:"POST",signal:controller.signal,
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({native_world_id,binding_version,classes,level,species,background,subclasses,
          elective_choices:view?{...view.identity,choices:list}:undefined,
          checking:scores&&Object.keys(scores).length?{rank:step?.rank,scores}:undefined})});
      const result:View=await response.json();
      if(controller.signal.aborted)return;
      if(!result.identity||!result.feats?.length||!Array.isArray(result.electives))throw Error("Feat choices unavailable.");
      show(result);choose(list);edit(scores??{});confirm(scores??{});
    }catch(e){if(!controller.signal.aborted){fail(message(e));if(!view)mark(false);}}
    finally{if(!controller.signal.aborted){pending.current=null;wait(false);}}
  }
  const matches=JSON.stringify(checked)===JSON.stringify(facts);
  function pick(choice:string,variant?:string){
    if(!step||!matches)return;
    void ask([...picks,{source:step.source,rank:step.rank,choice,variant,
      ...(Object.keys(checked).length?{scores:checked}:{})}]);
  }
  const previous=sheet.starting_skills?.grants?.awards.filter(a=>a.witness).map(a=>[a.source,a.rank,a.witness])??[];
  const reset=!!sheet.starting_skills&&JSON.stringify(previous.sort())!==JSON.stringify(view?.electives.slice().sort());
  const axes=Array.from(new Set([...Object.keys(checked),...(step?.missing.flatMap(v=>v.axes)??[])]));
  return <details className="pc-score">
    <summary>Feats & styles{view?" · choosing":prior?" · recorded":""}</summary>
    {!view&&!busy&&<>
      <small>Check earned choices against one class and its background. Printed values stay as entered.</small>
      <div className="pc-row"><button type="button" onClick={()=>ask([])}>{prior?"Choose again":"Choose feats"}</button>
        {prior&&<button type="button" onClick={()=>{discard();set(s=>withoutFeats(previous.length?untrained(s):s));}}>
          {previous.length?"Clear feats and training":"Clear feats"}</button>}</div>
    </>}
    {view&&<fieldset disabled={busy}>
      {view.feats.map((v,i)=><div className="pc-row" key={i}>
        <small>{v.rank?"Level "+v.rank+" · ":""}{v.source}</small>
        <strong>{v.label}{v.variant?" · "+v.variant:""}</strong>
      </div>)}
      {!view.origin&&<small>No species feat matched “{species}”.</small>}
      {step?<><p role="status">{step.label} · {step.rank?"Level "+step.rank:"Origin"}</p>
        <div className="pc-row">{step.allowed.map(a=>(a.variants.length?a.variants:[undefined]).map(v=>
          <button type="button" key={a.key+"-"+v} disabled={!matches} onClick={()=>pick(a.key,v)}>
            {a.label}{v?" · "+v:""}</button>))}</div>
        {!!axes.length&&<details>
          <summary>{step.missing.map(v=>v.label).join(", ")||"Prerequisites"} · Level {step.rank} scores</summary>
          {step.missing.map(v=><small key={v.label}>{v.label} needs {v.axes.join(" or ").toUpperCase()} {v.minimum} or higher.</small>)}
          <div className="pc-score-grid">{axes.map(axis=><label key={axis}>{axis.toUpperCase()} at level {step.rank}
            <input type="number" min={1} value={facts[axis]??""} onChange={e=>{
              const next={...facts};
              if(e.target.value)next[axis]=Number(e.target.value);else delete next[axis];
              edit(next);
            }}/></label>)}</div>
          <button type="button" disabled={matches} onClick={()=>ask(picks,facts)}>Check scores</button>
        </details>}
      </>:view.pending_branch?<p>Choose a subclass to check level {view.pending_branch}.</p>:<>
        {reset&&<p>This changes your training. Choose skills again after applying.</p>}
        {!!view.electives.length&&<p>Choose the granted proficiencies in Starting skills.</p>}
        <button type="button" onClick={()=>{
          set(s=>({...reset?untrained(s):s,elective_choices:{...view.identity,choices:picks}}));discard();
        }}>Apply feats</button>
      </>}
      {!!picks.length&&<button type="button" onClick={()=>ask(picks.slice(0,-1))}>Back</button>}
    </fieldset>}
    {error&&<p role="alert">{error}</p>}
    {busy&&<small role="status">Checking feats…</small>}
    {(view||busy)&&<button type="button" onClick={discard}>Discard feats</button>}
  </details>;
}
