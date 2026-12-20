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
