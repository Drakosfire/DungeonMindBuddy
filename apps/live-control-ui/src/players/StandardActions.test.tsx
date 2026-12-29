import {fireEvent,render,screen,waitFor,within} from "@testing-library/react";
import {expect,it,vi} from "vitest";
import {StandardActions} from "./StandardActions";
import type {Casting} from "../combat/AttackCast";
import type {CombatEncounterDraft,CombatEntity} from "../combat/combatTypes";

async function scenario(){
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const actor={id:"rogue",name:"Rogue"} as CombatEntity;
  const draft={entities:[actor,{id:"foe",name:"Goblin",team:"enemy"}]} as CombatEncounterDraft;
  const entry=(label:string,operation=label)=>({label,root:label,operation,hold:null,skills:[]});
  const standard=vi.fn().mockResolvedValue({status:"standard",roots:["Attack","Dash","Hide","Ready"],
    forms:{strike:entry("Attack"),seize:entry("Attack"),extend:entry("Dash"),conceal:entry("Hide"),reserve:entry("Ready","ordinary"),interact:entry("Interact")},
    movement:{speed:30,used:15,extra:30},grants:[{key:"verified",name:"Cunning Action",roots:["Dash","Hide"]}]});
  const send=vi.fn().mockResolvedValue({status:"saved"});
  const casting={key:"a",standard,send} as Casting;
  render(<StandardActions {...{actor,draft,casting}} skills={{Stealth:4}}/>);
  expect(standard).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Standard actions"));
  await screen.findByText(/45 ft left/);
  return {send,standard};
}
const click=(name:string)=>fireEvent.click(screen.getByRole("button",{name}));
it("projects granted and ordinary actions separately and preserves the operation on retry",async()=>{
  const {send,standard}=await scenario();
  send.mockRejectedValueOnce(Error("Please retry"));
  expect(screen.getByText("Interact")).toBeTruthy();
  fireEvent.click(screen.getAllByText("Dash")[0]);
  expect(screen.getByText(/Rogue · Bonus Action/)).toBeTruthy();
  click("Apply");
  await screen.findByRole("alert");
  click("Apply");
  await waitFor(()=>expect(screen.queryByRole("dialog")).toBeNull());
  expect(send.mock.calls[0][0]).toMatchObject({actor:"rogue",grant:"verified",form:"extend",facts:{}});
  expect(send.mock.calls[0][0]).toEqual(send.mock.calls[1][0]);
  fireEvent.click(screen.getAllByText("Dash")[1]);
  expect(screen.getByText(/Rogue · Action/)).toBeTruthy();
  click("Apply");
  await waitFor(()=>expect(screen.queryByRole("dialog")).toBeNull());
  expect(send.mock.calls[2][0].grant).toBeUndefined();
  expect(standard).toHaveBeenCalledTimes(1);
});
it("takes only the observed roll and cover when hiding with a printed skill",async()=>{
  const {send}=await scenario();
  fireEvent.click(screen.getAllByText("Hide")[0]);
  fireEvent.click(screen.getByLabelText(/Out of every/));
  fireEvent.click(screen.getByLabelText("Total cover"));
  expect(screen.getByText("Stealth +4")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("d20"),{target:{value:"12"}});
  click("Apply");
  await waitFor(()=>expect(send).toHaveBeenCalledOnce());
  expect(send.mock.calls[0][0]).toMatchObject({form:"conceal",grant:"verified",facts:{cover:"total",unseen:true,roll:{faces:[12]}}});
});
it("requires a distinct target and records grapple save facts",async()=>{
  const {send}=await scenario();
  click("Attack");click("Grapple");
  expect((screen.getByText("Apply") as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByLabelText("Goblin"));
  fireEvent.click(screen.getByLabelText("Free hand to grapple"));
  fireEvent.click(screen.getByLabelText("Strength"));
  fireEvent.change(screen.getByLabelText("d20"),{target:{value:"10"}});
  fireEvent.change(screen.getByLabelText("Modifier"),{target:{value:"-1"}});
  click("Apply");
  await waitFor(()=>expect(send).toHaveBeenCalledOnce());
  expect(send.mock.calls[0][0]).toMatchObject({form:"seize",target:"foe",facts:{free_hand:true,ability:"strength",roll:{faces:[10],modifier:-1}}});
});
it("readies a form without applying the effect until release",async()=>{
  const {send}=await scenario();
  click("Ready");
  const d=within(screen.getByRole("dialog"));
  fireEvent.change(d.getByLabelText("When"),{target:{value:"Door opens"}});
  fireEvent.click(d.getByLabelText("Dash"));
  fireEvent.click(d.getByRole("button",{name:"Ready"}));
  await waitFor(()=>expect(send).toHaveBeenCalledOnce());
  expect(send.mock.calls[0][0]).toMatchObject({form:"reserve",facts:{trigger:"Door opens",choice:"extend"}});
});
