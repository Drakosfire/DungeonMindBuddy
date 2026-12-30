import {useEffect,useState} from "react";
import {api,message,type Catalog} from "./api";
import type {Sheet,TrainingChoice} from "./importSheet";

type Menu=Omit<TrainingChoice,"selected">&{
  count:number;allowed:string[];fixed:string[];labels:Record<string,string>
};

export function untrained(sheet:Sheet){
  const copy={...sheet};
  delete copy.starting_skills;
  return copy;
}

export function SkillChoices({world,catalog,sheet,set,mark}:{
  world:string;catalog:Catalog;sheet:Sheet;set:(s:Sheet)=>void;mark:(dirty:boolean)=>void
}){
  const [attempt,load]=useState(0),[menu,show]=useState<Menu>(),[error,fail]=useState("");
  const {classes,level,background,starting_skills:prior}=sheet;
  const [draft,pick]=useState<string[]>();
  const {native_world_id,binding_version}=catalog;
  useEffect(()=>{
    if(!attempt)return;
    const controller=new AbortController(),signal=controller.signal;
    fail("");
    void api(world,"/starting-skills",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({native_world_id,binding_version,classes,level,background}),signal})
      .then(r=>r.json()).then(result=>{if(!signal.aborted)show(result);})
      .catch(e=>{if(!signal.aborted)fail(message(e));});
    return ()=>controller.abort();
  },[world,native_world_id,binding_version,classes,level,background,attempt]);
  const discard=()=>{pick(undefined);mark(false);};
  const stale=menu&&prior&&(menu.program!==prior.program||menu.domain!==prior.domain||menu.owner!==prior.owner);
  const selected=draft??prior?.selected??[];
  return <details className="pc-score" onToggle={e=>{if(e.currentTarget.open&&!attempt)load(1);}}>
    <summary>Starting skills{draft?" · choosing":prior?" · recorded":""}</summary>
    {error?<div role="alert">{error} <button type="button" onClick={()=>load(n=>n+1)}>Retry</button></div>:
    !menu?<small>Loading choices…</small>:stale?<p>Clear the old choices to use this background or class.</p>:<>
      <p>{background} grants {menu.fixed.map(k=>menu.labels[k]).join(" and ")}.</p>
      <small>Choose {menu.count} from {classes}. Overlapping training adds proficiency once.</small>
      <div className="pc-skill-list">{menu.allowed.map(k=>{
        const checked=selected.includes(k);
        return <label key={k}><input type="checkbox" checked={checked}
          disabled={!checked&&selected.length>=menu.count}
          onChange={e=>{
            pick(e.target.checked?[...selected,k]:selected.filter(v=>v!==k));
            mark(true);
          }}/>
          {menu.labels[k]}{menu.fixed.includes(k)&&<small> · {background}</small>}</label>;
      })}</div>
      {draft&&<div className="pc-row">
        <button type="button" disabled={draft.length!==menu.count} onClick={()=>{
          const {owner,domain,program}=menu;
          set({...sheet,starting_skills:{program,owner,domain,selected:menu.allowed.filter(k=>draft.includes(k))}});
          discard();
        }}>Apply skills · {draft.length}/{menu.count}</button>
        <button type="button" onClick={discard}>Discard skills</button>
      </div>}
    </>}
    {prior&&<button type="button" onClick={()=>{discard();set(untrained(sheet));}}>Clear skill choices</button>}
  </details>;
}
