import {useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type ReactNode} from "react";
import {createPortal} from "react-dom";
import {LiveApiError} from "../api/liveTransport";
import type {Receipt} from "../api/documentReceipts";
import {readFindings, readMentions, type Finding, type FindingScope} from "../api/documentFindings";
import {useMarkdownCanvasSession} from "../markdownCanvas/MarkdownCanvasSession";
import {type Basis, type documentProgress} from "./documentProgress";
import {buildDocumentScrollPane} from "./buildDocumentNavigation";
import {RecapPassages} from "./RecapPassages";
import "./buildMemory.css";

type Progress = NonNullable<ReturnType<typeof documentProgress>>;
const phases: Record<string,string> = {
  queued: "Queued", reading: "Reading…", publishing: "Publishing…", reconciling: "Confirming status…",
  settled: "Processed", unknown: "Unconfirmed", interrupted: "Interrupted", failed: "Processing failed",
  superseded: "Superseded",
};
const disposition = {published:"Published", held:"Held", rejected:"Rejected", unknown:"Unconfirmed", provisional:"Provisional"};

export function progressTitle(progress:Progress, receipt:Receipt) {
  const held = receipt.counts?.held;
  if (progress.phase === "settled" && held) return `Processed · ${held} held`;
  return phases[progress.phase];
}

function Elapsed({progress}: {progress:Progress}) {
  const [now,setNow] = useState(Date.now);
  useEffect(()=>{
    if (progress.end !== null || !["queued","reading","publishing","reconciling"].includes(progress.phase)) return;
    const timer = window.setInterval(()=>setNow(Date.now()),1000);
    return ()=>window.clearInterval(timer);
  },[progress.end,progress.phase]);
  const ms = progress.elapsedMs(now);
  if (ms === null) return null;
  const seconds = Math.floor(ms/1000);
  return <time aria-label="Elapsed since scheduling" dateTime={`PT${seconds}S`}>
    {Math.floor(seconds/60)}:{String(seconds%60).padStart(2,"0")}</time>;
}

function useEvidence<T>(load:(signal:AbortSignal)=>Promise<T>, revoke:()=>void, verify?:()=>void) {
  const [state,setState] = useState<{load: typeof load; data?:T}>();
  useEffect(()=>{
    const request = new AbortController();
    const timer = window.setTimeout(()=>{
      request.abort();
      setState({load});
    },15000);
    load(request.signal).then(data=>{
      if (request.signal.aborted) return;
      setState({load,data});
      verify?.();
    },error=>{
      if (request.signal.aborted) return;
      if (error instanceof LiveApiError && [401,403,404,409].includes(error.status)) revoke();
      else setState({load});
    }).finally(()=>window.clearTimeout(timer));
    return ()=>{window.clearTimeout(timer);request.abort();};
  },[load,revoke,verify]);
  return state;
}

function EarlierMentions({scope, findingKey, revoke}: {scope:FindingScope;findingKey:string;revoke:()=>void}) {
  const load = useCallback((signal:AbortSignal)=>readMentions(scope,findingKey,signal),[scope,findingKey]);
  const result = useEvidence(load,revoke);
  if (result?.load !== load) return <p role="status">Looking for earlier mentions…</p>;
  if (!result.data) return <p role="status">Earlier sessions are unavailable.</p>;
  if (!result.data.length) return <p role="status">No earlier mentions found.</p>;
  return <ol data-testid="build-history-list" aria-label="Earlier mentions">
    {result.data.map((mention,i)=><li key={i}>
      <a target="_blank" rel="noopener noreferrer" href={mention.href}>Session {mention.session} ↗</a>
      <blockquote>{mention.quote}</blockquote>
    </li>)}
  </ol>;
}

function Findings({scope,source,root,settled,revoke,verify}: {
  scope:FindingScope; source:string; root:HTMLElement | null; settled:boolean; revoke:()=>void; verify:()=>void;
}) {
  // A new acquisition at settlement replaces the preview, retaining the GM's
  // choice only when its exact key is present in the final journal.
  const load = useCallback((signal:AbortSignal)=>readFindings(scope,source,signal),[scope,source,settled]);
  const result = useEvidence(load,revoke,verify);
  // The parent keys this component to the exact evidence identity. Keep the
  // same preview while the final read is pending, never a final disposition.
  const final = settled && result?.load === load;
  const [choice,setChoice] = useState<string>();
  const [jump,setJump] = useState(0);
  const [history,setHistory] = useState(false);
  const [heldOnly,setHeldOnly] = useState(false);
  const historyButton = useRef<HTMLButtonElement>(null);
  const findings = result?.data;
  const held = useMemo(()=>findings?.filter(f=>f.disposition==="held") ?? [],[findings]);
  const filtered = final && heldOnly && held.length > 0;
  const items = filtered ? held : findings;
  const selected = items?.find(f=>f.key===choice);
  function choose(f:Finding, earlier=false) {
    setChoice(f.key);
    setJump(n=>n+1);
    setHistory(earlier);
    if (earlier) requestAnimationFrame(()=>historyButton.current?.focus());
  }
  if (!result) return <p role="status">{settled ? "Opening results…" : "Opening passages…"}</p>;
  if (!items || !findings) return <p role="status">Passages couldn’t be verified. Reopen processing to try again.</p>;
  if (!items.length) return <p role="status">No findings for this recap.</p>;
  return <>
    {root && <RecapPassages root={root} source={source} findings={items} selected={selected?.key}
      jump={jump} onStar={f=>choose(f,true)}/>}
    <div className="build-memory-tabs">
      <strong>{final ? "Findings" : "Provisional findings"} · {items.length}</strong>
      {final && !!held.length && <button type="button" aria-pressed={filtered}
        onClick={()=>setHeldOnly(!filtered)}>{filtered ? "Show all" : "Held only"}</button>}
    </div>
    {!final && <p>{settled ? "Updating results…" : "These passages are still being checked."}</p>}
    {selected && <div className="build-memory-focus">
      <strong>{selected.label}</strong>
      {selected.quote ? <blockquote data-testid="build-finding-quote">{selected.quote}</blockquote>
        : <p>No verified passage available.</p>}
      <button ref={historyButton} type="button" data-testid="build-history-open" aria-expanded={history}
        onClick={()=>setHistory(!history)}>✦ Earlier mentions {history ? "▴" : "▾"}</button>
      {history && <EarlierMentions scope={scope} findingKey={selected.key} revoke={revoke}/>}
    </div>}
    <ul className="build-memory-findings">
      {items.map(f=><li key={f.key}>
        <button type="button" data-testid="build-finding" aria-pressed={selected?.key===f.key}
          data-disposition={final ? f.disposition : "provisional"}
          onClick={event=>{choose(f);event.currentTarget.closest(".build-memory")?.querySelector(".build-memory-tabs")?.scrollIntoView?.({block:"start"});}}>
          <span>{f.label}</span>
          <small>{final ? disposition[f.disposition] : "Provisional"}</small>
        </button>
      </li>)}
    </ul>
  </>;
}

export function BuildMemory({basis,progress,receipt,children,stale}: {
  basis:Basis; progress:Progress; receipt:Receipt; children:ReactNode; stale?:boolean;
}) {
  const {editor,snapshot} = useMarkdownCanvasSession();
  const root = editor && !editor.isDestroyed ? editor.view.dom : null;
  const host = root?.closest<HTMLElement>(".build-workspace-projection");
  const id = useId();
  const [open,setOpen] = useState(false);
  const [access,setAccess] = useState<"current"|"revoked"|"rechecking">("current");
  const revoke = useCallback(()=>setAccess("revoked"),[]);
  const verify = useCallback(()=>setAccess("current"),[]);
  const trigger = useRef<HTMLButtonElement>(null);
  const close = useRef<HTMLButtonElement>(null);
  const scroll = useRef(0);
  const title = access !== "current" ? "Check access" : stale ? "Reconnecting…" : progressTitle(progress,receipt);
  const {operation,evidence} = progress;
  const {worldId,documentId,digest,revision} = basis;
  const {run,source,session} = evidence ?? {};
  const scope = useMemo(()=>run && source && session ? {worldId,documentId,digest,revision,operation,run,source,session}
    : null,[worldId,documentId,digest,revision,operation,run,source,session]);
  function toggle() {
    const reader = buildDocumentScrollPane(root);
    if (!open) {
      if (access === "revoked") setAccess("rechecking");
      scroll.current = reader?.scrollTop ?? 0;
    }
    else trigger.current?.focus({preventScroll:true});
    setOpen(!open);
  }
  useLayoutEffect(()=>{
    if (open) close.current?.focus({preventScroll:true});
    else if (trigger.current===document.activeElement) {
      const reader = buildDocumentScrollPane(root);
      if (reader) reader.scrollTop = scroll.current;
    }
  },[open,root]);
  const active = access === "current" && !stale && ["queued","reading","publishing","reconciling"].includes(progress.phase);
  return <div className="build-receipt-menu build-memory-trigger" onKeyDown={e=>{
    if (open && e.key==="Escape") {e.stopPropagation(); toggle();}
  }}>
    <button ref={trigger} type="button" data-testid="build-receipt-button" className="surface-context-action"
      aria-expanded={open} aria-label={title} title={title} aria-controls={open ? id : undefined} onClick={toggle}>
      <span role="status">{title}</span>
      {active && <Elapsed progress={progress}/>}
    </button>
    {open && createPortal(<aside id={id} className="build-memory" aria-label="The World Remembers" data-testid="build-memory">
      <div className="build-memory-heading">
        <strong>The World Remembers</strong>
        {access === "current" && !stale && <Elapsed progress={progress}/>}
        <button ref={close} type="button" data-testid="build-memory-close" aria-label="Close processing" onClick={toggle}>×</button>
      </div>
      {access === "current" && children}
      {access === "revoked" && <p role="alert">Passages couldn’t be verified. Check the current page and access.</p>}
      {access !== "revoked" && !stale && scope && snapshot?.committed_markdown && snapshot.committed_content_sha256 === digest ?
        <Findings key={JSON.stringify(scope)} revoke={revoke} verify={verify} scope={scope} source={snapshot.committed_markdown} root={root} settled={progress.phase==="settled"}/>
        : active && <p role="status">Passages will appear here when they’re ready.</p>}
    </aside>,host ?? document.body)}
  </div>;
}
