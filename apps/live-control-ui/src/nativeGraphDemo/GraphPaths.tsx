import { handoffPhrase } from "./handoff";
import { WorldDirectory } from "./WorldDirectory";
import { Story } from "./Story";
import { useEffect, useMemo, useRef, useState } from "react";
import { NativeGraphDemoApiError, type NativeGraph, type NativeGraphDemoApi } from "./nativeGraphDemoApi";
import type { Paths } from "./graphPaths";
import "./GraphPaths.css";

const reviewedVerb = {later_title:"later known as", member_of:"member of"} as const;

interface Props {
  scope?:string;
  storyOpen?:boolean;
  directoryOpen?:boolean;
  closeStory?():void;
  graph: NativeGraph;
  read: NonNullable<NativeGraphDemoApi["readPaths"]>;
  initial: string | null;
  inspect(id: string): void;
}

export function GraphPaths({ graph, read, initial, inspect, directoryOpen, storyOpen, closeStory, scope }: Props) {
  const [open, setOpen] = useState(false);
  return <>
    <button type="button" className="native-demo-button native-demo-button--quiet" aria-haspopup="dialog"
      onClick={() => setOpen(true)}>Explore connections</button>
    {(open || storyOpen || directoryOpen) && <Connections directoryOpen={directoryOpen} scope={scope} storyOpen={storyOpen} graph={graph} read={read} initial={initial} inspect={inspect} dismiss={() => {setOpen(false);closeStory?.();}} />}
  </>;
}

function readFailure(error:unknown){
  if(error instanceof NativeGraphDemoApiError){
    if(error.status===401||error.status===403)return "access";
    if(error.code==="invalid_managed_world_response")return "refresh";
    if([502,503,504].includes(error.status))return "interrupted";
  }
  return error instanceof TypeError?"interrupted":"refresh";
}

function Connections({ graph, read, initial, inspect, dismiss, directoryOpen, storyOpen, scope }: Props & {dismiss(): void}) {
  const [story, setStory]=useState(Boolean(storyOpen));
  const [directory,showDirectory]=useState(Boolean(directoryOpen));
  const [focus,select]=useState(initial);
  const [sceneLabel,setSceneLabel]=useState("");
  function follow(id:string|null,timeline:boolean,label=""){
    setSceneLabel(label);
    select(id);
    showDirectory(false);
    setStory(timeline);
  }
  const dialog = useRef<HTMLDialogElement>(null);
  const [attempt,retry]=useState(0);
  const [reply, setReply] = useState<{graph: NativeGraph; paths: Paths | null; failure?:string}>();
  useEffect(() => {
    const element = dialog.current!;
    if (!element.open) element.showModal();
    const controller = new AbortController();
    const finish = (paths: Paths | null, failure?:string) => {
      if (!controller.signal.aborted) setReply({graph, paths, failure});
    };
    void read(graph, controller.signal).then(finish, error => finish(null,readFailure(error)));
    return () => controller.abort();
  }, [graph, read, attempt]);
  return <dialog ref={dialog} className="buddy-paths" aria-label="World connections" onClose={dismiss}>
    <header><h2>{directory?"World directory":story?"Chronology":"World connections"}</h2>
      {reply?.paths && !directory && <button onClick={()=>showDirectory(true)}>Directory</button>}
      {(directory||story) && <button onClick={()=>follow(focus,false)}>Connections</button>}
      {reply?.paths?.narrative && (directory||!story) && <button onClick={()=>follow(focus,true)}>Chronology</button>}
      <button type="button" aria-label="Close" title="Close" onClick={() => dialog.current?.close()}>×</button></header>
    {reply?.graph !== graph ? <p role="status">Loading connections…</p> :
      !reply.paths ? <div role="alert">
        {reply.failure==="interrupted" ? <>
          <p>The connection request did not finish. Try loading this view again.</p>
          <button onClick={()=>{setReply(undefined);retry(n=>n+1);}}>Retry connections</button>
        </> : reply.failure==="access" ?
          <p>Connections unavailable. Check your sign-in and access to this world.</p> :
          <p>Connections unavailable. Close this view and refresh the graph.</p>}
      </div> :
      directory ? <WorldDirectory findScenes={label=>follow(null,true,label)} initial={focus} graph={graph} paths={reply.paths} follow={follow}/> :
      story && reply.paths.narrative ? <Story initialPlace={sceneLabel} changeFocus={select} scope={scope} graph={graph} paths={reply.paths} initial={focus} inspect={id => {dismiss(); inspect(id);}} /> :
      <Browser select={select} graph={graph} paths={reply.paths} initial={focus} inspect={id => {dismiss(); inspect(id);}} />}
  </dialog>;
}

function Browser({graph, paths, initial:focus, inspect, select}: Pick<Props,"graph"|"initial"|"inspect"> & {paths: Paths; select(id:string|null):void}) {
  const [query, search] = useState("");
  const [session, setSession] = useState("");
  const [kind, filter] = useState("");
  const [limit, show] = useState(30);
  const {names, root, cards, matches} = useMemo(() => {
    const names = new Map(graph.nodes.map(n => [n.id,n.name]));
    const root = new Map<string,string>();
    for (const group of paths.groups) for (const id of group) root.set(id,group[0]);
    const owner = new Map<string, Paths["claims"][number]>();
    for (const c of paths.claims) for (const [id] of c.roles) owner.set(id,c);
    const matches = new Map<string, Map<string, {names:Set<string>; detail:string}>>();
    for (const [id,prior] of paths.related) {
      const source = owner.get(id), witness = owner.get(prior);
      if (!source || !witness || source===witness || names.get(id)!==names.get(prior)) continue;
      const links = matches.get(source.id) ?? new Map<string, {names:Set<string>; detail:string}>();
      const label = witness.session ? "Session "+witness.session : "Worldbuilding";
      const match = links.get(witness.id) ?? {names:new Set<string>(),detail:label+" · "+names.get(witness.id)};
      match.names.add(names.get(id)!);
      links.set(witness.id,match);
      matches.set(source.id,links);
    }
    const cards = paths.claims.map(c => ({
      c, key: [names.get(c.id), c.category, c.predicate,
        ...c.roles.map(([id])=>names.get(id)),
        ...(c.reviewed ?? []).map(([a,p,b])=>[a,reviewedVerb[p],b].join(" ")),
        ...(c.semantic?.edges ?? []).map(([a,p,b])=>[names.get(a),p,names.get(b)].join(" ")),
        ...(c.kind==="event" ? c.roles.filter(([,role])=>role==="target").map(([id])=>[c.predicate,names.get(id)].join(" ")) : [])].join(" ").toLowerCase(),
      people: new Set(c.roles.map(([id])=>root.get(id) ?? id)),
    })).sort((a,b)=>(b.c.session ?? 0)-(a.c.session ?? 0));
    return {names,root,cards,matches};
  },[graph,paths]);
  const sessions = useMemo(() => Array.from(new Set(cards.flatMap(({c}) =>
    c.session == null ? [] : [c.session]))).sort((a,b)=>b-a), [cards]);
  const needle = query.trim().toLowerCase();
  const current = focus && cards.some(({c,people})=>c.id===focus || people.has(root.get(focus) ?? focus)) ? focus : null;
  function matchesKind(c: Paths["claims"][number]) {
    switch (kind) {
      case "": return true;
      case "character": case "location": case "collective": case "creature":
        return c.subject_facet?.[1]===kind ||
          c.reviewed_facets?.some(([,type])=>type===(kind==="location" ? "place" : kind));
      case "organizations": return c.subject_facet?.[1]==="organization" || c.subject_facet?.[1]==="faction";
      case "items": return Boolean(handoffPhrase(c)) || c.subject_facet?.[1]==="item" || Boolean(c.semantic?.facets.length);
      case "item": return Boolean(c.semantic?.facets.length);
      case "directed": return Boolean(c.semantic?.edges.length);
      case "shared": return matches.has(c.id);
      case "reviewed": return Boolean(c.reviewed?.length);
      default: return c.kind===kind;
    }
  }
  const hits = cards.filter(({c,key,people})=> (!session || String(c.session)===session) && matchesKind(c) && key.includes(needle)
    && (!current || c.id===current || people.has(root.get(current) ?? current)));
  function follow(id: string | null) { select(id); show(30); search(""); filter(""); setSession(""); }
  return <>
    <div className="buddy-paths-tools">
      <input type="search" placeholder="Find a name, place or action" aria-label="Find connections" value={query}
        onChange={e=>{search(e.target.value); show(30);}}/>
      <select aria-label="Connection type" value={kind} onChange={e=>{filter(e.target.value);show(30);}}>
        <option value="">All connections</option><option value="event">Events</option>
        <option value="character">Characters</option><option value="location">Locations</option>
        <option value="collective">Groups</option><option value="creature">Creatures</option>
        <option value="organizations">Organizations and factions</option><option value="items">Items</option>
        <option value="reference">Worldbuilding</option><option value="link">Historical links</option>
        <option value="shared">Shared passages</option>
        <option value="reviewed">Reviewed links</option>
        <option value="directed">Derived relationships</option><option value="item">Crafted items</option>
      </select>
      {sessions.length>0 && <select aria-label="Session number across campaigns" value={session}
        onChange={e=>{setSession(e.target.value);show(30);}}>
        <option value="">All sessions</option>
        {sessions.map(n=><option key={n} value={n}>Session {n}</option>)}
      </select>}
    </div>
    <div className="buddy-paths-count" role="status">
      {current && <button onClick={()=>follow(null)}>Clear focus · {names.get(current)}</button>}
      {hits.length} of {cards.length} statements
      {["character","location","organizations","items","collective","creature"].includes(kind) &&
        <span>Coverage is partial. This filter uses source categories, reviewed roles and wording in crafting and handoff events.</span>}
      {paths.partial_facets && <span>Some source classifications could not be checked.</span>}
    </div>
    <div className="buddy-paths-list" key={JSON.stringify([current,query,kind,session])}>
      {hits.slice(0,limit).map(({c})=>{
        const reviewedType = (id:string) => {
          const type = c.reviewed_facets?.find(([rid])=>rid===id)?.[1];
          return type && <small> · Reviewed {type==="collective" ? "group" : type}</small>;
        };
        const role = (field: string) => c.roles.filter(([,r])=>r===field).map(([id])=>
          <button key={id} onClick={()=>follow(id)} title="Follow this participant">{names.get(id)}{reviewedType(id)}
            {c.subject_facet?.[0]===id && <small> · Source category · {c.category}</small>}
          </button>);
        const reporter=role("reporter");
        const edges = c.semantic?.edges ?? [];
        const others = c.roles.filter(([id, field])=>field==="about"
          && !edges.some(([a,,b])=>a===id || b===id));
        const participant = (id: string) => <button type="button" onClick={()=>follow(id)}>
          {names.get(id)}{reviewedType(id)}{c.semantic?.facets.some(([rid])=>rid===id) && <small> Item</small>}
        </button>;
        return <article key={c.id}>
          {handoffPhrase(c) && <div>Handoff wording · <strong>{handoffPhrase(c)}</strong> · Current ownership unspecified</div>}
          <div className="buddy-paths-meta">{[c.session && "Session "+c.session, c.kind==="reference" ? c.category : c.kind==="link" ? "Historical link" : "Event",c.standing,c.modality,c.uncertainty].filter(v=>v && v!=="?").join(" · ")}</div>
          {edges.length ? <div className="buddy-paths-reading">
            <div className="buddy-paths-meta">Derived from this statement</div>
            {edges.map(([a,p,b])=><div key={JSON.stringify([a,p,b])} className="buddy-paths-flow">
              {participant(a)}<strong>{p} →</strong>{participant(b)}
            </div>)}
            {others.length>0 && <div className="buddy-paths-flow">Also mentioned
              {others.map(([id])=><span key={id}>{participant(id)}</span>)}
            </div>}
          </div> : <div className="buddy-paths-flow">
            {c.kind==="reference" ? role("about") : c.kind==="link" ? <>
              {role("actor").length>0 && <span>Actor {role("actor")}</span>}
              {role("target").length>0 && <span>Target {role("target")}</span>}
            </> : <>{role("actor")}<strong>{c.predicate}</strong>{role("target")}</>}
          </div>}
          <p>{names.get(c.id)}</p>
          {matches.has(c.id) && <div className="buddy-paths-reading">
            <div className="buddy-paths-meta">Automatic match · Same name and passage. Identity unconfirmed.</div>
            {Array.from(matches.get(c.id)!, ([id,match])=><div className="buddy-paths-flow" key={id}>
              <button onClick={()=>follow(id)}>View related claim · {Array.from(match.names).sort().join(", ")} · {match.detail}</button>
            </div>)}
          </div>}
          {Boolean(c.reviewed?.length) && <div className="buddy-paths-reading">
            <div className="buddy-paths-meta">Reviewed in this account</div>
            {c.reviewed?.map(([a,p,b])=><div className="buddy-paths-flow" key={JSON.stringify([a,p,b])}>
              <span>{a}</span><strong>{reviewedVerb[p]} →</strong><span>{b}</span>
            </div>)}
          </div>}
          {c.kind==="link" && c.predicate && <div className="buddy-paths-meta">Extracted phrase “{c.predicate}”</div>}
          <footer>{reporter.length>0 && <>Reported by {reporter}</>}<button onClick={()=>inspect(c.id)}>Inspect claim ↗</button></footer>
        </article>;
      })}
      {hits.length===0 && <p>No matching connections.</p>}
      {hits.length>limit && <button onClick={()=>show(limit+30)}>Show more</button>}
    </div>
  </>;
}
