import {EquipmentHint} from "../combat/DerivedArmor";
import {useRef,useState} from "react";
import {createPortal} from "react-dom";
import {useItemDialog} from "./ItemAction";
import type {Route,Host,Funding,Decision} from "./Funded";

type Pool={kind:string;count:number;sides:number};
type Step={entry:{ability?:string};pool:Pool;next?:object};
export type Program={
  feet?:number;components:string;concentration?:boolean;duration?:{rounds:number};level:number;
  ports:{
    attack?:Step;save?:Step;
    subscriptions?:{light?:{bright:number;dim:number;sizes:string[]};context?:{rules:{constant:number}[]};granted?:{finding:string[]};hit?:{pool:Pool}};
    automatic?:{contributions:{choices:{skill:string[]};rolls:{die:number}[]}};
  };
};
export type Damage={count:number;sides:number;critical?:boolean};
type Props={host:Host;view:Funding;route:Route;link?:NonNullable<Funding["links"]>[number];origin:HTMLButtonElement;busy:boolean;error:string;
  close:()=>void;send:(decision:Decision)=>Promise<void>;damage?:Damage};
const pool=(p:Pool)=>p.count+"d"+p.sides+" "+p.kind;
export function explain(r:Route){
  const p=r.effect.program;
  if(!p)return r.effect.effects?.map(e=>e.kind==="temporary"?e.amount+" temporary HP":"Dash").join(" · ");
  const s=p.ports.subscriptions,c=p.ports.automatic?.contributions;
  const text=s?.hit?pool(s.hit.pool)+" on hits · advantage to track":
    s?.context?"Base AC "+s.context.rules[0].constant+" + Dexterity modifier":
    s?.light?s.light.bright+" ft bright, then "+s.light.dim+" ft dim":
    c?"Add 1d"+c.rolls[0].die+" to one kind of skill check":
    p.ports.attack?"Attack "+((r.attack??0)>=0?"+":"")+r.attack+" · "+pool(p.ports.attack.pool)+(p.ports.attack.next?" · advantage on next attack":""):
    p.ports.save?p.ports.save.entry.ability+" DC "+r.dc+" · "+pool(p.ports.save.pool):"";
  return [text,p.feet?p.feet+" ft":"Touch",p.concentration?"Concentration":"",p.duration?.rounds?p.duration.rounds+" rounds":"",p.components].filter(Boolean).join(" · ");
}

export function CapabilityDialog({route:r,origin,host,view,link,close,busy,error,send,damage}:Props){
  const ref=useRef<HTMLDialogElement>(null);
  useItemDialog(ref,origin);
  const [move,change]=useState(false);
  const [prior,retain]=useState<Record<string,unknown>>({});
  const p=r.effect.program,s=p?.ports.subscriptions,skills=p?.ports.automatic?.contributions.choices.skill;
  const target=host.draft?.entities.filter(e=>!e.waiting_to_enter&&!e.defeated&&Number(e.hp)>0&&
     (e.id!==host.actor.id||s?.context||skills))??[];
  const recipient=host.draft?.entities.find(e=>e.id===link?.target);
  const old=host.draft?.entities.find(e=>e.id===host.actor.id)?.temp_hp??0;
  const price=r.pool?view.accounts[r.pool]:null;
  const tracking=link&&!move;
  function number(name:string,label:string,min:number,max:number){
    return <label>{label} <input type="number" name={name} min={min} max={max} required/></label>;
  }
  return createPortal(<dialog ref={ref} className="combat-effects attack-wizard item-wizard standard-dialog funded-dialog"
    aria-label={r.label} onCancel={e=>{e.preventDefault();if(!busy)close()}}>
    <header><div><strong>{r.label}</strong>
      <div className="item-profile">{explain(r)}</div>
      <div className="item-aim">{link?recipient?.name+" · "+link.remaining+" rounds left":price?price.label+" · "+price.left+" left":"No charge"}</div>
    </div><button disabled={busy} type="button" aria-label="Close" onClick={close}>×</button></header>
    {link?.move&&<div className="action-tabs">{["Track","Move · Bonus action"].map((name,i)=>
      <button key={name} type="button" aria-pressed={move===!!i} disabled={busy} onClick={()=>change(!!i)}>{name}</button>)}</div>}
    <form key={damage?"damage":move?"move":"act"} onSubmit={e=>{
      e.preventDefault();
      const data=new FormData(e.currentTarget);
      const facts:Record<string,unknown>=damage?{...prior}:link?{link:link.id}:{};
      data.forEach((v,k)=>{
        if(k==="dice")facts.dice=data.getAll(k).map(Number);
        else if(["distance","face","total","modifier"].includes(k))facts[k]=Number(v);
        else if(["visible","willing","unarmored","touch","unattended"].includes(k))facts[k]=true;
        else facts[k]=v;
      });
      retain(facts);void send({choice:r.key,facts});
    }}><fieldset disabled={busy}>
      {damage?<><b>{damage.critical?"Critical hit":"Damage"}</b>{Array.from({length:damage.count},(_,i)=><span key={i}>{number("dice","d"+damage.sides,1,damage.sides)}</span>)}</>:
       tracking?<><label>Find with <select name="skill">{s?.granted?.finding.map(v=><option key={v}>{v}</option>)}</select></label>
        <EquipmentHint check actor={host.actor.id}/>
        {number("modifier","Modifier",-10,50)}{number("dice","d20",1,20)}{number("dice","d20",1,20)}</>:
       p?<>{s?.light?<><label>Object <input name="object" required maxLength={120}/></label>
        <label>Size <select name="size">{s.light.sizes.map(v=><option key={v}>{v}</option>)}</select></label>
        <label><input type="checkbox" required name="unattended"/> Not worn or carried</label></>:
        <div className="action-tabs">{target.map(e=><label key={e.id}><input type="radio" name="target" value={e.id} required/>{e.name}</label>)}</div>}
        {!!p.feet?number("distance","Distance (ft)",0,p.feet):<label><input type="checkbox" required name="touch"/>Within touch</label>}
        {(s?.granted||p.ports.save)&&<label><input type="checkbox" required name="visible"/>Visible</label>}
        {(s?.context||skills)&&<label><input type="checkbox" required name="willing"/>Willing</label>}
        {s?.context&&<><label><input type="checkbox" required name="unarmored"/>Unarmored</label>{number("modifier","Target Dexterity modifier",-5,10)}</>}
        {skills&&<label>Skill <select name="skill">{skills.map(v=><option key={v}>{v}</option>)}</select></label>}
        {p.ports.attack&&number("face","Attack d20 after advantage or disadvantage",1,20)}
        {p.ports.save&&number("total","Save total",-50,100)}
        {(p.ports.attack||p.ports.save)&&<details><summary>Damage defense</summary>
          <select name="defense" aria-label="Damage defense">{["normal","immunity","resistance","vulnerability"].map(v=><option key={v}>{v}</option>)}</select></details>}
       </>:old>0?<>{["keep_old","take_new"].map((v,i)=><label key={v}><input type="radio" name="replace" value={v} required/>{i?"Take new temporary HP":"Keep "+old+" temporary HP"}</label>)}</>:null}
      {error&&<div role="alert">{error}</div>}
      <button type="submit" className="item-step">{busy?"Saving…":tracking?"Check":move?"Move":p&&!damage?"Cast":"Apply"}</button>
    </fieldset></form>
  </dialog>,document.body);
}
