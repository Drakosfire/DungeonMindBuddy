import {useMemo, useRef, useState, type ReactNode} from 'react';
import {createPortal} from 'react-dom';
import {AllowanceBar, PendingTurn} from '../players/AllowanceBar';
import {Targets, useItemDialog} from '../players/ItemAction';
import {ArmorValue} from './DerivedArmor';
import {cell, useSource} from './encounterSources';
import type {Attack, Damage, Delivery, RuleSource, Strike} from './ruleRoster';
import type {Casting} from './AttackCast';
import type {CombatEncounterDraft, CombatEntity} from './combatTypes';
import './CreatureSheet.css';

type Actor = {actor:CombatEntity; draft:CombatEncounterDraft; casting?:Casting};
type Choice = {attack:Attack; mode:Delivery; origin:HTMLButtonElement};

export function useActiveCreature(draft:CombatEncounterDraft, casting?:Casting, pending?:boolean){
  const active=draft.entities.find(e=>e.id===draft.active_turn_entity_id&&e.rule_actor);
  const id=!pending&&active?.id;
  const [retry,reload]=useState(0);
  const source=useMemo(()=>{
    const inspect=casting?.allowances;
    return id&&inspect?cell(()=>inspect(id)):undefined;
  },[id,casting?.key,!!casting?.allowances,retry]);
  return {...useSource(source),retry:()=>reload(n=>n+1)};
}

function signed(n:number){return n<0?String(n):'+'+n;}
function amountLabel(d:Damage){
  const amount='fixed' in d?d.fixed:d.dice+'d'+d.sides+(d.modifier?signed(d.modifier):'');
  return amount+' '+d.kind;
}
function parts(attack:Attack){
  return 'components' in attack.damage?attack.damage.components:[attack.damage];
}
function profile(attack:Attack){
  return signed(attack.bonus)+' to hit · '+parts(attack).map(amountLabel).join(' + ');
}
function distance(attack:Attack,mode:Delivery){
  return (mode==='melee'?'Reach ':'Range ')+attack.distances[mode]!.join('/')+' ft';
}

export function CreatureSheet({actor,draft,casting,rules,turn,commands,pending}:Actor&{
  rules:RuleSource;turn:ReturnType<typeof useActiveCreature>;commands:ReactNode;pending?:boolean;
}){
  const pin=actor.rule_actor!;
  const roster=rules?.value;
  const definition=roster?.actors.find(a=>a.definition===pin.definition);
  const prior=roster?.previous?.[pin.release];
  const actions=roster?.release===pin.release?definition?.actions
    :definition?.actions.filter(a=>prior?.includes(a.key));
  const card=actions?.length?definition:undefined;
  const [choice,choose]=useState<Choice>();
  const current=draft.active_turn_entity_id===actor.id;
  const allowance=current&&turn.value;
  const waiting=pending||!allowance||!allowance.active||allowance.hold||allowance.replay;
  const ineligible=actor.defeated||actor.waiting_to_enter||typeof actor.hp!=='number'||actor.hp<1;
  return <div className="pc combat-player creature-sheet">
    <header className="pc-sheet-nav">
      <strong>{actor.name}</strong><span>AC <ArmorValue entity={actor}/> · HP {actor.hp}/{actor.max_hp}</span>
      <div className="pc-sheet-commands">{commands}</div>
      {card&&casting&&current&&(turn.error
        ? <button type="button" onClick={turn.retry}>Retry turn</button>
        : allowance?<AllowanceBar actor={actor.id} casting={casting} value={allowance}/>
        : <PendingTurn saving={pending} effects={draft.effects}/>)}
    </header>
    {card?<section className="creature-profile">
      <small>{card.title} · SRD 5.2.1 p. {card.page}</small>
      <h3>Attacks</h3>
      {actions?.map(attack=>{
        const pool=allowance&&allowance.balances.find(b=>b.key===attack.cost.pool);
        const disabled=!!waiting||ineligible||!casting||!pool||pool.left<attack.cost.amount;
        return <div className="sheet-strike" key={attack.key}>
          <div><b>{attack.title}</b><span>{profile(attack)}</span></div>
          <div className="strike-options">{(Object.keys(attack.distances) as Delivery[]).map(mode=>
            <button type="button" className="item-verb" key={mode} disabled={disabled}
              aria-label={attack.title+' · '+mode} title={distance(attack,mode)}
              onClick={e=>choose({attack,mode,origin:e.currentTarget})}>
              {mode==='melee'?'Melee':'Ranged'}
            </button>)}</div>
        </div>;
      })}
      <small>{!casting?'Read only. ':!current?'Available on this creature’s turn. ':ineligible?'Check HP and turn status. ':''}
        One action per attack. Resolve traits, Multiattack and other abilities at the table.</small>
      {choice&&casting&&current&&<Wizard {...choice} actor={actor} casting={casting} draft={draft} close={()=>choose(undefined)}/>}
    </section>:rules?.error?<button type="button" onClick={rules.retry}>Retry creature rules</button>
      :<p role="status">{rules&&!rules.value?'Opening creature…':'This creature’s rules are unavailable. Track manually.'}</p>}
  </div>;
}

type Question={request:string;decision:{kind:'attack'|'damage';critical?:boolean;average?:number;damage_type?:string;
  pools:{dice:number;sides:number}[]}};
function Wizard({actor,attack,mode,draft,casting,origin,close}:Actor&Choice&{casting:Casting;close:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null);
  useItemDialog(dialog,origin);
  const [target,pick]=useState('');
  const [ask,setAsk]=useState<Question>();
  const [last,remember]=useState<Strike>();
  const [busy,pause]=useState(false);
  const [error,warn]=useState('');
  const lock=useRef(false);
  const rows=draft.entities.filter(e=>e.id!==actor.id&&!e.defeated&&!e.waiting_to_enter&&
    typeof e.hp==='number'&&e.hp>0&&typeof e.max_hp==='number');
  const selected=rows.find(e=>e.id===target);
  const bounds=attack.distances[mode]!;
  const kinds=[...new Set(parts(attack).map(d=>d.kind))];
  const multiple='components' in attack.damage;
  async function send(body:Strike){
    if(lock.current)return;
    lock.current=true;pause(true);warn('');remember(body);
    try{
      const reply=await casting.send(body);
      if(reply.status==='saved'){close();return;}
      if(reply.status!=='ask')throw Error('Reopen the attack and check the current turn.');
      const next=reply as unknown as Question;
      if(!['attack','damage'].includes(next.decision.kind)||!next.decision.pools?.length)
        throw Error('This roll needs a table ruling.');
      setAsk(next);
    }catch(e){warn(e instanceof Error?e.message:'Reopen the encounter to check the result.');}
    finally{lock.current=false;pause(false);}
  }
  function answer(value:number[]|'average'){
    if(!last||!ask)return;
    const prior=last.answers.filter(a=>a.request!==ask.request);
    void send({...last,answers:[...prior,{request:ask.request,value}]});
  }
  return createPortal(<dialog ref={dialog} className="combat-effects attack-wizard item-wizard"
    aria-label={attack.title} onCancel={e=>{e.preventDefault();e.stopPropagation();if(!busy)close();}}>
    <header><div><strong>{attack.title}</strong>
      <div className="item-profile">{profile(attack)}<small>{distance(attack,mode)} · {attack.cost.amount} {attack.cost.pool}</small></div>
      {selected&&<div className="item-aim">→ {selected.name}</div>}</div>
      <button type="button" aria-label="Cancel attack" disabled={busy} onClick={close}>×</button>
    </header>
    {error&&<p role="alert">{error} {last&&<button type="button" disabled={busy} onClick={()=>void send(last)}>Retry</button>}</p>}
    <fieldset disabled={busy} onChange={()=>warn('')}>
      {ask?<form key={ask.request} onSubmit={e=>{
        e.preventDefault();answer(new FormData(e.currentTarget).getAll('face').map(Number));
      }}>
        <b>{ask.decision.kind==='attack'?'Attack roll':ask.decision.critical?'Critical hit · damage':'Damage'}
          {ask.decision.damage_type&&' · '+ask.decision.damage_type}</b>
        {ask.decision.pools.flatMap((pool,k)=>Array.from({length:pool.dice},(_,i)=>
          <label key={k+'-'+i}>d{pool.sides} <input name="face" autoFocus={!k&&!i} type="number" min={1} max={pool.sides} required/></label>))}
        {ask.decision.average!==undefined&&<button type="button" onClick={()=>answer('average')}>Use {ask.decision.average}</button>}
        <button type="submit" className="item-step">Resolve →</button>
      </form>:<form onSubmit={e=>{
        e.preventDefault();
        const data=new FormData(e.currentTarget);
        const defenses=data.getAll('defense').map(String);
        const defense=multiple?Object.fromEntries(kinds.map((kind,i)=>[kind,defenses[i]])):defenses[0];
        if(selected)void send({actor:actor.id,target,strike:attack.key,mode,cast:crypto.randomUUID(),
          long_range:data.has('far'),defense,roll:String(data.get('roll')),answers:[]});
      }}>
        <Targets rows={rows} actor={actor} target={target} pick={id=>{warn('');pick(id);}} attack/>
        {bounds.length===2&&<label><input type="checkbox" name="far"/>Long range (over {bounds[0]} ft)</label>}
        <details><summary>Roll and {kinds.join(' / ')} defense</summary>
          <label>Roll <select name="roll"><option>normal</option><option>advantage</option><option>disadvantage</option></select></label>
          {kinds.map(kind=><label key={kind}>{multiple?kind+' defense':'Defense'} <select name="defense"><option>normal</option><option>resistance</option><option>vulnerability</option><option>immunity</option></select></label>)}
        </details>
        <button className="item-step" type="submit" disabled={!selected}>Enter roll →</button>
      </form>}
    </fieldset>
  </dialog>,document.body);
}
