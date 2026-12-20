import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {RulesLawyer, Ruling} from './RulesLawyer';
import {askBook,booksFor,readRuling,StaleBook} from './lawyerApi';
import * as auth from '../auth/HostedAuthGate';
import * as worlds from '../selectedWorld/SelectedWorldContext';
import RulesLookupTool from './RulesLookupTool';

vi.mock('./lawyerApi',async original=>({...await original<typeof import('./lawyerApi')>(),askBook:vi.fn(),booksFor:vi.fn()}));
const books=['A','B'].map((title,i)=>({title,book:title,edition:(i?'b':'a').repeat(64),examples:['Ask '+title]}));
const id='c'.repeat(64);
const answer={kind:'answer' as const,segments:[{text:'Answer one (R1, R11, R12) [R1]',sources:[id]}],passages:[{id,page:'III',section:'Rule',text:'Exact text'}]};
afterEach(()=>{cleanup();vi.restoreAllMocks();vi.clearAllMocks();sessionStorage.clear();localStorage.clear()});
function open(){
  vi.mocked(booksFor).mockResolvedValue(books);
  return render(<RulesLawyer world="demo" owner="reader"/>);
}
it('mounts for the authenticated shared reader, offers editable prompts and restores the scoped chat',async()=>{
  vi.spyOn(worlds,'useSelectedWorld').mockReturnValue({kind:'managed',worldId:'demo',name:'Demo',documentId:null});
  vi.spyOn(auth,'useHostedAuthStatus').mockReturnValue({status:'authenticated',subject:'reader',displayName:null});
  vi.mocked(booksFor).mockResolvedValue(books);
  vi.mocked(askBook).mockResolvedValue(answer);
  const view=render(<RulesLookupTool memory={{current:null}}/>);
  fireEvent.click(await screen.findByText('Ask A'));
  const input=screen.getByRole('textbox');
  expect(input).toHaveFocus();
  expect(askBook).not.toHaveBeenCalled();
  fireEvent.keyDown(input,{key:'Enter'});
  const cite=await screen.findByRole('button',{name:'Source 1 · page III'});
  fireEvent.click(cite);
  expect(screen.getByText('Exact text')).toBeVisible();
  fireEvent.keyDown(screen.getByRole('region',{name:'Cited passage'}),{key:'Escape'});
  expect(cite).toHaveFocus();
  expect(screen.queryByText('Exact text')).toBeNull();
  view.unmount();
  const next=open();
  expect(await screen.findByText('Answer one')).toBeVisible();
  fireEvent.change(screen.getByRole('textbox'),{target:{value:'And now?'}});
  fireEvent.click(screen.getByLabelText('Send'));
  await waitFor(()=>expect(askBook).toHaveBeenCalledTimes(2));
  expect(vi.mocked(askBook).mock.calls[1][3]).toEqual([{question:'Ask A',answer}]);
  next.unmount();
  render(<RulesLawyer world="another" owner="reader"/>);
  expect(await screen.findByText('Ask A')).toBeVisible();
  expect(screen.queryByText('Answer one')).toBeNull();
});
it('retires pending drafts when the book changes and keeps interrupted questions',async()=>{
  vi.mocked(askBook).mockImplementationOnce(async(_w,_b,_q,_t,_s,show)=>{
    show({kind:'draft',text:'Pending A'});
    return new Promise(()=>{});
  });
  open();
  fireEvent.click(await screen.findByText('Ask A'));
  fireEvent.click(screen.getByLabelText('Send'));
  expect(await screen.findByText('Pending A')).toBeVisible();
  fireEvent.change(screen.getByRole('combobox'),{target:{value:books[1].edition}});
  expect(vi.mocked(askBook).mock.calls[0][4].aborted).toBe(true);
  expect(screen.queryByText('Pending A')).toBeNull();
  expect(screen.getByText('Ask B')).toBeVisible();
  fireEvent.change(screen.getByRole('combobox'),{target:{value:books[0].edition}});
  expect(screen.getByRole('textbox')).toHaveValue('Ask A');
});
it('requires a bound final and rejects interrupted or changed editions',async()=>{
  const read=(event:unknown)=>readRuling(new Response(JSON.stringify(event)+'\n'),()=>{},()=>{});
  await expect(read(answer)).resolves.toEqual(answer);
  await expect(read({kind:'draft',text:'Partial'})).rejects.toThrow('Interrupted');
  await expect(read({...answer,passages:[]})).rejects.toThrow('Invalid');
  await expect(read({kind:'changed'})).rejects.toBeInstanceOf(StaleBook);
});
it('requires refresh on stale editions and carries the unsent question into the replacement only',async()=>{
  vi.mocked(askBook).mockRejectedValueOnce(new StaleBook());
  const initial=open();
  fireEvent.click(await screen.findByText('Ask A'));
  fireEvent.click(screen.getByLabelText('Send'));
  await screen.findByRole('alert');
  fireEvent.keyDown(screen.getByRole('textbox'),{key:'Enter'});
  expect(askBook).toHaveBeenCalledOnce();
  vi.mocked(booksFor).mockResolvedValue([books[1],{...books[0],edition:'e'.repeat(64)}]);
  fireEvent.click(screen.getByText('Reload books'));
  expect(await screen.findByRole('textbox')).toHaveValue('Ask A');
  expect(screen.getByRole('combobox')).toHaveValue('e'.repeat(64));
  initial.unmount();
  render(<RulesLawyer world="demo" owner="reader"/>);
  expect(await screen.findByRole("textbox")).toHaveValue("Ask A");
  expect(askBook).toHaveBeenCalledOnce();
});

it('keeps saved evidence after clearing chat, filters by edition and owner, and removes only that rule',async()=>{
  vi.mocked(askBook).mockResolvedValue(answer);
  const view=open();
  fireEvent.click(await screen.findByText('Ask A'));
  fireEvent.click(screen.getByLabelText('Send'));
  fireEvent.click(await screen.findByText('☆ Save rule'));
  expect(screen.getByText('★ Saved')).toBeDisabled();
  fireEvent.click(screen.getByText('Clear chat'));
  view.unmount();
  const other=render(<RulesLawyer world="demo" owner="another"/>);
  expect(await screen.findByText('Saved Rules (0)')).toBeVisible();
  other.unmount();
  open();
  fireEvent.click(await screen.findByText('Saved Rules (1)'));
  fireEvent.click(screen.getAllByText('Ask A').find(n=>n.tagName==='SUMMARY')!);
  fireEvent.click(screen.getByRole('button',{name:'Source 1 · page III'}));
  expect(screen.getByText('Exact text')).toBeVisible();
  fireEvent.change(screen.getByRole('combobox'),{target:{value:books[1].edition}});
  expect(screen.getByText('Saved Rules (0)')).toBeVisible();
  fireEvent.change(screen.getByRole('combobox'),{target:{value:books[0].edition}});
  fireEvent.click(screen.getByText('Saved Rules (1)'));
  fireEvent.click(screen.getAllByText('Ask A').find(n=>n.tagName==='SUMMARY')!);
  fireEvent.click(screen.getByText('Remove saved rule'));
  expect(screen.getByText('Saved Rules (0)')).toBeVisible();
});

it('opens a longer native question only in a local review Toolbox with the edition limit',async()=>{
  vi.stubEnv('VITE_PRECISION_REVIEW','true');
  try {
    vi.spyOn(worlds,'useSelectedWorld').mockReturnValue({kind:'managed',worldId:'demo',name:'Demo',documentId:null});
    vi.spyOn(auth,'useHostedAuthStatus').mockReturnValue({status:'local_operator',subject:null,displayName:null});
    vi.mocked(booksFor).mockResolvedValue([{...books[0],book:'precision_srd_521',questionLimit:1600},books[1]]);
    render(<RulesLookupTool memory={{current:null}}/>);
    expect(await screen.findByRole('textbox')).toHaveAttribute('maxlength','1600');
    expect(screen.getAllByRole('option')).toHaveLength(1);
  } finally {vi.unstubAllEnvs()}
});

it.each([false,true])('uses physical pages without inferred Precision headings (saved=%s)',saved=>{
  const book={...books[0],book:'precision_srd_521'};
  const source={id,page:null,section:'PDF pp. 5, 6 · Adjacent column',text:'Original passage'};
  const turn={question:'What applies?',answer:{...answer,passages:[source]}};
  render(<Ruling book={book} turn={turn} saved={saved}/>);
  fireEvent.click(screen.getByRole('button',{name:'Source 1 · PDF pp. 5, 6'}));
  expect(screen.getByText('PDF pp. 5, 6')).toBeVisible();
  expect(screen.queryByText(/Adjacent column/)).toBeNull();
  expect(screen.getByText('Original passage')).toBeVisible();
});

it('preserves a published section even when its text resembles a native location',()=>{
  const section='PDF p. 5 · Published label';
  const turn={question:'What applies?',answer:{...answer,passages:[{...answer.passages[0],section}]}};
  render(<Ruling book={books[0]} turn={turn}/>);
  fireEvent.click(screen.getByRole('button',{name:'Source 1 · page III'}));
  expect(screen.getByText(section)).toBeVisible();
});

it('shows the ruling and fictional example before optional cited details',()=>{
  const roles=['ruling','example','detail'] as const;
  const segments=roles.map(role=>({role,text:role+' text',sources:[id]}));
  render(<Ruling book={books[0]} turn={{question:'Cover?',answer:{...answer,segments}}}/>);
  expect(screen.getByText('The ruling')).toBeVisible();
  expect(screen.getByText('At the table')).toBeVisible();
  expect(screen.getByText('example text')).toBeVisible();
  expect(screen.getByText('detail text')).not.toBeVisible();
  fireEvent.click(screen.getByText('Details and exceptions'));
  expect(screen.getByText('detail text')).toBeVisible();
  fireEvent.click(screen.getAllByRole('button',{name:'Source 1 · page III'})[2]);
  expect(screen.getByText('Exact text')).toBeVisible();
});

it('anchors a long answer on its ruling when browser storage fails',async()=>{
  vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('Unavailable')});
  vi.spyOn(HTMLElement.prototype,'getBoundingClientRect').mockImplementation(function(this:HTMLElement){
    const top=this.matches('.lawyer-entry,.lawyer-question + *')?80:this.matches('[role=alert]')?980:0;
    return {top} as DOMRect;
  });
  vi.mocked(askBook).mockResolvedValue({...answer,segments:[{role:'ruling',text:'Long answer '.repeat(100),sources:[id]}]});
  const view=open();
  fireEvent.click(await screen.findByText('Ask A'));
  fireEvent.click(screen.getByLabelText('Send'));
  await screen.findByText('The ruling');
  expect(screen.getByText(/remember this conversation/)).toBeVisible();
  expect(view.container.querySelector('.lawyer-log')!.scrollTop).toBeLessThan(980);
});
