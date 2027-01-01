import {createContext,useContext,useEffect,useRef,useState,type ReactNode} from 'react';
import {castDecision} from './combatApi';
import type {CombatEncounterDraft,CombatEntity} from './combatTypes';

type Projection={recorded:number;effective:number;applied:{id:string;operator:'add'|'minimum';value:number}[]};
type Adjustments={armor_class?:number;saving_throw?:number;ability_check?:number;stale?:boolean};
type Status=Record<string,Adjustments>;
type View={refresh:()=>void;equipment?:Status;rows:Record<string,Projection>;draft:CombatEncounterDraft;error:boolean};
const Armor=createContext<View|null>(null);

// Only the saved revision supplies grants. Hide obsolete totals during edits.
export function ArmorProvider({world,id,revision,draft,dirty,children}:{
 world?:string|null;id:string;revision:number;draft:CombatEncounterDraft|null|undefined;dirty:boolean;children:ReactNode
}){
 const [generation,refresh]=useState(0);
 const active=draft&&(draft.entities.some(row=>hasEquipment(draft,row.id))||draft.effects?.active.some(e=>(e.roll_grant?.armor||e.activation?.kind==="armor")));
 const key=active&&world&&!dirty?JSON.stringify([world,id,revision,generation]):'';
 const [result,set]=useState<{key:string;equipment?:Status;rows:View['rows'];error:boolean}>();
 useEffect(()=>{
   if(!world||!key)return;
   let live=true;
   void castDecision(world,id,revision,{armor:true}).then(raw=>{
     const reply=raw as unknown as {status:string;equipment?:Status;projections:View['rows']};
     if(reply.status!=='armor'||!reply.projections)throw Error('Missing AC');
     if(live)set({key,rows:reply.projections,equipment:reply.equipment,error:false});
   }).catch(()=>{if(live)set({key,rows:{},error:true})});
   return ()=>{live=false};
 },[world,id,revision,key]);
 const current=result?.key===key?result:undefined;
 return <Armor.Provider value={active&&draft?{draft,refresh:()=>refresh(n=>n+1),equipment:current?.equipment,rows:current?.rows??{},error:!!current?.error||!world}:null}>{children}</Armor.Provider>;
}

export function hasEquipment(draft:CombatEncounterDraft,actor:string){
 const event=draft.mechanical_changes?.slice().reverse().find(e=>!e.undone&&e.source==='equipment.observation'&&e.subject===actor);
 return !!event?.result.observation;
}

export function useRefreshEquipment(){
 return useContext(Armor)?.refresh;
}

export function useEquipment(actor:string){
 const context=useContext(Armor);
 if(!context||!hasEquipment(context.draft,actor))return;
 return context.error?{stale:true}:context.equipment?.[actor];
}

export function EquipmentHint({actor,check}:{actor:string;check?:boolean}){
 const value=useEquipment(actor);
 if(value?.stale)return <small style={{color:"inherit"}}>Recheck equipment in Inventory.</small>;
 const amount=check?value?.ability_check:value?.saving_throw;
 return amount?<small style={{color:"inherit"}}>Use the sheet bonus. Equipment adds +{amount}.</small>:null;
}

export function ArmorValue({entity,children}:{entity:CombatEntity;children?:ReactNode}){
 const context=useContext(Armor);
 const ref=useRef<HTMLDialogElement>(null);
 const grants=context?.draft.effects?.active.filter(e=>(e.roll_grant?.armor||e.activation?.kind==="armor")&&e.target_ids.includes(entity.id));
 const status=useEquipment(entity.id);
 const equipped=context&&hasEquipment(context.draft,entity.id);
 if(!grants?.length&&(!equipped||(status&&!status.stale&&status.armor_class==null)))return <>{children??entity.ac??'?'}</>;
 const value=context?.rows[entity.id];
 const projected=value&&value.recorded===entity.ac?value:undefined;
 const label=projected?String(projected.effective):status?.stale||context?.error||typeof entity.ac!=='number'?'?':'…';
 if(!children)return <>{label}</>;
 return <>
   <button type="button" className="derived-armor" onClick={()=>ref.current?.showModal()}
     aria-label={'Effective AC for '+entity.name+': '+label} title="View AC and edit recorded value">
     {label}{projected&&projected.effective>projected.recorded?' ↑':''}
   </button>
   <dialog ref={ref} className="armor-detail" aria-label={'Armor Class for '+entity.name}>
     <button type="button" aria-label="Close AC" onClick={()=>ref.current?.close()}>×</button>
     <strong>{entity.name} · AC {label}</strong>
     <label>Recorded AC {children}</label>
     {projected?projected.applied.map(item=><div key={item.id}>
       {item.id.startsWith('equipment:')?'Equipment':grants?.find(e=>e.id===item.id)?.name} {item.operator==='add'?'+':'minimum '}{item.value}
     </div>):<small>{status?.stale?'Recheck or clear equipment in Inventory.':label==='?'?'Check recorded AC or reload the encounter.':'Waiting for saved AC…'}</small>}
   </dialog>
 </>;
}
