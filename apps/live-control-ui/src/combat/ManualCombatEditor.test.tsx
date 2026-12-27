import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {act,cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react';
import {ManualCombatEditor} from './ManualCombatEditor';
import {ManualCombatProfileForm} from './ManualCombatProfileForm';
import {manualCombatRecord,sideCombatRecord} from './ManualCombat.testSupport';
import {testCombatLocks} from './combatRecovery.testSupport';
import * as api from './combatApi';
import {combatRecoveryKey} from './combatRecovery';
import type {ManualCombatRecord} from './ManualCombatTypes';
import {newManualActor} from './ManualCombatState';
import exactSource from '../../../../tests/fixtures/statblocks/v1/exact-revision-response.json';
import type {AcceptedCombatMechanicsSnapshot} from './combatTypes';

beforeEach(()=>{localStorage.clear();Object.defineProperty(navigator,'locks',{configurable:true,value:testCombatLocks()});});
afterEach(()=>{cleanup();vi.restoreAllMocks();});
async function open(record=manualCombatRecord()) {
  const saved=vi.fn();render(<ManualCombatEditor record={record} onSaved={saved} onBlocked={()=>{}}/>);
  await waitFor(()=>expect((screen.getByLabelText('Stress current for Crew') as HTMLInputElement).disabled).toBe(false));
  return {record,saved};
}

it('creates a side profile explicitly without carrying an ordered round counter',async()=>{
  const create=vi.fn().mockResolvedValue(undefined);
  render(<ManualCombatProfileForm disabled={false} onCreate={create}/>);
  fireEvent.click(screen.getByText('Create for another system'));
  fireEvent.click(screen.getByLabelText('Count rounds'));
  fireEvent.change(screen.getByLabelText('Turn structure'),{target:{value:'side'}});
  expect(screen.queryByLabelText('Count rounds')).toBeNull();
  fireEvent.click(screen.getByRole('button',{name:'Create manual encounter'}));
  await waitFor(()=>expect(create).toHaveBeenCalledTimes(1));
  expect(create.mock.calls[0][1].pacing).toEqual({mode:'side',rounds:false});
  expect(create.mock.calls[0][1].stats.map((field:{label:string})=>field.label)).toEqual(['Position','Resolve']);
});

it('runs side turns through the shared editor, including empty sides and retained finished markers',async()=>{
  const record=sideCombatRecord();await open(record);
  expect(screen.queryByRole('button',{name:'Next turn'})).toBeNull();
  fireEvent.click(screen.getByRole('button',{name:'Start side turns'}));
  fireEvent.click(screen.getByRole('button',{name:'Act now with Crew'}));
  fireEvent.click(screen.getByRole('button',{name:'Finish turn for Crew'}));
  expect(screen.getByText('Took a turn')).toBeTruthy();
  const row=screen.getByRole('row',{name:'Crew'});
  fireEvent.click(within(row).getByRole('button',{name:'Take out of action'}));
  fireEvent.click(within(row).getByRole('button',{name:'Return to action'}));
  expect(screen.getByRole('button',{name:'Act again with Crew'})).toBeTruthy();
  fireEvent.click(screen.getByRole('button',{name:'Pass side'}));
  expect(screen.getByText('No participants in action on this side. You can pass explicitly.')).toBeTruthy();
  fireEvent.click(screen.getByRole('button',{name:'Pass side'}));
  fireEvent.change(screen.getByLabelText('Acting participant'),{target:{value:record.draft.entities[1].id}});
  expect(screen.getByRole('button',{name:'Finish turn for Watcher'})).toBeTruthy();
  const raw=JSON.parse(localStorage.getItem(combatRecoveryKey(record.world_id,record.encounter_id))!);
  expect(raw.draft.turn).toEqual({kind:'side',active_side_id:'watch',active_actor_id:record.draft.entities[1].id,acted_actor_ids:[]});
});

it('moves a finished actor to a different side without retaining invalid phase references',async()=>{
  const record=sideCombatRecord();await open(record);
  fireEvent.click(screen.getByRole('button',{name:'Start side turns'}));
  fireEvent.click(screen.getByRole('button',{name:'Act now with Crew'}));
  fireEvent.click(screen.getByRole('button',{name:'Finish turn for Crew'}));
  fireEvent.change(screen.getByLabelText('Side for Crew'),{target:{value:'watch'}});
  expect(screen.queryByText('Took a turn')).toBeNull();
  const raw=JSON.parse(localStorage.getItem(combatRecoveryKey(record.world_id,record.encounter_id))!);
  expect(raw.draft.turn).toMatchObject({active_side_id:'crew',active_actor_id:null,acted_actor_ids:[]});
  expect(raw.draft.entities[0].side_id).toBe('watch');
});

it('leaves the saved roster untouched while typing a name and checks it on Add',async()=>{
  const record=manualCombatRecord();
  const notes=vi.fn(()=>'');
  Object.defineProperty(record.draft.entities[0],'notes',{enumerable:true,get:notes});
  await open(record);
  notes.mockClear();
  fireEvent.change(screen.getByLabelText('Participant name'),{target:{value:'Guard'}});
  expect(notes).not.toHaveBeenCalled();
  expect(screen.getByRole('button',{name:'Save'})).toBeDisabled();
  fireEvent.click(screen.getByRole('button',{name:'Add participant',exact:true}));
  expect(notes).toHaveBeenCalled();
  const save=screen.getByRole('button',{name:'Save'});
  expect(save).toBeEnabled();
  vi.spyOn(api,'saveManualCombatEncounter').mockImplementation(async(_world,_id,_revision,draft)=>
    ({...record,revision:2,draft:structuredClone(draft)}));
  fireEvent.click(save);
  await screen.findByText('Saved');
  expect(save).toBeDisabled();
  expect(screen.getByRole('button',{name:'Revert'})).toBeDisabled();
});

it('keeps an explicit side choice while adding several participants',async()=>{
  const record=sideCombatRecord();await open(record);
  fireEvent.change(screen.getByLabelText('Side for new participants'),{target:{value:'watch'}});
  for(const name of ['Guard one','Guard two']) {
    fireEvent.change(screen.getByLabelText('Participant name'),{target:{value:name}});
    fireEvent.click(screen.getByRole('button',{name:'Add participant',exact:true}));
  }
  const raw=JSON.parse(localStorage.getItem(combatRecoveryKey(record.world_id,record.encounter_id))!);
  expect(raw.draft.entities.slice(-2).map((actor:{side_id:string})=>actor.side_id)).toEqual(['watch','watch']);
});
it('keeps participation independent of zero and changing resource bounds',async()=>{
  const {record}=await open();
  fireEvent.change(screen.getByLabelText('Stress current for Crew'),{target:{value:'0'}});
  expect(screen.getByRole('button',{name:'Take out of action'})).toBeTruthy();
  fireEvent.click(screen.getByRole('button',{name:'Take out of action'}));
  fireEvent.change(screen.getByLabelText('Stress maximum for Crew'),{target:{value:'1'}});
  fireEvent.click(screen.getByRole('button',{name:'Return to action'}));
  expect((screen.getByLabelText('Stress current for Crew') as HTMLInputElement).value).toBe('0');
  const retained=JSON.parse(localStorage.getItem(combatRecoveryKey(record.world_id,record.encounter_id))!);
  expect(retained.draft.entities[0]).toMatchObject({participation:'in_action',values:{resources:{stress:{current:0,maximum:1}}}});
});
it('retains later notes and resource edits when a delayed Save acknowledges the submitted draft',async()=>{
  let resolve!:(record:ManualCombatRecord)=>void;
  const request=vi.spyOn(api,'saveManualCombatEncounter').mockImplementation(()=>new Promise(finish=>{resolve=finish;}));
  const {record,saved}=await open();
  fireEvent.change(screen.getByLabelText('Position for Crew'),{target:{value:'Covered'}});
  fireEvent.click(screen.getByRole('button',{name:'Save'}));
  await waitFor(()=>expect(request).toHaveBeenCalledTimes(1));
  const submitted=structuredClone(request.mock.calls[0][3]);
  fireEvent.change(screen.getByLabelText('Notes for Crew'),{target:{value:'Keep this after Save'}});
  fireEvent.change(screen.getByLabelText('Stress current for Crew'),{target:{value:'0'}});
  await act(async()=>resolve({...record,revision:2,draft:submitted}));
  expect(saved).toHaveBeenCalledTimes(1);
  expect((screen.getByLabelText('Notes for Crew') as HTMLTextAreaElement).value).toBe('Keep this after Save');
  const retained=JSON.parse(localStorage.getItem(combatRecoveryKey(record.world_id,record.encounter_id))!);
  expect(retained).toMatchObject({base:{revision:2},pending:null,draft:{entities:[{notes:'Keep this after Save',values:{resources:{stress:{current:0}}}}]}});
});
it('retries identical submitted bytes after an unknown Save instead of replacing its intent',async()=>{
  const request=vi.spyOn(api,'saveManualCombatEncounter').mockRejectedValue(new Error('Connection lost'));
  await open();fireEvent.change(screen.getByLabelText('Position for Crew'),{target:{value:'Covered'}});
  fireEvent.click(screen.getByRole('button',{name:'Save'}));
  await screen.findByRole('button',{name:'Retry Save'});
  const first=JSON.stringify(request.mock.calls[0]);
  fireEvent.click(screen.getByRole('button',{name:'Retry Save'}));
  await waitFor(()=>expect(request).toHaveBeenCalledTimes(2));
  expect(JSON.stringify(request.mock.calls[1])).toBe(first);
});

it('retains statuses without blur and permits comma entry, spaces and negative values',async()=>{
  const {record}=await open();
  const statuses=screen.getByLabelText('Statuses for Crew');fireEvent.focus(statuses);
  fireEvent.change(statuses,{target:{value:'Pinned, '}});
  expect((statuses as HTMLInputElement).value).toBe('Pinned, ');
  fireEvent.change(statuses,{target:{value:'Pinned, Exposed'}});
  const resource=screen.getByLabelText('Stress current for Crew');fireEvent.focus(resource);
  fireEvent.change(resource,{target:{value:'-'}});fireEvent.change(resource,{target:{value:'-2'}});
  const title=screen.getByLabelText('Encounter title');fireEvent.focus(title);
  fireEvent.change(title,{target:{value:'Crossing '}});expect((title as HTMLInputElement).value).toBe('Crossing ');
  fireEvent.change(title,{target:{value:'Crossing at dusk'}});
  cleanup();
  const raw=JSON.parse(localStorage.getItem(combatRecoveryKey(record.world_id,record.encounter_id))!);
  expect(raw.draft).toMatchObject({title:'Crossing at dusk',entities:[{statuses:['Pinned','Exposed'],values:{resources:{stress:{current:-2}}}}]});
});

it('shows an unknown Save even if later edits return the local draft to its base',async()=>{
  let reject!:(error:Error)=>void;
  vi.spyOn(api,'saveManualCombatEncounter').mockImplementation(()=>new Promise((_resolve,fail)=>{reject=fail;}));
  await open();const position=screen.getByLabelText('Position for Crew');
  fireEvent.change(position,{target:{value:'Covered'}});fireEvent.click(screen.getByRole('button',{name:'Save'}));
  await screen.findByRole('button',{name:'Saving…'});
  fireEvent.click(screen.getByRole('button',{name:'Unset Position for Crew'}));
  await act(async()=>reject(new Error('Connection lost')));
  expect(screen.getByRole('status').textContent).toContain('Save outcome unconfirmed');
});

it('restores accepted statuses after an invalid edit instead of presenting unsaved text as retained',async()=>{
  await open();const statuses=screen.getByLabelText('Statuses for Crew');
  fireEvent.focus(statuses);fireEvent.change(statuses,{target:{value:'Pinned'}});
  fireEvent.change(statuses,{target:{value:'x'.repeat(81)}});fireEvent.blur(statuses);
  expect((statuses as HTMLInputElement).value).toBe('Pinned');
  expect(screen.getByRole('alert').textContent).toContain('valid values');
});

it('does not turn an unset text stat into an empty string merely by focusing it',async()=>{
  const {record}=await open();const position=screen.getByLabelText('Position for Crew');
  fireEvent.focus(position);fireEvent.blur(position);
  expect(localStorage.getItem(combatRecoveryKey(record.world_id,record.encounter_id))).toBeNull();
  expect(screen.getByRole('button',{name:'Save'}).hasAttribute('disabled')).toBe(true);
});

it('removes the current round anchor without a round jump or dangling group member',async()=>{
  const record=manualCombatRecord(),first=record.draft.entities[0];
  record.ruleset.pacing.rounds=true;
  const second=newManualActor(record.ruleset,'Courier');record.draft.entities.push(second);
  record.draft.turn={kind:'ordered_rounds',active_actor_id:first.id,round_start_actor_id:first.id,round:4};
  record.draft.groups=[{id:'crew-group',label:'Crew group',member_ids:[first.id,second.id],collapsed:false}];
  await open(record);
  const crew=within(screen.getByRole('row',{name:'Crew',exact:true}));
  fireEvent.click(crew.getByRole('button',{name:'Remove Crew from encounter draft'}));
  expect(screen.queryByRole('row',{name:'Crew',exact:true})).toBeNull();
  expect(screen.getByText('Round 4')).toBeTruthy();
  const raw=JSON.parse(localStorage.getItem(combatRecoveryKey(record.world_id,record.encounter_id))!);
  expect(raw.draft.turn).toMatchObject({active_actor_id:second.id,round_start_actor_id:second.id,round:4});
  expect(raw.draft.groups[0].member_ids).toEqual([second.id]);
});

it('keeps the participant name when local retention refuses an addition',async()=>{
  await open();
  vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('Storage quota reached');});
  fireEvent.change(screen.getByLabelText('Participant name'),{target:{value:'Bridge wardens'}});
  fireEvent.click(screen.getByRole('button',{name:'Add participant'}));
  expect((screen.getByLabelText('Participant name') as HTMLInputElement).value).toBe('Bridge wardens');
  expect(screen.queryByRole('row',{name:'Bridge wardens'})).toBeNull();
  expect(screen.getByRole('alert').textContent).toContain('Storage quota reached');
});

it('keeps source projection and edited fields on the same participant through reorder and group collapse',async()=>{
  const record=manualCombatRecord(),crew=record.draft.entities[0],courier=newManualActor(record.ruleset,'Courier');
  record.draft.entities.push(courier);record.draft.turn.active_actor_id=crew.id;
  record.draft.groups=[{id:'crew-group',label:'Bridge team',member_ids:[crew.id,courier.id],collapsed:false}];
  crew.mechanics_snapshot={origin:'world_accepted_mechanics_v1',managed_world_id:record.world_id,draft_id:'22222222-2222-4222-8222-222222222222',draft_version:3,
    acceptance_operation_id:'synthetic-accept',acceptance_request_digest:'sha256:'+'a'.repeat(64),accepted_from_draft_version:1,accepted_from_candidate_id:null,
    locator:{provider:'dungeonmind',statblock_id:exactSource.statblock_id,revision_id:exactSource.revision_id,contract:exactSource.contract,contract_version:exactSource.contract_version,definition_digest:exactSource.definition_digest},
    resource:exactSource,snapshot_digest:'sha256:'+'b'.repeat(64)} as AcceptedCombatMechanicsSnapshot;
  await open(record);
  fireEvent.click(screen.getByRole('button',{name:'Project source for Crew'}));
  const projection=screen.getByRole('complementary',{name:'Exact source for Crew'});
  expect(projection).toHaveFocus();
  fireEvent.change(screen.getByLabelText('Position for Crew'),{target:{value:'Covered'}});
  fireEvent.click(screen.getByRole('button',{name:'Move Crew later'}));
  fireEvent.click(screen.getByRole('button',{name:'Bridge team · 2 participants'}));
  expect(screen.getByRole('row',{name:'Crew',exact:true})).toBeVisible();
  expect(screen.queryByRole('row',{name:'Courier',exact:true})).toBeNull();
  expect(screen.getByRole('complementary',{name:'Exact source for Crew'})).toBe(projection);
  expect((screen.getByLabelText('Position for Crew') as HTMLInputElement).value).toBe('Covered');
  fireEvent.click(screen.getByRole('button',{name:'Close source'}));
  expect(screen.getByRole('button',{name:'Project source for Crew'})).toHaveFocus();
  const retained=JSON.parse(localStorage.getItem(combatRecoveryKey(record.world_id,record.encounter_id))!);
  expect(retained.draft.entities.map((actor:{id:string})=>actor.id)).toEqual([courier.id,crew.id]);
  expect(retained.draft.turn.active_actor_id).toBe(crew.id);
  expect(retained.draft.entities[1].mechanics_snapshot).toEqual(crew.mechanics_snapshot);
});

it('autosaves manual combat changes and clears acknowledged recovery',async()=>{
  const {record,saved}=await open();
  vi.spyOn(api,'saveManualCombatEncounter').mockImplementation(async(_world,_id,revision,draft)=>
    ({...record,revision:revision+1,draft}));
  fireEvent.change(screen.getByLabelText('Stress current for Crew'),{target:{value:'0'}});
  await waitFor(()=>expect(saved).toHaveBeenCalledTimes(1),{timeout:2500});
  expect(screen.getByRole('status')).toHaveClass('sr-only');
  expect(screen.queryByText(/Encounter saved/)).toBeNull();
  expect(screen.getByRole('button',{name:'Save'})).toBeDisabled();
});

it('resolves a turn prompt and undoes the resource and pending decision together',async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true;};
  HTMLDialogElement.prototype.close=function(){this.open=false;};
  await open();
  const click=(label:string)=>fireEvent.click(screen.getByRole('button',{name:label}));
  click('Effects for Crew');
  fireEvent.change(screen.getByLabelText('Effect name'),{target:{value:'Drain'}});
  click('+ Add targets');
  fireEvent.click(within(screen.getByRole('dialog')).getByLabelText('Crew'));
  click('+ Recurring step');
  fireEvent.change(screen.getByLabelText('Amount or dice'),{target:{value:'1'}});
  click('Start effect');
  expect(screen.queryByRole('alert')?.textContent).toBeUndefined();expect(screen.getByText('End Drain')).toBeTruthy();
  click('Close effects');
  click('Start turns');
  click('Next turn');
  expect(screen.getByRole('dialog',{name:'Resolve before advancing'})).toBeVisible();
  click('Close effects');
  click('1 due');
  fireEvent.change(screen.getByLabelText('Resource'),{target:{value:'stress'}});
  click('Apply');
  click('Close effects');
  const current=()=>screen.getByLabelText<HTMLInputElement>('Stress current for Crew').value;
  expect(current()).toBe('1');
  click('Undo effect');
  expect(current()).toBe('2');
  click('1 due');
  click('Skip');
  expect(screen.getByRole('button',{name:'Next turn'})).toBeEnabled();
  expect(current()).toBe('2');
});

it('toggles concentration directly for one participant and restores it with undo',async()=>{
  await open(sideCombatRecord());
  const toggle=screen.getByRole('button',{name:'Concentration for Crew'});
  expect(toggle.previousElementSibling).toHaveAccessibleName('Take out of action');
  expect(toggle.querySelector('.combat-brain')).toBeTruthy();
  expect(toggle.textContent).toBe('');
  fireEvent.click(toggle);
  expect(toggle).toHaveAttribute('aria-pressed','true');
  expect(screen.getByLabelText('Concentration for Watcher')).toHaveAttribute('aria-pressed','false');
  expect(screen.queryByRole('dialog')).toBeNull();
  fireEvent.click(toggle);
  expect(toggle).toHaveAttribute('aria-pressed','false');
  fireEvent.click(screen.getByText('Undo effect'));
  expect(toggle).toHaveAttribute('aria-pressed','true');
});

it.each([false,true])('keeps final decisions when concentration expires (inherited %s)',async inherited=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true;};
  HTMLDialogElement.prototype.close=function(){this.open=false;};
  const record=manualCombatRecord();
  const id=record.draft.entities[0].id;
  const parent={id:'parent',name:'Timer',source_id:id,owner_id:null,concentration:false,
    notes:'',rounds_left:1,target_ids:[id],summon_ids:[],instructions:[]};
  record.draft.effects={pending:[],review_summons:[],recent:[],cursor:0,processed:0,
    active:[...(inherited?[parent]:[]),{...parent,id:'ward',name:'Ward',concentration:true,
      owner_id:inherited?'parent':null,rounds_left:inherited?null:1,
      instructions:[{action:'reminder',timing:'round',whose:'round',instruction:'Last tick',
        amount:'',dc:null,ends_on_success:false}]}]};
  await open(record);
  fireEvent.click(screen.getByText('Close round'));
  expect(screen.queryByLabelText('Concentration for Crew')).toBeNull();
  fireEvent.click(screen.getByLabelText('Final concentration decisions for Crew'));
  expect(screen.getByDisplayValue('Last tick')).toBeTruthy();
  fireEvent.click(screen.getByText('Done'));
  fireEvent.click(screen.getByLabelText('Close effects'));
  expect(screen.getByLabelText('Concentration for Crew')).toHaveAttribute('aria-pressed','false');
});

it('holds Pass side between actors until a pending check is adjudicated',async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true;};
  HTMLDialogElement.prototype.close=function(){this.open=false;};
  const record=sideCombatRecord();
  const id=record.draft.entities[0].id;
  record.draft.turn={kind:'side',active_actor_id:null,active_side_id:'crew',acted_actor_ids:[id]};
  record.draft.effects={active:[{id:'focus',name:'Ward',source_id:id,owner_id:null,concentration:true,
    notes:'',rounds_left:null,target_ids:[],summon_ids:[],instructions:[]}],recent:[],review_summons:[],cursor:0,processed:0,
    pending:[{id:'hit',actor_id:id,effect_id:'focus',instruction_index:null,damage:4,dc:10,amount:'',instruction:'Concentration'}]};
  await open(record);
  fireEvent.click(screen.getByText('Pass side'));
  expect(screen.getByText('Took a turn')).toBeTruthy();
  fireEvent.click(screen.getByText('Success'));
  fireEvent.click(screen.getByText('Pass side'));
  expect(screen.getByLabelText('Active side')).toHaveValue('river');
});

import {combatNoteKey,observeDocumentReceipt} from '../agentInteraction/documentReceipt';

it('refreshes saved notes and Undo, ignoring a read overtaken by typing',async()=>{
  const {record,saved}=await open();
  const notes=screen.getByLabelText('Notes for Crew') as HTMLTextAreaElement;
  const notify=(turn:string,undone=false)=>act(()=>observeDocumentReceipt({
    world:record.world_id,documentId:combatNoteKey(record.encounter_id),turn,undone
  }));
  const next=structuredClone(record);
  next.revision++;
  next.draft.entities[0].notes='Saved';
  const get=vi.spyOn(api,'getAnyWorldCombatEncounter').mockResolvedValueOnce(next)
    .mockResolvedValueOnce({...record,revision:3});
  notify('one');
  await waitFor(()=>expect(notes.value).toBe('Saved'));
  notify('one',true);
  await waitFor(()=>expect(saved).toHaveBeenCalledTimes(2));
  expect(notes.value).toBe(record.draft.entities[0].notes);
  let resolve!:(r:ManualCombatRecord)=>void;
  get.mockReturnValueOnce(new Promise(r=>{resolve=r;}));
  notify('two');
  fireEvent.change(notes,{target:{value:'Typing'}});
  await act(async()=>resolve({...next,revision:4}));
  expect(notes.value).toBe('Typing');
  expect(saved).toHaveBeenCalledTimes(2);
});
