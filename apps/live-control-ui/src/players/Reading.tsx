import {useMemo,useState} from "react";
import "./reading.css";

type Ref=string|[string,number,number];
type Span={id:string;text:string;page:number;locator:{field?:string;occurrence?:number}};
type Fact={key:string;printed:string;state:string;value?:string|number|{expression:string}|null};
export type Entry={id:string;label:string;refs:Ref[];facts:Fact[];roles:string[]};
export type Link={id:string;from:string;to:string;kind:string;facts:Fact[]};
type Group={id:string;label:string;entries:string[];layout:string};
export type Reading={
  evidence:{source:{managed_world:string;native_world:string;pc:string;revision:number|null;sha256:string};spans:Span[]};
  interpretation:{version:string;review:string;entries:Entry[];links:Link[];
    unresolved:{reason:string;refs:Ref[];candidates:string[]}[]};
  view:{groups:Group[]};
};
export type Decision={changes:{change:{kind:string;target:string};assertion?:string|null}[]};
export type Preview={decisions?:Decision[];reading:Reading;exceptions:{page:number|null;reason:string;text:string}[]};

// Display projections may cite a typed record instead of a PDF location.
export type ReferenceView={
  evidence:{spans:(Span|{id:string;text:string;citation:string})[]};
  interpretation:Pick<Reading["interpretation"],"entries"|"links"|"unresolved">;
  view:Reading["view"];
};
function indexReading({evidence,interpretation,view}:ReferenceView){
  const spans=new Map(evidence.spans.map(s=>[s.id,s]));
  const entries=new Map(interpretation.entries.map(e=>[e.id,e]));
  // PDF offsets count Unicode code points. JS substring counts UTF-16 units.
  function source(ref:Ref){
    const span=spans.get(typeof ref==="string"?ref:ref[0])!;
    return {span,text:typeof ref==="string"?span.text:Array.from(span.text).slice(ref[1],ref[2]).join("")};
  }
  const related=new Map<string,Link[]>();
  for(const link of interpretation.links){
    for(const id of new Set([link.from,link.to])){
      const links=related.get(id)??[];
      links.push(link);
      related.set(id,links);
    }
  }
  // Keep each printed occurrence. Only a reviewed identity link joins descriptions.
  function occurrences(id:string){
    const ids=new Set([id]);
    for(const key of ids)for(const link of related.get(key)??[]){
      if(link.kind==="alternate-description")ids.add(link.from===key?link.to:link.from);
    }
    return [...ids].map(key=>entries.get(key)!);
  }
  const primary:Group[]=[], secondary:Group[]=[];
  for(const group of view.groups){
    const prominent=group.layout==="list"||group.entries.some(id=>{
      const item=entries.get(id)!;
      return related.has(id)||item.roles.some(r=>!["statistic","passage"].includes(r))||
        item.facts.some(f=>f.key==="printed_usage")||
        (item.roles.includes("passage")&&(item.label!==group.label||group.entries.length>1||
          item.refs.some(ref=>source(ref).text.includes("\n"))));
    });
    (prominent?primary:secondary).push(group);
  }
  return {entries,source,related,occurrences,primary,secondary};
}

function LazyDetails({title,children}:{title:string;children:()=>React.ReactNode}){
  const [open,setOpen]=useState(false);
  return <details onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary>{title}</summary>{open&&children()}
  </details>;
}

export function ReadingView({reading,exceptions,decisions,inlineNotes=true,foldGroups=false}:Omit<Preview,"reading">&{reading:ReferenceView|Reading;inlineNotes?:boolean;foldGroups?:boolean}){
  const {entries,source,related,occurrences,primary,secondary}=useMemo(()=>indexReading(reading),[reading]);
  const {unresolved}=reading.interpretation;
  function citation(ref:Ref){
    const {span}=source(ref);
    return "citation" in span?span.citation:"page "+span.page;
  }
  function sources(refs:Ref[]){
    return refs.map((ref,i)=>{
      const {span,text}=source(ref);
      return <div key={i}><small>{"citation" in span?span.citation:<>Page {span.page}{span.locator.field&&" · "+span.locator.field}
        {!!span.locator.occurrence&&" · #"+(span.locator.occurrence+1)}</>}</small>
        <div className="reading-quote">{text||"Blank"}</div></div>;
    });
  }
  const assertions=useMemo(()=>{
    const latest=new Map<string,string>();
    for(const decision of decisions??[])for(const {change,assertion} of decision.changes){
      if(change.kind==="label")continue;
      latest.delete(change.target);
      if(change.kind==="relation"&&assertion)latest.set(change.target,assertion);
    }
    return latest;
  },[decisions]);
  function facts(link:Link){
    const quotes=new Set(link.facts.map(f=>f.printed).filter(Boolean));
    return <>
      {assertions.has(link.id)&&<small>Owner supplied · {assertions.get(link.id)}</small>}
      {link.facts.map((f,i)=><div key={i}>{f.key} · {
        f.value!=null?(typeof f.value==="object"?f.value.expression:f.value):f.printed||f.state
      }</div>)}
      {[...quotes].map(q=><div className="reading-quote" key={q}>{q}</div>)}
    </>;
  }
  function linked(id:string){
    return related.get(id)?.some(l=>l.kind!=="contains");
  }
  function connection(link:Link){
    return entries.get(link.from)!.label+" "+link.kind+" "+entries.get(link.to)!.label;
  }
  function warnings(parts:Entry[]){
    if(!inlineNotes)return null;
    return unresolved.filter(u=>u.candidates.some(id=>parts.some(e=>e.id===id))).map((u,i)=>
      <small key={i}>{u.reason}</small>);
  }
  function evidence(parts:Entry[]){
    return <>
      {parts.map(e=><div key={e.id}>{sources(e.refs)}</div>)}
      {warnings(parts)}
    </>;
  }
  function linkedDetail(item:Entry,via:Link){
    // Walk a single additional hop. Self-recovery and cycles are legal.
    const parts=occurrences(item.id);
    const ids=new Set(parts.map(e=>e.id));
    const inbound=new Set(parts.flatMap(e=>related.get(e.id)??[]).filter(l=>
      l.id!==via.id&&ids.has(l.to)&&["spends","restores"].includes(l.kind)));
    return <>
      {facts(via)}
      {evidence(parts)}
      {[...inbound].map(l=><LazyDetails key={l.id} title={connection(l)}>
        {()=> <>{facts(l)}{!ids.has(l.from)&&evidence(occurrences(l.from))}</>}
      </LazyDetails>)}
    </>;
  }
  function detail(item:Entry){
    const all=occurrences(item.id);
    const links=new Set(all.flatMap(e=>related.get(e.id)??[]));
    return <>
      {[...links].filter(l=>l.kind==="alternate-description"&&assertions.has(l.id)).map(l=>
        <small key={l.id}>Owner supplied · {assertions.get(l.id)}</small>)}
      {all.map(e=>{
        const text=e.refs.map(r=>source(r).text).join("\n").trim();
        const first=text.split(/[\r\n]/)[0];
        const title=first.replace(/^\*\s+/,"").split("•")[0].trim();
        const body=title===e.label?text.slice(first.length).trim():
          text.startsWith(e.label+" - ")?text.slice(e.label.length+3):text;
        return <div key={e.id}>
          {body&&<p>{body}</p>}
          <LazyDetails title={"Source · "+citation(e.refs[0])}>{()=>sources(e.refs)}</LazyDetails>
        </div>;
      })}
      {[...links].filter(l=>!["alternate-description","contains"].includes(l.kind)).map(l=>{
        const target=entries.get(all.some(e=>e.id===l.from)?l.to:l.from)!;
        return <LazyDetails key={l.id} title={connection(l)}>
          {()=>linkedDetail(target,l)}
        </LazyDetails>;
      })}
      {warnings(all)}
    </>;
  }
  function fieldName(item:Entry){
    const ref=item.refs[0];
    if(!ref)return;
    const {span}=source(ref);
    if("locator" in span&&span.locator.field===item.label)
      return item.label.replace(/([a-z0-9])([A-Z])/g,"$1 $2");
  }
  function row(item:Entry,label=fieldName(item)??item.label){
    const usage=item.facts.find(f=>f.key==="printed_usage");
    const trait=item.roles.includes("trait");
    const first=trait?source(item.refs[0]).text.split(/[\r\n]/)[0]:"";
    const citation=first.includes("•")?first.slice(first.indexOf("•")+1).trim():"";
    const heading=<><b>{label}</b>{usage&&" · "+usage.printed}{citation&&<small> · {citation}</small>}</>;
    if(usage)return <div key={item.id} className="reading-pool">{heading}{detail(item)}</div>;
    return <details key={item.id}><summary>{heading}</summary>{detail(item)}</details>;
  }
  function group(g:Group){
    const items=g.entries.map(id=>entries.get(id)!);
    if(g.layout==="list"){
      const parent=related.get(items[0]?.id)?.find(l=>l.kind==="contains"&&l.to===items[0].id);
      const label=parent?entries.get(parent.from)!.label:g.label;
      const linkedParent=parent&&linked(parent.from);
      const list=<ul>{items.map(item=><li key={item.id}>{linked(item.id)?row(item):item.label}</li>)}</ul>;
      const sourceLink=parent&&<LazyDetails title="List source">{()=>sources(entries.get(parent.from)!.refs)}</LazyDetails>;
      return <section key={g.id}>
        {foldGroups?<details open><summary><b>{label}</b></summary>
          {linkedParent&&row(entries.get(parent.from)!,"Details")}
          {list}{sourceLink}
        </details>:<>
          {linkedParent?row(entries.get(parent.from)!):<b>{label}</b>}
          {list}{sourceLink}
        </>}
      </section>;
    }
    // A single PDF widget can supply several independently headed passages.
    // Prefer each passage heading over repeating the widget identifier.
    const only=items.length===1?items[0]:undefined;
    const field=only&&fieldName(only);
    if(only&&field&&g.label.trim()&&g.label!==only.label&&only.roles.includes("passage")){
      const heading=/^[A-Z]{5,}$/.test(g.label)?g.label[0]+g.label.slice(1).toLowerCase():g.label;
      return <section key={g.id}>{row(only,heading)}</section>;
    }
    const rows=items.map(item=>row(item));
    return <section key={g.id}>
      {items.some(item=>item.label===g.label)?rows:foldGroups?
        <details open><summary><b>{g.label}</b></summary>{rows}</details>:
        <><h3>{g.label}</h3>{rows}</>}
    </section>;
  }
  const issues=exceptions.length+unresolved.length;
  return <div className="character-reading">
    {primary.map(group)}
    {!!secondary.length&&<LazyDetails title={"Other fields · "+secondary.length}>{()=>secondary.map(group)}</LazyDetails>}
    {!!issues&&<LazyDetails title={(inlineNotes?"Review source wording":"Source notes")+" · "+issues}>{()=> <>
      {exceptions.map((e,i)=><p key={i}>{e.page&&"Page "+e.page+" · "}{e.reason} {e.text}</p>)}
      {unresolved.map((u,i)=><div key={i}><b>{u.reason}</b>{sources(u.refs)}</div>)}
    </>}</LazyDetails>}
    {!issues&&!primary.length&&!secondary.length&&<p>No readable entries. Check the original sheet.</p>}
  </div>;
}
