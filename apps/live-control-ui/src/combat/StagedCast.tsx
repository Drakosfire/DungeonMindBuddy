import {useState} from 'react';
import type {ActionProps} from './SummonAction';
import {applyPool,type Receipt,type SaveCard,type Spend} from './stagedSave';
import {isCombatantInAction} from './combatTurn';

export function StagedCast({card,draft,actor,spend,close,dismiss}:ActionProps&{
  card:SaveCard;spend:Spend;dismiss:()=>void
}){
  const [targets,pick]=useState<string[]>([]);
  const [count,choose]=useState(card.remaining?.toString()??'');
  const [confirmed,confirm]=useState<string>();
  const [error,warn]=useState('');
  const [busy,wait]=useState(false);
  const previous=draft.effects?.active.find(e=>e.source_id===actor.id&&e.concentration);
  const available=card.remaining??Number(count);
  const pool=card.pool;
  const active=draft.entities.filter(isCombatantInAction);
  const options=Array.from({length:pool.capacity+1},(_,i)=><option key={i} value={i}>{i}</option>);
  async function submit(op:Receipt['operation']){
    if(busy)return;
    wait(true);warn('');
    try{
      const next=applyPool(draft,actor,card,op,Number(count),targets,confirmed);
      await spend(draft,next,op==='cast');
      close();
    }catch(e){warn(e instanceof Error?e.message:'Check your slots.');}
    finally{wait(false);}
  }
  return <section className="summon-panel" aria-label={'Cast '+card.name}>
    <div>{pool.label} · Level {pool.level} · {card.remaining??'?'}/{pool.capacity} slots</div>
    <fieldset disabled={busy}>
      {card.remaining===null&&<label>Slots left before casting
        <select value={count} onChange={e=>choose(e.target.value)}><option value="">Choose…</option>{options}</select>
      </label>}
      <details><summary>Manage slots</summary>
        <label>Remaining <select value={count} onChange={e=>choose(e.target.value)}>
          {card.remaining===null&&<option value="">Choose…</option>}{options}</select></label>
        <button type="button" disabled={!count||Number(count)===card.remaining} onClick={()=>void submit('set')}>Save count</button>
        <button type="button" disabled={card.remaining===pool.capacity} onClick={()=>void submit('rest')}>{pool.refresh} · Restore {pool.capacity}</button>
        <p>Shared across encounters. Other spells still need manual tracking.</p>
      </details>
    </fieldset>
    <div>{card.save} save · DC {card.dc} · {card.rounds} rounds</div>
    <small>{card.guidance}</small>
    <fieldset disabled={busy}><legend>Choose targets</legend>
      {active.map(a=><label key={a.id}><input type="checkbox" checked={targets.includes(a.id)}
        onChange={e=>pick(e.target.checked?[...targets,a.id]:targets.filter(id=>id!==a.id))}/>{a.name}</label>)}
    </fieldset>
    {previous&&<label><input type="checkbox" disabled={busy} checked={confirmed===previous.id}
      onChange={e=>confirm(e.target.checked?previous.id:undefined)}/>End {previous.name} and replace concentration</label>}
    {error&&<p role="alert">{error}</p>}
    <footer><button type="button" disabled={busy} onClick={dismiss}>Cancel</button>
      <button type="button" disabled={busy||!targets.length||!available||confirmed!==previous?.id||
        (card.remaining!==null&&Number(count)!==card.remaining)}
        onClick={()=>void submit('cast')}>{busy?'Saving…':'Cast · Level '+pool.level+' · 1 slot'}</button></footer>
  </section>;
}
