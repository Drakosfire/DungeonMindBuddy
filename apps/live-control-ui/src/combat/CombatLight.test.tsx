import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen} from '@testing-library/react';
import {useCombatLight} from './CombatLight';
import {readLight} from './combatApi';
import type {CombatEncounterRecord} from './combatTypes';

vi.mock('./combatApi',()=>({readLight:vi.fn()}));
const read=vi.mocked(readLight);
const draft={active_turn_entity_id:'o',entities:[{id:'a',name:'Carrier'},{id:'o',name:'Scout'}]};
const saved={encounter_id:'e',world_id:'w',revision:7,campaign_id:null,session:null,draft} as CombatEncounterRecord;
const ambient={status:'illumination',campaigns:['c'],campaign:null,session:null,basis:'b',lights:[]};
const source={id:'one',actor:'a',feet:5,band:'dim',session:3,magical:false,name:'Mushrooms'};
const view={...ambient,campaign:'c',session:4,lights:[source,
  {...source,id:'two',name:'Hooded Lantern',feet:30,band:'bright',additional_dim:30}]};
const result={ambient:'Dim Light',perceived:'Dim Light',perception:{obscurement:'Lightly Obscured',
  penalty:'Disadvantage',check:'Wisdom (Perception)',relies_on:'sight'}};
function Tracker({record=saved}:{record?:CombatEncounterRecord}){
  const controls=useCombatLight(record,false);
  return <>{controls.rail}{controls.row('a')}{controls.modal}</>;
}
function change(field:HTMLElement,value:string){fireEvent.change(field,{target:{value}});}
beforeEach(()=>{
  HTMLDialogElement.prototype.showModal=vi.fn(function(this:HTMLDialogElement){this.open=true;});
  read.mockReset();
});
afterEach(cleanup);

it('loads reviewed lights at a session and sends separate point distances and transient cover',async()=>{
  read.mockResolvedValueOnce(view as never)
    .mockResolvedValueOnce({...view,result} as never).mockResolvedValueOnce(view as never);
  const page=render(<Tracker record={{...saved,campaign_id:'c',session:4,placement:{campaign:'c',session:4} as CombatEncounterRecord['placement']}}/>);
  fireEvent.click(screen.getByText('Sight'));
  expect(await screen.findByText('c · Session 4')).toBeVisible();
  expect(screen.queryByLabelText('Session')).toBeNull();
  fireEvent.click(await screen.findByRole("checkbox",{name:/Hooded Lantern/}));
  expect(screen.getByText('Covered')).toBeVisible();
  const [observer,light]=screen.getAllByLabelText('To point (ft)');
  change(observer,'15'); change(light,'5');
  fireEvent.click(screen.getByText('Check sight'));
  expect(await screen.findByText(/Disadvantage on Wisdom/)).toBeVisible();
  expect(read).toHaveBeenLastCalledWith('w','e',7,{campaign:'c',session:4,
    sample:{ambient:'Darkness',observer:'o',distance:15,basis:'b',magical_darkness:false,distances:{one:5,two:null}}});
  change(light,'6');
  expect(screen.queryByText(/Disadvantage/)).toBeNull();
  fireEvent.click(screen.getByLabelText('Close sight'));
  fireEvent.click(screen.getByLabelText(/Check sight · Mushrooms/));
  expect(await screen.findByRole("checkbox",{name:/Hooded Lantern/})).not.toBeChecked();
  expect(screen.getByLabelText('Observer')).toHaveValue('a');
  page.rerender(<Tracker record={{...saved,world_id:'another'}}/>);
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(screen.queryByLabelText(/Check sight · Mushrooms/)).toBeNull();
});

it('allows ordinary sight and clears a stale response on revision change',async()=>{
  read.mockResolvedValueOnce({...ambient,campaigns:[]} as never).mockRejectedValueOnce(Error('Sources changed'));
  const page=render(<Tracker/>);
  fireEvent.click(screen.getByText('Sight'));
  change(await screen.findByLabelText('To point (ft)'),'0');
  fireEvent.click(screen.getByText('Check sight'));
  expect(await screen.findByRole('alert')).toHaveTextContent('Sources changed');
  expect(screen.queryByText('Check sight')).toBeNull();
  page.rerender(<Tracker record={{...saved,revision:8}}/>);
  expect(screen.queryByRole('dialog')).toBeNull();
});

it('checks ordinary sight without inventing a missing campaign session',async()=>{
  const unbound={...ambient,campaigns:[]};
  read.mockResolvedValueOnce(unbound as never).mockResolvedValueOnce({...unbound,result} as never);
  render(<Tracker record={{...saved,campaign_id:'c'}}/>);
  fireEvent.click(screen.getByText('Sight'));
  change(await screen.findByLabelText('To point (ft)'),'3');
  fireEvent.click(screen.getByText('Check sight'));
  expect(await screen.findByText(/Disadvantage on Wisdom/)).toBeVisible();
  expect(read.mock.calls[1][3]).toMatchObject({campaign:null,session:null});
});

it('keeps unplaced observations ambient even when a campaign is available',async()=>{
  read.mockResolvedValueOnce(ambient as never).mockResolvedValueOnce(ambient as never);
  render(<Tracker/>);
  fireEvent.click(screen.getByText('Sight'));
  await screen.findByLabelText('To point (ft)');
  expect(screen.queryByLabelText('Campaign')).toBeNull();
  expect(screen.queryByLabelText('Session')).toBeNull();
  fireEvent.click(screen.getByText('Refresh'));
  expect(read.mock.calls[1][3]).toMatchObject({campaign:null,session:null});
  await screen.findByLabelText('To point (ft)');
});
