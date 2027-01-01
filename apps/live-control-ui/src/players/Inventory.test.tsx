// @vitest-environment-options {"url":"https://buddy.example/players"}
import {act,fireEvent,render,screen,waitFor,within} from "@testing-library/react";
import {it,expect,vi} from "vitest";
import {StrictMode,useState,type ComponentProps} from "react";
import {EncounterInventory, Inventory as SheetInventory} from "./Inventory";
import {api} from "./api";
import type {Snapshot} from "./api";
vi.mock("./api",()=>({api:vi.fn(),message:(e:Error)=>e.message}));
const props={world:"test",catalog:{native_world_id:"space",binding_version:1},record:{pc_id:"pc",revision:3,sheet:{inventory:"Rope"}} as Snapshot};
const item={key:"graph:a",name:"Gem",state:"possessed",available:true,history:[{session:7,from_name:"Scout",relation:"possesses",to_name:"Gem",assertion:"a",refs:["s"]}],reviews:[]};
const view={can_review:true,campaign:"a",campaigns:["a"],graph_revision:"r",expected:0,items:[item]};
const json=(body:unknown)=>new Response(JSON.stringify(body));
function Inventory(props:Omit<ComponentProps<typeof SheetInventory>,"toolbar">){
  const [bar,setBar]=useState<HTMLDivElement|null>(null);
  return <><nav aria-label="Character sheet"><div ref={setBar}/></nav><SheetInventory toolbar={bar} {...props}/></>;
}
function open(){
  fireEvent.click(screen.getByText("Inventory"));
}
it("lazily loads the pinned inventory and reloads after a scoped review",async()=>{
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json(view)).mockResolvedValueOnce(json({}))
    .mockResolvedValueOnce(json({...view,items:[{...item,quantity:2}]}));
  render(<Inventory {...props}/>);
  expect(get).not.toHaveBeenCalled();open();
  fireEvent.click(await screen.findByText("Gem"));
  fireEvent.click(screen.getByText("Update item"));
  fireEvent.change(screen.getByLabelText("Count"),{target:{value:"2"}});
  fireEvent.change(screen.getByLabelText("Evidence or GM ruling"),{target:{value:"Counted"}});
  fireEvent.click(screen.getByText("Save observation"));
  await screen.findByText("2 ×");
  expect(JSON.parse(String(get.mock.calls[1][2]?.body))).toMatchObject({pc_id:"pc",key:"graph:a",revision:3,expected:0,graph_revision:"r",campaign:"a",observation:{quantity:2,session:7,note:"Counted",light:null}});
  expect(get.mock.calls[2][1]).toContain("campaign=a");
});
it("retains the sheet on failure and makes historical reads non-editable",async()=>{
  const get=vi.mocked(api).mockReset().mockRejectedValueOnce(new Error("Offline")).mockResolvedValueOnce(json(view))
    .mockResolvedValueOnce(json({...view,can_review:false,items:[]}));
  render(<Inventory {...props}/>);open();
  await screen.findByText("Offline");
  expect(screen.getByText("Rope")).toBeVisible();
  fireEvent.click(screen.getByRole("button",{name:"Retry inventory"}));
  fireEvent.click(await screen.findByText("Filters"));
  fireEvent.change(await screen.findByLabelText("Through session"),{target:{value:"3"}});
  fireEvent.click(screen.getByText("Show"));
  await waitFor(()=>expect(screen.getByText(/Through session 3/)).toBeVisible());
  expect(get.mock.calls[2][1]).toContain("through=3");
  expect(screen.queryByText("+ Item")).toBeNull();
});

it("preserves campaign and historical scope across failure and retry",async()=>{
  const scoped={...view,campaigns:["a","b"]};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json(scoped)).mockResolvedValueOnce(json({...scoped,can_review:false}))
    .mockRejectedValueOnce(Error("Unavailable")).mockResolvedValueOnce(json({...scoped,campaign:"b",can_review:false}));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Filters"));
  fireEvent.change(await screen.findByLabelText("Through session"),{target:{value:"8"}});
  fireEvent.click(screen.getByText("Show"));
  await screen.findByText(/Through session 8/);
  fireEvent.click(screen.getByText("Filters"));
  screen.getByLabelText("Campaign").focus();
  fireEvent.change(screen.getByLabelText("Campaign"),{target:{value:"b"}});
  await screen.findByText("Unavailable");
  expect(screen.getByText("Inventory")).toHaveFocus();
  fireEvent.click(screen.getByRole("button",{name:"Retry inventory"}));
  await screen.findByText(/Through session 8/);
  expect(get.mock.calls[3][1]).toContain("campaign=b&through=8");
  expect(screen.queryByText("+ Item")).toBeNull();
});
it("does not revive stale light or retain a draft on rebind",async()=>{
  const stale={...item,stale:true,state:"location reported",place:"Box",reviews:[{version:1,observation:{note:"Old",session:4,state:"carried",quantity:2,light:{feet:5,band:"dim",exposure:"exposed"}}}]};
  vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[stale]}));
  const {rerender}=render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  fireEvent.click(screen.getByText("Update item"));
  expect(screen.getByLabelText("Count")).toHaveValue(null);
  expect(screen.queryByLabelText("Radius in feet")).toBeNull();
  expect(screen.getByLabelText("State")).toHaveValue("unknown");
  rerender(<Inventory {...props} catalog={{...props.catalog,binding_version:2}}/>);
  expect(screen.queryByText("Gem")).toBeNull();
  expect(screen.queryByLabelText("State")).toBeNull();
});
it("can explicitly leave a removed campaign without silently switching on retry",async()=>{
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json(view)).mockRejectedValueOnce(Error("Campaign changed"))
    .mockResolvedValueOnce(json({...view,campaign:"",campaigns:[]}));
  render(<Inventory {...props}/>);open();
  await screen.findByText("Gem");
  fireEvent.click(screen.getByRole("button",{name:"Refresh inventory"}));
  fireEvent.click(await screen.findByText("Show World only"));
  await screen.findByText("Gem");
  expect(get.mock.calls[2][1]).toMatch(/campaign=$/);
});

it('retains the dim fringe when updating a bright source',async()=>{
  const light={feet:30,band:'bright',additional_dim:30,magical:false,exposure:'exposed'};
  const lamp={...item,name:'Lamp',reviews:[{version:1,observation:{state:'carried',session:7,light}}]};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[lamp]}))
    .mockResolvedValueOnce(json({})).mockResolvedValueOnce(json(view));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Lamp"));
  fireEvent.click(screen.getByText("Update item"));
  expect(screen.getByLabelText("Extra dim light (ft)")).toHaveValue(30);
  fireEvent.change(screen.getByLabelText("Evidence or GM ruling"),{target:{value:"Checked"}});
  fireEvent.click(screen.getByText("Save observation"));
  await screen.findByText("Gem");
  expect(JSON.parse(String(get.mock.calls[1][2]?.body)).observation.light).toEqual(light);
});
it("compares each sheet occurrence independently and never gives a Light weapon illumination",async()=>{
  const dagger={...item,source:"sheet",state:"unknown",history:[],name:"Dagger"};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[
    {...dagger,key:"sheet:3:1"},{...dagger,key:"sheet:3:2"}
  ]})).mockResolvedValueOnce(json({})).mockResolvedValueOnce(json(view));
  render(<Inventory {...props}/>);open();
  const rows=await screen.findAllByRole("button",{name:/Dagger/});
  expect(rows).toHaveLength(2);
  fireEvent.click(rows[1]);
  expect(rows[0]).toHaveAttribute("aria-expanded","false");
  expect(screen.getByText("1d4 Piercing")).toBeVisible();
  fireEvent.click(screen.getByText(/Rules & sources/));
  expect(screen.getByText(/You can't attack a target beyond/)).toBeVisible();
  expect(screen.getByText(/only by a character who has a feature/)).toBeVisible();
  expect(screen.getByRole("link",{name:/p. 91/})).toHaveAttribute("href",expect.stringMatching(/#page=91$/));
  fireEvent.click(screen.getByRole("button",{name:"Update item"}));
  expect(screen.queryByText("Light source")).toBeNull();
  expect(screen.queryByLabelText("Radius in feet")).toBeNull();
  fireEvent.change(screen.getByLabelText("Session"),{target:{value:"5"}});
  fireEvent.change(screen.getByLabelText("Evidence or GM ruling"),{target:{value:"Counted"}});
  fireEvent.click(screen.getByText("Save observation"));
  await screen.findByText("Gem");
  expect(JSON.parse(String(get.mock.calls[1][2]?.body))).toMatchObject({key:"sheet:3:2",observation:{light:null}});
});

it("reads only requested custody evidence, hides keys and rejects a changed pin",async()=>{
  const ref="ev:private",assertion="asrt:private";
  const pin={managed_world_id:"test",native_world_id:"space",binding_version:1,revision_id:"r",scope_mode:"world",campaign_id:null};
  const packet={schema:"dmb_native_graph_source_v1",scope:pin,source:{text:"A scout found glowing mushrooms.",status:"available",
    evidence_ref_id:ref,source_revision_id:"edition",body_sha256:"hash",span_start_byte:3}};
  const inspect=vi.spyOn(globalThis,"fetch").mockResolvedValueOnce(json(packet))
    .mockResolvedValueOnce(json({...packet,source:{...packet.source,evidence_ref_id:"different",text:"Wrong record"}}))
    .mockResolvedValueOnce(json({...packet,scope:{...pin,revision_id:"wrong"},source:{...packet.source,text:"Do not show"}}));
  const history=[{...item.history[0],campaign:"a",confirmed:true,refs:[ref],identity_refs:["ev:identity"],assertion}];
  vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[{...item,history}]}));
  const {container}=render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  expect(screen.queryByText("History")).toBeNull();
  expect(container.textContent).not.toMatch(/graph:a|asrt:private|ev:/);
  expect(inspect).not.toHaveBeenCalled();
  const marker=screen.getByRole("button",{name:/Read source 1/});
  fireEvent.click(marker);
  expect(await screen.findByText(packet.source.text)).toBeVisible();
  expect(inspect).toHaveBeenCalledWith("/api/live/native-graph-inspection/read",expect.objectContaining({method:"POST",credentials:"same-origin"}));
  expect(JSON.parse(String(inspect.mock.calls[0][1]?.body))).toEqual({scope:pin,selection:{kind:"source",assertion_id:assertion,evidence_ref_id:ref}});
  fireEvent.click(screen.getByText("Close passage"));
  fireEvent.click(marker);
  await screen.findByText(/original passage is unavailable/);
  expect(screen.queryByText(/Wrong record/)).toBeNull();
  fireEvent.click(screen.getByText("Close passage"));
  fireEvent.click(marker);
  await screen.findByText(/original passage is unavailable/);
  expect(screen.queryByText(/Do not show/)).toBeNull();
  inspect.mockRestore();
});

it("removes the current custom property only on an explicit edit",async()=>{
  const observation={note:"Reviewed",state:"carried",session:7,light:{feet:5,band:"dim",magical:true,exposure:"exposed"}};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[{...item,reviews:[{version:1,observation}]}]}))
    .mockResolvedValueOnce(json({})).mockResolvedValueOnce(json(view));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  expect(screen.getByText("5 ft of light").parentElement).toHaveTextContent("5 ft of light · dim");
  fireEvent.click(screen.getByText("Update item"));
  fireEvent.click(screen.getByText("Remove light"));
  expect(screen.queryByLabelText("Radius in feet")).toBeNull();
  fireEvent.change(screen.getByLabelText("Evidence or GM ruling"),{target:{value:"Extinguished"}});
  fireEvent.click(screen.getByText("Save observation"));
  await screen.findByText("Gem");
  expect(JSON.parse(String(get.mock.calls[1][2]?.body))).toMatchObject({key:item.key,observation:{light:null}});
});

it("keeps weapon rules readable when World evidence cannot load, without allowing reviews",async()=>{
  vi.mocked(api).mockReset().mockRejectedValueOnce(Error("Offline"));
  const record={...props.record,sheet:{...props.record.sheet,inventory:"Dagger"}};
  render(<Inventory {...props} record={record}/>);open();
  await screen.findByText("Offline");
  fireEvent.click(screen.getByText("Dagger"));
  expect(screen.getByText("1d4 Piercing")).toBeVisible();
  expect(screen.queryByText("Update item")).toBeNull();
});

it("keeps unmatched entity keys and fallback text out of edited locations",async()=>{
  const target="ent:private";
  const location={...item,source:"graph",place:"Hall, "+target,state:"location reported",
    history:[{...item.history[0],to_name:target,target,relation:"located in",confirmed:true}]};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[location]}))
    .mockResolvedValueOnce(json({})).mockResolvedValueOnce(json(view));
  const {container}=render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  expect(container.textContent).not.toContain(target);
  fireEvent.click(screen.getByText("Update item"));
  expect(screen.getByLabelText("Where or with whom")).toHaveValue("");
  fireEvent.change(screen.getByLabelText("Evidence or GM ruling"),{target:{value:"Location unclear"}});
  fireEvent.click(screen.getByText("Save observation"));
  await screen.findByText("Gem");
  expect(JSON.parse(String(get.mock.calls[1][2]?.body)).observation.place).toBe("");
});

it("rejects evidence from a campaign outside the inventory projection",async()=>{
  const history=[{...item.history[0],campaign:"other"}];
  vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[{...item,history}]}));
  render(<Inventory {...props}/>);open();
  expect(await screen.findByText("Campaign changed. Reload inventory.")).toBeVisible();
  expect(screen.queryByText("Gem")).toBeNull();
});

it("keeps multiple claims together in history and preserves their own footnotes",async()=>{
  const history=[5,8].map(n=>({...item.history[0],session:n,assertion:"a"+n,refs:["r"+n],campaign:"a",confirmed:true}));
  vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[{...item,history}]}));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  fireEvent.click(screen.getByText("History"));
  expect(screen.getByRole("button",{name:/Read source 1 .*Session 5/})).toBeVisible();
  expect(screen.getByRole("button",{name:/Read source 2 .*Session 8/})).toBeVisible();
});

it("leads with a GM observation and reopens its original custody claim only on demand",async()=>{
  const history=[{...item.history[0],campaign:"a",confirmed:true}];
  const observation={note:"A faint blue glow",state:"carried",session:8,light:{feet:5,band:"unknown",magical:null,exposure:"unknown"}};
  vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[{...item,history,reviews:[{version:1,observation}]}]}));
  const fetch=vi.spyOn(globalThis,"fetch").mockResolvedValueOnce(new Response(null,{status:409}));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  expect(screen.getByText("A faint blue glow")).toBeVisible();
  expect(screen.getByText("5 ft of light")).toBeVisible();
  expect(screen.queryByText(/origin unknown/)).toBeNull();
  expect(screen.queryByText("Scout possesses Gem")).toBeNull();
  expect(fetch).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:/Read source 1 .*Session 7/}));
  await screen.findByText(/original passage is unavailable/);
  expect(screen.getByText("Scout possesses Gem")).toBeVisible();
  expect(screen.getByText("A faint blue glow")).toBeVisible();
  fetch.mockRestore();
});

it("reads the played position, retains the prior citation and clears the view on correction",async()=>{
  const combat=await import("../combat/combatApi");
  const saved={encounter_id:"fight",world_id:"test",revision:289,placement:{campaign:"b",
    session:32,prior:{campaign:"a",through:17}}} as Parameters<typeof combat.readEncounterInventory>[0];
  const read=vi.spyOn(combat,"readEncounterInventory").mockResolvedValue({
    ...view,campaign:"b",session:32,encounter_id:"fight",revision:289,can_review:false,
    items:[{...item,source:"graph",name:"glowing mushrooms",continued_from:"a",place:"",
      quantity:null,stale:false,history:[{...item.history[0],campaign:"a",session:5,confirmed:true}]}]});
  const page=render(<EncounterInventory.Provider value={{saved}}><Inventory {...props} historical/></EncounterInventory.Provider>);
  open();
  fireEvent.click(await screen.findByText("glowing mushrooms"));
  expect(screen.getByText(/Earlier inventory from a through S17/)).not.toBeVisible();
  fireEvent.click(screen.getByText("Inventory sources"));
  expect(screen.getByText(/Earlier inventory from a through S17/)).toBeVisible();
  expect(screen.getByText(/Session 5/)).toBeVisible();
  expect(screen.queryByLabelText("Campaign")).toBeNull();
  expect(screen.queryByText("Filters")).toBeNull();
  expect(screen.getByRole("navigation")).toContainElement(screen.getByRole("button",{name:"Refresh inventory"}));
  expect(screen.queryByText("Update item")).toBeNull();
  expect(read).toHaveBeenCalledWith(saved,props.record,undefined);
  page.rerender(<EncounterInventory.Provider value={{saved:{...saved,placement:undefined}}}>
    <Inventory {...props}/></EncounterInventory.Provider>);
  open();
  expect(screen.getByText(/Place this encounter/)).toBeVisible();
  expect(screen.getByText("Rope")).toBeVisible();
  expect(screen.queryByText("glowing mushrooms")).toBeNull();
  expect(read).toHaveBeenCalledTimes(1);
  read.mockRestore();
});

it("recovers a dropped Combat inventory read at the same placement without another click",async()=>{
  const combat=await import("../combat/combatApi");
  const saved={encounter_id:"fight",world_id:"test",revision:290,placement:{campaign:"b",
    session:32,prior:{campaign:"a",through:17}}} as Parameters<typeof combat.readEncounterInventory>[0];
  const read=vi.spyOn(combat,"readEncounterInventory").mockRejectedValueOnce(new TypeError("Failed to fetch"))
    .mockResolvedValueOnce({...view,campaign:"b",session:32,encounter_id:"fight",revision:290,can_review:false,
      items:[{...item,source:"graph",name:"glowing mushrooms",continued_from:"a",place:"",
        quantity:null,stale:false,history:[{...item.history[0],campaign:"a",session:5,confirmed:true}]}]});
  const page=render(<EncounterInventory.Provider value={{saved}}><Inventory {...props}/></EncounterInventory.Provider>);
  open();
  expect(await screen.findByText("glowing mushrooms")).toBeVisible();
  expect(read.mock.calls).toEqual([[saved,props.record,undefined],[saved,props.record,undefined]]);
  expect(screen.queryByRole("alert")).toBeNull();
  page.rerender(<EncounterInventory.Provider value={{saved:{...saved,revision:291}}}><Inventory {...props}/></EncounterInventory.Provider>);
  expect(screen.queryByText("glowing mushrooms")).toBeNull();
  read.mockRestore();
});

it("keeps the shared Combat read through two drops and stops on a sheet switch",async()=>{
  const combat=await import("../combat/combatApi");
  const saved={encounter_id:"fight",world_id:"test",revision:290,placement:{campaign:"a",session:32}} as Parameters<typeof combat.readEncounterInventory>[0];
  const read=vi.spyOn(combat,"readEncounterInventory").mockRejectedValue(new TypeError("offline"));
  vi.useFakeTimers();
  try{
    const page=render(<EncounterInventory.Provider value={{saved}}><Inventory {...props} showAttacks/></EncounterInventory.Provider>);
    await act(()=>vi.advanceTimersByTimeAsync(500));
    expect(read).toHaveBeenCalledTimes(2);
    open();
    await act(()=>vi.advanceTimersByTimeAsync(2500));
    expect(read).toHaveBeenCalledTimes(3);
    expect(screen.getByText("Reconnecting to World inventory…")).toBeVisible();
    page.unmount();
    await act(()=>vi.advanceTimersByTimeAsync(8000));
    expect(read).toHaveBeenCalledTimes(3);
  }finally{vi.useRealTimers();read.mockRestore();}
});

it("shows pinned gear immediately and shares one Players read with Attacks and Inventory",async()=>{
  let finish!:(response:Response)=>void;
  const get=vi.mocked(api).mockReset().mockReturnValueOnce(new Promise(resolve=>{finish=resolve;}));
  render(<StrictMode><Inventory {...props} showAttacks/></StrictMode>);
  expect(get).toHaveBeenCalledTimes(1);
  open();
  expect(screen.getByText("Rope")).toBeVisible();
  expect(screen.queryByText("Update item")).toBeNull();
  expect(screen.queryByText("Attack")).toBeNull();
  finish(json(view));
  expect(await screen.findByText("Gem")).toBeVisible();
  expect(screen.queryByText("Rope")).toBeNull();
  expect(get).toHaveBeenCalledTimes(1);
});

it("gives Players the same reconnect schedule and leaves manual recovery available",async()=>{
  const get=vi.mocked(api).mockReset().mockRejectedValue(new TypeError("Failed to fetch"));
  vi.useFakeTimers();
  try{
    render(<Inventory {...props} showAttacks/>);open();
    await act(()=>vi.advanceTimersByTimeAsync(499));
    expect(get).toHaveBeenCalledTimes(1);
    await act(()=>vi.advanceTimersByTimeAsync(2501));
    expect(get).toHaveBeenCalledTimes(3);
    await act(()=>vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByRole("alert")).toHaveTextContent("World items unavailable");
    expect(screen.getByText("Rope")).toBeVisible();
    expect(get).toHaveBeenCalledTimes(4);
  }finally{vi.useRealTimers();}
  get.mockReset().mockResolvedValueOnce(json(view));
  fireEvent.click(screen.getByRole("button",{name:"Retry inventory"}));
  expect(await screen.findByText("Gem")).toBeVisible();
});

it("never retries a dropped observation write",async()=>{
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json(view)).mockRejectedValueOnce(new TypeError("Failed to fetch"));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  fireEvent.click(screen.getByText("Update item"));
  fireEvent.change(screen.getByLabelText("Evidence or GM ruling"),{target:{value:"Checked"}});
  fireEvent.click(screen.getByText("Save observation"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Check");
  expect(get).toHaveBeenCalledTimes(2);
});

it("keeps World items first and folds sheet gear independently without reloading",async()=>{
  const gear={...item,key:"sheet:3:1",source:"sheet",history:[],name:"Dagger",state:"unknown"};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[
    gear,{...item,name:"glowing mushrooms",source:"graph"},{...gear,key:"sheet:3:2"}]}));
  render(<Inventory {...props}/>);open();
  const world=await screen.findByText("World items");
  const sheet=screen.getByText("Sheet gear");
  expect(world.compareDocumentPosition(sheet)&Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  fireEvent.click(screen.getByText("glowing mushrooms"));
  fireEvent.click(sheet);
  for(const dagger of screen.getAllByText("Dagger"))expect(dagger).not.toBeVisible();
  expect(screen.getByText(/Scout possesses/)).toBeVisible();
  fireEvent.click(world);
  fireEvent.click(sheet);
  expect(screen.getByText("glowing mushrooms")).not.toBeVisible();
  expect(screen.getAllByText("Dagger")).toHaveLength(2);
  expect(get).toHaveBeenCalledTimes(1);
});

it("does not reconnect after the character closes Inventory",async()=>{
  let drop!:(error:Error)=>void;
  const get=vi.mocked(api).mockReset().mockReturnValueOnce(new Promise((_,reject)=>{drop=reject;}));
  render(<Inventory {...props}/>);open();
  await screen.findByText("Checking inventory…");
  fireEvent.click(screen.getByText("Inventory"));
  drop(new TypeError("Failed to fetch"));
  await screen.findByText(/World items unavailable/);
  expect(get).toHaveBeenCalledTimes(1);
});

it("keeps possession when recording descriptive light without claiming exposure or active use",async()=>{
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json(view))
    .mockResolvedValueOnce(json({})).mockResolvedValueOnce(json(view));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  fireEvent.click(screen.getByText("Update item"));
  expect(screen.getByLabelText("State")).toHaveValue("possessed");
  fireEvent.click(screen.getByText("+ Add property"));
  fireEvent.click(screen.getByText("Emits light"));
  fireEvent.change(screen.getByLabelText("Radius in feet"),{target:{value:"5"}});
  fireEvent.change(screen.getByLabelText("Evidence or GM ruling"),{target:{value:"Numbing when eaten."}});
  fireEvent.click(screen.getByText("Save observation"));
  await screen.findByText("Observation saved.");
  expect(JSON.parse(String(get.mock.calls[1][2]?.body)).observation).toMatchObject({
    session:7,state:"possessed",quantity:null,light:{feet:5,band:"unknown",exposure:"unknown",magical:null}});
});

it("requires an explicit finesse choice and posts the selected occurrence",async()=>{
  const definitions={blade:{name:"Knife",kind:"attack",abilities:["Strength","Dexterity"],damage:"Piercing"}};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,definitions})).mockResolvedValueOnce(json({})).mockResolvedValueOnce(json(view));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  fireEvent.click(screen.getByText("Update item"));
  fireEvent.click(screen.getByText("Link a rule"));
  fireEvent.change(screen.getByLabelText("Use as"),{target:{value:"blade"}});
  expect(screen.getByLabelText("Ability")).toHaveValue("");
  fireEvent.change(screen.getByLabelText("Ability"),{target:{value:"Dexterity"}});
  fireEvent.change(screen.getByLabelText("Proficient"),{target:{value:"yes"}});
  fireEvent.change(screen.getByLabelText("Evidence or GM ruling"),{target:{value:"Review"}});
  fireEvent.click(screen.getByText("Save observation"));
  await waitFor(()=>expect(get).toHaveBeenCalledTimes(3));
  expect(JSON.parse(String(get.mock.calls[1][2]?.body))).toMatchObject({key:"graph:a",observation:{binding:{definition:"blade",ability:"Dexterity",trained:true,ready:false}}});
});

const readyTurn={round:8,attack:{cost:"Action",spent:false},restore:{cost:"Bonus Action",spent:false}};

it("targets inside a modal over the sheet and uses the exact reviewed stack through damage",async()=>{
  const {ItemAction,ItemHost}=await import("./ItemAction");
  const {TrackerTargets}=await import("../combat/TrackerTargets");
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const bow={...item,key:"bow",name:"Custom crossbow",state:"carried",quantity:1,reviews:[{observation:{binding:{definition:"ranged",ready:true}}}]};
  const stack={...bow,key:"my bolts",name:"Bolt",quantity:4,reviews:[{observation:{binding:{definition:"ammo/ranged",ready:true}}}]};
  const data={...view,item_turn:readyTurn,stock_pin:"p",items:[bow,stack],definitions:{ranged:{name:"Bow",modes:["ranged"],ammo:"Bolt",kind:"attack"}}};
  const actor={id:"a",name:"Scout"};
  const draft={round:8,active_turn_entity_id:"a",entities:[actor,{id:"b",name:"Opponent",ac:12,hp:20}]};
  const send=vi.fn().mockResolvedValueOnce({status:"ask",request:"r1",decision:{kind:"attack",pools:[{dice:1,sides:20}]}})
    .mockResolvedValueOnce({status:"ask",request:"r2",decision:{kind:"damage",pools:[{dice:1,sides:8},{dice:1,sides:4}]}}).mockResolvedValueOnce({status:"saved"});
  const set=vi.fn();
  const node=document.body.appendChild(document.createElement("div"));
  const {unmount}=render(<TrackerTargets.Provider value={{set,sheet:{current:null},host:{current:node}}}>
    <ItemHost.Provider value={{draft,actor,casting:{send}} as unknown as React.ContextType<typeof ItemHost>}>
      <ItemAction view={data as unknown as import("./Inventory").View} item={bow as unknown as import("./Inventory").Entry}/>
    </ItemHost.Provider></TrackerTargets.Provider>);
  fireEvent.click(screen.getByText("Attack"));
  expect(set).not.toHaveBeenCalled();
  expect(screen.getByRole("dialog",{name:"Use Custom crossbow"})).toBeVisible();
  fireEvent.click(screen.getByText("Opponent"));
  fireEvent.click(screen.getByText("Attack options"));
  fireEvent.change(screen.getByLabelText("Distance (ft)"),{target:{value:"120"}});
  fireEvent.click(screen.getByText("Enter roll →"));
  fireEvent.change(await screen.findByLabelText("d20"),{target:{value:"15"}});
  fireEvent.click(screen.getByText("Resolve →"));
  fireEvent.change(await screen.findByLabelText("d8"),{target:{value:"5"}});
  fireEvent.change(screen.getByLabelText("d4"),{target:{value:"1"}});
  fireEvent.click(screen.getByText("Resolve →"));
  await waitFor(()=>expect(send).toHaveBeenCalledTimes(3));
  expect(send.mock.calls[2][0]).toMatchObject({actor:"a",target:"b",item:"bow",ammunition:"my bolts",feet:120,
    answers:[{request:"r1",value:[15]},{request:"r2",value:[5,1]}]});
  unmount();node.remove();
});

const printedWeapon={...item,name:"Crossbow, Light",key:"sheet:3:1",source:"sheet",state:"unknown",history:[],
  weapon:"Light Crossbow",quantity:1,recognition:{attack:"+5 · 1d8+2 Piercing",ammo:"Bolt",
    binding:{definition:"bow",ability:"Dexterity",trained:true,ready:true}}};
const bolts={...printedWeapon,key:"sheet:3:2",name:"Crossbow Bolts",quantity:20,weapon:undefined,recognition:{for_weapons:["bow"]}};
const recognized={...view,item_turn:readyTurn,stock_pin:"p",items:[printedWeapon,bolts],definitions:{bow:{
  kind:"attack",name:"Light Crossbow",modes:["ranged"],ammo:"Bolt",damage:"Piercing",abilities:["Dexterity"]}}};

it("shows the checked printed attack, properties and compatible stack on the shared sheet",async()=>{
  vi.mocked(api).mockReset().mockResolvedValueOnce(json(recognized));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Crossbow, Light"));
  expect(screen.getByText("+5 · 1d8+2 Piercing")).toBeVisible();
  expect(screen.getByText("Crossbow Bolts · 20 left")).toBeVisible();
  expect(screen.getByText(/Ammunition \(Range 80\/320/)).toBeVisible();
  expect(screen.queryByText("Attack")).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:"Update item"}));
  expect(screen.getByLabelText("Use as")).toHaveValue("bow");
  expect(screen.getByLabelText("Proficient")).toHaveValue("yes");
});

it.each([20,null])("targets with automatic equipment and %s known bolts",async quantity=>{
  const {ItemAction,ItemHost}=await import("./ItemAction");
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const send=vi.fn().mockResolvedValue({status:"saved"});
  const actor={id:"a",name:"Scout"};
  const data={...recognized,items:[printedWeapon,{...bolts,quantity}]};
  const body=(id:string)=>{
    const draft={round:8,active_turn_entity_id:id,entities:[actor,{id:"b",name:"Target",ac:12,hp:10}]};
    return <ItemHost.Provider value={{actor,draft,casting:{send}} as unknown as React.ContextType<typeof ItemHost>}>
      <ItemAction view={data as unknown as import("./Inventory").View} item={printedWeapon as unknown as import("./Inventory").Entry}/>
    </ItemHost.Provider>;
  };
  const r=render(body("b"));
  expect(screen.getByText("Attack")).toBeDisabled();
  r.rerender(body("a"));
  fireEvent.click(screen.getByText("Attack"));
  fireEvent.click(screen.getByText("Target"));
  expect(screen.queryByLabelText(/hands/i)).toBeNull();
  expect(screen.getByLabelText("Distance (ft)")).not.toBeVisible();
  if(quantity===null)fireEvent.change(screen.getByLabelText(/How many Crossbow Bolts/),{target:{value:"7"}});
  else expect(screen.queryByLabelText(/How many/)).toBeNull();
  fireEvent.click(screen.getByText("Enter roll →"));
  await waitFor(()=>expect(send).toHaveBeenCalledOnce());
  expect(send.mock.calls[0][0].feet).toBeUndefined();
  expect(send.mock.calls[0][0].hands).toBeUndefined();
  expect(send.mock.calls[0][0]).toMatchObject({opening:quantity===null?7:undefined,item:printedWeapon.key,ammunition:bolts.key,target:"b"});
});

it("does not retry a stale setup after switching ammunition and targets",async()=>{
  const {ItemAction,ItemHost}=await import("./ItemAction");
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const actor={id:"a",name:"Scout"};
  const draft={round:8,active_turn_entity_id:"a",entities:[actor,{id:"b",name:"First",ac:12,hp:10},{id:"c",name:"Second",ac:12,hp:12}]};
  const send=vi.fn().mockRejectedValueOnce(Error("Check hands")).mockResolvedValue({status:"saved"});
  const data={...recognized,items:[printedWeapon,bolts,{...bolts,key:"other",quantity:null}]};
  render(<ItemHost.Provider value={{actor,draft,casting:{send}} as unknown as React.ContextType<typeof ItemHost>}>
    <ItemAction view={data as unknown as import("./Inventory").View} item={printedWeapon as unknown as import("./Inventory").Entry}/>
  </ItemHost.Provider>);
  fireEvent.click(screen.getByText("Attack"));
  fireEvent.click(screen.getByText("First"));
  fireEvent.change(screen.getByLabelText("Ammunition"),{target:{value:"other"}});
  fireEvent.change(screen.getByLabelText(/How many/),{target:{value:"4"}});
  fireEvent.click(screen.getByText("Enter roll →"));
  expect(await screen.findByText("Check hands")).toHaveFocus();
  fireEvent.click(screen.getByText("Second"));
  fireEvent.change(screen.getByLabelText("Ammunition"),{target:{value:bolts.key}});
  expect(screen.queryByText("Retry")).toBeNull();
  expect(screen.queryByLabelText(/How many/)).toBeNull();
  fireEvent.click(screen.getByText("Enter roll →"));
  await waitFor(()=>expect(send).toHaveBeenCalledTimes(2));
  expect(send.mock.calls[1][0]).toMatchObject({target:"c",ammunition:bolts.key,opening:undefined});
});

it("retains the unique inferred ammunition rule when correcting the printed count",async()=>{
  const definitions={...recognized.definitions,"ammo/bow":{kind:"ammo",name:"Bolt · Light Crossbow"}};
  vi.mocked(api).mockReset().mockResolvedValueOnce(json({...recognized,definitions}));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Crossbow Bolts"));
  fireEvent.click(screen.getByRole("button",{name:"Update item"}));
  expect(screen.getByLabelText("Use as")).toHaveValue("ammo/bow");
  expect(screen.getByLabelText("Count")).toHaveValue(20);
  expect(screen.getByLabelText("State")).toHaveValue("carried");
  expect(screen.getByLabelText("Ready in Combat")).toBeChecked();
});

it("shares one read across Attacks and Inventory, keeping the weapon and enemy choice through rolls",async()=>{
  const {ItemHost}=await import("./ItemAction");
  const combat=await import("../combat/combatApi");
  const {StrictMode}=await import("react");
  const saved={encounter_id:"fight",world_id:"test",revision:290,placement:{campaign:"b",session:32}} as Parameters<typeof combat.readEncounterInventory>[0];
  const weapon={...printedWeapon,recognition:{...printedWeapon.recognition,attack:"+4 · 1d8+1 Piercing",can_count_ammo:true}};
  const data={...recognized,definitions:{bow:{...recognized.definitions.bow,grip:2}},items:[weapon],campaign:"b",session:32,encounter_id:"fight",revision:290,can_review:false};
  const read=vi.spyOn(combat,"readEncounterInventory").mockResolvedValue(data as unknown as import("./Inventory").View);
  const actor={id:"a",name:"Scout",team:"pc"};
  const draft={round:8,active_turn_entity_id:"a",entities:[actor,{id:"friend",name:"Bard",hp:10,team:"pc"},
    {id:"x",name:"Unknown",hp:8,team:"enemy",ac:"varies"},{id:"y",name:"Zero",hp:7,team:"enemy",ac:0},
    {id:"b",name:"Hybrid",hp:10,team:"enemy",ac:13},{id:"gone",name:"Defeated",hp:2,team:"enemy",defeated:true}]};
  const send=vi.fn().mockResolvedValueOnce({status:"ask",request:"r1",decision:{kind:"attack",pools:[{dice:1,sides:20}]}});
  const record={...props.record,sheet:{...props.record.sheet,inventory:weapon.name,attacks:weapon.name+" · "+weapon.recognition.attack+"\nUnarmed Strike"}};
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  render(<StrictMode><EncounterInventory.Provider value={{saved}}><ItemHost.Provider
    value={{draft,actor,casting:{send}} as unknown as React.ContextType<typeof ItemHost>}>
    <Inventory {...props} record={record} showAttacks/>
  </ItemHost.Provider></EncounterInventory.Provider></StrictMode>);
  const attacks=within(screen.getByText("Attacks").parentElement!);
  const trigger=await attacks.findByRole("button",{name:"Attack"});
  expect(attacks.getByText("Unarmed Strike")).toBeVisible();
  open();
  fireEvent.click(await screen.findByRole("button",{name:/1 × Crossbow, Light Sheet/}));
  expect(screen.getAllByRole("button",{name:"Attack"})).toHaveLength(2);
  expect(read).toHaveBeenCalledTimes(1);
  fireEvent.click(trigger);
  const dialog=within(screen.getByRole("dialog",{name:"Use Crossbow, Light"}));
  expect(dialog.getByText("Enemies · 3")).toBeVisible();
  expect(dialog.getByRole("button",{name:/Unknown Needs AC/})).toBeDisabled();
  expect(dialog.getByRole("button",{name:/Zero Needs AC/})).toBeDisabled();
  expect(dialog.getByText("Bard")).not.toBeVisible();
  expect(dialog.queryByText("Defeated")).toBeNull();
  fireEvent.click(dialog.getByText("Hybrid"));
  expect(dialog.queryByLabelText(/hands/i)).toBeNull();
  expect(dialog.getByLabelText("Distance (ft)")).not.toBeVisible();
  fireEvent.change(dialog.getByLabelText(/Record bolt count/),{target:{value:"7"}});
  fireEvent.click(dialog.getByText("Enter roll →"));
  await dialog.findByLabelText("d20");
  expect(dialog.getByText("+4 · 1d8+1 Piercing")).toBeVisible();
  expect(dialog.getByText(/80\/320/)).toBeVisible();
  expect(send.mock.calls[0][0]).toMatchObject({target:"b",opening:7,record_ammo:true});
  expect(read).toHaveBeenCalledTimes(1);
  read.mockRestore();
});

it.each([
  ["Attack","melee",undefined],
  ["Throw","thrown",1],
  ["Throw","thrown",3],
] as const)("uses the selected dagger for %s (%s, opening %s)",async(label,mode,opening)=>{
  const {ItemAction,ItemHost}=await import("./ItemAction");
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const actor={id:"a",name:"Scout",team:"pc"};
  const draft={round:8,active_turn_entity_id:"a",entities:[actor,{id:"b",team:"enemy",name:"Target",ac:12,hp:10}]};
  const send=vi.fn().mockResolvedValue({status:"ask",request:"r1",decision:{kind:"attack",pools:[{dice:1,sides:20}]}});
  const dagger={...printedWeapon,name:"Dagger",quantity:null,recognition:{binding:{definition:"blade",ready:true}}};
  const data={...recognized,items:[dagger,{...dagger,key:"second"}],definitions:{blade:{
    kind:"attack",name:"Dagger",modes:["melee","thrown"],grip:1,damage:"Piercing"}}};
  render(<ItemHost.Provider value={{draft,actor,casting:{send}} as unknown as React.ContextType<typeof ItemHost>}>
    <ItemAction view={data as unknown as import("./Inventory").View} item={data.items[1] as unknown as import("./Inventory").Entry}/>
  </ItemHost.Provider>);
  fireEvent.click(screen.getByText(label));
  fireEvent.click(screen.getByText("Target"));
  expect(screen.queryByLabelText(/hands|how many/i)).toBeNull();
  for(const input of screen.getAllByRole("spinbutton"))expect(input).not.toBeVisible();
  if(opening===3){
    fireEvent.click(screen.getByText("Attack options"));
    fireEvent.change(screen.getByLabelText("Stack size"),{target:{value:"3"}});
  }
  fireEvent.click(screen.getByText("Enter roll →"));
  expect(await screen.findByLabelText("d20")).toBeVisible();
  expect(send.mock.calls[0][0]).toMatchObject({target:"b",item:"second",mode,opening});
});

it("shows separate costs in Combat and blocks spent actions before targeting from either section",async()=>{
  const {ItemHost}=await import("./ItemAction");
  const combat=await import("../combat/combatApi");
  const saved={encounter_id:"fight",world_id:"test",revision:290,placement:{campaign:"b",session:32}} as Parameters<typeof combat.readEncounterInventory>[0];
  const weapon={...printedWeapon,name:"Dagger",recognition:{binding:{definition:"blade",ready:true}}};
  const potion={...weapon,name:"Potion",key:"p",recognition:{binding:{definition:"dose",ready:true}}};
  const data={...recognized,definitions:{
    blade:{kind:"attack",name:"Dagger",modes:["melee","thrown"]},
    dose:{kind:"restore",name:"Potion of Healing"}},
    items:[weapon,potion],campaign:"b",session:32,encounter_id:"fight",can_review:false};
  const read=vi.spyOn(combat,"readEncounterInventory");
  function sheet(revision:number,turn:typeof readyTurn){
    const actor={id:"a",name:"Scout"};
    const draft={active_turn_entity_id:"a",round:turn.round,entities:[actor]};
    read.mockResolvedValueOnce({...data,revision,item_turn:turn} as unknown as import("./Inventory").View);
    return <EncounterInventory.Provider value={{saved:{...saved,revision}}}>
      <ItemHost.Provider value={{actor,draft,casting:{send}} as unknown as React.ContextType<typeof ItemHost>}>
        <Inventory {...props} showAttacks/>
      </ItemHost.Provider>
    </EncounterInventory.Provider>;
  }
  const send=vi.fn();
  try{
    const page=render(sheet(290,{...readyTurn,attack:{cost:"Action",spent:true}}));
    const nav=within(screen.getByRole("navigation"));
    expect(await nav.findByText("Action spent")).toBeVisible();
    expect(nav.getByText("Bonus Action ready")).toBeVisible();
    open();
    fireEvent.click(screen.getByRole("button",{name:/Dagger Sheet/}));
    fireEvent.click(screen.getByRole("button",{name:/Potion Sheet/}));
    expect(screen.getByText("Action spent · Round 8")).toBeVisible();
    const blocked=screen.getAllByRole("button",{name:/^(Attack|Throw)$/});
    expect(blocked).toHaveLength(4);
    for(const button of blocked){
      expect(button).toBeDisabled();
      fireEvent.click(button);
    }
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(send).not.toHaveBeenCalled();
    expect(screen.getByText("Drink")).toBeEnabled();
    page.rerender(sheet(291,{...readyTurn,restore:{cost:"Bonus Action",spent:true}}));
    expect(await nav.findByText("Action ready")).toBeVisible();
    expect(nav.getByText("Bonus Action spent")).toBeVisible();
    expect(screen.getByRole("button",{name:"Attack"})).toBeEnabled();
    open();
    fireEvent.click(screen.getByRole("button",{name:/Potion Sheet/}));
    for(const label of ["Drink","Administer"])expect(screen.getByText(label)).toBeDisabled();
    page.rerender(sheet(292,{...readyTurn,round:9}));
    expect(await nav.findByText("Items · R9")).toBeVisible();
    expect(nav.queryByText(/spent/)).toBeNull();
    expect(screen.getByText("Weapons · 1 Action")).toBeVisible();
    open();
    fireEvent.click(screen.getByRole("button",{name:/Potion Sheet/}));
    expect(screen.getByText("1 Bonus Action")).toBeVisible();
    expect(screen.getByText("Drink")).toBeEnabled();
    expect(screen.getByText("Administer")).toBeEnabled();
    expect(read).toHaveBeenCalledTimes(3);
  }finally{read.mockRestore()}
});

it.each([["action","Action"],["bonus","Bonus"],["response","Reaction"]] as const)(
  "restores a spent %s directly, without typing a reason or silently swallowing conflicts",async(key,label)=>{
    const {AllowanceBar}=await import("./AllowanceBar");
    const send=vi.fn().mockRejectedValueOnce(Error("Refresh this turn.")).mockResolvedValue({status:"saved"});
    render(<AllowanceBar actor="a" casting={{key:"v2",send}} value={{active:key!=="response",replay:false,hold:null,
      paid:null,magic:null,attacks:0,locked:[],rulings:[],balances:[{key,label,left:0}]}}/>);
    const spent=screen.getByRole("button",{name:label+" spent"});
    fireEvent.click(spent);
    expect(spent).toBeDisabled();
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(await screen.findByRole("alert")).toHaveTextContent("Refresh this turn.");
    fireEvent.click(spent);
    await waitFor(()=>expect(spent).toBeEnabled());
    expect(send).toHaveBeenCalledTimes(2);
    expect(send).toHaveBeenLastCalledWith({actor:"a",adjust:key,reason:"GM reset",spend:false,cast:expect.any(String)});
    expect(screen.queryByRole("alert")).toBeNull();
  });

it("offers a recorded ruling for a reaction off turn, without opening targets",async()=>{
  const {AllowanceBar}=await import("./AllowanceBar");
  const send=vi.fn().mockResolvedValue({status:"saved"});
  render(<AllowanceBar actor="a" casting={{key:"v2",send}} value={{active:false,replay:false,hold:null,
    paid:"Off turn",magic:"Off turn",attacks:0,locked:[],rulings:[],balances:[
      {key:"action",label:"Action",left:1},{key:"response",label:"Reaction",left:1}]}}/>);
  expect(screen.getByRole("button",{name:/Action —/})).toBeDisabled();
  fireEvent.click(screen.getByRole("button",{name:"Reaction ready"}));
  expect(screen.getByText("Record use")).toBeDisabled();
  fireEvent.change(screen.getByLabelText("GM ruling · Reaction"),{target:{value:"Opportunity attack"}});
  fireEvent.click(screen.getByText("Record use"));
  await waitFor(()=>expect(send).toHaveBeenCalledWith({actor:"a",adjust:"response",reason:"Opportunity attack",spend:true,cast:expect.any(String)}));
  expect(screen.queryByRole("dialog")).toBeNull();
});

it("keeps staged slot management when an Action is spent without offering targets",async()=>{
  const {StagedCast}=await import("../combat/StagedCast");
  const actor={id:"a",name:"Scout",player_sheet:{native_world_id:"n",pc_id:"p"}};
  const spend=vi.fn().mockResolvedValue(undefined);
  const data={actor,draft:{entities:[actor]},close:vi.fn(),dismiss:vi.fn(),spend,
    card:{name:"Sleep",version:"r",remaining:1,sequence:2,pool:{id:"pact",label:"Pact",capacity:2,level:3,refresh:"Rest"}}};
  render(<StagedCast {...data as unknown as ComponentProps<typeof StagedCast>} hold="Action spent this turn."/>);
  expect(screen.queryByText("Choose targets")).toBeNull();
  expect(screen.queryByText(/Cast · Level/)).toBeNull();
  fireEvent.click(screen.getByText("Manage slots"));
  fireEvent.click(screen.getByText("Rest · Restore 2"));
  expect(spend).toHaveBeenCalledWith(data.draft,expect.objectContaining({pools:[expect.objectContaining({operation:"rest"})]}),false);
});

const leader={id:"leader",name:"Leader",team:"pc",hp:30};
const responder={id:"friend",name:"Scout",team:"pc",hp:21};
const opposition={id:"foe",name:"Enemy",team:"enemy",hp:11,ac:14};
const commandDraft={round:8,active_turn_entity_id:leader.id,entities:[leader,responder,opposition]};
const weaponView={...recognized,item_turn:{...readyTurn,attack:{cost:"Action",spent:true}},
  rider:"Extra damage",riderWeapons:["bow"]};
const command={grant:"opaque",name:"Direct Strike",signal:["see","hear"],resource:{capacity:4,units:1,sides:8},
  remaining:4,choices:[{actor:"friend"},{actor:"foe",hold:"Reaction spent"}]};
async function openOffer(g:object,send=vi.fn()){
  const {ImmediateActions}=await import("./Immediate");
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const directions=vi.fn(async(_id:string,to?:string)=>to?{status:"loadout",view:weaponView}:{status:"directions",grants:[g]});
  const context={actor:leader,draft:commandDraft,casting:{key:"r2",send,directions}};
  await act(async()=>{render(<ImmediateActions {...context as unknown as ComponentProps<typeof ImmediateActions>}/>)});
  return {directions,send};
}
it.each([true,false])("uses scoped off-turn equipment and optional damage with a paid die %s",async(paid)=>{
  const {send,directions}=await openOffer(paid?command:{...command,remaining:null,resource:null,signal:null,advantage:true,action:"Bonus Action"});
  send.mockResolvedValue({status:"ask",request:"r",decision:{kind:"attack",pools:[{dice:paid?1:2,sides:20}]}});
  fireEvent.click(await screen.findByText("Direct"));
  expect(screen.getByText("Reaction spent").closest("button")).toBeDisabled();
  fireEvent.click(screen.getByText("Scout"));
  expect(screen.queryByLabelText(/Dice left/)).toBeNull();
  if(paid)fireEvent.click(screen.getByText("Hears Leader"));
  fireEvent.click(await screen.findByText("Attack"));
  expect(screen.getByText("Scout · Reaction"+(paid?"":" · Advantage"))).toBeVisible();
  fireEvent.click(screen.getByText("Enemy"));
  fireEvent.click(screen.getByLabelText("Extra damage"));
  expect(screen.getByLabelText(/Ally within/).hasAttribute("required")).toBe(paid);
  fireEvent.change(screen.getByLabelText(/Ally within/),{target:{value:"leader"}});
  fireEvent.click(screen.getByText("Enter roll →"));
  expect(await screen.findAllByLabelText("d20")).toHaveLength(paid?1:2);
  expect(directions).toHaveBeenLastCalledWith("leader","friend");
  expect(send).toHaveBeenCalledWith(expect.objectContaining({actor:"friend",target:"foe",item:printedWeapon.key,
    ammunition:bolts.key,direction:{grant:"opaque",owner:"leader",signal:paid?"hear":undefined,
      optional:true,nearby:"leader"}}));
});
it("distinguishes dismissing, declining and retrying the same offer",async()=>{
  const {send}=await openOffer({...command,remaining:2});
  send.mockRejectedValueOnce(Error("Lost response")).mockResolvedValue({status:"saved"});
  fireEvent.click(await screen.findByText("Direct"));
  fireEvent.click(screen.getByLabelText("Cancel direction"));
  expect(send).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Direct"));
  fireEvent.click(screen.getByText("Scout"));
  fireEvent.click(screen.getByText("Sees Leader"));
  fireEvent.click(await screen.findByText("Decline"));
  fireEvent.click(await screen.findByText("Retry decline"));
  expect(send.mock.calls[1][0]).toEqual(send.mock.calls[0][0]);
  expect(send.mock.calls[0][0]).toMatchObject({actor:"friend",decline:true,direction:{grant:"opaque",signal:"see"}});
  await waitFor(()=>expect(screen.queryByRole("dialog")).toBeNull());
});
it("explains off-turn holds in the sheet",async()=>{
  await openOffer({...command,hold:"Available on their turn"});
  expect(await screen.findByText("Available on their turn")).toBeVisible();
  expect(screen.queryByText("Direct")).toBeNull();
});

it.each([true,false])("resolves a provisional miss inside the item dialog (spend %s)",async spend=>{
  const {ItemAction,ItemHost}=await import("./ItemAction");
  HTMLDialogElement.prototype.showModal=function(){this.open=true};
  HTMLDialogElement.prototype.close=function(){this.open=false};
  const send=vi.fn()
    .mockResolvedValueOnce({status:"ask",request:"hit",decision:{kind:"attack",pools:[{dice:1,sides:20}]}})
    .mockResolvedValueOnce({status:"ask",request:"miss",decision:{kind:"intervention",name:"Precision Attack",total:14,ac:17,needed:3,sides:8,capacity:4,remaining:4}})
    .mockRejectedValueOnce(Error("Interrupted"))
    .mockResolvedValueOnce(spend?{status:"ask",request:"damage",decision:{kind:"damage",pools:[{dice:1,sides:8}],adjustment:{name:"Precision Attack",total:19,ac:17}}}:{status:"saved"});
  const actor={id:"a",name:"Scout"};
  const draft={round:8,active_turn_entity_id:"a",entities:[actor,{id:"b",name:"Target",ac:17,hp:10}]};
  render(<ItemHost.Provider value={{actor,draft,casting:{send}} as unknown as React.ContextType<typeof ItemHost>}>
    <ItemAction view={recognized as unknown as import("./Inventory").View} item={printedWeapon as unknown as import("./Inventory").Entry}/>
  </ItemHost.Provider>);
  for(const name of ["Attack","Target","Enter roll →"])fireEvent.click(screen.getByText(name));
  fireEvent.change(await screen.findByLabelText("d20"),{target:{value:"7"}});
  fireEvent.click(screen.getByText("Resolve →"));
  expect(await screen.findByText("Miss by 3")).toBeVisible();
  if(spend){
    expect(screen.queryByLabelText(/Dice left/)).toBeNull();
    fireEvent.change(screen.getByLabelText("d8 roll"),{target:{value:"5"}});
  }
  fireEvent.click(screen.getByText(spend?"Use Precision Attack":"Accept miss"));
  fireEvent.click(await screen.findByText("Retry"));
  await waitFor(()=>expect(send).toHaveBeenCalledTimes(4));
  expect(send.mock.calls[3][0]).toEqual(send.mock.calls[2][0]);
  expect(send.mock.calls[3][0].answers).toEqual([{request:"hit",value:[7]},{request:"miss",value:spend?[1,5]:[0]}]);
  if(spend)expect(await screen.findByText(/Hit 19 vs AC 17/)).toBeVisible();
});

it("withholds opportunity and readied weapon use after spending a reaction",async()=>{
  const {ItemAction,ItemHost}=await import("./ItemAction");
  const actor={id:"a",name:"Scout",team:"pc"};
  const draft={round:8,active_turn_entity_id:"b",entities:[actor],
    effects:{cursor:1,processed:1,active:[{source_id:"a",standard:{choice:"weapon"}}]}};
  const dagger={...printedWeapon,name:"Dagger",recognition:{binding:{definition:"blade",ready:true}}};
  const data={...recognized,items:[dagger],definitions:{blade:{kind:"attack",name:"Dagger",modes:["melee"]}},
    economy:{balances:[{key:"response",left:0}],locked:[]}};
  render(<ItemHost.Provider value={{draft,actor,casting:{send:vi.fn(),standard:vi.fn()}} as unknown as React.ContextType<typeof ItemHost>}>
    <ItemAction view={data as unknown as import("./Inventory").View} item={dagger as unknown as import("./Inventory").Entry}/>
  </ItemHost.Provider>);
  expect(screen.getByText("Opportunity")).toBeDisabled();
  expect(screen.getByText("React")).toBeDisabled();
});

it("uses one turn read before slow inventory, discards stale choices and falls back if verification fails",async()=>{
  const {ItemHost}=await import("./ItemAction");
  const combat=await import("../combat/combatApi");
  const inventory=vi.spyOn(combat,"readEncounterInventory").mockReturnValue(new Promise(()=>{}));
  const menu={status:"standard",roots:["Dash"],forms:{extend:{root:"Dash",label:"Dash",operation:"ordinary",skills:[],hold:null}},
    movement:{speed:30,extra:0,used:0},grants:[]};
  const standard=vi.fn().mockResolvedValue(menu);
  const directions=vi.fn().mockResolvedValueOnce({status:"directions",menu,grants:[command],economy:{
    active:true,balances:[{key:"action",label:"Action",left:1}],rulings:[]}})
    .mockRejectedValueOnce(Error("Feature unavailable"));
  function sheet(revision:number){
    const saved={encounter_id:"fight",world_id:"test",revision,placement:{campaign:"a",session:3}} as Parameters<typeof combat.readEncounterInventory>[0];
    const host={actor:{id:"a",hp:12},draft:{},casting:{key:String(revision),standard,directions,send:vi.fn()}};
    return <StrictMode><EncounterInventory.Provider value={{saved}}>
      <ItemHost.Provider value={host as unknown as React.ContextType<typeof ItemHost>}>
        <Inventory {...props} showAttacks/>
      </ItemHost.Provider>
    </EncounterInventory.Provider></StrictMode>;
  }
  try{
    const page=render(sheet(2));
    fireEvent.click(screen.getByText("Standard actions"));
    await screen.findByRole("button",{name:"Action ready"});
    expect(screen.getByText("Checking equipment…")).toBeVisible();
    const abilities=await screen.findByText("Abilities · 1");
    expect(screen.getByRole("button",{name:"Direct"})).not.toBeVisible();
    fireEvent.click(abilities);
    expect(await screen.findByRole("button",{name:"Direct"})).toBeVisible();
    expect(await screen.findByRole("button",{name:"Dash"})).toBeVisible();
    expect(standard).not.toHaveBeenCalled();
    expect(directions).toHaveBeenCalledTimes(1);
    page.rerender(sheet(3));
    expect(screen.queryByRole("button",{name:"Action ready"})).toBeNull();
    fireEvent.click(screen.getByText("Standard actions"));
    expect(await screen.findByRole("button",{name:"Dash"})).toBeVisible();
    expect(standard).toHaveBeenCalledTimes(1);
    expect(directions).toHaveBeenCalledTimes(2);
    expect(screen.queryByText("Abilities · 1")).toBeNull();
    expect(screen.queryByRole("button",{name:"Direct"})).toBeNull();
    const check=await screen.findByText("Check abilities");
    fireEvent.click(check);
    let finish!:(value:unknown)=>void;
    directions.mockReturnValueOnce(new Promise(resolve=>{finish=resolve}));
    fireEvent.click(screen.getByRole("button",{name:"Retry"}));
    expect(await screen.findByText("Checking abilities…")).toBeVisible();
    expect(check).toHaveFocus();
    finish({status:"directions",grants:[command],menu});
    expect(await screen.findByRole("button",{name:"Direct"})).toBeVisible();
    expect(check).toHaveFocus();
  }finally{inventory.mockRestore()}
});

it("keeps the turn row and inventory commands in place without reading the previous turn",async()=>{
  const {ItemHost}=await import("./ItemAction");
  const combat=await import("../combat/combatApi");
  const read=vi.spyOn(combat,"readEncounterInventory").mockReturnValue(new Promise(()=>{}));
  const directions=vi.fn().mockReturnValue(new Promise(()=>{}));
  const effects={cursor:2,processed:4,retcon:undefined as string|undefined};
  const host={actor:{id:"a",hp:12},draft:{effects},casting:{key:"a",directions,standard:vi.fn(),allowances:vi.fn()}};
  const sheet=(turnPending:boolean)=>{
    const saved={encounter_id:"fight",world_id:"test",revision:turnPending?1:2,placement:{campaign:"a",session:3}} as Parameters<typeof combat.readEncounterInventory>[0];
    return <EncounterInventory.Provider value={{saved}}><ItemHost.Provider value={host as unknown as React.ContextType<typeof ItemHost>}>
      <Inventory {...props} turnPending={turnPending} showAttacks/>
    </ItemHost.Provider></EncounterInventory.Provider>;
  };
  try{
    const page=render(sheet(true));
    const nav=within(screen.getByRole("navigation"));
    expect(nav.getByRole("status")).toHaveTextContent("Waiting for the turn to save");
    expect(nav.getByText("Unlock this turn to make changes.")).toBeVisible();
    expect(nav.getByRole("button",{name:"Refresh inventory"})).toBeDisabled();
    expect(screen.getByText("Standard actions")).toBeVisible();
    expect(read).not.toHaveBeenCalled();
    expect(directions).not.toHaveBeenCalled();
    page.rerender(sheet(false));
    expect(nav.getByRole("status")).toHaveTextContent("Checking turn");
    expect(nav.getByText("Unlock this turn to make changes.")).toBeVisible();
    effects.retcon="recorded-turn";
    page.rerender(sheet(false));
    expect(nav.queryByText("Unlock this turn to make changes.")).toBeNull();
    expect(nav.queryByRole("button",{name:"Action ready"})).toBeNull();
    await waitFor(()=>expect(read).toHaveBeenCalledTimes(1));
    expect(read.mock.calls[0][0].revision).toBe(2);
    expect(directions).toHaveBeenCalledTimes(1);
  }finally{read.mockRestore()}
});

it("keeps save feedback outside the layout in prepared encounters without turn balances",async()=>{
  const combat=await import("../combat/combatApi");
  const read=vi.spyOn(combat,"readEncounterInventory").mockReturnValue(new Promise(()=>{}));
  const saved={encounter_id:"fight",world_id:"test",revision:2,placement:{campaign:"a",session:3}} as Parameters<typeof combat.readEncounterInventory>[0];
  const sheet=(turnPending:boolean)=><EncounterInventory.Provider value={{saved}}>
    <Inventory {...props} turnPending={turnPending} showAttacks/>
  </EncounterInventory.Provider>;
  try{
    const page=render(sheet(true));
    expect(screen.getByText("Waiting for the turn to save…")).toHaveClass("sr-only");
    expect(page.container.querySelector(".turn-balances")).toBeNull();
    page.rerender(sheet(false));
    await waitFor(()=>expect(read).toHaveBeenCalledOnce());
    expect(page.container.querySelector(".turn-balances")).toBeNull();
  }finally{read.mockRestore()}
});

it("adds controls to exact printed rows without sorting, conflating duplicates or moving focus",async()=>{
  const {ItemHost}=await import("./ItemAction");
  const combat=await import("../combat/combatApi");
  const actor={id:"a",name:"Scout",team:"pc"};
  const draft={round:8,active_turn_entity_id:"a",entities:[actor]};
  const saved={encounter_id:"fight",world_id:"test",revision:290,placement:{campaign:"a",session:3}} as Parameters<typeof combat.readEncounterInventory>[0];
  const record={...props.record,sheet:{...props.record.sheet,attacks:"Unarmed Strike\nCrossbow, Light · +5 · 1d8+2 Piercing\nCrossbow, Light · +9 · 1d8+6 Piercing"}};
  const data={...recognized,campaign:"a",session:3,encounter_id:"fight",revision:290,can_review:false,
    items:[printedWeapon,bolts,{...printedWeapon,key:"sheet:3:9"}]};
  let finish!:(view:import("./Inventory").View)=>void;
  const read=vi.spyOn(combat,"readEncounterInventory").mockReturnValue(new Promise(resolve=>{finish=resolve;}));
  try{
    const page=render(<EncounterInventory.Provider value={{saved}}><ItemHost.Provider
      value={{draft,actor,casting:{send:vi.fn()}} as unknown as React.ContextType<typeof ItemHost>}>
      <Inventory {...props} record={record} showAttacks/>
    </ItemHost.Provider></EncounterInventory.Provider>);
    const before=Array.from(page.container.querySelectorAll(".printed-strike"));
    expect(before).toHaveLength(3);
    expect(before[0]).toHaveTextContent("Unarmed Strike");
    screen.getByText("Inventory").focus();
    expect(screen.queryByRole("button",{name:"Attack"})).toBeNull();
    finish(data as unknown as import("./Inventory").View);
    const attack=await screen.findByRole("button",{name:"Attack"});
    expect(screen.getByText("Inventory")).toHaveFocus();
    expect(before[1]).toContainElement(attack);
    expect(before[2]).toHaveTextContent("+9 · 1d8+6 Piercing");
    expect(before[2]).not.toContainElement(attack);
    fireEvent.click(screen.getByRole("button",{name:"+ 1 weapon"}));
    expect(screen.getAllByRole("button",{name:"Attack"})).toHaveLength(2);
    expect(read).toHaveBeenCalledOnce();
  }finally{read.mockRestore()}
});

it("keeps inspected Combat gear in printed order and in focus when World items arrive",async()=>{
  const combat=await import("../combat/combatApi");
  const saved={encounter_id:"fight",world_id:"test",revision:9,placement:{campaign:"a",session:3}} as Parameters<typeof combat.readEncounterInventory>[0];
  let done!:(v:Awaited<ReturnType<typeof combat.readEncounterInventory>>)=>void;
  const read=vi.spyOn(combat,"readEncounterInventory").mockReturnValue(new Promise(resolve=>{done=resolve}));
  const gear={...item,key:"sheet:3:1",name:"Rope",history:[],source:"sheet",state:"unknown",reviews:[]};
  try{
    render(<EncounterInventory.Provider value={{saved}}>
      <Inventory {...props} record={{...props.record,sheet:{...props.record.sheet,inventory:"Rope\nBag"}}} showAttacks/>
    </EncounterInventory.Provider>);
    open();
    const world=await screen.findByText("World items");
    const rope=screen.getByRole("button",{name:/Rope/});
    const bag=screen.getByRole("button",{name:/Bag/});
    expect(rope.compareDocumentPosition(bag)&Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    rope.focus();
    fireEvent.click(rope);
    await act(async()=>done({...view,session:3,encounter_id:"fight",revision:9,can_review:false,
      items:[item,{...gear,key:"sheet:3:2",name:"Bag"},gear]} as Parameters<typeof done>[0]));
    expect(screen.getByText("World items")).toBe(world);
    expect(screen.getByText("Gem")).not.toBeVisible();
    expect(rope).toHaveFocus();
    expect(rope).toHaveAttribute("aria-expanded","true");
    expect(screen.getByRole("button",{name:/Rope/})).toBe(rope);
    expect(screen.getByRole("button",{name:/Bag/})).toBe(bag);
    expect(rope.compareDocumentPosition(bag)&Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    fireEvent.click(world);
    expect(screen.getByText("Gem")).toBeVisible();
    expect(read).toHaveBeenCalledTimes(1);
  }finally{read.mockRestore()}
});

it("retains an expanded World group on refresh after a normal Combat open",async()=>{
  const combat=await import("../combat/combatApi");
  const saved={encounter_id:"fight",world_id:"test",revision:9,placement:{campaign:"a",session:3}} as Parameters<typeof combat.readEncounterInventory>[0];
  const result={...view,session:3,encounter_id:"fight",revision:9,can_review:false};
  const read=vi.spyOn(combat,"readEncounterInventory").mockResolvedValueOnce(result)
    .mockResolvedValueOnce({...result,items:[{...item,name:"Ruby"}]});
  try{
    render(<EncounterInventory.Provider value={{saved}}><Inventory {...props} showAttacks/></EncounterInventory.Provider>);
    await screen.findByText("Gem");
    open();
    expect(screen.getByText("Gem")).toBeVisible();
    const world=screen.getByText("World items");
    fireEvent.click(screen.getByRole("button",{name:"Refresh inventory"}));
    expect(await screen.findByText("Ruby")).toBeVisible();
    expect(screen.getByText("World items")).toBe(world);
  }finally{read.mockRestore()}
});

it("keeps the recorded lock notice when the fallback balance check fails",async()=>{
  const {ItemHost}=await import("./ItemAction");
  const host={actor:{id:"a"},draft:{effects:{cursor:1,processed:2}},
    casting:{key:"a",allowances:vi.fn().mockRejectedValue(Error("Offline"))}};
  render(<EncounterInventory.Provider value={{saved:null}}>
    <ItemHost.Provider value={host as unknown as React.ContextType<typeof ItemHost>}>
      <Inventory {...props} showAttacks/>
    </ItemHost.Provider>
  </EncounterInventory.Provider>);
  expect(await screen.findByText("Reopen sheet to check turn")).toBeVisible();
  expect(screen.getByText("Unlock this turn to make changes.")).toBeVisible();
  expect(screen.queryByRole("button",{name:"Action ready"})).toBeNull();
});
it("selects a single cited copy on demand and keeps it separate from action bindings",async()=>{
  const target={...item,source:"graph"};
  const choice={title:"Borrowed Lamp",pdf_page:8,requirement:"required",evidence:"a".repeat(64)};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[target]}))
    .mockResolvedValueOnce(json({lamp:choice})).mockResolvedValueOnce(json({}))
    .mockResolvedValueOnce(json({...view,items:[{...target,quantity:1,reference:{...choice,source:"lamp"}}]}));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  fireEvent.click(screen.getByText("Update item"));
  expect(get).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByText("Identify a single item"));
  fireEvent.change(await screen.findByLabelText("Search item references"),{target:{value:"lamp"}});
  fireEvent.click(screen.getByRole("button",{name:/Borrowed Lamp/}));
  expect(screen.getByLabelText("Count")).toHaveValue(1);
  fireEvent.change(screen.getByLabelText("Evidence or GM ruling"),{target:{value:"Identified"}});
  fireEvent.change(screen.getByLabelText("Count"),{target:{value:"2"}});
  fireEvent.click(screen.getByText("Save observation"));
  await screen.findByText(/A reference identifies one/);
  expect(get).toHaveBeenCalledTimes(2);
  fireEvent.change(screen.getByLabelText("Count"),{target:{value:"1"}});
  fireEvent.click(screen.getByText("Save observation"));
  await screen.findByText("1 ×");
  const saved=JSON.parse(String(get.mock.calls[2][2]?.body));
  expect(saved.reference).toEqual({source:"lamp",evidence:choice.evidence});
  expect(saved.observation.binding).toBeUndefined();
  if(!screen.queryByText("Borrowed Lamp"))fireEvent.click(screen.getByText("Gem"));
  expect(screen.getByText("Borrowed Lamp")).toBeVisible();
  expect(screen.getByText(/Requires attunement/)).toBeVisible();
});

it("checks the pinned class only when a restricted card opens and never reports a grant",async()=>{
  const choice={title:"Borrowed Lamp",source:"lamp",pdf_page:8,requirement:"restricted",evidence:"a".repeat(64)};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[{...item,source:"graph",reference:choice}]}))
    .mockResolvedValueOnce(json({classes:["cleric"],missing:[]}))
    .mockResolvedValueOnce(json({classes:[],missing:[],witness:{feature:"Festival Songs",spell:"Wild Chorus"}}))
    .mockResolvedValueOnce(json({classes:[],missing:["spell_source"]}))
    .mockRejectedValueOnce(Error("Unavailable"));
  render(<Inventory {...props} record={{...props.record,operation_id:"pinned"}}/>);open();
  const toggle=await screen.findByText("Gem");
  expect(get).toHaveBeenCalledTimes(1);
  fireEvent.click(toggle);
  expect(await screen.findByText(/Meets the class requirement · Cleric/)).toBeVisible();
  const path=get.mock.calls[1][1];
  expect(path).toContain("/inventory/recipient?");
  expect(Object.fromEntries(new URLSearchParams(path.split("?")[1]))).toEqual({
    pc_id:"pc",revision:"3",native_world_id:"space",binding_version:"1",operation_id:"pinned",source:"lamp",evidence:choice.evidence
  });
  fireEvent.click(toggle);fireEvent.click(toggle);
  expect(await screen.findByText(/Festival Songs grants Wild Chorus/)).toBeVisible();
  fireEvent.click(toggle);fireEvent.click(toggle);
  expect(screen.queryByText(/Wild Chorus/)).toBeNull();
  expect(await screen.findByText(/Check for spellcasting/)).toBeVisible();
  expect(screen.queryByText(/Meets the class requirement/)).toBeNull();
  fireEvent.click(toggle);fireEvent.click(toggle);
  expect(await screen.findByText(/Couldn’t check this sheet/)).toBeVisible();
  expect(screen.getByText("Borrowed Lamp")).toBeVisible();
});

it("checks the tentative choice without saving it",async()=>{
  const c={title:"Borrowed Lamp",pdf_page:8,requirement:"restricted",evidence:"a".repeat(64)};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[{...item,source:"graph"}]}))
    .mockResolvedValueOnce(json({lamp:c})).mockRejectedValueOnce(Error("Offline"))
    .mockResolvedValueOnce(json({classes:["druid"],missing:[]}));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  fireEvent.click(screen.getByText("Update item"));
  fireEvent.click(screen.getByText("Identify a single item"));
  fireEvent.click(await screen.findByRole("button",{name:/Borrowed Lamp/}));
  const again=await screen.findByRole("button",{name:"Retry prerequisite check"});
  const note=screen.getByLabelText("Evidence or GM ruling");
  fireEvent.change(note,{target:{value:"One item"}});
  fireEvent.click(again);
  expect(note).toHaveValue("One item");
  expect(screen.getByLabelText("Count")).toHaveValue(1);
  expect(await screen.findByText(/Meets the class requirement · Druid/)).toBeVisible();
  fireEvent.click(screen.getByText("Cancel"));
  expect(screen.queryByText(/Meets the class requirement/)).toBeNull();
  expect(get).toHaveBeenCalledTimes(4);
});

it("checks individual copies at the saved Combat point and drops selections on close",async()=>{
  const combat=await import("../combat/combatApi");
  const saved={encounter_id:"example",world_id:"test",revision:21,placement:{campaign:"a",session:7}} as Parameters<typeof combat.readEncounterInventory>[0];
  const data={...view,active_view:"view7",encounter_id:"example",revision:21,session:7,can_review:false,
    items:["left","right"].map(instance=>({...item,key:"graph:"+instance,source:"graph",
      reference:{title:"Amulet",source:"rule",pdf_page:8,evidence:"a".repeat(64),requirement:"required",instance}}))};
  const read=vi.spyOn(combat,"readEncounterInventory").mockResolvedValue(data as unknown as import("./Inventory").View);
  const compare=vi.spyOn(combat,"compareEncounterItems")
    .mockResolvedValueOnce({decision:"available",occupied:1,total:3,complete:true,witness:{bond:"Other Gem"}})
    .mockResolvedValueOnce({decision:"copy_limit",occupied:1,total:3,complete:true})
    .mockResolvedValueOnce({decision:"unknown",occupied:0,total:3,complete:false});
  const page=render(<EncounterInventory.Provider value={{saved}}><Inventory {...props}/></EncounterInventory.Provider>);
  open();
  fireEvent.click((await screen.findAllByText("Gem"))[0]);
  const toggle=screen.getByText("Check attunement slots");
  expect(compare).not.toHaveBeenCalled();
  fireEvent.click(toggle);
  const other=await screen.findByRole("checkbox",{name:/Gem · 2/});
  fireEvent.click(other);
  fireEvent.click(screen.getByText("These are all"));
  expect(await screen.findByText(/Other Gem selected/)).toBeVisible();
  fireEvent.click(other);
  expect(screen.queryByText(/Other Gem selected/)).toBeNull();
  fireEvent.click(other);
  fireEvent.click(screen.getByText("These are all"));
  await screen.findByText(/limit for copies/);
  expect(compare).toHaveBeenCalledWith(saved,props.record,undefined,{view:"view7",instance:"left",active:["right"],complete:true});
  fireEvent.click(toggle);
  await waitFor(()=>expect(screen.queryByText(/limit for copies/)).toBeNull());
  fireEvent.click(toggle);
  await screen.findByText("None attuned");
  fireEvent.click(screen.getByText("List incomplete"));
  await screen.findByText(/Other items may occupy slots/);
  expect(compare.mock.calls[2][3]).toMatchObject({active:[],complete:false});
  page.unmount();compare.mockRestore();read.mockRestore();
});

it("requires a dated Players view and never writes an item when checking a slot",async()=>{
  const row={...item,source:"graph",reference:{title:"Amulet",source:"rule",pdf_page:8,
    evidence:"a".repeat(64),requirement:"required",instance:"first"}};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[row]}))
    .mockResolvedValueOnce(json({...view,items:[row],active_view:"dated",can_review:false}))
    .mockResolvedValueOnce(json({decision:"available",occupied:0,total:4,complete:true}));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByText("Gem"));
  expect(screen.getByText(/Choose a campaign and session/)).toBeVisible();
  fireEvent.click(screen.getByRole("button",{name:"Filters"}));
  fireEvent.change(screen.getByLabelText("Through session"),{target:{value:"6"}});
  fireEvent.click(screen.getByRole("button",{name:"Show"}));
  await waitFor(()=>expect(get).toHaveBeenCalledTimes(2));
  const entry=await screen.findByText("Gem");
  if(!screen.queryByText("Check attunement slots"))fireEvent.click(entry);
  fireEvent.click(await screen.findByText("Check attunement slots"));
  fireEvent.click(await screen.findByText("None attuned"));
  await screen.findByText(/0 of 4 slots used/);
  expect(get.mock.calls[2][1]).toMatch(/^\/inventory\/capacity\?.*campaign=a&through=6/);
  expect(JSON.parse(String(get.mock.calls[2][2]?.body))).toEqual({view:"dated",instance:"first",active:[],complete:true});
});

it("drops a pending result and selected copies when changing sessions",async()=>{
  const row={...item,source:"graph",reference:{title:"Amulet",source:"rule",pdf_page:8,
    evidence:"a".repeat(64),requirement:"required",instance:"first"}};
  const dated={...view,items:[row],can_review:false};
  let finish!:(reply:Response)=>void;
  const pending=new Promise<Response>(resolve=>{finish=resolve;});
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json({...view,items:[row]}))
    .mockResolvedValueOnce(json({...dated,active_view:"six"})).mockReturnValueOnce(pending)
    .mockResolvedValueOnce(json({...dated,active_view:"seven"}));
  render(<Inventory {...props}/>);open();
  await screen.findByText("Gem");
  async function select(time:string){
    fireEvent.click(screen.getByRole("button",{name:"Filters"}));
    fireEvent.change(screen.getByLabelText("Through session"),{target:{value:time}});
    fireEvent.click(screen.getByRole("button",{name:"Show"}));
    await screen.findByText(new RegExp("Through session "+time));
    const entry=await screen.findByText("Gem");
    if(!screen.queryByText("Check attunement slots"))fireEvent.click(entry);
    fireEvent.click(await screen.findByText("Check attunement slots"));
    return screen.findByRole("checkbox",{name:/this copy/});
  }
  fireEvent.click(await select("6"));
  fireEvent.click(screen.getByText("These are all"));
  await screen.findByText(/Checking slots/);
  const current=await select("7");
  await act(async()=>{finish(json({decision:"already_active",occupied:1,total:3,complete:true}));await pending;});
  expect(current).not.toBeChecked();
  expect(screen.queryByText(/marked this copy/)).toBeNull();
  expect(screen.getByText("None attuned")).toBeEnabled();
  expect(get).toHaveBeenCalledTimes(4);
});

it("asks the worker about a focused rest only on request and clears it on edits",async()=>{
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json(view))
    .mockResolvedValueOnce(json({...view,can_review:false,can_record_attunement:true,active_view:"six",items:[{...item,source:"graph",
      reference:{title:"Amulet",source:"rule",pdf_page:8,evidence:"a".repeat(64),requirement:"required",instance:"copy"}}]}))
    .mockResolvedValueOnce(json({decision:"available",occupied:0,total:3,complete:true}))
    .mockResolvedValueOnce(json({decision:"available",occupied:0,total:3,complete:true,check:{outcome:"begin",reason:"begin"}}));
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByRole("button",{name:"Filters"}));
  fireEvent.change(screen.getByLabelText("Through session"),{target:{value:"6"}});
  fireEvent.click(screen.getByRole("button",{name:"Show"}));
  fireEvent.click(await screen.findByText("Gem"));
  fireEvent.click(await screen.findByText("Check attunement slots"));
  fireEvent.click(await screen.findByText("None attuned"));
  const rest=await screen.findByText("Check a short rest");
  expect(screen.queryByText("Starting HP")).toBeNull();
  fireEvent.click(rest);
  const hp=await screen.findByLabelText("Starting HP");
  const submit=screen.getByText("Check this rest");
  expect(submit).toBeDisabled();
  fireEvent.change(hp,{target:{value:"4"}});
  fireEvent.change(screen.getByLabelText("Rest minutes"),{target:{value:"62"}});
  expect(get).toHaveBeenCalledTimes(3);
  fireEvent.click(submit);
  await screen.findByText(/qualifies for attunement/);
  expect(screen.getByText("Record attunement")).toBeEnabled();
  expect(get).toHaveBeenCalledTimes(4);
  expect(JSON.parse(String(get.mock.calls[3][2]?.body))).toEqual({
    view:"six",instance:"copy",active:[],complete:true,check:{intent:"begin",dead:false,no_replacement:true,
      rest:{minutes:62,start_points:4,contact:true,used_for_inspection:false,qualifying_activity:true,interruptions:[]}},
  });
  fireEvent.change(hp,{target:{value:"3"}});
  expect(screen.queryByText(/qualifies for attunement/)).toBeNull();
  expect(screen.queryByText("Record attunement")).toBeNull();
  for(const [event,observed] of [
    ["takes_damage",{interruptions:["takes_damage"]}],
    ["identify",{used_for_inspection:true}],
    ["contact",{contact:false}],
  ] as const){
    get.mockResolvedValueOnce(json({decision:"available",occupied:0,total:3,complete:true,
      check:{outcome:"unknown",reason:"interval"}}));
    fireEvent.change(screen.getByLabelText("During rest"),{target:{value:event}});
    fireEvent.click(submit);
    await screen.findByText(/Check whether the rest/);
    const request=JSON.parse(String(get.mock.calls.at(-1)?.[2]?.body));
    expect(request.check.rest).toEqual({minutes:62,start_points:3,qualifying_activity:true,...observed});
  }
  fireEvent.click(rest);
  await waitFor(()=>expect(screen.queryByLabelText("Starting HP")).toBeNull());
  fireEvent.click(rest);
  expect(await screen.findByLabelText("Starting HP")).toHaveValue(null);
  fireEvent.click(screen.getByRole("checkbox",{name:/this copy/}));
  expect(screen.queryByText("Check a short rest")).toBeNull();
});

it("keeps separation and release unresolved until observed and cancels a pending reply",async()=>{
  const {ActiveItems}=await import("./ActiveItems");
  const capacity={decision:"already_active",occupied:1,total:3,complete:false} as const;
  let finish!:(reply:import("./ActiveItems").Capacity)=>void;
  const pending=new Promise<import("./ActiveItems").Capacity>(resolve=>{finish=resolve;});
  const compare=vi.fn<(s:import("./ActiveItems").Selection)=>Promise<import("./ActiveItems").Capacity>>()
    .mockResolvedValueOnce(capacity)
    .mockResolvedValueOnce({...capacity,check:{outcome:"unknown",reason:"block"}})
    .mockReturnValueOnce(pending);
  render(<ActiveItems view="six" session={6} instance="a" items={[{...item,reference:{instance:"a",requirement:"required"}} as unknown as import("./Inventory").Entry]} compare={compare}/>);
  fireEvent.click(screen.getByText("Check attunement slots"));
  fireEvent.click(await screen.findByRole("checkbox",{name:/this copy/}));
  fireEvent.click(screen.getByText("List incomplete"));
  const bond=await screen.findByText("Check bond or release");
  fireEvent.click(bond);
  expect(await screen.findByLabelText("Since attuning")).toHaveValue("unknown");
  fireEvent.change(screen.getByLabelText("Since attuning"),{target:{value:"together"}});
  fireEvent.click(screen.getByLabelText("Check voluntary release"));
  fireEvent.change(screen.getByLabelText("Starting HP"),{target:{value:"1"}});
  fireEvent.change(screen.getByLabelText("Rest minutes"),{target:{value:"60"}});
  fireEvent.click(screen.getByText("Check this rest"));
  await screen.findByText(/Verify whether/);
  expect(compare.mock.calls[1][0].check?.blocked).toBeUndefined();
  fireEvent.change(screen.getByLabelText("Since attuning"),{target:{value:"death"}});
  fireEvent.click(screen.getByText("Check bond"));
  expect(compare.mock.calls[2][0].check).toEqual({intent:"observe",dead:true});
  fireEvent.click(bond);
  await waitFor(()=>expect(screen.queryByText("Checking…")).toBeNull());
  await act(async()=>{finish({...capacity,check:{outcome:"end",reason:"death"}});await pending;});
  expect(screen.queryByText(/Death ends/)).toBeNull();
});

const datedReport={...view,can_review:false,can_record_attunement:true,active_view:"report",expected:2,
  attunement:{session:6,version:2,active:["copy"],instance:"copy",outcome:"begin"},
  items:[{...item,source:"graph",reference:{title:"Amulet",source:"rule",pdf_page:8,
    evidence:"a".repeat(64),requirement:"required",instance:"copy"}}]};
async function throughSix(){
  render(<Inventory {...props}/>);open();
  fireEvent.click(await screen.findByRole("button",{name:"Filters"}));
  fireEvent.change(screen.getByLabelText("Through session"),{target:{value:"6"}});
  fireEvent.click(screen.getByRole("button",{name:"Show"}));
  await screen.findByText(/Through session 6/);
}
it("reuses an observed list, records an explicit end and reloads the same date after Undo",async()=>{
  const cap={decision:"already_active",occupied:1,total:3,complete:true};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json(view)).mockResolvedValueOnce(json(datedReport))
    .mockResolvedValueOnce(json(cap)).mockResolvedValueOnce(json({...cap,check:{outcome:"end",reason:"death"}}))
    .mockResolvedValueOnce(json({version:3})).mockResolvedValueOnce(json({...datedReport,active_view:"ended",expected:3,
      attunement:{...datedReport.attunement,active:[],version:3,outcome:"end"}}))
    .mockResolvedValueOnce(json({version:4})).mockResolvedValueOnce(json({...datedReport,active_view:"corrected",expected:4}));
  await throughSix();
  expect(screen.getByText("Attuned at S6 · Gem")).toBeVisible();
  fireEvent.click(screen.getByText("Gem"));
  fireEvent.click(await screen.findByText("Check attunement slots"));
  expect(await screen.findByRole("checkbox",{name:/this copy/})).toBeChecked();
  fireEvent.click(screen.getByText("These are all"));
  fireEvent.click(await screen.findByText("Check bond or release"));
  fireEvent.change(await screen.findByLabelText("Since attuning"),{target:{value:"death"}});
  fireEvent.click(screen.getByText("Check bond"));
  const save=await screen.findByRole("button",{name:"Record end"});
  expect(get).toHaveBeenCalledTimes(4);
  fireEvent.click(save);
  await screen.findByText("Attuned at S6 · None");
  expect(get.mock.calls[4][1]).toBe("/inventory/attunement");
  const write=JSON.parse(String(get.mock.calls[4][2]?.body));
  expect(write).toEqual({native_world_id:"space",binding_version:1,pc_id:"pc",revision:3,
    campaign:"a",session:6,expected:2,graph_revision:"r",operation_id:expect.any(String),
    observation:{view:"report",instance:"copy",active:["copy"],complete:true,check:{intent:"observe",dead:true}}});
  fireEvent.click(screen.getByText("Undo attunement end · Gem"));
  await screen.findByText("Attuned at S6 · Gem");
  const undo=JSON.parse(String(get.mock.calls[6][2]?.body));
  expect(undo).toMatchObject({expected:3,undo:3,session:6});
  expect(undo.operation_id).not.toBe(write.operation_id);
  expect(undo.observation).toBeUndefined();
  expect(get.mock.calls[7][1]).toMatch(/campaign=a&through=6/);
});
it("withholds stale claims after an unconfirmed save and never retries the write",async()=>{
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json(view)).mockResolvedValueOnce(json(datedReport))
    .mockRejectedValueOnce(new TypeError("lost reply")).mockResolvedValueOnce(json({...datedReport,attunement:{review:true}}));
  await throughSix();
  fireEvent.click(screen.getByText("Undo attunement start · Gem"));
  await screen.findByText(/Save unconfirmed/);
  expect(get).toHaveBeenCalledTimes(3);
  expect(screen.queryByText("Attuned at S6 · Gem")).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:"Retry inventory"}));
  await screen.findByText("Review attunement in Players.");
  expect(get.mock.calls[3][1]).toMatch(/inventory\?.*through=6/);
  expect(screen.queryByText(/Undo attunement/)).toBeNull();
});
it("shows a dated list on Combat sheets without exposing writes or Undo",async()=>{
  const combat=await import("../combat/combatApi");
  const saved={encounter_id:"example",world_id:"test",revision:21,placement:{campaign:"a",session:6}} as Parameters<typeof combat.readEncounterInventory>[0];
  const read=vi.spyOn(combat,"readEncounterInventory").mockResolvedValue({...datedReport,encounter_id:"example",revision:21,session:6} as unknown as import("./Inventory").View);
  const cap={decision:"already_active",occupied:1,total:3,complete:true} as const;
  const compare=vi.spyOn(combat,"compareEncounterItems").mockResolvedValueOnce(cap)
    .mockResolvedValueOnce({...cap,check:{outcome:"end",reason:"death"}});
  render(<EncounterInventory.Provider value={{saved}}><Inventory {...props}/></EncounterInventory.Provider>);
  open();
  await screen.findByText("Attuned at S6 · Gem");
  expect(screen.queryByText(/Undo attunement/)).toBeNull();
  fireEvent.click(screen.getByText("Gem"));
  fireEvent.click(await screen.findByText("Check attunement slots"));
  fireEvent.click(await screen.findByText("These are all"));
  fireEvent.click(await screen.findByText("Check bond or release"));
  fireEvent.change(await screen.findByLabelText("Since attuning"),{target:{value:"death"}});
  fireEvent.click(screen.getByText("Check bond"));
  await screen.findByText(/Death ends attunement/);
  expect(screen.queryByText("Record end")).toBeNull();
  read.mockRestore();compare.mockRestore();
});

it("keeps S6 inspectable without an edit or Undo while a later decision stands",async()=>{
  const cap={decision:"already_active",occupied:1,total:3,complete:true};
  vi.mocked(api).mockReset().mockResolvedValueOnce(json(view))
    .mockResolvedValueOnce(json({...datedReport,expected:3,can_record_attunement:undefined}))
    .mockResolvedValueOnce(json(cap)).mockResolvedValueOnce(json({...cap,check:{outcome:"end",reason:"death"}}));
  await throughSix();
  expect(screen.getByText(/Through session 6 · Read only/)).toBeVisible();
  expect(screen.getByText("Attuned at S6 · Gem")).toBeVisible();
  expect(screen.queryByText(/Undo attunement/)).toBeNull();
  fireEvent.click(screen.getByText("Gem"));
  fireEvent.click(await screen.findByText("Check attunement slots"));
  fireEvent.click(await screen.findByText("These are all"));
  fireEvent.click(await screen.findByText("Check bond or release"));
  fireEvent.change(await screen.findByLabelText("Since attuning"),{target:{value:"death"}});
  fireEvent.click(screen.getByText("Check bond"));
  await screen.findByText(/Death ends attunement/);
  expect(screen.queryByText("Record end")).toBeNull();
});

it("uses the active copies and asks only for the projected observations",async()=>{
  const cap={decision:"already_active",occupied:1,total:3,complete:true,
    benefit_options:{copy:{observations:["worn"],properties:["armor_class","saving_throw"]}}};
  const get=vi.mocked(api).mockReset().mockResolvedValueOnce(json(view)).mockResolvedValueOnce(json(datedReport))
    .mockResolvedValueOnce(json(cap)).mockResolvedValueOnce(json({...cap,benefits:{
      copies:{copy:{decision:"applies",missing:[]}},properties:{
        armor_class:{decision:"resolved",value:16,base:15,included:[]},
        saving_throw:{decision:"resolved",value:0,base:0,included:["copy"]},
      }}}));
  await throughSix();
  fireEvent.click(screen.getByText("Gem"));
  fireEvent.click(await screen.findByText("Check attunement slots"));
  fireEvent.click(await screen.findByText("These are all"));
  fireEvent.click(await screen.findByText("Equipment bonuses"));
  const worn=within(await screen.findByRole("group",{name:"Worn"}));
  expect(worn.getByText("Yes")).toHaveAttribute("aria-pressed","false");
  expect(screen.queryByText("Using a shield")).toBeNull();
  fireEvent.click(worn.getByText("Yes"));
  fireEvent.click(screen.getByText("None"));
  fireEvent.click(screen.getByText("By stat"));
  fireEvent.click(within(screen.getByRole("group",{name:"Saves included"})).getByText("Yes"));
  fireEvent.click(screen.getByText("Check bonuses"));
  expect(await screen.findByText("AC 16 · Saves 0 (Gem included)")).toBeVisible();
  const body=JSON.parse(String(get.mock.calls[3][2]?.body));
  expect(body.benefits).toEqual({observed:{copy:{worn:true}},included:{armor_class:[],saving_throw:["copy"]}});
  expect(get.mock.calls[3][1]).toContain("/inventory/capacity?");
  fireEvent.click(worn.getByText("No"));
  expect(screen.queryByText(/AC 16 · Saves/)).toBeNull();
  fireEvent.click(screen.getByRole("checkbox",{name:/this copy/}));
  expect(screen.queryByText("Equipment bonuses")).toBeNull();
});

it("keeps incomplete evidence unresolved and discards the comparison on close",async()=>{
  const {ActiveItems}=await import("./ActiveItems");
  const cap={decision:"already_active",occupied:1,total:3,complete:true,
    benefit_options:{copy:{observations:["on_person"],properties:["ability_check"]}}} as const;
  const compare=vi.fn().mockResolvedValueOnce(cap).mockResolvedValueOnce({...cap,
    benefits:{copies:{copy:{decision:"unknown",missing:["on_person"]}},properties:{ability_check:{decision:"held",reason:"observation"}}}});
  render(<ActiveItems view="six" session={6} instance="copy" recorded={["copy"]}
    items={datedReport.items as unknown as import("./Inventory").Entry[]} compare={compare}/>);
  fireEvent.click(screen.getByText("Check attunement slots"));
  fireEvent.click(await screen.findByText("These are all"));
  const panel=await screen.findByText("Equipment bonuses");
  fireEvent.click(panel);
  fireEvent.click(await screen.findByText("Check bonuses"));
  expect(await screen.findByText("Gem · confirm on your person")).toBeVisible();
  expect(compare.mock.calls[1][0].benefits).toEqual({included:{},observed:{}});
  fireEvent.click(panel);
  await waitFor(()=>expect(screen.queryByText("Check bonuses")).toBeNull());
});
it("can clear an AC basis without losing the wear observation",async()=>{
  const {ActiveItems}=await import("./ActiveItems");
  const cap={decision:"already_active",occupied:1,total:3,complete:true,
    benefit_options:{copy:{observations:["worn"],properties:["armor_class"]}}};
  const compare=vi.fn().mockResolvedValueOnce(cap).mockResolvedValueOnce({...cap,
    benefits:{copies:{copy:{decision:"applies",missing:[]}},properties:{armor_class:{decision:"held",reason:"basis"}}}});
  render(<ActiveItems view="six" session={6} instance="copy" recorded={["copy"]}
    items={datedReport.items as unknown as import("./Inventory").Entry[]} compare={compare}/>);
  fireEvent.click(screen.getByText("Check attunement slots"));
  fireEvent.click(await screen.findByText("These are all"));
  fireEvent.click(await screen.findByText("Equipment bonuses"));
  fireEvent.click(await screen.findByText("Yes"));
  for(const text of ["All","None"]){
    const button=screen.getByText(text);
    fireEvent.click(button);
    expect(button).toHaveAttribute("aria-pressed","true");
    fireEvent.click(button);
    expect(button).toHaveAttribute("aria-pressed","false");
  }
  fireEvent.click(screen.getByText("Check bonuses"));
  await screen.findByText("Check the sheet’s AC");
  expect(compare.mock.calls[1][0].benefits).toEqual({included:{},observed:{copy:{worn:true}}});
});

it("applies only a checked observation in Combat and invalidates it on an edit",async()=>{
  const {ItemHost}=await import("./ItemAction");
  const {ActiveItems}=await import("./ActiveItems");
  const cap={decision:"already_active",occupied:1,total:3,complete:true,
    benefit_options:{copy:{observations:["worn"],properties:["armor_class"]}}};
  const compare=vi.fn().mockResolvedValueOnce(cap).mockResolvedValueOnce({...cap,
    benefits:{copies:{copy:{decision:"applies",missing:[]}},
      properties:{armor_class:{decision:"resolved",value:16,base:15,included:[],sources:{copy:1}}}}});
  const send=vi.fn().mockRejectedValueOnce(Error("Recheck custody."));
  const host={actor:{id:"scout"},draft:{},casting:{standard:vi.fn(),send}};
  render(<ItemHost.Provider value={host as unknown as React.ContextType<typeof ItemHost>}>
    <ActiveItems view="six" session={6} instance="copy" recorded={["copy"]}
      items={datedReport.items as unknown as import("./Inventory").Entry[]} compare={compare}/>
  </ItemHost.Provider>);
  fireEvent.click(screen.getByText("Check attunement slots"));
  fireEvent.click(await screen.findByText("These are all"));
  fireEvent.click(await screen.findByText("Equipment bonuses"));
  fireEvent.click(await screen.findByText("Yes"));
  fireEvent.click(screen.getByText("None"));
  expect(screen.queryByText("Apply in Combat")).toBeNull();
  fireEvent.click(screen.getByText("Check bonuses"));
  fireEvent.click(await screen.findByText("Apply in Combat"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Recheck custody.");
  expect(send).toHaveBeenCalledWith({actor:"scout",equipment:"apply",operation:expect.any(String),
    observation:{view:"six",instance:"copy",active:["copy"],complete:true,
      benefits:{observed:{copy:{worn:true}},included:{armor_class:[]}}}});
  fireEvent.click(screen.getByText("No"));
  expect(screen.queryByText("Apply in Combat")).toBeNull();
});

it("keeps stale equipment correctable without hiding other actors or accepting old totals",async()=>{
  const {ItemHost}=await import("./ItemAction");
  const {ArmorProvider,ArmorValue,EquipmentHint}=await import("../combat/DerivedArmor");
  const {CombatEquipment}=await import("./CombatEquipment");
  const api=await import("../combat/combatApi");
  const send=vi.fn().mockResolvedValue({status:"saved"});
  const events=["a","b"].map(subject=>({subject,actor:subject,source:"equipment.observation",revision:2,
    occurrence:"operation-"+subject,undone:false,result:{observation:"verified"}}));
  const draft={entities:events.map(e=>({id:e.actor,name:e.actor,ac:12})),mechanical_changes:events} as unknown as import("../combat/combatTypes").CombatEncounterDraft;
  const host={actor:draft.entities[1],draft,casting:{standard:vi.fn(),send}};
  const reply={status:"armor",projections:{a:{recorded:12,effective:13,applied:[]}},
    equipment:{a:{armor_class:1,saving_throw:1},b:{stale:true}}};
  const read=vi.spyOn(api,"castDecision").mockResolvedValue(reply as never);
  try{
    const page=(revision:number,dirty=false)=><ArmorProvider world="test" id="enc" revision={revision} draft={draft} dirty={dirty}>
      <ItemHost.Provider value={host as unknown as React.ContextType<typeof ItemHost>}>
        <CombatEquipment revision={revision}/>
        <EquipmentHint actor="a"/>
        {draft.entities.map(e=><output key={e.id}><ArmorValue entity={e}/></output>)}
      </ItemHost.Provider>
    </ArmorProvider>;
    const ui=render(page(3));
    expect(await screen.findByText("13")).toBeVisible();
    expect(screen.getByText("Use the sheet bonus. Equipment adds +1.")).toBeVisible();
    expect(screen.getByText("?")).toBeVisible();
    expect(screen.getByText("Recheck equipment")).toBeVisible();
    fireEvent.click(screen.getByRole("button",{name:"Undo equipment change"}));
    await waitFor(()=>expect(send).toHaveBeenCalledWith({equipment:"undo",actor:"b",operation:"operation-b"}));
    ui.rerender(page(4,true));
    expect(screen.queryByText("13")).toBeNull();
    expect(screen.queryByText(/Equipment adds/)).toBeNull();
    expect(screen.queryByRole("button",{name:"Undo equipment change"})).toBeNull();
    ui.rerender(page(4));
    fireEvent.click(await screen.findByText("Clear bonuses"));
    await waitFor(()=>expect(send).toHaveBeenCalledWith({equipment:"clear",actor:"b",operation:expect.any(String)}));
  }finally{read.mockRestore()}
});

it("refreshes equipment even when only World custody changed",async()=>{
  const {ItemHost}=await import("./ItemAction");
  const combat=await import("../combat/combatApi");
  const {ArmorProvider,EquipmentHint}=await import("../combat/DerivedArmor");
  const first={status:"armor",projections:{},equipment:{a:{saving_throw:1}}};
  const quote=vi.spyOn(combat,"castDecision").mockResolvedValueOnce(first as never)
    .mockResolvedValueOnce({...first,equipment:{a:{stale:true}}} as never);
  const read=vi.spyOn(combat,"readEncounterInventory").mockResolvedValue({...view,can_review:false,session:3,encounter_id:"fight",revision:2});
  const draft={entities:[{id:"a",hp:12}],mechanical_changes:[{source:"equipment.observation",subject:"a",result:{observation:"set"}}]} as unknown as import("../combat/combatTypes").CombatEncounterDraft;
  const host={actor:draft.entities[0],draft,casting:{key:"a",send:vi.fn()}};
  const saved={encounter_id:"fight",world_id:"test",revision:2,placement:{campaign:"a",session:3}} as Parameters<typeof combat.readEncounterInventory>[0];
  try{
    render(<ArmorProvider draft={draft} world="test" id="fight" revision={2} dirty={false}>
      <EncounterInventory.Provider value={{saved}}><ItemHost.Provider value={host as unknown as React.ContextType<typeof ItemHost>}>
        <EquipmentHint actor="a"/><Inventory {...props}/>
      </ItemHost.Provider></EncounterInventory.Provider>
    </ArmorProvider>);
    expect(await screen.findByText(/Equipment adds/)).toBeVisible();
    const refresh=screen.getByRole("button",{name:"Refresh inventory"});
    await waitFor(()=>expect(refresh).toBeEnabled());
    fireEvent.click(refresh);
    expect(await screen.findByText("Recheck equipment in Inventory.")).toBeVisible();
    expect(screen.queryByText(/Equipment adds/)).toBeNull();
    expect(quote).toHaveBeenCalledTimes(2);
  }finally{read.mockRestore();quote.mockRestore()}
});
