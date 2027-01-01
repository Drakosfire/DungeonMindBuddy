import {useEffect,useLayoutEffect,useRef,useState} from "react";
import {api,type Catalog,type Snapshot,type SourceChoices} from "./api";
import {ReplacementRules} from "./Spells";
import type {Sheet,SpellRoster} from "./importSheet";

type Source=Pick<SourceChoices,"change"|"cantrip_change"|"benefits">&{rank:number;book:boolean;cantrips:number;prepared:number;options:{id:string;label:string;tier:number}[]};
type Menu={program:string;sources:Record<string,Source>};
const title=(owner:string)=>owner.charAt(0).toUpperCase()+owner.slice(1);

function Picker({owner,menu,program,saved,apply,cancel}:{
  owner:string;menu:Source;program:string;saved?:SpellRoster;apply:(list:SpellRoster)=>void;cancel:()=>void;
}){
  const [search,filter]=useState("");
  const [selectedOnly,showSelected]=useState(false);
  const [ids,select]=useState(()=>new Set(saved?[...saved.cantrips,...saved.prepared]:[]));
  const [inBook,viewBook]=useState(false);
  const [observed,record]=useState(()=>new Set(saved?.collection??[]));
  const picked=menu.options.filter(o=>ids.has(o.id));
  const cantrips=picked.filter(o=>!o.tier).map(o=>o.id);
  const prepared=picked.filter(o=>o.tier).map(o=>o.id);
  const additions=prepared.filter(id=>!observed.has(id));
  const needsConfirmation=menu.book&&additions.length>0;
  const entries=menu.options.filter(o=>o.tier&&observed.has(o.id));
  const staleBook=entries.length!==observed.size||
    (observed.size>0&&!menu.book)||!!(saved?.collection&&saved.program!==program);
  const visible=menu.options.filter(o=>{
    if(inBook&&!o.tier)return false;
    if(selectedOnly&&!(inBook?observed:ids).has(o.id))return false;
    return o.label.toLowerCase().includes(search.trim().toLowerCase());
  });
  const ready=!staleBook&&prepared.length===menu.prepared&&cantrips.length===menu.cantrips&&!needsConfirmation;
  function toggle(id:string,checked:boolean){
    const next=new Set(inBook?observed:ids);
    if(checked)next.add(id);else next.delete(id);
    if(inBook)record(next);else select(next);
  }
  return <div className="pc-spell-picker" onKeyDown={event=>{
    if(event.key==="Escape"){event.preventDefault();event.stopPropagation();cancel();}
  }}>
    <strong>{title(owner)} · {menu.rank}</strong>
    {menu.benefits?.map(({label,amount})=><small key={label}>{label} · +{amount} cantrip{amount===1?"":"s"} included</small>)}
    <ReplacementRules label={title(owner)} source={menu}/>
    {menu.book&&<div className="pc-row">
      <button type="button" className="pc-choice" aria-pressed={!inBook} onClick={()=>{viewBook(false);filter("");showSelected(false);}}>Preparation</button>
      <button type="button" className="pc-choice" aria-pressed={inBook} onClick={()=>{viewBook(true);filter("");showSelected(false);}}>Spellbook · {observed.size}</button>
    </div>}
    <div className="pc-row" aria-live="polite">
      {!inBook&&!!menu.cantrips&&<>Cantrips {cantrips.length}/{menu.cantrips} · </>}
      {inBook?"Record spells in your book.":"Prepared "+prepared.length+"/"+menu.prepared}
      <button type="button" className="pc-choice" aria-pressed={selectedOnly} onClick={()=>{showSelected(!selectedOnly);filter("");}}>{selectedOnly?"Show all":"Selected"}</button>
    </div>
    {staleBook?<small role="alert">Some recorded book spells are unavailable here. Check the class and level or cancel and clear this list to start over.</small>:
      picked.length!==ids.size&&<small role="alert">Some prior choices are unavailable. Applying this list drops them.</small>}
    <input autoFocus type="search" aria-label="Find a spell" placeholder="Find a spell" value={search}
      onChange={e=>filter(e.target.value)} onKeyDown={e=>{if(e.key==="Enter")e.preventDefault();}}/>
    <div className="pc-spell-options">
      {!visible.length&&<small>{selectedOnly?"No matching selections.":"No matching options at this class level."}</small>}
      {visible.map(({id,label,tier})=><label key={id}>
        <input type="checkbox" checked={(inBook?observed:ids).has(id)}
          disabled={inBook?ids.has(id)&&observed.has(id):
            !ids.has(id)&&(tier?prepared.length>=menu.prepared:cantrips.length>=menu.cantrips)}
          onChange={e=>toggle(id,e.target.checked)}/>
        {label}<small>{inBook&&ids.has(id)?"Prepared · ":!inBook&&observed.has(id)?"In book · ":""}{tier?"Level "+tier:"Cantrip"}</small>
      </label>)}
    </div>
    {inBook&&<small>Unprepare a spell before removing it from your book.</small>}
    <div className="pc-row">
      <button type="button" onClick={cancel}>Cancel</button>
      {needsConfirmation&&!staleBook&&<button type="button" onClick={()=>record(new Set([...observed,...additions]))}>
        Add {additions.length} prepared {additions.length===1?"spell":"spells"} to book
      </button>}
      <button type="button" disabled={!ready} onClick={()=>apply({program,rank:menu.rank,cantrips,prepared,
        ...(menu.book?{collection:[...observed]}:{})})}>Use list</button>
    </div>
  </div>;
}

type Budget={within_limit:boolean;removed:number;allowance:number;growth:number};

type Witness=NonNullable<Sheet["feature_choices"]>;
type Retained={before:Witness;after:Witness};

function witness(features:Sheet["feature_choices"],source:Source|SourceChoices,list:SpellRoster):Witness|undefined{
  if(!features||!source.benefits?.length||list.cantrips.length!==source.cantrips)return;
  const picks:Witness["picks"]={};
  for(const {group,option} of source.benefits){
    const selected=features.picks[group];
    if(!selected?.includes(option))return;
    picks[group]=selected;
  }
  return {program:features.program,picks};
}

function CheckChange({world,catalog,sheet,owner,before,after,retained}:{
  retained?:Retained;
  world:string;catalog:Catalog;sheet:Sheet;owner:string;before:SpellRoster;after:SpellRoster;
}){
  const [result,show]=useState<{prepared:Budget;cantrips?:Budget}>();
  const [busy,work]=useState(false);
  const [error,fail]=useState("");
  const pending=useRef<AbortController|null>(null);
  useEffect(()=>()=>pending.current?.abort(),[]);
  const moment=before.rank===after.rank?"refresh":"advance";

  async function compare(){
    const controller=new AbortController();
    pending.current=controller;
    const {signal}=controller;
    fail("");work(true);
    try{
      const response=await api(world,"/class-options",{method:"POST",signal,headers:{"Content-Type":"application/json"},
        body:JSON.stringify({native_world_id:catalog.native_world_id,binding_version:catalog.binding_version,
          classes:sheet.classes,level:sheet.level,view:"compare_spells",owner,moment,before,after,retained})});
      const data=await response.json();
      const valid=(row:Budget)=>row&&typeof row.within_limit==="boolean"&&
        [row.allowance,row.removed,row.growth].every(n=>Number.isInteger(n)&&n>=0);
      if(!valid(data?.prepared)||(after.cantrips.length?!valid(data.cantrips):data.cantrips!==undefined))
        throw Error("Spell comparison unavailable. Retry.");
      if(!signal.aborted)show(data);
    }catch(e){
      if(!signal.aborted)fail(e instanceof Error?e.message:"Couldn’t compare these lists.");
    }finally{if(!signal.aborted)work(false);}
  }
  const describe=(name:string,row:Budget)=><div role={row.within_limit?"status":"alert"}>
    {name} · {row.removed} replaced, {row.allowance} allowed{row.growth?" · "+row.growth+" new":""}
    {!row.within_limit&&" · Over limit"}
  </div>;
  const event=moment==="refresh"?"Long Rest":title(owner)+" level gain";
  return result?<div>
    <small>{event} · Compared with saved list</small>
    {result.cantrips&&describe("Cantrips",result.cantrips)}
    {describe("Prepared",result.prepared)}
    {(!result.prepared.within_limit||result.cantrips?.within_limit===false)&&"Edit your choices or keep this as a sheet correction."}
  </div>:<>
    <button type="button" disabled={busy} onClick={compare}>{busy?"Checking…":"Check "+event}</button>
    {error&&<small role="alert">{error}</small>}
  </>;
}

// One draft per class. Remount when class levels or the World binding change.
export function SpellChoices({world,catalog,sheet,set,mark,priorRecord}:{
  priorRecord?:Snapshot;
  world:string;catalog:Catalog;sheet:Sheet;set:(s:Sheet)=>void;mark:(v:boolean)=>void;
}){
  const [attempt,load]=useState(0);
  const [menu,show]=useState<Menu>();
  const [error,fail]=useState("");
  const [owner,edit]=useState("");
  const {native_world_id,binding_version}=catalog;
  const {classes,level,spell_rosters:saved}=sheet;
  const request=JSON.stringify({native_world_id,binding_version,classes,level,view:"spells",
    starting_class:sheet.starting_class,subclasses:sheet.subclasses,feature_choices:sheet.feature_choices});

  useEffect(()=>{
    if(!attempt)return;
    const controller=new AbortController();
    const {signal}=controller;
    fail("");
    void api(world,"/class-options",{method:"POST",headers:{"Content-Type":"application/json"},signal,
      body:request})
      .then(r=>r.json()).then(data=>{if(!signal.aborted)show(data);})
      .catch(e=>{if(!signal.aborted)fail(e.message||"Unable to load spell lists.");});
    return ()=>controller.abort();
  },[world,request,attempt]);

  const returnKey=useRef("");
  const trigger=useRef<HTMLButtonElement>(null);
  useLayoutEffect(()=>{
    if(!owner&&returnKey.current){
      trigger.current?.focus();
      returnKey.current="";
    }
  },[owner]);
  function choose(key:string){
    if(!key)returnKey.current=owner;
    edit(key);mark(!!key);
  }
  function record(key:string,list?:SpellRoster){
    const next={...sheet}, updated={...saved};
    if(list)updated[key]=list;else delete updated[key];
    if(Object.keys(updated).length)next.spell_rosters=updated;
    else delete next.spell_rosters;
    set(next);choose("");
  }
  const owners=[...new Set([...Object.keys(menu?.sources??{}),...Object.keys(saved??{})])];
  return <details className="pc-choices" onToggle={e=>{if(e.currentTarget.open&&!attempt)load(1);}}>
    <summary>Spell lists{saved?" · recorded":""}</summary>
    {error?<div role="alert">{error} <button type="button" onClick={()=>load(n=>n+1)}>Retry</button></div>:
      !menu?<small>Checking class levels…</small>:!owners.length?<small>No class spell list at this level.</small>:
      <small>Include extra class picks. Leave always-prepared spells out.</small>}
    {owner&&menu?<Picker owner={owner} menu={menu.sources[owner]} program={menu.program}
      saved={saved?.[owner]} apply={list=>record(owner,list)} cancel={()=>choose("")}/>:
      owners.map(key=>{
        const source=menu?.sources[key], prior=saved?.[key], original=priorRecord?.sheet.spell_rosters?.[key];
        const previous=priorRecord?.progression;
        const oldSource=previous&&!previous.benefits_unverified&&previous.total===priorRecord?.sheet.level&&
          previous.milestones?.[key]?.level===original?.rank?previous.selection?.[key]:undefined;
        const before=original&&oldSource&&witness(priorRecord?.sheet.feature_choices,oldSource,original);
        const after=prior&&source&&witness(sheet.feature_choices,source,prior);
        const retained=before&&after&&JSON.stringify(before.picks)===JSON.stringify(after.picks)?{before,after}:undefined;
        const ordinary=!source?.benefits?.length&&(!priorRecord?.sheet.feature_choices||
          (oldSource&&!oldSource.benefits?.length&&original?.cantrips.length===oldSource.cantrips));
        return <div key={key} className="pc-row">
          {source?<button ref={key===returnKey.current?trigger:undefined} type="button" onClick={()=>choose(key)}>{prior?"Edit":"Choose"} {title(key)} spells</button>:title(key)}
          {prior&&menu&&(!source||prior.rank!==source.rank||prior.program!==menu.program?
            <small>Review changed list</small>:prior.cantrips.length!==source.cantrips&&
            <small>{source.benefits?.length&&prior.cantrips.length<source.cantrips?
              "Choose the extra "+title(key)+" cantrip.":"Review "+title(key)+" cantrips."}</small>)}
          {original&&prior&&source&&prior.cantrips.length===source.cantrips&&(ordinary||retained)&&menu&&prior.rank===source.rank&&prior.program===menu.program&&
            original.program===menu.program&&[0,1].includes(prior.rank-original.rank)&&
            JSON.stringify(original)!==JSON.stringify(prior)&&
            <CheckChange retained={retained} key={JSON.stringify([original,prior,retained])} before={original} after={prior}
              owner={key} world={world} catalog={catalog} sheet={sheet}/>}
          {prior&&<button type="button" onClick={()=>record(key)}>Clear {title(key)} list</button>}
        </div>;
      })}
  </details>;
}
