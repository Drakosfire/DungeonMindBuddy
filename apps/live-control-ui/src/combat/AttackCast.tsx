import {EquipmentHint,ArmorValue} from './DerivedArmor';
import {AreaConsequence,type ObjectEffect} from './AreaConsequence';
import {TrackerTargets} from './TrackerTargets';
import {useContext} from 'react';
import {SlotChoice,sequences,funded,type Pool} from "./SlotChoice";
import {useEffect,useLayoutEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import type {CombatEncounterDraft,CombatEncounterRecord,CombatEntity} from './combatTypes';
import './EffectPanel.css';
import './AttackCast.css';

type Cover="none"|"half"|"three_quarters";
type Ruling={sees_attacker?:boolean;distance_ft?:number;defenses?:Record<string,string>;type_answer?:{tag:string;matches:boolean};remove?:string;condition_immune?:boolean;cover?:Cover;modifier?:number;advantage?:boolean;disadvantage?:boolean;scope:'character'|'monster';defense?:string;save?:number};
type Attempt={ready?:string;triggered?:string;
  label_review?:string;
  origin_ability?:string;
  roll_mode?:"shared"|"individual";requirements_checked?:boolean;willing?:boolean;consume_material?:boolean;slot?:number;payer?:string;sequences?:Record<string,number>;adjust?:Record<string,number>;
  actor:string;occurrence:string;version:string;cast:string;selected:boolean;
  targets:string[];rulings:Record<string,Ruling>;reviewed:Record<string,string>;
  sequential_srd:true;answers:{request:string;value:unknown}[];
};
export type Decision={can_ready?:boolean;roll_grant?:{modifier?:{operator:"add"|"minimum";value:number};requires_willing?:boolean;casting_time?:string;range?:string;concentration?:boolean;creature_type?:string;on_failure?:{name:string};signed_die:number;range_feet:number;visible:boolean;components:string;seconds:number};timed?:boolean;requires_willing?:boolean;material?:{minimum_gp:number;consumed:boolean}|null;change?:{feet:number};seconds?:number;delayed?:{base:number;sides:number;trigger:string};next_attack?:{mode:"disadvantage"};perception?:"see_or_hear";terrain?:{terrain:string;extra_foot_per_foot:number};roll_pools?:{type:string;count:number;sides:number}[];mixed?:{types:string[];points?:number;height?:number;radius:number};type_save?:{type:string;op:'disadvantage'|'fail'};alternative?:{effect:'withers_and_dies'};object_damage?:{amount:'shared_roll';ignite?:'flammable'};blocked_hp?:string[];removal?:{mode:"one"|"all";names:string[]};matches?:Record<string,{choices:string[];restored:number}>;amount?:number;on_death?:{kind:"frozen_statue";until:"thawed"};selection?:{first_range_feet:number;secondary_from_first_feet:number;first_visible_required:boolean};current?:number;offer?:number;mode?:string;on_failure?:{name:string;until:string};on_hit?:{kind:'next_attack'}|{kind:'prevent';operation:'regain_hp'|'opportunity_attack'}|{kind:'reduce_speed';feet:number}|{kind:'condition';name:string};consequences?:{when:"failure"|"success"|"cast";kind:string;feet:number}[];direct?:{visible:boolean;blocked:string[];save_bonus:Record<Cover,number>};shared?:boolean;healing?:boolean;casting_time?:string;visible?:boolean;modifier?:number;dice_count?:number;shape?:string;extent?:number;maximum_cubes?:number;width?:number;area_effect?:ObjectEffect|null;area?:boolean;single?:boolean;components?:string;range?:string;radius?:number|null;ability?:string;options?:number[];kind:'temporary'|'replacement'|'slot'|'healing'|'targets'|'attack'|'damage'|'save'|'concentration';eligible:string[];target:string;
  count:number;index:number;bonus:number;dc:number;dice:Record<string,number>;optional:number|null;sides:number};
export type Reply={pools?:Pool[]}&({status:'ask';decision:Decision;request:string;damage_type:string;bonus:number}|
  {status:'review';labels:string[];token:string}|{status:'choice';abilities:string[];origin:string}|{status:'feature';feature:string;bonus:number}|{status:'hold'|'invalid';reason?:string}|
  {status:'saved';record:CombatEncounterRecord});
export type Offer={held?:{link:string;slot:number|null;trigger:string};state?:'facts'|'hold'|'review'|'empty'|'choice';reason?:string;occurrence:string;name:string;paid:boolean};
export type Casting={key:string;standard?:(actor:string)=>Promise<import('../players/StandardActions').Menu>;directions?:(actor:string,recipient?:string)=>Promise<import("../players/Immediate").Projection>;allowances?:(actor:string)=>Promise<import("../players/AllowanceBar").Allowances>;offers?:(actor:string,version:string)=>Promise<Offer[]>;inspect?:(body:Attempt)=>Promise<Reply>;send:(body:import('./ruleRoster').Strike|import('../players/CombatEquipment').EquipmentRequest|import("../players/Funded").Fund|import("../players/StandardActions").Use|import("../players/AllowanceBar").Ruling|Attempt|import('../players/ItemAction').ItemAttempt|import("../players/Immediate").Decline|import("../players/Immediate").Activate|{undo:string})=>Promise<Reply>};
type Props={held?:Offer['held'];state?:Offer['state'];inspecting:boolean;paid?:boolean;actor:CombatEntity;draft:CombatEncounterDraft;name:string;version:string;occurrence:string;casting:Casting;close:()=>void};

export function AttackCast(props:Props){
  const label=props.held?'React':props.state==='empty'||props.state==='hold'?'Slots':props.state==='review'?'Check':props.state==='choice'?'Choose':'Cast';
  const [pools,update]=useState<Pool[]>();
  const {actor,occurrence,version,paid,casting}=props;
  const key=casting.key;
  const inspect=useRef(casting.inspect);
  inspect.current=casting.inspect;
  useEffect(()=>{
    if(!props.inspecting||!paid||!inspect.current)return;
    let active=true;
    update(undefined);
    void inspect.current({actor:actor.id,occurrence,version,cast:crypto.randomUUID(),selected:false,
      targets:[],rulings:{},reviewed:{},sequential_srd:true,answers:[]}).then(r=>{
        if(active)update(r.pools);
      }).catch(()=>{/* Cast rechecks current availability and reports failures. */});
    return ()=>{active=false};
  },[props.inspecting,paid,key,actor.id,occurrence,version]);
  const [open,show]=useState(false);
  const storage=JSON.stringify(['combat.cast',props.casting.key,props.version,props.actor.id,props.occurrence]);
  const [resume,setResume]=useState(()=>{try{return !!sessionStorage.getItem(storage)}catch{return false}});
  function clear(){try{sessionStorage.removeItem(storage)}catch{/* unavailable */}setResume(false)}
  return <>
    <button className="spell-cast" type="button" aria-haspopup="dialog"
      aria-label={(resume?'Resume ':label+' ')+props.name} title="SRD 5.2.1"
      onClick={()=>show(true)}>{resume?'Resume':label}</button>
    {props.inspecting&&props.state==='empty'&&<small>No slots left</small>}
    {props.inspecting&&pools&&<small className="spell-balances">{pools.map(p=>`${p.label?p.label+" · ":""}L${p.level} · ${p.remaining??'?'}/${p.capacity}`).join('   ')}</small>}
    {open&&createPortal(<Wizard {...props} storage={storage} clear={clear} dismiss={()=>show(false)}/>,document.body)}
  </>;
}
function Wizard({actor,draft,held,name,version,occurrence,casting,storage,close,clear,dismiss}:Props&{storage:string;clear:()=>void;dismiss:()=>void}){
  const tracker=useContext(TrackerTargets);
  const [trigger,when]=useState("");
  const dialog=useRef<HTMLDialogElement>(null);
  const choiceKey=JSON.stringify(["combat.feature",actor.player_sheet,version,occurrence]);
  const [start]=useState<Attempt>(()=>{
    try{const saved=sessionStorage.getItem(storage);if(saved)return JSON.parse(saved)}catch{/* start fresh */}
    let selected=false;
    try{selected=sessionStorage.getItem(choiceKey)==="selected"}catch{/* require explicit ruling */}
    return {triggered:held?.link,slot:held?.slot??undefined,actor:actor.id,occurrence,version,cast:crypto.randomUUID(),selected,targets:[],rulings:{},reviewed:{},sequential_srd:true,answers:[]};
  });
  const [input,setInput]=useState(start);
  const [reply,setReply]=useState<Reply>();
  const [error,warn]=useState('');
  const lock=useRef(false);
  const [busy,wait]=useState(false);
  const byId=(id:string)=>draft.entities.find(e=>e.id===id)!;
  async function run(next:Attempt,auto=true){
    if(lock.current)return;
    lock.current=true;wait(true);warn('');
    try{
      try{sessionStorage.setItem(storage,JSON.stringify(next))}catch{/* no local recovery */}
      setInput(next);
      let answer=await casting.send(next);
      const available=answer.status==='ask'&&answer.decision.kind==='slot'&&answer.pools
        ?funded(answer.pools,answer.decision.options??[]):[];
      if(auto&&available.length===1&&answer.pools&&!answer.pools.some(p=>p.payer&&p.remaining===null)){
        next={...next,slot:available[0].level,payer:available[0].payer,sequences:sequences(answer.pools)};
        setInput(next);
        try{sessionStorage.setItem(storage,JSON.stringify(next))}catch{/* no local recovery */}
        answer=await casting.send(next);
      }
      if(answer.status==='saved'){clear();dismiss();close();return}
      if(next.selected&&answer.status==="ask"){
        try{sessionStorage.setItem(choiceKey,"selected")}catch{/* ask again next time */}
      }
      setReply(answer);
    }catch(e){warn(e instanceof Error?e.message:'Could not resolve. Retry or track manually.')}
    finally{wait(false);lock.current=false}
  }
  useLayoutEffect(()=>{void run(start)},[]);
  const q=reply?.status==='ask'?reply.decision:null;
  const selectedPayer=reply?.pools?.find(p=>input.payer&&p.payer===input.payer)?.label;
  const recipient=input.targets[0];
  const match=q?.matches?.[recipient];
  const chooseOne=q?.removal?.mode==='one';
  const picked=input.rulings[recipient]?.remove;
  const singleSave=q?.area&&q.count===1;
  const sameSave=q?.area&&q.ability==='constitution';
  const forced=(id:string)=>q?.type_save?.op==='fail'&&input.rulings[id]?.type_answer?.matches;
  const needsBonus=(id:string)=>!!q?.type_save&&!input.rulings[id]?.type_answer||!forced(id)&&!Number.isInteger(input.rulings[id]?.modifier);
  const counts=new Set(input.targets);
  const effects=draft.effects?.active.filter(e=>!e.standard&&!e.activation&&!e.delayed&&!e.next_attack&&!e.terrain&&!e.prevention&&!e.condition&&(counts.has(e.source_id)||e.target_ids.some(k=>k===actor.id||counts.has(k))))??[];
  const active=draft.effects?.active??[];
  const focused=(id:string)=>active.some(e=>e.concentration&&e.source_id===id);
  const needsSight=(id:string)=>!q?.area&&active.some(e=>e.standard?.kind==="evasion"&&e.target_ids.includes(id));
  const needsRange=(id:string)=>!q?.area&&active.some(e=>(e.roll_grant?.retry||e.standard?.kind==="prone")&&e.target_ids.includes(id));
  const missingFacts=(id:string)=>{
    const r=input.rulings[id];
    return needsSight(id)&&r?.sees_attacker===undefined
      || needsRange(id)&&(!Number.isInteger(r?.distance_ft)||r.distance_ft!<0||r.distance_ft!>2147483647)
      || !q?.on_failure&&focused(id)&&(!sameSave||forced(id))&&(!Number.isInteger(r?.save)||Math.abs(r.save!)>100);
  };
  function choose(id:string,add:boolean){
    if(!add&&q?.selection&&id===input.targets[0]){
      setInput({...input,targets:[],rulings:{},reviewed:{},requirements_checked:undefined});
      return;
    }
    const targets=add&&q?.count===1?[]:[...input.targets];
    if(add)targets.push(id);else targets.splice(targets.lastIndexOf(id),1);
    const rulings:Attempt["rulings"]=add&&q?.count===1?{}:{...input.rulings};
    if(!targets.includes(id))delete rulings[id];
    else if(!q?.timed&&(!q?.roll_grant||q.ability))rulings[id]??={scope:byId(id).team==='enemy'?'monster':'character'};
    if(add&&q?.mixed)rulings[id]={...rulings[id],defenses:Object.fromEntries(q.mixed.types.map(t=>[t,'normal']))};
    if(add&&chooseOne&&q?.matches?.[id]?.choices.length===1)rulings[id]={...rulings[id],remove:q.matches[id].choices[0]};
    setInput({...input,targets,rulings,willing:undefined,consume_material:undefined,reviewed:{},roll_mode:targets.length>1?input.roll_mode:undefined});
  }
  function rule(id:string,change:Partial<Ruling>){
    setInput({...input,rulings:{...input.rulings,[id]:{...input.rulings[id],...change}}});
  }
  function cancel(){if(!lock.current){clear();dismiss()}}
  const dock=q?.kind==='targets'&&!error?tracker?.host.current:null;
  const publish=tracker?.set;
  useLayoutEffect(()=>{
    if(dock&&publish&&q){
      publish({area:q.area||q.healing||q.timed||!!q.roll_grant,eligible:q.eligible,targets:input.targets,limit:q.count,choose,cancel,busy});
      return ()=>publish(null);
    }
    const node=dialog.current!;
    const sheet=tracker?.sheet.current;
    if(sheet&&!sheet.open)sheet.showModal();
    node.showModal();
    return ()=>node.close();
  },[dock,publish,q?.kind==='targets'?q:null,dock?input:null,dock?busy:false]);
  const content=<>
    <header><strong>✧ {name} · {actor.name} <small>SRD 5.2.1</small></strong><button type="button" aria-label="Cancel cast" disabled={busy} onClick={cancel}>×</button></header>
    {error?<div role="alert">{error} <button disabled={busy} onClick={()=>void run(input)}>Retry</button></div>:
    <fieldset disabled={busy}>
    {reply?.status==='review'&&<>
      <p>Do these conditions affect casting or healing?</p>
      <p>{reply.labels.join(' · ')}</p>
      <button type="button" onClick={()=>void run({...input,label_review:reply.token})}>No effect on this cast</button>
      <button type="button" onClick={cancel}>Track manually</button>
    </>}
    {reply?.status==='choice'&&<>
      <p>Which ability did you choose for {reply.origin}?</p>
      {reply.abilities.map(ability=><button key={ability} type="button"
        onClick={()=>void run({...input,origin_ability:ability})}>{ability}</button>)}
    </>}
    {reply?.status==='feature'&&<>
      <p>The sheet shows +{reply.bonus} damage. Confirm the selected feature for this spell.</p>
      <button onClick={()=>void run({...input,selected:true})}>{reply.feature.replace('Invocation ','')} · +{reply.bonus}</button>
    </>}
    {reply?.pools&&!input.slot&&<SlotChoice pools={reply.pools}
      options={q?.options??[]} reason={reply.status==='hold'?reply.reason:undefined}
      choose={(slot,payer)=>void run({...input,slot,payer,sequences:sequences(reply.pools!)})}
      save={adjust=>void run({...input,adjust,sequences:sequences(reply.pools!)})}/>}
    {held&&<small>Reaction · {held.trigger}{held.slot?" · Level "+held.slot+" paid":""}</small>}
    {!held&&input.slot&&<small>{selectedPayer&&selectedPayer+" · "}Level {input.slot} · 1 slot on completion
      {(q?.kind==='targets'||q?.kind==='temporary')&&<button type="button" onClick={()=>void run({...input,roll_mode:undefined,willing:undefined,consume_material:undefined,requirements_checked:undefined,slot:undefined,payer:undefined,sequences:undefined,targets:[],rulings:{},reviewed:{}},false)}>Change</button>}
    </small>}
    {(!reply?.pools||input.slot||reply.status==='invalid')&&(reply?.status==='hold' ||reply?.status==='invalid')&&<p role="alert">Check {reply.reason||'the roll or sheet revision'}. Reopen the spell or track manually.</p>}
    {reply?.status==='ask'&&q?.kind==='targets'&&<>
      {q.can_ready&&!input.targets.length&&<details><summary>Ready this spell</summary>
        <label>When<input type="text" placeholder="The door opens" maxLength={160} value={trigger} onChange={e=>when(e.target.value)}/></label>
        <small>Concentrate until the trigger or your next turn. Release with a Reaction.</small>
        <button type="button" disabled={!trigger.trim()} onClick={()=>void run({...input,ready:trigger.trim()})}>{input.slot?"Spend slot & ready":"Ready spell"}</button>
      </details>}
      {q.roll_grant?.modifier?<legend>AC {q.roll_grant.modifier.operator==='add'?'+':'minimum '}{q.roll_grant.modifier.value} · One creature</legend>:q.roll_grant?.on_failure?<legend>{q.ability} save · {q.roll_grant.on_failure.name} · Up to {q.count}</legend>:q.roll_grant?<legend>{q.roll_grant.signed_die>0?'+':'−'}d{Math.abs(q.roll_grant.signed_die)} · Attacks & saves · Up to {q.count}</legend>:q.timed?<legend>{q.requires_willing?"Sight ":"Speed +"}{q.change?.feet} ft · {q.seconds && q.seconds%3600===0?q.seconds/3600+' hr':q.seconds+' sec'}</legend>:q.removal?<legend>{q.amount?'Restore up to '+q.amount+' HP':'End one condition'} · {q.casting_time}</legend>:q.healing?<legend>Restore {q.dice_count}d{q.sides} {(q.modifier??0)>=0?'+':''}{q.modifier} HP · {q.casting_time}</legend>:q.area?<legend>{q.selection?'Up to '+q.count+' distinct targets':singleSave?'One target':q.shape==='adjacent_cubes'?'Up to '+q.maximum_cubes+' × '+q.extent+' ft cubes':q.shape==='line'?q.extent+' ft long × '+q.width+' ft wide line':q.shape?q.extent+' ft '+(q.shape==='sphere'?'radius sphere':q.shape):q.mixed?.height?q.radius+' ft radius × '+q.mixed.height+' ft high cylinder':q.mixed?.points?q.mixed.points+' × '+q.radius+' ft radius spheres':q.radius+' ft radius'} · {q.ability} DC {q.dc} · {reply.damage_type}</legend>:<legend>{q.count} {q.count===1?'attack':'attacks'} · +{reply.bonus} · {reply.damage_type}</legend>}
      {(q.area||q.healing||q.delayed||q.on_hit)&&<small>{q.range}{q.visible?' · Visible creature':q.healing&&q.radius?' · Visible point · '+q.radius+' ft radius':''} · {q.components}</small>}
      {q.mixed&&<small>{q.mixed.points?'Choose distinct visible ground points in range. Include each creature once, even in overlapping spheres. ':''}One save. Full damage on failure. On success, halve each type separately and round down before defenses.</small>}
      {q.terrain&&<small>{q.terrain.terrain} on the ground until the end of your next turn, even on a successful save. Each foot costs {q.terrain.extra_foot_per_foot} extra ft.</small>}
      {q.object_damage&&<small>Apply the full damage roll manually to nonmagical objects in the area that aren’t worn or carried.{q.object_damage.ignite?' Eligible flammable objects catch fire.':''}</small>}
      {q.alternative&&<small>A nonmagical plant that isn’t a creature withers and dies. Resolve that option manually.</small>}
      {q.selection&&<small>{input.targets.length?'First · '+byId(input.targets[0]).name:'Choose a visible first target within '+q.selection.first_range_feet+' ft'}. Others within {q.selection.secondary_from_first_feet} ft of the first. Removing the first clears all. Resolve casts involving objects manually.</small>}
      {q.on_death?.kind==="frozen_statue"&&<small>Creatures killed become frozen statues. Remove the marker when they thaw. Resolve summons manually.</small>}
      {q.on_failure&&<small>Failed save · {q.on_failure.name} until the end of your next turn. Check immunity and exceptional senses.</small>}
      {q.next_attack&&<small>Choose a creature you can see or hear. On a failed save, its next attack before the end of its next turn has disadvantage.</small>}
      {q.delayed&&<small>{q.delayed.trigger==='hit'?'Hit · Additional damage at the end of the target’s next turn. Miss · Roll initial damage for half.':'Failed save · Additional damage at the end of that creature’s next turn.'}</small>}
      {q.on_hit?.kind==='next_attack'?<small>On a hit, the next attack against this creature before the end of your next turn has advantage.</small>:q.on_hit?.kind==='prevent'?<small>Melee spell attack · {q.on_hit.operation==='regain_hp'
        ? 'On hit, the target cannot regain HP until the end of your next turn.'
        : 'On hit, the target cannot make Opportunity Attacks until the start of its next turn.'}</small>:q.on_hit?.kind==='condition'?<small>On hit · {q.on_hit.name} until the end of your next turn. Attacks and ability checks have disadvantage.</small>:q.on_hit&&<small>On hit · Speed and special speeds −{q.on_hit.feet} ft until the start of your next turn.</small>}
      {q.shape==='adjacent_cubes'&&<small>Each cube must touch at least one other cube. Select each creature once.</small>}
      {q.shape==='cube'&&<small>Place the origin on a face. Include yourself only if you choose.</small>}
      {q.consequences?.map(c=><small key={c.kind}>
        {c.kind==='push_away'?'Push '+c.feet+' ft away on '+c.when+'.':
         c.kind==='audible'?'Audible within '+c.feet+' ft.':
         c.kind==='push_unsecured_inside_away'?'Push unsecured objects entirely inside '+c.feet+' ft away.':null}
      </small>)}
      {q.area_effect&&<AreaConsequence effect={q.area_effect}/>}
      {input.selected&&<button type="button" onClick={()=>{
        try{sessionStorage.removeItem(choiceKey)}catch{/* no local storage */}
        void run({...input,selected:false,targets:[],rulings:{},reviewed:{}})
      }}>Change feature</button>}
      {dock&&<span role="status">{input.targets.length}/{q.count} · {q.eligible.length?'Choose on tracker':'No eligible targets'}</span>}
      {q.eligible.filter(id=>!dock||counts.has(id)).map(id=>{
        const r=input.rulings[id],n=input.targets.filter(k=>k===id).length;
        const row=byId(id);
        const focus=focused(id);
        return <div className="attack-target" key={id}>
          {q.healing||q.timed||q.roll_grant?<><button type="button" aria-label={'Target '+row.name} aria-pressed={!!n} disabled={!n&&q.count>1&&input.targets.length>=q.count} onClick={()=>choose(id,!n)}>
            {row.name}{!q.timed&&<> · {row.hp}/{row.max_hp} HP</>} {n?'✓':''}
          </button>
          {q.roll_grant&&q.ability&&r&&<>
            <EquipmentHint actor={row.id}/>
            {q.roll_grant.creature_type&&<label><input type="checkbox" checked={!!r.type_answer?.matches} onChange={e=>rule(id,{type_answer:{tag:q.roll_grant!.creature_type!,matches:e.target.checked}})}/>Confirm {q.roll_grant.creature_type}</label>}
            {q.roll_grant.on_failure&&<label><input type="checkbox" checked={!!r.condition_immune} onChange={e=>rule(id,{condition_immune:e.target.checked})}/>Immune to {q.roll_grant.on_failure.name}</label>}
            <label>{q.ability} save bonus <input type="number" aria-label={row.name+' save bonus'} min="-100" max="100" value={r.modifier??''} onChange={e=>rule(id,{modifier:e.target.value===''?undefined:+e.target.value})}/></label>
            {(['advantage','disadvantage'] as const).map(k=><label key={k}><input type="checkbox" checked={!!r[k]} onChange={e=>rule(id,{[k]:e.target.checked})}/>{k}</label>)}
          </>}</>:<><div><b>{row.name}</b><small>AC <ArmorValue entity={row}/></small>
          {!dock&&<><button disabled={!n} aria-label={'Remove attack from '+row.name} onClick={()=>choose(id,false)}>−</button>
          <output>{n}</output>
          <button disabled={input.targets.length>=q.count||!!(q.area&&n)} aria-label={'Target '+row.name} onClick={()=>choose(id,true)}>+</button></>}</div>
          {r&&<>
            {q.direct&&<div>
              <small>{q.selection&&id!==input.targets[0]?"Additional target":"Visible target"} · Total cover blocks targeting</small>
              <div role="group" aria-label="Cover">
                {(["none","half","three_quarters"] as const).map(degree=><button type="button" key={degree} aria-pressed={r.cover===degree} onClick={()=>rule(id,{cover:degree})}>
                  {degree==="none"?"No cover":degree==="half"?"Half":"Three-quarters"}{r.cover===degree?' ✓':''}
                </button>)}
              </div>
              {r.cover&&r.cover!=="none"&&<small>{q.direct.save_bonus[r.cover]===0?"Cover gives no bonus to this save.":"Cover adds +"+q.direct.save_bonus[r.cover]+" to this save."}</small>}
            </div>}
            {q.type_save&&<div role="group" aria-label={row.name+' creature type'}>
              {q.type_save.type}? {[true,false].map(matches=><button type="button" key={String(matches)}
                aria-pressed={r.type_answer?.matches===matches}
                onClick={()=>rule(id,{type_answer:{tag:q.type_save!.type,matches},...(q.type_save!.op==='fail'?{modifier:undefined,save:undefined}:{})})}>
                {matches?'Yes':'No'}{r.type_answer?.matches===matches?' ✓':''}</button>)}
              {r.type_answer?.matches&&<small>{forced(id)?'Automatic failure · no initial save':'Disadvantage on this save'}</small>}
            </div>}
            {q.area&&(!q.type_save||r.type_answer)&&!forced(id)&&<label>{q.ability} save bonus{q.direct?' before cover ':''} <input aria-label={row.name+' save bonus'} type="number" min="-100" max="100" value={r.modifier??''} onChange={e=>rule(id,{modifier:e.target.value===''?undefined:+e.target.value})}/></label>}
            {!q.on_failure&&focus&&(!sameSave||forced(id))&&<label>Constitution save bonus <input type="number" min="-100" max="100" value={r.save??''} onChange={e=>rule(id,{save:e.target.value===''?undefined:+e.target.value})}/></label>}
            {((q.area&&(!q.type_save||r.type_answer)&&!forced(id))||(!q.on_failure&&focus&&(!sameSave||forced(id))))&&<EquipmentHint actor={row.id}/>}
            {needsSight(id)&&
              <div role="group" aria-label={row.name+" sees attacker"}>Can see attacker {["Yes","No"].map(v=><label key={v}><input type="radio" name={"see-"+id} checked={r.sees_attacker===(v==="Yes")} onChange={()=>rule(id,{sees_attacker:v==="Yes"})}/>{v}</label>)}</div>}
            {needsRange(id)&&<label>Distance to target (ft) <input required type="number" min="0" value={r.distance_ft??''} onChange={e=>rule(id,{distance_ft:e.target.value===''?undefined:+e.target.value})}/></label>}
            {q.on_hit?.kind==='condition'&&<label><input type="checkbox" checked={!!r.condition_immune} onChange={e=>rule(id,{condition_immune:e.target.checked})}/> Immune to {q.on_hit.name}</label>}
            {q.on_failure?<label><input type="checkbox" checked={r.defense==='immunity'} onChange={e=>rule(id,{defense:e.target.checked?'immunity':'normal'})}/> Immune to {q.on_failure.name}</label>:<details><summary>{q.on_hit?.kind==='condition'?'Modifiers & damage defenses':'Modifiers & defenses'}</summary>
              {!q.area&&<><label><input type="checkbox" checked={!!r.advantage} onChange={e=>rule(id,{advantage:e.target.checked})}/> Advantage</label>
              <label><input type="checkbox" checked={!!r.disadvantage} onChange={e=>rule(id,{disadvantage:e.target.checked})}/> Disadvantage</label></>}
              <label><input type="checkbox" checked={r.scope==='monster'} onChange={e=>rule(id,{scope:e.target.checked?'monster':'character'})}/> Monster</label>
              {q.mixed?q.mixed.types.map(t=><div key={t} role="group" aria-label={t+' defenses'}><strong>{t}</strong> {['normal','resistance','immunity','vulnerability'].map(d=><label key={d}><input type="radio" name={id+'-'+t} checked={r.defenses?.[t]===d} onChange={()=>rule(id,{defenses:{...r.defenses,[t]:d}})}/>{d}</label>)}</div>):(<div>{['normal','resistance','immunity','vulnerability'].map(d=><label key={d}><input type="radio" name={id} checked={(r.defense??'normal')===d} onChange={()=>rule(id,{defense:d})}/>{d}</label>)}</div>)}
            </details>}
          </>}</>}
        </div>
      })}
      {q.roll_grant?<>
        <small>{q.roll_grant.casting_time&&q.roll_grant.casting_time+' · '}{q.roll_grant.concentration!==false&&'Concentration · '}{q.roll_grant.seconds/60} min · {q.roll_grant.range??q.roll_grant.range_feet+' ft'} · {q.roll_grant.components}</small>
        {q.roll_grant.concentration!==false&&draft.effects?.active.filter(e=>e.concentration&&e.source_id===actor.id).map(e=><strong key={e.id}>Replaces {e.name} even if nobody is affected.</strong>)}
        {q.roll_grant.requires_willing&&<label><input type="checkbox" disabled={!recipient} checked={!!input.willing} onChange={e=>setInput({...input,willing:e.target.checked})}/> {recipient?byId(recipient).name:'Target'} is willing and in reach</label>}
        <small>Confirm {q.roll_grant.visible?'sight, ':''}range, components and action. Resolve unsupported effects manually.</small>
        <button className="primary" disabled={!input.targets.length||!!q.roll_grant.requires_willing&&!input.willing||!!q.ability&&input.targets.some(id=>needsBonus(id)||!!q.roll_grant?.creature_type&&!input.rulings[id]?.type_answer?.matches)}
          onClick={()=>void run({...input,requirements_checked:true})}>Cast · Level {input.slot} {q.ability?'· Roll saves →':''}</button>
      </>:q.timed?<>
        <small>{q.casting_time} · Touch · {q.components}</small>
        {q.requires_willing?<label><input type="checkbox" disabled={!recipient} checked={!!input.willing}
          onChange={e=>setInput({...input,willing:e.target.checked})}/> {recipient?byId(recipient).name:'Target'} is willing and in reach</label>:
          <small>Confirm you can act and touch each chosen creature. Copies don’t stack.</small>}
        {q.material?.consumed&&<label><input type="checkbox" disabled={!recipient} checked={!!input.consume_material}
          onChange={e=>setInput({...input,consume_material:e.target.checked})}/> Consume material worth {q.material.minimum_gp}+ GP at the table</label>}
        <button className="primary" disabled={!input.targets.length||!!q.requires_willing&&!input.willing||!!q.material?.consumed&&!input.consume_material}
          onClick={()=>void run({...input,requirements_checked:true})}>Cast · Level {input.slot} · {input.targets.length}/{q.count}</button>
      </>:q.removal?<>
        {!match&&<small>{q.eligible.length?'Choose a recipient.':'No eligible recipient. Check HP, conditions and active effects.'} {chooseOne?'Choose one of':'Also ends'} {q.removal.names.join(', ')}.</small>}
        {match&&<>
          {!!q.amount&&(q.blocked_hp?.includes(recipient)?<b>HP recovery blocked · conditions only</b>:<b>+{match.restored} HP</b>)}
          {chooseOne&&match.choices.length>1?<div role="group" aria-label="End one condition">
            {match.choices.map(label=><button type="button" key={label} aria-pressed={label===picked}
              onClick={()=>rule(recipient,{remove:label})}>{label===picked?'✓ ':''}{label}</button>)}
          </div>:match.choices.length>0&&<small>Ends {match.choices.join(', ')}</small>}
          <small>Confirm reach, components and action availability. Resolve other modifiers manually.</small>
        </>}
        <button className="primary" disabled={!match||chooseOne&&!match.choices.includes(picked??'')}
          onClick={()=>void run({...input,requirements_checked:true})}>Cast · Level {input.slot}</button>
      </>:q.healing?<>
        <small>{q.eligible.length?'Confirm action availability, reach, components and no extra healing modifiers.':'Choose an injured creature above 0 HP. Check conditions, effects and maximum HP.'}</small>
        {q.count>1&&<small>{input.targets.length} of {q.count} chosen</small>}
        {input.targets.length>1&&<div>Healing dice {(["shared","individual"] as const).map(mode=><button type="button" key={mode} aria-pressed={input.roll_mode===mode} onClick={()=>setInput({...input,roll_mode:mode})}>{input.roll_mode===mode?'✓ ':''}{mode==='shared'?'Roll once':'Roll per creature'}</button>)}</div>}
        <button className="primary" disabled={!input.targets.length||(input.targets.length>1&&!input.roll_mode)} onClick={()=>void run({...input,requirements_checked:true})}>Confirm · Roll healing →</button>
      </>:<>
      {effects.filter(e=>!e.roll_grant).map(e=><div key={e.id}><b>{e.name}</b>
        {(e.concentration?['neutral','spell_bless','spell_bane']:['neutral']).map(k=><label key={k}><input type="radio" name={'effect'+e.id} checked={input.reviewed[e.id]===k}
          onChange={()=>setInput({...input,reviewed:{...input.reviewed,[e.id]:k}})}/>{k==='neutral'?'No roll modifier':k==='spell_bless'?'Bless':'Bane'}</label>)}</div>)}
      {input.targets.length>0&&<small>{input.targets.map(id=>byId(id).name).join(' → ')}</small>}
      {q.area?<small>{!singleSave&&!q.selection&&'Select everyone in the area. For more than four, resolve the entire cast manually. '}Resolve unsupported modifiers or missing facts manually.</small>:<small>Use SRD 5.2.1 in the order shown. Check range, defenses and modifiers. Resolve other rules manually.</small>}
      <button className="primary" disabled={(q.area?!input.targets.length||input.targets.some(k=>needsBonus(k)||!!q.direct&&!input.rulings[k]?.cover):input.targets.length!==q.count)||input.targets.some(missingFacts)||effects.some(e=>!e.roll_grant&&!input.reviewed[e.id])}
        onClick={()=>void run(q.delayed||q.on_hit||q.area&&(input.slot||q.direct||q.perception)?{...input,requirements_checked:true}:input)}>
          {q.perception?'Confirm sight or hearing, range & components · ':q.selection?'Confirm first sight, distances, paths & components · ':q.mixed?.points?'Confirm points, sight & components · ':q.direct||q.visible?'Confirm sight, range & components · ':q.delayed||q.on_hit||q.area&&input.slot?'Confirm range & components · ':''}{q.on_failure?'Roll saves':q.area?input.targets.length>1?'Roll shared damage':'Roll damage':'Roll attacks'} →</button></>}
    </>}
    {reply?.status==='ask'&&q?.kind==='temporary'&&<form key={reply.request} onSubmit={e=>{
      e.preventDefault();
      const faces=new FormData(e.currentTarget).getAll('face').map(Number);
      void run({...input,requirements_checked:true,answers:[{request:reply.request,value:{faces}}]});
    }}>
      <b>{actor.name} · {q.count}d{q.sides} + {q.modifier} temporary HP</b>
      <small>{q.casting_time} · Self · {q.components}</small>
      {!!q.current&&<small>You have {q.current} temporary HP. Choose which amount to keep after rolling.</small>}
      <div>{Array.from({length:q.count},(_,i)=><label key={i}>d{q.sides} <input type="number" name="face" required min={1} max={q.sides} autoFocus={!i}/></label>)}</div>
      <small>Clear any remaining temporary HP when you finish a long rest.</small>
      <button className="primary" type="submit">Confirm action & components · {q.current?'Compare':'Apply'} →</button>
    </form>}
    {reply?.status==='ask'&&q?.kind==='replacement'&&<>
      <b>{actor.name} · Choose temporary HP</b>
      <small>These amounts don’t stack. Either choice spends one slot.</small>
      <div>{(['keep_old','take_new'] as const).map(value=><button key={value} type="button" onClick={()=>void run({...input,answers:[...input.answers,{request:reply.request,value}]})}>
        {value==='keep_old'?'Keep '+q.current:'Take '+q.offer}
      </button>)}</div>
    </>}
    {reply?.status==='ask'&&q&&q.kind!=='targets'&&q.kind!=='slot'&&q.kind!=='temporary'&&q.kind!=='replacement'&&<Roll draft={draft} key={reply.request} q={q} name={q.shared?input.targets.length+' creatures':byId(q.target).name}
        next={value=>void run({...input,answers:[...input.answers,{request:reply.request,value}]})}/>}
    </fieldset>}
    {busy&&<small role="status">Resolving…</small>}
  </>;
  if(dock)return createPortal(<section aria-label={'Target '+name} className="combat-effects attack-wizard tracker-cast">{content}</section>,dock);
  return <dialog className="combat-effects attack-wizard" ref={dialog} aria-label={'Cast '+name}
    onCancel={e=>{e.preventDefault();cancel()}}>
    {content}
  </dialog>;
}
export function Roll({q,name,next,draft}:{draft:CombatEncounterDraft;q:Decision;name:string;next:(v:unknown)=>void}){
  if(q.mixed&&q.kind==='damage')return <TypedDamage q={q} types={q.mixed.types} name={name} next={next}/>;
  const healing=q.kind==='healing';
  const damage=q.kind==='damage'||healing;
  const sides=damage?q.sides:20;
  return <form onSubmit={e=>{
    e.preventDefault();
    const form=new FormData(e.currentTarget);
    const faces=form.getAll('face').map(Number);
    next(damage?{faces,apply:form.has('apply')}:{d20:faces,dice:Object.fromEntries(Object.keys(q.dice).map(k=>[k,Number(form.get('die'+k))]))});
  }}>
    <b>{healing?q.shared?'Shared healing':'Healing':damage?q.area&&q.shared?'Shared damage':'Damage':q.kind==='save'?q.ability+' save':q.kind==='attack'?'Attack '+(q.index+1):'Concentration'} · {name}</b>
    {q.mode==='advantage'&&<span>Advantage · Keep the higher roll</span>}
    {q.mode==='disadvantage'&&<span>Disadvantage · Keep the lower roll</span>}
    {healing&&<span>{(q.modifier??0)>=0?'+':''}{q.modifier} from casting ability · capped at max HP</span>}
    {!damage&&<span>{q.bonus>=0?'+':''}{q.bonus} vs {q.kind==='attack'?'AC':'DC'} {q.dc}</span>}
    <div>{Array.from({length:q.count},(_,i)=><label key={i}>d{sides} <input type="number" required name="face" autoFocus={!i} min={1} max={sides}/></label>)}</div>
    {Object.entries(q.dice??{}).map(([k,n])=><label key={k}>{draft.effects?.active.find(e=>e.id===k)?.name} {n<0?'−':'+'}d{Math.abs(n)} <input type="number" required name={'die'+k} min={1} max={Math.abs(n)}/></label>)}
    {damage&&q.optional!=null&&<label><input type="checkbox" defaultChecked name="apply"/> +{q.optional} damage</label>}
    <button type="submit" className="primary">Resolve →</button>
  </form>
}

function TypedDamage({q,types,name,next}:{q:Decision;types:string[];name:string;next:(v:unknown)=>void}){
  const [entries,setEntries]=useState(()=>types.map(()=>''));
  const pools=entries.map(raw=>raw.trim()?raw.trim().split(/[ ,]+/).map(Number):[]);
  const dice=q.roll_pools??types.map(type=>({type,count:q.count,sides:q.sides}));
  const valid=(pool:number[],i:number)=>pool.length===dice[i].count&&pool.every(n=>Number.isInteger(n)&&n>=1&&n<=dice[i].sides);
  const set=(i:number,value:string)=>setEntries(previous=>previous.map((v,j)=>i===j?value:v));
  function die(sides:number){
    const sample=new Uint32Array(1);
    const limit=2**32-(2**32%sides);
    do{crypto.getRandomValues(sample)}while(sample[0]>=limit);
    return 1+sample[0]%sides;
  }
  return <form onSubmit={e=>{
    e.preventDefault();
    if(pools.every(valid))next({faces:pools.flat()});
  }}>
    <b>{q.shared?'Shared damage':'Damage'} · {name}</b>
    <small>Roll or enter each die separated by spaces.</small>
    {types.map((t,i)=><div key={t} className="typed-damage">
      <label>{t} · {dice[i].count}d{dice[i].sides}
        <input aria-label={t+' dice'} required maxLength={160} value={entries[i]} onChange={e=>set(i,e.target.value)}/>
      </label>
      <button type="button" aria-label={'Roll '+t} onClick={()=>set(i,Array.from({length:dice[i].count},()=>die(dice[i].sides)).join(' '))}>Roll</button>
      <output>{valid(pools[i],i)?pools[i].reduce((a,b)=>a+b,0):'—'}</output>
    </div>)}
    <button type="submit" disabled={!pools.every(valid)} className="primary">Resolve →</button>
  </form>
}
