import {useState} from 'react';
import type {ActionProps} from './SummonAction';
import {applyPool,type Receipt,type SaveCard,type Spend} from './stagedSave';
import {isCombatantInAction} from './combatTurn';

export function StagedCast({card,draft,actor,spend,close,dismiss,hold}:ActionProps&{
  hold?:string;
  card:SaveCard;spend:Spend;dismiss:()=>void
}){
  const [targets,pick]=useState<string[]>([]);
  const [slots,choose]=useState(()=>Array.from({length:card.pool.capacity},(_,i)=>i<(card.remaining??0)));
  const [known,setKnown]=useState(card.remaining!==null);
  const count=slots.filter(Boolean).length;
  const [confirmed,confirm]=useState<string>();
  const [error,warn]=useState('');
  const [busy,wait]=useState(false);
  const previous=draft.effects?.active.find(e=>e.source_id===actor.id&&e.concentration);
  const available=card.remaining??count;
  const pool=card.pool;
  const active=draft.entities.filter(isCombatantInAction);
  async function submit(op:Receipt['operation']){
    if(busy||hold&&op==="cast")return;
    wait(true);warn('');
    try{
      const next=applyPool(draft,actor,card,op,count,targets,confirmed);
      await spend(draft,next,op==='cast');
      close();
    }catch(e){warn(e instanceof Error?e.message:'Check your slots.');}
    finally{wait(false);}
  }
  return <section className="summon-panel" aria-label={'Cast '+card.name}>
    <div>{pool.label} · Level {pool.level} · {known?count:'?'}/{pool.capacity} slots left</div>
    <fieldset disabled={busy}>
      <legend>Check remaining slots</legend>
      {slots.map((checked,i)=><label key={i}>
        <input type="checkbox" checked={checked} onChange={()=>{
          setKnown(true);
          choose(slots.map((value,index)=>index===i?!value:value));
        }}/>Slot {i+1}
      </label>)}
      {!known&&<button type="button" onClick={()=>setKnown(true)}>None left</button>}
      {known&&count!==card.remaining&&<button type="button" onClick={()=>void submit('set')}>Save count</button>}
      <details><summary>Manage slots</summary>
        <button type="button" disabled={card.remaining===pool.capacity} onClick={()=>void submit('rest')}>{pool.refresh} · Restore {pool.capacity}</button>
        <p>Shared across encounters. Other spells still need manual tracking.</p>
      </details>
    </fieldset>
    {hold?<p role="status">{hold}</p>:<>
    <div>{card.save} save · DC {card.dc} · {card.rounds} rounds</div>
    <small>{card.guidance}</small>
    <fieldset disabled={busy}><legend>Choose targets</legend>
      {active.map(a=><label key={a.id}><input type="checkbox" checked={targets.includes(a.id)}
        onChange={e=>pick(e.target.checked?[...targets,a.id]:targets.filter(id=>id!==a.id))}/>{a.name}</label>)}
    </fieldset>
    {previous&&<label><input type="checkbox" disabled={busy} checked={confirmed===previous.id}
      onChange={e=>confirm(e.target.checked?previous.id:undefined)}/>End {previous.name} and replace concentration</label>}
    </>}
    {error&&<p role="alert">{error}</p>}
    <footer><button type="button" disabled={busy} onClick={dismiss}>Cancel</button>
      {!hold&&<button type="button" disabled={busy||!targets.length||!available||confirmed!==previous?.id||
        (card.remaining!==null&&count!==card.remaining)}
        onClick={()=>void submit('cast')}>{busy?'Saving…':'Cast · Level '+pool.level+' · 1 slot'}</button>}</footer>
  </section>;
}
