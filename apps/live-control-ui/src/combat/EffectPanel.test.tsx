import userEvent from '@testing-library/user-event';
import {useState} from 'react';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen} from '@testing-library/react';
import {manualCombatRecord,sideCombatRecord} from './ManualCombat.testSupport';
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
  click('+ Add targets');
  fireEvent.click(screen.getByLabelText('Crew'));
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
  expect(screen.queryByLabelText('Crew · #1')).toBeNull();
  click('+ Add targets');
  fill('Search targets','#2');
  expect(screen.queryByLabelText('Crew · #1')).toBeNull();
  fireEvent.click(screen.getByLabelText('Crew · #2'));
  fill('Search targets','missing');
  expect(screen.getByText('No matching combatants')).toBeTruthy();
  click('Done with targets');
  fireEvent.click(screen.getByLabelText('Remove Crew · #2 from targets'));
  click('+ Add targets');
  expect(screen.getByLabelText('Crew · #2')).not.toBeChecked();
});

it('keeps search separate from Enter to start concentration without targets',async()=>{
  const user=userEvent.setup();
  render(<TestPanel/>);
  expect(screen.queryByLabelText('Crew')).toBeNull();
  await user.type(screen.getByLabelText('Effect name'),'Ward');
  click('Concentration');
  click('+ Add targets');
  await user.type(screen.getByLabelText('Search targets'),'cre{Enter}');
  expect(screen.getByLabelText('Crew')).toBeTruthy();
  click('Done with targets');
  await user.click(screen.getByLabelText('Effect name'));
  await user.keyboard('{Enter}');
  expect(screen.getByText('End Ward')).toBeTruthy();
});

it('keeps targets and summons distinct after filtering and closing the pickers',()=>{
  const {draft}=sideCombatRecord();
  const commit=vi.fn(()=>true);
  render(<EffectPanel draft={draft} source={draft.entities[0].id} close={()=>{}} commit={commit}/>);
  fill('Effect name','Ward');
  click('+ Add targets');
  fireEvent.click(screen.getByLabelText('Crew'));
  fill('Search targets','watch');
  click('Done with targets');
  click('Notes, owner & summons');
  click('+ Add summons');
  fireEvent.click(screen.getByLabelText('Watcher'));
  fill('Search summons','crew');
  click('Done with summons');
  click('Notes, owner & summons');
  click('Start effect');
  expect(commit).toHaveBeenCalledWith(expect.objectContaining({
    effects:expect.objectContaining({active:[expect.objectContaining({
      target_ids:[draft.entities[0].id],summon_ids:[draft.entities[1].id],
    })]}),
  }));
});
