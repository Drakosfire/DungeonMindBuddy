import {useEffect,useState} from "react";
import type {CombatEntity} from "../combat/combatTypes";
import {roster,message,type Catalog,type Snapshot} from "./api";

export function playerActor(record:Snapshot, nativeWorld:string):CombatEntity {
  const p=record.sheet;
  return {
    id:crypto.randomUUID(),name:p.name.slice(0,160).trim(),order:1,team:"pc",source:"manual",
    hp:p.current_hp??p.max_hp,max_hp:p.max_hp,ac:p.ac,init:null,temp_hp:0,defeated:false,
    conditions:[],tags:[],notes:"",statblock_path:null,statblock_artifact_id:null,
    statblock_title:null,corpus_fingerprint:null,world_identity:null,mechanics_snapshot:null,provenance:[],
    player_sheet:{native_world_id:nativeWorld,pc_id:record.pc_id,revision:record.revision,
      operation_id:record.operation_id,initiative_bonus:p.initiative},
  };
}

export function handoff(world:string){
  const query=new URLSearchParams(window.location.search);
  return query.get("world")===world?query.get("playerSheet"):null;
}

export function CombatPlayers({world,disabled,add}:{world:string;disabled:boolean;add:(p:CombatEntity)=>string|void}){
  const target=handoff(world);
  const [catalog,set]=useState<Catalog>(),[key,pick]=useState(target??"");
  const [status,say]=useState(""),[busy,work]=useState(false);
  const selected=catalog?.sheets.find(s=>s.operation_id===key);
  async function load(){
    work(true);say("");set(undefined);
    try{
      const result=await roster(world);set(result);
      if(!result.sheets.length)say("Add a character in Players first.");
      else if(target&&!result.sheets.some(s=>s.operation_id===target))say("That sheet has changed. Choose the current version.");
    }catch(e){say(message(e));}finally{work(false);}
  }
  useEffect(()=>{if(target)void load();},[target,world]);
  return <section aria-label="Player characters" className="pc-combat">
    <button type="button" disabled={disabled||busy} onClick={load}>{busy?"Loading…":catalog?"Refresh players":"Choose a player"}</button>
    {catalog&&catalog.sheets.length>0&&<label>Player character
      <select disabled={disabled} value={selected?key:""} onChange={e=>{pick(e.target.value);say("");}}>
        <option value="">Choose a character</option>
        {catalog.sheets.map(s=><option key={s.operation_id} value={s.operation_id}>{s.sheet.name}{s.sheet.level==null?"":" · Level "+s.sheet.level} · v{s.revision}</option>)}
      </select></label>}
    {selected&&catalog&&<>
      <span>AC {selected.sheet.ac??"—"} · HP {selected.sheet.current_hp??selected.sheet.max_hp??"—"} / {selected.sheet.max_hp??"—"} · Initiative bonus {selected.sheet.initiative??"—"}</span>
      <button type="button" disabled={disabled} onClick={()=>{
        const refusal=add(playerActor(selected,catalog.native_world_id));
        if(refusal)say(refusal);else{say(selected.sheet.name+" added. Save the encounter to keep changes.");pick("");}
      }}>Add player to draft</button>
    </>}
    {status&&<span role="status">{status}</span>}
  </section>;
}
