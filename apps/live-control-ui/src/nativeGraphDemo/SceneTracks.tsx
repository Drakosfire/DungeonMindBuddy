import {useState} from "react";
import type {Chapter,Claim} from "./graphPaths";
import type {Section} from "./storyEdits";

interface Props {
  sections:Section[];
  chapter:Chapter;
  claims:Map<string,Claim>;
  names:Map<string,string>;
  go(id:string):void;
}

type Row=Map<string,string[]>;

// Only suggest alternation when the same labels recur in disjoint scenes.
// This is a comparison of spellings, never an identity or simultaneity edge.
export function alternating(rows:Row[]){
  for(let i=0;i+3<rows.length;i++){
    const [a,b,c,d]=rows.slice(i,i+4);
    const repeated=(x:Row,y:Row,z:Row,w:Row)=>[...x.keys()]
      .filter(k=>z.has(k)&&!y.has(k)&&!w.has(k))
      .sort((l,r)=>x.get(r)!.length+z.get(r)!.length-x.get(l)!.length-z.get(l)!.length)[0];
    const first=repeated(a,b,c,d),second=repeated(b,a,d,c);
    if(first&&second)return [first,second];
  }
}

export function SceneTracks({sections,chapter,claims,names,go}:Props){
  const [picked,pick]=useState<string[]>();
  const [open,toggle]=useState(false);
  const rows=sections.map(g=>{
    const row:Row=new Map();
    for(const id of g.members){
      for(const [rid,role] of claims.get(id)!.roles){
        const label=names.get(rid)?.trim();
        if(role!=="actor"||!label||label==="?")continue;
        if(!row.has(label))row.set(label,[]);
        const hits=row.get(label)!;
        if(hits.at(-1)!==id)hits.push(id);
      }
    }
    return row;
  });
  const labels=[...new Set(rows.flatMap(row=>[...row.keys()]))];
  if(labels.length<2||rows.length<2)return null;
  const suggested=alternating(rows);
  const pair=picked?.every(label=>labels.includes(label))?picked:suggested??labels.slice(0,2);
  return <details className="story-history" onToggle={e=>toggle(e.currentTarget.open)}>
    <summary>Compare actors{suggested&&!picked?" · alternating scenes":""}</summary>
    {open&&<>
      <p>Exact labels in scene order. Names may overlap. Timing may differ.</p>
      <div className="story-tracks">
        {pair.map((name,col)=><select key={col} aria-label={"Actor "+(col+1)} value={name}
          onChange={e=>pick(pair.map((v,i)=>i===col?e.target.value:v))}>
          {labels.map(label=><option key={label} disabled={pair[1-col]===label}>{label}</option>)}
        </select>)}
        {rows.map((row,i)=>{
          const section=sections[i];
          return pair.map((name,col)=>{
            const hits=row.get(name);
            if(!hits)return null;
            const first=hits[0],p=chapter.positions[first];
            const scene=section.title||p.scene||section.activity;
            return <div data-track={col} key={section.id+"-"+col} style={{gridColumn:col+1,gridRow:i+2}}>
              <strong>{name}</strong><small>{i+1} · {scene}</small>
              {hits.map(id=>{
                const c=claims.get(id)!;
                const context=Array.from(new Set([c.standing,c.modality,c.uncertainty])).filter(v=>v&&v!=="?");
                return <button key={id} onClick={()=>go(id)}>
                  <span>{c.predicate||"Open event"} · {chapter.positions[id].order||"event"}</span>
                  <small>{context.join(" · ")}</small>
                </button>;
              })}
            </div>;
          });
        })}
      </div>
    </>}
  </details>;
}
