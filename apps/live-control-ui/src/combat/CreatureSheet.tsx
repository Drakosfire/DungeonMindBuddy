import {useMemo, useRef, useState, type ReactNode} from 'react';
import {createPortal} from 'react-dom';
import {AllowanceBar, PendingTurn} from '../players/AllowanceBar';
import {Targets, useItemDialog} from '../players/ItemAction';
import {ArmorValue} from './DerivedArmor';
import {cell, useSource} from './encounterSources';
import type {Attack, Combination, Damage, Delivery, RuleSource, Strike, Use} from './ruleRoster';
import type {Casting} from './AttackCast';
import type {CombatEncounterDraft, CombatEntity} from './combatTypes';
import {HitFacts, PostureActions, posture, postureRule, hitSummary} from './CreaturePosture';
import './CreatureSheet.css';

type Actor = {actor:CombatEntity; draft:CombatEncounterDraft; casting?:Casting};
type Choice = {combination?:Combination & {attacks:Attack[]};attack:Attack; mode:Delivery; origin:HTMLButtonElement};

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
function title(attack:Attack){
  const r=attack.repeat;
  return r?attack.title+' · '+r.count+' × '+r.title:attack.title;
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
      {casting&&<PostureActions draft={draft} actor={actor} casting={casting} waiting={!!waiting||ineligible}
        rule={posture(draft,actor.id,roster)} speed={card.subject?.speed}/>}
      <h3>Attacks</h3>
      {card.combinations?.map(group=>{
        if(roster?.release!==pin.release&&!prior?.includes(group.key))return null;
        const attacks=actions!.filter(a=>!a.repeat&&group.options.includes(a.key));
        if(attacks.length!==group.options.length||attacks.length<2)return null;
        const pool=allowance&&allowance.balances.find(b=>b.key===group.cost.pool);
        const disabled=!!waiting||ineligible||!casting||!pool||pool.left<group.cost.amount;
        return <div className="sheet-strike" key={group.key}>
          <div><b>{group.title} · {group.count} attacks</b><span>Start with</span></div>
          <div className="strike-options">{attacks.map(attack=>
            <button type="button" className="item-verb" key={attack.key} disabled={disabled}
              aria-label={group.title+' · '+attack.title} title={profile(attack)}
              onClick={e=>choose({combination:{...group,attacks},attack,
                mode:(Object.keys(attack.distances) as Delivery[])[0],origin:e.currentTarget})}>
              {attack.title}
            </button>)}</div>
        </div>;
      })}
      {actions?.map(attack=>{
        const pool=allowance&&allowance.balances.find(b=>b.key===attack.cost.pool);
        const disabled=!!waiting||ineligible||!casting||!pool||pool.left<attack.cost.amount;
        return <div className="sheet-strike" key={attack.key}>
          <div><b>{title(attack)}</b><span>{profile(attack)}</span>{attack.on_hit&&<span>{hitSummary(attack.on_hit)}</span>}</div>
          <div className="strike-options">{(Object.keys(attack.distances) as Delivery[]).map(mode=>
            <button type="button" className="item-verb" key={mode} disabled={disabled}
              aria-label={attack.title+' · '+mode} title={distance(attack,mode)}
              onClick={e=>choose({attack,mode,origin:e.currentTarget})}>
              {mode==='melee'?'Melee':'Ranged'}
            </button>)}</div>
        </div>;
      })}
      <small>{!casting?'Read only. ':!current?'Available on this creature’s turn. ':ineligible?'Check HP and turn status. ':''}
        One action per selection. Resolve unlisted abilities at the table.</small>
      {choice&&casting&&current&&<Wizard roster={roster} {...choice} actor={actor} casting={casting} draft={draft} close={()=>choose(undefined)}/>}
    </section>:rules?.error?<button type="button" onClick={rules.retry}>Retry creature rules</button>
      :<p role="status">{rules&&!rules.value?'Opening creature…':'This creature’s rules are unavailable. Track manually.'}</p>}
  </div>;
}

type Question={request:string;decision:{kind:'attack'|'damage';critical?:boolean;average?:number;damage_type?:string;
  pools:{dice:number;sides:number}[]}};
type Progress={kind:'next';remaining:number;results:{target:string;hit:boolean;hp:number|null;posture?:string}[]};
function useOf({actor:_actor,cast:_cast,prior:_prior,finish:_finish,strike:_strike,...use}:Strike):Use{
  return use;
}
function Wizard({actor,roster,combination,attack:first,mode:initial,draft,casting,origin,close}:Actor&Choice&{roster:NonNullable<RuleSource>["value"];casting:Casting;close:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null);
  useItemDialog(dialog,origin);
  const [attack,chooseAttack]=useState(first);
  const count=combination?.count??attack.repeat?.count;
  const [mode,changeMode]=useState(initial);
  const [step,advance]=useState<{progress:Progress;body:Strike}>();
  const prior=step?[...(step.body.prior??[]),useOf(step.body)]:[];
  const [target,pick]=useState('');
  const [far,setFar]=useState(false);
  const [ask,setAsk]=useState<Question>();
  const [last,remember]=useState<Strike>();
  const [busy,pause]=useState(false);
  const [error,warn]=useState('');
  const lock=useRef(false);
  const remainingHP=new Map(step?.progress.results.filter(r=>r.hp!==null).map(r=>[r.target,r.hp]));
  const rows=draft.entities.map(e=>remainingHP.has(e.id)?{...e,hp:remainingHP.get(e.id)!}:e)
    .filter(e=>e.id!==actor.id&&!e.defeated&&!e.waiting_to_enter&&
    typeof e.hp==='number'&&e.hp>0&&typeof e.max_hp==='number');
  const selected=rows.find(e=>e.id===target);
  const earlier=prior.find(u=>u.target===target);
  const known=earlier?.defense;
  const choices=combination?.attacks??[attack];
  const trait=choices.find(a=>a.on_hit)?.on_hit;
  const provisional=step?.progress.results.find(r=>r.target===target&&r.posture)?.posture;
  const bounds=attack.distances[mode]!;
  const long=far&&bounds.length===2;
  const down=provisional?postureRule(provisional,roster):selected&&posture(draft,selected.id,roster);
  const near=down?.grant.near;
  const askNear=near!==undefined&&(long?bounds[0]<near&&near<bounds[1]:bounds[0]>near);
  const subject=selected?.rule_actor&&roster?.actors.find(a=>a.definition===selected.rule_actor?.definition)?.subject;
  const kinds=[...new Set(choices.flatMap(parts).map(d=>d.kind))];
  const multiple=!!combination||'components' in attack.damage;
  async function send(body:Strike){
    if(lock.current)return;
    lock.current=true;pause(true);warn('');remember(body);
    try{
      const reply=await casting.send(body);
      if(reply.status==='saved'){close();return;}
      if(reply.status!=='ask')throw Error('Reopen the attack and check the current turn.');
      const progress=reply.decision as unknown as Progress;
      if(progress.kind==='next'&&count&&progress.remaining===count-(body.prior?.length??0)-1){
        setFar(false);advance({progress,body});setAsk(undefined);
        if(progress.results.some(r=>r.target===body.target&&r.hp===0))pick('');
        return;
      }
      const next=reply as unknown as Question;
      if(!['attack','damage'].includes(next.decision.kind)||!next.decision.pools?.length)
        throw Error('This roll needs a table ruling.');
      setAsk(next);
    }catch(e){warn(e instanceof Error?e.message:'Reopen the encounter to check the result.');}
    finally{lock.current=false;pause(false);}
  }
  function answer(value:number[]|'average'){
    if(!last||!ask)return;
    const answers=last.answers.filter(a=>a.request!==ask.request);
    void send({...last,answers:[...answers,{request:ask.request,value}]});
  }
  return createPortal(<dialog ref={dialog} className="combat-effects attack-wizard item-wizard"
    aria-label={combination?.title??attack.title} onCancel={e=>{e.preventDefault();e.stopPropagation();if(!busy)close();}}>
    <header><div><strong>{combination&&combination.title+' · '}{title(attack)}</strong>
      <div className="item-profile">{profile(attack)}<small>{distance(attack,mode)} · {attack.cost.amount} {attack.cost.pool}</small></div>
      {attack.on_hit&&<small>{hitSummary(attack.on_hit)}</small>}
      {count&&<small>Attack {prior.length+1} of {count} · Pay once when finished</small>}
      {selected&&<div className="item-aim">→ {selected.name}</div>}</div>
      <button type="button" aria-label="Cancel attack" disabled={busy} onClick={close}>×</button>
    </header>
    {error&&<p role="alert">{error} {last&&<button type="button" disabled={busy} onClick={()=>void send(last)}>Retry</button>}</p>}
    <fieldset disabled={busy} onChange={()=>warn('')}>
      {step&&!ask&&<div role="status">
        {step.progress.results.map((r,i)=>{
          const child=combination?.attacks.find(a=>a.key===prior[i]?.child);
          const label=postureRule(r.posture,roster)?.grant.label;
          return <div key={i}>{i+1} · {child&&child.title+' · '}{draft.entities.find(e=>e.id===r.target)?.name}
            {r.hit?' · Hit':' · Miss'}{r.hp!==null?' · '+r.hp+' HP':''}{label&&' · '+label}</div>;
        })}
        <button type="button" className="item-step" onClick={()=>void send({...step.body,finish:true})}>Finish after {prior.length}</button>
      </div>}
      {ask?<form key={ask.request} onSubmit={e=>{
        e.preventDefault();answer(new FormData(e.currentTarget).getAll('face').map(Number));
      }}>
        <b>{ask.decision.kind==='attack'?'Attack roll':ask.decision.critical?'Critical hit · damage':'Damage'}
          {ask.decision.damage_type&&' · '+ask.decision.damage_type}</b>
        {ask.decision.pools.flatMap((pool,k)=>Array.from({length:pool.dice},(_,i)=>
          <label key={k+'-'+i}>d{pool.sides} <input name="face" autoFocus={!k&&!i} type="number" min={1} max={pool.sides} required/></label>))}
        {ask.decision.average!==undefined&&<button type="button" onClick={()=>answer('average')}>Use {ask.decision.average}</button>}
        <button type="submit" className="item-step">Resolve →</button>
      </form>:<form key={prior.length} onSubmit={e=>{
        e.preventDefault();
        const data=new FormData(e.currentTarget);
        const defenses=data.getAll('defense').map(String);
        const defense=multiple?Object.fromEntries(kinds.map((kind,i)=>[kind,defenses[i]])):defenses[0];
        if(selected)void send({actor:actor.id,target,strike:combination?.key??attack.key,
          ...(combination?{child:attack.key}:{}),mode,cast:step?.body.cast??crypto.randomUUID(),
          ...(prior.length?{prior}:{}),
          ...(earlier?.property_value?{property_value:earlier.property_value,immune:earlier.immune}:data.has('property')?{property_value:String(data.get('property')),immune:data.get('immune')==='yes'}:{}),
          ...(askNear?{close:data.get('close')==='yes'}:{}),
          long_range:long,defense:known??defense,roll:String(data.get('roll')),answers:[]});
      }}>
        {combination&&<div role="group" aria-label="Choose attack">
          {combination.attacks.map(a=>(Object.keys(a.distances) as Delivery[]).map(m=>
            <button className="item-step" type="button" key={a.key+':'+m}
              aria-pressed={attack.key===a.key&&mode===m} title={distance(a,m)}
              onClick={()=>{chooseAttack(a);changeMode(m);setFar(false);warn('');remember(undefined);}}>
              {attack.key===a.key&&mode===m?'✓ ':''}{a.title}{Object.keys(a.distances).length>1?' · '+m:''}
            </button>))}
        </div>}
        <Targets rows={rows} actor={actor} target={target} pick={id=>{if(id!==target)setFar(false);warn('');pick(id);}} attack/>
        {!combination&&step&&Object.keys(attack.distances).length>1&&<div>
          {(Object.keys(attack.distances) as Delivery[]).map(m=><button type="button" key={m} aria-pressed={m===mode}
            onClick={()=>{changeMode(m);setFar(false);warn('');}}>{m} · {distance(attack,m)}</button>)}
        </div>}
        {bounds.length===2&&<label key={attack.key}><input type="checkbox" name="far" checked={long} onChange={e=>setFar(e.target.checked)}/>Long range (over {bounds[0]} ft)</label>}
        {selected&&<HitFacts key={JSON.stringify([target,mode,attack.key])} rule={earlier?undefined:trait}
          askNear={askNear} near={near} subject={subject??undefined} bound={!!selected.rule_actor}/>}
        <details><summary>Roll and {kinds.join(' / ')} defense</summary>
          <label>Roll <select name="roll"><option>normal</option><option>advantage</option><option>disadvantage</option></select></label>
          {kinds.map(kind=><label key={target+':'+kind}>{multiple?kind+' defense':'Defense'} <select name="defense"
            disabled={!selected||!!known} defaultValue={typeof known==='string'?known:known?.[kind]}><option>normal</option><option>resistance</option><option>vulnerability</option><option>immunity</option></select></label>)}
        </details>
        <button className="item-step" type="submit" disabled={!selected}>Enter roll →</button>
      </form>}
    </fieldset>
  </dialog>,document.body);
}
