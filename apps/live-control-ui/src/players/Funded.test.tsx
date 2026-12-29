import {fireEvent,render,screen} from "@testing-library/react";
import {expect,it,vi} from "vitest";
import {Funded,type Funding} from "./Funded";

function fixture(){
  const account={label:"Lineage",capacity:2,left:1,recover:{finish_long_rest:"full" as const}};
  const route={action:"speak",key:"line",operation:"Magic",turns:0,pool:"line",label:"Speak with Animals",ready:true,
    effect:{kind:"communication",rounds:100,route:{category:"Beast",recall_hours:24}}};
  const view:Funding={token:"token",accounts:{line:account,slot:{...account,label:"Level 1 slot"}},
    routes:[route,{...route,key:"slot",pool:"slot"},{...route,key:"ritual",pool:null,turns:100}]};
  const send=vi.fn().mockResolvedValue({status:"saved"});
  return {view,send,host:{actor:{id:"f"},casting:{key:"turn",send}}};
}
it("presents one spell in both views and submits only the selected ritual proof",()=>{
  const {view,send,host}=fixture();
  const v=render(<Funded view={view}/>);
  expect(screen.getAllByText("Speak with Animals")).toHaveLength(1);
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
