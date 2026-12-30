import {useEffect,useState} from "react";
import {api,message,type Catalog} from "./api";
import {type Sheet,type Assignment,scoreMethods} from "./importSheet";

type Method=Assignment["method"];
type Profile={
  program:string;axes:string[];
  domains:Record<string,{label:string;adjustments:Assignment["delta"][]}>;
  methods:{array:{values:number[]};budget:{costs:Record<string,number>;budget:number};roll:{count:number;keep:number;sides:number}};
};
type Props={world:string;catalog:Catalog;sheet:Sheet;set:(s:Sheet)=>void;mark:(dirty:boolean)=>void};
const short=(axis:string)=>axis.slice(0,3).toUpperCase();
function changes(p:Profile,d:Assignment["delta"]){
  return p.axes.filter(a=>d[a]).map(a=>"+"+d[a]+" "+short(a)).join(" · ");
}
export function sameAssignment(a?:Assignment,b?:Assignment){
  if(!a||!b)return a===b;
  const same=(x:Assignment["base"],y:Assignment["base"])=>Object.keys(x).length===Object.keys(y).length&&
    Object.keys(x).every(k=>x[k]===y[k]);
  return a.program===b.program&&a.domain===b.domain&&a.method===b.method&&same(a.base,b.base)&&same(a.delta,b.delta)&&
    JSON.stringify(a.rolls??null)===JSON.stringify(b.rolls??null);
}

export function manual(s:Sheet){
  const next={...s};
  delete next.starting_scores;
  return next;
}

export function ScoreBuilder(props:Props){
  const {sheet,set,mark,world,catalog:{native_world_id,binding_version}}=props;
  const [attempt,load]=useState(0),[profile,show]=useState<Profile>(),[error,fail]=useState("");
  const [version,reset]=useState(0),[left,remainder]=useState<number|null>(null);
  useEffect(()=>{
    if(!attempt)return;
    const controller=new AbortController(),signal=controller.signal;
    fail("");
    void api(world,"/starting-scores",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({native_world_id,binding_version}),signal})
      .then(r=>r.json()).then(data=>{if(!signal.aborted)show(data);})
      .catch(e=>{if(!signal.aborted)fail(message(e));});
    return ()=>controller.abort();
  },[attempt,world,native_world_id,binding_version]);
  const discard=()=>{mark(false);reset(n=>n+1);};
  return <details className="pc-score" onToggle={e=>{if(e.currentTarget.open&&!attempt)load(1);}}>
    <summary>Build starting scores{sheet.starting_scores?" · applied":""}</summary>
    {sheet.level!==1&&<small>Reconstruct level 1 for a single class. Printed scores stay as entered.
      {sheet.elective_choices?" Changing the assignment clears feats and training.":""}</small>}
    {error?<div role="alert">{error} <button type="button" onClick={()=>load(n=>n+1)}>Retry</button></div>:
      profile?<AssignmentForm key={JSON.stringify([version,sheet.background,sheet.abilities,sheet.starting_scores])} {...props} left={left} remainder={remainder} profile={profile} discard={discard}/>:<small>Loading choices…</small>}
    {sheet.starting_scores&&<button type="button" onClick={()=>{discard();set(manual(sheet));}}>{sheet.level===1?"Keep values as manual scores":"Remove starting assignment"}</button>}
  </details>;
}

function AssignmentForm({world,catalog,sheet,set,mark,profile:p,discard,left,remainder}:Props&{profile:Profile;left:number|null;remainder:(n:number|null)=>void;discard:()=>void}){
  const prior=sheet.starting_scores;
  const [method,pick]=useState<Method>(prior?.method??"array");
  const [domain,origin]=useState(prior?.domain??Object.keys(p.domains).find(k=>p.domains[k].label===sheet.background)??"");
  const row=p.domains[domain];
  const [adjustment,boost]=useState(prior?String(row?.adjustments.findIndex(d=>p.axes.every(a=>d[a]===prior.delta[a]))??-1):"");
  const [values,edit]=useState<Record<string,string>>(()=>Object.fromEntries(p.axes.map((a,i)=>
    [a,prior?.rolls?.[i].join(" ")??String(prior?.base[a]??"")])));
  const [dirty,change]=useState(false),[error,fail]=useState("");
  const [pending,wait]=useState(false);
  const {array,budget,roll}=p.methods;
  const rolled=method==="roll";
  const choices=method==="array"?array.values:Object.keys(budget.costs).map(Number);
  const dice=p.axes.map(a=>values[a]?.trim().split(/[ ,]+/).map(Number)??[]);
  const valid=rolled?dice.every(group=>group.length===roll.count&&group.every(n=>Number.isInteger(n)&&n>=1&&n<=roll.sides)):
    p.axes.every(a=>values[a]&&choices.includes(Number(values[a])));
  const delta=adjustment!==""?row?.adjustments[Number(adjustment)]:undefined;
  const touch=()=>{change(true);mark(true);fail("");remainder(null);wait(false);};
  useEffect(()=>{
    if(!pending)return;
    const c=new AbortController();
    const {native_world_id,binding_version}=catalog;
    const entry={program:p.program,method,domain,delta,...(rolled?{rolls:dice}:
      {base:Object.fromEntries(p.axes.map(a=>[a,Number(values[a])]))})};
    void api(world,"/starting-scores",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({native_world_id,binding_version,entry}),signal:c.signal})
      .then(r=>r.json()).then(({remaining,starting_scores,background,abilities})=>{
        if(c.signal.aborted)return;
        set({...sheet,starting_scores,background,...(sheet.level===1?{abilities}:{})});
        remainder(remaining);change(false);mark(false);wait(false);
      }).catch(e=>{if(!c.signal.aborted){fail(message(e));wait(false);}});
    return ()=>c.abort();
  },[pending,sheet,world,catalog]);
  return <>
    <div className="pc-row">{(Object.keys(scoreMethods) as Method[]).map(k=>
      <button type="button" key={k} aria-pressed={method===k} onClick={()=>{
        if(k!==method){touch();pick(k);edit({});}
      }}>{scoreMethods[k]}</button>)}</div>
    <small>{rolled?"Enter "+roll.count+"d"+roll.sides+" per ability, separated by spaces. Keep the highest "+roll.keep+".":
      method==="array"?"Use each once · "+choices.join(", "):"Spend up to "+budget.budget+" points."}</small>
    <div className="pc-score-grid">{p.axes.map(a=><label key={a}>{short(a)}
      {rolled?<input aria-label={a+" dice"} placeholder="Dice" value={values[a]??""}
        onChange={e=>{touch();edit({...values,[a]:e.target.value});}}/>:
        <select aria-label={a+" base"} value={values[a]??""} onChange={e=>{touch();edit({...values,[a]:e.target.value});}}>
          <option value="">—</option>{choices.map(v=><option key={v} value={v}
            disabled={method==="array"&&values[a]!==String(v)&&Object.values(values).includes(String(v))}>
            {method==="array"?v:v+" ("+budget.costs[v]+")"}</option>)}
        </select>}
    </label>)}</div>
    <div className="pc-score-origin"><label>Background<select value={domain} onChange={e=>{touch();origin(e.target.value);boost("");}}>
      <option value="">Choose…</option>{Object.entries(p.domains).map(([k,d])=><option value={k} key={k}>{d.label}</option>)}</select></label>
      <label>Increases<select disabled={!row} value={adjustment} onChange={e=>{touch();boost(e.target.value);}}>
        <option value="">Choose…</option>{row?.adjustments.map((d,i)=><option value={i} key={i}>{changes(p,d)}</option>)}</select></label></div>
    {error&&<div role="alert">{error}</div>}
    {dirty?<div className="pc-row"><button type="button" disabled={pending||!delta||!valid}
      onClick={()=>{fail("");wait(true);}}>{pending?"Checking…":"Apply scores"}</button>
      <button type="button" onClick={discard}>Discard</button></div>:
      prior&&<p role="status">{sheet.level===1?p.axes.map(a=>short(a)+" "+sheet.abilities[a.slice(0,3)]).join(" · "):"Starting assignment ready for Feats & styles."}
        {method==="budget"&&left!=null&&" · "+left+" points left"}</p>}
  </>;
}
