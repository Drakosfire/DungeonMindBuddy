import {useEffect,useState,type ReactNode} from 'react';
import {reference,type Spell} from './reference';
import './spells.css';

function Inspection({spell}:{spell:Spell}){
  const [result,set]=useState<Awaited<ReturnType<typeof reference>>|null>();
  useEffect(()=>{
    let active=true;
    void reference(spell).then(r=>{if(active)set(r);},()=>{if(active)set(null);});
    return ()=>{active=false;};
  },[spell.name,spell.source,spell.context,spell.ambiguous]);
  const excerpt=result?.excerpt;
  const description=spell.rules?.trim()||result?.description;
  return <>
    {description?<div className="spell-prose">{description}</div>:
      result?.summary&&excerpt?<div className="spell-prose">
        <small>{excerpt.primary?'':'Comparison · '}SRD 5.2.1</small>
        {result.summary}
      </div>:result!==undefined&&<div>No verified description available.</div>}
    {result?.note&&<div className="spell-grant"><b>{spell.context}</b> {result.note}</div>}
    {spell.facts&&<div className="spell-facts">{spell.facts}</div>}
    <details className="spell-sources">
      <summary>Rules &amp; sources{result&&!result.verified?" · "+result.status:""}</summary>
      <div>{!result?.verified&&spell.source&&spell.source+' · '}{result?.status??(result===null?'Reference unavailable':'Checking citation…')}</div>
      {result?.grantPage&&<div>{spell.context} · PHB 2024 · p. {result.grantPage}</div>}
      {result?.related&&<div>{result.related}</div>}
      {excerpt&&<>
        <b>{!excerpt.primary&&'Compare · '}SRD 5.2.1 · p. {excerpt.page}</b>
        <div style={{whiteSpace:'pre-line'}}>{excerpt.text}</div>
        <a href={excerpt.url} target="_blank" rel="noreferrer">Open original page</a>
        <details><summary>Source & license</summary>{excerpt.credit}</details>
      </>}
    </details>
  </>;
}

export function SpellRow({spell,action}:{spell:Spell;action?:(dismiss:()=>void)=>ReactNode}){
  const [open,toggle]=useState(false);
  return <div className={open?"spell-entry spell-open":"spell-entry"}>
    <button type="button" className="spell-name" aria-expanded={open} aria-label={spell.name}
      onClick={()=>toggle(!open)}>{open&&<svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor"><circle cx="12" cy="12" r="8"/><path d="M12 1 14 10 23 12 14 14 12 23 10 14 1 12 10 10Z" fill="currentColor"/></svg>}{spell.name}{action&&<span title="Combat action"> ◇</span>}
      <small>{spell.context}</small></button>
    {open&&<div className="spell-inspection">
      <Inspection spell={spell} key={JSON.stringify([spell.name,spell.source,spell.context,spell.ambiguous])}/>
      {action?.(()=>toggle(false))}
    </div>}
  </div>;
}
