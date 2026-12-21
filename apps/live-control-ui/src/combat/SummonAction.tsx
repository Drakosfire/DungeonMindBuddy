import {useLayoutEffect,useRef,useState} from 'react';
import {companion,type Capability,type Catalog,type Snapshot} from '../players/api';
import type {CombatEncounterDraft,CombatEntity} from './combatTypes';
import {summon,type Commit} from './summon';
import {isCombatantInAction} from './combatTurn';
import './SummonAction.css';

export function Lines({lines}:{lines:{label:string;text:string}[]}){
  return <div className="summon-lines">{lines.map(({label,text},i)=>
    <p key={i}><b>{label}</b> {text}</p>)}</div>;
}
export type ActionProps={actor:CombatEntity;draft:CombatEncounterDraft;commit?:Commit;close:()=>void};

export function SummonAction({world,catalog,record,actor,draft,commit,close}:ActionProps&{
  world:string;catalog:Catalog;record:Snapshot
}){
  const [result,set]=useState<Capability>();
  const [open,show]=useState(false);
  const [name,rename]=useState('');
  const [option,choose]=useState(-1);
  const [replace,confirm]=useState<string>();
  const [busy,wait]=useState(false);
  const [error,warn]=useState('');
  const generation=useRef(0);
  const enabled=!!commit;
  useLayoutEffect(()=>()=>{generation.current++;},[draft,enabled]);
  const request=useRef<AbortController|null>(null);
  useLayoutEffect(()=>{
    const controller=new AbortController();
    request.current=controller;
    void companion(world,catalog,record,controller.signal).then(value=>{
      if(!controller.signal.aborted)set(value);
    }).catch(()=>{if(!controller.signal.aborted)warn('Abilities unavailable. Reopen this sheet to retry.');});
    return ()=>controller.abort();
  },[world,catalog,record]);
  if(!result)return error?<p role="alert">{error}</p>:null;
  if('needs_reading' in result)return <p>Review this revision in Players to enable sheet actions.</p>;
  if('gaps' in result)return <p>{result.title} · Check {Object.keys(result.gaps).join(', ')} in Players.</p>;
  const offer=result;
  const previous=offer.concentration?draft.effects?.active.find(e=>e.source_id===actor.id&&e.concentration):undefined;
  const disabled=!commit||!!actor.companion||!isCombatantInAction(actor);
  if(!open)return <button className="summon-start" type="button" disabled={disabled}
    onClick={()=>{rename(offer.kind);show(true);}}>{offer.title}</button>;

  async function cast(){
    const current=generation.current;
    const signal=request.current!.signal;
    if(!commit||busy||signal.aborted)return;
    wait(true);warn('');
    try{
      const fresh=await companion(world,catalog,record,signal,offer.version);
      if(signal.aborted)return;
      if(current!==generation.current)throw Error("Combat changed. Check the tracker before trying again.");
      if(!fresh||!('variants' in fresh)||fresh.version!==offer.version||fresh.export!==offer.export)
        throw Error('Reopen the sheet to refresh this ability.');
      const next=summon(draft,actor,{name,option,offer:fresh,replace:previous?replace:undefined});
      if(!commit(draft,next))throw Error('Combat changed. Check the tracker before trying again.');
      close();
    }catch(e){if(!signal.aborted)warn(e instanceof Error?e.message:'Unable to summon.');}
    finally{if(!signal.aborted)wait(false);}
  }

  return <section className="summon-panel" aria-label={offer.title}>
    <strong>{offer.title}</strong>
    <label>Name <input maxLength={160} value={name} disabled={busy}
      onFocus={e=>e.target.select()} onChange={e=>rename(e.target.value)}/></label>
    <fieldset disabled={busy}><legend>{offer.choice}</legend>
      {offer.variants.map((v,i)=><button key={i} aria-pressed={option===i} type="button"
        onClick={()=>choose(i)}>{v.label}</button>)}</fieldset>
    {offer.variants[option]&&<p>{offer.variants[option].text}</p>}
    <details><summary>{offer.kind} · AC {offer.ac} · {offer.hp} HP</summary>
      <Lines lines={offer.lines}/><p>{offer.source}</p></details>
    <p>{offer.duration} · Acts after {actor.name}</p>
    <details><summary>Casting requirements</summary>{offer.guidance} Track costs manually.</details>
    {previous&&<label><input type="checkbox" disabled={busy} checked={replace===previous.id}
      onChange={e=>confirm(e.target.checked?previous.id:undefined)}/> End {previous.name} and replace concentration</label>}
    {error&&<p role="alert">{error}</p>}
    <footer><button type="button" disabled={busy} onClick={()=>{show(false);choose(-1);confirm(undefined);warn('');}}>Cancel</button>
      <button type="button" disabled={disabled||busy||!name.trim()||option<0||!!previous&&replace!==previous.id}
        onClick={()=>void cast()}>{busy?'Summoning…':'Summon'}</button></footer>
  </section>;
}
