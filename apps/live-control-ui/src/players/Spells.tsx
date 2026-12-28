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

export function Spells({reading,raw,action,description}:{reading?:Reading;raw:string;
  description?:(id:string)=>string|undefined;
  action?:(id:string)=>SpellAction|undefined}){
  const rows=occurrences(reading?.evidence.spans??[]);
  const lines=(raw??'').split('\n').map(s=>s.trim()).filter(Boolean);
  if(!rows.length&&!lines.length)return null;
  const header=(line:string)=>/\b(Save DC|Attack) [+-]?\d+/.test(line);
  return <section className="sheet-spells" aria-label="Spells">
    <details open><summary>Spells</summary>
    {lines.filter(header).map((line,i)=><small key={i}>{line}</small>)}
    {rows.length?rows.map(spell=>
      <SpellRow key={spell.id} spell={{...spell,rules:description?.(spell.id)}} action={spell.ambiguous?undefined:action?.(spell.id)}/>):
      lines.filter(line=>!header(line)).map((name,i)=><SpellRow key={i} spell={{name}}/>)}
    {!!rows.length&&raw&&<details><summary>Recorded spellcasting</summary><div className="pc-lines">{raw}</div></details>}
    </details>
  </section>;
}
