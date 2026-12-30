import {useEffect,useRef,useState} from "react";
import {api,message,type Catalog,type Advancement,type FeatRow} from "./api";
import type {Sheet,Election,PickAward} from "./importSheet";
import {EarnedEntries} from "./ClassPath";
import {untrained} from "./SkillChoices";

type Scores=Record<string,number>;
type Option={key:string;label:string;variants:string[];increases?:Scores[];cap?:number};
type Step={source:string;rank:number;label:string;allowed:Option[];
  missing:{label:string;minimum:number;axes:string[]}[]};
type View={advancement?:Advancement;identity:Omit<Election,"choices">;origin:boolean;feats:FeatRow[];next?:Step;pending_branch?:number;
  electives:[string,number,string][]};

function Increases({option,select,back}:{option:Option;select:(s:Scores)=>void;back:()=>void}){
  const [first,choose]=useState("");
  const choices=option.increases??[];
  const split=choices.filter(d=>Object.keys(d).length>1);
  const axes=Array.from(new Set(split.flatMap(d=>Object.keys(d))));
  const visible=first?split.filter(d=>Object.hasOwn(d,first)):choices.filter(d=>Object.keys(d).length===1);
  return <>
    <div className="pc-row">{visible.map(delta=>{
      const title=Object.entries(delta).map(([k,v])=>k.toUpperCase()+" +"+v).join(" · ");
      return <button type="button" key={title} onClick={()=>select(delta)}>{title}</button>;
    })}</div>
    {!first&&!!axes.length&&<>
      <small>Split the increase · choose the first ability</small>
      <div className="pc-row">{axes.map(k=><button type="button" key={k} onClick={()=>choose(k)}>
        {k.toUpperCase()}</button>)}</div>
    </>}
    <button type="button" onClick={()=>first?choose(""):back()}>Back</button>
  </>;
}

export function withoutFeats(sheet:Sheet){
  const next={...sheet};
  delete next.elective_choices;
  return next;
}

export function FeatChoices({world,catalog,sheet,set,mark}:{
  world:string;catalog:Catalog;sheet:Sheet;set:(update:(s:Sheet)=>Sheet)=>void;mark:(dirty:boolean)=>void
}){
  const [view,show]=useState<View>(),[picks,choose]=useState<PickAward[]>([]);
  const [allocation,allocate]=useState<{option:Option;variant?:string}>();
  const [facts,edit]=useState<Scores>({}),[checked,confirm]=useState<Scores>({});
  const [busy,wait]=useState(false),[error,fail]=useState("");
  const pending=useRef<AbortController|null>(null);
  const {classes,level,species,background,subclasses,elective_choices:prior}=sheet;
  const {native_world_id,binding_version}=catalog;
  const step=view?.next;
  useEffect(()=>()=>pending.current?.abort(),[]);
  function discard(){
    pending.current?.abort();pending.current=null;wait(false);fail("");show(undefined);
    allocate(undefined);edit({});confirm({});choose([]);mark(false);
  }
  async function ask(list:PickAward[],scores?:Scores){
    if(pending.current)return;
    const controller=new AbortController();
    pending.current=controller;mark(true);wait(true);fail("");
    try{
      const response=await api(world,"/elective-choices",{method:"POST",signal:controller.signal,
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({native_world_id,binding_version,classes,level,species,background,subclasses,
          ...(sheet.class_path?{class_path:sheet.class_path,starting_class:sheet.starting_class}:{}),
          starting_scores:sheet.starting_scores,elective_choices:view?{...view.identity,choices:list}:undefined,
          checking:scores&&Object.keys(scores).length?{rank:step?.rank,scores}:undefined})});
      const result:View=await response.json();
      if(controller.signal.aborted)return;
      if(!result.identity||!result.feats?.length||!Array.isArray(result.electives))throw Error("Feat choices unavailable.");
      allocate(undefined);show(result);choose(list);edit(scores??{});confirm(scores??{});
    }catch(e){if(!controller.signal.aborted){fail(message(e));if(!view)mark(false);}}
    finally{if(!controller.signal.aborted){pending.current=null;wait(false);}}
  }
  const matches=JSON.stringify(checked)===JSON.stringify(facts);
  function pick(option:Option,variant?:string,increase?:Scores){
    if(!step||!matches)return;
    if(option.increases&&!increase){allocate({option,variant});return;}
    void ask([...picks,{source:step.source,rank:step.rank,choice:option.key,variant,increase,
      ...(Object.keys(checked).length?{scores:checked}:{})}]);
  }
  const previous=sheet.starting_skills?.grants?.awards.filter(a=>a.witness).map(a=>[a.source,a.rank,a.witness])??[];
  const reset=!!sheet.starting_skills&&JSON.stringify(previous.sort())!==JSON.stringify(view?.electives.slice().sort());
  const axes=Array.from(new Set([...Object.keys(checked),...(step?.missing.flatMap(v=>v.axes)??[])]));
  return <details className="pc-score">
    <summary>Feats & styles{view?" · choosing":prior?" · recorded":""}</summary>
    {!view&&!busy&&<>
      <small>{sheet.class_path?"Checks use the recorded order. Build starting scores to include increases and HP gains.":
        "Check earned choices against class levels and background. Printed values stay as entered."}</small>
      {prior?.gains&&<div><small>Clearing feats also clears HP gains.</small></div>}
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
      {view.advancement&&<div className="pc-row" aria-label="Derived scores">
        {Object.entries(view.advancement.scores).map(([k,n])=><small key={k}>{k.toUpperCase()} <b>{n}</b></small>)}
      </div>}
      <EarnedEntries entries={view.advancement?.entries} path={sheet.class_path}/>
      {allocation?<><p role="status">{allocation.option.label} · Level {step?.rank} · Max {allocation.option.cap}</p>
        <Increases option={allocation.option} select={delta=>pick(allocation.option,allocation.variant,delta)}
          back={()=>{allocate(undefined);fail("");}}/>
      </>:step?<><p role="status">{step.label} · {step.rank?"Level "+step.rank:"Origin"}</p>
        <div className="pc-row">{step.allowed.map(a=>(a.variants.length?a.variants:[undefined]).map(v=>
          <button type="button" key={a.key+"-"+v} disabled={!matches} onClick={()=>pick(a,v)}>
            {a.label}{v?" · "+v:""}</button>))}</div>
        {!view.advancement&&!!axes.length&&<details>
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
        {view.advancement&&<small>After applying, record fixed or rolled HP in HP gains.</small>}
        <button type="button" onClick={()=>{
          set(s=>({...reset?untrained(s):s,elective_choices:{...view.identity,choices:picks,...(prior?.gains?{gains:prior.gains}:{})}}));discard();
        }}>Apply feats</button>
      </>}
      {!allocation&&!!picks.length&&<button type="button" onClick={()=>ask(picks.slice(0,-1))}>Back</button>}
    </fieldset>}
    {error&&<p role="alert">{error}</p>}
    {busy&&<small role="status">Checking feats…</small>}
    {(view||busy)&&<button type="button" onClick={discard}>Discard feats</button>}
  </details>;
}
