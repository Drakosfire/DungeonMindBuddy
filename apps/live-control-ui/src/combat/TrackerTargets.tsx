import {ArmorValue} from './DerivedArmor';
import {createContext, type RefObject} from 'react';
import type {CombatEntity} from './combatTypes';

export type Targeting = {
  eligible: string[];
  targets: string[];
  limit: number;
  choose: (id:string,add:boolean)=>void;
  cancel: ()=>void;
  busy: boolean;
  area?: boolean;
};
export const TrackerTargets=createContext<{
  host: RefObject<HTMLDivElement|null>;
  sheet: RefObject<HTMLDialogElement|null>;
  set: (value:Targeting|null)=>void;
}|null>(null);

export function TargetRow({entity:e,mode:m,hidden}:{entity:CombatEntity;mode:Targeting;hidden:boolean}){
  const count=m.targets.filter(id=>id===e.id).length;
  const eligible=m.eligible.includes(e.id)&&!e.defeated&&!e.waiting_to_enter;
  const full=m.targets.length>=m.limit;
  const disabled=m.busy||!eligible||(full&&!count&&m.limit>1);
  function pick(){
    if(!disabled)m.choose(e.id,!((m.area||full)&&count));
  }
  return <tr hidden={hidden} className="tracker-pick" data-selected={!!count} data-eligible={eligible}
    onClick={pick}>
    <td colSpan={8}>
      <div>
        <button type="button" disabled={disabled} aria-pressed={!!count}
          aria-label={'Target '+e.name} onClick={event=>{event.stopPropagation();pick()}}>
          <span aria-hidden="true">{!eligible?'—':count?'✓':'◎'}</span>
          <small>{e.init??'–'}</small><strong>{e.companion?'↳ ':''}{e.name}</strong>
          <span>AC <ArmorValue entity={e}/></span><span>HP {e.hp??'?'}/{e.max_hp??'?'}</span>
          <span>{!eligible?'Unavailable':count?m.area?'Selected':'×'+count:full&&m.limit>1?'':'＋'}</span>
        </button>
        {!m.area&&count>0&&m.limit>1&&<button type="button" disabled={m.busy} aria-label={'Remove attack from '+e.name}
          onClick={event=>{event.stopPropagation();m.choose(e.id,false)}}>−</button>}
      </div>
    </td>
  </tr>;
}
