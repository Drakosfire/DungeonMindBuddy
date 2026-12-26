import {useLayoutEffect,useReducer,useRef} from 'react';
import {combatNoteKey,watchDocumentReceipts} from '../agentInteraction/documentReceipt';
import type {AnyCombatRecord} from './ManualCombatTypes';
import {getAnyWorldCombatEncounter} from './combatApi';
import {combatDraftEqual} from './combatRecovery';

function withoutNotes({draft}:AnyCombatRecord) {
  return {...draft,entities:draft.entities.map(({notes,...rest})=>rest)};
}

// A receipt invalidates the encounter revision. Fetch its authoritative
// value only when clean, and never adopt unrelated roster changes here.
export function useCombatNoteRefresh(base:AnyCombatRecord|null, blocked:boolean,
  adopt:(next:AnyCombatRecord)=>void, warn:(message:string)=>void) {
  const callbacks=useRef({adopt,warn});
  useLayoutEffect(()=>{callbacks.current={adopt,warn};});
  const pending=useRef(0);
  const [signal,notify]=useReducer((n:number)=>n+1,0);
  const world=base?.world_id,id=base?.encounter_id;
  useLayoutEffect(()=>{
    pending.current=0;
    if(world && id) return watchDocumentReceipts(world,combatNoteKey(id),()=>{
      pending.current++;
      notify();
    });
  },[world,id]);
  useLayoutEffect(()=>{
    if(!base || blocked || !pending.current)return;
    const ticket=pending.current;
    let active=true;
    function take() {
      if(!active || pending.current!==ticket)return false;
      pending.current=0;
      return true;
    }
    const stale='Reload the encounter to check the latest saved notes.';
    void getAnyWorldCombatEncounter(base.world_id,base.encounter_id).then(next=>{
      if(!take() || next.revision===base.revision)return;
      if(next.revision>base.revision && next.world_id===base.world_id && next.encounter_id===base.encounter_id &&
        next.ruleset_digest===base.ruleset_digest && combatDraftEqual(next.ruleset,base.ruleset) &&
        combatDraftEqual(withoutNotes(next),withoutNotes(base))) callbacks.current.adopt(next);
      else callbacks.current.warn(stale);
    },()=>{if(take())callbacks.current.warn(stale);});
    return ()=>{active=false;};
  },[base,blocked,signal]);
}

// The editor cannot listen until its initial snapshot is available.
export async function openCombatSnapshot(...args:Parameters<typeof getAnyWorldCombatEncounter>) {
  const [world,id,run]=args;
  if(run)return getAnyWorldCombatEncounter(...args);
  let changed=false;
  const stop=watchDocumentReceipts(world,combatNoteKey(id),()=>{changed=true;});
  try {
    const first=await getAnyWorldCombatEncounter(...args);
    if(!changed)return first;
    changed=false;
    const latest=await getAnyWorldCombatEncounter(...args);
    if(changed)throw new Error('Notes changed again while opening. Reopen the encounter.');
    return latest;
  } finally {stop();}
}
