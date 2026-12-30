import {PreparedActor} from "../combat/preparedTurn";
import {pinnedPaper,cell,useSource,type Cell,type Paper} from "../combat/encounterSources";
import {ItemHost} from "./ItemAction";
import {AttackCast,type Casting,type Offer} from '../combat/AttackCast';
import {StagedCast} from '../combat/StagedCast';
import type {SaveCard,Spend} from '../combat/stagedSave';
import {stagedOffer} from './api';
import {Spells} from './Spells';
import {companion,type Capability,type SavedReading} from './api';
import {SummonAction,type ActionProps} from "../combat/SummonAction";
import {useContext,useEffect,useRef,useState} from "react";
import type {CombatEntity} from "../combat/combatTypes";
import {type Catalog,type Snapshot} from "./api";
import {CharacterSheet} from "./SheetView";
import "./players.css";

import type {Allowances} from "./AllowanceBar";
type Pin=NonNullable<CombatEntity["player_sheet"]>;
type Props={paper?:Cell<Paper>;turnPending?:boolean;commands?:React.ReactNode;casting?:Casting;spend?:Spend;world:string;pin:Pin}&ActionProps;
export function CombatPlayerSheet(props:Props){
  return <Pinned key={JSON.stringify([props.world,props.pin,props.actor.id])} {...props}/>;
}
function Pinned({world,pin,paper,commands,turnPending,...action}:Props){
  const [local]=useState(()=>cell(()=>pinnedPaper(world,pin)));
  const {value:data,error}=useSource(paper??local);
  const [turn,setTurn]=useState<{key?:string;value:Allowances}>();
  const prepared=useContext(PreparedActor);
  const initial=prepared?.inventory.peek()?.economy??prepared?.actions?.peek()?.economy??prepared?.balance?.peek();
  const key=JSON.stringify([action.casting?.key,prepared?.scope]);
  return <div className="pc combat-player">
    <ItemHost.Provider value={{...action,publish:value=>setTurn({key,value})}}>
      {data?<CharacterSheet turnPending={turnPending} commands={commands} world={world} {...data} combatSpells={reading=>
        <CombatSpells turn={turnPending?undefined:turn?.key===key?turn?.value:initial} {...action} world={world} {...data} reading={reading}/>}/>:
        <CharacterSheet opening={action.actor.name} unavailable={!!error} commands={commands}/>}
    </ItemHost.Provider>
  </div>;
}

type SpellProps=ActionProps&{turn?:Allowances;casting?:Casting;spend?:Spend;world:string;catalog:Catalog;record:Snapshot;reading?:SavedReading["reading"]};
function CombatSpells(props:SpellProps){
  const target=useRef<HTMLDivElement>(null);
  const [visible,show]=useState(typeof IntersectionObserver==="undefined");
  useEffect(()=>{
    if(visible||!target.current)return;
    const observer=new IntersectionObserver(entries=>{
      if(entries.some(entry=>entry.isIntersecting))show(true);
    });
    observer.observe(target.current);
    return ()=>observer.disconnect();
  },[visible]);
  // Keep the spell list and the Magic jump available immediately. Add controls
  // in place, preserving any spell the reader has already opened.
  return <div ref={target} onFocusCapture={()=>show(true)} onPointerDown={()=>show(true)}>
    <SpellOffers {...props} visible={visible}/>
  </div>;
}
function SpellOffers(props:SpellProps&{visible:boolean}){
  const {world,catalog,record,reading,visible}=props;
  const prepared=useContext(PreparedActor);
  const [result,offer]=useState<Capability|undefined>(()=>prepared?.summon.peek());
  const [card,update]=useState<SaveCard|null>(()=>(prepared?.pool?.peek())||null);
  const supported=!!props.spend;
  const [failed,fail]=useState(false);
  const [owner,replace]=useState(prepared?.scope);
  if(owner!==prepared?.scope){
    replace(prepared?.scope);
    offer(prepared?.summon.peek());
    update(prepared?.pool?.peek()??null);
    fail(false);
  }
  useEffect(()=>{
    if(!reading){offer(undefined);update(null);fail(false);return;}
    if(!visible)return;
    const controller=new AbortController();
    const {signal}=controller;
    if(supported)void (prepared?.pool?prepared.pool.read():stagedOffer(world,catalog,record,signal)).then(value=>{
      if(!signal.aborted)update(value);
    }).catch(()=>{if(!signal.aborted)fail(true);});
    void (prepared?prepared.summon.read():companion(world,catalog,record,signal)).then(data=>{
      if(!signal.aborted)offer(data);
    }).catch(()=>{if(!signal.aborted)fail(true);});
    return ()=>controller.abort();
  },[world,catalog,record,supported,visible,reading,prepared?.scope]);
  const bound=result&&'occurrence' in result&&reading?.interpretation.review==='accepted'&&
    reading.interpretation.version===result.version?result:null;
  const live=reading?.interpretation.review==='accepted'&&card?.version===reading.interpretation.version?card:null;
  const version=reading?.interpretation.review==='accepted'?reading.interpretation.version:undefined;
  const key=JSON.stringify([props.casting?.key,props.actor.id,version,prepared?.scope]);
  const [offers,setOffers]=useState<{key:string;rows:Offer[]|null}>();
  const request=props.casting?.offers;
  const ask=useRef(request);
  ask.current=request;
  useEffect(()=>{
    let current=true;
    if(!version)setOffers(undefined);
    else if(visible&&ask.current){
      const read=prepared?.spells?prepared.spells.read().then(reply=>{
        if(reply.version!==version)throw Error("Reading changed");
        return reply.rows;
      }):ask.current(props.actor.id,version);
      void read.then(rows=>{
        if(current)setOffers({key,rows});
      }).catch(()=>{if(current)setOffers({key,rows:null})});
    }
    return ()=>{current=false};
  },[key,version,props.actor.id,visible]);
  const ready=prepared?.spells?.peek();
  const rows=offers?.key===key?offers.rows:ready&&ready.version===version?ready.rows:undefined;
  return <>
    <Spells record={record} reading={reading} raw={record.sheet.spellcasting} combat
      balance={live&&<small>{live.pool.label} · Level {live.pool.level} <b>{live.remaining??'?'}/{live.pool.capacity} slots</b></small>}
      description={id=>live?.occurrence===id?live.description:undefined}
      action={id=>{
        const row=rows?.find(r=>r.occurrence===id);
        if(row?.state==='hold'&&!row.paid)return {note:<p>{row.reason?.endsWith(".")?row.reason:"Check "+row.reason+"."}</p>};
        if(row&&row.state!=='facts'&&props.casting&&reading)return {trigger:inspecting=><AttackCast held={row.held} state={row.state} inspecting={inspecting} paid={row.paid} key={props.casting!.key} casting={props.casting!}
          actor={props.actor} draft={props.draft} close={props.close} name={row.name}
          version={reading.interpretation.version} occurrence={id}/>};
        const cost=live?.occurrence===id?"paid":bound?.occurrence===id?"magic":undefined;
        const hold=cost&&props.casting?.allowances?
          props.turn?props.turn[cost]??undefined:"Checking turn…":undefined;
        if(hold&&cost==="magic")return {note:<p>{hold}</p>};
        if(live&&live.occurrence===id&&props.spend)return {label:hold?"Slots":undefined,form:dismiss=>
          <StagedCast {...props} hold={hold} spend={props.spend!} card={live} dismiss={dismiss}/>};
        if(!bound||bound.occurrence!==id){
          if(rows&&props.casting)return {note:<p>{row?.reason??'No direct cast from this entry.'}</p>};
          return;
        }
        if('gaps' in bound)return {note:<p>Check {Object.keys(bound.gaps).join(', ')} in Players.</p>};
        return {form:dismiss=><SummonAction {...props} offer={bound} dismiss={dismiss}/>};
      }}/>
    {visible&&version&&request&&!rows&&!failed&&rows!==null&&<small className="sr-only" role="status">Checking spells…</small>}
    {!reading?null:failed||rows===null?<p role="alert">Sheet actions unavailable. Reopen to retry.</p>:
      !version?<p>Review this revision in Players to enable sheet actions.</p>:null}
  </>;
}
