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
