import {ItemBenefits,type Offer,type Answers,type Benefits} from "./ItemBenefits";
import {qualification,type Witness} from "./ItemReference";
import {ItemInterval,type Check} from "./ItemInterval";
import {useState} from "react";
import type {Entry} from "./Inventory";
import {message} from "./api";

export type Selection={view:string; instance:string; active:string[]; complete:boolean; check?:Check;benefits?:Answers};
export type Capacity={decision:"unverified"}|{
  decision:"already_active"|"available"|"copy_limit"|"total_limit"|"unknown";
  benefit_options?:Offer;benefits?:Benefits; occupied:number; total:number|null; complete:boolean; witness?:Witness; check?:{outcome:string;reason:string};
};
type Props={
  view:string; instance:string; items:Entry[]; session:number;
  recorded?:string[]; save?:(request:Selection)=>void;
  compare:(request:Selection)=>Promise<Capacity>;
};

function report(reply:Capacity){
  switch(reply.decision){
    case "unverified":return "Check the class and level on the saved reading in Players.";
    case "already_active":return "You marked this copy as attuned.";
    case "copy_limit":return "The limit for copies of this item is reached.";
    case "total_limit":return "All attunement slots are occupied.";
    case "available":return reply.complete&&reply.total!=null&&reply.total>reply.occupied
      ? `${reply.occupied} of ${reply.total} slots used. Room for this item.`
      : "Capacity unverified.";
    case "unknown":return !reply.complete?"Other items may occupy slots.":
      reply.total==null?"Check the subclass on the saved sheet.":"Check the selected copies for conflicting limits.";
    default:return "Capacity unverified.";
  }
}

function SelectionList({view,instance,items,compare,session,recorded,save}:Props){
  const [active,set]=useState<string[]>(recorded??[]);
  const [answer,show]=useState("");
  const [follow,onResult]=useState<{selection:Selection;attuned:boolean;offer?:Offer}|null>(null);
  const [busy,wait]=useState(false);
  const rows=items.filter(i=>i.reference?.instance&&i.reference.requirement!=="no_header_requirement");
  async function check(complete:boolean){
    wait(true);show("");onResult(null);
    try{
      const selection={view,instance,active,complete};
      const reply=await compare(selection);
      const bond=reply.decision!=="unverified"&&reply.witness&&"bond" in reply.witness
        ?qualification(reply.witness):"";
      show([report(reply),bond].filter(Boolean).join(" "));
      if(reply.decision==="already_active"&&active.includes(instance))
        onResult({selection,attuned:true,offer:reply.benefit_options});
      if(reply.decision==="available"&&reply.complete&&complete&&!active.includes(instance)
        &&reply.total!=null&&reply.total>reply.occupied)
        onResult({selection,attuned:false});
    }
    catch(error){show(message(error));}
    finally{wait(false);}
  }
  return <>
    <small>Session {session} · Which items are already attuned? This check won’t change them.</small>
    {rows.map((row)=>{
      const id=row.reference!.instance!;
      const twins=rows.filter(r=>r.name===row.name);
      return <label key={id}>
        <input type="checkbox" disabled={busy} checked={active.includes(id)} onChange={e=>{
          show("");onResult(null);
          set(e.target.checked?[...active,id]:active.filter(v=>v!==id));
        }}/>
        <span>{row.name}{twins.length>1&&" · "+(twins.indexOf(row)+1)}
          {id===instance?" (this copy)":row.reference!.title!==row.name?" · "+row.reference!.title:""}</span>
      </label>;
    })}
    <div className="inv-tools">
      <button type="button" disabled={busy} onClick={()=>void check(true)}>
        {active.length?"These are all":"None attuned"}
      </button>
      <button type="button" disabled={busy} onClick={()=>void check(false)}>List incomplete</button>
    </div>
    <small role="status">{busy?"Checking slots…":answer}</small>
    {follow?.offer&&<ItemBenefits offer={follow.offer} selection={follow.selection} compare={compare} name={id=>{
      const item=rows.find(row=>row.reference?.instance===id);
      if(!item)return "Item";
      const same=rows.filter(row=>row.name===item.name);
      return same.length>1?item.name+" · "+(same.indexOf(item)+1):item.name;
    }}/>}
    {follow&&<ItemInterval {...follow} compare={compare} save={follow.selection.complete?save:undefined}/>}
  </>;
}

export function ActiveItems(props:Props){
  const [open,toggle]=useState(false);
  return <details className="inv-attunement" onToggle={e=>toggle(e.currentTarget.open)}>
    <summary>Check attunement slots</summary>
    {open&&<SelectionList {...props}/>}
  </details>;
}
