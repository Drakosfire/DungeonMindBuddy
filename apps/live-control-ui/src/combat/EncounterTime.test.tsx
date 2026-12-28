import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {afterEach,expect,it,vi} from 'vitest';
import {EncounterTime} from './EncounterTime';
import {placementOptions} from './combatApi';

vi.mock('./combatApi',()=>({placementOptions:vi.fn()}));
afterEach(()=>{cleanup();vi.restoreAllMocks();});
const source={native_world_id:'native',binding_version:1,graph_revision:'rev:12'};
const timeline={...source,timelines:{first:'t1',second:'t2'},events:[
  {id:'reveal',campaign:'second',session:31,label:'Revelation',witness:'statement'}],
  locations:[{id:'place',campaign:'',label:'Old Bath House'}]};
async function open(){
  Object.defineProperties(HTMLDialogElement.prototype,{
    showModal:{configurable:true,value(){this.open=true;}},
    close:{configurable:true,value(){this.open=false;}},
  });
  vi.mocked(placementOptions).mockResolvedValue(timeline);
  const save=vi.fn();
  render(<EncounterTime world="world" onChange={save}/>);
  expect(placementOptions).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button',{name:'Place in time'}));
  fireEvent.change(await screen.findByLabelText('Campaign'),{target:{value:'second'}});
  return save;
}
it('places the new fight during Session 32 without inventing a turn or reusing the visit',async()=>{
  const save=await open();
  fireEvent.change(screen.getByLabelText('Session'),{target:{value:'32'}});
  fireEvent.change(screen.getByLabelText('Location'),{target:{value:'place'}});
  fireEvent.click(screen.getByText(/Earlier inventory/));
  fireEvent.change(screen.getByLabelText('Continue from'),{target:{value:'first'}});
  expect(screen.getByText('Set time')).toBeDisabled();
  fireEvent.change(screen.getByLabelText('Through session'),{target:{value:'17'}});
  fireEvent.click(screen.getByText('Set time'));
  await waitFor(()=>expect(save).toHaveBeenCalledWith({...source,campaign:'second',session:32,
    relation:'session',event:null,location:'place',prior:{campaign:'first',through:17}}));
});
it('does not reuse an occurrence across sessions',async()=>{
  await open();
  fireEvent.change(screen.getByLabelText('Session'),{target:{value:'31'}});
  fireEvent.change(screen.getByLabelText('When'),{target:{value:'after'}});
  fireEvent.change(screen.getByLabelText('Event'),{target:{value:'reveal'}});
  expect(screen.getByText('Set time')).toBeEnabled();
  fireEvent.change(screen.getByLabelText('Session'),{target:{value:'32'}});
  expect(screen.queryByText('Revelation')).toBeNull();
  expect(screen.getByText('Set time')).toBeDisabled();
});

it('does not move a stale placement onto the last remaining timeline',async()=>{
  vi.mocked(placementOptions).mockResolvedValue({...timeline,timelines:{second:'t2'}});
  render(<EncounterTime world="world" onChange={vi.fn()} value={{...source,campaign:'first',
    relation:'session',session:17,location:null,event:null,prior:null}}/>);
  fireEvent.click(screen.getByText('first · S17'));
  await screen.findByLabelText('Campaign');
  expect(screen.getByText('Set time')).toBeDisabled();
});
