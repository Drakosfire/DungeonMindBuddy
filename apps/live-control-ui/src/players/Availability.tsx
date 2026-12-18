import {useEffect,useState} from "react";
import {readCharacter,type Catalog,type Snapshot} from "./api";
import type {Reading,Entry} from "./Reading";

type Props={world:string;catalog:Catalog;record:Snapshot;reading:Reading};
function quote(reading:Reading,item:Entry){
  return item.refs.map(ref=>{
    const s=reading.evidence.spans.find(span=>span.id===(typeof ref==="string"?ref:ref[0]))!;
    const text=typeof ref==="string"?s.text:Array.from(s.text).slice(ref[1],ref[2]).join("");
    return {text,location:["p. "+s.page,s.locator.field,item.id].filter(Boolean).join(" · ")};
  });
}

export function Availability({world,catalog,record,reading}:Props){
  const [open,setOpen]=useState(false);
  const [id,pick]=useState("");
  const [answer,set]=useState<Reading|string>();
  const [query,ask]=useState("");
  const {version,entries}=reading.interpretation;
  useEffect(()=>{
    if(!query)return;
    const c=new AbortController();
    void readCharacter(world,catalog,record,false,c.signal).then(value=>{
      if(c.signal.aborted)return;
      const current=value?.reading;
      set(current?.interpretation.review==="accepted"&&current.interpretation.version===version?
        current:"Reading changed or unavailable. Reopen the sheet.");
    }).catch(()=>{if(!c.signal.aborted)set("Unable to verify access to this revision.");});
    return ()=>c.abort();
  },[query,world,catalog,record,version]);
  function clear(){ask("");set(undefined);}
  if(reading.interpretation.review!=="accepted")return null;
  return <details onToggle={e=>{setOpen(e.currentTarget.open);clear();}}>
    <summary>Ask Buddy about availability</summary>
    {open&&<div>
      <select aria-label="Sheet entry" value={id} onChange={e=>{pick(e.target.value);clear();}}>
        <option value="">Choose an entry</option>
        {entries.filter(e=>!e.roles.includes("statistic")).map(e=>
          <option key={e.id} value={e.id}>{e.label} · {quote(reading,e)[0].location}</option>)}
      </select>
      <button type="button" disabled={!id||!!query&&!answer} onClick={()=>{
        if(query){clear();return;}
        ask(id);
      }}>{answer?"Dismiss answer":"Can I use this now?"}</button>
      {query&&(!answer||typeof answer==="string"?<p role="status">{answer??"Checking this revision…"}</p>:
        <Answer reading={answer} id={query}/>)}
    </div>}
  </details>;
}

function Answer({reading,id}:{reading:Reading;id:string}){
  const {entries,links,unresolved}=reading.interpretation;
  const items=new Map(entries.map(e=>[e.id,e]));
  const selected=items.get(id);
  if(!selected)return <p>Entry unavailable.</p>;
  const ids=new Set([id]);
  for(const current of ids)for(const link of links){
    if(link.kind!=="alternate-description")continue;
    if(link.from===current)ids.add(link.to);
    if(link.to===current)ids.add(link.from);
  }
  const related=links.filter(l=>ids.has(l.from)&&["requires","spends","restores"].includes(l.kind));
  const evidence=new Set([...Array.from(ids,key=>items.get(key)!),...related.map(l=>items.get(l.to)!)]);
  return <div role="status">
    <p><b>{selected.label} · Revision {reading.evidence.source.revision}</b><br/>
      I can’t confirm availability. Remaining uses and current conditions are unknown.</p>
    {!related.length&&!Array.from(ids).some(key=>items.get(key)!.facts.length)&&<p>No reviewed usage terms found.</p>}
    {related.map(link=><p key={link.id}>Reviewed link · {items.get(link.from)!.label} {link.kind} {items.get(link.to)!.label}
      {link.facts.map((f,i)=><span key={i}> · {f.key} {f.state==="known"?
        (typeof f.value==="object"?f.value?.expression:f.value)??f.printed:f.state}</span>)}</p>)}
    {[...evidence].map(e=><div key={e.id}>
      {e.facts.filter(f=>f.key==="printed_usage").map((f,i)=><p key={i}>Printed limit · {f.printed}</p>)}
      {quote(reading,e).map(({text,location},i)=><p key={i}><small>{location}</small><br/>{text}</p>)}
      {unresolved.filter(u=>u.candidates.includes(e.id)).map((u,i)=><small key={i}>{u.reason}</small>)}
    </div>)}
  </div>;
}
