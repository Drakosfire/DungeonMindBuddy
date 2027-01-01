import {useRefreshEquipment} from "../combat/DerivedArmor";
import {CombatEquipment} from "./CombatEquipment";
import {ActiveItems,type Selection,type Capacity} from "./ActiveItems";
import {ItemReference,type CopyReference} from "./ItemReference";
import {Funded,type Funding} from "./Funded";
import {PreparedActor} from "../combat/preparedTurn";
import {StandardActions} from "./StandardActions";
import {ImmediateActions,canInspect,ClassAbilities,type Ability,type TurnOptions} from "./Immediate";
import {AllowanceBar,PendingTurn,type Allowances} from "./AllowanceBar";
import {combatSheetRead} from "./combatSheetRead";
import {ItemAction,ItemHost,ItemTurnStatus,attackDefinition,type ItemTurn} from "./ItemAction";
import {ItemBinding,binding,type Binding,type Definitions} from "./ItemBinding";
import {createPortal} from "react-dom";
import {createContext,useContext,useEffect,useId,useRef,useState, type FormEvent} from "react";
import {api, message, type Catalog,type Snapshot} from "./api";
import {ItemCard} from "./ItemCard";
import "./inventory.css";

import type {AnyCombatRecord} from "../combat/ManualCombatTypes";
import type {RunEncounterScope} from "../combat/runEncountersApi";

type Encounter={saved:AnyCombatRecord|null;run?:RunEncounterScope};
export const EncounterInventory=createContext<Encounter|undefined>(undefined);

type Props={turnPending?:boolean;showAttacks?:boolean;toolbar:HTMLDivElement|null;historical?:boolean;world:string;record:Snapshot;catalog:Pick<Catalog,"native_world_id"|"binding_version">};
interface Finding {
  binding?:Binding;
  session:number; note:string; quantity:number|null; place:string; state:string;
  light:null|{feet:number;additional_dim?:number;band:string;exposure:string;magical:boolean|null};
}
export interface Entry {
  reference?:CopyReference;reference_changed?:boolean;
  weapon?:string;hold?:string;
  recognition?:{mastery?:string;followup?:boolean;can_count_ammo?:boolean;binding?:Binding;attack?:string;ammo?:string;for_weapons?:string[]};
  stock_session?:number;uncertain?:boolean;continued_from?:string;
  key:string;name:string;source:string;state:string;place:string;quantity:number|null;
  stale:boolean;available:boolean;
  history:{session:number|null;relation:string;subject?:string;target?:string;from_name:string;to_name:string;refs:string[];identity_refs?:string[];assertion:string;confirmed:boolean;campaign:string}[];
  reviews:{version:number;observation:Finding}[];
}
type Attunement={review:true}|{active:string[];session:number;version:number;outcome:"begin"|"end";instance:string};
export type View={can_record_attunement?:boolean;attunement?:Attunement;active_view?:string;funding?:Funding|null;abilities?:Ability[];riderWeapons?:string[];economy?:Allowances;item_turn?:ItemTurn;stock_pin?:string;definitions?:Definitions;encounter_id?:string;revision?:number;session?:number;items:Entry[];campaign:string;campaigns:string[];expected:number;graph_revision:string;can_review:boolean};
const statuses=["possessed","carried","stored","consumed","transferred","unknown"];

function suggestedBinding(row:Entry|undefined,items:Entry[]):Binding|undefined{
  const match=row?.recognition;
  if(!match)return;
  if(match.binding)return match.binding;
  const weapons=new Set<string>();
  for(const item of items){
    const key=item.recognition?.binding?.definition;
    if(key&&match.for_weapons?.includes(key))weapons.add(key);
  }
  if(weapons.size===1)return {definition:"ammo/"+[...weapons][0],ready:true};
}

function Editor({world,sheetQuery,definitions,row,items,save,cancel,busy}:{world:string;sheetQuery:string;items:Entry[];definitions:Definitions;row?:Entry;save:(form:FormData)=>void;cancel:()=>void;busy:boolean}){
  const suggestion=suggestedBinding(row,items);
  const previous=row?.reviews.at(-1)?.observation;
  const old=row?.stale?undefined:previous;
  const last=Math.max(row?.stock_session??0,previous?.session??0,...(row?.history.map(h=>h.session??0)??[]));
  const [light,setLight]=useState(old?.light);
  const [emits,enable]=useState(!!light);
  const [band,setBand]=useState(light?.band??"unknown");
  function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault();
    save(new FormData(e.currentTarget));
  }
  return <form onSubmit={submit} aria-label="Record item"><fieldset disabled={busy}>
    <legend>{row?"Review "+row.name:"Record an item"}</legend>
    {!row&&<label className="full">Item name<input name="name" required maxLength={256}/></label>}
    {row?.recognition&&<small className="full">{suggestion?"Saving replaces the sheet match. Check count and readiness.":"Choose the weapon for this stack before saving an override."}</small>}
    <label>Session<input name="session" type="number" required min={last||1} max={2147483647} defaultValue={last||""}/></label>
    <label>State<select name="state" defaultValue={suggestion?"carried":statuses.includes(row?.state??"")?row?.state:"unknown"}>
      {statuses.map(s=><option key={s}>{s}</option>)}</select></label>
    <label>Count<input name="quantity" type="number" min="0" max={2147483647} defaultValue={row?.quantity??""} placeholder="Unknown"/></label>
    <label>Where or with whom<input name="place" maxLength={256} defaultValue={old?.place??row?.place}/></label>
    <label className="full">Evidence or GM ruling<textarea name="note" rows={2} required maxLength={1000}/></label>
    {row?.source==="graph"&&<ItemReference world={world} sheetQuery={sheetQuery} initial={row.reference}/>}
    <ItemBinding clear={()=>{enable(false);setLight(null);setBand("unknown")}} initial={old?.binding?{...old.binding,ready:!!row?.quantity&&old.binding.ready}:suggestion&&{...suggestion,ready:row?.quantity!==0}} definitions={definitions} apply={(d,lowered)=>{
      const source=d.light!;
      const band=lowered?"dim":"bright";
      setLight({feet:lowered?source.lowered!:source.feet,additional_dim:lowered?0:source.additional_dim,band,magical:null,exposure:"unknown"});
      setBand(band);enable(true);
    }}/>
    {row?.source==="sheet"&&<small>Sheet light is descriptive. Review a World item to use Sight.</small>}
    {!emits?<details className="full">
      <summary>+ Add property</summary>
      <button type="button" onClick={()=>enable(true)}>Emits light</button>
    </details>:<div key={JSON.stringify(light)} className="full">
      <div className="inv-tools"><span>Light source</span>
        <button type="button" onClick={()=>{enable(false);setBand("unknown");}}>Remove light</button>
      </div>
      <div className="inv-grid">
      <label>Radius in feet<input type="number" name="feet" required min="1" max="100000" defaultValue={light?.feet}/></label>
      <label>Intensity<select name="band" value={band} onChange={e=>setBand(e.target.value)}><option>unknown</option><option>bright</option><option>dim</option></select></label>
      {band==="bright"&&<label>Extra dim light (ft)<input type="number" name="additional_dim" min="0" max="100000" defaultValue={light?.additional_dim} placeholder="None"/></label>}
      <label>Exposure<select name="exposure" defaultValue={light?.exposure}><option>unknown</option><option>covered</option><option>exposed</option></select></label>
      <label>Origin<select name="magic" defaultValue={light?.magical==null?"unknown":light.magical?"magical":"ordinary"}><option>unknown</option><option>magical</option><option>ordinary</option></select></label>
      </div><small>Only a carried, exposed source with known intensity and origin affects Sight.</small>
    </div>}
    <div className="full inv-tools"><button type="button" onClick={cancel}>Cancel</button><button className="inv-save">Save observation</button></div>
  </fieldset></form>;
}

function jumpTo(node:HTMLDetailsElement|null){
  if(!node)return;
  node.open=true;
  node.querySelector("summary")?.focus({preventScroll:true});
  node.scrollIntoView?.({block:"start"});
}

function Attacks({raw,view,busy,failed}:{raw:string;view?:View;busy?:boolean;failed?:boolean}){
  // The sheet owns row order. Recognition may attach controls to one exact
  // printed occurrence only. Never equate a name with a mechanical binding.
  const lines=(raw||"").split(/\r?\n/).filter(line=>line.trim());
  const host=useContext(ItemHost);
  const weapons=view?.items.filter(i=>attackDefinition(i,view))??[];
  const remaining=weapons.slice();
  const rows=lines.map((line,index)=>{
    const match=remaining.findIndex(item=>item.recognition?.attack&&
      line.trim()===item.name+" · "+item.recognition.attack);
    const item=match>=0?remaining.splice(match,1)[0]:undefined;
    const [name,...facts]=line.split(" · ");
    return <div className="sheet-strike printed-strike" key={index}>
      <div><b>{name}</b>{facts.length>0&&<span>{[facts.join(" · "),item?.recognition?.mastery].filter(Boolean).join(" · ")}</span>}</div>
      {item&&<div className="strike-options"><ItemAction key={item.key} compact item={item} view={view!}/></div>}
    </div>;
  });
  const extra=remaining.map(item=>{
    const rule=attackDefinition(item,view!)!;
    return <div className="sheet-strike" key={item.key}>
      <div><b>{item.name}</b><span>{[item.recognition?.attack??[rule.name,rule.damage].filter(Boolean).join(" · "),item.recognition?.mastery].filter(Boolean).join(" · ")}</span></div>
      <div className="strike-options"><ItemAction compact item={item} view={view!}/></div>
    </div>;
  });
  const cost=host?.casting&&view?.item_turn?.attack;
  const [more,reveal]=useState(false);
  const label=busy?"Checking equipment…":failed?"Equipment unavailable":cost&&weapons.length?
    view?.economy?.replay?"Locked turn":weapons.some(i=>i.recognition?.followup)?"Nick · Extra attack":view?.economy?(view.economy.attacks?view.economy.attacks+(view.economy.attacks===1?" strike left":" strikes left"):view.economy.hold??(view.economy.active?"Action spent":"On their turn")):"Weapons · 1 "+cost.cost:null;
  return <details open className="sheet-attacks attack-list">
    <summary>Attacks{label&&<small className="weapon-cost">{label}</small>}</summary>
    {rows}
    {rows.length>0&&extra.length>0&&<button type="button" className="other-weapons" aria-expanded={more}
      onClick={()=>reveal(!more)}>{more?"−":"+"} {extra.length} {extra.length===1?"weapon":"weapons"}</button>}
    {(!rows.length||more)&&extra}
    {!rows.length&&!extra.length&&!busy&&<small>No attacks recorded</small>}
  </details>;
}

export function checkedInventory(result:View,saved?:AnyCombatRecord|null):View{
  const position=saved?.placement;
  if(saved&&(result.encounter_id!==saved.encounter_id||result.revision!==saved.revision||
    result.campaign!==position?.campaign||result.session!==position.session||result.can_review)){
    throw Error("Encounter changed. Reload inventory.");
  }
  // A location can contain several joined Graph labels. An unresolved
  // endpoint is neither a place to print nor a GM default to persist.
  // The server admits one World revision, then filters its records by campaign.
  // Never turn that filter into a different Graph inspection scope.
  if(result.items.some(i=>i.history.some(h=>h.campaign&&h.campaign!==result.campaign&&h.campaign!==position?.prior?.campaign))){
    throw Error("Campaign changed. Reload inventory.");
  }
  const items=result.items.map(item=>{
    const unknown=item.history.some(h=>
      (h.subject&&h.from_name===h.subject&&item.place?.includes(h.subject))||
      (h.target&&h.to_name===h.target&&item.place?.includes(h.target)));
    return {...item,place:unknown?"":item.place,
      name:item.key==="graph:"+item.name?"Unnamed item":item.name};
  });
  return {...result,items};
}

export function Inventory(props:Props){
  const {world,catalog,record}=props;
  const combat=useContext(EncounterInventory);
  const saved=combat?.saved;
  const prepared=useContext(PreparedActor);
  const printed=useRef<HTMLDetailsElement>(null);
  const id=useId();
  const host=useContext(ItemHost);
  const unplaced=combat&&(!saved?.placement||saved.world_id!==world);
  // The draft has moved but the saved revision still belongs to the prior
  // turn. Render only this pin’s printed facts and no revision-bound readers.
  if(props.turnPending)return <>
    {props.toolbar&&createPortal(<>
      {host?.casting?.allowances?<PendingTurn saving effects={host.draft.effects}/>:<span className="sr-only" role="status">Waiting for the turn to save…</span>}
      <button type="button" disabled>↓ Inventory</button>
      {!unplaced&&<button type="button" disabled aria-label="Refresh inventory" className="pc-inventory-refresh">↻</button>}
    </>,props.toolbar)}
    {host?.casting?.standard&&<div className="pending-section">Standard actions</div>}
    {props.showAttacks&&<Attacks raw={record.sheet.attacks}/>}
    <div className="pending-section">Inventory</div>
  </>;
  if(unplaced||props.historical&&!combat)return <>
    {unplaced&&props.toolbar&&host?.casting?.allowances&&createPortal(<FallbackTurn key={JSON.stringify([host.casting.key,prepared?.scope])}/>,props.toolbar)}
    {props.showAttacks&&<Attacks raw={record.sheet.attacks}/>}
    {props.toolbar&&createPortal(<button type="button" aria-controls={id} onClick={()=>jumpTo(printed.current)}>↓ Inventory</button>,props.toolbar)}
    <details key={record.operation_id} id={id} ref={printed} className="pc-inventory">
    <summary>Inventory</summary>
    {unplaced?<small>Place this encounter in time to include World items.</small>:
      <small>Sheet v{record.revision} · Read only. Open the current sheet in Players to review World items.</small>}
    <div className="pc-lines">{record.sheet.inventory||"No sheet items recorded"}</div>
    <div>Sheet gold · {record.sheet.gold??"—"} gp</div>
  </details></>;
  const key=JSON.stringify([world,catalog.native_world_id,catalog.binding_version,record.pc_id,record.revision,record.operation_id,saved?.encounter_id,saved?.revision,saved?.placement,combat?.run,prepared?.scope,host?.actor.id,host?.casting?.key]);
  return <BoundInventory key={key} {...props}/>;
}

// Unplaced encounters have no World inventory request to carry the balance.
function FallbackTurn(){
  const host=useContext(ItemHost)!;
  const balance=useContext(PreparedActor)?.balance;
  const [turn,set]=useState<Allowances|null|undefined>(()=>balance?.peek());
  useEffect(()=>{
    let current=true;
    void (balance?.read()??host.casting!.allowances!(host.actor.id)).then(value=>{
      if(current){set(value);host.publish?.(value);}
    }).catch(()=>{if(current)set(null);});
    return ()=>{current=false;};
  },[host.actor.id,host.casting?.key,balance]);
  return turn?<AllowanceBar value={turn} casting={host.casting!} actor={host.actor.id}/>:
    <PendingTurn effects={host.draft.effects} failed={turn===null}/>;
}

function BoundInventory({world,record,catalog,toolbar,showAttacks}:Props){
  const id=useId();
  const [open,setOpen]=useState(false);
  const [readingGear,keepGear]=useState<boolean>();
  const [filter,showFilter]=useState(false);
  const filterButton=useRef<HTMLButtonElement>(null);
  const combat=useContext(EncounterInventory);
  const saved=combat?.saved;
  const position=saved?.placement;
  const pinnedGear=!!(position&&showAttacks&&record.sheet.inventory?.trim());
  const panel=useRef<HTMLDetailsElement>(null);
  const [retrying,recover]=useState(false);
  const prepared=useContext(PreparedActor);
  const ready=prepared?.inventory.peek();
  const [scope,select]=useState<string|undefined>(ready?.campaign);
  const [view,show]=useState<View|undefined>(ready);
  const [busy,wait]=useState(false),[error,warn]=useState(""),[notice,announce]=useState("");
  const [editing,edit]=useState<Entry|"new">(),[through,at]=useState("");
  const identity={pc_id:record.pc_id,revision:record.revision,native_world_id:catalog.native_world_id,binding_version:catalog.binding_version};
  // The key above pins this instance to one actor, encounter and revision.
  // A mount, Strict Mode replay and the inventory shortcut share one read.
  const reading=useRef(false);
  const host=useContext(ItemHost);
  const [options,receive]=useState<TurnOptions|undefined>(()=>prepared?.actions?.peek());
  const waiting=!!host?.casting?.directions&&canInspect(host.actor)&&!options;
  const economy=view?.economy??options?.economy;
  useEffect(()=>{
    if(options?.economy&&!view?.economy)host?.publish?.(options.economy);
  },[options]);
  const preload=!!showAttacks||!!host?.casting;
  useEffect(()=>{
    if(preload&&!view)void load();
    else if(view?.economy)host?.publish?.(view.economy);
  },[preload]);
  async function load(campaign?:string,time="",write?:object,bond=false){
    if(reading.current)return;
    reading.current=true;
    wait(true);warn("");announce("");
    let saving=!!write;
    try{
      if(combat&&write)throw Error("Review inventory in Players.");
      if(write){
        await api(world,bond?"/inventory/attunement":"/inventory",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...identity,...write})});
        saving=false;edit(undefined);announce(bond?"Attunement record updated.":"Observation saved.");
      }
      show(undefined);select(campaign);at(time);
      const q=new URLSearchParams(Object.entries(identity).map(([k,v])=>[k,String(v)]));
      if(campaign!==undefined)q.set("campaign",campaign);
      if(time)q.set("through",time);
      // Combat uses a read-only POST. Never include the observation write in recovery.
      const fetchView=async():Promise<View>=>saved
        ?await (await import("../combat/combatApi")).readEncounterInventory(saved,record,combat?.run)
        :await (await api(world,"/inventory?"+q)).json();
      const read=()=>prepared?prepared.inventory.read():fetchView().then(value=>checkedInventory(value,saved));
      const result=await combatSheetRead(read,
        ()=>!!panel.current&&(preload||panel.current.open),()=>recover(true));
      if(result.economy&&panel.current)host?.publish?.(result.economy);
      // If the GM is already looking at the printed list, do not insert a
      // whole expanded group before it. Keep the World disclosure in place.
      if(pinnedGear&&readingGear===undefined)keepGear(!!panel.current?.open);
      show(result);select(result.campaign);
    }catch(err){
      if(bond&&saving)show(undefined);
      warn(err instanceof TypeError
        ?saving?"Save unconfirmed. Check inventory before saving again.":"World items unavailable. Retry from the sheet toolbar."
        :message(err));
    }finally{reading.current=false;wait(false);recover(false);}
  }
  function save(form:FormData){
    if(!view||!editing||busy)return;
    const value=(key:string)=>String(form.get(key)??"").trim();
    const state=value("state"),count=value("quantity"),magic=value("magic");
    if(count && (["transferred","consumed"].includes(state)?Number(count)>0:["possessed","stored","carried"].includes(state)&&Number(count)===0)){
      warn("Count the units still held. Use zero or leave blank if none remain.");return;
    }
    if(value("reference")&&(Number(count)!==1||!["possessed","carried"].includes(state))){
      warn("A reference identifies one held item. Use count 1 and Carried or Possessed, or remove the reference.");return;
    }
    void load(view.campaign,"",{campaign:view.campaign,graph_revision:view.graph_revision,expected:view.expected,
      operation_id:crypto.randomUUID(),...(editing==="new"?{name:value("name")}:{key:editing.key}),
      ...(value("reference")?{reference:{source:value("reference"),evidence:value("referenceEvidence")}}:{}),
      observation:{...binding(value),session:Number(value("session")),state,place:value("place"),quantity:count?Number(count):null,note:value("note"),
        light:value("feet")?{feet:Number(value("feet")),band:value("band"),...(value("additional_dim")?{additional_dim:Number(value("additional_dim"))}:{}),exposure:value("exposure"),magical:magic==="unknown"?null:magic==="magical"}:null}});
  }
  // Match the saved sheet occurrence keys without inventing any custody.
  // Printed occurrences are already pinned. Show them while World custody
  // loads, with no stock, approvals or actions until the scoped read succeeds.
  const printed:Entry[]=through||view||(!open&&!preload&&!error)?[]:(record.sheet.inventory??"").split(/\r?\n/).flatMap((line,index)=>
    line.trim()?[{key:"sheet:"+record.revision+":"+(index+1),name:line.trim(),source:"sheet",state:"unknown",
      place:"",quantity:null,stale:false,available:false,history:[],reviews:[]}]:[]);
  const rows=view?.items??printed;
  const gear=rows.filter(item=>item.source==="sheet");
  // The projection keys are one-based source lines, including duplicate names.
  // Preserve the printed order even if World returned an alphabetized view.
  if(pinnedGear){
    const ordinals=new Map(record.sheet.inventory.split(/\r?\n/).map((_,i)=>["sheet:"+record.revision+":"+(i+1),i]));
    gear.sort((a,b)=>(ordinals.get(a.key)??ordinals.size)-(ordinals.get(b.key)??ordinals.size));
  }
  const reserveWorld=pinnedGear&&(!view||readingGear);
  const groups=[
    {title:"World items",items:rows.filter(item=>item.source!=="sheet"),reserved:reserveWorld},
    {title:"Sheet gear",items:gear,reserved:false},
  ];
  const sheetQuery=new URLSearchParams(Object.entries({...identity,operation_id:record.operation_id}).map(([k,v])=>[k,String(v)])).toString();
  async function compareItems(request:Selection):Promise<Capacity>{
    if(saved)return (await import("../combat/combatApi")).compareEncounterItems(saved,record,combat?.run,request);
    const q=new URLSearchParams(sheetQuery);
    q.set("campaign",view!.campaign);
    q.set("through",through);
    return (await api(world,"/inventory/capacity?"+q,{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify(request)})).json();
  }
  const last=view?.attunement;
  const report=last&&"active" in last?last:undefined;
  function copyName(instance:string){
    const candidates=rows.filter(row=>row.reference?.instance&&row.reference.requirement!=="no_header_requirement");
    const row=candidates.find(r=>r.reference?.instance===instance);
    if(!row)return "Check item";
    const twins=candidates.filter(r=>r.name===row.name);
    return twins.length>1?row.name+" · "+(twins.indexOf(row)+1):row.name;
  }
  const canRecord=!combat&&view?.can_record_attunement===true&&!!view.active_view&&!!through&&!!view.campaign;
  function recordBond(change:{observation:Selection}|{undo:number}){
    if(!view||!canRecord||busy)return;
    void load(view.campaign,through,{campaign:view.campaign,session:Number(through),
      expected:view.expected,graph_revision:view.graph_revision,operation_id:crypto.randomUUID(),...change},true);
  }
  function slots(item:Entry){
    const ref=item.reference;
    if(!view||!ref?.instance||ref.requirement==="no_header_requirement")return null;
    const session=position?.session??Number(through);
    if(!view.active_view||!session)return !position&&!through?
      <small>Choose a campaign and session in Filters to check slots.</small>:null;
    return <ActiveItems key={view.active_view+ref.instance} view={view.active_view} items={view.items}
      instance={ref.instance} session={session} compare={compareItems} recorded={report?.active}
      save={canRecord?observation=>recordBond({observation}):undefined}/>;
  }
  const editor=<Editor sheetQuery={sheetQuery} key={editing==="new"?"new":editing?.key} world={world} items={rows} definitions={view?.definitions??{}} row={editing==="new"?undefined:editing} busy={busy} cancel={()=>{edit(undefined);warn("");}} save={save}/>;
  function closeFilters(){
    showFilter(false);
    filterButton.current?.focus();
  }
  // The filters disappear during a read. Keep keyboard focus on the results.
  const refreshEquipment=useRefreshEquipment();
  function readScope(campaign?:string,time=""){
    showFilter(false);
    jumpTo(panel.current);
    prepared?.inventory.clear();
    if(saved)refreshEquipment?.();
    void load(campaign,time);
  }
  const retry=!view&&!!error;
  const disabled=busy||!!editing;
  const features=host?<ImmediateActions {...host} onTurn={receive} compact={!!host.casting?.standard}/>:
    <><Funded view={view?.funding}/><ClassAbilities abilities={view?.abilities??[]}/></>;
  return <>
    {host?.casting?.standard&&<div className="sheet-action-strip">
      <StandardActions actor={host.actor} draft={host.draft} casting={host.casting} skills={record.sheet.skills} prepared={options?.menu} waiting={waiting}/>
      {features}
    </div>}
    {showAttacks&&<Attacks raw={record.sheet.attacks} view={view} busy={busy} failed={!!error&&!view}/>}
    {!host?.casting?.standard&&features}
    {toolbar&&createPortal(<>
      {saved&&host?.casting&&(economy?<AllowanceBar key={host.casting.key} value={economy} casting={host.casting} actor={host.actor.id}/>:
        (view||retry)&&host.casting.allowances?<FallbackTurn key={host.casting.key}/>:view?.item_turn?<ItemTurnStatus turn={view.item_turn}/>:host.casting.allowances?<PendingTurn effects={host.draft.effects}/>:null)}
      <button type="button" aria-controls={id} onClick={()=>{showFilter(false);jumpTo(panel.current);}}>↓ Inventory</button>
      {(combat||open||preload&&retry)&&<>
        <button type="button" disabled={disabled} onClick={()=>readScope(scope,through)}
          aria-label={retry?"Retry inventory":"Refresh inventory"} className="pc-inventory-refresh">
          <span aria-hidden="true">↻</span>{retry&&!combat?" Retry":<span className="pc-refresh-label">{retry?"Retry inventory":"Refresh inventory"}</span>}
        </button>
        {!combat&&<>
          {view?.can_review&&<button type="button" disabled={disabled} onClick={()=>{showFilter(false);edit("new");jumpTo(panel.current);}}>+ Item</button>}
          {view&&<button type="button" ref={filterButton} aria-expanded={filter}
            aria-controls={filter?id+"-filters":undefined} disabled={!!editing}
            onClick={()=>showFilter(!filter)}>Filters</button>}
          {retry&&(scope||through)&&<button type="button" onClick={()=>readScope("")}>Show World only</button>}
        </>}
      </>}
      {open&&filter&&!combat&&view&&(
      <form id={id+"-filters"} aria-label="Inventory filters" className="pc-inventory-filters"
        onKeyDown={e=>{
          if(e.key==="Escape"){e.preventDefault();e.stopPropagation();closeFilters();}
        }} key={view.campaign+":"+through} onSubmit={e=>{
        e.preventDefault();
        readScope(view.campaign,String(new FormData(e.currentTarget).get("time")??""));
      }}>
        {view.campaigns.length>0&&<select aria-label="Campaign" disabled={!!editing||busy} value={view.campaign} onChange={e=>readScope(e.target.value,through)}>
          <option value="">World only</option>{view.campaigns.map(c=><option key={c}>{c}</option>)}</select>}
        <input aria-label="Through session" placeholder="Session" name="time" disabled={!!editing||busy} type="number" min="1" defaultValue={through}/>
        <button disabled={!!editing||busy}>Show</button>
        {through&&<button disabled={busy} type="button" onClick={()=>readScope(view.campaign)}>Latest</button>}
      </form>
      )}
    </>,toolbar)}
    {saved&&!combat?.run&&<CombatEquipment revision={saved.revision}/>}
    <details id={id} ref={panel} className="pc-inventory" onToggle={e=>{
      if(e.target!==e.currentTarget)return;
      setOpen(e.currentTarget.open);
      if(!e.currentTarget.open)showFilter(false);
      else if(!view&&!busy&&!error)void load(scope,through);
    }}><summary>Inventory</summary>
    {busy&&!pinnedGear&&<p role="status">{retrying?"Reconnecting to World inventory…":"Checking inventory…"}</p>}
    {notice&&<p role="status">{notice}</p>}
    {error&&<p role="alert">{error}</p>}
    <div className="inv-context" data-pinned={pinnedGear||undefined}>
      {record.sheet.gold!=null&&<small>{record.sheet.gold} gp</small>}
      {view&&position&&<details className="inv-history"><summary>Inventory sources</summary>
        <small>{position.campaign} · S{position.session}
        {position.prior&&<> · Earlier inventory from {position.prior.campaign} through S{position.prior.through}</>}
        {" · Review in Players"}</small></details>}
      {view&&!position&&<small>{view.campaign||"World only"}{through&&" · Through session "+through+(canRecord?"":" · Read only")}</small>}
    </div>
    {last&&<div className="inv-tools">
      {report?<small>Attuned at S{report.session} · {report.active.length?
        report.active.map(copyName).join(", "):"None"}</small>
        :<small>Review attunement in Players.</small>}
      {report&&canRecord&&Number(through)===report.session&&<button type="button" disabled={busy}
        onClick={()=>recordBond({undo:report.version})}>Undo attunement {report.outcome==="begin"?"start":"end"} · {copyName(report.instance)}</button>}
    </div>}
    {view&&<>
      {!position&&!through&&!view.can_review&&<p>Link this character to the selected World or campaign before reviewing items.</p>}
      {editing==="new"&&editor}
      {!view.items.length&&<p>No items recorded in this scope.</p>}
    </>}
    {groups.map(({title,items,reserved})=>(reserved||items.length>0)&&<details key={title} open={!reserved||readingGear===false} className="inv-group">
      <summary>{title} <small>· {reserved&&!view?
        <span role="status">{error?"Unavailable":retrying?"Reconnecting to World inventory…":"Checking inventory…"}</span>:items.length}</small></summary>
      {items.map(item=><ItemCard slots={slots(item)} sheetQuery={sheetQuery} key={item.key} item={item} revision={record.revision}
        scope={{managed_world_id:world,native_world_id:catalog.native_world_id,binding_version:catalog.binding_version,
          revision_id:view?.graph_revision??"",scope_mode:"world",campaign_id:null}}>
        {item.reviews.at(-1)?.observation.binding&&<small>{view?.definitions?.[item.reviews.at(-1)!.observation.binding!.definition]?.name}</small>}
        {view&&<ItemAction item={item} view={view}/>}
        {item.available&&view?.can_review&&(editing===item?editor:<button disabled={busy||!!editing} onClick={()=>{showFilter(false);edit(item);}}>Update item</button>)}
      </ItemCard>)}
    </details>)}
    {error&&!view&&!busy&&!through&&!printed.length&&<small>No sheet items recorded</small>}
  </details></>;
}
