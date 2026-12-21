import {useEffect,useState,type ReactNode} from 'react';
import {reference,type Spell} from './reference';
import './spells.css';

function Inspection({spell}:{spell:Spell}){
  const [result,set]=useState<Awaited<ReturnType<typeof reference>>|null>();
  useEffect(()=>{
    let active=true;
    void reference(spell).then(r=>{if(active)set(r);},()=>{if(active)set(null);});
    return ()=>{active=false;};
  },[spell.name,spell.source,spell.ambiguous]);
  const excerpt=result?.excerpt;
  return <>
    {spell.facts&&<div>{spell.facts}</div>}
    {spell.rules&&<p>{spell.rules}</p>}
    <small>{spell.source&&spell.source+' · '}{result?.status??(result===null?'Reference unavailable':'Checking citation…')}</small>
    {result?.related&&<div>{result.related}</div>}
    {excerpt&&<details open={excerpt.primary}>
      <summary>{!excerpt.primary&&'Compare · '}SRD 5.2.1 · p. {excerpt.page}</summary>
      <div style={{whiteSpace:'pre-line'}}>{excerpt.text}</div>
      <a href={excerpt.url} target="_blank" rel="noreferrer">Open original page</a>
      <details><summary>Source & license</summary>{excerpt.credit}</details>
    </details>}
  </>;
}

export function SpellRow({spell,action}:{spell:Spell;action?:(dismiss:()=>void)=>ReactNode}){
  const [open,toggle]=useState(false);
  return <div className="spell-entry">
    <button type="button" className="spell-name" aria-expanded={open} aria-label={spell.name}
      onClick={()=>toggle(!open)}>{spell.name}{action&&<span title="Combat action"> ◇</span>}
      <small>{spell.context}</small></button>
    {open&&<div className="spell-inspection">
      {action?.(()=>toggle(false))}
      <Inspection spell={spell} key={JSON.stringify([spell.name,spell.source,spell.ambiguous])}/>
    </div>}
  </div>;
}
