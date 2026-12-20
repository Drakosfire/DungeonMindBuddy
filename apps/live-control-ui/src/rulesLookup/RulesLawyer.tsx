import {PassageText} from './PassageText';
import {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, getNativeGraphAccessGeneration} from '../api/liveApi';
import {askBook, booksFor, StaleBook, validAnswer, type Book, type Turn} from './lawyerApi';
import './rulesReader.css';
import './lawyer.css';
import {useSavedRules} from './savedRules';

const localPrecisionBook = 'precision_srd_521';

// Precision independently pins physical pages. Its search label can be
// inherited from an adjacent column and is not a verified citation.
function physicalLocation(section: string) {
  return section.match(/^PDF pp?\. [1-9]\d*(?:, [1-9]\d*)*(?= · |$)/)?.[0];
}

const gavel='https://imagedelivery.net/SahcvrNe_-ej4lTB6vsAZA/caa1004e-9a74-4e4b-ac83-c821abca0900/blogpost';

export function RulesLawyer({world,owner,localReview=false}:{world:string;owner:string;localReview?:boolean}) {
  const preference=JSON.stringify(['lawyer-book',owner,world]);
  const [books,setBooks]=useState<Book[]>();
  const [edition,setEdition]=useState('');
  const refresh=useRef<{book:string;draft:string}|null>(null);
  const [retry,setRetry]=useState(0);
  const [error,setError]=useState(false);
  const [expired,setExpired]=useState(false);
  useEffect(()=>{
    const epoch=getNativeGraphAccessGeneration();
    function changed(){if(epoch!==getNativeGraphAccessGeneration())setExpired(true)}
    window.addEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT,changed);
    return ()=>window.removeEventListener(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT,changed);
  },[]);
  useEffect(()=>{
    const request=new AbortController();
    setError(false);
    booksFor(world,request.signal).then(rows=>{
      if(request.signal.aborted)return;
      if(localReview) rows=rows.filter(row=>row.book===localPrecisionBook);
      let last=null;
      try {last=localStorage.getItem(preference)} catch { /* optional */ }
      const replacement=rows.find(b=>b.book===refresh.current?.book);
      if(replacement && refresh.current){
        const key=preference+replacement.edition;
        try {sessionStorage.setItem(key,JSON.stringify({...restore(key),draft:refresh.current.draft}))}
        catch {setError(true);return}
        try {localStorage.setItem(preference,replacement.edition)} catch { /* optional */ }
        refresh.current=null;
      }
      setEdition((replacement??rows.find(b=>b.edition===last)??rows[0])?.edition??'');
      setBooks(rows);
    }).catch(()=>{if(!request.signal.aborted)setError(true)});
    return ()=>request.abort();
  },[preference,world,retry,localReview]);
  const selected=books?.find(b=>b.edition===edition);
  if(expired)return <p role="alert">Access changed. Reopen Rules Lawyer.</p>;
  return <section className="rules-reader lawyer" aria-label="Rules Lawyer">
    {!selected ? error||books ? <>
      <p role="alert">{error?'Couldn’t open the rulebooks.':'No published rulebooks are available.'}</p>
      <button onClick={()=>setRetry(r=>r+1)}>Reload books</button>
    </> : <p role="status">Opening rulebooks…</p> : <>
      <strong className="lawyer-title">Rules Lawyer</strong>
      <label className="lawyer-book">
        <select aria-label="Rulebook" value={edition} onChange={e=>{
          const id=e.target.value;
          setEdition(id);
          try {localStorage.setItem(preference,id)} catch { /* optional */ }
        }}>{books?.map(b=><option key={b.edition} value={b.edition}>{b.title}</option>)}</select>
      </label>
      <Discussion key={edition} world={world} book={selected} storageKey={preference+edition}
        reload={draft=>{refresh.current={book:selected.book,draft};setBooks(undefined);setRetry(r=>r+1)}}/>
    </>}
  </section>;
}

function restore(key:string):{turns:Turn[];draft:string}{
  try{
    const value=JSON.parse(sessionStorage.getItem(key)??'null');
    if (typeof value?.draft==='string' && Array.isArray(value.turns) && value.turns.length<=12
      && value.turns.every((t:Turn)=>typeof t.question==='string'&&validAnswer(t.answer)))return value;
  }catch{ /* no valid session */ }
  return {turns:[],draft:''};
}

function Discussion({world,book,storageKey,reload}:{world:string;book:Book;storageKey:string;reload:(draft:string)=>void}) {
  const [{turns,draft},setThread]=useState(()=>restore(storageKey));
  const saved=useSavedRules(storageKey);
  const [pending,setPending]=useState('');
  const [prose,setProse]=useState('');
  const [error,setError]=useState('');
  const [writing,setWriting]=useState(false);
  const [storageError,setStorageError]=useState(false);
  const input=useRef<HTMLTextAreaElement>(null);
  const transcript=useRef<HTMLDivElement>(null);
  const active=useRef<AbortController|null>(null);
  const following=useRef(true);
  const anchor=useRef(0);
  useLayoutEffect(()=>()=>{active.current?.abort()},[]);
  useLayoutEffect(()=>{
    try { sessionStorage.setItem(storageKey,JSON.stringify({turns,draft})); }
    catch { setStorageError(true); }
  },[storageKey,turns,draft]);
  useLayoutEffect(()=>{
    const node=transcript.current;
    const entries=node?.querySelectorAll(":scope > .lawyer-entry");
    const latest=error ? node?.querySelector(".lawyer-failure") : entries?.[entries.length-1];
    if(node&&latest&&following.current){
      const top=latest.getBoundingClientRect().top;
      const reply=latest.querySelector('.lawyer-question + *');
      const start=reply?.getBoundingClientRect().top??top;
      node.scrollTop+=Math.max(top,start-node.clientHeight/4)-node.getBoundingClientRect().top;
      anchor.current=node.scrollTop;
    }
  },[turns,pending,prose,writing,error]);

  async function send(){
    const question=draft.trim();
    if(!question||active.current||error==='changed')return;
    const controller=new AbortController();
    active.current=controller;
    following.current=true;
    setError('');setWriting(false);setPending(question);setProse('');
    try{
      const answer=await askBook(world,book,question,turns,controller.signal,item=>{
        if(controller.signal.aborted)return;
        setWriting(true);
        if(item.kind==='draft')setProse(old=>old+item.text);
      });
      if(!controller.signal.aborted)setThread({turns:[...turns,{question,answer}].slice(-12),draft:''});
    }catch(reason){
      if(!controller.signal.aborted)setError(reason instanceof StaleBook?'changed':'failed');
    }finally{
      if(!controller.signal.aborted){
        active.current=null;setPending('');setProse('');
        input.current?.focus({preventScroll:true});
      }
    }
  }
  return <>
    <details className="lawyer-library">
      <summary title="Saved Rules"><span>Saved Rules ({saved.rows.length})</span><b aria-hidden="true">★ {saved.rows.length}</b></summary>
      <div className="lawyer-shelf">
      {saved.error&&<p role="alert">{saved.error}</p>}
      <p>For {book.title} in this World · Stored in this browser</p>
      {!saved.rows.length && <p>Use ☆ Save rule below a cited answer to keep it here.</p>}
      {saved.rows.map(row=><details key={row.key}>
        <summary>{row.turn.question}</summary>
        <Ruling turn={row.turn} book={book} saved/>
        <button type="button" onClick={()=>saved.remove(row.key)}>Remove saved rule</button>
      </details>)}
      </div>
    </details>
    <div className="lawyer-log" ref={transcript} onScroll={({currentTarget:n})=>{
      if(Math.abs(n.scrollTop-anchor.current)>2)following.current=false;
    }}>
      {turns.map((turn,i)=>{
        const kept=saved.has(turn);
        return <div className="lawyer-entry" key={turn.question+':'+i}>
        <Ruling turn={turn} book={book}/>
        {!!turn.answer.segments.length&&<button className="lawyer-save" type="button"
          disabled={kept} onClick={()=>saved.save(turn)}>
          {kept?'★ Saved':'☆ Save rule'}
        </button>}
      </div>})}
      {pending && <div className="lawyer-entry">
        <p className="lawyer-question">{pending}</p>
        <div role="status" className="lawyer-progress">
          <picture><source media="(prefers-reduced-motion: reduce)" srcSet="data:image/gif;base64,R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs="/>
          <img alt="" referrerPolicy="no-referrer" src={gavel} width="52" height="52" onError={e=>e.currentTarget.hidden=true}/></picture>
          {writing?'Writing a cited answer…':'Searching '+book.title+'…'}
        </div>
        {prose&&<p className="lawyer-prose">{displayText(prose)}</p>}
      </div>}
    {!pending&&!turns.length&&<div className="rules-examples">
      <h3>Try a question</h3>
      {book.examples.map(q=><button type="button" key={q} onClick={()=>{
        setThread({turns,draft:q});input.current?.focus();
      }}>{q}</button>)}
    </div>}
    {error&&<p className="lawyer-failure" role="alert">{error==='changed'?<>This edition changed. <button onClick={()=>reload(draft)}>Reload books</button></>:
      'The answer couldn’t be verified. Your question is here to try again.'}</p>}
    {saved.error&&<p role="alert">{saved.error}</p>}
    {storageError&&<p role="alert">This browser couldn’t remember this conversation.</p>}
    </div>
    <form onSubmit={e=>{e.preventDefault();void send()}}>
      <textarea ref={input} autoFocus aria-label="Rules question" rows={1} maxLength={book.questionLimit??800} readOnly={!!pending}
        value={pending?'':draft} placeholder={turns.length?'Ask a follow-up…':'Ask a rules question…'}
        onChange={e=>setThread({turns,draft:e.target.value})}
        onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();void send()}}}/>
      <button className="lawyer-send" aria-label="Send" title="Send" disabled={!!pending||!draft.trim()||error==='changed'}>↑</button>

      <span role="status">{pending||error?'':turns.length?(turns.at(-1)?.answer.segments.length?'Answer ready':'No matching evidence'):'Enter to send · Shift+Enter for a new line'}</span>
      {turns.length>0&&<button className="lawyer-clear" type="button" title="Clear chat" disabled={!!pending} onClick={()=>{setThread({turns:[],draft});input.current?.focus()}}><span>Clear chat</span><svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></svg></button>}
    </form>
  </>;
}

export function Ruling({turn,book,saved=false}:{turn:Turn;book:Book;saved?:boolean}){
  const [citation,setCitation]=useState('');
  const opener=useRef<HTMLButtonElement|null>(null);
  const preview=useRef<HTMLDivElement>(null);
  const {segments,passages}=turn.answer;
  const native=book.book===localPrecisionBook;
  const passage=passages.find(p=>p.id===citation);
  useLayoutEffect(()=>{if(citation)preview.current?.focus()},[citation]);
  function close(){setCitation('');opener.current?.focus()}
  const segment = (s:typeof segments[number],i:number)=><p key={i} className="lawyer-prose">{displayText(s.text)}{s.sources.map(id=>{
      const n=passages.findIndex(p=>p.id===id)+1;
      const source=passages[n-1];
      const location=native ? physicalLocation(source.section) : source.page && 'page '+source.page;
      return <button className="lawyer-cite" key={id} aria-expanded={citation===id}
        aria-label={'Source '+n+(location?' · '+location:'')} onClick={e=>{
          opener.current=e.currentTarget;setCitation(old=>old===id?'':id);
        }}>{n}</button>;
    })}</p>;
  const details=segments.filter(s=>s.role==='detail');
  return <article className="lawyer-turn" onKeyDown={e=>{
    if(citation&&e.key==='Escape'){e.preventDefault();e.stopPropagation();close()}
  }}>
    {!saved&&<p className="lawyer-question">{turn.question}</p>}
    {!segments.length&&<p>I couldn’t verify that in {book.title}. Try naming the specific rule or choose another book.</p>}
    {segments.map((s,i)=>s.role==='detail'?null:<div key={i}>
      {s.role&&<strong className="lawyer-heading">{s.role==='example'?'At the table':s.role==='clarification'?'One question':'The ruling'}</strong>}
      {segment(s,i)}
    </div>)}
    {details.length>0&&<details className="lawyer-details">
      <summary>Details and exceptions</summary>
      {details.map(segment)}
    </details>}
    {passage&&<div className="lawyer-source" ref={preview} tabIndex={-1} role="region" aria-label="Cited passage">
      <button onClick={close} aria-label="Close source">×</button>
      <strong>{book.title}{!native&&passage.page?' · p. '+passage.page:''}</strong>
      {native ? <p>{physicalLocation(passage.section) ?? 'PDF page unavailable'}</p>
        : passage.section && <p>{passage.section}</p>}
      <blockquote><PassageText text={passage.text}/></blockquote>
    </div>}
  </article>;
}

// Display the verified citation controls in place of echoed writer handles.
function displayText(text:string){
  return text.replace(/[ \t]*(?:\(R\d+(?:\s*[,;]\s*R\d+)*\)|\[R\d+(?:\s*[,;]\s*R\d+)*\])/g,'');
}
