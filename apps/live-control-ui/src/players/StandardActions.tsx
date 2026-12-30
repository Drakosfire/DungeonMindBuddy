import {useEffect,useRef,useState} from "react";
import {createPortal} from "react-dom";
import type {Casting} from "../combat/AttackCast";
import type {CombatEncounterDraft,CombatEntity} from "../combat/combatTypes";
import {useItemDialog} from "./ItemAction";
import {ActionFields,observations,names} from "./ActionFields";
import "./standardActions.css";

type Entry={root:string;label:string;operation:string|null;hold:string|null;skills:string[]};
export type Menu={
  status:"standard";roots:string[];forms:Record<string,Entry>;
  movement:{speed:number|null;extra:number;used:number};
  grants:{key:string;name:string;roots:string[];hold:string|null}[];
};
export type Use={contribution?:number[];actor:string;form:string;cast:string;facts:Record<string,unknown>;
  target?:string;grant?:string;triggered?:string;opportunity?:boolean};
export type Props={actor:CombatEntity;draft:CombatEncounterDraft;casting:Casting;skills?:Record<string,number|null>};
type Selection={origin:HTMLButtonElement;forms:string[];title:string;grant?:string;triggered?:string;opportunity?:boolean;hold?:string|null};
const info:Record<string,string>={
  ward:"Your movement won’t provoke opportunity attacks this turn.",
  extend:"Gain extra movement equal to your speed this turn.",
  evade:"Until your next turn, attacks you see have disadvantage and you have advantage on Dexterity saves. Ends at zero speed or incapacitation.",
  conceal:"Beat or meet DC 15. Your total becomes the DC to find you.",
  assist_attack:"Give an ally advantage on the next attack against this enemy before your next turn.",
  assist_roll:"Help an ally with their next matching check before your next turn.",
  first_aid:"DC 10 Medicine to stabilize a dying creature at zero HP.",
  reserve:"Spend your Action now. React just after the trigger, before your next turn.",
  interact:"One simple object interaction during your move or action. For another, use Utilize.",
};

function jump(origin:HTMLElement,key:string){
  const scope=origin.closest(".combat-player")??document;
  const panel=scope.querySelector<HTMLDetailsElement>(key==="cast"?".sheet-spells > details[data-recorded]":"details.sheet-attacks");
  if(!panel){
    const pending=key==="cast"&&scope.querySelector<HTMLElement>(".pc-reading-pending");
    if(!pending)return false;
    pending.focus({preventScroll:true});
    pending.scrollIntoView?.({block:"nearest"});
    return true;
  }
  panel.open=true;
  panel.querySelector("summary")?.focus({preventScroll:true});
  panel.scrollIntoView({block:"nearest"});
  return true;
}

export function StandardActions(props:Props & {prepared?:Menu;waiting?:boolean}){
  const {actor,casting,draft}=props;
  const [open,toggle]=useState(false);
  const [fetched,set]=useState<Menu>();
  const menu=props.prepared??fetched;
  const [retry,refresh]=useState(0);
  const [error,warn]=useState("");
  const [selected,select]=useState<Selection>();
  const read=useRef(casting.standard);
  read.current=casting.standard;
  useEffect(()=>{
    if(!open||props.waiting||props.prepared||!read.current)return;
    let stale=false;
    warn("");set(undefined);select(undefined);
    void read.current(actor.id).then(m=>{if(!stale)set(m)}).catch(e=>{
      if(!stale)warn(e instanceof Error?e.message:"Couldn’t read this turn.");
    });
    return ()=>{stale=true};
  },[open,retry,actor.id,casting.key,props.waiting,props.prepared]);
  const active=draft.effects?.active??[];
  const held=active.find(e=>e.standard?.kind==="held"&&e.source_id===actor.id);
  const choice=held?.standard?.choice;
  const prone=active.some(e=>e.standard?.kind==="prone"&&e.target_ids.includes(actor.id));
  function button(forms:string[],title:string,settings:Partial<Selection>={}){
    return <button key={title} type="button" className="item-verb" onClick={e=>{
      const origin=e.currentTarget;
      if(forms.length===1&&["weapon","cast"].includes(forms[0])){
        warn("");
        if(!jump(origin,forms[0]))warn(forms[0]==="cast"?"No spells recorded on this sheet.":"No weapons recorded on this sheet.");
        return;
      }
      select({origin,forms,title,...settings});
    }}>{title}</button>;
  }
  const entries=Object.entries(menu?.forms??{});
  const forms=(id:string)=>entries.filter(([,v])=>v.root===id).map(([k])=>k);
  const m=menu?.movement;
  const past=!!draft.effects&&draft.effects.cursor<draft.effects.processed;
  return <details className="standard-actions" onToggle={e=>{if(e.target===e.currentTarget)toggle(e.currentTarget.open)}}>
    <summary>Standard actions{m&&m.speed!=null&&<small> · {m.speed?Math.max(0,m.speed+m.extra-m.used):0} ft left</small>}</summary>
    {error&&<div className="sheet-strike" role="alert">{error}<button type="button" className="item-verb" onClick={()=>{warn("");refresh(retry+1)}}>Retry</button></div>}
    {!menu&&open&&!error&&<small role="status">Checking the turn…</small>}
    {menu&&<>
      {!past&&held&&choice&&menu.forms[choice]&&<div className="sheet-strike">
        <b>{held.standard?.trigger}</b>{button([choice],"React · "+(names[choice]??menu.forms[choice].label),{triggered:held.id})}
      </div>}
      {menu.grants.map(g=><div className="sheet-strike" key={g.key}>
        <b>{g.name.replace(/ · .+$/,"")} · Bonus Action</b>
        {g.hold?<span>{g.hold}</span>:g.roots.map(id=>button(forms(id),menu.forms[forms(id)[0]].label,{grant:g.key}))}
      </div>)}
      <div className="sheet-strike action-grid">{menu.roots.map(id=>{
        const list=forms(id),entry=menu.forms[list[0]];
        return button(list,entry.label,{hold:entry.hold});
      })}</div>
      <div className="sheet-strike action-grid">
        {["travel","posture","interact","ruling"].filter(k=>menu.forms[k]).map(k=>button([k],k==="posture"?(prone?"Stand up":"Drop prone"):names[k]))}
        {active.some(e=>e.standard?.kind==="grappled"&&e.source_id===actor.id)&&button(["release"],"Release")}
        {active.some(e=>e.standard?.kind==="grappled"&&e.target_ids.includes(actor.id))&&button(["escape"],"Escape")}
        {menu.forms.interrupt&&button(forms(menu.forms.strike.root),names.interrupt,{opportunity:true})}
      </div>
      {selected&&<ActionDialog {...props} menu={menu} selection={selected} close={()=>select(undefined)}/>}
    </>}
  </details>;
}

function ActionDialog(props:Props&{menu:Menu;selection:Selection;close:()=>void}){
  const {actor,casting,menu,selection:s,close}=props;
  const [form,choose]=useState(s.forms.length===1?s.forms[0]:"");
  const [busy,wait]=useState(false);
  const [error,warn]=useState("");
  const lock=useRef(false);
  const request=useRef<Use|null>(null);
  const [extra,ask]=useState<{kind:string;count:number;sides:number}>();
  const dialog=useRef<HTMLDialogElement>(null);
  useItemDialog(dialog,s.origin);
  const entry=menu.forms[form];
  const cost=s.grant?"Bonus Action":s.triggered||s.opportunity?"Reaction":entry?.operation==="Attack"?"1 attack":entry?.operation?"Action":"Free";
  const reason=s.triggered||s.grant||s.opportunity?null:s.hold??(entry?.operation?entry.hold:null);
  async function submit(data:FormData){
    if(lock.current||reason)return;
    lock.current=true;wait(true);warn("");
    if(!extra){
    const target=data.get("target")?.toString()||undefined;
    const facts=observations(data);
    const body={actor:actor.id,form,facts,target,grant:s.grant,triggered:s.triggered,opportunity:s.opportunity};
    if(!request.current||JSON.stringify({...request.current,cast:undefined})!==JSON.stringify(body)){
      request.current={...body,cast:crypto.randomUUID()};
    }
    }else if(request.current)request.current.contribution=data.getAll("dice").map(Number);
    try{
      const r=await casting.send(request.current!);
      if(r.status==="ask"){ask(r.decision);lock.current=false;wait(false);return;}
      if(r.status!=="saved")throw Error(r.status==="hold"?r.reason:"Refresh this turn.");
      close();
    }catch(e){warn(e instanceof Error?e.message:"Check the turn.");lock.current=false;wait(false)}
  }
  return createPortal(<dialog ref={dialog} className="combat-effects attack-wizard item-wizard standard-dialog"
    aria-label={s.title} onCancel={e=>{e.preventDefault();e.stopPropagation();if(!busy)close()}}>
    <header><div><strong>{s.title}</strong><div className="item-profile">{actor.name}{entry?" · "+cost:""}</div></div>
      <button type="button" disabled={busy} aria-label="Close action" onClick={close}>×</button></header>
    {s.forms.length>1&&<div className="action-tabs">{s.forms.map(k=>
      <button key={k} type="button" aria-pressed={form===k} disabled={busy} onClick={()=>{
        if(k==="weapon"){close();jump(s.origin,k);return;}
        ask(undefined);request.current=null;choose(k);warn("");
      }}>{names[k]??menu.forms[k].label}</button>)}</div>}
    {s.opportunity&&<p>React just before a visible creature leaves your reach. A teleport or forced movement without its own movement or action doesn’t provoke.</p>}
    {entry&&<>{info[form]&&<p>{info[form]}</p>}
      {extra?<form onSubmit={e=>{e.preventDefault();void submit(new FormData(e.currentTarget))}}>
        <b>{extra.kind}</b>{Array.from({length:extra.count},(_,i)=><label key={i}>d{extra.sides}<input type="number" name="dice" required min={1} max={extra.sides}/></label>)}
        {error&&<div role="alert">{error}</div>}
        <button className="item-step" disabled={busy}>Apply</button></form>:reason?<p role="status">{reason}</p>:<form key={form} onSubmit={e=>{e.preventDefault();void submit(new FormData(e.currentTarget))}}>
        <fieldset disabled={busy}><ActionFields {...props} form={form} opportunity={!!s.opportunity} error={error}
          submit={busy?"Saving…":s.triggered||s.opportunity?"Use Reaction":form==="reserve"?"Ready":"Apply"}/>
        </fieldset>
      </form>}
    </>}
  </dialog>,document.body);
}
