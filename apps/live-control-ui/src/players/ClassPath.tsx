import {useEffect,useRef,useState} from "react";
import {api,message,type Catalog,type Timeline} from "./api";
import type {Sheet} from "./importSheet";

type Path=NonNullable<Sheet["class_path"]>;
const title=(s:string)=>s.charAt(0).toUpperCase()+s.slice(1);
const state=(value:boolean|null)=>value==null?"Unknown":value?"Met":"Unmet";
const sequence=(order:string[])=>order.map(title).join(" → ");

function Checks({result,path,edit,stale}:{result:Timeline;path:Path;stale?:boolean;edit?:(level:number,axis:string,v:string)=>void}){
  return <>{result.entries.map(({level,checks,met})=>{
    const fields=[...new Set(Object.values(checks).flatMap(c=>c.fields))];
    const scores=path.observations.find(v=>v.rank===level)?.scores;
    return <div className="pc-before-entry" key={level}>
      <b>Before level {level} · {title(path.order[level-1])}</b>{!stale&&" · "+state(met)}
      {Object.entries(checks).map(([k,c])=><div key={k}><small>
        {title(k)} · {c.fields.map(a=>a.slice(0,3).toUpperCase()).join(c.mode==="any"?" or ":" and ")} ≥ {result.minimum}
        {!stale&&" · "+state(c.met)}
      </small></div>)}
      <div className="pc-entry-values">{fields.map(field=>{
        const key=field.slice(0,3),name=key.toUpperCase(),n=scores?.[key];
        return edit?<label key={key}>{name}
          <input aria-label={`Level ${level} ${name} before entry`} type="number" min={1} max={30}
            value={n??""} placeholder="—" onChange={e=>edit(level,key,e.target.value)}/>
        </label>:n!=null?<small key={key}>{name} {n}</small>:null;
      })}</div>
    </div>;
  })}</>;
}

export function EarnedEntries({entries,path}:{entries?:Timeline["entries"];path?:Path}){
  if(!entries||!path)return null;
  return <div>{entries.map(row=><div key={row.level}>
    <small>Level {row.level} · {title(path.order[row.level-1])} entry from advancement · {state(row.met)}</small>
    {!row.met&&Object.entries(row.checks).filter(([,c])=>c.met===false).map(([k,c])=>
      <div key={k}><small>{title(k)} needs {c.fields.map(a=>a.slice(0,3).toUpperCase()).join(c.mode==="any"?" or ":" and ")}</small></div>)}
  </div>)}</div>;
}

export function LevelOrder({path,result,earned}:{path:Path;result?:Timeline;earned?:Timeline["entries"]}){
  return <details>
    <summary>Level order</summary>
    {result?<><div>{result.steps.map(([,key,n])=>title(key)+" "+n).join(" → ")}</div>
      {earned&&<><EarnedEntries entries={earned} path={path}/><small>Reported entry scores</small></>}
      <Checks result={result} path={path}/></>:<>
      <div>{sequence(path.order)}</div><small>Entry comparisons unavailable.</small>
    </>}
  </details>;
}

export function ClassPath({sheet,rows,world,catalog,set,mark}:{
  sheet:Sheet;rows:{key:string;level:number}[];world:string;catalog:Catalog;
  set:(s:Sheet)=>void;mark:(dirty:boolean)=>void
}){
  const [draft,change]=useState<Path>(),[checked,show]=useState<Timeline>();
  const [editing,edit]=useState(false),[busy,wait]=useState(false),[error,fail]=useState("");
  const pending=useRef<AbortController|null>(null);
  useEffect(()=>()=>pending.current?.abort(),[]);
  const saved=sheet.class_path;
  function reset(){
    pending.current?.abort();pending.current=null;wait(false);change(undefined);show(undefined);
    fail("");edit(false);mark(false);
  }
  async function check(path:Path,orderOnly=false){
    if(pending.current)return;
    const controller=new AbortController();
    const {classes,level}=sheet,{native_world_id,binding_version}=catalog;
    pending.current=controller;wait(true);fail("");
    try{
      const response=await api(world,"/class-options",{method:"POST",signal:controller.signal,
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({native_world_id,binding_version,classes,level,class_path:orderOnly?{order:path.order,observations:[]}:path})});
      const result:Timeline=await response.json();
      if(controller.signal.aborted)return;
      if(!result.steps||!result.entries)throw Error("Level order unavailable. Try again.");
      show(result);edit(orderOnly&&path.observations.length>0);
    }catch(e){if(!controller.signal.aborted)fail(message(e));}
    finally{if(!controller.signal.aborted){pending.current=null;wait(false);}}
  }
  if(!draft)return <div className="pc-path">
    {saved&&<small>{sequence(saved.order)}</small>}
    <div className="pc-row">
      <button type="button" onClick={()=>{
        mark(true);change(saved??{order:[sheet.starting_class!],observations:[]});
        if(saved)void check(saved);
      }}>{saved?"Edit level order":"Record level order"}</button>
      {saved&&<button type="button" onClick={()=>{const s={...sheet};delete s.class_path;set(s);}}>Clear order</button>}
    </div>
  </div>;
  const {order,observations}=draft;
  const remaining=rows.map(({key,level})=>({key,n:level-order.filter(k=>k===key).length})).filter(x=>x.n);
  function observe(rank:number,axis:string,value:string){
    const scores={...observations.find(v=>v.rank===rank)?.scores};
    if(value==="")delete scores[axis];else scores[axis]=Number(value);
    const next=observations.filter(v=>v.rank!==rank);
    if(Object.keys(scores).length)next.push({rank,scores});
    change({order,observations:next.sort((a,b)=>a.rank-b.rank)});
    fail("");edit(true);
  }
  return <div className="pc-path">
    <strong>Level order</strong>
    <div>{sequence(order)}</div>
    {busy?<small>Checking entry requirements…</small>:<>
      {remaining.length>0&&<div className="pc-row">
        Level {order.length+1}
        {remaining.map(({key,n})=><button type="button" key={key} onClick={()=>{
          const path={order:[...order,key],observations};
          // Rebuild the inputs from the order alone. A retained, unverified
          // observation must never prevent its own correction.
          change(path);if(path.order.length===sheet.level)void check(path,true);
        }}>{title(key)} · {n} left</button>)}
      </div>}
      {checked&&<><small>Use scores at the time. Leave unknown scores blank.</small>
        <Checks path={draft} result={checked} edit={observe} stale={editing}/>
      </>}
      {error&&<div role="alert">{error}</div>}
    </>}
    <div className="pc-row">
      {!busy&&order.length>1&&<button type="button" onClick={()=>{
        change({order:order.slice(0,-1),observations:observations.filter(v=>v.rank<order.length)});
        fail("");show(undefined);edit(false);
      }}>Back one level</button>}
      <button type="button" onClick={reset}>Cancel order</button>
      {!busy&&!remaining.length&&(checked&&!editing?
        <button type="button" onClick={()=>{set({...sheet,class_path:draft});reset();}}>Use order</button>:
        <button type="button" onClick={()=>void check(draft,!checked)}>{error?"Retry check":"Check scores"}</button>)}
    </div>
  </div>;
}
