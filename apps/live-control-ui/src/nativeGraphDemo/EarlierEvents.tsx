import {useState} from "react";
import type {Chapter,Claim} from "./graphPaths";

interface Props {
  link:Chapter["links"][number];
  where:ReadonlyMap<string,Chapter>;
  claims:ReadonlyMap<string,Claim>;
  names:ReadonlyMap<string,string>;
  group(id:string):string;
  go(id:string):void;
}

export function EarlierEvents({link,where,claims,names,group,go}:Props){
  const [expanded,show]=useState<Chapter|null>(null);
  const [filter,setFilter]=useState("");
  const term=filter.trim().toLowerCase();
  const chapters=new Map<Chapter,string[]>();
  for(const id of new Set(link.earlier)){
    const chapter=where.get(id)!;
    const events=chapters.get(chapter)??[];
    events.push(id);
    chapters.set(chapter,events);
  }
  const roots=new Set(claims.get(link.id)!.roles.map(([id])=>group(id)));
  return <div className="story-earlier">
    {[...chapters].sort(([a],[b])=>a.session-b.session||a.source.localeCompare(b.source)).map(([s,ids])=>{
      ids.sort((a,b)=>s.positions[a].index-s.positions[b].index);
      const labels=[...new Set(ids.map(id=>s.positions[id].scene).filter(v=>v&&v!=="?"))];

      const open=expanded===s;
      const matches=(id:string)=>names.get(id)?.toLowerCase().includes(term);
      const visible=open && term ? ids.filter(id=>matches(id)||claims.get(id)!.roles.some(([rid])=>matches(rid))) : ids;
      return <div key={JSON.stringify([s.campaign,s.session,s.source])}>
        <button aria-expanded={open} onClick={()=>{setFilter("");show(open?null:s);}}>
          Session {s.session} · {ids.length} {ids.length===1?"event":"events"} {open?"▾":"▸"}
          <small>{labels.slice(0,2).join(" / ")}{labels.length>2?" +"+(labels.length-2):""}</small>
        </button>
        {open && ids.length>1 && <label>
          Find in Session {s.session} · <span role="status">{visible.length} of {ids.length}</span>
          <input type="search" placeholder="Name or event" aria-label={`Find in Session ${s.session}`}
            value={filter} onChange={e=>setFilter(e.target.value)}/>
        </label>}
        {open && <ol>{visible.map(id=>{
          const roles=claims.get(id)!.roles;
          const shared=roles.filter(([rid])=>roots.has(group(rid)));
          const other=term ? roles.filter(([rid])=>matches(rid)&&!roots.has(group(rid))) : [];
          return <li key={id}>
          <small>{[s.positions[id].scene,claims.get(id)?.standing,claims.get(id)?.modality,claims.get(id)?.uncertainty]
            .filter(x=>x&&x!=="?").join(" · ")}</small>
          <button onClick={()=>go(id)}>{names.get(id)} ↗</button>
          {shared.length>0 && <small>Also on the link · {shared.map(([rid,role])=>role+" · "+names.get(rid)).join(" / ")}</small>}
          {other.length>0 && <small>Matching names · {other.map(([rid,role])=>role+" · "+names.get(rid)).join(" / ")}</small>}
        </li>;})}</ol>}
      </div>;
    })}
  </div>;
}
