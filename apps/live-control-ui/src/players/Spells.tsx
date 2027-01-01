import {useState} from "react";
import type {SlotCapacity,Snapshot,SourceChoices} from "./api";
import type {Reading} from './Reading';
import {SpellRow,type SpellAction} from '../spells/SpellRow';
import type {Spell} from '../spells/reference';

type Row=Spell&{id:string;caster:string;ability:string};
export function occurrences(spans:Reading['evidence']['spans']):Row[]{
  const fields=new Map<string,string[]>();
  for(const {page,locator,text} of spans){
    if(!locator?.field?.startsWith('spell'))continue;
    const key=page+':'+locator.field;
    fields.set(key,[...fields.get(key)??[],text.trim()]);
  }
  return spans.flatMap(({id,text,page,locator})=>{
    const index=locator?.field?.match(/^spellName(\d+)$/)?.[1];
    if(!index||!text.trim())return [];
    let ambiguous=false;
    function field(name:string,suffix=index){
      const values=fields.get(page+':spell'+name+suffix)??[];
      if(values.length>1)ambiguous=true;
      return values.join(' / ');
    }
    field('Name');
    const context=field('Source');
    const source=field('Page');
    const caster=field('CastingClass','0');
    const ability=field('CastingAbility','0');
    const facts=['Sheet p. '+page,caster!==context?caster:'',ability,field('CastingTime'),field('Range'),field('Components'),field('Duration'),
      field('SaveHit'),field('Notes')].filter(Boolean).join(' · ');
    return [{id,name:text.trim(),context,source,facts,ambiguous,caster,ability}];
  });
}

function ChoiceList({group}:{group:SourceChoices["options"][number]}){
  const [open,setOpen]=useState(false);
  const {state,tier,names}=group;
  if(state==="higher")return null;
  const issue=state==="missing_row"?"Missing class list entry":
    state==="conflicting_classification"?"Sources disagree on school":null;
  const label=issue??(state==="cantrip"?"Cantrips":"Level "+tier);
  return <details onToggle={e=>{if(e.target===e.currentTarget)setOpen(e.currentTarget.open);}}>
    <summary>{label} · {names.length}{state==="collection"&&" · Spellbook required"}</summary>
    {open&&names.map(name=><SpellRow key={name} spell={{name,source:"SRD 5.2.1"}}/>)}
  </details>;
}

export function ReplacementRules({label,source}:{label:string;source:Pick<SourceChoices,"change"|"cantrip_change">}){
  const {change,cantrip_change}=source;
  const when=(event:"refresh"|"advance")=>event==="refresh"?"After a Long Rest":"When you gain a "+label+" level";
  const free=cantrip_change?.limit==="one"?"up to one cantrip":"any number of cantrips";
  const leveled=change?.limit==="one"?"up to one prepared spell":"any number of prepared spells";
  return <>
    {cantrip_change&&cantrip_change.event!==change?.event&&<div><small>{when(cantrip_change.event)}, you can replace {free}.</small></div>}
    {change&&<div><small>{when(change.event)}, you can replace {leveled}{change.event===cantrip_change?.event?" and "+free:""}.</small></div>}
  </>;
}

function Unprepared({names}:{names:string[]}){
  const [open,setOpen]=useState(false);
  return <details className="pc-choices" onToggle={e=>{if(e.target===e.currentTarget)setOpen(e.currentTarget.open);}}>
    <summary>In book · {names.length} unprepared</summary>
    {open&&names.map(name=><SpellRow key={name} spell={{name,source:"SRD 5.2.1"}}/>)}
  </details>;
}

function BookGains({label,book}:{label:string;book:NonNullable<SourceChoices["book"]>}){
  const [history,setHistory]=useState(false);
  const show=(gain:typeof book.gains[number],index:number)=>{
    const {level,title,count,optional,unresolved,groups}=gain;
    if(unresolved)return <div key={index}><small>{title} · Level {level} · Ask the GM whether the new spell level also grants an extra pick.</small></div>;
    return <details className="pc-choices" key={index}>
      <summary>{title} · {optional?"May add":"Add"} {count} {count===1?"spell":"spells"}</summary>
      {groups.map(i=><ChoiceList key={i} group={{...book.groups[i],state:"ordinary"}}/>)}
    </details>;
  };
  const earlier=book.gains.filter(g=>g.level<book.level);
  const levels=Array.from(new Set(earlier.map(g=>g.level))).sort((a,b)=>b-a);
  return <details className="pc-choices">
    <summary>Spellbook · {label} level {book.level}</summary>
    <small>Eligible additions at each level. Your actual picks may differ.</small>
    {book.gains.filter(g=>g.level===book.level).map(show)}
    {book.pending&&<div><small>Choose a subclass in Players to include its benefits.</small></div>}
    {!!levels.length&&<details className="pc-choices" onToggle={e=>{if(e.target===e.currentTarget)setHistory(e.currentTarget.open);}}>
      <summary>Earlier levels</summary>
      {history&&levels.map(level=><details className="pc-choices" key={level}>
        <summary>{label} level {level}</summary>
        {earlier.filter(g=>g.level===level).map(show)}
      </details>)}
    </details>}
  </details>;
}

function ClassChoices({owner,source}:{owner:string;source:SourceChoices}){
  const label=owner.charAt(0).toUpperCase()+owner.slice(1);
  const casting=source.casting;
  const base=casting?.values;
  return <details className="pc-choices">
    <summary>{label} choices · through level {source.ceiling}</summary>
    {casting&&<div><small>{base?
      `Base · ${casting.axis.slice(0,3).toUpperCase()} · Attack ${base.attack>=0?"+":""}${base.attack} · Save DC ${base.difficulty}`:
      `Base attack and save DC need ${casting.axis}.`}</small></div>}
    <small>{source.benefits?.length?"With feature":"Base limits"} · {source.cantrips>0&&source.cantrips+" cantrips · "}{source.prepared} prepared</small>
    {source.benefits?.map(({label,amount})=><div key={label}>{label} · +{amount} cantrip{amount===1?"":"s"}</div>)}
    <ReplacementRules label={label} source={source}/>
    {source.book&&<BookGains label={label} book={source.book}/>}
    <div><small>Class list only. Other grants apply separately.</small></div>
    {source.options.map(group=><ChoiceList key={group.state+":"+group.tier} group={group}/>)}
  </details>;
}

function Capacity({value}:{value:SlotCapacity}){
  const {shared,independent}=value;
  const name=(owner:string)=>owner.charAt(0).toUpperCase()+owner.slice(1);
  const slots=(tier:number,count:number)=>`L${tier} × ${count}`;
  return <div>
    {shared&&<div><small title={shared.owners.map(name).join(" + ")}><b>SRD slot capacity</b> · {"held" in shared?
      "Shared slots need a rounding ruling":
      shared.counts.flatMap((v,i)=>v==null?[]:[slots(i+1,v)]).join(" · ")}</small></div>}
    {Object.entries(independent).map(([key,[tier,count]])=>
      <div key={key}><small><b>SRD {name(key)} slot capacity</b> · {slots(tier,count)}</small></div>)}
  </div>;
}

export function Spells({reading,raw,action,description,balance,combat,record}:{record?:Snapshot;reading?:Reading;raw:string;balance?:React.ReactNode;combat?:boolean;
  description?:(id:string)=>string|undefined;
  action?:(id:string)=>SpellAction|undefined}){
  const rows=occurrences(reading?.evidence.spans??[]);
  const lines=(raw??'').split('\n').map(s=>s.trim()).filter(Boolean);
  const capacity=record&&record.progression?.total===record.sheet.level?record.progression?.capacity:undefined;
  const lists=record&&record.progression?.total===record.sheet.level?record.progression?.spell_rosters:undefined;
  const additions=record&&record.progression?.total===record.sheet.level?record.progression?.fixed_lists:undefined;
  const recorded=!!Object.keys(record?.sheet.spell_rosters??{}).length;
  if(!rows.length&&!lines.length&&!capacity&&!additions&&!recorded)return null;
  const header=(line:string)=>/\b(Save DC|Attack) [+-]?\d+/.test(line);
  // The printed position preserves inspection and keyboard focus only.
  // Every action still comes from the verified span and current offer.
  const printed=lines.filter(line=>!header(line));
  const key=(i:number,name:string)=>JSON.stringify([i,name]);
  return <section className={combat?"sheet-spells combat-spells":"sheet-spells"} aria-label="Spells">
    <details open data-recorded={rows.length||printed.length?"true":undefined}><summary>Spells{balance}</summary>
    {capacity&&<Capacity value={capacity}/>}
    {Object.entries(additions??{}).map(([owner,groups])=>
      <details className="pc-choices" key={JSON.stringify([record?.pc_id,record?.revision,owner,"fixed"])}>
        <summary>{owner.charAt(0).toUpperCase()+owner.slice(1)} · Always prepared</summary>
        <small>Outside your preparation limit. Check casting costs separately.</small>
        {groups.map((group,index)=><div key={index}>
          <b>{group.title}</b>
          {group.spells.map(name=><SpellRow key={name} spell={{name,source:"SRD 5.2.1"}}/>)}
        </div>)}
      </details>)}
    {recorded&&!lists&&<small>Spell list comparison unavailable. Review the choices in Players.</small>}
    {recorded&&Object.entries(lists??{}).map(([owner,group])=>
      <details className="pc-choices" key={JSON.stringify([record?.pc_id,record?.revision,owner])}>
        <summary>{owner.charAt(0).toUpperCase()+owner.slice(1)} · {group.prepared.length} prepared</summary>
        {!!group.unfilled_cantrips&&<small>Extra cantrip unrecorded. Choose it in Players.</small>}
        {!!group.cantrips.length&&<small>Cantrips</small>}
        {group.cantrips.map(name=><SpellRow key={name} spell={{name,source:"SRD 5.2.1"}}/>)}
        <small>{record?.sheet.spell_rosters?.[owner]?.collection?"Prepared from spellbook":"Prepared"}</small>
        {group.prepared.map(name=><SpellRow key={name} spell={{name,source:"SRD 5.2.1"}}/>)}
        {!!group.unprepared?.length&&<Unprepared names={group.unprepared}/>}
      </details>)}
    {capacity&&record&&Object.entries(record.progression?.selection??{}).map(([owner,source])=>
      <ClassChoices key={JSON.stringify([record.pc_id,record.revision,owner])} owner={owner} source={source}/> )}
    {lines.filter(header).map((line,i)=><small key={i}>{line}</small>)}
    {rows.length?rows.map((spell,i)=>
      <SpellRow key={combat&&printed[i]===spell.name?key(i,spell.name):spell.id} spell={{...spell,rules:description?.(spell.id)}} action={spell.ambiguous?undefined:action?.(spell.id)}/>):
      printed.map((name,i)=><SpellRow key={key(i,name)} spell={{name}}/>)}
    {(combat||!!rows.length)&&raw&&<details><summary>Recorded spellcasting</summary><div className="pc-lines">{raw}</div></details>}
    </details>
  </section>;
}
