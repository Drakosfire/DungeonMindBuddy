import {CombatEquipment} from "./CombatEquipment";
import {ItemHost} from "./ItemAction";
import {useState,useContext} from "react";
import type {Selection,Capacity} from "./ActiveItems";
import {message} from "./api";

export type Offer=Record<string,{observations:string[];properties:string[]}>;
export type Answers={observed:Record<string,Record<string,boolean>>;included:Record<string,string[]>};
type Result={decision:"resolved";value:number;base:number;sources?:Record<string,number>;included:string[]}|{decision:"held";reason:string};
export type Benefits={hold:string}|{copies:Record<string,{decision:string;missing:string[]}>;properties:Record<string,Result>};
type Props={offer:Offer;selection:Selection;name:(id:string)=>string;compare:(request:Selection)=>Promise<Capacity>};

const labels:Record<string,string>={worn:"Worn",on_person:"On your person",wearing_armor:"Wearing armor",using_shield:"Using a shield",
  armor_class:"AC",saving_throw:"Saves",ability_check:"Checks"};
const label=(key:string)=>labels[key]??key.replaceAll("_"," ");
const signed=(n:number)=>n>0?"+"+n:String(n);

function outcome(reply:Capacity,name:Props["name"]){
  if(reply.decision!=="already_active"||!reply.benefits)return "Recheck the active items.";
  const report=reply.benefits;
  if("hold" in report)return report.hold==="capacity"?"Check attunement limits.":"Recheck the items and who can use them.";
  const lines:string[]=[];
  for(const [id,copy] of Object.entries(report.copies)){
    if(copy.decision==="inactive")lines.push(name(id)+" inactive");
    if(copy.missing.length)lines.push(name(id)+" · confirm "+copy.missing.map(label).join(", ").toLowerCase());
  }
  for(const [key,row] of Object.entries(report.properties)){
    if(row.decision==="held"){
      if(row.reason==="basis")lines.push("Check the sheet’s "+label(key));
    }else{
      lines.push(label(key)+" "+(key==="armor_class"?String(row.value):signed(row.value))+
        (row.included.length?" ("+row.included.map(name).join(", ")+" included)":""));
    }
  }
  return lines.join(" · ")||"No change.";
}

function Choice({title,value,set}:{title:string;value?:boolean;set:(v:boolean|undefined)=>void}){
  return <div className="inv-tools" role="group" aria-label={title}>
    <span>{title}</span>
    {[true,false].map(v=><button key={String(v)} type="button" aria-pressed={value===v}
      onClick={()=>set(value===v?undefined:v)}>{v?"Yes":"No"}</button>)}
  </div>;
}

function CheckBonuses({selection,compare,offer,name}:Props){
  const [observed,setObserved]=useState<Answers["observed"]>({});
  const [basis,setBasis]=useState<Record<string,Record<string,boolean|undefined>>>({});
  const [split,detail]=useState(false);
  const combat=!!useContext(ItemHost)?.casting?.standard;
  const [ready,allow]=useState<Selection>();
  const [answer,display]=useState("");
  function show(text:string){allow(undefined);display(text);}
  const [busy,wait]=useState(false);
  const ids=selection.active;
  const properties=[...new Set(ids.flatMap(id=>offer[id].properties))];
  const sources=(p:string)=>ids.filter(i=>offer[i].properties.includes(p));
  function all(value:boolean){
    if(selected(value)){setBasis({});detail(false);show("");return;}
    setBasis(Object.fromEntries(ids.map(i=>[i,Object.fromEntries(offer[i].properties.map(p=>[p,value]))])));
    detail(false);show("");
  }
  function selected(value:boolean){
    return ids.every(i=>offer[i].properties.every(p=>basis[i]?.[p]===value));
  }
  async function check(){
    wait(true);show("");
    const included:Answers["included"]={};
    for(const p of properties){
      if(sources(p).every(i=>basis[i]?.[p]!==undefined))
        included[p]=sources(p).filter(i=>basis[i][p]);
    }
    try{
      const request={...selection,benefits:{observed,included}};
      const reply=await compare(request);
      show(outcome(reply,name));
      if(reply.decision==="already_active"&&reply.benefits&&"properties" in reply.benefits){
        const values=Object.values(reply.benefits.properties);
        if(combat&&values.every(v=>v.decision==="resolved")&&
          values.some(v=>v.decision==="resolved"&&Object.keys(v.sources??{}).length))allow(request);
      }
    }catch(error){show(message(error));}
    finally{wait(false);}
  }
  return <fieldset className="inv-benefits" disabled={busy}>
    {ids.map(i=><div key={i}>
      {ids.length>1&&<strong>{name(i)}</strong>}
      {offer[i].observations.map(k=><Choice key={k} title={label(k)} value={observed[i]?.[k]} set={v=>{
        const values={...observed[i]};
        if(v===undefined)delete values[k];else values[k]=v;
        setObserved({...observed,[i]:values});show("");
      }}/>)}
    </div>)}
    <div className="inv-tools" role="group" aria-label="Bonuses already on sheet">
      <span>On sheet?</span>
      <button type="button" aria-pressed={selected(false)} onClick={()=>all(false)}>None</button>
      <button type="button" aria-pressed={selected(true)} onClick={()=>all(true)}>All</button>
      {(properties.length>1||ids.length>1)&&<button type="button" aria-expanded={split}
        onClick={()=>{detail(!split);show("");}}>By stat</button>}
    </div>
    {split&&ids.map(i=><div key={i}>
      {ids.length>1&&<strong>{name(i)}</strong>}
      {offer[i].properties.map(p=><Choice key={p} title={label(p)+" included"} value={basis[i]?.[p]}
        set={v=>{setBasis({...basis,[i]:{...basis[i],[p]:v}});show("");}}/>)}
    </div>)}
    <div className="inv-tools">{!combat&&<small>Doesn’t change rolls.</small>}
      <button type="button" onClick={()=>void check()}>Check bonuses</button></div>
    <div role="status">{busy?"Checking…":answer}</div>
    {ready&&<CombatEquipment selection={ready}/>}
  </fieldset>;
}

export function ItemBenefits(props:Props){
  const [open,toggle]=useState(false);
  return <details onToggle={e=>toggle(e.currentTarget.open)}>
    <summary>Equipment bonuses</summary>
    {open&&<CheckBonuses {...props}/>}
  </details>;
}
