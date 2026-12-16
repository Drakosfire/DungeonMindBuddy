import {useEffect,useId,useLayoutEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import './SourceCitation.css';

/** Shared, keyboard-accessible citation marker. An answer may prepare verified text on sustained intent. */
export function SourceCitation({number,title,label,onOpen,onIntent,expanded,controls}:{
  number:string;title:string;label?:string;onOpen:()=>void;onIntent?:()=>void;expanded?:boolean;controls?:string;
}) {
  const tooltip=useId();
  const [anchor,setAnchor]=useState<HTMLButtonElement|null>(null);
  const shown=anchor && !expanded;
  return <span className="source-citation">
    <button type="button" className="source-citation__button" aria-label={label ?? `Open source ${number}`}
      title={shown || expanded ? undefined : title} aria-describedby={shown ? tooltip : undefined}
      aria-description={expanded ? title : undefined} aria-expanded={expanded} aria-controls={controls}
      onClick={()=>{setAnchor(null);onOpen();}}
      onMouseEnter={e=>{if(!expanded)setAnchor(e.currentTarget);}} onMouseLeave={()=>setAnchor(null)}
      onFocus={e=>{if(!expanded)setAnchor(e.currentTarget);}} onBlur={()=>setAnchor(null)}
      onKeyDown={e=>{if(e.key==='Escape')setAnchor(null);}}>{number}</button>
    {shown && <CitationTooltip id={tooltip} anchor={anchor} title={title} onIntent={onIntent} setAnchor={setAnchor}/>}
  </span>;
}

/** Keep positioning and intent listeners off idle markers, including closed Graph groups. */
function CitationTooltip({id,anchor,title,onIntent,setAnchor}:{
  id:string;anchor:HTMLButtonElement;title:string;onIntent?:()=>void;setAnchor:(value:null)=>void;
}) {
  const ref=useRef<HTMLSpanElement>(null);
  const intent=useRef(onIntent);
  useLayoutEffect(()=>{intent.current=onIntent;},[onIntent]);
  useEffect(()=>{
    const dismiss=()=>setAnchor(null);
    window.addEventListener('resize',dismiss);
    window.addEventListener('scroll',dismiss,true);
    const timer=intent.current ? window.setTimeout(()=>intent.current?.(),100) : undefined;
    return()=>{
      window.clearTimeout(timer);
      window.removeEventListener('resize',dismiss);
      window.removeEventListener('scroll',dismiss,true);
    };
  },[setAnchor]);
  useLayoutEffect(()=>{
    const tip=ref.current!;
    const rect=anchor.getBoundingClientRect();
    const {width,height}=tip.getBoundingClientRect();
    tip.style.left=`${Math.max(8,Math.min(rect.left,window.innerWidth-width-8))}px`;
    tip.style.top=`${Math.max(8,Math.min(rect.bottom+8,window.innerHeight-height-8))}px`;
  },[anchor,title]);
  return createPortal(<span ref={ref} role="tooltip" id={id} className="source-citation__tooltip">{title}</span>,
    anchor.closest('dialog[open]') ?? document.body);
}
