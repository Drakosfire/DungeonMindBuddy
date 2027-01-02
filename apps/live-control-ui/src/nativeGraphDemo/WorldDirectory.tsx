import { handoffPhrase } from "./handoff";
import {useMemo, useState} from "react";
import type {NativeGraph} from "./nativeGraphDemoApi";
import type {Paths,Claim} from "./graphPaths";

const kinds = {
  character:"Characters", location:"Locations", organization:"Organizations and factions",
  collective:"Groups", creature:"Creatures", item:"Items", unknown:"Unclassified"
};
type Kind=keyof typeof kinds;
interface Entry {
  id:string;
  names:Set<string>;
  types:Set<Kind>;
  claims:Set<Claim>;
  roles:Set<string>;
  example:string;
  appearances:Set<string>;
  sources:Set<string>;
  scene?:string;
}

export function directory(graph:NativeGraph,paths:Paths){
  const names=new Map(graph.nodes.map(n=>[n.id,n.name]));
  const root=new Map<string,string>();
  for(const group of paths.groups)for(const id of group)root.set(id,group[0]);
  const chapters=new Map<string,{key:string;campaign:string}>();
  for(const s of paths.narrative?.sessions??[]){
    const chapter={key:JSON.stringify([s.campaign,s.session,s.source]),campaign:s.campaign.replace(/^.*-c(\d+)$/i,"Campaign $1")};
    for(const g of s.segments)for(const id of g.members)chapters.set(id,chapter);
    for(const link of s.links)chapters.set(link.id,chapter);
  }
  const entries=new Map<string,Entry>();
  for(const c of paths.claims){
    const phrase=handoffPhrase(c);
    if(phrase && names.has(c.id)){
      const chapter=chapters.get(c.id);
      entries.set(c.id,{id:c.id,names:new Set([phrase]),types:new Set(["item"]),claims:new Set([c]),
        roles:new Set(["Handoff wording · Current ownership unspecified"]),example:names.get(c.id)!,
        appearances:new Set(chapter?[chapter.key]:[]),sources:new Set(chapter?[chapter.campaign]:[]),
        scene:chapter?c.id:undefined});
    }
    for(const [id,role] of c.roles){
      const name=names.get(id)?.trim();
      if(!name||name==="?")continue;
      const key=root.get(id)??id;
      let e=entries.get(key);
      if(!e){
        e={id,sources:new Set(),example:names.get(c.id)??'',names:new Set(),types:new Set(),claims:new Set(),roles:new Set(),appearances:new Set()};
        entries.set(key,e);
      }
      e.names.add(name);
      e.roles.add(role);
      e.claims.add(c);
      const session=chapters.get(c.id);
      if(session){
        e.appearances.add(session.key);
        e.sources.add(session.campaign);
        e.scene??=id;
      }else if(c.kind==="reference")e.sources.add("Worldbuilding");
      if(c.subject_facet?.[0]===id){
        const type=c.subject_facet[1];
        e.types.add(type==="faction"?"organization":type);
      }
      for(const [rid,type] of c.reviewed_facets??[])if(rid===id)e.types.add(type==="place"?"location":type);
      if(c.semantic?.facets.some(([rid])=>rid===id))e.types.add("item");
    }
  }
  for(const e of entries.values())if(!e.types.size)e.types.add("unknown");
  return [...entries.values()].sort((a,b)=>b.appearances.size-a.appearances.size||
    b.claims.size-a.claims.size||Number(a.types.has("unknown"))-Number(b.types.has("unknown"))||
    names.get(a.id)!.localeCompare(names.get(b.id)!)||a.id.localeCompare(b.id));
}

interface Props {
  graph:NativeGraph;
  paths:Paths;
  initial?:string|null;
  findScenes?(label:string):void;
  follow(id:string,story:boolean):void;
}

export function WorldDirectory({graph,paths,follow,initial,findScenes}:Props){
  const entries=useMemo(()=>directory(graph,paths),[graph,paths]);
  const labels=useMemo(()=>{
    const byLabel=new Map<string,Set<Entry>>();
    for(const e of entries)for(const name of e.names){
      const key=name.toLowerCase();
      if(!byLabel.has(key))byLabel.set(key,new Set());
      byLabel.get(key)!.add(e);
    }
    return byLabel;
  },[entries]);
  const [query,search]=useState(()=>{
    if(!initial)return "";
    const group=paths.groups.find(g=>g.includes(initial));
    const ids=new Set(group??[initial]);
    const entry=entries.find(e=>ids.has(e.id));
    if(!entry)return "";
    const selected=graph.nodes.find(n=>n.id===initial)?.name.trim();
    if(selected && labels.get(selected.toLowerCase())?.has(entry) && labels.get(selected.toLowerCase())!.size>1)return selected;
    return [...entry.names].find(n=>labels.get(n.toLowerCase())!.size>1)??[...entry.names][0];
  });
  const [exactOnly,restrict]=useState(Boolean(query));
  const [kind,filter]=useState("");
  const [page,turn]=useState(0);
  const needle=query.trim().toLowerCase();
  const matches=exactOnly?[...(labels.get(needle)??[])]:entries.filter(e=>!needle||[...e.names].some(n=>n.toLowerCase().includes(needle)));
  const hits=matches.filter(e=>!kind||e.types.has(kind as Kind));
  if(needle){
    const exact=(e:Entry)=>Number([...e.names].some(n=>n.toLowerCase()===needle));
    hits.sort((a,b)=>exact(b)-exact(a));
  }
  const sceneSessions=needle && findScenes ? paths.narrative?.sessions.filter(s=>
    Object.values(s.positions).some(p=>p.scene.toLowerCase().includes(needle))
  ).length : 0;
  const first=page*12;
  return <>
    <div className="buddy-paths-tools">
      <input type="search" aria-label="Search directory" placeholder="Find an entity" value={query}
        onChange={e=>{search(e.target.value);restrict(false);turn(0);}}/>
      <select aria-label="Directory type" value={kind} onChange={e=>{filter(e.target.value);turn(0);}}>
        <option value="">All types ({matches.length})</option>
        {Object.entries(kinds).map(([k,label])=><option key={k} value={k}>{label} ({matches.filter(e=>e.types.has(k as Kind)).length})</option>)}
      </select>
    </div>
    {exactOnly?<div className="buddy-paths-count">
      <span>{matches.length>1?"Same label · separate entries. Identity is unconfirmed.":"Exact label"}</span>
      <button onClick={()=>{search("");restrict(false);filter("");turn(0);}}>All names</button>
    </div>:<p className="buddy-paths-meta">Grouped by graph identity. Separate entries can share a name.</p>}
    <div className="buddy-paths-count">
      <span role="status">{hits.length?first+1:0}–{Math.min(first+12,hits.length)} of {hits.length} entries</span>
      <button disabled={!page} onClick={()=>turn(page-1)}>Previous</button>
      <button disabled={first+12>=hits.length} onClick={()=>turn(page+1)}>Next</button>
    </div>
    {Boolean(sceneSessions) && <button onClick={()=>findScenes?.(query.trim())}>
      Search scene labels · {sceneSessions} {sceneSessions===1?"session":"sessions"}
    </button>}
    <div className="buddy-paths-list world-directory" key={JSON.stringify([query,kind,page])}>
      {hits.slice(first,first+12).map(e=>{
        const sample=[...e.claims][0];
        const label=[...e.names].join(" / ");
        return <article key={e.id}>
          <small>{[...e.sources].join(" / ")} · {[...e.types].map(k=>kinds[k]).join(" · ")}</small>
          <strong>{label}</strong>
          <span>{[...e.roles].join(" · ")}</span>
          <p>{[sample.session&&"Session "+sample.session,sample.standing,sample.modality,sample.predicate,sample.uncertainty].filter(x=>x&&x!=="?").join(" · ")}</p>
          <p className="directory-example">{e.example}</p>
          <footer>
            <button onClick={()=>follow(e.id,false)}>Connections ({e.claims.size})</button>
            {e.scene && <button onClick={()=>follow(e.scene!,true)}>Sessions ({e.appearances.size})</button>}
            {[...e.names].filter(name=>name.toLowerCase()!==needle||!exactOnly).map(name=>{
              const count=labels.get(name.toLowerCase())!.size;
              return count>1 && <button key={name} onClick={()=>{
                search(name);restrict(true);filter("");turn(0);
              }}>Compare “{name}” ({count})</button>;
            })}
          </footer>
        </article>;
      })}
    </div>
  </>;
}
