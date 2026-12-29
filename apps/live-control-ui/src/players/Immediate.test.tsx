import {fireEvent,render,screen,waitFor} from "@testing-library/react";
import {expect,it,vi} from "vitest";
import {ImmediateActions,ClassAbilities} from "./Immediate";
import type {Casting} from "../combat/AttackCast";
import type {CombatEncounterDraft,CombatEntity} from "../combat/combatTypes";

it("collects one paid roll, keeps its operation on retry and shows a spent budget",async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const actor={id:"fighter",name:"Fighter",hp:20} as CombatEntity;
  const draft={} as CombatEncounterDraft;
  const use=vi.fn().mockRejectedValueOnce(Error("Reload")).mockResolvedValue({status:"saved"});
  const grant={grant:"grant",name:"Footwork",action:"Bonus Action",hold:null,resource:{units:1,sides:8,capacity:4},
    remaining:4,effects:[{kind:"nonprovoking",until:"turn_end"},{kind:"armor",until:"next_start"}]};
  const casting={key:"1",send:use,directions:vi.fn().mockResolvedValue({status:"directions",grants:[],abilities:[grant]})} as Casting;
  const v=render(<ImmediateActions {...{actor,draft,casting}}/>);
  fireEvent.click(await screen.findByText("Use"));
  expect(screen.getByText(/won’t provoke/)).toBeTruthy();
  expect(screen.getByText(/next turn starts/)).toBeTruthy();
  const apply=screen.getByText("Apply") as HTMLButtonElement;
  expect(apply.disabled).toBe(true);
  expect(screen.queryByLabelText(/Dice left/)).toBeNull();
  expect(screen.getAllByRole("spinbutton")).toHaveLength(1);
  fireEvent.change(screen.getByLabelText("d8 result"),{target:{value:"5"}});
  fireEvent.click(apply);
  fireEvent.click(await screen.findByText("Retry"));
  await waitFor(()=>expect(screen.queryByRole("dialog")).toBeNull());
  expect(use.mock.calls[0][0]).toMatchObject({actor:"fighter",activate:"grant",face:5});
  expect(use.mock.calls[0][0]).not.toHaveProperty("remaining");
  expect(use.mock.calls[1][0]).toEqual(use.mock.calls[0][0]);
  v.rerender(<ImmediateActions actor={actor} draft={draft} casting={{...casting,key:"2",directions:vi.fn().mockResolvedValue({status:"directions",grants:[],abilities:[{...grant,hold:"Bonus Action spent this turn."}]})}}/>);
  expect(await screen.findByText(/spent this turn/)).toBeTruthy();
  expect(screen.queryByText("Use")).toBeNull();
});

it("shows manual choices and applies a no-input ability directly with stable retry", async()=>{
  const actor={id:"member",hp:20} as CombatEntity;
  const draft={} as CombatEncounterDraft;
  const grant={grant:"option",name:"Cunning Action · Disengage",action:"Bonus Action",resource:null,
    hold:null,remaining:null,manual:["Dash","Hide"],reference:"PHB-2024 130",
    effects:[{kind:"nonprovoking" as const,until:"turn_end" as const}]};
  const v=render(<ClassAbilities abilities={[grant]}/>);
  expect(screen.getByText("Manual · Dash / Hide")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
  v.unmount();
  const send=vi.fn().mockRejectedValueOnce(Error("Reload")).mockResolvedValue({status:"saved"});
  const casting={key:"1",send,directions:vi.fn().mockResolvedValue({status:"directions",grants:[],abilities:[grant]})} as Casting;
  render(<ImmediateActions {...{actor,draft,casting}}/>);
  fireEvent.click(await screen.findByText("Use"));
  expect(screen.queryByRole("dialog")).toBeNull();
  fireEvent.click(await screen.findByText("Retry"));
  await waitFor(()=>expect(send).toHaveBeenCalledTimes(2));
  expect(send.mock.calls[0][0]).toEqual({actor:"member",activate:"option",cast:expect.any(String)});
  expect(send.mock.calls[1][0]).toEqual(send.mock.calls[0][0]);
});

it("keeps ability recovery open on repeated failure and an empty result",async()=>{
  const directions=vi.fn().mockRejectedValueOnce(Error()).mockRejectedValueOnce(Error())
    .mockResolvedValueOnce({status:"directions",grants:[]});
  const actor={id:"fighter",hp:20} as CombatEntity;
  const casting={key:"1",send:vi.fn(),directions} as Casting;
  render(<ImmediateActions actor={actor} draft={{} as CombatEncounterDraft} casting={casting} compact/>);
  const summary=await screen.findByText("Check abilities");
  fireEvent.click(summary);
  fireEvent.click(screen.getByText("Retry"));
  const retry=await screen.findByText("Retry");
  expect(retry).toBeVisible();
  expect(summary).toHaveFocus();
  fireEvent.click(retry);
  expect(await screen.findByText("No extra abilities this turn.")).toBeVisible();
  expect(summary).toHaveFocus();
});
