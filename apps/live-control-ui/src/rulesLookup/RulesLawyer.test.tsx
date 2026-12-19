import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {RulesLawyer} from './RulesLawyer';
import {askBook,booksFor,readRuling,StaleBook} from './lawyerApi';
import * as auth from '../auth/HostedAuthGate';
import * as worlds from '../selectedWorld/SelectedWorldContext';
import RulesLookupTool from './RulesLookupTool';

vi.mock('./lawyerApi',async original=>({...await original<typeof import('./lawyerApi')>(),askBook:vi.fn(),booksFor:vi.fn()}));
const books=['A','B'].map((title,i)=>({title,book:title,edition:(i?'b':'a').repeat(64),examples:['Ask '+title]}));
const id='c'.repeat(64);
const answer={kind:'answer' as const,segments:[{text:'Answer one',sources:[id]}],passages:[{id,page:'III',section:'Rule',text:'Exact text'}]};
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
