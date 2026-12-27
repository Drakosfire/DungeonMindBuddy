import {useLayoutEffect,useReducer,useRef,useState} from 'react';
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
  adopt:(next:AnyCombatRecord)=>void, warn:(message:string)=>void, invalidated?:AnyCombatRecord) {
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
    if(base && invalidated===base)pending.current++;
  },[base,invalidated]);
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
  },[base,blocked,signal,invalidated]);
}

// Keep listening during the GET and while recovery acquires its lock.
// Child layout effects subscribe before this parent hands off the snapshot.
export function useCombatOpening(world:string|null, mounted:AnyCombatRecord|null) {
  const [invalidated,setInvalidated]=useState<AnyCombatRecord>();
  const opening=useRef<{record?:AnyCombatRecord;changed:boolean;stop:()=>void}|null>(null);
  useLayoutEffect(()=>()=>{opening.current?.stop();opening.current=null;},[world]);
  useLayoutEffect(()=>{
    const current=opening.current;
    if(!mounted || current?.record!==mounted)return;
    current.stop();
    opening.current=null;
    if(current.changed)setInvalidated(mounted);
  },[mounted]);
  async function openCombatSnapshot(...args:Parameters<typeof getAnyWorldCombatEncounter>) {
    const [owner,id,run]=args;
    opening.current?.stop();
    opening.current=null;
    if(run)return getAnyWorldCombatEncounter(...args);
    const current:NonNullable<(typeof opening)["current"]> = {
      changed:false,stop:watchDocumentReceipts(owner,combatNoteKey(id),()=>{current.changed=true;})
    };
    opening.current=current;
    try {
      current.record=await getAnyWorldCombatEncounter(...args);
      return current.record;
    } catch(error) {
      current.stop();
      throw error;
    }
  }
  return {openCombatSnapshot,invalidated};
}
