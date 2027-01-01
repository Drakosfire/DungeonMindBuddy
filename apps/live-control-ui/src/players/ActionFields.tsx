import {EquipmentHint} from "../combat/DerivedArmor";
import {useState} from "react";
import type {Menu,Props} from "./StandardActions";

export const names:Record<string,string>={interact:"Interact",weapon:"Weapon",strike:"Unarmed",seize:"Grapple",displace:"Shove",
  assist_attack:"Attack",assist_roll:"Check",first_aid:"Stabilize",ruling:"Improvise",travel:"Move",interrupt:"Opportunity attack"};


export function observations(data:FormData){
  const facts:Record<string,unknown>={};
  const numbers=["contribution","speed","feet","surcharge","distance","dc","size_delta","intelligence"];
  const bools=["eligible","proficient","dying","unseen","free_hand","visible","test","requires_action"];
  for(const [name,value] of data.entries()){
    if(!value||["target","d20","modifier","mode"].includes(name))continue;
    facts[name]=numbers.includes(name)?Number(value):bools.includes(name)?value!=="no":String(value).trim();
  }
  const faces=data.getAll("d20").filter(Boolean).map(Number);
  if(faces.length)facts.roll={faces,modifier:Number(data.get("modifier")||0),advantage:data.get("mode")==="advantage",disadvantage:data.get("mode")==="disadvantage"};
  return facts;
}

function NumberField({name,label,initial,min=0,max=100000,optional=false}:{name:string;label:string;initial?:number;min?:number;max?:number;optional?:boolean}){
  return <label>{label}<input name={name} type="number" min={min} max={max} required={!optional} defaultValue={initial}/></label>;
}
function Choice({name,options,initial,onPick}:{name:string;options:string[][];initial?:string;onPick?:(v:string)=>void}){
  return <div className="action-options">{options.map(([id,label])=><label key={id}>
    <input type="radio" name={name} value={id} defaultChecked={initial===id} onChange={()=>onPick?.(id)} required/>{label??id}
  </label>)}</div>;
}
export function ActionFields({form:k,menu,actor,draft,opportunity,skills,submit,error}:Props&{submit:string;error:string;form:string;menu:Menu;opportunity:boolean}){
  const [target,pick]=useState("");
  const [test,check]=useState(false);
  const [stance,decide]=useState("");
  const [skill,select]=useState(k==="conceal"?"Stealth":k==="first_aid"?"Medicine":"");
  const finding=k==="discover"&&!!target;
  const choices=finding?[]:menu.forms[k].skills;
  const attack=["strike","seize","displace"].includes(k);
  const help=k==="assist_roll"||k==="assist_attack";
  const object=k==="object"||k==="ruling";
  const needsTarget=attack||help||["request","escape","release","first_aid"].includes(k);
  const active=draft.effects?.active??[];
  const linked=(id:string,kind:string)=>active.some(e=>e.standard?.kind===kind&&e.target_ids.includes(id));
  const roll=attack||["recall","conceal","discover","first_aid","escape"].includes(k)||test||stance==="hesitant";
  const bonus=draft.effects?.active.find(e=>e.capability?.kind==="skill"&&e.target_ids.includes(actor.id)&&e.capability.detail?.toLowerCase()===(finding?"Perception":skill.replace(/^\w+ \((.*)\)$/,"$1")).toLowerCase());
  const known=skills?.[finding?"Perception":skill.replace(/^\w+ \((.*)\)$/,"$1")];
  const m=menu.movement;
  const ready=Object.entries(menu.forms).filter(([id,f])=>id==="travel"||menu.roots.includes(f.root)&&!["cast","reserve"].includes(id));
  const list=draft.entities.filter(row=>row.id!==actor.id&&!row.defeated&&!row.waiting_to_enter&&
    (k!=="first_aid"||row.hp===0)&&(k!=="discover"||linked(row.id,"hidden"))&&
    (k!=="escape"||active.some(e=>e.source_id===row.id&&e.standard?.kind==="grappled"&&e.target_ids.includes(actor.id)))&&
    (k!=="release"||active.some(e=>e.source_id===actor.id&&e.standard?.kind==="grappled"&&e.target_ids.includes(row.id))));
  const allies=["assist_roll","first_aid"].includes(k);
  return <>
    {(needsTarget||k==="discover"&&list.length>0)&&<>
      {k==="discover"&&<label><input name="target" type="radio" value="" checked={!target} onChange={()=>{pick("");select("")}}/>Search the scene</label>}
      {!list.length&&<small>No eligible participant.</small>}
      <div className="item-targets">{(allies?[false,true]:[true,false]).map(enemy=>{
        const rows=list.filter(e=>(e.team==="enemy")===enemy);
        return rows.length>0&&<details key={String(enemy)} open={enemy!==allies||rows.length===list.length}><summary>{enemy?"Enemies":"Allies"} · {rows.length}</summary>
          {rows.map(row=><label key={row.id}><input type="radio" name="target" required={needsTarget} checked={target===row.id} value={row.id} onChange={()=>pick(row.id)}/>{row.name}</label>)}
        </details>;
      })}</div>
    </>}
    {opportunity&&<><small>Leaving reach using</small><Choice name="cause" initial="movement" options={[["movement","Movement"],["action","Action"],["bonus_action","Bonus"],["reaction","Reaction"]]}/></>}
    {["extend","evade","travel","posture"].includes(k)&&m.speed==null&&<NumberField name="speed" label="Speed (ft)"/>}
    {k==="travel"&&<><NumberField name="feet" label="Move (ft)" min={1}/><NumberField name="surcharge" label="Extra cost (ft)" optional/></>}
    {k==="reserve"&&<>
      <label>When<input type="text" maxLength={160} required name="trigger" placeholder="The door opens"/></label>
      <Choice name="choice" options={ready.map(([id,f])=>[id,names[id]??f.label])}/>
      <small>To ready a spell, choose it under Spells and set its trigger before choosing targets.</small>
    </>}
    {k==="conceal"&&<>
      <label><input type="checkbox" name="unseen" required/>Out of every enemy’s sight</label>
      <Choice name="cover" options={[["total","Total cover"],["three_quarters","¾ cover"],["obscured","Heavily obscured"]]}/>
    </>}
    {(attack||k==="assist_attack")&&<><input type="hidden" name="distance" value="5"/><small>Choose a creature within 5 ft.</small></>}
    {help&&<label><input type="checkbox" required name="eligible"/>Able to assist</label>}
    {k==="assist_roll"&&<><label>Skill or tool<input required name="skill" maxLength={160}/></label><label><input type="checkbox" required name="proficient"/>Proficient</label></>}
    {k==="first_aid"&&<label><input type="checkbox" required name="dying"/>Dying</label>}
    {k==="strike"&&linked(target,"evasion")&&<><small>Can the target see you?</small><Choice name="visible" options={[["yes","Yes"],["no","No"]]}/></>}
    {(k==="seize"||k==="displace")&&<>
      <small>Target is at most one size larger.</small><input type="hidden" name="size_delta" value="1"/>
      {k==="seize"?<label><input type="checkbox" required name="free_hand"/>Free hand to grapple</label>:
        <Choice name="choice" options={[["prone","Knock prone"],["push_5_feet","Push 5 ft"]]}/>}
      <small className="save-label">Target’s save</small><Choice name="ability" options={[["strength","Strength"],["dexterity","Dexterity"]]}/>
    </>}
    {(k==="object"||k==="interact")&&<label>Object<input name="object" required maxLength={160}/></label>}
    {k==="interact"&&<><Choice name="during" options={[["move","During movement"],["action","During an action"]]}/><input type="hidden" name="requires_action" value="no"/></>}
    {(k==="request"||k==="ruling")&&<label>Intent<input name="intent" required maxLength={160}/></label>}
    {object&&<>
      <Choice name="test" initial="no" onPick={v=>check(v==="yes")} options={[["no","GM ruling"],["yes","Check"]]}/>
      {test?<label>Skill<input name="skill" onChange={e=>select(e.target.value)} required maxLength={160}/></label>:<label>Outcome<input name="outcome" required maxLength={160}/></label>}
    </>}
    {k==="request"&&<>
      <Choice name="disposition" onPick={decide} options={[["willing","Willing"],["hesitant","Hesitant"],["unwilling","Unwilling"]]}/>
      {stance==="hesitant"&&<Choice name="attitude" options={[["friendly","Friendly"],["indifferent","Indifferent"],["hostile","Hostile"]]}/>}
    </>}
    {roll&&<>
      {finding&&<><input name="skill" type="hidden" value="Perception"/><small>Perception against the hiding roll</small></>}
      {!!choices.length&&<Choice key={target} name="skill" onPick={select} options={choices.map(s=>[s])}/>}
      {(test||stance==="hesitant"||k==="recall"||k==="discover"&&!target)&&<NumberField name="dc" label="DC" min={1}/>}
      <div className="action-roll">
        <NumberField name="d20" label="d20" min={1} max={20}/>
        <NumberField name="d20" label="2nd if needed" min={1} max={20} optional/>
        {k!=="strike"&&(known!=null?<small>{finding?"Perception":skill} {known>=0?"+":""}{known}</small>:<NumberField name="modifier" label="Modifier" min={-100} max={100}/>)}
      </div>
      {k!=="strike"&&<EquipmentHint actor={attack?target:actor.id} check={!attack}/>}
      {bonus&&k!=="strike"&&<label>{bonus.name} · d{bonus.capability?.value}<input type="number" name="contribution" min={1} max={bonus.capability?.value??0} required/></label>}
      <details><summary>Other roll modifiers</summary>
        <Choice name="mode" initial="normal" options={[["normal","None"],["advantage","Advantage"],["disadvantage","Disadvantage"]]}/>
      </details>
    </>}
    {error&&<div role="alert">{error}</div>}
    <button type="submit" disabled={needsTarget&&!target} className="item-step">{submit}</button>
  </>;
}
