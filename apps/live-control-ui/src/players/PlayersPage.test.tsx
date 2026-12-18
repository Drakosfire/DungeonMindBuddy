import {fireEvent,render,screen} from "@testing-library/react";
import {it,expect,vi} from "vitest";
import {Players} from "./PlayersPage";
import {fromFields} from "./importSheet";
import {roster,type Catalog} from "./api";
vi.mock("./api",async original=>({...await original<typeof import("./api")>(),roster:vi.fn()}));

const records=[5,5,4].map((level,i)=>({pc_id:"one",revision:3-i,operation_id:"op"+i,digest:"test",
  created_at:"2026-09-15",sheet:{...fromFields([]),name:"Scout",player:"Morgan",level,max_hp:30-i}}));
const data:Catalog={native_world_id:"space",graph_revision:"r",binding_version:1,can_create:true,
  sheets:records.slice(0,1),characters:[{id:"one",name:"Scout"}]};

it("keeps same-level revisions distinct, compares history and restores current",async()=>{
  vi.mocked(roster).mockResolvedValueOnce(data).mockResolvedValueOnce({...data,sheets:records});
  render(<Players world="test" name="Demo"/>);
  await screen.findByRole("heading",{name:"Scout"});
  expect(screen.getByText("Inventory").parentElement).not.toHaveAttribute("open");
  fireEvent.click(screen.getByRole("button",{name:/Level 5.*v2/}));
  expect(screen.queryByText("Edit sheet")).toBeNull();
  fireEvent.click(screen.getByText("Compare with current"));
  expect(screen.getByText(/29 → 30/)).toBeTruthy();
  fireEvent.click(screen.getByText("Back to current"));
  expect(screen.getByText("Edit sheet")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Search party"),{target:{value:"Morgan"}});
  expect(screen.getByRole("button",{name:/Scout/})).toBeTruthy();
});

it("requires explicit catalog review in older Worlds",async()=>{
  vi.mocked(roster).mockResolvedValueOnce({...data,can_create:false,sheets:[]});
  render(<Players world="test" name="Demo"/>);
  expect(await screen.findByText("Review World update")).toBeTruthy();
  expect(screen.getByText(/Add player/)).toBeDisabled();
});
