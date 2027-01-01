import {useLayoutEffect,useRef,useState, type ReactNode} from "react";
import {LevelOrder} from "./ClassPath";
import {GainHistory} from "./GainChoices";
import {CharacterReader, type ReaderProps} from "./CharacterReader";
import type {CoreSkills,ClassTraining,EquipmentTraining,EquipmentChoice,ClassGrowth,ClassSchedule,EntryCheck} from "./api";
import {Inventory} from "./Inventory";
import {abilities,scoreMethods, type Sheet} from "./importSheet";

const art:Record<string,string>={
 fighter:"M12 2l8 3v7q-1 6-8 10-7-4-8-10V5zM12 5v13M7 9h10",
 rogue:"M4 20l5-5m-3-3 6 6M8 13L17 4l4-1-1 5-9 8",
 sorcerer:"M12 2l3 7 7 3-7 3-3 7-3-7-7-3 7-3zM4 4l2 2m12 12 2 2",
 warlock:"M2 12Q12-2 22 12 12 26 2 12zM12 9a3 3 0 1 0 .01 0M12 2v3m0 14v3",
 ranger:"M4 4q16 0 16 16L4 4M3 21L21 3m-6 0h6M4 17l3 3",
 bard:"M4 4q-3 14 8 14T20 4M7 6h10M9 6v10M15 6v10M6 21h12",
};
export function Emblem({sheet}:{sheet:Sheet}) {
  const cls=sheet.classes.toLowerCase().split(/\s/)[0];
  return <span className={"pc-emblem "+cls.replace(/[^a-z]/g,"")} aria-hidden="true">
    <svg viewBox="0 0 24 24"><path d={Object.hasOwn(art,cls)?art[cls]:"M12 2l10 7-4 11H6L2 9zM12 2L6 20 22 9H2l16 11z"}/></svg>
  </span>;
}
const signed=(n:number|null)=>n==null?"—":n>=0?"+"+n:String(n);
export const title=(p:Sheet)=>p.level==null?(p.classes||"Character sheet"):p.classes.replace(/\s+\d+$/,"")+" · Level "+p.level;
export const labels:Record<string,string>={name:"Character",classes:"Class & level",starting_class:"Starting class",subclasses:"Subclass",level:"Level",player:"Player",species:"Species",background:"Background",ac:"Armor class",max_hp:"Max HP",current_hp:"Current HP",initiative:"Initiative",speed:"Speed",proficiency:"Proficiency",attacks:"Attacks",spellcasting:"Spellcasting",inventory:"Inventory",gold:"Gold",abilities:"Ability",saves:"Save",skills:"Skill",senses:"Passive"};
function flatten(p:Sheet) {
  const fields=new Map<string,string>();
  for(const [k,v] of Object.entries(p)) {
    if(k==="extraction") continue;
    if(k==="equipment_choices"){
      const readable=(s:string)=>s.replace(/^equipment_weapon_/,"").replaceAll("_"," ");
      for(const [key,values] of Object.entries(p.equipment_choices?.picks??{}))
        fields.set("Equipment · "+readable(key),values.map(readable).sort().join(", "));
      continue;
    }
    if(k==="feature_choices"){
      const readable=(s:string)=>s.replaceAll("_"," ");
      for(const [key,values] of Object.entries(p.feature_choices?.picks??{}))
        fields.set("Feature · "+readable(key),values.map(readable).sort().join(", "));
      continue;
    }
    if(k==="spell_rosters"){
      for(const [owner,choice] of Object.entries(p.spell_rosters??{})){
        const label=owner.charAt(0).toUpperCase()+owner.slice(1)+" "+choice.rank;
        const names=(ids:string[])=>ids.map(id=>id.replace(/^spell_/,"").replaceAll("_"," ")).sort().join(", ");
        for(const id of choice.collection??[])fields.set(owner.charAt(0).toUpperCase()+owner.slice(1)+" spellbook · "+names([id]),"Recorded");
        if(choice.cantrips.length)fields.set(label+" cantrips",names(choice.cantrips));
        fields.set(label+" prepared"+(choice.collection?" from book":""),names(choice.prepared));
      }
      continue;
    }
    if(k==="class_path"){
      p.class_path?.order.forEach((owner,i)=>fields.set("Level "+(i+1)+" class",owner));
      for(const {rank,scores} of p.class_path?.observations??[]){
        for(const [axis,value] of Object.entries(scores))
          fields.set("Before level "+rank+" · "+axis.toUpperCase(),String(value));
      }
      continue;
    }
    if(k==="elective_choices"&&p.elective_choices){
      fields.set("Feat background",p.background);
      p.elective_choices.gains?.forEach((v,i)=>fields.set("Level "+(i+2)+" HP gain",v==="fixed"?v:"roll "+v));
      p.elective_choices.choices.forEach((a,i)=>{
        const name=a.choice.replace(/^(feat|boon)_/,"").replaceAll("_"," ");
        const facts=Object.entries(a.scores??{}).map(([k,n])=>k.toUpperCase()+" "+n);
        fields.set("Choice "+(i+1)+" · "+(a.rank?"Level "+a.rank:"Origin"),[name,a.variant,...facts,...Object.entries(a.increase??{}).map(([k,n])=>k.toUpperCase()+" +"+n)].filter(Boolean).join(" · "));
      });
      continue;
    }
    if(k==="starting_skills"&&p.starting_skills){
      const trainingName=(key:string)=>key.replace(/^(equipment_tool_|skill_|feat_)/,"").replaceAll("_"," ").replaceAll("/"," · ");
      p.starting_skills.grants?.awards.forEach((award,i)=>{
        const source=trainingName(award.source);
        fields.set("Training "+(i+1)+" · "+source+" · "+(award.rank?"Level "+award.rank:"Origin"),
          award.selected.map(trainingName).join(", "));
      });
      fields.set("Starting skills",p.starting_skills.selected.map(key=>key.replace(/^skill_/,"").replaceAll("_"," ")).join(", "));
      continue;
    }
    if(k==="starting_scores"&&p.starting_scores){
      const entry=p.starting_scores;
      fields.set("Starting scores",scoreMethods[entry.method]);
      abilities.forEach((name,i)=>{
        const axis=name.toLowerCase(),dice=entry.rolls?.[i];
        fields.set("Starting "+name,(dice?dice.join(", ")+" → ":"")+entry.base[axis]+" + "+entry.delta[axis]);
      });
      continue;
    }
    if(v && typeof v==="object") {
      for(const [name,value] of Object.entries(v)) if(value!=null) fields.set(labels[k]+" · "+name,String(value));
    } else if(v!=null && v!=="") fields.set(labels[k],String(v));
  }
  return fields;
}
export function Changes({before,after}:{before:Sheet;after:Sheet}){
  const a=flatten(before), b=flatten(after);
  const changes=[...new Set([...a.keys(),...b.keys()])].filter(k=>a.get(k)!==b.get(k));
  return <div className="pc-changes"><strong>{before.level==null||after.level==null?"Sheet comparison":"Level "+before.level+" → "+after.level} · {changes.length} changes</strong>
    {changes.map(k=><div key={k}><b>{k}</b> {a.get(k)??"—"} → {b.get(k)??"—"}</div>)}</div>;
}
// Both hosts pass the exact sheet occurrence. Only the current occurrence
// can read and review World inventory, even when opened from an old encounter.
type SheetProps=(ReaderProps|{opening:string;unavailable:boolean})&{pending?:boolean;turnPending?:boolean;commands?:ReactNode};
function SkillRows({sheet,rows}:{sheet:Sheet;rows?:CoreSkills}){
  const keys=new Set([...Object.keys(sheet.skills),...Object.keys(rows??{})]);
  return <>
    {rows&&<p className="pc-score-source">Core skills include recorded training. Other bonuses may change the sheet values.</p>}
    {sheet.starting_skills&&!rows&&<span className="pc-score-source">Core skills unavailable. Showing recorded skills.</span>}
    {[...keys].map(k=>{
      const row=rows&&Object.hasOwn(rows,k)?rows[k]:undefined;
      const saved=sheet.skills[k];
      return <div className="pc-line" key={k}>
        <span>{k.length===3?k.toUpperCase():k}{!!row?.sources.length&&<span className="pc-score-source"> · {row.sources.join(" + ")}</span>}</span>
        <b>{!row||row.value===saved?signed(saved):<>{saved!=null&&"Sheet "+signed(saved)+" · "}Core {signed(row.value)}</>}</b>
      </div>;
    })}
  </>;
}

function SavingThrows({sheet,training}:{sheet:Sheet;training?:ClassTraining}){
  const values=training?.values;
  const keys=Array.from(new Set([...Object.keys(sheet.saves),...Object.keys(values??{})]));
  return <>
    {training?.hold&&<small>Starting class unknown. Showing sheet saves only.</small>}
    {values&&<small>Class saves before other bonuses. Sheet values stay unchanged.</small>}
    {keys.map(k=>{
      const row=values?.[k],saved=sheet.saves[k];
      const owners=[...new Set(Object.values(row?.sources??{}))];
      return <div className="pc-line" key={k}>
        <span>{k.toUpperCase()}{owners.length>0&&<small> · {owners.map(owner=>owner.charAt(0).toUpperCase()+owner.slice(1)).join(" + ")}</small>}</span>
        <b>{!row?signed(saved):row.value==null?<>{saved!=null&&"Sheet "}{signed(saved)}</>:
          saved===row.value?signed(saved):<>{saved!=null&&`Sheet ${signed(saved)} · `}Class {signed(row.value)}</>}</b>
      </div>;
    })}
  </>;
}

function EarnedDice({growth}:{growth:ClassGrowth}){
  const dice=Object.entries(growth.pools).map(([faces,count])=>count+"d"+faces);
  const reason=growth.hold==="initial_source"?"Starting class unknown.":
    growth.hold==="score"?"Constitution unknown.":"Fixed gain below the supported minimum.";
  return <div>
    <b>Hit Dice earned</b> {dice.join(" + ")}
    {growth.base!=null&&<> · <b>Fixed base HP</b> {growth.base}</>}
    <div><small>{growth.base==null?"Base HP unavailable. "+reason:
      "Uses current Constitution and fixed gains, before feature bonuses."}</small></div>
  </div>;
}

function TrainedEquipment({training}:{training:EquipmentTraining}){
  const count=training.groups.reduce((n,g)=>n+g.items.length,0);
  return <details className="pc-entry">
    <summary>Equipment training{count>0&&" · "+count}{(training.missing_first||training.pending.length>0)&&" · Incomplete"}</summary>
    {training.missing_first&&<div>Starting class unknown. Only confirmed choices are shown.</div>}
    {training.pending.map(name=><div key={name}>{name} · choice unrecorded</div>)}
    {training.groups.map((g,i)=><div key={i}>
      <b>{g.category} {g.kind}</b> <small>· {g.sources.join(" · ")}</small>
      <div>{g.items.join(", ")}</div>
    </div>)}
  </details>;
}

function EquipmentOptions({menu}:{menu:EquipmentChoice}){
  const {track,title,limit,maximum,after,properties,incomplete}=menu;
  const count=Object.values(properties).reduce((n,items)=>n+items.length,0);
  return <details className="pc-entry">
    <summary>{title} · {track.charAt(0).toUpperCase()+track.slice(1)} · {limit} choices{incomplete&&" · Incomplete"}</summary>
    {menu.selected&&<div><b>Selected</b> · {menu.selected.join(", ")}</div>}
    <div>Replace up to {maximum} after a {after.replaceAll("_"," ")}.</div>
    {incomplete&&<small>Training incomplete. Only confirmed options are shown.</small>}
    <div><b>{count} eligible</b>{!menu.selected&&" · Options only"}</div>
    {Object.entries(properties).map(([label,items])=><div key={label}>
      <b>{label}</b> · {items.join(", ")}
    </div>)}
  </details>;
}

function ClassProgression({sources,growth,training,menus}:{menus?:EquipmentChoice[];sources?:Record<string,ClassSchedule>;growth?:ClassGrowth;training?:EquipmentTraining}){
  return <details className="pc-progression">
    <summary>Class progression</summary>
    {growth&&<EarnedDice growth={growth}/>}
    {training&&<TrainedEquipment training={training}/>}
    {menus?.map(menu=><EquipmentOptions key={menu.track+":"+menu.title} menu={menu}/>)}
    {sources&&<small>SRD 5.2.1 · Eligible features by class level</small>}
    {Object.entries(sources??{}).map(([key,source])=>{
      const levels=new Map<number,string[]>();
      for(const {level,title,repeat,choices,improvements,change_after} of source.entries){
        const labels=levels.get(level)??[];
        const detail=choices===null?"choice unrecorded":(choices??improvements)?.join(", ");
        const window=change_after?.map(v=>v.replaceAll("_"," ")).join(" or ");
        labels.push((detail?title+" — "+detail:repeat?title+" (again)":title)+(window?" · change after "+window:""));
        levels.set(level,labels);
      }
      return <div key={key}>
        <strong>{key.charAt(0).toUpperCase()+key.slice(1)} {source.level}</strong>{source.starting&&<small> · Starting class</small>}
        {Object.entries(source.limits??{}).map(([id,limit])=>
          <div key={id}>{limit.column} · <b>Max {limit.capacity}</b></div>)}
        {source.selected&&<div><b>{source.selected}</b></div>}
        {Array.from(levels,([level,names])=><div key={level}>
          <b>Level {level}</b> · {names.join(" · ")}
        </div>)}
        {source.pending&&<small>Subclass choice unavailable here. Only base class features are shown.</small>}
      </div>;
    })}
  </details>;
}

function EntryScores({entry}:{entry:EntryCheck}){
  const {minimum,checks,candidates}=entry;
  const title=(key:string)=>key.charAt(0).toUpperCase()+key.slice(1);
  const passing=Object.keys(candidates).filter(k=>candidates[k]===true).map(title);
  return <details className="pc-entry">
    <summary>Multiclass requirements</summary>
    <div><b>New classes meeting the score check</b> · {passing.join(", ")||"None confirmed"}</div>
    <p>Each current class and the new class need {minimum} or higher in the abilities shown.</p>
    {Object.entries(checks).sort(([a],[b])=>Number(a in candidates)-Number(b in candidates)).map(([key,group])=>
      <div key={key} className="pc-line">
        <span>{title(key)}{!(key in candidates)&&" (current)"}</span>
        <span>{group.fields.map(f=>f.slice(0,3).toUpperCase()).join(group.mode==="all"?" and ":" or ")}
          {" · "}{group.met===null?"Missing score":group.met?"Met":"Too low"}</span>
      </div>)}
  </details>;
}

export function CharacterSheet({pending=false,turnPending=false,commands,...props}:SheetProps){
  const [inventoryBar,setInventoryBar]=useState<HTMLDivElement|null>(null);
  const identity="opening" in props?null:JSON.stringify([props.world,props.catalog.native_world_id,
    props.catalog.binding_version,props.record.pc_id,props.record.operation_id]);
  const navbar=useRef<HTMLElement>(null);
  const paper=useRef<HTMLElement>(null);
  useLayoutEffect(()=>{
    const bar=navbar.current;
    if(!bar||typeof ResizeObserver==="undefined")return;
    function measure(){
      const page=paper.current;
      if(!page||!bar)return;
      const {height,bottom}=bar.getBoundingClientRect();
      page.style.setProperty("--sheet-nav-height",height+"px");
      // Opening inventory may wrap the commands onto another line.
      const target=page.querySelector<HTMLElement>(".pc-inventory[open] > summary:focus");
      if(target){
        const box=target.getBoundingClientRect();
        if(box.top<bottom&&box.bottom>bar.getBoundingClientRect().top)target.scrollIntoView?.({block:"start"});
      }
    }
    const observer=new ResizeObserver(measure);
    observer.observe(bar);
    measure();
    return ()=>observer.disconnect();
  },[identity]);
  // Preserve the actual command nodes (including focus) as the pin resolves.
  function navigation(title:ReactNode,stats?:ReactNode){
    return <nav ref={navbar} className="pc-sheet-nav" aria-label="Character sheet" hidden={pending}>
      {title}
      <div ref={setInventoryBar} className="pc-inventory-actions"/>
      {commands&&<div className="pc-sheet-commands">{commands}</div>}
      {stats}
    </nav>;
  }
  if("opening" in props)return <>{navigation(
    <div className="pc-row pc-identity"><div><h2>{props.opening}</h2>
      <span role={props.unavailable?"alert":"status"}>{props.unavailable?"Pinned sheet unavailable. Reopen to retry.":"Opening player sheet…"}</span>
    </div></div>
  )}</>;
  const {world,catalog,record}=props;
  const p=record.sheet;
  const progression=record.progression?.total===p.level?record.progression:undefined;
  const benefits=Object.values(progression?.selection??{}).flatMap(row=>row.benefits??[]);
  const skills=benefits.flatMap(row=>row.check.skills);
  const current=catalog.sheets.find(s=>s.pc_id===record.pc_id);
  const earned=p.elective_choices?.advances?progression?.advancement:undefined;
  const pools=earned?.growth?.pools??progression?.growth?.pools;
  const latest=current?.revision===record.revision&&current.operation_id===record.operation_id;
  const combat=!!props.combatSpells;
  const heading=<div className="pc-row pc-identity">{!combat&&<Emblem sheet={p}/>}<div><h2>{p.name}</h2>
      {[p.species,p.classes,p.background].filter(Boolean).join(" · ")}{p.player && <div>Played by {p.player}</div>}</div></div>;
  const stats=<div className="pc-stats" role="group" aria-label={"Sheet v"+record.revision+" statistics"}>{[[combat?"Sheet AC":"Armor class",p.ac],["Max HP",p.max_hp],[combat?"Init":"Initiative",signed(p.initiative)],["Speed",p.speed]].map(([k,v])=>
      <div key={k}><b>{k}</b><strong>{v==null||v===""?"—":v}</strong></div>)}</div>;
  return <>
    {navigation(combat&&heading,combat&&p.level!=null&&stats)}
    <section ref={paper} key={identity} className="pc-paper">
    {!combat&&heading}
    <div className={p.level!=null?"pc-columns":undefined}>
    {p.level!=null&&<div>
    {!combat&&stats}
    <details open><summary>Ability scores</summary>
    {p.level===1&&p.starting_scores&&<span className="pc-score-source">{scoreMethods[p.starting_scores.method]} · {p.background} increases included</span>}
    <div className="pc-abilities">{abilities.map(name=>{
      const k=name.slice(0,3).toLowerCase(), value=p.abilities[k];
      return <div key={k}><b>{k}</b><strong>{value??"—"}</strong>{value==null?"—":signed(Math.floor((value-10)/2))}</div>;
    })}</div>
    {earned&&<details><summary>Scores from advancement</summary>
      <small>Starting scores and earned increases. The sheet above keeps its printed values.</small>
      {earned.changes.map((change,i)=><div className="pc-line" key={i}>
        <span>Level {change.rank} · {change.label}</span>
        <b>{Object.keys(change.increase).map(k=>k.toUpperCase()+" → "+change.scores[k]).join(" · ")}</b>
      </div>)}
      <div className="pc-abilities">{abilities.map(name=>{
        const k=name.slice(0,3).toLowerCase();
        return <div key={k}><b>{k}</b><strong>{earned.scores[k]}</strong>{signed(earned.modifiers[k])}</div>;
      })}</div>
    </details>}
    <div className="pc-line">Proficiency bonus <b title={progression&&`SRD 5.2.1 · Level ${progression.total}`}>
      {!progression||p.proficiency===progression.bonus?signed(p.proficiency):
        <>{p.proficiency!=null&&`Sheet ${signed(p.proficiency)} · `}SRD {signed(progression.bonus)}</>}
    </b></div>
    <div className="pc-line">Passive senses <span>{Object.entries(p.senses).map(([k,v])=>k+" "+(v??"—")).join(" · ")}</span></div>
    {p.current_hp!=null && <div className="pc-line">Recorded HP <b>{p.current_hp}</b></div>}
    {p.class_path&&<LevelOrder path={p.class_path} result={progression?.class_path} earned={earned?.entries}/>}
    {progression?.entry&&<EntryScores entry={progression.entry}/>}
    </details>
    {p.elective_choices?.gains&&<>
      {earned?.growth?<GainHistory growth={earned.growth} gains={p.elective_choices.gains} order={p.class_path?.order}/>:
        <small>Recorded HP gains unavailable for comparison.</small>}
      {pools&&<small>{earned?.growth&&"Before other bonuses · "}Hit Dice earned {Object.entries(pools).map(([die,count])=>count+"d"+die).join(" + ")}</small>}
    </>}
    {p.equipment_choices&&!progression?.equipment_choices?.some(m=>m.selected?.length)&&
      <small>Recorded equipment choices couldn’t be verified for this revision.</small>}
    {p.feature_choices&&!Object.values(progression?.milestones??{}).some(s=>s.entries.some(e=>e.choices?.length))&&
      <small>Recorded feature choices couldn’t be verified for this revision.</small>}
    {(progression?.milestones||(!p.elective_choices?.gains&&progression?.growth))&&<ClassProgression menus={progression.equipment_choices} training={progression.equipment_training} sources={progression.milestones} growth={p.elective_choices?.gains?undefined:progression.growth}/>}
    {p.elective_choices&&<details><summary>Feats & styles</summary>
      {progression?.feats?.length?progression.feats.map((v,i)=><p key={i}>
        <strong>{v.label}{v.variant?" · "+v.variant:""}</strong>
        <small> · {v.rank?"Level "+v.rank+" · ":""}{v.source}</small></p>):<small>Feat comparison unavailable.</small>}
    </details>}
    <details><summary>Saving throws & skills</summary>
      <SavingThrows sheet={p} training={progression?.training}/>
      {progression?.training_pending&&<small>Subclass training awaits a choice in Players.</small>}
      {!!progression?.training_awards?.length&&<details><summary>Additional training</summary>
        {progression.training_awards.map(({label,rank,items},i)=><p key={i}>
          <b>{label}</b> · {rank?"Level "+rank:"Origin"} · {items.join(", ")}
        </p>)}</details>}
      {progression?.benefits_unverified&&<small>Feature benefits unavailable. Review class choices in Players.</small>}
      {benefits.map(({label,check})=><div key={label}>
        <b>{label}</b> · {check.bonus===null?"Needs "+check.modifier:"+"+check.bonus} on {check.axis.toUpperCase().slice(0,3)} checks
        {" ("+check.skills.map(id=>id.replace(/^skill_/,"").replaceAll("_"," ")).join(", ")+")"}
      </div>)}
      {new Set(skills).size<skills.length&&<small>Overlapping bonuses shown separately. Check which apply before adding.</small>}
      <SkillRows sheet={p} rows={progression?.core_skills}/></details>
    </div>}
    <div>
    {pending&&p.level!=null&&<details open>
    <summary>Attacks</summary><div className="pc-lines">{p.attacks||"No attacks recorded"}</div>
    </details>}
    {!pending&&<Inventory turnPending={turnPending} showAttacks={p.level!=null} toolbar={inventoryBar} world={world} catalog={catalog} record={record} historical={!latest}/>}
    {pending?<p role="status">Checking saved reading…</p>:<CharacterReader {...props} turnPending={turnPending}/>}
    {p.level==null&&<details><summary>Saved fields</summary>{[...flatten(p)].map(([key,value])=><div key={key}><b>{key}</b> · {value}</div>)}</details>}
    </div></div>
  </section></>;
}
