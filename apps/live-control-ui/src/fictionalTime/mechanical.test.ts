import {expect, it} from 'vitest';
import {contains, occurrences, tick, type Anchor, type Subscription} from './mechanical';

const input = {stream_id:'run', cause_id:'one', position:1, kind:'turn.start', subject_id:'C'};
const start = tick(input);
const extra = tick({...input,cause_id:'two',position:2});
const interval: Anchor = {kind:'interval', stream_id:'run', start};
const save: Subscription = {kind:'turn.start',step_id:'save',selector:'affected',
  first:'next_match',mode:'required',termination:'instance'};

it('keeps retries stable and extra turns distinct without requiring a session',()=>{
  expect(start).toEqual(tick(input));
  expect(extra.tick_id).not.toBe(start.tick_id);
  expect(tick(input,1).tick_id).not.toBe(start.tick_id);
  expect(contains({...interval,parent:'session-7',stop:extra},'run',start)).toBe(true);
  expect(contains({...interval,stop:extra},'run',extra)).toBe(false);
  expect(contains({...interval,kind:'point'},'run',extra)).toBe(false);
});

it('orders corrections without moving historical ticks',()=>{
  const at = {...start,insertion:{id:'a',order:1}};
  const later = {...start,insertion:{id:'b',order:2}};
  expect(contains({...interval,start:at},'run',start)).toBe(false);
  expect(contains({...interval,start:at},'run',later)).toBe(true);
  expect(contains({...interval,start:at},'run',extra)).toBe(true);
  expect(()=>contains({...interval,start:extra,stop:start},'run',start)).toThrow(/Reversed/);
  expect(()=>contains(interval,'other',start)).toThrow(/Unrelated/);
  expect(()=>contains(interval,'run',{...extra,position:1})).toThrow(/Conflicting/);
});

it('keys one occurrence per selected recipient and only activates the bound instance',()=>{
  const match = (event = start, step = save) =>
    occurrences(event, interval,'g',step,'H',['C','C','D']);
  expect(match()).toEqual([['run','g','save',start.tick_id,'C']]);
  expect(match(extra)).not.toEqual(match());
  expect(match(start,{...save,selector:'source'})).toEqual([]);
  expect(match(start,{...save,selector:'all'})).toHaveLength(2);
  const apply = tick({...input,position:3,kind:'effect.applied',subject_id:'g'});
  expect(match(apply)).toEqual([]);
  const now = {...save,first:'also_now'} as const;
  expect(match(apply,now)).toHaveLength(2);
  expect(match({...apply,subject_id:'other'},now)).toEqual([]);
});

it('rejects a foreign tick even when the outer stream matches',()=>{
  const foreign = {...extra,stream_id:'elsewhere'};
  expect(()=>contains({...interval,stop:foreign},'run',start)).toThrow(/Unrelated/);
  expect(()=>contains({...interval,start:foreign},'run',extra)).toThrow(/Unrelated/);
  expect(()=>contains(interval,'run',foreign)).toThrow(/Unrelated/);
});
