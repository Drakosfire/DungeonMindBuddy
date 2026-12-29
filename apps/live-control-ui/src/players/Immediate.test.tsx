import {fireEvent,render,screen,waitFor} from "@testing-library/react";
import {expect,it,vi} from "vitest";
import {ImmediateActions} from "./Immediate";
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
