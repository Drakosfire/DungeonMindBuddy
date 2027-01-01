import {Funded,type Funding} from "./Funded";
import {PreparedActor} from "../combat/preparedTurn";
import {useContext,useEffect,useRef,useState} from "react";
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
export type Ability=Pick<Grant,"grant"|"name"|"hold"|"resource"|"remaining"|"action">&{
  manual?:string[];reference?:string;
  effects:{kind:"nonprovoking"|"armor";until:"turn_end"|"next_start"}[];
};
export type Activate={actor:string;cast:string;activate:string;face?:number};
export type TurnOptions={menu?:import("./StandardActions").Menu;economy?:import("./AllowanceBar").Allowances};
export type Projection=({status:"directions";funding?:Funding|null;grants:Grant[];abilities?:Ability[]}&TurnOptions)|{status:"loadout";view:Loadout};
export type Decline={actor:string;cast:string;direction:Direction;decline:true};
type Props={compact?:boolean;onTurn?:(options:TurnOptions)=>void;actor:CombatEntity;draft:CombatEncounterDraft;casting?:Casting};
type Context=Props&{casting:Casting;read:NonNullable<Casting["directions"]>};

export function canInspect(actor:CombatEntity){
  return !actor.defeated&&!actor.waiting_to_enter&&typeof actor.hp==="number"&&actor.hp>0;
}
export function ImmediateActions({actor,draft,casting,onTurn,compact}:Props){
  if(!casting?.directions||!canInspect(actor))return null;
  return <Offers key={JSON.stringify([casting.key,actor.id])} actor={actor} draft={draft} casting={casting} read={casting.directions} onTurn={onTurn} compact={compact}/>;
}

function Offers(props:Context){
  const {actor,read}=props;
  const actorPlan=useContext(PreparedActor);
  const prepared=actorPlan?.id===actor.id?actorPlan.actions:undefined;
  const initial=prepared?.peek();
  const [abilities,update]=useState<Ability[]>(initial?.abilities??[]);
  const [funding,prices]=useState(initial?.funding);
  const [grants,show]=useState<Grant[]>(initial?.grants??[]);
  const [open,select]=useState<{grant:Grant;origin:HTMLButtonElement}>();
  const [resolved,finish]=useState(!!initial);
  const summary=useRef<HTMLElement>(null);
  const [retry,again]=useState(0),[failed,fail]=useState(false);
  useEffect(()=>{
    let current=true;
    if(initial&&!retry){props.onTurn?.(initial);return;}
    fail(false);finish(false);
    void Promise.resolve().then(async()=>{
      if(!current)return;
      const reply=await (prepared?.read()??read(actor.id));
      if(reply.status!=="directions")throw Error();
      if(current){
        finish(true);prices(reply.funding);show(reply.grants);update(reply.abilities??[]);
        props.onTurn?.({menu:reply.menu,economy:reply.economy});
      }
    }).catch(()=>{if(current){fail(true);props.onTurn?.({})}});
    return ()=>{current=false};
    // The component key scopes each read to the saved revision and participant.
  },[retry]);
  const available=props.casting.standard?abilities.filter(a=>a.resource):abilities;
  const count=available.length+grants.length+new Set(funding?.routes.map(r=>r.action)).size;
  const content=failed?<small>Couldn’t check maneuvers. <button type="button" onClick={()=>{summary.current?.focus();again(retry+1)}}>Retry</button></small>:<>
    <Funded view={funding} host={{...props,refresh:()=>{prepared?.clear();prices(null);again(n=>n+1)}}}/>
    <ClassAbilities abilities={available} context={props}/>
    {grants.map(g=>{
      const hold=g.hold||(!g.choices.length?"No other eligible player sheet":null);
      return <div className="sheet-strike immediate-row" key={g.grant}>
        <div><b>{g.name}</b><span>{hold??price(g)}</span></div>
        {!hold&&<button type="button" className="item-verb" onClick={e=>select({grant:g,origin:e.currentTarget})}>Direct</button>}
      </div>;
    })}
    {open&&<Choose {...props} {...open} close={()=>select(undefined)}/>}
  </>;
  if(!props.compact)return content;
  if(!failed&&!count&&funding&&Object.values(funding.accounts).some(a=>a.tier))return content;
  if(!failed&&!count&&!retry)return null;
  return <details className="ability-options">
    <summary ref={summary}>{failed?"Check abilities":resolved?"Abilities · "+count:"Abilities"}</summary>
    {failed||count?content:<small role="status">{resolved?"No extra abilities this turn.":"Checking abilities…"}</small>}
  </details>;
}

function price(g:Grant){
  const die=g.resource;
  return [g.action??"Replace 1 attack",die&&die.units+"d"+die.sides,g.remaining!==null&&g.remaining+" left",g.advantage&&"Advantage"].filter(Boolean).join(" · ");
}

function Choose({actor,draft,casting,read,grant:g,origin,close}:Context&{grant:Grant;origin:HTMLButtonElement;close:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null);
  useItemDialog(dialog,origin);
  const [who,pick]=useState<CombatEntity>(),[view,load]=useState<Loadout>();
  const [signal,signalBy]=useState<string>();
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
  const direction={owner:actor.id,grant:g.grant,signal};
  const ready=!g.signal||!!signal;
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
        {!ready?<small>Choose how the direction reaches them.</small>:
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

export function ClassAbilities({abilities,context}:{abilities:Ability[];context?:Context}){
  if(!abilities.length)return null;
  return <details className="class-abilities" open><summary>Class abilities</summary>
    {abilities.map(g=><Activation key={g.grant} context={context} grant={g}/>)}
  </details>;
}

function Consequences({grant:g}:{grant:Ability}){
  return <>{g.effects.map(e=><div key={e.kind}>
    {e.kind==="armor"?"Add the roll to AC":"Movement won’t provoke opportunity attacks"}
    {e.until==="turn_end"?" this turn.":" until your next turn starts."}
  </div>)}{g.reference&&<small>{g.reference}</small>}</>;
}

function Activation({context,grant:g}:{context?:Context;grant:Ability}){
  const pending=useRef<Activate|null>(null);
  const lock=useRef(false);
  const [sending,wait]=useState(false),[error,warn]=useState("");
  async function direct(){
    if(!context||lock.current||g.hold||g.resource)return;
    lock.current=true;wait(true);warn("");
    pending.current??={actor:context.actor.id,activate:g.grant,cast:crypto.randomUUID()};
    try{
      const reply=await context.casting.send(pending.current);
      if(reply.status!=="saved")throw Error("Reopen the sheet to check this turn.");
    }catch(e){
      lock.current=false;wait(false);warn(e instanceof Error?e.message:"Check the saved turn.");
    }
  }
  const [origin,open]=useState<HTMLButtonElement>();
  const die=g.resource;
  const cost=[g.action,die&&"1d"+die.sides,g.remaining!==null&&g.remaining+" left"].filter(Boolean).join(" · ");
  return <div className="sheet-strike immediate-row">
    <div><details><summary><b>{g.name}</b></summary>{!origin&&<Consequences grant={g}/>}</details>
      <span>{g.hold??cost}</span>
      {!!g.manual?.length&&<span>Manual · {g.manual.join(" / ")}</span>}
      {error&&<small role="alert">{error}</small>}
    </div>
    {context&&!g.hold&&<button type="button" className="item-verb" disabled={sending}
      aria-label={(error?"Retry ":"Use ")+g.name}
      onClick={e=>die?open(e.currentTarget):void direct()}>{error?"Retry":sending?"Saving…":"Use"}</button>}
    {origin&&context&&<ActivateDialog {...context} {...{g,origin,cost}} close={()=>open(undefined)}/>}
  </div>;
}

function ActivateDialog({actor,casting,g,origin,cost,close}:{
  actor:CombatEntity;casting:Casting;g:Ability;origin:HTMLButtonElement;cost:string;close:()=>void
}){
  const dialog=useRef<HTMLDialogElement>(null);
  useItemDialog(dialog,origin);
  const [error,warn]=useState(""),[sending,wait]=useState(false);
  const lock=useRef(false),request=useRef<Activate|null>(null);
  const [face,roll]=useState<number>();
  const die=g.resource;
  const valid=(n:number|undefined,max:number)=>n!==undefined&&Number.isInteger(n)&&n>=1&&n<=max;
  const ready=!die||valid(face,die.sides);
  async function apply(){
    if(lock.current||!ready)return;
    lock.current=true;wait(true);
    request.current??={actor:actor.id,activate:g.grant,cast:crypto.randomUUID(),face};
    try{
      const reply=await casting.send(request.current);
      if(reply.status!=="saved")throw Error("Reopen the sheet to check this turn.");
      close();
    }catch(e){warn(e instanceof Error?e.message:"Check the saved turn.")}
    finally{lock.current=false;wait(false)}
  }
  return createPortal(<dialog aria-label={g.name} className="combat-effects attack-wizard item-wizard" ref={dialog}
    onCancel={e=>{e.preventDefault();e.stopPropagation();if(!sending)close()}}>
    <header><div><strong>{g.name}</strong><div>{cost}</div></div>
      <button type="button" aria-label="Close ability" disabled={sending} onClick={close}>×</button></header>
    <Consequences grant={g}/>
    {die&&<fieldset disabled={sending||!!error}>
      <label>d{die.sides} result <input autoFocus type="number" min={1} max={die.sides} onChange={e=>roll(e.target.valueAsNumber)}/></label>
    </fieldset>}
    {error&&<div role="alert">{error}</div>}
    <footer><button type="button" className="item-verb" disabled={!ready||sending} onClick={()=>void apply()}>{error?"Retry":"Apply"}</button></footer>
  </dialog>,document.body);
}
