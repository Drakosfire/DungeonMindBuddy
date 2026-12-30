import {useEffect,useRef,useState} from "react";
import {api,message,type Catalog,type EarnedGrowth} from "./api";
import type {Gain,Sheet} from "./importSheet";

function source(order:string[]|undefined,level:number){
  const key=order?.[level-1];
  return key?" · "+key.charAt(0).toUpperCase()+key.slice(1):"";
}

export function GainHistory({growth,gains,order}:{growth:EarnedGrowth;gains:Gain[];order?:string[]}){
  return <details>
    <summary>Base HP by level · {growth.base??"Unresolved"}</summary>
    {growth.base==null?<small>A fixed gain falls below the supported minimum.</small>:<>
      <small>Gains include the modifier at that level. Credit covers earlier levels and the current one.</small>
      {growth.history.map(([rank,added,credit,total])=><div key={rank} className="pc-line">
        <span>Level {rank}{source(order,rank)} · {gains[rank-2]==="fixed"?"fixed":"roll "+gains[rank-2]}</span>
        <b>+{added}{credit?" · +"+credit+" credit":""} → {total}</b>
      </div>)}
    </>}
  </details>;
}

export function GainChoices({world,catalog,sheet,set,mark}:{
  world:string;catalog:Catalog;sheet:Sheet;set:(gains?:Gain[])=>void;mark:(dirty:boolean)=>void
}){
  const {level,classes,species,background,subclasses,starting_scores,elective_choices:record}=sheet;
  const prior=record?.gains;
  const initial=()=>Array.from({length:(level??1)-1},(_,i)=>{
    const n=prior?.[i];return typeof n==="number"?String(n):"";
  });
  const [values,edit]=useState(initial);
  const [checked,report]=useState<EarnedGrowth>();
  const [busy,wait]=useState(false),[dirty,change]=useState(false),[error,fail]=useState("");
  const pending=useRef<AbortController|null>(null);
  useEffect(()=>()=>pending.current?.abort(),[]);
  if(!record?.advances||!starting_scores||!level||level<2)return null;
  function reset(){
    pending.current?.abort();pending.current=null;wait(false);change(false);mark(false);
    edit(initial());fail("");report(undefined);
  }
  const gains=values.map(v=>v===""?"fixed":Number(v));
  const rolls=values.filter(Boolean).length;
  async function apply(){
    if(pending.current)return;
    const {native_world_id,binding_version}=catalog;
    const controller=new AbortController();
    pending.current=controller;wait(true);fail("");report(undefined);change(true);mark(true);
    try{
      const response=await api(world,"/elective-choices",{method:"POST",signal:controller.signal,
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({native_world_id,binding_version,classes,level,species,background,
          ...(sheet.class_path?{class_path:sheet.class_path,starting_class:sheet.starting_class}:{}),
          subclasses,starting_scores,elective_choices:{...record,gains}})});
      const {advancement}=await response.json();
      if(controller.signal.aborted)return;
      const growth:EarnedGrowth|undefined=advancement?.growth;
      if(!growth||(growth.base==null?growth.hold!=="fixed_below_minimum":growth.history?.length!==gains.length))
        throw Error("HP history unavailable. Try again.");
      report(growth);set(gains);change(false);mark(false);
    }catch(e){if(!controller.signal.aborted)fail(message(e));}
    finally{if(!controller.signal.aborted){pending.current=null;wait(false);}}
  }
  return <details className="pc-score">
    <summary>HP gains{dirty?" · editing":prior?" · recorded":""}</summary>
    <small>Enter rolls before modifiers. Blank levels use fixed gains when you apply. Printed and current HP stay unchanged.</small>
    <fieldset disabled={busy}>
      <div className="pc-score-grid">{values.map((v,i)=><label key={i}>Level {i+2}{source(sheet.class_path?.order,i+2)}
        <input aria-label={"Level "+(i+2)+" HP roll"} type="text" inputMode="numeric" placeholder="Fixed"
          value={v} onChange={e=>{
            const next=e.target.value;
            edit(values.map((n,j)=>j===i?next:n));report(undefined);fail("");change(true);mark(true);
          }}/>
      </label>)}</div>
      <div className="pc-row">
        <button type="button" disabled={values.some(v=>v!==""&&!/^[1-9]\d{0,4}$/.test(v))} onClick={apply}>
          {!rolls?"Apply fixed gains":rolls===gains.length?"Apply rolls":"Apply rolls and fixed gains"}
        </button>
        {prior&&!dirty&&<button type="button" onClick={()=>{set();edit(values.map(()=>""));report(undefined);}}>Clear gains</button>}
      </div>
    </fieldset>
    {error&&<p role="alert">{error}</p>}
    {busy&&<small role="status">Checking gains…</small>}
    {dirty&&<button type="button" onClick={reset}>Discard gain edits</button>}
    {checked&&prior&&<GainHistory growth={checked} gains={prior} order={sheet.class_path?.order}/>}
  </details>;
}
