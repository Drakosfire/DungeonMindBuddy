import {Spells} from './Spells';
import {companion,readCharacter,type Capability,type SavedReading} from './api';
import {SummonAction,type ActionProps} from "../combat/SummonAction";
import {useEffect,useState} from "react";
import type {CombatEntity} from "../combat/combatTypes";
import {roster,type Catalog,type Snapshot} from "./api";
import {SheetView} from "./SheetView";
import "./players.css";

type Pin=NonNullable<CombatEntity["player_sheet"]>;
type Props={world:string;pin:Pin}&ActionProps;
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

function CombatSpells(props:ActionProps&{world:string;catalog:Catalog;record:Snapshot}){
  const {world,catalog,record}=props;
  const [saved,set]=useState<SavedReading|null>();
  const [result,offer]=useState<Capability>();
  const [failed,fail]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    const {signal}=controller;
    void readCharacter(world,catalog,record,false,signal).then(data=>{
      if(!signal.aborted)set(data);
    }).catch(()=>{if(!signal.aborted){set(null);fail(true);}});
    void companion(world,catalog,record,signal).then(data=>{
      if(!signal.aborted)offer(data);
    }).catch(()=>{if(!signal.aborted)fail(true);});
    return ()=>controller.abort();
  },[world,catalog,record]);
  const reading=saved?.reading;
  const bound=result&&'occurrence' in result&&reading?.interpretation.review==='accepted'&&
    reading.interpretation.version===result.version?result:null;
  return <>
    {saved!==undefined&&<Spells reading={reading} raw={record.sheet.spellcasting}
      action={id=>bound&&bound.occurrence===id?dismiss=>'gaps' in bound?
        <p>Check {Object.keys(bound.gaps).join(', ')} in Players.</p>:
        <SummonAction {...props} offer={bound} dismiss={dismiss}/>:undefined}/>}
    {failed?<p role="alert">Sheet actions unavailable. Reopen to retry.</p>:
      result&&!bound&&saved!==undefined?<p>Review this revision in Players to enable sheet actions.</p>:null}
  </>;
}
