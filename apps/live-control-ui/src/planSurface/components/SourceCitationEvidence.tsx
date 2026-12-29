import {createContext,useContext,useEffect,useId,useLayoutEffect,useRef,useState,useSyncExternalStore} from 'react';
import {getReadWaveVersion,subscribeReadWave} from '../../api/inFlightReads';
import {SourceCitation} from './SourceCitation';
import {WorldPlanAgentAnswer} from './WorldPlanAgentAnswer';

export type PlanCitationTarget = {
  identity: string;
  label: string;
  attach: (refId: string, label: string) => boolean;
};
export const PlanCitationTargetContext = createContext<PlanCitationTarget | null>(null);

import {citationHref, type PagePin} from '../../api/citedPage';
import {navigatePrimaryAppHref} from '../../chrome/appNavigation';

export type CitationChoice={sessionSource?:string;pagePin?:PagePin;key:string;number:number;retainText?:boolean;buttonText?:string;titleSuffix?:string;savedReferenceMarkdown?:string;segmentIndex?:number;resolveTitle?:boolean;title:string;label:string;kind:'passage'|'section'|'document';load:()=>Promise<string|{content:string;title:string;related?:number[];sessionContext?:{before:string;after:string};mapRegionHref?:string;pagePin?:PagePin}|{pngBase64:string;title:string}>};
type Props={preserveReply?:boolean;clearOnHide?:boolean;evidenceScope?:string;warmFirst?:boolean;identity:string;statements:{text?:string;choices:CitationChoice[]}[];answer?:string;displaySegments?:readonly string[];allowedInternalLinks?:readonly string[];inlineProse?:boolean;prefetchTitles?:boolean;inspectOnMount?:boolean;onClose?:()=>void};
/** One disclosure owner; transport adapters must verify the exact cited bytes. */
export function SourceCitationEvidence(props:Props) {
  const wave=useSyncExternalStore(subscribeReadWave,getReadWaveVersion,getReadWaveVersion);
  // An unrelated write invalidates retained bytes, but must not trigger
  // another speculative request on every autosave.
  const warmed=useRef<string | undefined>(undefined);
  return <CitationEvidenceInner warmed={warmed} key={JSON.stringify([props.identity,props.evidenceScope,wave])} {...props} wave={wave}/>;
}
function CitationEvidenceInner({preserveReply,identity,warmed,clearOnHide,evidenceScope,warmFirst,statements,answer,displaySegments,allowedInternalLinks=[],inlineProse=false,prefetchTitles=false,inspectOnMount=false,onClose,wave}:Props & {wave:number;warmed:{current:string | undefined}}) {
  const panel=useId(),epoch=useRef(0);
  const [opened,setOpened]=useState<{choice:CitationChoice;status:'loading'|'ready'|'unavailable';content?:string;related?:number[];sessionContext?:{before:string;after:string};title?:string;pngBase64?:string;mapRegionHref?:string;pagePin?:PagePin}|null>(null);
  const [copyStatus,setCopyStatus]=useState<string|null>(null);
  const [attachStatus, setAttachStatus] = useState<{target: string; message: string} | null>(null);
  const planTarget = useContext(PlanCitationTargetContext);
  const savedReferenceId = opened?.status === "ready"
    ? /#dmb-ref:citation:([a-z0-9_-]+)\)$/.exec(opened.choice.savedReferenceMarkdown ?? "")?.[1] : undefined;
  const reads=useRef(new Map<string,Promise<Awaited<ReturnType<CitationChoice['load']>>>>());
  const expiry=useRef(new Set<number>());
  const [titles,setTitles]=useState<Record<string,string>>({});
  // Identity, account, conversation and read wave key this component. Only
  // verified, pinned text stays in memory, never PDFs or mutable page reads.
  useLayoutEffect(()=>{
    const clear=()=>{
      epoch.current++;
      reads.current.clear();
      expiry.current.forEach(id=>window.clearTimeout(id));
      expiry.current.clear();
    };
    const hide=()=>{if(document.hidden){clear();setOpened(null);setTitles({});}};
    if(!evidenceScope && !clearOnHide)return clear;
    document.addEventListener('visibilitychange',hide);
    return()=>{document.removeEventListener('visibilitychange',hide);clear();};
  },[clearOnHide,evidenceScope]);
  function readChoice(choice:CitationChoice) {
    const cache=reads.current;
    const existing=cache.get(choice.key);
    if(existing)return existing;
    if(!(prefetchTitles && choice.resolveTitle) && !(evidenceScope && choice.retainText))return choice.load();
    const pending=Promise.resolve().then(choice.load);
    cache.set(choice.key,pending);
    const forget=()=>{if(cache.get(choice.key)===pending)cache.delete(choice.key);};
    void pending.then(()=>{
      if(cache.get(choice.key)!==pending)return;
      const id=window.setTimeout(()=>{expiry.current.delete(id);forget();},60_000);
      expiry.current.add(id);
    },forget);
    return pending;
  }
  function prepare(choice:CitationChoice) {
    if(!document.hidden && getReadWaveVersion()===wave && !reads.current.has(choice.key))void readChoice(choice);
  }
  function intent(choice:CitationChoice) {
    return evidenceScope && choice.retainText && opened?.choice.key!==choice.key ? ()=>prepare(choice) : undefined;
  }
  const first=statements.find(s=>s.choices.length)?.choices[0];
  useEffect(()=>{
    if(!warmFirst || !evidenceScope || first?.number!==1 || !first.retainText)return;
    if(warmed.current===identity)return;
    const timer=window.setTimeout(()=>{
      if(document.hidden || getReadWaveVersion()!==wave)return;
      warmed.current=identity;
      prepare(first);
    },100);
    return()=>window.clearTimeout(timer);
  },[warmFirst,evidenceScope,first?.key,wave]);
  useEffect(()=>{
    if(!prefetchTitles)return;
    let cancelled=false;
    const pending=statements.flatMap(statement=>statement.choices).filter(choice=>choice.resolveTitle);
    async function resolve() {
      for(const choice of pending) {
        if(cancelled || getReadWaveVersion()!==wave)return;
        const read=readChoice(choice);
        try {
          const result=await read;
          if(!cancelled && getReadWaveVersion()===wave) {
            const title=typeof result==='object' && 'title' in result && result.title.trim()
              ? result.title.replace(/ · Full document$/, '') : 'Source name unavailable';
            setTitles(current=>({...current,[choice.key]:title}));
          }
        } catch {
          if(!cancelled && getReadWaveVersion()===wave) setTitles(current=>({...current,[choice.key]:'Source name unavailable'}));
        }
      }
    }
    void resolve();
    return()=>{cancelled=true;};
  },[identity,prefetchTitles,wave]);
  const closeButton=useRef<HTMLButtonElement>(null);
  function close(){epoch.current++;setOpened(null);setCopyStatus(null);setAttachStatus(null);onClose?.();}
  async function open(choice:CitationChoice, inline = false) {
    if(opened?.choice.key===choice.key){close();return;}
    const current=++epoch.current;setCopyStatus(null);setAttachStatus(null);setOpened({choice,status:'loading'});
    try {
      const result=await readChoice(choice);
      if(current!==epoch.current || getReadWaveVersion()!==wave)return;
      const pin = choice.pagePin ?? (typeof result !== 'string' && 'content' in result ? result.pagePin : undefined);
      const text = typeof result === 'string' ? result : 'content' in result ? result.content : null;
      if (!inline && pin && text) {
        const href = await citationHref(pin, text).catch(() => null);
        if(current!==epoch.current || getReadWaveVersion()!==wave)return;
        if (href) {
          close();
          navigatePrimaryAppHref(href, {allowBuildTargetChange:true});
          return;
        }
      }
      setOpened({choice,status:'ready',...(typeof result==='string' ? {content:result} : result)});}
    catch {if(current===epoch.current && getReadWaveVersion()===wave)setOpened({choice,status:'unavailable'});}
  }
  const choices=statements.flatMap(s=>s.choices);
  const related=choices.filter(c=>c.sessionSource && c.segmentIndex!==undefined && opened?.related?.includes(c.segmentIndex));
  const references = choices.filter(c => c.pagePin && c.savedReferenceMarkdown);
  useEffect(() => {
    if (inspectOnMount && choices[0]) void open(choices[0]);
  }, [identity, inspectOnMount, wave]);
  const markers=(items:CitationChoice[])=>items.map(c=><SourceCitation key={c.key} number={String(c.number)} title={c.title}
    label={c.label} expanded={opened?.choice.key===c.key} controls={opened?.choice.key===c.key ? panel : undefined} onIntent={intent(c)} onOpen={()=>{void open(c);}}/>);
  const aligned=displaySegments?.join("\n")===answer;
  return <div className="source-citation-evidence">
    {inspectOnMount ? null : answer!==undefined ? <>
      <WorldPlanAgentAnswer conversationReply={!preserveReply} answer={answer} allowedInternalLinks={allowedInternalLinks} displaySegments={displaySegments} inlineCitations={aligned ? choices.map(c=>({
        segmentIndex:c.segmentIndex!,label:String(c.number),title:c.title,ariaLabel:c.label,
        expanded:opened?.choice.key===c.key,controls:opened?.choice.key===c.key ? panel : undefined,onIntent:intent(c),onOpen:()=>{void open(c);},
      })) : []}/>
      {!aligned&&choices.length>0 ? <span aria-label="Sources for this reply">{markers(choices)}</span> : null}
    </> : inlineProse ? <p>{statements.map(({text, choices}, i) =>
      <span key={i}>{i > 0 ? " " : ""}{text}{markers(choices)}</span>
    )}</p> : statements.map(({text,choices},i)=>text!==undefined
      ? <WorldPlanAgentAnswer key={i} answer={text} displaySegments={[text]} inlineCitations={choices.map(c=>({
          segmentIndex:0,label:String(c.number),title:c.title,ariaLabel:c.label,
          expanded:opened?.choice.key===c.key,controls:opened?.choice.key===c.key ? panel : undefined,
          onIntent:intent(c),onOpen:()=>{void open(c);},
        }))}/>
       : <span key={i}>{choices.map(c=>c.buttonText
        ? <button key={c.key} type="button" aria-expanded={opened?.choice.key===c.key}
          aria-controls={opened?.choice.key===c.key ? panel : undefined}
          onClick={()=>{void open(c);}}>{titles[c.key] ? `${c.number}. ${titles[c.key]}${c.titleSuffix ?? ''}` : c.buttonText}</button>
        : <SourceCitation key={c.key} number={String(c.number)} title={c.title}
          label={c.label} expanded={opened?.choice.key===c.key}
          controls={opened?.choice.key===c.key ? panel : undefined} onIntent={intent(c)} onOpen={()=>{void open(c);}}/>)}</span>)}
    {!inspectOnMount && references.length > 0 && <details>
      <summary>Plan citation actions</summary>
      {references.map(c => <button key={c.key} type="button" aria-controls={panel}
        aria-expanded={opened?.choice.key === c.key} onClick={() => void open(c, true)}>
        Source {c.number} · {titles[c.key] ?? c.title}
      </button>)}
    </details>}
    {opened ? <section id={panel} className="source-citation-evidence__panel" aria-label={`Opened source ${opened.choice.kind}`} aria-live="polite">
      <header><strong>{opened.title ?? opened.choice.title}</strong><button type="button" ref={closeButton} autoFocus={inspectOnMount} onClick={close}>Close {opened.choice.kind}</button></header>
      {opened.status==='ready' && opened.choice.savedReferenceMarkdown ? <button type="button" onClick={async()=>{
        const current=epoch.current;
        try {
          await navigator.clipboard.writeText(opened.choice.savedReferenceMarkdown!);
          if(epoch.current===current)setCopyStatus('Citation copied');
        } catch {
          if(epoch.current===current)setCopyStatus('Could not copy citation');
        }
      }}>Copy Plan citation</button> : null}
      {planTarget && savedReferenceId ? <button type="button" onClick={() => {
        try {
          const added = planTarget.attach(savedReferenceId, opened.title ?? opened.choice.title);
          setAttachStatus({target: planTarget.identity, message: added ? "Passage added to the scene" : "This scene already links to the passage"});
        } catch (error) {
          setAttachStatus({target: planTarget.identity, message: error instanceof Error ? error.message : "Could not add this passage"});
        }
      }}>Add passage to {planTarget.label}</button> : null}
      {attachStatus && attachStatus.target === planTarget?.identity ? <span role="status">{attachStatus.message}</span> : null}
      {copyStatus ? <span role="status">{copyStatus}</span> : null}
      {opened.status==='loading' ? <p>Opening {opened.choice.kind}…</p> : opened.status==='unavailable'
        ? <p>The exact cited {opened.choice.kind} is unavailable. No newer text has been substituted.</p>
        : opened.mapRegionHref ? <a href={opened.mapRegionHref}>Open cited map region</a>
        : opened.pngBase64 ? <img src={`data:image/png;base64,${opened.pngBase64}`} alt={opened.title}/>
        : opened.sessionContext ? <p style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>
            {opened.sessionContext.before}<mark style={{background:"transparent",color:"inherit",fontWeight:700,textDecoration:"underline",textUnderlineOffset:"0.18em"}}>{opened.content}</mark>{opened.sessionContext.after}
          </p>
        : <WorldPlanAgentAnswer answer={opened.content ?? ''}/>}
      {related.length>0 && <div role="group" aria-label="Also cited from this session"
        style={{display:"flex",alignItems:"center",flexWrap:"wrap",gap:"0.5rem",marginTop:"0.5rem"}}>
        <span>Also cited from this session</span>
        {related.map(c=><label key={c.key} style={{display:"inline-flex",alignItems:"center",gap:"0.25rem",cursor:"pointer"}}>
          <SourceCitation number={String(c.number)} title={c.title} label={`Open citation ${c.number}, ${c.sessionSource}`}
            expanded={false} onOpen={()=>{closeButton.current?.focus({preventScroll:true});void open(c);}}/>{c.sessionSource}
        </label>)}
      </div>}
    </section>:null}
  </div>;
}
