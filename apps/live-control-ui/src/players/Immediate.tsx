import {useEffect,useRef,useState} from "react";
import {createPortal} from "react-dom";
import type {Casting} from "../combat/AttackCast";
import type {CombatEntity,CombatEncounterDraft} from "../combat/combatTypes";
import type {View} from "./Inventory";
import {attackDefinition,ItemAction,ItemHost,useItemDialog,type Direction} from "./ItemAction";

type Grant={
  grant:string;name:string;hold:string|null;remaining:number|null;action:string|null;
  resource:null|{capacity:number;sides:number;units:number};signal:string[]|null;advantage:boolean;
  choices:{actor:string;hold:string|null}[];
};
type Loadout=View&{rider?:string};
export type Projection={status:"directions";grants:Grant[]}|{status:"loadout";view:Loadout};
export type Decline={actor:string;cast:string;direction:Direction;decline:true};
type Props={actor:CombatEntity;draft:CombatEncounterDraft;casting?:Casting};
type Context=Props&{casting:Casting;read:NonNullable<Casting["directions"]>};

export function ImmediateActions({actor,draft,casting}:Props){
  if(!casting?.directions||actor.defeated||actor.waiting_to_enter||typeof actor.hp!=="number"||actor.hp<=0)return null;
  return <Offers key={JSON.stringify([casting.key,actor.id])} actor={actor} draft={draft} casting={casting} read={casting.directions}/>;
}

function Offers(props:Context){
  const {actor,read}=props;
  const [grants,show]=useState<Grant[]>([]);
  const [open,select]=useState<{grant:Grant;origin:HTMLButtonElement}>();
  const [retry,again]=useState(0),[failed,fail]=useState(false);
  useEffect(()=>{
    let current=true;
    fail(false);
    void read(actor.id).then(reply=>{
      if(reply.status!=="directions")throw Error();
      if(current)show(reply.grants);
    }).catch(()=>{if(current)fail(true)});
    return ()=>{current=false};
    // The component key scopes each read to the saved revision and participant.
  },[retry]);
  if(failed)return <small>Couldn’t check maneuvers. <button type="button" onClick={()=>again(retry+1)}>Retry</button></small>;
  return <>
    {grants.map(g=>{
      const hold=g.hold||(!g.choices.length?"No other eligible player sheet":null);
      return <div className="sheet-strike immediate-row" key={g.grant}>
        <div><b>{g.name}</b><span>{hold??price(g)}</span></div>
        {!hold&&<button type="button" className="item-verb" onClick={e=>select({grant:g,origin:e.currentTarget})}>Direct</button>}
      </div>;
    })}
    {open&&<Choose {...props} {...open} close={()=>select(undefined)}/>}
  </>;
}

function price(g:Grant){
  const die=g.resource;
  return [g.action??"Replace 1 attack",die&&die.units+"d"+die.sides,g.remaining!==null&&g.remaining+" left",g.advantage&&"Advantage"].filter(Boolean).join(" · ");
}

function Choose({actor,draft,casting,read,grant:g,origin,close}:Context&{grant:Grant;origin:HTMLButtonElement;close:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null);
  useItemDialog(dialog,origin);
  const [who,pick]=useState<CombatEntity>(),[view,load]=useState<Loadout>();
  const [signal,signalBy]=useState<string>(),[remaining,count]=useState<number>();
  const [error,warn]=useState(""),[sending,wait]=useState(false);
  const lock=useRef(false),id=useRef(0),receipt=useRef<Decline|null>(null);
  const [pending,uncertain]=useState(false);
  const team=(a:CombatEntity)=>a.team!=="neutral"&&actor.team!=="neutral"&&(a.team==="enemy")===(actor.team==="enemy");
  const choices=g.choices.flatMap(c=>draft.entities.filter(a=>a.id===c.actor).map(a=>({a,hold:c.hold})));
  async function choose(a:CombatEntity){
    const n=++id.current;
    pick(a);load(undefined);warn("");
    try{
      const result=await read(actor.id,a.id);
      if(result.status!=="loadout")throw Error("Reopen to check weapons.");
      if(id.current===n)load(result.view);
    }catch(e){if(id.current===n)warn(e instanceof Error?e.message:"Check the selected sheet.")}
  }
  const direction={owner:actor.id,grant:g.grant,remaining,signal};
  const opening=g.resource&&g.remaining===null?g.resource:null;
  const validDice=!opening||(remaining!==undefined&&Number.isInteger(remaining)&&remaining>=opening.units&&remaining<=opening.capacity);
  const ready=validDice&&(!g.signal||!!signal);
  async function decline(){
    if(!who||!ready||lock.current)return;
    lock.current=true;wait(true);warn("");
    receipt.current??={actor:who.id,cast:crypto.randomUUID(),direction,decline:true};
    try{
      const result=await casting.send(receipt.current);
      if(result.status!=="saved")throw Error("Check the turn and try again.");
      close();
    }catch(e){uncertain(true);warn(e instanceof Error?e.message:"Reopen to check the turn.")}
    finally{lock.current=false;wait(false)}
  }
  const weapons=view?.items.filter(i=>attackDefinition(i,view))??[];
  return createPortal(<dialog aria-label={g.name} className="combat-effects attack-wizard item-wizard" ref={dialog}
    onCancel={e=>{e.preventDefault();e.stopPropagation();if(!sending)close()}}>
    <header><div><strong>{g.name}</strong><div>{actor.name} · {price(g)}</div></div>
      <button type="button" aria-label="Cancel direction" disabled={sending} onClick={close}>×</button></header>
    <fieldset disabled={sending||pending}>
      {opening&&<label>Dice left before use <input type="number" min={opening.units} max={opening.capacity} required
        onChange={e=>count(e.target.valueAsNumber)}/> of {opening.capacity}</label>}
      {!who?<div className="item-targets">
        <small>{g.signal?"Choose a willing creature":"Choose an ally"} · 1 Reaction</small>
        {[true,false].map(friendly=>{
          const group=choices.filter(c=>team(c.a)===friendly);
          return group.length>0&&<details open={friendly||!choices.some(c=>team(c.a))} key={String(friendly)}>
            <summary>{friendly?"Allies":"Others"} · {group.length}</summary>
            {group.map(({a,hold})=><button type="button" key={a.id} disabled={!!hold} onClick={()=>void choose(a)}>
              <span>{a.name}</span><small>{hold??"Ready"}</small></button>)}
          </details>;
        })}
      </div>:<>
        <div className="immediate-row"><button type="button" onClick={()=>{++id.current;pick(undefined);signalBy(undefined);warn("")}}>‹ {who.name}</button>
          {g.signal?.map(s=><button type="button" aria-pressed={signal===s} key={s} onClick={()=>signalBy(s)}>{s==="see"?"Sees":"Hears"} {actor.name.split(" ")[0]}</button>)}</div>
        {!ready?<small>{!validDice?"Enter the available dice.":"Choose how the direction reaches them."}</small>:
          !view?!error&&<small role="status">Checking weapons…</small>:
          <ItemHost.Provider value={{draft,actor:who,casting,direction,advantage:g.advantage,rider:view.rider}}>
            <small>Use {who.name}’s Reaction</small>
            {weapons.length===0&&<div>No ready weapons on this sheet.</div>}
            {weapons.map(item=><div key={item.key} className="immediate-row">
              <span>{item.name} <small>{item.recognition?.attack}</small></span>
              <ItemAction item={item} view={view} compact/>
            </div>)}
          </ItemHost.Provider>}
      </>}
    </fieldset>
    {error&&<div role="alert">{error} {!pending&&who&&<button type="button" onClick={()=>void choose(who)}>Retry</button>}</div>}
    {who&&ready&&<div className="immediate-row"><small>Decline spends only {g.action??"1 attack and the die"}.</small>
      <button type="button" disabled={sending} onClick={()=>void decline()}>{pending?"Retry decline":"Decline"}</button></div>}
  </dialog>,document.body);
}
