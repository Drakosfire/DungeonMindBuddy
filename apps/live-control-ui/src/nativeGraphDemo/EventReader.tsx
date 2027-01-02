import {useRef,useState} from "react";
import type {Chapter,Claim} from "./graphPaths";
import type {Section} from "./storyEdits";

const size=12;

interface Props {
  chapter:Chapter;
  sections:Section[];
  claims:ReadonlyMap<string,Claim>;
  names:ReadonlyMap<string,string>;
  go(id:string):void;
  inspect(id:string):void;
}

export function EventReader({chapter,sections,claims,names,go,inspect}:Props){
  const [open,setOpen]=useState(false);
  const [page,setPage]=useState(0);
  const top=useRef<HTMLElement>(null);
  function turn(next:number){
    setPage(next);
    top.current?.scrollIntoView?.({block:"start"});
  }
  const rows=sections.flatMap(section=>section.members.map(id=>({section,id})));
  if(!rows.length)return null;
  const start=Math.min(page,Math.floor((rows.length-1)/size))*size;
  const visible=rows.slice(start,start+size);
  return <details className="story-reader" onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary ref={top}>Read events · {rows.length}</summary>
    {open && <>
      <div className="story-tools reader-pages">
        <button disabled={!start} onClick={()=>turn(start/size-1)}>Previous events</button>
        <small aria-live="polite">{start+1}–{start+visible.length} of {rows.length}</small>
        <button disabled={start+size>=rows.length} onClick={()=>turn(start/size+1)}>Next events</button>
      </div>
      <ol start={start+1}>{visible.map(({section,id},i)=>{
        const c=claims.get(id)!;
        const pos=chapter.positions[id];
        const scene=section.title||pos.scene;
        const prev=visible[i-1];
        const heading=!prev||prev.section!==section||(!section.title&&chapter.positions[prev.id].scene!==scene);
        const qualifiers=[c.standing,c.modality,c.uncertainty].filter(x=>x&&x!=="?");
        return <li key={id}>
          {heading && <strong>{scene} · {section.activity}</strong>}
          <small>{[start+i+1,...qualifiers].join(" · ")}</small>
          <p>{names.get(id)}</p>
          <small>{[c.predicate&&c.predicate!=="?"?c.predicate:null,
            ...c.roles.map(([rid,role])=>names.get(rid)?role+" · "+names.get(rid):null)
          ].filter(Boolean).join(" / ")}</small>
          <div className="story-tools">
            <button onClick={()=>go(id)}>Show in scene</button>
            <button onClick={()=>inspect(id)}>Inspect evidence ↗</button>
          </div>
        </li>;
      })}</ol>
    </>}
  </details>;
}
