import {useState} from "react";
import type {Entry} from "./Inventory";
import {message} from "./api";

export type Selection={view:string; instance:string; active:string[]; complete:boolean};
export type Capacity={decision:"unverified"}|{
  decision:"already_active"|"available"|"copy_limit"|"total_limit"|"unknown";
  occupied:number; total:number|null; complete:boolean;
};
type Props={
  view:string; instance:string; items:Entry[]; session:number;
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

function SelectionList({view,instance,items,compare,session}:Props){
  const [active,set]=useState<string[]>([]);
  const [answer,show]=useState("");
  const [busy,wait]=useState(false);
  const rows=items.filter(i=>i.reference?.instance&&i.reference.requirement!=="no_header_requirement");
  async function check(complete:boolean){
    wait(true);show("");
    try{show(report(await compare({view,instance,active,complete})));}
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
          show("");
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
  </>;
}

export function ActiveItems(props:Props){
  const [open,toggle]=useState(false);
  return <details className="inv-attunement" onToggle={e=>toggle(e.currentTarget.open)}>
    <summary>Check attunement slots</summary>
    {open&&<SelectionList {...props}/>}
  </details>;
}
