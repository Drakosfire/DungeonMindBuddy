import {useState} from 'react';

export type Pool = {label?:string;payer?:string;level:number;capacity:number;remaining:number|null;sequence:number};
type Props = {
  pools: Pool[];
  options: number[];
  reason?: string;
  choose: (slot:number,payer?:string)=>void;
  save: (counts:Record<string,number>)=>void;
};

const key=(p:Pool)=>p.payer??String(p.level);
export const funded=(pools:Pool[],levels:number[])=>pools.filter(p=>levels.includes(p.level)&&!!p.remaining);
export const sequences=(pools:Pool[])=>Object.fromEntries(pools.map(p=>[key(p),p.sequence]));

export function SlotChoice({pools,options,reason,choose,save}:Props){
  const [counts,setCounts]=useState(()=>Object.fromEntries(pools.map(p=>[key(p),p.remaining])));
  const unknown=pools.some(p=>p.remaining===null);
  const available=funded(pools,options);
  const dirty=pools.some(p=>counts[key(p)]!==p.remaining);
  const valid=pools.every(p=>counts[key(p)]!==null&&counts[key(p)]!<=p.capacity);
  const label=pools[0]?.payer?undefined:pools[0]?.label;
  return <>
    {label&&<div><small>{label}</small></div>}
    {reason&&reason!=='slots'&&<p role="status">{reason==='turn limit'?'Already spent a slot this turn.':reason.endsWith(".")?reason:`Check ${reason}.`}</p>}
    {available.length>0&&<div className="cast-levels" data-accounts={pools.some(p=>p.payer)||undefined}>
      {available.map(p=>
        <button key={key(p)} type="button" disabled={dirty} onClick={()=>choose(p.level,p.payer)}>
          {p.payer&&p.label+" · "}Level {p.level} · {p.remaining}/{p.capacity} left
        </button>)}
    </div>}
    {reason==='slots'&&!unknown&&<small>No eligible slots left.</small>}
    <details open={unknown||reason==='slots'}>
      <summary>{unknown?'Set remaining slots':'Manage slots'}</summary>
      {pools.map(p=>{
        const id=key(p);
        const title=(p.payer?p.label+" · ":"")+"Level "+p.level;
        const capacity=p.capacity;
        return <div className="cast-capacity" key={id}>
        <span>{title}</span>
        {Array.from({length:capacity},(_,i)=><input type="checkbox" key={i}
          aria-label={`${title} slot ${i+1}`} checked={i<(counts[id]??0)}
          onChange={e=>setCounts({...counts,[id]:e.target.checked?i+1:i})}/>)}
        {counts[id]===null?<button type="button" onClick={()=>setCounts({...counts,[id]:0})}>None left</button>
          :<output>{counts[id]}/{capacity}</output>}
      </div>})}
      <small>Shared across encounters. Check through the last available slot.</small>
      <button type="button" disabled={!dirty||!valid} onClick={()=>save(counts as Record<string,number>)}>Save counts</button>
      {pools.some(p=>p.label)?<small>Record a rest under Uses &amp; recovery.</small>:
        <button type="button" onClick={()=>setCounts(Object.fromEntries(pools.map(p=>[key(p),p.capacity])))}>Long rest · fill</button>}
    </details>
  </>;
}
