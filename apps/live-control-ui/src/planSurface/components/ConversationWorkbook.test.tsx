import {validQuestion} from "../../api/conversationLibraryApi"
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest'
import {ConversationWorkbook} from './ConversationWorkbook'
import {getWorkPlan,saveWorkPlan,continueWorkPlan} from '../../api/conversationWorkPlanApi'
vi.mock('../../api/conversationWorkPlanApi',async original=>({...await original<typeof import('../../api/conversationWorkPlanApi')>(),getWorkPlan:vi.fn(),saveWorkPlan:vi.fn(),continueWorkPlan:vi.fn()}))
const binding={worldId:'world',conversationId:'conversation',turnId:'turn'}
const source='Before writing:\n\n1. Read Edge’s table.\n2. Choose an existing shop owner.\n'
function mount(onAdd=vi.fn(),extra={}) {render(<ConversationWorkbook {...binding} source={source} onAdd={onAdd} {...extra}/>);return onAdd}
beforeEach(()=>{vi.clearAllMocks();window.sessionStorage.clear()})
afterEach(()=>vi.restoreAllMocks())
describe('author conversation workbook',()=>{
 it('keeps answers without claiming success if the active question changed',()=>{
  const add=mount(vi.fn().mockReturnValue(false),{collaboration:{kind:'questions',questions:[{text:'Which shop?'}]}})
  const answer=screen.getByLabelText('Answer 1')
  fireEvent.change(answer,{target:{value:'The bakery'}})
  fireEvent.click(screen.getByRole('button',{name:'Add to message'}))
  expect(add).toHaveBeenCalledOnce()
  expect(screen.queryByText(/Added to your message/)).toBeNull()
  expect(answer).toHaveValue('The bakery')
 })
 it('edits/selects steps and adds only reviewed steps without sending',()=>{
  const add=mount();fireEvent.click(screen.getByRole('button',{name:'Review plan'}))
  fireEvent.change(screen.getByLabelText('Step 1'),{target:{value:'Read the latest saved Edge table.'}})
  fireEvent.click(screen.getByLabelText('Include step 2'))
  fireEvent.click(screen.getByRole('button',{name:'Add to message'}))
  expect(add).toHaveBeenCalledWith('My reviewed plan:\n\n1. Read the latest saved Edge table.')
  expect(screen.getByRole('status')).toHaveTextContent('Review it and Send')
 })
 it('presents editable questions and author answers, preserving notes across reload',()=>{
  mount();fireEvent.click(screen.getByRole('button',{name:'Answer questions'}))
  fireEvent.change(screen.getByLabelText('Question 1'),{target:{value:'Which table should Buddy read?'}})
  fireEvent.change(screen.getByLabelText('Answer 1'),{target:{value:'The naming chart in Edge.'}})
  cleanup();const add=mount();fireEvent.click(screen.getByRole('button',{name:'Answer questions'}))
  expect(screen.getByLabelText('Answer 1')).toHaveValue('The naming chart in Edge.')
  fireEvent.click(screen.getByRole('button',{name:'Add to message'}))
  expect(add).toHaveBeenCalledWith(expect.stringContaining('Question: Which table should Buddy read?\nMy answer: The naming chart in Edge.'))
 })
 it('does not reuse another turn’s notes or overwrite mismatched source notes',()=>{
  mount();fireEvent.click(screen.getByRole('button',{name:'Review plan'}))
  fireEvent.change(screen.getByLabelText('Step 1'),{target:{value:'Private reviewed instruction'}})
  const stored=window.sessionStorage.getItem(window.sessionStorage.key(0)!)
  cleanup();mount(vi.fn(),{source:'1. New response\n'})
  fireEvent.click(screen.getByRole('button',{name:'Review plan'}))
  expect(screen.getByRole('alert')).toHaveTextContent('left untouched')
  fireEvent.change(screen.getByLabelText('Step 1'),{target:{value:'New local edit'}})
  expect(window.sessionStorage.getItem(window.sessionStorage.key(0)!)).toBe(stored)
  cleanup();mount(vi.fn(),{turnId:'other-turn'});fireEvent.click(screen.getByRole('button',{name:'Review plan'}))
  expect(screen.getByLabelText('Step 1')).not.toHaveValue('Private reviewed instruction')
 })
 it('warns when storage fails and still preserves editable text for the composer',()=>{
  const add=mount();fireEvent.click(screen.getByRole('button',{name:'Review plan'}))
  vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('quota')})
  fireEvent.change(screen.getByLabelText('Step 1'),{target:{value:'Keep my long author text'}})
  expect(screen.getByRole('alert')).toHaveTextContent('could not be saved locally')
  fireEvent.click(screen.getByRole('button',{name:'Add to message'}))
  expect(add).toHaveBeenCalledWith(expect.stringContaining('Keep my long author text'))
 })
 it('does not infer a planning card from ordinary prose or execute anything',()=>{
  const add=mount(vi.fn(),{source:'There is no list in this answer.'})
  expect(screen.queryByRole('button',{name:'Review plan'})).not.toBeInTheDocument()
  expect(add).not.toHaveBeenCalled()
 })
})

it('automatically presents typed questions without Markdown guessing and retains edited answers',()=>{
 const collaboration={kind:'questions' as const,questions:[{text:'Keep this a possible encounter?'}]};
 const add=mount(vi.fn(),{source:'Let’s settle one choice.',collaboration});
 expect(screen.queryByRole('button',{name:'Review plan'})).not.toBeInTheDocument();
 fireEvent.change(screen.getByLabelText('Answer 1'),{target:{value:'Yes, an unplayed possibility.'}});
 cleanup();mount(add,{source:'Let’s settle one choice.',collaboration});
 expect(screen.getByLabelText('Answer 1')).toHaveValue('Yes, an unplayed possibility.');
 fireEvent.click(screen.getByRole('button',{name:'Add to message'}));
 expect(add).toHaveBeenCalledWith(expect.stringContaining('My answer: Yes, an unplayed possibility.'));
});

it('sends a typed option or custom answer only through its bound question',()=>{
 const collaboration={kind:'questions' as const,questions:[{
  text:'Which should I verify?',options:['The name','The location'],
 }]};
 const onReply=vi.fn();
 const add=mount(vi.fn(),{collaboration});
 expect(screen.getByRole('button',{name:'The name'})).toBeDisabled();
 cleanup();mount(add,{collaboration,onReply});
 expect(screen.queryByLabelText('Include question 1')).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'The location'}));
 expect(onReply).toHaveBeenCalledExactlyOnceWith({option_index:1});
 onReply.mockClear();
 fireEvent.change(screen.getByLabelText('Your answer'),{target:{value:'Check both against the recap.'}});
 fireEvent.click(screen.getByRole('button',{name:'Send answer'}));
 expect(onReply).toHaveBeenCalledExactlyOnceWith({answers:['Check both against the recap.']});
 expect(add).not.toHaveBeenCalled();
});
it('uses both typed plan rows and actions without parsing the acknowledgment',()=>{
 mount(vi.fn(),{source:'Sounds fun. Here is the plan.',collaboration:{kind:'plan',steps:[{text:'Read the existing table.',kind:'discuss'},{text:'Prepare page prose.',kind:'prepare_insertion'}]}});
 expect(screen.getByLabelText('Step 1')).toHaveValue('Read the existing table.');
 expect(screen.getByLabelText('Step 2')).toHaveValue('Prepare page prose.');
});
it('does not infer a workbook from an ordinary new typed answer containing a list',()=>{
 mount(vi.fn(),{collaboration:null});
 expect(screen.queryByRole('button',{name:'Review plan'})).not.toBeInTheDocument();
 expect(screen.queryByRole('region',{name:'Plan for review'})).not.toBeInTheDocument();
});

it('saves both typed actions and the author’s deferred choice without execution',async()=>{
 vi.mocked(getWorkPlan).mockResolvedValue(null);
 const pending=new Promise<never>(()=>{});vi.mocked(saveWorkPlan).mockReturnValue(pending);
 const onAdd=vi.fn(),onContinue=vi.fn();
 const source='Let’s build together.',objective='Review the names before drafting prose.';
 mount(onAdd,{source,collaboration:{kind:'plan',steps:[{text:'Read names.',kind:'discuss'},{text:'Prepare prose.',kind:'prepare_insertion'}]},durable:{disabled:false,onContinue}});
 await screen.findByLabelText('Action 2');
 expect(screen.getByLabelText('Action 2')).toHaveValue('prepare_insertion');
 fireEvent.change(screen.getByLabelText('Expected outcome'),{target:{value:objective}});
 fireEvent.click(screen.getByLabelText('Include step 2'));
 fireEvent.click(screen.getByRole('button',{name:'Save reviewed plan'}));
 expect(saveWorkPlan).toHaveBeenCalledTimes(1);
 expect(saveWorkPlan).toHaveBeenCalledWith({...binding,source},0,[expect.objectContaining({text:'Read names.',kind:'discuss',selected:true}),expect.objectContaining({text:'Prepare prose.',kind:'prepare_insertion',selected:false})],objective);
 expect(continueWorkPlan).not.toHaveBeenCalled();expect(onContinue).not.toHaveBeenCalled();expect(onAdd).not.toHaveBeenCalled();
});

it('keeps inspection separate from selecting, answering or cancelling the exact Graph question',()=>{
  const send=vi.fn()
  const choices=['Ferry','Flock'].map(detail=>({name:'Shepherd',detail,kind:'person',key:detail,view:{path:'/graph',parameter:'node',id:'ent:'+detail}}))
  const question={question_turn:'pending',choices,surfaces:['plan','build','index'],mode:'choose',
    prompt:'Which Shepherd do you mean?',preview:'Watch → reports to → …',consequence:'Choose a match to save this connection.'}
  mount(vi.fn(),{askUser:{question,world:'my world',send}})
  expect(screen.getByRole('group',{name:'Which Shepherd do you mean?'})).toHaveTextContent('Watch → reports to → …')
  const field=screen.getByLabelText('Your answer')
  fireEvent.change(field,{target:{value:'  A third person  '}})
  const view=screen.getByRole('link',{name:/View Shepherd .* Ferry/})
  expect(view).toHaveAttribute('href','/graph?world=my+world&node=ent%3AFerry')
  expect(view).toHaveAttribute('target','_blank')
  expect(send).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole('button',{name:/Flock/}))
  expect(send).toHaveBeenLastCalledWith('Shepherd · person · Flock',{action:'select',key:'Flock',question_turn:'pending'})
  fireEvent.click(screen.getByRole('button',{name:'Send answer'}))
  expect(send).toHaveBeenLastCalledWith('A third person',{action:'text',question_turn:'pending'})
  fireEvent.click(screen.getByRole('button',{name:'Cancel request'}))
  expect(send).toHaveBeenLastCalledWith('Cancel request',{action:'cancel',question_turn:'pending'})
})

it('asks for a new hint after rejecting all choices or finding no verified matches',()=>{
  const send=vi.fn()
  const question={question_turn:'new',choices:[],surfaces:['plan','build','index'],mode:'search',
    prompt:'Who leads the Watch?',preview:'… → leads → Watch',consequence:'',no_match:true}
  mount(vi.fn(),{askUser:{question,world:'world',send}})
  expect(screen.getByText(/couldn’t verify a new match/)).toBeInTheDocument()
  expect(screen.queryByText('None of these')).toBeNull()
  const search=screen.getByRole('button',{name:'Search again'})
  expect(search).toBeDisabled()
  fireEvent.change(screen.getByLabelText('Search hint'),{target:{value:'Westbridge'}})
  expect(send).not.toHaveBeenCalled()
  fireEvent.click(search)
  expect(send).toHaveBeenCalledWith('Westbridge',{action:'search',question_turn:'new'})
})

it('labels an edit destination as a write and sends its title as a bound answer',()=>{
  const send=vi.fn()
  const question={question_turn:'new',choices:[],surfaces:['plan','build','workspace'],mode:'edit_title',
    prompt:'Which saved document should I edit?',preview:'Enter the exact page title to apply your requested edit.',consequence:''}
  mount(vi.fn(),{askUser:{question,world:'world',send}})
  const apply=screen.getByRole('button',{name:'Apply edit'})
  expect(apply).toBeDisabled()
  expect(screen.queryByText('Search again')).toBeNull()
  fireEvent.change(screen.getByLabelText('Document title'),{target:{value:' Lantern Check '}})
  expect(send).not.toHaveBeenCalled()
  fireEvent.click(apply)
  expect(send).toHaveBeenCalledWith('Lantern Check',{action:'text',question_turn:'new'})
})

it('accepts a preview title without offering to apply an edit',()=>{
  const send=vi.fn()
  const question={question_turn:'new',choices:[],surfaces:['build','workspace'],mode:'preview_title',
    prompt:'Which page?',preview:'Enter the title to see a preview.',consequence:''}
  expect(validQuestion(question,'new')).toBe(true)
  expect(validQuestion({...question,consequence:'Save now'},'new')).toBe(false)
  mount(vi.fn(),{askUser:{question,world:'world',send}})
  const preview=screen.getByRole('button',{name:'Show preview'})
  expect(preview).toBeDisabled()
  expect(screen.queryByRole('button',{name:'Apply edit'})).toBeNull()
  fireEvent.change(screen.getByLabelText('Document title'),{target:{value:' Riverglass '}})
  fireEvent.click(preview)
  expect(send).toHaveBeenCalledWith('Riverglass',{action:'text',question_turn:'new'})
})

it('keeps the destination visible and accepts a location without asking for a title',()=>{
  const send=vi.fn()
  const question={question_turn:'new',choices:[],surfaces:['workspace'],mode:'edit_location',
    prompt:'Which Encounters section?',preview:'Session Prep',consequence:''}
  expect(validQuestion(question,'new')).toBe(true)
  expect(validQuestion({...question,consequence:'Save now'},'new')).toBe(false)
  mount(vi.fn(),{askUser:{question,world:'world',send}})
  expect(screen.getByText('Session Prep')).toBeVisible()
  expect(screen.queryByLabelText('Document title')).toBeNull()
  fireEvent.change(screen.getByLabelText('Edit location'),{target:{value:' Under Major beats '}})
  fireEvent.click(screen.getByRole('button',{name:'Apply edit'}))
  expect(send).toHaveBeenCalledWith('Under Major beats',{action:'text',question_turn:'new'})
})
