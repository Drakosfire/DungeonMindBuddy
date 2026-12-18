import {useEffect,useState} from "react";
import {readCharacter,type Snapshot,type Catalog} from "./api";
import type {Reading} from "./Reading";

function rows({evidence,interpretation,view}:Reading){
  const spans=new Map(evidence.spans.map(s=>[s.id,s]));
  const entries=new Map(interpretation.entries.map(e=>[e.id,e]));
  const context=new Map<string,string[]>();
  const groups=new Map<string,string[]>(),links=new Map<string,string[]>();
  for(const g of view.groups)for(const id of g.entries){
    const names=groups.get(id)??[];
    names.push(g.label);
    groups.set(id,names);
  }
  function locate(id:string){
    const ref=entries.get(id)!.refs[0];
    const s=spans.get(typeof ref==="string"?ref:ref[0])!;
    return s.locator.field?`p. ${s.page} · ${s.locator.field} #${(s.locator.occurrence??0)+1}`:"";
  }
  function facts(items:Reading["interpretation"]["entries"][number]["facts"]){
    return items.map(f=>[f.key,typeof f.value==="object"?f.value?.expression:String(f.value??""),f.printed?"("+f.printed+")":f.state==="known"?"owner assertion":"",f.state==="known"?"":f.state].filter(Boolean).join(" ")).sort();
  }
  function passage(e:Reading["interpretation"]["entries"][number]){
    return e.refs.map(r=>typeof r==="string"?spans.get(r)!.text:
      Array.from(spans.get(r[0])!.text).slice(r[1],r[2]).join("")).join(" ").trim();
  }
  for(const l of interpretation.links){
    const items=links.get(l.from)??[];
    const target=entries.get(l.to)!;
    const detail=context.get(l.from)??[];
    if(l.kind!=="contains")detail.push([l.kind,target.label,locate(l.to),passage(target),...facts(target.facts)].join(" · "));
    context.set(l.from,detail);
    items.push([l.kind,target.label,locate(l.to),l.facts.length?passage(target):"", ...facts(l.facts)].filter(Boolean).join(" · "));
    links.set(l.from,items);
  }
  return interpretation.entries.flatMap(e=>{
    const text=passage(e);
    const place=locate(e.id);
    return [{name:e.label,place,text,context:(context.get(e.id)??[]).sort(),terms:[...facts(e.facts),...(links.get(e.id)??[]).sort()],
      group:(groups.get(e.id)??[]).sort(),key:JSON.stringify([e.label,place,[...e.roles].sort()])}];
  });
}
type Row=ReturnType<typeof rows>[number];
type Difference={kind:string;before?:Row;after?:Row};
function index(items:Row[]){
  const keys=new Map<string,Row[]>(),names=new Set<string>();
  for(const row of items){
    const bucket=keys.get(row.key)??[];
    bucket.push(row);
    keys.set(row.key,bucket);
    names.add(row.name);
  }
  return {keys,names};
}
export function compareReadings(before:Reading,after:Reading){
  const left=rows(before),right=rows(after),a=index(left),b=index(right);
  const changes:Difference[]=[],matched=new Set<Row>();
  for(const old of left){
    const candidates=b.keys.get(old.key);
    if(!old.place||a.keys.get(old.key)?.length!==1||candidates?.length!==1){
      if(old.text)changes.push({kind:b.names.has(old.name)?"Uncertain match":"Removed from reading",before:old});
      continue;
    }
    const next=candidates[0];
    matched.add(next);
    if(!old.text&&!next.text)continue;
    const kind=old.text!==next.text?"Source changed":
      JSON.stringify(old.terms)!==JSON.stringify(next.terms)?"Interpretation changed":
      JSON.stringify(old.context)!==JSON.stringify(next.context)?"Linked evidence changed":
      JSON.stringify(old.group)!==JSON.stringify(next.group)?"Grouping only":"";
    if(kind)changes.push({kind,before:old,after:next});
  }
  for(const next of right)if(next.text&&!matched.has(next))
    changes.push({kind:a.names.has(next.name)?"Uncertain match":"Added to reading",after:next});
  return changes;
}

function Detail({row,revision}:{row:Row;revision:number}){
  return <p><b>Revision {revision}</b> · {row.place} · {row.group.join(", ")}<br/>{row.text||"Blank"}
    {row.terms.map((term,i)=><span key={i}><br/>{term}</span>)}
    {row.context.map((line,i)=><span key={"source"+i}><br/>Linked source · {line}</span>)}</p>;
}

export function Progression({world,catalog,before,after}:{world:string;catalog:Catalog;before:Snapshot;after:Snapshot}){
  const [result,set]=useState<Difference[]|string>();
  const [attempt,retry]=useState(0);
  useEffect(()=>{
    const c=new AbortController();
    Promise.all([before,after].map(s=>readCharacter(world,catalog,s,false,c.signal)))
      .then(([a,b])=>{
        if(!c.signal.aborted)set(a&&b?compareReadings(a.reading,b.reading):
          "Accept readings for both revisions to compare entries.");
      }).catch(()=>{if(!c.signal.aborted)set("Couldn’t load both readings.");});
    return ()=>c.abort();
  },[world,catalog,before,after,attempt]);
  return <section style={{overflowWrap:"anywhere"}}><h3>Reading changes · {before.revision} → {after.revision}</h3>
    {Array.isArray(result)?<>
      <p>{result.length?"Compare printed text and reviewed links. A missing entry may reflect extraction or review.":"No entry changes found."}</p>
      {result.map(({kind,before:a,after:b},i)=><details key={i}>
        <summary><strong>{(a??b)!.name}</strong> · {kind}</summary>
        {a&&b&&a.context.length>0&&JSON.stringify(a.context)===JSON.stringify(b.context)&&
          <p>Linked source text unchanged</p>}
        {a&&<Detail row={a} revision={before.revision}/>}
        {b&&<Detail row={b} revision={after.revision}/>}
      </details>)}
    </>:<p role="status">{result??"Comparing saved readings…"}</p>}
    {result!==undefined&&<button onClick={()=>{set(undefined);retry(n=>n+1);}}>Refresh comparison</button>}
  </section>;
}
