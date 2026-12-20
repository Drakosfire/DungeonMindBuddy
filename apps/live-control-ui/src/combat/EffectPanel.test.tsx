import {useState} from 'react';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen} from '@testing-library/react';
import {manualCombatRecord} from './ManualCombat.testSupport';
import type {AnyCombatDraft} from './ManualCombatTypes';
import {EffectPanel} from './EffectPanel';

beforeEach(()=>{
  HTMLDialogElement.prototype.showModal=vi.fn(function(this:HTMLDialogElement){this.open=true;});
  HTMLDialogElement.prototype.close=vi.fn();
});
afterEach(cleanup);

function TestPanel(){
  const [draft,set]=useState<AnyCombatDraft>(()=>manualCombatRecord().draft);
  return <EffectPanel draft={draft} source={draft.entities[0].id}
    close={()=>{}} commit={next=>{set(next);return true;}}/>;
}
const click=(text:string)=>fireEvent.click(screen.getByText(text));
const fill=(label:string,value:string)=>fireEvent.change(screen.getByLabelText(label),{target:{value}});

it('tracks damage, adjudicates a check and ends concentration',()=>{
  render(<TestPanel/>);
  fill('Effect name','Fog');
  click('Concentration');
  click('Start effect');
  fill('Damage taken','8');
  click('Queue check only');
  fill('DC','10000');
  click('Save this occurrence');
  expect(screen.getByRole('alert').textContent).toContain('DC');
  fill('DC','14');
  click('Save this occurrence');
  expect(screen.queryByText('Save this occurrence')).toBeNull();
  click('Failure');
  expect(screen.queryByText('End Fog')).toBeNull();
  expect(screen.getByText(/failure 14/)).toBeTruthy();
});

it('requires targets and distinguishes round steps from turns',()=>{
  render(<TestPanel/>);
  fill('Effect name','Scorch');
  click('+ Recurring step');
  fill('Trigger','round');
  fill('Amount or dice','2d6');
  click('Start effect');
  expect(screen.getByRole('alert').textContent).toContain('affected');
  fireEvent.click(screen.getAllByLabelText('Crew')[0]);
  click('Start effect');
  expect(screen.getByText(/Round close · damage 2d6/)).toBeTruthy();
  click('End Scorch');
  click('Confirm end');
  expect(screen.queryByText('End Scorch')).toBeNull();
});

it('distinguishes creatures with the same name by roster position',()=>{
  const {draft}=manualCombatRecord();
  draft.entities.push({...draft.entities[0],id:'second'});
  render(<EffectPanel draft={draft} source="second" close={()=>{}} commit={()=>true}/>);
  expect(screen.getAllByLabelText('Crew · #1')[0]).not.toBe(screen.getAllByLabelText('Crew · #2')[0]);
});
