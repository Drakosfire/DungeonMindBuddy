import {actorLabel} from './actorLabel';
import catalog from './saveCatalog.json';
import type {CombatEncounterDraft} from './combatTypes';

// Only a shared slot address records the level spent. Independent pools
// can change level with advancement. Never infer it from today's sheet.
export function slotSpendSummary(pool: string) {
  const shared = /^slot:([1-9][0-9]*)$/.exec(pool);
  return shared ? `Spent 1 level ${shared[1]} slot` : 'Spent 1 slot';
}

// Compare the same revision as Undo. Old receipts survive catalog rotation.
export function castSummary(draft:CombatEncounterDraft){
  const last=draft.last_cast!;
  if(last.ability)return last.ability;
  const adjustment=draft.expenditures?.find(e=>e.event===last.cast&&!e.voided&&e.operation?.startsWith("adjust "));
  if(last.item_pc&&adjustment?.operation)return adjustment.operation.slice(7)+" · "+last.damage+" damage";
  const timed=catalog.timed.find(row=>row.program===last.artifact);
  if(timed)return timed.name;
  if(catalog.temporary.some(row=>row.program===last.artifact)){
    const caster=draft.entities.find(row=>last.before?.[row.id]);
    return caster?caster.temp_hp+' temporary HP':'Temporary HP';
  }
  const saved=catalog.rows.find(row=>row.program===last.artifact&&row.save.on_failure&&!row.type);
  if(saved)return saved.name;
  const restored=draft.entities.reduce((sum,row)=>{
    const prior=last.before?.[row.id]?.hp;
    return sum+(typeof prior==='number'&&typeof row.hp==='number'?Math.max(0,row.hp-prior):0);
  },0);
  const cleared=catalog.recovery.find(row=>row.program===last.artifact&&row.removal);
  if(cleared)return cleared.name+(restored?' · '+restored+' HP restored':'');
  return restored>0||catalog.recovery.some(row=>row.program===last.artifact)?restored+' HP restored':last.damage+' damage';
}

// The same current-revision guard as Undo applies. Retain separate rolls.
export function damageBreakdown(draft:CombatEncounterDraft){
  const last=draft.last_cast;
  if(!last?.impacts?.length||last.undone)return undefined;
  const name=(id:string)=>actorLabel(draft,id)??'Unknown creature';
  return last.impacts.map(row=>name(row.source)+' → '+name(row.target)+' · '+row.taken+' damage').join('\n');
}
