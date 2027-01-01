import {useState} from 'react';

export type Pool = {label?:string;level:number;capacity:number;remaining:number|null;sequence:number};
type Props = {
  pools: Pool[];
  options: number[];
  reason?: string;
  choose: (slot:number)=>void;
  save: (counts:Record<string,number>)=>void;
};

export const sequences=(pools:Pool[])=>Object.fromEntries(pools.map(p=>[p.level,p.sequence]));

export function SlotChoice({pools,options,reason,choose,save}:Props){
  const [counts,setCounts]=useState(()=>Object.fromEntries(pools.map(p=>[p.level,p.remaining])));
  const unknown=pools.some(p=>p.remaining===null);
  const available=options.filter(n=>pools.some(p=>p.level===n&&p.remaining));
  const dirty=pools.some(p=>counts[p.level]!==p.remaining);
  const valid=pools.every(p=>counts[p.level]!==null&&counts[p.level]!<=p.capacity);
  const label=pools[0]?.label;
  return <>
    {label&&<div><small>{label}</small></div>}
    {reason&&reason!=='slots'&&<p role="status">{reason==='turn limit'?'Already spent a slot this turn.':reason.endsWith(".")?reason:`Check ${reason}.`}</p>}
    {available.length>0&&<div className="cast-levels">
      {pools.filter(p=>available.includes(p.level)).map(p=>
        <button key={p.level} type="button" disabled={dirty} onClick={()=>choose(p.level)}>
          Level {p.level} · {p.remaining}/{p.capacity} left
        </button>)}
    </div>}
    {reason==='slots'&&!unknown&&<small>No eligible slots left.</small>}
    <details open={unknown||reason==='slots'}>
      <summary>{unknown?'Set remaining slots':'Manage slots'}</summary>
      {pools.map(({level,capacity})=><div className="cast-capacity" key={level}>
        <span>Level {level}</span>
        {Array.from({length:capacity},(_,i)=><input type="checkbox" key={i}
          aria-label={`Level ${level} slot ${i+1}`} checked={i<(counts[level]??0)}
          onChange={e=>setCounts({...counts,[level]:e.target.checked?i+1:i})}/>)}
        {counts[level]===null?<button type="button" onClick={()=>setCounts({...counts,[level]:0})}>None left</button>
          :<output>{counts[level]}/{capacity}</output>}
      </div>)}
      <small>Shared across encounters. Check through the last available slot.</small>
      <button type="button" disabled={!dirty||!valid} onClick={()=>save(counts as Record<string,number>)}>Save counts</button>
      {label?<small>Record a rest under Uses &amp; recovery.</small>:
        <button type="button" onClick={()=>setCounts(Object.fromEntries(pools.map(p=>[p.level,p.capacity])))}>Long rest · fill</button>}
    </details>
  </>;
}
