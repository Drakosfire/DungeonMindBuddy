import {EarlierEvents} from "./EarlierEvents";
import {EventReader} from "./EventReader";
import {SceneTracks} from "./SceneTracks";
import {SceneEditor,useSceneEdits} from "./SceneEditor";
import type {Section} from "./storyEdits";
import {Fragment,useMemo,useState} from "react";
import type {Paths,Chapter,Segment} from "./graphPaths";
import "./Story.css";

interface Props {
  initialPlace?:string;
  scope?:string;
  changeFocus?(id:string|null):void;
  graph:{nodes:ReadonlyArray<{id:string;name:string}>}; paths:Paths; initial:string|null; inspect(id:string):void;
}
const campaignName=(id:string)=>id.replace(/^.*-c(\d+)$/i,"Campaign $1");
const count=(n:number,word:string)=>n+" "+word+(n===1?"":"s");
const unique=(values:string[])=>Array.from(new Set(values.filter(v=>v && v!=="?")));
const chapterKey=(s:Chapter)=>JSON.stringify([s.campaign,s.session,s.source]);

export function Story({graph,paths,initial,inspect,scope,changeFocus,initialPlace}:Props) {
  const data=paths.narrative!;
  const [query,setQuery]=useState("");
  const [person,focus]=useState<string|null>(()=> {
    if(!initial)return null;
    const ids=new Set(paths.groups.find(g=>g.includes(initial))??[initial]);
    return paths.claims.some(c=>c.kind!=="reference" && (initial===c.id || c.roles.some(([rid])=>ids.has(rid))))?initial:null;
  });
  const [place,locate]=useState(initialPlace??"");
  const [choice,choose]=useState("");
  const [sourceOrder,source]=useState(false);
  const [target,jump]=useState("");
  const {names,claims,sessions,where,root}=useMemo(()=>{
    const names=new Map(graph.nodes.map(n=>[n.id,n.name]));
    const claims=new Map(paths.claims.map(c=>[c.id,c]));
    const sessions=[...data.sessions].sort((a,b)=>b.campaign.localeCompare(a.campaign)||b.session-a.session);
    const where=new Map<string,Chapter>(),root=new Map<string,string>();
    for(const s of sessions) for(const id of Object.keys(s.positions))where.set(id,s);
    for(const group of paths.groups)for(const id of group)root.set(id,group[0]);
    return {names,claims,sessions,where,root};
  },[graph,paths,data]);
  const group=(id:string)=>root.get(id)??id;
  function related(id:string){
    return !person || id===person || claims.get(id)?.roles.some(([rid])=>group(rid)===group(person));
  }
  const needle=query.trim().toLowerCase(), location=place.trim().toLowerCase();
  const matches=(s:Chapter,id:string)=>{
    const c=claims.get(id)!;
    const label=s.positions[id].scene.toLowerCase();
    return related(id) && (!needle ||
      [names.get(id),label,c.predicate,...c.roles.map(([rid])=>names.get(rid))].join(" ").toLowerCase().includes(needle));
  };
  const inPlace=(s:Chapter,g:Segment)=>!location||g.members.some(id=>s.positions[id].scene.toLowerCase().includes(location));
  const visible=(s:Chapter,g:Segment)=>inPlace(s,g)&&g.members.some(id=>matches(s,id));
  const filtered=sessions.filter(s=>s.segments.some(g=>visible(s,g))||
    s.links.some(l=>matches(s,l.id)&&(!location||s.positions[l.id].scene.toLowerCase().includes(location))));
  const current=filtered.find(s=>chapterKey(s)===choice)??filtered[0];
  const campaigns=unique(filtered.map(s=>s.campaign));
  function clear(){
    setQuery("");locate("");focus(null);changeFocus?.(null);jump("");
  }
  function go(id:string){
    const dest=where.get(id);
    if(dest){clear();choose(chapterKey(dest));jump(id);}
  }
  const goTo=(s:Chapter)=>{choose(chapterKey(s));jump("");};
  const participants=(ids:string[])=>unique(ids.flatMap(id=>claims.get(id)!.roles.filter(([,r])=>r==="actor"||r==="target").map(([rid])=>names.get(rid)!)));
  function claim(id:string){
    const c=claims.get(id)!,p=where.get(id)!.positions[id];
    return <li key={id} className={target===id?"story-target":""}>
      <small>{unique([p.line===null?"":"Passage "+p.line,c.standing??"",c.modality??"",c.uncertainty??""]).join(" · ")}</small>
      <p>{names.get(id)}</p>
      {c.predicate && c.predicate!=="?" && <small>Predicate · {c.predicate}</small>}
      <div className="story-tools">
        {c.roles.map(([rid,role])=><button key={rid} onClick={()=>{clear();focus(rid);changeFocus?.(rid);}}>{role} · {names.get(rid)}</button>)}
        <button onClick={()=>inspect(id)}>Inspect claim ↗</button>
      </div>
    </li>;
  }
  function sequence(g:Segment){
    const groups: {action:boolean;ids:string[]}[]=[];
    for(const id of g.members){
      const action=g.actions.includes(id);
      const last=groups.at(-1);
      if(last && last.action===action)last.ids.push(id);
      else groups.push({action,ids:[id]});
    }
    return groups.map(({action,ids})=>action && ids.length>1 ?
      <details key={ids[0]} open={ids.includes(target)||undefined}><summary>Attacks and attempts · {ids.length}</summary><ol>{ids.map(claim)}</ol></details>
      : <ol key={ids[0]}>{ids.map(claim)}</ol>);
  }
  function adjacent(s:Chapter,g:Section){
    if(g.activity!=="combat")return null;
    return sessions.filter(t=>t.campaign===s.campaign&&Math.abs(t.session-s.session)===1).map(t=>{
      const [a,b]=t.session<s.session?[t,s]:[s,t];
      const last=a.segments.filter(x=>x.activity==="combat").at(-1);
      const first=b.segments.slice(0,3).find(x=>x.activity==="combat");
      if(!last||!first||(s===a?last:first).id!==g.id)return null;
      // Shared citations qualify the pair. Witness IDs carry no narrative ordering.
      const linked=b.links.some(l=>l.now.some(id=>first.members.includes(id))&&l.earlier.some(id=>last.members.includes(id)));
      if(!linked)return null;
      const dest=t===a?last.members.at(-1):first.members[0];
      if(!dest)return null;
      return <button key={chapterKey(t)} onClick={()=>go(dest)}>Possible continuation · Session {t.session} · {t===a?"last":"first"} event in group · shared evidence</button>;
    });
  }
  function developmentPreview(id:string,prefix:string){
    const claim=claims.get(id)!;
    const label=names.get(id);
    const title=label && label!=="?" ? label : "See recorded details";
    const included=new Set(title.toLowerCase().split(" · "));
    const fields=unique([claim.standing??"",claim.modality??"",claim.uncertainty??""])
      .filter(field=>!included.has(field.toLowerCase()));
    const roles=claim.roles.map(([rid,role])=>role+" · "+names.get(rid));
    if(claim.predicate && claim.predicate!=="?")roles.splice(claim.roles[0]?.[1]==="actor"?1:0,0,"predicate · "+claim.predicate);
    const details=[fields.join(" · "),roles.join(" / ")].filter(Boolean).join(" / ");
    return <span key={id} className="story-preview story-cue">
      {prefix && <strong>{prefix} · </strong>}{title}
      {details && <small>{details}</small>}
    </span>;
  }
  function previews(s:Chapter,members:string[],highlights:string[],pinned:string[],last?:string){
    const fixed=new Set(pinned);
    if(last)fixed.add(last);
    const available=members.filter(id=>!fixed.has(id) && (s.positions[id].development || highlights.includes(id)));
    // Retain the closing cue when there is no pinned outcome. Add earlier context in reading order.
    const closing=!fixed.size ? available.at(-1) : undefined;
    const extra=fixed.size<2 ? available[0] : undefined;
    const selected=new Map<string,string>();
    for(const id of members){
      if(fixed.has(id))selected.set(id,id===last?"Last in group":"");
      else if(id===closing || id===extra)selected.set(id,"Recap cue");
    }
    return selected;
  }
  function renderPreviews(selected:Map<string,string>){
    return Array.from(selected,([id,label])=>developmentPreview(id,label));
  }
  function segment(s:Chapter,g:Section){
    const labels=unique(g.members.map(id=>s.positions[id].scene));
    const actors=participants([...g.actions,...g.members]);
    const hot=g.highlights.filter(id=>!g.actions.includes(id));
    const decisions=g.highlights.filter(id=>["alternatives","decision","plan"].includes(claims.get(id)?.modality??""));
    const preview=g.activity==="confrontation" && g.actions.length ? g.actions.at(-1) : decisions.at(-1)??hot.at(-1)??g.highlights.at(-1);
    const warning=g.highlights.filter(id=>claims.get(id)?.modality==="warning").at(-1);
    const pinned=g.members.filter(id=>id===preview || (decisions.length>1?id===decisions[0]:id===warning));
    // Extraction order can end on an attempt or an unresolved cliffhanger.
    const last=g.activity==="combat" ? g.members.at(-1) : undefined;
    const shown=previews(s,g.members,g.highlights,pinned,last);
    // Rescues and other changes can occur outside individual attack cues.
    const more=g.members.filter(id=>{
      if(shown.has(id))return false;
      const cue=s.positions[id].development;
      return g.highlights.includes(id) || cue==="resolves" || cue==="revises" ||
        (g.actions.includes(id) && (cue==="unresolved" || cue==="wording"));
    });
    const links=s.links.filter(l=>l.now.some(id=>g.members.includes(id)));
    return <Fragment key={g.id}><details className="story-segment" open={g.members.includes(target)||undefined}>
      <summary>
        <span className="story-tag">{g.activity}</span> <b>{g.title||labels.slice(0,2).join(" / ")||"Unspecified scene"}</b>
        <small>{count(g.members.length,"event")}{g.actions.length>0 && " · "+count(g.actions.length,"attack cue")}{links.length>0 && " · "+count(links.length,"historical link")}</small>
        <span>{actors.slice(0,4).join(" · ")}{actors.length>4 && " +"+(actors.length-4)}</span>
        {renderPreviews(shown)}
      </summary>
      <small>Grouped by {g.reason} · {labels.join(" / ")}</small>
      {edits.enabled && <SceneEditor key={JSON.stringify([g.title,g.activity])} section={g}
        next={active||sourceOrder?undefined:sections[sections.indexOf(g)+1]} names={names} save={edits.save}/>}
      {adjacent(s,g)}
      {sequence(g)}
      {links.map(l=><button key={l.id} onClick={()=>go(l.id)}>History · {names.get(l.id)}</button>)}
    </details>
    {more.length>0 && <details className="story-developments">
      <summary>Inspect {count(more.length,"highlight")} · {unique(more.map(id=>claims.get(id)?.modality??"")).slice(0,3).join(" / ")}</summary>
      <ol>{more.map(id=><li key={id}>
        {developmentPreview(id,g.actions.includes(id)?"Action cue":s.positions[id].development==="resolves"?"Marked as resolving":s.positions[id].development==="revises"?"Marked as revising":"")}
        <div className="story-tools"><button onClick={()=>inspect(id)}>Inspect evidence ↗</button></div>
      </li>)}</ol>
    </details>}
    </Fragment>;
  }
  const edits=useSceneEdits(current,scope);
  const sections=edits.sections.filter(g=>visible(current,g))??[];
  if(sourceOrder && current) sections.sort((a,b)=>(current.positions[a.members[0]].line??Infinity)-(current.positions[b.members[0]].line??Infinity));
  const links=current?.links.filter(l=>(matches(current,l.id)&&(!location||current.positions[l.id].scene.toLowerCase().includes(location)))||l.now.some(id=>sections.some(g=>g.members.includes(id))))??[];
  const active=Boolean(person||location||needle);
  // A changed membership, filter or different ordering invalidates the wrapper only.
  const parents=new Map((current?.series??[]).map(parent=>[parent.children[0],parent]));
  function outline(s:Chapter){
    const result=[];
    for(let i=0;i<sections.length;i++){
      const head=sections[i];
      const parent=parents.get(head.id);
      if(active || sourceOrder || !parent || !parent.children.every((id,j)=>sections[i+j]?.id===id)){
        result.push(segment(s,head));
        continue;
      }
      const children=sections.slice(i,i+parent.children.length);
      i+=children.length-1;
      const members=children.flatMap(child=>child.members);
      const highlights=children.flatMap(child=>child.highlights);
      result.push(<details className="story-series" key={parent.id} open={members.includes(target)||undefined}>
        <summary>
          <span className="story-tag">Related passages</span> <b>{parent.label}</b>
          <small>{count(members.length,"event")} · {count(children.length,"group")}</small>
          <span>{unique(children.map(child=>child.activity)).join(" · ")}</span>
          {renderPreviews(previews(s,members,highlights,highlights.slice(-1)))}
        </summary>
        <small>Consecutive entries share a scene label. Each group keeps its own evidence.</small>
        {children.map(child=>segment(s,child))}
      </details>);
    }
    return result;
  }
  const displayed=current?outline(current):[];
  const developments=sections.flatMap(g=>g.members.filter(id=>
    current.positions[id].development || g.highlights.includes(id)).map(id=>({
      id, cue:current.positions[id].development??"highlight"
    })));
  const index=filtered.indexOf(current);
  return <>
    <div className="story-tools story-filters">
      <input type="search" aria-label="Find events and participants" placeholder="Name or event" value={query} onChange={e=>{setQuery(e.target.value);jump("");}}/>
      <input type="search" aria-label="Filter scene labels" placeholder="Place or scene" value={place} onChange={e=>{locate(e.target.value);jump("");}}/>
      {active && <button onClick={clear}>Clear{person?" · "+names.get(person):""}</button>}
    </div>
    <div className="story-tools story-paging">
      <select aria-label="Campaign" value={current?.campaign??""} onChange={e=>goTo(filtered.find(s=>s.campaign===e.target.value)!)}>
        {campaigns.map(c=><option key={c} value={c}>{campaignName(c)}</option>)}
      </select>
      <select aria-label="Session" value={current?chapterKey(current):""} onChange={e=>goTo(filtered.find(s=>chapterKey(s)===e.target.value)!)}>
        {filtered.filter(s=>s.campaign===current.campaign).map(s=><option key={chapterKey(s)} value={chapterKey(s)}>Session {s.session}</option>)}
      </select>
      <button disabled={!filtered[index+1]} onClick={()=>goTo(filtered[index+1])}>← Earlier</button>
      <button disabled={index<=0} onClick={()=>goTo(filtered[index-1])}>Later →</button>
      <button title="Switch between source passage order and extraction order" aria-pressed={sourceOrder} onClick={()=>source(!sourceOrder)}>{sourceOrder?"Source":"Extracted"}</button>
    </div>
    <div className="story-scroll" key={JSON.stringify([current&&chapterKey(current),person,query,place,target,sourceOrder])}>
      {data.unplaced>0 && <p>{data.unplaced} records could not be placed. See all connections.</p>}
      {!current ? <p>No matching recap. Clear filters or try another name.</p> : <>
        <p className="story-caption">{location?"Scene label matches with context":active?"Matching scenes with context":"Suggested scenes"} · {count(displayed.length,"group")} · {count(sections.reduce((sum,g)=>sum+g.members.length,0),"event")} · {count(links.length,"historical link")}</p>
        {edits.status}
        {target && <ul className="story-destination">{claim(target)}</ul>}
        {developments.length>0 && <details className="story-history" key={JSON.stringify([chapterKey(current),query,location,person])}>
          <summary>Developments · {count(developments.length,"cue")}</summary>
          <p>Reading cues include plans, reports and keyword matches. Check the evidence before treating them as outcomes.</p>
          {(["unresolved","resolves","revises","modality","wording","highlight"] as const).map(cue=>{
            const rows=developments.filter(d=>d.cue===cue);
            if(!rows.length)return null;
            const label={unresolved:"Marked unresolved",resolves:"Marked as resolving",revises:"Marked as revising",
              modality:"Intent, discovery or other modality",wording:"Possible outcomes by wording",highlight:"Other highlights"}[cue];
            return <details key={cue}>
              <summary>{label} · {rows.length}</summary>
              {rows.map(({id})=><div key={id}>
                <button onClick={()=>go(id)}>Open scene · {current.positions[id].scene}</button>
                <ol>{claim(id)}</ol>
              </div>)}
            </details>;
          })}
        </details>}
        <EventReader chapter={current} sections={sections} claims={claims} names={names} go={go} inspect={inspect}/>
        <SceneTracks chapter={current} sections={sections} claims={claims} names={names} go={go}/>
        {displayed}
        {links.length>0 && <details className="story-history" open={links.some(l=>l.id===target)||undefined}>
          <summary>Earlier evidence · {links.length} links</summary>
          <p>Shared passages show context. They do not establish causality or identity.</p>
          {links.map(l=><div key={l.id}><ol>{claim(l.id)}</ol>
            <EarlierEvents link={l} where={where} claims={claims} names={names} group={group} go={go}/>
          </div>)}
        </details>}
      </>}
    </div>
  </>;
}
