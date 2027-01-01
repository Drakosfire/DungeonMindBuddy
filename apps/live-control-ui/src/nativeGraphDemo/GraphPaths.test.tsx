import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { GraphPaths } from "./GraphPaths";
import type { NativeGraph } from "./nativeGraphDemoApi";
import type { Paths } from "./graphPaths";

afterEach(cleanup);

it("follows reviewed roles without merging an unrelated namesake and inspects the source claim",async()=>{
  const graph = {nodes:["First","Second","Third","Ari","Ari","Ari","silver charm","The guard intervened.","Monster","Traveler"].map((name,i)=>({id:String(i),name,kind:"object"}))} as unknown as NativeGraph;
  const paths: Paths = { groups:[["3","4"]],related:[],claims:["makes","offers","takes"].map((predicate,i)=>({
    id:String(i),predicate,standing:"reported",kind:"event",session:3-i,category:null,
    uncertainty:null,modality:i===1?"proposed":"completed",roles:[ [String(i+3),"actor",0],...(i===0?[["6","target",0] as const]:[])],
  }))};
  paths.claims.push({id:"7",kind:"link",predicate:"attacked before the guard killed",
    roles:[["8","actor",0],["9","target",0]],session:8,category:null,
    standing:"reported",modality:"rescue",uncertainty:null});
  const inspect = vi.fn();
  const show = Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype,"showModal");
  Object.defineProperty(HTMLDialogElement.prototype,"showModal",{configurable:true,value(){this.open=true;}});
  try {
    render(<GraphPaths graph={graph} read={async()=>paths} initial={null} inspect={inspect}/>);
    fireEvent.click(screen.getByText("Explore connections"));
    const dialog = within(await screen.findByRole("dialog"));
    fireEvent.change(await dialog.findByLabelText("Session number across campaigns"),{target:{value:"8"}});
    const card = dialog.getByRole("article");
    expect(card).toHaveTextContent("The guard intervened.");
    expect(card).toHaveTextContent("Target Traveler");
    expect(card).not.toHaveTextContent(/killed\s*Traveler/);
    fireEvent.change(dialog.getByLabelText("Session number across campaigns"),{target:{value:""}});
    fireEvent.change(await dialog.findByRole("searchbox"),{target:{value:"charm"}});
    fireEvent.click(dialog.getByText("Ari"));
    expect(dialog.getAllByRole("article")).toHaveLength(2);
    expect(dialog.getByText(/reported · proposed/)).toBeVisible();
    expect(dialog.queryByText("takes")).toBeNull();
    fireEvent.click(dialog.getAllByText(/Inspect claim/)[0]);
    expect(inspect).toHaveBeenCalledWith("0");
  } finally {
    if(show) Object.defineProperty(HTMLDialogElement.prototype,"showModal",show);
    else Reflect.deleteProperty(HTMLDialogElement.prototype,"showModal");
  }
});
