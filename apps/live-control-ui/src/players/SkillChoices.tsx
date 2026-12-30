import {useEffect,useRef,useState} from "react";
import {api,message,type Catalog} from "./api";
import type {Sheet,TrainingAward,TrainingChoice} from "./importSheet";

type Menu=Pick<TrainingChoice,"program"|"domain"|"owner">&{
  count:number;allowed:string[];fixed:string[];labels:Record<string,string>;
  earned?:Elective[];grants?:string;electives?:Record<string,{label:string;repeatable:boolean}>
};
type Elective=[string,number,string];
type Step={id:Elective;count:number;allowed:string[];label:string;insufficient:boolean};
type Answer={next:Step}|{complete:{training_pending:boolean}};
type Earned={step:Step;award:TrainingAward};

export function untrained(sheet:Sheet){
  const copy={...sheet};
  delete copy.starting_skills;
  return copy;
}

function electiveIds(choices?:TrainingChoice):Elective[]{
  return (choices?.grants?.awards??[]).filter(a=>a.witness).map(a=>[a.source,a.rank,a.witness]);
}

export function SkillChoices({world,catalog,sheet,set,mark}:{
  world:string;catalog:Catalog;sheet:Sheet;set:(skills?:TrainingChoice)=>void;mark:(dirty:boolean)=>void
}){
  const [attempt,load]=useState(0),[menu,show]=useState<Menu>(),[error,fail]=useState("");
  const {classes,level,background,elective_choices,starting_skills:prior}=sheet;
  const [draft,pick]=useState<string[]>(),[extra,report]=useState<Elective[]>();
  const [past,remember]=useState<Earned[]>([]),[step,offer]=useState<Step>();
  const [current,choose]=useState<string[]>([]),[busy,wait]=useState(false),[problem,warn]=useState("");
  const pending=useRef<AbortController|null>(null);
  const {native_world_id,binding_version}=catalog;
  const order=sheet.class_path?{class_path:sheet.class_path,starting_class:sheet.starting_class}:{};
  const context={...order,starting_scores:sheet.starting_scores,native_world_id,binding_version,classes,level,background,elective_choices};
  useEffect(()=>{
    if(!attempt)return;
    const controller=new AbortController(),signal=controller.signal;
    fail("");
    void api(world,"/starting-skills",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({...order,native_world_id,binding_version,classes,level,background,...(elective_choices?{species:sheet.species,subclasses:sheet.subclasses,elective_choices,starting_scores:sheet.starting_scores}:{})}),signal})
      .then(r=>r.json()).then(result=>{if(!signal.aborted)show(result);})
      .catch(e=>{if(!signal.aborted)fail(message(e));});
    return ()=>controller.abort();
  },[world,native_world_id,binding_version,classes,level,background,attempt,elective_choices,sheet.species,sheet.subclasses,sheet.starting_scores,sheet.class_path,sheet.starting_class]);
  useEffect(()=>()=>pending.current?.abort(),[]);
  function discard(){
    pending.current?.abort();pending.current=null;wait(false);warn("");offer(undefined);
    remember([]);report(undefined);pick(undefined);mark(false);
  }
  const stale=menu&&prior&&(menu.program!==prior.program||menu.domain!==prior.domain||menu.owner!==prior.owner||
    (prior.grants&&prior.grants.program!==menu.grants));
  const core=draft??prior?.selected??[],electives=menu?.earned??extra??electiveIds(prior);
  const selected=step?current:core;
  const domain=step??menu;
  function change(list:string[]){
    warn("");mark(true);
    if(step)choose(list);else pick(list);
  }
  function edit(list:Elective[]){
    report(list);change(core);
  }
  function back(){
    const last=past.at(-1);
    offer(last?.step);choose(last?.award.selected??[]);remember(past.slice(0,-1));warn("");
  }
  async function advance(){
    if(!menu||pending.current)return;
    const {owner,program,domain,grants}=menu;
    const selection:TrainingChoice={owner,program,domain,selected:menu.allowed.filter(k=>core.includes(k))};
    if(!grants){set(selection);discard();return;}
    const picks=[...past];
    if(step){
      const [source,rank,witness]=step.id;
      picks.push({step,award:{source,rank,witness,selected:current}});
    }
    selection.grants={program:grants,awards:picks.map(p=>p.award)};
    const controller=new AbortController();
    pending.current=controller;wait(true);warn("");pick(core);mark(true);
    try{
      const response=await api(world,"/starting-skills",{method:"POST",signal:controller.signal,
        headers:{"Content-Type":"application/json"},body:JSON.stringify({...context,electives,
          species:sheet.species,subclasses:sheet.subclasses,abilities:sheet.abilities,starting_skills:selection})});
      const result:Answer=await response.json();
      if(controller.signal.aborted)return;
      if("next" in result){
        const [source,rank,witness]=result.next.id;
        const match=prior?.grants?.awards.find(a=>a.source===source&&a.rank===rank&&a.witness===witness);
        remember(picks);offer(result.next);choose(match?.selected.filter(k=>result.next.allowed.includes(k))??[]);
      }else if(result.complete){
        set(selection);discard();
        if(result.complete.training_pending)warn("Choose a subclass to check its training.");
      }else warn("Training unavailable. Try again.");
    }catch(e){if(!controller.signal.aborted)warn(message(e));}
    finally{if(!controller.signal.aborted){pending.current=null;wait(false);}}
  }
  return <details className="pc-score" onToggle={e=>{if(e.currentTarget.open&&!attempt)load(1);}}>
    <summary>Starting skills{draft?" · choosing":prior?" · recorded":""}</summary>
    {error?<div role="alert">{error} <button type="button" onClick={()=>load(n=>n+1)}>Retry</button></div>:
    !menu||!domain?<small>Loading choices…</small>:stale?<p>Clear the old choices to use this background or class.</p>:<>
      <fieldset disabled={busy}>
        {step?<p role="status"><strong>{step.label}</strong> · {step.id[1]?"Level "+step.id[1]:"Origin"} · Choose {step.count}</p>:<>
          <p>{background} grants {menu.fixed.map(k=>menu.labels[k]).join(" and ")}.</p>
          <small>Choose {menu.count} from {sheet.class_path?menu.owner.charAt(0).toUpperCase()+menu.owner.slice(1):classes}. Overlapping training adds proficiency once.</small>
        </>}
        {step?.insufficient?<p>Too few eligible skills. Review earlier choices or keep the printed values.</p>:
        <div className="pc-skill-list">{domain.allowed.map(k=>{
          const checked=selected.includes(k);
          return <label key={k}><input type="checkbox" checked={checked}
            disabled={!checked&&selected.length>=domain.count}
            onChange={e=>change(e.target.checked?[...selected,k]:selected.filter(v=>v!==k))}/>
            {menu.labels[k]}{!step&&menu.fixed.includes(k)&&<small> · {background}</small>}</label>;
        })}</div>}
        {!step&&!!menu.earned?.length&&<small>Also choosing training from {menu.earned.map(([k])=>menu.electives?.[k]?.label).join(", ")}.</small>}
        {!step&&!elective_choices&&menu.electives&&<details>
          <summary>Other training{electives.length?" · "+electives.length:""}</summary>
          <small>Report only feats already earned on this sheet.</small>
          {electives.map(([source,rank,id],i)=><div className="pc-row" key={id}>
            <label>{menu.electives?.[source]?.label} · {i+1}
              <select value={rank} onChange={e=>edit(electives.map((v,j)=>i===j?[source,Number(e.target.value),id]:v))}>
                {Array.from({length:(level??0)+1},(_,r)=><option value={r} key={r}>{r?"Level "+r:"Origin"}</option>)}
              </select></label>
            <button type="button" onClick={()=>edit(electives.filter((_,j)=>i!==j))}>Remove</button>
          </div>)}
          <div className="pc-row">{Object.entries(menu.electives).map(([source,v])=>
            <button key={source} type="button" disabled={!v.repeatable&&electives.some(([s])=>s===source)}
              onClick={()=>edit([...electives,[source,0,crypto.randomUUID()]])}>+ {v.label}</button>)}</div>
        </details>}
        {(draft||prior&&menu.grants)&&<div className="pc-row">
          {step&&<button type="button" onClick={back}>Back</button>}
          <button type="button" disabled={selected.length!==domain.count||step?.insufficient} onClick={advance}>
            {busy?"Checking…":(menu.grants?"Continue":"Apply skills")+" · "+selected.length+"/"+domain.count}</button>
        </div>}
      </fieldset>
      {problem&&<p role="alert">{problem}</p>}
      {draft&&<button type="button" onClick={discard}>Discard skills</button>}
    </>}
    {prior&&!draft&&<button type="button" onClick={()=>{discard();set();}}>Clear skill choices</button>}
  </details>;
}
