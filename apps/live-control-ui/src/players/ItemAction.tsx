import {createContext,useContext,useLayoutEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import type {Casting} from '../combat/AttackCast';
import type {CombatEntity,CombatEncounterDraft} from '../combat/combatTypes';
import {ArmorValue} from '../combat/DerivedArmor';
import {compareWeapon} from './equipment';
import './itemAction.css';
import type {View,Entry} from './Inventory';
import type {Definition} from './ItemBinding';

export type Direction={owner:string;grant:string;signal?:string;optional?:boolean;nearby?:string};
type Host={direction?:Direction;rider?:string;advantage?:boolean;publish?:(value:import("./AllowanceBar").Allowances)=>void;actor:CombatEntity;draft:CombatEncounterDraft;casting?:Casting};
export const ItemHost=createContext<Host|null>(null);
type Cost={cost:string;spent:boolean};
export type ItemTurn={round:number;attack:Cost;restore:Cost};

export function ItemTurnStatus({turn}:{turn:ItemTurn}){
  const host=useContext(ItemHost);
  if(!host?.casting||host.actor.id!==host.draft.active_turn_entity_id||turn.round!==host.draft.round)return null;
  return <div className="item-turn" role="status" aria-label="Equipment this round">
    <span>Items · R{turn.round}</span>
    {[turn.attack,turn.restore].map(({cost,spent})=>
      <span key={cost} data-spent={spent}>{cost} {spent?"spent":"ready"}</span>)}
  </div>;
}

export type ItemAttempt={contribution?:number[];direction?:Direction;record_ammo?:true;opening?:number;wake?:string;item:string;stock_pin:string;actor:string;target:string;cast:string;ammunition?:string;
  triggered?:string;opportunity?:string;visible?:boolean;mode:string;hands?:number;feet?:number;roll:string;defense:string;answers:{request:string;value:number[]}[]};
type Intervention={name:string;total:number;needed:number;ac:number;remaining:number;sides:number};
type Ask={request:string;decision:Partial<Intervention>&{contribution?:boolean;adjustment?:{name:string;total:number;ac:number};kind:string;flat?:number;critical?:boolean;pools:{key?:string;dice:number;sides:number}[]}};
function binding(item:Entry){
  if(item.recognition&&item.quantity!==0)return item.recognition.binding;
  if(item.available&&!item.stale&&!item.uncertain&&item.state==="carried"&&item.quantity){
    const last=item.reviews.at(-1);
    if(last?.observation.binding?.ready)return last.observation.binding;
  }
}
export function attackDefinition(item:Entry,view:View){
  const b=binding(item);
  const d=b&&view.definitions?.[b.definition];
  return d?.kind==="attack"?d:undefined;
}

export function ItemAction({item,view,compact}:{item:Entry;view:View;compact?:boolean}){
  const host=useContext(ItemHost);
  const [mode,setMode]=useState("");
  const origin=useRef<HTMLButtonElement>(null);
  const b=binding(item);
  const d=b&&view.definitions?.[b.definition];
  if(!d||!b||!['attack','restore'].includes(d.kind))return null;
  if(host?.direction&&b.rider)return <small>Extra weapon damage requires a table ruling.</small>;
  const ammo=d.ammo?view.items.filter(row=>binding(row)?.definition==='ammo/'+b.definition||
    (row.quantity!==0&&row.recognition?.for_weapons?.includes(b.definition))):[];
  const summary=d.ammo&&ammo.length>0&&<small>{ammo.length===1
    ?ammo[0].name+(ammo[0].quantity==null?" · count needed":" · "+ammo[0].quantity+" left")
    :ammo.length+" compatible stacks"}</small>;
  const count=!!d.ammo&&!ammo.length&&item.recognition?.can_count_ammo;
  if(!host?.casting||!view.stock_pin)return <>{summary}</>;
  if(d.ammo&&!ammo.length&&!count)return <small>Check {d.ammo.toLowerCase()} stock in Players.</small>;
  const offTurn=host.actor.id!==host.draft.active_turn_entity_id;
  const held=!host.direction&&d.kind==="attack"&&host.draft.effects&&host.draft.effects.cursor===host.draft.effects.processed&&host.draft.effects.active.find(e=>e.standard?.choice==="weapon"&&e.source_id===host.actor.id);
  const opportunity=!host.direction&&host.casting.standard&&d.modes?.includes("melee");
  const reaction=!!held||!!opportunity;
  const spentReaction=view.economy?.replay||view.economy?.balances.some(b=>b.key==="response"&&!b.left);
  if(!host.direction&&offTurn&&!reaction)return <>
    {!compact&&summary}
    {d.kind==="attack"&&<button type="button" className="item-verb" disabled>Attack</button>}
    <small>{compact?"On their turn":"Available on "+host.actor.name+"’s turn"}</small>
  </>;
  const turn=view.item_turn;
  if(!turn||turn.round!==host.draft.round)return <small>Checking turn…</small>;
  const extra=!host.direction&&!offTurn&&d.kind==="attack"&&item.recognition?.followup&&turn.attack.spent;
  const cost=extra?{cost:"Nick",spent:false}:host.direction?{cost:"Reaction",spent:false}:d.kind==="attack"?turn.attack:turn.restore;
  const loading=!host.direction&&d.kind==="attack"&&view.economy?.locked.includes(item.key);
  if(loading&&!reaction)return <small>Loading · switch weapons</small>;
  const ongoing=d.kind==="attack"&&view.economy?.attacks&&view.economy.balances.some(b=>b.key==="action"&&!b.left);
  const reason=extra?"Nick · No Bonus Action needed":host.direction?"Use Reaction":view.economy?.hold??(ongoing?"Continue Attack · "+view.economy!.attacks+" left":view.economy&&cost.spent?cost.cost+" spent this turn":cost.spent?cost.cost+" spent · Round "+turn.round:"1 "+cost.cost);
  return <>
    {!compact&&summary}
    {!compact&&<small>{reason}</small>}
    {held&&d.modes?.map(m=><button key={"ready"+m} disabled={spentReaction} className="item-verb" type="button" onClick={e=>{origin.current=e.currentTarget;setMode("ready:"+m)}}>React{m==="thrown"?" · Throw":""}</button>)}
    {opportunity&&<button disabled={spentReaction} className="item-verb" type="button" onClick={e=>{origin.current=e.currentTarget;setMode("opportunity:melee")}}>Opportunity</button>}
    {!offTurn||host.direction?d.kind==="attack"?d.modes?.map(m=><button type="button" className="item-verb" disabled={cost.spent} aria-description={reason} key={m} onClick={e=>{origin.current=e.currentTarget;setMode(m)}}>{extra?'Nick · ':''}{m==='thrown'?'Throw':'Attack'}</button>):
      ["Drink","Administer"].map(label=><button type="button" className="item-verb" disabled={cost.spent} aria-description={reason} key={label} onClick={e=>{origin.current=e.currentTarget;setMode(label.toLowerCase())}}>{label}</button>):null}
    {(!cost.spent||mode.includes(":"))&&mode&&<Wizard {...host} rider={view.riderWeapons?.includes(b.definition)?host.rider:undefined} casting={host.casting} mode={mode.split(":").at(-1)!} triggered={mode.startsWith("ready:")&&held?held.id:undefined} opportunity={mode.startsWith("opportunity:")} item={item} rule={d} pin={view.stock_pin} ammo={ammo} origin={origin.current} cancel={()=>setMode('')}/>}
  </>;
}

export function Targets({rows,actor,target,pick,attack}:{rows:CombatEntity[];actor:CombatEntity;target:string;pick:(id:string)=>void;attack:boolean}){
  const side=(e:CombatEntity)=>e.team==="neutral"?"Neutral":(e.team==="enemy")===(actor.team==="enemy")?"Allies":"Enemies";
  const needsAC=(e:CombatEntity)=>attack&&!(typeof e.ac==="number"&&Number.isInteger(e.ac)&&e.ac>0);
  const groups=attack?["Enemies","Allies","Neutral"]:["Allies","Enemies","Neutral"];
  const primary=groups.find(g=>rows.some(e=>side(e)===g));
  return <div className="item-targets">
    {!primary&&<small>No eligible targets</small>}
    {groups.map(g=>{
      const choices=rows.filter(e=>side(e)===g);
      return choices.length>0&&<details key={g} open={g===primary}>
        <summary>{g} · {choices.length}</summary>
        <div>{choices.map(e=><button key={e.id} type="button" disabled={needsAC(e)} aria-pressed={e.id===target} onClick={()=>pick(e.id)}>
          <span>{e.id===target?"✓ ":""}{e.name}</span>
          <span>{needsAC(e)?"Needs AC":<>AC <ArmorValue entity={e}/> · {e.hp??"?"} HP</>}</span>
        </button>)}</div>
      </details>;
    })}
  </div>;
}

function Wizard({triggered,opportunity,direction,rider,advantage,casting,draft,actor,item,rule,pin,mode,cancel,ammo,origin}:Host&{triggered?:string;opportunity?:boolean;origin:HTMLButtonElement|null;casting:Casting;mode:string;item:Entry;pin:string;rule:Definition;cancel:()=>void;ammo:Entry[]}){
  const weapon=rule.kind==="attack"?compareWeapon("sheet",rule.name):undefined;
  const recordAmmo=!!rule.ammo&&!ammo.length&&!!item.recognition?.can_count_ammo;
  const self=mode==="drink";
  const [stack,selectStack]=useState("");
  const paid=mode==="thrown"?item:ammo.length===1?ammo[0]:ammo.find(a=>a.key===stack);
  const singleThrow=mode==="thrown"&&item.quantity==null;
  const [target,pick]=useState(self?actor.id:"");
  const [ask,question]=useState<Ask>();
  const [request,remember]=useState<ItemAttempt>();
  const [busy,wait]=useState(false),[error,warn]=useState("");
  const lock=useRef(false);
  const dialog=useRef<HTMLDialogElement>(null);
  const issue=useRef<HTMLDivElement>(null);
  useLayoutEffect(()=>{if(error)issue.current?.focus()},[error]);
  const selected=draft.entities.find(row=>row.id===target);
  const eligible=draft.entities.filter(e=>!e.waiting_to_enter&&!e.defeated&&e.id!==actor.id&&e.id!==direction?.owner&&(rule.kind!=="attack"||Number(e.hp)>0));
  useItemDialog(dialog,origin);
  const [extra,toggle]=useState(false),[roll,setRoll]=useState("normal");
  const allies=draft.entities.filter(e=>e.id!==target&&e.id!==actor.id&&!e.defeated&&!e.waiting_to_enter&&typeof e.hp==="number"&&e.hp>0&&
    !e.conditions?.length&&actor.team!=="neutral"&&e.team!=="neutral"&&(actor.team==="enemy")===(e.team==="enemy"));
  async function run(body:ItemAttempt){
    if(lock.current)return;
    lock.current=true;wait(true);warn("");remember(body);
    try{
      const reply=await casting.send(body);
      if(reply.status==="saved"){cancel();return}
      if(reply.status!=="ask")throw Error("Review availability and target.");
      question(reply as unknown as Ask);
    }catch(e){warn(e instanceof Error?e.message:"Reopen the encounter to check the result.")}
    finally{lock.current=false;wait(false)}
  }
  function answer(value:number[]){
    if(!ask||!request)return;
    // Replace the current reply after a failed send. Earlier faces stay fixed.
    if(ask.decision.contribution){void run({...request,contribution:value});return;}
    const answers=request.answers.filter(a=>a.request!==ask.request);
    void run({...request,answers:[...answers,{request:ask.request,value}]});
  }
  const choice=ask?.decision.kind==="intervention"?ask.decision:undefined;
  const content=<>
    <header><div><strong>{item.name}</strong>
      {direction&&<div className="item-aim">{actor.name} · Reaction{advantage?" · Advantage":""}</div>}
      {rule.kind==="attack"&&<div className="item-profile">
        {item.recognition?.attack??weapon?.damage??rule.damage}
        {item.recognition?.followup&&!triggered&&!opportunity&&!direction&&<small>Nick · Extra attack without a positive damage modifier</small>}
        {weapon&&weapon.properties!=="—"&&<small>{weapon.properties}</small>}
      </div>}
      {selected&&<div className="item-aim">→ {selected.name}</div>}
    </div>
      <button type="button" aria-label="Cancel item action" disabled={busy} onClick={cancel}>×</button>
    </header>
    {ask&&rule.ammo&&<small>Spend 1 · {paid?.name??rule.ammo} · {paid?.quantity??request?.opening} before attack</small>}
    {error&&<div role="alert" ref={issue} tabIndex={-1}>{error} {ask&&request&&<button disabled={busy} onClick={()=>void run(request)}>Retry</button>}</div>}
    <fieldset disabled={busy} onChange={()=>warn("")}>
    {ask&&request&&choice?<form className="adjust-roll" key={ask.request} onSubmit={e=>{
      e.preventDefault();
      answer([1,...new FormData(e.currentTarget).getAll("face").map(Number)]);
    }}>
      <div><strong>Miss by {choice.needed}</strong> · {choice.total} vs AC {choice.ac}</div>
      <small>Spend one d{choice.sides} even if you still miss. {choice.remaining} left.</small>
      <div className="adjust-faces">
        <label>d{choice.sides} roll <input name="face" type="number" autoFocus required min={1} max={choice.sides}/></label>
      </div>
      <div className="adjust-options">
        <button type="button" onClick={()=>answer([0])}>Accept miss</button>
        <button type="submit" className="item-step">Use {choice.name}</button>
      </div>
    </form>:ask&&request?<form key={ask.request} onSubmit={e=>{
      e.preventDefault();
      answer(new FormData(e.currentTarget).getAll("face").map(Number));
    }}>
      {ask.decision.adjustment&&<div className="item-aim">{ask.decision.adjustment.name} · Hit {ask.decision.adjustment.total} vs AC {ask.decision.adjustment.ac}</div>}
      <b>{ask.decision.critical?"Critical hit · ":""}{ask.decision.kind} {ask.decision.flat?"+ "+ask.decision.flat:""}</b>
      <div>{ask.decision.pools.flatMap((pool,k)=>Array.from({length:pool.dice},(_,i)=>
        <label key={k+"-"+i}>{!i&&pool.key==="paid"?"Maneuver ":!i&&pool.key==="optional"?rider+" ":""}d{pool.sides} <input autoFocus={!k&&!i} name="face" type="number" required min={1} max={pool.sides}/></label>))}</div>
      <button type="submit" className="item-step">Resolve →</button>
    </form>:<form onSubmit={e=>{
      e.preventDefault();if(!target)return;
      const f=new FormData(e.currentTarget);
      void run({triggered,opportunity:opportunity?String(f.get("cause")):undefined,visible:f.has("visible")?f.get("visible")==="yes":undefined,direction:direction?{...direction,optional:f.has("extra"),nearby:f.get("nearby")?.toString()||undefined}:undefined,wake:f.has("wake")?target:undefined,actor:actor.id,cast:crypto.randomUUID(),target,mode,item:item.key,stock_pin:pin,answers:[],
        opening:f.get("opening")?Number(f.get("opening")):singleThrow?1:undefined,
        record_ammo:recordAmmo?true:undefined,ammunition:ammo.length===1?ammo[0].key:f.get('ammo')?.toString(),
        ...(rule.kind==="attack"?{feet:f.get("feet")?Number(f.get("feet")):undefined}:{hands:0,feet:Number(f.get("feet")??0)}),
        defense:String(f.get('defense')??'normal'),roll:String(f.get('roll')??'normal')});
    }}>
      {!self&&<Targets rows={eligible} actor={actor} target={target} pick={id=>{warn("");pick(id)}} attack={rule.kind==="attack"}/>}
      {triggered&&<small>Reaction · {draft.effects?.active.find(e=>e.id===triggered)?.standard?.trigger}</small>}
      {opportunity&&<div><small>Visible target leaving reach using</small>
        {["movement","action","bonus_action","reaction"].map(c=><label key={c}><input required type="radio" name="cause" value={c} defaultChecked={c==="movement"}/>{c.replace("_"," ")}</label>)}</div>}
      {rule.kind==="attack"&&draft.effects?.active.some(e=>e.standard?.kind==="evasion"&&e.target_ids.includes(target))&&
        <div key={target}>Can see attacker
          <label><input type="radio" name="visible" required value="yes"/>Yes</label>
          <label><input type="radio" name="visible" required value="no"/>No</label></div>}
      {mode==="administer"&&<label>Distance (ft) <input type="number" name="feet" min="0" required max={rule.feet}/></label>}
      {rule.kind==="attack"&&<>
        {ammo.length>1&&<label>Ammunition<select name="ammo" required value={stack} onChange={e=>selectStack(e.target.value)}><option value="">Choose…</option>
          {ammo.map((v,i)=><option key={v.key} value={v.key}>{i+1} · {v.name}{v.quantity!=null?" × "+v.quantity:""}</option>)}</select></label>}
        {recordAmmo&&<label className="count-stock">Record {rule.ammo?.toLowerCase()} count
          <input type="number" name="opening" min="1" max={2147483647} required/>
          <small>None listed. Enter stock before spending one.</small>
        </label>}
        {singleThrow?<small>Throw this copy</small>:paid&&(paid.quantity==null
          ?<label key={paid.key}>How many {paid.name} before this attack?<input type="number" name="opening" min="1" max={2147483647} required/></label>
          :<small>Spend 1 · {paid.name} · {paid.quantity} left before attack</small>)}
        {rider&&<label><input type="checkbox" name="extra" checked={extra} onChange={e=>toggle(e.target.checked)}/>{rider}</label>}
        {extra&&
          <label>Ally within 5 ft of target<select key={target} name="nearby" required={roll!=="advantage"&&(!advantage||roll==="disadvantage")}>
            <option value="">{roll==="advantage"||advantage&&roll!=="disadvantage"?"If advantage cancels…":"Choose…"}</option>{allies.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}
          </select></label>}
        <details open={draft.effects?.active.some(e=>e.standard?.kind==="prone"&&e.target_ids.includes(target))}><summary>Attack options</summary>
          <label>Distance (ft) <input type="number" name="feet" min="0" max="100000" placeholder={mode==="melee"?"Reach":"Normal"}/></label>
          {singleThrow&&<label>Stack size <input type="number" name="opening" min="1" max={2147483647} placeholder="1"/></label>}
          <label>{advantage?"Other attack modifiers":"Attack"} <select name="roll" onChange={e=>setRoll(e.target.value)}><option>normal</option><option>advantage</option><option>disadvantage</option></select></label>
          <label>{rule.damage} defense <select name="defense"><option>normal</option><option>resistance</option><option>immunity</option><option>vulnerability</option></select></label>
        </details>
      </>}
      {selected?.hp===0&&<label key={target}><input name="wake" type="checkbox" required/> Alive and unconscious only from zero HP</label>}
      <button type="submit" className="item-step" disabled={!target}>{mode==="administer"?"Administer":self?"Drink":"Enter roll"} →</button>
    </form>}
    </fieldset>
  </>;
  return createPortal(<dialog aria-label={"Use "+item.name} className="combat-effects attack-wizard item-wizard" ref={dialog}
    onCancel={e=>{e.preventDefault();e.stopPropagation();if(!busy)cancel()}}>{content}</dialog>,document.body);
}

export function useItemDialog(dialog:{current:HTMLDialogElement|null},origin:HTMLButtonElement|null){
  useLayoutEffect(()=>{
    const node=dialog.current!;
    node.showModal();
    const anchor=origin?.closest(".combat-statblock-projection,.combat-mechanics-dialog,.combat-player,.item-wizard");
    function place(){
      const rect=anchor?.getBoundingClientRect();
      if(!rect?.width)return;
      const width=Math.min(420,Math.max(300,rect.width-16),window.innerWidth-16);
      node.style.width=width+"px";
      node.style.marginInline="0";
      node.style.left=Math.max(8,Math.min(window.innerWidth-width-8,rect.left+(rect.width-width)/2))+"px";
    }
    place();
    window.addEventListener("resize",place);
    return ()=>{window.removeEventListener("resize",place);node.close();origin?.focus({preventScroll:true})};
  },[origin]);
}
