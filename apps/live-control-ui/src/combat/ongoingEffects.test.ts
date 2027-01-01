import {checkpoint,releaseRecipient,endFromRow,endEffect} from './effectResolution';
import {expect, it} from 'vitest';
import {planEffectEnd, validateEffectLinks, type EffectLinks} from './ongoingEffects';

const actors = new Set(['caster', 'wolf', 'target']);
const spell: EffectLinks = {
  id: 'spell', name: 'Summon', source_id: 'caster', concentration: true,
  target_ids: [], summon_ids: ['wolf'], owner_id: null,
};
const bite = {...spell, id: 'bite', name: 'Bite', source_id: 'wolf', owner_id: 'spell',
  concentration: false, target_ids: ['target'], summon_ids: []};
const wound = {...bite, id: 'wound', owner_id: 'bite'};
const independent = {...wound, id: 'poison', owner_id: null};

it('follows explicit ownership across sources regardless of list order', () => {
  const effects = [wound, independent, spell, bite];
  validateEffectLinks(effects, actors);
  expect(planEffectEnd(effects, 'spell')).toEqual({
    ended: [wound, spell, bite], remaining: [independent], reviewSummons: ['wolf'],
  });
  expect(planEffectEnd(effects, 'bite').remaining).toEqual([independent, spell]);
  expect(effects).toEqual([wound, independent, spell, bite]);
});

it('distinguishes concentration by caster and rejects silent replacement', () => {
  const other = {...spell, id: 'second'};
  expect(() => validateEffectLinks([spell, other], actors)).toThrow(/replacement/);
  validateEffectLinks([spell, {...other, source_id: 'target'}], actors);
});

it.each([
  [spell, spell], [bite], [{...spell, owner_id: 'spell'}],
  [bite, {...spell, owner_id: 'bite'}], [{...spell, source_id: 'missing'}],
  [{...spell, target_ids: ['missing']}], [{...spell, summon_ids: ['wolf','wolf']}],
].map(effects => ({effects})))('rejects invalid links %#', ({effects}) => {
  expect(() => validateEffectLinks(effects, actors)).toThrow();
});

it('rejects stale end requests', () => {
  expect(() => planEffectEnd([spell], 'missing')).toThrow(/no longer active/);
});

it('ends sibling branches together and lists their shared summon once', () => {
  const first = {...bite, summon_ids: ['wolf']};
  const second = {...first, id: 'howl'};
  const root = {...spell, summon_ids: []};
  const effects = [second, root, first, wound, independent];
  validateEffectLinks(effects, actors);
  expect(planEffectEnd(effects, root.id)).toEqual({
    ended: [second, root, first, wound], remaining: [independent], reviewSummons: ['wolf'],
  });
  expect(planEffectEnd(effects, first.id).remaining).toEqual([second, root, independent]);
});

import {beginEffect, damageCheck, editPrompt, resolvePrompt, withEffects} from './effectResolution';
import {manualCombatRecord} from './ManualCombat.testSupport';
import type {CombatEncounterDraft, CombatEntity} from './combatTypes';
import type {EncounterEffects, OngoingEffect, EffectInstruction} from './ongoingEffects';

function encounter(): CombatEncounterDraft {
  const entities = [...actors].map((id, index) => ({id, order:index+1, name:id,
    temp_hp:2, hp:8, max_hp:10}) as CombatEntity);
  return {schema:'dmb_combat_encounter_draft_v1', title:'Gate', round:1, entities, groups:[],
    active_turn_entity_id:'caster', round_start_entity_id:'caster', queue_model:'circular_barrel_v1', provenance:[]};
}

const focus: OngoingEffect = {...spell, notes:'', rounds_left:null, instructions:[]};
const damage: EffectInstruction = {action:'damage',timing:'start',whose:'target',
  instruction:'Burn', amount:'1d6',dc:null,ends_on_success:false};
const burn: OngoingEffect = {...focus, ...independent, target_ids:['caster'], instructions:[damage]};
function due(effect: OngoingEffect): EncounterEffects {
  return {cursor:1, processed:1,active:[effect],review_summons:[],recent:[],pending:[{
    id:'once', actor_id:effect.target_ids[0], effect_id:effect.id, instruction_index:0,
    damage:null, amount:'1d6', instruction:'Burn', dc:null,
  }]};
}

it('preserves separate damage checks, ends dependents on failure and keeps unrelated effects', () => {
  const draft = beginEffect(beginEffect(beginEffect(encounter(),focus),{...focus,...bite}),burn);
  const hit = damageCheck(damageCheck(draft, 'caster', 2), 'caster', 10);
  const [a,b] = hit.effects!.pending;
  expect(a.id).not.toBe(b.id);
  const success = resolvePrompt(editPrompt(hit, {...a,dc:14}), a.id, {result:'success'});
  expect(success.effects?.active).toEqual(hit.effects?.active);
  expect(success.effects?.recent[0].value).toBe(14);
  const failed = resolvePrompt(success,b.id,{result:'failure'});
  expect(failed.effects?.active).toEqual([burn]);
  expect(failed.effects?.review_summons).toEqual(['wolf']);
  expect(failed.entities).toEqual(draft.entities);
  expect(hit.effects?.pending).toHaveLength(2);
});

it('requires the exact concentration being replaced and cancels its outstanding decisions',()=>{
  const draft=damageCheck(beginEffect(encounter(),focus),'caster',3);
  const next={...focus,id:'replacement'};
  expect(()=>beginEffect(draft,next)).toThrow(/replacing/);
  expect(()=>beginEffect(draft,next,'other')).toThrow(/replacing/);
  const replaced=beginEffect(draft,next,focus.id);
  expect(replaced.effects?.active).toEqual([next]);
  expect(replaced.effects?.pending).toEqual([]);
  expect(replaced.effects?.review_summons).toEqual(['wolf']);
});

it('resolves damage once, preserving the original snapshot and checking even fully absorbed damage',()=>{
  const draft=beginEffect(withEffects(encounter(),due(burn)),focus);
  const before=structuredClone(draft);
  const after=resolvePrompt(draft,'once',{result:'applied',value:2});
  expect(after.entities[0]).toMatchObject({temp_hp:0,hp:8});
  expect(after.effects?.pending[0]).toMatchObject({damage:2,effect_id:focus.id});
  expect(()=>resolvePrompt(structuredClone(after),'once',{result:'applied',value:2})).toThrow(/closed/);
  expect(draft).toEqual(before);
  expect(resolvePrompt(draft,'once',{result:'skipped'}).entities).toEqual(draft.entities);
  expect(()=>resolvePrompt(draft,'once',{result:'applied',value:0})).toThrow(/positive/);
});

it('caps healing and leaves temporary HP alone',()=>{
  const draft=withEffects(encounter(),due({...burn,instructions:[{...damage,action:'healing'}]}));
  expect(resolvePrompt(draft,'once',{result:'applied',value:10}).entities[0]).toMatchObject({hp:10,temp_hp:2});
});

it('requires a chosen manual resource and uses the profile limits',()=>{
  const {draft}=manualCombatRecord();
  const id=draft.entities[0].id;
  const pending=withEffects(draft,due({...burn,source_id:id,target_ids:[id]}));
  expect(()=>resolvePrompt(pending,'once',{result:'applied',value:5})).toThrow(/resource/);
  const after=resolvePrompt(pending,'once',{result:'applied',value:5,resource:'stress'});
  expect(after.entities[0].values.resources.stress.current).toBe(0);
  expect(draft.entities[0].values.resources.stress.current).toBe(2);
});

it('ends a recurring effect on save success only when configured',()=>{
  const step:EffectInstruction={...damage,action:'save',ends_on_success:true};
  const draft=withEffects(encounter(),due({...burn,instructions:[step]}));
  expect(resolvePrompt(draft,'once',{result:'failure'}).effects?.active).toHaveLength(1);
  expect(resolvePrompt(draft,'once',{result:'success'}).effects?.active).toHaveLength(0);
  expect(()=>resolvePrompt(draft,'once',{result:'applied'})).toThrow(/outcome/);
});

it.each([1,4])('never heals negative HP on %i damage with temporary HP',value=>{
  const draft=encounter();
  draft.entities[0].hp=-3;
  const after=resolvePrompt(withEffects(draft,due(burn)),'once',{result:'applied',value});
  expect(after.entities[0]).toMatchObject({hp:-3,temp_hp:Math.max(2-value,0)});
});

it('enforces the generated schema before accepting an effect',()=>{
  expect(()=>beginEffect(encounter(),{...burn,rounds_left:0})).toThrow();
  expect(()=>beginEffect(encounter(),{...burn,instructions:Array(9).fill(damage)})).toThrow();
});

it('checks final serialized size after healing increases HP width',()=>{
  const draft=withEffects(encounter(),due({...burn,instructions:[{...damage,action:'healing'}]}));
  draft.entities[0].hp=9;
  draft.entities[0].notes='';
  const sample=resolvePrompt(draft,'once',{result:'applied',value:1});
  const size=new TextEncoder().encode(JSON.stringify(sample)).length;
  draft.entities[0].notes='a'.repeat(700*1024-size+1);
  expect(()=>resolvePrompt(draft,'once',{result:'applied',value:1})).toThrow(/full/);
  expect(draft.entities[0].hp).toBe(9);
});

it('rejects conversion of numeric HP text outside the negative storage limit',()=>{
  const draft=withEffects(encounter(),due(burn));
  draft.entities[0].hp='-1000000';
  expect(()=>resolvePrompt(draft,'once',{result:'applied',value:2})).toThrow(/HP exceeds/);
});

import {effectBoundary,prepareTurn} from './effectTiming';
import {stepCombatTurn} from './combatTurn';

function step(draft: CombatEncounterDraft, direction:'next'|'previous'='next') {
  return effectBoundary(draft,stepCombatTurn(draft,direction),direction);
}

it('times source, target, every participant and round instructions separately',()=>{
  const rules: EffectInstruction[] = [
    {...damage,whose:'source',timing:'end'},
    {...damage,whose:'target'},
    {...damage,whose:'each'},
    {...damage,whose:'round',timing:'round'},
  ];
  const draft=beginEffect(encounter(),{...burn,source_id:'caster',target_ids:['wolf','target'],instructions:rules});
  const first=step(draft);
  expect(first.effects?.pending.map(p=>[p.instruction_index,p.actor_id])).toEqual([
    [0,'wolf'],[0,'target'],[1,'wolf'],[2,'wolf'],[2,'target'],
  ]);
  const second=step(first);
  expect(second.effects?.pending.slice(5).map(p=>p.instruction_index)).toEqual([1,2,2]);
  const third=step(second);
  expect(third.effects?.pending.slice(8).map(p=>p.instruction_index)).toEqual([3,3,2,2]);
});

it('reopens and corrects turns without repeating start damage or an ending save',()=>{
  const draft=beginEffect(encounter(),{...burn,target_ids:['wolf'],instructions:[
    damage,{...damage,action:'save',timing:'end',ends_on_success:true},
  ]});
  const started=step(draft);
  const hit=resolvePrompt(started,started.effects!.pending[0].id,{result:'applied',value:5});
  expect(hit.entities[1].hp).toBe(5);
  const back=step(hit,'previous');
  const reopened=JSON.parse(JSON.stringify(back));
  const forward=step(reopened);
  expect(forward).toEqual(hit);
  const end=step(forward);
  expect(step(step(end,'previous'))).toEqual(end);
  const saved=resolvePrompt(end,end.effects!.pending[0].id,{result:'success'});
  expect(step(step(step(saved))).effects?.pending).toEqual([]);
  expect(saved.entities[1].hp).toBe(5);
});

it('preserves final decisions when duration runs out, including dependent effects',()=>{
  const start={...encounter(),active_turn_entity_id:'target'};
  const timed=beginEffect(start,{...focus,rounds_left:1});
  const draft=beginEffect(timed,{...burn,owner_id:focus.id,target_ids:['caster'],instructions:[
    {...damage,timing:'round',whose:'round'}, damage,
  ]});
  const wrapped=step(draft);
  expect(wrapped.effects?.pending).toHaveLength(1);
  expect(wrapped.effects?.pending[0].instruction_index).toBe(0);
  expect(step(step(wrapped,'previous'))).toEqual(wrapped);
  expect(endEffect(wrapped,burn.id).effects?.active).toEqual([]);
  const later=step(step(step(wrapped)));
  expect(later.effects?.pending).toHaveLength(1);
  const after=resolvePrompt(later,later.effects!.pending[0].id,{result:'applied',value:3});
  expect(after.entities[0].hp).toBe(7);
  expect(after.effects?.active).toEqual([]);
  expect(after.effects?.review_summons).toEqual(['wolf']);
});

it('supports explicit round close without duplicating turn prompts on roundless profiles',()=>{
  const {draft}=manualCombatRecord();
  const id=draft.entities[0].id;
  const active=beginEffect(draft,{...burn,source_id:id,target_ids:[id],rounds_left:2,
    instructions:[damage,{...damage,timing:'round',whose:'round'}]});
  const back=effectBoundary(active,{...active,turn:{...active.turn,active_actor_id:id}},'previous');
  const marked=effectBoundary(back,back,'round');
  expect(marked.effects?.processed).toBe(1);
  expect(effectBoundary(marked,{...marked}).effects?.pending).toHaveLength(1);
  expect(marked.effects?.pending.map(row=>row.instruction_index)).toEqual([1]);
  expect(marked.effects?.active[0].rounds_left).toBe(1);
  expect(marked.turn).toEqual(back.turn);
});

it('does not tick durations again after repeated Back before the first tracked position',()=>{
  const draft=beginEffect({...encounter(),round:3},{...focus,rounds_left:2});
  const back=step(step(draft,'previous'),'previous');
  const replay=step(step(back));
  expect(replay.effects?.active[0].rounds_left).toBe(2);
  expect(step(step(step(replay))).effects?.active[0].rounds_left).toBe(1);
});

it('consumes replay distance while the roster has no effects',()=>{
  const back=step(step(beginEffect(encounter(),focus)),'previous');
  const forward=step(endEffect(back,focus.id));
  expect(step(beginEffect(forward,{...burn,target_ids:['target'],instructions:[damage]})).effects?.pending).toHaveLength(1);
});

it('holds the outgoing actor through saves, follow-up concentration and round close, once across reload',()=>{
  const draft=beginEffect(beginEffect(encounter(),focus),{...burn,rounds_left:2,instructions:[
    {...damage,timing:'end'}, {...damage,whose:'round',timing:'round',action:'reminder'},
  ]});
  draft.active_turn_entity_id='caster';
  draft.round_start_entity_id='wolf';
  const next=(d:CombatEncounterDraft)=>stepCombatTurn(d,'next');
  const held=prepareTurn(draft,next(draft))!;
  expect(held).toMatchObject({round:1,active_turn_entity_id:'caster'});
  expect(held.effects!.pending).toHaveLength(1);
  expect(prepareTurn(held,next(held))).toBe(held);
  const [hit]=held.effects!.pending;
  const damaged=resolvePrompt(held,hit.id,{result:'applied',value:4});
  const checking=damaged;
  expect(checking.effects!.pending[0].instruction_index).toBeNull();
  expect(prepareTurn(checking,next(checking))).toBe(checking);
  const done=resolvePrompt(checking,checking.effects!.pending[0].id,{result:'success'});
  const closing=prepareTurn(done,next(done))!;
  const reminder=closing.effects!.pending[0];
  expect(reminder.instruction_index).toBe(1);
  const completed=resolvePrompt(closing,reminder.id,{result:'skipped'});
  const restored:CombatEncounterDraft=JSON.parse(JSON.stringify(completed));
  expect(prepareTurn(restored,next(restored))).toBeNull();
  const moved=step(restored);
  expect(moved).toMatchObject({round:2,active_turn_entity_id:'wolf'});
  expect(moved.effects!.pending).toEqual([]);
  expect(moved.effects!.active[1].rounds_left).toBe(1);
  const back=step(step(moved));
  expect(prepareTurn(back,next(back))!.effects!.pending).toHaveLength(1);
  expect(moved.effects!.history!.ticks.map(t=>t.kind)).toEqual([
    'effect.applied','effect.applied','turn.end','round.end','turn.start']);
});

it('recovers a bound mechanical prompt and rejects inconsistent local history',()=>{
  const state=due(burn);
  state.history={version:1,stream:'one',ticks:[
    {id:'a',kind:'effect.applied',actor:burn.source_id,number:1},
    {id:'b',kind:'turn.start',actor:'caster',number:1}],
    intervals:[{effect:burn.id,source:burn.source_id,name:burn.name,targets:['caster'],applied:0,began:0,ended:null}],
    decisions:[{id:'once',effect:burn.id,step:0,actor:'caster',at:1,result:'pending'}]};
  expect(withEffects(encounter(),JSON.parse(JSON.stringify(state))).effects).toEqual(state);
  const saved=state.history.decisions.pop()!;
  expect(()=>withEffects(encounter(),state)).toThrow();
  state.history.decisions.push(saved);
  saved.step=1;
  expect(()=>withEffects(encounter(),state)).toThrow();
  saved.step=0;
  state.history.decisions[0].result='applied';
  expect(()=>withEffects(encounter(),state)).toThrow();
  state.history.decisions[0].result='pending';
  state.history.ticks[1].id='a';
  expect(()=>withEffects(encounter(),state)).toThrow();
});

it('records empty turns and reconciles a new end step during a held exit exactly once',()=>{
  const entered=step(encounter());
  expect(entered.effects?.history?.ticks.map(t=>t.kind)).toEqual(['turn.end','turn.start']);
  const save={...burn,target_ids:['wolf'],instructions:[{...damage,timing:'end' as const}]};
  const draft=beginEffect(entered,save);
  const next=(d:CombatEncounterDraft)=>stepCombatTurn(d,'next');
  const held=prepareTurn(draft,next(draft))!;
  const added=beginEffect(held,{...save,id:'second'});
  const done=resolvePrompt(added,added.effects!.pending[0].id,{result:'skipped'});
  const late=prepareTurn(done,next(done))!;
  expect(late.effects!.pending.map(p=>p.effect_id)).toEqual(['second']);
  const complete=resolvePrompt(late,late.effects!.pending[0].id,{result:'skipped'});
  expect(prepareTurn(complete,next(complete))).toBeNull();
  expect(step(complete).effects!.history!.ticks.filter(t=>t.kind==='turn.end')).toHaveLength(2);
});

it('can recover at the history limit without losing a pending save or reissuing it',()=>{
  const draft=beginEffect(encounter(),{...burn,instructions:[{...damage,action:'save',timing:'end',ends_on_success:true}]});
  const held=prepareTurn(draft,stepCombatTurn(draft,'next'))!;
  const h=held.effects!.history!;
  while(h.ticks.length<4096) h.ticks.push({kind:'round.end',number:null,id:String(h.ticks.length),actor:null});
  const id=held.effects!.pending[0].id;
  expect(()=>resolvePrompt(held,id,{result:'success'})).toThrow(/History full/);
  const recovered=checkpoint(held);
  expect(recovered.effects!.pending[0].id).toBe(id);
  const failed=resolvePrompt(recovered,id,{result:'failure'});
  expect(prepareTurn(failed,stepCombatTurn(failed,'next'))).toBeNull();
  expect(resolvePrompt(recovered,id,{result:'success'}).effects!.active).toEqual([]);
});

import {applyTimed, preview} from './effectCorrection';
it('reconciles only recorded turns and separates assumptions from current decisions',()=>{
  let draft=encounter();
  for(let n=0;n<9;n++) draft=step(draft);
  const grapple={...burn,source_id:'wolf',instructions:[{...damage,action:'save' as const,ends_on_success:true}]};
  const {rows}=preview(draft,grapple,1);
  expect(rows.map(r=>r.current)).toEqual([false,false,true]);
  const assumed=applyTimed(draft,grapple,undefined,1,false,{},true);
  expect(assumed.effects!.history!.decisions.map(d=>d.result)).toEqual(['assumed','assumed','pending']);
  expect(assumed.effects!.pending).toHaveLength(1);
  const escaped=applyTimed(draft,grapple,undefined,1,false,{[rows[0].key]:'success'},false);
  expect(escaped.effects!.active).toEqual([]);
  expect(escaped.effects!.pending).toEqual([]);
  expect(escaped.effects!.history!.decisions).toHaveLength(1);
  expect(escaped.effects!.history!.intervals[0].stop_after).toBe(rows[0].at);
  const expired=applyTimed(draft,{...grapple,rounds_left:1},undefined,1,false,{},true);
  expect(expired.effects!.history!.intervals[0].stop_after).toBeLessThan(rows[0].at);
  expect(applyTimed(draft,grapple,undefined,null,true,{},false).effects!.pending).toHaveLength(1);
  expect(applyTimed(draft,grapple,undefined,null,false,{},false).effects!.pending).toHaveLength(0);
  expect(draft.effects!.history!.decisions).toEqual([]);
});

it('preserves the other targets, their checks and concentration through a partial end',()=>{
  const shared={...focus,target_ids:['wolf','target','caster'],summon_ids:['wolf'],rounds_left:3,
    instructions:[{...damage,whose:'source' as const,timing:'end' as const}]};
  const cast=beginEffect(encounter(),shared);
  const held=prepareTurn(cast,stepCombatTurn(cast,'next'))!;
  expect(held.effects!.pending).toHaveLength(3);
  const released=endFromRow(held,shared.id,'wolf');
  expect(()=>endFromRow(released,shared.id,'wolf')).toThrow(/no longer affected/);
  expect(held.effects!.active[0].target_ids).toHaveLength(3);
  expect(released.effects!.active[0]).toEqual({...held.effects!.active[0],target_ids:['target','caster']});
  expect(released.effects!.pending).toEqual(held.effects!.pending.filter(p=>p.actor_id!=='wolf'));
  const h=released.effects!.history!;
  expect(h.intervals[1]).toMatchObject({began:h.intervals[0].began,targets:['wolf'],ended:expect.any(Number)});
  expect(h.decisions.find(d=>d.actor==='wolf')).toMatchObject({result:'cancelled',effect:h.intervals[1].effect});
  const restored=JSON.parse(JSON.stringify(released));
  const closed=endFromRow(restored,shared.id,'caster');
  expect(closed.effects.active).toHaveLength(0);
  expect(closed.effects.pending).toHaveLength(0);
});

it('releases targets without history and cleans up the last recipient',()=>{
  const shared={...focus,target_ids:['wolf','target'],summon_ids:[]};
  const cast=checkpoint(beginEffect(encounter(),shared));
  const one=endFromRow(cast,shared.id,'wolf');
  expect(one.effects!.active[0].target_ids).toEqual(['target']);
  expect(endFromRow(one,shared.id,'target').effects!.active).toHaveLength(0);
});

it('releases only the successful creature even if it is the caster',()=>{
  const effect={...focus,summon_ids:[],target_ids:['caster','wolf','target'],
    instructions:[{...damage,action:'save' as const,ends_on_success:'recipient' as const}]};
  const cast=applyTimed(encounter(),effect,undefined,null,true,{},false);
  const checked=damageCheck(cast,'caster',5);
  const saved=resolvePrompt(checked,checked.effects!.pending[0].id,{result:'success'});
  expect(saved.effects!.active[0].target_ids).toEqual(['wolf','target']);
  expect(saved.effects!.pending.map(p=>p.actor_id)).toEqual(['wolf','target','caster']);
  expect(saved.effects!.history!.decisions[0].result).toBe('success');
  const failed=resolvePrompt(saved,saved.effects!.pending[0].id,{result:'failure'});
  expect(failed.effects!.active[0].target_ids).toEqual(['wolf','target']);
  const global=applyTimed(encounter(),{...effect,instructions:[{...effect.instructions[0],ends_on_success:true}]},
    undefined,null,true,{},false);
  expect(resolvePrompt(global,global.effects!.pending[0].id,{result:'success'}).effects!.active).toEqual([]);
});

it('keeps later checks for other recipients during backdated saves',()=>{
  let draft=encounter();
  for(let n=0;n<9;n++) draft=step(draft);
  const item={...burn,target_ids:['wolf','caster'],instructions:[
    {...damage,action:'save' as const,ends_on_success:'recipient' as const}]};
  const rows=preview(draft,item,1).rows;
  const first=rows.find(r=>r.actor==='wolf')!;
  const answers:Record<string,'success'|'failure'>={[first.key]:'success'};
  for(const r of rows)if(r.actor==='caster'&&!r.current)answers[r.key]='failure';
  const next=applyTimed(draft,item,undefined,1,false,answers,false);
  expect(next.effects!.active[0].target_ids).toEqual(['caster']);
  expect(next.effects!.pending.map(p=>p.actor_id)).toEqual(['caster']);
  expect(next.effects!.history!.intervals[1].stop_after).toBe(first.at);
  expect(next.effects!.history!.decisions.filter(d=>d.actor==='wolf')).toHaveLength(1);
  expect(resolvePrompt(next,next.effects!.pending[0].id,{result:'success'}).effects!.active).toEqual([]);
});

import {rowEffects} from './ongoingEffects';
import {endEffect as endTimed} from './effectResolution';
const slow:OngoingEffect={...focus,id:'slow',target_ids:['target'],summon_ids:[],concentration:false,
  speed:{kind:'reduce_speed',action:'opaque',feet:10,expires:'source_next_start',include_special:true}};

it('expires a restored speed change on a new source start only',()=>{
  const draft=beginEffect(encounter(),slow);
  const target=step(step(draft));
  expect(target.active_turn_entity_id).toBe('target');
  const restored=JSON.parse(JSON.stringify(target));
  const replay=step(step(restored,'previous'));
  expect(replay.effects!.active).toEqual([slow]);
  const next=step(replay);
  expect(next.active_turn_entity_id).toBe('caster');
  expect(next.effects!.active).toEqual([]);
  expect(next.effects!.history!.ticks.slice(-2).map(t=>t.kind)).toEqual(['turn.start','effect.ended']);
  expect(endTimed(target,slow.id).effects!.active).toEqual([]);
});

it('shows one same-action reduction with independent caster clocks',()=>{
  const second={...slow,id:'other',source_id:'wolf',speed:{...slow.speed!,feet:15}};
  const both=beginEffect(beginEffect(encounter(),slow),second);
  expect(rowEffects(both.effects!.active,'caster')).toEqual([]);
  expect(rowEffects(both.effects!.active,'target')).toEqual([second]);
  expect(rowEffects(step(both).effects!.active,'target')).toEqual([slow]);
});

const veil:OngoingEffect={...focus,id:'veil',name:'Spell',target_ids:['wolf','target'],summon_ids:[],concentration:false,
  condition:{name:'Veil',action:'opaque',program:'a'.repeat(64),until:'end_caster_next_turn',source_turn_started:false}};

it('retains a failed save through the next source turn and ends before the following start',()=>{
  const cast=beginEffect(encounter(),veil);
  const target=step(step(cast));
  expect(target.effects!.active).toEqual([veil]);
  const caster=step(target);
  expect(caster.effects!.active[0].condition!.source_turn_started).toBe(true);
  const restored=JSON.parse(JSON.stringify(caster));
  const replay=step(step(restored,'previous'));
  const next=step(replay);
  expect(next.effects!.active).toEqual([]);
  expect(next.effects!.history!.ticks.slice(-3).map(t=>t.kind)).toEqual(['turn.end','effect.ended','turn.start']);
  expect(next.effects!.recent[0].result).toBe('ended');
});

it('keeps separate save recipients and independent sources',()=>{
  const cast=beginEffect(encounter(),veil);
  const one=endFromRow(cast,veil.id,'wolf');
  expect(one.effects!.active[0].target_ids).toEqual(['target']);
  expect(endFromRow(cast,veil.id,'caster').effects!.active).toEqual([]);
  const other={...veil,id:'second',source_id:'wolf',target_ids:['target']};
  const both=beginEffect(one,other);
  expect(step(step(both)).effects!.active.map(e=>e.id)).toEqual(['veil']);
});

it('retains the original deadline when a caster releases only themselves',()=>{
  const cast=beginEffect(encounter(),{...veil,target_ids:['caster','target']});
  const restored=JSON.parse(JSON.stringify(releaseRecipient(cast,veil.id,'caster')));
  const next=step(step(step(restored)));
  expect(next.effects!.active[0].target_ids).toEqual(['target']);
  expect(step(next).effects!.active).toEqual([]);
});

it('keeps hit restrictions on recipients and consumes only their own turn boundary',()=>{
  const hp:OngoingEffect={...focus,summon_ids:[],concentration:false,id:'hp',target_ids:['target'],
    prevention:{kind:'prevent',action:'a',program:'d'.repeat(64),operation:'regain_hp',
      expires:'source_next_end',source_turn_started:false}};
  const oa:OngoingEffect={...hp,id:'oa',prevention:{...hp.prevention!,action:'b',
    operation:'opportunity_attack',expires:'target_next_start'}};
  const cast=beginEffect(beginEffect(encounter(),hp),oa);
  expect(rowEffects(cast.effects!.active,'caster')).toEqual([]);
  expect(rowEffects(cast.effects!.active,'target')).toHaveLength(2);
  const wolf=step(cast);
  expect(wolf.effects!.active).toHaveLength(2);
  const target=step(wolf);
  expect(target.effects!.active).toEqual([hp]);
  const caster=step(target);
  expect(caster.effects!.active[0].prevention!.source_turn_started).toBe(true);
  const replay=step(step(JSON.parse(JSON.stringify(caster)),'previous'));
  expect(replay.effects!.active).toHaveLength(1);
  expect(step(replay).effects!.active).toEqual([]);
});

it('prevents recurring HP recovery only during the recipient restriction and keeps Skip',()=>{
  const hp:OngoingEffect={...focus,source_id:'wolf',summon_ids:[],concentration:false,id:'hp',
    target_ids:['caster'],prevention:{kind:'prevent',action:'a',program:'a'.repeat(64),
      operation:'regain_hp',expires:'source_next_end',source_turn_started:false}};
  const healing={...burn,instructions:[{...damage,action:'healing' as const}]};
  const active=beginEffect(withEffects(encounter(),due(healing)),hp);
  const apply=(d:CombatEncounterDraft)=>resolvePrompt(d,d.effects!.pending[0].id,{result:'applied',value:1});
  expect(()=>apply(active)).toThrow(/HP recovery is blocked/);
  const skipped=resolvePrompt(active,'once',{result:'skipped'});
  expect(skipped.entities[0].hp).toBe(8);
  expect(apply(step(step(step(skipped)))).entities[0].hp).toBe(9);
  const oa:OngoingEffect={...hp,prevention:{...hp.prevention!,operation:'opportunity_attack',expires:'target_next_start'}};
  expect(apply(beginEffect(withEffects(encounter(),due(healing)),oa)).entities[0].hp).toBe(9);
});

it('times ground by source turns without attaching it to occupants',()=>{
  const ground:OngoingEffect={...focus,id:'ground',summon_ids:[],target_ids:[],concentration:false,terrain:{action:'opaque',program:'b'.repeat(64),terrain:'Difficult Terrain',substrate:'ground_in_cylinder',
      ends:'end_of_casters_next_turn',extra_foot_per_foot:1,source_turn_started:false}};
  const cast=beginEffect(encounter(),ground);
  expect(rowEffects(cast.effects!.active,'caster')).toHaveLength(1);
  expect(rowEffects(cast.effects!.active,'target')).toEqual([]);
  const next=step(step(step(cast)));
  expect(next.effects!.active[0].terrain?.source_turn_started).toBe(true);
  const replay=step(step(JSON.parse(JSON.stringify(next)),'previous'));
  expect(replay.effects!.active).toHaveLength(1);
  expect(step(replay).effects!.active).toEqual([]);
});

it('tracks next attack deadlines on the source or recipient through replay',()=>{
  const shared={...focus,summon_ids:[],target_ids:['target'],concentration:false};
  const term={kind:'next_attack',action:'opaque',program:'b'.repeat(64),turn_started:false} as const;
  const marked:OngoingEffect={...shared,id:'marked',next_attack:{...term,role:'defender',mode:'advantage',until:'end_of_casters_next_turn'}};
  const impaired:OngoingEffect={...shared,id:'impaired',next_attack:{...term,role:'attacker',mode:'disadvantage',until:'end_of_recipients_next_turn'}};
  const draft=beginEffect(beginEffect(encounter(),marked),impaired);
  expect(rowEffects(draft.effects!.active,'caster')).toEqual([]);
  expect(rowEffects(draft.effects!.active,'target')).toHaveLength(2);
  const target=step(step(draft));
  expect(target.effects!.active.map(e=>e.next_attack?.turn_started)).toEqual([false,true]);
  const replay=step(step(JSON.parse(JSON.stringify(target)),'previous'));
  expect(replay.effects!.active).toHaveLength(2);
  const caster=step(replay);
  expect(caster.effects!.active.map(e=>e.id)).toEqual(['marked']);
  expect(step(caster).effects!.active).toEqual([]);
});

it('holds only the next recipient end and consumes one later roll through reload',()=>{
  const delayed={id:'a'.repeat(64),program:'b'.repeat(64),cast:'cast',action:'opaque',
    source:'caster',target:'caster',slot:2,critical:false,count:2,sides:4,damage_type:'Acid',
    when:'end_target_next_turn',turn_started:false} as const;
  const later:OngoingEffect={...burn,source_id:'caster',id:'later:'+delayed.id,delayed,instructions:[
    {...damage,timing:'end',action:'reminder'}]};
  const draft=beginEffect(encounter(),later);
  const leave=(d:CombatEncounterDraft)=>prepareTurn(d,stepCombatTurn(d,'next'));
  expect(leave(draft)).toBeNull();
  const wolf=step(draft);
  expect(leave(wolf)).toBeNull();
  const target=step(wolf);
  expect(leave(target)).toBeNull();
  const caster=step(target);
  expect(caster.effects!.active[0].delayed!.turn_started).toBe(true);
  const held=JSON.parse(JSON.stringify(leave(caster))) as CombatEncounterDraft;
  expect(held.effects!.pending).toHaveLength(1);
  expect(leave(held)).toBe(held);
  const prompt=held.effects!.pending[0];
  expect(prompt.actor_id).toBe('caster');
  const resolved=resolvePrompt(held,prompt.id,{result:'applied'});
  expect(resolved.effects!.active).toEqual([]);
  expect(resolved.effects!.pending).toEqual([]);
  expect(leave(resolved)).toBeNull();
  expect(()=>resolvePrompt(resolved,prompt.id,{result:'applied'})).toThrow(/closed/);
});

const swift:OngoingEffect={...slow,id:'swift',source_id:'wolf',target_ids:['target','caster'],
  speed:{kind:'increase_speed',action:'quick',feet:10,expires:'elapsed',include_special:true,
    remaining_cycles:2,awaiting_source:false}};

it('counts full source cycles through checkpoint, reload, Back and recipient removal',()=>{
  const cast=beginEffect(step(encounter()),swift);
  const wrapped=step(step(cast));
  expect(wrapped.effects!.active[0].speed).toMatchObject({remaining_cycles:2,awaiting_source:true});
  const resumed=checkpoint(JSON.parse(JSON.stringify(wrapped)));
  const next=step(resumed);
  const replay=step(step(next,'previous'));
  expect(replay.effects!.active[0].speed).toMatchObject({remaining_cycles:1,awaiting_source:false});
  const left=endFromRow(replay,'swift','target');
  expect(left.effects!.active[0].target_ids).toEqual(['caster']);
  const last=step(step(left));
  expect(last.effects!.active).toHaveLength(1);
  expect(step(last).effects!.active).toEqual([]);
});

it('counts a skipped source position when the caster is defeated',()=>{
  const cast=beginEffect(step(encounter()),swift);
  const target=step(cast);
  target.entities=target.entities.map(e=>e.id==='wolf'?{...e,defeated:true}:e);
  const back=step(target);
  expect(back.active_turn_entity_id).toBe('caster');
  expect(step(back).effects!.active[0].speed).toMatchObject({remaining_cycles:1,awaiting_source:false});
});

it('keeps equal copies independent, showing the latest and restoring the previous one',()=>{
  const second={...swift,id:'other',source_id:'caster'};
  const both=beginEffect(beginEffect(encounter(),swift),second);
  expect(rowEffects(both.effects!.active,'target')).toEqual([second]);
  const released=endFromRow(both,'other','target');
  expect(rowEffects(released.effects!.active,'target')).toEqual([swift]);
  expect(endFromRow(both,'swift','wolf').effects!.active).toEqual([second]);
});

it('does not accept missing targets, double clocks or invalid cycle counts',()=>{
  for(const bad of [{...swift,target_ids:[]},{...swift,rounds_left:2},
    {...swift,speed:{...swift.speed!,remaining_cycles:0}}]){
    expect(()=>beginEffect(encounter(),bad)).toThrow();
  }
});

it('retains the suppressed self-cast as a source control without a second bonus',()=>{
  const own={...swift,source_id:'caster'};
  const both=beginEffect(beginEffect(encounter(),own),{...swift,id:'second'});
  expect(rowEffects(both.effects!.active,'caster').map(e=>e.id)).toEqual(['swift','second']);
  expect(rowEffects(both.effects!.active,'target').map(e=>e.id)).toEqual(['second']);
});

it('does not double debit the last position when it is skipped across a wrap',()=>{
  const cast=beginEffect(step(step(encounter())),{...swift,source_id:'target',target_ids:['caster']});
  const wolf=step(step(cast));
  wolf.entities=wolf.entities.map(e=>e.id==='target'?{...e,defeated:true}:e);
  const once=step(wolf);
  expect(once.effects!.active[0].speed).toMatchObject({remaining_cycles:1,awaiting_source:true});
  expect(step(step(once)).effects!.active).toHaveLength(0);
  const restored={...once,entities:once.entities.map(e=>({...e,defeated:false}))};
  expect(step(restored).effects!.active).toHaveLength(1);
  expect(step(step(restored)).effects!.active).toHaveLength(0);
});

it('uses the first living position when a solo caster has no recorded round anchor',()=>{
  const draft=encounter();
  draft.round_start_entity_id=null;
  draft.entities=draft.entities.filter(entity=>entity.id==='caster');
  const cast=beginEffect(draft,{...swift,source_id:'caster',target_ids:['caster']});
  const next=step(cast);
  expect(next.effects!.active[0].speed).toMatchObject({remaining_cycles:1,awaiting_source:false});
  expect(step(next).effects!.active).toHaveLength(0);
});

it('keeps a granted sense through reload and expires on the source cycle',()=>{
  const grant:OngoingEffect={...focus,id:'vision',source_id:'wolf',concentration:false,summon_ids:[],target_ids:['target'],
    sense:{action:'vision',program:'b'.repeat(64),feet:150,remaining_cycles:1,awaiting_source:false}};
  const cast=beginEffect(step(encounter()),grant);
  const atAnchor=checkpoint(JSON.parse(JSON.stringify(step(step(cast)))));
  expect(atAnchor.effects!.active[0].sense).toMatchObject({feet:150,awaiting_source:true});
  expect(step(atAnchor).effects!.active).toHaveLength(0);
});
it('keeps a concentrating roll grant through reload and expires on the source cycle',()=>{
  const grant:OngoingEffect={...focus,id:'vision',source_id:'wolf',concentration:true,summon_ids:[],target_ids:['target'],
    roll_grant:{action:'vision',program:'b'.repeat(64),remaining_cycles:1,awaiting_source:false}};
  const cast=beginEffect(step(encounter()),grant);
  const atAnchor=checkpoint(JSON.parse(JSON.stringify(step(step(cast)))));
  expect(atAnchor.effects!.active[0].roll_grant).toMatchObject({awaiting_source:true});
  expect(step(atAnchor).effects!.active).toHaveLength(0);
});

it('separates the concentrating caster from their own roll grant membership',()=>{
  const grant:OngoingEffect={...focus,id:'bonus',summon_ids:[],target_ids:['caster','wolf','target'],
    roll_grant:{action:'bonus',program:'b'.repeat(64),remaining_cycles:10,awaiting_source:false}};
  const cast=beginEffect(encounter(),grant);
  const left=releaseRecipient(cast,grant.id,'caster');
  expect(left.effects!.active[0].target_ids).toEqual(['wolf','target']);
  const one=endFromRow(left,grant.id,'wolf');
  expect(one.effects!.active[0].target_ids).toEqual(['target']);
  expect(endFromRow(one,grant.id,'caster').effects!.active).toHaveLength(0);
  expect(endFromRow(cast,grant.id,'caster').effects!.active).toHaveLength(0);
});

it('holds each recipient at departure, survives reload and retains only failed saves',()=>{
  const grant:OngoingEffect={...focus,id:'hold',summon_ids:[],target_ids:['wolf','target'],
    roll_grant:{action:'grant',program:'a'.repeat(64),remaining_cycles:10,awaiting_source:false,
      retry:{condition:'Paralyzed',ability:'Wisdom',dc:15,bonuses:{wolf:1,target:2}}},
    instructions:[{action:'save',timing:'end',whose:'target',amount:'',instruction:'Wisdom save',dc:15,ends_on_success:'recipient'}]};
  const cast=beginEffect(encounter(),grant);
  const exit=(d:CombatEncounterDraft)=>prepareTurn(d,stepCombatTurn(d,'next'));
  expect(exit(cast)).toBeNull();
  const held=exit(step(cast))!;
  const wolf=held.effects!.pending[0];
  expect(wolf.actor_id).toBe('wolf');
  const done=resolvePrompt(JSON.parse(JSON.stringify(held)) as CombatEncounterDraft,wolf.id,{result:'success'});
  expect(done.effects!.active[0].target_ids).toEqual(['target']);
  expect(exit(done)).toBeNull();
  const other=exit(step(done))!;
  const check=other.effects!.pending[0];
  expect(check.actor_id).toBe('target');
  const remains=resolvePrompt(other,check.id,{result:'failure'});
  expect(exit(remains)).toBeNull();
  const repeat=exit(step(step(step(remains))))!;
  expect(repeat.effects!.pending[0].id).not.toBe(check.id);
  expect(endEffect(repeat,'hold').effects!.pending).toEqual([]);
});

it.each(['maintained','elapsed'] as const)('restores and expires %s armor without changing recorded AC',armor=>{
 const grant:OngoingEffect={...focus,id:'armor',source_id:'wolf',concentration:armor==='maintained',summon_ids:[],target_ids:['target'],
   roll_grant:{armor,action:'ac',program:'c'.repeat(64),remaining_cycles:1,awaiting_source:false}};
 const initial=step(encounter());
 const cast=beginEffect(initial,grant);
 const restored=checkpoint(JSON.parse(JSON.stringify(step(step(cast)))));
 expect(restored.effects!.active[0].roll_grant?.armor).toBe(armor);
 const expired=step(restored);
 expect(expired.effects!.active).toHaveLength(0);
 expect(expired.entities.map(e=>e.ac)).toEqual(initial.entities.map(e=>e.ac));
});

it('keeps only recorded turns across reordering, retcon, reload and replay',()=>{
  const original=step(step(step(encounter())));
  const reordered={...original,entities:[...original.entities].reverse()};
  const before=step(reordered,'previous');
  expect(before.active_turn_entity_id).toBe('target');
  expect(before.round).toBe(1);
  const key=before.effects!.history!.ticks.find(t=>t.kind==='turn.start'&&t.actor==='target')!.id;
  before.effects!.retcon=key;
  expect(()=>checkpoint(before)).toThrow(/latest turn/);
  const saved=JSON.parse(JSON.stringify(before));
  const earlier=step(saved,'previous');
  expect(earlier.active_turn_entity_id).toBe('wolf');
  expect(earlier.effects?.retcon).toBeUndefined();
  expect(step(saved)).toEqual(reordered);
  expect(step(step(earlier))).toEqual(reordered);
});

it('keeps a defeat while replaying and avoids replacing an unrecorded live selection',async()=>{
  const {traverseRecorded}=await import('./combatTurn');
  const live=step(step(encounter()));
  expect(traverseRecorded({...live,active_turn_entity_id:'caster'},'previous')).toBeUndefined();
  const prior=step(live,'previous');
  const entities=prior.entities.map(e=>e.id==='wolf'?{...e,defeated:true}:e);
  const result=effectBoundary(prior,{...stepCombatTurn(prior,'next'),entities});
  expect(result.entities[1].defeated).toBe(true);
  expect(result.active_turn_entity_id).toBe('target');
  expect(result.effects).toEqual(live.effects);
});

it("expires movement at departure and preserves rolled armor until the next own start",()=>{
  const shared={...focus,concentration:false,summon_ids:[],target_ids:["caster"]};
  const link={grant:"ability",event:"event",proof:"f".repeat(64)};
  const active:OngoingEffect[]=[
    {...shared,id:"move",activation:{...link,kind:"nonprovoking",until:"turn_end",value:null}},
    {...shared,id:"ac",activation:{...link,kind:"armor",until:"next_start",value:5}},
  ];
  const start=withEffects(encounter(),{...due(focus),active,pending:[]});
  const switched=step({...start,active_turn_entity_id:"wolf"});
  expect(switched.effects?.active.map(e=>e.id)).toEqual(["ac"]);
  const away=step(start);
  expect(away.effects?.active.map(e=>e.id)).toEqual(["ac"]);
  const replay=step(step(away,"previous"));
  expect(replay.effects?.active).toEqual(away.effects?.active);
  expect(step(replay).effects?.active).toEqual(away.effects?.active);
  expect(step(step(replay)).effects?.active).toEqual([]);
});

it("keeps movement through the outgoing check and closes it on actual departure",()=>{
  const move:OngoingEffect={...focus,id:"move",concentration:false,summon_ids:[],target_ids:["caster"],
    activation:{grant:"ability",event:"event",proof:"f".repeat(64),kind:"nonprovoking",until:"turn_end",value:null}};
  const start=beginEffect(beginEffect(encounter(),move),{...burn,instructions:[{...damage,timing:"end"}]});
  const held=prepareTurn(start,stepCombatTurn(start,"next"))!;
  expect(held.effects!.active.some(e=>e.activation)).toBe(true);
  const saved=JSON.parse(JSON.stringify(held)) as CombatEncounterDraft;
  const done=resolvePrompt(saved,saved.effects!.pending[0].id,{result:"skipped"});
  expect(step(done).effects?.active.some(e=>e.activation)).toBe(false);
});

it("keeps independent movement, assistance and hidden clocks through replay",()=>{
  const shared={...focus,concentration:false,summon_ids:[],target_ids:["caster"]};
  const term={choice:null,trigger:null,spell:null,intent:null,value:null};
  const active:OngoingEffect[]=[
    {...shared,id:"run",standard:{...term,kind:"extra_movement",until:"turn_end",value:30}},
    {...shared,id:"help",target_ids:["target"],standard:{...term,kind:"assist_attack",until:"next_start"}},
    {...shared,id:"hide",standard:{...term,kind:"hidden",until:"removed",value:19}},
  ];
  const start=withEffects(encounter(),{...due(focus),active,pending:[]});
  const away=step(start);
  expect(away.effects?.active.map(e=>e.id)).toEqual(["help","hide"]);
  const replay=step(step(away,"previous"));
  expect(replay.effects?.active).toEqual(away.effects?.active);
  expect(step(step(replay)).effects?.active.map(e=>e.id)).toEqual(["hide"]);
});

it("rejects cached movement without expiry and incomplete held records",()=>{
  const common={trigger:null,choice:null,spell:null,intent:null};
  for(const standard of [
    {...common,kind:"extra_movement",until:"removed",value:20},
    {...common,kind:"held",until:"next_start",value:null},
  ] as const) {
    const item={...focus,standard,concentration:false,summon_ids:[],target_ids:["caster"]};
    expect(()=>withEffects(encounter(),{...due(focus),active:[item],pending:[]})).toThrow();
  }
});

it("expires an outgoing penalty at the source start and a targeted advantage at the next source end",()=>{
  const shared={...focus,concentration:false,summon_ids:[],target_ids:["target"]};
  const term={choice:null,trigger:null,spell:null,intent:null,value:null};
  const active:OngoingEffect[]=[
    {...shared,id:"out",standard:{...term,kind:"outgoing",until:"next_start"}},
    {...shared,id:"hit",standard:{...term,kind:"against",until:"next_end",value:"initial"}},
  ];
  const start=beginEffect(beginEffect(encounter(),active[0]),active[1]);
  const away=step(start);
  expect(away.effects?.active.map(e=>e.id)).toEqual(["out","hit"]);
  const back=step(step(JSON.parse(JSON.stringify(away))));
  expect(back.effects?.active.map(e=>e.id)).toEqual(["hit"]);
  expect(step(checkpoint(back)).effects?.active).toEqual([]);
  expect(step(step(step(checkpoint(away)))).effects?.active).toEqual([]);
  expect(step(back).effects?.active).toEqual([]);
});

it('shows attack posture on the recipient while preserving caster controls', () => {
  const prone: OngoingEffect = {...focus, id:'fall', name:'Prone', concentration:false,
    target_ids:['target'], summon_ids:[], standard:{kind:'prone', until:'removed',
      origin_action:'strike', value:null, choice:null, trigger:null, spell:null, intent:null}};
  const active = [focus, prone];
  expect(rowEffects(active,'caster')).toEqual([focus]);
  expect(rowEffects(active,'target')).toEqual([prone]);
});
