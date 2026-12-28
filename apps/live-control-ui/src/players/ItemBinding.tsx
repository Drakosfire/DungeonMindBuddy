import {useState} from 'react';

export type Binding={definition:string;ready:boolean;trained?:boolean|null;ability?:string;grade?:string;rider?:string};
export type Definition={kind:"attack"|"restore"|"light"|"ammo";name:string;abilities?:string[];damage?:string;
  grip?:number;modes?:string[];ammo?:string;feet?:number;unit?:string;amounts?:Record<string,{dice:number;sides:number;flat:number}>;
  light?:{feet:number;band:string;additional_dim:number;shape:string;lowered?:number}};
export type Definitions=Record<string,Definition>;

export function binding(value:(key:string)=>string){
  if(!value("definition"))return {};
  return {binding:{definition:value("definition"),ready:!!value("ready"),
    ...(value("ability")?{ability:value("ability"),trained:value("training")==="yes",rider:value("rider")||null}:{}),
    ...(value("grade")?{grade:value("grade")}:{})}};
}

export function ItemBinding({definitions,initial,apply,clear}:{clear:()=>void;definitions:Definitions;initial?:Binding;apply:(d:Definition,lowered:boolean)=>void}){
  const [key,set]=useState(initial?.definition??"");
  const def=definitions[key];
  const old=key===initial?.definition?initial:undefined;
  if(!Object.keys(definitions).length)return null;
  return <details className="full" open={!!initial}>
    <summary>{def?def.name:"Link a rule"}</summary>
    <label>Use as<select name="definition" value={key} onChange={e=>{if(def?.light||definitions[e.target.value]?.light)clear();set(e.target.value)}}>
      <option value="">Descriptive only</option>
      {Object.entries(definitions).sort(([,a],[,b])=>a.name.localeCompare(b.name)).map(([k,d])=>
        <option key={k} value={k}>{d.name}{d.kind==="ammo"?" · ammunition":""}</option>)}
    </select></label>
    {def&&<div key={key} className="inv-grid">
      {def.kind==="attack"&&<>
        <label>Ability<select name="ability" required defaultValue={old?.ability??""}>
          {def.abilities?.length!==1&&<option value="">Choose…</option>}
          {def.abilities?.map(a=><option key={a}>{a}</option>)}</select></label>
        <label>Proficient<select name="training" required defaultValue={old?.trained==null?"":old.trained?"yes":"no"}>
          <option value="">Choose…</option><option value="yes">Yes</option><option value="no">No</option></select></label>
        <label>Extra {def.damage} on hit<select name="rider" defaultValue={old?.rider??""}>
          <option value="">None</option>{[4,6,8,10,12].map(n=><option key={n}>d{n}</option>)}</select></label>
      </>}
      {def.amounts&&<label>Grade<select name="grade" required defaultValue={old?.grade??""}><option value="">Choose…</option>
        {Object.entries(def.amounts).map(([grade,p])=><option key={grade} value={grade}>{grade} · {p.dice}d{p.sides} + {p.flat}</option>)}
      </select></label>}
      {def.light?(def.light.shape==="radius"?<>
        <button type="button" onClick={()=>apply(def,false)}>Use {def.light.feet} ft light</button>
        {def.light.lowered&&<button type="button" onClick={()=>apply(def,true)}>Hood down</button>}
        <small>Confirm fuel and exposure. Track burn time manually.</small>
      </>:<small>Directional light requires an observed cone. Track manually.</small>):
      <label>Ready in Combat<input type="checkbox" name="ready" defaultChecked={old?.ready}/></label>}
    </div>}
    {def&&def.kind!=="light"&&<small>Ready requires Carried and a count. Use one record for each physical stack.</small>}
  </details>;
}
