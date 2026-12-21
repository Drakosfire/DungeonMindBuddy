import type {CombatEncounterDraft,CombatEntity} from './combatTypes';

export function detachChildren(rows:CombatEntity[],id:string){
  return rows.map(row=>{
    if(row.companion?.controller_id!==id)return row;
    const detached={...row};
    delete detached.companion;
    return detached;
  });
}

// Store adjacency in the encounter's real order, never a second display-only queue.
export function groupCompanions(draft:CombatEncounterDraft){
  const rows=draft.entities;
  const followers=new Map<string,CombatEntity[]>();
  for(const row of rows){
    if(row.companion?.initiative!=='after')continue;
    const id=row.companion.controller_id;
    if(!followers.has(id))followers.set(id,[]);
    followers.get(id)!.push(row);
  }
  if(!followers.size)return draft;
  const ordered=rows.filter(row=>row.companion?.initiative!=='after')
    .flatMap(row=>[row,...followers.get(row.id)??[]]);
  if(ordered.length!==rows.length)throw Error('Choose an available controller first.');
  if(ordered.every((row,i)=>row===rows[i]))return draft;
  return {...draft,entities:ordered.map((row,i)=>({...row,order:i+1}))};
}

import {isCombatantInAction} from './combatTurn';
import {expiredIds} from './effectResolution';

export function moveNeighbor(rows:CombatEntity[],actor:CombatEntity,direction:'earlier'|'later'){
  if(!isCombatantInAction(actor))return;
  const parent=(row:CombatEntity)=>row.companion?.initiative==='after'?row.companion.controller_id:null;
  const peers=rows.filter(row=>isCombatantInAction(row)&&parent(row)===parent(actor));
  const index=peers.findIndex(row=>row.id===actor.id);
  return index<0?undefined:peers[index+(direction==='earlier'?-1:1)];
}

export function linkSummons(draft:CombatEncounterDraft,controller:string,effectId:string,ids:string[]){
  const state=draft.effects;
  const effect=state?.active.find(item=>item.id===effectId&&item.source_id===controller);
  if(!state||!effect||expiredIds(state.active).has(effectId))throw Error('Choose a current summoning effect.');
  return {...draft,effects:{...state,active:state.active.map(item=>item===effect?
    {...item,summon_ids:[...new Set([...item.summon_ids,...ids])]}:item)}};
}

// Removal repairs the selection, never simulates a turn or erases the history of the summon.
export function removeParticipant(current:CombatEncounterDraft,entityId:string):CombatEncounterDraft {
  const index=current.entities.findIndex(row=>row.id===entityId);
  if(index<0)return current;
  const actor=current.entities[index];
  const successor=[...current.entities.slice(index+1),...current.entities.slice(0,index)]
    .find(isCombatantInAction)?.id??null;
  const effects=current.effects;
  if(effects?.active.some(item=>item.source_id===entityId||item.target_ids.includes(entityId)))
    throw Error('End effects involving this creature before removing it.');
  const linked=effects&&(effects.review_summons.includes(entityId)||effects.active.some(item=>item.summon_ids.includes(entityId)));
  return {
    ...current,
    ...(linked?{effects:{...effects,review_summons:effects.review_summons.filter(id=>id!==entityId),
      active:effects.active.map(item=>({...item,summon_ids:item.summon_ids.filter(id=>id!==entityId)}))}}:{}),
    entities:detachChildren(current.entities,entityId).filter(row=>row.id!==entityId)
      .map((row,i)=>({...row,order:i+1})),
    groups:current.groups.flatMap(group=>{
      const member_ids=group.member_ids.filter(id=>id!==entityId);
      return member_ids.length?[{...group,member_ids}]:[];
    }),
    active_turn_entity_id:current.active_turn_entity_id===entityId?successor:current.active_turn_entity_id,
    round_start_entity_id:current.round_start_entity_id===entityId?
      (actor.companion||current.entities.some(row=>row.companion?.controller_id===entityId)?successor:null):current.round_start_entity_id,
  };
}
