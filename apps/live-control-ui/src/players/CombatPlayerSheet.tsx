import {AttackCast,type Casting,type Offer} from '../combat/AttackCast';
import {StagedCast} from '../combat/StagedCast';
import type {SaveCard,Spend} from '../combat/stagedSave';
import {stagedOffer} from './api';
import {Spells} from './Spells';
import {companion,readCharacter,type Capability,type SavedReading} from './api';
import {SummonAction,type ActionProps} from "../combat/SummonAction";
import {useEffect,useRef,useState} from "react";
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
  const version=reading?.interpretation.review==='accepted'?reading.interpretation.version:undefined;
  const key=JSON.stringify([props.casting?.key,props.actor.id,version]);
  const [offers,setOffers]=useState<{key:string;rows:Offer[]|null}>();
  const request=props.casting?.offers;
  const ask=useRef(request);
  ask.current=request;
  useEffect(()=>{
    let current=true;
    if(version&&ask.current)void ask.current(props.actor.id,version).then(rows=>{
      if(current)setOffers({key,rows});
    }).catch(()=>{if(current)setOffers({key,rows:null})});
    return ()=>{current=false};
  },[key,version,props.actor.id]);
  const rows=offers?.key===key?offers.rows:undefined;
  return <>
    {live&&<div className="pc-line">{live.pool.label} · Level {live.pool.level} <b>{live.remaining??'?'}/{live.pool.capacity} slots</b></div>}
    {saved!==undefined&&<Spells reading={reading} raw={record.sheet.spellcasting}
      description={id=>live?.occurrence===id?live.description:undefined}
      action={id=>{
        const row=rows?.find(r=>r.occurrence===id);
        if(row?.state==='hold')return {note:<p>Check {row.reason}.</p>};
        if(row&&row.state!=='facts'&&props.casting&&reading)return {trigger:inspecting=><AttackCast state={row.state} inspecting={inspecting} paid={row.paid} key={props.casting!.key} casting={props.casting!}
          actor={props.actor} draft={props.draft} close={props.close} name={row.name}
          version={reading.interpretation.version} occurrence={id}/>};
        if(live&&live.occurrence===id&&props.spend)return {form:dismiss=>
          <StagedCast {...props} spend={props.spend!} card={live} dismiss={dismiss}/>};
        if(!bound||bound.occurrence!==id){
          if(rows&&props.casting)return {note:<p>{row?.reason??'Reference only · track manually.'}</p>};
          return;
        }
        if('gaps' in bound)return {note:<p>Check {Object.keys(bound.gaps).join(', ')} in Players.</p>};
        return {form:dismiss=><SummonAction {...props} offer={bound} dismiss={dismiss}/>};
      }}/>}
    {failed||rows===null?<p role="alert">Sheet actions unavailable. Reopen to retry.</p>:
      !version&&saved!==undefined?<p>Review this revision in Players to enable sheet actions.</p>:null}
  </>;
}
