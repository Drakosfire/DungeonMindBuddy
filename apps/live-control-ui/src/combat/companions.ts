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
