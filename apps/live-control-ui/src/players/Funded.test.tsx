import {fireEvent,render,screen} from "@testing-library/react";
import {expect,it,vi} from "vitest";
import {Funded,type Funding} from "./Funded";

function fixture(){
  const account={label:"Lineage",capacity:2,left:1,recover:{finish_long_rest:"full" as const}};
  const route={sources:["a","b"],action:"speak",key:"line",operation:"Magic",turns:0,pool:"line",label:"Speak with Animals",ready:true,
    effect:{kind:"communication",rounds:100,route:{category:"Beast",recall_hours:24}}};
  const view:Funding={token:"token",witnesses:{a:"Druidic",b:"Forest Gnome"},accounts:{line:account,slot:{...account,label:"Level 1 slot"}},
    routes:[route,{...route,key:"slot",pool:"slot"},{...route,key:"ritual",pool:null,turns:100}]};
  const send=vi.fn().mockResolvedValue({status:"saved"});
  return {view,send,host:{actor:{id:"f"},casting:{key:"turn",send}}};
}
it("presents one spell in both views and submits only the selected ritual proof",()=>{
  const {view,send,host}=fixture();
  const v=render(<Funded view={view}/>);
  expect(screen.getAllByText("Speak with Animals")).toHaveLength(1);
  expect(screen.getByText("Druidic · Forest Gnome")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
  v.rerender(<Funded view={view} host={host}/>);
  expect(screen.getByText(/Lineage · 1/)).toBeTruthy();
  fireEvent.click(screen.getByText("Confirm completed ritual"));
  expect(send.mock.calls[0][0]).toEqual({cast:expect.any(String),actor:"f",funding:"token",choice:"ritual",elapsed:100});
});
it("distinguishes an unrecorded balance from a spent use and keeps recovery separate",()=>{
  const {view,host,send}=fixture();
  view.accounts.line.left=null;
  view.accounts.slot.left=0;
  view.routes.slice(0,2).forEach(c=>c.ready=false);
  render(<Funded view={view} host={host}/>);
  expect(screen.getByText("Spent")).toBeTruthy();
  fireEvent.click(screen.getByText("Uses & recovery"));
  fireEvent.click(screen.getByText("finish long rest"));
  expect(send.mock.calls[0][0]).toMatchObject({occurrence:"finish_long_rest"});
});
it("asks only for the roll on a known healing account",()=>{
  const {view,host,send}=fixture();
  view.routes=[{...view.routes[0],label:"Second Wind",operation:"bonus",effect:{kind:"heal",sides:10,add:1}}];
  render(<Funded view={view} host={host}/>);
  fireEvent.change(screen.getByLabelText("Second Wind result"),{target:{value:"7"}});
  fireEvent.click(screen.getByText("Heal"));
  expect(send.mock.calls[0][0]).toMatchObject({choice:"line",face:7});
});

it("refreshes the quote after a different encounter spent the last use",async()=>{
  const {ImmediateActions}=await import("./Immediate");
  const {view,send}=fixture();
  send.mockRejectedValueOnce(Error("Balance changed"));
  const directions=vi.fn().mockResolvedValueOnce({status:"directions",grants:[],funding:view})
    .mockResolvedValueOnce({status:"directions",grants:[],funding:{...view,token:"next",accounts:{...view.accounts,line:{...view.accounts.line,left:0}},routes:[{...view.routes[0],ready:false,sources:["b"]}]}});
  const {PreparedActor}=await import("../combat/preparedTurn");
  const {cell}=await import("../combat/encounterSources");
  const actions=cell(()=>directions());
  await actions.read();
  const prepared={id:"f",actions} as NonNullable<React.ContextType<typeof PreparedActor>>;
  render(<PreparedActor.Provider value={prepared}><ImmediateActions actor={{id:"f",hp:10} as import("../combat/combatTypes").CombatEntity}
    draft={{} as import("../combat/combatTypes").CombatEncounterDraft} casting={{key:"x",send,directions}}/></PreparedActor.Provider>);
  fireEvent.click((await screen.findAllByText("Cast"))[0]);
  fireEvent.click(await screen.findByText("Refresh"));
  expect(await screen.findByText("Spent")).toBeTruthy();
  expect(screen.getByText("Forest Gnome")).toBeTruthy();
  expect(directions).toHaveBeenCalledTimes(2);
  fireEvent.click(screen.getByText("Uses & recovery"));
  fireEvent.click(screen.getByText("finish long rest"));
  expect(send.mock.calls[1][0]).toMatchObject({funding:"next"});
});

it("asks for a recipient then submits the chosen payment and sight observation",async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const {view,send,host}=fixture();
  view.routes=[{...view.routes[0],label:"Trace",operation:"bonus",
    effect:{kind:"program",program:{level:1,components:"V",feet:90,ports:{subscriptions:{granted:{finding:["Search"]},hit:{pool:{kind:"Force",count:1,sides:6}}}}}}}];
  const draft={entities:[{name:"Wolf",hp:11,id:"b"}]} as import("../combat/combatTypes").CombatEncounterDraft;
  render(<Funded view={view} host={{...host,draft}}/>);
  fireEvent.click(screen.getByText("Cast"));
  expect(send).not.toHaveBeenCalled();
  fireEvent.click(screen.getByLabelText("Wolf"));
  fireEvent.change(screen.getByLabelText("Distance (ft)"),{target:{value:"30"}});
  fireEvent.click(screen.getByLabelText("Visible"));
  fireEvent.click(screen.getAllByText("Cast").at(-1)!);
  expect(send).toHaveBeenCalledWith(expect.objectContaining({choice:"line",facts:{target:"b",distance:30,visible:true}}));
});

it("keeps independent balances visible without action grants and submits the witnessed rest",()=>{
  const {view,host,send}=fixture();
  view.routes=[];
  view.accounts={source:{tier:3,label:"Pact Magic",capacity:2,left:0,recover:{finish_short_rest:"full",finish_long_rest:"full"}}};
  const v=render(<Funded view={view}/>);
  expect(screen.getByText("Level 3 · 0/2")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
  v.rerender(<Funded view={view} host={host}/>);
  fireEvent.click(screen.getByText("Uses & recovery"));
  fireEvent.click(screen.getByText("finish short rest"));
  expect(send.mock.calls[0][0]).toEqual({cast:expect.any(String),actor:"f",funding:"token",occurrence:"finish_short_rest"});
});
