import saveCatalog from '../combat/saveCatalog.json';
import {AttackCast,type Casting} from '../combat/AttackCast';
import catalogActions from '../combat/attackCatalog.json';
import {StagedCast} from '../combat/StagedCast';
import type {SaveCard,Spend} from '../combat/stagedSave';
import {stagedOffer} from './api';
import {Spells,occurrences} from './Spells';
import {companion,readCharacter,type Capability,type SavedReading} from './api';
import {SummonAction,type ActionProps} from "../combat/SummonAction";
import {useEffect,useState} from "react";
import type {CombatEntity} from "../combat/combatTypes";
import {roster,type Catalog,type Snapshot} from "./api";
import {SheetView} from "./SheetView";
import "./players.css";

type Pin=NonNullable<CombatEntity["player_sheet"]>;
type Props={casting?:Casting;spend?:Spend;world:string;pin:Pin}&ActionProps;
export function CombatPlayerSheet(props:Props){
  return <Pinned key={JSON.stringify([props.world,props.pin,props.actor.id])} {...props}/>;
}
function Pinned({world,pin,...action}:Props){
  const [data,set]=useState<{catalog:Catalog;record:Snapshot}|null>();
  useEffect(()=>{
    let stale=false;
    void roster(world,pin.pc_id).then(catalog=>{
      const record=catalog.sheets.find(s=>s.pc_id===pin.pc_id&&s.revision===pin.revision&&s.operation_id===pin.operation_id);
      if(!stale)set(record&&catalog.native_world_id===pin.native_world_id?{record,catalog}:null);
    }).catch(()=>{if(!stale)set(null);});
    return ()=>{stale=true;};
  },[world,pin.pc_id,pin.revision,pin.operation_id,pin.native_world_id]);
  if(!data)return <p role="status">{data===null?"Pinned sheet unavailable. Reopen to retry.":"Opening player sheet…"}</p>;
  return <div className="pc combat-player">
    <SheetView sheet={data.record.sheet}>
      <CombatSpells {...action} world={world} {...data}/>
    </SheetView></div>;
}

function CombatSpells(props:ActionProps&{casting?:Casting;spend?:Spend;world:string;catalog:Catalog;record:Snapshot}){
  const {world,catalog,record}=props;
  const [saved,set]=useState<SavedReading|null>();
  const [result,offer]=useState<Capability>();
  const [card,update]=useState<SaveCard|null>(null);
  const supported=!!props.spend;
  const [failed,fail]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    const {signal}=controller;
    void readCharacter(world,catalog,record,false,signal).then(data=>{
      if(!signal.aborted)set(data);
    }).catch(()=>{if(!signal.aborted){set(null);fail(true);}});
    if(supported)void stagedOffer(world,catalog,record,signal).then(value=>{
      if(!signal.aborted)update(value);
    }).catch(()=>{if(!signal.aborted)fail(true);});
    void companion(world,catalog,record,signal).then(data=>{
      if(!signal.aborted)offer(data);
    }).catch(()=>{if(!signal.aborted)fail(true);});
    return ()=>controller.abort();
  },[world,catalog,record,supported]);
  const reading=saved?.reading;
  const bound=result&&'occurrence' in result&&reading?.interpretation.review==='accepted'&&
    reading.interpretation.version===result.version?result:null;
  const live=reading?.interpretation.review==='accepted'&&card?.version===reading.interpretation.version?card:null;
  const attacks=new Map<string,{name:string;paid:boolean}>();
  if(reading?.interpretation.review==='accepted'){
    for(const row of occurrences(reading.evidence.spans)){
      if(row.ambiguous||!row.source)continue;
      const rule=[...catalogActions.rows,...saveCatalog.rows,...saveCatalog.recovery,...saveCatalog.temporary,...saveCatalog.timed].find(r=>r.name===row.name&&r.references.includes(row.source!)&&
        r.grants.some(g=>g.caster===row.caster.toLowerCase()&&g.source===row.context&&
          g.ability.slice(0,3).toLowerCase()===row.ability.toLowerCase()));
      if(rule)attacks.set(row.id,{name:row.name,paid:'slots' in rule&&!!rule.slots});
    }
  }
  return <>
    {live&&<div className="pc-line">{live.pool.label} · Level {live.pool.level} <b>{live.remaining??'?'}/{live.pool.capacity} slots</b></div>}
    {saved!==undefined&&<Spells reading={reading} raw={record.sheet.spellcasting}
      description={id=>live?.occurrence===id?live.description:undefined}
      action={id=>{
        const row=attacks.get(id);
        if(row&&props.casting&&reading)return {trigger:inspecting=><AttackCast inspecting={inspecting} paid={row.paid} key={props.casting!.key} casting={props.casting!}
          actor={props.actor} draft={props.draft} close={props.close} name={row.name}
          version={reading.interpretation.version} occurrence={id}/>};
        if(live&&live.occurrence===id&&props.spend)return {form:dismiss=>
          <StagedCast {...props} spend={props.spend!} card={live} dismiss={dismiss}/>};
        if(!bound||bound.occurrence!==id)return;
        if('gaps' in bound)return {note:<p>Check {Object.keys(bound.gaps).join(', ')} in Players.</p>};
        return {form:dismiss=><SummonAction {...props} offer={bound} dismiss={dismiss}/>};
      }}/>}
    {failed?<p role="alert">Sheet actions unavailable. Reopen to retry.</p>:
      result&&!bound&&saved!==undefined?<p>Review this revision in Players to enable sheet actions.</p>:null}
  </>;
}
